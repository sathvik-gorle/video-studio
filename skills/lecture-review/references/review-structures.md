# Review structures and budgeting

Distilled from `docs/research/longform.md` and `longform-presets.json`. A share is a fraction of the total runtime.

## 1. Structures

### review-10 (8–12 min; one lecture or topic)

| Segment | Share | Content |
|---|---|---|
| Cold open | 0.04 | The hardest question this video will let you answer |
| Map | 0.03 | 3 parts on one `agenda` or `flow` |
| Core segments ×2–3 | 0.75 | The segment template (video-studio `longform.md`), each ending in a check |
| Mixed quiz | 0.12 | 2–3 interleaved questions |
| Summary | 0.06 | `checklist` of 3–5 takeaways |

Cadence: quiz every ≤ 4 min, re-hook every ~75 s.

### review-30 (25–35 min; a unit, or 2–4 lectures)

| Segment | Share | Content |
|---|---|---|
| Cold open + map | 0.05 | An exam-style hook, then the chapter list (it becomes the YouTube chapters) |
| Pretest | 0.03 | 2 questions the viewer can't answer yet ("hold onto these") |
| Chapters ×4–6 | 0.76 | 4–6 min each, 1–2 segments each, a `chapter` card at the start |
| Midpoint recap | 0.04 | At about 50%: "where we are", with the `agenda` ticking off |
| Cumulative quiz | 0.08 | 3–5 interleaved questions, including the pretest |
| Summary | 0.04 | Checklist plus the 3 problem types to practise |

Cadence: quiz every ≤ 5 min, recap every ≤ 12 min.

### review-60 (50–75 min; a whole midterm's worth)

| Segment | Share | Content |
|---|---|---|
| Cold open + roadmap | 0.03 | Hook; the full chapter list; "use the chapters to jump" |
| Pretest | 0.02 | 3 questions spanning early, middle and late chapters |
| Part 1: foundations | ~0.28 | 3–4 chapters |
| Checkpoint 1 | 0.03 | A recap with the original visuals, plus 3 interleaved questions |
| Part 2: core techniques | ~0.28 | 3–4 chapters |
| Checkpoint 2 | 0.03 | A recap, plus a quiz that includes 1 Part-1 question (spacing) |
| Part 3: applications | ~0.22 | 2–3 chapters; the densest worked examples |
| Final mixed set | 0.08 | 4–6 exam-style problems, mixed order, worked briefly |
| Summary sheet | 0.03 | One screenshot-able cheat-sheet frame, plus what to practise |

Rules:
- Chapters of 4–8 min, each independently watchable.
- ≤ 8 min without a quiz, ≤ 12 min without a recap.
- At least 1 worked example per 5 min of content.
- Write the chapters to files (`chapters/NN.json`).

### Exam cram (12–30 min; priority over coverage, about 168 wpm)

| Segment | Share | Content |
|---|---|---|
| Triage open | 0.04 | "Here are the N things on this exam", ranked |
| Top items ×5–8 | 0.80 | Per item: exam-style question first → attempt pause → solution → the trap → a 1-line rule |
| Rapid fire | 0.10 | 6–10 one-line recall questions, 4–6 s each |
| Last-minute sheet | 0.06 | A formulas and definitions frame, plus a "common mistakes" `compare` |

Cadence: quiz every ≤ 3 min. Say explicitly what was cut.

## 2. Budgeting topics from a pile of files

Inputs: the pack's sections, plus any study guide or past exam, and the target minutes `M`.

1. **Topics:**
   - the study-guide items if a guide exists, otherwise the level-1 and level-2 section titles;
   - merge near-duplicates.
2. **Score each topic 1–3** on four axes:
   - `exam`: named on the study guide, in past exams, or flagged by the instructor;
   - `difficulty`: proofs, recursion, multi-step calculations, new notation;
   - `dependency`: how many later topics need it;
   - `volume`: pages or slides in the sources.
3. **Weight:** `weight = 2·exam + difficulty + dependency + 0.5·volume`.
4. **Content budget:** `C = 0.77 × M`. The rest is opens, pretests, quizzes, recaps and the summary.
5. **Allocate:** `minutes_i = C × weight_i / Σweight`. Then:
   - below 2.5 min → move it to a "quick hits" chapter (30–60 s each) or onto the summary sheet;
   - above 8 min → split it into two chapters.
6. **Order:** by prerequisites (unless course order already is the dependency order). Place the heaviest topic no later than the middle third.
7. **Words:** `minutes × 150`. Scenes ≈ words ÷ 30.
8. **Cram:** sort by `exam × difficulty`. The top items get problem-first blocks; the rest go to the rapid-fire round.

Write the table (topic, scores, minutes, chapter) into `outline.md`. It is how you justify the length.

## 3. Subject notes

- **Intro CS (OCaml / Java):**
  - Code tracing *is* the worked example: `trace` with `steps` (the vars view for loops; the memory view for references, aliasing and recursion).
  - Show the wrong output first for the classic bugs: aliasing, mutation, off-by-one, non-tail recursion.
  - Evaluate OCaml expressions as substitution steps (`derivation`, `replace` mode).
- **Data structures and algorithms:** `structure` with one `op` per sentence; a complexity `table`; Manim `sorting` or `graph_traversal` for the run-through.
- **Discrete math:**
  - a small instance (n = 3) before the general theorem;
  - proofs as `proof` with a `why` on every step;
  - induction with base, hypothesis and step coloured consistently (the Manim `number_line` template has an `induction` arg).
- **Calculus and linear algebra:** `plot` (tangent, Riemann, sweep) and the Manim `function_plot` and `matrix_transform` templates. Every formula is followed by real numbers plugged in.
- **Finance and accounting:**
  - one running example company or cash flow across chapters;
  - `timeline` for cash flows;
  - theme `ledger`;
  - units on every number.

## 4. Review checklist

- [ ] The topic table is in `outline.md` and the minutes sum to the target ± 5%.
- [ ] Each chapter: an exam-style hook, ≥ 1 worked example from the user's files, the trap as a `compare`, a `quiz`, a `recap`.
- [ ] A `page` from the user's material at least once per chapter.
- [ ] Pretest answered; cumulative quiz interleaved; summary sheet legible as a screenshot.
- [ ] The delivery note lists what was cut and where to read it.
