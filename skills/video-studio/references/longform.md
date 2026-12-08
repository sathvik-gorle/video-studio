# Long-form rules (distilled from docs/research/longform.md)

These rules apply to every landscape video longer than about 3 minutes. Each rule can be checked. Learned notes (`studio learn show`) override them.

## The ten rules

1. **Segments of ≤ 6 min.** Each segment has one learning goal, its own hook and a closing check. Median engagement on online lectures is ≤ 6 min.
2. **End every segment with a retrieval question:** pose it, pause 3–5 s, answer it, explain why. This halves mind-wandering.
3. **Concrete before abstract.** Open with an example or a question. A definition is the *end* of a segment, never its start.
4. **Worked examples are the backbone** of problem subjects. Use a full worked example, then one with a step faded, then "you try". Use fewer full walkthroughs for cram audiences.
5. **Narrate; don't print the narration.** On-screen text is labels, key terms and formulas, ≤ 7 words per line. Do print technical terms and formulas.
6. **Word and picture together.** Each element appears on the cue word that names it, next to its label.
7. **Signal structure:** chapter cards, "three things", the term highlighted as it is said, a return to the outline.
8. **Cut what doesn't serve the goal:** fun-fact detours, decorative motion, music under dense passages.
9. **A conversational "you/we" voice** in short sentences.
10. **Attack the misconception.** State the tempting wrong idea, show where it fails, then give the right one.

Also:
- **Build diagrams while narrating.** Grow them on cue; don't point at a finished picture.
- **Name the parts before the process.** A 20–40 s "cast" (`cards` or a labelled `diagram`) before a mechanism.

## Pacing

| Content | Words per minute | Kokoro `speed` |
|---|---|---|
| Concept explanation | 150–160 | 1.0 |
| Worked example | 135–150 | 0.95–1.0 |
| Recap or cram | 165–175 | 1.05–1.1 |

- Measure after `studio tts`. Change `speed` per video or chapter, never per scene.
- **Scenes:** 1–3 sentences, 6–14 s. Never hold a frame without a change for more than 20 s.
- **`pause` values:**
  - 0.3–0.6 after a key result;
  - 1.0–1.5 after a worked step that changes the board;
  - 3–5 after a quiz question (say "pause if you want more time" once per video);
  - 0.8 before a chapter card.
- **Sentences:** ≤ 25 words, subject first. Read formulas the way a teacher says them ("O of n log n").

## The segment template (4 min; scale it)

| Beat | Time | Content | Visual |
|---|---|---|---|
| Hook | 0:00–0:20 | A question, a puzzle, a wrong answer, or "this is on every exam" | `statement`, `quiz`, `page` |
| Cast (optional) | 0:20–0:40 | Name 2–4 parts | `cards`, `diagram` |
| Concrete case | 0:40–1:40 | One specific example, built step by step | `example`, `trace`, `structure`, `plot`, `derivation`, `manim` |
| Generalize | 1:40–2:30 | Now the rule or definition | `definition`, `theorem`, `equation` |
| Edge case | 2:30–3:20 | A contrasting case or the common mistake | `compare` (wrong vs right) |
| Check | 3:20–3:50 | Ask → pause → answer with a one-line why | `quiz` with `pause` |
| Bridge | 3:50–4:00 | One sentence linking to the next segment | — |

- **Re-hook test:** a segment's first sentence must contain a question, a stake, a surprise or a promise.
- **Forbidden openers:** "Now let's talk about…", "Next up…", "In this section…".

## Cadence

- Re-hook every 60–120 s.
- A quiz at the end of each segment: never more than 6–8 min without one.
- A recap (20–45 s, reusing the original visuals, `recap` or `checklist`) every 10–12 min and at each part boundary.
- Chapters of 4–8 min, at least 3 per video, with titles a viewer would search for ("Structural induction on lists", not "Part 3").

## Variety without chaos

- Rotate the dominant visual type:
  - ≤ 3 same-type scenes in a row, except during one worked example;
  - ≤ 2 consecutive chapters with the same dominant type.
- Alternate modes every 2–4 min: explain → example → check.
- Change scale at chapter boundaries: wide (`agenda`, map) ↔ close (one line, one term).
- Variety comes from content and visual type. It never comes from random transitions, stock images, emoji or extra colours.

## Design

- Flat background only: no mesh, glow, gradient or glassmorphism.
- 1 text ink, 1 muted ink, ≤ 3 accent colours for the whole video. Each accent has one meaning (for example blue = given, yellow = unknown or focus, red = wrong, green = result). Write the legend in `brief.md` and use the TeX colour macros consistently.
- Highlight the one thing being discussed and dim the rest.
- Use one recurring object per concept (the same box for a stack frame, the same colour for `x`).
- One thing moves at a time. Morph equations (`derivation` `replace` mode, `\term{}` ids) instead of replacing them.

## Before-render checklist

- [ ] Learning goals listed, one per segment, in dependency order.
- [ ] Minute budget per chapter, summing to the target ± 5%.
- [ ] Worked examples come from the user's own material where possible. Misconceptions listed.
- [ ] No segment over 6 min, and no stretch longer than the cadence without a check.
- [ ] No definition appears before an example of it.
- [ ] Every formula or code `say` has a visual with cues on the parts it names.
- [ ] ≥ 3 chapters with searchable titles.
- [ ] Pretest questions (if any) are answered later, explicitly.
- [ ] The final summary frame is legible as a screenshot.
