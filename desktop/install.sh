#!/usr/bin/env bash
# Builds Video Studio.app and copies it to ~/Applications (created if needed). Asks nothing, never uses sudo.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEST="$HOME/Applications"
"$HERE/build.sh"
mkdir -p "$DEST"
if pgrep -f "$DEST/Video Studio.app/Contents/MacOS/VideoStudio" >/dev/null; then
  echo "install: Video Studio is running from $DEST; quit it first, then re-run." >&2; exit 1
fi
rm -rf "$DEST/Video Studio.app"
ditto "$HERE/build/Video Studio.app" "$DEST/Video Studio.app"
echo "installed: ~/Applications/Video Studio.app  (open it from Finder, Spotlight or: open \"$DEST/Video Studio.app\")"
