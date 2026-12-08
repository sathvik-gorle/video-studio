# Video Studio

A video studio that runs on your own Mac. It turns a topic, a pile of class notes, a research paper or a slide deck into a finished, narrated, animated MP4.

- **Narration:** Kokoro, a local text-to-speech voice.
- **Visuals:** an HTML runtime with about 40 visual types, including equations, plots, code traces, Manim clips, 3D models and low-poly 3D scenes.
- **Finishing:** captions and an original music bed are added, and every render goes through an automatic QA check.

**Who directs.** When Claude Code is available, Claude is the director: it plans, writes the script, picks the visuals, looks at the frames, fixes them and renders. When Claude Code is not available, a local model (through Ollama) runs the same pipeline with `studio auto`. Your feedback is stored once and used by both.

Videos are long-form by default, from a few minutes up to an hour, with chapters. There is also a Shorts section for vertical 8–90 s videos, both educational ones and for-fun ones.

## Install

```sh
git clone <this repo> && cd vidvoice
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
- For fun: the 16 low-poly presets (`town-rule-story` "In this town…" stories, `cozy-diorama-loop`, `ps2-day-in-the-life`, `lowpoly-ranking`, …) and `text-story` (a full-screen chat conversation).
- Retired for quality (`--style` names the replacement): the 2D stick-figure presets, `explain-45`, `guess-reveal`, `algo-race`, `visual-proof`, `number-hurts`, `myth-fact`, `paper-in-60`, `map-history`, `two-voice`, `rule-town-3d`, `object-faces`, `diorama-loop`, `day-in-life-parody`, `ranking-gag`, `rhythm-loop`.

Comedy shorts start from *your* premise: the studio doesn't invent jokes from nothing.

## The Studio app

`studio app` (or `/studio` in Claude Code, or `vs app`) opens a local web app at `http://127.0.0.1:8765`. In it you can:
- pick themes, voices and per-mode presets;
- start videos;
- browse your library;
- leave feedback.

Prefer a double-clickable Mac app? `desktop/install.sh` builds `Video Studio.app` into `~/Applications` (see [desktop/README.md](desktop/README.md)).

It only listens on your own machine. What you save there (in `~/VideoStudio/prefs.json`) is applied by both Claude and the local director.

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
