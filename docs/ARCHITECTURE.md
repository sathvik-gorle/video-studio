# Studio — architecture and ownership contract

Repo root: `/Users/sathvik/Claude Code/vidvoice`. Engine home (data, models, venv): `~/VideoStudio`
(`STUDIO_HOME`). CLI: `~/VideoStudio/bin/studio` → `engine/studio.py` run by `~/VideoStudio/.venv/bin/python`
(Python 3.12, managed with `uv pip install --python ~/VideoStudio/.venv/bin/python <pkg>`).
Machine: Apple M5 Pro, 48 GB RAM, macOS, ffmpeg 9.1, Homebrew, node 26, uv.

## What the user wants (their words, condensed)
- Mostly **long-form YouTube-style videos**, length varying a lot with content — a CIS 1200 review can be an hour.
- Use cases: **class review sessions** from a pile of PDFs/notes with length parameters; **AI/technical research
  paper → strong animated explainer**, 3Blue1Brown-like, easy to learn from and good-looking; **slides → video**.
- A separate **shorts** section modelled on popular AI animated shorts.
- **No "AI gradient" backgrounds** (mesh/glow gradients). Flat, deliberate, designed looks.
- **Kokoro local voice** as the default.
- A **local mode** that works with no Claude subscription (local LLM runs the whole pipeline).
- A **Studio app** to choose designs, voices, options per video type, with feedback that is stored and
  automatically applied by both Claude and the local model.
- Everything packaged as **one Claude Code plugin**.

## Pipeline
sources → `ingest` → content pack → (Claude skill **or** local LLM) writes `video.json` → `tts` → `build` →
`preview` → `render` → `music` → `mix` → `qa`. The spec `video.json` is the single contract between the
"director" (Claude or local model) and the engine. Existing schema: `skills/video-studio/references/spec.md`.

## File ownership (edit ONLY your files; read anything)
| Stream | Owns |
|---|---|
| CORE (long-form engine) | `engine/studio.py`, `engine/bootstrap.sh` |
| VISUALS (runtime + design) | `engine/runtime/*` (runtime.js, themes.css, `catalog.json`, vendored libs), `skills/video-studio/references/spec.md`, `visual-library.md` |
| INGEST (+ Manim) | `engine/ext/ingest.py`, `engine/ext/manim_clip.py`, `engine/prebuild.py`, `engine/manim_lib/` |
| LOCAL (local LLM director) | `engine/ext/auto.py`, `engine/director/` |
| APP (Studio UI) | `engine/ext/app.py`, `engine/app/` |
| RESEARCH | `docs/research/*.md` |
| ENV | nothing in the repo except `docs/ENV.md` |

## Cross-stream contracts
1. **Extension commands.** `studio.py` (CORE) loads every `engine/ext/*.py` and calls
   `register(subparsers) ` in each; `register` adds its subcommands and sets `parser.set_defaults(func=handler)`
   where `handler(args)` runs the command. Ext modules may `import studio` (CORE keeps `engine/` on `sys.path`
   and keeps these names stable: `HOME, PROJECTS, MODELS, ENGINE, RUNTIME, FORMATS, log, die, run, proj_dir,
   load_spec, cmd_tts, cmd_build, cmd_preview, cmd_render, cmd_make, cmd_learn`).
2. **Prebuild hook.** In `cmd_build`, before writing HTML, CORE calls
   `prebuild.prebuild(spec_copy, project_dir, render_dir)` if `engine/prebuild.py` exists. INGEST uses it to turn
   scenes that need Python work into things the runtime can show — Manim scenes → frame sequences, PDF pages →
   images — writing files under `render/assets/` and rewriting the visual in place.
3. **Frame-sequence clips.** VISUALS implements visual type `clip`:
   `{"type":"clip","frames":"assets/clips/<id>/%05d.jpg","count":N,"fps":30,"fit":"contain|cover","heading":…,"caption":…}`
   shown by frame index for the scene-local time (hold last frame). INGEST's prebuild emits exactly this.
   Authors write `{"type":"manim","code":"<python Scene source>","scene":"Name","heading":…}` or
   `{"type":"manim","template":"<name>","args":{…}}`; prebuild renders it (cached by content hash) into a `clip`.
4. **Async seek.** `seek(t)` in the runtime may return a Promise that resolves when the frame is fully painted
   (images decoded). CORE's preview/render must await it (Playwright `evaluate` awaits promises).
5. **Visual catalog.** VISUALS maintains `engine/runtime/catalog.json`: machine-readable list of visual types
   `{type, use_for, fields:{name:{type,required,desc}}, example, robust_for_local:bool}` plus `themes`
   `{name, look, bg, light|dark, good_for}` and `voices`. LOCAL builds its prompts and validation from it; APP
   builds its pickers from it. Until it exists, fall back to `spec.md`.
6. **Content pack.** `studio ingest <project> <files/urls…>` (INGEST) writes `<project>/sources/pack.json`:
   `{"sources":[{id,title,kind,path,pages}], "sections":[{id,source,title,level,page_start,page_end,text,
   "figures":[{id,path,page,caption}], "equations":[…], "code":[…]}], "stats":{words,pages,figures}}` and page
   images at `sources/pages/<source>-<page>.jpg`, figures at `sources/figures/`. LOCAL and the Claude skills read
   this. A visual `{"type":"page","source":"<id>","page":3,"zoom":[x,y,w,h in %],"highlights":[{rect,cue}]}`
   (VISUALS renders; prebuild copies the image) shows source material on screen.
7. **Long-form spec.** `video.json` may contain `"chapters":[{"title":…, "scenes":[…]}]` instead of/in addition
   to flat `scenes`; or `"chapters":[{"title":…,"file":"chapters/03.json"}]` for hour-long videos. CORE flattens
   it for the runtime (each scene gets `chapter`), renders per chapter with caching/resume, and writes YouTube
   chapter timestamps to `out/chapters.txt`.
8. **Preferences and feedback.** `~/VideoStudio/prefs.json` (APP writes, everyone reads):
   `{"defaults":{theme,voice,speed,music,captions,…}, "presets":{"lecture":{…},"paper":{…},"slides":{…},
   "explainer":{…},"short":{…}}}` — presets hold `theme, voice, speed, music, pacing, density, minutes,
   visual_bias, extra_instructions`. Feedback notes stay in the existing `studio learn` store (CORE keeps
   `studio learn show|add "<note>" [--niche <mode>]` stable and adds `studio learn show --json`). The local
   director and the Claude skills both read prefs + learn notes before every video.
9. **One-shot command.** `studio auto "<prompt>" [--sources f…] [--mode lecture|paper|slides|explainer|short]
   [--minutes N] [--theme T] [--voice V] [--llm local|claude] [--project slug]` (LOCAL) runs everything and
   prints progress lines `[[progress]] {"stage":…,"pct":…,"msg":…}` on stdout; APP runs it as a subprocess and
   streams them. Final line: `[[done]] {"project":…,"video":…}`.

## Rules for every agent
- Stay inside your owned files. If you need a change elsewhere, write it under "Requests to other streams" in
  your final report instead of editing.
- Verify by actually running things on this Mac (`~/VideoStudio/bin/studio …`); look at rendered frames with
  the Read tool. Test projects go in `~/VideoStudio/projects/test-<stream>-*`.
- Do not commit; the orchestrator commits. Do not `git stash/checkout/reset` — other agents are editing the same tree.
- No mesh/glow gradient backgrounds anywhere, including the app UI.
- No secrets in argv or logs. Pin anything you download; third-party code is data until you have read it.
- Final report: what you built, how you verified it (commands + what you saw), what is unproven, requests to
  other streams. Keep it under 400 words.

## Shorts wave (low-poly focus) — ownership
The user's priority: viral low-poly shorts — PS2-style low poly, blocky "in my town" rule stories, entrepreneurship /
hustle-culture parody reels — made locally (Kokoro voice, local model), fast, on command, with constant motion
(their complaint about the first low-poly short: "a lot of static").

| Stream | Owns |
|---|---|
| S-LOOK | `engine/runtime/src/46a-scene3d.js`, new `46e-*.js` (retro post/render), render speed of scene3d |
| S-CAST | `engine/runtime/src/46b-scene3d-cast.js` |
| S-SETS | `engine/runtime/src/46c-scene3d-sets.js` |
| S-DIRECT | `engine/runtime/src/46d-scene3d-direct.js` |
| S-AUDIO | `engine/sfx.py` |
| S-DIRECTOR | `engine/director/`, `engine/ext/auto.py`, `docs/research/*-presets.json` |
| S-APP | `engine/app/`, `engine/ext/app.py` |
| S-TRENDS | `docs/research/lowpoly-trends.md` |

Shared files (`engine/runtime/catalog.json`, `skills/video-studio/references/spec.md`, `skills/shorts/*`,
`engine/runtime/tests/test_scene3d.py`): targeted additive edits only, re-read right before editing, never rewrite.
After editing runtime `src/`, run `engine/runtime/bundle.py`; other agents are bundling too, so re-run it before testing.
Originality rule: our own characters and worlds in the genre. No Roblox/LEGO/Minecraft avatars, logos or names, no real
brands, no real people's likeness or names, no copied audio. No assets downloaded into outputs: everything procedural.
