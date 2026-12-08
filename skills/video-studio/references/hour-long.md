# Hour-long videos: work incrementally

An hour is about 9,000 spoken words, 600–900 scenes and 8–14 chapters. Don't write it in one pass. Build it like a series: freeze the look, prove chapter 1, then fill in the rest.

## 1. Freeze a style sheet (`style.md` in the project)

Write this before any chapter. Every chapter author, you or a subagent, follows it:

- **Look:**
  - theme (and any accent override);
  - `captionStyle` (`subtle` for landscape);
  - voice and `speed`;
  - music mood (`focus` or `calm`, volume 0.10–0.14).
- **Colour legend:** ≤ 3 accents, each with one meaning, and the TeX macros that carry them (`\blue{}`, `\yellow{}`, `\red{}`, `\green{}`).
- **Recurring objects:** how a stack frame, a node, a matrix or the running example looks, so recaps can reuse them.
- **Chapter shape:**
  - a `chapter` card;
  - a re-hook sentence;
  - the segments, each ending in a `quiz` with `pause` 3–5;
  - a `recap` closing the chapter.
- **The running example**, if there is one: one company, one dataset or one program, reused across chapters.
- **Banned:** "In this section…", definitions before examples, narration printed on screen, more than 3 of one visual type in a row.
- **Scene ids:** give scenes `"id": "c03s07"` (chapter 3, scene 7) so feedback and revisions can name them.

## 2. Prove chapter 1, then scale

1. Write `video.json` with every chapter listed as `{"title": …, "file": "chapters/NN.json"}`. A missing file blocks the build, so create each file as you go, or list only the chapters that exist so far.
2. Write `chapters/01.json`.
3. Run `studio tts <project>`, then `studio preview <project> --chapters 1`.
4. Read `qa/contact_ch01.jpg` and `qa/layout_issues.txt`. Fix until chapter 1 is publishable.
5. Chapter 1 is now the **reference chapter**. Later chapters copy its rhythm, density and visual vocabulary.

## 3. Parallel chapter authors (optional)

When 4 or more chapters remain and the outline is fixed, you can hand chapters to subagents, one chapter (or two) each. Give each subagent:

- the project path and the exact file it owns: `chapters/NN.json`, and nothing else;
- `brief.md`, `style.md`, its section of `outline.md` (goal, example, misconception, check question, minutes, word budget = minutes × 150);
- its source material: the page ranges or section ids from `sources/pack.md` or `pack.json`, plus `research.md` lines;
- `chapters/01.json` as the reference;
- the paths of `references/spec.md`, `references/visual-library.md` and `references/longform.md` in this skill;
- the trust rules:
  - never set `allowScripts`;
  - no raw Manim `code` (use templates);
  - `html` without `js`;
- the instruction to **only write and JSON-validate its file** (`python3 -m json.tool chapters/NN.json`) and **not** to run `studio tts`, `preview`, `make` or `render`. Those commands share the project's caches and timeline, so they must run one at a time, from you.

When the subagents return, run the pipeline yourself:
1. `studio tts <project>` once for the whole video.
2. Check per-chapter length against the budget. `studio status <project>` shows the length of each chapter.
3. `studio preview <project> --chapters N` for each new chapter. Read every `qa/contact_chNN.jpg` and fix it.
4. Check continuity: the same colours, the same objects, no repeated explanations, and the pretest questions answered.

## 4. Render and resume

- `studio make <project>`. Run it in the background for long videos. Every stage is cached per phrase, render unit and chapter, so an interrupted run resumes where it stopped.
- **Rough engine cost on an M-series Mac for one hour of video** (measured or estimated in `docs/research/performance.md`):

  | Stage | Time |
  |---|---|
  | TTS | ~3–4 min |
  | Frame render | ~3–6 min |
  | Music | ~1 min |
  | Mix | ~2 min |
  | Each Manim clip | seconds (~20 s for its first LaTeX compile; cached afterwards) |

  Machine load changes these a lot.
- After an edit, `studio status <project>` lists the stale chapters, and `studio make <project>` redoes only those. `--chapters 5` forces a chapter to redo.
- Disk: `studio clean --project <project> --dry-run` shows the caches that can be dropped after delivery. Finals, specs and sources are never deleted.

## 5. Hour-long checklist

- [ ] Every chapter is 4–8 min and independently watchable: it restates in one sentence the one thing it depends on.
- [ ] ≤ 8 min without a quiz, ≤ 12 min without a recap. Each part opens with a `title` or `chapter` card.
- [ ] Pretest at the start; checkpoints at each part boundary; a mixed final set; a cheat-sheet frame at the end.
- [ ] No two consecutive chapters share the same dominant visual type.
- [ ] `out/chapters.txt` has a searchable title for each chapter, and the first chapter starts at 00:00.
- [ ] If the sources don't support the asked length, the video is shorter, and you said so.
