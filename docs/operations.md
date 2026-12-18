# Operations

## Remote and deploy

GitHub (`origin`, `jleberle/website`) is the only remote.

GitHub Actions publishes eligible pushes to `main` to the existing
`jaredeberleorg` Worker. PRs and manual runs only check the site. There are
no automatic branch preview URLs. Use `site preview` locally.

### One-time setup

1. Create a [Cloudflare Workers API token](https://developers.cloudflare.com/workers/ci-cd/external-cicd/github-actions/)
   for the hosting account with Workers Scripts (Edit) and Account Settings (Read).
2. Add `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_API_TOKEN` as GitHub Actions
   repository secrets. Only the Wrangler step receives them.
3. Before pushing the migration, [disconnect Workers Builds](https://developers.cloudflare.com/workers/ci-cd/builds/#disconnecting-builds)
   under Workers & Pages → jaredeberleorg → Settings → Builds → Disconnect.
   Keep the Worker, domains and routes. Check the first **Deploy and notify**
   run and the live site. If deployment fails, fix the credentials and rerun
   failed jobs within the artifact's one-day retention period.

The deploy command pins Wrangler in `.github/workflows/site-checks.yml`.
`wrangler.jsonc` serves `public/` via Workers Assets, including `_headers` and
`_redirects`. Avoid RFC 9530 `Content-Digest` headers because Cloudflare
compresses responses after setting them.

## Preflight

`scripts/preflight.sh` checks only for damage a follow-up commit can't undo.
Every failure blocks, and CI runs the same script.

| Check | Why |
|---|---|
| published drafts | a `draft: true` post in `content/` silently never appears |
| image metadata | EXIF/GPS on an image is public the moment it's pushed |
| `hugo --minify` | a build error means nothing deploys (also catches bad `sources:` keys, research paths and `focalPoint` values) |
| inline script/style | blocked by the CSP, so the feature silently vanishes |
| feed lint | reading-feed `<link>`s must not change — Micro.blog dedupes on them, so a change makes duplicate posts on eberle.blog to delete by hand — and the `Started reading:`/`Finished reading:` prefixes `~/git/micro-theme` parses must stay |

It also rebuilds `data/writing-log.json` (ship.sh commits it with the post) and
prints a note if the Obsidian templates have drifted. Neither blocks.

Each failure prints a **Fix:** line. Keep that rule for any new check: say what
is wrong and what to do, for a writer rather than the check's author.

## GitHub Actions

`.github/workflows/site-checks.yml`, on pushes to `main`, PRs and manual
dispatch:

- **Secret scan** (required check) — full-history Gitleaks.
- **Build, validate, and audit** (required check) — `scripts/preflight.sh`.
  The image cache at `resources/hugo-cache/images` is restored across builds.
  On eligible pushes the job saves the validated `public/` as a one-day artifact.
- **Deploy and notify** runs after both checks pass on pushes to `main`.
  It deploys that artifact, waits for live feeds to match, pings WebSub
  and Micro.blog, sends webmentions and records attempts. Pushes that only
  change README.md, LICENSE, docs or outbound mention state are skipped.

Renaming either required job leaves PRs waiting forever on a check that never
reports.

`.github/workflows/webmentions.yml` fetches received webmentions daily into
`data/webmentions.json`, overwriting it — webmention.io is the source of truth.
To remove a mention, delete it there, then `gh workflow run webmentions.yml`.

Dependabot updates GitHub Actions monthly.

### PUSH_TOKEN

The two bot commits push with the `PUSH_TOKEN` secret: `main` requires status
checks, and `GITHUB_TOKEN` can't bypass that (`GH006`), while an admin-owned
PAT can. To rotate: regenerate a fine-grained token at
<https://github.com/settings/personal-access-tokens> scoped to
`jleberle/website` with Contents: Read and write only, then
`gh secret set PUSH_TOKEN --repo jleberle/website`.

## Feed notifications

Both RSS feeds advertise the Google WebSub hub (`params.websubHub`). After a
push, `scripts/notify-websub.py` waits until Cloudflare serves the newly built
feeds byte-for-byte, then pings the hub and Micro.blog's `/ping`. Best-effort:
it can't block a deploy. The feeds are served `max-age=0, must-revalidate` so
the hub never fetches a stale copy.

```sh
hugo --minify && scripts/notify-websub.py --dry-run public/index.xml public/reading/index.xml
```

Keep `hugo.yaml`'s reading feed limit at 8 or more: Micro.blog polls, and an
item that scrolls out before the next poll is never imported.

## Upgrading Hugo

Bump `.hugo-version` once the matching extended Linux amd64 Debian package
is available on GitHub. CI verifies its checksum before installing it.

`scripts/doctor.sh` flags a local Hugo that differs from the pin.

## Content-Security-Policy

`static/_headers` allows scripts and styles from `'self'` only — no hashes,
nonces or `'unsafe-inline'`. JS goes in `assets/js/` (add it to the bundle list
in `layouts/_partials/extend_head.html`), CSS in `assets/css/`. JSON-LD
`<script type="application/ld+json">` isn't executed and is fine.

Trusted Types are on with `trusted-types 'none'`: any `innerHTML`-style string
write is blocked. Build DOM nodes instead. If a feature ever truly needs HTML
injection, add a narrowly named policy with a real sanitizer, never a
pass-through `default`.

## security.txt

`static/.well-known/security.txt` is plain text (no longer PGP-signed). It
**expires 2027-05-26** — bump the `Expires` line before then.

## Growth limits

Three pages render everything into one document and will eventually want work:

- `/archives/` — revisit at ~100 posts: move the per-entry search text into a
  fetched JSON index and paginate (`connect-src 'self'` already allows it).
- `/sources/` — revisit at ~150 sources: add title/author search (adapt
  `assets/js/archive-filters.js`), with the JSON index from the start.
- `/reading/<year>/` — fine until ~55 books in a year.

## Layout naming

`layouts/` is snake_case except Hugo's render hooks (`_markup/render-link.html`,
`render-image.html`, `render-table.html`): Hugo finds those by exact name, and
renaming one silently disables it.

The theme began as a PaperMod fork (`layouts/`, `assets/css/site/00-license.css`)
and is now fully local; there is no upstream to track.
