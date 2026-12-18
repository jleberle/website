#!/usr/bin/env bash
# Pre-push gate. Pushing deploys (Cloudflare Workers Builds builds from the
# push), so these are the checks for damage a follow-up commit can't undo:
#
#   1. published drafts   — a draft: true post in content/ silently never shows
#   2. image metadata     — EXIF/GPS on an image is public the moment it's pushed
#   3. hugo build         — a build error means nothing deploys
#   4. inline script/style — blocked by the CSP; the feature silently vanishes
#   5. feed lint          — reading-feed <link>s must not change (Micro.blog
#                           dedupes on them, so a change makes duplicate posts on
#                           eberle.blog) and the Started/Finished prefixes that
#                           ~/git/micro-theme parses must stay
#
# Every failure blocks. CI runs this same script. The writing log is
# regenerated here (not checked) so the refreshed JSON rides along with the
# push, and the Obsidian template drift note is informational only.

source "$(dirname "${BASH_SOURCE[0]}")/env.sh"
set -uo pipefail

REPO_ROOT="$(git rev-parse --show-toplevel)"
cd "$REPO_ROOT" || exit 1

FAILURES=0
step() { printf '\n\033[1m== %s\033[0m\n' "$1"; }
pass() { printf '\033[32m✓ %s\033[0m\n' "$1"; }
# fail "what is wrong" "what to do" [output to show]
fail() {
  [[ -n "${3:-}" ]] && printf '%s\n' "$3" | head -20
  printf '\033[31m✗ %s\033[0m\n   \033[1mFix:\033[0m %s\n' "$1" "$2"
  [[ -n "${GITHUB_ACTIONS:-}" ]] && printf '::error::%s Fix: %s\n' "$1" "$2"
  FAILURES=$((FAILURES + 1))
}
note() { printf '\033[33m⚠ %s\033[0m\n' "$1"; }

case "${1:-}" in
  --help|-h) echo "Usage: scripts/preflight.sh [--strict]"; exit 0 ;;
esac
step "published drafts"
if OUT=$(python3 scripts/checks/draft-lint.py content 2>&1); then pass "$OUT"; else
  fail "A post marked draft: true is in content/, so it will NOT appear on the site." \
       "Remove the draft: true line, or move the post back to your drafts folder." "$OUT"
fi

step "image metadata"
if OUT=$(python3 scripts/checks/image-metadata-lint.py assets content static 2>&1); then pass "$OUT"; else
  fail "Image(s) carry camera metadata, which can include GPS coordinates." \
       "Delete the file and re-add it with scripts/add-images.sh, which strips it." "$OUT"
fi

step "writing log"
# Rebuilt from committed history; exit 3 = a source repo isn't on this
# machine. A failure here never blocks a post.
OUT=$(python3 scripts/writing-log.py --allow-missing 2>&1)
case $? in
  0|3) pass "$OUT" ;;
  *) printf '%s\n' "$OUT"; note "writing log not rebuilt (see above) — not blocking" ;;
esac

step "Obsidian templates"
OUT=$(scripts/sync-templates.sh --check 2>&1)
case $? in
  0|3) pass "$OUT" ;;
  *) printf '%s\n' "$OUT"
     note "Templates differ from the vault — run scripts/sync-templates.sh --from-vault or --to-vault. Not blocking." ;;
esac

step "hugo build"
if OUT=$(hugo --minify 2>&1); then
  WARN_LINES=$(grep '^WARN' <<<"$OUT" || true)
  [[ -n "$WARN_LINES" ]] && printf '%s\n' "$WARN_LINES"
  if [[ -n "$WARN_LINES" && " $* " == *" --strict "* ]]; then
    fail "Hugo emitted warnings." "Resolve the warnings above."
  else
    pass "build passed"
  fi
else
  fail "Hugo could not build the site; nothing would deploy." \
       "The first error names the file and line." "$OUT"
  exit 1
fi

step "inline script/style"
# JSON-LD data blocks aren't executed, so the CSP doesn't apply to them.
OUT=$(grep -rHoE '<script[^>]*>|<style[ >]| style="' public --include='*.html' 2>/dev/null \
  | grep -vE 'src=|application/ld\+json' | cut -d: -f1 | sort -u | head -10)
if [[ -z "$OUT" ]]; then pass "no inline script or style"; else
  fail "Page(s) contain inline <script>/<style>, which the CSP blocks." \
       "Move the JS to assets/js/ or the CSS to assets/css/." "$OUT"
fi

step "feed lint"
if OUT=$(python3 scripts/checks/feed-lint.py public 2>&1); then pass "$OUT"; else
  fail "Something is wrong with the RSS feeds." \
       "Read the message above. Changed reading links create duplicate posts on eberle.blog that must be deleted by hand." "$OUT"
fi

echo
if [[ $FAILURES -gt 0 ]]; then
  printf '\033[31mPreflight failed: %d issue(s). Nothing was pushed.\033[0m\n' "$FAILURES"
  exit 1
fi
printf '\033[32mPreflight passed — safe to push.\033[0m\n'
