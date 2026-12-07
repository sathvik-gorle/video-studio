# ENV — local toolchain on this Mac

Machine: Apple M5 Pro, 48 GB unified memory, macOS (Darwin 25.6). Installed 2026-12-07, no sudo used.

## Required shell setup
Engine code that shells out to `manim`, `latex`, `dvisvgm` or `ollama` must have this PATH. Source it, or
prepend the same dirs to `env["PATH"]` before you call `subprocess`:

```sh
source ~/VideoStudio/bin/env.sh
# exports: STUDIO_HOME=~/VideoStudio
#          PATH=~/Library/TinyTeX/bin/universal-darwin:~/VideoStudio/.venv/bin:/opt/homebrew/bin:$PATH
#          OLLAMA_HOST=http://127.0.0.1:11434 (only if not already set)
```
Without `~/Library/TinyTeX/bin/universal-darwin` on PATH, Manim's `MathTex`/`Tex` fail with "latex not found".
Plain `Text` and plots work without it.

## Installed
| Component | Version | Path / notes |
|---|---|---|
| ffmpeg | 9.1 | brew (already present) |
| Python venv | 3.12.16 | `~/VideoStudio/.venv` (uv) |
| Manim Community | 0.22.1 | in the venv (`~/VideoStudio/.venv/bin/manim`); manimpango 0.7.1, pycairo 1.29.2 |
| cairo / pango / pkgconf | 1.18.6 / 1.59.0 / 3.0.11 | brew |
| TinyTeX (TeX Live 2026) | TinyTeX-1 v2026.12.04 | `~/Library/TinyTeX` (~495 MB); pdfTeX 1.40.29, dvisvgm 3.6 |
| Blender | 5.3.0 | `/Applications/Blender.app`, CLI wrapper `/opt/homebrew/bin/blender` (`blender --background --version` works) |
| Ollama | 0.40.21 | brew, running as a launchd service (`brew services start ollama`), API `http://127.0.0.1:11434`, log `/opt/homebrew/var/log/ollama.log`. Uses the MLX runner on Apple silicon. |
| kokoro-onnx | 0.6.1 | models in `~/VideoStudio/models` (kokoro-v1.0.onnx, voices-v1.0.bin) |
| playwright | 1.65.3 | + chromium (pre-existing) |
| pymupdf | 2.2 | `import pymupdf` (the old `import fitz` still works but warns) |
| python-pptx / python-docx | 1.0.2 / 1.2.0 | |
| httpx / jsonschema | 0.29.0 / 4.26.0 | |
| beautifulsoup4 / lxml | 4.15.0 / 6.2.1 | |

TeX packages added with `tlmgr install` (on top of TinyTeX-1): standalone preview dvisvgm amsmath
babel-english doublestroke cbfonts-fd ctex everysel fundus-calligra jknapltx mathastext microtype ms physics
rsfs setspace tipa wasy wasysym xcolor xetex relsize ragged2e mathtools amsfonts dvipng.
Add more with `~/Library/TinyTeX/bin/universal-darwin/tlmgr install <pkg>` (no sudo needed).

### Manim verification
`~/VideoStudio/projects/test-env-manim/scene.py` (scene `EnvTest`): `MathTex` with `\sum`, `\frac`,
`\mathbb{R}`, an `aligned` environment with `\int` and `\tfrac`, `TransformMatchingTex`, and `Axes` + a plotted
function. `manim -r 1920,1080 --fps 30 scene.py EnvTest` gives a 1920x1080, 5.5 s MP4. The first LaTeX
compile took about 19 s. Re-renders hit the Tex cache and take about 3 s. I checked the frames by eye and all
glyphs render correctly.

## Local LLMs (Ollama)
I chose these from the ollama.com library as it stood on 2026-12-07:

| Role | Model tag | Download | Quant / runner | Measured generation |
|---|---|---|---|---|
| Strong (script + long JSON) | `qwen3.8:27b` (= `qwen3.8:latest`) | 18 GB, about 21–28 GB resident | MLX, 256K max context | 5.7–18.7 tok/s generation (7 tok/s with another agent's requests in parallel, 18.7 tok/s when quieter); 6-scene spec (about 490 tokens) in 26–110 s |
| Small / fast (cheap steps) | `qwen3.5:9b` | 7.6 GB | nvfp4, MLX | 16.7–24.3 tok/s generation, about 36 s for a 6-scene spec (614–739 tokens) |

Benchmark: a POST to `/api/chat` with `format` set to a JSON Schema (title + scenes[id, narration,
visual{type, heading}]), `think: false`, `temperature 0.4`, `num_ctx 16384` and a prompt for a 6-scene
gradient-descent explainer. Both models returned schema-valid JSON with 6 scenes and decent narration. The
script is `bench.py` in the ENV agent's scratchpad, and its logic is the paragraph above.

Caveats, all measured:
- **Contention.** The measurements ran while other agents were using `qwen3.8:27b` on the same server (the
  MLX scheduler runs 2 requests in parallel), so solo speed should be higher than shown.
- **A second model can starve.** With system RAM tight (Chromium renders, other agents), Ollama did not load
  `qwen3.5:9b` next to the busy 27b. The 9b requests stayed queued until they timed out (15 min). I could only
  measure the 9b on a temporary second server (`OLLAMA_HOST=127.0.0.1:11435 ollama serve`), which I have
  shut down. **Director code should use one model per run, or set `keep_alive: 0` on the 27b before switching.**
- **Put the schema in the prompt too.** Run with only `format: <schema>` and no schema in the prompt, the
  27b emitted `{"title":…,"scenes":[{"id":` and then whitespace until it hit `num_predict`
  (`done_reason: "length"`, invalid JSON). With the schema text also in the system prompt, it returned valid
  JSON 3 out of 3 times, with either `format: <schema>` or `format: "json"`. Always check
  `done_reason == "stop"`, validate with `jsonschema`, and retry on failure.
- **Runaway output.** Separately, one 27b schema-constrained request generated about 28k tokens of repetition and hit
  the 15-min server limit. **Always set `options.num_predict`** (for example 4000–8000 per chunk), use
  client timeouts, and generate long videos chapter by chapter.
- Pass `"think": false` for JSON steps. Both models default to thinking mode.
- Leave `num_ctx` explicit. The server default here was 8192.

## Failed / needs the user
Nothing failed and nothing needs a password. MacTeX was not installed (its pkg needs sudo). TinyTeX replaces
it. If you ever want full TeX Live: `brew install --cask mactex-no-gui` (asks for your password).
