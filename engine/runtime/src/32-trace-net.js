// ---------- trace: code + current line + live variables / stack / heap ----------
const isRef = x => (typeof x === 'string' && /^(->|@)\s*\S+/.test(x)) || (x && typeof x === 'object' && x.ref != null);
const refId = x => typeof x === 'string' ? x.replace(/^(->|@)\s*/, '') : String(x.ref);
const showVal = x => x == null ? '' : isRef(x) ? '<span class="tr-dot"></span>' : rich(typeof x === 'object' ? JSON.stringify(x) : String(x));

S.trace = (root, v, sc, ctx) => {
  const hd = header(root, v);
  const steps = v.steps || [];
  let vars = {}, stack = [], heap = {}, out = '', ws = '';
  const heapList = x => !x ? [] : Array.isArray(x) ? x : Object.entries(x).map(([id, o]) => ({ id, ...o }));
  const snaps = steps.map(s => {
    if (s.reset) vars = {};
    if (s.vars) vars = { ...vars, ...s.vars };
    if (s.stack) stack = clone(s.stack);
    heapList(s.heap).forEach(o => { if (o.free) delete heap[o.id]; else { const prev = heap[o.id] || {}; heap[o.id] = { ...prev, ...o, fields: { ...(prev.fields || {}), ...(o.fields || {}) } }; } });
    if (s.out != null) out += s.out;
    if (s.workspace != null || s.ws != null) ws = s.workspace ?? s.ws;
    return { line: s.line, vars: { ...vars }, stack: clone(stack), heap: clone(heap), out, ws, note: s.note || '' };
  });
  const memory = v.view === 'memory' || (v.view !== 'vars' && steps.some(s => s.stack || s.heap));
  const grid = h('div', 'tr-grid' + (memory ? ' mem' : ''), root);
  // code
  const win = h('div', 'code-win tr-code fitbox', grid);
  h('div', 'code-bar', win, `<span class="cb-file">${esc(v.file || v.lang || '')}</span>`);
  const body = h('div', 'code', win);
  const band = h('div', 'tr-band', body);
  const arrow = h('div', 'tr-arrow', body, '▶');
  const lines = String(v.code || '').replace(/\t/g, '  ').replace(/\n+$/, '').split('\n');
  const lineEls = lines.map((ln, i) => { const row = h('div', 'cl', body, `<span class="ln-no">${i + 1}</span>`); h('span', 'ln-tx', row, hiCode(ln, v.lang) || ' '); return row; });
  if (lines.length > 16) win.classList.add('small');
  const noteBox = snaps.some(s => s.note) ? h('div', 'tr-note', win) : null;
  const note = noteBox ? swapText(noteBox, ['', ...snaps.map(s => rich(s.note))]) : null;
  // state panel
  const panel = h('div', 'tr-state', grid);
  const cells = []; // {set(k)} per step index (k = -1 before first step)
  const refs = [];  // {key, from cell el, to obj id, active: bool[]}
  const objs = {};
  const N = snaps.length;
  const valAt = (k, f) => k < 0 ? undefined : f(snaps[k]);
  function cell(parent, getter, key) {
    const vals = snaps.map(s => getter(s));
    const e = h('span', 'tr-val', parent);
    const sw = swapText(e, ['', ...vals.map(showVal)]);
    const changed = vals.map((x, k) => k > 0 ? JSON.stringify(x) !== JSON.stringify(vals[k - 1]) : x != null);
    vals.forEach((x, k) => { if (isRef(x)) refs.push({ key: key + '>' + refId(x), from: e, to: refId(x), k }); });
    cells.push({ e, sw, changed, vals });
    return e;
  }
  if (snaps.some(s => s.ws)) { const w = h('div', 'tr-ws', panel, '<div class="tr-h">Workspace</div>'); const sw = swapText(h('div', 'tr-wsb', w), ['', ...snaps.map(s => s.ws ? `<code>${hiCode(String(s.ws), v.lang)}</code>` : '')]); cells.push({ e: w, sw, changed: snaps.map(() => false), ws: true }); }
  const rowsVis = [];
  if (!memory) {
    const t = h('div', 'tr-vars', panel, '<div class="tr-h">Variables</div>');
    const names = []; snaps.forEach(s => Object.keys(s.vars).forEach(n => { if (!names.includes(n)) names.push(n); }));
    names.forEach(n => {
      const r = h('div', 'tr-row', t); h('span', 'tr-name', r, rich(n)); cell(r, s => s.vars[n], 'v:' + n);
      rowsVis.push({ e: r, vis: snaps.map(s => n in s.vars) });
    });
  } else {
    const m = h('div', 'tr-memory', panel);
    const colS = h('div', 'tr-col tr-stack', m, '<div class="tr-h">Stack</div>');
    const colH = h('div', 'tr-col tr-heap', m, '<div class="tr-h">Heap</div>');
    const fkeys = []; snaps.forEach(s => s.stack.forEach((f, i) => { const key = i + ':' + (f.name ?? f.frame ?? ''); if (!fkeys.includes(key)) fkeys.push(key); }));
    fkeys.sort((a, b) => parseInt(a) - parseInt(b));
    fkeys.forEach(key => {
      const [i, name] = [parseInt(key), key.slice(key.indexOf(':') + 1)];
      const fe = h('div', 'tr-frame', colS, name ? `<div class="tr-fname">${rich(name)}</div>` : '');
      const fr = k => { const f = snaps[k].stack[i]; return f && (f.name ?? f.frame ?? '') === name ? f : null; };
      const slots = []; snaps.forEach((s, k) => { const f = fr(k); if (f) Object.keys(f.vars || {}).forEach(n => { if (!slots.includes(n)) slots.push(n); }); });
      slots.forEach(n => {
        const r = h('div', 'tr-row', fe); h('span', 'tr-name', r, rich(n));
        cell(r, s => { const f = s.stack[i]; return f && (f.name ?? f.frame ?? '') === name ? (f.vars || {})[n] : undefined; }, 'f' + key + ':' + n);
        rowsVis.push({ e: r, vis: snaps.map((s, k) => { const f = fr(k); return !!f && n in (f.vars || {}); }) });
      });
      rowsVis.push({ e: fe, vis: snaps.map((s, k) => !!fr(k)) });
    });
    const ids = []; snaps.forEach(s => Object.keys(s.heap).forEach(id => { if (!ids.includes(id)) ids.push(id); }));
    ids.forEach(id => {
      const oe = h('div', 'tr-obj', colH, `<div class="tr-oname">${rich(snaps.map(s => s.heap[id]?.type).find(Boolean) || id)}</div>`);
      objs[id] = oe;
      const fields = []; snaps.forEach(s => Object.keys(s.heap[id]?.fields || {}).forEach(n => { if (!fields.includes(n)) fields.push(n); }));
      fields.forEach(n => { const r = h('div', 'tr-row', oe); h('span', 'tr-name', r, rich(n)); cell(r, s => s.heap[id]?.fields?.[n], 'h' + id + ':' + n); });
      rowsVis.push({ e: oe, vis: snaps.map(s => !!s.heap[id]) });
    });
  }
  const outEl = snaps.some(s => s.out) ? h('div', 'tr-out', panel, '<div class="tr-h">Output</div>') : null;
  const outSw = outEl ? swapText(h('pre', 'tr-outb', outEl), ['', ...snaps.map(s => esc(s.out))]) : null;
  // a tall heap (many objects) wraps into two columns instead of running into the captions
  if (memory) { const colH = panel.querySelector('.tr-heap'), RR = root.getBoundingClientRect(); if (colH && colH.querySelectorAll('.tr-obj').length >= 3 && colH.getBoundingClientRect().bottom > RR.bottom) panel.querySelector('.tr-memory').classList.add('heap2'); }
  const svg = svgEl('svg', { class: 'tr-svg' }, panel);
  svg.innerHTML = `<defs><marker id="ta${ctx.id}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" class="tr-ah"/></marker></defs>`;
  const times = revealTimes(steps, sc, { lead: .8, endFrac: .85 });
  let geo = null; const arrows = {};
  // use the frame: code and memory grow together (centred below the heading, above the captions)
  const parts = [win, ...[...panel.children].filter(e => e !== svg)];
  ctx.layout(() => {
    // continuing the previous scene's trace (same code): keep its scale and the code window's position, so the
    // cross-fade only changes the memory diagram; fall back to a fresh fit if that would overflow
    const pg = ctx.prev && ctx.prev.inner && ctx.prev.inner.__trGeo;
    if (pg && !root.classList.contains('fitted')) {
      [...root.children].forEach(c => { if (!c.classList.contains('hdr')) c.style.setProperty('--u', (UNIT * pg.k) + 'px'); });
      grid.style.alignContent = 'start'; grid.style.paddingTop = pg.off + 'px';
      const R = root.getBoundingClientRect();
      if (parts.every(e => { const r = e.getBoundingClientRect(); return r.bottom <= R.bottom + 1 && r.right <= R.right + 1; })) { root.__trGeo = pg; return; }
      grid.style.alignContent = ''; grid.style.paddingTop = '';
      [...root.children].forEach(c => c.style.removeProperty('--u'));
    }
    growFit(root, parts, v.grow ?? 1.45);
    root.__trGeo = { k: (parseFloat(grid.style.getPropertyValue('--u')) || UNIT) / UNIT, off: win.getBoundingClientRect().top - grid.getBoundingClientRect().top };
  });
  const cont = contIn();
  ctx.layout(() => {
    const u = localU(body);
    const B = body.getBoundingClientRect();
    geo = lineEls.map(e => { const r = e.getBoundingClientRect(); return { y: r.top - B.top, h: r.height }; });
    const PR = panel.getBoundingClientRect(); svg.setAttribute('viewBox', `0 0 ${PR.width} ${PR.height}`);
    // show everything to measure, refs are measured against final positions (layout is stable across steps)
    refs.forEach(r => {
      if (arrows[r.key]) { arrows[r.key].active[r.k] = true; return; }
      const tgt = objs[r.to]; if (!tgt) return;
      const a = r.from.getBoundingClientRect(), b = tgt.getBoundingClientRect();
      const x1 = a.left - PR.left + a.width / 2, y1 = a.top - PR.top + a.height / 2;
      let x2 = b.left - PR.left, y2 = b.top - PR.top + Math.min(b.height / 2, 28 * u);
      let dx = Math.max(40 * u, Math.abs(x2 - x1) / 2);
      if (x2 < x1 - 4 * u) { x2 = b.left - PR.left + b.width; if (x2 < x1) dx = -dx; }
      const d = `M${x1.toFixed(1)},${y1.toFixed(1)} C${(x1 + Math.abs(dx)).toFixed(1)},${y1.toFixed(1)} ${(x2 - dx).toFixed(1)},${y2.toFixed(1)} ${x2.toFixed(1)},${y2.toFixed(1)}`;
      const p = svgEl('path', { d, class: 'tr-ref', 'marker-end': `url(#ta${ctx.id})` }, svg);
      arrows[r.key] = { p, active: snaps.map((_, k) => k === r.k) };
    });
  });
  return lt => {
    hd(lt);
    setOp(grid, cont ? 1 : E.outCubic(P(lt, .1, .45)));
    const k = curIndex(times, lt);
    // moving line band
    const p = k >= 0 ? E.inOutCubic(P(lt, times[k], .35)) : 0;
    if (geo) {
      const ln = k >= 0 ? snaps[k].line : null, pl = k > 0 ? snaps[k - 1].line : ln;
      const g1 = ln ? geo[ln - 1] : null, g0 = pl ? geo[pl - 1] : g1;
      if (g1 && g0) {
        const y = lerp(g0.y, g1.y, p), hh = lerp(g0.h, g1.h, p);
        band.style.transform = `translateY(${y.toFixed(2)}px)`; band.style.height = hh.toFixed(2) + 'px';
        arrow.style.transform = `translateY(${(y + hh / 2).toFixed(2)}px) translateY(-50%)`;
        setOp(band, k === 0 ? p : 1); setOp(arrow, k === 0 ? p : 1);
      } else { setOp(band, 0); setOp(arrow, 0); }
      lineEls.forEach((e, i) => e.classList.toggle('cur', !!ln && i === ln - 1 && p > .5));
    }
    if (note) note(k + 1);
    cells.forEach(c => {
      c.sw(k + 1);
      const flash = k >= 0 && c.changed[k] && !step(lt, times[k] + .9);
      c.e.classList.toggle('chg', flash);
    });
    rowsVis.forEach(r => { const vis = k >= 0 && r.vis[k]; setOp(r.e, vis ? 1 : (r.e.classList.contains('tr-row') ? 0 : 0)); });
    if (outSw) outSw(k + 1);
    Object.values(arrows).forEach(a => setOp(a.p, k >= 0 && a.active[k] ? (k > 0 && a.active[k - 1] ? 1 : E.outCubic(P(lt, times[k] + .1, .35))) : 0));
  };
};

// ---------- network: MLPs, architecture blocks, attention ----------
const KIND_COL = { attn: 'blue', attention: 'blue', ffn: 'yellow', mlp: 'yellow', norm: 'muted', embed: 'teal', embedding: 'teal', io: 'fg', input: 'fg', output: 'fg', softmax: 'purple', conv: 'orange', pool: 'green', add: 'muted', linear: 'yellow', loss: 'red' };
S.network = (root, v, sc, ctx) => {
  const kind = v.kind || (v.layers ? 'mlp' : v.tokens ? 'attention' : 'blocks');
  return (kind === 'mlp' ? netMLP : kind === 'attention' ? netAttention : netBlocks)(root, v, sc, ctx);
};

function netMLP(root, v, sc, ctx) {
  const hd = header(root, v);
  const box = h('div', 'nn-box', root);
  const svg = svgEl('svg', { class: 'nn-svg' }, box);
  const layers = (v.layers || []).map(l => typeof l === 'number' ? { n: l } : l);
  const times = revealTimes(layers, sc, { lead: .4, endFrac: .45 });
  const flows = (v.flows || [{}]).map((f, i) => ({ t: cueAt(sc, f.cue ?? f.at, (times[times.length - 1] ?? .5) + .9 + i * 2.6), d: f.dur ?? Math.max(1.6, layers.length * .55) }));
  let L = null;
  ctx.layout(() => {
    const u = localU(box), R = box.getBoundingClientRect(), BW = R.width, BH = R.height;
    svg.setAttribute('viewBox', `0 0 ${BW} ${BH}`);
    const n = layers.length, maxShow = 8;
    const top = 60 * u, bot = 70 * u;
    const shown = layers.map(l => Math.min(l.n, maxShow));
    const r = Math.min(28 * u, (BH - top - bot) / (Math.max(...shown) * 2.6));
    const xs = layers.map((_, i) => n === 1 ? BW / 2 : 70 * u + (BW - 140 * u) * i / (n - 1));
    const gE = svgEl('g', { class: 'nn-edges' }, svg), gP = svgEl('g', {}, svg), gN = svgEl('g', {}, svg);
    const nodes = layers.map((l, i) => {
      const m = shown[i], gap = Math.min(r * 2.8, (BH - top - bot) / m);
      const y0 = top + (BH - top - bot - gap * (m - 1)) / 2;
      const arr = [];
      for (let k = 0; k < m; k++) {
        const ell = l.n > maxShow && k === Math.floor(m / 2);
        const cy = y0 + k * gap;
        if (ell) { const t = h('div', 'nn-ell', box, '⋮'); t.style.left = xs[i] + 'px'; t.style.top = cy + 'px'; arr.push({ ell: t, x: xs[i], y: cy }); continue; }
        const c = svgEl('circle', { cx: xs[i], cy, r, class: 'nn-node' }, gN);
        const act = svgEl('circle', { cx: xs[i], cy, r: r * .62, class: 'nn-act', fill: colVar(l.color || (i === 0 ? 'teal' : i === n - 1 ? 'yellow' : 'blue')) }, gN);
        arr.push({ c, act, x: xs[i], y: cy, val: (l.values || [])[k] ?? (0.35 + 0.65 * ((Math.sin((i + 1) * 12.9898 + k * 78.233) * 43758.5453) % 1 + 1) % 1) });
      }
      const lab = h('div', 'nn-lab', box, rich(l.label || (i === 0 ? 'input' : i === n - 1 ? 'output' : 'hidden')));
      lab.style.left = xs[i] + 'px'; lab.style.top = (top - 34 * u) + 'px';
      const shp = l.shape || l.n ? h('div', 'nn-shape', box, esc(l.shape || String(l.n))) : null;
      if (shp) { shp.style.left = xs[i] + 'px'; shp.style.top = (BH - bot + 30 * u) + 'px'; }
      return { arr: arr.filter(a => !a.ell), ells: arr.filter(a => a.ell), lab, shp };
    });
    const edges = [];
    for (let i = 0; i + 1 < n; i++) {
      const g = svgEl('g', {}, gE), pulses = [];
      nodes[i].arr.forEach(a => nodes[i + 1].arr.forEach(b => svgEl('line', { x1: a.x + r, y1: a.y, x2: b.x - r, y2: b.y, class: 'nn-edge' }, g)));
      const R2 = rng(i * 7 + 3);
      for (let q = 0; q < 10; q++) { const a = nodes[i].arr[Math.floor(R2() * nodes[i].arr.length)], b = nodes[i + 1].arr[Math.floor(R2() * nodes[i + 1].arr.length)]; pulses.push({ a, b, c: svgEl('circle', { r: r * .22, class: 'nn-pulse' }, gP), off: R2() * .25 }); }
      edges.push({ g, pulses });
    }
    L = { nodes, edges, r };
  });
  return lt => {
    hd(lt);
    if (!L) return;
    L.nodes.forEach((nd, i) => {
      const p = E.outCubic(P(lt, times[i], .5));
      nd.arr.forEach(a => { setOp(a.c, p); }); nd.ells.forEach(a => setOp(a.ell, p)); setOp(nd.lab, p); if (nd.shp) setOp(nd.shp, p);
      if (L.edges[i]) setOp(L.edges[i].g, E.outCubic(P(lt, times[i + 1] ?? times[i], .6)));
    });
    // activation flow(s)
    let f = -1, fi = -1;
    flows.forEach((fl, k) => { const q = P(lt, fl.t, fl.d); if (q > 0) { f = q * (L.nodes.length - 1 + .6); fi = k; } });
    L.nodes.forEach((nd, i) => nd.arr.forEach(a => {
      const on = f < 0 ? 0 : clamp((f - i) * 3) * (fi === flows.length - 1 ? 1 : Math.max(0, 1 - (f - i - .6) * 1.5));
      setOp(a.act, on * a.val);
    }));
    L.edges.forEach((e, i) => e.pulses.forEach(pu => {
      const q = f < 0 ? -1 : (f - i - pu.off) / .9;
      if (q <= 0 || q >= 1) { setOp(pu.c, 0); return; }
      pu.c.setAttribute('cx', lerp(pu.a.x, pu.b.x, q).toFixed(1)); pu.c.setAttribute('cy', lerp(pu.a.y, pu.b.y, q).toFixed(1)); setOp(pu.c, Math.sin(Math.PI * q));
    }));
  };
}

function netBlocks(root, v, sc, ctx) {
  const hd = header(root, v);
  const box = h('div', 'nb-box', root);
  const svg = svgEl('svg', { class: 'nb-svg' }, box);
  svg.innerHTML = `<defs><marker id="na${ctx.id}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" class="nb-ah"/></marker></defs>`;
  const blocks = v.blocks || v.nodes || [];
  const times = revealTimes(blocks, sc, { lead: .4, endFrac: .55 });
  const map = {};
  const groups = (v.groups || []).map(g => ({ g, el: h('div', 'nb-group', box, g.label ? `<span class="nb-glab">${rich(g.label)}</span>` : '') }));
  blocks.forEach((b, i) => {
    const k = (b.kind || '').toLowerCase();
    const el = h('div', 'nb-block k-' + (k || 'plain') + (k === 'add' ? ' add' : ''), box, k === 'add' ? '+' : `<div class="nb-label">${rich(b.label ?? b.id)}</div>` + (b.sub ? `<div class="nb-sub">${rich(b.sub)}</div>` : ''));
    el.style.left = b.x + '%'; el.style.top = b.y + '%';
    if (b.w) el.style.width = b.w + '%'; if (b.h) el.style.height = b.h + '%';
    el.style.setProperty('--kc', colVar(b.color || KIND_COL[k] || 'acc'));
    map[b.id] = { el, b, t: times[i] };
  });
  const edges = (v.edges || []).map(e => {
    const p = svgEl('path', { class: 'nb-edge' + (e.dashed ? ' dashed' : ''), 'marker-end': `url(#na${ctx.id})` }, svg);
    const lb = e.label || e.shape ? h('div', 'nb-elab' + (e.shape ? ' shape' : ''), box, e.shape ? esc(e.shape) : rich(e.label)) : null;
    const A = map[e.from], B = map[e.to];
    return { e, p, lb, L: 1, t: cueAt(sc, e.cue ?? e.at, A && B ? Math.max(A.t, B.t) + .2 : 1) };
  });
  const flows = (v.flows || []).map((f, i) => ({ f, t: cueAt(sc, f.cue ?? f.at, (times[times.length - 1] ?? 1) + 1 + i * 2), d: f.dur ?? 2.2, dot: h('div', 'nb-dot', box) }));
  // blocks near the edge of the area (x: 4, x: 97 …) are slid inside it, so one stray block never shrinks the scene
  const clampBlocks = () => {
    const R = box.getBoundingClientRect(); if (!R.width) return;
    Object.values(map).forEach(({ el, b }) => {
      el.style.left = b.x + '%'; el.style.top = b.y + '%';
      const r = el.getBoundingClientRect();
      const dx = r.left < R.left ? R.left - r.left : r.right > R.right ? R.right - r.right : 0;
      const dy = r.top < R.top ? R.top - r.top : r.bottom > R.bottom ? R.bottom - r.bottom : 0;
      if (dx) el.style.left = `calc(${b.x}% + ${dx.toFixed(1)}px)`;
      if (dy) el.style.top = `calc(${b.y}% + ${dy.toFixed(1)}px)`;
    });
  };
  clampBlocks();
  let ready = false;
  ctx.layout(() => {
    clampBlocks();
    const R = box.getBoundingClientRect(), u = localU(box);
    svg.setAttribute('viewBox', `0 0 ${R.width} ${R.height}`);
    // edge direction: blocks that overlap horizontally connect top/bottom, blocks that overlap vertically connect
    // side to side; for diagonal pairs follow the diagram's main flow (v.flow, else the majority of clear pairs)
    const rects = {}; Object.keys(map).forEach(id => { rects[id] = relRect(map[id].el, box); });
    const ovX = (a, b) => Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x) > 0, ovY = (a, b) => Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y) > 0;
    let nv = 0, nh = 0;
    edges.forEach(o => { const a = rects[o.e.from], b = rects[o.e.to]; if (!a || !b) return; if (ovX(a, b) && !ovY(a, b)) nv++; else if (ovY(a, b) && !ovX(a, b)) nh++; });
    const flowV = v.flow ? /^(down|up|v)/.test(v.flow) : nv > nh ? true : nh > nv ? false : null;
    edges.forEach(o => {
      const A = map[o.e.from], B = map[o.e.to]; if (!A || !B) return;
      const a = relRect(A.el, box), b = relRect(B.el, box);
      let x1, y1, x2, y2, d;
      const gx = Math.abs(b.cx - a.cx) - (a.w + b.w) / 2, gy = Math.abs(b.cy - a.cy) - (a.h + b.h) / 2;
      const vert = o.e.route === 'v' || o.e.route === 'vertical' ? true : o.e.route === 'h' || o.e.route === 'horizontal' ? false
        : ovX(a, b) && !ovY(a, b) ? true : ovY(a, b) && !ovX(a, b) ? false : flowV ?? gy > gx;
      if (vert) { const dn = b.cy > a.cy; x1 = a.cx; y1 = dn ? a.y + a.h : a.y; x2 = b.cx; y2 = dn ? b.y : b.y + b.h; const m = (y1 + y2) / 2; d = `M${x1},${y1} C${x1},${m} ${x2},${m} ${x2},${y2}`; }
      else { const rt = b.cx > a.cx; x1 = rt ? a.x + a.w : a.x; y1 = a.cy; x2 = rt ? b.x : b.x + b.w; y2 = b.cy; const m = (x1 + x2) / 2; d = `M${x1},${y1} C${m},${y1} ${m},${y2} ${x2},${y2}`; }
      if (o.e.route === 'skip') { const off = (o.e.offset ?? 70) * u; d = vert ? `M${a.x + a.w},${a.cy} C${a.x + a.w + off},${a.cy} ${b.x + b.w + off},${b.cy} ${b.x + b.w},${b.cy}` : `M${a.cx},${a.y} C${a.cx},${a.y - off} ${b.cx},${b.y - off} ${b.cx},${b.y}`; }
      o.p.setAttribute('d', d); o.L = o.p.getTotalLength() || 1; o.p.style.strokeDasharray = o.e.dashed ? '' : `${o.L} ${o.L}`;
      if (o.lb) { const m = o.p.getPointAtLength(o.L / 2); o.lb.style.left = m.x + 'px'; o.lb.style.top = m.y + 'px'; }
    });
    // sample every edge so group labels can be put where no line runs
    const epts = []; edges.forEach(o => { if (!o.L || !o.p.getAttribute('d')) return; for (let k = 0; k <= 40; k++) { const q = o.p.getPointAtLength(o.L * k / 40); epts.push([q.x, q.y]); } });
    const brs = Object.values(rects);
    groups.forEach(o => {
      let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
      (o.g.ids || []).forEach(id => { const m = map[id]; if (!m) return; const r = relRect(m.el, box); x0 = Math.min(x0, r.x); y0 = Math.min(y0, r.y); x1 = Math.max(x1, r.x + r.w); y1 = Math.max(y1, r.y + r.h); });
      const pad = (o.g.pad ?? 26) * u;
      Object.assign(o.el.style, { left: (x0 - pad) + 'px', top: (y0 - pad) + 'px', width: (x1 - x0 + 2 * pad) + 'px', height: (y1 - y0 + 2 * pad) + 'px' });
      o.t = Math.min(...(o.g.ids || []).map(id => map[id]?.t ?? 0));
      const lab = o.el.querySelector('.nb-glab');
      if (lab) {
        const lw = lab.offsetWidth, lh = lab.offsetHeight, gx0 = x0 - pad, gy0 = y0 - pad, gx1 = x1 + pad, gy1 = y1 + pad, gap = 14 * u;
        // candidates (box coords of the label's top-left): right-middle, left-middle, top-right corner, bottom-right corner, top-left, bottom-left
        const cands = [[gx1 + gap, (gy0 + gy1) / 2 - lh / 2], [gx0 - gap - lw, (gy0 + gy1) / 2 - lh / 2], [gx1 - lw, gy0 - lh - gap * .4], [gx1 - lw, gy1 + gap * .4], [gx0, gy0 - lh - gap * .4], [gx0, gy1 + gap * .4]];
        const m2 = 6 * u;
        const ok = ([x, y]) => x >= 0 && y >= 0 && x + lw <= R.width && y + lh <= R.height
          && !epts.some(([px, py]) => px > x - m2 && px < x + lw + m2 && py > y - m2 && py < y + lh + m2)
          && !brs.some(r => x < r.x + r.w && x + lw > r.x && y < r.y + r.h && y + lh > r.y);
        const best = cands.find(ok) || cands[0];
        Object.assign(lab.style, { left: (best[0] - gx0) + 'px', top: (best[1] - gy0) + 'px', right: 'auto', transform: 'none' });
      }
    });
    flows.forEach(fl => { fl.segs = []; const pth = fl.f.path || []; for (let i = 1; i < pth.length; i++) { const e = edges.find(o => o.e.from === pth[i - 1] && o.e.to === pth[i]); if (e) fl.segs.push(e); } });
    ready = true;
  });
  return lt => {
    hd(lt);
    Object.values(map).forEach(o => { const p = E.outCubic(P(lt, o.t, .45)); setOp(o.el, p); setTf(o.el, `translate(-50%,-50%) scale(${lerp(.94, 1, p).toFixed(4)})`); });
    groups.forEach(o => setOp(o.el, E.outCubic(P(lt, (o.t ?? 0) + .3, .5))));
    if (!ready) return;
    edges.forEach(o => {
      const p = E.inOutCubic(P(lt, o.t, .55));
      if (o.e.dashed) setOp(o.p, p); else { o.p.style.strokeDashoffset = (o.L * (1 - p)).toFixed(2); setOp(o.p, p > 0 ? 1 : 0); }
      headOn(o.p, o.e.dashed || p > .97, `url(#na${ctx.id})`);
      if (o.lb) setOp(o.lb, E.outCubic(P(lt, o.t + .35, .35)));
      o.p.classList.remove('hot');
    });
    flows.forEach(fl => {
      const q = P(lt, fl.t, fl.d), n = fl.segs.length;
      if (q <= 0 || q >= 1 || !n) { setOp(fl.dot, 0); return; }
      const f = q * n, k = Math.min(n - 1, Math.floor(f)), e = fl.segs[k], pt = e.p.getPointAtLength(e.L * E.inOutSine(f - k));
      e.p.classList.add('hot');
      fl.dot.style.left = pt.x.toFixed(1) + 'px'; fl.dot.style.top = pt.y.toFixed(1) + 'px'; setOp(fl.dot, 1);
    });
  };
}

function netAttention(root, v, sc, ctx) {
  const hd = header(root, v);
  const toks = v.tokens || [];
  const n = toks.length;
  const W_ = v.weights || [];
  const qs = (v.queries || (W_.length ? W_.map((_, i) => ({ token: i })) : [])).map(q => typeof q === 'number' ? { token: q } : q);
  const times = revealTimes(qs, sc, { lead: 1.0 });
  const box = h('div', 'at-box' + (v.view === 'matrix' ? ' mx' : ''), root);
  if (v.view === 'matrix') {
    const g = h('div', 'at-grid', box); g.style.gridTemplateColumns = `auto repeat(${n}, 1fr)`;
    h('div', 'at-corner', g, '');
    toks.forEach(t => h('div', 'at-kl', g, esc(t)));
    const cells = toks.map((t, i) => { h('div', 'at-ql', g, esc(t)); return toks.map((_, j) => { const c = h('div', 'at-cell', g); c.style.setProperty('--w', (W_[i]?.[j] ?? 0).toFixed(3)); c.textContent = v.values === false ? '' : (W_[i]?.[j] ?? 0).toFixed(2).replace(/^0/, ''); return c; }); });
    return lt => { hd(lt); setOp(box, E.outCubic(P(lt, .2, .5))); cells.forEach((row, i) => { const k = qs.findIndex(q => q.token === i); const p = k < 0 ? 1 : E.outCubic(P(lt, times[k], .5)); row.forEach(c => setOp(c, lerp(.08, 1, p))); }); };
  }
  const svg = svgEl('svg', { class: 'at-svg' }, box);
  const rowQ = h('div', 'at-row q', box), rowK = h('div', 'at-row k', box);
  h('div', 'at-side', rowQ, esc(v.qlabel ?? 'query')); h('div', 'at-side', rowK, esc(v.klabel ?? 'key'));
  const qEls = toks.map(t => h('div', 'at-tok', rowQ, esc(t))), kEls = toks.map(t => h('div', 'at-tok', rowK, esc(t)));
  let lines = null;
  ctx.layout(() => {
    const R = box.getBoundingClientRect(); svg.setAttribute('viewBox', `0 0 ${R.width} ${R.height}`);
    lines = qs.map(q => toks.map((_, j) => {
      const a = relRect(qEls[q.token], box), b = relRect(kEls[j], box);
      const w = (q.weights || W_[q.token] || [])[j] ?? 0;
      const l = svgEl('path', { d: `M${a.cx},${a.y + a.h} C${a.cx},${(a.y + a.h + b.y) / 2} ${b.cx},${(a.y + a.h + b.y) / 2} ${b.cx},${b.y}`, class: 'at-line' }, svg);
      l.style.strokeWidth = (1.5 + 14 * w * localU(box)).toFixed(2);
      return { l, w, j };
    }));
  });
  return lt => {
    hd(lt);
    setOp(rowQ, E.outCubic(P(lt, .2, .5))); setOp(rowK, E.outCubic(P(lt, .35, .5)));
    const k = curIndex(times, lt);
    qEls.forEach((e, i) => e.classList.toggle('on', k >= 0 && qs[k].token === i));
    if (!lines) return;
    lines.forEach((set, qi) => {
      const p = qi === k ? E.outCubic(P(lt, times[qi], .6)) : 0;
      set.forEach(o => setOp(o.l, p * clamp(.15 + o.w * 1.6)));
    });
    kEls.forEach((e, j) => { const w = k >= 0 ? ((qs[k].weights || W_[qs[k].token] || [])[j] ?? 0) : 0; e.style.setProperty('--w', (w * E.outCubic(P(lt, times[Math.max(0, k)] ?? 0, .6))).toFixed(3)); });
  };
}
