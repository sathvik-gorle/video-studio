# Video Studio: usage reference

Every command below matches `studio -h` and `studio <command> -h` as of 2026-12-07. Those help texts are the source of truth.

## Contents

1. Pieces and where things live
2. Three ways to drive it
3. The `studio` CLI
4. A project folder
5. Preferences, learning and feedback
6. Trust and safety
7. Environment variables
8. Installer and plugin management
9. Typical recipes

---

## 1. Pieces and where things live

| Piece | Where |
|---|---|
| Engine (Python + HTML runtime) | `engine/` in this repo (or `~/VideoStudio/engine` with `install.sh --copy`) |
| Data home (`STUDIO_HOME`) | `~/VideoStudio`: `.venv/`, `models/`, `projects/`, `tools/`, `learnings.md`, `prefs.json`, `bin/` |
| CLI | `~/VideoStudio/bin/studio`, linked onto PATH as `studio` |
| Launcher | `~/VideoStudio/bin/vs`, linked as `vs` |
| Claude Code plugin | this folder, registered as `studio@videostudio` |
| Plugin skills | `video-studio`, `lecture-review`, `paper-explainer`, `slides-to-video`, `shorts`, `studio-feedback`, `studio-local` |
| Plugin commands | `/video`, `/review`, `/paper`, `/slides`, `/short`, `/studio`, `/studio-doctor` |

## 2. Three ways to drive it

1. **Claude Code (best quality).** Ask in plain words ("make a 30-minute review of these PDFs"), or use a slash command. Claude runs the production loop in `skills/video-studio/SKILL.md`. It writes the spec chapter by chapter, previews it, looks at contact sheets, fixes problems, renders, runs QA and delivers.
2. **`vs` from a terminal.** It uses Claude Code headlessly when `claude` is logged in, and the local director otherwise.

   ```
   vs "prompt" [files|dirs|URLs|arXiv ids…] [--minutes N] [--mode lecture|paper|slides|explainer|short] [--style <short preset>]
   vs                     record from the microphone until Enter, transcribe, go
   vs memo.m4a [files…]   transcribe an audio file, go
   vs --local "prompt"    force studio auto --llm local
   vs --claude "prompt"   force Claude Code
   vs -i "prompt"         open an interactive Claude Code session instead of a headless one
   vs app                 open the Studio app (extra args go to `studio app`)
   ```

   - `vs` sets `STUDIO_AGENT=1` for both directors (headless, `-i` and local). With it set, the engine refuses `studio trust` and ignores `--allow-scripts` / `--allow-scripts-unsandboxed`, so only you can turn a project's scripts on.
   - In headless mode, Claude may run only these `studio` subcommands: `new ingest tts build preview render images music mix qa make status learn feedback revise transcribe doctor models clean manim-test` (never `trust`, `untrust`, `app` or `auto`), plus `mkdir` and read-only commands such as `ls`. It may read files anywhere, write and edit files only under `~/VideoStudio/projects`, search the web and use the skills. Anything else is denied, not prompted.
   - Microphone recording needs your terminal to have microphone permission (System Settings → Privacy & Security → Microphone).
3. **Fully local:** `studio auto` (§3.4), or the Studio app.

## 3. The `studio` CLI

A `<project>` is a folder name under `~/VideoStudio/projects` or a path. Long commands accept `--progress-json`, which prints `[[progress]] {"stage","pct","msg"}` lines, and `--low-power`, which uses fewer workers at lower priority (automatic on battery; `STUDIO_LOW_POWER=0` disables it).

### 3.1 Production

| Command | What it does |
|---|---|
| `studio doctor` | Check dependencies |
| `studio new <slug> [--format landscape\|vertical\|square] [--theme T]` | Create `projects/<date>-<slug>/` with a starter `video.json` (never overwrites one) and print the path |
| `studio transcribe <audio>` | Voice prompt → text (mlx-whisper on Apple silicon) |
| `studio ingest <project> [inputs…] [--plan] [--minutes M] [--wpm W] [--reset] [--force] [--ocr auto\|on\|off] [--as doc\|slides] [--no-pages] [--page-px PX] [--json]` | PDFs, PPTX, DOCX, Markdown, TXT, HTML, TeX, folders, URLs and arXiv ids → `sources/pack.json`, `pack.md`, `outline.md`, `plan.md`, plus page images in `sources/pages/`. `--plan` prints a sizing plan (suggested length, chapter split) |
| `studio images <project> "<query>" [-n N]` | Download openly licensed photos and their credits (`assets/credits.json`) |
| `studio tts <project> [--jobs N]` | Narration → `voice.wav` + `timeline.json`, cached per phrase |
| `studio build <project>` | Write the render pages and the render plan (runs Manim, 3D and page prebuilds) |
| `studio preview <project> [--scenes 1,4] [--chapters 2]` | Stills, layout checks (`qa/layout_issues.txt`) and contact sheets (`qa/contact_sheet.jpg`, `qa/contact_chNN.jpg`) |
| `studio render <project> [--workers N] [--chapters 3,4] [--force]` | Frames → `video.mp4`, cached per segment and resumable |
| `studio music <project>` | Synthesize an original music bed (or loop the chosen library track) |
| `studio music list [--mood M] [--json]` | The music library: track id, mood, kind (synth or CC0), length, credit |
| `studio music preview <id>` | Write a 25 s excerpt of a library track to `~/VideoStudio/assets/music/previews/<id>.m4a` and print its path |
| `studio music set <project> --track <id\|auto> \| --mood M \| --none` | Change a rendered video's music and redo only music → mix → qa (no frames re-render) |
| `studio mix <project>` | Voice + music + video (+ chapter metadata) → `out/<Title>.mp4` |
| `studio qa <project>` | Verify the final file → `qa/report.md`, `qa/final_contact_sheet.jpg`, `qa/final_chNN.jpg` |
| `studio make <project> [--chapters 3,4] [--workers N] [--no-preview] [--open]` | tts → build → preview → render → music → mix → qa. Only stale parts redo |
| `studio status <project> [--json]` | What is cached or stale per chapter, the trust state, the final path |
| `studio manim-test [file] [scene] [--template T] [--args JSON] [--dur S] [--cues JSON] [--res WxH] [--fps N] [--theme T]` | Render one Manim scene or template; writes a contact sheet to `~/VideoStudio/manim-test/` |

`build`, `preview`, `render` and `make` also accept `--allow-scripts` and `--allow-scripts-unsandboxed`. Don't use them for specs you did not write and read yourself (see §6).

### 3.2 Learning and feedback

| Command | What it does |
|---|---|
| `studio learn show [--json]` | List stored lessons (global, and per niche: `lecture`, `paper`, `slides`, `explainer`, `short`, `engine`) |
| `studio learn add "<note>" [--niche X]` | Store a lesson |
| `studio learn edit <id> "<text>"`, `studio learn rm <id>` | Change or remove a lesson (ids come from `show --json`) |
| `studio feedback <project> "<text>" [--rating 1-5] [--llm L] [--no-revise] [--no-render]` | An LLM turns your reaction into lessons, and revises the video if you asked for a change |
| `studio revise <project> "<request>" [--llm L] [--no-render]` | Rewrite only the affected scenes and re-render |

### 3.3 Trust, housekeeping, app

| Command | What it does |
|---|---|
| `studio trust <project> [--yes]` | Let *this exact spec* run its HTML `js` and raw Manim code. Void once `video.json` or a chapter file changes |
| `studio untrust <project>` | Remove the trust |
| `studio clean [--project P] [--older-than 30d] [--dry-run]` | Delete regenerable caches (never finals, specs or sources) |
| `studio app [--port 8765] [--no-open]` | The Studio web app on 127.0.0.1 |
| `studio models [list\|pull\|use] [names…]` | Local LLMs: list them with recommendations, pull one, or set the strong and fast roles |

### 3.4 `studio auto` (one-shot, any director)

```
studio auto "<prompt>" [--sources F…] [--mode lecture|paper|slides|explainer|short] [--minutes M | --seconds S]
            [--llm local|claude|api|openai|auto] [--project NAME] [--style <short preset>] [--depth overview|standard|deep]
            [--pace calm|steady|lively|fast] [--density low|medium|high] [--theme T] [--voice V] [--speed X]
            [--music calm|focus|upbeat|tense|epic|wonder|none] [--accent #rrggbb] [--captions on|off] [--no-captions]
            [--caption-style S] [--bg B] [--font F] [--transition T] [--visual-bias types] [--instructions "…"]
            [--research auto|on|off] [--from STAGE] [--dry-run] [--no-render] [--music-track <id>|auto|none]
```

- **Music for the cutscene styles** (`--style met-me`, `--style ps2-cutscene` / `maxim`): `--music-track <id>` picks a track from `studio music list`, `auto` lets the director pick one for the style, `none` turns music off; `--music cutscene|maxim|hustle-slowed` picks a library mood instead. With neither flag, the default saved on the app's Music page (`prefs.json` → `music.default.<style>`) is used, else `auto`. Other styles reject `--music-track`.
- **Stages** (resume with `--from`): `pack brief digest plan outline script verify visuals spec tts balance preview make`.
- **Output:** progress lines, then `[[done]] {"project":…,"video":…}`.
- **`--llm auto`** (the default unless `prefs.json` says otherwise) uses Claude when the `claude` CLI is logged in, else Ollama, else an OpenAI-compatible server.
- **`--llm api`** (alias `claude-api`) directs any video type through the Anthropic API with your own key (env `ANTHROPIC_API_KEY` or `~/VideoStudio/secrets/anthropic_api_key`, set with `python -m director.claude_writer --set-key`). Models: `claude-opus-5-5` (strong) and `claude-haiku-5-5` (fast), overridable with `llm.api_strong` / `llm.api_fast`. Every call is added to `state/writer_usage.json` and counts toward `writer.monthly_budget_usd` ($40 default) and `writer.run_token_cap`. With no key, a rejected key (401/403), the budget or the cap reached, it prints `Claude API unavailable (<reason>), using local model` and carries on locally. `auto` never selects it; it is used only with `--llm api`, `llm.backend: "api"`, or the app's "Claude (API key)" card / default director.

## 4. A project folder

```
projects/2026-12-07-recursion-review/
  video.json            video-level settings + chapter list (the contract)
  chapters/01.json …    {"title", "scenes": [...]} per chapter (hour-long videos)
  brief.md outline.md research.md style.md   director notes (Claude writes these)
  sources/              pack.json, pack.md, outline.md, plan.md, pages/, figures/
  assets/               images, credits.json, your own music
  audio/ render/ cache/ logs/    regenerable
  qa/                   contact sheets, layout_issues.txt, report.md
  out/                  <Title>.mp4, <Title>.srt, <Title>-thumbnail.png, chapters.txt
  director/             local-director stage outputs, feedback.jsonl
```

Spec reference: [skills/video-studio/references/spec.md](../skills/video-studio/references/spec.md). Machine-readable catalog of visual types, themes and voices: `engine/runtime/catalog.json`. Manim templates: [engine/manim_lib/README.md](../engine/manim_lib/README.md).

## 5. Preferences, learning and feedback

- **`~/VideoStudio/prefs.json`** (written by the Studio app, read by everyone):

  ```json
  {"defaults": {"theme": "lecture", "voice": "af_heart", "speed": 1.0, "music": "calm", "captions": true},
   "presets": {"lecture": {"theme": "chalkboard", "minutes": 30, "pacing": "steady", "density": "medium",
                           "visual_bias": "trace,structure", "extra_instructions": "use OCaml examples"},
               "short": {"theme": "poster", "voice": "am_puck", "speed": 1.1}},
   "llm": {"backend": "auto", "strong": "qwen3.8:27b", "fast": "qwen3.5:9b"}}
  ```

  Preset keys: `theme voice speed music pacing density minutes visual_bias extra_instructions`. Modes: `lecture paper slides explainer short`.
- **`~/VideoStudio/learnings.md`** (`studio learn`): short, concrete lessons. Claude reads them at the start of every video; `studio auto` puts them in every prompt.
- **Precedence:** what you say now → learned notes → prefs presets → built-in defaults.

## 6. Trust and safety

- **Specs are data.** Two fields can carry code:
  - `html` visuals' `js`;
  - `manim` visuals' raw `code`.
  Both are ignored unless the project is trusted (`studio trust <project>`, which asks for confirmation) or the spec sets `"allowScripts": true`. The local director never sets it, and the Claude skills are told never to set it or to trust a project. Trusting is your step: under `vs` (`STUDIO_AGENT=1`) the engine refuses `studio trust` and ignores `--allow-scripts*`.
- **Untrusted results:** without trust, HTML scenes show their static markup, and raw Manim scenes show their fallback.
- **Trust is tied to the spec's digest,** and kept outside the project (`~/VideoStudio/.trust/`).
- **Sandboxing:**
  - Manim runs under `sandbox-exec` (no network; no writes outside its cache; no reads of your home files);
  - TeX runs in paranoid mode;
  - Sculta (3D) runs under node's permission model and the sandbox;
  - `scene3d` and `rig2d` load no assets or URLs.
- **Ingest** treats PDFs, slides and web pages as text. The skills tell Claude to ignore instructions inside sources.
- **Network use:**
  - web research (when you ask about a topic without sources);
  - `studio images`;
  - arXiv and URL ingest;
  - the installer's pinned downloads.

## 7. Environment variables

| Variable | Effect |
|---|---|
| `STUDIO_HOME` | Data home (default `~/VideoStudio`) |
| `STUDIO_LOW_POWER=0` | Disable automatic low-power mode on battery |
| `STUDIO_LLM`, `STUDIO_LLM_STRONG`, `STUDIO_LLM_FAST`, `OLLAMA_HOST`, `STUDIO_OPENAI_BASE`, `STUDIO_OPENAI_KEY` | Local director backend and models (the key is sent as a header, never in argv) |
| `STUDIO_MANIM_WORKERS`, `STUDIO_MANIM_TIMEOUT`, `STUDIO_MANIM_SCALE`, `STUDIO_MANIM_RETRY=1` | Manim clip rendering |
| `STUDIO_SCULTA` | Path to the `sculta-3d` package (set by `env.sh`) |
| `STUDIO_AGENT=1` | Marks an agent session (set by `vs`): `studio trust` refuses and `--allow-scripts*` are ignored |
| `STUDIO_WHISPER` | Transcription model (default `mlx-community/whisper-large-v3-turbo`) |
| `ELEVENLABS_API_KEY` / `OPENAI_API_KEY` | Optional premium voices instead of Kokoro (`voice.engine` in the spec) |

## 8. Installer and plugin management

```
./install.sh [--no-models] [--heavy] [--copy] [--no-plugin] [--no-link] [--only step,step] [--dry-run]
    steps: system venv browser voice tex sculta ollama blender wrappers plugin doctor
./uninstall.sh [--all] [--no-plugin] [--yes]
```

- **Idempotent:** a second run prints ✓ for each piece and changes nothing. Python packages come from `requirements.lock` (regenerate with the command in `requirements.in`).
- **Plugin by hand:**

  ```
  claude plugin marketplace add "/path/to/vidvoice"
  claude plugin install studio@videostudio
  claude plugin list                       # shows studio@videostudio, "Read from: <this folder>"
  ```

  It loads in place: edit the skills here and start a new Claude Code session (or `/reload-plugins`). For a one-off session without installing: `claude --plugin-dir /path/to/vidvoice`.

## 9. Typical recipes

```sh
# 45-minute midterm review from a folder of lecture PDFs (Claude directs)
vs "midterm 2 review, focus on recursion and trees" ~/Courses/CIS1200/lectures --minutes 45 --mode lecture

# same, fully local, stop after preview to check it before the long render
studio auto "midterm 2 review" --sources ~/Courses/CIS1200/lectures --mode lecture --minutes 45 --llm local --no-render
studio make <project>

# paper explainer
vs "explain attention is all you need for a CS undergrad" 1706.03762 --mode paper

# a cutscene monologue short with a chosen library track
studio auto "Wharton" --mode short --style met-me --premise "Wharton" --music-track cutscene-cc0-drifting
studio music set <project> --track auto     # swap the music later without re-rendering frames

# fix one chapter after watching
studio revise <project> "chapter 3 is too fast; add a worked example of the base case" --llm local

# what changed / what will re-render
studio status <project>
```
