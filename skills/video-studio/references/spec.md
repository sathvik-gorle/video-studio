# video.json reference

The machine-readable version of this page is `engine/runtime/catalog.json` (every type, field, theme and voice).

```json
{
  "title": "Structural Recursion on Lists",       // also the output filename
  "format": "landscape",                          // landscape 1920x1080 | vertical 1080x1920 | square 1080x1080
  "theme": "slate",                               // or {"name":"slate","accent":"#hex","accent2":"#hex","bgColor":"#hex","fg":"#hex","font":"...","bodyFont":"...","bg":"grid"}
  "fps": 30,
  "targetSeconds": 1800,                          // optional; QA checks length against it
  "voice": {"voice": "am_michael", "speed": 1.0},
  "music": {"mood": "focus", "volume": 0.12},     // calm|focus|upbeat|tense|epic|wonder|none, or {"file":"assets/x.mp3"}
  "pronounce": {"S&P": "S and P"},                // voice-only respellings (captions keep the original)
  "captionStyle": "subtle",                       // subtle (default landscape) | karaoke | bold (default vertical) | minimal | none
  "captionWords": 7,
  "chrome": {"chapter": true, "progress": "chapters", "term": true, "brand": "@handle"},
  "transition": "fade", "transitionDur": 0.5,
  "chapters": [ {"title": "Lists", "scenes": [ {"say": "...", "visual": {"type": "...", ...}} ]} ]
}
```
A flat `"scenes": [...]` list also works; chapters are better for anything over ~5 minutes.

`"allowScripts": true` (video level, default off) lets `html` visuals run their `js`. Without it the html/css render and `js` is ignored with a warning. **Local-model directors, and any spec built from ingested PDFs or web pages, must never set it.**

**Scene fields**
- `say` — narration, 1–3 sentences.
- `visual` — what is on screen (types below).
- `chapter` — chapter label (carries forward). Drives the quiet top-left chapter tag and the segmented progress bar.
- `term` — key-term card, top right: `"Invariant"` or `{"text","def","label","cue"|"at","hold"}`. Use it the first time a word is defined.
- `transition` — `fade` | `slide` | `zoom` | `up` | `cut`.
- `pause` — seconds held after the narration (quiz countdowns, "think about it").
- `min` — minimum length in seconds. `dur` — length when there is no `say`.

**Long-form chrome** is quiet by design: a small chapter tag top-left, a thin progress bar split into chapters at the bottom, and captions in a small dark box (`subtle`). Turn pieces off with `"chrome": {"chapter": false}`, `"progress": false` or `"captionStyle": "none"`.

## Text and math
Every text field accepts:
- `**word**` → accent colour; `==phrase==` → highlighter; `__word__` → underline; `` `code` `` → inline code.
- `$x^2$` inline TeX, `$$\sum_k k$$` display TeX (KaTeX, rendered offline). A lone `$5` stays a dollar sign.

TeX macros for teaching:
- `\term{id}{...}` names a sub-expression. In `derivation` it flies from line to line; `highlights` target it by id.
- Colours with meaning: `\blue{}` `\teal{}` `\green{}` `\yellow{}` `\red{}` `\purple{}` `\orange{}` `\muted{}` `\acc{}`. Keep one colour per quantity for the whole video.
- `\hl{}` (marker), `\bx{}` (box), `\R \N \Z \Q`.

**Sync.** Any list-like item — bullets, steps, lines, ops, events, nodes, notes, highlights, annotations, callouts — can carry:
- `"cue": "phrase from this scene's narration"` → appears exactly when it is spoken.
- `"at": 2.5` → local seconds.

Un-cued items fall on sentence beats, or spread evenly between cued neighbours. A cue on the last word of a sentence lands late, so cue the noun that introduces the idea.

## Visual types

**Teaching (the core of long-form lessons)**

| type | key fields | use for |
|---|---|---|
| `derivation` | `lines` [{`tex`,`note`,`cue`,`box`}] (one `&` per line aligns at `=`), `mode`: stack\|replace, `highlights` [{`term`,`line`,`style`: box\|brace\|underline\|color,`label`,`cue`,`until`\|`hold`}], `dim` | algebra step by step; `replace` morphs one line into the next |
| `equation` | `latex`, `heading`, `notes` [{`text`,`cue`}], `highlights` [{`term`,`cue`}] | one formula, then explain its parts |
| `plot` | `x`,`y` ranges, `curves` [{`fn`:"x^2" or `points`,`label`,`color`,`cue`,`dashed`}], `params`, `sweep` {`param`,`from`,`to`,`cue`}, `annotations` [{`type`: tangent\|secant\|area\|riemann\|point\|vline\|hline\|label, …}] | functions, derivatives (sliding tangent `x:[a,b]`), integrals (`riemann` `n:[4,32]`), parameter sweeps |
| `proof` | `claim`, `label`, `method`, `steps` [{`text`,`why`,`tag`,`cue`}], `conclude`, `qed` | proofs with a justification for each line |
| `definition` / `theorem` / `lemma` | `term` or `name`, `text`, `example`, `label` | formal statements, in a panel |
| `example` | `problem`, `steps` [{`text` or `tex`,`why`,`cue`}], `answer` {`tex` or `text`,`cue`} | worked problems |
| `quiz` | `question`, `choices`, `answer` (index), `countdown`, `ask` / `reveal` (cues), `explain` | retrieval practice; add `pause` |
| `table` | `columns`, `rows`, `reveal`: rows, `highlights` [{`row`\|`col`\|`cell`,`color`,`cue`}] | truth tables, complexity tables, comparisons |
| `structure` | `kind`: array\|list\|stack\|queue\|tree\|graph\|hash\|matrix, initial data, `ops` [{`op`,…,`cue`,`note`}] | data structures and algorithms, step by step |
| `trace` | `code`, `lang`, `steps` [{`line`,`vars`,`stack`,`heap`,`out`,`note`,`cue`}], `view`: vars\|memory | stepping through code; the memory view draws stack frames, heap objects and reference arrows |
| `network` | `kind`: mlp\|blocks\|attention; `layers` / `blocks`+`edges`+`groups` / `tokens`+`queries`\|`weights` | neural nets, architectures, attention |
| `figure` | `src` or pack `id`, `callouts` [{`x`,`y` %,`text`,`r`,`cue`}], `zooms` [{`rect`,`cue`}], `caption`, `credit` | a figure from a paper or textbook |
| `page` | `source`, `page`, `highlights` [{`rect`,`style`,`label`,`cue`}], `zoom` | a page of the reading, highlighted |
| `clip` | `frames` (…/%05d.jpg), `count`, `fps`, `loop`, `heading`, `caption` | a rendered animation (manim, etc.) |
| `model3d` | `model` (a Sculta script) or `src` (.glb), `heading`, `caption`, `style`: flat\|technical\|clay\|wire, `camera`, `labels`, `steps` [{`action`,`part`\|`parts`,…,`cue`\|`at`,`dur`}] | a 3D object that moves: mechanisms, assemblies, exploded and cut-away views (see below) |
| `chapter` | `title`, `subtitle`, `number`, `kicker` | chapter title card with the course strip |
| `agenda` | `heading`, `items` (or none = chapter list), `current` | where we are in the lecture |
| `recap` | `heading`, `items` [{`title`,`text`,`cue`}] | end-of-chapter summary |

### `model3d`: animated 3D scenes

```json
{"type": "model3d", "heading": "Two gears, one ratio", "style": "flat",
 "model": "units(\"mm\")\npinion = gear(12, module=2, h=8, bore=3)\nwheel = gear(24, module=2, h=8, bore=5) | rot(0, 0, 7.5) | move(36, 0, 0)",
 "labels": [{"part": "pinion", "text": "Pinion · **12** teeth", "cue": "the pinion"},
            {"part": "wheel", "text": "Wheel · **24** teeth", "cue": "the wheel"}],
 "steps": [{"action": "spin", "part": "pinion", "speed": 72, "cue": "turn the pinion"},
           {"action": "spin", "part": "wheel", "speed": -36, "cue": "turn the pinion"},
           {"action": "orbit", "el": 62, "cue": "from above"}]}
```

- **Model.** `model` is a Sculta (npm `sculta-3d`, an external tool) script (Z-up, millimetres). Every top-level `name = …` becomes a part, and step `part` fields use those names. `labels` is shorthand for a list of `label` steps. `prebuild` runs Sculta and caches the GLB by content hash (`cache/models/`), so an unchanged model rebuilds instantly. `src` takes your own self-contained `.glb` file instead, given as a path inside the project (no absolute paths, `~` or `..` out of it); its top-level nodes are the parts. If Sculta is missing or the script fails, the scene falls back to a `statement`, and the reason goes to `logs/models/<scene>.log`. Sculta runs sandboxed with no file access: `load(…)`, file paths in strings and anything else that reaches outside the script are refused.
- **Defaults** give a slow orbit (`camera.drift`, 26° over the scene; `0` for a still camera) from `camera.azimuth` −32° and `camera.elevation` 24°, plus `zoom` and `fov`. The model is framed automatically and stays framed while it explodes.
- **Styles.** `flat` uses soft theme-coloured solids. `technical` uses light fills with dark edge lines (`edgeAngle`, `lineWidth`). `clay` is all neutral. `wire` draws edges only. `colors` takes `"model"` (Sculta's colours), a map of part→theme colour (`acc`, `acc2`, `teal`, `muted`, …), or a list.
- **Steps** are timed like other cues (`cue` = a phrase in the narration, or `at` seconds), with an optional `dur` in seconds. A string such as `"focus(pinion)"` also works. Each action and its fields:

| action | fields |
|---|---|
| `orbit` | `az`, `el`, `zoom` |
| `focus` | `part`/`parts`, `zoom` |
| `turntable` | `speed` (°/s), `off` |
| `explode` | `amount` (0 = assembled, 1 = wide), `axis` x\|y\|z (opens equal gaps along the axis; omit for radial), `parts` |
| `highlight` | `part`/`parts` (none = clear), `color` |
| `hide` / `show` | `part`/`parts` |
| `ghost` | `part`/`parts`, `opacity`, `off` |
| `section` | `axis` x\|y\|z, `offset` −1…1, `flip`, `parts` (cut only these), `off`; cut faces are capped |
| `label` / `unlabel` | `part`, `text` (`**bold**` = accent), `side` left\|right\|top\|bottom |
| `move` | `part`, `by` [x,y,z] in model units |
| `rotate` | `part`, `by` [rx,ry,rz] in degrees (or `axis` + `angle`), `pivot` [x,y,z] |
| `spin` | `part`, `speed` (°/s) or `rpm`, `axis` (default z), `pivot`, `off` |
| `reset` | returns the parts to their assembled pose |

  Parts spin about their own centre. For a part that is not symmetric about its centre (for example a gear with an odd tooth count, or a crank), give `pivot` as the true axle point in model units. Meshing gears need speeds in the inverse ratio of their teeth (12:24 → 72 and −36).
- Rendering uses a vendored three.js (WebGL) that loads only when a video has a `model3d` scene. Frames are a pure function of time, so parallel render workers agree. A spinning or orbiting scene is never treated as static. Labels are HTML with leader lines; they avoid each other and move into rows above and below the model in tall frames.

Plot `fn` strings are math, not code: they are parsed, never evaluated as JavaScript. Allowed: numbers, `x`, declared `params`, `+ - * / ^` (`^` is right-associative and `-x^2` is `-(x^2)`), implicit products like `2x`, parentheses, and the functions `sin cos tan asin acos atan atan2 sinh cosh tanh exp log ln log2 log10 sqrt cbrt abs floor ceil round sign min max pow` with constants `pi e tau`. Write `sin(x)`, not `Math.sin(x)`. Anything else draws nothing for that curve and logs an error.

**General**

| type | key fields | use for |
|---|---|---|
| `title` | `kicker`, `title`, `subtitle` | the opening frame |
| `statement` | `text` (with `==payoff==`), `sub` | one idea that should land |
| `bullets` | `heading`, `items` [str or {`text`,`sub`,`cue`}], `numbered` | 2–5 short points |
| `stat` | `value`, `prefix`, `suffix`, `decimals`, `label`, `ring` or `stats` [≤3] | a number worth feeling |
| `chart` | `chart`: bar\|hbar\|line\|donut, `data` [{`label`,`value`,`highlight`}] or `series`+`labels` | data |
| `compare` | `left`/`right` {`title`,`items`,`tone`} | A vs B |
| `timeline` | `events` [{`date`,`title`,`text`,`cue`}] | history |
| `flow` | `steps` [{`title`,`text`,`cue`}] | pipelines |
| `diagram` | `nodes` [{`id`,`label`,`x`,`y` %,`style`}], `edges` [{`from`,`to`,`label`,`curve`,`dashed`}] | systems |
| `code` | `code`, `lang`, `highlight` [{`line`,`cue`}] | programs (highlighting dims the other lines) |
| `cards`, `checklist`, `quote`, `rank`, `image`, `outro` | see catalog.json | breathers and endings |
| `html` | `html`, `css`, `js` (body of `function(el, t, d, ctx)`; runs only with `"allowScripts": true`, which local-model directors must not use), `static_after` | custom signature scenes; markup is sanitized (no `<script>`, iframes, `on*` handlers or `javascript:` URLs) |

## Themes

| theme | look | best for |
|---|---|---|
| `slate` | 3Blue1Brown-like near-black, Computer Modern type, blue/yellow/teal math colours | math, CS theory, proofs (default for lessons) |
| `chalkboard` | green slate, chalk texture, hand-lettered heads | lectures, intuition-first math |
| `whiteboard` | bright board, marker colours | office-hours style walkthroughs |
| `editorial` | warm paper, serif, ink + vermilion | essays, history, paper reviews |
| `swiss` | off-white, black, one red, strict left grid | clean explainers, design, systems |
| `terminal` | monospace dark, green prompt, amber | programming courses |
| `blueprint` | deep blue drafting grid, condensed caps | architectures, systems design, engineering |
| `lecture` | calm warm charcoal, amber + steel blue | hour-long lectures (easiest on the eyes) |
| `ledger` | cream ledger paper, green rules, mono figures | finance, accounting |
| `poster` | black/white + loud yellow, heavy caps | Shorts and hooks |

All backgrounds are flat colour or a subtle texture (`flat`, `grain`, `grid`, `dots`, `ruled`, `ledger`, `board`, `whiteboard`, `blueprint`, `scan`). There are no glows or gradients.

Old names still work: `midnight`, `3b1b`, `math` → slate; `finance` → ledger; `paper` → editorial; `chalk` → chalkboard; `neon`, `sport`, `shorts` → poster; `clean` → swiss; `space`, `dark` → lecture; `code`, `mono` → terminal.

## Voices (Kokoro, free and local)

| voice | character | good for |
|---|---|---|
| `am_michael` | warm, confident US male | default explainer, lectures |
| `am_fenrir` | deeper, punchier US male | hype shorts |
| `af_heart` | warm, natural US female | study, general |
| `af_bella` | expressive US female | storytelling |
| `bm_george` | British male, documentary | history, science |
| `bf_emma` | British female, calm | science, study |

The full list is in catalog.json. Blend two voices with `"am_michael+bm_george"`. `speed` 0.95–1.05 suits long lessons; Shorts use 1.08–1.12.
