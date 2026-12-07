# Long-form educational video playbook (lecture review, exam cram, slides, deep dives)

Audience: the **director** (Claude or a local LLM) that writes `video.json`. Everything here is a rule you
can check. Source keys like `[Guo14]` are listed at the end; `(heuristic)` marks rules that come from
practitioner convention or our own inference rather than a study — follow them, but they may be tuned by
user feedback (`studio learn`). Presets with exact numbers live in `longform-presets.json`.

---

## 0. The ten rules that matter most

| # | Rule | Why (source) |
|---|------|--------------|
| 1 | **Chunk into segments of ≤ 6 min.** A long video is a chain of ≤ 6-min units, each with one learning goal, its own mini-hook and a closing check. | Median engagement was ≤ 6 min regardless of video length; viewers often stopped before halfway through videos > 9 min [Guo14]. Segmenting: d = 0.67, 7/7 tests [Mayer21]. |
| 2 | **Put a retrieval question at the end of every segment** (pose → pause 3–5 s → answer → why). | Interpolated tests in a 21-min lecture split into ~5-min parts cut mind wandering about in half, tripled note-taking and improved retention; breaking it up with re-study did *not* help [Szp13, Gazette13]. Practice testing is rated "high utility" [Dun13]. |
| 3 | **Concrete before abstract. Never open with a definition.** Example or question first; the definition is the *ending point* of a segment. | [3b1b-FAQ]: "Give examples before general frameworks"; definitions are "an ending point". |
| 4 | **Worked examples are the backbone** for problem-based subjects (proofs, recurrences, OCaml/Java code tracing, finance calculations). Show full worked example → partially worked (fade a step) → viewer tries one. | Worked-example effect; fading of solution steps [Renkl04]; benefit shrinks for experts (expertise reversal) [Kalyuga07] — so exam-cram audiences get fewer full walk-throughs, more "try it". |
| 5 | **Narrate; don't put the narration on screen.** On-screen text = labels, key terms, formulas, ≤ 7 words per line. | Modality d = 1.00 (18/19) [Mayer21]; redundancy: adding on-screen text to narrated graphics doesn't help [Mayer21]. Exception: technical terms and formulas *should* be printed [Mayer21 boundary conditions]. |
| 6 | **Word and picture at the same moment and the same place.** Each visual element appears on the cue word that names it, next to its label. | Temporal contiguity d = 1.31 (8/8); spatial contiguity d = 0.82 (9/9) [Mayer21]. |
| 7 | **Signal structure constantly**: chapter cards, "three things", highlight the term being said, outline returns. | Signaling d = 0.70 (26/28) [Mayer21]. Students re-watch and skim tutorials; big visual signposts help [Guo14]. |
| 8 | **Cut everything that doesn't serve the goal** (fun facts, decorative motion, background music under dense passages). | Coherence d = 0.86 (18/19) [Mayer21]; "every movement on the screen should be deliberate" [3b1b-FAQ]. |
| 9 | **Conversational "you/we" voice**, short sentences. | Personalization d = 1.00 (13/15) [Mayer21]; note boundary: weaker for long lessons and experienced learners. |
| 10 | **Attack the misconception explicitly** (state the wrong idea, show why it fails, then the right one). | Refutation/dialogue videos beat clear exposition, d ≈ 0.8; clear expository videos made students *feel* they understood while learning little [Muller08]. |

Also: **build diagrams while narrating** (draw/grow them) rather than pointing at a finished picture — students
learned more from an instructor drawing as she lectured than gesturing at pre-drawn graphics [Mayer21,
citing Fiorella & Mayer 2016]. Khan-style continuous drawing outperformed slides and code screencasts
[Guo14]. **Name the parts before the process** (a 20–40 s "cast of characters" before a mechanism) — pre-training
d = 0.78 (10/10), not needed for advanced learners [Mayer21].

Myth to ignore: "attention collapses after 10 minutes" — reviews find the primary data don't support a
fixed 10–15 min limit [Wilson07, Bradbury16]. The *6-minute* figure is an engagement finding from online
video [Guo14], which is the one we design for.

---

## 1. Pacing and voice

- **Words per minute.** edX lecture speech averaged 156 wpm (range 48–254); faster, energetic speakers were
  *more* engaging and students followed 254 wpm when the content was also on screen [Guo14]. With Kokoro
  (no real enthusiasm) don't chase speed; use: concept explanation **150–160 wpm**, worked examples
  **135–150 wpm** (viewer must follow steps), recaps/cram **165–175 wpm**. Kokoro `speed` 0.95–1.1.
  Measure: `words(say) / audio_seconds * 60` after `tts`; adjust `speed` per chapter, not per scene.
- **Scene length.** 1–3 sentences per scene (spec). Target 6–14 s per scene; never hold a static frame
  > 20 s without a change on screen (a highlight, a new label, a step reveal) (heuristic, from Guo's
  "continuous visual flow" finding [Guo14]).
- **Pauses.** Use `pause` (not silence in TTS text):
  - 0.3–0.6 s after a key definition or result;
  - 1.0–1.5 s after a worked-example step that changes the board;
  - **3–5 s** after a quiz question ("pause the video if you want more time" said once per video);
  - 0.8 s before a chapter card.
  edX editors remove filler pauses because viewers can pause themselves [Guo14] — so no other pauses.
- **Sentence shape.** One idea per sentence; subject first; ≤ 25 words; numbers spoken as words a TTS
  reads cleanly ("O of n log n", "two to the k"). Read every formula out the way a teacher says it.

---

## 2. The segment (the atomic unit, 2–6 min)

Every segment uses this template. Times are for a 4-min segment; scale proportionally.

| Beat | Time | Content | Typical visual |
|------|------|---------|----------------|
| Hook | 0:00–0:20 | A question, a puzzle, a wrong answer, or "this shows up on every exam". Never a definition. | `title` / `statement` / `page` (exam question) |
| Cast (optional) | 0:20–0:40 | Name the 2–4 parts that the mechanism uses. | `cards`, labelled `diagram` |
| Concrete case | 0:40–1:40 | Walk one specific example step by step, building the visual. | `code` with `highlight` cues, `manim`, `diagram` with cues, `equation` with notes |
| Generalize | 1:40–2:30 | Now state the rule/definition/theorem — the ending point. | `statement` with `==payoff==`, `equation` |
| Second case / edge case | 2:30–3:20 | A contrasting or tricky example; the common mistake (refutation). | `compare` (wrong vs right), `code` |
| Check | 3:20–3:50 | One retrieval question → pause → answer with one-line why. | quiz pattern (§5) |
| Bridge | 3:50–4:00 | One sentence linking to the next segment ("so now we can ask…"). | — |

Segment opener rules (re-hook): every segment's first sentence must contain a question, a stake ("this is
the step most people lose points on"), a surprise, or a promise of a payoff. Forbidden openers: "Now let's
talk about…", "Next up…", "In this section…" (heuristic; consistent with signaling + Grant's "open with the
key exercise; don't put it at the end" [3b1b-FAQ]).

---

## 3. Whole-video structures with minute budgets

`share` = fraction of runtime. Presets JSON carries the same numbers.

### 3a. Lecture review — 10 min (one topic or one lecture)
| Segment | Share | Purpose |
|---|---|---|
| Cold open | 0.04 | Show the hardest question this video will let you answer. |
| Map | 0.03 | 3 parts, on one `bullets`/`flow` card. |
| Core segments ×2–3 | 0.75 | §2 template each, each ending in a check. |
| Mixed recap quiz | 0.12 | 2–3 interleaved questions across the segments. |
| Summary + next | 0.06 | `checklist` of 3–5 takeaways. |

### 3b. Lecture review — 30 min (one unit / 2–4 lectures)
| Segment | Share | Purpose |
|---|---|---|
| Cold open + map | 0.05 | Hook with an exam-style question; show the chapter list (it becomes the YouTube chapters). |
| Pretest | 0.03 | 2 quick questions the viewer can't answer yet ("hold onto these"). Prequestions reliably help the asked items (g ≈ 0.54) though barely the unasked ones [PreQ-meta23, Carpenter17]. Answer them later, explicitly. |
| Chapters ×4–6 (each 4–6 min) | 0.76 | Each chapter = 1–2 segments (§2). Chapter card at start. |
| Mid-video recap | 0.04 | At ~50%: 30–45 s "where we are" with the map, the chapter list ticking off. |
| Cumulative quiz | 0.08 | 3–5 interleaved questions, including the pretest questions. Interleaving mixed problem types improves math test scores (d ≈ 0.83 in a randomized classroom trial) [Rohrer20]. |
| Summary + "what to practice" | 0.04 | Checklist + the 3 problem types to drill. |

### 3c. Lecture review — 60 min (a whole midterm's worth; render via chapter files)
| Segment | Share | Purpose |
|---|---|---|
| Cold open + roadmap | 0.03 | Hook; full chapter list with timestamps on screen; say "use the chapters to jump". |
| Pretest | 0.02 | 3 questions spanning early, middle, late chapters. |
| Part 1 (foundations) | ~0.28 | 3–4 chapters. |
| Checkpoint 1 | 0.03 | Recap + 3-question quiz (interleaved). |
| Part 2 (core techniques) | ~0.28 | 3–4 chapters. |
| Checkpoint 2 | 0.03 | Recap + quiz, including 1 question from Part 1 (spacing). |
| Part 3 (applications / hardest) | ~0.22 | 2–3 chapters; most worked examples live here. |
| Final mixed exam set | 0.08 | 4–6 exam-style problems, worked briefly, mixed order. |
| Summary + cheat-sheet frame | 0.03 | One dense-but-organized frame designed to be screenshotted. |

Rules for 60 min: every chapter 4–8 min and independently watchable (re-state the one thing it depends on in
one sentence — viewers jump in via chapters; tutorials are re-watched and skimmed [Guo14]); at most
**8 min without a quiz**, **12 min without a recap**; each Part opens with a `title` card; vary the dominant
visual type across consecutive chapters (§6).

### 3d. Exam cram (15–30 min; priority over coverage)
| Segment | Share | Purpose |
|---|---|---|
| Triage open | 0.04 | "Here are the N things that are on this exam" — the ranked list. |
| Top items ×5–8 | 0.80 | Per item: exam-style question FIRST → attempt pause → solution → the trap → 1-line rule. Problem-first matches cramming viewers with prior exposure (expertise reversal: fewer full worked examples, more practice [Kalyuga07]). |
| Rapid-fire round | 0.10 | 6–10 one-line recall questions, 4–6 s each. |
| Last-minute sheet | 0.06 | Formulas/definitions frame + "common mistakes" `compare`. |

### 3e. Slides walkthrough (≈ 0.6–1.2 min per slide)
| Segment | Share | Purpose |
|---|---|---|
| Hook + agenda | 0.05 | Why this deck matters; agenda from the deck's section titles. |
| Slide blocks | 0.82 | Per slide: `page` visual with `zoom` to the region being discussed and `highlights` timed to the cue word (AutoLectures/PaperTalker technique, see tools.md). Every 3–5 slides, cut away from the slide to one *re-built* visual (diagram/equation/code redrawn natively) — the slide is evidence, the rebuild is the explanation. |
| Checks | 0.08 | One question per section of the deck. |
| Recap | 0.05 | Checklist. |
Rules: never read the slide text verbatim (redundancy [Mayer21]); explain what the slide doesn't say;
zoom so slide text is ≥ 28 px tall at 1080p; skip title/agenda/thank-you slides.

### 3f. Concept deep dive (12–25 min, one idea, 3b1b-style)
| Segment | Share | Purpose |
|---|---|---|
| The question | 0.08 | A puzzle the viewer can feel (a surprising result, a "why would that be true?"). |
| Naive attempt | 0.12 | The obvious approach and where it breaks (refutation). |
| Key insight | 0.30 | The reframing, built visually, one move at a time. |
| Formalize | 0.20 | Now the notation/definition, each symbol tied to the picture already on screen. |
| Consequences / second example | 0.18 | Use it; show it predicts something. |
| Check + recap | 0.12 | 2 questions; restate the insight in one sentence. |

---

## 4. Budgeting time from a syllabus, study guide or pile of PDFs

Inputs: `pack.json` sections (+ any study guide/past exam), target minutes `M`.

1. **List topics** = study-guide items if one exists, else level-1/2 section titles. Merge near-duplicates.
2. **Score each topic** (1–3 each): `exam` (named on study guide / appears in past exams / instructor said
   "important"), `difficulty` (proof, recursion, multi-step calc, new notation), `dependency` (how many later
   topics need it), `volume` (pages/slides in sources). `weight = 2*exam + difficulty + dependency + 0.5*volume`.
3. **Fixed overhead**: open+map+pretest+recaps+quizzes+summary ≈ 20–25 % of `M` (from §3). Content budget
   `C = M × 0.77`.
4. **Allocate** `minutes_i = C × weight_i / Σweight`, then clamp: min 2.5 min (one segment) — topics that
   fall below are merged into a "quick hits" chapter (30–60 s each) or listed on the summary sheet; max 8 min
   per chapter — split larger topics into two chapters.
5. **Order**: prerequisite order (dependency graph), not source order, unless the course order *is* the
   dependency order. Put the highest-weight topic no later than the middle third so it isn't squeezed.
6. **Words**: `words_i = minutes_i × wpm`. Scenes ≈ words_i / 30.
7. **Worked examples**: ≥ 1 per chapter for problem-solving subjects; for 30+ min targets, ≥ 1 per 5 min of
   content. Prefer problems lifted from the student's own homework/exam PDFs (show them with `page`).

Exam-review prioritisation (exam_cram): sort topics by `exam × difficulty`; cover the top items with
problem-first blocks; everything else goes in the rapid-fire round. Tell the viewer explicitly what was cut.

Subject notes (heuristic):
- **Intro CS (OCaml/Java)**: code tracing is the worked example — `code` with line `highlight` cues + a
  side panel for the environment/stack/heap (`diagram` or `html`); show the wrong output first for classic
  bugs (aliasing, mutation, off-by-one, non-tail recursion); evaluate OCaml expressions as substitution steps.
- **Discrete math**: small concrete instance before the theorem (n = 3 before general n); proofs as
  `equation` + `notes` built line by line, each line's justification on cue; induction = base, hypothesis,
  step coloured consistently.
- **Finance**: one running example company/cash-flow used across chapters; timelines for cash flows;
  numbers on screen with units; every formula followed by plugging real numbers in.

---

## 5. Cadence and the recurring blocks

Defaults (per-preset values in the JSON):
- **Re-hook** every 60–120 s inside a segment (a question, "here's the catch", a reveal) and at every
  segment start (heuristic).
- **Quiz** at the end of each segment; never > 6–8 min without one [Szp13, Guo14].
- **Recap** at each Part boundary or every 10–12 min; 20–45 s; uses the *same* visual as when the idea was
  taught, shrunk (recognition cue) (heuristic + signaling).
- **Chapters** 4–8 min; YouTube needs ≥ 3 chapters, first at 00:00, each ≥ 10 s [YT-chapters]. Titles are
  what the viewer would search: "Structural induction on lists", not "Part 3".

**Quiz pattern** (until VISUALS adds a dedicated type — see requests):
1. scene: `statement` or `cards` with the question (+ options A–D if multiple choice), `say`: the
   question once, then "Pause and try it." `pause: 4`.
2. scene: same visual, correct option highlighted (`==…==`/cue), `say`: answer + one-sentence why.
3. If it targets a misconception: scene 3 is a `compare` "tempting answer vs right answer".
Use recall/application questions, not "which of these words did I say". Mix types in cumulative quizzes.

**Recap pattern**: `checklist` (3–5 items, ≤ 8 words each), narrated as "If you remember three things…".
Never just re-read the bullets — rephrase.

---

## 6. Variety without chaos (fatigue control)

- Rotate the **dominant visual type**: no more than 3 consecutive scenes of the same type except
  `code`/`equation` during one worked example; no more than 2 consecutive chapters with the same dominant
  type (heuristic).
- Alternate **modes** every 2–4 min: explain → work an example → check → explain. Engagement is highest
  where there is continuous visual flow and problem-solving [Guo14].
- Change **scale**: wide (map/outline) ↔ close (one line of code, one term) at chapter boundaries.
- Rotate **source evidence**: show the student's own slide/notes page (`page`) at least once per chapter in
  lecture_review so the video feels tied to *their* class.
- Music: low bed only on title/chapter cards and recaps; duck or drop under worked examples (coherence).
- **Do not** add variety with random transitions, stock images, emoji, or extra colours. Variety comes from
  content mode and visual type, not decoration.

---

## 7. Visual design without the generic AI look

The difference between "designed" and "AI slop" is restraint and consistency (sources: [3b1b-FAQ],
[Kurz-process], [Mayer21] coherence/signaling; specifics below are heuristic house rules).

**Colour discipline**
- Flat background (solid or a barely-there paper/grain texture). No mesh/glow gradients, no glassmorphism,
  no neon glows (project rule).
- 1 background, 1 primary ink (text), 1 muted ink (secondary), **max 3 semantic accent colours** for the
  whole video. Each accent has one meaning held for the entire video (3b1b colours *weights* differently
  from *data* in its GPT lesson [3b1b-GPT]): e.g. blue = input/given, yellow = the thing we're solving for /
  focus, red = wrong/error, green = correct/result. Write the colour legend into the spec once and reuse.
- Highlight = colour the *one* thing being talked about; dim the rest to ~40 % opacity.
- Contrast ≥ 4.5:1 for text.

**Typography**
- Two families max: one text face, one mono for code; math in LaTeX. Sizes at 1080p: title 72–96 px, heading
  44–56 px, body 32–40 px, labels ≥ 26 px, code ≥ 28 px.
- ≤ 7 words per on-screen line, ≤ 5 lines of prose per frame, ≤ 14 lines of code per frame (scroll/zoom
  otherwise).
- Left-align text blocks; centre only titles and single statements.

**Consistent visual vocabulary**
- One recurring "object" per concept (the same box for a stack frame, the same dot for a node, the same
  colour for the variable `x`) across the whole video. Recaps reuse those objects.
- Fixed regions: heading top-left, main visual centre, notes/labels right or under. Chapter label top-left.
  Use a coarse grid (Code2Video found a 6×6 anchor grid beats free placement and 8×8 [Code2Video]).

**Motion principles**
- **One thing moves at a time**; the eye goes where motion is. Each motion has a purpose (introduce,
  transform, emphasise, remove) [3b1b-FAQ].
- **Transform, don't replace**: when an expression changes, morph the old into the new (TransformMatchingTex
  style) so identity is preserved; when a scene changes topic, cut or fade.
- Ease-out for entrances, ease-in for exits, ease-in-out for moves; 250–400 ms for UI-like reveals,
  600–1200 ms for meaningful transformations (Material uses ~300 ms standard vs ~650 ms emphasized
  [M3-motion]); nothing bounces or spins in teaching content.
- Build progressively on cue words (temporal contiguity); never reveal a full slide of bullets at once.
- Camera moves (zoom into a region of a page/diagram) only to direct attention to what is being said next.

**Instant tells of the generic look — avoid**: gradient blobs, glowing borders, emoji as icons in
technical content, stock-photo backgrounds, centred everything, 6+ colours, words that bounce in letter by
letter, constant Ken-Burns drift on diagrams, subtitles duplicating large on-screen text.

---

## 8. Checklists

**Before writing the spec**
- [ ] Learning goals listed (1 per segment), ordered by dependency.
- [ ] Minute budget per chapter computed (§4) and sums to target ± 5 %.
- [ ] Worked examples chosen, preferably from the student's sources; misconceptions listed per chapter.
- [ ] Colour legend (≤ 3 accents + meaning) and recurring objects decided.
- [ ] Quiz questions drafted *before* the narration (they define what must be taught).

**After writing, before render (QA the spec)**
- [ ] No segment > 6 min; no stretch > preset `quiz_every_min` without a check.
- [ ] Every segment's first sentence passes the re-hook test.
- [ ] No definition appears before an example of it.
- [ ] Every `say` with a formula/code has a visual showing it with cues on the named parts.
- [ ] On-screen text never duplicates the full narration sentence.
- [ ] ≤ 3 same-type scenes in a row (worked examples excepted).
- [ ] Each chapter has a searchable title; ≥ 3 chapters; first at 0:00.
- [ ] Pretest questions are answered later, explicitly.
- [ ] Summary frame is legible as a screenshot.

**After render (QA frames)**: overlap/out-of-frame/too-small text at every pause point (ManimCode's
checks [ManimCode26]); highlight lands on the spoken word ± 0.3 s; nothing static > 20 s.

---

## 9. Do / Don't

| Do | Don't |
|---|---|
| Open with a question or exam problem | Open with "Welcome back, today we will cover…" or a definition |
| One idea per scene, built on cue | Dump a bullet slide and talk over it |
| Work examples with numbers from the student's course | Use generic "foo/bar" examples when the PDFs have real ones |
| Say the wrong idea, then break it | Only present the polished right answer [Muller08] |
| Ask, pause, answer, explain | Ask rhetorical questions and answer instantly |
| Keep a 3-colour semantic palette | Colour-code decoratively |
| Morph equations step to step | Replace whole equations each line |
| Recap with the original visuals | Recap with a new wall of text |
| Tell viewers what was cut and where to look | Pretend coverage is complete in a cram video |

---

## Sources

- [Guo14] Guo, Kim, Rubin. *How Video Production Affects Student Engagement: An Empirical Study of MOOC Videos.* L@S 2014. https://www.cs.rochester.edu/hci/pubs/pdfs/edX-MOOC-video-production-and-engagement_LAS-2014.pdf (6.9 M sessions; ≤ 6 min median engagement; 156 wpm mean; Khan-style > slides; tutorials re-watched/skimmed).
- [Mayer21] Mayer. *Research-Based Principles for Designing Multimedia Instruction* (effect sizes from Mayer 2021, *Multimedia Learning* 3e). https://www.unh.edu/teaching-learning-resource-hub/sites/default/files/media/2023-06/itow-research-based-principles-for-designing-multimedia-instruction-mayer.pdf
- [Szp13] Szpunar, Khan, Schacter. *Interpolated memory tests reduce mind wandering and improve learning of online lectures.* PNAS 110:6313 (2013). https://pmc.ncbi.nlm.nih.gov/articles/PMC3631699 ; [Gazette13] summary: https://news.harvard.edu/gazette/story/2013/04/online-learning-its-different
- [Dun13] Dunlosky et al. *Improving Students' Learning With Effective Learning Techniques.* Psych. Sci. Public Interest 2013 (practice testing, distributed practice = high utility).
- [Brame16] Brame. *Effective Educational Videos.* CBE-LSE 15:es6. https://pmc.ncbi.nlm.nih.gov/articles/PMC5132380
- [3b1b-FAQ] Sanderson. 3Blue1Brown FAQ (SoME advice). https://www.3blue1brown.com/faq/
- [3b1b-GPT] 3Blue1Brown lesson "But what is a GPT?" https://www.3blue1brown.com/lessons/gpt
- [Muller08] Muller et al. 2008, misconception-based multimedia (Dialogue d = 0.79, Refutation d = 0.83 vs exposition); summary: https://thejournal.com/articles/2015/05/05/watching-videos-does-not-necessarily-lead-to-learning.aspx ; thesis: https://www.scribd.com/doc/286516446/Derek-Muller-PhD-Thesis
- [Renkl04] Renkl, Atkinson, Große 2004, fading worked-out steps; [Kalyuga07] *Expertise Reversal Effect and Its Implications*, Ed. Psych. Rev. https://www.uky.edu/~gmswan3/EDC608/Kalyuga2007_Article_ExpertiseReversalEffectAndItsI.pdf
- [Carpenter17] Carpenter & Toftness 2017, prequestions in video: https://www.bps.org.uk/research-digest/heres-simple-way-boost-your-learning-videos-prequestion ; [PreQ-meta23] meta-analysis (specific g = 0.54, general g = 0.04): https://doi.org/10.3758/s13423-023-02353-8 ; limits with authentic lectures: https://pure.royalholloway.ac.uk/files/30437641/JARMAC_Toftness_et_al.pdf
- [Rohrer20] Rohrer et al., cluster-randomized interleaved math practice (d = 0.83). https://ies.ed.gov/ncee/WWC/Study/80702 ; notes: https://notes.andymatuschak.org/zHvJf88XUgLPMhdTigkoiUR
- [Wilson07] Wilson & Korn, *Attention During Lectures: Beyond Ten Minutes.* https://journals.sagepub.com/doi/10.1080/00986280701291291 ; [Bradbury16] https://pubmed.ncbi.nlm.nih.gov/28145268/
- [YT-chapters] YouTube Help, Video chapters. https://support.google.com/youtube/answer/9884579
- [Kurz-process] Kurzgesagt, Our video process. https://kurzgesagt.org/youtube/
- [M3-motion] Material motion duration & easing. https://m1.material.io/motion/duration-easing.html , https://material.io/design/motion/customization.html
- [Code2Video] Chen, Lin, Shou. arXiv 2510.01174. https://arxiv.org/html/2510.01174v1
- [ManimCode26] Liang & Liao, *ManimCode: Learning Visual Self-Correction for Educational Animation.* arXiv 2611.08294. https://arxiv.org/abs/2611.08294
