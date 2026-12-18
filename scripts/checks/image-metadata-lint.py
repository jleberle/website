#!/usr/bin/env python3
"""Fail when a published raster image still carries EXIF/XMP/IPTC metadata.

scripts/add-images.sh strips this on every image it adds; this catches an
image that reached content/, static/, or assets/ any other way, where EXIF
can carry GPS coordinates, device identifiers, or timestamps.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".avif", ".webp"}


def has_metadata(path: Path) -> bool:
    result = subprocess.run(
        ["identify", "-format", "%[EXIF:*]%[IPTC:*]%[XMP:*]", str(path)],
        capture_output=True, check=True,
    )
    return bool(result.stdout.strip())


def main() -> int:
    # `identify` exists under every ImageMagick major version (v6 apt
    # packages ship it as the primary binary; v7 installs, including this
    # site's local Homebrew one, keep it alongside `magick`), unlike the
    # unified `magick` binary, which Ubuntu's `imagemagick` apt package does
    # not provide — verified against a real CI failure before switching.
    if not shutil.which("identify"):
        print("Error: ImageMagick (identify) not found; required to check image metadata.", file=sys.stderr)
        return 2

    roots = [Path(arg) for arg in sys.argv[1:]] or [Path("assets"), Path("content"), Path("static")]
    images: list[Path] = []
    for root in roots:
        if not root.exists():
            continue
        images.extend(path for path in root.rglob("*") if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES)

    try:
        violations = [path for path in sorted(images) if has_metadata(path)]
    except subprocess.CalledProcessError as exc:
        print(f"Cannot inspect {exc.cmd[-1]}: {exc.stderr.decode(errors='replace')}", file=sys.stderr)
        return 2
    if violations:
        print("Images with embedded EXIF/IPTC/XMP metadata found:")
        for path in violations:
            print(f"  {path}")
        print("Re-add them with scripts/add-images.sh, which strips metadata.")
        return 1

    print(f"Image metadata lint clean ({len(images)} raster files checked)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
