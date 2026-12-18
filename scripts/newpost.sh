#!/usr/bin/env bash
# Compatibility entry point used by both Obsidian draft templates.
exec "$(dirname "$0")/blog" new "$@"
