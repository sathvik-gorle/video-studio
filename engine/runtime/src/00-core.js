/* Video Studio runtime — core helpers.
 * Sources live in engine/runtime/src/*.js and are concatenated (inside one IIFE) by engine/runtime/bundle.py
 * into engine/runtime/runtime.js together with the vendored KaTeX. Edit the sources, then run bundle.py.
 *
 * window.__SPEC = video.json (+ _w, _h, _fps)   window.__TL = timeline.json
 * window.seek(t)           -> renders the frame at time t; returns a Promise when images still need decoding
 * window.__isStatic(a, b)  -> true only if every frame in [a, b] is pixel-identical
 * window.__staticUntil(t)  -> u >= t such that frames in [t, u) are identical (u === t means "changing now")
 * Everything on screen is a pure function of t: no CSS transitions, no Date, no Math.random.
 */
const SPEC = window.__SPEC, TL = window.__TL;
const W = SPEC._w || 1920, H = SPEC._h || 1080, VERT = H > W, SQUARE = W === H;
const FPS = SPEC._fps || SPEC.fps || 30;
const stage = document.getElementById('stage');
stage.style.width = W + 'px'; stage.style.height = H + 'px';
const UNIT = Math.min(W, H) / 1080 * (VERT ? (SPEC.verticalScale ?? 1.22) : 1);
document.documentElement.style.setProperty('--u', UNIT + 'px');
stage.classList.add(VERT ? 'vertical' : (SQUARE ? 'square' : 'landscape'));
const NS = 'http://www.w3.org/2000/svg';
// async loaders run once before the first frame (e.g. model3d loads three.js + its models); each returns a Promise
const PRELOAD = [];

// ---------- math / easing ----------
const clamp = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x));
const lerp = (a, b, t) => a + (b - a) * t;
const E = {
  lin: t => t,
  outCubic: t => 1 - Math.pow(1 - t, 3),
  inOutCubic: t => t < .5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2,
  inOutSine: t => -(Math.cos(Math.PI * t) - 1) / 2,
  outBack: t => { const c1 = 1.2, c3 = c1 + 1; return 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2); },
  outExpo: t => t >= 1 ? 1 : 1 - Math.pow(2, -10 * t),
  outQuint: t => 1 - Math.pow(1 - t, 5),
};

// ---------- change recording (powers __isStatic) ----------
// Every time-dependent value must go through P / step / live / mono so the engine knows when the frame can change.
let REC = null, REC_OFF = 0, MONO = null;
function P(t, a, d) {
  if (REC) REC.push(a + REC_OFF, a + Math.max(0, d) + REC_OFF);
  return d <= 0 ? (t >= a ? 1 : 0) : clamp((t - a) / d);
}
const step = (t, a) => P(t, a, 0) >= 1;              // boolean switch at time a
function live(a, b) { if (REC) REC.push(a + REC_OFF, Math.max(a + 1e-6, b) + REC_OFF); } // changes continuously in [a, b]
function mono(key, val, next) { if (MONO) MONO[key] = [val, next == null ? Infinity : next + REC_OFF]; return val; } // monotonic quantised value

// ---------- DOM ----------
function h(tag, cls, parent, html) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (html != null) e.innerHTML = html;
  if (parent) parent.appendChild(e);
  return e;
}
function svgEl(tag, attrs, parent) {
  const e = document.createElementNS(NS, tag);
  if (attrs) for (const k in attrs) e.setAttribute(k, attrs[k]);
  if (parent) parent.appendChild(e);
  return e;
}
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
function setOp(el, v) { const s = String(Math.round(v * 1000) / 1000); if (el.style.opacity !== s) el.style.opacity = s; }
function setTf(el, v) { if (el.__tf !== v) { el.__tf = v; el.style.transform = v; } }
function inUp(el, p, dist = 28) {
  setOp(el, p);
  setTf(el, p >= 1 ? 'none' : `translateY(calc(var(--u) * ${((1 - p) * dist).toFixed(2)}))`);
}
function inLeft(el, p, dist = 36) {
  setOp(el, p);
  setTf(el, p >= 1 ? 'none' : `translateX(calc(var(--u) * ${(-(1 - p) * dist).toFixed(2)}))`);
}
function inScale(el, p, from = .9) {
  setOp(el, clamp(p * 1.4));
  setTf(el, p >= 1 ? 'none' : `scale(${lerp(from, 1, p).toFixed(4)})`);
}
function fmtNum(v, dec = 0, sep = true) {
  const s = Number(v).toFixed(dec);
  if (!sep) return s;
  const [a, b] = s.split('.');
  return a.replace(/\B(?=(\d{3})+(?!\d))/g, ',') + (b ? '.' + b : '');
}
function rng(seed) { let s = seed >>> 0; return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296); }
const asArr = x => x == null ? [] : Array.isArray(x) ? x : [x];
const txt = it => (it && typeof it === 'object') ? (it.text ?? it.title ?? it.label ?? '') : it;

// elements tagged \term{id}{…} inside a typeset equation. A term that is not a plain id (a model sometimes passes LaTeX
// or a phrase) matches nothing instead of throwing an invalid-selector error that stops the whole render.
const termEls = (root, term) => { const c = 'tm-' + String(term ?? ''); return [...root.querySelectorAll('.tm')].filter(e => e.classList.contains(c)); };

// ---------- math typesetting (KaTeX, vendored) ----------
const MACROS = {
  '\\term': '\\htmlClass{tm tm-#1}{#2}',
  '\\blue': '\\htmlClass{mc-blue}{#1}', '\\teal': '\\htmlClass{mc-teal}{#1}', '\\green': '\\htmlClass{mc-green}{#1}',
  '\\yellow': '\\htmlClass{mc-yellow}{#1}', '\\red': '\\htmlClass{mc-red}{#1}', '\\purple': '\\htmlClass{mc-purple}{#1}',
  '\\orange': '\\htmlClass{mc-orange}{#1}', '\\muted': '\\htmlClass{mc-muted}{#1}', '\\acc': '\\htmlClass{mc-acc}{#1}',
  '\\hl': '\\htmlClass{mc-hl}{#1}', '\\bx': '\\htmlClass{mc-box}{#1}',
  '\\R': '\\mathbb{R}', '\\N': '\\mathbb{N}', '\\Z': '\\mathbb{Z}', '\\Q': '\\mathbb{Q}',
};
const texCache = new Map();
function tex(src, display = false) {
  const key = (display ? 'D' : 'I') + src;
  if (texCache.has(key)) return texCache.get(key);
  let out;
  if (window.katex) {
    try {
      out = window.katex.renderToString(String(src), { displayMode: display, throwOnError: false, trust: c => c.command === '\\htmlClass', strict: 'ignore', output: 'html', macros: { ...MACROS }, errorColor: 'var(--bad)' });
    } catch (e) { out = `<span class="tex-err">${esc(src)}</span>`; }
  } else out = `<span class="tex-fallback">${esc(src)}</span>`;
  texCache.set(key, out);
  return out;
}

// arrowheads (SVG markers) are switched on only once their line has drawn
function headOn(path, on, url) { const want = on ? url : ''; if (path.__mk !== want) { path.__mk = want; if (on) path.setAttribute('marker-end', url); else path.removeAttribute('marker-end'); } }

// ---------- rich text ----------
// **accent**  ==highlighter==  __underline__  `code`  $inline math$  $$display math$$  \( math \)
const MATH_RE = /\$\$([\s\S]+?)\$\$|\\\(([\s\S]+?)\\\)|\$(?=\S)((?:\\\$|[^$\n])+?)(?<=[^\s\\])\$(?!\d)/g;
function markup(s) {
  return esc(s)
    .replace(/`([^`]+)`/g, '<code class="ic">$1</code>')
    .replace(/\*\*(.+?)\*\*/g, '<span class="acc">$1</span>')
    .replace(/==(.+?)==/g, '<span class="mark">$1</span>')
    .replace(/__(.+?)__/g, '<span class="ul">$1</span>')
    .replace(/\r?\n/g, '<br>');   // a newline in a text field is a line break
}
function rich(s) {
  s = String(s ?? '');
  if (!s.includes('$') && !s.includes('\\(')) return markup(s);
  let out = '', last = 0;
  s.replace(MATH_RE, (m, dd, pp, d, off) => {
    out += markup(s.slice(last, off));
    out += dd != null ? `<span class="mblock">${tex(dd, true)}</span>` : tex(pp ?? d, false);
    last = off + m.length;
    return m;
  });
  return out + markup(s.slice(last));
}
// split rich text into word spans; math and **multi word** groups stay together
function wordSpans(parent, s) {
  const out = [], maths = [];
  const prot = String(s ?? '').replace(MATH_RE, m => { maths.push(m); return '\u0000' + (maths.length - 1) + '\u0000'; });
  const re = /\*\*.+?\*\*|==.+?==|[^\s=*]+(?:[=*](?![=*])[^\s=*]*)*|\S+/g, toks = [], glue = [];
  const brk = []; let end = 0;
  let m; while ((m = re.exec(prot))) { glue.push(m.index > 0 && !/\s/.test(prot[m.index - 1])); brk.push(/\n/.test(prot.slice(end, m.index))); end = m.index + m[0].length; toks.push(m[0]); }
  toks.forEach((tok, i) => {
    const raw = tok.replace(/\u0000(\d+)\u0000/g, (_, k) => maths[+k]);
    let cls = 'w', inner = raw;
    if (/^==.+==$/.test(raw)) { cls += ' hl'; inner = raw.slice(2, -2); }
    out.push(h('span', cls, parent, rich(inner)));
    if (i < toks.length - 1 && brk[i + 1]) parent.appendChild(document.createElement('br'));
    else if (i < toks.length - 1 && !glue[i + 1]) parent.appendChild(document.createTextNode(' '));
  });
  return out;
}

// ---------- code highlighting ----------
const KW = {
  ocaml: 'let rec in match with fun function if then else begin end type of module struct sig open val mutable and or not when as true false ref unit int bool string list option failwith raise try exception',
  java: 'public private protected static final class interface extends implements new return if else for while do switch case break continue void int long double float boolean char byte short this super null true false import package throws throw try catch finally abstract enum var String',
  python: 'def return if elif else for while in not and or is None True False class import from as with try except finally raise lambda yield pass break continue global nonlocal self print',
  js: 'function return if else for while do const let var new class extends this null undefined true false import export from async await of in typeof instanceof switch case break continue try catch throw',
  c: 'int long char float double void return if else for while do struct typedef sizeof static const unsigned signed include define NULL switch case break continue',
};
KW.javascript = KW.ts = KW.typescript = KW.js; KW.cpp = KW['c++'] = KW.c + ' class public private new delete template typename auto bool true false nullptr std';
KW.ml = KW.ocaml; KW.py = KW.python;
function hiCode(line, lang) {
  lang = String(lang || '').toLowerCase();
  const kws = new Set((KW[lang] || KW.js + ' ' + KW.python).split(' '));
  const com = lang === 'python' || lang === 'py' ? /#.*$/ : (lang === 'ocaml' || lang === 'ml') ? /\(\*.*?(\*\)|$)/ : /\/\/.*$|\/\*.*?(\*\/|$)/;
  const re = new RegExp(`(${com.source})|("(?:\\\\.|[^"\\\\])*"|'(?:\\\\.|[^'\\\\]){0,2}')|(\\b\\d+(?:\\.\\d+)?\\b)|([A-Za-z_][A-Za-z0-9_']*)(\\s*\\()?`, 'g');
  let out = '', last = 0, m;
  while ((m = re.exec(line))) {
    out += esc(line.slice(last, m.index));
    if (m[1]) out += `<span class="sy-com">${esc(m[0])}</span>`;
    else if (m[3]) out += `<span class="sy-str">${esc(m[0])}</span>`;
    else if (m[4]) out += `<span class="sy-num">${esc(m[0])}</span>`;
    else if (m[5]) {
      const w = m[5];
      if (kws.has(w)) out += `<span class="sy-kw">${esc(w)}</span>`;
      else if (/^[A-Z]/.test(w)) out += `<span class="sy-ty">${esc(w)}</span>`;
      else if (m[6]) out += `<span class="sy-fn">${esc(w)}</span>`;
      else out += esc(w);
      if (m[6]) out += esc(m[6]);
    } else out += esc(m[0]);
    last = m.index + m[0].length;
    if (m[0].length === 0) re.lastIndex++;
  }
  return out + esc(line.slice(last));
}

// ---------- timing ----------
// Local reveal times for n items. Priority: item.at (secs) > item.cue (word in narration) > phrase beats > even spread.
function cueAt(sc, x, fallback) {
  if (typeof x === 'number') return x;
  if (typeof x === 'string' && sc.cues && sc.cues[x] != null) return sc.cues[x];
  return fallback;
}
function revealTimes(items, sc, opts = {}) {
  const n = items.length, dur = sc.dur;
  const lead = opts.lead ?? 0.45, endFrac = opts.endFrac ?? 0.72;
  const beats = (sc.phrases || []).map(p => p.start);
  let base;
  if (n === 0) return [];
  if (!opts.even && beats.length >= n + 1 && beats.length <= n + 2) base = beats.slice(beats.length - n);
  else if (!opts.even && beats.length === n) base = beats.slice();
  else {
    const a = lead, b = Math.max(a + 0.2, dur * endFrac);
    base = items.map((_, i) => n === 1 ? a : a + (b - a) * i / (n - 1));
  }
  const out = items.map((it, i) => {
    if (it && typeof it === 'object') {
      if (typeof it.at === 'number') return it.at;
      if (it.cue && sc.cues && sc.cues[it.cue] != null) return sc.cues[it.cue];
    }
    return Math.max(opts.min ?? lead, base[i] ?? base[base.length - 1]);
  });
  // un-cued items between two pinned ones are spread evenly between them; otherwise kept in order
  const pin = items.map(it => !!(it && typeof it === 'object' && (typeof it.at === 'number' || (it.cue && sc.cues && sc.cues[it.cue] != null))));
  for (let i = 0; i < n; i++) {
    if (pin[i]) continue;
    let a = i - 1; while (a >= 0 && !pin[a]) a--;
    let b = i + 1; while (b < n && !pin[b]) b++;
    if (a >= 0 && b < n && out[b] > out[a]) out[i] = out[a] + (out[b] - out[a]) * (i - a) / (b - a);
  }
  for (let i = 1; i < n; i++) if (!pin[i] && out[i] < out[i - 1]) out[i] = out[i - 1] + 0.25;
  return out;
}
// index of the last time <= lt (-1 if none); uses step() so changes are recorded
function curIndex(times, lt) { let k = -1; for (let i = 0; i < times.length; i++) if (step(lt, times[i])) k = i; return k; }

// ---------- shared pieces ----------
// BUILD = the ctx of the scene being built (set by build() in 90-engine.js). BUILD.cont is true when the previous scene
// shows the same visual type with the same heading/question/code: the shared parts are then drawn settled from the
// first frame, so the cross-fade between the two scenes only moves the body (the heading stays put).
let BUILD = null;
const contIn = () => !!(BUILD && BUILD.cont);
// header: kicker + heading. Returns an updater.
function header(root, v, cls = '') {
  if (!v.heading && !v.kicker) return () => { };
  const box = h('div', 'hdr ' + cls, root);
  const k = v.kicker ? h('div', 'kicker', box, rich(v.kicker)) : null;
  const hd = v.heading ? h('h2', 'heading', box, rich(v.heading)) : null;
  if (contIn()) return () => { if (k) inUp(k, 1); if (hd) inUp(hd, 1); };
  return lt => {
    if (k) inUp(k, E.outCubic(P(lt, 0, .45)), 14);
    if (hd) inUp(hd, E.outCubic(P(lt, .06, .5)), 20);
  };
}
// Progressive lists (bullets, recap, compare, table rows, cards, checklist): an item not revealed yet is shown as a
// faint placeholder (GHOST opacity) from the scene's start, so the frame shows the whole structure instead of a heading
// over empty space; on its cue it brightens and settles. "ghost": false (visual or video) restores fully hidden items.
const GHOST = .16;
function ghostOf(v) { const g = v.ghost ?? SPEC.ghost; return g === false ? 0 : typeof g === 'number' ? clamp(g, 0, .6) : GHOST; }
function ghostUp(el, lt, t0, i, g, dist = 14, dir = 'y') {
  const p = E.outCubic(P(lt, t0, .45));
  if (!g) { (dir === 'x' ? inLeft : inUp)(el, p, dist); return; }
  const base = g * E.outCubic(P(lt, Math.min(t0, .15 + i * .05), .5));
  setOp(el, Math.max(base, lerp(g, 1, p) * (p > 0 ? 1 : 0)));
  const off = (1 - p) * dist * .35;
  setTf(el, p >= 1 || p <= 0 ? 'none' : (dir === 'x' ? `translateX(calc(var(--u) * ${(-off).toFixed(2)}))` : `translateY(calc(var(--u) * ${off.toFixed(2)}))`));
}
// Grow pass for visuals whose content is much smaller than the frame (short code, small traces/tables): scale the
// scene's unit up (at most maxK) while the measured parts stay inside the scene box. Runs after the shrink pass.
function growFit(inner, parts, maxK = 1.5) {
  if (inner.classList.contains('fitted') || maxK <= 1) return 1;
  const kids = [...inner.children];
  const R = inner.getBoundingClientRect();
  const ok = () => {
    for (const e of parts) { const r = e.getBoundingClientRect(); if (r.right > R.right + 1 || r.left < R.left - 1 || r.bottom > R.bottom + 1 || r.top < R.top - 1) return false; }
    let t0 = 1e9, b0 = -1e9;
    for (const c of kids) { const r = c.getBoundingClientRect(); if (!r.width && !r.height) continue; t0 = Math.min(t0, r.top); b0 = Math.max(b0, r.bottom); }
    if (b0 - t0 > R.height + 1.5) return false;
    for (const e of inner.querySelectorAll('.fitbox')) if (e.scrollHeight > e.clientHeight + 1.5 || e.scrollWidth > e.clientWidth + 1.5) return false;
    for (const c of kids) if (c.scrollWidth > c.clientWidth + 2 && getComputedStyle(c).overflowX === 'visible') return false;
    return true;
  };
  // headings keep their normal size so titles match across scenes; only the content grows
  const set = k => kids.forEach(c => { if (!c.classList.contains('hdr')) c.style.setProperty('--u', (UNIT * k) + 'px'); });
  set(maxK); if (ok()) return maxK;
  let lo = 1, hi = maxK;
  for (let i = 0; i < 7; i++) { const m = (lo + hi) / 2; set(m); if (ok()) lo = m; else hi = m; }
  set(lo);
  return lo;
}
function footnote(root, v) {
  if (!v.source && !v.credit) return;
  h('div', 'footnote', root, esc(v.source ? 'Source: ' + v.source : v.credit));
}
// layout-stable swapping text: all variants occupy the same grid cell; only one is visible
function swapText(parent, variants, cls = '') {
  const box = h('span', 'swap ' + cls, parent);
  const els = variants.map(s => h('span', 'swap-v', box, s));
  let cur = -2;
  return k => { if (k === cur) return; cur = k; els.forEach((e, i) => e.classList.toggle('on', i === k)); };
}
// rect of el relative to ref, in unscaled px
// Ink box: union of the element and its visible descendants (KaTeX fractions/limits overflow their parent box).
function inkRect(el, ref) {
  const b = ref.getBoundingClientRect(); let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
  const add = r => { if (r.width < .5 || r.height < .5) return; x0 = Math.min(x0, r.left); y0 = Math.min(y0, r.top); x1 = Math.max(x1, r.right); y1 = Math.max(y1, r.bottom); };
  const kx = el.querySelectorAll ? el.querySelectorAll('.katex-html *:not(.strut):not(.pstrut):not(.vlist-s):not(.vlist-r):not(.vlist-t):not(.vlist)') : [];
  // KaTeX draws \sqrt, wide accents and stretchy arrows as 400em-wide SVGs clipped by an overflow:hidden parent
  // (.hide-tail): measure those through their clipping box, or boxes/braces run off the frame
  const clipped = e => { const c = e.closest('.hide-tail, .svg-align, .stretchy'); if (!c || c === e) return e.getBoundingClientRect(); const r = e.getBoundingClientRect(), q = c.getBoundingClientRect(); const l = Math.max(r.left, q.left), rt = Math.min(r.right, q.right); return { left: l, right: Math.max(l, rt), top: r.top, bottom: r.bottom, width: Math.max(0, rt - l), height: r.height }; };
  if (kx.length) kx.forEach(e => { if (!e.children.length || e.tagName === 'svg' || e.classList.contains('mord')) add(e.tagName === 'svg' || e.tagName === 'path' ? clipped(e) : e.getBoundingClientRect()); });
  if (x1 < x0) add(el.getBoundingClientRect());
  if (x1 < x0) return relRect(el, ref);
  return { x: x0 - b.left, y: y0 - b.top, w: x1 - x0, h: y1 - y0, cx: (x0 + x1) / 2 - b.left, cy: (y0 + y1) / 2 - b.top };
}
function relRect(el, ref) {
  const a = el.getBoundingClientRect(), b = ref.getBoundingClientRect();
  return { x: a.left - b.left, y: a.top - b.top, w: a.width, h: a.height, cx: a.left - b.left + a.width / 2, cy: a.top - b.top + a.height / 2 };
}
