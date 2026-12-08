---
name: studio-local
description: Run and troubleshoot Video Studio fully locally, with no Claude needed - `studio auto` with a local Ollama model as director, choosing and pulling models (`studio models`), speed expectations, the Studio web app, and fixing a broken install (`studio doctor`, ffmpeg, Chromium, Kokoro, LaTeX, Manim, Ollama). Use when the user asks for offline or local mode, wants to make videos without a Claude subscription, mentions Ollama or a local LLM, asks why a render is slow or failing, or asks to check or repair the setup.
---

# Local mode and troubleshooting

## 1. Fully local, one command

```sh
studio auto "<prompt>" [--sources <files…>] [--mode lecture|paper|slides|explainer|short] [--minutes N] --llm local
```

- **What runs:** pack → brief → digest → plan → outline → script → verify → visuals → spec → tts → balance → preview → make. It prints `[[progress]] {"stage", "pct", "msg"}` lines and ends with `[[done]] {"project", "video"}`.
- **Learned notes and presets apply automatically.**
- **Useful flags:**

  | Flag | Effect |
  |---|---|
  | `--project <name>` | choose the folder name |
  | `--seconds N` | length for shorts |
  | `--style <preset-id>` | short style (`mathshort`, `duo`, `inkstory`, `met-me`, `ps2-cutscene` or a low-poly preset such as `town-rule-story`; `--mode short` needs one. Retired styles stop with the replacement's name) |
  | `--depth overview\|standard\|deep` | how far to go |
  | `--pace calm\|steady\|lively\|fast` | pacing |
  | `--theme`, `--voice`, `--speed`, `--music` | look and sound |
  | `--instructions "<text>"` | free-text extras |
  | `--research auto\|on\|off` | web research for no-source modes |
  | `--dry-run` | stop after writing `video.json` |
  | `--no-render` | stop after preview |
  | `--from <stage>` | resume from a stage (e.g. `--from visuals` after editing the script) |

- **The comedy shorts' human seed is the prompt itself:** `studio auto "my dorm laundry only works at 3am" --mode short --style town-rule-story --llm local`.
- **`--llm`:** `local` (Ollama), `claude` (headless `claude -p`; needs a login), `openai` (any OpenAI-compatible server set in `prefs.json` `llm.openai_base`), or `auto` (the default: Claude if logged in, else Ollama, else OpenAI-compatible).
- **The `vs` launcher** picks for you: `vs "<prompt>"` uses Claude Code with these skills when `claude` is logged in, otherwise `studio auto --llm local`. `vs --local "<prompt>"` forces local.
- **The Studio app:** `studio app` (it serves on 127.0.0.1, port 8765 or the next free one) lets the user pick designs, voices and per-mode presets, start jobs and leave feedback. Both directors read what it saves.

## 2. Models

- `studio models` (same as `studio models list`) shows the Ollama status, the installed models, the role mapping and the recommendations for this machine's RAM.
- `studio models pull [name]` downloads a model.
- `studio models use <strong> [<fast>]` sets the strong and fast roles in `prefs.json`.
- **Defaults on a 48 GB Mac:**
  - `qwen3.8:27b` (strong; 18 GB download, about 21–28 GB resident);
  - `qwen3.5:9b` (fast; 7.6 GB).
  - Smaller Macs: use the 9B for both roles.
- **One model per run is faster.** Loading two at once can starve memory, so the director keeps one loaded.

## 3. What to expect (M5 Pro, measured, other jobs running)

| Stage | Time |
|---|---|
| LLM generation | 6–19 tokens/s on the 27B; 17–24 tokens/s on the 9B |
| A local 45-s short | about 25 min wall time, almost all of it LLM (a known stall when the model switches; fixes are in progress) |
| A local 10-min lecture | expect an hour or more of LLM time |
| Engine, per hour of video | TTS ~3–4 min, render ~3–6 min, mix ~2 min, music ~1 min |
| Manim clips | seconds each; the first LaTeX compile ~20 s |

Tip: quit the Ollama model after directing (`ollama stop <model>`) to free memory before long renders.

## 4. Troubleshooting

Start with `studio doctor`. Every line should be ✓. The `/studio-doctor` command runs the full check.

| Symptom | Fix |
|---|---|
| `studio: command not found` | `~/VideoStudio/bin/studio …`, or re-run `install.sh` from the repo (it links `studio` and `vs` onto PATH) |
| ffmpeg ✗ | `brew install ffmpeg` |
| browser renderer ✗ | `~/VideoStudio/.venv/bin/python -m playwright install chromium` |
| kokoro voice model ✗ | re-run `install.sh` (downloads ~354 MB to `~/VideoStudio/models`) |
| Manim `MathTex` fails with "latex not found" | `source ~/VideoStudio/bin/env.sh` (puts TinyTeX on PATH); a missing TeX package → `~/Library/TinyTeX/bin/*/tlmgr install <pkg>` |
| A Manim scene shows a fallback | read `<project>/logs/manim/<scene>.log`; failures are cached, so retry with `STUDIO_MANIM_RETRY=1 studio make <project>` |
| A `model3d` scene shows a statement | `logs/models/<scene>.log`; Sculta missing → re-run `install.sh` |
| An `html` animation is static | its `js` runs only after the user runs `studio trust <project>` (their decision) |
| "Ollama is not running" | `brew services start ollama` (or open the Ollama app); then `studio models` |
| "no LLM available" | start Ollama and pull a model, or log in to Claude Code (`claude`, then `/login`) |
| The local director stalls for minutes | memory pressure: close Chrome-heavy apps, use one model for both roles (`studio models use qwen3.5:9b qwen3.5:9b`), retry with `--from <stage>` |
| A render is slow or the laptop is hot | `--low-power` on `tts`, `render` and `make`; `--workers N` on `render` and `make` |
| The disk is filling up | `studio clean --dry-run`, then `studio clean --older-than 30d` (finals, specs and sources are never deleted) |
| `studio status <project>` shows every chapter stale | the runtime changed after an engine update; `studio make` re-renders, and narration stays cached |
