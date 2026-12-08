---
name: lecture-review
description: Turn a pile of course materials (lecture PDFs, slides, notes, study guides, past exams, homework) into a chaptered class-review or exam-cram video of a chosen length, up to an hour, with worked examples from the user's own material, quiz pauses and recaps. Use when the user asks for a review session, study video, exam or midterm or final review, cram video, or "go over lectures 5-9" from their class files.
---

# Lecture review: course materials to a review video

This skill runs the **video-studio** loop (read its SKILL.md for the commands) with class-review structure. Mode name: `lecture` (use it for `prefs.json` presets and for `studio learn add --niche lecture`).

## Defaults (don't ask)

| Item | Default |
|---|---|
| Format | landscape |
| Theme | `lecture` for hour-long; `chalkboard` or `slate` for math and CS; `ledger` for finance |
| Voice | `af_heart` or `am_michael` at speed 0.95–1.0 |
| Music | `calm` at 0.10–0.12, only on chapter cards and recaps |
| Length | the user's number. Otherwise the middle of the "Suggested length" from `studio ingest --plan` |
| Variant | < 18 min: review-10. 18–45 min: review-30. ≥ 45 min: review-60. "Exam tomorrow", "cram", "what's on the test": exam cram (15–30 min) |

Ask only if the course or exam scope is unclear and the files don't say ("which chapters are on the midterm?"). Even then, offer to proceed with everything ingested.

## Steps

1. **Recall:** `studio learn show`. Lecture notes there override the defaults. Then read `~/VideoStudio/prefs.json` → `presets.lecture`.
2. **Project:** `studio new "<course>-<exam>-review" --format landscape --theme <theme>` (it prints the path).
3. **Ingest everything:** `studio ingest <project> <files or folders…> --plan --minutes <N>`.
   - Read `sources/plan.md`, `sources/outline.md` and `sources/pack.md`.
   - A study guide, a past exam or the instructor's "this will be on the exam" outranks everything else.
   - Scanned PDFs: OCR is automatic (`--ocr auto`). Use `--ocr on` if the text came out empty.
4. **Budget the topics** (see [review-structures.md](references/review-structures.md) §2):
   - score each topic;
   - allocate minutes;
   - merge tiny topics into a "quick hits" chapter;
   - split topics over 8 min;
   - order by prerequisites.
   Write the result into `outline.md` with the check question for each chapter.
5. **Style sheet and chapter 1:** follow the video-studio references `hour-long.md` (for 20 min or more) and `longform.md`.
6. **Write the chapters** (`chapters/NN.json`). Every chapter:
   - opens with an exam-style hook;
   - uses at least one worked example, preferably lifted from the user's homework or past exams and shown with a `page` visual first, then solved natively (`example`, `trace`, `derivation`, `structure`);
   - shows the classic mistake as a `compare`;
   - ends with a `quiz` (`pause` 3–5) and a `recap`.
7. **TTS → preview each chapter → look → fix → make → QA → deliver**, as in video-studio.
8. **At delivery,** also say what was cut or only covered in the rapid-fire round, and where to read it (source and page numbers).

## Rules specific to reviews

- Use the student's own material on screen (`page` with `highlights` cued to the spoken phrase) at least once per chapter. The video should feel like *their* class.
- Use the course's exact terminology and notation, even when another notation is nicer.
- Pretest questions at the start (30 min or longer) must be answered explicitly later.
- Interleave the cumulative quiz: mixed topics in mixed order.
- Cram mode works problem-first: question → attempt pause → solution → the trap → a one-line rule.
- Never stretch thin material. If the files support 25 min and the user asked for 60, make about 25 and say why.

Structures with minute shares, the topic-weighting formula and per-subject notes (intro CS in OCaml/Java, discrete math, finance): [review-structures.md](references/review-structures.md).
