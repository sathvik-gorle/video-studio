#!/usr/bin/env bash
# Video Studio installer — idempotent: re-running it only adds what is missing and changes nothing that works.
# macOS (Apple silicon or Intel) first; Linux best-effort. Never uses sudo; never pipes a remote script to a shell.
#
#   ./install.sh                 everything (engine, voice, renderer, LaTeX, Manim, 3D, local LLMs, Claude plugin)
#   ./install.sh --no-models     skip the local LLM downloads (~26 GB); Claude-directed mode still works
#   ./install.sh --heavy         also install Blender (macOS: brew cask, ~1 GB)
#   ./install.sh --copy          copy engine + plugin into $STUDIO_HOME instead of running from this folder
#   ./install.sh --no-plugin     don't register the Claude Code plugin
#   ./install.sh --no-link       don't put `studio` / `vs` on PATH
#   ./install.sh --only venv,wrappers   run only some steps (system venv browser voice tex sculta ollama blender
#                                       wrappers plugin doctor)
#   ./install.sh --dry-run       print what would happen
# STUDIO_HOME (default ~/VideoStudio) holds the venv, models, projects and the `studio` / `vs` wrappers.
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
STUDIO_HOME="${STUDIO_HOME:-$HOME/VideoStudio}"
HEAVY=0 MODELS=1 COPY=0 PLUGIN=1 LINK=1 DRY=0 ONLY=""
while [ $# -gt 0 ]; do
  case "$1" in
    --heavy) HEAVY=1 ;;
    --no-models) MODELS=0 ;;
    --copy) COPY=1 ;;
    --no-plugin) PLUGIN=0 ;;
    --no-link) LINK=0 ;;
    --only) ONLY=",$2,"; shift ;;
    --dry-run) DRY=1 ;;
    -h|--help) sed -n '2,15p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "unknown option: $1 (see --help)" >&2; exit 2 ;;
  esac
  shift
done

# ---- pins --------------------------------------------------------------------------------------------------------
PY_VERSION=3.12
KOKORO_URL=https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0
KOKORO_ONNX_SHA=7d5df8ecf7d4b1878015a32686053fd0eebe2bc377234608764cc0ef3636a6c5   # kokoro-v1.0.onnx, 325,532,387 B
KOKORO_VOICES_SHA=bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d # voices-v1.0.bin, 28,214,398 B
TINYTEX_TAG=v2026.12.04
TINYTEX_SHA_darwin=e2e921e6f5af4a49ff326c7082f82657228dda3fe6294187ee0177b88824b268
TINYTEX_SHA_linux_x86_64=13d4d59352f1a16c93bc982ac5c6d23f4b6b8f3c9b3f6399d7a75f28c0ead03f
TINYTEX_SHA_linux_arm64=ab5174fd70b58286c20861129026f9de0943fdc04705b6db9d18018e4e7e313a
# (docs/ENV.md also lists "ms": it no longer exists as a separate package in TeX Live 2026, so it is left out)
TEX_PKGS="standalone preview dvisvgm amsmath babel-english doublestroke cbfonts-fd ctex everysel fundus-calligra
jknapltx mathastext microtype physics rsfs setspace tipa wasy wasysym xcolor xetex relsize ragged2e mathtools
amsfonts dvipng"
SCULTA_VERSION=0.4.6
OLLAMA_MODELS="qwen3.8:27b qwen3.5:9b"     # strong (~18 GB) + fast (~7.6 GB)

OS="$(uname -s)" ARCH="$(uname -m)"
say()  { printf '\033[1m[install]\033[0m %s\n' "$*"; }
ok()   { printf '  ✓ %s\n' "$*"; }
warn() { printf '  ! %s\n' "$*" >&2; }
run()  { if [ "$DRY" = 1 ]; then echo "  (dry-run) $*"; else "$@"; fi; }
want() { [ -z "$ONLY" ] || [[ "$ONLY" == *",$1,"* ]]; }
sha256() { if command -v shasum >/dev/null; then shasum -a 256 "$1" | cut -d' ' -f1; else sha256sum "$1" | cut -d' ' -f1; fi; }
fetch() {  # fetch <url> <dest> <sha256> <human size>: download to .part, verify, move. Skips if dest verifies.
  local url="$1" dest="$2" sum="$3" size="$4"
  if [ -s "$dest" ] && [ "$(sha256 "$dest")" = "$sum" ]; then ok "$(basename "$dest") present (verified)"; return; fi
  say "downloading $(basename "$dest") ($size) from $url"
  [ "$DRY" = 1 ] && { echo "  (dry-run) curl -fL $url"; return; }
  curl -fL --retry 3 --proto '=https' -o "$dest.part" "$url"
  if [ "$(sha256 "$dest.part")" != "$sum" ]; then rm -f "$dest.part"; echo "checksum mismatch for $url — refusing" >&2; exit 1; fi
  mv "$dest.part" "$dest"; ok "$(basename "$dest") verified"
}

[ "$(id -u)" = 0 ] && { echo "Don't run this as root; it installs into your home folder and never needs sudo." >&2; exit 1; }

# Where the engine and the plugin live: this folder, or copies under STUDIO_HOME (--copy).
if [ "$COPY" = 1 ]; then ENGINE="$STUDIO_HOME/engine"; PLUGIN_DIR="$STUDIO_HOME/plugin"; else ENGINE="$REPO/engine"; PLUGIN_DIR="$REPO"; fi
VENV="$STUDIO_HOME/.venv" PY="$STUDIO_HOME/.venv/bin/python"
say "STUDIO_HOME=$STUDIO_HOME  engine=$ENGINE  ($OS/$ARCH)"
run mkdir -p "$STUDIO_HOME/bin" "$STUDIO_HOME/models" "$STUDIO_HOME/projects" "$STUDIO_HOME/tools"

# ---- 1. system packages ------------------------------------------------------------------------------------------
if want system; then
  say "system packages"
  if [ "$OS" = Darwin ]; then
    command -v brew >/dev/null || { echo "Homebrew is required: see https://brew.sh (install it yourself, then re-run)." >&2; exit 1; }
    for f in ffmpeg cairo pango pkgconf node uv; do
      if brew list --versions "$f" >/dev/null 2>&1 || { [ "$f" = node ] && command -v node >/dev/null; } || { [ "$f" = uv ] && command -v uv >/dev/null; }; then ok "$f"
      else say "brew install $f"; HOMEBREW_NO_INSTALL_UPGRADE=1 run brew install "$f"; fi
    done
  else
    miss=""
    for c in ffmpeg node npm uv pkg-config curl xz; do command -v "$c" >/dev/null || miss="$miss $c"; done
    [ -n "$miss" ] && warn "missing:$miss — install them with your package manager, e.g. (Debian/Ubuntu, as admin):
      apt-get install -y ffmpeg nodejs npm pkg-config libcairo2-dev libpango1.0-dev xz-utils curl
    and uv from https://docs.astral.sh/uv/ (download the release, don't pipe it to a shell). Then re-run."
    [ -z "$miss" ] && ok "ffmpeg node uv pkg-config"
  fi
fi

# ---- 2. engine copy (--copy) -------------------------------------------------------------------------------------
if [ "$COPY" = 1 ] && want wrappers; then
  say "copying engine and plugin into $STUDIO_HOME"
  run mkdir -p "$ENGINE" "$PLUGIN_DIR"
  run rsync -a --delete --exclude '__pycache__' --exclude '*.pyc' "$REPO/engine/" "$ENGINE/"
  for d in .claude-plugin skills commands bin docs; do run rsync -a --delete --exclude '__pycache__' "$REPO/$d/" "$PLUGIN_DIR/$d/"; done
  for f in README.md requirements.lock; do [ -f "$REPO/$f" ] && run cp "$REPO/$f" "$PLUGIN_DIR/$f"; done
fi

# ---- 3. Python venv ----------------------------------------------------------------------------------------------
if want venv; then
  say "Python $PY_VERSION venv ($VENV)"
  command -v uv >/dev/null || { echo "uv is required (brew install uv)" >&2; exit 1; }
  if [ -x "$PY" ]; then ok "venv exists ($("$PY" --version 2>&1))"
  else run uv venv -q --python "$PY_VERSION" "$VENV"; fi
  if [ "$DRY" = 1 ]; then echo "  (dry-run) uv pip install -r requirements.lock"
  else
    plan="$(uv pip install --dry-run --python "$PY" -r "$REPO/requirements.lock" 2>&1 | tail -1)"
    if [[ "$plan" == *"no changes"* ]]; then ok "Python packages match requirements.lock"
    else
      say "installing pinned Python packages (first install ≈ 1.7 GB: torch, manim, onnxruntime, playwright, mlx…)"
      uv pip install -q --python "$PY" -r "$REPO/requirements.lock"; ok "Python packages installed"
    fi
  fi
fi

# ---- 4. Chromium for the renderer --------------------------------------------------------------------------------
if want browser; then
  say "browser renderer"
  if [ -x "$PY" ] && "$PY" - <<'PYEOF' 2>/dev/null
import sys
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    for kw in ({}, {"channel": "chrome"}):
        try:
            b = p.chromium.launch(**kw); b.close(); sys.exit(0)
        except Exception:
            pass
sys.exit(1)
PYEOF
  then ok "Chromium launches"
  else say "downloading Chromium for Playwright (~150 MB)"; run "$PY" -m playwright install chromium; fi
fi

# ---- 5. Kokoro voice models --------------------------------------------------------------------------------------
if want voice; then
  say "Kokoro voice (354 MB total)"
  fetch "$KOKORO_URL/kokoro-v1.0.onnx" "$STUDIO_HOME/models/kokoro-v1.0.onnx" "$KOKORO_ONNX_SHA" "325 MB"
  fetch "$KOKORO_URL/voices-v1.0.bin" "$STUDIO_HOME/models/voices-v1.0.bin" "$KOKORO_VOICES_SHA" "28 MB"
fi

# ---- 6. TinyTeX + LaTeX packages (Manim MathTex) -----------------------------------------------------------------
if want tex; then
  say "LaTeX (TinyTeX $TINYTEX_TAG)"
  if [ "$OS" = Darwin ]; then TT="$HOME/Library/TinyTeX"; asset="TinyTeX-1-darwin-$TINYTEX_TAG.tar.xz"; tsum="$TINYTEX_SHA_darwin"; tsize="67 MB"
  else TT="$HOME/.TinyTeX"
    case "$ARCH" in aarch64|arm64) asset="TinyTeX-1-linux-arm64-$TINYTEX_TAG.tar.xz"; tsum="$TINYTEX_SHA_linux_arm64"; tsize="53 MB";;
                    *) asset="TinyTeX-1-linux-x86_64-$TINYTEX_TAG.tar.xz"; tsum="$TINYTEX_SHA_linux_x86_64"; tsize="54 MB";; esac
  fi
  TLMGR="$(ls "$TT"/bin/*/tlmgr 2>/dev/null | head -1 || true)"
  if [ -n "$TLMGR" ]; then ok "TinyTeX at $TT"
  elif command -v latex >/dev/null && command -v dvisvgm >/dev/null; then ok "a system TeX is on PATH ($(command -v latex)); skipping TinyTeX"
  else
    run mkdir -p "$STUDIO_HOME/dl"
    fetch "https://github.com/rstudio/tinytex-releases/releases/download/$TINYTEX_TAG/$asset" "$STUDIO_HOME/dl/$asset" "$tsum" "$tsize"
    say "unpacking TinyTeX into $TT (~500 MB on disk)"
    run mkdir -p "$(dirname "$TT")"
    run tar -xJf "$STUDIO_HOME/dl/$asset" -C "$(dirname "$TT")"
    [ "$OS" != Darwin ] && [ -d "$(dirname "$TT")/TinyTeX" ] && run mv "$(dirname "$TT")/TinyTeX" "$TT"
    TLMGR="$(ls "$TT"/bin/*/tlmgr 2>/dev/null | head -1 || true)"
  fi
  if [ -n "$TLMGR" ]; then
    have="$("$TLMGR" info --only-installed --data name 2>/dev/null | tr '\n' ' ')"
    need=""; for p in $TEX_PKGS; do [[ " $have " == *" $p "* ]] || need="$need $p"; done
    if [ -n "$need" ]; then say "tlmgr install$need"; run "$TLMGR" install $need; else ok "LaTeX packages for Manim present"; fi
  fi
fi

# ---- 7. Sculta (model3d), pinned, install scripts disabled -------------------------------------------------------
if want sculta; then
  say "Sculta $SCULTA_VERSION (3D models; external GPL tool, called, never vendored)"
  SC="$STUDIO_HOME/tools/sculta"; pj="$SC/node_modules/sculta-3d/package.json"
  cur="$( [ -f "$pj" ] && node -e "console.log(require('$pj').version)" 2>/dev/null || true)"
  if [ "$cur" = "$SCULTA_VERSION" ]; then ok "sculta-3d $cur"
  elif command -v npm >/dev/null; then
    run mkdir -p "$SC"
    [ -f "$SC/package.json" ] || { [ "$DRY" = 1 ] || echo '{"name":"studio-sculta","private":true}' > "$SC/package.json"; }
    run npm install --prefix "$SC" --ignore-scripts --no-audit --no-fund --save-exact "sculta-3d@$SCULTA_VERSION"
  else warn "npm not found; model3d scenes will fall back to text"; fi
fi

# ---- 8. Ollama + local models ------------------------------------------------------------------------------------
if want ollama && [ "$MODELS" = 1 ]; then
  say "Ollama (local director)"
  if ! command -v ollama >/dev/null; then
    if [ "$OS" = Darwin ]; then HOMEBREW_NO_INSTALL_UPGRADE=1 run brew install ollama
    else warn "install Ollama from https://ollama.com/download (download the package; don't pipe the script to sh), then re-run"; fi
  else ok "ollama $(ollama --version 2>/dev/null | awk '{print $NF}')"; fi
  if command -v ollama >/dev/null; then
    if ! curl -fs --max-time 3 "${OLLAMA_HOST:-http://127.0.0.1:11434}/api/version" >/dev/null 2>&1; then
      if [ "$OS" = Darwin ]; then say "starting Ollama as a login service (brew services start ollama)"; run brew services start ollama; sleep 3
      else warn "start the Ollama server (ollama serve) and re-run to pull models"; fi
    fi
    have="$(ollama list 2>/dev/null | awk 'NR>1{print $1}' | tr '\n' ' ')"
    for m in $OLLAMA_MODELS; do
      if [[ " $have " == *" $m "* ]]; then ok "$m"
      else
        case "$m" in qwen3.8:27b) sz="18 GB";; qwen3.5:9b) sz="7.6 GB";; *) sz="?";; esac
        say "ollama pull $m ($sz)"; run ollama pull "$m" || warn "pull failed for $m; later: studio models pull $m"
      fi
    done
  fi
elif want ollama; then say "skipping local LLMs (--no-models); later: ./install.sh --only ollama"; fi

# ---- 9. Blender (--heavy) ----------------------------------------------------------------------------------------
if want blender && [ "$HEAVY" = 1 ]; then
  say "Blender (heavy)"
  if command -v blender >/dev/null || [ -d /Applications/Blender.app ]; then ok "Blender present"
  elif [ "$OS" = Darwin ]; then say "brew install --cask blender (~1 GB)"; HOMEBREW_NO_INSTALL_UPGRADE=1 run brew install --cask blender
  else warn "install Blender from https://www.blender.org/download/ (or your package manager)"; fi
fi

# ---- 10. wrappers + PATH -----------------------------------------------------------------------------------------
write_if_changed() {  # write_if_changed <file> <mode>  (content on stdin)
  local f="$1" tmp; tmp="$(mktemp)"; cat > "$tmp"
  if [ -f "$f" ] && cmp -s "$tmp" "$f"; then rm -f "$tmp"; ok "$(basename "$f") unchanged"; return; fi
  if [ "$DRY" = 1 ]; then echo "  (dry-run) write $f"; rm -f "$tmp"; return; fi
  mv "$tmp" "$f"; chmod "$2" "$f"; ok "wrote $f"
}
if want wrappers; then
  say "wrappers in $STUDIO_HOME/bin"
  write_if_changed "$STUDIO_HOME/bin/env.sh" 644 <<EOF
# Source this before running manim / studio by hand:  source $STUDIO_HOME/bin/env.sh   (written by install.sh)
export STUDIO_HOME="$STUDIO_HOME"
export PATH="$STUDIO_HOME/.venv/bin:/opt/homebrew/bin:\$PATH"
for _d in "\$HOME/Library/TinyTeX/bin/universal-darwin" "\$HOME/.TinyTeX/bin/x86_64-linux" "\$HOME/.TinyTeX/bin/aarch64-linux"; do
  if [ -d "\$_d" ]; then PATH="\$_d:\$PATH"; fi
done
unset _d
export OLLAMA_HOST="\${OLLAMA_HOST:-http://127.0.0.1:11434}"
if [ -z "\${STUDIO_SCULTA:-}" ] && [ -d "$STUDIO_HOME/tools/sculta/node_modules/sculta-3d" ]; then
  export STUDIO_SCULTA="$STUDIO_HOME/tools/sculta/node_modules/sculta-3d"
fi
EOF
  write_if_changed "$STUDIO_HOME/bin/studio" 755 <<EOF
#!/bin/bash
[ -f "$STUDIO_HOME/bin/env.sh" ] && . "$STUDIO_HOME/bin/env.sh"
exec "$PY" "$ENGINE/studio.py" "\$@"
EOF
  if [ "$COPY" = 1 ]; then VS_REAL="$PLUGIN_DIR/bin/vs"; else VS_REAL="$REPO/bin/vs"; fi
  write_if_changed "$STUDIO_HOME/bin/vs" 755 <<EOF
#!/bin/bash
export STUDIO_HOME="$STUDIO_HOME"
exec "$VS_REAL" "\$@"
EOF
  if [ "$LINK" = 1 ]; then
    for name in studio vs; do
      target="$STUDIO_HOME/bin/$name"; cur="$(command -v "$name" 2>/dev/null || true)"
      if [ -n "$cur" ] && [ "$(readlink "$cur" 2>/dev/null || echo "$cur")" = "$target" ]; then ok "$name on PATH ($cur)"; continue; fi
      if [ -n "$cur" ]; then warn "'$name' already exists at $cur and is not this install's; leaving it (run $target directly)"; continue; fi
      linked=0
      # put it next to an existing studio link if there is one, else in the first writable PATH dir
      sdir="$(dirname "$(command -v studio 2>/dev/null || echo /nonexistent/x)")"
      for d in "$sdir" "$HOME/.local/bin" /opt/homebrew/bin /usr/local/bin; do
        if [ -d "$d" ] && [ -w "$d" ] && [[ ":$PATH:" == *":$d:"* ]] && [ ! -e "$d/$name" ]; then
          run ln -s "$target" "$d/$name"; ok "linked $d/$name → $target"; linked=1; break; fi
      done
      [ "$linked" = 1 ] || warn "no writable PATH dir for $name; add $STUDIO_HOME/bin to PATH"
    done
  fi
fi

# ---- 11. Claude Code plugin --------------------------------------------------------------------------------------
if want plugin && [ "$PLUGIN" = 1 ]; then
  say "Claude Code plugin (studio@videostudio, loads in place from $PLUGIN_DIR)"
  if command -v claude >/dev/null; then
    if claude plugin list 2>/dev/null | grep -q 'studio@videostudio'; then ok "plugin installed"
    else
      run claude plugin marketplace add "$PLUGIN_DIR" || warn "marketplace add failed"
      run claude plugin install studio@videostudio || warn "plugin install failed"
    fi
  else
    warn "claude CLI not found. After installing Claude Code, run:
      claude plugin marketplace add \"$PLUGIN_DIR\"
      claude plugin install studio@videostudio"
  fi
fi

# ---- 12. check -------------------------------------------------------------------------------------------------
if want doctor && [ "$DRY" = 0 ]; then
  say "studio doctor"
  "$STUDIO_HOME/bin/studio" doctor || warn "doctor reported problems (see above)"
fi
say "done. Try:  vs \"explain how binary search works\"   or   studio app"
