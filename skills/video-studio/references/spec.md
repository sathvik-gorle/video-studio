# video.json reference

```json
{
  "title": "Why Compound Interest Wins",          // also the output filename
  "format": "landscape",                          // landscape 1920x1080 | vertical 1080x1920 | square 1080x1080
  "theme": "finance",                             // or {"name":"midnight","accent":"#ff7a00","accent2":"#ffd400","bg":"stars","font":"Georgia"}
  "fps": 30,
  "targetSeconds": 120,                           // optional; QA checks length against it
  "voice": {"voice": "am_michael", "speed": 1.0}, // see voices below
  "music": {"mood": "focus", "volume": 0.16},     // calm|focus|upbeat|tense|epic|wonder|none, or {"file":"assets/x.mp3"}
  "pronounce": {"S&P": "S and P", "ROI": "R O I"},// voice-only respellings (captions keep the original)
  "captionWords": 7,                              // words per caption chunk (default 7 landscape, 4 vertical)
  "captionStyle": "",                             // "" (boxed) | "bold" (big uppercase, no box)
  "captions": true, "progress": true, "brand": "@handle",
  "transition": "fade",                           // default per-scene transition: fade|slide|zoom|cut
  "thumbnailAt": 3.2,                             // seconds; default = end of scene 1
  "scenes": [ { "say": "...", "visual": { "type": "...", ... }, "chapter": "Part 1", "transition": "zoom", "pause": 0.5, "min": 4 } ]
}
```

**Scene fields**
- `say` — the narration for this scene, 1–3 sentences.
- `visual` — what's on screen (types below).
- `chapter` — optional label, shown top-left; carries forward to later scenes.
- `transition` — how this scene enters.
- `pause` — extra seconds held after the narration.
- `min` — minimum length in seconds.
- `dur` — length for a scene with no `say`.

**Rich text.** Works in any text field:
- `**word**` → accent color
- `==phrase==` → animated highlighter, used in `statement`
- `__word__` → underline

**Synced reveals.** Items in bullets, cards, stats, steps, events, nodes, notes, highlights and points can carry:
- `"cue": "word or phrase from this scene's narration"` — appears exactly when it's spoken
- `"at": 2.5` — local seconds

Without either, items reveal on sentence beats (one sentence per item works best) or spread evenly.

## Visual types

| type | fields | use for |
|---|---|---|
| `title` | `kicker`, `title`, `subtitle` | the hook frame, section openers |
| `statement` | `text` (use `==…==` for the payoff phrase), `sub` | one big idea, definitions, punchlines |
| `bullets` | `heading`, `items` [str or {`text`,`sub`,`cue`}], `numbered` (true/false/omit), `focus` (dim previous, default true) | 2–5 short points |
| `stat` | `value`, `prefix`, `suffix`, `decimals`, `label`, `sub`, `ring` (0–100), `from` **or** `stats`: [up to 3 of those] + `heading` | any number worth feeling |
| `chart` | `chart`: `bar`/`hbar`/`line`/`donut`; `heading`, `prefix`, `suffix`, `decimals`, `note`, `source`; bar: `data` [{`label`,`value`,`highlight`,`color`,`cue`}]; line: `series` [{`name`,`values`[],`color`}], `labels` []; donut: `data` [{`label`,`value`}], `center` | trends, comparisons, shares |
| `compare` | `heading`, `left`/`right` {`title`, `items`[], `tone`: good/bad}, `vs` | A vs B, myth vs fact, before/after |
| `timeline` | `heading`, `events` [{`date`,`title`,`text`,`cue`}] (2–6) | history, sequences over time |
| `flow` | `heading`, `steps` [{`title`,`text`,`icon`,`cue`}] (2–5) | processes, pipelines, cause → effect |
| `diagram` | `heading`, `nodes` [{`id`,`label`,`sub`,`icon`,`x`,`y` (0–100 %),`style`: accent/solid,`cue`}], `edges` [{`from`,`to`,`label`,`curve` (−0.4…0.4),`dashed`,`cue`}] | systems, relationships, architectures |
| `quote` | `text`, `by`, `role` | quotes (mark disputed attributions) |
| `equation` | `latex` (rendered as math) or `text`, `heading`, `caption`, `notes` [{`text`,`cue`}] | formulas, then explain each part |
| `code` | `code`, `lang`, `file`, `heading`, `highlight` [{`line`,`cue`,`keep`}] | programming lessons |
| `image` | `src` (assets/…), `title`, `caption`, `points` [], `credit`, `shade`: bottom/left/full/none, `from`/`to` [scale, x%, y%] (Ken Burns) | real places, objects, people, history |
| `cards` | `heading`, `items` [{`icon` (emoji), `title`, `text`, `cue`}] (2–6) | categories, tips, options |
| `checklist` | `heading`, `items` [] | recaps, action steps |
| `rank` | `rank`, `title`, `text` | top-N countdowns |
| `outro` | `title`, `subtitle`, `cta` | the ending |
| `html` | `html`, `css`, `js` (body of `function(el, t, d, ctx)`, called every frame) | signature custom animations — see visual-library.md |

## Voices (Kokoro, free and local)

| voice | character | good for |
|---|---|---|
| `am_michael` | warm, confident US male | default explainer, finance, tech |
| `am_fenrir` | deeper, punchier US male | hype shorts, sports |
| `am_puck` | bright, energetic US male | fast shorts |
| `af_heart` | warm, natural US female | study, wellness, general |
| `af_bella` | expressive US female | storytelling, lifestyle |
| `bm_george` | British male, documentary | history, science, docs |
| `bf_emma` | British female, calm | science, study |

- Blend two voices with `"am_michael+bm_george"`.
- `speed` 0.95–1.1 sounds natural. Shorts use 1.08–1.12.

## Themes

| theme | look | default background |
|---|---|---|
| `midnight` | navy, violet and cyan | moving mesh |
| `finance` | black-green, emerald and gold, mono numbers | grid |
| `paper` | warm paper, serif, rust ink | grain |
| `chalk` | chalkboard, yellow chalk | grain |
| `neon` | black, pink and cyan, uppercase | mesh |
| `clean` | white, blue | grid |
| `sport` | charcoal, orange and yellow, condensed caps | stripes |
| `space` | starfield, teal | stars |

Override with `{"name": "...", "accent": "#hex", "accent2": "#hex", "bg": "mesh|grid|stars|paper|stripes|solid"}`.
