---
name: paper-explainer
description: Turn a research paper (an AI/ML or technical paper, arXiv id or URL, or PDF) into a 3Blue1Brown-style animated explainer - a hook question, intuition on a toy example, equations built term by term, the key figure rebuilt and then shown as evidence, honest results and limitations. Use when the user says explain this paper, make a video about this arXiv paper, a paper explainer or walkthrough, or hands over a paper PDF and wants a video.
---

# Paper explainer: distil a paper, don't summarize it

This skill runs the **video-studio** loop (read its SKILL.md for the commands) with paper structure. Mode name: `paper`.

## Defaults (don't ask)

| Item | Default |
|---|---|
| Length | 8–15 min standard explainer. 20–30 min chaptered deep version if the user says "deep", "full", "every detail", or the method has 3+ distinct parts |
| Theme | `slate` for math-heavy papers, `editorial` for essay-like ones, `blueprint` for systems and architectures |
| Voice | `am_michael` or `bm_george` at 1.0 |
| Music | `focus` at 0.10 |
| Genre | an expert conveying knowledge (3Blue1Brown, StatQuest). Not news, and not a read-the-PDF walkthrough |

## Steps

1. **Recall** (`studio learn show`, `presets.paper` in `~/VideoStudio/prefs.json`), then `studio new "<short-paper-name>" --format landscape --theme slate`.
2. **Ingest:** `studio ingest <project> <arXiv id | URL | PDF> --plan --minutes <N>`. Read `sources/pack.md`, the figures and equations in `sources/pack.json`, and `sources/plan.md`.
   - Copy the title, authors, venue and year from the pack. Never generate them.
   - Look things up on the web only for context the paper assumes (prior work, baseline definitions). Note the URLs in `research.md`.
3. **Before any scene,** write the **one-sentence key idea** and the **hook question** into `brief.md`, then:
   - choose a **toy example** you will reuse through intuition, method, equation and figure: 3–5 tokens, 2-D points, a 3×3 matrix;
   - fix a **colour legend** for the paper's main objects (≤ 3 accents, for example Q yellow, K blue, V green) and use it everywhere.
4. **Outline** with the structure and minute shares in [paper-playbook.md](references/paper-playbook.md). Use pedagogical order, not the paper's section order.
5. **Write the spec** (chapter files for the deep version), following the equation recipe and the figure recipe in the playbook.
6. **TTS → preview → look → fix → make → QA → deliver.** At delivery, map the video's chapters to the paper's sections and pages so the viewer can read the paper next.

## Non-negotiables

- **The hook is a question or a demo.** Never read the title, the authors or the abstract, never list contributions, and never open with "In this paper, the authors propose…".
- **No symbol before its name.** At most 2 new symbols per scene. The picture comes before the equation.
- **The key figure is rebuilt natively first** (`network`, `diagram`, `flow`, or a Manim template). Then show the original (`figure` with `callouts`, or `page` with `highlights`) as evidence.
- **Results:** state the baseline and what the metric means. Show ≤ 3 numbers or one chart, with the table number cited. Copy the numbers from the pack; never invent them.
- **Limitations are mandatory.** No hype.
- **Check questions:** at least 1 for 8–15 min, at least 3 for 20–30 min.

Useful visuals: `network` (`kind`: mlp | blocks | attention), the Manim templates `attention`, `neural_network`, `gradient_descent`, `matrix_transform` and `distribution`, plus `derivation`, `equation` with `notes`, `figure`, `page`, and `chart`.
