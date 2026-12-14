#!/usr/bin/env bash
# Run the same Windows build used by the installed launcher.
set -eu
here="$(cd "$(dirname "$0")" && pwd)"
exec python -I "$here/build_game.py" "$@"
