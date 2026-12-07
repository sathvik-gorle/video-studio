// ---------- structure: arrays, lists, stacks, queues, trees, graphs, hash tables, matrices ----------
// Ops are applied to a pure state; every state is laid out once; frames interpolate between consecutive layouts.
const localU = el => parseFloat(getComputedStyle(el).getPropertyValue('--u')) || UNIT;
const clone = o => JSON.parse(JSON.stringify(o));
const idxOf = op => op.idx ?? op.i ?? op.index ?? op.at_index;
const listOf = x => x == null ? [] : Array.isArray(x) ? x : [x];

const STRUCT = {};

// --- linear: array / stack / queue / list
function linInit(v) {
  const vals = v.values || v.items || [];
  const st = { order: [], vals: {}, mark: {}, tr: {}, ptr: {}, range: null, n: 0, flash: {} };
  vals.forEach(x => { const id = 'n' + st.n++; st.order.push(id); st.vals[id] = x; });
  return st;
}
function linApply(st, op, kind) {
  st = clone(st); st.flash = {};
  const ids = i => listOf(i).map(k => st.order[k]).filter(Boolean);
  const o = op.op;
  if (o === 'highlight' || o === 'compare' || o === 'focus') { st.tr = {}; ids(idxOf(op) ?? [op.i, op.j].filter(x => x != null)).forEach(id => st.tr[id] = o === 'compare' ? 'cmp' : 'hl c-' + (op.color || 'yellow')); }
  else if (o === 'clear') { st.tr = {}; if (op.all) { st.mark = {}; st.range = null; st.ptr = {}; } }
  else if (o === 'mark') ids(idxOf(op)).forEach(id => st.mark[id] = 'mk c-' + (op.color || 'green'));
  else if (o === 'unmark') ids(idxOf(op)).forEach(id => delete st.mark[id]);
  else if (o === 'swap') { const i = op.i ?? idxOf(op)[0], j = op.j ?? idxOf(op)[1]; [st.order[i], st.order[j]] = [st.order[j], st.order[i]]; st.tr = {}; st.tr[st.order[i]] = st.tr[st.order[j]] = 'hl c-' + (op.color || 'yellow'); st.swap = [st.order[i], st.order[j]]; }
  else if (o === 'set') { const id = st.order[idxOf(op)]; if (id) { st.vals[id] = op.value; st.flash[id] = 1; } }
  else if (o === 'insert' || o === 'push' || o === 'enqueue' || o === 'append') {
    const id = 'n' + st.n++; st.vals[id] = op.value;
    const at = o === 'insert' ? (idxOf(op) ?? st.order.length) : o === 'push' && kind === 'stack' ? st.order.length : st.order.length;
    st.order.splice(at, 0, id); st.tr = {}; st.tr[id] = 'hl c-' + (op.color || 'yellow');
  } else if (o === 'remove' || o === 'delete' || o === 'pop' || o === 'dequeue') {
    const at = o === 'pop' ? st.order.length - 1 : o === 'dequeue' ? 0 : idxOf(op);
    st.order.splice(at, 1); st.tr = {};
  } else if (o === 'pointer' || o === 'ptr') { if (idxOf(op) == null) delete st.ptr[op.name]; else st.ptr[op.name] = idxOf(op); }
  else if (o === 'range') { st.range = op.from == null ? null : [op.from, op.to]; }
  else if (o === 'reverse') { st.order.reverse(); }
  if (o !== 'swap') st.swap = null;
  return st;
}
function linLayout(st, dims, v, kind, maxN) {
  const { BW, BH, u } = dims;
  const items = {}, edges = [], ptrs = {}, labels = {};
  const vertical = kind === 'stack';
  const isList = kind === 'list';
  if (vertical) {
    const cw = Math.min(380 * u, BW * .55), ch = Math.min(84 * u, (BH - 60 * u) / Math.max(1, maxN) - 10 * u), gap = 10 * u;
    const x0 = (BW - cw) / 2, yb = BH - 30 * u;
    st.order.forEach((id, i) => items[id] = { x: x0, y: yb - (i + 1) * ch - i * gap, w: cw, h: ch, text: st.vals[id], cls: [st.mark[id], st.tr[id]].filter(Boolean).join(' ') });
    labels.base = { x: BW / 2, y: yb + 8 * u, text: '', cls: 'st-base', w: cw + 40 * u };
    Object.entries(st.ptr).forEach(([name, i]) => { const it = items[st.order[i]]; if (it) ptrs[name] = { x: it.x - 24 * u, y: it.y + it.h / 2, dir: 'left', text: name }; });
    if (v.top !== false && st.order.length) { const it = items[st.order[st.order.length - 1]]; ptrs.__top = { x: it.x + it.w + 24 * u, y: it.y + it.h / 2, dir: 'right', text: 'top' }; }
    return { items, edges, ptrs, labels, cell: ch };
  }
  const nodeW = isList ? 1.55 : 1, gapK = isList ? .75 : .12;
  const N = Math.max(1, maxN + (isList ? 1 : 0));
  const cs = Math.min((isList ? 104 : 120) * u, (BW - 40 * u) / (N * nodeW + (N - 1) * gapK));
  const cw = cs * nodeW, gap = cs * gapK;
  const total = N * cw + (N - 1) * gap;
  const x0 = (BW - total) / 2, y0 = BH / 2 - cs / 2 - (Object.keys(st.ptr).length && !isList ? 40 * u : 0) + (isList ? 30 * u : 0);
  const out = (i) => st.range && (i < st.range[0] || i > st.range[1]);
  st.order.forEach((id, i) => items[id] = { x: x0 + i * (cw + gap), y: y0, w: cw, h: cs, text: st.vals[id], cls: [st.mark[id], st.tr[id], out(i) ? 'out' : '', isList ? 'ln' : ''].filter(Boolean).join(' '), flash: !!st.flash[id] });
  if (!isList && v.indices !== false) for (let i = 0; i < st.order.length; i++) labels['ix' + i] = { x: x0 + i * (cw + gap) + cw / 2, y: y0 + cs + 14 * u, text: String(i + (v.base ?? 0)), cls: 'st-ix' + (out(i) ? ' out' : '') };
  if (isList) {
    st.order.forEach((id, i) => { const nx = st.order[i + 1]; edges.push({ key: id + '>' + (nx || 'null'), from: id, to: nx || '__null', kind: 'next' }); });
    const nullX = x0 + st.order.length * (cw + gap);
    items.__null = { x: nullX, y: y0 + cs * .2, w: cs * .9, h: cs * .6, text: v.nullText ?? 'null', cls: 'null' };
  }
  const byIdx = {};
  Object.entries(st.ptr).forEach(([name, i]) => {
    const it = items[st.order[i]] || (i === st.order.length && isList ? items.__null : null); if (!it) return;
    const k = byIdx[i] = (byIdx[i] || 0) + 1;
    ptrs[name] = isList ? { x: it.x + (it.w / (isList ? 1.55 : 1)) / 2, y: it.y - 16 * u - (k - 1) * 46 * u, dir: 'down', text: name }
      : { x: it.x + it.w / 2, y: it.y + it.h + 56 * u + (k - 1) * 46 * u, dir: 'up', text: name };
  });
  return { items, edges, ptrs, labels, cell: cs };
}
['array', 'stack', 'queue', 'list'].forEach(kind => STRUCT[kind] = {
  init: linInit, apply: (s, o) => linApply(s, o, kind), layout: (s, d, v, maxN) => linLayout(s, d, v, kind, maxN),
  maxN: states => Math.max(...states.map(s => s.order.length)),
});

// --- tree
function treeNorm(v) {
  const nodes = {}, kids = {}, order = [];
  let auto = 0;
  function walk(n, parent) {
    if (n == null) { const id = '__nil' + auto++; nodes[id] = { id, nil: true }; kids[id] = []; if (parent) kids[parent].push(id); return; }
    if (typeof n !== 'object') n = { v: n };
    const id = String(n.id ?? n.v ?? n.label ?? ('t' + auto++));
    nodes[id] = { id, label: n.label ?? n.v ?? id, hidden: !!n.hidden }; kids[id] = []; order.push(id);
    if (parent) kids[parent].push(id);
    (n.children || []).forEach(c => walk(c, id));
  }
  if (v.tree) walk(v.tree, null);
  else (v.nodes || []).forEach(n => { const id = String(n.id); nodes[id] = { id, label: n.label ?? id, hidden: !!n.hidden }; kids[id] = kids[id] || []; order.push(id); if (n.parent != null) (kids[String(n.parent)] = kids[String(n.parent)] || []).push(id); });
  const root = v.tree ? order[0] : order.find(id => !Object.values(kids).some(k => k.includes(id)));
  return { nodes, kids, order, root };
}
STRUCT.tree = {
  init(v) { const T = treeNorm(v); const st = { vis: {}, lab: {}, mark: {}, tr: {}, badge: {}, ecls: {}, ptr: {}, n: 0, flash: {} }; T.order.forEach(id => { st.vis[id] = !T.nodes[id].hidden; st.lab[id] = T.nodes[id].label; }); st.T = T; return st; },
  apply(st, op) {
    const T = st.T; st = clone({ ...st, T: null }); st.T = T; st.flash = {};
    const ids = listOf(op.node ?? op.nodes ?? op.id).map(String), o = op.op;
    if (o === 'visit') { st.n++; st.tr = {}; ids.forEach(id => { st.mark[id] = 'mk visited'; st.tr[id] = 'hl c-' + (op.color || 'yellow'); if (op.order !== false) st.badge[id] = op.label ?? String(st.n); }); }
    else if (o === 'highlight' || o === 'compare') { st.tr = {}; ids.forEach(id => st.tr[id] = o === 'compare' ? 'cmp' : 'hl c-' + (op.color || 'yellow')); }
    else if (o === 'mark') ids.forEach(id => st.mark[id] = 'mk c-' + (op.color || 'green'));
    else if (o === 'clear') { st.tr = {}; if (op.all) { st.mark = {}; st.badge = {}; st.ecls = {}; } }
    else if (o === 'insert' || o === 'show') ids.forEach(id => { st.vis[id] = true; st.tr = {}; st.tr[id] = 'hl c-' + (op.color || 'yellow'); });
    else if (o === 'remove' || o === 'hide') ids.forEach(id => st.vis[id] = false);
    else if (o === 'set') ids.forEach(id => { st.lab[id] = op.value; st.flash[id] = 1; });
    else if (o === 'swap') { const [a, b] = ids; [st.lab[a], st.lab[b]] = [st.lab[b], st.lab[a]]; st.flash[a] = st.flash[b] = 1; st.tr = {}; st.tr[a] = st.tr[b] = 'hl c-yellow'; }
    else if (o === 'edge' || o === 'path') { const ns = listOf(op.path ?? [op.from, op.to]).map(String); for (let i = 1; i < ns.length; i++) st.ecls[ns[i - 1] + '>' + ns[i]] = 'on c-' + (op.color || 'yellow'); }
    else if (o === 'pointer' || o === 'ptr') { if (op.node == null) delete st.ptr[op.name]; else st.ptr[op.name] = String(op.node); }
    return st;
  },
  layout(st, dims, v) {
    const { BW, BH, u } = dims, T = st.T;
    const pos = {}; let leaf = 0, maxD = 0;
    (function place(id, d) { maxD = Math.max(maxD, d); const ks = T.kids[id] || []; if (!ks.length) { pos[id] = { x: leaf++, d }; return; } ks.forEach(k => place(k, d + 1)); pos[id] = { x: (pos[ks[0]].x + pos[ks[ks.length - 1]].x) / 2, d }; })(T.root, 0);
    const r = Math.min(56 * u, BW / Math.max(1, leaf) * .36, BH / (maxD + 1) * .3);
    const dx = Math.min(r * 5.5, (BW - 2 * r) / Math.max(1, leaf - 1)), dy = Math.min(150 * u, (BH - 2 * r - 20 * u) / Math.max(1, maxD));
    const xo = (BW - dx * Math.max(0, leaf - 1)) / 2, yo = (BH - dy * maxD) / 2;
    const X = x => leaf === 1 ? BW / 2 : xo + x * dx, Y = d => yo + d * dy;
    const items = {}, edges = [], ptrs = {}, labels = {};
    T.order.forEach(id => { if (!st.vis[id]) return; const p = pos[id]; items[id] = { x: X(p.x) - r, y: Y(p.d) - r, w: 2 * r, h: 2 * r, text: st.lab[id], cls: ['circ', st.mark[id], st.tr[id]].filter(Boolean).join(' '), flash: !!st.flash[id], badge: st.badge[id] }; });
    T.order.forEach(id => (T.kids[id] || []).forEach(k => { if (items[id] && items[k]) edges.push({ key: id + '>' + k, from: id, to: k, kind: 'tree', cls: st.ecls[id + '>' + k] || '' }); }));
    Object.entries(st.ptr).forEach(([name, id]) => { const it = items[id]; if (it) ptrs[name] = { x: it.x - 14 * u, y: it.y + it.h / 2, dir: 'left', text: name }; });
    return { items, edges, ptrs, labels, cell: 2 * r };
  },
};

// --- graph
STRUCT.graph = {
  init(v) {
    const nodes = (v.nodes || []).map(n => typeof n === 'object' ? n : { id: n });
    const st = { mark: {}, tr: {}, sub: {}, ecls: {}, ptr: {}, n: 0, badge: {}, flash: {}, vis: {} };
    nodes.forEach(n => { st.vis[String(n.id)] = !n.hidden; if (n.sub != null) st.sub[String(n.id)] = n.sub; });
    st.G = { nodes, edges: (v.edges || []).map(e => Array.isArray(e) ? { from: e[0], to: e[1], w: e[2] } : e) };
    return st;
  },
  apply(st, op) {
    const G = st.G; st = clone({ ...st, G: null }); st.G = G; st.flash = {};
    const ids = listOf(op.node ?? op.nodes ?? op.id).map(String), o = op.op;
    if (o === 'visit') { st.n++; st.tr = {}; ids.forEach(id => { st.mark[id] = 'mk visited'; st.tr[id] = 'hl c-' + (op.color || 'yellow'); if (op.order) st.badge[id] = String(st.n); }); }
    else if (o === 'highlight' || o === 'compare') { st.tr = {}; ids.forEach(id => st.tr[id] = 'hl c-' + (op.color || 'yellow')); }
    else if (o === 'mark') ids.forEach(id => st.mark[id] = 'mk c-' + (op.color || 'green'));
    else if (o === 'clear') { st.tr = {}; if (op.all) { st.mark = {}; st.ecls = {}; st.badge = {}; } }
    else if (o === 'set') ids.forEach(id => { st.sub[id] = op.value ?? op.sub; st.flash[id] = 1; });
    else if (o === 'edge' || o === 'path') { const ns = listOf(op.path ?? [op.from, op.to]).map(String); for (let i = 1; i < ns.length; i++) st.ecls[ns[i - 1] + '>' + ns[i]] = 'on c-' + (op.color || 'yellow'); }
    else if (o === 'unedge') { const ns = [op.from, op.to].map(String); delete st.ecls[ns[0] + '>' + ns[1]]; }
    else if (o === 'show' || o === 'insert') ids.forEach(id => st.vis[id] = true);
    else if (o === 'pointer' || o === 'ptr') { if (op.node == null) delete st.ptr[op.name]; else st.ptr[op.name] = String(op.node); }
    return st;
  },
  layout(st, dims, v) {
    const { BW, BH, u } = dims, G = st.G;
    const n = G.nodes.length, r = Math.min(44 * u, Math.min(BW, BH) / Math.max(6, n * .9));
    const items = {}, edges = [], ptrs = {}, labels = {};
    G.nodes.forEach((nd, i) => {
      const id = String(nd.id); if (!st.vis[id]) return;
      const x = nd.x != null ? nd.x / 100 * (BW - 2 * r) + r : BW / 2 + Math.cos(-Math.PI / 2 + i / n * 2 * Math.PI) * (Math.min(BW, BH) / 2 - r - 30 * u);
      const y = nd.y != null ? nd.y / 100 * (BH - 2 * r - 40 * u) + r : BH / 2 + Math.sin(-Math.PI / 2 + i / n * 2 * Math.PI) * (Math.min(BW, BH) / 2 - r - 30 * u);
      items[id] = { x: x - r, y: y - r, w: 2 * r, h: 2 * r, text: nd.label ?? id, cls: ['circ', st.mark[id], st.tr[id]].filter(Boolean).join(' '), sub: st.sub[id], flash: !!st.flash[id], badge: st.badge[id] };
    });
    G.edges.forEach(e => {
      const a = String(e.from), b = String(e.to); if (!items[a] || !items[b]) return;
      const cls = st.ecls[a + '>' + b] || (!(e.directed ?? v.directed) ? st.ecls[b + '>' + a] : '') || '';
      edges.push({ key: a + '>' + b, from: a, to: b, kind: (e.directed ?? v.directed) ? 'arc' : 'line', label: e.w ?? e.label, cls });
    });
    Object.entries(st.ptr).forEach(([name, id]) => { const it = items[id]; if (it) ptrs[name] = { x: it.x + it.w / 2, y: it.y - 12 * u, dir: 'down', text: name }; });
    return { items, edges, ptrs, labels, cell: 2 * r };
  },
};

// --- hash table with chaining
const hashOf = (k, n, v) => v.hash === 'len' ? String(k).length % n : typeof k === 'number' || /^-?\d+$/.test(String(k)) ? ((+k % n) + n) % n : [...String(k)].reduce((a, c) => a + c.charCodeAt(0), 0) % n;
STRUCT.hash = {
  init(v) {
    const n = v.buckets || 7; const st = { ch: Array.from({ length: n }, () => []), vals: {}, mark: {}, tr: {}, btr: {}, n: 0, flash: {} };
    (v.keys || []).forEach(k => { const id = 'h' + st.n++; st.vals[id] = k; st.ch[hashOf(k, n, v)].push(id); });
    st.V = v; return st;
  },
  apply(st, op) {
    const V = st.V; st = clone({ ...st, V: null }); st.V = V; st.flash = {}; const n = st.ch.length, o = op.op;
    const b = op.bucket ?? (op.key != null ? hashOf(op.key, n, V) : null);
    if (o === 'insert') { const id = 'h' + st.n++; st.vals[id] = op.key; st.ch[b].push(id); st.tr = {}; st.btr = {}; st.tr[id] = 'hl c-' + (op.color || 'yellow'); st.btr[b] = 'hl c-' + (op.color || 'yellow'); }
    else if (o === 'find' || o === 'highlight') { st.tr = {}; st.btr = {}; if (b != null) st.btr[b] = 'hl c-' + (op.color || 'yellow'); if (op.key != null && b != null) st.ch[b].forEach(id => { if (String(st.vals[id]) === String(op.key)) st.tr[id] = 'hl c-' + (op.color || 'green'); }); }
    else if (o === 'remove' || o === 'delete') { st.ch[b] = st.ch[b].filter(id => String(st.vals[id]) !== String(op.key)); st.tr = {}; }
    else if (o === 'clear') { st.tr = {}; st.btr = {}; }
    return st;
  },
  layout(st, dims, v, maxN) {
    const { BW, BH, u } = dims, n = st.ch.length;
    const rowH = Math.min(84 * u, (BH - 20 * u) / n), bh = rowH * .78, bw = bh * 1.1;
    const nw = Math.min(150 * u, (BW - bw - 80 * u) / Math.max(1, maxN) - 50 * u), gap = Math.min(60 * u, nw * .4);
    const x0 = Math.max(0, (BW - (bw + 40 * u + maxN * (nw + gap))) / 2), y0 = (BH - n * rowH) / 2;
    const items = {}, edges = [], labels = {};
    st.ch.forEach((ids, b) => {
      const y = y0 + b * rowH;
      items['b' + b] = { x: x0, y, w: bw, h: bh, text: String(b), cls: ['bucket', st.btr[b]].filter(Boolean).join(' ') };
      ids.forEach((id, i) => { items[id] = { x: x0 + bw + 40 * u + i * (nw + gap), y, w: nw, h: bh, text: st.vals[id], cls: [st.mark[id], st.tr[id]].filter(Boolean).join(' ') }; edges.push({ key: (i ? ids[i - 1] : 'b' + b) + '>' + id, from: i ? ids[i - 1] : 'b' + b, to: id, kind: 'next' }); });
    });
    return { items, edges, ptrs: {}, labels, cell: bh };
  },
  maxN: states => Math.max(1, ...states.map(s => Math.max(...s.ch.map(c => c.length)))),
};

// --- matrix / DP table
STRUCT.matrix = {
  init(v) { const m = v.values || v.matrix || [[]]; return { vals: clone(m), tr: {}, mark: {}, arrows: [], flash: {} }; },
  apply(st, op) {
    st = clone(st); st.flash = {}; const o = op.op;
    const cells = op.cell ? [op.cell] : op.cells || [];
    const key = ([r, c]) => r + ',' + c;
    if (o === 'highlight' || o === 'compare') { st.tr = {}; cells.forEach(c => st.tr[key(c)] = (o === 'compare' ? 'cmp' : 'hl c-' + (op.color || 'yellow'))); if (op.row != null) st.vals[op.row].forEach((_, c) => st.tr[key([op.row, c])] = 'hl c-' + (op.color || 'yellow')); if (op.col != null) st.vals.forEach((_, r) => st.tr[key([r, op.col])] = 'hl c-' + (op.color || 'yellow')); }
    else if (o === 'set') { cells.forEach(c => { st.vals[c[0]][c[1]] = op.value; st.flash[key(c)] = 1; st.tr = {}; st.tr[key(c)] = 'hl c-' + (op.color || 'yellow'); }); if (op.deps) st.arrows = op.deps.map(d => [d, cells[0]]); else st.arrows = []; }
    else if (o === 'mark') cells.forEach(c => st.mark[key(c)] = 'mk c-' + (op.color || 'green'));
    else if (o === 'arrow') st.arrows.push([op.from, op.to]);
    else if (o === 'clear') { st.tr = {}; st.arrows = []; if (op.all) st.mark = {}; }
    return st;
  },
  layout(st, dims, v) {
    const { BW, BH, u } = dims, R = st.vals.length, C = Math.max(...st.vals.map(r => r.length));
    const hasRL = !!v.rowLabels, hasCL = !!v.colLabels;
    const cs = Math.min(104 * u, (BW - 20 * u) / (C + (hasRL ? 1 : 0)), (BH - 20 * u) / (R + (hasCL ? 1 : 0)));
    const x0 = (BW - cs * (C + (hasRL ? 1 : 0))) / 2 + (hasRL ? cs : 0), y0 = (BH - cs * (R + (hasCL ? 1 : 0))) / 2 + (hasCL ? cs : 0);
    const items = {}, edges = [], labels = {};
    st.vals.forEach((row, r) => row.forEach((val, c) => { const k = r + ',' + c; items['m' + k] = { x: x0 + c * cs, y: y0 + r * cs, w: cs, h: cs, text: val ?? '', cls: ['mx', st.mark[k], st.tr[k]].filter(Boolean).join(' '), flash: !!st.flash[k] }; }));
    if (hasRL) v.rowLabels.forEach((l, r) => labels['rl' + r] = { x: x0 - cs / 2, y: y0 + r * cs + cs / 2, text: l, cls: 'st-hdr mid' });
    if (hasCL) v.colLabels.forEach((l, c) => labels['cl' + c] = { x: x0 + c * cs + cs / 2, y: y0 - cs / 2, text: l, cls: 'st-hdr mid' });
    st.arrows.forEach(([a, b]) => edges.push({ key: 'a' + a + '>' + b, from: 'm' + a.join(','), to: 'm' + b.join(','), kind: 'dep' }));
    return { items, edges, ptrs: {}, labels, cell: cs };
  },
};

S.structure = (root, v, sc, ctx) => {
  const hd = header(root, v);
  const kind = STRUCT[v.kind] ? v.kind : (v.tree ? 'tree' : v.edges ? 'graph' : v.buckets ? 'hash' : v.matrix ? 'matrix' : 'array');
  const K = STRUCT[kind];
  const box = h('div', 'st-box st-' + kind, root);
  const svg = svgEl('svg', { class: 'st-svg' }, box);
  svg.innerHTML = `<defs><marker id="sa${ctx.id}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="5.5" markerHeight="5.5" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" class="st-ah"/></marker></defs>`;
  const cap = v.caption ? h('div', 'st-caption', root, rich(v.caption)) : null;
  const ops = (v.ops || v.steps || []).map(o => typeof o === 'string' ? { op: o } : o);
  const states = [K.init(v)];
  ops.forEach(o => states.push(K.apply(states[states.length - 1], o)));
  const times = revealTimes(ops, sc, { lead: 1.0, endFrac: .82 });
  const durs = ops.map((o, i) => Math.min(o.dur ?? .6, Math.max(.2, (times[i + 1] ?? Infinity) - times[i] - .05)));
  const notes = ops.map(o => o.note ? rich(o.note) : '');
  const noteEl = notes.some(Boolean) ? swapText(h('div', 'st-note', root), ['', ...notes]) : null;
  let frames = null, nodeEls = {}, edgeEls = {}, ptrEls = {}, labEls = {}, u = UNIT;
  ctx.layout(() => {
    u = localU(box);
    const R = box.getBoundingClientRect();
    svg.setAttribute('viewBox', `0 0 ${R.width} ${R.height}`);
    const dims = { BW: R.width, BH: R.height, u };
    const maxN = K.maxN ? K.maxN(states) : 0;
    frames = states.map(s => K.layout(s, dims, v, maxN));
    frames.forEach(F => {
      Object.entries(F.items).forEach(([id, it]) => {
        if (nodeEls[id]) return;
        const e = h('div', 'st-node', box);
        const val = h('div', 'st-val', e); const sub = h('div', 'st-sub', e); const badge = h('div', 'st-badge', e);
        nodeEls[id] = { e, val, sub, badge, lastText: null };
      });
      F.edges.forEach(ed => {
        if (edgeEls[ed.key]) return;
        const p = svgEl('path', { class: 'st-edge ' + ed.kind }, svg);
        if (ed.kind !== 'line' && ed.kind !== 'tree') p.setAttribute('marker-end', `url(#sa${ctx.id})`);
        const lb = ed.label != null ? h('div', 'st-elab', box, rich(String(ed.label))) : null;
        edgeEls[ed.key] = { p, lb };
      });
      Object.keys(F.ptrs).forEach(name => { if (!ptrEls[name]) ptrEls[name] = h('div', 'st-ptr', box, `<span class="st-pa"></span><span class="st-pt">${esc(name.replace(/^__/, ''))}</span>`); });
      Object.keys(F.labels).forEach(k => { if (!labEls[k]) labEls[k] = h('div', 'st-lab', box); });
    });
  });
  function anchor(it, other, kind, side) {
    const cx = it.x + it.w / 2, cy = it.y + it.h / 2;
    if (kind === 'next') return side === 'from' ? [it.x + it.w - (it.cls && it.cls.includes('ln') ? it.h * .3 : 0), cy] : [it.x, cy];
    if (kind === 'dep') return [cx, cy];
    const ox = other.x + other.w / 2, oy = other.y + other.h / 2, d = Math.hypot(ox - cx, oy - cy) || 1, r = it.w / 2 + (side === 'to' && kind === 'arc' ? 4 * u : 0);
    return [cx + (ox - cx) / d * r, cy + (oy - cy) / d * r];
  }
  return lt => {
    hd(lt);
    setOp(box, E.outCubic(P(lt, .15, .5)));
    if (!frames) return;
    // which op is current
    let j = -1; ops.forEach((o, i) => { P(lt, times[i], durs[i]); if (step(lt, times[i])) j = i; });
    const A = frames[j < 0 ? 0 : j], B = frames[j < 0 ? 0 : j + 1];
    const p = j < 0 ? 1 : E.inOutCubic(P(lt, times[j], durs[j]));
    const swap = j >= 0 && states[j + 1].swap;
    if (noteEl) noteEl(j + 1);
    const cur = {};
    Object.entries(nodeEls).forEach(([id, o]) => {
      const a = A.items[id], b = B.items[id];
      let it, op_ = 1, dy = 0;
      if (a && b) { it = { x: lerp(a.x, b.x, p), y: lerp(a.y, b.y, p), w: lerp(a.w, b.w, p), h: lerp(a.h, b.h, p) }; if (swap && swap.includes(id)) dy = Math.sin(Math.PI * p) * (swap[0] === id ? -1 : 1) * b.h * .9; }
      else if (b) { it = { ...b }; op_ = p; dy = -(1 - p) * b.h * .8; }
      else if (a) { it = { ...a }; op_ = 1 - p; dy = -p * a.h * .5; }
      else { setOp(o.e, 0); return; }
      const src = (b && p >= .5) || !a ? b : a;
      cur[id] = { ...it, y: it.y + dy, cls: src.cls };
      setOp(o.e, op_);
      o.e.style.left = it.x.toFixed(2) + 'px'; o.e.style.top = (it.y + dy).toFixed(2) + 'px'; o.e.style.width = it.w.toFixed(2) + 'px'; o.e.style.height = it.h.toFixed(2) + 'px';
      o.e.style.fontSize = (Math.min(it.h * (kind === 'hash' ? .5 : .42), (kind === 'list' ? it.w / 1.55 : it.w) * .4)).toFixed(2) + 'px';
      const cls = 'st-node ' + (src.cls || '') + (b && b.flash && p < 1 && j >= 0 ? ' flash' : '');
      if (o.e.className !== cls) o.e.className = cls;
      const t = String(src.text ?? '');
      if (o.lastText !== t) { o.lastText = t; o.val.innerHTML = rich(t); }
      const sub = src.sub != null ? String(src.sub) : '';
      if (o.sub.__s !== sub) { o.sub.__s = sub; o.sub.innerHTML = rich(sub); }
      const bd = src.badge || '';
      if (o.badge.textContent !== bd) o.badge.textContent = bd;
    });
    Object.entries(edgeEls).forEach(([key, o]) => {
      const ea = A.edges.find(e => e.key === key), eb = B.edges.find(e => e.key === key);
      const ed = eb || ea;
      const op_ = ea && eb ? 1 : eb ? p : ea ? 1 - p : 0;
      const fa = ed && cur[ed.from], fb = ed && cur[ed.to];
      if (!ed || !fa || !fb || op_ <= 0) { setOp(o.p, 0); if (o.lb) setOp(o.lb, 0); return; }
      const [x1, y1] = anchor(fa, fb, ed.kind, 'from'), [x2, y2] = anchor(fb, fa, ed.kind, 'to');
      let d;
      if (ed.kind === 'dep') { const mx = (x1 + x2) / 2 - (y2 - y1) * .25, my = (y1 + y2) / 2 + (x2 - x1) * .25; d = `M${x1.toFixed(1)},${y1.toFixed(1)} Q${mx.toFixed(1)},${my.toFixed(1)} ${x2.toFixed(1)},${y2.toFixed(1)}`; }
      else d = `M${x1.toFixed(1)},${y1.toFixed(1)} L${x2.toFixed(1)},${y2.toFixed(1)}`;
      if (o.p.__d !== d) { o.p.__d = d; o.p.setAttribute('d', d); }
      const cls = 'st-edge ' + ed.kind + ' ' + ((eb && p >= .5) || !ea ? (eb.cls || '') : (ea.cls || ''));
      if (o.p.getAttribute('class') !== cls) o.p.setAttribute('class', cls);
      setOp(o.p, op_);
      if (o.lb) { o.lb.style.left = ((x1 + x2) / 2).toFixed(1) + 'px'; o.lb.style.top = ((y1 + y2) / 2).toFixed(1) + 'px'; setOp(o.lb, op_); }
    });
    Object.entries(ptrEls).forEach(([name, e]) => {
      const a = A.ptrs[name], b = B.ptrs[name];
      const q = a && b ? { x: lerp(a.x, b.x, p), y: lerp(a.y, b.y, p), dir: b.dir } : b || a;
      if (!q) { setOp(e, 0); return; }
      setOp(e, a && b ? 1 : b ? p : 1 - p);
      e.style.left = q.x.toFixed(2) + 'px'; e.style.top = q.y.toFixed(2) + 'px';
      const cls = 'st-ptr ' + q.dir; if (e.className !== cls) e.className = cls;
    });
    Object.entries(labEls).forEach(([k, e]) => {
      const a = A.labels[k], b = B.labels[k], q = b || a;
      if (!q) { setOp(e, 0); return; }
      setOp(e, a && b ? 1 : b ? p : 1 - p);
      e.style.left = q.x.toFixed(2) + 'px'; e.style.top = q.y.toFixed(2) + 'px'; if (q.w) e.style.width = q.w + 'px';
      if (e.__t !== q.text) { e.__t = q.text; e.innerHTML = rich(q.text); }
      const cls = 'st-lab ' + (q.cls || ''); if (e.className !== cls) e.className = cls;
    });
  };
};
