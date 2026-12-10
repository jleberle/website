#!/usr/bin/env bash
# Put images into a post bundle as clean AVIF. This is the only image step:
# Hugo makes every responsive size, and the JPEG for social previews, at build.
#
#   scripts/add-images.sh <bundle> --cover photo.jpg     # -> cover.avif
#   scripts/add-images.sh <bundle> img1.jpg shot.png     # -> img1.avif, shot.avif
#
# Each file is auto-oriented, capped at 2400px on its long edge, stripped of
# all metadata (GPS included) and encoded as AVIF. Stripping happens HERE,
# before commit, because a public repo leaks a photo's GPS on push — long
# before Hugo ever re-encodes it. The second -strip is deliberate: the AVIF
# encoder writes some EXIF back in after the first one.
#
# Prints a paste-ready front-matter block or figure shortcode per image.

set -euo pipefail

MAX_EDGE=2400
QUALITY=50

usage() { echo "Usage: $(basename "$0") <bundle> [--cover] <image> [...]" >&2; exit 1; }

[[ $# -ge 2 ]] || usage
BUNDLE="$1"; shift
COVER=false
[[ "$1" == "--cover" ]] && { COVER=true; shift; }
[[ $# -ge 1 ]] || usage
[[ -f "$BUNDLE/index.md" || -f "$BUNDLE/_index.md" ]] || { echo "Not a page bundle: $BUNDLE" >&2; exit 1; }
$COVER && [[ $# -ne 1 ]] && { echo "--cover takes exactly one image" >&2; exit 1; }

for src in "$@"; do
  [[ -f "$src" ]] || { echo "No such file: $src" >&2; exit 1; }
  if $COVER; then
    stem="cover"
  else
    stem=$(basename "${src%.*}" | tr '[:upper:]' '[:lower:]' | sed -E 's/[^a-z0-9]+/-/g; s/^-+//; s/-+$//')
  fi
  dest="$BUNDLE/$stem.avif"
  [[ -e "$dest" ]] && { echo "Already exists: $dest" >&2; exit 1; }

  case "$(tr '[:upper:]' '[:lower:]' <<<"${src##*.}")" in
    avif)
      # Already AVIF: copy and strip, don't re-encode a lossy file.
      cp "$src" "$dest" ;;
    jpg|jpeg|png|webp|heic|tif|tiff)
      alpha=()
      [[ "$(magick "$src" -format '%[opaque]' info: 2>/dev/null)" == "True" ]] && alpha=(-alpha off)
      magick "$src" -auto-orient -resize "${MAX_EDGE}x${MAX_EDGE}>" -strip "${alpha[@]}" \
        -quality "$QUALITY" -define heic:speed=2 "$dest" ;;
    *) echo "Unsupported image type: $src" >&2; exit 1 ;;
  esac
  magick "$dest" -strip "$dest"
  echo "  $src -> $dest ($(du -k "$dest" | cut -f1)K)" >&2

  if $COVER; then
    cat <<EOF

Front matter (write the alt — it describes the image for screen readers):

cover:
  image: "cover.avif"
  alt: ""
  caption: ""
  hiddenInList: true
  hiddenInSingle: false
  relative: true
EOF
  else
    echo "{{< figure src=\"$stem.avif\" alt=\"\" align=center >}}"
  fi
done
