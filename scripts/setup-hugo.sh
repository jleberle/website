#!/usr/bin/env bash
# Install only the pinned binary in ignored build resources. No global changes.
set -euo pipefail
cd "$(dirname "$0")/.."
version=$(cat .hugo-version)
[[ "$version" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || exit 1
case "$(uname -s)-$(uname -m)" in
  Darwin-*) platform=darwin-universal ;;
  Linux-x86_64) platform=linux-amd64 ;;
  Linux-aarch64) platform=linux-arm64 ;;
  *) echo "Install Hugo $version manually for this platform." >&2; exit 1 ;;
esac
out="$PWD/resources/hugo-$version"
file="hugo_extended_${version}_$platform.tar.gz"
if [[ "$platform" == darwin-* ]]; then file="${file%.tar.gz}.pkg"; fi
base="https://github.com/gohugoio/hugo/releases/download/v$version"
tmp=$(mktemp -d)
cd "$tmp"
curl -fsSL "$base/hugo_${version}_checksums.txt" -o checksums
awk -v f="$file" '$2 == f' checksums > expected
[[ -s expected ]] || { echo "Missing checksum for $file" >&2; exit 1; }
curl -fsSL "$base/$file" -o "$file"
shasum -a 256 -c expected
if [[ "$file" == *.pkg ]]; then
  pkgutil --expand-full "$file" extracted
  binary=$(find extracted -type f -name hugo -print -quit)
else
  tar -xzf "$file" hugo
  binary=hugo
fi
mkdir -p "$out"
install -m 755 "$binary" "$out/hugo"
cd "$out"
python3 -c 'import shutil,sys; shutil.rmtree(sys.argv[1])' "$tmp"
"$out/hugo" version
