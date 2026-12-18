#!/usr/bin/env bash
set -eu
source "$(dirname "$0")/env.sh"
exec python3 "$blog_root/scripts/images.py" "$@"
