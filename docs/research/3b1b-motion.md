# 3Blue1Brown / Manim motion craft and what our engine does with it

Goal: make the mathshort animations feel as smooth and intentional as 3Blue1Brown's, keeping our own chalk theme.
We do not copy 3b1b's scenes, scripts, characters or palette. This note covers what Manim does (with the numbers from
its source), the composition principles behind it, and what we now do (`engine/runtime/src/47-motion.js` and
`48-mathshort.js`). It ends with the gaps that are still open.

## Sources

- manimgl (3b1b/manim, master), read from raw.githubusercontent.com/3b1b/manim/master/manimlib/:
  `utils/rate_functions.py`, `animation/creation.py`, `animation/indication.py`, `animation/composition.py`,
  `animation/animation.py`, `camera/camera_frame.py`, `scene/scene.py`, `default_config.yml`
- 3b1b/manim cairo-backend `manimlib/scene/vector_space_scene.py` (LinearTransformationScene)
- 3b1b/videos `_2016/eola/chapter3.py` (Essence of Linear Algebra, chapter 3)
- ManimCommunity local install (0.22.1, in the venv): `manim/utils/rate_functions.py`, `animation/creation.py`
- Grant Sanderson's own words: 3blue1brown.com/faq and 3blue1brown.com/blog/some1

## 1. The vocabulary, with parameters

| Thing | Manim (manimgl unless noted) | Ours (`mo*`) |
|---|---|---|
| default ease | `smooth(t) = 10t³ − 15t⁴ + 6t⁵` (zero speed and acceleration at both ends). CE: sigmoid with inflection 10 | `moSmooth`, the same quintic |
| other rates | `there_and_back`, `rush_into = 2·smooth(t/2)`, `rush_from`, `double_smooth`, `lingering = squish(identity, 0, .8)`, `wiggle = there_and_back · sin(2πt)`, `there_and_back_with_pause` (pause 1/3) | `moRate.*`, all of these |
| run time / wait | `run_time = 1 s`, `wait() = 1 s` | steps 0.9 to 1.8 s (`roomy`), groups at least 1.1 s; holds come from the narration |
| LaggedStart | `lag_ratio = .05`; LaggedStartMap `run_time = 2`; total length `(n−1)·lag + 1` | `moLag(a, i, n, L)`, the same formula |
| ShowCreation | `lag_ratio = 1` (sub-paths drawn one after another) | `moCreate`: a radial wave from the diagram's origin, stroke drawn with `pathLength=1` and a dash |
| DrawBorderThenFill | `run_time 2`, `double_smooth`, stroke width 2, fill after the outline | `moCreate`: outline for the first half, fill for the second |
| Write | linear, `run_time = 1` (2 if there are 15 or more parts), lag `min(4/(n+1), .2)` (CE `4/max(1,n)`) | `moWriteEl` / `moWriteLag`: glyphs outlined (`-webkit-text-stroke`), then filled |
| Transform / TransformMatchingTex | matching parts move, others fade or write | `moTextMorph`: LCS token match, kept tokens FLIP-slide, plain numbers in the same slot roll, old tokens fade and lift, new ones are written |
| Indicate | scale 1.2, yellow, `there_and_back` | `moIndicate(p, 1.2)` |
| Flash | 12 lines, line length .2, radius .3, `run_time 1` | `moFlash` (12 rays) |
| ShowPassingFlash | `time_width .1` (VShowPassingFlash .3) | `moPassingFlash`, time width .25 |
| Circumscribe | `time_width .3`, rectangle or circle | `moCircumscribe` |
| FocusOn | `opacity .2`, `run_time 2`, a disc shrinking onto the target | `moFocusOn`: the disc starts at most 2.2× the target, opacity .14·sin², and is used only for compact targets |
| WiggleOutThenIn | scale 1.1, rotation .01·TAU, 6 wiggles, 2 s | `moRate.wiggle`, used on collisions and misses |
| camera | `CameraFrame`: animated `frame.animate.scale/move_to`; frame height 8 | `moCam` / `moCamLerp` (log-zoom) / `moViewBox`: the SVG viewBox, so the picture stays vector-sharp |
| frame rate | 30 fps (`default_config.yml`); CE production quality is 60 | 30 by default; `"fps": 60` is supported, see below |
| linear maps (EoLA) | background grey plane (stroke 1) stays while a coloured plane moves; î green, ĵ red; `leave_ghost_vectors`; basis stroke 6; `ApplyMatrix` run time 2–3 | the same structure in `linmap`, in our chalk colours |

## 2. Composition principles

Stated by Grant:
- Every motion should have an identifiable purpose (FAQ).
- Manim makes "smoothness and cleanliness of style the default".
- Motivate within the first 30 s (SoME advice).

Inferred from the source and the videos (not stated by him):
- One idea per motion.
- Things are drawn on, never just appear.
- Meaning is carried by colour.
- Pauses are where the viewer thinks.
- Old states leave ghosts.
- The camera moves slowly and seldom.
- Text changes by transforming, not by replacing.

## 3. What we did, and how each gap was closed

| Before | Manim does | Now |
|---|---|---|
| state changes were mostly instant, with a pulsing ring | eased `Transform`s of about 1 s | every one of the 8 types tweens position, colour, opacity and text; the ring pulse is gone |
| diagram appears at once | ShowCreation / DrawBorderThenFill | `moCreate` radial draw-on; on the vertical first scene, the teaser un-draws the hero, then draws the opening state |
| captions and readouts swapped | TransformMatchingTex | `moTextMorph`; live numbers during continuous processes (descent loss, θ, slope); box heights are tweened when the line count changes |
| no emphasis vocabulary | Indicate / Flash / Circumscribe / FocusOn / Wiggle | emphasis on hot/ok steps and payoffs; `motion.emphasis` per scene |
| fixed framing | CameraFrame moves | a viewBox camera: follow / wide / off. Moves are chained: each takes at least 0.9 s (longer for big zooms) and starts from wherever the last one is. A 4.5 % idle lean over holds |
| motion not tied to the voice | Grant times animations to his narration in editing | `msClock` anchors each step to the first matching spoken word, so the motion ends on the word |

Requests from the director: `mathshort.py` marks the last core beat `{"payoff": true, "emphasis": "flash"}`, extras
`circumscribe`, the recap (61 s and over) `camera: "wide"`, and the ending `emphasis: "none"`. Specs without
`motion` behave as before.

## 4. Measured: motion metrics (`scratchpad/motion_metrics.py`, diagram region only)

Columns:
- **motion %**: share of frames where something moves.
- **flips/min**: single-frame pops outside cuts.
- **spike share**: share of all change carried by pops (0 = everything eased).
- **jerk**: lower is smoother.

| video | motion % before → after | flips/min | spike share | jerk |
|---|---|---|---|---|
| binary search | 73.8* → 50.6 | 17.9 → 0.0 | .051 → .000 | .56 → .20 |
| gradient descent | 55.3 → 48.7 | 1.6 → 4.7 (step-counter ticks, 2 % of pixels) | .002 → .002 | .35 → .17 |
| linear map | 69.8* → 29.1 | 1.6 → 0.0 | .009 → .000 | .41 → .20 |
| Dijkstra | 60.4 → 62.7 | 4.8 → 0.0 | .015 → .000 | .49 → .16 |
| sieve / circle (new) | 57.8 / 62.9 | 3.9 / 0.0 | .005 / .000 | .38 / .22 |
| Manim refs (BinRef / MatRef) | 24.4 / 39.5 | 0 / 0 | 0 / 0 | .12 / .04 |

\* The old "motion" was largely the looping ring pulse, which was motion without meaning.

Native vs Manim:
- **Cost.** Manim CE Cairo rendered 1080×1920 at 30 fps for 0.17–0.21 s of wall time per second of video. Native rendering costs 0.13–0.26 s per second of video, and it already includes voice, captions and layout.
- **Timing.** Manim's BinRef runs Indicate + GrowArrow (1 s), waits .6 s, then drops and recentres (1 s each). Ours runs the same beats at 0.9–1.8 s, adds a lagged cascade, and is anchored to the words.
- **Verdict.** Stay native. Manim remains available only through the engine's existing safe template path.

## 5. 60 fps

Measured for the 40 s binary-search short with 6 workers:
- Rendering took 16.6 s at 60 fps against 10.5 s at 30 fps (1.6×).
- The file was 1.3× bigger.

Recommendation: keep 30 fps as the default (Manim's own default) and offer `"fps": 60` for finals with big camera moves.
I have not judged 60 fps playback by eye.

## 6. Remaining gaps (honest)

- Shapes do not morph point by point: a square becoming a circle has no equivalent. We tween attributes and positions only.
- Text morphs are per token, not per glyph or LaTeX sub-part, and the cross-fade still overlaps for about 0.15 s.
- No long-form types use the layer yet. The `mo*` API is ready for them.
- The 3b1b feel also comes from editing, voice and script. This work addresses motion only.
- Holds of 1.5 s or more with no motion remain: 2–4 per short, against 1–3 in the Manim refs.
