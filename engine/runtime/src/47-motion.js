// ---------- motion: a small, deterministic animation vocabulary in the manim tradition (prefix mo) ----------
// Everything here is a pure function of time (scene-local lt or the video's global time): no timers, no CSS transitions,
// no Date, no Math.random. Seeking any frame gives the same pixels. Research notes: docs/research/3b1b-motion.md.
//
//  rate functions   moRate.smooth (manimgl: 10t³−15t⁴+6t⁵), thereBack, thereBackPause, rushInto, rushFrom, doubleSmooth,
//                   lingering, wiggle, moSquish(f, a, b) — all take t in [0, 1]
//  lag              moLag(alpha, i, n, lagRatio) — manim's sub-alpha of item i (start = i·lag, length 1, total (n−1)·lag + 1)
//  timeline         moTimeline(): .add(key, t0, dur, ease) .play([...]) .lagged([...], lag) .succession([...]) .wait(d) .settle()
//                   .p(key, t) eased progress, .active(t)
//  create / write   moCreate(svg, alpha, opts) DrawBorderThenFill over every shape of an SVG (stroke along its length, then
//                   fill); moWriteEl(el) splits HTML text into glyph spans and returns a setter: written left to right
//                   with a lagged outline-then-fill (KaTeX glyphs included)
//  text transform   moTextMorph(el) → set(str, prevStr, p): matching tokens slide to their new place, numbers roll to
//                   their new value, unmatched tokens fade out / are written on (TransformMatchingTex in spirit)
//  emphasis (SVG)   moCircumscribe, moFlash, moFocusOn, moPassingFlash(pathD, p), moIndicate(p) → {k, mix}
//  camera           moCam(box) / moCamLerp / moViewBox: a 2D camera as an SVG viewBox (vector, so text stays crisp)
//  colour           moMix(a, b, p): CSS color-mix of two theme colours (continuous colour tweens on var() colours)

const moSmooth = t => { t = clamp(t); const s = 1 - t; return t * t * t * (10 * s * s + 5 * s * t + t * t); };
const moRate = {
  linear: t => clamp(t),
  smooth: moSmooth,
  thereBack: t => { t = clamp(t); return t < .5 ? moSmooth(2 * t) : moSmooth(2 * (1 - t)); },
  thereBackPause: (t, pr = 1 / 3) => { t = clamp(t); const a = (1 - pr) / 2; return t < a ? moSmooth(t / a) : t < 1 - a ? 1 : moSmooth((1 - t) / a); },
  rushInto: t => 2 * moSmooth(.5 * clamp(t)),
  rushFrom: t => 2 * moSmooth(.5 * (clamp(t) + 1)) - 1,
  doubleSmooth: t => { t = clamp(t); return t < .5 ? .5 * moSmooth(2 * t) : .5 * (1 + moSmooth(2 * t - 1)); },
  lingering: t => clamp(t / .8),
  wiggle: (t, n = 2) => { t = clamp(t); return moRate.thereBack(t) * Math.sin(n * Math.PI * t); },
};
const moEase = e => typeof e === 'function' ? e : (moRate[e] || moSmooth);
const moSquish = (f, a, b) => t => t <= a ? f(0) : t >= b ? f(1) : f((t - a) / (b - a));
// manim's lag: item i of n starts at i·lag (in units of one item's run), so the whole group runs (n−1)·lag + 1
function moLag(a, i, n, L) { if (n <= 1) return clamp(a); const full = (n - 1) * L + 1; return clamp(a * full - i * L); }
// manim's Write defaults as a function of how many pieces there are
const moWriteLag = n => Math.min(4 / (n + 1), .2);

// ---------- timeline ----------
// A list of timed animations; a visual builds it once from its steps + narration cues and samples it every frame.
function moTimeline(o = {}) {
  const A = [], overlap = o.overlap ?? .12, settle = o.settle ?? .35;
  let cur = o.start ?? 0;
  const T = {
    anims: A,
    add(key, t0, dur, ease = 'smooth', extra = {}) { const a = { key, t0, dur: Math.max(1e-3, dur), ease: moEase(ease), ...extra }; A.push(a); cur = Math.max(cur, t0 + a.dur); return T; },
    // a group that starts together (slightly overlapping whatever ran before, so motion flows instead of stop-start)
    play(items, g = {}) { const t0 = g.t0 ?? Math.max(0, cur - overlap); let end = t0; asArr(items).forEach(it => { const d = it.dur ?? g.dur ?? 1; T.add(it.key, t0 + (it.delay || 0), d, it.ease ?? g.ease); end = Math.max(end, t0 + (it.delay || 0) + d); }); cur = end; return T; },
    // LaggedStart: each item starts lag·dur after the previous one
    lagged(items, lag = .05, g = {}) { const t0 = g.t0 ?? Math.max(0, cur - overlap), d = g.dur ?? 1; items = asArr(items); items.forEach((it, i) => T.add(it.key ?? it, t0 + i * lag * d, it.dur ?? d, it.ease ?? g.ease)); cur = t0 + ((items.length - 1) * lag + 1) * d; return T; },
    succession(items, g = {}) { asArr(items).forEach(it => { const t0 = Math.max(0, cur - (g.overlap ?? overlap)); T.add(it.key, t0, it.dur ?? g.dur ?? 1, it.ease ?? g.ease); }); return T; },
    wait(d = 1) { cur += d; return T; },
    settle(big = 1) { cur += settle * big; return T; },   // a hold after a big motion so the eye can land
    end: () => cur,
    p(key, t) { let r = 0; for (const a of A) if (a.key === key && t >= a.t0) r = a.ease(P(t, a.t0, a.dur)); return r; },
    raw(key, t) { let r = 0; for (const a of A) if (a.key === key && t >= a.t0) r = P(t, a.t0, a.dur); return r; },
    active(t) { return A.some(a => t >= a.t0 && t < a.t0 + a.dur); },
  };
  return T;
}

// ---------- colour ----------
function moMix(a, b, p) {
  p = clamp(p); if (p <= .001) return a; if (p >= .999) return b; if (a === b) return a;
  return `color-mix(in srgb, ${b} ${(p * 100).toFixed(1)}%, ${a})`;
}

// ---------- Create (DrawBorderThenFill) over a drawn SVG ----------
// alpha 0..1 over the whole group; items are ordered by distance from an origin (axes and grids sweep out from it)
// and lagged; each shape draws its outline along its length during the first half of its run, then its fill fades in.
const MO_SHAPES = 'line,path,rect,circle,ellipse,polyline,polygon,text';
function moCreate(svg, alpha, o = {}) {
  if (alpha >= 1) return;
  const els = [...svg.querySelectorAll(MO_SHAPES)].filter(e => !e.closest('defs,clipPath,mask'));
  if (!els.length) return;
  const ox = o.ox ?? MS_DW / 2, oy = o.oy ?? MS_DH / 2, n = els.length;
  // a radial wave from the origin: each shape starts when the wave front reaches it. Its start is a continuous
  // function of its own distance (not its rank), so shapes that breathe or appear mid-intro never reorder the others.
  const D = Math.max(...[[0, 0], [MS_DW, 0], [0, MS_DH], [MS_DW, MS_DH]].map(([x, y]) => Math.hypot(x - ox, y - oy))) || 1;
  const w = o.span ?? .4, L = o.lag ?? Math.min(.2, 6 / (n + 1));
  svg.__moq = new Array(n);   // per-shape draw-on progress (read by tests)
  els.forEach((e, i) => {
    let q;
    if (o.order === 'doc') q = moLag(alpha, i, n, L);
    else { let d = 0; try { const b = e.getBBox(); d = Math.hypot(b.x + b.width / 2 - ox, b.y + b.height / 2 - oy); } catch (er) { } q = clamp((alpha - clamp(d / D) * (1 - w)) / w); }
    svg.__moq[i] = q;
    if (q >= 1) return;
    if (q <= 0) { e.style.opacity = 0; return; }
    if (e.tagName === 'text') {   // Write: outline glyphs first, then fill
      const fo = clamp(2 * q - 1);
      e.style.stroke = e.style.fill; e.style.strokeWidth = '1.1'; e.style.strokeOpacity = String(+(1 - fo).toFixed(3));
      e.style.fillOpacity = String(+fo.toFixed(3)); e.style.opacity = String(+(Math.min(1, q * 4) * (+e.style.opacity || 1)).toFixed(3));
      return;
    }
    const sq = moSmooth(clamp(2 * q)), fq = clamp(2 * q - 1);
    const dashed = /stroke-dasharray/.test(e.getAttribute('style') || '');
    if (!dashed) { e.setAttribute('pathLength', '1'); e.style.strokeDasharray = `${sq.toFixed(4)} 1.01`; e.style.strokeDashoffset = '0'; }
    else e.style.opacity = String(+((+e.style.opacity || 1) * sq).toFixed(3));
    const fo0 = parseFloat(e.style.fillOpacity); if (Number.isFinite(fo0)) e.style.fillOpacity = String(+(fo0 * fq).toFixed(3));
    else if (e.style.fill && e.style.fill !== 'none') e.style.fillOpacity = String(+fq.toFixed(3));
  });
}
// Draw a single SVG path/shape string partially: the stroke runs along the path (ShowCreation / Create)
const moDash = p => `;stroke-dasharray:${clamp(p).toFixed(4)} 1.01`;

// ---------- Write for HTML text (titles, readouts, KaTeX) ----------
// Splits every text node into per-glyph spans once; the setter writes them left to right with manim's Write lag.
function moGlyphs(el) {
  if (el.__glyphs) return el.__glyphs;
  const out = [], walk = n => {
    if (n.nodeType === 3) {
      const s = n.nodeValue; if (!s.trim()) return;
      const frag = document.createDocumentFragment();
      for (const ch of s) { if (/\s/.test(ch)) { frag.appendChild(document.createTextNode(ch)); continue; } const sp = document.createElement('span'); sp.className = 'mo-g'; sp.textContent = ch; frag.appendChild(sp); out.push(sp); }
      n.parentNode.replaceChild(frag, n); return;
    }
    if (n.nodeType === 1) { if (n.tagName === 'svg' || n.classList.contains('katex-mathml')) { if (n.tagName === 'svg') out.push(n); return; } [...n.childNodes].forEach(walk); }
  };
  [...el.childNodes].forEach(walk);
  el.__glyphs = out; return out;
}
function moWriteGlyph(g, q) {
  if (q >= 1) { if (g.__w !== 1) { g.__w = 1; g.style.opacity = ''; g.style.webkitTextStroke = ''; g.style.webkitTextFillColor = ''; } return; }
  g.__w = q;
  if (q <= 0) { g.style.opacity = '0'; g.style.webkitTextStroke = ''; g.style.webkitTextFillColor = ''; return; }
  const fo = clamp(2 * q - 1);
  g.style.opacity = String(+Math.min(1, q * 3).toFixed(3));
  if (g.tagName === 'svg') return;
  g.style.webkitTextStroke = `${(.045 * (1 - fo)).toFixed(4)}em currentColor`;
  g.style.webkitTextFillColor = fo >= 1 ? '' : `color-mix(in srgb, currentColor ${(fo * 100).toFixed(1)}%, transparent)`;
}
function moWriteEl(el) {
  const gl = moGlyphs(el);
  return a => { const n = gl.length, L = moWriteLag(n); gl.forEach((g, i) => moWriteGlyph(g, moLag(a, i, n, L))); };
}

// ---------- TransformMatchingTex for HTML text lines ----------
// Tokens shared by the old and the new line slide from their old place to their new one; a number that changed in the
// same slot rolls to its new value; tokens only in the old line fade out lifting slightly; new tokens are written on.
const MO_TOK = /\*\*.+?\*\*|\$\$[\s\S]+?\$\$|\$[^$\n]+\$|\n|[^\s]+/g;
const moNumRe = /^([^\d−-]*)([−-]?\d+(?:\.\d+)?)([^\d]*)$/;
// tokens with the whitespace that preceded each (readouts use runs of spaces as columns)
function moToks(s) { s = String(s ?? ''); const out = []; let last = 0, m; MO_TOK.lastIndex = 0; while ((m = MO_TOK.exec(s))) { out.push({ t: m[0], sep: s.slice(last, m.index).replace(/\n/g, '') }); last = m.index + m[0].length; } return out; }
function moLCS(a, b) {
  const n = a.length, m = b.length, L = Array.from({ length: n + 1 }, () => new Int16Array(m + 1));
  for (let i = n - 1; i >= 0; i--) for (let j = m - 1; j >= 0; j--) L[i][j] = a[i] === b[j] ? L[i + 1][j + 1] + 1 : Math.max(L[i + 1][j], L[i][j + 1]);
  const pairs = []; let i = 0, j = 0;
  while (i < n && j < m) { if (a[i] === b[j]) { pairs.push([i, j]); i++; j++; } else if (L[i + 1][j] >= L[i][j + 1]) i++; else j++; }
  return pairs;
}
// Garble-free rules (no two different strings are ever legible on top of each other):
//   * old words that leave fade out first (fully gone by p = MO_OUT);
//   * a kept word slides only along a path that crosses nothing still visible: if its path crosses an old word it waits
//     until that word has faded; if it would cross another kept word it is re-written in place instead (old copy fades,
//     new copy is written) — the same for a number that moves;
//   * a new word is written on only once its spot is clear (every old word on it faded, every slide across it passed);
//   * a number that stays in its slot rolls digit by digit in place: each changed digit scrolls up inside its own
//     clipped column (old digit out the top, new digit in from below), high digits first.
const MO_OUT = .3, MO_SLIDE = .55;
function moDigits(a, b) {   // same shape (sign, integer and decimal lengths): column pairs, else null
  const sh = x => x.replace(/\d/g, '0');
  return a.length === b.length && sh(a) === sh(b) ? [...b].map((c, k) => [a[k], c]) : null;
}
function moTextMorph(el, fmt = s => rich(s)) {
  let key = null, plan = null;
  const ovl = (a, b) => { const w = Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x), h = Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y); return w > 1 && h > 1 ? w * h / Math.max(1, Math.min(a.w * a.h, b.w * b.h)) : 0; };
  const build = (str, prev) => {
    const NT = moToks(str), OT = moToks(prev), nt = NT.map(x => x.t), ot = OT.map(x => x.t), pairs = moLCS(ot, nt);
    const role = nt.map(() => ({ k: 'new' })), orole = ot.map(() => ({ k: 'old' }));
    pairs.forEach(([i, j]) => { role[j] = { k: 'keep', o: i }; orole[i] = { k: 'kept' }; });
    // gaps between matched pairs: numbers in the same slot roll
    const anchors = [[-1, -1], ...pairs, [ot.length, nt.length]];
    for (let q = 0; q + 1 < anchors.length; q++) {
      const [i0, j0] = anchors[q], [i1, j1] = anchors[q + 1];
      for (let d = 1; i0 + d < i1 && j0 + d < j1; d++) {
        const a = moNumRe.exec(ot[i0 + d]), b = moNumRe.exec(nt[j0 + d]);
        // only plain quantities roll (30° → 60°, 1.852 → 1.369); π/6 → π/3 or x₁ → x₂ are different symbols, not values
        const plain = m => m && /^[(\[=]*$/.test(m[1]) && /^[)\]°%,:;]*$/.test(m[3]);
        if (plain(a) && plain(b) && a[1] === b[1] && a[3] === b[3] && !/\$/.test(nt[j0 + d])) {
          const cols = moDigits(a[2], b[2]);
          if (cols) { role[j0 + d] = { k: 'roll', o: i0 + d, cols, pre: b[1] || '', suf: b[3] || '' }; orole[i0 + d] = { k: 'kept' }; }
        }
      }
    }
    const rollHtml = r => esc(r.pre) + r.cols.map(([x, y], c) => x === y ? esc(y) : `<span class="mo-dig" data-c="${c}"><span class="mo-d1">${esc(y)}</span><span class="mo-d0">${esc(x)}</span></span>`).join('') + esc(r.suf);
    const tokHtml = (t, i, cls, r) => t === '\n' ? '<br>' : `<span class="mo-t ${cls}" data-i="${i}">${r && r.k === 'roll' ? rollHtml(r) : fmt(t)}</span>`;
    const join = (toks, cls, roles) => toks.map((x, i) => (i && x.t !== '\n' ? esc(x.sep) : '') + tokHtml(x.t, i, cls, roles && roles[i])).join('');
    el.innerHTML = fmt(prev); const oH = el.getBoundingClientRect().height;   // the old text's natural box (deterministic)
    el.innerHTML = `<span class="mo-now">${join(NT, 'n', role)}</span><span class="mo-old" aria-hidden="true">${join(OT, 'o')}</span>`;
    const now = [...el.querySelectorAll('.mo-now > .mo-t')], old = [...el.querySelectorAll('.mo-old > .mo-t')];
    const ref = el.getBoundingClientRect(), sc = el.offsetWidth ? ref.width / el.offsetWidth || 1 : 1;
    const box = e => { const r = e.getBoundingClientRect(); return { x: (r.left - ref.left) / sc, y: (r.top - ref.top) / sc, w: r.width / sc, h: r.height / sc }; };
    // boxes by token index (a line break is a token without a span, so element order != token order)
    const rn = [], ro = []; now.forEach(e => { rn[+e.dataset.i] = box(e); }); old.forEach(e => { ro[+e.dataset.i] = box(e); });
    const nowEl = [], oldEl = []; now.forEach(e => { nowEl[+e.dataset.i] = e; }); old.forEach(e => { oldEl[+e.dataset.i] = e; });
    const U = Array.from({ length: 33 }, (_, k) => k / 32);
    const isMover = j => (role[j].k === 'keep' || role[j].k === 'roll') && ro[role[j].o] && rn[j];
    const at = (j, u) => { const a = ro[role[j].o], b = rn[j], e = moSmooth(u); return { x: lerp(a.x, b.x, e), y: lerp(a.y, b.y, e), w: Math.max(a.w, b.w), h: Math.max(a.h, b.h) }; };
    const dist = j => { const a = ro[role[j].o], b = rn[j]; return Math.abs(a.x - b.x) + Math.abs(a.y - b.y); };
    const unkeep = j => { const i = role[j].o; if (role[j].k === 'roll') { const e = nowEl[j]; e.innerHTML = fmt(nt[j]); } role[j] = { k: 'new' }; orole[i] = { k: 'old' }; };
    // 1. kept words whose slides would cross (each other, or a kept word that stays) are re-written: the longest slide first
    let movers = nt.map((_, j) => j).filter(isMover).sort((a, b) => dist(b) - dist(a));
    for (const j of movers) {
      if (!isMover(j) || dist(j) < .5) continue;
      const hit = nt.some((_, m) => m !== j && isMover(m) && U.some(u => ovl(at(j, u), at(m, u)) > .04));
      if (hit) unkeep(j);
    }
    // 2. the slides wait for the old words on any slide's path to fade (all slides keep one clock, so they never catch up
    //    with each other)
    const gone = () => ot.map((_, i) => i).filter(i => orole[i].k === 'old' && ro[i]);
    const wait = nt.some((_, j) => isMover(j) && dist(j) >= .5 && gone().some(i => U.some(u => ovl(at(j, u), ro[i]) > .02))) ? MO_OUT : 0;
    const s0 = nt.map(() => wait);
    // 3. new words are written once their spot is clear
    const fresh = role.map((r, j) => r.k === 'new' && nt[j] !== '\n' && rn[j] ? j : -1).filter(j => j >= 0), ws = [], wd = [];
    // the new words are written left to right like a hand writing the line (a sweep over ~0.4 of the transition)
    const nch = fresh.reduce((a, j) => a + nt[j].length, 0) || 1; let before = 0;
    fresh.forEach((j, q) => {
      const sweep = .4 * before / nch; before += nt[j].length; void q;
      let clear = 0;
      for (const i of gone()) if (ovl(rn[j], ro[i]) > .01) clear = Math.max(clear, MO_OUT + .02);
      nt.forEach((_, m) => { if (!isMover(m) || dist(m) < .5) return; for (let k = U.length - 1; k >= 0; k--) if (ovl(at(m, U[k]), rn[j]) > .01) { clear = Math.max(clear, s0[m] + U[Math.min(U.length - 1, k + 1)] * MO_SLIDE + .02); break; } });
      ws[j] = Math.min(.82, Math.max(MO_OUT * .8 + sweep, clear)); wd[j] = clamp(.97 - ws[j], .15, .3);
    });
    now.forEach(e => { if (role[+e.dataset.i].k === 'new') e.__w = moWriteEl(e); });
    // a line count change must not resize the box (and the diagram beside it) in one frame: its height is tweened
    const dh = oH - ref.height / sc;
    return { nt, ot, role, orole, now, old, rn, ro, s0, ws, wd, H: ref.height / sc, dh: Math.abs(dh) > .5 ? dh : 0 };
  };
  // open: a box that appears mid-scene grows open instead of taking its full height at once (off for the opening)
  const set = (str, prev, p, open = false) => {
    str = String(str ?? ''); prev = String(prev ?? '');
    // the DOM is rebuilt whenever the mode changes, so a frame never depends on which frames were drawn before it
    const plain = str === prev || p >= 1 || !prev;
    if (plain) {
      const wr = !prev && str && p < 1, mk = (wr ? 'w\u0002' : 'p\u0002') + str;
      if (key !== mk) { key = mk; plan = null; el.removeAttribute('style'); el.innerHTML = fmt(str); el.__glyphs = null; if (wr) { el.__nh = el.getBoundingClientRect().height; el.__wr = moWriteEl(el); } }
      if (wr) {
        // a box that appears mid-scene grows open (its neighbours ease aside) while its text is written
        if (open) { el.style.boxSizing = 'border-box'; el.style.height = (el.__nh * moSmooth(clamp(p / .5))).toFixed(2) + 'px'; }
        else if (el.getAttribute('style')) el.removeAttribute('style');
        el.__wr(p);
      }
      return;
    }
    const k = prev + '\u0001' + str;
    if (key !== k) { key = k; el.removeAttribute('style'); plan = build(str, prev); }
    const fo = moSmooth(clamp(p / MO_OUT));
    if (plan.dh) { el.style.boxSizing = 'border-box'; el.style.height = (plan.H + plan.dh * (1 - moSmooth(clamp(p / .85)))).toFixed(2) + 'px'; }
    plan.now.forEach(t => {
      const j = +t.dataset.i, r = plan.role[j];
      if (r.k === 'keep' || r.k === 'roll') {
        const a = plan.ro[r.o], b = plan.rn[j];
        if (a && b) {
          const e = moSmooth(clamp((p - (plan.s0[j] || 0)) / MO_SLIDE)), dx = (a.x - b.x) * (1 - e), dy = (a.y - b.y) * (1 - e);
          t.style.transform = Math.abs(dx) + Math.abs(dy) > .05 ? `translate(${dx.toFixed(2)}px,${dy.toFixed(2)}px)` : '';
        }
        if (r.k === 'roll') t.querySelectorAll('.mo-dig').forEach(d => {
          const q = moSmooth(clamp((p - .06 - (+d.dataset.c) * .05) / .5));
          d.children[0].style.transform = `translateY(${((1 - q) * 100).toFixed(2)}%)`; d.children[1].style.transform = `translateY(${(-q * 100).toFixed(2)}%)`;
        });
      } else if (t.__w) t.__w(clamp((p - plan.ws[j]) / plan.wd[j]));
    });
    plan.old.forEach(t => {
      if (plan.orole[+t.dataset.i].k === 'kept') { t.style.opacity = '0'; return; }
      t.style.opacity = String(+(1 - fo).toFixed(3)); t.style.transform = `translateY(${(-.1 * fo).toFixed(3)}em)`;
    });
  };
  set.reset = () => { key = null; plan = null; el.__wr = null; el.removeAttribute('style'); };
  return set;
}

// ---------- emphasis (SVG strings, drawn in the diagram's units) ----------
// Indicate: scale 1.2 and tint toward the highlight, there and back
const moIndicate = (p, k = 1.2) => { const q = moRate.thereBack(p); return { k: 1 + (k - 1) * q, mix: q }; };
// Circumscribe: an outline drawn around a box as a passing stroke (ShowPassingFlash, time_width 0.3), then gone
function moCircumscribe(f, p, c = 'var(--ms-hot)', w = 3.2, round = false, buff = 14) {
  if (!f || p <= 0 || p >= 1) return '';
  const tw = .3, a = moSmooth(p) * (1 + tw), lo = clamp(a - tw), hi = clamp(a);
  if (hi - lo < .002) return '';
  const x = f.x - buff, y = f.y - buff, ww = f.w + 2 * buff, hh = f.h + 2 * buff;
  const shape = round ? `<ellipse cx="${(x + ww / 2).toFixed(1)}" cy="${(y + hh / 2).toFixed(1)}" rx="${(ww / 2).toFixed(1)}" ry="${(hh / 2).toFixed(1)}"`
    : `<rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${ww.toFixed(1)}" height="${hh.toFixed(1)}" rx="14"`;
  return `${shape} pathLength="1" style="fill:none;stroke:${c};stroke-width:${w};stroke-linecap:round;stroke-dasharray:${(hi - lo).toFixed(4)} 1.01;stroke-dashoffset:${(-lo).toFixed(4)}"/>`;
}
// Flash: 12 short radial lines leaving a point (each line is a passing flash outward)
function moFlash(x, y, r0, p, c = 'var(--ms-hot)', o = {}) {
  if (p <= 0 || p >= 1) return '';
  const n = o.n ?? 12, L = o.len ?? r0 * .7, w = o.w ?? 3.4, a = moSmooth(p), tail = clamp(a * 2 - 1), head = clamp(a * 1.6);
  let s = '';
  for (let i = 0; i < n; i++) {
    const t = i / n * 2 * Math.PI, cx = Math.cos(t), sy = Math.sin(t);
    const r1 = r0 + L * tail, r2 = r0 + L * head; if (r2 - r1 < .5) continue;
    s += `<line x1="${(x + cx * r1).toFixed(1)}" y1="${(y + sy * r1).toFixed(1)}" x2="${(x + cx * r2).toFixed(1)}" y2="${(y + sy * r2).toFixed(1)}" style="stroke:${c};stroke-width:${w};stroke-linecap:round"/>`;
  }
  return s;
}
// FocusOn: a faint disc shrinking onto the target
// the disc starts at most ~2.2x the target (never a full-panel wash, which reads as a background flashing grey)
function moFocusOn(x, y, r, p, c = 'var(--fg)', R) {
  if (p <= 0 || p >= 1) return '';
  R = R || Math.min(r * 2.2 + 40, r + 220);
  const a = moSmooth(p), rr = lerp(R, r, a), op = .14 * Math.pow(Math.sin(Math.PI * clamp(p)), 2);
  return `<circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${rr.toFixed(1)}" style="fill:${c};opacity:${op.toFixed(3)}"/>`;
}
// ShowPassingFlash along a path (pathLength-normalised); width = fraction of the path lit at once
function moPassingFlash(d, p, c = 'var(--ms-hot)', w = 5, tw = .25) {
  if (p <= 0 || p >= 1) return '';
  const a = moSmooth(p) * (1 + tw), lo = clamp(a - tw), hi = clamp(a);
  if (hi - lo < .002) return '';
  return `<path d="${d}" pathLength="1" style="fill:none;stroke:${c};stroke-width:${w};stroke-linecap:round;stroke-linejoin:round;stroke-dasharray:${(hi - lo).toFixed(4)} 1.01;stroke-dashoffset:${(-lo).toFixed(4)}"/>`;
}

// ---------- camera ----------
// A camera is a box in diagram units {x, y, w, h}; it is shown through the SVG viewBox (vector: text and strokes stay
// crisp at any zoom). moCam fits a focus box (plus margin) to the frame's aspect, never zooming past zmax nor outside
// the canvas limits; moCamLerp eases between two cameras (log-space zoom, so zooming feels uniform).
function moCam(f, o = {}) {
  const W0 = o.W ?? MS_DW, H0 = o.H ?? MS_DH, zmax = o.zmax ?? 1.6, m = o.margin ?? .18;
  if (!f) return { x: 0, y: 0, w: W0, h: H0 };
  let w = f.w * (1 + 2 * m), h = f.h * (1 + 2 * m);
  const ar = W0 / H0; if (w / h < ar) w = h * ar; else h = w / ar;
  w = clamp(w, W0 / zmax, W0); h = w / ar;
  let x = f.x + f.w / 2 - w / 2, y = f.y + f.h / 2 - h / 2;
  if (o.inside !== false) { x = clamp(x, 0, W0 - w); y = clamp(y, 0, H0 - h); }
  return { x, y, w, h };
}
function moCamLerp(a, b, p) {
  if (p <= 0) return a; if (p >= 1) return b;
  const za = Math.log(a.w), zb = Math.log(b.w), w = Math.exp(lerp(za, zb, p)), k = (w - a.w) / ((b.w - a.w) || 1e-9);
  const t = Math.abs(b.w - a.w) > 1e-6 ? clamp(k, 0, 1) : p;   // centre follows the zoom so the frame's corners move together
  const cx = lerp(a.x + a.w / 2, b.x + b.w / 2, t), cy = lerp(a.y + a.h / 2, b.y + b.h / 2, t), h = w * a.h / a.w;
  return { x: cx - w / 2, y: cy - h / 2, w, h };
}
const moViewBox = c => `${c.x.toFixed(2)} ${c.y.toFixed(2)} ${c.w.toFixed(2)} ${c.h.toFixed(2)}`;
// how far a point moves per frame, as a fraction of the frame width (fast moves above ~8 % per frame read as jumps)
const moSpeed = (dx, fps = FPS) => Math.abs(dx) / MS_DW / fps;
