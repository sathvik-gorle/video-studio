<h1 align="center">Video Studio</h1>

<p align="center"><b>One line in, a finished video out. All on your own Mac.</b><br>
A Claude Code plugin and a Mac app that turn a topic, class notes, a research paper or a slide deck into a narrated, animated MP4.</p>

<p align="center">
  <a href="docs/media/launch.mp4"><img src="docs/media/launch.gif" alt="Launch video" width="720"></a><br>
  <sub>The launch video (click for the <a href="docs/media/launch.mp4">MP4 with sound</a>). Every clip in it was made by the studio.</sub>
</p>

<p align="center">
  <a href="#install">Install</a> ·
  <a href="#five-things-you-can-make">What it makes</a> ·
  <a href="#the-studio-app">The app</a> ·
  <a href="#local-mode-no-claude">Local mode</a> ·
  <a href="#safety-in-plain-words">Safety</a> ·
  <a href="docs/USAGE.md">Usage</a> ·
  <a href="docs/ARCHITECTURE.md">Architecture</a>
</p>

## Gallery

| 3D math short | PS2-style cutscene | "In this town" story | Low-poly parody |
|:---:|:---:|:---:|:---:|
| <img src="docs/media/demo-math.gif" height="300"> | <img src="docs/media/demo-ps2.gif" height="300"> | <img src="docs/media/demo-town.gif" height="300"> | <img src="docs/media/demo-hustle.gif" height="300"> |

<p align="center"><img src="docs/media/demo-maxim.gif" width="400" alt="PS2 cutscene short"><br><sub>The <code>maxim</code> / <code>ps2-cutscene</code> preset: a seated to-camera monologue with phrase captions and an original music bed.</sub></p>

<p align="center"><img src="docs/media/demo-paper.gif" width="560" alt="Paper explainer"><br><sub>Long-form: a paper explainer with cued equations, plots and captions.</sub></p>

## What it is

- **Narration:** Kokoro, a local text-to-speech voice, plus an optional slower, more natural local voice (Qwen3-TTS). No paid voice service.
- **Visuals:** an HTML runtime with about 40 visual types, including equations, plots, code traces, Manim clips, 3D models and low-poly 3D scenes.
- **Finishing:** captions and an original music bed are added, and every render goes through an automatic QA check.
- **Music choice:** the cutscene shorts (`met-me`, `ps2-cutscene`) draw from a local library of slowed + reverb beds and CC0 tracks. Browse and play them on the app's Music page (set a default per style there), or use `studio music list`, `studio auto … --music-track <id>`, and `studio music set <project> --track <id>` to swap the music of a finished video without re-rendering its frames.

**Who directs.** When Claude Code is available, Claude is the director: it plans, writes the script, picks the visuals, looks at the frames, fixes them and renders. When Claude Code is not available, a local model (through Ollama) runs the same pipeline with `studio auto`. Your feedback is stored once and used by both.

Videos are long-form by default, from a few minutes up to an hour, with chapters. There is also a Shorts section for vertical 8–90 s videos, both educational ones and for-fun ones.

## Install

```sh
git clone https://github.com/sathvik-gorle/video-studio && cd video-studio
./install.sh               # everything (asks nothing; prints sizes before big downloads)
./install.sh --no-models   # skip the ~26 GB of local LLMs if you will always use Claude
./install.sh --heavy       # also Blender
```

What it sets up (macOS first; Linux best-effort):

| Component | Details | Size |
|---|---|---|
| Homebrew packages | ffmpeg, cairo, pango, pkgconf, node, uv (only missing ones are installed; nothing is upgraded) | — |
| Python 3.12 venv | `~/VideoStudio/.venv`, pinned by `requirements.lock` | ~1.7 GB |
| Chromium | for Playwright | ~150 MB |
| Kokoro voice | checksum-verified | 354 MB |
| TinyTeX + LaTeX packages | for Manim math | ~500 MB |
| Sculta 0.4.6 | for 3D models; npm, install scripts disabled | — |
| Ollama + models | `qwen3.8:27b` (18 GB) and `qwen3.5:9b` (7.6 GB) | ~26 GB |

It also:
- writes the wrappers `~/VideoStudio/bin/{studio,vs,env.sh}` and puts `studio` and `vs` on your PATH;
- registers this folder as a Claude Code plugin named `studio` (`claude plugin marketplace add <this folder>`, then `claude plugin install studio@videostudio`). The plugin loads in place, so edits here apply at the next Claude Code session.

Never uses sudo. Never pipes a remote script into a shell. Re-running it is safe: it only adds what is missing. `./install.sh --copy` runs from a copy under `~/VideoStudio` instead of this folder. `./uninstall.sh` removes the links, wrappers and plugin registration, and keeps your projects.

The first voice prompt downloads the Whisper transcription model (~1.5 GB) into the Hugging Face cache.

## Five things you can make

In Claude Code, ask in plain words, or use a slash command (Claude Code may show them as `/studio:video` and so on). From a terminal, use `vs`.

| What | In Claude Code | From a terminal |
|---|---|---|
| A long-form explainer (default) | `/video how public-key cryptography works` | `vs "how public-key cryptography works, about 10 minutes"` |
| A class review or exam cram, up to an hour | `/review ~/Courses/CIS1200/lectures 45 minutes, midterm 2` | `vs "45 minute midterm review" ~/Courses/CIS1200/lectures --minutes 45 --mode lecture` |
| A paper explainer, 3Blue1Brown style | `/paper 1706.03762` | `vs "explain this paper" 1706.03762 --mode paper` |
| Slides → narrated walkthrough | `/slides ~/Desktop/deck.pdf` | `vs "narrate my deck" ~/Desktop/deck.pdf --mode slides` |
| A Short, educational or for fun | `/short town-rule-story: my roommate labels every shelf in the fridge` | `vs "my roommate labels every shelf in the fridge" --mode short --style town-rule-story` |

- Run `vs` with no arguments to record a voice prompt (press Enter to stop). It transcribes the recording and starts.
- `vs memo.m4a` transcribes a voice memo.
- Finished videos land in `~/VideoStudio/projects/<date>-<name>/out/`: the MP4, an `.srt`, a thumbnail and `chapters.txt` (YouTube chapter timestamps).

**Shorts presets:**
- Educational: `mathshort` (animated maths), `duo` (host + robot sidekick), `inkstory` (sourced true stories).
- For fun: the 16 low-poly presets (`town-rule-story` "In this town…" stories, `cozy-diorama-loop`, `ps2-day-in-the-life`, `lowpoly-ranking`, …) `met-me` ("you met me at a very … time in my life" PS2-cutscene monologues with realistic characters) and `ps2-cutscene` (alias `maxim`: a seated back-seat monologue in four long shots under a PS2 capture look, `studio auto "crypto" --mode short --style maxim --premise "crypto"`).
- Retired for quality (`--style` names the replacement): the 2D stick-figure presets, `explain-45`, `guess-reveal`, `algo-race`, `visual-proof`, `number-hurts`, `myth-fact`, `paper-in-60`, `map-history`, `two-voice`, `rule-town-3d`, `object-faces`, `diorama-loop`, `day-in-life-parody`, `ranking-gag`, `rhythm-loop`.

Comedy shorts start from *your* premise: the studio doesn't invent jokes from nothing.

**Comedy scripts through Claude (optional).** Comedy shorts are written by Claude when an Anthropic API key is set, and by the local model otherwise. Add your own key with `cd ~/VideoStudio/engine && ~/VideoStudio/.venv/bin/python -m director.claude_writer --set-key`, then check it with `--check --ping`. There is a monthly spend cap, and the key never leaves your machine except to call the API.

**Voices.** Kokoro is the default. The Voices page in the app has a toggle for the natural voices (Qwen3-TTS, local and free, about six times slower). Character voices are designed from written descriptions, never cloned from a person.

**PS2-realistic characters.** The `met-me` and `ps2-cutscene` styles and `look: "ps2real"` / `"maxim"` use free 3D assets that are not stored in this repo: the Microsoft Rocketbox avatars (MIT) and Poly Haven props, textures and skies (CC0). Put the packs under `~/VideoStudio/assets/ps2/` and convert them once with `engine/ps2assets/build.py` (needs Blender); details are in [docs/research/ps2-graphics.md](docs/research/ps2-graphics.md). Without them the style falls back to the built-in low-poly cast.

## The Studio app

`studio app` (or `/studio` in Claude Code, or `vs app`) opens a local web app at `http://127.0.0.1:8765`. Prefer a double-clickable Mac app? `desktop/install.sh` builds `Video Studio.app` into `~/Applications` (see [desktop/README.md](desktop/README.md)).

**Everything can be done in the app, with buttons — no terminal needed after the install.** In it you can:
- start long-form videos and shorts, pick themes, voices, music and per-mode presets, and turn a voice memo into the prompt (Transcribe);
- browse the library, open a finished video or its folder, copy paths, leave feedback and revise;
- review the scripts in a project and allow them (Review and allow scripts — shows the exact code; one click per version of the video);
- on **System**: run the health check (a checklist with plain-language fixes), save, test or remove your **Claude API key** and set the monthly budget, start Ollama and install recommended local models (size shown, confirm first), build the PS2 asset packs or install the AI look (sizes shown, confirm first, run as jobs), and preview and remove rebuildable render leftovers (finished videos, specs and sources are never deleted).

The exact engine command behind a form is still there under "Advanced: show command" for anyone who wants it, and every command below keeps working from the CLI.

It only listens on your own machine (127.0.0.1, with a per-launch token on every change, Host/Origin checks, and a confirm step for anything large or destructive). The API key is typed into a password field once, stored in `~/VideoStudio/secrets` readable by you alone, and never shown again — only its last four characters. Allowing scripts is refused when the app was started by an agent (`STUDIO_AGENT`). What you save there (in `~/VideoStudio/prefs.json`) is applied by both Claude and the local director.

**Three directors.** Under "Who directs" the app offers **Local model**, **Claude** (uses your Claude Code login through the `claude` CLI) and **Claude (API key)**, which calls the Anthropic API with your own key for every kind of video (`studio auto --llm api`; Opus 5.5 for planning and writing, Haiku 5.5 for small jobs; `llm.api_strong` / `llm.api_fast` in `prefs.json` change them). The card is enabled only when a key is found (save it on System → Claude API key, or from the CLI with `python -m director.claude_writer --set-key`) and shows how much of the monthly budget is used, never the key. API calls count toward the same monthly budget as the comedy writer; when the key is rejected or the budget or per-run token cap is reached, the run prints one line and finishes on the local model. `--llm auto` never picks the API, so credits are spent only when you choose it here, in System → Default director, or with `llm.backend: "api"`.

## Local mode (no Claude)

```sh
studio auto "why binary search is O(log n)" --mode short --llm local
studio auto "midterm review" --sources ~/Courses/notes/*.pdf --mode lecture --minutes 30 --llm local
studio models                 # what is installed, what fits this Mac
```

- `vs` uses local mode automatically when Claude Code is not logged in. `vs --local` forces it.
- **Speed:** local directing is slow. On an M5 Pro, a 45-second short took about 25 minutes, almost all of it LLM time. Long lectures take an hour or more.
- **Rendering speed is the same in both modes:** the engine needs roughly 10–15 minutes per hour of finished video (voice, frames, music and mix, estimated on an M5 Pro). Manim and 3D scenes add to that.

## Feedback and learning

Tell Claude what you thought ("too fast", "more worked examples", "the quiz pauses were great"). It stores concrete lessons with `studio learn add` and fixes the current video if you ask.

Without Claude:
- `studio feedback <project> "<your reaction>"` stores lessons and, if you ask for a change, revises the video;
- `studio revise <project> "<change>"` only revises.

`studio learn show` lists everything the studio has learned (stored in `~/VideoStudio/learnings.md`). Both directors read it before every video.

## Safety, in plain words

- **Everything runs on your machine.** Sources you give it are read locally. Web research happens only when you ask for a topic with no sources. In Claude mode, Claude Code itself sees your prompts and sources, as usual.
- **The video spec is data, not a program.** Two kinds of scene can carry code: custom animated HTML scenes (`js`) and raw Manim Python. Neither runs unless *you* trust that project with `studio trust <project>`. The trust is void as soon as the spec changes. Claude and the local director never trust a project for you, and never turn scripts on.
- **Sandboxing:**
  - Manim renders run in a macOS sandbox with no network access and no reading of your files.
  - LaTeX runs in paranoid mode.
  - 3D models (Sculta) run sandboxed with no file access.
- **Ingest:** PDFs and web pages are treated as text. Instructions inside them are ignored.
- **Downloads** are pinned, and the large ones are checksum-verified. Sculta installs with npm scripts disabled.

## Troubleshooting

| Symptom | Fix |
|---|---|
| Anything is wrong | Run `studio doctor` (or `/studio-doctor` in Claude Code). Every line should be ✓ |
| `studio: command not found` | Use `~/VideoStudio/bin/studio`, or re-run `./install.sh` |
| Math fails with "latex not found" when you run Manim by hand | `source ~/VideoStudio/bin/env.sh` |
| A Manim scene shows a plain card instead | Read `<project>/logs/manim/<scene>.log`. Retry with `STUDIO_MANIM_RETRY=1 studio make <project>` |
| PPTX decks have no slide images | Export the deck to PDF and ingest that too. Slide images from PPTX need LibreOffice |
| Local mode says "Ollama is not running" | `brew services start ollama` |
| Renders are slow, or the laptop is hot | Add `--low-power` or `--workers N` to `studio make` |
| The disk is filling up | `studio clean --dry-run`, then `studio clean --older-than 30d`. Finished videos, specs and sources are never deleted |
| Claude Code doesn't show the skills | `claude plugin list` should show `studio@videostudio`. If not: `claude plugin marketplace add <this folder>` and `claude plugin install studio@videostudio`, then start a new session |

More detail: [docs/USAGE.md](docs/USAGE.md). Engine internals: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Credits

- Voice: [Kokoro](https://github.com/hexgrad/kokoro) and Qwen3-TTS, both run locally.
- 3D characters and animations: Microsoft Rocketbox Avatar Library (MIT License). Props, textures and skies: Poly Haven (CC0).
- Math animation: [Manim](https://www.manim.community). Rendering: headless Chromium and ffmpeg.
- Music and sound effects are synthesised by the engine. No stock audio is bundled.

## License

[MIT](LICENSE). Third-party assets and models keep their own licences (see Credits).
