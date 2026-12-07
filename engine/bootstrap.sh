#!/bin/bash
# Sets up the Video Studio engine in the current environment (Mac, Linux, or a cloud sandbox).
# Safe to re-run. Creates ~/VideoStudio/{bin,models,projects} and a `studio` command.
set -e
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VS="${STUDIO_HOME:-$HOME/VideoStudio}"
mkdir -p "$VS/bin" "$VS/models" "$VS/projects"

if ! command -v ffmpeg >/dev/null 2>&1; then   # the engine needs ffmpeg + ffprobe
  if [ "$(uname -s)" = "Darwin" ] && command -v brew >/dev/null 2>&1; then brew install ffmpeg
  elif command -v apt-get >/dev/null 2>&1 && [ "$(id -u)" = "0" ]; then apt-get update -qq && apt-get install -y -qq ffmpeg
  else echo "[bootstrap] please install ffmpeg (brew install ffmpeg / apt-get install ffmpeg)"; fi
fi

PY=""
if [ -x "$VS/.venv/bin/python" ]; then PY="$VS/.venv/bin/python"
elif [ "$(uname -s)" = "Darwin" ] && command -v uv >/dev/null 2>&1; then uv venv -q --python 3.12 "$VS/.venv" && PY="$VS/.venv/bin/python"
else PY="$(command -v python3)"; fi   # Linux / cloud sandbox: use the system Python (it usually has a browser already)

PKGS="kokoro-onnx soundfile numpy scipy pillow playwright"
if [ "$(uname -s)" = "Darwin" ] && [ "$(uname -m)" = "arm64" ]; then PKGS="$PKGS mlx-whisper sounddevice"; fi
echo "[bootstrap] installing python packages…"
if [ "$PY" = "$VS/.venv/bin/python" ] && command -v uv >/dev/null 2>&1; then uv pip install -q --python "$PY" $PKGS
else "$PY" -m pip install -q $PKGS 2>/dev/null || "$PY" -m pip install -q --break-system-packages $PKGS || true; fi

echo "[bootstrap] checking browser renderer…"
check_browser() { "$PY" - <<'PYEOF'
import os, sys
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    for kw in ({}, {"channel": "chrome"}):
        try:
            b = p.chromium.launch(**kw); b.close(); sys.exit(0)
        except Exception:
            pass
sys.exit(1)
PYEOF
}
if ! check_browser; then
  "$PY" -m playwright install chromium || echo "[bootstrap] could not download a browser; install Google Chrome or run: $PY -m playwright install chromium"
fi

for f in kokoro-v1.0.onnx voices-v1.0.bin; do
  if [ ! -s "$VS/models/$f" ]; then
    echo "[bootstrap] downloading voice model $f…"
    curl -fL --retry 3 -o "$VS/models/$f.part" "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/$f" && mv "$VS/models/$f.part" "$VS/models/$f"
  fi
done

cat > "$VS/bin/studio" <<WRAP
#!/bin/bash
exec "$PY" "$HERE/studio.py" "\$@"
WRAP
chmod +x "$VS/bin/studio"
for d in /opt/homebrew/bin "$HOME/.local/bin" /usr/local/bin; do
  if [ -d "$d" ] && [ -w "$d" ]; then ln -sf "$VS/bin/studio" "$d/studio"; break; fi
done
"$VS/bin/studio" doctor || true
echo "[bootstrap] done. Engine: $VS/bin/studio"
