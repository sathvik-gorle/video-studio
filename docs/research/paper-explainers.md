# Research-paper explainer playbook (3Blue1Brown-leaning)

For the director writing `video.json` from a paper's `pack.json` (sections, figures, equations). Read
`longform.md` first — its pacing, segment, quiz and visual-design rules all apply. Source keys at the end;
`(heuristic)` = practitioner convention / our inference.

## 0. What a good paper explainer is

A paper explainer is **distillation**, not summary: "good explanations often involve transforming the idea"
[Distill17]. The paper's order (abstract → related work → method → experiments) is the *logical/publishing*
order; the video uses *pedagogical* order — "pedagogical order often differs from logical order"
[3b1b-FAQ]. A video "is there to answer something once someone has a question" [Dwarkesh-GS], so the
paper's problem must become a question the viewer holds before any method appears.

The genre choice changes pacing [3b1b-FAQ "know your genre"]: we default to *expert conveying
knowledge* (3b1b, StatQuest), not *journalist summarizing a breakthrough* (fast news), nor *reading group*
(Yannic-style walk through the PDF, 30–60 min).

## 1. Structure with minute budgets

### 1a. Standard explainer (8–15 min)
| # | Segment | Share | 12-min example | What happens |
|---|---|---|---|---|
| 1 | Hook | 0.06 | 0:45 | The result or failure that makes you care, shown, not stated ("this model sorts a list it has never seen — how?"). Show the paper's headline figure *or* a demo of the problem. |
| 2 | The problem | 0.12 | 1:25 | What task, what did people do before, where exactly it breaks. A concrete failing example. |
| 3 | Cast + intuition | 0.18 | 2:10 | Name the 2–4 components (pre-training [Mayer21]); the one-sentence key idea with an analogy or toy example — before any equation. |
| 4 | Method | 0.30 | 3:35 | Build the architecture/algorithm piece by piece on a toy input (tiny dims, 3–5 tokens, 2-D points). Each equation arrives *after* the picture it describes (§3). |
| 5 | The key figure | 0.08 | 1:00 | Re-create the paper's central figure natively and walk it; then show the original page (`page` + highlights) as evidence. |
| 6 | Results | 0.12 | 1:25 | 1–3 numbers or one chart that answers the hook's question; say what the baseline is and what the metric means. |
| 7 | Limitations & context | 0.08 | 1:00 | What it doesn't do, open questions, cost; honest. |
| 8 | Check + recap | 0.06 | 0:40 | 1–2 questions ("why does the mask need to be causal?"); the key idea in one sentence. |

### 1b. Deep explainer (20–30 min) — chaptered
| Chapter | Share | Notes |
|---|---|---|
| Hook + roadmap | 0.05 | Show chapter list. |
| Background you need | 0.15 | Only prerequisites actually used later; each as a mini-segment with its own check. Skip if the viewer is expert (expertise reversal [Kalyuga07]). |
| Problem & prior approaches | 0.10 | Including why the obvious fix fails (refutation [Muller08]). |
| Key idea (intuition) | 0.15 | Toy version end to end. |
| Method in full | 0.25 | 2–3 chapters ≤ 6 min, each with a check. Real dimensions/notation now. |
| Experiments | 0.12 | Main table/chart + 1 ablation that shows *which part matters*. |
| Limitations, follow-ups, how to read the paper | 0.10 | Map the video's sections to paper sections/page numbers so viewers can read it. |
| Recap + quiz | 0.08 | 3 interleaved questions. |

Length reference: 3Blue1Brown's GPT lesson runs as ordered sections (what is GPT → tokens → attention
block → MLP → embedding → unembedding → softmax → overall structure) with concrete GPT-3 numbers and a
running weight tally, quizzes between sections, and a recap leading to the next lesson [3b1b-GPT].
Yannic Kilcher's read-the-PDF format typically runs 30–35 min [YK]. Automated systems: TheoremExplainAgent
targets > 5 min (≈ 5–10 min) [TEA]; Paper2Video's author-recorded conference talks are the benchmark
reference [P2V].

## 2. Hook patterns that work (pick one)
1. **Surprising capability**: show the output; ask how it's possible.
2. **The failure**: show a prior method failing on a simple input.
3. **The number**: one stat that matters (`stat` visual), then "the trick that got there is surprisingly simple".
4. **The question in the title**: "Why does attention need three matrices?"
Never: read the title/authors/abstract, list contributions, or say "In this paper, the authors propose…" first.

## 3. Turning equations into animation sequences

Recipe for each important equation (heuristic, grounded in contiguity/pre-training/signaling [Mayer21]
and "concrete before abstract" [3b1b-FAQ]):
1. **Picture first**: show the operation on a toy example (actual numbers, 3×3 matrix, 4 tokens).
2. **Name the parts**: label the picture's elements with the symbols the equation will use, in their
   semantic colours (e.g. Q yellow, K blue, V green — keep for the whole video).
3. **Write the equation** in those same colours, *built term by term* on cue (`equation` with `notes` cues,
   or Manim `MathTex` with indexed parts).
4. **Point**: highlight each term while saying what it does in words ("this dot product scores how well…").
5. **Transform** the equation to the next form by morphing matching symbols, not by replacing.
6. **Plug numbers back in** once — same toy example → result on screen.
7. **One sentence summary** of what the equation *does* (not what it is).

Notation rules:
- Introduce at most **2 new symbols per scene**; never show a symbol before it's been named
  (notation dump = #1 failure).
- Prefer words over symbols when the symbol is used once. Drop indices/subscripts the explanation doesn't
  need (write `softmax(QKᵀ/√d)` before `softmax_j(q_i·k_j/√d_k)`).
- Keep the paper's notation for things viewers will look up; say once when you simplify.
- Dimensions: show shapes as labelled boxes next to the matrix (`(n × d)`), real values only in the
  "full scale" pass.
- "Abstractions and notation are the user interface of research" [Distill17] — if the paper's notation is
  bad, a cleaner one is allowed; show the mapping once.

## 4. Turning an architecture figure into a sequence

1. Extract the figure (pack `figures[]`), but **rebuild** it as `diagram`/`flow`/`manim`/`html` — don't just
   pan over the PDF image.
2. Start with the **outermost black box**: input → [model] → output, with a real example input/output.
3. **Open one box at a time** (zoom into it); everything else dims. Order = data-flow order, not figure
   layout order.
4. Follow **one example datum** through every box (a token, an image patch, a node) — the same object,
   same colour, moving.
5. Repeated blocks: build one fully, then show "× N" by stacking ghosts.
6. Close by showing the **original figure** (`page` visual with highlight boxes on the parts just
   explained) so the viewer can now read it. This is the "key figure" beat.

Results tables → `chart` (bar/hbar) with the proposed method in the focus colour, baseline muted; ≤ 5 bars;
say what higher/lower means; cite table number.

## 5. Failure modes (and the fix)

| Failure | Seen in | Fix |
|---|---|---|
| Reading the abstract/intro aloud | common in auto-generated videos | Abstract is only for your planning; script starts from the hook. |
| Notation dump (full equation before meaning) | — | §3 recipe; ≤ 2 new symbols/scene. |
| Contribution-list opening | academic talks | Problem-first hook. |
| Text-heavy slides, overflow | PresentAgent baselines in [P2V] | ≤ 7 words/line, rebuild visuals, layout checks. |
| Wrong titles/authors/affiliations | [P2V] baselines | Copy metadata from `pack.json`, never generate. |
| Overlapping labels, occlusion, empty regions | most common visual defect in [TEA], [Code2Video] | Anchor grid + frame checks (tools.md). |
| Hallucinated Manim API / LaTeX errors | most common render failure [TEA] | Templates first; repair loop; version-pinned docs. |
| All method, no "why it works" | — | Intuition beat before method; ablation in results. |
| Uncritical hype | — | Limitations beat is mandatory; state the baseline. |
| Polished but no learning (illusion of understanding) | [Muller08] | Include the tempting wrong idea and a check question. |
| Video too long for its content | completion drops with length [Code2Video human study], [Guo14] | Use 1a unless the paper truly needs 1b. |

## 6. Checklist (paper)
- [ ] One-sentence key idea written before anything else; every scene serves it or a prerequisite.
- [ ] Hook is a question/demo, not metadata.
- [ ] Toy example chosen and reused through method, equation and figure beats.
- [ ] Colour legend for the paper's main objects (≤ 3 accents) fixed.
- [ ] Every equation follows §3; no symbol before its name.
- [ ] Key figure rebuilt, then shown original with highlights.
- [ ] Results: baseline + metric meaning stated; ≤ 3 numbers.
- [ ] Limitations stated; claims match the paper (no invented numbers — copy from pack).
- [ ] ≥ 1 check question (8–15 min), ≥ 3 (20–30 min).
- [ ] Title, authors, venue/year correct and on the outro or first `page` shot.

## Sources
- [Distill17] Olah & Carter, *Research Debt*, Distill 2017. https://distill.pub/2017/research-debt/
- [3b1b-FAQ] https://www.3blue1brown.com/faq/ ; [3b1b-GPT] https://www.3blue1brown.com/lessons/gpt
- [Dwarkesh-GS] Grant Sanderson interview, Dwarkesh Podcast. https://www.dwarkesh.com/p/grant-sanderson
- [Mayer21] https://www.unh.edu/teaching-learning-resource-hub/sites/default/files/media/2023-06/itow-research-based-principles-for-designing-multimedia-instruction-mayer.pdf
- [Kalyuga07] https://www.uky.edu/~gmswan3/EDC608/Kalyuga2007_Article_ExpertiseReversalEffectAndItsI.pdf
- [Muller08] https://thejournal.com/articles/2015/05/05/watching-videos-does-not-necessarily-lead-to-learning.aspx
- [Guo14] https://www.cs.rochester.edu/hci/pubs/pdfs/edX-MOOC-video-production-and-engagement_LAS-2014.pdf
- [P2V] Show Lab (NUS), *Paper2Video*, arXiv 2510.05096. https://arxiv.org/html/2510.05096v2
- [TEA] Ku et al., *TheoremExplainAgent*, ACL 2025. https://arxiv.org/html/2502.19400v2
- [Code2Video] https://arxiv.org/html/2510.01174v1
- [YK] Yannic Kilcher paper-explained episodes (e.g. Jukebox 33:46, ResNet 31:21). https://rosetta.to/u/yannickilcher/jukebox-a-generative-model-for-music-paper-explained
- StatQuest approach (simple worked examples, step by step, pictures over jargon): https://towardsdatascience.com/interviewing-statquests-founder-and-ceo-josh-starmer-6f96fe71ec25
