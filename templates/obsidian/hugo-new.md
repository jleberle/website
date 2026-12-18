<%*
// Single front door for new website drafts — the Obsidian counterpart to
// `scripts/newpost.sh <article|review|quote>` in the website repo.
//
// This file used to reimplement that script: its own slugify, its own YAML
// field emitters, its own collision loop, kept aligned with the bash by
// comments in both asking the next editor to keep them aligned. Three copies
// of the slug rule existed (here, hugo-draft-from-note.md, and lib.sh), which
// is three chances for a published URL to come out different depending on
// which window the draft was started in.
//
// Now Obsidian does what Obsidian is better at — the suggester and the
// prompts — and the repo script does the generating. `--print-target` gives
// the path (collisions already resolved), `--print` gives the text. Nothing
// about the draft format is decided in this file any more, so it cannot drift
// from the script: there is nothing left here to drift.
//
// Desktop only, by design: this shells out, which Obsidian on iOS cannot do.

const os = require("os");
const path = require("path");
const { execFileSync } = require("child_process");

const REPO = process.env.WEBSITE_REPO || path.join(os.homedir(), "git", "website");
const SCRIPT = path.join(REPO, "scripts", "newpost.sh");
const DRAFTS_PREFIX = "07 Blog/Drafts";

const fail = (message) => {
  new Notice(message, 10000);
  throw new Error(message);
};

if (!require("fs").existsSync(SCRIPT)) {
  fail(`Website repo not found at ${REPO}. Set WEBSITE_REPO or clone it there.`);
}

const KIND_LABELS = ["Article", "Review", "Quote"];
const KIND_VALUES = ["article", "review", "quote"];
const kind = await tp.system.suggester(KIND_LABELS, KIND_VALUES, true, "New website draft — pick a kind");

const titleInput = await tp.system.prompt("Title");
const title = (titleInput || "Untitled").trim() || "Untitled";

// A review's slug names the reviewed work, not the review's own headline —
// the archive publishes "The Rise and Fall of Tucker Carlson" at
// /reviews/zengerle-tucker-carlson/, an author-plus-short-title form that
// keeps the URL stable no matter what the piece ends up being called. Nothing
// can derive that from the title, so ask. The script slugifies whatever comes
// back, so either "zengerle-tucker-carlson" or "Zengerle Tucker Carlson"
// works, and the default shown here is the script's own slug for the title.
let slug = "";
if (kind === "review") {
  const suggested = execFileSync(SCRIPT, [kind, "--batch", "--title", title, "--print-slug"], {
    encoding: "utf8",
    cwd: REPO,
  }).trim();
  slug = (await tp.system.prompt("Slug", suggested)) || suggested;
}

const vocabulary = JSON.parse(require("fs").readFileSync(path.join(REPO, "data/tags.json"), "utf8"));
const selected = [];
while (true) {
  const choices = ["Done", "More metadata…", ...vocabulary.filter(t => !selected.includes(t))];
  const item = await tp.system.suggester(choices, choices, false, "Tags • " + selected.join(", "));
  if (item === "More metadata…") {
    selected.push(null);
    break;
  }
  if (!item || item === "Done") break;
  selected.push(item);
}
const more = selected.includes(null);
const tags = selected.filter(Boolean).join(", ");
const ask = async label => more ? (await tp.system.prompt(label)) || "" : "";
const description = await ask("Description");
const summary = await ask("Summary override");
const series = await ask("Series");
const eras = await ask("Eras, comma-separated");
const sources = await ask("Source keys, comma-separated");
const about = sources ? await ask("About (subset of source keys)") : "";
const externalUrl = kind === "article" ? "" : await ask("External URL");
const cover = kind === "quote" ? "" : await ask("Cover attachment filename or cover.avif for automatic review lookup");
const coverAlt = cover ? await ask("Cover alt text") : "";
const coverCaption = cover ? await ask("Cover caption") : "";

const args = [kind, "--batch", "--title", title];
if (slug) args.push("--slug", slug);
args.push("--description", description);
args.push("--summary", summary);
args.push("--series", series);
args.push("--tags", tags);
args.push("--eras", eras);
args.push("--sources", sources);
args.push("--about", about);
args.push("--url", externalUrl);
if (cover) {
  args.push("--cover-image", cover, "--cover-alt", coverAlt, "--cover-caption", coverCaption);
}

const run = (extra) =>
  execFileSync(SCRIPT, args.concat(extra), { encoding: "utf8", cwd: REPO });

let target, body;
try {
  // Path first: Templater has to place the note before it has anything to put
  // in it. The script resolves collisions against the drafts root, which is
  // this vault, so the answer is the same one the terminal would have given.
  target = run(["--print-target"]).trim();
  body = run(["--print"]);
} catch (error) {
  fail(`newpost.sh failed: ${error.message}`);
}

await tp.file.move(`${DRAFTS_PREFIX}/${target.replace(/\.md$/, "")}`);
tR += body;
-%>
