# Entertainment shorts: for-fun animated reels and how our engine should make them

Stream: RESEARCH. Compiled 2026-12-07. Companion: `docs/research/shorts-entertainment-presets.json`. Educational
shorts are in `docs/research/shorts.md`, whose evidence grades this file reuses.

**Evidence grades**
- **[P]** primary: a platform page, or the repository or video itself.
- **[M]** measured: someone counted frames or shots and published the method, even if the sample is small.
- **[R]** reputable press or an encyclopedia (Know Your Meme).
- **[V]** vendor or tool-marketing page, or a self-reported number.
- **[H]** our heuristic.

**Limits.** Reddit and the TikTok/Instagram apps could not be read directly from this environment. TikTok "discover"
pages and marketing pages are aggregators, so their dates and view counts are approximate. The most useful hard
numbers come from MIT-licensed Claude skills whose authors measured viral videos frame by frame in November 2026; they
are marked [M] with their sample sizes. This niche turns over every 2–4 weeks: newengen.com puts format-trend
lifecycles at "three to four weeks before saturation" [V] https://newengen.com/insights/instagram-trends/
(December 2026). The presets therefore describe **durable structures**. Specific memes are only examples.

---

## 0. TL;DR

1. **"In my town" is almost certainly the "In this town…" trend.** These are narrated absurd-rule stories acted out by
   blocky low-poly 3D characters in a small 3D town, with the camera drifting like a drone, a new shot every ~2 s, and
   word-by-word captions. Origin: @larpniverse's Roblox video of 2026-11-13 (the "huss huss huss" meme). It was copied
   into a story format within days and flooded with one-click AI tools by late November.
   [R] https://knowyourmeme.com/memes/huss-huss-huss-in-this-town-everybody-goes-out-partying-except-me
   "In my town / in my school" openers are documented variants [V].
   "Poly blend" is probably the user's phrase for **low-poly Blender-style 3D** of this kind. The only literal match
   is an obscure Blender add-on, PolyBlend.
2. **Our stack can make this whole family:** three.js toon-shaded blocky characters for the 3D town, an SVG rig for
   stick figures and flat 2D, Kokoro for the voices, and synthesized SFX. Others have done it in code: a 45 s
   blocky-town short rendered in three.js plus headless Chrome took 19 min in software rendering [P]
   https://www.atlascloud.ai/blog/tips/can-claude-make-animations (2026-11-25). Several MIT Claude skills exist (§5).
3. **What separates hits from flops is the story, not the render** [M]. One channel with the same look got 140k likes
   for one story and 5.5k for the next. What hits share is a production baseline:
   - a character big and readable by 1.5 s;
   - few places, revisited from new angles;
   - one visible change per sentence;
   - stickers on key words;
   - a narrator at 3.5–4.7 words/s;
   - planted details that pay off.
4. **Build items (§6):**
   - (a) a 2D rig with a ~30-verb action vocabulary;
   - (b) a low-poly `scene3d` layer: articulated blocky characters, a kit of props and buildings, a toon palette and
     player-camera rules. It should build on `model3d`, which today animates parts of a model, not characters;
   - (c) a synthesized SFX bank of about 30 sounds, with comedic-timing rules;
   - (d) a comedy-writing loop for the local LLM that requires a human seed premise.
5. **Policy and audio.**
   - Template sameness is what gets AI story channels demonetized. Story channels were reportedly hit hardest in
     November 2026 [V] (see `shorts.md` §1.4).
   - Use original or licensed audio only. Shorts over 1 min with an active Content ID claim are **blocked** [P].
   - Meme sounds (vine boom and the like) have no clear licence: synthesize our own equivalents.
   - Never use Roblox, Minecraft or other brands' names, assets or avatars unless the video is actually made in
     that game.

---

## 1. "In my town": identification

**Confidence: high** that the user means the **"In This Town" / "huss huss huss"** trend. It matches "in my town",
"poly", "animated" and the timing.

- **Origin.** On 2026-11-13 TikTok creator @larpniverse posted a Roblox video. A blocky character dribbles a
  basketball and explains that everyone in his town goes out partying except him, breathing "huss, huss, huss" as he
  trains. It passed 36M views in six days.
  [R] https://knowyourmeme.com/memes/huss-huss-huss-in-this-town-everybody-goes-out-partying-except-me (via search
  summary; page returned 403 to direct fetch).
  It riffs on the older "While they are out partying" grind meme [R].
- **Spread.** Creators reused the opening line, "In this town, [impossible rule]…", for their own stories.
  #inthistown reached ~2.6B views, and ~580k TikTok videos used the sound by 2026-12-01 [V, tool vendor]
  https://makeviral.ai/templates/huss-huss-huss-ai-trend.
  Variants include "In my town" openers, daily hero series, mystery-twist stories and 2-minute stories [V].
- **How the originals were made.** Animated by hand in Roblox Studio, screen-recorded, then a fast edit added
  narrator and captions [V] https://ovideo.io/resources/are-in-this-town-videos-ai (2026-11-30).
  AI and code versions build the town in Blender, three.js or Roblox Studio over MCP, driven by Claude [V/P]
  (https://x.com/chyderaweb3/status/2126726616973820275, https://kreelux.com/resources/roblox-story-shorts-claude-blender,
  repos in §5).
- **Saturation.** "Since early November 2026 the 'In this town' format is flooded with one-click AI videos" [M]
  laSenu/roblox-in-this-town `references/viral_patterns.md`.
- **A different "In My Town" meme exists:** the number on your door reveals how many people are really inside, with a
  creepy twist [V] (TikTok discover). It is the same opener in a horror flavour.

**Adjacent narration formats**
- **"POV: …"**: the viewer is the subject. White text of 3–4 lines starting "POV:" or "how I feel when", over a
  reaction or skit [V] https://async.com/blog/instagram-reels-formats/. Still active in 2026 [R]
  https://knowyourmeme.com/memes/pov-memes. One animated POV wave (Feb 2026) used a "POV: I travel back in time to
  hear X story" template [R] https://knowyourmeme.com/memes/pov-i-travel-back-in-time-to-hear-x-story.
- **"How I feel in my hometown"**: places paired with a fictional character edit; ironic location contrast [R].
- **"In my school / country / house…"**: the rule-world opener moved to another setting. The template is documented
  for "In this town / school / world" [M] (laSenu `story.md`).

---

## 2. Format catalogue (entertainment)

For each format below: description; beats; joke structure; pacing; visual grammar; sound; captions; voice; what
makes it feel hand-made; risk. Numbers are [M] where a source measured them and [H] otherwise.

### 2.1 Rule-world story ("In this town…" family): 3D blocky or 2D

- **Looks like:** a toy-like low-poly town with warm windows at night, blocky characters with simple painted faces,
  and a camera gliding between "stations". Small comic stickers ("ZZZ", "???", "1 HOUR LATER").
- **Beats** [M] (laSenu `story.md`, townrule.com 2026-11-22): rule → how it works (with a number) → stakes →
  "…except me" → a person we will meet again → problem → three failed tries → last chance → big moment → twist that
  flips the first line.
  Hit length 56–180 s, median ~100 s [M]. Code and AI versions often run 30–60 s [V].
- **Hook (measured on 12 hits vs 5 flops)** [M]:
  - a character big and readable by 1.5 s (11/12 hits, 0/5 flops);
  - the rule visible on that character;
  - a clean, centred frame.
  Flops opened on an empty place, a dark frame or tiny people.
- **Camera** [M]:
  - median shot 1.35–2.6 s;
  - camera moving 82–96% of the time;
  - 49–83% of cuts stay in the same place (flops: 18–33%);
  - shot mix about 45–55% wide/full, 30–40% medium, 10–15% close, 5–10% inserts;
  - two or more people in frame 40–60% of the time;
  - a "player camera": FOV 55–70°, above head height, pitched 15–30° down.
- **World** [M]: one colour world per place, saturation 0.45–0.75, warm practical lights, night and dusk welcome
  (brightness 0.27–0.55). Every place has its own people doing what the place is for. Flops had empty grey towns and
  pastel toy blocks.
- **Characters** [M]: a recurring hero with one signature item. Personality lives in the default face (bored, smug,
  calm). Big expressions only at turning points; 59% shock faces "felt far too traumatic".
- **Sound and captions** [M]:
  - narrator 3.5–4.7 words/s, no pause over 0.8 s, pitch median 170–213 Hz (lively); a flat, eerie read is a
    deliberate alternative;
  - mix −14 to −16 LUFS, music 8–12 dB under the voice, SFX on visible events;
  - captions 1–3 words in the lower third, or one big centre word, with the stressed word in yellow.
- **Hand-made signals:** planted details return at the end; named people and exact numbers; signs, clocks and phone
  screens in the world; extras with their own activity.
- **Low-effort signals** [M]: flicker, see-through bodies, sliding feet, the camera inside a wall, default idle loops,
  dancing extras, busy effects.
- **Risk:** high saturation and high template risk. Every video needs a new rule, world palette and camera style;
  laSenu's skill builds "a new world, palette and camera style for every story" [V]. Use no Roblox name or assets
  unless the video really is Roblox; the look is generic, the brand is not. Keep content family-friendly.

### 2.2 Deadpan "In my X" vignette (2D, short)

- **Looks like:** flat 2D, minimal colour, one character, an absurd rule stated flatly, then three escalating
  examples and a tag.
- **Beats [H]:** rule (0–3 s) → example 1 (3–9) → example 2, bigger (9–16) → example 3, absurd (16–24) → turn: the
  narrator breaks the rule or reveals they are the cause (24–30) → tag (30–33).
- **Joke structure:** rule of three with escalation; the turn reverses the narrator's status; a callback to example
  1 in the tag.
- **Voice:** deadpan narrator, slower than story mode (2.8–3.2 words/s); flatness is the joke. Silence of 0.4 s
  before the turn.
- **Risk:** low, if the premises are original.

### 2.3 Stick-figure skits (relatable, school/dorm, couples, work)

- **Looks like:** white background or a simple line set; 2 characters; 3–6 shots; ends on a reaction.
  TikTok aggregation shows relationship, friend-tag and school gags as the most common stick formats [V]
  https://www.tiktok.com/discover/stick-figure-animation-funny.
- **Beats [H]:** setup line (0–3) → misunderstanding or escalation ×2 (3–12) → turn (12–15) → reaction hold and tag
  (15–20). Length 10–25 s.
- **Voice options:**
  - (a) character voices, using two distinct Kokoro voices with pitch or speed offsets;
  - (b) text-only bubbles with a music bed;
  - (c) narrator plus silent acting.
  Text-only travels across languages.
- **Staging craft** (animation-principle sources, and the cartoon-3d skill's measured rules [P]):
  - pose-to-pose with 1–3 key poses per line;
  - anticipation 4–8 f, overshoot 10–20%, settle 6–12 f, then a *moving* hold (tiny drift, never frozen);
  - reactions start 6–8 f after the event, head first, body 3–6 f later;
  - blinks of 4 frames every 0.5–2.3 s;
  - comedy plays in a wide shot; hold at least 1 s after a punchline.
  Source: playlikemen/roblox-reels-skill `roblox-in-this-town/references/animation_and_effects.md` and
  `cartoon-3d-short/references/motion-camera.md`.
- **Impacts:**
  - 1-frame strike on the word;
  - a camera "kick" lasting 7 frames, flipping sign every frame (~3 px × strength);
  - a white or inverted impact frame for 1–2 f;
  - hit-stop: freeze 2–4 f on contact [H].
  Smears and speed lines are reserved for fast moves [R] (fiveable.me timing guide; animationmentor).
  Snap zooms at most 3 per short, each changing FOV by ≥40% in 5–7 f [P] (motion-camera.md).
- **Sound:** SFX density is high but functional: each visible action gets one sound, with the 2–3 hero moments
  layered.
- **Captions:** speech bubbles or speaker-tinted captions.

### 2.4 Stick action (fight, chase, "escape the screen" style)

- **Looks like:** choreography carried by music and SFX, no dialogue. The genre lineage goes back to Flash-era stick
  fights [R] https://en.wikipedia.org/wiki/Stick_figure. TikTok still shows high-speed fight animations [V].
- **Beats [H]:** calm/idle (0–2) → inciting hit (2–3) → exchange ×3 with escalating moves (3–15) → reversal (15–18)
  → finisher with hit-stop and flash (18–20) → aftermath gag (20–24).
- **Pacing:** pose changes 6–12 per second during action (animated on 2s; 15 fps feel is fine); readable pauses
  between combos.
- **Code limits:** hard choreography is the weak point of procedural rigs. Keep moves to the vocabulary in §6a and
  use camera and effects for energy.

### 2.5 POV skit

- **Looks like:** first-person framing; on-screen "POV: …" text of 3–4 lines [V]; the viewer is addressed and a
  character reacts to "you". 8–20 s.
- **Beats [H]:** POV text + situation (0–2) → escalation (2–8) → turn (8–12) → reaction hold (12–14).
- **Voice:** usually none, or one character line; music bed. Text carries the joke.

### 2.6 Objects with faces

- **Looks like:** an everyday object with a face delivers a sarcastic monologue. The diffusion versions take
  8–15 s and fewer than 50 words.
  - Structure: reveal (0–1 s), monologue to ~10 s, escalation 10–13 s, tag 13–15 s.
  - Script: one sentence of setup, two of complaint, one of escalation, one tag.
  - The voice must have personality; "neutral narration doesn't" work.
  [V] https://www.opus.pro/blog/ai-talking-object-videos (2026-05-06)
- **Code version:** a flat or low-poly object with procedural eyes, brows and a mouth (visemes), plus squash on
  stressed words. Policy-safe and novel versus the photoreal AI glut.

### 2.7 Text-message / phone story

- **Looks like:** an animated chat UI. Bubbles pop in with typing indicators and the twist lands on the last message.
  Joke formats like "Dear Santa, I'm a size…" trend weekly [V] https://chatfuel.com/blog/instagram-reels-trends
  (November 2026).
- **Beats [H]:** first message hook (0–2) → 4–8 exchanges with rising stakes (2–20) → typing… pause (20–22) →
  twist message (22–24) → reaction tag (24–27).
- **Sound:** send/receive blips, typing ticks, silence before the twist. A voice is optional (TTS reading bubbles
  in two voices).
- **Hand-made signals:** a specific invented UI (not a cloned brand app), realistic typos, read-receipt timing jokes.

### 2.8 Low-poly diorama / cozy loop (no narration)

- **Looks like:** isometric room or mini-world, flat-shaded low-poly, one warm light, a slow camera orbit or a
  day-to-night cycle, small looping life (steam, rain, cat tail), a perfect seamless loop of 8–20 s.
  Low-poly / PS1-style Blender clips draw large engagement on TikTok (one post 1.2M likes, one 482k) [V, aggregator]
  https://www.tiktok.com/discover/low-poly-animation.
  The resurgence is attributed to nostalgia and "fatigue with AI-generated imagery" [V]
  https://tridimensi.pro/blog/3d-design-trends/.
- **Why it performs [H]:** the loop ends where it starts, so watch time exceeds length; calm "save-able" content;
  the quirks of the style read as hand-made.
- **Beats:** establishing frame = end frame; 3–4 micro-events spaced evenly; optional one-line caption joke.
- **Sound:** an original lo-fi loop plus room tone (rain, clock); no voice.
- **Risk:** low per video. Uniform loops in bulk read as template, so vary the world each time.

### 2.9 "Day in the life" parody

- **Looks like:** timestamp cards ("6:00 AM"), a deadpan narrator, and escalating absurd routines of an object,
  animal, NPC or job. Day-in-the-life is an evergreen Reels category [V] https://www.anijam.ai/blog/instagram-reels-trends/.
- **Beats [H]:** wake-up (0–4) → 4–6 timestamp vignettes of 4–6 s each, escalating → breakdown or twist at the
  "night" card → callback tag.
- **Voice:** deadpan narrator, first person.

### 2.10 Countdown / ranking gag

- **Looks like:** "Top 5 X". Items 5→2 are plausible, item 1 is an absurd subversion or a callback. Uses the
  existing `rank` visual style, but in an entertainment register.
- **Beats [H]:** title (0–2) → #5…#2 at 4–5 s each → pause → #1 subversion → tag.

### 2.11 Rhythm-synced motion loop

- **Looks like:** shapes, characters or text hitting every beat of an original track; 10–20 s loop.
- **Evidence:** thin [H]. Trending audio drives reach [V], but we cannot use trending commercial audio, so this is
  a low priority.

---

## 3. Joke and story craft that transfers across formats

- **Structure:**
  - setup → escalation (rule of three, each bigger) → turn (reversal of expectation or status) → tag (a second,
    smaller laugh, often a callback);
  - story formats add planted details that return (Chekhov), plus a twist that flips the first line [M].
- **A worked example** [M]: a viral 66 s history-cartoon short (~22M views in 5 days) analysed sentence by sentence
  (playlikemen `cartoon-3d-short/references/formula-weird-choice.md`, analysis dated 2026-11-06). Its features:
  - a strange action as the hook, with a specific number;
  - the reason withheld until second 54;
  - underdog plus a fake defeat;
  - dramatic irony at ~70%;
  - the science term never named;
  - present tense, one sentence per shot, ~3 words/s;
  - no intro, outro or CTA;
  - it ends on the impact frame.
- **Specificity beats randomness:** named people, exact numbers, showable sentences [M]. Weak videos were "a moment
  or a list of weird things" [M].
- **Comment hooks that fit the premise**, for example "type your name the way my town says it": 35k comments on 624k
  likes [M]. Avoid generic "comment below" (see `shorts.md`).

---

## 4. Policy and audio rules for entertainment

- **YouTube.** The YPP inauthentic-content rules from `shorts.md` §1.4 apply with extra force. YouTube's own examples
  of disallowed content include "characters repeatedly placed in the same situation with the same outcome" and
  "templated storylines" [P] https://support.google.com/youtube/answer/1311392.
  - A recurring cast is *allowed* when each video has a distinct storyline [P].
  - The November 2026 demonetization reports centred on template-identical AI story channels [V]
    https://www.revid.ai/youtube-ai-monetization-policy.
  - Animated, unrealistic content generally needs no AI disclosure [P] https://support.google.com/youtube/answer/14328491.
- **Meta / Instagram.** Since 2026-04-30, aggregators that mainly re-upload others' work lose recommendations. About
  75% of US recommendations go to content judged original [R]
  https://techcrunch.com/2026/04/30/instagram-restricts-reach-of-content-aggregators-in-new-crackdown/ ;
  guidelines [P] https://creators.instagram.com/original-content-guidelines/
- **Music and sounds.**
  - "Shorts longer than one minute that have an active Content ID claim… will be blocked" [P]
    https://support.google.com/youtube/answer/15424877.
  - YouTube Audio Library royalty-free music "won't receive a Content ID claim" [P].
  - Popular meme sound effects have unclear ownership, and no source confirms they are safe.
  - **Rule:** music is procedural or original (we generate it), or from a licence we hold. SFX are synthesized by us
    or CC0. Never use ripped meme audio, trending songs or game sounds.
  - Trending audio can be added by the user *inside the app at upload* (licensed by the platform); our MP4 stays
    clean.
  - One reference skill also requires CC0/CC-BY recordings for SFX [P] (playlikemen `AUDIO.md`).
- **IP.**
  - Do not reproduce any creator's characters, catchphrases, signature sounds or recurring heroes. That includes the
    "huss" breathing gag itself: take the *rule-story structure* only.
  - Do not use the names, logos or avatar assets of Roblox, Minecraft, TV shows or meme characters.
  - Blocky toy characters are a generic style. Make them our own: distinct proportions, a face set and a palette.

---

## 5. Repositories worth learning from (GitHub API, 2026-12-07)

| Repo | ★ | Last push | License | What to learn |
|---|---|---|---|---|
| laSenu/roblox-in-this-town | 125 | 2026-11-20 | **MIT** | Measured viral patterns: hook, camera, shot mix, world, faces, voice. Per-sentence shot-size decision table; ~75 solved pitfalls. Knowledge only (Roblox Studio over MCP) |
| playlikemen/roblox-reels-skill | 14 | 2026-12-01 | **MIT** | three.js-in-Remotion blocky town reels; `cartoon-3d-short` motion and camera rules (kicks, snap zooms, blinks, idles); audio mix rules; pycairo 2D cutout rigs (`growkaz-cutout-tales`); Kokoro + faster-whisper |
| CocajolaOffical/town-story-engine | 92 | 2026-11-27 | MIT | "In this town" engine with bundled characters and free voices (not read in depth) |
| Harishisonline/rblx-animates-skill | 19 | 2026-11-20 | other (check) | Blender kit; licence unclear, so look but do not copy |
| ZALPRO/toonflow | 7 | 2026-10-23 | **MIT** | Stick-figure engine: two-pass ink + fill strokes, velocity-blended walk/run, 6 expressions, hand-attached props, a 9:16 stage with ground line and caption safe zones |
| bassimeledath/stix | 27 | 2026-03-01 | **MIT** | Asset-first SVG pipeline: reusable character, prop and background SVGs, per-scene position contracts, keyframe QC |
| molauu/svg-character-animator | 38 | 2026-08-19 | **MIT** | SVG state morphing with matching part IDs; idle breathe and blink |
| filippocalippo/StykAnimate-App | 1.6k | 2026-11-16 | **GPL-3.0** | Pivot / Stick Nodes-style editor and formats. Ideas only: do not vendor (GPL) |
| chrisaswain/stickman-animation-agent | 9 | 2026-08-11 | MIT | JSON character sheets with named poses, plus a deterministic compositor (see `shorts.md`) |
| DanielSWolf/rhubarb-lip-sync | 2.9k | 2026-12-07 | **MIT** | Audio → mouth shapes (A–H, X) for 2D lip-flap; CLI, offline |
| mrdoob/three.js | 120k | 2026-12-07 | MIT | `MeshToonMaterial` with gradient maps, `OutlineEffect`, skinned and hierarchical animation |
| pmndrs/postprocessing / pmndrs/drei | 3.0k / 10.2k | 2026-11/12 | Zlib / MIT | Outline, pixelation (PS1 look), dithering passes |
| mayacoda/toon-shader | 83 | 2023-10-07 | MIT | Minimal three.js toon shader reference |
| troisjs/little-planet | 50 | 2021-05-13 | none listed | Procedural low-poly planet idea. No licence: look only |
| KilledByAPixel/ZzFX | 825 | 2026-11-03 | **MIT** | Tiny parametric SFX synth (one array of params per sound). Ideal for our SFX bank |
| chr15m/jsfxr / increpare/bfxr2 | 487 / 372 | 2026-05 / 2026-11 | Unlicense / MIT | sfxr-family synths with presets (pickup, hit, jump, blip) |
| greensock/GSAP | 32k | 2026-11-04 | GSAP "standard no-charge" licence (not OSI) | Easing ideas. Do not vendor; our runtime has its own easing |
| theatre-js/theatre | 13.3k | 2024-08-14 | Apache-2.0 | Keyframe sequencing model for three.js (stale) |

---

## 6. Build requirements for our engine

The engine is code-drawn: an HTML/SVG/canvas runtime, three.js with the `model3d` visual (Sculta GLB) being built
now, Kokoro multi-voice TTS and synthesized SFX. Everything must stay a pure function of scene-local time, as
`model3d` already is.

### 6a. 2D character rig (`rig2d` visual)

**Skeleton** (2D, angles in degrees, lengths in "head units"):
- `root(hip)` → `spine` → `neck` → `head`
- `shoulder.L/R` → `upperArm` → `foreArm` → `hand`
- `hip.L/R` → `thigh` → `shin` → `foot`
- Two-bone analytic IK for hands and feet, so feet plant without sliding and hands reach props.

**Body styles:**
- `stick`: round head, single stroke; two-pass ink plus fill, as in toonflow.
- `bean`: filled capsule body, no visible joints.
- `flat`: torso shape plus limb tubes, simple clothes layer.
- `blocky2d`: rectangles; matches the 3D look.

**Character sheet (JSON):**
- proportions, colours, stroke width;
- accessory slots (hat, glasses, bag, hair shape);
- default expression (its personality);
- voice (Kokoro id, speed, pitch shift);
- walk style (bouncy, sluggish, stiff).
Characters persist across videos as a channel cast.

**Face:**
- eyes: dot, oval or half-lid; blinks of 4 frames every 0.5–2.3 s, plus one blink on every expression swap;
- brows: angle and offset;
- mouth: Rhubarb shapes A–H and X driven by the TTS audio (`rhubarb -f json`), or amplitude flaps as a fallback;
- extras: sweat drop, blush, anger vein, tears.
Grunts and shouts use one strong held face, not talking mouth swaps [P] (laSenu notes).

**Expression set:** neutral, happy, smug, bored, deadpan, confused, shock, panic, angry, sad, determined, sleepy,
in_love, disgusted.

**Pose library** (keyed, mirrored with `facing`):
- basics: stand, idle_breathe, sit, lie, crouch;
- gestures: point, wave, shrug, facepalm, arms_up, arms_crossed, hand_on_chin;
- reactions: shock_lean, cheer, cry, angry_stomp;
- everyday: type, phone_scroll, hold_prop, carry, sleep;
- movement poses: sneak, push, pull, throw, punch, kick, block, dodge, fall_back, fall_face, get_up.

**Cycles** (period in seconds; phase-locked to ground contact; IK plants feet):
- walk: 8 keys, ~1.0 s per two steps;
- run: 6 keys, ~0.6 s;
- sneak and tired_walk;
- idle: breathe 0.8% scale, head drift and eye darts every ~2.5 s;
- jump: anticipation crouch 4–8 f, launch stretch, apex hang (bunch frames at the top), fall, land squash 3–4 f,
  recover.

**Motion principles applied automatically:**
- anticipation, then overshoot of 10–20%, then a settle of 6–12 f;
- moving holds, never dead freezes;
- squash and stretch that preserves volume (sx = 1/sy) on jumps and landings;
- motion along arcs;
- smears (stretched limb or 2–3 ghost copies) for 1–2 frames when a hand or foot moves faster than ~120 px/frame;
- reaction delay of 6–8 f, head first, body 3–6 f after.

**Props:** SVG prop library attached to a hand or the head (phone, cup, ball, sign, book, bag, umbrella, sword-like
stick, laptop, food). Props have a grip point.

**Overlays:**
- speech and thought bubbles with tails that follow the speaker; text typed on in sync with words;
- stickers: "ZZZ", "???", "!", speed lines, impact star, sweat, "1 HOUR LATER" card, door labels, arrow callouts.
One sticker at a time, 0.5–2 s, never over a face.

**Camera (2D):**
- pan, follow, zoom and punch_in (≤1.5 s);
- snap_zoom: ≥40% in 5–7 f, at most 3 per short;
- kick: 7 f, sign-flip, ~3 px × strength;
- dutch tilt 4–8°;
- whip_pan (a 2-frame blur transition);
- holds that creep in slowly.

**Staging:**
- a ground line;
- 3-layer parallax (bg, mid, fg) with simple set pieces: room, street, classroom, office, bedroom, park, void;
- characters face each other in two-shots;
- the subject in the middle third; nothing within 20% of the side edges [P] (motion-camera.md);
- 9:16 safe zone from `shorts.md` §4.7.

**Director action vocabulary** (each action is `{actor, action, args, at|cue, dur?}`; the runtime fills
anticipation, settle and secondary motion itself):
- **movement:** `enter(side)`, `exit(side)`, `walk_to(x)`, `run_to(x)`, `sneak_to(x)`, `jump(height)`,
  `jump_to(x)`, `fall(dir)`, `get_up`, `sit`, `stand`, `lie_down`, `turn(facing)`;
- **gestures:** `look_at(target)`, `point(target)`, `wave`, `shrug`, `facepalm`, `cross_arms`, `cheer`,
  `cry`, `stomp`, `type`, `use_phone`;
- **props and contact:** `pick_up(prop)`, `drop(prop)`, `throw(prop, target)`, `hit(target, kind=punch|kick|slap)`,
  `get_hit(dir, strength)`, `dodge(dir)`, `push(target)`;
- **face and speech:** `react(emotion, strength)`, `expression(name)`, `say(text, voice?)`, `think(text)`,
  `blink`, `sleep`;
- **effects:** `sticker(kind, at_actor)`, `vanish(style=poof|blink)`, `appear(style)`;
- **camera:** `camera.follow(actor)`, `camera.punch_in(actor)`, `camera.snap_zoom(actor)`, `camera.kick(strength)`,
  `camera.pan_to(x)`, `camera.wide`.
- `say` automatically drives lip-flap, the bubble or speaker-tinted caption, and a voice line in TTS.

**Validation:**
- reject overlapping conflicting actions per actor (a walk must end before a turn [P]);
- clamp props to grips;
- report actors outside the safe zone.

### 6b. Low-poly 3D scene system (`scene3d`, built on the three.js in `model3d`)

`model3d` today animates the parts of a static model (orbit, explode, highlight, move). Entertainment needs
**articulated characters and sets.**

**Character primitive (`blocky` and `bean3d`):**
- boxes for head, torso, arms and legs, with pivot joints at shoulders, hips and neck;
- a canvas-texture face, so expressions are redrawn on the same head [P] (atlascloud build);
- the same expression names and the same action vocabulary as 6a, mapped to 3D joint rotations;
- walk speed matched to stride, so feet don't slide;
- the hero gets one signature item (cap, hoodie colour);
- extras run their own place activity loops with random phase, never in sync [M].

**Kit primitives:**
- house (window "eyes" possible), shop, school, tower;
- road tile, sidewalk, tree (cone or sphere), lamp post, car, bus;
- bed, desk, chair, counter, door, sign with text, clock, phone, TV.
Also: an isometric room shell (2 walls + floor) for dioramas, and a terrain plane with low-poly noise. Sculta GLB can
supply bespoke props.

**Look:**
- `MeshToonMaterial` with a 3-step gradient map, or `flatShading` Lambert;
- optional inverted-hull outline at 2–3 px;
- one hemisphere light + one directional key with soft shadows + warm practical point lights in windows.
- PS1 variant: low-res render target (e.g. 320×568) upscaled with nearest filtering, plus affine-style texture
  wobble or dither (pmndrs postprocessing).
- Colour-management note: enable sRGB output or colours wash out [P] (atlascloud).

**Palette rules** [M] (laSenu): one colour world per place, saturation 0.45–0.75, brightness 0.27–0.55 for
night/interiors, a warm practical light; no neon soup and no grey default town. No mesh or glow-gradient skies:
use flat or stepped sky colours.

**Camera vocabulary:**
- `player_cam(subject)`: the default; FOV 55–70°, 2–6 units above head height, pitched 15–30° down, 9–16 units away;
- `glide_to(station, dur=1.5–3 s)`;
- `cut_to(shot)`: on reframes of more than half the frame or more than 40% zoom [P];
- `wide`, `full`, `medium`, `close(≤1.5 s)` and `insert(object)`, with the head-share targets from laSenu's table;
- `drone(path)`, `orbit(center, period)`, `dolly_in`, `snap_zoom`, `kick`.
- Collision guard: the camera may never be inside geometry. Hide occluders for wide street shots [P].

**Per-sentence shot planner (rule table, encoded in the director):**

| The sentence is about… | Shot |
|---|---|
| A new place | wide within its first 2 s |
| Body comedy | full |
| Default | medium two-shot |
| Key reaction | medium close |
| Punchline | close punch-in, never two in a row |
| A named object | insert |

**Loops:** `loop:true` makes the camera path and all cyclic activities share one period equal to the video length.
The final frame equals frame 0. Used by diorama presets.

**Render budget:** about 1 s of software rendering per frame was reported [P]. On an M5 Pro with GPU WebGL in
headless Chrome, expect several times faster [H]; measure it.

### 6c. SFX library (synthesized; ZzFX-style parameter recipes)

Each sound gets 3–5 random-seeded variants so repeats don't sound copied. All original, so there are no Content ID
issues.

| Group | Sounds (recipe sketch) |
|---|---|
| Movement | `whoosh` (band-passed noise sweeping up then down, 250–400 ms), `swish_small`, `zip` (fast rising saw), `footstep_soft` / `footstep_hard` (filtered noise tick), `run_patter` (rapid footstep train), `jump` (square chirp up), `land` (low thump) |
| Impact | `pop` (sine 800→200 Hz in 40 ms), `thud` (60 Hz sine + noise burst, 120 ms), `punch` (noise burst + low thump + click), `slap` (bright noise crack), `crash` (noise + metallic partials, long tail), `splat` (wet filtered noise), `boing` (sine with vibrato pitch bend, 400 ms), `bonk` (wood-block resonance) |
| Comedy stingers | `record_scratch` (noise + reversed pitch sweep), `slide_whistle_up` / `_down`, `sad_trombone` (4 descending saw-brass notes with wah), `rimshot` (snare noise + tom), `deep_boom` (sub sine drop 80→30 Hz + distortion: our own "dramatic boom", not the meme sample), `glitch` (bit-crushed stutter), `cricket` (high chirp pairs), `tada` (major arpeggio) |
| UI / text | `blip_send`, `blip_receive`, `typing_tick`, `notification_ding` (sine 1320 Hz + partial, exp decay), `buzzer_wrong`, `ding_right`, `camera_shutter`, `counter_tick` |
| Ambience beds | `room_tone`, `rain`, `wind`, `city_night`, `crowd_murmur` (layered filtered noise + formant blobs), `clock_tick` |
| Character vocal-ish | `gasp` (short formant noise; low quality, so prefer silence or a Kokoro "huh" line), `effort_grunt` (Kokoro short line), `snore` (low noise in breathing envelope) |

**Comedic timing rules** ([H] unless marked):
1. **Beat before the punchline:** 0.3–0.6 s of reduced sound. Duck or drop the music for 15–20 f at the twist [P]
   (playlikemen AUDIO.md). Keep the voice flowing in narrated formats; insert the pause in skits.
2. **Hit on the frame:** align the SFX transient (first sample above 50% of peak) to the contact frame [P].
3. **Hold after the punchline:** ≥1 s on the reaction (1–1.5 s), then cut. The last shot cuts on the impact or
   punch frame, with no fade [P].
4. **One sound per visible event;** 2–3 layered hero moments per short; the same whoosh at most twice per short [P].
5. **Escalate density towards the end** (calm → busier → silence → hit).
6. **Music:** an original procedural bed 8–12 dB under the voice [M]. It resolves on the last frame [P].

### 6d. Comedy writing with the local LLM

**Known weakness.** Under naive prompting, over 90% of 1,008 ChatGPT-generated jokes were the same 25 jokes
(Jentzsch & Kersting, 2023) [R] https://arxiv.org/abs/2306.04563. Training-side work continues on this, for example
HumorGen (2026) https://arxiv.org/abs/2604.09629. LLM judges over-value novelty compared
with humans [R] (AAAI-26 Oogiri study). Pairwise, tournament-style judging tracks human preference better than
scoring alone [R] https://arxiv.org/abs/2604.19786 (HumorRank).
**So: generate many, judge pairwise, and anchor on a human-supplied specific.**

**Pipeline** (prompt templates for the director; each step is its own call with a JSON output):
1. **Seed (human):** one real, specific observation or premise: "my dorm's laundry room only works at 3 a.m."; a
   rule; a character; a frustration. Store it in the user's idea bank.
   *A human idea is required.* Without one, the model only rewrites from a seed bank the user has approved, never
   free-invents.
2. **Premise expansion:** produce 12 variants of the seed's *angle* (exaggerate / reverse / literalise / give an
   object feelings / take it to its logical extreme / wrong-person-in-charge). Ban the 20 most common joke
   templates, as a stop-list.
3. **Pairwise tournament:** a judge prompt compares premises two at a time on surprise, specificity, showability (can
   it be animated with our vocabulary?) and relatability. Keep the top 2.
4. **Skeleton fill:** choose the preset's skeleton:
   - rule-world: rule → example(number) → stakes → except-me → named person → 3 failed tries → big moment → flip;
   - skit: setup → escalation ×2 → turn → tag;
   - list: 3 plausible → 1 absurd;
   - text-story: hook message → rising exchanges → typing pause → twist.
   Write the beats as JSON with seconds, *then* the lines.
5. **Punch-up pass:**
   - put the funny word last in its sentence;
   - cut every word before a punchline that is not needed;
   - replace vague words with names and numbers;
   - one idea per line;
   - plant 2 details early and pay them off;
   - never explain the joke;
   - the tag must reference something earlier.
6. **Self-critique rubric** (score 1–5; revise anything under 4):
   - hook readable by 1.5 s;
   - every sentence showable;
   - escalation really escalates;
   - the turn is surprising but fair;
   - length within preset;
   - no cloned meme, catchphrase or character;
   - nothing mean-spirited about real groups.
7. **Stage pass:** convert lines into the action vocabulary (6a/6b) and shot plan, with SFX cues on contact frames.
8. **Human gate:** show premise, script and first-scene render to the user before the full render, as both
   reference skills do [P].

**Example skeletons** (format-level, not copied scripts):
- *Rule world:* "In this town, [everyday resource] costs [absurd currency]." → a price list with numbers → a rich
  family's version → except me: I [opposite trait] → [neighbour with a quirk] → 3 attempts to get [thing] fail →
  festival day → the currency turns out to be [planted detail].
- *Deadpan "In my X":* "In my school, [teachers/kids] [absurd rule]." → small → bigger → absurd example → "which is
  why I [narrator's twist complicity]."
- *Object monologue:* "[Object] here. You [user habit]." → two complaints → escalation (reveals a secret life) → tag
  (one word of revenge).

---

## 7. Fit ranking for our engine (entertainment)

| Rank | Format | Needs | Expected quality |
|---|---|---|---|
| 1 | Text-message story | HTML UI only | Excellent, quick |
| 2 | Deadpan "In my X" (2D) | rig2d (basic poses) | Very good |
| 3 | Objects with faces (2D/3D) | face rig on an object | Very good, novel versus AI photoreal |
| 4 | Stick skit (2 characters) | rig2d + bubbles + SFX | Good once the rig is solid |
| 5 | Rule-world story (3D blocky) | scene3d characters + kit + camera planner | Good; most engineering; biggest trend |
| 6 | Low-poly diorama loop | scene3d kit + loop | Very good; cheap per video once the kit exists |
| 7 | Day-in-the-life parody | rig2d or scene3d | Good |
| 8 | Ranking gag | existing visuals + rig2d cameo | Good |
| 9 | POV skit | rig2d | Good |
| 10 | Stick action | rig2d + combat vocabulary + effects | Medium (choreography is hard procedurally) |
| 11 | Rhythm loop | runtime only | Medium; weak without trending audio |
