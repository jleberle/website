"""Prepare a vault note in isolation. Preview and publish use the same content."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import unicodedata
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from urllib.parse import unquote, urlencode
from zoneinfo import ZoneInfo

from images import COVERS, attach

try:
    import yaml
except ImportError:
    sys.exit("Install PyYAML with the Python used by scripts/blog (see scripts/requirements.txt).")

ROOT = Path(__file__).resolve().parents[1]
CONTENT = ROOT / "content"
NOTES = Path(os.environ.get("WEBSITE_DRAFTS_DIR", Path.home() / "Notes/07 Blog/Drafts")).resolve()
SECTIONS = ("articles", "reviews", "quotes")


def run(*args, capture=False):
    return subprocess.run(args, check=True, text=True, stdout=subprocess.PIPE if capture else None).stdout


def choose(path, editing=False):
    base = CONTENT if editing else NOTES
    if not path:
        paths = []
        for section in SECTIONS:
            pattern = "*/index.md" if editing and section != "quotes" else "*.md"
            paths.extend(p for p in (base / section).glob(pattern) if p.name != "_index.md")
        if not paths:
            raise ValueError(f"No posts found in {base}")
        paths.sort(key=lambda p: p.relative_to(base).parts[1], reverse=True)
        for n, p in enumerate(paths, 1):
            print(n, p.relative_to(base))
        number = int(input("Post number: "))
        if not 1 <= number <= len(paths):
            raise ValueError("Invalid selection")
        return paths[number - 1]
    p = (base / path.removeprefix("content/" if editing else "drafts/")).resolve()
    return p / "index.md" if editing and p.is_dir() else p


def target(note):
    section, name = note.relative_to(NOTES).parts
    if section not in SECTIONS or not re.fullmatch(r'\d{4}-\d\d-\d\d-[\w-]+\.md', name):
        raise ValueError("Expected articles, reviews or quotes/YYYY-MM-DD-slug.md")
    return CONTENT / section / (name if section == "quotes" else note.stem + "/index.md")


def digest(path):
    if not path.exists():
        return None
    revision = hashlib.sha256(path.read_bytes())
    if path.name == "index.md":
        for name in COVERS:
            cover = path.parent / name
            if cover.exists():
                revision.update(name.encode() + hashlib.sha256(cover.read_bytes()).digest())
    return revision.hexdigest()


def edit(post):
    name = post.parent.name + ".md" if post.name == "index.md" else post.name
    note = NOTES / post.relative_to(CONTENT).parts[0] / name
    if target(note) != post or not post.is_file():
        raise ValueError(f"Invalid published post: {post}")
    note.parent.mkdir(parents=True, exist_ok=True)
    text = post.read_text()
    if not text.startswith("---\n"):
        raise ValueError("Expected YAML front matter")
    with note.open("x") as out:
        out.write(f"---\nedit_revision: {digest(post)}\n" + text[4:])
    print(note)


def read_note(text):
    parts = re.split(r"^---[ \t]*$", text, maxsplit=2, flags=re.M)
    if len(parts) != 3 or parts[0].strip():
        raise ValueError("Expected YAML front matter between --- lines")
    meta = yaml.safe_load(parts[1])
    if not isinstance(meta, dict) or not isinstance(meta.get("title"), str) or not meta["title"].strip():
        raise ValueError("Add a title to the draft")
    return meta, parts[2]


def render_note(meta, body):
    header = yaml.safe_dump(meta, sort_keys=False, allow_unicode=True, width=10000)
    return "---\n" + header + "---" + body


def timestamp():
    return datetime.now(ZoneInfo("America/Chicago")).isoformat(timespec="seconds")


def slugify(title):
    value = unicodedata.normalize("NFKD", title).lower()
    value = "".join(c for c in value if not unicodedata.combining(c))
    value = re.sub(r"['‘’ʼ]+", "", value)
    return re.sub("[^a-z0-9]+", "-", value).strip("-")


def published_slugs(section):
    pattern = "*.md" if section.name == "quotes" else "*/index.md"
    return {read_note(path.read_text())[0].get("slug") for path in section.glob(pattern)
            if path.name != "_index.md"}


def new(argv):
    parser = argparse.ArgumentParser(prog="site new")
    parser.add_argument("kind", choices=["article", "review", "quote"])
    parser.add_argument("headline", nargs="?")
    for key in ("title", "slug", "description", "summary", "series", "tags", "eras",
                "sources", "about", "url", "cover-image", "cover-alt", "cover-caption"):
        parser.add_argument("--" + key)
    for flag in ("cover", "batch", "no-edit", "print", "print-target", "print-slug"):
        parser.add_argument("--" + flag, action="store_true")
    args = parser.parse_intermixed_args(argv)

    def ask(key, prompt, interactive=True):
        value = getattr(args, key)
        if value is None and interactive and not args.batch:
            value = input(prompt + ": ")
        return (value or "").strip()

    if args.title and args.headline:
        parser.error("Supply a single title")
    title = (args.headline or ask("title", "Title")).strip()
    if not title:
        parser.error("Title required")
    slug = slugify(args.slug or title) or "untitled"
    if args.print_slug:
        return print(slug)
    if args.kind == "review" and not args.batch and args.slug is None:
        slug = slugify(input(f"Slug [{slug}]: ")) or slug

    now = timestamp()
    folder = NOTES / (args.kind + "s")
    other = CONTENT / folder.name
    existing = published_slugs(other)
    existing.update(p.stem[11:] for p in folder.glob("????-??-??-*.md"))
    base, n = slug, 2
    while slug in existing:
        slug, n = f"{base}-{n}", n + 1
    note = folder / f"{now[:10]}-{slug}.md"
    if args.print_target:
        return print(note.relative_to(NOTES))

    meta = dict(title=title, slug=slug, date=now, draft=True)
    tags = ask("tags", "Tags, comma-separated")
    more = not args.batch and input("More metadata? [y/N] ").lower() in ("y", "yes")
    for key in ("description", "summary", "series", "sources", "about", "url", "tags", "eras"):
        value = tags if key == "tags" else ask(key, key.title(), more)
        if value:
            if key in ("sources", "about", "tags", "eras"):
                value = [s.strip() for s in value.split(",") if s.strip()]
            meta["external_url" if key == "url" else key] = value
    if args.kind != "quote":
        image = ask("cover_image", "Cover filename (optional)", more)
        if image or args.cover or args.cover_alt or args.cover_caption:
            cover = meta["cover"] = dict(image=image or "cover.avif", hiddenInList=args.kind == "review",
                                         hiddenInSingle=False, relative=True)
            for key in ("alt", "caption"):
                value = ask("cover_" + key, "Cover " + key, more)
                if value:
                    cover[key] = value
    text = render_note(meta, "\n\n")
    if args.print:
        return print(text, end="")
    folder.mkdir(parents=True, exist_ok=True)
    with note.open("x") as out:
        out.write(text)
    print("Created draft:", note, flush=True)
    if not args.no_edit:
        editor = os.getenv("VISUAL") or os.getenv("EDITOR") or "vi"
        run(*shlex.split(editor), note)


# Obsidian's Markdown links, skipping literal examples and fenced code.
IMAGE = re.compile(
    r"(?ms)^(?P<fence> {0,3}(?:`{3,}|~{3,}))[^\n]*\n.*?(?:^(?P=fence) *$|\Z)"
    r"|`+[^`\n]*`+|^    [^\n]*|<!--.*?-->"
    r'|(?<!\\)!\[(?P<alt>(?:\\.|[^\]\n])*)\]\((?P<src><[^>\n]+>|(?:[^()\n]|\([^()\n]*\))+?)(?P<title> +"[^"\n]*")?\)'
)


def images(note, dest, meta, body):
    converted = {}
    bundle = dest.parent
    vault = NOTES.parent.parent

    def convert(raw, cover=False):
        if raw.startswith(("https://", "http://", "//")):
            return raw
        if note.parent.name == "quotes":
            raise ValueError("Quotes are flat files. Use an article for local images.")
        path = Path(unquote(raw.strip("<>")))
        if not cover and len(path.parts) == 1 and (bundle / path).is_file():
            return raw  # Existing published resource on an edit.
        if path.is_absolute():
            raise ValueError(f"Use a vault-relative attachment: {raw}")
        for candidate in (note.parent / path, vault / path):
            src = candidate.resolve()
            if src.is_relative_to(vault) and src.is_file():
                break
        else:
            raise ValueError(f"Missing attachment: {raw}")
        if src not in converted:
            converted[src] = attach(bundle, src, cover=cover, replace=cover)
        return converted[src]

    cover = meta.get("cover")
    if isinstance(cover, str):
        cover = meta["cover"] = {"image": cover}
    if cover:
        if not isinstance(cover, dict) or not isinstance(cover.get("image"), str):
            raise ValueError("Set cover.image to an attachment filename")
        raw = cover.get("image")
        if not raw:
            raise ValueError("Choose a cover image")
        if raw != "cover.avif":
            cover["image"] = convert(raw, True)
        cover.setdefault("alt", meta["title"])
        cover.setdefault("relative", True)
        cover.setdefault("hiddenInList", note.parent.name == "reviews")

    def replace(match):
        raw = match["src"]
        if not raw:
            return match[0]
        if not match["alt"].strip():
            print(f"Add alt text for {raw}", file=sys.stderr)
        return f'![{match["alt"]}]({convert(raw)}{match["title"] or ""})'

    return IMAGE.sub(replace, body)


def preview(note, staged, args, url, text):
    address = "http://127.0.0.1:1313/" + url
    command = ["hugo", "server", "--contentDir", staged, "--noBuildLock", "--bind", "127.0.0.1", "--port", "1313",
               "--baseURL", "http://127.0.0.1:1313/", "--renderToMemory"]
    print("Preview:", address, "— Ctrl-C to stop", flush=True)
    with subprocess.Popen(command) as server:
        try:
            time.sleep(1)
            if server.poll() is None and sys.platform == "darwin" and not os.getenv("BLOG_NO_OPEN"):
                subprocess.run(["open", address], check=False)
            while server.poll() is None:
                time.sleep(.5)
                try:
                    if not note.exists():
                        print("Draft moved. Stopping preview.")
                        return
                    current = note.read_text()
                    if current != text:
                        text = current
                        # Build off the watch path. A failed save leaves the previous preview intact.
                        post = target(note)
                        with tempfile.TemporaryDirectory(dir=staged.parent) as work:
                            fresh = Path(work)
                            if post.name == "index.md" and post.exists():
                                shutil.copytree(post.parent, fresh / post.parent.relative_to(CONTENT))
                            updated, *_ = prepare(note, fresh, text, args)
                            dest = staged / post.relative_to(CONTENT)
                            if post.name == "index.md":
                                for asset in updated.parent.iterdir():
                                    if asset.is_file() and asset != updated:
                                        os.replace(asset, dest.parent / asset.name)
                            os.replace(updated, dest)
                except (ValueError, OSError, yaml.YAMLError, subprocess.CalledProcessError) as exc:
                    print("Preview:", exc, file=sys.stderr)
            if server.returncode:
                raise ValueError("Preview stopped. Check the Hugo output above.")
        finally:
            if server.poll() is None:
                server.terminate()


def prepare(note, staged, text, args):
    post = target(note)
    section = note.parent.name
    meta, body = read_note(text)
    revision = meta.pop("edit_revision", None)
    if revision != digest(post):
        raise ValueError(f"{post} already exists or changed. Compare it with the draft before editing.")
    known = json.loads(Path("data/tags.json").read_text())
    for key in ("tags", "sources", "eras", "about"):
        if isinstance(meta.get(key), str):
            meta[key] = [meta[key]]
    for tag in meta.get("tags") or []:
        if tag not in known:
            print(f"Unknown tag {tag!r}. Check data/tags.json.", file=sys.stderr)
    now = timestamp()
    meta.setdefault("date", note.name[:10])
    meta.setdefault("slug", note.stem[11:])
    if not isinstance(meta["slug"], str) or not re.fullmatch(r"[a-z0-9_-]+", meta["slug"]):
        raise ValueError("Use a slug without slashes or spaces")
    if not revision and meta["slug"] in published_slugs(CONTENT / section):
        raise ValueError(f"Slug already in use: {meta['slug']}")
    if revision:
        old, _ = read_note(post.read_text())
        if meta["slug"] != old.get("slug", note.stem[11:]):
            raise ValueError("Keep the published slug when editing")
    else:
        meta.setdefault("publishDate", now)
    meta.update(draft=False, lastmod=now)
    dest = staged / post.relative_to(CONTENT)
    dest.parent.mkdir(parents=True, exist_ok=True)
    body = images(note, dest, meta, body)
    dest.write_text(render_note(meta, body))
    cover = meta.get("cover") or {}
    if cover.get("image") == "cover.avif" and not (dest.parent / "cover.avif").is_file():
        if section != "reviews" or not meta.get("sources"):
            raise ValueError("Set cover.image to an attachment, or remove the cover block")
        run("scripts/fetch-cover.py", dest.parent)
    if args.cite and section != "quotes" and "\n## Works Cited" not in body:
        refs = run("scripts/cite-refs.sh", "--bibliography", dest, capture=True)
        if refs.strip():
            with dest.open("a") as out:
                out.write("\n## Works Cited\n\n" + refs)
    return dest, f"{section}/{meta['slug']}/", revision, meta["title"]


def install(note, dest, revision, original, title, push, url):
    post = target(note)
    if digest(post) != revision or note.read_text() != original:
        raise ValueError("The post or draft changed during preparation. Retry.")
    bundle = post.name == "index.md"
    files = []
    if bundle:
        for asset in dest.parent.iterdir():
            path = post.parent / asset.name
            if asset.is_file() and asset != dest and (not path.exists() or asset.name in COVERS):
                if not path.exists() or asset.read_bytes() != path.read_bytes():
                    files.append((asset, path))
    files.append((dest, post))  # Install the page only after its resources are ready.
    head = run("git", "rev-parse", "HEAD", capture=True) if push else None
    backups = {}
    if bundle and not revision:
        post.parent.mkdir()
    try:
        for src, path in files:
            if revision and path.exists() and (path == post or path.name in COVERS):
                backup = dest.parents[2] / ("previous-" + path.name)
                shutil.copy2(path, backup)
                backups[path] = backup
                os.replace(src, path)
            else:
                os.link(src, path)
                backups[path] = None
        if push:
            run("scripts/ship.sh", ("Update: " if revision else "Publish: ") + title)
    except BaseException:
        if push and (run("git", "rev-parse", "HEAD", capture=True) != head or
                     subprocess.run(["git", "diff", "--cached", "--quiet", "--", *backups]).returncode):
            print("Git has staged or committed changes. Draft retained. Inspect git status before retrying.", file=sys.stderr)
            raise
        for path, backup in reversed(backups.items()):
            if backup:
                os.replace(backup, path)
            else:
                path.unlink(missing_ok=True)
        if bundle and not revision and not any(post.parent.iterdir()):
            post.parent.rmdir()
        raise
    archive = NOTES.parent / "Published" / note.parent.name
    archive.mkdir(parents=True, exist_ok=True)
    saved = archive / note.name
    if saved.exists():
        saved = archive / f"{note.stem}-{time.time_ns()}.md"
    if note.read_text() == original:
        note.rename(saved)
        print("Archived", saved)
    else:
        print("Draft changed while shipping. Retained", note)
    # Neovim's site publish mapping consumes this repo-relative path.
    print("  ->", post.relative_to(ROOT))
    if push:
        print("Pushed. Deployment pending.")
        if sys.platform == "darwin":
            base = yaml.safe_load(Path("hugo.yaml").read_text())["baseURL"]
            data = urlencode(dict(vault="Notes", daily="true", mode="append", openmode="silent",
                                  data=f"[Pushed: {title}]({base.rstrip('/')}/{url})"))
            subprocess.run(["open", "obsidian://advanced-uri?" + data], check=False)


def main():
    if sys.argv[1:2] == ["new"]:
        return new(sys.argv[2:])
    if sys.argv[1:2] not in (["preview"], ["publish"], ["edit"]):
        sys.exit("Use scripts/blog --help for commands.")
    action = sys.argv[1]
    parser = argparse.ArgumentParser(prog="site " + action)
    parser.set_defaults(command=action, push=False, cite=False)
    parser.add_argument("path", nargs="?", help="Omit to choose from a list")
    if action in ("publish", "preview"):
        parser.add_argument("--cite", action="store_true", help="Include Works Cited")
    if action == "publish":
        parser.add_argument("--push", action="store_true", help="Confirm changes, commit and push")
    args = parser.parse_args(sys.argv[2:])
    note = choose(args.path, args.command == "edit")
    if args.command == "edit":
        return edit(note)
    for tool in ("hugo", "magick"):
        if not shutil.which(tool):
            raise ValueError(f"Missing {tool}. Check scripts/blog doctor.")
    target(note)
    with tempfile.TemporaryDirectory(dir=ROOT, prefix=".blog-") as tmp:
        staged = Path(tmp) / "content"
        shutil.copytree(CONTENT, staged)
        text = note.read_text()
        dest, url, revision, title = prepare(note, staged, text, args)
        flags = ["--contentDir", staged, "--destination", Path(tmp) / "public", "--noBuildLock"]
        if args.command == "preview":
            return preview(note, staged, args, url, text)
        run("hugo", "--minify", *flags)
        if not (Path(tmp) / "public" / url / "index.html").is_file():
            raise ValueError(f"Hugo did not render /{url}. Check the date and slug.")
        if dest.name == "index.md":
            run(sys.executable, "scripts/checks/image-metadata-lint.py", dest.parent)
        install(note, dest, revision, text, title, args.push, url)


if __name__ == "__main__":
    os.chdir(ROOT)
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(130)
    except (EOFError, ValueError, OSError, yaml.YAMLError, subprocess.CalledProcessError) as exc:
        sys.exit(f"Blog: {exc}")
