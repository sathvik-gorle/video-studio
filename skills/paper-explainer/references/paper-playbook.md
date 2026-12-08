# Paper playbook

Distilled from `docs/research/paper-explainers.md`. The long-form rules in video-studio `longform.md` also apply.

## 1. Structures

### Standard (8–15 min)

| # | Segment | Share | 12-min example | Content |
|---|---|---|---|---|
| 1 | Hook | 0.06 | 0:45 | The result or failure that makes you care, *shown*: the headline figure, or the problem failing |
| 2 | Problem | 0.12 | 1:25 | The task, what people did before, exactly where it breaks. One concrete failing example |
| 3 | Cast + intuition | 0.18 | 2:10 | Name 2–4 components. The key idea in one sentence, with an analogy or the toy example, before any equation |
| 4 | Method | 0.30 | 3:35 | Build it piece by piece on the toy input. Each equation arrives after its picture (§3) |
| 5 | Key figure | 0.08 | 1:00 | Rebuild the central figure natively and walk it, then show the original page with highlights |
| 6 | Results | 0.12 | 1:25 | 1–3 numbers or one chart answering the hook. The baseline and the metric explained |
| 7 | Limitations | 0.08 | 1:00 | What it doesn't do; cost; open questions |
| 8 | Check + recap | 0.06 | 0:40 | 1–2 questions ("why must the mask be causal?"); the key idea again in one sentence |

### Deep (20–30 min, chaptered)

| Chapter | Share | Notes |
|---|---|---|
| Hook + roadmap | 0.05 | Show the chapter list |
| Background you need | 0.15 | Only prerequisites used later, each with its own check. Skip for experts |
| Problem + prior approaches | 0.10 | Include why the obvious fix fails |
| Key idea (intuition) | 0.15 | The toy version, end to end |
| Method in full | 0.25 | 2–3 chapters of ≤ 6 min, each with a check. Real dimensions and notation now |
| Experiments | 0.12 | The main table or chart, plus 1 ablation showing *which part matters* |
| Limitations + reading guide | 0.10 | Map the video's sections to the paper's sections and pages |
| Recap + quiz | 0.08 | 3 interleaved questions |

## 2. Hooks (pick one)

1. **Surprising capability:** show the output and ask how it is possible.
2. **The failure:** a prior method failing on a simple input.
3. **The number:** one stat that matters (`stat`), then "the trick is surprisingly simple".
4. **The question as title:** "Why does attention need three matrices?"

## 3. Equation → animation recipe

1. **Picture first:** run the operation on the toy example with real numbers.
2. **Name the parts:** label the picture with the symbols the equation will use, in their legend colours.
3. **Write the equation in the same colours, term by term on cue.** Use `equation` with `notes` cued to each term, a `derivation` with `\term{id}{…}`, or the Manim `equation_chain` template.
4. **Point:** highlight each term while saying what it *does* ("this dot product scores how well…").
5. **Transform, don't replace:** morph to the next form (`derivation` `"mode": "replace"`, with the same `\term` ids).
6. **Plug the toy numbers back in** once, with the result on screen.
7. **One sentence on what the equation does.**

Notation:
- ≤ 2 new symbols per scene.
- Use words for symbols that appear once.
- Drop indices the explanation doesn't need: write `softmax(QKᵀ/√d)` before the fully indexed form.
- Keep the paper's notation for anything viewers will look up. If you simplify, show the mapping once.
- Show shapes as labelled boxes (`n × d`). Real sizes appear only in the full-scale pass.

## 4. Architecture figure → sequence

1. Get the figure from `pack.json` `figures[]`, but **rebuild** it (`network` blocks, `diagram`, `flow`, Manim `neural_network` or `attention`). Don't just pan over the image.
2. Start with the outer black box: input → [model] → output, with a real example input and output.
3. Open one box at a time, in data-flow order, dimming the rest.
4. Follow one datum (a token, a patch, a node) through every box, in the same colour.
5. For repeated blocks, build one fully, then show "× N".
6. Close on the original (`figure` with numbered `callouts`, or `page` with `highlights`), so the viewer can now read it.

Results tables → `chart` (`bar` or `hbar`): the method in the focus colour, baselines muted, ≤ 5 bars, say what "higher" means, cite the table number.

## 5. Failure modes

| Failure | Fix |
|---|---|
| Reading the abstract aloud | The abstract is for your planning only |
| Notation dump | §3, and ≤ 2 symbols per scene |
| Contribution-list opening | A problem-first hook |
| Text-heavy frames | ≤ 7 words per line, rebuilt visuals, `layout_issues.txt` clean |
| Wrong title, authors or venue | Copy them from `pack.json` |
| Manim errors | Templates only. Check them with `studio manim-test`. The fallback shows otherwise |
| All method, no "why" | An intuition beat before the method, and an ablation in the results |
| Hype | Limitations are mandatory; state the baseline |
| An illusion of understanding | The tempting wrong idea, then a check question |
| Too long for the content | Use the standard 8–15 min form unless the paper truly needs more |

## 6. Checklist

- [ ] One-sentence key idea written first. Every scene serves it or a prerequisite.
- [ ] The hook is a question or demo, not metadata.
- [ ] One toy example, reused through the intuition, method, equation and figure beats.
- [ ] Colour legend fixed (≤ 3 accents).
- [ ] Every equation follows §3.
- [ ] The key figure is rebuilt, then the original is shown with highlights.
- [ ] Results: baseline and metric explained, ≤ 3 numbers, copied from the pack.
- [ ] Limitations stated.
- [ ] Check questions: ≥ 1 (standard) or ≥ 3 (deep).
- [ ] Title, authors and venue/year correct, on the first `page` shot or the outro.
