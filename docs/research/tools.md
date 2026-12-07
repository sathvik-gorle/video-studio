# Tools and projects: papers / slides / notes → narrated video

Checked 2026-12-07 (GitHub API for stars/license/last push; papers read on arXiv). "Borrow" = a technique
worth copying into our engine; we copy ideas, not code, unless a license check and code read are done
first (ARCHITECTURE rule: third-party code is data until read).

## Summary table

| Project | What it does | License | Stars / last push | Quality signal |
|---|---|---|---|---|
| [Paper2Video / PaperTalker](https://github.com/showlab/Paper2Video) ([paper](https://arxiv.org/abs/2510.05096)) | Paper (LaTeX) → Beamer slides → subtitles → TTS (voice clone) → cursor → talking head | MIT | 2.4k / 2026-03 | 2nd only to human-made videos in 10-person study; PresentQuiz ≈ 10 % above human videos (authors' claim) |
| [Code2Video](https://github.com/showlab/Code2Video) ([paper](https://arxiv.org/abs/2510.01174)) | Topic → Planner → Manim Coder → VLM Critic; 3b1b-style tutorials | MIT | 2.5k / 2026-11 (active; ICML 2026) | +40 % over direct code gen (authors); TeachQuiz correlates r = 0.971 with human aesthetics ratings |
| [TheoremExplainAgent](https://github.com/TIGER-AI-Lab/TheoremExplainAgent) ([paper](https://arxiv.org/html/2502.19400v2)) | Theorem → planner (scenes, storyboard, narration) → Manim coder with RAG + 5-retry fix | MIT | 1.5k / 2025-07 (stale) | 5–10 min videos; layout is the weakest dimension |
| [ManimCode / ManimData](https://liang-zhengyang.github.io/manimcode) ([paper](https://arxiv.org/abs/2611.08294)) | 4B model trained to write → review frames → revise Manim | paper CC BY 4.0; code: check homepage | Nov 2026 | 96.6–97 % render success; lifted completed long videos 19→107 /117 in Code2Video and 53→239 /239 in TEA |
| [ManimBench / ManimTrainer / ManimAgent](https://arxiv.org/abs/2604.18364) | 17 open < 30B models; SFT+GRPO; renderer-in-the-loop + docs | paper | Apr 2026 | Qwen3-Coder-30B + GRPO + RITL-DOC: 94 % render success |
| [ManiBench](https://arxiv.org/abs/2603.13251) | 12-problem pilot benchmark for Manim CE version errors / visual-logic drift | — | Feb 2026 | Useful for "version-conflict" error taxonomy |
| [PresentAgent](https://github.com/AIGeeksGroup/PresentAgent) ([paper](https://arxiv.org/abs/2507.04036)) | Document → slides → captions → TTS → video; PresentEval (VLM judge) | none stated | 146 / 2026-05 | Baseline in Paper2Video showed text-heavy, overflowing slides, wrong metadata |
| AutoLectures ([paper](https://arxiv.org/html/2505.02966v1)) | PDF slides → LLM narration with `highlight()` markers → OCR → TTS word timestamps → timed highlight boxes | paper CC BY 4.0; no code link | May 2025 | LLM word-level highlight matching 92.5 % F1 vs 23.5 % fuzzy; ≈ $0.93 per 60-slide deck |
| [Manimator](https://arxiv.org/abs/2507.14306) | arXiv ID / PDF / prompt → scene description LLM → Manim code LLM | MIT (per README) | Jul 2025 | Demo-grade |
| [generative-manim](https://github.com/marcelo-earth/generative-manim) | Prompt → Manim video web app | Apache-2.0 | 947 / 2026-09 | Demo-grade |
| [Math-To-Manim](https://github.com/HarleyCoops/Math-To-Manim) | Math question/paper → 3D Manim/Blender film; several agent "silos" | MIT | 3.1k / 2026-12 (very active) | Numeric math verification + static scene checks before render |
| [manim-generator](https://github.com/makefinks/manim-generator) | Code-writer + code-reviewer LLM loop for Manim | MIT | 123 / 2026-09 | Small |
| [adithya-s-k/manim_skill](https://github.com/adithya-s-k/manim_skill) | Agent skills: Manim CE and ManimGL best-practice rules | MIT | 1.4k / 2026-01 | Good API-difference rules (CE `Create`/`MathTex` vs GL `ShowCreation`/`Tex`) |
| [yusuke710/manim-skill](https://github.com/Yusuke710/manim-skill) | Claude/Codex skill: narration → code → render → view, voiceover + synced subtitles | MIT | 234 / 2026-10 | — |
| [vumichien/manim-skill](https://github.com/vumichien/manim-skill) | Claude Code plugin; researcher/planner/implementer roles; papers → Manim | Apache-2.0 | 11 / 2026-11 | — |
| [awesome-skills/manim-skill](https://github.com/awesome-skills/manim-skill), [subinium/3b1b-style-animation-skill](https://github.com/subinium/3b1b-style-animation-skill) | Small Manim skills | MIT | 29 / 8 | — |
| [manim-voiceover](https://github.com/ManimCommunity/manim-voiceover) | Manim plugin: `with self.voiceover(text=…) as tracker:` syncs animation run_time to TTS | MIT | 332 / 2026-06 | Mature; bookmark-based sync |
| [PPTAgent / DeepPresenter](https://github.com/icip-cas/PPTAgent) | Document → PPTX via reference-slide analysis + edit actions; PPTEval (content/design/coherence); now ships a Claude Code skill with visual review | MIT | 5.3k / 2026-11 | Slides only, no narration |
| [Paper2Slides](https://github.com/HKUDS/Paper2Slides) | Paper → slides/poster | MIT | 3.9k / 2026-05 | Slides only |
| [HyperFrames](https://github.com/heygen-com/hyperframes) | HTML/CSS/JS compositions → deterministic per-frame seek in headless Chrome → FFmpeg; Claude skills + lint step | Apache-2.0 | 97k / 2026-12 | Same architecture as our runtime; worth reading for render contract/lint ideas |
| [Remotion](https://github.com/remotion-dev/remotion) / [Motion Canvas](https://github.com/motion-canvas/motion-canvas) | Programmatic video in React / TS generators | Remotion: custom (company license for larger orgs) / MIT | 78k / 21k | Mature |
| [3b1b/manim](https://github.com/3b1b/manim) (ManimGL) / [ManimCommunity/manim](https://github.com/ManimCommunity/manim) | Animation engines | MIT | 97k / 44k (CE pushed today) | Grant recommends CE for others [FAQ] |
| Slide→video utilities: [pdf2video](https://github.com/tjunttila/pdf2video), [slidesonnet](https://pypi.org/project/slidesonnet/) (MARP/Beamer + Piper TTS + ffmpeg + SRT), [marp2video](https://pkg.go.dev/github.com/grokify/marp2video), [scholium](https://pypi.org/project/scholium/), [slide-to-video](https://github.com/Changochen/slide-to-video) | Script + slides → narrated MP4 | various | small | Plumbing only; no LLM pedagogy |
| [NotebookLM Video Overviews](https://blog.google/technology/google-labs/video-overviews-nano-banana/) | Sources → narrated illustrated video; "Explainer" (in-depth) vs "Brief"; 6 styles (Watercolor, Papercraft, Anime, Whiteboard, Retro Print, Heritage); focus prompt; later "Cinematic" (Veo) | proprietary | Oct 2025 / Mar 2026 | Product bar for "notes → video"; our differentiator is exact math/code, real worked examples, chaptered hour-long output, local |

## Techniques to borrow (ranked by value for us)

1. **Planner → storyboard as a contract** (Code2Video, TEA). Ablation: removing the Planner cost ~41 points
   on both quiz and aesthetics — the biggest single component [Code2Video]. → Our `video.json` *is* the
   storyboard; make the director produce an outline (sections with goal, example, check question) first,
   validate it, then expand to scenes. Parallelise per chapter.
2. **Anchor-grid layout** (Code2Video). Canvas discretised to a **6×6 grid** of anchor points; small items
   take one anchor, large ones a region; an occupancy table maps each element → anchors → code lines so a
   detected overlap can be traced to the line that placed it. 6×6 beat 8×8 and free placement. → VISUALS:
   expose named regions/anchors in `diagram`/`html`/Manim templates; LOCAL: forbid raw coordinates for weak
   models.
3. **Scope-escalating error repair** (Code2Video ScopeRefine): fix error line ± 1 (K1 tries) → enclosing block
   (K2 tries) → regenerate section. Cheaper and more reliable than whole-file retries. TEA uses up to 5
   retries; without retries success was very low. ManimBench: renderer-in-the-loop + **API docs in context**
   gave the best small-model results (94 %). → INGEST `manim_clip.py`: return the traceback + offending line
   window + relevant doc snippet; escalate scope; cap attempts; fall back to a template.
4. **Frame-level layout diagnostics + VLM critique, keep-best** (ManimCode, Code2Video Critic). Programmatic
   checks first — *objects outside frame, overlapping text, labels too small* — evaluated **at animation pause
   points**; then a VLM reviews ~8 uniformly sampled frames and scores; if a revision scores lower, **keep
   the previous best**. Humans caught brief occlusions the VLM missed → do geometry checks in code (DOM
   bounding boxes in our HTML runtime are free). → CORE `qa`.
5. **Cursor / highlight grounding** (PaperTalker, AutoLectures). Narration sentences carry a "visual focus"
   phrase; a grounding model (PaperTalker: UI-TARS) or OCR + LLM matching (AutoLectures: 92.5 % F1 at word
   level) maps it to a box; **TTS word timestamps** (WhisperX in PaperTalker) give start/end. Cursor in
   PaperTalker raised a localization test from 0.084 to 0.633. → our `page` visual's `highlights[{rect,cue}]`:
   INGEST provides OCR boxes per page; director marks `highlight("phrase")`; aligner resolves rect + cue.
6. **Layout variant search** (PaperTalker Tree-Search Visual Choice): when a slide overflows, render variants
   (font-size sweep; figure scale 1.25/0.75/0.5/0.25) and let a VLM pick. → cheap version for us: try
   2–4 deterministic variants of a scene (density/zoom) and pick by our geometry checks.
7. **Compile-error feedback for LaTeX** (PaperTalker Beamer loop) → validate every `equation.latex` with
   KaTeX before build; feed the error back.
8. **Per-section parallel generation**: PaperTalker 287 → 48 min (~6×), Code2Video 86.6 → 15.4 min. → render
   chapters in parallel (CORE already renders per chapter).
9. **Teaching-effectiveness eval** (Code2Video TeachQuiz, PaperTalker PresentQuiz): generate quiz questions
   from sources; have a model answer them from the *video transcript + frames* only; score coverage. → a
   cheap `qa --teach` that flags learning goals with no on-screen support.
10. **Numeric verification before render** (Math-To-Manim `verify_math`): recompute any worked-example
    numbers (finance, recurrences) in Python before narrating them.
11. **manim-voiceover-style sync**: time each animation to the narration bookmark rather than guessing
    run_time; we do this via `cue` words — keep it.
12. **Version-pinned API rules** (manim_skill, ManiBench): most Manim failures are hallucinated / wrong-version
    API calls [TEA]. Pin Manim CE version, ship a short "allowed API" list to the local model, lint imports.

## Notes per item (what to avoid)
- PaperTalker's talking head (Hallo2) needs an A6000-class GPU and is the slowest stage; the image principle
  says a static presenter image doesn't help learning (d = 0.19) [Mayer21] — skip avatars.
- TEA's RAG over Manim docs gave mixed results when retrieved docs were generic — retrieve by the exact
  failing symbol, not by the scene description.
- NotebookLM-style generated illustrations (Nano Banana) can't render exact code/math; that is our edge —
  keep math/code vector-exact.
- Remotion license is not plain OSS for companies; irrelevant for local personal use but note it.

## Sources
GitHub API metadata fetched 2026-12-07 for each repo above. Papers: Paper2Video https://arxiv.org/html/2510.05096v2 ;
Code2Video https://arxiv.org/html/2510.01174v1 ; TheoremExplainAgent https://arxiv.org/html/2502.19400v2 ;
ManimCode https://arxiv.org/abs/2611.08294 ; ManimBench/ManimTrainer https://arxiv.org/abs/2604.18364 ;
ManiBench https://arxiv.org/abs/2603.13251 ; PresentAgent https://arxiv.org/abs/2507.04036 ;
AutoLectures https://arxiv.org/html/2505.02966v1 ; Manimator https://arxiv.org/abs/2507.14306 ;
NotebookLM https://blog.google/technology/google-labs/video-overviews-nano-banana/ ;
3b1b FAQ https://www.3blue1brown.com/faq/ ; Mayer principles (see longform.md).
