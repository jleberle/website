#!/usr/bin/env bash
# Backward-compatible entry point, including the interactive draft picker.
exec "$(dirname "$0")/blog" publish "$@"
