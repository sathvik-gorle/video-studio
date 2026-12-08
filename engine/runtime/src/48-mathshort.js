// ---------- mathshort: vertical math / CS shorts in the chalk-on-black tradition (theme "chalk") ----------
// Eight native types share one layout (msFrame): serif title + italic subtitle on top, a mono live readout, one
// diagram (an SVG drawn fresh from the state), a one-line state caption and a muted note under it. The engine's spoken
// captions sit below all of that (make_spec sets captionY ≈ .84, centred: two lines span y 1543–1683 of 1920), so they never cover the diagram.
// Each type turns compact data into a list of DELTAS (generated from `algo`/`mode`, or the author's own `steps`);
// deltas are applied in order into SNAPSHOTS, and the frame at scene time lt draws snapshot k blended from k-1.
// A short is several scenes showing the same visual, each playing a window of the steps:
//   "span": [f0, f1]  fractions of the step list (snapped to step groups)   or   "from"/"to": step indices
//   "cues": ["phrase", …] one per step in the window (or per-step "cue"/"at" inside explicit "steps").
// Pure function of time: no Date, no Math.random (seeded rng), every timed value goes through P/step.
// All spec text is escaped (rich() for HTML lines, esc() for SVG text): it is data, never markup.
// MS_DH: the diagram's design height. Landscape: 600. Vertical: set per scene by msFrame from the stage's real aspect (the
// stage takes every pixel the title and the text under it leave, >= 55 % of the frame), so the SVG fills the stage instead
// of letterboxing a fixed 960 x 760 box; each type lays out against MS_DH at draw time.
const MS_DW = 960, MS_DH0 = VERT ? 760 : 600, MS_MAXSTEPS = 400;
let MS_DH = MS_DH0;
// phone legibility: every stroke is scaled up (≈ 4–6 px main lines at 1080 wide) and no diagram text is set below MS_TMIN units (≈ 31 px)
const MS_SW = VERT ? 1.5 : 1.25, MS_TMIN = VERT ? 35 : 22;
let msUid = 0;
const msR = x => Math.round(x * 10) / 10;
// stroke width in diagram units at the current camera zoom: lines thin a little as the camera moves in so they keep their weight
const msW = w => msR(w * MS_SW / Math.pow(MS_Z, .75));
const msOp = o => (+clamp(o, 0, 1)).toFixed(3);
const MS_COL = { a: 'var(--ms-a)', hot: 'var(--ms-hot)', ok: 'var(--ms-ok)', no: 'var(--ms-no)', v: 'var(--ms-v)', fg: 'var(--fg)', mut: 'var(--muted)', bg: 'var(--bg)', dead: 'var(--muted)' };
// colours: spec values are only ever a palette role or a fully anchored #hex; colours computed here (tweens) are wrapped in
// MsCol so a spec string can never pass as one (it would be interpolated into SVG markup)
class MsCol { constructor(s) { this.s = s; } toString() { return this.s; } }
const msC = r => r instanceof MsCol ? r.s : (Object.prototype.hasOwnProperty.call(MS_COL, r) ? MS_COL[r] : (typeof r === 'string' && /^#[0-9a-f]{3,8}$/i.test(r) ? r : MS_COL.fg));
const msMx = (a, b, p) => new MsCol(moMix(msC(a), msC(b), p));   // continuous colour tween between two roles
function msF(x, d = 2) { x = +x; if (!Number.isFinite(x)) return x > 0 ? '∞' : x < 0 ? '−∞' : '—'; if (Math.abs(x) < .5 * Math.pow(10, -d)) x = 0; return x.toFixed(d).replace('-', '−'); }
function msG(x, d = 3) { x = +x; if (!Number.isFinite(x)) return x > 0 ? '∞' : '—'; const s = String(+x.toFixed(d)); return s.replace('-', '−'); }
const msClone = o => JSON.parse(JSON.stringify(o));
const msStr = (s, n = 40) => { s = String(s ?? ''); return s.length > n ? s.slice(0, n - 1) + '…' : s; };
// ---- svg string helpers (style attributes so theme variables resolve) ----
function msLn(x1, y1, x2, y2, c, w = 2, op = 1, ex = '') { return `<line x1="${msR(x1)}" y1="${msR(y1)}" x2="${msR(x2)}" y2="${msR(y2)}" style="stroke:${msC(c)};stroke-width:${msW(w)};opacity:${msOp(op)};stroke-linecap:round${ex}"/>`; }
function msTx(x, y, s, o = {}) {
  const f = o.font === 'serif' ? 'var(--ms-serif)' : 'var(--ms-mono)';
  return `<text x="${msR(x)}" y="${msR(y)}" text-anchor="${o.anchor || 'middle'}" dominant-baseline="central" style="font:${o.italic ? 'italic ' : ''}${o.weight || 400} ${msR(Math.max(MS_TMIN, o.size || 28))}px ${f};fill:${msC(o.c || 'fg')};opacity:${msOp(o.op ?? 1)}">${esc(s)}</text>`;
}
function msArrow(x1, y1, x2, y2, c, w = 3, op = 1, head = 18) {
  const dx = x2 - x1, dy = y2 - y1, L = Math.hypot(dx, dy); if (L < 1.5 || op <= 0) return '';
  const ux = dx / L, uy = dy / L, hl = Math.min(head, L * .5), bx = x2 - ux * hl, by = y2 - uy * hl, px = -uy * hl * .42, py = ux * hl * .42;
  return msLn(x1, y1, bx, by, c, w, op) + `<path d="M${msR(x2)},${msR(y2)} L${msR(bx + px)},${msR(by + py)} L${msR(bx - px)},${msR(by - py)} Z" style="fill:${msC(c)};opacity:${msOp(op)}"/>`;
}
function msRect(x, y, w, hh, o = {}) { return `<rect x="${msR(x)}" y="${msR(y)}" width="${msR(Math.max(0, w))}" height="${msR(Math.max(0, hh))}" rx="${o.rx ?? 6}" style="fill:${o.fill ? msC(o.fill) : 'none'};fill-opacity:${msOp(o.fo ?? .14)};stroke:${o.s ? msC(o.s) : 'none'};stroke-width:${msW(o.w ?? 2)};opacity:${msOp(o.op ?? 1)}${o.dash ? ';stroke-dasharray:' + o.dash : ''}"/>`; }
function msCirc(x, y, r, o = {}) { return `<circle cx="${msR(x)}" cy="${msR(y)}" r="${msR(Math.max(0, r))}" style="fill:${o.fill ? msC(o.fill) : 'none'};fill-opacity:${msOp(o.fo ?? 1)};stroke:${o.s ? msC(o.s) : 'none'};stroke-width:${msW(o.w ?? 2)};opacity:${msOp(o.op ?? 1)}${o.dash ? ';stroke-dasharray:' + o.dash : ''}"/>`; }
function msPath(d, o = {}) { return `<path d="${d}" style="fill:${o.fill ? msC(o.fill) : 'none'};fill-opacity:${msOp(o.fo ?? .15)};stroke:${o.s ? msC(o.s) : 'none'};stroke-width:${msW(o.w ?? 2)};opacity:${msOp(o.op ?? 1)};stroke-linejoin:round;stroke-linecap:round${o.dash ? ';stroke-dasharray:' + o.dash : ''}"/>`; }
const msPts = pts => pts.map((p, i) => (i ? 'L' : 'M') + msR(p[0]) + ',' + msR(p[1])).join(' ');
// a number written in a spec as 3, "3", "pi/2", "2pi/3" (parsed with the safe plot parser, never eval'd)
function msNum(x, d = 0) { if (typeof x === 'number') return Number.isFinite(x) ? x : d; try { const v = parseExpr(String(x).replace(/π/g, 'pi'), [])(0); return Number.isFinite(v) ? v : d; } catch (e) { return d; } }

// ---------- steps → snapshots ----------
function msSnap(init, deltas, apply) {
  const out = []; let s = msClone(init); s.cap = s.cap || ''; s.read = s.read || ''; s.note = s.note || '';
  asArr(deltas).slice(0, MS_MAXSTEPS).forEach((d0, i) => {
    const d = (d0 && typeof d0 === 'object') ? d0 : { cap: String(d0 ?? '') };
    s = msClone(s);
    try { s = apply(s, d, i) || s; } catch (e) { (window.__errors || []).push('mathshort step ' + i + ': ' + e.message); }
    ['cap', 'read', 'note'].forEach(k => { if (d[k] !== undefined) s[k] = d[k] == null ? '' : String(d[k]); });
    const o = { ...s, g: !!d.g, do: typeof d.do === 'string' && /^(indicate|flash|circumscribe|focus|wiggle|transform)$/.test(d.do) ? d.do : undefined, cue: typeof d.cue === 'string' ? d.cue : undefined, at: typeof d.at === 'number' ? d.at : undefined, d: typeof d.dur === 'number' ? d.dur : d.long ? 2.2 : undefined };
    out.push(o);
  });
  if (!out.length) out.push({ ...msClone(init), cap: init.cap || '', read: init.read || '', note: init.note || '' });
  return out;
}
// which steps this scene plays: [a, b)
function msWindow(steps, v) {
  const N = steps.length, grp = steps.map((s, i) => i === 0 || !!s.g), anyG = grp.some((g, i) => i > 0 && g);
  // snap to a group start only when one is close (≤ 1 step or 4 %), so short beats still get their own steps
  const snap = x => { const i = clamp(Math.round(x), 0, N); if (!anyG || i >= N) return i; let best = i, bd = 1e9; for (let j = 0; j <= N; j++) { if (j < N && !grp[j]) continue; const dd = Math.abs(j - i); if (dd < bd) { bd = dd; best = j; } } return bd <= Math.max(1, N * .04) ? best : i; };
  if (Number.isInteger(v.from) || Number.isInteger(v.to)) { const a = clamp(v.from ?? 0, 0, N); return [a, clamp(v.to ?? N, a, N)]; }
  if (Array.isArray(v.span) && v.span.length === 2) { const a = snap(+v.span[0] * N); return [a, Math.max(a, +v.span[1] >= 1 ? N : snap(+v.span[1] * N))]; }
  return [0, N];
}
// ---------- narration → step times ----------
// A step's motion should start a little before the word that names it and END on that word (the stressed word lands as
// the picture settles). Words come from the timeline's word-timed captions; a step is matched to the first word, after
// the previous match, that shares a number or a content word with its state line. Cued steps ("cues"/"at") stay pinned.
const msNorm = s => String(s ?? '').toLowerCase().replace(/−/g, '-').replace(/[^a-z0-9.\-]/g, '').replace(/^[.\-]+|[.\-]+$/g, '');
const MS_STOPW = new Set('the and that this with from into then than what when your each step steps look looks check again same move every thing there here just only still about would will half'.split(' '));
const MS_SYN = { drop: ['throw', 'away', 'gone', 'discard', 'cut', 'toss'], found: ['found', 'there', 'got'], swap: ['swap', 'swaps', 'switch', 'trade'], cross: ['cross', 'crossed', 'strike'], prime: ['prime', 'primes'], visit: ['visit', 'visits', 'next'], collision: ['collide', 'collision', 'clash', 'chain'], bucket: ['bucket', 'lands', 'goes'], tangent: ['tangent', 'slope'], rectangles: ['rectangles', 'boxes', 'strips', 'thinner'] };
function msWords(sc) {
  const a = sc.start ?? 0, b = a + (sc.dur || 0), out = [];
  (TL.captions || []).forEach(c => (c.words || []).forEach(w => { if (w.s >= a - .02 && w.s < b) out.push({ w: msNorm(w.w), s: w.s - a }); }));
  return out;
}
function msKeys(s) {
  const toks = String(s.cap || '').replace(/\*\*/g, '').split(/[\s,:;()→=<>≤≥≠+×·/"!?]+/).map(msNorm).filter(Boolean), keys = new Set();
  toks.forEach(t => { if (/^-?\d+(\.\d+)?$/.test(t)) keys.add(t); else if (t.length >= 4 && !MS_STOPW.has(t)) keys.add(t); });
  for (const [k, arr] of Object.entries(MS_SYN)) if ([...keys].some(x => x.startsWith(k))) arr.forEach(x => keys.add(x));
  return keys;
}
const msHit = (keys, w) => keys.has(w) || (w.length >= 5 && [...keys].some(k => k.length >= 5 && k.slice(0, 5) === w.slice(0, 5)));
// scene clock: lt -> {cur, prev, p (eased), praw, t0, t1, d, k}
function msClock(steps, v, sc, minT = 0) {
  let [a, b] = msWindow(steps, v);
  let base = a - 1;
  if (a === 0) { base = 0; a = 1; b = Math.max(b, Math.min(1, steps.length)); }   // step 0 = the opening state, on screen from t = 0
  const idx = []; for (let i = a; i < b; i++) idx.push(i);
  const cues = asArr(v.cues), dur = Math.max(.5, sc.dur || 4);
  const items = idx.map((i, j) => { const s = steps[i] || {}, c = cues[j]; return { at: typeof c === 'number' ? c : s.at, cue: typeof c === 'string' ? c : s.cue }; });
  const lead = Math.min(.35, dur * .1);
  const times = revealTimes(items, sc, { even: true, lead, min: 0, endFrac: clamp((dur - .8) / dur, .25, .96) });
  // run times: ~1 s like manim's default, longer (up to 1.8 s) when a scene has few steps for its length, so the
  // motion fills the narration instead of snapping and then sitting still
  const roomy = clamp(dur / Math.max(1, idx.length) * .45, .9, 1.8);
  const want = idx.map(i => steps[i].d ?? (steps[i].g ? Math.max(1.1, roomy) : roomy));
  // word anchors (only for steps that carry no cue / at)
  const pinned = items.map(it => typeof it.at === 'number' || !!(it.cue && sc.cues && sc.cues[it.cue] != null));
  if (v.align !== false && idx.length) {
    const W = msWords(sc), anc = idx.map(() => null); let pos = 0, lastT = -1;
    idx.forEach((i, j) => {
      if (pinned[j]) return;
      const keys = msKeys(steps[i]); if (!keys.size) return;
      for (let q = pos; q < W.length; q++) if (W[q].s > lastT + .45 && msHit(keys, W[q].w)) { anc[j] = W[q].s; pos = q + 1; lastT = W[q].s; break; }
    });
    // motion ends on the word: start ~0.7 of the motion before it
    anc.forEach((t, j) => { if (t != null) { times[j] = Math.max(.05, t - .7 * want[j]); pinned[j] = true; } });
    // unanchored steps spread evenly between their anchored neighbours
    for (let j = 0; j < times.length; j++) {
      if (pinned[j]) continue;
      let p0 = j - 1; while (p0 >= 0 && !pinned[p0]) p0--;
      let p1 = j + 1; while (p1 < times.length && !pinned[p1]) p1++;
      const ta = p0 >= 0 ? times[p0] : Math.min(lead, (p1 < times.length ? times[p1] : dur) * .5), tb = p1 < times.length ? times[p1] : Math.max(ta + .3, dur * .9);
      const lo = p0 >= 0 ? p0 : -1, hi = p1;
      times[j] = p0 >= 0 ? ta + (tb - ta) * (j - lo) / (hi - lo) : lerp(ta, tb, j / Math.max(1, hi));
    }
    for (let j = 1; j < times.length; j++) if (times[j] < times[j - 1] + .3) times[j] = times[j - 1] + .3;
  }
  // nothing moves while the opening is still being drawn on: steps start once the draw-on has finished
  if (minT > 0 && times.length && times[0] < minT) { times[0] = minT; for (let j = 1; j < times.length; j++) if (times[j] < times[j - 1] + .3) times[j] = times[j - 1] + .3; }
  const durs = times.map((t, j) => { const nx = j + 1 < times.length ? times[j + 1] : dur; return clamp((nx - t) * .92, .3, want[j]); });
  // a scene that only talks about the current state (no step of its own): its emphasis lands on the word that names it
  let payT = Math.min(.4, dur * .1);
  if (!idx.length) { const W = msWords(sc), keys = msKeys(steps[Math.max(0, base)] || {}); for (const w of W) if (w.s > .15 && msHit(keys, w.w)) { payT = w.s - .25; break; } }
  return lt => {
    let k = -1; for (let j = 0; j < times.length; j++) if (step(lt, times[j])) k = j;
    if (k < 0) return { cur: Math.max(0, base), prev: Math.max(0, base), p: 1, praw: 1, t0: 0, t1: times.length ? times[0] : dur, d: 0, k, times, durs, payT, idx, base: Math.max(0, base) };
    const pr = P(lt, times[k], durs[k]);
    return { cur: idx[k], prev: k > 0 ? idx[k - 1] : Math.max(0, base), p: moSmooth(pr), praw: pr, t0: times[k], t1: k + 1 < times.length ? times[k + 1] : dur, d: durs[k], tp: k > 0 ? times[k - 1] : 0, dp: k > 0 ? durs[k - 1] : 0, k, times, durs, last: k === times.length - 1, payT, idx, base: Math.max(0, base) };
  };
}
// ---------- shared layout: title, subtitle, readout, diagram, state line, note ----------
// ext (per type): cam(v, state) → focus box for the camera (null = whole diagram); live(v, s, sp, p) → readout text while
// a continuous process runs (numbers update every frame); create: {ox, oy, order} for the draw-on intro.
function msFrame(root, v, sc, ctx, steps, draw, ext = {}) {
  root.classList.add('full');
  const mo = (v.motion && typeof v.motion === 'object') ? v.motion : {};
  // layout a|b|c (where the readout sits, alignment) × titleStyle classic|kicker|rule: same theme, different faces
  const lay = ['a', 'b', 'c'].includes(v.layout) ? v.layout : 'a', ts = ['classic', 'kicker', 'rule'].includes(v.titleStyle) ? v.titleStyle : 'classic';
  const box = h('div', `ms-root ${VERT ? 'ms-vert' : 'ms-land'} ms-lay-${lay} ms-ts-${ts}${ext.cls ? ' ' + ext.cls : ''}`, root);
  box.style.setProperty('--k', (Math.min(W, H) / 1080) + 'px');
  const hd = h('div', 'ms-head', box);
  const kick = v.kicker && ts === 'kicker' ? h('div', 'ms-kick', hd, rich(msStr(v.kicker, 40))) : null;
  const ttl = v.title ? h('div', 'ms-title', hd, rich(msStr(v.title, 60))) : null;
  const sub = v.subtitle ? h('div', 'ms-sub', hd, rich(msStr(v.subtitle, 90))) : null;
  const rd = h('div', 'ms-read', box);
  // the diagram is seen through a 2D camera: the SVG viewBox (vector, so everything stays crisp while it moves)
  const stage = h('div', 'ms-stage', box), cam = h('div', 'ms-cam', stage);
  const vb = { viewBox: `0 0 ${MS_DW} ${MS_DH}`, preserveAspectRatio: 'xMidYMid meet' };
  const svg = svgEl('svg', { class: 'ms-svg', ...vb }, cam);
  const fx = svgEl('svg', { class: 'ms-svg ms-fx', ...vb }, cam);
  const scratch = svgEl('svg', { class: 'ms-svg ms-scratch', ...vb, style: 'visibility:hidden' }, cam);
  const uid = 'ms' + (msUid++), FC = new Map();
  // focus of a settled step: drawn once into a hidden scratch svg, so it is the same however the timeline is visited
  const focusOf = idx => {
    if (FC.has(idx)) return FC.get(idx);
    let f = null;
    try {
      const S1 = steps[idx] || steps[0];
      MS_Z = 1; MS_DH = DH; scratch.innerHTML = draw(S1, S1, 1, 1, uid + 'f', 0, { p: 1, praw: 1, k: -1, t0: 0, t1: 0, d: 0, idle: 0, gt: 0, pay: 0, scratch: 1 });
      for (const c of ['--ms-hot', '--ms-v', '--ms-ok', '--ms-a', '--ms-no']) {
        const els = [...scratch.querySelectorAll(`rect[style*="${c})"],circle[style*="${c})"],path[style*="fill:var(${c})"]` + (c === '--ms-no' ? `,line[style*="${c})"]` : ''))].filter(e => !/opacity:0\.0/.test(e.getAttribute('style')));
        if (!els.length) continue;
        const bb = els.map(e => { try { const b = e.getBBox(), m = e.getCTM(), r = scratch.getCTM(); if (!m || !r) return b; const M = r.inverse().multiply(m); const pts = [[b.x, b.y], [b.x + b.width, b.y + b.height]].map(([x, y]) => [M.a * x + M.c * y + M.e, M.b * x + M.d * y + M.f]); return { x: Math.min(pts[0][0], pts[1][0]), y: Math.min(pts[0][1], pts[1][1]), width: Math.abs(pts[1][0] - pts[0][0]), height: Math.abs(pts[1][1] - pts[0][1]) }; } catch (er) { return null; } }).filter(b => b && (b.width * b.height > 30 || b.width + b.height > 20));
        if (!bb.length) continue;
        let x0 = Math.min(...bb.map(b => b.x)), y0 = Math.min(...bb.map(b => b.y)), x1 = Math.max(...bb.map(b => b.x + b.width)), y1 = Math.max(...bb.map(b => b.y + b.height));
        if ((x1 - x0) * (y1 - y0) > MS_DW * MS_DH * .12) { const b0 = bb.reduce((a, b) => b.width * b.height > a.width * a.height ? b : a); [x0, y0, x1, y1] = [b0.x, b0.y, b0.x + b0.width, b0.y + b0.height]; }
        if ((x1 - x0) * (y1 - y0) > MS_DW * MS_DH * .12) continue;
        f = { x: x0, y: y0, w: x1 - x0, h: y1 - y0, round: els.every(e => e.tagName === 'circle'), role: c };
        break;
      }
      if (!f && idx === 0) { const b = scratch.getBBox(); if (b.width > 20) f = { x: b.x, y: b.y, w: b.width, h: b.height, all: 1 }; }  // opening: frame the whole diagram
      scratch.innerHTML = '';
    } catch (e) { }
    FC.set(idx, f); return f;
  };
  const st = h('div', 'ms-state', box), nt = h('div', 'ms-note', box);
  // vertical: a long title / subtitle shrinks to stay on one line (title to 60 px, subtitle to 36 px at most), and the
  // text under the stage keeps one height for the whole scene (its tallest step), so the stage never resizes mid-scene
  // and is as tall as the frame allows
  if (VERT) msFitVert(box, stage, [kick, ttl, sub], [[rd, 'read', 'readout'], [st, 'cap', 'caption'], [nt, 'note', 'note']], steps, v);
  // the diagram's design height follows the stage's aspect (vertical), so the drawing fills the stage
  const DH = VERT && stage.offsetWidth > 10 ? clamp(Math.round(MS_DW * stage.offsetHeight / stage.offsetWidth), 560, 1300) : MS_DH0;
  MS_DH = DH;
  for (const e of [svg, fx, scratch]) e.setAttribute('viewBox', `0 0 ${MS_DW} ${DH}`);
  // a thin progress line above the title: how far through the whole short we are (vertical, on unless "progress": false)
  const prog = VERT && v.progress !== false && TL && TL.total > 0 ? h('div', 'ms-prog', box, '<span></span>') : null;

  // frame 0 is the feed thumbnail: the first scene of a vertical short opens on the finished diagram ("where this ends"),
  // which is then UN-drawn and the opening state drawn on (DrawBorderThenFill). "teaser": false opts out.
  const first = !(sc.start > 0) && msWindow(steps, v)[0] === 0;
  const teaser = VERT && v.teaser !== false && first && steps.length > 2;
  const intro = first && mo.create !== false;   // the opening state is drawn on, never just "there"
  const hero = steps[steps.length - 1];
  const camOf = s => ext.cam && mo.camera !== 'off' && mo.camera !== 'wide' ? ext.cam(v, s) : null;
  const cams = new Map(), camFor = i => { if (!cams.has(i)) cams.set(i, moCam(camOf(steps[i] || steps[0]), { zmax: ext.zmax ?? 1.6 })); return cams.get(i); };
  // title / subtitle / kicker are written on in the opening scene (static on frame 0 when it is the thumbnail)
  const wTitle = intro && !teaser ? [kick, ttl, sub].filter(Boolean).map(e => moWriteEl(e)) : [];
  const mRd = moTextMorph(rd, s => rich(msStr(s, 140))), mSt = moTextMorph(st, s => rich(msStr(s, 140))), mNt = moTextMorph(nt, s => rich(msStr(s, 140)));
  const iStart = teaser ? .25 : 0, iUn = teaser ? .45 : 0, iDraw = Math.min(1.5, Math.max(.8, (sc.dur || 4) * .3));
  const clock = msClock(steps, v, sc, intro ? iDraw : 0);
  const A = .045;   // idle push: the camera leans 4.5 % toward what matters while a step holds
  const gt0 = (ctx && ctx.t0) || 0;
  const emph = mo.emphasis || 'circumscribe';
  return lt => {
    live(0, Math.max(.5, sc.dur || 4) + .5);   // always in gentle motion: every frame is drawn
    MS_DH = DH;
    if (prog) { const q = clamp((gt0 + lt) / TL.total); if (prog.__q !== q) { prog.__q = q; prog.firstChild.style.transform = `scaleX(${q.toFixed(4)})`; } }
    const c = clock(lt), S0 = steps[c.cur] || steps[0], Sp = steps[c.prev] || S0;
    // settle envelope: 1 while a step holds, 0 while one moves (idle motions fade out of the way of real changes)
    const s0 = c.k < 0 ? 0 : c.t0 + c.d, nextT = c.k + 1 < c.times.length ? c.times[c.k + 1] : Infinity;
    const idle = c.k >= 0 && lt < s0 ? 0 : clamp(Math.min(c.k < 0 ? 1 : (lt - s0) / .35, (nextT - lt) / .35));
    c.idle = idle; c.gt = gt0 + lt; c.lt = lt; c.hold0 = s0;
    c.isLast = c.cur === steps.length - 1;
    const stepless = !c.times.length && !first, ps0 = stepless ? c.payT : s0;
    c.pay = (mo.payoff || (c.isLast && c.k >= 0)) && (c.k >= 0 || stepless) ? moSmooth(P(lt, ps0 + .05, 1.1)) : 0;
    // camera: eased between the previous and the current step's focus, plus the idle lean
    // the camera runs on its own chained clock: each move takes at least 0.9 s and starts from wherever the previous
    // move is at that moment, so quick steps never make it jump or whip
    const camAt = (k, depth) => {
      if (k < 0 || depth > 4) return camFor(k < 0 ? c.base : c.idx[k]);
      const A1 = camFor(c.idx[k]), A0 = camFor(k > 0 ? c.idx[k - 1] : c.base), zr = Math.abs(Math.log((A0.w || 1) / (A1.w || 1)));
      const pc = moSmooth(P(lt, c.times[k], Math.max(c.durs[k], .9, .6 + 1.4 * zr)));   // big zooms take longer
      return pc >= 1 ? A1 : moCamLerp(camAt(k - 1, depth + 1), A1, pc);
    };
    let C = camAt(c.k, 0);
    const f = focusOf(c.cur), fp = focusOf(c.prev);
    // the lean grows over a hold and is released during the next move, starting from wherever the hold left it
    // (a hold shorter than the grow time must not leave a jump at the next step)
    const holdPull = (k, at) => {
      // it eases over the whole hold (zero speed at both ends); a hold under 0.6 s gets no lean at all
      const grow = (h0, t1) => t1 - h0 < .6 ? 0 : moSmooth(clamp((at - h0) / (t1 - h0)));
      if (k < 0) { const t1 = c.times.length ? c.times[0] : (sc.dur || 4); return first ? grow(teaser ? 1.3 : iDraw, t1) : 1; }
      return grow(c.times[k] + c.durs[k], k + 1 < c.times.length ? c.times[k + 1] : Math.max(sc.dur || 4, c.times[k] + c.durs[k] + 2));
    };
    let pull;
    if (c.k < 0) pull = holdPull(-1, lt);
    else if (lt < s0) pull = holdPull(c.k - 1, c.times[c.k]) * (1 - c.p);
    else pull = holdPull(c.k, lt);
    if (mo.camera === 'off') pull = 0;
    const fo = c.k >= 0 && lt < s0 ? fp : f;
    if (pull > 1e-4 && fo) {
      const lean = q => { const z = 1 + A * pull * q * (fo.all ? .7 : 1), cx = clamp(fo.x + fo.w / 2, C.x, C.x + C.w), cy = clamp(fo.y + fo.h / 2, C.y, C.y + C.h);
        return { x: cx - (cx - C.x) / z, y: cy - (cy - C.y) / z, w: C.w / z, h: C.h / z }; };
      // ext.keep: a box that must stay in frame (e.g. every node of a graph): the lean is cut back until it fits
      const K = ext.keep ? ext.keep(v, S0) : null, fits = B => !K || (B.x <= K.x + .5 && B.y <= K.y + .5 && B.x + B.w >= K.x + K.w - .5 && B.y + B.h >= K.y + K.h - .5);
      let q = 1, L = lean(1); while (q > 0 && !fits(L)) { q = Math.max(0, q - .125); L = lean(q); }
      C = L;
    }
    MS_Z = MS_DW / C.w;
    const vbs = moViewBox(C); if (svg.__vb !== vbs) { svg.__vb = vbs; svg.setAttribute('viewBox', vbs); fx.setAttribute('viewBox', vbs); }
    let out = '';
    try {
      if (teaser && c.k < 0 && lt < iUn) out = draw(hero, hero, 1, 1, uid, lt, c);
      else out = draw(S0, Sp, c.p, c.praw, uid, lt, c);
    } catch (e) { if (!msFrame.err) { msFrame.err = 1; (window.__errors || []).push(`mathshort ${v.type}: ${e.message}`); console.error(e); } }
    // draw-on: teaser un-draws the finished diagram (fast), then the opening state is drawn on
    let ia = 1;
    if (intro) {
      if (teaser && lt < iUn) ia = 1 - moSmooth(P(lt, iStart, iUn - iStart));
      else ia = P(lt, iUn, iDraw);
    }
    if (out !== svg.__o || ia < 1 || svg.__ia < 1) { svg.__o = out; svg.innerHTML = out; svg.__ia = ia; if (ia < 1) moCreate(svg, ia, (typeof ext.create === 'function' ? ext.create() : ext.create) || {}); }
    // emphasis layer: one Circumscribe after a step settles on something hot; the payoff gets Flash + FocusOn
    let e = '';
    if ((c.k >= 0 || stepless) && f && !f.all && emph !== 'none') {
      const ep = P(lt, ps0 + .1, 1.0), long = c.t1 - s0 > 1.3;
      if (c.pay > 0 && (c.isLast || mo.payoff)) {
        const cx = f.x + f.w / 2, cy = f.y + f.h / 2, r = Math.max(f.w, f.h) / 2;
        // FocusOn only for a compact target (a disc over a big one reads as the panel flashing grey)
        if (r < 150) e += moFocusOn(cx, cy, r, P(lt, ps0, 1.2));
        e += moFlash(cx, cy, r + 12, P(lt, ps0 + .1, .9), 'var(--ms-hot)', { len: Math.max(26, r * .6) });
      } else if (stepless && /hot|ok|v/.test(f.role || '')) e += moCircumscribe(f, ep, 'var(--ms-hot)', 3.2 * MS_SW / Math.pow(MS_Z, .75), f.round, 14);
      else if (long && (S0.g || S0.do) && /hot|ok/.test(f.role || '')) {
        const kind = S0.do || emph;
        if (kind === 'flash') e += moFlash(f.x + f.w / 2, f.y + f.h / 2, Math.max(f.w, f.h) / 2 + 10, ep);
        else if (kind === 'focus') e += moFocusOn(f.x + f.w / 2, f.y + f.h / 2, Math.max(f.w, f.h) / 2, ep);
        else e += moCircumscribe(f, ep, 'var(--ms-hot)', 3.2 * MS_SW / Math.pow(MS_Z, .75), f.round, 14);
      }
    }
    // an emphasis still running when the next step starts fades out over 0.3 s instead of vanishing
    const eFade = clamp((nextT - lt) / .3);
    if (e && eFade < 1) e = eFade > .01 ? `<g style="opacity:${eFade.toFixed(3)}">${e}</g>` : '';
    if (fx.__o !== e) { fx.__o = e; fx.innerHTML = e; }
    // text: matching tokens slide, numbers roll, new words are written on
    const q = c.k >= 0 ? P(lt, c.t0, clamp(c.d, .45, .8)) : 1;
    const lv = ext.live && c.k >= 0 && c.praw < 1 ? ext.live(v, S0, Sp, c.p, c) : null;
    if (lv != null) { const html = rich(msStr(lv, 140)); if (rd.__lv !== html) { rd.__lv = html; rd.innerHTML = html; mRd.reset(); } }
    else { if (rd.__lv) { rd.__lv = null; mRd.reset(); } mRd(S0.read || v.readout || '', Sp.read || v.readout || '', q, c.k >= 0); }
    mSt(S0.cap || v.caption || '', (c.k < 0 && intro) ? '' : (Sp.cap || v.caption || ''), c.k < 0 && intro ? P(lt, iUn + .2, .9) : q, c.k >= 0);
    mNt(S0.note || v.note || '', (c.k < 0 && intro) ? '' : (Sp.note || v.note || ''), c.k < 0 && intro ? P(lt, iUn + .4, .9) : q, c.k >= 0);
    if (wTitle.length) wTitle.forEach((w, i) => w(P(lt, .05 + i * .25, 1.0)));
  };
}
// vertical text fitting (build time, deterministic): a long title / subtitle shrinks to stay on one line; the text under
// the stage keeps one height for the whole scene (its tallest step), so the stage never resizes mid-scene; and if the
// stage would get less than 56 % of the frame height, every text block steps down together (to fixed floors: title 60,
// subtitle 34, readout 38, state 46, note 28 px at 1080 wide) until it does.
const MS_STAGE_MIN = .562;
function msFitVert(box, stage, head, rows, steps, v) {
  const k1 = Math.min(W, H) / 1080, fs = e => parseFloat(getComputedStyle(e).fontSize), setF = (e, x) => { e.style.fontSize = x.toFixed(2) + 'px'; };
  const [kick, ttl, sub] = head;
  const oneLine = (el, lo) => { if (!el || !el.textContent.trim()) return; let f = fs(el); while (el.offsetHeight >= f * 1.75 && f > lo * k1) { f = Math.max(lo * k1, f - 2 * k1); setF(el, f); } };
  oneLine(ttl, 60); oneLine(sub, 34);
  const fixRows = () => {
    for (const [el, fld, vf] of rows) {
      let mh = 0; el.style.minHeight = '0px';
      for (const s of steps) { const t = s[fld] || v[vf] || ''; if (!t) continue; el.innerHTML = rich(msStr(t, 140)); mh = Math.max(mh, el.offsetHeight); }
      el.innerHTML = ''; el.style.minHeight = '';
      if (mh > 0) { box.style.setProperty('--ms-h-' + (fld), Math.ceil(mh) + 'px'); box.classList.add('ms-has-' + fld); }
    }
  };
  fixRows();
  // the text under the stage scales through --ms-ts (CSS: each block has its own floor); the morphs own those elements'
  // style attributes, so their sizes are never set inline
  const floor = [[kick, 26], [ttl, 60], [sub, 34]];
  let ts = 1;
  for (let n = 0; n < 14 && stage.offsetHeight < MS_STAGE_MIN * H; n++) {
    for (const [el, lo] of floor) { if (!el) continue; const f = fs(el), g = Math.max(lo * k1, f * .95); if (g < f - .01) setF(el, g); }
    ts *= .95; box.style.setProperty('--ms-ts', ts.toFixed(4));
    fixRows();
  }
}
let MS_Z = 1;   // current camera zoom (stroke widths thin a little as the camera moves in, so lines keep their weight)
const msMk = (type, init, gen, apply, draw, ext) => (root, v, sc, ctx) => {
  const D = Array.isArray(v.steps) && v.steps.length ? v.steps : gen(v, init);
  return msFrame(root, v, sc, ctx, msSnap(init, D, apply), (s, sp, p, praw, uid, lt, c) => draw(v, init, s, sp, p, praw, uid, lt, c), ext);
};

// =====================================================================================================
// algo_array — search / sort over an array: pointers, compares, swaps, discarded ranges
// steps: {ptr:{name:index|null}, hl:{index:role}, mk:{index:role}, dead:[a,b], swap:[i,j], lift:index|null, set:{index:value}, cap, read, note}
// roles: hot (looking at it) ok (found / in place) no (rejected) a (active) v (pivot) dead (thrown away)
// =====================================================================================================
function msArrInit(v) {
  let vals = asArr(v.values ?? v.array ?? v.data).slice(0, 24).map(x => (typeof x === 'number' ? x : (Number.isFinite(+x) && String(x).trim() !== '' ? +x : msStr(x, 6))));
  if (!vals.length) vals = [3, 8, 15, 21, 30, 42, 57, 67, 88];
  if (/binary|two_?pointer|pair/.test(String(v.algo || '')) && vals.every(x => typeof x === 'number')) vals = vals.slice().sort((a, b) => a - b);
  return { ord: vals.map((_, i) => i), val: vals, ptr: {}, hl: [], mk: vals.map(() => ''), lift: null };
}
function msArrApply(s, d) {
  const n = s.ord.length, ix = k => clamp(Math.round(+k), 0, n - 1);
  s.hl = [];
  if (d.hl) Object.entries(d.hl).forEach(([k, r]) => { s.hl[ix(k)] = String(r); });
  if (d.mk) Object.entries(d.mk).forEach(([k, r]) => { s.mk[ix(k)] = String(r || ''); });
  if (Array.isArray(d.dead)) for (let i = ix(d.dead[0]); i <= ix(d.dead[1] ?? d.dead[0]); i++) s.mk[i] = 'dead';
  if (Array.isArray(d.swap)) { const [i, j] = [ix(d.swap[0]), ix(d.swap[1])]; [s.ord[i], s.ord[j]] = [s.ord[j], s.ord[i]]; }
  if (d.set) Object.entries(d.set).forEach(([k, x]) => { s.val[s.ord[ix(k)]] = typeof x === 'number' ? x : msStr(x, 6); });
  if (d.lift !== undefined) s.lift = d.lift == null ? null : s.ord[ix(d.lift)];
  if (d.ptr) Object.entries(d.ptr).forEach(([k, x]) => { const name = msStr(k, 6); if (x == null) delete s.ptr[name]; else s.ptr[name] = clamp(+x, -1, n); });
  if (d.pcol) s.pcol = { ...(s.pcol || {}), ...d.pcol };
  return s;
}
function msArrGen(v, S) {
  const a = S.val.slice(), n = a.length, algo = String(v.algo || 'binary_search').toLowerCase().replace(/[\s-]/g, '_'), D = [];
  const t = v.target != null ? +v.target : a[Math.min(n - 1, Math.floor(n * .7))];
  if (algo === 'binary_search' || algo === 'binary') {
    let lo = 0, hi = n - 1, k = 0, found = false;
    D.push({ ptr: { lo, hi }, cap: `find **${t}**`, read: `lo = ${lo}   hi = ${hi}`, note: `${n} sorted numbers` });
    while (lo <= hi && k < 12) {
      k++; const mid = (lo + hi) >> 1;
      D.push({ g: 1, ptr: { mid }, hl: { [mid]: 'hot' }, cap: `check the middle: **${a[mid]}**`, read: `lo = ${lo}   mid = ${mid}   hi = ${hi}`, note: `step ${k} — ${hi - lo + 1} left to search` });
      if (a[mid] === t) { D.push({ hl: {}, mk: { [mid]: 'ok' }, cap: `${a[mid]} = ${t} → found it`, note: `found in ${k} step${k > 1 ? 's' : ''}` }); found = true; break; }
      if (a[mid] < t) { D.push({ hl: { [mid]: 'no' }, cap: `${a[mid]} < ${t} → go right` }); D.push({ dead: [lo, mid], ptr: { lo: mid + 1, mid: null }, cap: `drop ${mid - lo + 1}, keep ${hi - mid}`, read: `lo = ${mid + 1}   hi = ${hi}` }); lo = mid + 1; }
      else { D.push({ hl: { [mid]: 'no' }, cap: `${a[mid]} > ${t} → go left` }); D.push({ dead: [mid, hi], ptr: { hi: mid - 1, mid: null }, cap: `drop ${hi - mid + 1}, keep ${mid - lo}`, read: `lo = ${lo}   hi = ${mid - 1}` }); hi = mid - 1; }
    }
    if (!found) D.push({ g: 1, cap: `${t} is not in the list`, note: `it would go at index ${lo}` });
  } else if (algo === 'linear_search' || algo === 'linear') {
    D.push({ ptr: { i: 0 }, cap: `find **${t}**`, read: 'checks = 0', note: `${n} numbers, in any order` });
    for (let i = 0; i < n; i++) {
      D.push({ g: i % 3 === 0 ? 1 : 0, ptr: { i }, hl: { [i]: 'hot' }, read: `checks = ${i + 1}`, cap: a[i] === t ? `${a[i]} = ${t} → found it` : `${a[i]} ≠ ${t}`, mk: a[i] === t ? { [i]: 'ok' } : { [i]: 'dead' } });
      if (a[i] === t) break;
      if (i === n - 1) D.push({ cap: `${t} is not here`, note: `${n} checks for nothing` });
    }
  } else if (algo === 'bubble_sort' || algo === 'bubble') {
    let sw = 0, cmp = 0;
    D.push({ cap: 'sort by swapping neighbours', read: 'compares = 0   swaps = 0' });
    for (let i = 0; i < n - 1; i++) {
      let any = false;
      for (let j = 0; j < n - 1 - i; j++) {
        cmp++;
        const big = a[j] > a[j + 1];
        D.push({ g: j === 0 ? 1 : 0, ptr: { j }, hl: { [j]: 'hot', [j + 1]: 'hot' }, cap: big ? `${a[j]} > ${a[j + 1]} → swap` : `${a[j]} ≤ ${a[j + 1]} → keep`, read: `compares = ${cmp}   swaps = ${sw}`, note: `pass ${i + 1}` });
        if (big) { sw++; any = true; [a[j], a[j + 1]] = [a[j + 1], a[j]]; D.push({ swap: [j, j + 1], hl: { [j]: 'a', [j + 1]: 'a' }, read: `compares = ${cmp}   swaps = ${sw}` }); }
      }
      D.push({ ptr: { j: null }, mk: { [n - 1 - i]: 'ok' }, cap: `**${a[n - 1 - i]}** bubbled to its spot` });
      if (!any) { const mk = {}; for (let q = 0; q < n; q++) mk[q] = 'ok'; D.push({ g: 1, mk, cap: 'a pass with no swaps → sorted' }); break; }
      if (i === n - 2) D.push({ g: 1, mk: { 0: 'ok' }, cap: 'sorted' });
    }
  } else if (algo === 'selection_sort' || algo === 'selection') {
    let cmp = 0;
    D.push({ cap: 'find the smallest, put it first', read: 'compares = 0' });
    for (let i = 0; i < n - 1; i++) {
      let m = i;
      D.push({ g: 1, ptr: { i, min: i }, hl: { [i]: 'hot' }, cap: `smallest so far: **${a[i]}**`, note: `round ${i + 1}` });
      for (let j = i + 1; j < n; j++) {
        cmp++;
        if (a[j] < a[m]) { m = j; D.push({ ptr: { j, min: m }, hl: { [j]: 'hot' }, cap: `${a[j]} is smaller → new min`, read: `compares = ${cmp}` }); }
        else D.push({ ptr: { j }, hl: { [j]: 'no', [m]: 'hot' }, cap: `${a[j]} ≥ ${a[m]}`, read: `compares = ${cmp}` });
      }
      if (m !== i) { [a[i], a[m]] = [a[m], a[i]]; D.push({ swap: [i, m], ptr: { j: null, min: i }, hl: { [i]: 'a', [m]: 'a' }, cap: `swap **${a[i]}** to the front` }); }
      D.push({ mk: { [i]: 'ok' }, ptr: { j: null }, cap: `${a[i]} is in place` });
    }
    D.push({ g: 1, mk: { [n - 1]: 'ok' }, ptr: { i: null, min: null }, cap: 'sorted' });
  } else if (algo === 'insertion_sort' || algo === 'insertion') {
    let sh = 0;
    D.push({ mk: { 0: 'ok' }, cap: 'the first card is a sorted hand of one', read: 'shifts = 0' });
    for (let i = 1; i < n; i++) {
      const key = a[i]; let j = i;
      D.push({ g: 1, lift: i, ptr: { key: i }, hl: { [i]: 'hot' }, cap: `pick up **${key}**`, note: `card ${i + 1} of ${n}` });
      while (j > 0 && a[j - 1] > key) { sh++; D.push({ swap: [j - 1, j], ptr: { key: j - 1 }, lift: j - 1, hl: { [j - 1]: 'hot', [j]: 'a' }, cap: `${a[j - 1]} > ${key} → shift right`, read: `shifts = ${sh}` }); [a[j - 1], a[j]] = [a[j], a[j - 1]]; j--; }
      const mk = {}; for (let q = 0; q <= i; q++) mk[q] = 'ok';
      D.push({ lift: null, ptr: { key: null }, mk, cap: j > 0 ? `${a[j - 1]} ≤ ${key} → drop it here` : `${key} goes first` });
    }
    D.push({ g: 1, cap: 'sorted' });
  } else if (algo === 'two_pointer' || algo === 'two_sum' || algo === 'pair_sum') {
    let L = 0, R = n - 1, k = 0;
    D.push({ ptr: { L, R }, pcol: { L: 'a', R: 'a' }, cap: `two numbers that add to **${t}**`, read: `target = ${t}` });
    while (L < R && k < 20) {
      k++; const s = a[L] + a[R];
      D.push({ g: 1, ptr: { L, R }, hl: { [L]: 'hot', [R]: 'hot' }, read: `${a[L]} + ${a[R]} = ${s}`, cap: s === t ? `${s} = ${t} → done` : s < t ? `${s} < ${t} → move L right` : `${s} > ${t} → move R left` });
      if (s === t) { D.push({ mk: { [L]: 'ok', [R]: 'ok' }, cap: `found in ${k} steps, not ${n * (n - 1) / 2}` }); break; }
      if (s < t) { D.push({ dead: [L, L], ptr: { L: L + 1 } }); L++; } else { D.push({ dead: [R, R], ptr: { R: R - 1 } }); R--; }
    }
    if (L >= R) D.push({ cap: 'no pair adds up' });
  } else if (algo === 'partition' || algo === 'quick_partition') {
    const pv = a[n - 1]; let i = -1;
    D.push({ mk: { [n - 1]: 'v' }, ptr: { pivot: n - 1 }, pcol: { pivot: 'v' }, cap: `pivot = **${pv}**`, read: 'smaller | bigger' });
    for (let j = 0; j < n - 1; j++) {
      if (a[j] < pv) {
        i++; D.push({ g: j % 2 ? 0 : 1, ptr: { j }, hl: { [j]: 'hot' }, cap: `${a[j]} < ${pv} → left side` });
        [a[i], a[j]] = [a[j], a[i]];
        D.push({ swap: [i, j], mk: { [i]: 'ok', ...(i !== j ? { [j]: 'no' } : {}) }, ptr: { j }, read: `left side: ${i + 1}` });
      } else D.push({ g: j % 2 ? 0 : 1, ptr: { j }, hl: { [j]: 'hot' }, mk: { [j]: 'no' }, cap: `${a[j]} ≥ ${pv} → stays right` });
    }
    [a[i + 1], a[n - 1]] = [a[n - 1], a[i + 1]];
    D.push({ g: 1, swap: [i + 1, n - 1], mk: { [i + 1]: 'v', [n - 1]: 'no' }, ptr: { j: null, pivot: i + 1 }, cap: `pivot lands at index ${i + 1} — for good` });
  } else if (algo === 'kadane' || algo === 'max_subarray') {
    let cur = 0, best = -Infinity, bs = 0, be = 0, cs = 0;
    D.push({ cap: 'best run of neighbours?', read: 'cur = 0   best = —' });
    for (let i = 0; i < n; i++) {
      if (cur <= 0) { cur = a[i]; cs = i; } else cur += a[i];
      const nb = cur > best; if (nb) { best = cur; bs = cs; be = i; }
      const mk = {}; for (let q = 0; q < n; q++) mk[q] = q >= bs && q <= be ? 'ok' : (q < i ? 'dead' : '');
      D.push({ g: i % 3 === 0 ? 1 : 0, ptr: { i }, hl: { [i]: 'hot' }, mk, read: `cur = ${cur}   best = ${best}`, cap: cs === i && i > 0 ? `start fresh at ${a[i]}` : nb ? `new best: ${best}` : `add ${a[i]} → ${cur}` });
    }
    D.push({ g: 1, ptr: { i: null }, cap: `best sum = **${best}**`, note: 'one pass, no nested loops' });
  } else D.push({ cap: `unknown algo "${msStr(algo, 20)}"` });
  return D;
}
// layout of one array state. Binary search "compacts": the live window re-spaces to fill the width (cells grow as the
// search narrows — the camera zooming in), and thrown-away cells continue the row outward, sliding off as they fade.
function msArrLayout(v, st, n, bars) {
  const compact = !bars && (v.compact ?? /binary/.test(String(v.algo || 'binary_search')));
  const role = i => st.hl[i] || st.mk[i] || '';
  let act = []; for (let i = 0; i < n; i++) if (!compact || role(i) !== 'dead') act.push(i);
  if (!act.length) act = Array.from({ length: n }, (_, i) => i);
  const na = act.length, rows = !bars && na > 9 && VERT ? 2 : 1, cols = Math.ceil(na / rows);
  const cw = Math.min(compact ? 190 : 150, (MS_DW - 20) / cols), sz = cw * .88, x0 = (MS_DW - cw * cols) / 2 + cw / 2;
  const showIdx = !bars && cw >= 70, lane = 2 * 78 + 20, rowH = sz + (showIdx ? 46 : 10) + lane;
  const top = bars ? 0 : Math.max(sz * .7, (MS_DH - rows * rowH) / 2 + sz / 2);
  const pos = [];
  act.forEach((i, k) => { pos[i] = { x: x0 + (k % cols) * cw, y: bars ? MS_DH * .66 : top + Math.floor(k / cols) * rowH }; });
  const a0 = act[0], a1 = act[na - 1];
  const at = i => {   // any slot, also -1 / n / thrown-away ones: continue the row outward
    if (i >= 0 && i < n && pos[i]) return pos[i];
    if (i < a0) return { x: pos[a0].x - (a0 - i) * cw - (compact ? cw * .5 : 0), y: pos[a0].y, out: 1 };
    if (i > a1) return { x: pos[a1].x + (i - a1) * cw + (compact ? cw * .5 : 0), y: pos[a1].y, out: 1 };
    let j = i; while (j > a0 && !pos[j]) j--; return { ...pos[j], out: 1 };
  };
  return { at, cw, sz, showIdx, compact, laneY: i => at(i).y + (bars ? 92 : sz / 2 + (showIdx ? 46 : 10) + 30) };
}
function msArrDraw(v, S0, s, sp, p, praw, uid, lt, c) {
  const n = s.ord.length, bars = v.view === 'bars' || (v.view == null && /sort|partition/.test(String(v.algo || '')));
  const L1 = msArrLayout(v, s, n, bars), L0 = msArrLayout(v, sp, n, bars);
  const nums = s.val.filter(x => typeof x === 'number'), vmax = Math.max(1, ...nums.map(Math.abs));
  const Lc = Math.max(1, ...s.val.map(x => String(x).length));
  const fsOf = sz => Math.min(sz * .5, sz * .92 / (Lc * .62 + .2));   // mono digits are ~.6 em wide: as big as the cell allows
  const sz = lerp(L0.sz, L1.sz, p), fs = fsOf(sz), idle = c.idle || 0, gt = c.gt || 0;
  const found = s.mk.some(r => r === 'ok') && c.isLast, pay = found ? (c.pay || 0) : 0;
  const posP = {}; sp.ord.forEach((id, i) => posP[id] = i);
  let o = '', top = '';
  s.ord.forEach((id, i) => {
    const ip = posP[id] ?? i, A = L0.at(ip), B = L1.at(i), moved = ip !== i;
    const x = lerp(A.x, B.x, p), cy = lerp(A.y, B.y, p);
    const lifted = (s.lift === id ? 1 : 0), liftedP = (sp.lift === id ? 1 : 0), lf = lerp(liftedP, lifted, p);
    // swaps travel on arcs (one over, one under), lifted cards ride above the row
    const y = cy - lf * sz * 1.25 - (moved && !lf ? Math.sin(Math.PI * p) * sz * .7 * (i > ip ? 1 : -1) : 0);
    const role = s.hl[i] || s.mk[i] || '', rp = sp.hl[ip] || sp.mk[ip] || '';
    const dead = role === 'dead', deadP = rp === 'dead';
    // opacity: compact mode throws dead cells away (they slide off and fade); otherwise they dim in place
    const gone = L1.compact ? 0 : .36, op0 = deadP ? gone : 1, op1 = dead ? gone : 1;
    let op = lerp(op0, op1, p) * lerp(1, role === 'ok' ? 1 : .35, pay);
    if (op <= .004) { return; }
    const colOf = r => r === 'dead' ? 'mut' : !r ? 'fg' : r;
    const col = msMx(colOf(rp), colOf(role), p);
    const fillR = r => r && r !== 'dead' ? r : 'fg', foOf = r => r && r !== 'dead' ? .34 : r === 'dead' ? 0 : .05;
    const fill = msMx(fillR(rp), fillR(role), p), fo = lerp(foOf(rp), foOf(role), p), w = lerp(rp && !deadP ? 3.4 : 2, role && !dead ? 3.4 : 2, p);
    // emphasis on arrival: Indicate (scale 1.2, there and back) when a cell becomes "hot", a bigger bump + Flash when found,
    // a wiggle when rejected; the cell being looked at breathes gently while the narration talks about it
    let k = 1, rot = 0, fl = '';
    if (role !== rp && c.k >= 0 && !c.scratch) {
      if (role === 'hot') k = moIndicate(praw, 1.18).k;
      else if (role === 'ok') { k = moIndicate(praw, 1.28).k; fl = moFlash(x, y, sz * .62, praw, 'var(--ms-ok)', { len: sz * .38, w: msW(2.4) }); }
      else if (role === 'no') rot = 7 * moRate.wiggle(praw, 4);
    }
    if (role === 'hot' && idle > 0) k *= 1 + .05 * Math.sin(2 * Math.PI * gt / 1.6) * idle;
    if (role === 'ok' && pay > 0) k *= 1 + .12 * moSmooth(pay);
    const val = s.val[id], tcol = msMx(rp && !deadP ? 'fg' : colOf(rp), role && !dead ? 'fg' : colOf(role), p);
    const sc_ = lerp(A.out ? .8 : 1, B.out ? .8 : 1, p);
    let g = `<g transform="translate(${msR(x)},${msR(y)}) rotate(${msR(rot)}) scale(${(k * sc_).toFixed(4)})">`;
    if (bars && typeof val === 'number') {
      const bh = Math.max(6, (Math.abs(val) / vmax) * MS_DH * .5);
      g += msRect(-sz * .4, -bh - lf * 24, sz * .8, bh, { s: col, fill, fo: fo + (role ? .11 : .05), w, op, rx: 4 });
      g += msTx(0, 40, String(val), { size: fs * .8, c: tcol, op, weight: 500 });
    } else {
      g += msRect(-sz / 2, -sz / 2, sz, sz, { s: col, fill, fo, w, op: op * (role ? 1 : .9), rx: 8 });
      const inside = x - sz * .6 * k > 0 && x + sz * .6 * k < MS_DW;   // a cell sliding out of frame loses its label first
      if (inside || !B.out) g += msTx(0, 2, String(val), { size: fs, c: tcol, op, weight: 500 });
    }
    g += '</g>';
    if (role === 'ok' || role === 'hot') top += g + fl; else o += g + fl;
    if ((L1.showIdx || L0.showIdx) && x > sz * .5 && x < MS_DW - sz * .5) o += msTx(x, cy + sz / 2 + 26, String(i), { size: 35, c: 'mut', op: op * (dead ? .5 : .85) * lerp(L0.showIdx ? 1 : 0, L1.showIdx ? 1 : 0, p) });
  });
  // the live search window [lo, hi]: a bracket over the cells that shrinks with it; while the narration talks a pulse
  // runs along it (this is the part still in play)
  const win = st => st.ptr.lo != null && st.ptr.hi != null && st.ptr.lo <= st.ptr.hi ? [st.ptr.lo, st.ptr.hi] : null;
  const w1 = win(s), w0 = win(sp) || w1;
  if (w1 && !bars) {
    const ya = L0.at(w0[0]).y - L0.sz / 2 - 22, yb = L1.at(w1[0]).y - L1.sz / 2 - 22, yR0 = L0.at(w0[1]).y - L0.sz / 2 - 22, yR1 = L1.at(w1[1]).y - L1.sz / 2 - 22;
    const xa = lerp(L0.at(w0[0]).x - L0.sz / 2, L1.at(w1[0]).x - L1.sz / 2, p), xb = lerp(L0.at(w0[1]).x + L0.sz / 2, L1.at(w1[1]).x + L1.sz / 2, p);
    const split0 = Math.abs(ya - yR0) > 2, y1 = split0 ? yb : lerp(ya, yb, p), y2 = split0 ? yR1 : lerp(yR0, yR1, p), op = lerp(1, .3, pay) * (win(sp) && !split0 ? 1 : p * p);
    if (Math.abs(y1 - y2) < 2) {
      const d = `M${msR(xa)},${msR(y1 + 12)} L${msR(xa)},${msR(y1)} L${msR(xb)},${msR(y1)} L${msR(xb)},${msR(y1 + 12)}`;
      o += msPath(d, { s: 'a', w: 2.2, op: .8 * op });
      if (idle > 0 && !c.scratch) o += moPassingFlash(d, ((Math.max(0, lt - c.hold0) + .2) % 2.6) / 1.6, msC('a'), msW(6), .25);
    }
  }
  o += top;
  // pointers: big triangles + italic names, under their cell; they travel on a low arc between cells
  const pc = { mid: 'hot', i: 'hot', j: 'hot', key: 'hot', cur: 'hot', min: 'ok', pivot: 'v', ...(s.pcol || {}) };
  const names = Object.keys({ ...sp.ptr, ...s.ptr }), slots = {};
  names.forEach(nm => {
    const has = s.ptr[nm] != null, had = sp.ptr[nm] != null;
    const pi = has ? s.ptr[nm] : sp.ptr[nm], pp = had ? sp.ptr[nm] : pi;
    const ci = Math.round(pi), cp = Math.round(pp);
    const xa = L0.at(cp).x + (pp - cp) * L0.cw, xb = L1.at(ci).x + (pi - ci) * L1.cw;
    const xi = lerp(xa, xb, p), op = (has && had ? 1 : has ? p : 1 - p) * lerp(1, .35, pay);
    if (op <= 0.01) return;
    const hop = Math.abs(xb - xa) > 1 && has && had ? Math.sin(Math.PI * p) * Math.min(60, 18 + Math.abs(xb - xa) * .08) : 0;
    const row = slots[ci] = (slots[ci] ?? -1) + 1, col = pc[nm] || 'a';
    const bob = col === 'hot' && idle > 0 ? 5 * Math.sin(2 * Math.PI * gt / 1.6) * idle : 0;
    const y = lerp(L0.laneY(cp), L1.laneY(ci), p) + row * 78 - hop - bob;
    const grow = has && !had ? moSmooth(p) : 1;   // a new pointer grows from its tip
    o += `<path d="M${msR(xi)},${msR(y - 16)} l${msR(-19 * grow)},${msR(30 * grow)} l${msR(38 * grow)},0 z" style="fill:${msC(col)};opacity:${msOp(op)}"/>`;
    o += msTx(xi, y + 38, nm, { size: 40, c: col, op, font: 'serif', italic: true });
  });
  return o;
}
// init depends on the visual: wrap
S.algo_array = (root, v, sc, ctx) => { const I = msArrInit(v); return msMk('algo_array', I, msArrGen, msArrApply, msArrDraw, { create: () => ({ ox: 0, oy: MS_DH / 2 }) })(root, v, sc, ctx); };

// =====================================================================================================
// num_grid — a grid of numbers with mark / cross / circle / highlight passes (sieve, fizzbuzz, squares, pascal, dice, flips, multiples)
// steps: {mark:{role:[numbers]}, cross:[numbers], circle:[numbers], hl:{role:[numbers]}, label:{number:text}, show:[numbers], cap, read, note}
// =====================================================================================================
function msGridInit(v) {
  const mode = String(v.mode || 'sieve').toLowerCase();
  let cells, cols, tri = false, hidden = false, heads = null;
  if (mode === 'pascal') {
    const R = clamp(Math.round(v.rows ?? 16), 2, 24); cells = []; tri = true; hidden = true;
    for (let r = 0; r < R; r++) { let c = 1; for (let k = 0; k <= r; k++) { cells.push({ v: c, r, c: k, lab: String(c) }); c = c * (r - k) / (k + 1); } }
    cols = R;
  } else if (mode === 'dice') {
    const F = clamp(Math.round(v.faces ?? 6), 2, 10); cells = [];
    for (let i = 1; i <= F; i++) for (let j = 1; j <= F; j++) cells.push({ v: i + j, a: i, b: j, lab: String(i + j) });
    cols = F; heads = F;
  } else {
    const start = Math.round(v.start ?? 1), n = clamp(Math.round(v.n ?? (mode === 'fizzbuzz' ? 30 : 100)), 1, 400);
    cols = clamp(Math.round(v.cols ?? (n <= 30 ? 5 : n <= 60 ? 6 : 10)), 1, 20);
    cells = Array.from({ length: n }, (_, i) => ({ v: start + i, lab: mode === 'flips' ? '·' : String(start + i) }));
    if (Array.isArray(v.cells)) cells = v.cells.slice(0, 400).map((x, i) => ({ v: typeof x === 'number' ? x : i + 1, lab: msStr(x, 5) }));
  }
  return { mode, cols, tri, heads, cells: cells.map(c => c.lab), meta: cells, role: cells.map(() => ''), x: cells.map(() => 0), o: cells.map(() => 0), vis: cells.map(() => !hidden), hl: [], chg: [] };
}
function msGridApply(s, d) {
  const by = new Map(); s.meta.forEach((c, i) => { if (!by.has(c.v)) by.set(c.v, []); by.get(c.v).push(i); });
  const find = arr => asArr(arr).flatMap(x => (typeof x === 'object' && x && x.i != null) ? [x.i] : (by.get(+x) || []));
  s.hl = []; s.chg = [];
  const touch = i => { if (!s.chg.includes(i)) s.chg.push(i); };
  if (d.show) find(d.show).forEach(i => { if (!s.vis[i]) touch(i); s.vis[i] = true; });
  if (d.showIdx) asArr(d.showIdx).forEach(i => { i = +i; if (s.vis[i] === false) touch(i); if (i >= 0 && i < s.vis.length) s.vis[i] = true; });
  if (d.mark) Object.entries(d.mark).forEach(([r, arr]) => find(arr).forEach(i => { s.role[i] = r === 'none' ? '' : r; touch(i); }));
  if (d.markIdx) Object.entries(d.markIdx).forEach(([r, arr]) => asArr(arr).forEach(i => { i = +i; if (i >= 0 && i < s.role.length) { s.role[i] = r; touch(i); } }));
  if (d.cross) find(d.cross).forEach(i => { if (!s.x[i]) touch(i); s.x[i] = 1; });
  if (d.circle) find(d.circle).forEach(i => { s.o[i] = 1; touch(i); });
  if (d.hl) Object.entries(d.hl).forEach(([r, arr]) => find(arr).forEach(i => { s.hl[i] = r; }));
  if (d.hlIdx) Object.entries(d.hlIdx).forEach(([r, arr]) => asArr(arr).forEach(i => { s.hl[+i] = r; }));
  if (d.label) Object.entries(d.label).forEach(([k, t]) => find([k]).forEach(i => { s.cells[i] = msStr(t, 8); touch(i); }));
  if (d.labelIdx) Object.entries(d.labelIdx).forEach(([k, t]) => { const i = +k; if (i >= 0 && i < s.cells.length) { s.cells[i] = msStr(t, 8); touch(i); } });
  return s;
}
function msGridGen(v, S) {
  const mode = S.mode, D = [], N = S.meta.length, vals = S.meta.map(c => c.v), last = vals[N - 1], first = vals[0];
  if (mode === 'sieve') {
    const n = last, crossed = new Set(); let cc = 0;
    D.push({ cap: `every number from ${first} to ${n}`, note: 'cross out anything with a smaller divisor', read: 'crossed = 0' });
    if (first <= 1) { D.push({ cross: [1], cap: '1 is not prime', read: 'crossed = 1' }); crossed.add(1); cc = 1; }
    const ps = [];
    for (let p = 2; p * p <= n; p++) {
      if (crossed.has(p)) continue;
      ps.push(p);
      D.push({ g: 1, circle: [p], mark: { ok: [p] }, cap: `**${p}** is prime — circle it`, note: `next: its multiples, from ${p}×${p} = ${p * p}` });
      const ms = []; for (let m = p * p; m <= n; m += p) if (!crossed.has(m)) { crossed.add(m); ms.push(m); }
      if (!ms.length) D.push({ cap: `multiples of ${p} are already gone` });
      const per = Math.max(3, Math.ceil(ms.length / Math.max(1, Math.round(ms.length / 10))));
      for (let q = 0; q < ms.length; q += per) { const ch = ms.slice(q, q + per); cc += ch.length; D.push({ cross: ch, cap: `cross out multiples of ${p}`, read: `crossed = ${cc}`, long: 1 }); }
    }
    const left = vals.filter(x => x >= 2 && !crossed.has(x) && !ps.includes(x));
    D.push({ g: 1, mark: { ok: left }, cap: `${ps[ps.length - 1] + 1}² > ${n} → stop`, note: `every survivor is prime`, long: 1 });
    const np = ps.length + left.length;
    D.push({ hl: { ok: [...ps, ...left] }, cap: `**${np}** primes up to ${n}`, read: `primes = ${np}` });
  } else if (mode === 'fizzbuzz') {
    const a = Math.round(v.a ?? 3), b = Math.round(v.b ?? 5);
    D.push({ cap: `${a} → Fizz,  ${b} → Buzz`, note: `both → FizzBuzz`, read: 'fizz = 0   buzz = 0' });
    let f = 0, z = 0, fz = 0;
    vals.forEach((x, i) => {
      const A = x % a === 0, B = x % b === 0;
      if (A && B) fz++; else if (A) f++; else if (B) z++;
      const lab = A && B ? 'FB' : A ? 'Fizz' : B ? 'Buzz' : null, role = A && B ? 'ok' : A ? 'a' : B ? 'hot' : '';
      D.push({ g: i % 5 === 0 ? 1 : 0, hl: { hot: [x] }, ...(lab ? { label: { [x]: lab }, mark: { [role]: [x] } } : {}), cap: lab ? `${x} → ${A && B ? 'FizzBuzz' : lab}` : `${x} → ${x}`, read: `fizz = ${f}   buzz = ${z}   fizzbuzz = ${fz}` });
    });
    D.push({ g: 1, cap: `FizzBuzz every ${a * b / gcdMs(a, b)}`, note: `lcm(${a}, ${b}) = ${a * b / gcdMs(a, b)}` });
  } else if (mode === 'squares') {
    D.push({ cap: 'where do the perfect squares land?', read: 'gap = —' });
    let k = 1;
    while (k * k <= last) {
      const q = k * k, pq = (k - 1) * (k - 1), gap = vals.filter(x => x > pq && x < q);
      D.push({ g: 1, mark: { ok: [q] }, circle: [q], hl: { hot: gap }, cap: `${k}² = **${q}**`, read: k > 1 ? `${q} − ${pq} = ${q - pq}` : 'gap = —', note: k > 2 ? 'the gaps: 3, 5, 7, 9, …' : '' });
      k++;
    }
    D.push({ g: 1, cap: 'each gap is the next odd number', note: `(k+1)² − k² = 2k + 1` });
  } else if (mode === 'pascal') {
    const R = S.cols; let i0 = 0;
    D.push({ showIdx: [0, 1, 2], markIdx: { ok: [0, 1, 2] }, cap: 'start with 1, then 1 1', read: 'row 1 → 2 odd' }); i0 = 1;
    for (let r = 2; r < R; r++) {
      i0 += r; const idx = Array.from({ length: r + 1 }, (_, k) => i0 + k), odd = idx.filter(i => S.meta[i].v % 2 === 1);
      D.push({ g: r % 2 ? 1 : 0, showIdx: idx, markIdx: { ok: odd, dead: idx.filter(i => !odd.includes(i)) }, cap: r < 4 ? 'each entry = the two above it added' : odd.length === r + 1 ? `row ${r}: every entry odd` : `row ${r}: ${r + 1 - odd.length} even ones fade`, read: `row ${r} → ${odd.length} odd` });
    }
    D.push({ g: 1, cap: 'keep only the odd ones…', note: 'a triangle made of triangles', long: 1 });
  } else if (mode === 'dice') {
    const F = S.heads, target = Math.round(v.target ?? F + 1), hits = [], rare = [];
    D.push({ cap: `${F}×${F} = ${F * F} equally likely rolls`, read: 'ways = 0' });
    S.meta.forEach((c, i) => { if (c.v === target) hits.push(i); if (c.v === 2) rare.push(i); });
    hits.forEach((i, k) => D.push({ g: k === 0 ? 1 : 0, markIdx: { ok: [i] }, cap: `${S.meta[i].a} + ${S.meta[i].b} = ${target}`, read: `ways = ${k + 1} / ${F * F}` }));
    D.push({ g: 1, hlIdx: { ok: hits }, cap: `P(${target}) = ${hits.length}/${F * F}`, read: `= ${msG(hits.length / F / F, 3)}` });
    if (target !== 2) D.push({ g: 1, markIdx: { no: rare }, cap: `P(2) = 1/${F * F}`, note: `${target} is ${hits.length}× as likely as 2` });
  } else if (mode === 'flips') {
    const r = rng(Math.round(v.seed ?? 7) * 7919 + 1), per = clamp(Math.round(v.per ?? S.cols), 1, 50);
    let hd = 0, tot = 0;
    D.push({ cap: 'flip a fair coin, again and again', read: 'heads = 0 / 0' });
    for (let i = 0; i < N; i += per) {
      const lab = {}, mk = { hot: [], a: [] };
      for (let j = i; j < Math.min(N, i + per); j++) { const H_ = r() < .5; tot++; if (H_) hd++; lab[j] = H_ ? 'H' : 'T'; (H_ ? mk.hot : mk.a).push(j); }
      D.push({ g: 1, labelIdx: lab, markIdx: mk, read: `heads = ${hd} / ${tot} = ${msF(hd / tot, 3)}`, cap: tot <= per ? `${hd} heads in the first ${tot}` : Math.abs(hd / tot - .5) < .03 ? 'closing in on one half' : 'still wobbling…' });
    }
    D.push({ g: 1, cap: `${msF(hd / tot, 2)} — the noise averages out`, note: 'the law of large numbers' });
  } else if (mode === 'multiples') {
    const ks = asArr(v.k ?? [3]).map(x => Math.max(1, Math.round(+x) || 1)).slice(0, 3), roles = ['a', 'hot', 'v'], sets = [];
    D.push({ cap: `multiples of ${ks.join(' and ')}`, read: '' });
    ks.forEach((k, j) => { const ms = vals.filter(x => x % k === 0); sets.push(new Set(ms)); for (let q = 0; q < ms.length; q += 4) D.push({ g: q === 0 ? 1 : 0, mark: { [roles[j]]: ms.slice(q, q + 4) }, cap: `every ${k}th number`, read: `${Math.min(ms.length, q + 4)} multiples of ${k}`, long: 1 }); });
    if (ks.length > 1) { const both = vals.filter(x => sets.every(s => s.has(x))); D.push({ g: 1, mark: { ok: both }, circle: both.slice(0, 1), cap: both.length ? `first in common: **${both[0]}**` : 'nothing in common here', note: both.length ? `lcm(${ks.join(', ')}) = ${both[0]}` : '' }); }
  } else D.push({ cap: `unknown mode "${msStr(mode, 16)}"` });
  return D;
}
function gcdMs(a, b) { a = Math.abs(a); b = Math.abs(b); while (b) [a, b] = [b, a % b]; return a || 1; }
function msGridDraw(v, S0, s, sp, p, praw, uid, lt, c) {
  const N = s.cells.length; let o = '';
  const head = s.heads ? 1 : 0, cols = s.cols + head, rows = s.tri ? s.cols : Math.ceil(N / s.cols) + head;
  // cells fill the width; they may be up to 25 % wider than tall so the grid is the hero of the frame
  let csy = Math.min((MS_DW - 16) / cols, (MS_DH - 16) / rows), csx = s.tri ? csy : Math.min((MS_DW - 16) / cols, csy * 1.25);
  const cs = Math.min(csx, csy), gw = csx * cols, gh = csy * rows * (s.tri ? .92 : 1);
  const x0 = (MS_DW - gw) / 2, y0 = (MS_DH - gh) / 2;
  const pos = i => {
    if (s.tri) { const m = S0.meta[i]; return [MS_DW / 2 + (m.c - m.r / 2) * csx, y0 + (m.r + .5) * csy * .92]; }
    return [x0 + ((i % s.cols) + head + .5) * csx, y0 + (Math.floor(i / s.cols) + head + .5) * csy];
  };
  if (s.heads) for (let k = 1; k <= s.heads; k++) { o += msTx(x0 + (k + .5) * csx, y0 + csy * .5, String(k), { size: cs * .42, c: 'a', font: 'serif' }); o += msTx(x0 + csx * .5, y0 + (k + .5) * csy, String(k), { size: cs * .42, c: 'a', font: 'serif' }); }
  // changed cells ripple in order (a lagged start, manim's lag_ratio), each with its own smooth run
  const chg = s.chg, nc = chg.length, lag = nc > 1 ? Math.min(.35, 2.2 / nc) : 0, ci = new Map(chg.map((i, k) => [i, k]));
  const lp = i => { const k = ci.get(i); if (k == null) return 1; return moLag(praw, k, nc, lag); };
  const fsz = Math.min(cs * .46, 52), dots = s.tri && cs < 72, idle = c.idle || 0, gt = c.gt || 0;
  // how a cell looks in a state: outline, fill, text colour, opacities
  const look = (st, i) => {
    const r = st.hl[i] || st.role[i], x_ = st.x[i], on = r && r !== 'dead' && !x_;
    return { s: on ? r : 'fg', f: on ? r : 'fg', fo: on ? (st.hl[i] ? .42 : .26) : x_ ? 0 : .05, w: on ? 2.4 : 1.2, bo: on ? 1 : x_ ? .25 : .38,
      tc: on ? 'fg' : x_ ? 'no' : r === 'dead' ? 'mut' : 'fg', to: x_ ? .5 : r === 'dead' ? .32 : 1, r };
  };
  let lastCirc = -1; for (let i = 0; i < N; i++) if (s.o[i] && !sp.o[i]) lastCirc = i;
  let fl = '';
  for (let i = 0; i < N; i++) {
    const [x, y] = pos(i), raw = lp(i), q = moSmooth(raw);
    const vis = s.vis[i] ? (sp.vis[i] ? 1 : q) : 0; if (vis <= 0) continue;
    const A = look(sp, i), B = look(s, i), role = q >= .5 ? B.r : A.r;
    const bx = csx * .45, by = csy * .44, b = Math.min(bx, by), lab = s.cells[i];
    const lf = Math.min(1, (bx * 1.8) / Math.max(1, lab.length * .52 * fsz));   // shrink long labels to the cell, never below MS_TMIN
    if (dots) { const ok = B.r === 'ok', okp = A.r === 'ok', g = lerp(.4, 1, vis); o += msRect(x - b * .85 * g, y - b * .85 * g, b * 1.7 * g, b * 1.7 * g, { s: msMx(okp ? 'ok' : 'fg', ok ? 'ok' : 'fg', q), fill: msMx(okp ? 'ok' : 'fg', ok ? 'ok' : 'fg', q), fo: lerp(okp ? .9 : .12, ok ? .9 : .12, q), w: 1, op: vis * lerp(okp ? 1 : A.r === 'dead' ? .3 : .6, ok ? 1 : B.r === 'dead' ? .3 : .6, q), rx: 3 }); continue; }
    // a crossed cell shrinks back a little; a newly marked one gets an Indicate bump; the latest prime breathes
    const xk = lerp(sp.x[i] ? .88 : 1, s.x[i] ? .88 : 1, q);
    let k = xk * lerp(.5, 1, vis);
    if (B.r && B.r !== A.r && B.r !== 'dead' && !s.x[i] && c.k >= 0 && !c.scratch) k *= moIndicate(raw, 1.16).k;
    if (s.o[i] && idle > 0 && i === (lastCirc >= 0 ? lastCirc : -2)) k *= 1 + .04 * Math.sin(2 * Math.PI * gt / 1.6) * idle;
    const gw = bx * k, gh = by * k;
    o += msRect(x - gw, y - gh, gw * 2, gh * 2, { s: msMx(A.s, B.s, q), fill: msMx(A.f, B.f, q), fo: lerp(A.fo, B.fo, q), w: lerp(A.w, B.w, q), op: vis * lerp(A.bo, B.bo, q), rx: 6 });
    o += msTx(x, y + 2, lab, { size: fsz * lf * Math.max(.9, k), c: msMx(A.tc, B.tc, q), op: vis * lerp(A.to, B.to, q), font: 'serif' });
    if (s.x[i]) { const cq = sp.x[i] ? 1 : q, e = b * .78; o += msLn(x - e, y + e, x - e + 2 * e * cq, y + e - 2 * e * cq, 'no', 3, .95); }
    if (s.o[i]) { const cq = sp.o[i] ? 1 : q; o += `<circle cx="${msR(x)}" cy="${msR(y)}" r="${msR(b * .95 * (sp.o[i] ? k / xk : 1))}" pathLength="1" style="fill:none;stroke:${msC('ok')};stroke-width:${msW(3)}${moDash(cq)};opacity:1"/>`; if (!sp.o[i] && !c.scratch) fl += moFlash(x, y, b * 1.05, clamp((raw - .45) / .55), 'var(--ms-ok)', { len: b * .5, w: msW(2.2) }); }
  }
  return o + fl;
}
S.num_grid = (root, v, sc, ctx) => { const I = msGridInit(v); return msMk('num_grid', I, msGridGen, msGridApply, msGridDraw, { create: { ox: 0, oy: 0, lag: .02 } })(root, v, sc, ctx); };

// =====================================================================================================
// descent — gradient descent on a 2D bowl: contour ellipses, a stepping point, its path and a loss readout
// data: a, b (curvatures), rot (radians), lr, start [x,y], iters, momentum, range. steps: {pt:[x,y], cap, read, note}
// =====================================================================================================
function msDescInit(v) {
  const a = clamp(msNum(v.a, 1), .05, 50), b = clamp(msNum(v.b, 5), .05, 50), rot = msNum(v.rot, .5), range = clamp(msNum(v.range, 3), .5, 50);
  const st = asArr(v.start).length === 2 ? v.start.map(x => msNum(x, 0)) : [-range * .82, range * .45];
  return { a, b, rot, range, pts: [st], lr: clamp(msNum(v.lr, .12), 1e-4, 10), mom: clamp(msNum(v.momentum, 0), 0, .99) };
}
function msLoss(s, x, y) { const c = Math.cos(s.rot), sn = Math.sin(s.rot), u = c * x + sn * y, w = -sn * x + c * y; return .5 * (s.a * u * u + s.b * w * w); }
function msGrad(s, x, y) { const c = Math.cos(s.rot), sn = Math.sin(s.rot), u = c * x + sn * y, w = -sn * x + c * y, gu = s.a * u, gw = s.b * w; return [c * gu - sn * gw, sn * gu + c * gw]; }
function msDescApply(s, d) { if (Array.isArray(d.pt)) s.pts.push([msNum(d.pt[0]), msNum(d.pt[1])]); if (d.reset) s.pts = s.pts.slice(-1); return s; }
function msDescGen(v, S) {
  const D = [], it = clamp(Math.round(v.iters ?? 12), 1, 80); let [x, y] = S.pts[0], vx = 0, vy = 0, L = msLoss(S, x, y);
  const lr = S.lr, mom = S.mom;
  D.push({ cap: 'start anywhere on the hill', read: `step 0 · loss = ${msF(L, 3)}`, note: `learning rate = ${msG(lr)}${mom ? `,  momentum = ${msG(mom)}` : ''}` });
  for (let k = 1; k <= it; k++) {
    const [gx, gy] = msGrad(S, x, y);
    vx = mom * vx - lr * gx; vy = mom * vy - lr * gy; x += vx; y += vy;
    const L2 = msLoss(S, x, y);
    const cap = k === 1 ? 'step against the gradient' : !Number.isFinite(L2) || L2 > 1e6 ? 'it blew up' : L2 > L * 1.001 ? `overshoot — loss went up` : L2 < 1e-3 ? 'settled at the bottom' : k === 2 ? 'look again, step again' : `loss ${msF(L, 3)} → ${msF(L2, 3)}`;
    D.push({ g: k % 3 === 1 ? 1 : 0, pt: [x, y], cap, read: `step ${k} · loss = ${msF(L2, 3)}` });
    L = L2; if (!Number.isFinite(L) || L > 1e6) break;
  }
  return D;
}
// where the ball is mid-step: the gradient arrow grows first (GrowArrow, first 30 %), then the ball rolls along it
function msDescCur(s, sp, praw) {
  const n = s.pts.length, moving = n > sp.pts.length, head = s.pts[n - 1], from = moving ? s.pts[n - 2] : head;
  const mv = moving ? moSmooth(clamp((praw - .22) / .78)) : 1;
  return { n, moving, head, from, mv, pt: [lerp(from[0], head[0], mv), lerp(from[1], head[1], mv)] };
}
// the bowl's own camera: it zooms toward the minimum as the steps close in on it (contours, path and ball all rescale)
function msDescZoom(s) { const R = s.range, q = s.pts.slice(-2), need = Math.max(R * .3, ...q.map(([x, y]) => Math.max(Math.abs(x) * 1.25, Math.abs(y) * 1.9))); return clamp(R / need, 1, 1.9); }
function msDescDraw(v, S0, s, sp, p, praw, uid, lt, c) {
  // vertical: bowl in the top 70 %, a wide loss chart under it; landscape: chart inset bottom-right
  const BH = VERT ? MS_DH * .7 : MS_DH, R = s.range, z = Math.exp(lerp(Math.log(msDescZoom(sp)), Math.log(msDescZoom(s)), p));
  const sc = Math.min(MS_DW / (2 * R) * .98, BH / (1.25 * R)) * z, cx = MS_DW / 2, cy = BH / 2, idle = c.idle || 0, gt = c.gt || 0;
  const X = x => cx + x * sc, Y = y => cy - y * sc; let o = `<defs><clipPath id="${uid}d"><rect x="0" y="0" width="${MS_DW}" height="${BH}" rx="8"/></clipPath></defs><g clip-path="url(#${uid}d)">`;
  const st = S0.pts[0], Lmax = Math.max(msLoss(s, st[0], st[1]) * 1.25, msLoss(s, R, R * .6));
  const nl = 9, deg = -s.rot * 180 / Math.PI;
  for (let i = nl; i >= 1; i--) {
    const cc = Lmax * Math.pow(i / nl, 2), rx = Math.sqrt(2 * cc / s.a) * sc, ry = Math.sqrt(2 * cc / s.b) * sc;
    o += `<ellipse cx="${msR(cx)}" cy="${msR(cy)}" rx="${msR(rx)}" ry="${msR(ry)}" transform="rotate(${msR(deg)} ${msR(cx)} ${msR(cy)})" style="fill:none;stroke:${msC(i <= 2 ? 'v' : 'a')};stroke-width:${msW(i <= 2 ? 2.4 : 2)};opacity:${msOp(.5 + .45 * (1 - i / nl))}"/>`;
  }
  o += msLn(cx - 13, cy - 13, cx + 13, cy + 13, 'ok', 3, 1) + msLn(cx - 13, cy + 13, cx + 13, cy - 13, 'ok', 3, 1);
  const M = msDescCur(s, sp, praw), { n, moving, head, from } = M, curP = M.pt;
  const ar = moving ? moSmooth(clamp(praw / .3)) * (1 - clamp((praw - .7) / .3)) : 0;
  const cl = q => [X(clamp(q[0], -R * 3, R * 3)), Y(clamp(q[1], -R * 3, R * 3))];
  const path = s.pts.slice(0, moving ? n - 1 : n).concat(moving ? [curP] : []).map(cl);
  // traced path: the whole trail faint, the last leg bright (a tail that follows the ball)
  if (path.length > 1) { o += msPath(msPts(path), { s: 'hot', w: 2.6, op: .55 }); o += msPath(msPts(path.slice(-2)), { s: 'hot', w: 3.6, op: 1 }); }
  s.pts.slice(0, moving ? n - 1 : n).forEach(q => { o += msCirc(X(q[0]), Y(q[1]), 6.5, { fill: 'hot', op: .9 }); });
  if (moving && ar > 0) { const [x1, y1] = cl(from), [x2, y2] = cl(head), g = moSmooth(clamp(praw / .3)); o += msArrow(x1, y1, lerp(x1, x2, g), lerp(y1, y2, g), 'hot', 3.4, ar, 26); }
  // between steps: the next step is previewed as a faint arrow growing out of the ball (what the gradient says to do)
  if (!moving && idle > 0 && !c.scratch && Number.isFinite(curP[0])) {
    const [gx, gy] = msGrad(s, curP[0], curP[1]), nx = curP[0] - s.lr * gx, ny = curP[1] - s.lr * gy, gq = moSmooth(P(lt, c.hold0 + .15, .9));
    const [x1, y1] = cl(curP), [x2, y2] = cl([nx, ny]);
    if (Math.hypot(x2 - x1, y2 - y1) > 14 && gq > 0) o += msArrow(x1, y1, lerp(x1, x2, gq), lerp(y1, y2, gq), 'hot', 2.6, .5 * idle, 20).replace(/stroke-linecap:round/, 'stroke-linecap:round;stroke-dasharray:9 8');
  }
  const br = 1 + .06 * Math.sin(2 * Math.PI * gt / 1.6) * idle;
  o += msCirc(cl(curP)[0], cl(curP)[1], 19 * br, { fill: 'fg', s: 'hot', w: 4 }) + '</g>';
  // loss per step: one dot per step so far; the curve extends in sync with the ball (its last point rides the ball's loss)
  const Ls = s.pts.slice(0, moving ? n - 1 : n).map(q => msLoss(s, q[0], q[1])), L0 = Math.max(1e-9, msLoss(s, st[0], st[1]));
  if (moving) Ls.push(msLoss(s, curP[0], curP[1]));
  const iw = VERT ? MS_DW - 200 : 300, ih = VERT ? MS_DH - BH - 70 : 130, ix = VERT ? 150 : MS_DW - iw - 14, iy = VERT ? BH + 36 : MS_DH - ih - 12;
  o += msLn(ix, iy + ih, ix + iw, iy + ih, 'mut', 2, .8) + msLn(ix, iy, ix, iy + ih, 'mut', 2, .8) + msTx(ix - 16, iy + ih / 2, 'loss', { size: 36, c: 'mut', anchor: 'end', font: 'serif', italic: true });
  const nn = Math.max(10, n), lp = Ls.map((L, k) => [ix + iw * (moving && k === Ls.length - 1 ? n - 2 + M.mv : k) / (nn - 1), iy + ih - ih * clamp(L / L0, 0, 1.2) / 1.2]);
  if (lp.length > 1) o += msPath(msPts(lp), { s: 'hot', w: 3, op: 1 });
  lp.forEach((q, k) => { o += msCirc(q[0], q[1], k === lp.length - 1 ? 9 * br : 5.5, { fill: 'hot', op: k === lp.length - 1 ? 1 : .8 }); });
  return o;
}
// the loss readout runs live while the ball rolls (a DecimalNumber tracking the ball)
const msDescLive = (v, s, sp, p, c) => { const M = msDescCur(s, sp, c.praw); if (!M.moving) return null; const L = msLoss(s, M.pt[0], M.pt[1]); return `step ${M.n - 1} · loss = ${msF(L, 3)}`; };
S.descent = (root, v, sc, ctx) => { const I = msDescInit(v); return msMk('descent', I, msDescGen, msDescApply, msDescDraw, { live: msDescLive, create: () => ({ oy: (VERT ? MS_DH * .35 : MS_DH / 2) }) })(root, v, sc, ctx); };

// =====================================================================================================
// linmap — the plane's grid and basis vectors moving under a 2×2 matrix
// data: matrix [[a,b],[c,d]] or matrices [M1, M2…], range, vector [x,y], show ["det","eigen"]. steps: {M:[[..]], target:"i"|"j", area, eigen, cap, read}
// =====================================================================================================
const msMat = m => { const a = asArr(m); if (a.length === 2 && Array.isArray(a[0])) return [msNum(a[0][0], 1), msNum(a[0][1], 0), msNum(a[1][0], 0), msNum(a[1][1], 1)]; if (a.length === 4) return a.map((x, i) => msNum(x, i === 0 || i === 3 ? 1 : 0)); return [1, 0, 0, 1]; };
const msMul = (A, B) => [A[0] * B[0] + A[1] * B[2], A[0] * B[1] + A[1] * B[3], A[2] * B[0] + A[3] * B[2], A[2] * B[1] + A[3] * B[3]];
const msTexM = M => `$\\begin{bmatrix} ${msG(M[0], 2)} & ${msG(M[1], 2)} \\\\ ${msG(M[2], 2)} & ${msG(M[3], 2)} \\end{bmatrix}$`;
function msLinInit(v) {
  const vec = asArr(v.vector).length === 2 ? v.vector.map(x => msNum(x)) : null;
  // range: as tight as the data allows (big basis arrows on a phone), but wide enough that every landed arrow stays on screen
  const Ms = (Array.isArray(v.matrices) && v.matrices.length ? v.matrices : [v.matrix ?? [[1, 1], [0, 1]]]).slice(0, 4).map(msMat);
  let ext = 1, cur = [1, 0, 0, 1];
  const reach = M => [[1, 0], [0, 1], [1, 1], ...(vec ? [vec] : [])].forEach(([x, y]) => { ext = Math.max(ext, Math.abs(M[0] * x + M[1] * y) * Math.min(MS_DW, MS_DH) / MS_DW, Math.abs(M[2] * x + M[3] * y) * Math.min(MS_DW, MS_DH) / MS_DH); });
  Ms.forEach(M => { cur = msMul(M, cur); reach(M); reach(cur); });
  const R = v.range != null ? clamp(msNum(v.range, 3), 1, 12) : clamp(Math.ceil(ext * 1.15 * 2) / 2, 2.5, 8);
  return { M: [1, 0, 0, 1], tgt: '', area: 0, eig: 0, R, vec };
}
function msLinApply(s, d) { if (d.M || d.matrix) s.M = msMat(d.M || d.matrix); if (d.target !== undefined) s.tgt = String(d.target || ''); if (d.area !== undefined) s.area = d.area ? 1 : 0; if (d.eigen !== undefined) s.eig = d.eigen ? 1 : 0; return s; }
function msLinGen(v, S) {
  const Ms = (Array.isArray(v.matrices) && v.matrices.length ? v.matrices : [v.matrix ?? [[1, 1], [0, 1]]]).slice(0, 4).map(msMat), D = [];
  const show = asArr(v.show).map(String), M = Ms[0];
  D.push({ cap: 'the plane, with **î** and **ĵ**', read: `î = (1, 0)   ĵ = (0, 1)` });
  D.push({ g: 1, target: 'i', cap: `î will land on (${msG(M[0], 2)}, ${msG(M[2], 2)})`, read: `first column → (${msG(M[0], 2)}, ${msG(M[2], 2)})` });
  D.push({ target: 'j', cap: `ĵ will land on (${msG(M[1], 2)}, ${msG(M[3], 2)})`, read: `second column → (${msG(M[1], 2)}, ${msG(M[3], 2)})` });
  D.push({ g: 1, M, target: '', cap: 'every grid line follows along', read: msTexM(M), long: 1 });
  if (S.vec) { const [x, y] = S.vec; D.push({ cap: `v = ${msG(x)}·î + ${msG(y)}·ĵ`, read: `v → (${msG(M[0] * x + M[1] * y, 2)}, ${msG(M[2] * x + M[3] * y, 2)})` }); }
  let cur = M;
  Ms.slice(1).forEach((B, i) => { cur = msMul(B, cur); D.push({ g: 1, M: cur, cap: `then apply the next matrix`, read: `product = ${msTexM(cur)}`, long: 1 }); });
  const det = cur[0] * cur[3] - cur[1] * cur[2];
  if (show.includes('det')) D.push({ g: 1, area: 1, cap: Math.abs(det) < 1e-9 ? 'area squashed to zero' : det < 0 ? `area ×${msG(Math.abs(det), 2)}, and flipped over` : `the unit square → area ${msG(det, 2)}`, read: `det = ${msG(det, 3)}`, note: Math.abs(det) < 1e-9 ? 'the plane collapses onto a line' : '' });
  if (show.includes('eigen')) {
    const tr = cur[0] + cur[3], disc = tr * tr / 4 - det;
    if (disc >= 0) { const l1 = tr / 2 + Math.sqrt(disc), l2 = tr / 2 - Math.sqrt(disc); D.push({ g: 1, eigen: 1, cap: 'these lines stay on themselves', read: `λ = ${msG(l1, 2)}${Math.abs(l1 - l2) > 1e-9 ? `,  ${msG(l2, 2)}` : ''}` }); }
    else D.push({ g: 1, cap: 'no line stays put: it rotates', read: 'no real eigenvalues' });
  }
  return D;
}
function msEigVecs(M) {
  const [a, b, c, d] = M, tr = a + d, det = a * d - b * c, disc = tr * tr / 4 - det; if (disc < 0) return [];
  return [tr / 2 + Math.sqrt(disc), tr / 2 - Math.sqrt(disc)].map(l => Math.abs(b) > 1e-9 ? [b, l - a] : Math.abs(c) > 1e-9 ? [l - d, c] : (Math.abs(l - a) < 1e-9 ? [1, 0] : [0, 1]));
}
function msLinDraw(v, S0, s, sp, p, praw, uid, lt, c) {
  const idle = c.idle || 0, gt = c.gt || 0;
  const R = s.R, sc = Math.min(MS_DW, MS_DH) / (2 * R + .4), cx = MS_DW / 2, cy = MS_DH / 2;
  const M = s.M.map((x, i) => lerp(sp.M[i], x, p)), X = (x, y) => cx + (M[0] * x + M[1] * y) * sc, Y = (x, y) => cy - (M[2] * x + M[3] * y) * sc;
  let o = `<defs><clipPath id="${uid}c"><rect x="0" y="0" width="${MS_DW}" height="${MS_DH}"/></clipPath></defs><g clip-path="url(#${uid}c)">`;
  const G = Math.ceil(R * 2.5), Lx = Math.ceil(MS_DW / sc / 2) + 1, Ly = Math.ceil(MS_DH / sc / 2) + 1;
  for (let i = -Lx; i <= Lx; i++) o += msLn(cx + i * sc, 0, cx + i * sc, MS_DH, 'mut', 1, .28);
  for (let j = -Ly; j <= Ly; j++) o += msLn(0, cy + j * sc, MS_DW, cy + j * sc, 'mut', 1, .28);
  for (let i = -G; i <= G; i++) {
    o += msLn(X(i, -G), Y(i, -G), X(i, G), Y(i, G), i ? 'a' : 'fg', i ? 1.8 : 2.8, i ? .8 : .95);
    o += msLn(X(-G, i), Y(-G, i), X(G, i), Y(G, i), i ? 'a' : 'fg', i ? 1.8 : 2.8, i ? .8 : .95);
  }
  const ar = s.area ? (sp.area ? 1 : p) : (sp.area ? 1 - p : 0);
  // the unit square: its outline is drawn on, then filled (DrawBorderThenFill); it breathes softly while it holds
  if (ar > 0) { const sq = msPts([[X(0, 0), Y(0, 0)], [X(1, 0), Y(1, 0)], [X(1, 1), Y(1, 1)], [X(0, 1), Y(0, 1)]]) + ' Z'; const dq = sp.area ? 1 : clamp(2 * p), fq = sp.area ? ar : clamp(2 * p - 1); o += `<path d="${sq}" pathLength="1" style="fill:${msC('hot')};fill-opacity:${msOp((.34 + .06 * Math.sin(2 * Math.PI * gt / 2) * idle) * fq)};stroke:${msC('hot')};stroke-width:${msW(3)};stroke-linejoin:round${moDash(dq)};opacity:${msOp(s.area ? 1 : ar)}"/>`; }
  const eg = s.eig ? (sp.eig ? 1 : p) : 0;
  // eigen-lines grow out from the origin both ways, then their dashes flow along them (the line maps onto itself)
  if (eg > 0) msEigVecs(s.M).forEach(([ex, ey]) => { const L = Math.hypot(ex, ey) || 1, k = 3 * R / L * moSmooth(eg); o += msLn(cx - ex * k * sc, cy + ey * k * sc, cx + ex * k * sc, cy - ey * k * sc, 'v', 3, .9, `;stroke-dasharray:14 10;stroke-dashoffset:${msR(-(gt * 18) % 24)}`); });
  o += '</g>';
  const tgtOp = (k) => (s.tgt === k ? (sp.tgt === k ? 1 : p) : (sp.tgt === k ? 1 - p : 0));
  const F = s.M.map((x, i) => lerp(sp.M[i], x, p)); // ghost targets: where the basis vectors are going (they glide when the matrix changes)
  // where a basis vector will land: a dashed arrow grows from the origin to it (GrowArrow), its landing spot ringed
  [['i', F[0], F[2], 'ok'], ['j', F[1], F[3], 'no']].forEach(([k, gx, gy, cc]) => { const q = tgtOp(k); if (q > 0) { const g = s.tgt === k && sp.tgt !== k ? moSmooth(p) : 1; o += msArrow(cx, cy, cx + gx * sc * g, cy - gy * sc * g, cc, 2.5, q * .55, 18).replace(/stroke-linecap:round/, 'stroke-linecap:round;stroke-dasharray:10 8'); o += `<circle cx="${msR(cx + gx * sc)}" cy="${msR(cy - gy * sc)}" r="14" pathLength="1" style="fill:none;stroke:${msC(cc)};stroke-width:${msW(3)}${moDash(q)};opacity:1"/>`; } });
  // ghosts of the original basis stay behind once the plane has moved (leave_ghost_vectors)
  const moved = Math.abs(M[0] - 1) + Math.abs(M[1]) + Math.abs(M[2]) + Math.abs(M[3] - 1);
  if (moved > .02) { const gq = clamp(moved * 2) * .32; o += msArrow(cx, cy, cx + sc, cy, 'ok', 2.6, gq, 22) + msArrow(cx, cy, cx, cy - sc, 'no', 2.6, gq, 22); }
  o += msArrow(cx, cy, X(1, 0), Y(1, 0), 'ok', 4.4, 1, 34) + msArrow(cx, cy, X(0, 1), Y(0, 1), 'no', 4.4, 1, 34);
  const lab = (x, y, t, c) => { const dx = x - cx, dy = y - cy, L = Math.hypot(dx, dy) || 1; return msTx(x + dx / L * 40, y + dy / L * 40, t, { size: 50, c, font: 'serif', italic: true }); };
  o += lab(X(1, 0), Y(1, 0), 'î', 'ok') + lab(X(0, 1), Y(0, 1), 'ĵ', 'no');
  if (s.vec) { const [x, y] = s.vec; o += msArrow(cx, cy, X(x, y), Y(x, y), 'hot', 4.4, 1, 34) + lab(X(x, y), Y(x, y), 'v', 'hot'); }
  return o;
}
S.linmap = (root, v, sc, ctx) => { const I = msLinInit(v); return msMk('linmap', I, msLinGen, msLinApply, msLinDraw)(root, v, sc, ctx); };

// =====================================================================================================
// circle_fn — unit circle with a rotating point, its angle, cos / sin projections, optional sine wave
// data: angles [0, "pi/2", …], wave, labels "complex"|"xy", formula. steps: {theta, cap, read}
// =====================================================================================================
function msCircInit(v) { return { th: msNum(asArr(v.angles)[0] ?? 0, 0), wave: !!v.wave, cplx: v.labels === 'complex' || v.formula === 'euler' }; }
function msCircApply(s, d) { if (d.theta != null || d.angle != null) s.th = msNum(d.theta ?? d.angle, s.th); return s; }
const msAngLab = a => { if (typeof a === 'number') return msG(a, 3); return String(a).replace(/\s+/g, '').replace(/pi/gi, 'π').replace(/\*/g, ''); };
function msCircGen(v, S) {
  const angs = asArr(v.angles ?? [0, 'pi/6', 'pi/2', 'pi', '3pi/2', '2pi']).slice(0, 40), D = [], euler = v.formula === 'euler';
  const rd = (th, a) => euler ? `$e^{i\\theta} = \\cos\\theta + i\\sin\\theta$\nθ = ${msF(th, 3)}${typeof a === 'string' && /pi|π/i.test(a) ? ' = ' + msAngLab(a) : ''}` : `cos θ = ${msF(Math.cos(th), 3)}   sin θ = ${msF(Math.sin(th), 3)}`;
  angs.forEach((a, k) => {
    const th = msNum(a, 0), deg = Math.round(th * 180 / Math.PI);
    const cap = k === 0 ? (euler ? 'a point on the unit circle' : 'walk around the unit circle') : `θ = ${msAngLab(a)}  (${deg}°)`;
    D.push({ g: 1, theta: th, cap, read: rd(th, a), long: k > 0 ? 1 : 0, note: euler && Math.abs(th - Math.PI) < 1e-6 ? 'e^{iπ} = −1' : '' });
  });
  return D;
}
function msCircDraw(v, S0, s, sp, p, praw, uid, lt, ck) {
  const idle = ck.idle || 0, gt = ck.gt || 0;
  const wave = s.wave, r = wave ? 205 : Math.min(330, MS_DH * .42), cx = wave ? 248 : MS_DW / 2, cy = MS_DH * .5;
  const th = lerp(sp.th, s.th, p), c = Math.cos(th), sn = Math.sin(th), px = cx + r * c, py = cy - r * sn; let o = '';
  o += msLn(cx - r - 40, cy, cx + r + 40, cy, 'mut', 1.6, .8) + msLn(cx, cy - r - 40, cx, cy + r + 40, 'mut', 1.6, .8);
  o += msCirc(cx, cy, r, { s: 'fg', w: 2.6, op: .85 });
  const L = s.cplx ? ['1', 'i', '−1', '−i'] : ['1', '1', '−1', '−1'];
  o += msTx(cx + r + 26, cy + 30, L[0], { size: 38, c: 'mut', font: 'serif' }) + msTx(cx + 28, cy - r - 30, L[1], { size: 38, c: 'mut', font: 'serif', italic: s.cplx }) + msTx(cx - r - 34, cy + 30, L[2], { size: 38, c: 'mut', font: 'serif' }) + msTx(cx + 34, cy + r + 30, L[3], { size: 38, c: 'mut', font: 'serif', italic: s.cplx });
  // angle arc
  const ar = 64, steps = Math.max(2, Math.ceil(Math.abs(th) / .1)), arc = [];
  for (let k = 0; k <= steps; k++) { const a = th * k / steps; arc.push([cx + ar * Math.cos(a), cy - ar * Math.sin(a)]); }
  if (Math.abs(th) > .02) { o += msPath(msPts(arc), { s: 'a', w: 3 }); if (idle > 0 && !ck.scratch) o += moPassingFlash(msPts(arc), P(lt, ck.hold0 + .1, 1.1), msC('hot'), msW(4.4), .35); }
  const mh = th / 2; o += msTx(cx + (ar + 32) * Math.cos(mh), cy - (ar + 32) * Math.sin(mh), 'θ', { size: 42, c: 'a', font: 'serif', italic: true, op: Math.abs(th) > .25 ? 1 : 0 });
  o += msLn(cx, cy, px, py, 'a', 3.4);
  o += msLn(cx, cy, px, cy, 'ok', 4.4, 1) + msLn(px, cy, px, py, 'no', 4.4, 1);
  o += msTx(cx + r * c / 2, cy + (sn >= 0 ? 34 : -34), 'cos θ', { size: 38, c: 'ok', font: 'serif', italic: true, op: Math.abs(c) > .3 ? 1 : 0 });
  o += msTx(px + (c >= 0 ? 66 : -66), cy - r * sn / 2, 'sin θ', { size: 38, c: 'no', font: 'serif', italic: true, op: Math.abs(sn) > .3 ? 1 : 0 });
  if (wave) {
    const wx0 = cx + r + 60, wx1 = MS_DW - 24, tw = 2 * Math.PI, WX = a => wx0 + (wx1 - wx0) * a / tw;
    o += msLn(wx0, cy, wx1, cy, 'mut', 1.4, .6) + msLn(wx0, cy - r - 10, wx0, cy + r + 10, 'mut', 1.4, .6);
    [['π', Math.PI], ['2π', tw]].forEach(([t, a]) => { o += msLn(WX(a), cy - 8, WX(a), cy + 8, 'mut', 1.4, .6) + msTx(WX(a), cy + 36, t, { size: 36, c: 'mut', font: 'serif' }); });
    const end = clamp(th, 0, tw), pts = []; for (let k = 0; k <= 160; k++) { const a = end * k / 160; pts.push([WX(a), cy - r * Math.sin(a)]); }
    if (end > .01) o += msPath(msPts(pts), { s: 'no', w: 3.4 });
    const wy = cy - r * Math.sin(end); o += msLn(px, py, WX(end), wy, 'mut', 1.4, .7, ';stroke-dasharray:6 6') + msCirc(WX(end), wy, 12, { fill: 'no' });
  }
  // the moving point traces the circle it is walking on (TracedPath while it sweeps), and breathes while it holds
  if (s.th !== sp.th && p < 1 && !ck.scratch) { const a0 = sp.th, pts = []; for (let k = 0; k <= 40; k++) { const a = lerp(a0, th, k / 40); pts.push([cx + r * Math.cos(a), cy - r * Math.sin(a)]); } o += msPath(msPts(pts), { s: 'hot', w: 4, op: .8 * (1 - p * p) }); }
  o += msCirc(px, py, 17 * (1 + .08 * Math.sin(2 * Math.PI * gt / 1.6) * idle), { fill: 'hot' });
  return o;
}
// cos θ and sin θ update every frame while the point sweeps
S.circle_fn = (root, v, sc, ctx) => { const I = msCircInit(v); return msMk('circle_fn', I, msCircGen, msCircApply, msCircDraw, { live: (v_, s, sp, p) => { if (s.th === sp.th) return null; const th = lerp(sp.th, s.th, p); return v_.formula === 'euler' ? `$e^{i\\theta} = \\cos\\theta + i\\sin\\theta$\nθ = ${msF(th, 3)}` : `cos θ = ${msF(Math.cos(th), 3)}   sin θ = ${msF(Math.sin(th), 3)}`; }, create: () => ({ oy: MS_DH * .5, ox: v.wave ? 248 : MS_DW / 2 }) })(root, v, sc, ctx); };

// =====================================================================================================
// buckets — a hash table with separate chaining: keys hash, fly to their bucket, collide, chain; lookups walk a chain
// data: m, keys, hash "mod"|"sum"|"len"|"first", find, resize. steps: {insert:key, bucket:i, inc:key, hb:i, hk:{key:role}, m, cap, read}
// =====================================================================================================
function msHash(kind, key, m) {
  const s = String(key);
  if (kind === 'len') return s.length % m;
  if (kind === 'first') return ((s.toLowerCase().charCodeAt(0) || 97) - 97 + 26 * 4) % m;
  if (kind === 'mod' && Number.isFinite(+s)) return ((Math.round(+s) % m) + m) % m;
  let h_ = 0; for (const ch of s) h_ = (h_ + ch.charCodeAt(0)) % 100003; return h_ % m;
}
function msHashTxt(kind, key, m, b) {
  const k = msStr(key, 10);
  if (kind === 'len') return `len("${k}") mod ${m} = ${b}`;
  if (kind === 'first') return `first letter "${k[0] || ''}" → ${b}`;
  if (kind === 'mod' && Number.isFinite(+key)) return `${k} mod ${m} = ${b}`;
  return `sum of letters of "${k}" mod ${m} = ${b}`;
}
function msBucInit(v) { const m = clamp(Math.round(v.m ?? v.size ?? 7), 1, 16); return { m, ch: Array.from({ length: m }, () => []), inc: null, hb: -1, hk: {} }; }
function msBucApply(s, d) {
  s.hk = d.hk ? { ...d.hk } : {}; s.hb = d.hb ?? -1;
  if (d.inc !== undefined) s.inc = d.inc == null ? null : msStr(d.inc, 10);
  if (d.insert != null) { const k = msStr(d.insert, 10), b = clamp(Math.round(+d.bucket || 0), 0, s.m - 1); s.ch.forEach(c => { const i = c.indexOf(k); if (i >= 0) c.splice(i, 1); }); s.ch[b].push(k); if (s.inc === k) s.inc = null; }
  if (d.remove != null) { const k = msStr(d.remove, 10); s.ch.forEach(c => { const i = c.indexOf(k); if (i >= 0) c.splice(i, 1); }); }
  if (d.m != null && Array.isArray(d.chains)) { s.m = clamp(Math.round(d.m), 1, 16); s.ch = d.chains.slice(0, s.m).map(c => asArr(c).map(k => msStr(k, 10))); while (s.ch.length < s.m) s.ch.push([]); }
  return s;
}
function msBucGen(v, S) {
  const kind = String(v.hash || (asArr(v.keys).every(k => Number.isFinite(+k)) ? 'mod' : 'sum')), D = [];
  let m = S.m; const keys = asArr(v.keys ?? ['cat', 'dog', 'owl', 'emu', 'fox', 'yak', 'bee']).slice(0, 24).map(k => msStr(k, 10)), ch = Array.from({ length: m }, () => []);
  D.push({ cap: `${m} buckets, ${keys.length} keys`, read: `load = 0 / ${m}`, note: 'hash → bucket number' });
  keys.forEach((k, i) => {
    const b = msHash(kind, k, m);
    D.push({ g: 1, inc: k, hb: b, cap: `"${k}" → bucket ${b}`, read: msHashTxt(kind, k, m, b) });
    const coll = ch[b].length > 0; ch[b].push(k);
    D.push({ insert: k, bucket: b, hb: b, hk: coll ? { [k]: 'no' } : {}, cap: coll ? `collision! chain it after "${ch[b][ch[b].length - 2]}"` : `bucket ${b} was empty`, read: `load = ${i + 1} / ${m} = ${msF((i + 1) / m, 2)}` });
  });
  if (v.find != null) {
    const k = msStr(v.find, 10), b = msHash(kind, k, m), c = ch[b];
    D.push({ g: 1, inc: k, hb: b, cap: `look up "${k}": jump to bucket ${b}`, read: msHashTxt(kind, k, m, b) });
    let hit = false;
    for (let j = 0; j < c.length; j++) { const ok = c[j] === k; D.push({ hb: b, hk: { [c[j]]: ok ? 'ok' : 'hot' }, cap: ok ? `found after ${j + 1} compare${j ? 's' : ''}` : `"${c[j]}" ≠ "${k}" → next`, read: `compares = ${j + 1}` }); if (ok) { hit = true; break; } }
    D.push({ inc: null, cap: hit ? 'no scanning the whole table' : `"${k}" is not stored`, note: `cost ≈ chain length, not table size` });
  }
  if (v.resize) {
    m = Math.min(16, m * 2); const nch = Array.from({ length: m }, () => []); keys.forEach(k => nch[msHash(kind, k, m)].push(k));
    D.push({ g: 1, m, chains: nch, cap: `too crowded → ${m} buckets, rehash everything`, read: `load = ${keys.length} / ${m} = ${msF(keys.length / m, 2)}`, long: 1 });
  }
  return D;
}
function msBucDraw(v, S0, s, sp, p, praw, uid, lt, ck) {
  const idle = ck.idle || 0, gt = ck.gt || 0;
  let o = ''; const top = 110, m = s.m, rh = Math.min(104, (MS_DH - top - 8) / m), bw = 90, bx = 24;
  const maxc = Math.max(1, ...s.ch.map(c => c.length)), kw = Math.min(190, (MS_DW - bx - bw - 30) / maxc - 34), gap = 34;
  const pos = (st, k) => { for (let b = 0; b < st.ch.length; b++) { const j = st.ch[b].indexOf(k); if (j >= 0) { const rr = Math.min(104, (MS_DH - top - 8) / st.m); return [bx + bw + gap + j * (kw + gap) + kw / 2, top + b * rr + rr / 2, b]; } } return st.inc === k ? [MS_DW / 2, 44, -1] : null; };
  for (let b = 0; b < m; b++) {
    const y = top + b * rh, hb = s.hb === b;
    o += msRect(bx, y + rh * .1, bw, rh * .8, { s: hb ? 'hot' : 'fg', fill: hb ? 'hot' : 'fg', fo: hb ? .36 : .06, w: hb ? 3.2 : 2, op: hb ? 1 : .8, rx: 6 });
    o += msTx(bx + bw / 2, y + rh / 2 + 2, String(b), { size: Math.min(44, rh * .5), c: hb ? 'fg' : 'a', weight: 500 });
  }
  const keys = new Set([...s.ch.flat(), ...(s.inc ? [s.inc] : []), ...sp.ch.flat(), ...(sp.inc ? [sp.inc] : [])]);
  keys.forEach(k => {
    const a = pos(s, k), b0 = pos(sp, k) || a; if (!a && !b0) return;
    const A = a || b0, op = a ? (pos(sp, k) ? 1 : p) : 1 - p;
    // keys fly on a curved path (MoveAlongPath on a quadratic arc), not a straight slide
    const bend = Math.hypot(A[0] - b0[0], A[1] - b0[1]) > 4 ? .22 : 0, ctl = [(b0[0] + A[0]) / 2 - (A[1] - b0[1]) * bend, (b0[1] + A[1]) / 2 + (A[0] - b0[0]) * bend * .6];
    const bz = (a_, c_, b_) => (1 - p) * (1 - p) * a_ + 2 * (1 - p) * p * c_ + p * p * b_;
    const x = bz(b0[0], ctl[0], A[0]), y = bz(b0[1], ctl[1], A[1]), role = s.hk[k] || '', rp = sp.hk[k] || '';
    let kk = 1, rot = 0;
    if (role !== rp && ck.k >= 0 && !ck.scratch) { if (role === 'no') rot = 8 * moRate.wiggle(praw, 4); else if (role) kk = moIndicate(praw, 1.18).k; }
    if (A[2] === -1 && idle > 0) kk *= 1 + .04 * Math.sin(2 * Math.PI * gt / 1.6) * idle;
    o += `<g transform="translate(${msR(x)},${msR(y)}) rotate(${msR(rot)}) scale(${kk.toFixed(4)}) translate(${msR(-x)},${msR(-y)})">`;
    const isInc = A[2] === -1, c = role || (isInc ? 'hot' : 'fg'), kh = Math.min(rh * .8, 72);
    if (!isInc && a && a[2] >= 0) { const j = s.ch[a[2]].indexOf(k), xs = j === 0 ? bx + bw : a[0] - kw / 2 - gap; if (op > .5 && p > .6) o += msArrow(xs + 4, a[1], a[0] - kw / 2 - 4, a[1], 'fg', 2, (p - .6) / .4 * .75, 16); }
    o += msRect(x - kw / 2, y - kh / 2, kw, kh, { s: c, fill: role || isInc ? c : 'fg', fo: role || isInc ? .34 : .06, w: role || isInc ? 3.2 : 2, op, rx: 8 });
    o += msTx(x, y + 2, k, { size: Math.min(46, kh * .6, kw / Math.max(3, k.length) * 1.55), c: role || isInc ? 'fg' : c, op, weight: 500 }) + '</g>';
  });
  // the hash arrow grows from the key to its bucket when the bucket is first named
  if (s.inc && s.hb >= 0) { const y = top + s.hb * rh + rh / 2, g = sp.hb === s.hb && sp.inc === s.inc ? 1 : moSmooth(p); o += msArrow(MS_DW / 2, 84, lerp(MS_DW / 2, bx + bw + 14, g), lerp(84, y, g), 'hot', 2.4, .75, 20).replace(/stroke-linecap:round/, 'stroke-linecap:round;stroke-dasharray:8 7'); }
  return o;
}
S.buckets = (root, v, sc, ctx) => { const I = msBucInit(v); return msMk('buckets', I, msBucGen, msBucApply, msBucDraw)(root, v, sc, ctx); };

// =====================================================================================================
// graph_walk — small node-link graph with BFS / DFS / Dijkstra / topological order, path highlight
// data: nodes [id | {id,x,y}] (x,y in %), edges [[a,b,w?] | "A-B:4"], directed, algo, start, target.
// steps: {nr:{id:role}, er:{"a|b":role}, lab:{id:text}, cap, read, note}   roles: front cur done path try tree
// =====================================================================================================
function msGraph(v) {
  const nodes = asArr(v.nodes).slice(0, 18).map((n, i) => typeof n === 'object' && n ? { id: msStr(n.id ?? i, 6), x: n.x, y: n.y, label: msStr(n.label ?? n.id ?? i, 6) } : { id: msStr(n, 6), label: msStr(n, 6) });
  const ids = new Set(nodes.map(n => n.id)), dir = !!v.directed;
  const edges = asArr(v.edges).slice(0, 40).map(e => {
    if (typeof e === 'string') { const m = /^\s*([^\s:>-]+)\s*-+>?\s*([^\s:]+)\s*(?::\s*([\d.]+))?\s*$/.exec(e); return m ? [m[1], m[2], m[3] != null ? +m[3] : 1] : null; }
    return Array.isArray(e) ? [msStr(e[0], 6), msStr(e[1], 6), e[2] != null ? msNum(e[2], 1) : 1] : null;
  }).filter(e => e && ids.has(e[0]) && ids.has(e[1]));
  const key = (a, b) => dir ? a + '|' + b : (a < b ? a + '|' + b : b + '|' + a);
  const adj = {}; nodes.forEach(n => adj[n.id] = []);
  edges.forEach(([a, b, w]) => { adj[a].push([b, w]); if (!dir) adj[b].push([a, w]); });
  Object.values(adj).forEach(l => l.sort((p, q) => String(p[0]).localeCompare(String(q[0]), 'en', { numeric: true })));
  // layout: given x/y (%), else layered by BFS depth from the start node
  if (nodes.some(n => n.x == null || n.y == null)) {
    const s0 = ids.has(String(v.start)) ? String(v.start) : nodes[0]?.id, depth = { [s0]: 0 }, q = [s0];
    while (q.length) { const u = q.shift(); (adj[u] || []).forEach(([w]) => { if (depth[w] == null) { depth[w] = depth[u] + 1; q.push(w); } }); if (!dir) edges.forEach(([a, b]) => { if (b === u && depth[a] == null) { depth[a] = depth[u] + 1; q.push(a); } }); }
    nodes.forEach(n => { if (depth[n.id] == null) depth[n.id] = Math.max(0, ...Object.values(depth)) + 1; });
    const lv = Math.max(...nodes.map(n => depth[n.id])), byL = {};
    nodes.forEach(n => (byL[depth[n.id]] = byL[depth[n.id]] || []).push(n));
    Object.entries(byL).forEach(([L, arr]) => arr.forEach((n, i) => { n.x = (i + 1) / (arr.length + 1) * 100; n.y = lv ? 8 + 84 * L / lv : 50; }));
  }
  return { nodes, edges, adj, key, dir };
}
function msGraphInit(v) { const g = msGraph(v); return { nr: {}, er: {}, lab: {} }; }
function msGraphApply(s, d) {
  if (d.nr) Object.entries(d.nr).forEach(([k, r]) => { if (r) s.nr[k] = String(r); else delete s.nr[k]; });
  if (d.er) Object.entries(d.er).forEach(([k, r]) => { if (r) s.er[k] = String(r); else delete s.er[k]; });
  if (d.lab) Object.entries(d.lab).forEach(([k, t]) => { if (t == null) delete s.lab[k]; else s.lab[k] = msStr(t, 6); });
  return s;
}
function msGraphGen(v) {
  const G = msGraph(v), D = [], algo = String(v.algo || 'bfs').toLowerCase(), ids = G.nodes.map(n => n.id);
  const s0 = ids.includes(String(v.start)) ? String(v.start) : ids[0], tgt = ids.includes(String(v.target)) ? String(v.target) : null;
  const pathTo = (par, t) => { const pth = [t]; while (par[pth[0]] != null) pth.unshift(par[pth[0]]); return pth; };
  const showPath = (pth, cap) => { const nr = {}, er = {}; pth.forEach(n => nr[n] = 'path'); for (let i = 1; i < pth.length; i++) er[G.key(pth[i - 1], pth[i])] = 'path'; D.push({ g: 1, nr, er, cap, note: pth.join(' → ') }); };
  if (algo === 'bfs' || algo === 'dfs') {
    const seen = new Set([s0]), par = {}, order = []; let prevCur = null, done = false;
    if (algo === 'bfs') {
      const q = [s0];
      D.push({ nr: { [s0]: 'front' }, cap: `start at **${s0}**`, read: `queue: ${s0}`, note: 'nearest first, ring by ring' });
      while (q.length && !done && D.length < 80) {
        const u = q.shift(); order.push(u);
        D.push({ g: 1, nr: { [u]: 'cur', ...(prevCur ? { [prevCur]: 'done' } : {}) }, cap: `visit **${u}**`, read: `queue: ${q.join(' ') || '—'}`, note: `order: ${order.join(' → ')}` });
        prevCur = u;
        if (u === tgt) { done = true; break; }
        const nw = G.adj[u].map(x => x[0]).filter(w => !seen.has(w));
        nw.forEach(w => { seen.add(w); par[w] = u; q.push(w); });
        if (nw.length) { const nr = {}, er = {}; nw.forEach(w => { nr[w] = 'front'; er[G.key(u, w)] = 'tree'; }); D.push({ nr, er, cap: `queue ${nw.join(', ')}`, read: `queue: ${q.join(' ')}` }); }
        else D.push({ cap: `${u}: nothing new`, read: `queue: ${q.join(' ') || '—'}` });
      }
    } else {
      D.push({ nr: { [s0]: 'front' }, cap: `start at **${s0}**`, read: `stack: ${s0}`, note: 'go deep first, back up at dead ends' });
      const stack = [];
      const visit = u => {
        if (done || D.length > 80) return;
        stack.push(u); order.push(u);
        D.push({ g: 1, nr: { [u]: 'cur', ...(prevCur && prevCur !== u ? { [prevCur]: 'done' } : {}) }, cap: `visit **${u}**`, read: `stack: ${stack.join(' ')}`, note: `order: ${order.join(' → ')}` }); prevCur = u;
        if (u === tgt) { done = true; return; }
        for (const [w] of G.adj[u]) {
          if (seen.has(w) || done) continue; seen.add(w); par[w] = u;
          D.push({ er: { [G.key(u, w)]: 'tree' }, nr: { [w]: 'front' }, cap: `go deeper: ${u} → ${w}` });
          visit(w);
          if (!done) { D.push({ nr: { [prevCur]: 'done', [u]: 'cur' }, cap: `dead end → back to ${u}`, read: `stack: ${stack.join(' ')}` }); prevCur = u; }
        }
        stack.pop();
      };
      visit(s0);
    }
    if (tgt && seen.has(tgt)) showPath(pathTo(par, tgt), `${s0} → ${tgt} in ${pathTo(par, tgt).length - 1} hops`);
    else D.push({ g: 1, nr: prevCur ? { [prevCur]: 'done' } : {}, cap: `visited all ${order.length}`, note: `order: ${order.join(' → ')}` });
  } else if (algo === 'dijkstra' || algo === 'shortest_path') {
    const dist = {}, par = {}, doneS = new Set(), lab = {}; ids.forEach(n => { dist[n] = Infinity; lab[n] = '∞'; }); dist[s0] = 0; lab[s0] = '0';
    D.push({ lab, nr: { [s0]: 'front' }, cap: `distance to **${s0}** = 0, the rest ∞`, read: 'settled: —' });
    let prev = null;
    while (doneS.size < ids.length && D.length < 90) {
      let u = null; ids.forEach(n => { if (!doneS.has(n) && dist[n] < Infinity && (u == null || dist[n] < dist[u])) u = n; });
      if (u == null) break; doneS.add(u);
      D.push({ g: 1, nr: { [u]: 'cur', ...(prev ? { [prev]: 'done' } : {}) }, cap: `closest unsettled: **${u}** (${msG(dist[u])})`, read: `settled: ${[...doneS].join(' ')}` }); prev = u;
      if (u === tgt) break;
      for (const [w, wt] of G.adj[u]) {
        if (doneS.has(w)) continue;
        const nd = dist[u] + wt;
        if (nd < dist[w]) { const old = dist[w]; const er = { [G.key(u, w)]: 'tree' }; if (par[w] != null) er[G.key(par[w], w)] = ''; dist[w] = nd; par[w] = u; D.push({ lab: { [w]: msG(nd) }, er, nr: { [w]: 'front' }, cap: `${w}: ${old === Infinity ? '∞' : msG(old)} → ${msG(nd)}` }); }
        else D.push({ er: { [G.key(u, w)]: 'try' }, cap: `${w}: ${msG(nd)} is no better than ${msG(dist[w])}` }), D.push({ er: { [G.key(u, w)]: '' } });
      }
    }
    if (tgt && dist[tgt] < Infinity) showPath(pathTo(par, tgt), `shortest ${s0} → ${tgt} = **${msG(dist[tgt])}**`);
  } else if (algo === 'topo' || algo === 'topological') {
    const indeg = {}; ids.forEach(n => indeg[n] = 0); G.edges.forEach(([a, b]) => indeg[b]++);
    const lab = {}; ids.forEach(n => lab[n] = String(indeg[n]));
    D.push({ lab, cap: 'number = arrows still pointing in', read: 'order: —', note: 'start with anything at 0' });
    const order = [], q = ids.filter(n => indeg[n] === 0); let prev = null;
    while (q.length && D.length < 80) {
      q.sort((a, b) => a.localeCompare(b, 'en', { numeric: true })); const u = q.shift(); order.push(u);
      D.push({ g: 1, nr: { [u]: 'cur', ...(prev ? { [prev]: 'done' } : {}) }, cap: `**${u}** has nothing left before it`, read: `order: ${order.join(' → ')}` }); prev = u;
      const nl = {}, er = {};
      G.adj[u].forEach(([w]) => { indeg[w]--; nl[w] = String(indeg[w]); er[G.key(u, w)] = 'tree'; if (indeg[w] === 0) q.push(w); });
      if (Object.keys(nl).length) D.push({ lab: nl, er, cap: `remove its arrows: ${Object.keys(nl).join(', ')} −1` });
    }
    D.push({ g: 1, nr: prev ? { [prev]: 'done' } : {}, cap: order.length === ids.length ? 'every arrow points forward' : 'a cycle — no valid order', note: `order: ${order.join(' → ')}` });
  } else D.push({ cap: `unknown algo "${msStr(algo, 16)}"` });
  return D;
}
// node centre in diagram units: x across the width, y down the height with room above the top row for distance labels
const msGraphR = G => G.nodes.length > 10 ? 40 : 48;
function msGraphXY(G, nd) { const r = msGraphR(G), pad = r + 22, top = pad + 60; return [pad + (MS_DW - 2 * pad) * clamp(+nd.x, 0, 100) / 100, top + (MS_DH - top - pad) * clamp(+nd.y, 0, 100) / 100]; }
function msGraphDraw(v, S0, s, sp, p, praw, uid, lt, c) {
  const G = v.__g || (v.__g = msGraph(v)), n = G.nodes.length, r = msGraphR(G); let o = '';
  const idle = c.idle || 0, gt = c.gt || 0;
  const P_ = {}; G.nodes.forEach(nd => P_[nd.id] = msGraphXY(G, nd));
  const ecol = { tree: 'a', try: 'hot', path: 'ok' };
  // edges that change role in this step draw on one after another (the frontier spreads as a wave)
  const fresh = G.edges.map(([a, b]) => G.key(a, b)).filter(k => (s.er[k] || '') && (s.er[k] || '') !== (sp.er[k] || ''));
  const pathPts = [];
  G.edges.forEach(([a, b, w]) => {
    const k = G.key(a, b), role = s.er[k] || '', prole = sp.er[k] || '', [x1, y1] = P_[a], [x2, y2] = P_[b];
    const L = Math.hypot(x2 - x1, y2 - y1) || 1, ux = (x2 - x1) / L, uy = (y2 - y1) / L, sx = x1 + ux * r, sy = y1 + uy * r, ex = x2 - ux * r, ey = y2 - uy * r;
    o += G.dir ? msArrow(sx, sy, ex - ux * 3, ey - uy * 3, 'fg', 2, .5, 22) : msLn(sx, sy, ex, ey, 'fg', 2, .45);
    if (role || prole) {
      // the walker's edge draws from the node it was reached from
      let fx = sx, fy = sy, tx = ex, ty = ey; const rev = (s.nr[a] === 'front' && (s.nr[b] === 'cur' || sp.nr[b] === 'cur')) || (s.nr[a] && !s.nr[b] && false);
      if (rev) { [fx, fy, tx, ty] = [ex, ey, sx, sy]; }
      const j = fresh.indexOf(k), q = role === prole ? 1 : role ? moSmooth(moLag(praw, Math.max(0, j), Math.max(1, fresh.length), .35)) : 1;
      const col = role && prole && role !== prole ? msMx(ecol[prole] || 'a', ecol[role] || 'a', p) : (ecol[role || prole] || 'a');
      const op = role ? 1 : 1 - p;
      if (prole && role && prole !== role) o += msLn(fx, fy, tx, ty, col, lerp(prole === 'path' ? 5 : 3.6, role === 'path' ? 5 : 3.6, p), 1);
      else o += msLn(fx, fy, lerp(fx, tx, q), lerp(fy, ty, q), col, (role || prole) === 'path' ? 5 : 3.6, op);
      if (role === 'path') pathPts.push([[sx, sy], [ex, ey], a, b]);
    }
    if (v.weights !== false && (w !== 1 || /dijkstra|shortest/.test(String(v.algo)))) { const mx = (x1 + x2) / 2, my = (y1 + y2) / 2, t = msG(w); o += msRect(mx - 12 - t.length * 11, my - 24, 24 + t.length * 22, 48, { fill: 'bg', fo: 1, s: 'mut', w: 1.2, op: 1, rx: 8 }) + msTx(mx, my + 2, t, { size: 36, c: role !== prole ? msMx(prole ? (ecol[prole] || 'fg') : 'fg', role ? (ecol[role] || 'fg') : 'fg', p) : role ? (ecol[role] || 'fg') : 'fg' }); }
  });
  // the found path: a bright pulse keeps travelling along it while the narration lands the result
  if (pathPts.length && idle > 0 && !c.scratch) {
    const ids = {}; pathPts.forEach(([, , a, b]) => { ids[a] = (ids[a] || 0) + 1; ids[b] = (ids[b] || 0) + 1; });
    let cur = Object.keys(ids).find(k => ids[k] === 1 && String(k) === String(v.start)) || Object.keys(ids).find(k => ids[k] === 1), pts = [P_[cur]], used = new Set();
    for (let g = 0; g < pathPts.length; g++) { const e = pathPts.findIndex((q, i) => !used.has(i) && (String(q[2]) === String(cur) || String(q[3]) === String(cur))); if (e < 0) break; used.add(e); cur = String(pathPts[e][2]) === String(cur) ? pathPts[e][3] : pathPts[e][2]; pts.push(P_[cur]); }
    if (pts.length > 1) { const per = 2.4, ph = ((Math.max(0, lt - c.hold0)) % per) / 1.5; o += moPassingFlash(msPts(pts), ph, msC('hot'), msW(6), .3); }
  }
  const nstyle = { front: ['hot', null, 3], cur: ['hot', 'hot', 4], done: ['a', 'a', 2.5], path: ['ok', 'ok', 4] };
  G.nodes.forEach(nd => {
    const [x, y] = P_[nd.id], role = s.nr[nd.id] || '', pr = sp.nr[nd.id] || '', A = nstyle[pr] || ['fg', null, 2], B = nstyle[role] || ['fg', null, 2];
    let k = role === 'cur' && pr !== 'cur' && c.k >= 0 && !c.scratch ? moIndicate(praw, 1.18).k : 1;
    o += msCirc(x, y, r * k, { s: msMx(A[0], B[0], p), fill: msMx(A[1] || 'bg', B[1] || 'bg', p), fo: lerp(A[1] ? .4 : 1, B[1] ? .4 : 1, p), w: lerp(A[2], B[2], p), op: 1 });
    // nodes waiting in the queue / on the frontier: a dashed ring slowly turning around them
    if (role === 'front' && !c.scratch) { const q = pr === 'front' ? 1 : p; o += `<circle cx="${msR(x)}" cy="${msR(y)}" r="${msR(r + 13)}" style="fill:none;stroke:${msC('hot')};stroke-width:${msW(2)};stroke-dasharray:10 9;stroke-dashoffset:${msR(-(gt * 14) % 19)};opacity:${msOp(.75 * q)}"/>`; }
    o += msTx(x, y + 2, nd.label, { size: r * .85 * Math.max(1, k * .95), c: 'fg', font: 'serif' });
    const lb = s.lab[nd.id], lbp = sp.lab[nd.id];
    if (lb != null) {
      const a_ = +lbp, b_ = +lb;
      if (lb !== lbp && Number.isFinite(a_) && Number.isFinite(b_) && lbp != null) o += msTx(x, y - r - 26, msG(lerp(a_, b_, p), /\./.test(lb) ? 2 : 0), { size: 38, c: 'hot', weight: 500 });   // distances roll
      else if (lb !== lbp && lbp != null) { o += msTx(x, y - r - 26 - 16 * p, lbp, { size: 38, c: 'hot', op: 1 - p, weight: 500 }) + msTx(x, y - r - 26 + 16 * (1 - p), lb, { size: 38, c: 'hot', op: p, weight: 500 }); }
      else o += msTx(x, y - r - 26, lb, { size: 38, c: 'hot', op: lb === lbp ? 1 : p, weight: 500 });
    }
  });
  return o;
}
// the camera never crops the graph: every node, its ring and the distance label above it stay in frame (the whole graph
// is the focus; the idle lean toward the current node is cut back so nothing leaves the frame)
const msGraphKeep = v => {
  const G = v.__g || (v.__g = msGraph(v)), r = msGraphR(G), P = G.nodes.map(nd => msGraphXY(G, nd));
  if (!P.length) return null;
  const xs = P.map(q => q[0]), ys = P.map(q => q[1]), x0 = Math.min(...xs) - r - 16, y0 = Math.min(...ys) - r - 64;
  return { x: x0, y: y0, w: Math.max(...xs) + r + 16 - x0, h: Math.max(...ys) + r + 16 - y0 };
};
S.graph_walk = (root, v, sc, ctx) => { const I = msGraphInit(v); return msMk('graph_walk', I, msGraphGen, msGraphApply, msGraphDraw, { keep: msGraphKeep, zmax: 1.25 })(root, v, sc, ctx); };

// =====================================================================================================
// fn_plot — a function curve with a moving point and tangent / Riemann area / secant → tangent / Newton's method
// data: fn (math string, parsed safely), x [a,b], y [c,d], mode, at [stops], from/to + ns (area), x0 + hs (secant), iters (newton), label
// steps: {x, tan, n, exact, h, cap, read}
// =====================================================================================================
function msPlotInit(v) {
  const X = asArr(v.x).length === 2 ? v.x.map(q => msNum(q)) : [-3, 3], f = compileFn(String(v.fn ?? 'x^2'), []), fx = x => { try { return f(x, {}); } catch (e) { return NaN; } };
  let Y = asArr(v.y).length === 2 ? v.y.map(q => msNum(q)) : null;
  if (!Y) { const ys = []; for (let k = 0; k <= 200; k++) { const y = fx(X[0] + (X[1] - X[0]) * k / 200); if (Number.isFinite(y)) ys.push(y); } const lo = Math.min(0, ...ys), hi = Math.max(0, ...ys); Y = [lo - (hi - lo) * .08 - .01, hi + (hi - lo) * .1 + .01]; }
  const mode = String(v.mode || 'tangent');
  return { X, Y, mode, x: msNum(v.x0 ?? asArr(v.at)[0] ?? (X[0] + X[1]) / 2), tan: mode === 'tangent' ? 1 : 0, n: 0, exact: 0, h: null };
}
function msPlotApply(s, d) { ['x', 'n', 'h'].forEach(k => { if (d[k] !== undefined) s[k] = d[k] == null ? null : msNum(d[k], s[k]); }); if (d.tan !== undefined) s.tan = d.tan ? 1 : 0; if (d.exact !== undefined) s.exact = d.exact ? 1 : 0; return s; }
function msPlotGen(v, S) {
  const f = compileFn(String(v.fn ?? 'x^2'), []), fx = x => { try { return f(x, {}); } catch (e) { return NaN; } }, D = [], lab = msStr(v.label ?? `f(x) = ${v.fn ?? 'x^2'}`, 30);
  const der = x => (fx(x + 1e-5) - fx(x - 1e-5)) / 2e-5, mode = S.mode;
  if (mode === 'area') {
    const a = msNum(v.from ?? S.X[0]), b = msNum(v.to ?? S.X[1]), ns = asArr(v.ns ?? [2, 4, 8, 16, 32]).slice(0, 10).map(x => clamp(Math.round(msNum(x, 4)), 1, 200));
    D.push({ cap: `area under ${lab}`, read: `from ${msG(a)} to ${msG(b)}` });
    ns.forEach((n, i) => { let sum = 0; const w = (b - a) / n; for (let k = 0; k < n; k++) sum += fx(a + (k + .5) * w) * w; D.push({ g: 1, n, cap: `${n} rectangles`, read: `n = ${n}   sum ≈ ${msF(sum, 4)}`, long: 1 }); });
    let I = 0; const N = 600, w = (b - a) / N; for (let k = 0; k <= N; k++) I += fx(a + k * w) * (k === 0 || k === N ? 1 : k % 2 ? 4 : 2); I *= w / 3;
    D.push({ g: 1, n: 0, exact: 1, cap: `infinitely thin → exactly **${msF(I, 4)}**`, read: `∫ = ${msF(I, 4)}`, long: 1 });
  } else if (mode === 'secant') {
    const x0 = S.x, hs = asArr(v.hs ?? [2, 1, .5, .25, .1, .01]).slice(0, 12).map(x => msNum(x, 1));
    D.push({ h: hs[0], cap: 'slope between two points', read: `h = ${msG(hs[0])}` });
    hs.forEach((hh, i) => D.push({ g: 1, h: hh, cap: i === 0 ? 'rise over run' : 'pull the second point closer', read: `h = ${msG(hh)}   slope = ${msF((fx(x0 + hh) - fx(x0)) / hh, 4)}`, long: 1 }));
    D.push({ g: 1, h: null, tan: 1, cap: `the limit: slope **${msF(der(x0), 3)}**`, read: `f′(${msG(x0)}) = ${msF(der(x0), 4)}` });
  } else if (mode === 'newton') {
    let x = S.x; const it = clamp(Math.round(v.iters ?? 5), 1, 12);
    D.push({ x, tan: 0, cap: `solve ${lab.replace(/^f\(x\) = /, '')} = 0`, read: `x₀ = ${msF(x, 6)}` });
    for (let k = 1; k <= it; k++) {
      const m = der(x); if (!Number.isFinite(m) || Math.abs(m) < 1e-12) break;
      const nx = x - fx(x) / m;
      D.push({ g: 1, tan: 1, cap: `tangent at x = ${msF(x, 4)}`, read: `slope = ${msF(m, 4)}` });
      D.push({ x: nx, tan: 0, cap: `where it hits zero → next guess`, read: `x${'₀₁₂₃₄₅₆₇₈₉'[k] || k} = ${msF(nx, 6)}`, long: 1 });
      x = nx;
    }
    D.push({ g: 1, cap: `digits double each step`, note: `root ≈ ${msF(x, 6)}` });
  } else {
    const at = asArr(v.at ?? [S.X[0] + (S.X[1] - S.X[0]) * .2, (S.X[0] + S.X[1]) / 2, S.X[0] + (S.X[1] - S.X[0]) * .8]).slice(0, 30).map(x => msNum(x));
    const tan = mode === 'tangent';
    D.push({ x: at[0], cap: lab, read: tan ? `x = ${msF(at[0], 2)}   slope = ${msF(der(at[0]), 3)}` : `x = ${msF(at[0], 2)}   f(x) = ${msF(fx(at[0]), 3)}` });
    at.slice(1).forEach(x => D.push({ g: 1, x, cap: tan ? (Math.abs(der(x)) < 1e-3 ? 'flat here: slope 0' : der(x) > 0 ? `rising: slope ${msF(der(x), 2)}` : `falling: slope ${msF(der(x), 2)}`) : `x = ${msF(x, 2)}`, read: tan ? `x = ${msF(x, 2)}   slope = ${msF(der(x), 3)}` : `x = ${msF(x, 2)}   f(x) = ${msF(fx(x), 3)}`, long: 1 }));
  }
  return D;
}
function msPlotDraw(v, S0, s, sp, p, praw, uid, lt, c) {
  const idle = c.idle || 0, gt = c.gt || 0;
  const f = v.__f || (v.__f = compileFn(String(v.fn ?? 'x^2'), [])), fx = x => { try { return f(x, {}); } catch (e) { return NaN; } };
  const [x0, x1] = s.X, [y0, y1] = s.Y, m = { l: 84, r: 24, t: 64, b: 62 };
  const X = x => m.l + (MS_DW - m.l - m.r) * (x - x0) / (x1 - x0), Y = y => MS_DH - m.b - (MS_DH - m.t - m.b) * (y - y0) / (y1 - y0);
  const der = x => (fx(x + 1e-5) - fx(x - 1e-5)) / 2e-5; let o = '';
  const ax = clamp(0, y0, y1), ay = clamp(0, x0, x1);
  o += msLn(X(x0), Y(ax), X(x1), Y(ax), 'mut', 1.8, .9) + msLn(X(ay), Y(y0), X(ay), Y(y1), 'mut', 1.8, .9);
  niceTicks(x0, x1, 4).forEach(t => { if (Math.abs(t) < 1e-9) return; o += msLn(X(t), Y(ax) - 8, X(t), Y(ax) + 8, 'mut', 1.6, .8) + msTx(X(t), Y(ax) + 34, msG(t, 2), { size: 35, c: 'mut' }); });
  niceTicks(y0, y1, 4).forEach(t => { if (Math.abs(t) < 1e-9) return; o += msLn(X(ay) - 8, Y(t), X(ay) + 8, Y(t), 'mut', 1.6, .8) + msTx(X(ay) - 14, Y(t), msG(t, 2), { size: 35, c: 'mut', anchor: 'end' }); });
  // area: rectangles or exact fill
  if (s.mode === 'area') {
    const a = msNum(v.from ?? x0), b = msNum(v.to ?? x1);
    // new rectangles grow up from the axis one after another (lagged); the old set fades as they arrive
    const rects = (n, op, g) => { let r_ = ''; const w = (b - a) / n, lag = Math.min(.3, 3 / n); for (let k = 0; k < n; k++) { const xm = a + (k + .5) * w, y = fx(xm); if (!Number.isFinite(y)) continue; const gq = g == null ? 1 : moSmooth(moLag(g, k, n, lag)); if (gq <= 0) continue; const yy = y * gq; r_ += msRect(X(a + k * w), Math.min(Y(yy), Y(0)), X(a + (k + 1) * w) - X(a + k * w), Math.abs(Y(yy) - Y(0)), { s: 'a', fill: 'a', fo: .3, w: n > 40 ? .8 : 1.8, op, rx: 0 }); } return r_; };
    if (sp.n && sp.n !== s.n) o += rects(sp.n, 1 - p);
    if (s.n) o += rects(s.n, 1, sp.n === s.n ? null : praw);
    if (s.exact) { const pts = [[X(a), Y(0)]]; for (let k = 0; k <= 120; k++) { const x = a + (b - a) * k / 120; pts.push([X(x), Y(clamp(fx(x), y0, y1))]); } pts.push([X(b), Y(0)]); o += msPath(msPts(pts) + ' Z', { fill: 'ok', fo: .38, s: 'ok', w: 2, op: sp.exact ? 1 : p }); }
  }
  // curve, broken where it leaves the frame
  let d = '', pen = false;
  for (let k = 0; k <= 300; k++) { const x = x0 + (x1 - x0) * k / 300, y = fx(x); if (!Number.isFinite(y) || y < y0 - (y1 - y0) || y > y1 + (y1 - y0)) { pen = false; continue; } d += (pen ? 'L' : 'M') + msR(X(x)) + ',' + msR(Y(clamp(y, y0 - (y1 - y0) * .1, y1 + (y1 - y0) * .1))); pen = true; }
  o += `<defs><clipPath id="pc${msUid}"><rect x="${m.l - 10}" y="${m.t - 10}" width="${MS_DW - m.l - m.r + 20}" height="${MS_DH - m.t - m.b + 20}"/></clipPath></defs>`;
  o += `<g clip-path="url(#pc${msUid})">` + msPath(d, { s: 'fg', w: 3.4, op: 1 });
  const x = s.mode === 'area' ? null : lerp(sp.x, s.x, p);
  if (x != null && Number.isFinite(fx(x))) {
    const y = fx(x), sl = der(x), span = (x1 - x0) * .28;
    const tq = s.tan ? (sp.tan ? 1 : p) : (sp.tan ? 1 - p : 0);
    // the tangent grows out of the point both ways, and rides along with it
    if (tq > 0) { const sg = s.tan && !sp.tan ? moSmooth(p) : 1, sp_ = span * sg; o += msLn(X(x - sp_), Y(y - sl * sp_), X(x + sp_), Y(y + sl * sp_), 'a', 3.4, tq); }
    if (s.mode === 'newton' && tq > 0 && Math.abs(sl) > 1e-12) { const nx = x - y / sl; o += msLn(X(x), Y(y), X(nx), Y(0), 'a', 3, tq) + msCirc(X(nx), Y(0), 7, { s: 'ok', w: 3, op: tq }); }
    if (s.mode === 'newton') o += msLn(X(x), Y(0), X(x), Y(y), 'mut', 1.6, .8, ';stroke-dasharray:6 6') + msCirc(X(x), Y(0), 6, { fill: 'ok' });
    if (s.mode === 'secant' && (s.h != null || sp.h != null)) {
      const hh = lerp(sp.h ?? s.h ?? 0, s.h ?? sp.h ?? 0, p), x2 = x + hh, y2 = fx(x2), ss = (y2 - y) / (hh || 1e-9), sq = s.h != null ? 1 : 1 - p;
      o += msLn(X(x - span), Y(y - ss * span), X(x2 + span * .6), Y(y2 + ss * span * .6), 'v', 3, sq) + msCirc(X(x2), Y(y2), 9, { fill: 'v', op: sq });
      o += msLn(X(x), Y(y), X(x2), Y(y), 'mut', 1.4, .7 * sq, ';stroke-dasharray:6 6') + msLn(X(x2), Y(y), X(x2), Y(y2), 'mut', 1.4, .7 * sq, ';stroke-dasharray:6 6');
    }
    o += msCirc(X(x), Y(y), 16 * (1 + .08 * Math.sin(2 * Math.PI * gt / 1.6) * idle), { fill: 'hot' });
  }
  o += '</g>';
  if (v.label !== false) o += msTx(MS_DW - m.r - 4, 24, msStr(v.label ?? `f(x) = ${v.fn ?? 'x^2'}`, 30), { size: 40, c: 'fg', font: 'serif', italic: true, anchor: 'end', op: .9 });
  return o;
}
// the x / slope readout tracks the point while it slides along the curve
const msPlotLive = (v, s, sp, p) => {
  if (s.mode === 'area' || s.mode === 'newton' || s.mode === 'secant' || s.x === sp.x) return null;
  const f = v.__f || (v.__f = compileFn(String(v.fn ?? 'x^2'), [])), fx = x => { try { return f(x, {}); } catch (e) { return NaN; } }, x = lerp(sp.x, s.x, p);
  return s.mode === 'tangent' ? `x = ${msF(x, 2)}   slope = ${msF((fx(x + 1e-5) - fx(x - 1e-5)) / 2e-5, 3)}` : `x = ${msF(x, 2)}   f(x) = ${msF(fx(x), 3)}`;
};
S.fn_plot = (root, v, sc, ctx) => { const I = msPlotInit(v); return msMk('fn_plot', I, msPlotGen, msPlotApply, msPlotDraw, { live: msPlotLive, create: () => ({ ox: 84, oy: MS_DH - 62 }), zmax: 2.2,
  // Newton: the camera closes in on the root as the guesses converge
  cam: (v_, st) => { if (st.mode !== 'newton') return null; const [x0, x1] = st.X, [y0, y1] = st.Y, m = { l: 84, r: 24, t: 64, b: 62 }, X = x => m.l + (MS_DW - m.l - m.r) * (x - x0) / (x1 - x0), Y = y => MS_DH - m.b - (MS_DH - m.t - m.b) * (y - y0) / (y1 - y0);
    const f = v_.__f || (v_.__f = compileFn(String(v_.fn ?? 'x^2'), [])); let y; try { y = f(st.x, {}); } catch (e) { y = 0; } if (!Number.isFinite(y)) return null;
    const ax = X(st.x), ay = Y(clamp(y, y0, y1)), az = Y(clamp(0, y0, y1)); const x_ = Math.min(ax, X(st.x - (x1 - x0) * .12)), w_ = Math.max(Math.abs(ax - x_) * 2, 220); return { x: ax - w_ / 2, y: Math.min(ay, az) - 60, w: w_, h: Math.abs(ay - az) + 120 }; } })(root, v, sc, ctx); };

// test hook: the generated step list for a visual (no DOM), used by tests/test_mathshort.py
window.__msSteps = v => {
  const T = { algo_array: [msArrInit, msArrGen, msArrApply], num_grid: [msGridInit, msGridGen, msGridApply], descent: [msDescInit, msDescGen, msDescApply], linmap: [msLinInit, msLinGen, msLinApply], circle_fn: [msCircInit, msCircGen, msCircApply], buckets: [msBucInit, msBucGen, msBucApply], graph_walk: [msGraphInit, msGraphGen, msGraphApply], fn_plot: [msPlotInit, msPlotGen, msPlotApply] }[v.type];
  if (!T) return null; const I = T[0](v); const D = Array.isArray(v.steps) && v.steps.length ? v.steps : T[1](v, I);
  return msSnap(I, D, T[2]).map(s => ({ cap: s.cap, read: s.read, note: s.note, g: s.g }));
};
