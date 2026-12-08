// ---------- theme ----------
const themeSpec = (() => { let t = SPEC.theme ?? SPEC._theme?.name ?? 'slate'; if (typeof t === 'string') t = { name: t }; return t || {}; })();
let THEME = String(themeSpec.name || 'slate').toLowerCase();
THEME = THEME_ALIASES[THEME] || THEME;
if (!THEME_META[THEME]) { (window.__errors || []).push('unknown theme ' + themeSpec.name + ' — using slate'); THEME = 'slate'; }
[...stage.classList].filter(c => c.startsWith('theme-')).forEach(c => stage.classList.remove(c));
stage.classList.add('theme-' + THEME);
stage.classList.add((THEME_META[THEME] || {}).mode === 'light' ? 'mode-light' : 'mode-dark');
[['accent', '--acc'], ['accent2', '--acc2'], ['bgColor', '--bg'], ['fg', '--fg'], ['font', '--font-display'], ['bodyFont', '--font-body']].forEach(([k, n]) => { if (themeSpec[k]) stage.style.setProperty(n, themeSpec[k]); });
const BG = BG_ALIASES[themeSpec.bg] || themeSpec.bg || THEME_META[THEME].bg || 'flat';
if (SPEC.density) stage.classList.add('density-' + SPEC.density);
if (BG === 'ruled' || BG === 'ledger') stage.classList.add('bg-margin');   // chrome sits right of the red margin rule

// ---------- background (static: painted once) ----------
const bgCanvas = h('canvas', 'bg', stage); bgCanvas.width = W; bgCanvas.height = H;
function paintBg() {
  const g = bgCanvas.getContext('2d'), cs = getComputedStyle(stage);
  const col = (n, d) => cs.getPropertyValue(n).trim() || d;
  const u = UNIT;
  g.fillStyle = col('--bg', '#111'); g.fillRect(0, 0, W, H);
  const lines = (step_, c, w = 1, horiz = true, vert = true, off = 0) => {
    g.strokeStyle = c; g.lineWidth = w; g.beginPath();
    if (vert) for (let x = (W / 2) % step_ + off; x < W; x += step_) { g.moveTo(Math.round(x) + .5, 0); g.lineTo(Math.round(x) + .5, H); }
    if (horiz) for (let y = (H / 2) % step_ + off; y < H; y += step_) { g.moveTo(0, Math.round(y) + .5); g.lineTo(W, Math.round(y) + .5); }
    g.stroke();
  };
  const noise = (alpha, seed = 3, size = 256, mono_ = true) => {
    const c = document.createElement('canvas'); c.width = c.height = size; const gg = c.getContext('2d'); const id = gg.createImageData(size, size); const r = rng(seed);
    for (let i = 0; i < id.data.length; i += 4) { const v = r() * 255; id.data[i] = id.data[i + 1] = id.data[i + 2] = mono_ ? v : 255; id.data[i + 3] = r() * alpha; }
    gg.putImageData(id, 0, 0); g.fillStyle = g.createPattern(c, 'repeat'); g.fillRect(0, 0, W, H);
  };
  const L1 = col('--bg-line', 'rgba(255,255,255,.05)'), L2 = col('--bg-line2', 'rgba(255,255,255,.09)');
  if (BG === 'grain' || BG === 'paper') noise(26, 3);
  else if (BG === 'grid') lines(60 * u, L1);
  else if (BG === 'dots') { g.fillStyle = L2; const s = 48 * u; for (let x = (W / 2) % s; x < W; x += s) for (let y = (H / 2) % s; y < H; y += s) { g.beginPath(); g.arc(x, y, 1.6 * u, 0, 6.2832); g.fill(); } }
  else if (BG === 'blueprint') { lines(24 * u, L1); lines(120 * u, L2, 1.4); }
  else if (BG === 'ruled' || BG === 'ledger') {
    g.strokeStyle = L1; g.lineWidth = Math.max(1, u * 1.2); g.beginPath();
    for (let y = 150 * u; y < H; y += 54 * u) { g.moveTo(0, Math.round(y) + .5); g.lineTo(W, Math.round(y) + .5); }
    g.stroke();
    const mx = (VERT ? 60 : 110) * u; g.strokeStyle = col('--margin', 'rgba(200,60,60,.35)'); g.lineWidth = Math.max(1, u * 1.4);
    g.beginPath(); g.moveTo(mx, 0); g.lineTo(mx, H); if (BG === 'ledger') { g.moveTo(mx + 6 * u, 0); g.lineTo(mx + 6 * u, H); } g.stroke();
    noise(14, 5);
  } else if (BG === 'board') {
    noise(18, 11);
    // faint eraser streaks: long, very light, deterministic
    // soft, sparse eraser ghosts (blurred so they read as worn slate, not shapes)
    const r = rng(42); g.save(); g.globalAlpha = .022; g.strokeStyle = col('--fg', '#fff'); g.lineCap = 'round'; g.filter = `blur(${Math.round(18 * u)}px)`;
    for (let i = 0; i < 9; i++) { g.lineWidth = (40 + r() * 90) * u; const y = r() * H, x = r() * W * .8; g.beginPath(); g.moveTo(x, y); g.bezierCurveTo(x + 200 * u, y - 40 * u * r(), x + 400 * u, y + 40 * u * r(), x + (300 + r() * 500) * u, y + (r() - .5) * 80 * u); g.stroke(); }
    g.restore();
  } else if (BG === 'whiteboard') {
    noise(8, 7);
    const r = rng(9); g.save(); g.globalAlpha = .012; g.strokeStyle = col("--fg", "#000"); g.lineCap = 'round'; g.filter = `blur(${Math.round(14 * u)}px)`;
    for (let i = 0; i < 10; i++) { g.lineWidth = (30 + r() * 60) * u; const y = r() * H, x = r() * W; g.beginPath(); g.moveTo(x, y); g.lineTo(x + (200 + r() * 400) * u, y + (r() - .5) * 60 * u); g.stroke(); }
    g.restore();
  } else if (BG === 'scan') { g.fillStyle = L1; for (let y = 0; y < H; y += 4 * u) g.fillRect(0, Math.round(y), W, Math.max(1, Math.round(u))); }
}

// ---------- timeline / chapters ----------
const T = SPEC.transitionDur ?? .5;
const LOCAL_TOTAL = TL.total;
// Paged renders (one page per chapter, local clock): SPEC._chapter = {index, count, title, titles?, start?, video_total?}.
// Without global times each chapter is shown as an equal-width progress segment (pages stay cacheable on their own).
const PG = SPEC._chapter && SPEC._chapter.count > 0 && SPEC._offset == null ? SPEC._chapter : null;
const PG_GLOBAL = !!(PG && PG.start != null && PG.video_total);
const OFFSET = PG ? (PG_GLOBAL ? PG.start : PG.index * LOCAL_TOTAL) : (SPEC._offset || 0);   // global time of local t=0
const TOTAL = PG ? (PG_GLOBAL ? PG.video_total : PG.count * LOCAL_TOTAL) : (SPEC._videoTotal || (OFFSET + LOCAL_TOTAL));
const VIDEO_END = OFFSET + LOCAL_TOTAL >= TOTAL - .01;
const SCN = TL.scenes.map((sc, i) => ({ i, sc, a: sc.start, b: sc.start + sc.dur, spec: SPEC.scenes[i] || {}, built: null }));
let CHAPTERS = [];
if (PG && !(PG_GLOBAL && Array.isArray(PG.chapters))) {
  const L = LOCAL_TOTAL, tt = PG.titles || [];
  for (let j = 0; j < PG.count; j++) CHAPTERS.push({ title: j === PG.index ? (PG.title || tt[j] || '') : (tt[j] || ''), start: j * L, end: (j + 1) * L });
} else if (PG) CHAPTERS = PG.chapters.map(c => ({ title: c.title, start: c.start, end: c.end }));
else if (Array.isArray(SPEC._chapters) && SPEC._chapters.length && SPEC._chapters[0].start != null) CHAPTERS = SPEC._chapters.map(c => ({ title: c.title, start: c.start, end: c.end ?? (c.start + (c.dur || 0)) }));
else { let last = null; SCN.forEach(s => { const ch = s.spec.chapter; if (ch && (!last || ch !== last.title)) { if (last) last.end = s.a + OFFSET; last = { title: ch, start: s.a + OFFSET, end: TOTAL }; CHAPTERS.push(last); } }); }
{ let lastCh = PG ? (PG.title || '') : ''; SCN.forEach(s => { if (s.spec.chapter) lastCh = s.spec.chapter; s.chapterLabel = lastCh; }); }
const chapterLabelAt = gt => { const i = chapterIndexAt(gt); return i >= 0 ? CHAPTERS[i].title : ''; };
const chapterIndexAt = gt => { for (let i = CHAPTERS.length - 1; i >= 0; i--) if (gt >= CHAPTERS[i].start - 1e-6) return i; return -1; };

// ---------- chrome ----------
const layer = h('div', 'scenes', stage);
const CH = SPEC.chrome || {};
const capStyle = SPEC.captions === false || SPEC.captionStyle === 'none' ? 'none' : ({ '': VERT ? 'bold' : 'subtle', boxed: 'karaoke' }[SPEC.captionStyle ?? ''] ?? SPEC.captionStyle);
const capEl = capStyle === 'none' ? null : h('div', 'captions cap-' + capStyle, stage);
const progMode = SPEC.progress === false || CH.progress === false ? null : (CH.progress || (CHAPTERS.length > 1 ? 'chapters' : 'bar'));
// SPEC._progressOverlay (set by the engine): the bar is NOT drawn in the page — the engine composites it at assembly
// (engine/runtime/overlay.py) from real chapter timings, so render units never depend on absolute time.
const prog = progMode && !SPEC._progressOverlay ? h('div', 'chrome-progress ' + progMode, stage) : null;
const segs = prog ? (progMode === 'chapters' ? CHAPTERS : [{ title: '', start: 0, end: TOTAL }]).map(c => { const s = h('div', 'cp-seg', prog); s.style.flexGrow = Math.max(.001, c.end - c.start); return { c, s, f: h('div', 'cp-fill', s) }; }) : [];
const chapEl = CH.chapter === false ? null : h('div', 'chrome-chapter', stage);
const brand = (CH.brand ?? SPEC.brand) ? h('div', 'chrome-brand', stage, rich(CH.brand ?? SPEC.brand)) : null;
const termEl = CH.term === false ? null : h('div', 'chrome-term', stage);
const caps = (TL.captions || []).map(c => c.words ? c : { ...c, words: String(c.text || '').split(/\s+/).filter(Boolean).map(w => ({ w, s: c.start, e: c.end })) });
function capAt(t) { let lo = 0, hi = caps.length - 1, k = -1; while (lo <= hi) { const m = (lo + hi) >> 1; if (caps[m].start <= t) { k = m; lo = m + 1; } else hi = m - 1; } return k; }

function chrome(t, active) {
  const gt = t + OFFSET;
  // progress (quantised to whole pixels so long static stretches really are static)
  if (prog) {
    segs.forEach((o, i) => {
      if (!o.px) o.px = o.s.getBoundingClientRect().width || 1;
      const f = clamp((gt - o.c.start) / Math.max(1e-6, o.c.end - o.c.start));
      const px = Math.floor(f * o.px);
      const next = f <= 0 ? o.c.start - OFFSET : f >= 1 ? null : o.c.start + (px + 1) / o.px * (o.c.end - o.c.start) - OFFSET;
      mono('prog' + i, px, next);
      const w = px + 'px'; if (o.f.style.width !== w) o.f.style.width = w;
      o.s.classList.toggle('cur', f > 0 && f < 1);
    });
  }
  const s = active;
  if (chapEl) {
    const lab = s ? s.chapterLabel : '';
    const ci = chapterIndexAt(gt);
    const hide = !lab || (s && ['chapter', 'title', 'outro'].includes((s.spec.visual || {}).type));
    const html = lab ? `<span class="cc-n">${CHAPTERS.length > 1 && ci >= 0 ? String(ci + 1).padStart(2, '0') : ''}</span><span class="cc-t">${rich(lab)}</span>` : '';
    if (chapEl.__h !== html) { chapEl.__h = html; chapEl.innerHTML = html; }
    setOp(chapEl, hide ? 0 : 1);
  }
  if (brand) setOp(brand, 1);
  if (termEl) {
    const tm = s && (s.spec.term || (s.spec.visual || {}).term);
    if (!tm) setOp(termEl, 0);
    else {
      const o = typeof tm === 'string' ? { text: tm } : tm;
      const lt = t - s.a, t0 = cueAt(s.sc, o.cue ?? o.at, .8), t1 = o.hold ? t0 + o.hold : s.sc.dur - .3;
      const html = `<span class="ct-k">${esc(o.label ?? 'Key term')}</span><span class="ct-t">${rich(o.text)}</span>${o.def ? `<span class="ct-d">${rich(o.def)}</span>` : ''}`;
      if (termEl.__h !== html) { termEl.__h = html; termEl.innerHTML = html; }
      REC_OFF = s.a;
      const p = E.outCubic(P(lt, t0, .45)) * (1 - P(lt, t1, .35));
      REC_OFF = 0;
      setOp(termEl, p); setTf(termEl, `translateX(calc(var(--u) * ${((1 - p) * 20).toFixed(2)}))`);
    }
  }
  if (capEl) {
    const k = capAt(t), c = caps[k];
    if (caps[k + 1]) step(t, caps[k + 1].start);
    if (!c || !step(t, c.start) || step(t, c.end + .05)) { setOp(capEl, 0); return; }
    if (capEl.__k !== k) {
      capEl.__k = k;
      capEl.innerHTML = '<span class="cap-in">' + c.words.map(w => `<span class="cw">${esc(w.w)}</span>`).join(' ') + '</span>';
      capEl.__spans = capEl.querySelectorAll('.cw');
    }
    setOp(capEl, 1);
    if (capStyle === 'karaoke' || capStyle === 'bold') {
      c.words.forEach((w, i) => { const sp = capEl.__spans[i]; sp.classList.toggle('on', step(t, w.s)); sp.classList.toggle('now', step(t, w.s) && !step(t, w.e)); });
      const pp = E.outCubic(P(t, c.start, .15));
      setTf(capEl.firstChild, `scale(${lerp(.96, 1, pp).toFixed(4)})`);
    }
    capDecorate(capEl, c, t);  // 63-shorts.js: speaker tint, pop/word styles, captionY
  }
}

// ---------- scenes: lazy build, auto-fit, LRU ----------
const MAXBUILT = SPEC._maxBuilt || 12;
const BUILT = new Set();
function fitScene(inner) {
  // 1) oversize single-line display text shrinks on its own
  inner.querySelectorAll('.fit').forEach(el => {
    let fs = parseFloat(getComputedStyle(el).fontSize), guard = 40;
    const maxH = inner.clientHeight * (el.classList.contains('statement') ? .8 : .6);
    while (guard-- > 0 && (el.scrollWidth > inner.clientWidth * 1.001 || el.scrollHeight > maxH)) { fs *= .94; el.style.fontSize = fs + 'px'; }
  });
  // 2) whole scene scales its unit (--u) down until nothing overflows the safe area
  if (inner.classList.contains('full')) return;
  const kids = [...inner.children];
  const over = () => {
    const R = inner.getBoundingClientRect();
    let t0 = 1e9, b0 = -1e9, l0 = 1e9, r0 = -1e9;
    kids.forEach(c => { const r = c.getBoundingClientRect(); if (!r.width && !r.height) return; t0 = Math.min(t0, r.top); b0 = Math.max(b0, r.bottom); l0 = Math.min(l0, r.left); r0 = Math.max(r0, r.right); });
    if (b0 - t0 > R.height + 1.5 || r0 - l0 > R.width + 1.5) return true;
    // content wider than its box (long display math, token rows, timelines) also counts
    for (const c of kids) if (c.scrollWidth > c.clientWidth + 2 && getComputedStyle(c).overflowX === 'visible') return true;
    for (const e of inner.querySelectorAll('.fitbox')) if (e.scrollHeight > e.clientHeight + 1.5 || e.scrollWidth > e.clientWidth + 1.5) return true;
    return false;
  };
  if (!over()) return;
  const set = k => kids.forEach(c => c.style.setProperty('--u', (UNIT * k) + 'px'));
  let lo = .45, hi = 1;
  for (let i = 0; i < 8; i++) { const m = (lo + hi) / 2; set(m); if (over()) hi = m; else lo = m; }
  set(lo);
  inner.classList.add('fitted');
}
// two consecutive scenes "continue" when they show the same visual type with the same heading (quiz: question;
// trace/code: the same code); "continue": false on the later visual opts out
function contKey(v) {
  if (!v || !v.type) return '';
  const k = v.type === 'quiz' ? v.question : (v.type === 'trace' || v.type === 'code') ? (v.code ? v.code + '|' + (v.heading || '') : '') : v.heading;
  return k ? v.type + '\u0000' + String(k) + '\u0000' + String(v.kicker || '') : '';
}
function build(s) {
  const v = s.spec.visual || { type: 'statement', text: s.spec.say || '' };
  const type = S[v.type] ? v.type : 'statement';
  const hasTerm = CH.term !== false && !!(s.spec.term || v.term);
  const el = h('div', 'scene type-' + type + (v.align ? ' align-' + v.align : '') + (v.density ? ' density-' + v.density : '') + (hasTerm ? ' has-term' : ''), layer);
  const inner = h('div', 'scene-inner', el);
  el.style.display = 'block';
  const prevV = s.i > 0 ? (SCN[s.i - 1].spec.visual || {}) : null;
  const cont = !!(prevV && v.continue !== false && contKey(prevV) && contKey(prevV) === contKey(v));
  // a continuing scene may copy the previous scene's measured geometry (deterministic: built from its own spec)
  if (cont && !SCN[s.i - 1].built) build(SCN[s.i - 1]);
  const ctx = { id: s.i, t0: s.a + OFFSET, layouts: [], imgs: [], layout(f) { this.layouts.push(f); }, img(e) { this.imgs.push(e); },
    cont, prev: cont ? SCN[s.i - 1].built : null };
  let upd;
  const rec = REC, off = REC_OFF; REC = null; REC_OFF = 0;   // building is not part of the frame
  BUILD = ctx;
  try {
    upd = S[type](inner, v.type === type ? v : { type: 'statement', text: v.text || s.spec.say || '' }, s.sc, ctx);
    fitScene(inner);
    // continuing scene: pin the shared top part (heading / question) where the previous scene had it, so content
    // that differs below it (countdown vs explanation, other rows) can't shift it during the cross-fade
    const top0 = e => e ? e.getBoundingClientRect().top - inner.getBoundingClientRect().top : 0;
    const pt = ctx.prev && ctx.prev.inner && ctx.prev.inner.__top0;
    if (pt != null && inner.firstElementChild && Math.abs(top0(inner.firstElementChild) - pt) > .5 && !inner.classList.contains('full')) {
      const keep = [inner.style.justifyContent, inner.style.paddingTop];
      inner.style.justifyContent = 'flex-start'; inner.style.paddingTop = Math.max(0, pt) + 'px';
      const R = inner.getBoundingClientRect(), last = inner.lastElementChild.getBoundingClientRect();
      if (last.bottom > R.bottom + 1) { inner.style.justifyContent = keep[0]; inner.style.paddingTop = keep[1]; }
    }
    ctx.layouts.forEach(f => f());
    inner.__top0 = top0(inner.firstElementChild);
  } catch (e) {
    inner.innerHTML = `<div class="err">Scene ${s.i + 1} (${esc(v.type)}) failed: ${esc(e.message)}</div>`; upd = () => { };
    console.error(e); (window.__errors || []).push(`scene ${s.i + 1} (${v.type}): ${e.message}`);
  }
  BUILD = null;
  REC = rec; REC_OFF = off;
  el.style.display = 'none';
  s.built = { el, inner, upd, imgs: ctx.imgs, shown: false };
  BUILT.add(s);
}
function evict(center) {
  if (BUILT.size <= MAXBUILT) return;
  const arr = [...BUILT].filter(s => !s.built.shown).sort((a, b) => Math.abs(b.i - center) - Math.abs(a.i - center));
  while (BUILT.size > MAXBUILT && arr.length) { const s = arr.shift(); s.built.el.remove(); s.built = null; BUILT.delete(s); }
}
function sceneAt(t) { let lo = 0, hi = SCN.length - 1, k = 0; while (lo <= hi) { const m = (lo + hi) >> 1; if (SCN[m].a <= t) { k = m; lo = m + 1; } else hi = m - 1; } return k; }

let lastT = 0;
const SHOWN = new Set();
function apply(t) {
  lastT = t;
  const i = sceneAt(t), last = SCN.length - 1;
  const vis = [];
  for (const j of [i - 1, i, i + 1]) {
    const s = SCN[j]; if (!s) continue;
    step(t, s.a); step(t, s.b + T);
    if (t >= s.a && t < s.b + T && !(j === last && t > LOCAL_TOTAL)) vis.push(s);
  }
  for (const s of [...SHOWN]) if (!vis.includes(s)) { if (s.built) { s.built.el.style.display = 'none'; s.built.shown = false; } SHOWN.delete(s); }
  let active = null;
  vis.forEach(s => {
    if (!s.built) build(s);
    const B = s.built, el = B.el;
    if (!B.shown) { el.style.display = 'block'; B.shown = true; SHOWN.add(s); }
    const lt = t - s.a, a = s.a, b = s.b;
    if (t < b) active = s;
    // shorts never open on a blank frame (frame 0 is the feed thumbnail); loops and shorts that end on a cut skip the fade-out
    // long-form opens on a meaningful frame too: the video's first scene is fully visible at t=0 and holds its settled
    // entrance (title, heading, early items) for its first OPEN_HOLD seconds, then animates on as normal ("open":"fade" opts out)
    const opening = s.i === 0 && OFFSET === 0 && !VERT && !SPEC.loop && SPEC.open !== 'fade';
    const pin = s.i === 0 ? (VERT || SPEC.loop || opening ? 1 : E.outCubic(P(t, 0, .3))) : E.outCubic(P(t, a, T));
    const pout = s.i === last ? (VIDEO_END && !SPEC.loop && !END_CUT ?1 - P(t, LOCAL_TOTAL - .6, .6) : 1) : 1 - E.inOutCubic(P(t, b, T));
    let op = Math.min(pin, pout), tf = '';
    const tr = s.spec.transition || SPEC.transition || 'fade';
    if (tr === 'slide') tf = `translateX(${((1 - pin) * 6 - (1 - pout) * 6).toFixed(3)}%)`;
    else if (tr === 'zoom') tf = `scale(${(lerp(1.06, 1, pin) * lerp(.97, 1, pout)).toFixed(5)})`;
    else if (tr === 'cut') {
      // rounding can leave a hair of time between this scene's end and the next one's start: hold this scene until
      // the next one is really on, so a cut never shows one empty frame
      const nx = SCN[s.i + 1], bEff = nx && Math.abs(nx.a - b) < 1e-3 ? Math.max(b, nx.a) : b;
      step(t, b);
      op = (step(t, a) && t < bEff) || s.i === last ? pout : 0;
    }
    else if (tr === 'up') tf = `translateY(${((1 - pin) * 3).toFixed(3)}%)`;
    if (SPEC.drift === true) { live(a, b + T); tf += ` scale(${(1 + .02 * clamp(lt / Math.max(1, s.sc.dur))).toFixed(5)})`; }
    setOp(el, op);
    el.style.zIndex = t < b ? 2 : 1;
    setTf(el, tf || 'none');
    REC_OFF = a;
    try { B.upd(opening ? Math.max(lt, Math.min(1.8, s.sc.dur * .35)) : lt); } catch (e) { if (!B.err) { B.err = 1; console.error(e); (window.__errors || []).push(`scene ${s.i + 1} update: ${e.message}`); } }
    REC_OFF = 0;
  });
  loopTail(t);  // 63-shorts.js: "loop": true dissolves the last 0.4 s into frame 0
  chrome(t, active || SCN[i]);
  evict(i);
}
function pending() {
  const ps = [];
  SHOWN.forEach(s => s.built && s.built.imgs.forEach(img => {
    if (img.__ok || !img.__src) return;
    const src = img.__src;
    ps.push(img.decode().then(() => { if (img.__src === src) img.__ok = true; }, () => { if (img.__src === src) img.__ok = true; }));
  }));
  return ps.length ? Promise.all(ps).then(() => undefined) : undefined;
}
function seek(t) { apply(t); return pending(); }

// ---------- static-frame detection ----------
function record(t) { REC = []; MONO = {}; apply(t); const r = { rec: REC, mono: MONO }; REC = null; MONO = null; return r; }
function changes(rec, t0, t1) {
  for (let k = 0; k < rec.length; k += 2) {
    const a = rec[k], e = rec[k + 1];
    if (e > a ? (t0 < e && t1 > a) : (t0 < a && t1 >= a)) return true;
  }
  return false;
}
function isStatic(t0, t1) {
  if (t1 < t0) [t0, t1] = [t1, t0];
  if (t1 - t0 < 1e-9) return true;
  const keep = lastT;
  let ok = sceneAt(t0) === sceneAt(t1);
  if (ok) {
    const rs = [record(t0), record((t0 + t1) / 2), record(t1)];
    ok = !rs.some(r => changes(r.rec, t0, t1));
    if (ok) { const keys = new Set(rs.flatMap(r => Object.keys(r.mono))); for (const key of keys) { const vals = rs.map(r => r.mono[key] ? r.mono[key][0] : undefined); if (vals.some(x => x !== vals[0])) { ok = false; break; } } }
  }
  apply(keep);
  return ok;
}
function staticUntil(t) {
  const keep = lastT;
  const r = record(t);
  apply(keep);
  let u = Infinity;
  for (let k = 0; k < r.rec.length; k += 2) {
    const a = r.rec[k], e = r.rec[k + 1];
    if (e > a) { if (t >= a && t < e) return t; if (a >= t) u = Math.min(u, a); }
    else if (a > t) u = Math.min(u, a);
  }
  for (const key in r.mono) u = Math.min(u, r.mono[key][1]);
  u = Math.min(u, LOCAL_TOTAL + 1);
  if (u <= t) return t;
  return isStatic(t, u - 1e-4) ? u : t;
}

// ---------- init ----------
async function preloadSizes() {
  const want = new Set();
  SCN.forEach(s => {
    const v = s.spec.visual || {};
    if (v.w && v.h) return;
    if ((v.type === 'image' || v.type === 'figure') && v.src) { const s = safeSrc(v.src, v.type); if (s) want.add(s); }
    if (v.type === 'page') { const s = pageSrc(v); if (s) want.add(s); }
  });
  await Promise.all([...want].map(src => new Promise(res => {
    const im = new Image(); let done = false;
    const fin = () => { if (done) return; done = true; if (im.naturalWidth) IMGSIZE.set(src, { w: im.naturalWidth, h: im.naturalHeight }); else (window.__errors || []).push('image not found: ' + src); res(); };
    im.onload = fin; im.onerror = fin; setTimeout(fin, 15000); im.src = assetUrl(src);
  })));
}
async function init() {
  paintBg();
  const fams = ['KaTeX_Main', 'KaTeX_Math', 'KaTeX_AMS', 'KaTeX_Size1', 'KaTeX_Size2', 'KaTeX_Size3', 'KaTeX_Size4', 'KaTeX_Caligraphic', 'KaTeX_SansSerif', 'KaTeX_Typewriter', 'KaTeX_Fraktur', 'KaTeX_Script'];
  const probes = [];
  fams.forEach(f => ['normal 400', 'normal 700', 'italic 400', 'italic 700'].forEach(w => probes.push(`${w} 40px ${f}`)));
  try { await Promise.all(probes.map(p => document.fonts.load(p, 'xA1∑'))); } catch (e) { }
  const probe = h('div', 'font-probe', stage, `<span class="title">Aa</span><span class="heading">Aa</span><b>Bb</b><i>Ii</i><code>c0</code><span class="stat-num">123</span>`);
  try { await document.fonts.ready; } catch (e) { }
  probe.remove();
  await preloadSizes();
  await Promise.all(PRELOAD.map(f => Promise.resolve().then(f).catch(e => { console.error(e); (window.__errors || []).push('preload: ' + e.message); })));
  await seek(0);
  window.__ready = true;
}
window.seek = seek;
window.__isStatic = isStatic;
window.__staticUntil = staticUntil;
window.__runtime = { version: 2, theme: THEME, bg: BG, scenes: SCN.length, chapters: CHAPTERS, built: () => BUILT.size };
init().catch(e => { console.error(e); (window.__errors || []).push('init: ' + e.message); window.__ready = true; });
