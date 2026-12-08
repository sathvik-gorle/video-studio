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
                                                   // "duck": [[t0, t1, gain]] (final-timeline seconds) or [{"scene": "s4", "at": 2.1, "to": 6.0, "gain": 0}] dips the bed; a scene's "musicVolume": 0.3 scales it for that scene
                                                  // tune moods (engine/music_tunes.py, a real catchy melody under the whole video, for comedic shorts;
                                                  // used once studio.py routes them): mockumentary|sitcom|corporate|ps2menu|hustle|elevator|chase|sad|lofi, default volume ~0.3
                                                  // "slowed + reverb" Y2K moods for PS2-style parody shorts: slowed (flagship) | dreamcore (near-beatless, loading screens)
                                                  // | y2k_trance (bright 138 bpm, montages / character select) | jungle_slow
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
- `term` — key-term card, top right: `"Invariant"` or `{"text","def","label","cue"|"at","hold"}`. Use it the first time a word is defined. A scene with a term reserves the top band for the card (content starts lower), so keep that scene's visual short; long tables or code belong in a scene without one.
- `transition` — `fade` | `slide` | `zoom` | `up` | `cut`.
- `pause` — seconds held after the narration (quiz countdowns, "think about it").
- `min` — minimum length in seconds. `dur` — length when there is no `say`.

**Continuing scenes.** Two consecutive scenes with the same `type` and `heading` (quiz: same `question`; code/trace: same `code`) are one continuing build: the heading and layout stay put, items already shown stay settled, and only the new parts animate. Set `"continue": false` on the second visual to force a fresh entrance. Every cut has a 0.5 s cross-fade unless the scene says `"transition": "cut"`.

**Empty openings.** List-like visuals (bullets, compare, cards, checklist, recap, table rows, diagram nodes, quiz choices) show their not-yet-revealed items as dim placeholders (`"ghost": 0.16` default; a number or `false` on the visual or video). Still, cue the first item to the first sentence: a scene whose first cue is 10 s in looks idle. `studio preview` stills are taken late in each scene, so check entrance timing with an early frame (`--scenes N` and watch the first quarter).

**Opening frame:** the first scene is fully on screen at frame 0 (its entrance is shown settled), so the thumbnail and QA frames are never blank; `"open": "fade"` fades in from the background instead.

**Long-form chrome** is quiet by design: a small chapter tag top-left, a thin progress bar split into chapters at the bottom, and captions in a small dark box (`subtle`). Turn pieces off with `"chrome": {"chapter": false}`, `"progress": false` or `"captionStyle": "none"`.

## Text and math
Every text field accepts:
- `**word**` → accent colour; `==phrase==` → highlighter; `__word__` → underline; `` `code` `` → inline code.
- `\n` (a real newline in the JSON string) breaks the line in headings, items and captions.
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
| `derivation` | `lines` [{`tex`,`note`,`cue`,`box`}] (one `&` per line aligns at `=`; `&` inside `pmatrix`/`aligned` environments is ignored for alignment), `mode`: stack\|replace, `highlights` [{`term`,`line`,`style`: box\|brace\|underline\|color,`label`,`cue`,`until`\|`hold`}], `dim` | algebra step by step; `replace` morphs one line into the next |
| `equation` | `latex`, `heading`, `notes` [{`text`,`cue`}], `highlights` [{`term`,`cue`}] | one formula, then explain its parts |
| `plot` | `x`,`y` ranges, `curves` [{`fn`:"x^2" or `points`,`label`,`color`,`cue`,`dashed`}], `params`, `sweep` {`param`,`from`,`to`,`cue`}, `annotations` [{`type`: tangent\|secant\|area\|riemann\|point\|vline\|hline\|label, …}] | functions, derivatives (sliding tangent `x:[a,b]`), integrals (`riemann` `n:[4,32]`), parameter sweeps. `vline`/`hline` take `x`/`y` as a number or a range `[a,b]` to slide; `label` may contain `{x}`/`{y}` for the live value |
| `proof` | `claim`, `label`, `method`, `steps` [{`text`,`why`,`tag`,`cue`}], `conclude`, `qed` | proofs with a justification for each line |
| `definition` / `theorem` / `lemma` | `term` or `name`, `text`, `example`, `label` | formal statements, in a panel |
| `example` | `problem`, `steps` [{`text` or `tex`,`why`,`cue`}], `answer` {`tex` or `text`,`cue`} | worked problems |
| `quiz` | `question`, `choices` (shown from the start; per-choice `cue`/`at` to hold one back), `answer` (index), `countdown`, `ask` / `reveal` (cues), `explain` | retrieval practice; add `pause`. The answer is revealed after the pause, so the **narration must say the answer** ("…the answer is B, because…") in that scene or in a following scene with the same `question` (it continues seamlessly: say the question → pause → next scene says the answer) |
| `table` | `columns`, `rows`, `reveal`: rows, `highlights` [{`row`\|`col`\|`cell`,`color`,`cue`}], `grow` | truth tables, complexity tables, comparisons. Up to 4 columns and ~8 rows read well; at 4+ columns cells wrap (keep cells under ~6 words). Small tables scale up to fill the frame (`grow`, default 1.3, `1` to disable) |
| `structure` | `kind`: array\|list\|stack\|queue\|tree\|graph\|hash\|matrix, initial data, `ops` [{`op`,…,`cue`,`note`}] | data structures and algorithms, step by step |
| `trace` | `code`, `lang`, `steps` [{`line`,`vars`,`stack`,`heap`,`out`,`note`,`cue`}], `view`: vars\|memory, `grow` | stepping through code; the memory view draws stack frames, heap objects and reference arrows. Scales up to fill the frame (`grow`, default 1.45); a tall heap wraps into two columns |
| `network` | `kind`: mlp\|blocks\|attention; `layers` / `blocks`+`edges`+`groups` / `tokens`+`queries`\|`weights` | neural nets, architectures, attention. For blocks: `flow`: down\|up\|right\|left sets the main direction, an edge's `route`: v\|h forces vertical/horizontal exits; blocks are kept inside the frame |
| `figure` | `src` (`assets/…` in the project, or http) or pack `id`, `callouts` [{`x`,`y` %,`text`,`r`,`cue`}], `zooms` [{`rect`,`cue`}], `caption`, `credit` | a figure from a paper or textbook. Up to ~6 callouts with text; captions clamp to 2 lines. White figures on dark themes get a framed, slightly toned "paper" look |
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
| `chart` | `chart`: bar\|hbar\|line\|donut, `data` [{`label`,`value`,`highlight`}] or `series`+`labels`, `scale`: "log" (bars; tiny non-zero bars always stay visible) | data |
| `compare` | `left`/`right` {`title`,`items`,`tone`} | A vs B |
| `timeline` | `events` [{`date`,`title`,`text`,`cue`}] | history |
| `flow` | `steps` [{`title`,`text`,`cue`}] | pipelines |
| `diagram` | `nodes` [{`id`,`label`,`x`,`y` %,`style`}], `edges` [{`from`,`to`,`label`,`curve`,`dashed`}] | systems |
| `code` | `code`, `lang`, `highlight` [{`line`,`cue`}], `grow` | programs (highlighting dims the other lines). Short snippets scale up automatically (up to 1.55× for ≤6 lines); `grow: 1` keeps base size |
| `cards`, `checklist`, `quote`, `rank`, `image`, `outro` | see catalog.json | breathers and endings |
| `html` | `html`, `css`, `js` (body of `function(el, t, d, ctx)`; runs only with `"allowScripts": true`, which local-model directors must not use), `static_after` | custom signature scenes; markup is sanitized (no `<script>`, iframes, `on*` handlers or `javascript:` URLs) |

**Shorts (for-fun Reels/Shorts/TikTok)**

| type | key fields | use for |
|---|---|---|
| `chat` | `contact`, `messages` [{`from`,`text`,`reaction`,`read`,`unsend`,`zoom`}], `group`, `notifications`, `mode` | text-message stories |
| `scene3d` | `set`, `cast` [{`name`,`role`,`body`,`hair`,`hat`,`accessory`,`holds`,`at`}], `crowd` {`count`,`rule`,`except`}, `shots` [{`shot`,`subject`,`camera`,`cue`,`actions`}], `actions`, `stickers`, `loop` | low-poly 3D "In this town…" rule-world stories, cozy diorama loops |

### Retired: `rig2d` (2D stick-figure skits)

`rig2d` was retired on 2026-12-07 for quality. Do not write new `rig2d` scenes: the director, the app and `studio auto` no longer offer it. For a character story use `scene3d` (the `inkstory` style for true stories, `duo` for two-voice explainers, or a low-poly preset for comedy). The renderer is kept so projects that already contain `rig2d` scenes still build and render; their fields are documented under `retired_types` in engine/runtime/catalog.json.

### `scene3d`: low-poly 3D worlds (rule-town stories, diorama loops)

A procedural low-poly world rendered with the vendored three.js: blocky jointed characters (own proportions, faces with expressions, lip flaps on the narration), toon shading with outlines, soft shadows, strict palettes. No assets, no URLs: `lib`/`src`/`url` fields are stripped by prebuild and ignored by the runtime. Deterministic: everything is seeded, every frame is a pure function of time.

- **World chains:** consecutive `scene3d` scenes share one world and one global clock (characters keep walking across scene cuts). A scene with `set` (or `"new": true`) starts a new world. Cast definitions persist by name for the whole video.
- **`set`:** `{"kind":"town"}` — street with sidewalks, shops (`shops`: up to 4 names, e.g. Bakery, Fish Market, Hat Shop, Café — signs show the names), town hall with a clock tower, bus stop, plaza with fountain and benches, houses, trees, lamps, parked cars. `{"kind":"room","room":"bedroom|kitchen|living|classroom|office","diorama":true}` — an interior (diorama = cut-away box on a dark background). `time`: day morning golden dusk night dawn overcast; `weather`: rain snow; `world` palette: seaside meadow terracotta lilac snow. A plain string works (`"set":"cozy kitchen"`).
- **Places** (targets for `to`/`at`/`subject`): town — `street`, `bus stop`, `plaza` (fountain, square, park), each shop name (`bakery`), `behind the bakery counter` (the shopkeeper's spot), `town hall`, `home`, `crosswalk`; rooms — `bed`, `desk`, `window`, `stove`, `fridge`, `table`, `couch`, `board`, `desks`. Also any cast name, `camera`, `left`/`right`/`back`, or `[x, z]` metres.
- **More set kinds (hustle/campus/city shorts; seeded, procedural, original, no brands or logos).** `{"kind":"<kind>"}`; spaces, `-` and `_` are ignored, and aliases are in brackets. An unknown kind falls back to `town` with a warning. Places per kind:
  - `office` (startup, coworking): desks, whiteboard, meeting room, standing desk, ping pong, snack wall, elevator, sign, window.
  - `trading_floor` (trading, wall street, hedge fund): trading desks (multi-monitor charts), window (skyline), ticker, aisle, water cooler. Reads well in a 4:3 `frame`.
  - `gym`: squat rack, bench, treadmill, mirror, dumbbells, punching bag, gym floor.
  - `mansion` (villa): supercar, front steps, driveway, pool, balcony, lawn, gate.
  - `garage` (showroom): supercar, tool wall, roller door, tires, garage.
  - `podcast` (studio): host chair, guest chair, table, on air sign.
  - `downtown` (city): bus, taxi, street, crosswalk, food cart, billboard, lobby, bus stop.
  - `cafe` (coffee shop); `coffee_chat` (or `"chat":true`) adds a two-seat corner: counter, table, window seat, menu, coffee chat.
  - `bedroom_5am` (5am, morning routine): bed, alarm clock, window (pre-dawn), desk, mirror, bedroom.
  - `dorm_room` (dorm): bed, window, desk, mini fridge, dorm.
  - `classroom`: board, teacher desk, desks, window. `lecture_hall` (auditorium, with tiered seats): podium, screen, aisle.
  - `library`: reading tables, stacks, front desk, window.
  - `campus` (quad, university, college): quad, statue (a plain figure on a plinth, no likeness), old main, science hall, commerce hall, bench.
  - `career_fair` (job fair, expo): one place per booth name, plus booths.
  - `boardroom`: table, head of the table, screen, window.
  - `elevator` (lift): elevator, elevator doors, lobby. Use `"doors":"open|closed"`.
  - `server_room` (data center): racks, console, glass door, server room.
  - `suburb` (cul-de-sac): van, cul-de-sac, home, house 10…20, driveway, hoop, lawn.
  - `rooftop`: ledge, helipad, water tower, lounge, door.
  - `parking_lot`: car, parking spot, store, barrier, cart corral.
  - `bank` (atm): teller, atm, vault, lobby.
  - `airport` (gate): gate desk, seats, window, departures board, jet bridge.
  - `private_jet`: seat, aisle, galley, cockpit door, window.
  - `beach`: shore, umbrella, lifeguard tower, beach bar, volleyball, beach.
  - `studio_night` (aliases duo, late night, night studio, desk room): host chair (a desk seat), bot spot, standing spot, window (night skyline), shelf.
  - `house_party` (aliases frat, frat house, party, lawn party, dj party): booth (a DJ booth: lit front panel with `banner`/`sign` text, spinning decks, speakers pumping on the beat, a truss of moving-head beams), dance floor (light-up tiles), porch, door, lawn edge, drinks. Night by default in spirit: string lights, pulsing colour washes, soft haze. `sign` goes on the porch fascia, `banner` hangs on the house. Runs at 120 bpm; most extras stand and dance.
  - The town also gets a second street, market stalls (`fruit stall`, …, `market`), a `playground`, flat/porch house variants, bikes and scooters, traffic lights and a train.
- **Set text** (all optional; drawn on canvas, length-clamped; use fictional names only): `sign`, `board`, `menu`, `billboard`, `slide`, `topic`, `podium`, `ticker`, `booths` [names], `halls` [names], `plaque`, `stalls` [names], `clock`/`alarm` ("4:59"), `screen`, `atm`, `cart`, `gate`, `flight`, `poster`, `van`, `car`, `carColor`, `number`.
- **`ambient`** (0–1, on `set` or the visual; default 0.85) controls background life: traffic with turning wheels, birds, drifting clouds, tree sway, blinking signals and LEDs, scrolling chart/code screens, fans, treadmill belts, pool ripples, steam, falling leaves, trains, planes and boats. `0` holds everything still (vehicles, piles and blowers driven by actions still move). Every motion is periodic and snaps to the loop length, so loops stay seamless. `"drift": true` (with an optional `"driftTo": "dusk"`) slowly shifts the light toward the next time of day; in loops it goes there and back.
- **`vehicles`** on `set`: `[{"kind":"supercar","name":"my car","at":"driveway","color":"#ffc83a","rot":90}]`, up to 4. Kinds: car supercar van scooter bus taxi bike cart. Each becomes a place (its name, with a `door` spot). The supercar is an original wedge with no make or badge.
- **Prop kinds** (in `props`): printer (copier), blower (snowmachine, moneygun, confetticannon, leafblower; `spray`: snow confetti cash leaves foam; `on`: [t0, t1] seconds, otherwise always on while `ambient` > 0), pile (`pile`: snow foam paper cash leaves; `grow`: its size from 0 to 1, default 1. To make a pile grow over time, use the `spray`/`pile` verbs), banner (`text`; a wide hanging banner), and every vehicle kind. The rest of the kit can also be used as props: treadmill, squatrack, odesk, whiteboard, espresso, atm, trafficlight, stall, boommic, lectern, bookshelf and others.
- **`cast`:** `{"name":"Milo","role":"hero","body":"slim","hair":"short","top":"#3c8db3","accessory":["scarf"],"holds":"fish","at":"bus stop"}`. body: base round slim tall broad kid elder; hair: short bob long bun ponytail spiky curly afro bald; hat: cap beanie tophat chef hardhat beret crown party bucket cowboy helmet; accessory: glasses sunglasses scarf backpack apron tie bowtie mustache beard badge cape; `kind`: cat dog seagull/bird for animals (birds hold items in the beak). Items: fish phone cup book card umbrella balloon baguette box briefcase ball flower sign laptop broom icecream banana newspaper trophy key guitar pizza apple lantern kettle plant.
- **Cast extras (shorts):** `"preset"` fills body/outfit/hair/hat/accessories/item/face in one word (fields you set win): hustler ceo intern gymbro podcaster investor barista landlord mom dad grandpa grandma cop mayor influencer courier chef security founder guru kid professor trader analyst dean student recruiter banker scientist commuter. `"style"`: `chunky` (default), `blocky` (square-headed toy, original) or `ps2` (realistic ~7-heads-tall, smooth low-poly, no outlines; pair with `look:"ps2"`); `visual.castStyle` sets it for every character. `outfit`: casual dress suit blazer tweed sweater (over a collar) quarterzip hoodie tracksuit gym finance (vest) polo turtleneck streetwear cardigan longcoat trench labcoat chef barista courier security cop. More bodies: jacked lanky boss intern; hair: slick fade manbun pompadour mohawk; hats: peaked flatcap fedora headband visor snapback (`"backwards": true`); accessories: chain watch earbuds earpiece headset headphones laptopbag gymbag lanyard sash thermalbag stubble goatee chinstrap fullbeard; items: coffee shaker energy dumbbell cash cashcase mic marker mindset (book) clipboard carkeys. Faces add smirk rage (vein, flush) crying (tears) sus side_eye sweat. Animals add `rat`, `goat`, `pigeon` (= bird). Everyone is always alive (breathing, weight shifts, glances at whoever speaks, seeded idle gestures, talk beats on stressed words, hair/tie/coat sway); `"idle": ["phone","watch","sip"]` picks the gestures (phone watch scratch tie cuffs sip cross behind neckroll lookaround nod shift), `"idle": "none"` stops them. Crowd: `{"count":24,"presets":["commuter","hustler"],"outfits":["longcoat"],"style":"ps2"}`. Unknown values fall back with a warning.
- **`crowd`:** `{"count":24,"rule":"everyone carries a fish","except":"Milo"}`. Extras queue at shops, wait at the bus stop, sit on benches, chat in the plaza and walk sidewalk loops (stepping around the cast). The rule is parsed from plain words: a carried item (`carries a fish`), a worn item (`wears a party hat`), a gait (`walks backwards`, `hops`, `runs`), a looping action (`dances`, `reads`) or an expression. It applies to extras and named cast; `except` (default: the hero) breaks it.
- **`shots`:** `{"shot":"close","subject":"Milo","camera":"snap","cue":"except","actions":[…]}` — `shot`: wide full medium close over_shoulder top_down tracking insert iso; `camera`: glide push pull orbit drone rise static handheld snap; `angle`: front side back low high; `subject`: a name, a place, `everyone`, or a list (framed together). A shot starts at its `cue` word or `at` seconds (else shots split the scene evenly). Framing is sized for the vertical frame, the lens swings around buildings and never sits behind the subject, extras that block the subject are hidden. **No `shots`:** the planner makes one shot per sentence (long sentences split), picking framing from what the sentence mentions (place → wide, short punchy line → close, a mover → tracking).
- **`actions`:** `{"who":"Milo","do":"walk","to":"bakery"}` or a string `"Milo walks to the bakery"`; `who` can be `everyone`/`crowd`. `cue` / `at` (number = seconds into the scene) pin it; otherwise actions chain per character inside their shot. `expr` sets a face for the action; `text` adds a speech bubble. Unknown verbs degrade to a small gesture with a warning. Actions at `at: 0` of the first scene of a world (sit, sleep, type…) start already in place.
- **Verbs:** **walk** **run** sneak backwards hop **fly** **teleport** (cut a character to a new spot) **turn** **look** (`at`: target or `camera`) **wave** **point** **show** (`item`, `to`) **shrug** **nod** shake_head **laugh** **cheer** **clap** **facepalm** cry think stretch bow crouch stomp panic spin **jump** **fall** get_up **sit** lie **sleep** **talk** bubble **react** (`expr`) **carry** (`item`) **drop** **wear** (`item` on the head) **phone** **read** **type** eat drink **dance** vanish appear idle sticker. Expressions: neutral happy smug bored deadpan confused shock surprised panic angry sad determined sleepy asleep in_love laugh disgusted proud.
- **`stickers`:** `["TUESDAY", {"text":"DORIS · EST. 1985","cue":"doris","dur":2}]` — flat pop text; `who` makes a bubble over a character; text with "later/hours/…" becomes a time card.
- **Loops:** `"loop": true` in the visual (plus top-level `"loop": true`, `"endTail": 0`, `"music": "none"`, `"captionStyle": "none"`, a fixed `"dur"`) snaps every cycle (walk loops, gestures, rain, steam, clock, camera orbit) to the scene length, so the last frame equals frame 0.
- **Shorts setup:** `"transition":"cut"`, `"end":"cut"`, `"progress":false`, `"chrome":{"chapter":false}`, `"captionStyle":"pop"`, `"captionWords":3`. Frame 0 is never blank.
- **`look`** (video level or on the scene that starts a world): `"toon"` (default: cel shading + outlines), `"ps2"` (early-2000s console: ~360×640 internal render scaled ×3 with hard pixels + slight softening, no AA, per-vertex lighting, tiny procedural textures — brick, asphalt, grass, paving, wood, fabric —, 64-level colour with light ordered dither, blob shadows, heavy distance fog, warm grade, faint grain; no wobble), `"ps2-cutscene"` (the softer cinematic variant: ~540×960, bilinear upscale, muted colours, soft ambient, very subtle dither), `"ps1"` (~270×480, strong vertex wobble, affine texture swim, 5-bit colour with full dither, nearest textures), `"toy"` (glossy plastic blocky toys, bright saturated flats, soft shadows + contact blobs, no outlines). Fine-tune with an object: `{"base":"ps2","pixel":3,"jitter":0,"affine":0,"levels":64,"dither":0.35,"sat":0.95,"gamma":1,"lift":0.03,"grade":"warm|cool|neutral|green|sunset|night|sepia|[r,g,b]","tex":0.5,"fog":0.6,"soft":0.5,"smooth":false,"grain":0.02,"scanlines":true,"scanAlpha":0.15}` (all clamped). A later scene in the same world may change only these picture fields (e.g. `"look":{"scanlines":true,"grade":"night"}`); materials stay the world's. Captions and HUD stay full-resolution and crisp over the low-res 3D. **Robust for a local model:** the plain strings `"ps2"`, `"ps1"`, `"toy"`.
- **Ink shorts (`"look": "ink"`, `"castStyle": "ink"`, `"cameraStyle": "glide"`):** a cartoon-short look: the cast are hand-drawn 2D characters (~3.5 heads, pebble heads, noodle limbs, plum ink line, two-tone painted shade, blinks every 0.5–2.3 s, contact shadow) on camera-facing cards driven by the full rig, so every verb, gait, prop and face works; the world gets painted brush textures, a painted sky, a near-black ink outline from depth (silhouettes, depth jumps, convex creases; no lines on wall/floor joins or the horizon; the cast is never re-outlined by it), lens blur focused on the subject's eyes on close/medium shots (wides stay sharp; ~+27% render cost on those frames), gentle bloom and grade, no grain. `"ink-sharp"` drops the lens blur. Fine-tune: `{"base":"ink","ink":0-3,"bloom":0-2,"dof":0-2,"contrast":0-0.5,"sat","grade","tex","fog"}`. `castStyle: "ink"` also works in other looks (and a character's own `"style": "ink"`). **`cameraStyle: "glide"`** (default in an ink world; scene or video level): hard cut when the next angle is a big jump (>~35° or a big move/zoom), otherwise a 18–40-frame smootherstep glide centred on the cut; every hold creeps in (0.15–0.35%/frame, faster after a `snap` word); 4–5° rolls on some shots; impacts kick the frame for 7 frames, flipping each frame. In an ink world cued reactions land 2 frames before their word (`"lead": 0-3`). Story builder: `engine/director/inkstory.py` (`make_spec(outline, seed)`: hook → setting → escalating beats → snap → deadpan double line → analogy → consequence → callback, ~3.7 words/s, stickers carry numbers only).
- **`frame`:** `"4:3"` | `"1:1"` | `"16:9"` | `{"aspect":"4:3","title":"CHAPTER 2","sub":"The Office","color":"#ffc83a"}` — renders the 3D into a centred inset with black bars (a console-cutscene "TV" inside a vertical video); `title`/`sub` sit in the top bar, captions in the bottom bar (`"captionY": 0.86` centres them there). Set on a scene or at video level. Speech bubbles/stickers are placed for the full frame (they can sit slightly off their character inside an inset).
- **`hud`** — game-UI pieces in flat HTML/CSS over the 3D, all wording from the spec, each cued with `cue` (a spoken word/phrase) or `at` (seconds into the scene), optional `dur` and `color` (`#hex`): `{"kind":"mission","title":"Open the Shop","sub":"Day 1"}` (centre band, 2.2 s), `{"kind":"money","from":0,"to":10000,"prefix":"$"}` (top-right count-up + delta pop), `{"kind":"bar","label":"Hype","from":20,"to":90,"max":100}` (segmented bar), `{"kind":"dialogue","who":"Milo","text":"…"}` (typewriter box; when the line is in the narration the letters land on the spoken words, else 38 chars/s), `{"kind":"objective","text":"Find the bakery","done":"found"}` (top-left; ticks at `done`), `{"kind":"loading","text":"LOADING","label":"TIP","tip":"…"}` (full-screen card for `dur`, default 2.2 s), `{"kind":"location","text":"Harbour Street","sub":"Seaside"}` (types on, 2.6 s), `{"kind":"minimap","radius":22}` (top-left, follows the hero, rotates with the camera, named cast as dots), `{"kind":"pause","title":"PAUSED","items":["Resume","Map","Quit"],"select":0}`, `{"kind":"pop","text":"+10 HUSTLE"}` (rising stat pop), `{"kind":"letterbox"}` (cinematic bars slide in). Items without a time use sensible defaults; unknown kinds are ignored; at most 12 per scene. With `"sfx":{"auto":true}` the mission/money/dialogue/objective/location/pause/pop cues get their sounds. Keep HUD text short (a local model: use `mission`, `money`, `location`, `dialogue`).
- **Motion direction (shorts):** the camera never sits still unless a shot says `"camera":"static"`. Default moves by shot type and beat: wide → drone/crane/glide/orbit, medium/full → push/glide/orbit/drift/crane, close → push/drift (**snap** on a short or `!` line, **whip** when the speaker changes), tracking → follow, over_shoulder → drift, address → drift/handheld (lead when walking). Extra moves: `crane` `drift` `whip` `lead` (walk-and-talk: the lens backs up ahead of the walker) `flyin` (mission-start fly-in from high and far) `follow3p`. Punchy lines (`!`/`?`) get a snap-zoom on the stressed word. Impacts (slam, trip, mic_drop) shake the lens briefly. All moves are eased and deterministic; loops snap their periods to the loop.
- **`pace`** (scene or video level): `"calm"` (~3.4 s shots) | `"lively"` (~2.1 s, vertical default) | `"frantic"` (~1.25 s). Without `shots` the planner cuts each sentence at stressed words (commas, long/capitalised words, numbers), rotating sizes (close / medium / low angle / wide / full), cutting to the listener (reaction: looks at the speaker, nods) and to an **insert** of a prop the sentence mentions that someone holds. Author shots longer than the pace get camera-only coverage (another size or the listener; actions keep their timing; `"hold": true` or `static` prevents it). Never cuts to a character who is not there. Dialogue pairs keep the 180° line (every shot of A and B stays on one side).
- **Shot types for shorts:** `address` — the to-camera talking head (early-2000s cutscene/mockumentary): medium, eye level, subject off-centre (left; the alternate angle puts them right), eyes in the lens, lips on the narration, continuous talk gestures, a point-at-the-lens beat in long takes, 2 background walkers crossing behind (`"crossers": 0` to stop, a number for more); holds up to 7 s, then cuts to a second angle or an insert of the prop mentioned; seated works (sit first); when the subject walks it becomes a walk-and-talk toward the lens. `third_person` (game follow cam behind the character). `aftermath` (wide holding the latest named `pile` + the speaker). Composition uses the visible picture's aspect (`frame` 4:3 inset included); in 4:3/landscape faces sit in the upper third, clear of low captions.
- **Everyone is doing something:** characters with nothing scripted get background business from where they are and what they hold (phone, sip, read, wipe the counter, check watch, chat in pairs with alternating speaker and mouth movement, fidget, look around); scripted characters fill gaps between actions the same way. Big moments (fall/trip/faint, slam, mic_drop, throw_money, cheer, flex, dance, spray, spawn, someone strutting past) make nearby extras and idle cast turn to look, some react (flinch, clap, cheer) with faces to match.
- **Shorts verbs** (synonyms map like the base table; unknown verbs still degrade to a gesture with a warning): **flex** **lift** curl bench **laptop** (typing, sits first when `to` is a place) **present** (whiteboard sweep) **pitch** **handshake** **high_five** fist_bump (`to`: partner; walks over, both play it) **count_money** **throw_money** (make it rain: bills fly) **check_watch** sip **take_call** record (podcast mic) **selfie** drive / get_in / get_out (`to`/`path`, `vehicle`, `color`; the car follows the driver) **slam** (desk) mic_drop **sprint** **trip** **faint** kneel pray meditate cold_plunge (shiver) wake_up alarm double_facepalm **point_at_camera** **walk_and_talk** (`dur` or `to`; camera leads) entourage (`count` or `with`: followers in a V behind) scatter (crowd runs from `to`/the hero) **spray** (`to`, `what`: foam snow confetti cash paper water, `dur`, `size`, `name`: a stream of particles from a nozzle, a pile grows on the target and stays) pile (`at`, `what`, `size`, `dur`, `name`) **group_photo** (`dur`, `banner`: cast + nearby extras run into 2–3 staggered rows facing the lens, front row kneels, flash, freeze) **freeze_frame** (`dur`, `text`: world freezes, desaturated, record scratch) slowmo (`speed` 0.1–0.9; also `"slowmo": 0.35` on any action or shot — the world clock jumps back at the next cut) spawn despawn (pop in/out; appear/vanish pop too) enter exit (walk in/out of frame instead of popping) letterbox (cutscene bars; don't combine with hud letterbox) mission_start (fly-in + bars; pair with a hud `mission` at the same cue).
- **Party and bag verbs/fields:** **give** (`item`, `to`: walks over if far, hands it across; the item moves hands at the midpoint) **dj** (at a DJ booth; beat-synced decks and fist pumps, `dur: "loop"` fine) **open_bag** (rolls the bag open, a soft puff rises) **still** (`dur`: freeze in place; while anyone is still the party beat, beams and speakers stop) **sniff** (quick head tilt to the held bag, or a knuckle swipe when the hands are busy; small puff, wide eyes, tiny shiver; `big: true` for a bigger one) **sneeze** (a big white cloud from the face that drifts over whoever is in front; `cloud`: seconds it hangs, default ~3.2) **dust** (from that moment a white dusting covers the whole face, e.g. everyone caught in the sneeze; `dur` to end it). Item `bag` (paperbag, baggie, sack, brownbag) is a paper bag held upright with an open state. Cast fields: `"powder": true` or `{"from": seconds}` (white powdered nose), `"fidget": ["sniff","check_watch","sip"]` with `"every": 2.4` (a fast idle cycle), `"sniffs": true`, `"sniff_bag": true` (lift the bag to sniff). The crowd rule `"everyone carries a bag"` gives extras a bag, a powdered nose and their own sniff rhythm (on the beat at a party, never over a scripted gesture). `crowd.stand` (0–1) is the share of extras that stand instead of walking. Expressions add `pennface` (huge forced grin) and `wired` (wide-eyed). Visual-level `stickers` with `"style": "sticker"` take `tone` too; long sticker text shrinks to fit. `look` objects take `"outline": true` (ink outlines on the toy look). A `hud` location card takes `"pos": "top"|"bottom"|"left"` (e.g. `"top left"`) to keep it off faces.
- **`montage`**: `["Chad lifts", "Chad laptop", {"who":"Chad","do":"count_money","shot":"insert"}]` or `{"items":[…],"cue":"grind","each":0.5}` — a rapid run of short shots (sizes rotate, snap/push), then back to the interrupted shot.
- **Motion QA:** the page exposes `window.__s3MotionReport()` → `{shots:[{scene, shot, t0, len, type, move, subject, cameraStill, bodyStill, dead, static}], staticShots, deadSeconds, cameraStillSeconds, avgShot}`; `dead` = seconds where the lens is still (< 8 % of the view per second) and nothing on screen and large enough (≥ 12 % of the frame height) moves. With `"debug": true` static shots are pushed to `window.__errors`. Every verb also emits a sound event `{t, kind:"action", do:"<verb>", dur}` in `window.__sfxEvents()`. With `frame` set (e.g. `"4:3"`), shots are composed for the inset and single-person shots are framed ~20 % tighter.
- **Framing guard:** every shot is checked at five moments (start to end) for: rays from the lens to the subject's face against the set's real geometry, a wall within 0.6 m covering most of the picture, the head's on-screen height in the visible picture (the 4:3 inset when framed; floors: medium/close 18%, over-shoulder 12%, full 7%, wide 6%, scaled ×0.62 on a full vertical canvas) and the head centre inside the central 80%. Too-small heads tighten the lens first; failures re-search the angle (12 directions) and then fall back to a medium/full on the subject; a subject who falls mid-shot gets a cut to a full shot from above; characters placed `at` another character stand beside them, never inside. Report fields add `headFrac`, `tooSmall`, `offCentre`, `wallOnLens`. `__s3MotionReport()` shots also carry `subjectVisible`, `faceAngle` (degrees between the face and the lens; under ~70 reads as a face) and `occluded` (filled for scenes the page has mounted: seek through the video before reading the report); a blocked or back-of-head shot falls back to a medium on the subject (`fallback`). An unauthored shot with no person in it (a set wide, an empty place) holds at most 1.5 s, then cuts to the nearest named character.
- **Duo (host + sidekick) shorts** (`--style duo`, built by `engine/director/duo.py`): a faceted host at a desk and a floating screen-face robot talk through a topic, one dialogue line per scene so the set and cast stay continuous. First scene's visual: `{"type":"scene3d","set":{"kind":"studio_night"},"castStyle":"faceted","cast":[{"name":"Maya","style":"faceted","at":"host chair"},{"name":"Bolt","kind":"sidekick","at":"bot spot"}],"actions":[{"who":"Maya","do":"sit","at":0}]}`; later scenes `{"type":"scene3d"}`. Each scene carries `"lines":[{"who","say","emote","gesture","sticker","icon","react"}]` (top-level `cast: {Maya: {voice}, Bolt: {voice}}` gives each speaker a voice). `emote`: neutral happy skeptical shocked smug thinking laugh sad angry. `gesture`: palms point count (`count`: n fingers) facepalm shrug think nod wave cheer. `icon` (shown on the robot's screen): ? ! check x loading $ heart idea. `sticker`: `"YES"` or `{"text","tone":"yes|no|fact|money|warning","cue":"<word>"}` — a tilted slap sticker that pops on the word, placed off faces (text only, never markup). The camera opens on a two-shot, then runs shot/reverse-shot on a 75° line with push-ins and reaction cutaways on long lines. Sidekick options: `hover` (m), `color`, `accent`, `glow`, `ring`. `python engine/director/duo.py --formats` lists the formats (myth_vs_fact, is_it_true, eli5, three_reasons, hot_take, news_30s, quiz_bot); `--demo money|cs --out <dir>` writes a sample spec.
- **Faces and lip sync (every cast style):** prebuild writes a per-scene speech track (60 Hz loudness envelope + visemes from the voice engine's phonemes, else a spelling table) into `visual.faceTrack`; mouths open with the voice, close on m/b/p and between words, and show teeth/tongue/rounded lips per sound (ink cards draw the same shapes with the pen; the sidekick shows them on its screen with a waveform). Only the voice's owner talks: multi-voice `lines` use `who`; single-voice narration moves a mouth only when `"narrator": "<name>"` is set (scene or video level). Speakers turn to within ~32° of the lens (the robot's screen ~28°), lift brows on stressed words and open slightly before a line; listeners nod. Eyes sit on the head surface with lids, saccades and seeded blinks (also on body turns); hair fringes are lifted clear of brows. A soft per-face fill keeps faces readable on dark sets. QA: `window.__s3FaceReport()` → `{stretches:[{speaker, t0, t1, corr (envelope↔mouth), mouthVar, shapes, closedFrac, faceH, yaw, eyesVisible, faceLum, bgLum, featureContrast, onScreen}], minCorr, worstYaw}`; `__s3MotionReport()` adds `speaker`, `speakerYaw`, `speakerFacing` per shot.

### `chat`: text-message stories

`{"type":"chat","contact":"Group Project","group":true,"messages":[{"from":"Maya","text":"who finished the slides??"},{"from":"me","text":"me!! i did all twelve","reaction":"🙌","read":true},{"from":"Theo","text":"we had to make slides?","zoom":true}]}`

`from: "me"` lines are coral and typed in the input bar; others show typing dots first. A message appears when its text is spoken (voice it with `lines` and per-person voices), else at `at`/`cue`, else after a typing delay. `reaction`, `read`, `unsend` (seconds), `notifications` [{`title`,`text`,`icon`,`color`,`after`}], `mode`: dark, `accent`. Captions are off for chat scenes unless `"captions": true`.

### Math shorts types (`theme: "chalk"`, made by `engine/director/mathshort.py`)

Eight native, deterministic diagrams for 3Blue1Brown-tradition vertical shorts. Each generates its own steps from compact data (or takes explicit `steps`), shares one head (title, italic subtitle), mono readout, state line and note, and keeps text out of the bottom 20 % and right 10 %. Scenes of one short reuse the same visual and play a window of its steps with `span: [f0, f1]` (fractions) or `from`/`to` (step indices); `cues` pin steps to spoken words. While narration talks over a settled step a thin amber ring pulses on what is current. Shared fields: `title`, `subtitle`, `kicker`, `layout` (`a` readout above diagram, `b` diagram first, `c` left-aligned), `titleStyle` (`classic` | `kicker` | `rule`), `readout`, `caption`, `note`. Colours have fixed meanings: blue structure, amber "look here", green kept/found, coral discarded, lilac special.

| type | data | modes |
|---|---|---|
| `algo_array` | `values` (≤ 16, ≤ 9 for sorts), `algo`, `target`, `view` cells/bars | binary_search linear_search bubble_sort selection_sort insertion_sort two_pointer partition kadane |
| `num_grid` | `mode`, `n`, `cols`, `k` | sieve fizzbuzz squares pascal dice flips multiples |
| `descent` | `a`, `b`, `rot`, `lr`, `momentum`, `start`, `iters` | loss bowl + path + loss inset |
| `linmap` | `matrix`, `matrices`, `show` (det, eigen), `vector` | grid transform, basis vectors, composition |
| `circle_fn` | `angles` (numbers or `"pi/2"`), `wave`, `formula: "euler"`, `labels` | unit circle, cos/sin, wave trace |
| `buckets` | `keys`, `m`, `hash` (mod sum len first), `find`, `resize` | hash insert, collisions, lookup, rehash |
| `graph_walk` | `nodes`, `edges` (`"A-B:4"`), `algo`, `start`, `target` | bfs dfs dijkstra topo |
| `fn_plot` | `fn` (safe parser), `x`, `y`, `mode`, `at`, `ns` (Riemann counts), `x0` (Newton), `hs` (secant gaps) | tangent area secant newton trace |

```json
{"type": "algo_array", "title": "Binary Search", "subtitle": "halve it until it's found", "values": [3, 8, 15, 21, 30, 42, 57, 67, 88, 91], "algo": "binary_search", "target": 67, "span": [0, 0.5], "layout": "b"}
{"type": "linmap", "title": "What a Matrix Does", "subtitle": "watch where î and ĵ land", "matrix": [[1, 1], [0, 1]], "show": ["det"], "titleStyle": "rule"}
```

#### 3D math types (`engine/runtime/src/49-math3d.js`, WebGL via the vendored three.js)

For ideas that need depth (loss surfaces, networks, point clouds, 3D linear algebra). Same chalk look, head, readout, state line, `span`/`cues`, layouts and colour meanings as above; the diagram is a WebGL stage (supersampled, MSAA, depth fog to the background) with a slow eased orbit camera that always fits the subject, and labels drawn as a 2D overlay projected from 3D (escaped, measured, ≥ 40 px on vertical / 28 px landscape, kept inside the stage, moved a line when they would cover another label, faded behind a surface). On vertical the stage is the hero: a one-line title band, then the stage (~55 % of the frame, the subject filling ≥ 80 % of its width or height, the camera closing in on the active ball / layer / cluster), then readout, state line and note directly under it; the text boxes keep one height per scene so the stage never resizes. Steps are pinned to the spoken words that name them (across scenes, the same way the 2D types anchor cues). Numbers are clamped, enums whitelisted, colours are palette roles or `#hex` only; a surface is a named function, never a formula. Optional on every type: `az`, `el` (camera degrees), `orbit` (`sway` default | `spin` | `off`), `orbitRate`, `quality` (supersampling 1–2.5, default 2), `fog` (0–0.9).

| type | data | steps (auto-generated if omitted) |
|---|---|---|
| `surface3d` | `fn` bowl valley saddle two_minima rosenbrock ripples, `a`, `b`, `rot`, `domain` disc/square, `height`, `grid`, `iters` (≤ 120), `lr`, `momentum`, `noise` (SGD, seeded), `seed`, `start` [x,y], `runs` [{lr, momentum, noise, start, label, color}] (≤ 4: step-size / optimiser comparisons), `contours` (true: a contour projection on a floor under the surface; off by default) | `it` (iteration, or one per run), `grad` (1 = gradient arrows + tangent plane), `focus`, `on` |
| `vectors3d` | `mode` vectors span transform cross project eigen, `vectors` [{v: [x,y,z], label, color}] (≤ 6), `matrix` 3×3, `names` (axis labels) | `on`, `t` (0..1 how far the matrix acted), `basis`, `cube`, `span`, `cross`, `proj`, `eig`, `guide`, `sum` |
| `neural_net3d` (vertical: layers stack top to bottom) | `layers` (2–6 layers of 1–8), `input`, `inputs`/`outputs` (labels), `activation` relu sigmoid tanh, `target`, `lr`, `seed` (weights), `mode` forward backprop both | `f` (layers lit), `b` (backprop reached), `hl` [layer, neuron], `upd` (one gradient step) |
| `points3d` | `mode` cloud kmeans pca classify knn, `points` [[x,y,z,class]] (≤ 300) or `clusters` [{center, n, spread}] (≤ 5), `n`, `seed`, `k`, `init`, `sd` (pca), `query`, `kn`, `classes` (names) | `km` (k-means: 0 centroids, odd assign, even move), `pc`, `plane`, `flat`, `norm`, `side`, `q`, `nn`, `vote` |

```json
{"type": "surface3d", "title": "Gradient Descent in 3D", "fn": "valley", "lr": 0.12, "start": [2.2, 1.5], "iters": 14}
{"type": "surface3d", "title": "The Learning Rate", "fn": "bowl", "b": 3, "start": [-2, 1], "runs": [{"lr": 0.03}, {"lr": 0.35}, {"lr": 0.8}]}
{"type": "neural_net3d", "title": "Backpropagation", "layers": [3, 4, 4, 2], "inputs": ["ears", "fur", "size"], "outputs": ["cat", "dog"], "target": 1}
{"type": "points3d", "title": "PCA", "mode": "pca"}
{"type": "vectors3d", "title": "Matrices in 3D", "mode": "transform", "matrix": [[1.5, 1, 0], [0, 1, 0], [0, 0.5, 1.2]]}
```

The 3D catalogue (`engine/director/math3d.py`, registered into `mathshort.py`): gradient_descent_3d learning_rate_3d momentum_3d saddle_points loss_landscape forward_pass backprop pca kmeans linear_classifier embeddings_knn linear_map_3d cross_product eigenvectors_3d — e.g. `studio auto --mode short --style mathshort --topic pca`. Every narrated outcome (lands / crawls / blows up / stuck in a local minimum, determinants, eigenvalues, areas) is re-simulated in Python when the spec is built.

Whole shorts without an LLM: `python3 engine/director/mathshort.py --list`, `--topic binary_search --seed 2 --seconds 40 --out <project>`, `--batch 10 --outdir <dir>` (63 topics incl. the 14 3D ones; seeds vary hook, ending, layout, title treatment, data and wording; `--seconds 61` adds a worked-example / common-mistake beat and a recap).

### Shorts options (video level)

- `captionStyle`: `pop` (each word pops in as spoken), `speaker` (whole line; spoken words lit in the speaker's colour), `word` (one big word). While a chat character talks, captions take that character's colour (`"speakerCaptions": false` turns this off). `captionY` moves the caption band (fraction of the height, or px of 1080×1920).
- `"safeZone": true | "reels" | "shorts" | "tiktok"`: preview overlay of the platform UI zones. Turn it off for the final render.
- `"loop": true`: no fade in or out; the end dissolves into frame 0. `"end": "cut"` (default after chat/scene3d) ends on the frame.
- Vertical videos never start on a blank frame: scene 1 is fully drawn at t = 0.
- `"sfx": {"auto": true}` adds the synthesized effects bed (`engine/sfx.py`): every chat/scene3d event (steps, thuds, bonks, whooshes, blips, dings; in scene3d footsteps per surface, doors, passing cars, birds, crowd and weather beds) is placed so its transient hits the frame. Add more per scene: `"sfx": [{"name": "boing", "cue": "Gerald", "gain": 0.8}]` (`cue` = spoken word or `at` seconds; optional `pitch` in semitones, `dur`). Sounds: whoosh swish_small zip footstep_soft footstep_hard run_patter jump land pop thud punch slap crash splat boing bonk record_scratch slide_whistle_up slide_whistle_down sad_trombone rimshot deep_boom glitch cricket tada blip_send blip_receive typing typing_tick notification_ding buzzer_wrong ding_right camera_shutter counter_tick room_tone rain wind clock_tick crowd_murmur snore gasp footstep_wood footstep_tile footstep_stone footstep_asphalt footstep_grass door car_pass splash squawk. Beds: `"sfx": {"auto": true, "bed": "room_tone", "bedGain": 0.3}`. Rules applied automatically: one sound per event, the same whoosh at most twice, a dip before the punchline (the last line, or `"punchline": "<word>"`), nothing after the cut. Run `python engine/sfx.py <project>` to render and inspect the bed on its own.
- **Game-HUD / hustle-parody sounds** (all synthesized, original): menu_move menu_select menu_back mission_card objective_ding money_tick money_count cash_register coin_shower level_up bar_fill fail_buzzer loading_hum save_chime text_blip text_blips pause_whoosh impact_boom (big low meme thud) air_blast (party-horn blast) slowmo_whoosh phone_buzz treadmill weights_clank car_idle car_rev door_slam crowd_gasp crowd_cheer crowd_laugh alarm_clock cash_counter paper_flutter clasp mic_drop gleam. With `auto`, a scene3d visual's `hud` items sound by `kind` at their `cue`/`at`: mission → mission_card, objective → objective_ding, money → money_count for `dur` then cash_register, bar → bar_fill (level_up when `value` ≥ `max` or `level_up: true`), dialogue → text_blips at the speaker's own pitch (`who`), loading → loading_hum, location → menu_select, pause → pause_whoosh, save → save_chime, fail → fail_buzzer; `"sfx": false` mutes an item, `"sfx": "<name>"` swaps its sound. Verbs in `actions` sound too: flex lift type count_money throw_money handshake drive mic_drop slam alarm freeze_frame (record scratch) slowmo airhorn treadmill.
- `"sfx": {"style": "retro"}`: PS2/handheld flavour — every effect band-limited to ~10 kHz with light 12-bit grit on loud parts only (no harshness, no hiss). Ambience beds (room_tone rain wind crowd_murmur loading_hum treadmill car_idle) are seamless loops, very low (≈ −40 dBFS) and dip 12 dB under speech; every effect is held ≥ 12 dB under the voice while words are spoken. In a `"loop": true` video, beds and tails wrap so the audio loops without a seam.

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
| `chalk` | near-black, Computer Modern serif, thin strokes, mono readouts, 4 accents with fixed meanings | math / CS / ML vertical shorts (`mathshort` types) |

All backgrounds are flat colour or a subtle texture (`flat`, `grain`, `grid`, `dots`, `ruled`, `ledger`, `board`, `whiteboard`, `blueprint`, `scan`). There are no glows or gradients.

Old names still work: `midnight`, `3b1b`, `math` → slate; `finance` → ledger; `paper` → editorial; `chalkdust` → chalk; `neon`, `sport`, `shorts` → poster; `clean` → swiss; `space`, `dark` → lecture; `code`, `mono` → terminal.

## Voices (Kokoro, free and local)

| voice | character | good for |
|---|---|---|
| `am_michael` | warm, confident US male | default explainer, lectures |
| `am_fenrir` | deeper, punchier US male | hype shorts |
| `af_heart` | warm, natural US female | study, general |
| `af_bella` | expressive US female | storytelling |
| `bm_george` | British male, documentary | history, science |
| `bf_emma` | British female, calm | science, study |

The full list is in catalog.json. Blend two voices with `"am_michael+bm_george"` (weighted: `"af_heart:75+af_bella:25"`, or `"af_heart:75,af_bella:25"`). `speed` 0.95–1.05 suits long lessons; Shorts use 1.08–1.12.

**Named presets** (`engine/voice/presets.py`, also on the app's Voices page with play buttons): `"voice": "<preset>"`. `explainer-plain` is stock `af_heart` at speed 1.0 with 0.5 s between sentences; `cutscene-monologue-clean`, `finance-bro-clean`, `ps2-intern-clean` are the character voices without pitch shift, prosody split or lo-fi (A/B them against the originals in `samples/voice3/`).

**Natural local voices (optional, free):** `natural-explainer`, `natural-host` + `natural-guide` (dialogue pair), `natural-cutscene`, `natural-finance-bro`, `natural-intern`, `natural-town-narrator`, `natural-mockumentary` run Qwen3-TTS on this Mac (Apache-2.0, own venv, no network). Each is cast in words by its `persona` (a natural person, never theatrical mood words); every line uses the same designed voice. No speed or pitch control — pace comes from the persona and the pause settings. About 6× slower than Kokoro. Not installed or failing → the preset's Kokoro `fallback`, with one notice line. Kokoro stays the shorts-style default unless `prefs.json` `{"defaults": {"voice_natural": true}}` (a toggle on the Voices page) or `STUDIO_VOICE_NATURAL=1`. `"qmode": "design"` on the voice speaks each line with VoiceDesign and lets a line's `"style"` (free text, e.g. `"a little amused"`) direct it; the timbre may drift slightly.

**Vocal tags** (any engine, never in captions): `<short pause>` 0.5 s, `<long pause>` 1.2 s, `<pause 2>` any seconds, `<breath>`, `<sigh>`, `<chuckle>`, `<laugh>` (short silences). Use sparingly. `[beat]` / `[pause 0.4]` still work.

## scene3d frame report (QA)

`window.__s3FrameReport(opt)` runs in a rendered page and checks the framing of every scene3d shot. `opt.samples` sets
the points it samples in each shot; the default is `[.15, .5, .85]`. Any scene3d scene not built yet is built for the
check and then evicted. Boxes are given in reference pixels of a picture 1080 wide (1080x1920 for vertical output).

```
{ canvas: {w, h}, ref: {w: 1080, h: 1920}, safe: {x0: 90, x1: 972, y0: 260, y1: 1536}, vertical: true,
  letterbox: false, bad: <shots with a problem>,
  shots: [{ scene, shot, t0, t1, type, move, subjects: [names], fallback,
            solve: {zoom, wider, higher, az, fit: {k, x, y, with: [names]} | null},
            ok, problems: [strings],
            chars: [{ name, subject, nearShoulder, speaking, samples, inSafe, clipped, shoulderCut,
                      covered, facing, speakFacing, fill, head: {x0, y0, x1, y1} }] }] }
```

The `safe` box is the central 900x1400 of the picture, keeping the bottom 20% (captions) and the right 10% (platform
buttons) clear. `chars` lists every named character that is a subject or appears in the picture. In each entry:

- `facing` is the largest angle, in degrees, between the body and the lens.
- `speakFacing` is the angle of the face while the character speaks, after the face module turns the head.
- `covered` is the largest fraction of the head box hidden behind the head or torso of someone nearer the lens.
- `fill` is the smallest fraction of the picture height the body spans. For a floating sidekick it is the head box.

A shot gets a problem string for each of these:

- A subject's head is outside the safe box. Wide, iso, top_down, aftermath and insert shots are exempt.
- A named head is cut by the edge of the picture.
- A subject's shoulder is at the edge in a medium, full or address shot with more than one subject.
- A speaking subject faces more than 60° away from the lens.
- A speaking non-subject shows the back of its head (more than 100°).
- A subject's face is more than 40% covered.
- In a close, medium, address or over-the-shoulder shot, the speaker fills less than 35% of the height.

Over-the-shoulder and third-person shots, and authored back angles beyond 100°, are exempt from the facing rules. The
near shoulder of an over-the-shoulder shot is exempt from every rule. Vertical output never letterboxes: a 4:3 `frame`
or `letterbox` HUD item is ignored at 9:16.

## Cutscene look and the met-me short (46h-cutscene.js, 46i-cutscene-sets.js, director/metme.py)

A realistic game-cutscene picture for scene3d, added alongside the other looks. Nothing changes for specs that don't ask
for it.

**Video fields**

- `"letterbox": "6:5"` (or `true`, `"cutscene"`, `"16:9"`, `"4:3"`, a number, or `{"aspect": "6:5", "y": .5}`) puts the
  picture in a band of that aspect inside a *vertical* frame, with black above and below. 6:5 at 1080x1920 is 1080x900 at
  y 510. It can also be set on one scene3d visual. (This is separate from the 4:3 `frame` / HUD `letterbox`, which still
  doesn't apply at 9:16.)
- `"captionLook": "cutscene"` gives white Helvetica-style captions with a soft shadow. `"cutscene-serif"` gives an italic
  serif.
- `"captionY": .665` sets the caption band centre as a fraction of the frame height; this value sits just under a 6:5
  band.
- `"endHold": 4` declares a deliberate hold after the last word, for QA. Use it while a sting rings out.
- `"music": {"mood": "sting"}` makes the same sting inside `studio music` (room tone, then the sting from the last
  scene's start); it ducks like a tune.
- met-me uses a `"4:5"` band (1080x1350 at y 285), `"captionY": .76` (inside the lower picture) and speaker shots with
  `"angle": 30`, alternating `"side"` and `"zoom": 1.3` (waist-up, three-quarter).

**scene3d fields**

- `"look": "cinematic"` (aliases: `cine`, `film`, `metme`, `cutscenehd`): soft, lightly fogged, graded, linear-filtered.
- `"castStyle": "cinematic"`, the default in a cinematic world, gives a realistic rig about 7.5 heads tall:
  - lofted body, with knees and elbows skinned on the CPU;
  - finger hands and a sculpted head with face decals and lip sync;
  - procedural low-res textures.
- Per-person fields on the cinematic rig:

| Field | Values |
| --- | --- |
| `outfit` | suit, blazer, quarterzip, vest, track, ski, polo, oxford, sweater, hoodie, tee, dress |
| `hair` | short, side, slick, messy, buzz, curly, long, bob, ponytail, bun, bald |
| `glasses` | `true`, `"sun"`, `"goggles"` |
| `hat` | beanie, helmet, cap |
| `skin` | 0–5 |
| `sex` | `"f"` |

- Held props are scaled to the rig.
- New gesture: `pockets` (hands in pockets).
- In cinematic worlds, the shot solver no longer counts a waist crop in medium, address or close shots as a framing
  fault.

**Sets**

| Set | Places |
| --- | --- |
| `mountain_house` | table, window, fireplace, couch, kitchen, door, screen, speaker spot |
| `ski_slope` | chairlift (sittable), slope, lodge, ski rack, trees |
| `golf_course` | cart (sittable), tee, green, pond, bunker, clubhouse, bench |
| `frat_living` | couch, pong table, kitchen, desk, speaker, door |
| `coffee_house` | counter, table, window, menu, door |
| `stone_quad` | quad, steps, bench, path; `set.name` is the plain-text hall name |

All designs are original: no brands, logos or crests.

**met-me** (`studio auto --style met-me "Wharton"`, or `python -m director.metme --demo wharton --out <dir> --make`)

- Input is a script: the X, the protagonist, invented friends, a home set, 3–9 lines and the closer.
- It compiles to a cutscene spec:
  - line 1 is a to-camera address;
  - each further line cuts away to what it names, in its own set if needed;
  - a short speaker beat leads alternate cutaways (`"beat"`, `"cue"`);
  - the closer, "You met me at a very X time in my life.", gets an address push-in.
- Audio:
  - voice preset `cutscene-monologue`;
  - music is `assets/sting.wav` from `engine/music_sting.py`. It is generated after `studio tts` from the real
    closing-line time: quiet room tone, then an original pluck/pad/drums sting from the closing line.
- Content rules are enforced on the X and every line:
  - invented first names;
  - no brands or real people;
  - the X is never an ethnicity, religion, nationality, gender, sexuality or disability.

## PS2 capture look and the ps2-cutscene short (46m-ps2-cutscene.js, director/ps2cutscene.py)

**scene3d fields**

- `"look": "maxim"` (aliases: `ps2out`, `ps2maxim`, `ps2capture`, `ps2tv`): ps2real (46j cast, Gouraud materials) plus a
  PS2 output path: a ~640-wide internal render, quarter-res bloom and depth of field, a grade, the GS 4x4 ordered dither
  with 5-bit truncation, a vertical [1/4 1/2 1/4] de-flicker and composite YIQ chroma bleed with luma peaking. Numeric
  overrides: `expo`, `pSat`, `pGamma`, `pLift`, `peak`, `bloom`, `bloomThr`, `dof`. Deterministic; other looks unchanged.
- Set `ps2_car_backseat` (aliases `car`, `limo`, `backseat`, …): the rear cabin of an invented chauffeured saloon (two
  quilted seats with a console between, curved starlit headliner, door panels, framed glass, rear windscreen and parcel
  shelf, front seat backs). Places: `speaker spot` (left seat), `right seat`, `console`, `window`.
  `"set": {"kind": "ps2_car_backseat", "sky": "snow"}` swaps the summer mountain road for a snowy one; `"time": "night"`
  shows passing street lamps instead. In this set the lens is placed by a cabin rig from the shot type: `address` /
  `medium` = waist-up single from the front-seat position at chest height, `close` = head and shoulders, `full` or two
  subjects = the diagonal two-shot from the front passenger seat. With the maxim look the seated narrator holds the lens
  (head and eyes) for the whole line.
- Seated ps2real people still talk with their hands: the talking clip plays on arms, neck and head; `shrug`, `present`,
  `point`, `nod`, `wave`, `clap`, `cheer`, `check_watch` play on the upper body of a seated person.

**Video fields**

- `"captionLook": "ps2"` (aliases `maxim`, `phrase`): whole-phrase white semibold cards with a thin dark stroke, two
  balanced lines, trailing punctuation stripped. Use with `"captionStyle": "subtle"`, `"captionWords": 7`,
  `"letterbox": "4:3"` and `"captionY": .643` (about 84% down the band).

**ps2-cutscene** (`studio auto "crypto" --mode short --style maxim --premise "crypto" --project <name>`, also
`--style ps2-cutscene`; or `python -m director.ps2cutscene --demo crypto --out <dir> --make`)

- Script: the X, `me` and a silent `buddy`, `set` (`car` | `lodge`), `hook` (2 lines), `specifics` (3 second-person lines),
  `twist` (1 line), `laugh` ("Haha."). The closer is always "You met me at a very X time in my life."
- Four held shots: address (hook) → wide two-shot (specifics) → close-up push (twist + laugh) → address push (closer).
- Audio: `"audio": "ps2cutscene"` (engine/audio_profiles.py fills voice, pacing, music bed, ducking and loudness).
- Built-in scripts `crypto` and `marathon`; other X go to the Claude or local writer. met-me's content rules apply, plus a
  wider demonym list (no "<nationality> guys will tell you …").
- Format and look measurements: docs/research/maxim-style.md.
