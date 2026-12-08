# Visual direction

The goal is a lesson a good YouTube channel would publish: one idea at a time, built up in front of the viewer, in a calm frame that is comfortable to watch for an hour.

## Pick the visual for the teaching moment

| the narration… | show… |
|---|---|
| opens the video or a chapter | `title`, then `agenda`; `chapter` card at each chapter start |
| defines a word | `definition` (and `"term"` on the scene so the key-term card appears) |
| states a result | `theorem` / `lemma`; then `proof` with a `why` for every step |
| manipulates algebra | `derivation` (stack) with `\term{}` on the part that changes; `replace` mode when one expression turns into another |
| explains one formula | `equation` + `notes` cued to each symbol |
| talks about a function, a slope, an area, a parameter | `plot`: sliding `tangent`, `secant` with `h` shrinking, `riemann` with `n` growing, `sweep` a parameter |
| works a problem | `example` (problem → steps → boxed answer) |
| walks through an algorithm | `structure` with one `op` per sentence (pointers, compares, swaps, visits) |
| walks through code | `trace` (vars view for loops, memory view for references/recursion); `code` when only the shape matters |
| explains a model | `network` (mlp for neurons, blocks for architectures, attention for "what attends to what") |
| refers to the reading | `page` (highlight the sentence), `figure` (zoom + numbered callouts) |
| shows a physical object, mechanism or assembly | `model3d`: spin meshing parts, `explode` an assembly on the word "apart", `section` to show the inside, `label` each part as it is named |
| needs motion the templates can't do | `clip` from manim, or an `html` scene |
| compares | `table` (many attributes), `compare` (two sides), `chart` (numbers) |
| checks understanding | `quiz` with `countdown` and `pause`; the narration says the answer after the pause (or a second scene with the same `question` says it, and continues seamlessly) |
| wraps a chapter | `recap`, then `agenda` pointing at the next chapter |

## Compose like 3Blue1Brown
- **Build, don't present.** Reveal each line, node or step on the word that introduces it (`cue`). Nothing appears before it is spoken about.
- **Keep the object, change the view.** Show the same plot or structure across several scenes, with the same colours, adding one annotation per scene. Reuse a `\term{}` id across derivation lines so the part being transformed visibly travels.
- **Colour is meaning.** Pick a colour per quantity (`\blue{x}`, `\yellow{\Delta x}`) and keep it for the whole video: plot curves, TeX and highlights share the palette.
- **One question per scene.** Every scene answers exactly one "why" or "what happens next". If the narration has two, split the scene.
- **Ask before telling.** A `quiz` or a `statement` that poses the question, then the scene that answers it.
- **Breathe.** After 3–4 dense scenes, a `statement` or a `chapter` card. Leave the final state on screen for a beat (`pause: 0.6`).

Typical sequences:
- *Concept:* `statement` (the question) → `plot`/`structure` (intuition) → `definition` → `derivation` → `example` → `quiz` → `recap`.
- *Proof:* `theorem` → `structure`/`plot` showing why it is plausible → `proof` → `statement` with the key insight.
- *Algorithm:* `bullets` (the idea in 3 lines) → `structure` (run it) → `trace` (the code) → `table` (complexity) → `quiz`.
- *Paper:* `page` (abstract, highlighted) → `figure` (zoom through the architecture) → `network` blocks → `equation` (the key formula, `notes`) → `recap`.

## Design rules
- **One focal point per frame.** If two things compete, split the scene.
- **Text budget:** headings ≤ 7 words, items ≤ 12 words, no paragraphs; the narration carries the detail.
- **No empty openings.** Cue the first item to the first sentence; unrevealed list items show as dim placeholders, but a scene that stays half-empty for 10 s still reads as stalled. `studio preview` stills are late-scene, so check an early frame for entrance timing.
- **Fit the frame.** Tables: ≤ 4 columns, ≤ 8 rows, short cells. A scene with a `term` card reserves the top band; pair it with a short visual. Use `\n` in a heading to break it where you want.
- **Continuing builds.** Consecutive scenes with the same type and heading keep the heading and layout still and only animate what is new: split long traces, tables or quizzes across scenes this way.
- **Variety:** avoid 3 of the same type in a row unless it is one continuing build (e.g. three `plot` scenes on the same curve).
- **Vertical:** ≤ 3 bullets, ≤ 4 cards, short TeX lines; keep the bottom 30% for captions.
- **Transitions:** `fade` by default, `cut` between scenes of the same object (so it doesn't flicker), `zoom` into a chapter card.
- **Chapters:** every 3–8 minutes; titles a viewer would scan for.
- **Layout is automatic:** text and whole scenes shrink to fit and nothing overflows. If something renders tiny, the scene has too much in it: split it.

## Signature `html` scenes
`js` is the body of `function(el, t, d, ctx)`, called on every frame:
- `t` = seconds since the scene started
- `d` = scene duration
- `el` = the scene container (a flex column with the safe-area padding)

`ctx` gives you:
- `E` (easings: `outCubic`, `inOutCubic`, `inOutSine`, `outBack`, `outExpo`)
- `P(t, start, dur)` → 0..1
- `clamp`, `lerp`
- `rng(seed)` → deterministic random
- `W`, `H`, `VERT`, `tex(src, display)` (KaTeX → HTML), `rich(text)`
- Set `"static_after": 3.5` on the visual when the animation stops early; frames after it render much faster.

**Rules:**
- Everything must be a pure function of `t`. No `Date`, no `Math.random`, no CSS transitions, no network.
- Build the DOM once (check a flag on `el`), then update styles each frame.
- Your `css` is automatically scoped to the scene, so short class names are fine. Use `.heading` / `.subtitle` to match the engine's type.
- Use theme variables: `var(--acc)`, `var(--acc2)`, `var(--fg)`, `var(--muted)`, `var(--panel)`, `var(--line)`, the math palette `var(--m-blue|teal|green|yellow|red|purple|orange)`, `var(--font-display)`, `var(--font-num)`, and `calc(var(--u)*N)` for sizes (1u = 1px at 1080p).
- Flat fills only: no `box-shadow` glows, no gradient backgrounds, no blur.

### Recipe: dot matrix ("37 in 100")
```json
{"type":"html","html":"<h2 class='heading'>37 in 100 adults</h2><div class='dm'></div>",
 "css":".dm{display:grid;grid-template-columns:repeat(20,1fr);gap:calc(var(--u)*14);margin-top:calc(var(--u)*30)}.dm i{aspect-ratio:1;border-radius:50%;background:var(--line)}.dm i.on{background:var(--acc)}",
 "js":"const g=el.querySelector('.dm');if(!g.children.length){for(let i=0;i<100;i++)g.appendChild(document.createElement('i'));}const N=37;[...g.children].forEach((c,i)=>{const p=ctx.P(t,0.2+i*0.012,0.3);c.style.opacity=p;c.style.transform='scale('+(0.4+0.6*ctx.E.outBack(p))+')';c.classList.toggle('on',i<N&&t>1.6+i*0.02);});"}
```

### Recipe: bar race (values over years)
```json
{"type":"html","html":"<h2 class='heading'>Largest companies by value</h2><div class='yr'></div><div class='race'></div>",
 "css":".race{position:relative;flex:1}.row{position:absolute;left:0;right:0;height:calc(var(--u)*70);display:flex;align-items:center;gap:calc(var(--u)*16)}.row b{width:calc(var(--u)*230);text-align:right;font:700 calc(var(--u)*34) var(--font-body)}.row span{height:100%;border-radius:calc(var(--u)*10);background:var(--acc)}.row em{font:800 calc(var(--u)*32) var(--font-num);font-style:normal}.yr{position:absolute;right:0;bottom:0;font:900 calc(var(--u)*150) var(--font-num);color:var(--line)}",
 "js":"const D={years:[2000,2010,2020,2025],rows:{GE:[475,230,70,180],Exxon:[300,370,180,480],Apple:[5,300,2250,3400],Microsoft:[580,240,1680,3100],Nvidia:[3,8,320,3500]}};const r=el.querySelector('.race'),y=el.querySelector('.yr');if(!r.children.length)Object.keys(D.rows).forEach(k=>{const d=document.createElement('div');d.className='row';d.innerHTML='<b>'+k+'</b><span></span><em></em>';d.dataset.k=k;r.appendChild(d);});const f=ctx.clamp(t/(d*0.85))*(D.years.length-1),i=Math.min(D.years.length-2,Math.floor(f)),u=ctx.E.inOutCubic(f-i);y.textContent=Math.round(ctx.lerp(D.years[i],D.years[i+1],u));const vals=Object.entries(D.rows).map(([k,v])=>[k,ctx.lerp(v[i],v[i+1],u)]);const mx=Math.max(...vals.map(x=>x[1]));const ord=[...vals].sort((a,b)=>b[1]-a[1]).map(x=>x[0]);[...r.children].forEach(row=>{const v=vals.find(x=>x[0]===row.dataset.k)[1];row.style.top=(ord.indexOf(row.dataset.k)*90)+'px';row.querySelector('span').style.width=(v/mx*60)+'%';row.querySelector('em').textContent='$'+Math.round(v)+'B';});"}
```

### Recipe: scale circles (compare sizes)
```json
{"type":"html","html":"<h2 class='heading'>How big is a billion?</h2><div class='sc'></div>",
 "css":".sc{flex:1;display:flex;align-items:flex-end;justify-content:center;gap:calc(var(--u)*40)}.sc div{border-radius:50%;background:var(--acc);display:grid;place-items:center;color:var(--on-acc);font:800 calc(var(--u)*30) var(--font-num);text-align:center}",
 "js":"const items=[['Million',1e6],['Billion',1e9]];const s=el.querySelector('.sc');if(!s.children.length)items.forEach(()=>s.appendChild(document.createElement('div')));const max=Math.sqrt(items[items.length-1][1]);[...s.children].forEach((c,i)=>{const p=ctx.E.outCubic(ctx.P(t,0.4+i*1.2,1.2));const r=Math.max(8,Math.sqrt(items[i][1])/max*560*p);c.style.width=c.style.height=r+'px';c.textContent=r>120?items[i][0]:'';c.style.opacity=p;});"}
```

### Recipe: chat / search UI mock (tech, AI, products)
```json
{"type":"html","html":"<div class='ui'><div class='q'></div><div class='a'></div></div>",
 "css":".ui{margin:auto;width:80%;background:var(--card);border:1px solid var(--line);border-radius:calc(var(--u)*24);padding:calc(var(--u)*40);display:flex;flex-direction:column;gap:calc(var(--u)*24)}.q{align-self:flex-end;background:var(--acc);color:var(--on-acc);padding:calc(var(--u)*18) calc(var(--u)*26);border-radius:calc(var(--u)*20);font:600 calc(var(--u)*36) var(--font-body)}.a{font:500 calc(var(--u)*34)/1.4 var(--font-body);color:var(--fg);min-height:3em}",
 "js":"const Q='What is compound interest?',A='Interest you earn on your interest — growth that speeds up over time.';const q=el.querySelector('.q'),a=el.querySelector('.a');q.textContent=Q.slice(0,Math.floor(Q.length*ctx.P(t,0.2,1.0)));q.style.opacity=t>0.2?1:0;a.textContent=A.slice(0,Math.floor(A.length*ctx.P(t,1.6,2.2)))+(t>1.6&&t<3.8?'▍':'');"}
```

### Recipe: orbit / cycle (systems that loop)
```json
{"type":"html","html":"<div class='orb'><div class='core'>Sun</div></div>",
 "css":".orb{position:relative;flex:1}.core{position:absolute;left:50%;top:50%;translate:-50% -50%;width:calc(var(--u)*170);height:calc(var(--u)*170);border-radius:50%;background:var(--m-yellow);display:grid;place-items:center;font:800 calc(var(--u)*34) var(--font-display);color:var(--bg)}.orb-ring{position:absolute;left:50%;top:50%;border:2px dashed var(--line);border-radius:50%;translate:-50% -50%}.orb-pl{position:absolute;width:calc(var(--u)*40);height:calc(var(--u)*40);border-radius:50%;background:var(--acc2);translate:-50% -50%}",
 "js":"const o=el.querySelector('.orb');if(!o.dataset.b){o.dataset.b=1;[220,330,440].forEach(R=>{const r=document.createElement('div');r.className='orb-ring';r.style.width=r.style.height=2*R+'px';o.appendChild(r);const p=document.createElement('div');p.className='orb-pl';p.dataset.r=R;o.appendChild(p);});}o.querySelectorAll('.orb-pl').forEach((p,i)=>{const R=+p.dataset.r,a=t*(1.2/(i+1))+i*2;p.style.left='calc(50% + '+(Math.cos(a)*R)+'px)';p.style.top='calc(50% + '+(Math.sin(a)*R*0.45)+'px)';});"}
```

Adapt these recipes freely: real data, the narration's own words, the theme's colors. Preview each signature scene alone (`studio preview <p> --scenes N`) until it is polished.

## 3D scenes (`model3d`)
Use one when seeing the object in depth is part of the lesson: how gears mesh, what sits inside a bearing, the order of parts in an assembly. A flat diagram is clearer for anything else. Fields and actions are in spec.md.
- **Narrate the motion.** Cue `explode` on "pull it apart", `section` on "cut it open" and each `label` on the word that names the part. Keep it to 3–5 labels per scene.
- **Same model, new view.** Reuse one model across 2–3 scenes, for example assembled → exploded → `technical` with `reset`. Change the camera between them with `cut` transitions.
- **Name parts the way the narration does** (`bolt`, `washer_top`, …): part names are the handles for steps.
- **Choose the style for the purpose.** `flat` for explainers, `technical` for engineering, `clay` when form matters more than parts, `wire` for "under the hood" moments.
- Keep models simple: Sculta primitives plus `cut`/`add`/`bevel`. Use `"shadow": false` for floating diagrams and `"camera": {"drift": 0}` for a still shot.

### Recipe: cut-away (what is inside)
```json
{"type":"model3d","heading":"Inside a ball bearing","style":"flat","colors":{"shaft":"muted"},
 "model":"units(\"mm\")\nR = 20\nouter_ring = pipe(30, 23, 12, z0=0) | cut(torus(R, 4.2), at=(0,0,6))\ninner_ring = pipe(17, 10, 12, z0=0) | cut(torus(R, 4.2), at=(0,0,6))\nballs = sphere(4) | radial(10, r=R) | move(0, 0, 6)\nshaft = cyl(9.9, 26, segs=48, z0=-7)",
 "steps":[{"action":"spin","parts":["inner_ring","shaft"],"speed":90,"at":0},
          {"action":"section","axis":"y","parts":["outer_ring","inner_ring","balls"],"cue":"cut it open"},
          {"action":"label","part":"balls","text":"Balls **roll**, not slide","cue":"roll"},
          {"action":"orbit","el":40,"zoom":1.2,"cue":"closer"}]}
```

## Shorts: skits, vignettes and text stories (`rig2d`, `chat`)
For-fun vertical shorts. Characters are original and drawn by code: never copy a creator's characters, a game's sprites or a brand.

- **Formats.** Two-person skit (setup → escalation ×2 → turn → tag). "In my X era" vignette (one object or character, deadpan, 3–4 lines). POV (`"POV: …"` as a `text` card, then the scene). An object with feelings (style `toaster`, `mug`, `plant`…). A text story (`chat`). A ranking gag (`rank`, or a `rig2d` with `sticker` text numbers).
- **Comedy timing.**
  - Each beat gets its own scene, joined with `continue: true`.
  - Before the punchline: `pause` 0.3–0.6 s.
  - After it: hold the reaction 1–1.5 s, then cut. The video ends on a cut.
  - The funny word goes last in its line, and the camera hits it: `cut`/`push_in` with `"cue": "<word>"`.
- **Sound.** Add `"sfx": {"auto": true}`. Steps, thuds, bonks and whooshes land on the frame by themselves. Add at most 2–3 hero stingers (`boing`, `record_scratch`, `sad_trombone`) with `cue`, and do not stack them.
- **Voices.** Give each character a Kokoro voice in a top-level `cast`, and write the narration as `lines`. The `say` actions use the same text, so the bubbles, lip-flap and speaker-coloured captions follow the right person.
- **Captions.** Use `"captionStyle": "pop"`. Preview once with `"safeZone": true` to check that no bubble or face sits under the platform UI.
- **Local models.** Stick to the bold verbs in spec.md: `say`, `walk_to`, `enter`, `exit`, `turn`, `react`, `emote`, the common gestures, `jump`, `fall`, `get_up`, `sit`, `pick_up`, `throw`, `hit`, `sticker`, and the camera verbs `cut`, `push_in` and `pull_out`. Use 1–3 characters and fewer than 12 actions per scene.

### Example skit 1: "The Last Slice" (two voices, a fall, a punchline beat; ~32 s)
```json
{"title":"The Last Slice","format":"vertical","theme":"swiss","voice":{"voice":"am_puck","speed":1.05},
 "cast":{"pip":"am_puck","dot":"af_bella"},"turnGap":0.22,"music":{"mood":"upbeat","volume":0.08},
 "captionStyle":"pop","sfx":{"auto":true},"transition":"cut",
 "scenes":[
  {"lines":[{"who":"pip","say":"Okay. House rule."},{"who":"pip","say":"Nobody touches the last slice."},
            {"who":"dot","say":"Relax, I'm not even hungry."},{"who":"pip","say":"Good. Because I have been thinking about that slice all day."},
            {"who":"dot","say":"You've been thinking about pizza since breakfast?"},{"who":"pip","say":"Since last Tuesday."},
            {"who":"pip","say":"I named it."},{"who":"dot","say":"You named the pizza."},{"who":"pip","say":"Gerald."}],
   "pause":4.0,
   "visual":{"type":"rig2d","set":"kitchen",
    "cast":[{"id":"pip","name":"Pip","style":"stick","color":"#e4572e","hat":"cap","x":105},
            {"id":"dot","name":"Dot","style":"stick","color":"#2e86ab","hair":"bun","x":-105,"expression":"bored"}],
    "props":[{"id":"slice","kind":"pizza","x":-205,"y":138},{"id":"peel","kind":"peel","held_by":"dot"}],
    "actions":[
     {"who":"pip","do":"say","text":"Okay. House rule."},{"who":"pip","do":"point","target":"slice"},
     {"who":"pip","do":"say","text":"Nobody touches the last slice."},
     {"who":"dot","do":"say","text":"Relax, I'm not even hungry."},{"who":"dot","do":"drop"},
     {"who":"pip","do":"say","text":"Good. Because I have been thinking about that slice all day."},
     {"who":"pip","do":"emote","emotion":"in_love"},{"who":"dot","do":"react","emotion":"confused"},
     {"who":"dot","do":"say","text":"You've been thinking about pizza since breakfast?"},
     {"who":"pip","do":"say","text":"Since last Tuesday."},{"who":"pip","do":"say","text":"I named it."},{"who":"pip","do":"nod"},
     {"who":"dot","do":"say","text":"You named the pizza."},{"who":"dot","do":"facepalm"},
     {"who":"pip","do":"say","text":"Gerald."},{"who":"pip","do":"cheer"},
     {"who":"pip","do":"walk_to","x":-35},{"who":"pip","do":"fall","dir":"back"},
     {"who":"dot","do":"react","emotion":"shock"}]}},
  {"lines":[{"who":"dot","say":"You okay?"},{"who":"pip","say":"Totally fine."},{"who":"pip","say":"I meant to do that."}],
   "pause":1.9,
   "visual":{"type":"rig2d","continue":true,"actions":[
     {"who":"dot","do":"say","text":"You okay?"},{"who":"pip","do":"say","text":"Totally fine."},
     {"who":"pip","do":"say","text":"I meant to do that."},{"who":"pip","do":"thumbs_up"},
     {"who":"dot","do":"emote","emotion":"smug"},{"who":"dot","do":"pick_up","prop":"slice"},{"who":"dot","do":"turn","to":"pip"}]}},
  {"lines":[{"who":"dot","say":"Don't worry. I saved you the crust."},{"who":"pip","say":"Goodbye, Gerald."}],
   "pause":1.3,
   "visual":{"type":"rig2d","continue":true,"actions":[
     {"who":"dot","do":"say","text":"Don't worry. I saved you the crust."},
     {"who":"camera","do":"push_in","on":"dot","cue":"saved"},
     {"who":"dot","do":"throw","prop":"crust","target":"pip","cue":"crust"},
     {"who":"camera","do":"cut","shot":"close","on":"pip","cue":"Goodbye"},
     {"who":"pip","do":"say","text":"Goodbye, Gerald."},{"who":"pip","do":"emote","emotion":"deadpan"}]}}]}
```

### Example skit 2: "Toaster Has Notes" (an object with feelings, deadpan vignette; ~14 s)
```json
{"title":"Toaster Has Notes","format":"vertical","theme":"swiss","voice":"am_michael",
 "music":{"mood":"upbeat","volume":0.07},"captionStyle":"pop","sfx":{"auto":true},"transition":"cut",
 "scenes":[
  {"say":"In my toaster era. Bread goes in. Bread comes out. Nobody says thank you.","pause":0.5,
   "visual":{"type":"rig2d","set":"kitchen",
    "cast":[{"id":"tosti","name":"Tosti","style":"toaster","color":"#c9d1d9","x":0,"expression":"deadpan"},
            {"id":"mug","style":"mug","color":"#f4a259","x":210,"expression":"bored","scale":0.7}],
    "actions":[{"who":"camera","do":"push_in","on":"tosti","cue":"era"},
     {"who":"tosti","do":"say","text":"In my toaster era."},{"who":"tosti","do":"say","text":"Bread goes in."},
     {"who":"tosti","do":"jump"},{"who":"tosti","do":"say","text":"Bread comes out."},{"who":"camera","do":"pull_out"},
     {"who":"tosti","do":"say","text":"Nobody says thank you."},{"who":"mug","do":"look_at","target":"tosti"},
     {"who":"tosti","do":"react","emotion":"sad"}]}},
  {"say":"Not the butter. Not the jam. Tuesday, someone said wow. To the jam.","pause":1.4,
   "visual":{"type":"rig2d","continue":true,"actions":[
     {"who":"tosti","do":"say","text":"Not the butter."},{"who":"tosti","do":"shake_head"},
     {"who":"tosti","do":"say","text":"Not the jam."},{"who":"tosti","do":"say","text":"Tuesday, someone said wow."},
     {"who":"tosti","do":"react","emotion":"in_love"},{"who":"camera","do":"snap_zoom","on":"tosti","cue":"To"},
     {"who":"tosti","do":"say","text":"To the jam."},{"who":"tosti","do":"emote","emotion":"deadpan"},
     {"who":"mug","do":"sticker","kind":"sweat"}]}}]}
```

### Text story (`chat`)
Structure: a hook message, rising exchanges, a typing pause, then the twist with `"zoom": true`. Voice each sender with `cast` + `lines`. Messages appear as they are spoken, and the typing dots fill the gaps between them.
```json
{"type":"chat","contact":"Group Project","group":true,"status":"4 members",
 "messages":[{"from":"Maya","text":"who finished the slides??"},
             {"from":"me","text":"me!! i did all twelve 😎","reaction":"🙌","read":"Read 9:42"},
             {"from":"Theo","text":"wait","typing":1.2},{"from":"Theo","text":"we had to make slides?","reaction":"💀"},
             {"from":"Maya","text":"Theo."},
             {"from":"Theo","text":"i can do the intro!","unsend":13.2,"unsendText":"Theo unsent a message"},
             {"from":"me","text":"the intro is a slide, theo","zoom":true,"sfx":"record_scratch"}],
 "notifications":[{"title":"Calendar","text":"Presentation in 10 minutes","icon":"31","color":"#e4572e","after":3}]}
```

## Shorts in 3D: rule-town stories and cozy loops (`scene3d`)
Low-poly 3D worlds made in code (original blocky characters, never a game's or brand's look, names or catchphrases). Two formats work best:

- **"In this town…" rule-world story.** A town with one absurd rule that every extra obeys (`crowd.rule`) and one exception — the narrator (`crowd.except`, the `role: hero`). Shape: setup (the rule, shown on 2–3 people) → why it matters → the exception → attempt 1 → attempt 2 (escalate) → the turn → a tag line. 30–40 s, 12+ shots of ~2 s each, one scene per sentence or beat. The first scene has `set`, `cast`, `crowd`; later scenes only add `shots`/`actions`/`stickers` and stay in the same world.
- **Cozy diorama loop.** A cut-away room at night with rain, one character doing one calm thing (`type`, `read`, `phone`), a sleeping pet, steam, a ticking clock; `iso` shot with a slow `orbit`; `loop: true`. 10–15 s, no voice or music.
- **Directing.** Give each shot a `subject` and let one action happen in it. Put the punch word last in its line and cut to a `close` + `snap` on that word with `"cue"`. Use `over_shoulder` for an exchange, `tracking` for a walk, `wide` with subject `everyone` to show the crowd obeying the rule, `teleport` to put characters where the next beat happens (a cut hides it). Stickers (`TRY 1`, `TUESDAY`) carry the beats.
- **Local models.** Robust verbs: `walk`, `run`, `teleport`, `turn`, `look`, `wave`, `point`, `show`, `shrug`, `nod`, `laugh`, `cheer`, `clap`, `facepalm`, `talk`, `react` (+`expr`), `sit`, `sleep`, `fall`, `jump`, `dance`, `carry`, `drop`, `wear`, `phone`, `read`, `type`, `fly`. Strings work (`"Nana shows her fish"`), unknown verbs become a gesture, a script with no `shots` still gets a camera plan. Keep 2–4 named characters.
- **Pace.** Walks cover ~1.3 m/s: keep walks under ~5 m in a 2 s shot (places in the town are 8–30 m apart — `teleport` across town).

### Example 1: "The Fish Is Your ID" (rule town, ~33 s, verified in `test-scene3d-town`)
```json
{"title":"The Fish Is Your ID","format":"vertical","voice":{"voice":"am_puck","speed":1.12},"music":{"mood":"upbeat","volume":0.08},
 "captionStyle":"pop","captionWords":3,"transition":"cut","end":"cut","progress":false,"chrome":{"chapter":false},
 "scenes":[
  {"say":"In this town, everybody carries a fish.",
   "visual":{"type":"scene3d","set":{"kind":"town","time":"golden","world":"seaside","shops":["Bakery","Fish Market","Hat Shop","Café"]},
    "cast":[{"name":"Milo","role":"hero","hair":"short","top":"#3c8db3","accessory":["scarf"],"at":[-11.5,4.9]},
            {"name":"Nana","body":"elder","hair":"bun","hair_color":"#e8e4dc","glasses":true,"top":"#c9567a","holds":"fish","at":"bus stop"},
            {"name":"Baker","body":"round","hat":"chef","accessory":["apron","mustache"],"at":"behind the bakery counter"},
            {"name":"Gull","kind":"seagull","at":[-9,5.8]}],
    "crowd":{"count":24,"rule":"everyone carries a fish","except":"Milo"},
    "shots":[{"shot":"medium","subject":"Nana","camera":"pull"},
             {"shot":"full","subject":"bus stop","camera":"glide","cue":"carries","actions":[{"who":"Nana","do":"show","to":"camera"}]}]}},
  {"say":"The fish is your ID. Your bus pass. Your library card.",
   "visual":{"type":"scene3d","shots":[{"shot":"close","subject":"Nana","camera":"push","actions":[{"who":"Nana","do":"react","expr":"proud"}]},
    {"shot":"medium","subject":"Baker","camera":"push","cue":"library","actions":[{"who":"Baker","do":"nod"}]}]}},
  {"say":"My grandma's fish is called Doris. Forty-one years. Never once expired.",
   "visual":{"type":"scene3d","shots":[{"shot":"medium","subject":"Nana","camera":"orbit","actions":[{"who":"Nana","do":"show","to":"camera"}]},
    {"shot":"close","subject":"Nana","camera":"push","cue":"forty"}],"stickers":[{"text":"DORIS · EST. 1985","cue":"doris","dur":2.2}]}},
  {"say":"Except me. A seagull stole mine on Tuesday.",
   "visual":{"type":"scene3d","actions":[{"who":"Gull","do":"carry","item":"fish","at":0}],
    "shots":[{"shot":"close","subject":"Milo","camera":"snap","actions":[{"who":"Milo","do":"shrug","expr":"deadpan"}]},
             {"shot":"wide","subject":"Gull","cue":"seagull","actions":[{"who":"Gull","do":"fly","to":[-19,6],"dur":2}]}],
    "stickers":[{"text":"TUESDAY","cue":"tuesday","dur":1.2}]}},
  {"say":"Try one. I showed the baker my library card. He laughed so hard he dropped a baguette.",
   "visual":{"type":"scene3d","actions":[{"who":"Baker","do":"carry","item":"baguette","at":0}],"stickers":[{"text":"TRY 1","at":0.1,"dur":1.1}],
    "shots":[{"shot":"tracking","subject":"Milo","actions":[{"who":"Milo","do":"walk","to":"bakery"}]},
             {"shot":"over_shoulder","subject":["Milo","Baker"],"cue":"showed","actions":[{"who":"Milo","do":"show","item":"card","to":"Baker"}]},
             {"shot":"medium","subject":"Baker","camera":"push","cue":"laughed","actions":[{"who":"Baker","do":"laugh","dur":2.4},{"who":"Baker","do":"drop"}]}]}},
  {"say":"Try two. I drew a fish on my hand. He called my grandma.",
   "visual":{"type":"scene3d","stickers":[{"text":"TRY 2","at":0.1,"dur":1.1}],
    "shots":[{"shot":"close","subject":"Milo","actions":[{"who":"Milo","do":"show","to":"Baker","expr":"smug"}]},
             {"shot":"medium","subject":"Baker","camera":"static","cue":"called","actions":[{"who":"Baker","do":"phone","dur":2}]},
             {"shot":"close","subject":"Nana","camera":"snap","cue":"grandma","actions":[{"who":"Nana","do":"react","expr":"angry"}]}]}},
  {"say":"Try three. A fish hat. The whole square went silent.",
   "visual":{"type":"scene3d","stickers":[{"text":"TRY 3","at":0.1,"dur":1.1}],
    "shots":[{"shot":"tracking","subject":"Milo","actions":[{"who":"Milo","do":"teleport","to":[3.5,-6.2]},{"who":"Milo","do":"wear","item":"fish"},{"who":"Milo","do":"walk","to":"plaza","expr":"proud"}]},
             {"shot":"wide","subject":"everyone","camera":"static","cue":"whole","actions":[{"who":"everyone","do":"look","at":"Milo"},{"who":"everyone","do":"react","expr":"deadpan"}]}]}},
  {"say":"Then the seagull walked in, showed my fish, and bought a baguette.",
   "visual":{"type":"scene3d","shots":[{"shot":"full","subject":"Gull","camera":"glide","actions":[{"who":"Gull","do":"walk","to":"bakery"}]},
    {"shot":"medium","subject":["Gull","Baker"],"camera":"push","cue":"showed","actions":[{"who":"Gull","do":"show","to":"Baker"},{"who":"Baker","do":"nod"}]},
    {"shot":"close","subject":"Milo","camera":"snap","cue":"bought","actions":[{"who":"Milo","do":"react","expr":"shock"}]}]}},
  {"say":"He's on the town council now.",
   "visual":{"type":"scene3d","stickers":[{"text":"COUNCILLOR GULL","cue":"council","dur":2}],
    "shots":[{"shot":"full","subject":"Gull","camera":"orbit","actions":[
      {"who":"Gull","do":"teleport","to":[0.3,4.6]},{"who":"Nana","do":"teleport","to":[-1.1,5]},{"who":"Baker","do":"teleport","to":[1.6,4.9]},
      {"who":"Gull","do":"carry","item":"baguette"},{"who":"Gull","do":"turn","to":"camera"},
      {"who":"Nana","do":"cheer","cue":"council"},{"who":"Baker","do":"clap","cue":"council"}]}]}}]}
```

### Example 2: "Rainy Night Desk" (seamless diorama loop, 12 s, verified in `test-scene3d-loop`)
```json
{"title":"Rainy Night Desk","format":"vertical","loop":true,"endTail":0,"captionStyle":"none","music":"none",
 "transition":"cut","end":"cut","progress":false,"chrome":{"chapter":false},
 "scenes":[{"dur":12,"visual":{"type":"scene3d","loop":true,
   "set":{"kind":"room","room":"bedroom","diorama":true,"time":"night","weather":"rain"},
   "cast":[{"name":"Ren","hair":"bob","top":"#e0a33a","accessory":["glasses"],"at":"desk"},{"name":"Mochi","kind":"cat","color":"#f2f0ea","at":"bed"}],
   "actions":[{"who":"Ren","do":"sit","to":"desk","at":0},{"who":"Ren","do":"type","dur":"loop","at":0},{"who":"Mochi","do":"sleep","to":"bed","at":0}],
   "shots":[{"shot":"iso","camera":"orbit"}]}}]}
```
