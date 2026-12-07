# Visual direction

## Map the idea to a visual

| the narration says… | show… |
|---|---|
| a single striking number | `stat` (add `ring` for a percentage) |
| 2–3 numbers side by side | `stat` with `stats` |
| change over time | `chart` line (labels = years) |
| ranking or comparing amounts | `chart` hbar (vertical format) / bar (landscape); `highlight` the hero |
| parts of a whole | `chart` donut, or the dot-matrix recipe for "X in 100" |
| steps / a process | `flow` |
| a system with parts that interact | `diagram` (lay nodes out like a sketch: inputs left, outputs right) |
| A vs B, myth vs fact, before/after | `compare` (`tone`: good/bad) |
| dates, eras, sequence | `timeline` |
| one sentence that should hit hard | `statement` with `==payoff==` |
| a formula | `equation` + `notes` cued to each symbol's explanation |
| tips, options, categories | `cards` with emoji icons |
| recap / action list | `checklist` |
| a real place, object, artifact or person | `image` (Ken Burns), with title and credit |
| something no template covers | an `html` signature scene |

## Design rules
- **One focal point per frame.** If two things compete, split the scene.
- **Text budget:**
  - headings ≤ 7 words
  - items ≤ 12 words
  - no paragraphs on screen
  - the narration carries the detail; the screen carries the structure and the numbers
- **Hierarchy:** big number or keyword in the accent color, then label, then muted context.
- **Rhythm:** alternate dense and airy scenes. After 2 data scenes, give a `statement` or `image` breather.
- **Variety:** never 3 of the same type in a row. Use 6+ distinct types in a 2-minute video.
- **Sync:** every reveal is tied to the word that introduces it (`cue`). Stat count-ups land as the number is spoken.
- **Color meaning:** accent = the hero or the good outcome; `tone: bad` / red = risk. Don't use color as decoration.
- **Vertical:** stack layouts top to bottom, bigger type, fewer items (≤ 3 bullets / 4 cards). Keep content clear of the bottom 30% (captions).
- **Transitions:** `fade` by default; `zoom` into a section opener or the big reveal; `cut` for punchy shorts; `slide` for sequences.
- **Chapters:** label sections in videos longer than 2 min (`"chapter": "Part 2 · The math"`).

## Signature `html` scenes
`js` is the body of `function(el, t, d, ctx)`, called on every frame:
- `t` = seconds since the scene started
- `d` = scene duration
- `el` = the scene container (a flex column with the safe-area padding)

`ctx` gives you:
- `E` (easings: `outCubic`, `inOutCubic`, `outBack`, `outExpo`)
- `P(t, start, dur)` → 0..1
- `clamp`, `lerp`
- `rng(seed)` → deterministic random
- `W`, `H`, `VERT`

**Rules:**
- Everything must be a pure function of `t`. No `Date`, no `Math.random`, no CSS transitions, no network.
- Build the DOM once (check a flag on `el`), then update styles each frame.
- Your `css` is automatically scoped to the scene, so short class names are fine. Use `.heading` / `.subtitle` to match the engine's type.
- Use theme variables: `var(--acc)`, `var(--acc2)`, `var(--fg)`, `var(--muted)`, `var(--card)`, `var(--line)`, `var(--font-display)`, `var(--font-num)`, and `calc(var(--u)*N)` for sizes (1u = 1px at 1080p).

### Recipe: dot matrix ("37 in 100")
```json
{"type":"html","html":"<h2 class='heading'>37 in 100 adults</h2><div class='dm'></div>",
 "css":".dm{display:grid;grid-template-columns:repeat(20,1fr);gap:calc(var(--u)*14);margin-top:calc(var(--u)*30)}.dm i{aspect-ratio:1;border-radius:50%;background:var(--line)}.dm i.on{background:var(--acc);box-shadow:0 0 calc(var(--u)*14) var(--acc)}",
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
 "css":".orb{position:relative;flex:1}.core{position:absolute;left:50%;top:50%;translate:-50% -50%;width:calc(var(--u)*170);height:calc(var(--u)*170);border-radius:50%;background:radial-gradient(circle,#ffd36b,#ff8a00);display:grid;place-items:center;font:800 calc(var(--u)*34) var(--font-display);color:#2a1500;box-shadow:0 0 calc(var(--u)*80) #ff9b2f}.orb-ring{position:absolute;left:50%;top:50%;border:2px dashed var(--line);border-radius:50%;translate:-50% -50%}.orb-pl{position:absolute;width:calc(var(--u)*40);height:calc(var(--u)*40);border-radius:50%;background:var(--acc2);translate:-50% -50%}",
 "js":"const o=el.querySelector('.orb');if(!o.dataset.b){o.dataset.b=1;[220,330,440].forEach(R=>{const r=document.createElement('div');r.className='orb-ring';r.style.width=r.style.height=2*R+'px';o.appendChild(r);const p=document.createElement('div');p.className='orb-pl';p.dataset.r=R;o.appendChild(p);});}o.querySelectorAll('.orb-pl').forEach((p,i)=>{const R=+p.dataset.r,a=t*(1.2/(i+1))+i*2;p.style.left='calc(50% + '+(Math.cos(a)*R)+'px)';p.style.top='calc(50% + '+(Math.sin(a)*R*0.45)+'px)';});"}
```

Adapt these recipes freely: real data, the narration's own words, the theme's colors. Preview each signature scene alone (`studio preview <p> --scenes N`) until it is polished.
