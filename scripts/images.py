"""Shared image preparation for vault notes, book covers and command-line use."""
import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

COVERS = ("cover.avif",)
FORMATS = {".jpg", ".jpeg", ".png", ".webp", ".avif", ".heic", ".tif", ".tiff"}


def convert(src, target, quality):
    """Commit only a clean AVIF. Hugo generates sizes and the sharing JPEG."""
    src = src.resolve(strict=True)
    if src.suffix.lower() not in FORMATS:
        raise ValueError(f"Unsupported image: {src}")
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        output = Path(tmp) / "output.avif"
        if src.suffix.lower() == ".avif":
            shutil.copyfile(src, output)
        else:
            opaque = subprocess.check_output(["magick", src, "-format", "%[opaque]", "info:"], text=True)
            alpha = ["-alpha", "off"] if opaque == "True" else []
            subprocess.run(["magick", src, "-auto-orient", "-resize", "2400x2400>", "-strip",
                            *alpha, "-quality", str(quality), "-define", "heic:speed=2", output], check=True)
        # The encoder can add EXIF after the first strip.
        subprocess.run(["magick", output, "-strip", output], check=True)
        os.replace(output, target)


def attach(bundle, src, *, cover=False, replace=False, quality=50):
    if cover:
        stem = "cover"
        if not replace and any((bundle / name).exists() for name in COVERS):
            raise ValueError("Cover exists. Use --replace-cover to replace it.")
    else:
        stem = re.sub("[^a-z0-9]+", "-", src.stem.lower()).strip("-") or "image"
        base, n = stem, 2
        while stem == "cover" or any(bundle.glob(stem + ".*")):
            stem, n = f"{base}-{n}", n + 1
    convert(src, bundle / (stem + ".avif"), quality)
    return stem + ".avif"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("bundle", type=Path)
    parser.add_argument("--cover", action="store_true")
    parser.add_argument("--replace-cover", action="store_true")
    parser.add_argument("-q", "--quality", type=int, default=50)
    parser.add_argument("files", nargs="+", type=Path)
    args = parser.parse_args()
    if not any((args.bundle / name).is_file() for name in ("index.md", "_index.md")):
        parser.error("Expected a page bundle with index.md or _index.md")
    cover = args.cover or args.replace_cover
    if cover and len(args.files) != 1:
        parser.error("Choose one cover image")
    for src in args.files:
        name = attach(args.bundle, src, cover=cover, replace=args.replace_cover, quality=args.quality)
        print('cover:\n  image: cover.avif\n  alt: ""' if cover else f"![Describe the image]({name})")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        sys.exit(f"Image conversion: {exc}")
