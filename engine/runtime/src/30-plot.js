// ---------- plot: functions and data, drawn progressively ----------
const COLORS = ['blue', 'yellow', 'teal', 'red', 'purple', 'green', 'orange'];
function colVar(c, i = 0) {
  if (!c) c = COLORS[i % COLORS.length];
  if (c === 'acc' || c === 'acc2' || c === 'fg' || c === 'muted') return `var(--${c})`;
  if (/^[a-z]+$/.test(c)) return `var(--m-${c})`;
  return c;
}
// author expressions: "x^2", "sin(x)", "a*exp(-x)" ... (params are plain identifiers)
// Plot expressions are DATA, not code (specs may be written from untrusted sources): a small recursive-descent
// parser builds closures over an allowlist. Grammar: expr = term (('+'|'-') term)*; term = unary (('*'|'/'|implicit) unary)*;
// unary = ('-'|'+') unary | power; power = call ('^' unary)?  (right-assoc, -x^2 = -(x^2)); call = num | ident | ident '(' args ')' | '(' expr ')'.
const FN_OK = { sin: Math.sin, cos: Math.cos, tan: Math.tan, asin: Math.asin, acos: Math.acos, atan: Math.atan, atan2: Math.atan2, sinh: Math.sinh, cosh: Math.cosh, tanh: Math.tanh,
  exp: Math.exp, log: Math.log, ln: Math.log, log2: Math.log2, log10: Math.log10, sqrt: Math.sqrt, cbrt: Math.cbrt, abs: Math.abs, floor: Math.floor, ceil: Math.ceil,
  round: Math.round, sign: Math.sign, min: Math.min, max: Math.max, pow: Math.pow };
const CONST_OK = { pi: Math.PI, PI: Math.PI, e: Math.E, E: Math.E, tau: 2 * Math.PI };
function parseExpr(src, params) {
  const s = String(src); let i = 0;
  if (s.length > 500) throw new Error('expression too long');
  const ws = () => { while (i < s.length && /\s/.test(s[i])) i++; };
  const peek = () => { ws(); return s[i]; };
  const fail = m => { throw new Error(`${m} at ${i} in "${s.slice(0, 60)}"`); };
  const own = (o, k) => Object.prototype.hasOwnProperty.call(o, k);
  function expr() { let a = term(); for (;;) { const c = peek(); if (c === '+' || c === '-') { i++; const l = a, r = term(); a = c === '+' ? (x, p) => l(x, p) + r(x, p) : (x, p) => l(x, p) - r(x, p); } else return a; } }
  function term() {
    let a = unary();
    for (;;) {
      const c = peek();
      if (c === '*' || c === '/') { i++; const l = a, r = unary(); a = c === '*' ? (x, p) => l(x, p) * r(x, p) : (x, p) => l(x, p) / r(x, p); }
      else if (c !== undefined && /[A-Za-z_(0-9.]/.test(c)) { const l = a, r = unary(); a = (x, p) => l(x, p) * r(x, p); } // implicit: 2x, 3(x+1), 2sin(x)
      else return a;
    }
  }
  function unary() { const c = peek(); if (c === '-') { i++; const a = unary(); return (x, p) => -a(x, p); } if (c === '+') { i++; return unary(); } return power(); }
  function power() { const b = atom(); if (peek() === '^' || (s[i] === '*' && s[i + 1] === '*')) { i += s[i] === '^' ? 1 : 2; const e = unary(); return (x, p) => b(x, p) ** e(x, p); } return b; }
  function atom() {
    const c = peek();
    if (c === '(') { i++; const a = expr(); if (peek() !== ')') fail('missing )'); i++; return a; }
    const num = /^(\d+\.?\d*|\.\d+)(e[+-]?\d+)?/i.exec(s.slice(i));
    if (num) { i += num[0].length; const v = parseFloat(num[0]); return () => v; }
    const id = /^[A-Za-z_][A-Za-z_0-9]*/.exec(s.slice(i));
    if (!id) fail(c === undefined ? 'unexpected end' : `unexpected "${c}"`);
    const name = id[0]; i += name.length;
    if (peek() === '(') {
      if (!own(FN_OK, name)) fail(`unknown function ${name}`);
      i++; const args = [];
      if (peek() !== ')') { args.push(expr()); while (peek() === ',') { i++; args.push(expr()); } }
      if (peek() !== ')') fail('missing )'); i++;
      const f = FN_OK[name];
      return args.length === 1 ? (x, p) => f(args[0](x, p)) : (x, p) => f(...args.map(a => a(x, p)));
    }
    if (name === 'x') return x => x;
    if (params.includes(name)) return (x, p) => +p[name];
    if (own(CONST_OK, name)) { const v = CONST_OK[name]; return () => v; }
    fail(`unknown name ${name}`);
  }
  const f = expr(); ws(); if (i < s.length) fail(`unexpected "${s[i]}"`);
  return f;
}
function compileFn(expr, params) {
  try { return parseExpr(expr, params || []); }
  catch (e) { (window.__errors || []).push('plot: bad expression: ' + e.message); return () => NaN; }
}
window.__parseExpr = (src, params) => { const f = parseExpr(src, Object.keys(params || {})); return (x) => f(x, params || {}); }; // for tests
function niceTicks(a, b, target = 6) {
  const span = Math.abs(b - a) || 1, raw = span / target, mag = Math.pow(10, Math.floor(Math.log10(raw)));
  const st = [1, 2, 2.5, 5, 10].map(m => m * mag).find(s => span / s <= target + 1) || mag * 10;
  const out = []; for (let x = Math.ceil(Math.min(a, b) / st) * st; x <= Math.max(a, b) + 1e-9; x += st) out.push(+x.toFixed(10));
  return out;
}
const fmtTick = (x, f = {}) => `${f.prefix || ''}${fmtNum(x, f.decimals ?? (Math.abs(x) < 10 && x % 1 ? (Math.abs(x * 10 % 1) > 1e-9 ? 2 : 1) : 0))}${f.suffix || ''}`;

S.plot = (root, v, sc, ctx, hdO, cont) => {
  const hd = hdO || (v._noHeader ? () => { } : header(root, v));
  const wrap = h('div', 'plot-wrap', cont || root);
  const svg = svgEl('svg', { class: 'plot-svg' }, wrap);
  const lab = h('div', 'plot-labels', wrap);
  const curvesIn = v.curves || (v.fn ? [{ fn: v.fn }] : []);
  // parameters & sweeps
  const p0 = { ...(v.params || {}) };
  const sweeps = asArr(v.sweep).map(s => ({ ...s, t: cueAt(sc, s.cue ?? s.at, 1.5), d: s.dur ?? 2 }));
  const pnames = Object.keys(p0).concat(sweeps.map(s => s.param)).filter((x, i, a) => a.indexOf(x) === i);
  pnames.forEach(n => { if (p0[n] == null) p0[n] = sweeps.find(s => s.param === n)?.from ?? 1; });
  function paramsAt(lt) {
    const p = { ...p0 };
    sweeps.forEach(s => { const from = s.from ?? p[s.param]; p[s.param] = lerp(from, s.to, E.inOutCubic(P(lt, s.t, s.d))); });
    return p;
  }
  const curves = curvesIn.map((c, i) => {
    const f = c.fn != null ? compileFn(c.fn, pnames) : null;
    const dyn = f && pnames.some(n => new RegExp('\\b' + n + '\\b').test(String(c.fn)));
    return { c, i, f, dyn, col: colVar(c.color, i) };
  });
  const evalC = (cv, x, pr) => { if (cv.f) { try { return cv.f(x, pr); } catch (e) { return NaN; } } const pts = cv.c.points || []; for (let k = 1; k < pts.length; k++) if (x <= pts[k][0]) { const [a, b] = [pts[k - 1], pts[k]]; return lerp(a[1], b[1], (x - a[0]) / ((b[0] - a[0]) || 1)); } return NaN; };
  // ranges
  let X = v.x || v.xrange, Y = v.y || v.yrange;
  if (!X) { const xs = curves.flatMap(cv => (cv.c.points || []).map(p => p[0])); X = xs.length ? [Math.min(...xs), Math.max(...xs)] : [-5, 5]; }
  if (!Y) {
    const pr = paramsAt(0); const ys = [];
    curves.forEach(cv => { if (cv.c.points) cv.c.points.forEach(p => ys.push(p[1])); else for (let k = 0; k <= 60; k++) { const y = evalC(cv, X[0] + (X[1] - X[0]) * k / 60, pr); if (isFinite(y)) ys.push(y); } });
    const lo = Math.min(0, ...ys), hi = Math.max(...ys, 1); Y = [lo - (hi - lo) * .05, hi + (hi - lo) * .08];
  }
  const axesStyle = v.axes || (X[0] < 0 && X[1] > 0 && Y[0] < 0 && Y[1] > 0 ? 'cross' : 'box');
  const ctimes = revealTimes(curvesIn, sc, { lead: .6, endFrac: .45, even: true });
  const drawDefault = Math.min(2.2, Math.max(1.1, sc.dur * .3));
  const cEnd = curvesIn.map((c, i) => cueAt(sc, c.cue ?? c.at, ctimes[i]) + (c.draw ?? drawDefault));
  const anns = (v.annotations || []).concat((v.points || []).map(p => ({ type: 'point', ...p })));
  // an annotation never appears before the curve it sits on is drawn; sweeps are shortened to finish inside the scene
  const atimes = anns.map((a, i) => Math.max(cueAt(sc, a.cue ?? a.at, (cEnd[cEnd.length - 1] ?? .6) + .4 + i * .6), (cEnd[a.curve ?? 0] ?? 0) + .15));
  const adur = (a, i, def, lag = 0) => Math.max(.8, Math.min(a.dur ?? def, sc.dur - .4 - atimes[i] - lag));
  let G = null; // geometry, set in layout
  const els = { curves: [], anns: [] };
  ctx.layout(() => {
    const R = wrap.getBoundingClientRect();
    const pw = R.width, ph = R.height, u = parseFloat(getComputedStyle(wrap).getPropertyValue('--u')) || UNIT;
    const endLab = curves.some(cv => cv.c.endLabel);
    const m = { l: axesStyle === 'box' ? 90 * u : 20 * u, r: (endLab ? 230 : 40) * u, t: 24 * u, b: (axesStyle === 'box' ? 64 : 20) * u };
    svg.setAttribute('viewBox', `0 0 ${pw} ${ph}`);
    const sx = x => m.l + (pw - m.l - m.r) * (x - X[0]) / (X[1] - X[0]);
    const sy = y => ph - m.b - (ph - m.t - m.b) * (y - Y[0]) / (Y[1] - Y[0]);
    G = { sx, sy, pw, ph, m, u };
    const axes = svgEl('g', { class: 'pl-axes' }, svg);
    const xt = v.xticks === false ? [] : Array.isArray(v.xticks) ? v.xticks.map(t => Array.isArray(t) ? t : [t, fmtTick(t)]) : niceTicks(X[0], X[1], VERT ? 5 : 8).map(t => [t, fmtTick(t, v.xfmt)]);
    const yt = v.yticks === false ? [] : Array.isArray(v.yticks) ? v.yticks.map(t => Array.isArray(t) ? t : [t, fmtTick(t)]) : niceTicks(Y[0], Y[1], 5).map(t => [t, fmtTick(t, v.yfmt)]);
    if (v.grid !== false) {
      if (v.grid !== 'y') xt.forEach(([t]) => svgEl('line', { x1: sx(t), x2: sx(t), y1: sy(Y[0]), y2: sy(Y[1]), class: 'pl-grid' }, axes));
      yt.forEach(([t]) => svgEl('line', { x1: sx(X[0]), x2: sx(X[1]), y1: sy(t), y2: sy(t), class: 'pl-grid' }, axes));
    }
    const ox = axesStyle === 'cross' ? sx(clamp(0, X[0], X[1])) : sx(X[0]), oy = axesStyle === 'cross' ? sy(clamp(0, Y[0], Y[1])) : sy(Y[0]);
    els.xa = svgEl('line', { x1: sx(X[0]), x2: sx(X[1]), y1: oy, y2: oy, class: 'pl-axis' }, axes);
    els.ya = svgEl('line', { x1: ox, x2: ox, y1: sy(Y[0]), y2: sy(Y[1]), class: 'pl-axis' }, axes);
    if (axesStyle === 'cross') {
      svgEl('path', { d: `M${sx(X[1])},${oy} l${-12 * u},${-7 * u} l0,${14 * u}z`, class: 'pl-arrow' }, axes);
      svgEl('path', { d: `M${ox},${sy(Y[1])} l${-7 * u},${12 * u} l${14 * u},0z`, class: 'pl-arrow' }, axes);
    }
    const tl = (x, y, s, cls) => { const e = h('div', 'pl-tick ' + cls, lab, rich(String(s))); e.style.left = x + 'px'; e.style.top = y + 'px'; return e; };
    els.ticks = [];
    xt.forEach(([t, s]) => { if (axesStyle === 'cross' && Math.abs(t) < 1e-9) return; svgEl('line', { x1: sx(t), x2: sx(t), y1: oy - 6 * u, y2: oy + 6 * u, class: 'pl-tk' }, axes); els.ticks.push(tl(sx(t), oy + 12 * u, s, 'x')); });
    yt.forEach(([t, s]) => { if (axesStyle === 'cross' && Math.abs(t) < 1e-9) return; svgEl('line', { x1: ox - 6 * u, x2: ox + 6 * u, y1: sy(t), y2: sy(t), class: 'pl-tk' }, axes); els.ticks.push(tl(ox - 12 * u, sy(t), s, 'y')); });
    if (v.xlabel) els.ticks.push(tl(sx(X[1]), oy - 16 * u, v.xlabel, 'xl'));
    if (v.ylabel) els.ticks.push(tl(ox + 16 * u, sy(Y[1]), v.ylabel, 'yl'));
    els.axes = axes;
    // clip region
    const cid = 'pc' + ctx.id;
    svgEl('clipPath', { id: cid }, svg).appendChild(svgEl('rect', { x: m.l - 4 * u, y: m.t - 4 * u, width: pw - m.l - m.r + 8 * u, height: ph - m.t - m.b + 8 * u }));
    const layer = svgEl('g', { 'clip-path': `url(#${cid})` }, svg);
    els.layer = layer;
    els.annLayer = svgEl('g', {}, svg);
    els.annClip = svgEl('g', { 'clip-path': `url(#${cid})` }, svg); svg.insertBefore(els.annClip, els.annLayer);
    curves.forEach((cv, i) => {
      const area = cv.c.area ? svgEl('path', { class: 'pl-area', fill: cv.col }, layer) : null;
      const path = svgEl('path', { class: 'pl-curve' + (cv.c.dashed ? ' dashed' : ''), stroke: cv.col }, layer);
      const d = curvePath(cv, paramsAt(0));
      path.setAttribute('d', d);
      if (area) area.setAttribute('d', d + ` L${sx(cv.c.points ? cv.c.points[cv.c.points.length - 1][0] : X[1])},${sy(Math.max(Y[0], 0))} L${sx(cv.c.points ? cv.c.points[0][0] : X[0])},${sy(Math.max(Y[0], 0))}Z`);
      const L = path.getTotalLength() || 1;
      const dot = cv.c.endLabel ? svgEl('circle', { r: 7 * u, class: 'pl-dot', fill: cv.col }, svg) : null;
      const lb = cv.c.label ? h('div', 'pl-clab' + (cv.c.endLabel ? ' end' : ''), lab, rich(cv.c.label)) : null;
      if (lb) lb.style.color = cv.col;
      const vl = cv.c.endLabel ? h('div', 'pl-vlab', lab, '') : null;
      els.curves.push({ path, area, L, dot, lb, vl, d, cv });
    });
    // curve labels: first candidate spot (along each curve, either side) whose box stays clear of every curve
    const prE = paramsAt(sc.dur), pts = [];
    curves.forEach(cv => { for (let k = 0; k <= 160; k++) { const x = X[0] + (X[1] - X[0]) * k / 160, y = evalC(cv, x, prE); if (isFinite(y) && y >= Y[0] && y <= Y[1]) pts.push([sx(x), sy(y)]); } });
    const taken = [];
    els.curves.forEach(o => {
      const { lb, cv } = o; if (!lb || cv.c.endLabel) return;
      lb.style.transform = 'none';
      const bw = lb.offsetWidth, bh = lb.offsetHeight, pad = 10 * u;
      const fr = cv.c.labelAt != null ? [(cv.c.labelAt - X[0]) / (X[1] - X[0])] : [.86, .72, .94, .58, .44, .3, .16];
      const clear = (x, y) => x >= m.l && y >= m.t && x + bw <= pw - m.r + 40 * u && y + bh <= ph - m.b
        && !pts.some(([px, py]) => px > x - pad && px < x + bw + pad && py > y - pad && py < y + bh + pad)
        && !taken.some(r => x < r.x + r.w && x + bw > r.x && y < r.y + r.h && y + bh > r.y);
      let best = null;
      for (const f of fr) {
        const xa = cv.c.points ? cv.c.points[Math.round(f * (cv.c.points.length - 1))][0] : X[0] + (X[1] - X[0]) * f;
        const ya = evalC(cv, xa, prE); if (!isFinite(ya)) continue;
        const e = (X[1] - X[0]) * 1e-3, dy = sy(evalC(cv, xa + e, prE)) - sy(ya), dx = sx(xa + e) - sx(xa), n = Math.hypot(dx, dy) || 1;
        const nx = -dy / n, ny = dx / n, D = 22 * u;
        for (const sgn of [-1, 1]) {
          const cx = sx(xa) + sgn * nx * D, cy = sy(ya) + sgn * ny * D;
          const x = cx - (sgn * nx < -.3 ? bw : sgn * nx > .3 ? 0 : bw / 2), y = cy - (sgn * ny < -.3 ? bh : sgn * ny > .3 ? 0 : bh / 2);
          if (clear(x, y)) { best = { x, y }; break; }
        }
        if (best) break;
      }
      if (!best) { const xa = X[0] + (X[1] - X[0]) * .86; best = { x: sx(xa) - bw / 2, y: clamp(sy(evalC(cv, xa, prE)) - bh - 20 * u, m.t, ph - m.b - bh) }; }
      taken.push({ x: best.x, y: best.y, w: bw, h: bh });
      lb.style.left = best.x + 'px'; lb.style.top = best.y + 'px';
    });
    anns.forEach((a, i) => els.anns.push(buildAnn(a, i)));
  });
  function curvePath(cv, pr) {
    if (!G) return '';
    const { sx, sy } = G;
    if (cv.c.points) return cv.c.points.map((p, k) => (k ? 'L' : 'M') + sx(p[0]).toFixed(2) + ',' + sy(p[1]).toFixed(2)).join('');
    const dom = cv.c.domain || X, N = cv.c.samples || 320;
    let d = '', pen = false; const span = Y[1] - Y[0];
    for (let k = 0; k <= N; k++) {
      const x = dom[0] + (dom[1] - dom[0]) * k / N, y = evalC(cv, x, pr);
      if (!isFinite(y) || y > Y[1] + span * 2 || y < Y[0] - span * 2) { pen = false; continue; }
      d += (pen ? 'L' : 'M') + sx(x).toFixed(2) + ',' + sy(y).toFixed(2); pen = true;
    }
    return d;
  }
  const slope = (cv, x, pr) => { const e = (X[1] - X[0]) * 1e-4; return (evalC(cv, x + e, pr) - evalC(cv, x - e, pr)) / (2 * e); };
  function buildAnn(a, i) {
    const { sx, sy, u } = G;
    const cv = curves[a.curve ?? 0];
    const o = { a, i, t: atimes[i], col: colVar(a.color, a.type === 'tangent' ? 4 : 1) };
    if (a.type === 'point') {
      o.dot = svgEl('circle', { r: (a.r ?? 9) * u, class: 'pl-pt', fill: colVar(a.color || 'fg') }, els.annLayer);
      o.lb = a.label ? h('div', 'pl-plab ' + (a.pos || 'ne'), lab, rich(a.label)) : null;
      o.guide = a.guides ? svgEl('path', { class: 'pl-guide' }, els.annLayer) : null;
    } else if (a.type === 'tangent' || a.type === 'secant') {
      o.line = svgEl('line', { class: 'pl-tan', stroke: o.col }, els.annClip);
      o.dot = svgEl('circle', { r: 8 * u, class: 'pl-pt', fill: o.col }, els.annLayer);
      o.dot2 = a.type === 'secant' ? svgEl('circle', { r: 8 * u, class: 'pl-pt', fill: o.col }, els.annLayer) : null;
      o.lb = a.label !== false ? h('div', 'pl-plab ne', lab, '') : null;
      if (o.lb) o.lb.style.color = o.col;
    } else if (a.type === 'area' || a.type === 'riemann') {
      o.path = svgEl('path', { class: a.type === 'area' ? 'pl-fill' : 'pl-rects', fill: colVar(a.color || 'blue'), stroke: a.type === 'riemann' ? colVar(a.color || 'blue') : 'none' }, els.layer);
      o.lb = a.label ? h('div', 'pl-alab', lab, rich(a.label)) : null;
      if (o.lb) { const xm = (a.from + a.to) / 2; o.lb.style.left = sx(xm) + 'px'; o.lb.style.top = sy(Math.max(Y[0], 0) + (evalC(cv, xm, paramsAt(sc.dur)) - Math.max(Y[0], 0)) * .45) + 'px'; }
    } else if (a.type === 'vline' || a.type === 'hline') {
      o.line = svgEl('line', { class: 'pl-ref', stroke: colVar(a.color || 'muted') }, els.annLayer);
      // x (vline) / y (hline) may be a range [from, to]: the line slides across it, starting on its cue
      const key = a.type === 'vline' ? 'x' : 'y';
      o.range = Array.isArray(a[key]) ? a[key].map(Number) : null;
      o.place = val => {
        if (a.type === 'vline') Object.entries({ x1: sx(val), x2: sx(val), y1: sy(Y[0]), y2: sy(Y[1]) }).forEach(([k, q]) => o.line.setAttribute(k, (+q).toFixed(2)));
        else Object.entries({ x1: sx(X[0]), x2: sx(X[1]), y1: sy(val), y2: sy(val) }).forEach(([k, q]) => o.line.setAttribute(k, (+q).toFixed(2)));
        if (o.lb) {
          const s = String(a.label).replace(/\{(x|y|value)\}/g, fmtNum(val, a.decimals ?? 0));
          if (o.lb.__s !== s) { o.lb.__s = s; o.lb.innerHTML = rich(s); }
          o.lb.style.left = (a.type === 'vline' ? sx(val) : sx(X[1])) + 'px'; o.lb.style.top = (a.type === 'vline' ? sy(Y[1]) : sy(val)) + 'px';
        }
      };
      o.lb = a.label ? h('div', 'pl-plab ' + (a.type === 'vline' ? 'top' : 'right'), lab, '') : null;
      o.place(o.range ? o.range[0] : Number(a[key]));
    } else if (a.type === 'label') {
      o.lb = h('div', 'pl-plab ' + (a.pos || 'c'), lab, rich(a.text || a.label || ''));
      o.lb.style.left = sx(a.x) + 'px'; o.lb.style.top = sy(a.y) + 'px'; if (a.color) o.lb.style.color = colVar(a.color);
    }
    return o;
  }
  return lt => {
    hd(lt);
    if (!G) return;
    const ap = E.inOutCubic(P(lt, .1, .7));
    setOp(els.axes, clamp(ap * 1.5)); els.ticks.forEach(t => setOp(t, E.outCubic(P(lt, .4, .5))));
    const pr = paramsAt(lt);
    curves.forEach((cv, i) => {
      const o = els.curves[i]; if (!o) return;
      const t0 = cueAt(sc, cv.c.cue ?? cv.c.at, ctimes[i]);
      const p = E.inOutCubic(P(lt, t0, cv.c.draw ?? drawDefault));
      if (cv.dyn) { const d = curvePath(cv, pr); if (d !== o.d) { o.d = d; o.path.setAttribute('d', d); } }
      if (p < 1) { o.path.style.strokeDasharray = `${o.L} ${o.L}`; o.path.style.strokeDashoffset = (o.L * (1 - p)).toFixed(2); }
      else { o.path.style.strokeDasharray = cv.c.dashed ? '' : 'none'; o.path.style.strokeDashoffset = '0'; }
      setOp(o.path, p > 0 ? 1 : 0);
      if (o.area) setOp(o.area, .16 * E.outCubic(P(lt, t0 + (cv.c.draw ?? drawDefault) * .7, .6)));
      if (o.lb) setOp(o.lb, E.outCubic(P(lt, t0 + (cv.c.draw ?? drawDefault) * (cv.c.endLabel ? 0 : .8), .5)) * (cv.c.endLabel ? (p > 0 ? 1 : 0) : 1));
      if (o.dot) {
        const pt = o.path.getPointAtLength(o.L * p);
        o.dot.setAttribute('cx', pt.x.toFixed(2)); o.dot.setAttribute('cy', pt.y.toFixed(2)); setOp(o.dot, p > 0 ? 1 : 0);
        if (o.lb) { o.lb.style.left = (pt.x + 18 * G.u) + 'px'; o.lb.style.top = pt.y + 'px'; }
        if (o.vl) {
          const pts = cv.c.points; const k = Math.min(pts.length - 1, Math.round(p * (pts.length - 1)));
          const s = fmtTick(pts[k][1], cv.c.valueFmt || {}); if (o.vl.textContent !== s) o.vl.textContent = s;
          o.vl.style.left = (pt.x + 18 * G.u) + 'px'; o.vl.style.top = (pt.y + (cv.c.label ? 34 * G.u : 0)) + 'px'; setOp(o.vl, p > 0 ? 1 : 0);
        }
      }
    });
    els.anns.forEach(o => {
      const a = o.a, cv = curves[a.curve ?? 0];
      const p = E.outCubic(P(lt, o.t, .5));
      const { sx, sy, u } = G;
      if (a.type === 'point') {
        const y = a.y ?? evalC(cv, a.x, pr);
        o.dot.setAttribute('cx', sx(a.x)); o.dot.setAttribute('cy', sy(y)); setOp(o.dot, p);
        o.dot.setAttribute('r', ((a.r ?? 9) * u * lerp(.3, 1, E.outBack(P(lt, o.t, .4)))).toFixed(2));
        if (o.lb) { o.lb.style.left = sx(a.x) + 'px'; o.lb.style.top = sy(y) + 'px'; setOp(o.lb, E.outCubic(P(lt, o.t + .2, .4))); }
        if (o.guide) { o.guide.setAttribute('d', `M${sx(a.x)},${sy(Math.max(Y[0], Math.min(0, Y[1])))} L${sx(a.x)},${sy(y)} L${sx(Math.max(X[0], 0))},${sy(y)}`); setOp(o.guide, p); }
      } else if (a.type === 'tangent' || a.type === 'secant') {
        const xs = Array.isArray(a.x) ? lerp(a.x[0], a.x[1], E.inOutCubic(P(lt, o.t + .5, adur(a, o.i, 2.5, .5)))) : a.x;
        const y = evalC(cv, xs, pr);
        let m_, x2 = null;
        if (a.type === 'secant') { const hh = Array.isArray(a.h) ? lerp(a.h[0], a.h[1], E.inOutCubic(P(lt, o.t + .5, adur(a, o.i, 2.5, .5)))) : (a.h ?? 1); x2 = xs + hh; m_ = (evalC(cv, x2, pr) - y) / hh; }
        else m_ = slope(cv, xs, pr);
        const kx = sx(1) - sx(0), ky = sy(0) - sy(1);
        let dx = kx, dy = -m_ * ky; const nn = Math.hypot(dx, dy) || 1; dx /= nn; dy /= nn;
        const half = (a.len ?? 300) * u * p, cx = sx(xs), cy = sy(y);
        Object.entries({ x1: cx - dx * half, y1: cy - dy * half, x2: cx + dx * half, y2: cy + dy * half }).forEach(([k, val]) => o.line.setAttribute(k, val.toFixed(2)));
        setOp(o.line, p > 0 ? 1 : 0);
        o.dot.setAttribute('cx', sx(xs).toFixed(2)); o.dot.setAttribute('cy', sy(y).toFixed(2)); setOp(o.dot, p);
        if (o.dot2) { o.dot2.setAttribute('cx', sx(x2).toFixed(2)); o.dot2.setAttribute('cy', sy(evalC(cv, x2, pr)).toFixed(2)); setOp(o.dot2, p); }
        if (o.lb) {
          const s = typeof a.label === 'string' ? a.label : `slope ${m_ >= 0 ? '' : '−'}${Math.abs(m_).toFixed(a.decimals ?? 2)}`;
          if (o.lb.__s !== s) { o.lb.__s = s; o.lb.innerHTML = rich(s); }
          // on the side of the tangent away from the curve (below a convex curve, above a concave one)
          const e2 = (X[1] - X[0]) * 2e-3, curv = evalC(cv, xs + e2, pr) + evalC(cv, xs - e2, pr) - 2 * y;
          let nx = -dy, ny = dx; if ((curv >= 0) !== (ny > 0)) { nx = -nx; ny = -ny; }
          const D = 26 * u + Math.abs(nx) * o.lb.offsetWidth / 2 + Math.abs(ny) * o.lb.offsetHeight / 2;
          o.lb.style.transform = 'translate(-50%, -50%)';
          o.lb.style.left = (sx(xs) + nx * D).toFixed(1) + 'px'; o.lb.style.top = (sy(y) + ny * D).toFixed(1) + 'px'; setOp(o.lb, E.outCubic(P(lt, o.t + .3, .4)));
        }
      } else if (a.type === 'area') {
        const fp = E.inOutCubic(P(lt, o.t, adur(a, o.i, 1.2)));
        const xe = lerp(a.from, a.to, fp), N = 80; const base = Math.max(Y[0], Math.min(0, Y[1]));
        let d = `M${sx(a.from)},${sy(base)}`;
        for (let k = 0; k <= N; k++) { const x = lerp(a.from, xe, k / N); d += `L${sx(x).toFixed(2)},${sy(evalC(cv, x, pr)).toFixed(2)}`; }
        d += `L${sx(xe)},${sy(base)}Z`;
        if (o.path.__d !== d) { o.path.__d = d; o.path.setAttribute('d', d); }
        setOp(o.path, fp > 0 ? 1 : 0);
        if (o.lb) setOp(o.lb, E.outCubic(P(lt, o.t + adur(a, o.i, 1.2) * .7, .4)));
      } else if (a.type === 'riemann') {
        const n = Array.isArray(a.n) ? Math.round(lerp(a.n[0], a.n[1], E.inOutCubic(P(lt, o.t + 1.2, adur(a, o.i, 3, 1.2))))) : (a.n ?? 8);
        const shown = Math.ceil(n * P(lt, o.t, Math.min(1.2, n * .08)));
        const w = (a.to - a.from) / n, base = Math.max(Y[0], Math.min(0, Y[1]));
        let d = '';
        for (let k = 0; k < shown; k++) { const xl = a.from + k * w, xm = a.mode === 'left' ? xl : a.mode === 'right' ? xl + w : xl + w / 2; const y = evalC(cv, xm, pr); d += `M${sx(xl).toFixed(2)},${sy(base).toFixed(2)}V${sy(y).toFixed(2)}H${sx(xl + w).toFixed(2)}V${sy(base).toFixed(2)}Z`; }
        if (o.path.__d !== d) { o.path.__d = d; o.path.setAttribute('d', d); }
        if (o.lb) setOp(o.lb, p);
      } else {
        if (o.range) o.place(lerp(o.range[0], o.range[1], E.inOutCubic(P(lt, o.t + .4, adur(a, o.i, 2.5, .4)))));
        if (o.line) setOp(o.line, p);
        if (o.lb) setOp(o.lb, p);
      }
    });
    if (v.paramLabel !== false && sweeps.length && !els.pl) { els.pl = h('div', 'pl-param', wrap); }
    if (els.pl) {
      const s = sweeps.map(sw => `${sw.label ?? sw.param} = ${pr[sw.param].toFixed(sw.decimals ?? 2)}`).filter((x, i, a) => a.indexOf(x) === i).join('   ');
      if (els.pl.__s !== s) { els.pl.__s = s; els.pl.innerHTML = rich(sweeps[0].tex === false ? s : '$' + s.replace(/ {3}/g, '\\quad ') + '$'); }
      setOp(els.pl, E.outCubic(P(lt, Math.min(...sweeps.map(s => s.t)) - .4, .4)));
    }
  };
};
