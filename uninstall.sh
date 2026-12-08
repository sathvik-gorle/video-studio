#!/usr/bin/env bash
# Video Studio uninstaller. By default it removes only the glue: the `studio` / `vs` PATH links, the wrappers in
# $STUDIO_HOME/bin and the Claude Code plugin registration. Your projects, learnings, prefs, models and venv stay.
#
#   ./uninstall.sh                  remove links, wrappers, plugin registration
#   ./uninstall.sh --all            also remove the venv, voice models, tools (Sculta) and engine/plugin copies
#                                   (everything regenerable); keeps projects/, learnings.md, prefs.json
#   ./uninstall.sh --no-plugin      leave the Claude Code plugin registered
#   ./uninstall.sh --yes            don't ask for confirmation
# Never removed here (shared with other software; commands are printed instead): Homebrew packages, TinyTeX,
# Ollama and its models, Blender, your projects.
set -euo pipefail
STUDIO_HOME="${STUDIO_HOME:-$HOME/VideoStudio}"
ALL=0 PLUGIN=1 YES=0
while [ $# -gt 0 ]; do
  case "$1" in
    --all) ALL=1 ;; --no-plugin) PLUGIN=0 ;; --yes|-y) YES=1 ;;
    -h|--help) sed -n '2,13p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac; shift
done

say() { printf '[uninstall] %s\n' "$*"; }
todo=()
for name in studio vs; do
  for d in "$HOME/.local/bin" /opt/homebrew/bin /usr/local/bin; do
    l="$d/$name"
    if [ -L "$l" ] && [ "$(readlink "$l")" = "$STUDIO_HOME/bin/$name" ]; then todo+=("$l"); fi
  done
  [ -f "$STUDIO_HOME/bin/$name" ] && todo+=("$STUDIO_HOME/bin/$name")
done
[ -f "$STUDIO_HOME/bin/env.sh" ] && todo+=("$STUDIO_HOME/bin/env.sh")
if [ "$ALL" = 1 ]; then
  for p in .venv models tools engine plugin dl manim-test; do [ -e "$STUDIO_HOME/$p" ] && todo+=("$STUDIO_HOME/$p"); done
fi

say "will remove:"
for p in "${todo[@]+"${todo[@]}"}"; do echo "  $p"; done
[ "$PLUGIN" = 1 ] && command -v claude >/dev/null && echo "  Claude Code plugin studio@videostudio and marketplace 'videostudio'"
say "keeps: $STUDIO_HOME/projects, learnings.md, prefs.json, app/ (your work and settings)"
if [ "$YES" = 0 ]; then
  read -r -p "Proceed? [y/N] " a; [[ "$a" =~ ^[Yy] ]] || { say "nothing changed"; exit 0; }
fi

for p in "${todo[@]+"${todo[@]}"}"; do rm -rf -- "$p"; done
if [ "$PLUGIN" = 1 ] && command -v claude >/dev/null; then
  claude plugin uninstall studio@videostudio 2>/dev/null || true
  claude plugin marketplace remove videostudio 2>/dev/null || true
fi
say "done. To remove the rest yourself if nothing else uses it:"
echo "  ollama rm qwen3.8:27b qwen3.5:9b; brew services stop ollama; brew uninstall ollama"
echo "  rm -rf ~/Library/TinyTeX        # LaTeX (or ~/.TinyTeX on Linux)"
echo "  rm -rf ~/.cache/huggingface/hub/models--mlx-community--whisper-large-v3-turbo   # voice-prompt model (~1.5 GB)"
echo "  rm -rf \"$STUDIO_HOME\"           # projects, learnings and prefs too — this deletes your videos"
