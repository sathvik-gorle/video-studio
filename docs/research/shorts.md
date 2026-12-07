# Shorts research: AI-animated short formats, how they are made, and what we should build

Stream: RESEARCH. Compiled 2026-12-07. Companion file: `docs/research/shorts-presets.json` (machine-readable
presets for the director).

**How to read this.** Every claim that is not obvious has a source and its date. Evidence grades:
**[P]** primary (platform policy page, official blog, repo itself); **[R]** reputable press or a dataset with a stated
method; **[V]** vendor or creator blog (a tool seller, or methods not published), which tells you the direction only;
**[H]** our own heuristic, not measured. Star counts and last-push dates were read from the GitHub API on 2026-12-07.

**Limits.** Direct Reddit access (reddit.com, old.reddit.com and Reddit front-ends) was blocked from this research
environment. Search engines also ignored `site:reddit.com`. So Reddit evidence here is second-hand: creator posts
quoted by articles. GitHub was read directly. Nearly all retention numbers in this niche come from tool vendors. They
are marked [V] and should not be treated as fact.

---

## 0. TL;DR for the build

1. **Our best formats are the ones code draws well.** These are ~35–50 s single-idea explainers with one persistent
   canvas: guess-then-reveal puzzles, algorithm or code races, visual proofs, "the number that hurts" money math,
   myth vs fact, map or timeline history, flat stick-figure scenarios, and "one paper, one idea". The best open
   reference implementation of this kind of short is all code (Remotion/TSX, no footage) and covers exactly these
   niches (hassancs91/claude-faceless-shorts-creator, MIT, 433★, pushed 2026-08-18).
2. **Skip the formats that are driving the "AI slop" story.** These are talking-object or lip-sync clips, Italian
   brainrot, gameplay-background "PDF to brainrot", AI-film character mashups, and mass-templated story channels.
   They need diffusion video, and they are the formats YouTube's July 2026 policy clarification targets ("generic,
   repetitive, or template-based").
3. **The monetization risk is template sameness, not AI.** YouTube's policy allows AI tools "as long as the result
   shows their own creative vision". It removes monetization for content "made with generic or unoriginal templates"
   and for AI personas posing as experts on finance, health or law ([P] YouTube YPP policy, updated 2025-07-15;
   [R] TechCrunch 2026-07-20). So presets must vary structure and visuals between videos, and each video needs a real
   narrative arc.
4. **Craft defaults (consensus, mostly [V]/[H]).** Frame 0 is a fully composed payoff, never a fade from black. Open a
   question in the first sentence. Use about 2.6–2.8 spoken words per second. Change the visual every 1.5–3 s. Use
   word-synced captions of 1–4 words in the centre-lower band. Keep critical content out of the bottom ~420 px and
   the right ~160 px. End on the payoff and loop back to frame 0, with no "comment below" outro.
5. **Optional generative add-ons on this Mac (48 GB):** still images are practical (Z-Image-Turbo or FLUX.2-klein-4B
   through mflux, both Apache-2.0). Local video diffusion (Wan 2.2 TI2V-5B) works but costs minutes per 5-second
   clip, with artifacts. Use it as an accent, never as the backbone.

---

## 1. Formats getting views now (late 2026)

### 1.1 The landscape, evidence first

- **AI and brainrot content is a large share of the Shorts feed, at the low-effort end.** Kapwing manually reviewed a
  fresh account's first 500 Shorts (October 2025 data, published November 2025). It found 21% AI-generated and 33%
  "brainrot". 278 of the 15,000 top channels were entirely AI slop, and the top 10 slop channels earned an estimated
  $33.6M a year. [R] https://www.kapwing.com/blog/ai-slop-report-the-global-rise-of-low-quality-ai-videos/ (2025-11).
  Coverage: https://the-decoder.com/one-in-five-youtube-shorts-shown-to-new-users-is-ai-generated-slop-study-finds/
- **Platform pushback followed.** On 2026-07-16 YouTube split "inauthentic content" into three categories: (1) generic,
  repetitive or template-based content made easily with AI, CGI or templates "with little variation"; (2) off-putting
  or distressing content; (3) AI personas discussing finance, legal or health topics. YouTube's example of the
  disallowed kind is cookie-cutter videos lacking "a narrative arc". [R]
  https://techcrunch.com/2026/07/20/youtube-clarifies-policies-around-ai-slop-and-upsetting-videos/
- **A demonetization wave was reported on 2026-11-16..23.** Creators on X reported AI and faceless channels (long-form
  and Shorts) demonetized for "repetitive/inauthentic" content, some with earnings clawed back. One reading was
  "popular character vs popular character in a near-identical cinematic setup". YouTube had not commented publicly
  by 2026-11-24. [V, creator claims compiled by a tool vendor] https://www.revid.ai/youtube-ai-monetization-policy.
  Story, animated-drama and AI-film channels were reportedly hit hardest. [V]
  https://www.revid.ai/blog/ai-youtube-shorts (2026)
- **Some viewers reward hand-made work.** A large animated-history channel tags recent titles "[NO AI]". [V]
  https://outlierkit.com/channel/animatedhistoryy

### 1.2 Format catalogue

Lengths, pacing and so on describe the typical form. Fit is scored 1–5 for our code-drawn engine (see §3).

| # | Format | What it looks like | Hook pattern | Length | Pacing | Captions / voice / audio | Niches | Evidence and risk | Fit |
|---|---|---|---|---|---|---|---|---|---|
| A | **Single-idea motion-graphics explainer** ("X explained in 45 s") | Flat vector diagrams, big numbers, icons, one persistent canvas that evolves | A bold claim or a counter-intuitive question in the first sentence; payoff visible at frame 0 | 30–50 s | State change every 1.5–3 s | Word-synced captions; calm, confident narrator; light bed, UI "pop" SFX | Science, tech, how-things-work | 12 worked examples in hassancs91 repo [P]; flat-vector style widely sold by tools [V] (shortfast.com) | 5 |
| B | **Guess-then-reveal puzzle** | Problem on screen → "pause and guess" card → stepwise reveal → twist | "Most people get this wrong", or the answer shown with a "why?" | 35–45 s | Reveal steps tied to spoken words | Quiz card drives comments | Probability, maths tricks, logic, chess | Six-beat grammar HOOK→SETUP→QUIZ→REVEAL→TWIST→LOOP [P] (repo SKILL.md; guide 2026-07-30 https://learnwithhasan.com/guide/how-to-make-faceless-youtube-shorts-with-claude-code/) | 5 |
| C | **Algorithm or code visualization** (races, step-throughs) | Bars or arrays animating, code with highlighted lines, a race between two methods | "Bubble vs Quick: who wins?" or "this one line saves you" | 30–45 s | Driven by the algorithm; satisfying motion | Diegetic "tick" SFX per compare or swap | CS, dev tips, Git, Excel | Repo examples "Bubble vs Quick", "git reflog" [P]; sorting visualizations have viral precedent [V] | 5 |
| D | **Visual proof / equation in 60** | Manim-style geometry morphs, equation build-ups | "Why is this true?" with the identity on screen | 30–60 s | Slower; one transformation per sentence | Calm voice, sparse captions (math needs screen space) | Maths, physics | Manim is the standard tool (ManimCommunity/manim, MIT, 43.7k★); Code2Video shows agentic Manim edu-video generation (MIT, ICML 2026) [P] | 5 |
| E | **"The number that hurts"** (money and life math) | Counters, compounding curves, split bars | A shocking number in frame 0 ("a 1% fee eats 24%") | 35–45 s | Counter animations as the beats | Serious, warm voice | Personal finance, health stats, time | Repo example #10 [P]. Policy risk: no persona posing as a financial expert, no advice [P] | 5 |
| F | **Myth vs fact / "you were taught wrong"** | Split screen, stamp "MYTH" → evidence → "FACT" | Contradicting a common belief | 25–40 s | Fast; stamp hits | Punchy voice; stamp SFX | Science, history, geography ("The map lied to you") | Repo example #11 (Mercator) [P] | 5 |
| G | **Map / timeline history** | Animated maps, date ribbons, cut-paper layers, camera drift | "In 1453 this one wall…" or "Why is this border straight?" | 35–60 s | Camera moves as the beats | Documentary voice (British male works) | History, geography, geopolitics | "Paper Atlas" style in a code-only repo (Mohsinraza23/faceless-shorts, MIT) [P]; map animation pushed by tools [V] | 4 |
| H | **Stick-figure or whiteboard scenario** | SVG stick characters with poses, simple props, draw-on lines | "What would you do if…", "Why you procrastinate" | 30–60 s | Pose change every ~2 s | Expressive voice, light humour | Psychology, survival, self-improvement, economics | Called one of 2026's fastest-growing faceless formats [V] (chillframe.com, fluxnote.io); open code pipelines use SVG/GSAP with JSON character sheets (chrisaswain/stickman-animation-agent, MIT) [P] | 4 |
| I | **Two-voice character dialogue explainer** | Two characters (or objects) trade lines; one confused, one explains | The confused character asks the viewer's question | 20–45 s | Cut per line | Two distinct voices; speaker-coloured captions | Any education; comedy | The trending versions are diffusion lip-sync "talking objects" (8–15 s, under 50 words) [V] (opus.pro 2026-05-06). A code-drawn flat version (mouth flaps, two Kokoro voices) is feasible. Do not clone known TV characters | 3 |
| J | **3D "what happens if" (body / x-ray)** | Stylized 3D figures, x-ray organs | "What happens to your body if you…" | 30–45 s | Camera orbit per beat | Dramatic voice | Body, science | Done in code (three.js-like) in Mohsinraza23/faceless-shorts "Deep Dive 3D" [P]; "what if" listed among working formats [V] | 3 |
| K | **Narrated fiction / horror / storytime** | AI images with Ken Burns, or simple expressive animation | Cold open mid-action | 40–90 s | Image per sentence | Dramatic voice, heavy music | Horror, folklore, true-crime recaps | Strongest faceless category per vendors [V]; hit hardest in Nov 2026 demonetization reports [V] | 2 (needs image gen) |
| L | **Satisfying physics simulations** (bouncing balls in circles) | Pure code simulation, counters | "Guess how many bounces" | 30–60 s | Continuous | Music and collision SFX, no voice | Satisfying / ASMR | Cheap to make in pygame [V] (pythonic-bounce.beehiiv.com). Low educational value; high repetitive-template risk | 3 technically, low priority |
| M | **"PDF to brainrot"** (text read over gameplay) | Gameplay footage + TTS + giant captions | None, really | 30–90 s | Gameplay | Robotic TTS | Study notes | Reused-footage and template risk; YouTube lists narration that "only reads others' material" as reused [P]. Engagement-farming critique [R] (TechCrunch 2024-11-20) | Avoid |
| N | **Talking objects / Italian brainrot / AI-film mashups** | Photoreal or 3D diffusion video, lip-sync | Face fills the frame by 0.5 s | 8–15 s | One clip | Exaggerated voices | Comedy | Needs Veo, Sora or Kling-class video [V]; prime demonetization target | Avoid |

**Example channels.** Most format articles are written by tool sellers and name few channels reliably. Named
precedents: Kurzgesagt for the minimalist flat-vector look (not AI; 25M+ subs) https://en.wikipedia.org/wiki/Kurzgesagt.
Philomatics is a long-form, code-animated dev channel that grew from 0 to ~530k views on its top video in about 6
months. The author first used Motion Canvas, then moved to Camtasia for speed, at 5–10 h per finished minute [V, first
person, 2024-10-28] https://dev.to/philomatics/building-a-programming-youtube-channel-from-0-to-1-million-views-and-30k-subs-in-under-6-months-with-no-prior-audience-1p6m.
The repos in §2 publish their own example shorts. We deliberately name formats, not channels to copy.

### 1.3 Hype vs evidence

- Claims such as "faceless gets a 114K median vs 67K for on-camera" and "Stick figures earn $1,200–1,500 a week" come
  from vendors or sellers, with no method published [V] (revid.ai, contra.com). Ignore them for planning.
- RPM for Shorts is low. A creator interviewed by a podcast reported about $0.05 per 1,000 views [V]. TikTok's Creator
  Rewards pay only on original videos **over 1 minute** [P]
  https://newsroom.tiktok.com/introducing-the-new-creator-rewards-program (2024-03-18).
- The educational-shorts research is thin. One INTED2026 abstract (68 students) found 1-minute videos produced higher
  engagement and satisfaction than an 8-minute video, but no significant retention difference [R]
  https://library.iated.org/view/MCKEOWN2026DES

### 1.4 Policy summary the director must obey

From YouTube's YPP channel monetization policies ([P] https://support.google.com/youtube/answer/1311392, page updated
2025-07-15; categories clarified 2026-07-16):

- **Allowed:** using AI tools when the result shows your own creative vision; the same intro or outro each time if the
  main content differs; series with recurring characters if each video has a distinct storyline or concept.
- **Not allowed (demonetizable):**
  - content that is similar or repetitive, with little educational value or variation;
  - "characters repeatedly placed in the same situation with the same outcome";
  - image slideshows or scrolling text with little narrative;
  - AI content made from "generic or unoriginal templates" without the creator's perspective;
  - AI personas presented as human experts on health, law, finance or politics;
  - narration that only reads others' material;
  - compilations.
- **The reused-content policy applies to the whole channel.** Permission from the original creator does not exempt
  reused content.
- **AI disclosure.** Disclosure is required for *realistic* synthetic content. Clearly unrealistic content, such as
  animation, is generally exempt. Disclosure does not affect reach or monetization. [P]
  https://support.google.com/youtube/answer/14328491 ; label placement update [P]
  https://blog.youtube/news-and-events/improving-ai-labels-viewers-creators/ (2026-05-27)

**What this means for the engine:** variety rules in presets (§5); a fact-check step; no named "Dr./expert" AI
narrator for money or health; use the user's own sources and perspective (their notes, their papers); no
gameplay or stock-filler backgrounds.

---

## 2. How they are made: pipelines and repos

### 2.1 The common pipeline

Every open pipeline found has the same shape:

topic → LLM script (beats) → TTS → word timestamps (TTS-native or Whisper alignment) → visuals → compose → burn-in
captions → music/SFX duck → 1080×1920 MP4 → upload.

The visual source is the main difference: stock footage (Pexels), AI images, AI video, or code-drawn animation.
Reddit- and dev.to-style pipelines described in articles (n8n + ElevenLabs + Whisper + ffmpeg; Edge-TTS + WhisperX
in Colab) match this shape [V] (https://dev.to/ryanboscobanze/ai-powered-shorts-generator-building-automated-karaoke-style-video-pipelines-in-google-colab-480d).

Our engine already has this shape (`video.json` → tts → build → render → mix). The gap is a shorts-specific director
policy and caption treatment, not plumbing.

### 2.2 Repos (as of 2026-12-07; ★ / last push / license from the GitHub API)

| Repo | ★ | Last push | License | What it actually does | Worth borrowing |
|---|---|---|---|---|---|
| hassancs91/claude-faceless-shorts-creator | 433 | 2026-08-18 | **MIT** (bundled ElevenLabs/fal media redistributed by the author) | Claude Code skills drive Remotion TSX shorts (12 examples), a generative track, and a Vox-collage track. ElevenLabs per-word timestamps; SFX library | **The most relevant reference.** Beat grammar; frame-0 payoff; loop where last frame = frame 0; "no CTA outros"; ~100 words at **2.7 words/s** (3.3 wps forced an audible 1.3× squeeze); captions centred ~y1500 with nothing critical in the bottom 340 px or right 160 px; one persistent canvas per short; phone-scale frame QA; SFX cue times computed from landing frames. Note: needs Remotion (see licence note below) |
| Mohsinraza23/faceless-shorts | 3 | 2026-11-08 | **MIT** | Claude skill: code-drawn shorts, free local voice, Whisper word timing, six styles (flat x-ray, stick story, paper atlas, 3D) | Style taxonomy and per-style `STYLE.md` idea; length bands per style (25–60 s) |
| chrisaswain/stickman-animation-agent | 9 | 2026-08-11 | **MIT** | Topic → stickman MP4 via HyperFrames (HTML/SVG/GSAP); Kokoro default voice | **Two-phase design**: the LLM writes scene JSON and a deterministic compositor renders it (same idea as our `video.json`). JSON character sheets with named poses keep characters consistent |
| gyoridavid/short-video-maker | 1.5k | 2026-12-01 | **MIT**, *archived* | MCP/REST server: Kokoro (kokoro-js) TTS + whisper.cpp captions + Pexels footage + music by mood, rendered with Remotion | Kokoro + whisper.cpp word timing; music-by-mood tagging; memory notes (Remotion concurrency=1 to avoid OOM) |
| harry0703/MoneyPrinterTurbo | 148k | 2026-12-07 | **MIT** | Topic → stock-footage short; many TTS providers including Kokoro; subtitles from TTS timestamps or faster-whisper; whole-sentence or word-by-word captions with "spring pop", plus font, stroke and background options | Caption option set (granularity, pop animation, stroke, background box) for our style enum. Stock-footage approach itself: avoid |
| FujiwaraChoki/MoneyPrinter / MoneyPrinterV2 | 14.3k / 32.7k | 2026-03 / 2026-09 | MIT / **AGPL-3.0** | MoviePy stock-footage shorts; V2 adds auto-posting and affiliate | Little; do not copy V2 code (AGPL) |
| RayVentura/ShortGPT | 8.3k | 2025-02-10 | MIT | Early "editing language" framework; largely stale | Historical idea of an editing DSL; stale |
| elebumm/RedditVideoMakerBot | 12.6k | 2026-12-07 | **GPL-3.0** | Reddit thread read over background gameplay | Nothing. This is the reused-content pattern YouTube demonetizes |
| Anil-matcha/AI-Youtube-Shorts-Generator | 6.7k | 2026-12-07 | MIT | Long video → highlight clips (Whisper + LLM + auto crop) | Out of scope; possibly useful later for long-form → shorts cutdowns of *our own* videos |
| showlab/Code2Video | 2.5k | 2026-11-17 | MIT | Agentic Manim educational video generation (planner → coder → critic); ICML 2026 | Planner/critic loop and visual-anchor ideas for Manim beats |
| TIGER-AI-Lab/TheoremExplainAgent | 1.5k | 2025-07-27 | MIT | Agent writes long Manim theorem explainers | Manim error-repair loop |
| ManimCommunity/manim-voiceover | 332 | 2026-06-15 | MIT | Syncs Manim animations to TTS bookmarks | Bookmark-based sync pattern |
| heygen-com/hyperframes | 97k | 2026-12-07 | **Apache-2.0** | HTML → MP4 video framework, Claude Code friendly | Closest architectural cousin to our HTML runtime; check its caption/timeline primitives before reinventing |
| remotion-dev/remotion | 78k | 2026-12-07 | **Custom Remotion License** (free for individuals and companies of ≤3 employees; company licence otherwise; no reselling derivatives) | React video rendering | We do not depend on it; borrow ideas only |
| motion-canvas/motion-canvas, midrender/revideo | 20.8k / 4.3k | 2026-07 | MIT / MIT | TS code animation | Alternative engines; not needed |
| m-bain/whisperX | 26.6k | 2026-11-21 | BSD-2-Clause | Word-level alignment | Fallback forced alignment for word captions |
| jianfch/stable-ts | 2.3k | 2026-05-30 | MIT, *archived* | Whisper alignment | Archived; prefer WhisperX |
| unconv/captacity | 141 | 2024-06-07 | MIT | MoviePy word-highlight captions | Its config knobs are a good minimal caption-style schema: font size 130, stroke 3, highlight colour, 1 line |
| hexgrad/kokoro | 10.7k | 2025-08-06 | Apache-2.0 | Our TTS | — |

Not recommended: `yashaiguy-dev/faceless-youtube-agents` (42★, **no licence** = all rights reserved, and its pitch
"clone any channel's style" is the policy risk). There are many small "brainrot generator" repos (OBrainRot etc.),
mostly Reddit-to-gameplay pipelines.

### 2.3 Craft from these repos, condensed

1. **Beats are a contract.** Write beats with start/end seconds and the on-screen state before rendering (hassancs91
   `beats.json`; chrisaswain scene JSON).
2. **Use real word timing.** Highlight the exact spoken word from TTS timestamps. Estimated timing is visibly off.
   Fall back to Whisper alignment. Our `kokoro_onnx` path has no native word timestamps, so CORE needs alignment
   (see Requests).
3. **Use one persistent canvas.** Evolve the board, equation or array instead of hard-cutting between unrelated
   scenes. This also counters the "slideshow" policy flag.
4. **Diegetic SFX are content.** Swap ticks, stamp thunks and counter rolls are cued to exact landing frames. Music is
   hard-ducked under the voice.
5. **QA at phone scale.** Render key frames at 0.5× and check them: frame 0 thumbnail-grade, captions out of UI zones,
   reveals synced, last frame ≈ frame 0.

---

## 3. What we can make well with code, and what needs generative models

### 3.1 Ranking for our engine

Engine: HTML/JS runtime visuals + Manim clips + Kokoro + ffmpeg.

| Rank | Format | Why it fits | Expected quality |
|---|---|---|---|
| 1 | B Guess-then-reveal | Needs crisp shapes, counters and stepwise state: our `diagram`/`stat`/`html` visuals plus Manim | Matches the best examples in the space |
| 2 | C Algorithm / code viz | Deterministic, satisfying, exact; `code` visual + `html` bars | Excellent |
| 3 | D Visual proof | Manim's home turf | Excellent (render time is the cost) |
| 4 | A Single-idea explainer | Existing visual catalogue covers it | Very good if the canvas persists, generic if it is "bullets on a slide" |
| 5 | E Number that hurts | `stat` counters, `chart` line/bar | Very good |
| 6 | F Myth vs fact | `compare` + stamp animation | Very good |
| 7 | "One paper, one idea" (from the user's paper use case) | Ingest + `page` visual + `diagram` | Very good; distinctive and hard to template-farm |
| 8 | G Map / timeline | `timeline` exists; maps need SVG basemaps (Natural Earth is public domain) | Good, with VISUALS work on a map primitive |
| 9 | H Stick-figure scenario | Needs an SVG character rig with poses (a `character` visual) | Good once the rig exists; weak if improvised per video |
| 10 | I Two-voice dialogue | Kokoro voices + flat characters with mouth flaps from audio amplitude | Acceptable; lip-sync will look "cartoon", which is fine and policy-safe |
| 11 | J 3D what-if | three.js possible in `html` visual | Medium; high effort |
| 12 | L Physics sim | Trivial in canvas JS | Good visually; low value and template-risky |
| — | K fiction/horror, M brainrot, N talking objects | Need images or video diffusion, or reused footage | Out of scope by default |

### 3.2 Optional local generative add-ons (Apple Silicon, 48 GB)

| Need | Option | Licence | Realistic speed and quality on this class of Mac |
|---|---|---|---|
| Stills (illustrations, backgrounds, cut-paper layers) | **Z-Image-Turbo** via mflux (mflux-community/mflux, MIT, 2.7k★, pushed 2026-12-05) | Apache-2.0 (HF) | Few-step model, "fast, small"; no published M-series timing found. NVIDIA reference: 7.2 s per 1024² [V]. Expect tens of seconds per image on M5 Pro [H] |
| Stills, alternative | **FLUX.2-klein-4B** via mflux | Apache-2.0 (HF) | One report says 85 s at 1024² on M4 Max for the klein family; self-contradictory [V] https://lilting.ch/en/articles/flux2-klein-apple-silicon. **klein-9B is "other" (non-commercial)**: avoid |
| Stills with legible text | **Qwen-Image** (20B) | Apache-2.0 | Slowest; 61 s per image even on NVIDIA GX10 [V]. Fits in 48 GB only quantized |
| Short video accents (2–5 s) | **Wan 2.2 TI2V-5B** | Apache-2.0 | M4 Max 36 GB with MLX/FastMetal: 151 s (47 s fast mode) for 81 frames at 1280×704; artifacts reported in longer renders [V] https://modelfit.io/blog/wan-2-2-on-mac/. The 14B model takes 10 min to 80+ min per 2–5 s clip [V] https://lilting.ch/en/articles/ltx2-wan22-mac-local-video-gen |
| Short video, alternative | LTX-2 | Code Apache-2.0; **weights custom licence ("other")** | Fragile on Metal; ~7 min per 1.3 s on M1 Max [V]. Not recommended |
| Cutouts for collage layers | rembg | MIT | Seconds per image |

Recommendation: ship code-only by default. Offer "illustrated" variants (formats G, H and K) that use Z-Image-Turbo
stills with Ken-Burns/parallax in our runtime. Treat Wan 5B as an experimental "hero shot" flag, at most one or two
clips per short.

---

## 4. Retention craft for educational shorts

The evidence here is mostly practitioner consensus [V]/[H]. YouTube publishes no official retention benchmarks [P]
https://support.google.com/youtube/answer/12220281.

### 4.1 Length

- YouTube Shorts can run up to 3 min (since 2024-10-15, square and vertical) [P]
  https://blog.youtube/news-and-events/tall-updates-coming-to-shorts/ and https://support.google.com/youtube/answer/15424877.
- Instagram recommends Reels to non-followers up to about 3 min [V] (socialpilot, 2026).
- TikTok pays Creator Rewards only for videos over 1 min [P].
- Vendor data suggests 30–60 s gets the best engagement on Reels and TikTok, with 45–60 s Reels performing best and
  more than 90 s falling off [V] (socialinsider.io, buffer.com). One vendor claims 50–60 s Shorts reach ~76%
  watch-through [V] (anijam.ai, 2026).
- **Our defaults [H]:** 35–50 s for YouTube-first educational shorts. Use 61–75 s when TikTok Rewards eligibility
  matters. Use 20–30 s for punchline formats (myth vs fact). Never pad: a tight 38 s beats a padded 60 s.

### 4.2 The first 2 seconds

- **Frame 0 is the payoff or the most interesting state.** It should be fully composed and thumbnail-grade, with no
  fade-in, logo or "hey guys" [P] (hassancs91 SKILL.md). For object formats, the subject fills the frame by 0.5 s [V]
  (opus.pro 2026-05-06).
- **The first spoken sentence opens a loop.** It names a specific, concrete claim or question, and states the hook in
  under 8 words where possible. Vendor analysis: a "direct, specific statement" in the first 2 s keeps more viewers
  [V] (clipspeed). Hook patterns that recur across sources:
  1. counter-intuitive claim ("Astronauts aren't weightless.");
  2. "Most people get this wrong";
  3. shocking number;
  4. "Stop doing X";
  5. "Why does X?";
  6. guess challenge ("Pause and guess");
  7. the answer first, then "here's why";
  8. myth stamp.
- **The on-screen hook text repeats the spoken hook** in 3–6 words, for sound-off viewers. Estimates of sound-off
  viewing vary from 54% to 85% and are unverified [V]. Either way, burned-in captions are mandatory.

### 4.3 Middle: open loops and pacing

- Hold one open question until the reveal. Add a "but here's the twist" beat at about 70% to re-hook [P/H]
  (six-beat grammar).
- A quiz or pause card of about 2.5 s drives comments [P] (hassancs91).
- **Speech:** ~2.6–2.8 words/s. Faster forces audible tempo squeeze [P] (hassancs91). Kokoro at speed 1.05–1.12
  (spec.md). About 100 words for 40 s.
- **Visual change cadence [H]:** something meaningful changes every 1.5–3 s: a reveal, a highlight, a camera
  punch-in, or a counter. Hard cuts are not required; on a persistent canvas, state changes count. Avoid changing
  every 0.5 s in educational content: it reads as brainrot and hides the diagram.
- **One idea per short.** A second idea makes a second short.

### 4.4 On-screen text rules [H, consistent with sources]

- Max ~6 words of non-caption text on screen at once. The heading/kicker sits at the top, inside the safe zone.
- Key numbers are huge: ≥ 140 px on 1080-wide. Labels ≥ 44 px. Use a font with heavy weights; avoid thin serif at
  small sizes.
- Captions and diagram labels must never overlap. Reserve the caption band.
- Use the accent colour only for the active word or the focal element.

### 4.5 Caption styles

Word-by-word or "karaoke" highlighting is the 2026 default. Vendors claim +18–34% watch time vs static captions, but
methods are unpublished [V] (opus.pro, blitzcutai.com 2026). Minimal styles suit polished or educational content [V].
Common spec: bold white, thin black stroke, 2–5 words, current word coloured [V] (opus.pro Shorts caption guide).
Captacity's defaults: size 130, stroke 3, one line, highlight current word [P].

Our proposed named styles (for VISUALS to implement):

| style | Words per chunk | Look | Use for |
|---|---|---|---|
| `pop` | 1–3 | Heavy sans, uppercase, white with ~6 px dark stroke, active word in accent, 1.0→1.08 scale pop | Fast formats (myth, number, dialogue) |
| `karaoke` | 3–5 | Sentence-case, white, active word gets accent-colour fill box, 2 lines max | Default explainer |
| `minimal` | 5–8 | Smaller (≈56 px), sentence-case, soft dark box, no pop | Visual proof, paper, map: the visual needs the room |
| `speaker` | 2–4 | Like karaoke, but each speaker's captions tinted to their colour | Two-voice dialogue |

### 4.6 Endings and loops

- End on the payoff line. Make the last frame match frame 0, so the replay is seamless and the view count may double.
  The loop claim has no published data, so it is [P] for the technique and [V] for the effect.
- No "comment below / what next?" CTA outro. It reads as dated [P] (hassancs91). If any CTA is used, fold it into
  the twist line and keep it under 2 s.
- Trim dead air: the video ends within ~0.5 s of the payoff.

### 4.7 Safe zones on a 1080×1920 canvas

Sources disagree, and platforms publish them mainly for ads [V]:
- adaptlypost: cross-platform safe area 900×1400 centred; Reels 210 px top and 310 px bottom blocked; TikTok 108 px
  top. https://adaptlypost.com/blog/social-media-safe-zones-2026-complete-guide
- upload-post checker (TikTok-conservative): 240 top, 660 bottom, 120 each side.
  https://www.upload-post.com/tools/safe-zone-checker/
- hassancs91: bottom 340 / right 160 clear; captions at ~y1500.

**Our composite rule [H]:**
- **Top 0–220:** nothing critical. Only the progress bar or a brand tag.
- **Heading band 240–560.**
- **Main visual 360–1300.**
- **Caption band centred at y≈1380** (range 1280–1480). This sits higher than hassancs91's y1500 to survive TikTok's
  description overlay.
- **Bottom 1500–1920:** nothing critical.
- **Right edge 920–1080 from y 900 down:** nothing critical (like/comment/share rail).
- **Left 60 px:** margin.

### 4.8 Audio

- Music bed at about −24 to −20 LUFS under a voice at −16 to −14; the mix targets about −15.5 LUFS [P] (hassancs91).
  Hard duck under speech.
- 1–3 hero SFX moments per short, layered. Decorative SFX are optional. Do not add a "whoosh" on every cut.
- Trending audio helps lifestyle formats [V], but it conflicts with narration. Do not use it in educational presets.

---

## 5. Recommended presets

These are full in `shorts-presets.json`. The director picks one per video, then **varies it**: at least two of the
hook pattern, palette/theme, structure variant and visual metaphor must differ from the previous three shorts on the
same channel. This is the anti-template rule.

| id | Name | Length | Core visuals | Voice |
|---|---|---|---|---|
| `explain-45` | One idea, explained | 40–50 s | diagram/flow/stat on one evolving canvas | am_michael 1.08 |
| `guess-reveal` | Pause and guess | 38–45 s | puzzle board + quiz card + stepwise reveal | am_puck 1.08 |
| `algo-race` | Algorithm race / code in 40 | 35–45 s | html bars/arrays, code highlight | am_michael 1.06 |
| `visual-proof` | Visual proof | 35–55 s | manim / equation | bf_emma 1.02 |
| `number-hurts` | The number that hurts | 35–45 s | stat counters, line chart | am_michael 1.06 |
| `myth-fact` | Myth vs fact | 22–35 s | compare + stamp | am_fenrir 1.1 |
| `paper-in-60` | One paper, one idea | 45–60 s | page (from ingest) + diagram + stat | bm_george 1.04 |
| `map-history` | Map and timeline history | 40–60 s | map/timeline, paper theme | bm_george 1.04 |
| `stick-scenario` | Stick-figure scenario | 35–50 s | SVG stick characters on paper/chalk | af_bella 1.08 |
| `two-voice` | Two-voice dialogue explainer | 30–45 s | two flat characters, speaker captions | am_puck + af_heart 1.08 |

Default when unsure: `explain-45`. For maths or CS topics prefer `guess-reveal` / `algo-race` / `visual-proof`. When
the user hands over a paper, use `paper-in-60`. Themes must use solid, grid or paper backgrounds: no mesh or glow.

---

## 6. Requests to other streams

- **VISUALS:**
  - caption styles `pop | karaoke | minimal | speaker` (§4.5), with per-word active highlight;
  - `captionY` and a `safeZone` overlay toggle for preview (§4.7);
  - a `stamp` overlay;
  - a `quiz` pause card with countdown ring;
  - a `map` visual (SVG basemap, highlight region, camera move);
  - a `character` visual (SVG stick/flat rig with named poses, mouth-flap from amplitude, two speakers);
  - `bars` array/sort primitive;
  - a `loop: true` spec flag that cross-dissolves the final 0.4 s into frame 0.
- **CORE:** word-level timestamps for Kokoro output (kokoro_onnx has none; align with WhisperX, BSD-2, or
  Whisper-based alignment); a `targetSeconds` hard ceiling for shorts; a QA check for frame-0 (not black or blank),
  captions inside the safe band, and the end within 0.6 s of the last word.
- **LOCAL / APP:** read `docs/research/shorts-presets.json` for the `short` mode picker; enforce the anti-template
  rule using the channel's last three spec files.

---

## 7. Entertainment shorts (added 2026-12-07)

The shorts section is not only educational. For-fun animated formats have their own research and presets:
`docs/research/shorts-entertainment.md` and `docs/research/shorts-entertainment-presets.json`. They cover:
- the "In this town…" rule-story trend made with blocky low-poly 3D, which is almost certainly what "in my town" means;
- stick-figure skits and action;
- POV skits, objects with faces, and text-message stories;
- low-poly diorama loops;
- day-in-the-life parodies and ranking gags.

That file also specifies the 2D rig (`rig2d`), the 3D scene layer (`scene3d`), the SFX synthesis bank and the
comedy-writing loop for the local LLM.
