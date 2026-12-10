# JaredEberle.org

Source for [jaredeberle.org](https://jaredeberle.org), the personal and academic site of Jared L. Eberle.

Built with [Hugo](https://gohugo.io). The site began as a PaperMod fork but is now a fully local theme: templates, styles, scripts, and publishing workflow all live in this repo.

## Setup

Install [Hugo](https://gohugo.io/installation/) (extended), Python 3, Git and
[ImageMagick](https://imagemagick.org/), then:

```sh
scripts/doctor.sh
```

That checks this *checkout*: the Hugo version against the deploy's pin, the
Obsidian drafts folder, `WEBSITE_REPO`, and the writing-log merge driver.

## Publishing a post

```sh
scripts/newpost.sh article "Post Title"        # 1. draft, in the Obsidian vault
hugo server                                    # 2. write; preview at localhost:1313
scripts/publish-draft.sh                       # 3. pick the draft, move it into content/
scripts/add-images.sh content/articles/<dir> --cover photo.jpg   # 4. if it needs images
scripts/ship.sh "Publish: Post Title"          # 5. check, commit, push = deploy
```

Images pasted into the draft are converted automatically in step 3, and a
review's cover is fetched from Apple Books. `publish-draft.sh --push` folds
step 5 in.

`add-images.sh` is the whole image pipeline: it strips metadata (GPS included)
and saves AVIF. Hugo makes every responsive size and the social-preview JPEG at
build time.

Pushing *is* deploying (Cloudflare Workers Builds builds from the push), so
`ship.sh` runs `scripts/preflight.sh` first and commits nothing if it fails.
Every failure prints a **Fix:** line. The checks are listed in
[docs/operations.md](docs/operations.md#preflight).

## Reading and sources

```sh
scripts/newsource.sh book "Book Title"       # prefills from Open Library by ISBN
scripts/newsource.sh zotero cramer2005       # prefills from Zotero, offline
scripts/newsource.sh finish --push egan2023  # mark read, ship, and push
```

## Other commands

```sh
scripts/log-writing.sh          # end of a writing session: publish the writing log
scripts/preflight.sh            # run the checks without committing
```

The `site` fish function (in `~/git/dotfiles`) runs any of these from any
directory.

## Repo Layout

| Path | Purpose |
|---|---|
| `content/` | Published site content |
| `content/sources/` | One page per cited work, keyed by citation key; the bibliography, reading ledger, and connection hubs |
| `layouts/` | Hugo templates and shortcodes |
| `assets/` | CSS and JavaScript |
| `scripts/` | Authoring, build, and maintenance helpers |
| `docs/` | Operational and workflow documentation |

Drafts live in the Obsidian vault at `~/Notes/07 Blog/Drafts/` (override:
`WEBSITE_DRAFTS_DIR`), outside the repo, until `scripts/publish-draft.sh` moves
them into `content/`. The Templater templates in `templates/obsidian/` are a
versioned copy of the vault's; `scripts/sync-templates.sh` reconciles them.

## Documentation

| Document | What it covers |
|---|---|
| [docs/workflow.md](docs/workflow.md) | Content model, drafting and publishing, images, front matter, shortcodes, scripts |
| [docs/reading.md](docs/reading.md) | Source and reading-ledger schema, RSS syndication to Micro.blog |
| [docs/writing-log.md](docs/writing-log.md) | The public writing log and how words are counted |
| [docs/operations.md](docs/operations.md) | Deploy, preflight checks, CI, webmentions, Hugo upgrades, CSP |

## Credits

- [PaperMod](https://github.com/adityatelange/hugo-PaperMod) — origin of the vendored Hugo theme base (MIT licensed)
- [Fast Search for Hugo](https://gist.github.com/cmod/5410eae147e4318164258742dd053993) by Craig Mod — fuzzy-match approach adapted into `assets/js/archive-filters.js`'s archive search (MIT licensed)
- [Charter](https://ctan.org/pkg/xcharter) by Matthew Carter (Bitstream), extended as XCharter by Michael Sharpe ([Bitstream Charter Free font license](static/fonts/charter-LICENSE.txt))
- [Fraunces](https://fonts.google.com/specimen/Fraunces) by Undercase Type ([SIL Open Font License](https://openfontlicense.org/))
- [IBM Plex Mono](https://fonts.google.com/specimen/IBM+Plex+Mono) by IBM ([SIL Open Font License](https://openfontlicense.org/))

### No longer in use

- [Solarized](https://ethanschoonover.com/solarized/) by Ethan Schoonover — early palette inspiration; the current palette (`assets/css/site/01-tokens.css`) has since diverged from it entirely

## License

- Content (`content/`, images, and site text) is licensed [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/) — see [LICENSE](LICENSE).
- Code (templates, scripts, CSS, JS, and site configuration) is licensed under the [MIT License](LICENSE-CODE), consistent with the vendored [PaperMod](https://github.com/adityatelange/hugo-PaperMod) base it was forked from — see [LICENSE-CODE](LICENSE-CODE).
- Self-hosted font files under `static/fonts/` retain their own upstream licenses, not this repo's.
