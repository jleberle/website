<%*
const { execFileSync } = require("child_process");
const path = require("path");
const repo = process.env.WEBSITE_REPO || path.join(require("os").homedir(), "git", "website");
const blog = path.join(repo, "scripts", "blog");
const root = app.vault.adapter.getBasePath();
const note = app.workspace.getActiveFile();
const isDraft = note && /^07 Blog\/Drafts\/(articles|reviews|quotes)\/.+\.md$/.test(note.path);
const choices = isDraft ? ["Preview", "Prepare locally", "Publish and push", "Choose cover", "Edit existing post"] : ["Edit existing post"];
const action = await tp.system.suggester(choices, choices, true, "Website");
if (action === "Choose cover") {
  if (note.path.includes("/quotes/")) throw new Error("Quotes have no cover");
  const files = app.vault.getFiles().filter(f => /^(jpe?g|png|webp|avif)$/i.test(f.extension));
  const image = await tp.system.suggester(files.map(f => f.path), files, true, "Cover");
  const alt = await tp.system.prompt("Describe the cover");
  if (alt) await app.fileManager.processFrontMatter(note, fm => {
    fm.cover = {image: image.path, alt};
  });
} else if (action === "Edit existing post") {
  const fs = require("fs");
  const options = ["articles", "reviews", "quotes"].flatMap(section =>
    fs.readdirSync(path.join(repo, "content", section)).filter(name => /^\d{4}-/.test(name))
      .map(name => section + "/" + name));
  const post = await tp.system.suggester(options, options, true, "Edit post");
  const draft = execFileSync(blog, ["edit", post], {encoding: "utf8"}).trim();
  await app.workspace.openLinkText(path.relative(root, draft), "", true);
} else {
  await app.workspace.activeEditor?.view?.save?.();
  // Terminal owns the live server and the existing interactive ship confirmation.
  const args = [blog, action === "Preview" ? "preview" : "publish", path.join(root, note.path)];
  if (action === "Publish and push") args.push("--push");
  execFileSync("/usr/bin/osascript", ["-", ...args], {input: `
on run argv
  set cmd to ""
  repeat with arg in argv
    set cmd to cmd & quoted form of (contents of arg) & " "
  end repeat
  tell application "Terminal"
    activate
    do script cmd
  end tell
end run`});
}
-%>
