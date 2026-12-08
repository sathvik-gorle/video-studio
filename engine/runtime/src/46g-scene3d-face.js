// ---------- scene3d faces (F-FACE): speech-driven mouths, living eyes and brows, face light, speaker rule, face QA ----------
// One facial system for every cast style (chunky, blocky, ps2, faceted, ink cards, the sidekick's screen):
//  * speech: prebuild (engine/face_track.py) embeds visual.faceTrack = {hz, env[0..100 @60 Hz], spk[[a,b,who]], vt[], vd[], vc}
//    (scene-local). Viseme = mouth SHAPE, envelope = OPENING; coarticulation by a ±70 ms triangular blend; silence closes.
//    Without a track the words of the timeline give an estimate (never a blind flap).
//  * speaker rule: in multi-voice scenes ("lines" with "who") only the line's speaker moves the mouth; narrator
//    voice-over moves a mouth only for a character with an active talk action / to-camera address, or named by
//    "narrator": "<name>" on the visual or the video. Listeners keep the mouth closed and react (blink, nod, brows).
//  * state: s3FaceUpdate (called from 46d's face hook) writes rig.face.fs = {lid, gx, gy, bl, by, ..., M: mouth params};
//    the live layer (46b) adds glances, then s3FaceDraw paints the decals (3D styles); ink (46f) and the screen bot read fs.
//  * 3D styles: eyes (with socket, lid, iris, lashes, brow) and mouth (lips, dark interior, teeth, tongue) are canvas
//    decals fitted to the head surface by raycasts (no floating stickers, polygon offset against z-fighting).
//  * a soft per-character face fill (two point lights for the speaker / nearest named people) keeps faces readable on dark sets.
//  * QA: window.__s3FaceReport() per speaking stretch; s3FaceSpeakerYaw(name, t) for the shot solver; speakerYaw in __s3MotionReport.
// Deterministic: pure functions of time + seeds; track data is numbers and a code string, validated here.
const S3F = { ft: NaN, rep: [], focus: [], lights: null, probe: null, pend: [], q: null };
const S3F_CODES = 'XMFLSCAEOU';
// viseme → [open, wid, round, teeth, tongue, fv, press]
const S3F_VIS = {
  X: [0, .45, 0, 0, 0, 0, 0], M: [0, .5, 0, 0, 0, 0, 1], F: [.18, .62, 0, 1, 0, 1, 0], L: [.5, .62, 0, .8, 1, 0, 0],
  S: [.3, .74, 0, 1, 0, 0, 0], C: [.36, .32, .65, 1, 0, 0, 0], A: [1, .8, 0, .55, .35, 0, 0], E: [.52, 1, 0, .95, .2, 0, 0],
  O: [.8, .34, 1, .2, .25, 0, 0], U: [.36, .12, 1, 0, 0, 0, 0],
};
// expression mouth → base params (smile -1..1, asym, wavy, clench) used at rest and blended under speech
const S3F_EXM = {
  smile: { smile: .55, open: 0 }, grin: { smile: .95, open: .42, teeth: 1, wid: .95 }, frown: { smile: -.6 }, flat: { smile: 0, wid: .5 },
  o: { open: .45, round: 1, wid: .2 }, open: { open: .75, wid: .6, teeth: .4 }, smirk: { smile: .45, asym: .7 }, wavy: { wavy: 1, smile: -.1 },
  teeth: { open: .3, teeth: 1, wid: .95, clench: 1, smile: -.15 }, wail: { open: 1, smile: -.55, wid: .85, teeth: .5 },
};
// face layout per cast style: eye x (head widths), eye/mouth y (head heights), decal widths (head widths); bean = dark bean eyes
const S3F_STYLE = {
  chunky: { ex: .225, ey: .06, my: -.25, ew: .31, mw: .54, bean: 1 }, blocky: { ex: .22, ey: .07, my: -.24, ew: .3, mw: .54, bean: 1 },
  ps2: { ex: .205, ey: .07, my: -.27, ew: .27, mw: .48, bean: 0 }, faceted: { ex: .215, ey: .06, my: -.25, ew: .3, mw: .52, bean: 0 },
};

// ---------------------------------------------------------------- speech tracks
function s3FaceNums(a, lo, hi, max) {
  if (!Array.isArray(a) || a.length > max) return null;
  const o = new Float32Array(a.length);
  for (let i = 0; i < a.length; i++) { const v = +a[i]; if (!Number.isFinite(v)) return null; o[i] = clamp(v, lo, hi); }
  return o;
}
function s3FaceTrackLoad(x) {
  if (!x || typeof x !== 'object' || Array.isArray(x)) return null;
  const hz = +x.hz; if (!(hz >= 10 && hz <= 240)) return null;
  const tr = { hz, env: null, spk: [], vt: null, vd: null, vc: '' };
  if (x.env != null) { tr.env = s3FaceNums(x.env, 0, 100, 60 * 3600 * 2); if (!tr.env) return null; for (let i = 0; i < tr.env.length; i++) tr.env[i] /= 100; }
  if (!Array.isArray(x.spk) || x.spk.length > 5000) return null;
  for (const s of x.spk) { if (!Array.isArray(s) || s.length < 2) return null; const a = +s[0], b = +s[1]; if (!Number.isFinite(a) || !Number.isFinite(b)) return null; tr.spk.push({ a, b, who: s3n(typeof s[2] === 'string' ? s[2].slice(0, 40) : '') }); }
  tr.vt = s3FaceNums(x.vt || [], -1e3, 1e7, 2e5); tr.vd = s3FaceNums(x.vd || [], 0, 1e5, 2e5);
  const vc = typeof x.vc === 'string' ? x.vc : '';
  if (!tr.vt || !tr.vd || tr.vt.length !== tr.vd.length || vc.length !== tr.vt.length || !/^[XMFLSCAEOU]*$/.test(vc)) return null;
  tr.vc = vc; return tr;
}
// fallback: a word-timing-only estimate (same viseme table, envelope humps per word)
const S3F_DIG = [['tch', 'C'], ['igh', 'A'], ['ph', 'F'], ['th', 'L'], ['sh', 'C'], ['ch', 'C'], ['wh', 'U'], ['ck', 'S'], ['ng', 'S'], ['qu', 'SU'], ['oo', 'U'], ['ee', 'E'], ['ea', 'E'],
  ['ie', 'E'], ['ou', 'O'], ['ow', 'O'], ['oa', 'O'], ['ai', 'E'], ['ay', 'E'], ['au', 'O'], ['aw', 'O'], ['gh', ''], ['kn', 'S'], ['mb', 'M'], ['er', 'C'], ['ir', 'C'], ['ur', 'C']];
const S3F_ONE = { a: 'A', e: 'E', i: 'E', o: 'O', u: 'A', y: 'E', b: 'M', m: 'M', p: 'M', f: 'F', v: 'F', l: 'L', w: 'U', r: 'C', j: 'C' };
const S3F_WORDS = { the: 'LA', a: 'A', i: 'AE', you: 'EU', to: 'SU', of: 'AF', and: 'AS', is: 'ES', it: 'ES', that: 'LAS', was: 'UAS', for: 'FO', with: 'UEL', be: 'ME', my: 'MA', me: 'ME', we: 'UE', no: 'SO', so: 'SO', but: 'MAS', not: 'SOS', what: 'UAS', one: 'UAS', who: 'U', why: 'UA', oh: 'O' };
function s3FaceG2V(word) {
  let w = String(word).toLowerCase().replace(/[^a-z0-9]+/g, ''); if (!w) return '';
  if (S3F_WORDS[w]) return S3F_WORDS[w];
  if (w.length > 3 && /[^aeiouy]e$/.test(w) && /[aeiouy]/.test(w[w.length - 3])) w = w.slice(0, -1);
  let out = '', i = 0;
  while (i < w.length) { const d = S3F_DIG.find(([g]) => w.startsWith(g, i)); if (d) { out += d[1]; i += d[0].length; continue; } const ch = w[i]; out += /[0-9]/.test(ch) ? 'SE' : (S3F_ONE[ch] || 'S'); i++; while (i < w.length && w[i] === ch) i++; }
  return out.replace(/(.)\1+/g, '$1').slice(0, 24);
}
function s3FaceTrackEstimate(s) {
  const words = [], spk = [], sc = s.sc || {};
  if (Array.isArray(sc.lines)) sc.lines.forEach(L => (L.words || []).forEach(w => words.push({ w: w.w, s: +w.s, e: +w.e })));
  else s3Words().forEach(w => { if (w.s >= s.a - 1e-3 && w.s < s.b) words.push({ w: w.w, s: w.s - s.a, e: w.e - s.a }); });
  (sc.phrases || []).forEach(p => { if (Number.isFinite(+p.start) && Number.isFinite(+p.end)) spk.push({ a: +p.start, b: +p.end, who: s3n(p.who || '') }); });
  const vt = [], vd = []; let vc = '';
  words.forEach(w => { const v = s3FaceG2V(w.w); if (!v || !(w.e > w.s)) return; const wt = [...v].map(x => 'AEOU'.includes(x) ? 2 : x === 'M' ? 1.25 : 1), tot = wt.reduce((a, b) => a + b, 0); let t = w.s; [...v].forEach((x, i) => { const d = (w.e - w.s) * wt[i] / tot; vt.push(t * 1000); vd.push(d * 1000); vc += x; t += d; }); });
  const n = Math.max(1, Math.ceil((s.b - s.a) * 60)), env = new Float32Array(n);
  words.forEach(w => { for (let k = Math.max(0, Math.floor(w.s * 60)); k <= Math.min(n - 1, Math.ceil(w.e * 60)); k++) { const u = clamp((k / 60 - w.s) / Math.max(.05, w.e - w.s)); env[k] = Math.max(env[k], .45 + .45 * Math.sin(Math.PI * u)); } });
  return { hz: 60, env, spk, vt: Float32Array.from(vt), vd: Float32Array.from(vd), vc, est: true };
}
function s3FaceTrack(s) {
  if (!s) return null;
  if (s._ft !== undefined) return s._ft;
  const v = s.spec && s.spec.visual, raw = v && v.faceTrack;
  let tr = raw != null ? s3FaceTrackLoad(raw) : null;
  if (raw != null && !tr) s3warn('faceTrack ignored (invalid data); using word timings');
  if (!tr) tr = s3FaceTrackEstimate(s);
  return (s._ft = tr);
}
const s3FaceSceneAt = t => { if (typeof sceneAt !== 'function' || !SCN.length) return null; return SCN[sceneAt(t)] || null; };
function s3FaceEnvAt(tr, u) {
  if (!tr.env || !tr.env.length) return 0;
  const x = u * tr.hz, i = Math.floor(x); if (i < 0 || i >= tr.env.length) return 0;
  const a = tr.env[i], b = i + 1 < tr.env.length ? tr.env[i + 1] : 0; return a + (b - a) * (x - i);
}
function s3FaceVisAt(tr, u) {
  const ms = u * 1000, vt = tr.vt; let lo = 0, hi = vt.length - 1, k = -1;
  while (lo <= hi) { const m = (lo + hi) >> 1; if (vt[m] <= ms) { k = m; lo = m + 1; } else hi = m - 1; }
  return k >= 0 && ms < vt[k] + tr.vd[k] ? tr.vc[k] : 'X';
}
// blended mouth params at scene-local u: [open, wid, round, teeth, tongue, fv, press] + envelope
const S3F_P = new Float32Array(7);
function s3FaceMouthAt(tr, u) {
  const P = S3F_P; P.fill(0); let wsum = 0;
  for (let j = -3; j <= 3; j++) {
    const code = s3FaceVisAt(tr, u + j * .07 / 3), V = S3F_VIS[code] || S3F_VIS.X, w = (4 - Math.abs(j)) * (code === 'M' ? 2.4 : code === 'F' ? 1.5 : 1);
    for (let i = 0; i < 7; i++) P[i] += V[i] * w; wsum += w;
  }
  for (let i = 0; i < 7; i++) P[i] /= wsum;
  let env = s3FaceEnvAt(tr, u);
  if (!tr.env) env = 0;
  return env;
}
// the speech state of character c at time t: {spk: is the speaker now, env, P (params), pre: 0..1 anticipation}
const S3F_SP = { spk: false, env: 0, pre: 0, u: 0, tr: null, s: null, line: null, narr: false };
function s3FaceSpeech(Wd, c, t, layerTalk) {
  const o = S3F_SP; o.spk = false; o.env = 0; o.pre = 0; o.post = 0; o.tr = null; o.line = null; o.narr = false;
  const s = s3FaceSceneAt(t); if (!s || !Wd.chain || s.s3chain !== Wd.chain) return o;
  const tr = s3FaceTrack(s); if (!tr) return o;
  const u = t - s.a; o.u = u; o.tr = tr; o.s = s;
  const multi = !!(s.sc && Array.isArray(s.sc.lines) && s.sc.lines.some(l => l && l.who));
  const narr = s3n((s.spec.visual && s.spec.visual.narrator) ?? SPEC.narrator ?? '');
  const isMe = w => w && (w === c.key || (c.key && (w.startsWith(c.key) || c.key.startsWith(w))));
  const known = w => w && Wd.chars.some(x => !x.extra && x.key && (x.key === w || x.key.startsWith(w) || w.startsWith(x.key)));
  let mine = null, next = null;
  for (const sp of tr.spk) {
    const me = multi && known(sp.who) ? isMe(sp.who) : narr ? isMe(narr) : !!layerTalk;
    if (!me) continue;
    if (u >= sp.a - .06 && u <= sp.b + .1) { mine = sp; break; }
    if (sp.a > u && sp.a - u < .4 && !next) next = sp;
    if (u > sp.b + .1 && u < sp.b + .55) o.post = Math.max(o.post, sst(1 - (u - sp.b - .1) / .45));   // ease the head back after a line
  }
  if (mine) { o.spk = true; o.line = mine; o.env = s3FaceMouthAt(tr, u); if (!tr.env) o.env = s3FaceEstEnv(tr, u);
    // a narrator line mouthed by a character (a talk layer, the voiceover's "narrator" name): lips move, but it is never
    // this character's own speech for the facing checks (QA "speaks with the back to camera")
    o.narr = !(multi && known(mine.who)); }
  else if (next) o.pre = sst(1 - (next.a - u) / .4);
  return o;
}
// spans (global seconds) where c speaks by the track: background business (phone, book) stays out of them
function s3FaceBusy(Wd, c) {
  const out = [];
  ((Wd.chain && Wd.chain.scenes) || []).forEach(s => { const tr = s3FaceTrack(s); if (!tr) return;
    const multi = !!(s.sc && Array.isArray(s.sc.lines) && s.sc.lines.some(l => l && l.who)), narr = s3n((s.spec.visual && s.spec.visual.narrator) ?? SPEC.narrator ?? '');
    const isMe = w => w && (w === c.key || (c.key && (w.startsWith(c.key) || c.key.startsWith(w))));
    const known = w => w && Wd.chars.some(x => !x.extra && x.key && (x.key === w || x.key.startsWith(w) || w.startsWith(x.key)));
    tr.spk.forEach(sp => { if (multi && known(sp.who) ? isMe(sp.who) : narr ? isMe(narr) : false) out.push([s.a + sp.a - .6, s.a + sp.b + 1.2]); }); });
  return out;
}
function s3FaceEstEnv(tr, u) { return s3FaceVisAt(tr, u) !== 'X' ? .7 : 0; }
// background chatter without audio (crowd "chat"): syllables from a hash, never on the narration clock
function s3FaceChatter(c, t) {
  const k = Math.floor(t / .17), u = t / .17 - k, h = s3CastHash01(c.rig.seed || 1, k);
  const code = h < .18 ? 'M' : h < .3 ? 'X' : 'AEOUSAE'[Math.floor(h * 97) % 7];
  S3F_P.set(S3F_VIS[code]); return code === 'X' ? 0 : .55 * Math.sin(Math.PI * u);
}

// ---------------------------------------------------------------- face state (called from 46d's s3FaceSet hook)
function s3FaceBlink(c, t, per) {
  const P = per(3.6), sd = c.rig.seed || 7; let lid = 0;
  for (let i = Math.floor(t / P) - 1; i <= Math.floor(t / P); i++) {
    const h = s3CastHash01(sd, i * 5 + 1); if (h < .1) continue;
    const at = i * P + s3CastHash01(sd, i * 5 + 2) * P * .8, d = .15, u = (t - at) / d;
    if (u >= 0 && u < 1) lid = Math.max(lid, Math.sin(Math.PI * u));
    if (h > .86) { const u2 = (t - at - .26) / d; if (u2 >= 0 && u2 < 1) lid = Math.max(lid, Math.sin(Math.PI * u2)); }   // double blink
  }
  return lid;
}
function s3FaceFrame(Wd, t, cam) {
  if (S3F.ft === t && S3F.fw === Wd) return;
  S3F.ft = t; S3F.fw = Wd; S3F.cam = cam || null; if (cam) window.__s3cam = cam;
  s3FaceProbe();   // luminance of the previous frame's faces (report)
  // fill-light focus: speakers first, then the named people nearest the lens
  if (cam && !(Wd.look && Wd.look.family === 'ink')) {
    // from this frame's time only (other people's rigs may still hold the last frame's pose: keeps seeks deterministic)
    const cp = cam.position, ls = Wd.chars.filter(c => c.kind === 'person' && !c.extra && c.rig.face && c.rig.face.fs && !(typeof s3dGone === 'function' && s3dGone(c, t)));
    const key = c => { const p = s3PosAt(c, t), tk = c.layers.some(l => l.kind === 'talk' && t >= l.t0 && t <= l.t1); return [s3FaceSpeech(Wd, c, t, tk).spk ? 1 : 0, Math.hypot(p.x - cp.x, p.z - cp.z)]; };
    const ks = new Map(ls.map(c => [c, key(c)]));
    ls.sort((a, b) => (ks.get(b)[0] - ks.get(a)[0]) || (ks.get(a)[1] - ks.get(b)[1]));
    S3F.focus = ls.slice(0, 2);
    if (Wd._faceL) Wd._faceL.forEach(l => { l.intensity = 0; });   // each focus light is placed when its person is posed
  }
}
function s3FaceUpdate(Wd, c, E_, t, talking, cam) {
  const R = c.rig, F = R.face, fs = F.fs, per = Wd.per;
  s3FaceFrame(Wd, t, cam);
  if (S3F.focus.includes(c)) s3FaceLights(Wd, c);
  const sp = s3FaceSpeech(Wd, c, t, talking && talking !== 'chat');
  let env = sp.env;
  const chat = talking === 'chat' && !sp.spk;
  if (chat) env = s3FaceChatter(c, t);
  fs.spk = sp.spk || chat; fs.env = sp.spk ? env : 0; fs.line = sp.line; fs.pre = sp.pre;
  // eyes: expression lids + blinks (also on quick body turns), whites, closed (^ ^)
  let blink = s3FaceBlink(c, t, per);
  if (typeof s3PosAt === 'function') { const y0 = s3PosAt(c, t - .12).yaw, y1 = s3PosAt(c, t).yaw; if (Math.abs(wrapA(y1 - y0)) > .45) blink = Math.max(blink, Math.sin(Math.PI * clamp((t % .3) / .2))); }
  fs.closed = !!(E_.closed && !fs.spk);
  fs.lid = clamp(Math.max(E_.lid || 0, blink * .97)); fs.es = clamp(E_.e || 1, .85, 1.3); fs.wh = !!E_.wh; fs.pup = E_.pup || 0;
  // gaze: expression offset + saccades (small hops every 0.5–1.6 s); the live layer adds glances (gxL)
  const S = s3CastSlot(Wd, t + c.ph * 5, .5 + 1.1 * s3CastHash01(R.seed || 3, 9)), sk = sst(S.u * S.p / .05);
  const sx = j => (s3CastHash01(R.seed || 3, j * 3 + 21) - .5) * .5, sy = j => (s3CastHash01(R.seed || 3, j * 3 + 22) - .5) * .3;
  fs.gx = (E_.gx || 0) + lerp(sx(s3CastSlotPrev(S, S.i)), sx(S.i), sk) * (fs.spk ? .5 : 1); fs.gy = (E_.gy || 0) + lerp(sy(s3CastSlotPrev(S, S.i)), sy(S.i), sk);
  fs.gxL = 0; fs.browUp = 0;
  // brows: expression angle/lift; lift on stressed words while speaking and on anticipation
  fs.bl = E_.bl || 0; fs.by = (E_.by || 0) + .012 * sp.pre; fs.ba = E_.ba || 0;
  // mouth: expression base, speech on top (shape from visemes, opening from the envelope, smile kept)
  const X = S3F_EXM[E_.m] || S3F_EXM.smile, ms = E_.ms || 1, M = fs.M;
  M.open = (X.open || 0) * Math.min(1, ms); M.wid = X.wid ?? .5; M.round = X.round || 0; M.teeth = X.teeth || 0; M.tongue = 0; M.fv = 0; M.press = 0;
  M.smile = X.smile || 0; M.asym = X.asym || 0; M.wavy = X.wavy || 0; M.clench = X.clench || 0; M.ms = clamp(ms, .7, 1.25);
  if (fs.spk) {
    const P = S3F_P, k = clamp(env * 3), op = env > 0 ? clamp(.3 + .95 * env) : 0;
    M.open = P[0] * op; M.wid = lerp(.45, P[1], k); M.round = P[2] * k; M.teeth = Math.max(P[3] * k, M.teeth * .5); M.tongue = P[4] * k; M.fv = P[5] * k; M.press = P[6];
    M.smile *= .6; M.wavy = 0; M.clench = 0; M.ms = 1;
    if (env === 0 && !chat) M.press = Math.max(M.press, .3);
  } else if (sp.pre > 0) { M.open = Math.max(M.open, .12 * sp.pre); M.wid = lerp(M.wid, .5, sp.pre); }
  // head: a speaker's face (root + spine + neck, looks included) turns to within 32° of the lens; a look at a partner
  // further round is cut short so the face still reads (looks at the camera already face it)
  // (a look at the camera that is still easing in counts too); past ~50° the body turns as well, unless walking
  if (cam && (fs.spk || sp.pre > 0 || sp.post > 0) && !chat) {
    const p = R.root.position, yc = wrapA(Math.atan2(cam.position.x - p.x, cam.position.z - p.z) - R.root.rotation.y - R.spine.rotation.y - R.neck.rotation.y) / D2R;
    const lim = 32, ex = Math.abs(yc) > lim ? (yc - Math.sign(yc) * lim) : 0, e = fs.spk ? 1 : Math.max(sp.pre, sp.post);
    if (ex) {
      const hd = clamp(ex, -50, 50), mv = typeof s3PosAt === 'function' ? (s3PosAt(c, t).mv || 0) : 0, body = (ex - hd) * (mv > .1 ? 0 : 1);
      R.neck.rotation.y += hd * .75 * e * D2R; R.spine.rotation.y += hd * .25 * e * D2R; R.root.rotation.y += body * e * D2R;
    }
  }
  // listeners: small nods on the speaker's stressed words
  if (!fs.spk && cam) { const L = s3FaceStress(t), sc = L && s3FaceSpeakerAt(Wd, t); if (L && sc && sc !== c && L.st > 0 && s3CastHash01(R.seed || 5, L.k) < .45) R.neck.rotation.x += 4 * L.st * D2R; }
  if (fs.spk && !chat && typeof s3CastWordAt === 'function') {
    const L = s3FaceStress(t); if (L) fs.by += .02 * L.st;
  }
  if (S3_FACE_LOG) s3FaceLog(Wd, c, t, fs, sp, cam);
}
const S3_FACE_LOG = true;
// stressed word at t (long words, ! or ?, a seeded quarter of the rest): {k, st 0..1} or null
function s3FaceStress(t) {
  if (typeof s3CastWordAt !== 'function') return null;
  const k = s3CastWordAt(t), w = k >= 0 ? s3Words()[k] : null; if (!w || t > w.e + .2) return null;
  const stress = w.w.length >= 6 || /[!?]/.test(w.w) || s3CastHash01(s3hash(w.k || w.w), 5) < .25;
  return { k, st: stress ? Math.sin(Math.PI * clamp((t - w.s) / Math.max(.25, w.e - w.s + .15))) : 0 };
}

// ---------------------------------------------------------------- 2D drawing shared by decals, ink cards and the screen bot
// mouth in a y-down box: centre (cx, cy), s px per unit (unit = the widest half-width); C = colours
function s3FaceMouthDraw(g, cx, cy, s, M, C) {
  const hw = (.55 + .45 * M.wid) * (1 - .42 * M.round) * (M.ms || 1), op = clamp(M.open), sm = clamp(M.smile, -1, 1), as = M.asym || 0;
  const yc = -sm * .17, seam = sm * .12, up = -op * .3, lo = op * .66 * (1 - .55 * (M.fv || 0)), k = .4 + .5 * M.round;
  const L = [cx - hw * s, cy + (yc + as * .09) * s], Rr = [cx + hw * s, cy + (yc - as * .09) * s];
  const path = (a, b) => { g.beginPath(); g.moveTo(L[0], L[1]); g.bezierCurveTo(cx - hw * k * s, cy + (seam + a * 1.33) * s, cx + hw * k * s, cy + (seam + a * 1.33) * s, Rr[0], Rr[1]); g.bezierCurveTo(cx + hw * k * s, cy + (seam + b * 1.33) * s, cx - hw * k * s, cy + (seam + b * 1.33) * s, L[0], L[1]); g.closePath(); };
  g.lineCap = 'round'; g.lineJoin = 'round';
  const lw = C.lw * s;
  if (C.shade) { g.globalAlpha = .3; g.strokeStyle = C.shade; g.lineWidth = lw * 1.3; g.beginPath(); g.ellipse(cx, cy + (lo + seam + .26) * s, hw * .45 * s, .08 * s, 0, Math.PI * .15, Math.PI * .85); g.stroke(); g.globalAlpha = 1; }
  if (op < .045) {   // closed: lips + seam (pressed lips roll in a little)
    const seamP = () => { g.beginPath(); g.moveTo(L[0], L[1]); if (M.wavy) { for (let i = 1; i <= 8; i++) { const x = -hw + 2 * hw * i / 8; g.lineTo(cx + x * s, cy + (yc + .045 * Math.sin(i * 1.7) + seam * (1 - x * x / (hw * hw))) * s); } } else g.quadraticCurveTo(cx, cy + (seam * 2 - yc * .2) * s, Rr[0], Rr[1]); };
    if (C.lip) { g.strokeStyle = C.lip; g.lineWidth = lw * (2.4 - (M.press || 0) * .9); seamP(); g.stroke(); }
    g.strokeStyle = C.line; g.lineWidth = lw * (1 + .35 * (M.press || 0)); seamP(); g.stroke();
    return;
  }
  if (C.lip) { g.strokeStyle = C.lip; g.lineWidth = lw * 2.6; path(up, lo); g.stroke(); }
  path(up, lo); g.fillStyle = C.inner; g.fill();
  g.save(); path(up, lo); g.clip();
  const top = cy + (seam + up) * s - lw, bot = cy + (seam + lo) * s;
  if (M.teeth > .05 && C.teeth) { g.globalAlpha = clamp(M.teeth * 1.4); g.fillStyle = C.teeth; g.fillRect(cx - hw * s, top, 2 * hw * s, (.13 + .07 * (M.clench || 0) * 3) * s + (M.clench ? (bot - top) * .5 : 0)); if (M.clench || op > .7) g.fillRect(cx - hw * .8 * s, bot - .1 * s, 1.6 * hw * s, .12 * s); g.globalAlpha = 1; if (M.clench) { g.strokeStyle = C.inner; g.lineWidth = lw * .5; g.beginPath(); g.moveTo(cx - hw * s, (top + bot) / 2); g.lineTo(cx + hw * s, (top + bot) / 2); g.stroke(); } }
  if (C.tongue && op > .25 && !M.clench) { const tu = (M.tongue || 0); g.fillStyle = C.tongue; g.beginPath(); g.ellipse(cx, lerp(bot - .04 * s, top + .16 * s, tu * .8), hw * .55 * s, Math.max(2, (.12 + .1 * op) * s), 0, 0, TAU); g.fill(); }
  g.restore();
  g.strokeStyle = C.line; g.lineWidth = lw; path(up, lo); g.stroke();
}
// eye + brow in a y-down box of width w, height h (eye centre at 0.64 h). side +1 = the character's left eye.
function s3FaceEyeDraw(g, w, h, S, C, side) {
  g.clearRect(0, 0, w, h); g.lineCap = 'round'; g.lineJoin = 'round';
  const ex = w / 2, ey = h * .64, es = S.es || 1, bean = C.bean && !S.wh, rx = w * (bean ? .2 : .33) * es, ry = h * (bean ? .25 : .215) * es;
  // brow (inner end toward the nose: canvas left for the left eye)
  const inner = side > 0 ? -1 : 1, bl = clamp((S.bl || 0) + (side > 0 ? 0 : 0), -40, 40), lift = ((S.by || 0) + (S.browUp || 0) + (side > 0 ? (S.ba || 0) : 0)) * h * 2.3;
  const by = h * .24 - lift, bw = w * .36, iy = by - bl / 30 * h * .07, oy = by + bl / 30 * h * .035 + h * .02;
  g.strokeStyle = C.brow; g.lineWidth = h * .075; g.beginPath(); g.moveTo(ex - inner * bw, oy); g.quadraticCurveTo(ex, Math.min(iy, oy) - h * .035, ex + inner * bw, iy); g.stroke();
  // socket shade (sits the eye in the face)
  g.globalAlpha = .45; g.fillStyle = C.sock; g.beginPath(); g.ellipse(ex, ey - ry * .12, rx * 1.28, ry * 1.32, 0, 0, TAU); g.fill(); g.globalAlpha = 1;
  if (S.closed) { g.strokeStyle = C.ink; g.lineWidth = h * .05; g.beginPath(); g.moveTo(ex - rx, ey + ry * .25); g.quadraticCurveTo(ex, ey - ry * .9, ex + rx, ey + ry * .25); g.stroke(); return; }
  const lid = clamp(S.lid || 0);
  if (lid > .9) { g.strokeStyle = C.ink; g.lineWidth = h * .045; g.beginPath(); g.moveTo(ex - rx * 1.05, ey + ry * .2); g.quadraticCurveTo(ex, ey + ry * .55, ex + rx * 1.05, ey + ry * .2); g.stroke(); return; }
  const gx = clamp((S.gx || 0) + (S.gxL || 0), -1, 1), gy = clamp(S.gy || 0, -1, 1);
  g.save(); g.beginPath(); g.ellipse(ex, ey, rx, ry, 0, 0, TAU); g.clip();
  if (bean) { g.fillStyle = C.ink; g.fill(); g.fillStyle = '#ffffff'; g.beginPath(); g.arc(ex - rx * .25 + gx * rx * .2, ey - ry * .38 - gy * ry * .1, rx * .3, 0, TAU); g.fill(); }
  else {
    g.fillStyle = C.white; g.fill();
    const ir = ry * (S.wh && S.pup ? .55 + S.pup * .25 : .78), ix = ex + gx * rx * .5, iy2 = ey - gy * ry * .35 + ry * .04;
    g.fillStyle = C.iris; g.beginPath(); g.arc(ix, iy2, ir, 0, TAU); g.fill();
    g.fillStyle = C.ink; g.beginPath(); g.arc(ix, iy2, ir * .5, 0, TAU); g.fill();
    g.fillStyle = '#ffffff'; g.beginPath(); g.arc(ix - ir * .35, iy2 - ir * .38, ir * .26, 0, TAU); g.fill();
  }
  const ly = ey - ry + 2 * ry * lid;
  if (lid > .02) { g.fillStyle = C.lid; g.fillRect(ex - rx - 2, ey - ry - 2, 2 * rx + 4, ly - (ey - ry) + 2); }
  g.restore();
  // lid line / lashes, lower lid
  g.strokeStyle = C.ink; g.lineWidth = h * (bean ? .03 : .036);
  if (lid > .06) { const q = clamp((ly - ey) / ry, -1, 1), cw = rx * Math.sqrt(1 - q * q); g.beginPath(); g.moveTo(ex - cw * 1.05, ly); g.lineTo(ex + cw * 1.05, ly); g.stroke(); }
  else if (!bean) { g.beginPath(); g.ellipse(ex, ey, rx, ry, 0, Math.PI * 1.04, Math.PI * 1.96); g.stroke(); }
  if (!bean) { g.globalAlpha = .55; g.lineWidth = h * .014; g.beginPath(); g.ellipse(ex, ey, rx, ry, 0, Math.PI * .12, Math.PI * .88); g.stroke(); g.globalAlpha = 1; }
}
// colours for one face (skin, hair): features keep contrast on light and dark skin alike
const s3FaceLum = hex => { const c = cssRGB(hex); return .2126 * c[0] + .7152 * c[1] + .0722 * c[2]; };
function s3FaceColors(skin, hairC, seed, bean) {
  const L = s3FaceLum(skin), dark = L < .3;
  let brow = s3dark(hairC, .35); if (Math.abs(s3FaceLum(brow) - L) < .14) brow = dark ? s3dark(skin, .72) : s3dark(skin, .6);
  return { skin, bean, ink: '#1e1418', white: '#fbf8f2', iris: ['#4a2f1c', '#3a2618', '#2f5d7c', '#4d6a33', '#6b4526', '#5b4a3a'][seed % 6], lid: s3dark(skin, .06), sock: s3dark(skin, dark ? .35 : .2), brow,
    line: dark ? '#1a0c0d' : s3dark(skin, .62), lip: dark ? s3mix(skin, '#e2939a', .42) : s3mix(skin, '#c4606c', .5), inner: '#2a0d12', teeth: '#f7f3ea', tongue: '#cf5b67', shade: s3dark(skin, .35), lw: .075 };
}

// ---------------------------------------------------------------- 3D decals: built by 46b (s3Person) and painted per frame
function s3FaceSurfer(K, root, head, onlySkin) {
  const T3 = K.T3; root.updateMatrixWorld(true);
  const ms = []; head.children.forEach(o => { if (o.isMesh && o.material && o.material.side !== T3.BackSide && !o.userData.s3face && (!onlySkin || o.userData.s3skin)) ms.push(o); });
  const rc = new T3.Raycaster(), o = new T3.Vector3(), d = new T3.Vector3(), inv = head.matrixWorld.clone().invert();
  return (x, y, z0) => { o.set(x, y, z0).applyMatrix4(head.matrixWorld); d.set(0, 0, -1).transformDirection(head.matrixWorld); rc.set(o, d); const hit = rc.intersectObjects(ms, false)[0]; return hit ? hit.point.clone().applyMatrix4(inv) : null; };
}
// called by s3Person right after the head (and jaw) are built and again after hair/hats/accessories
function s3FaceBuild(K, R, o) {
  const T3 = K.T3, [hw, hh, hd] = R.B.head, st = S3F_STYLE[R.style] || S3F_STYLE.chunky, head = R.head;
  const surf = s3FaceSurfer(K, R.root, head, true), z0 = hd * 2;
  const fit = (cx, cy, w, h) => {   // a plane through three surface points, nudged out along its normal
    const c = surf(cx, cy, z0), a = surf(cx, cy + h / 2, z0), b = surf(cx + w / 2, cy, z0), b2 = surf(cx - w / 2, cy, z0);
    if (!c) return null;
    const up = a ? a.clone().sub(c) : new T3.Vector3(0, 1, 0), rt = b && b2 ? b.clone().sub(b2) : new T3.Vector3(1, 0, 0);
    up.normalize(); rt.normalize(); const n = new T3.Vector3().crossVectors(rt, up).normalize(); if (n.z < .3) n.set(0, 0, 1);
    n.lerp(new T3.Vector3(0, 0, 1), .35).normalize(); const u2 = new T3.Vector3().crossVectors(n, rt).normalize(), r2 = new T3.Vector3().crossVectors(u2, n).normalize();
    const zMax = Math.max(c.z, a ? a.z - (a.y - cy) * 0 : c.z, b ? b.z : c.z, b2 ? b2.z : c.z);
    const p = c.clone(); p.z = lerp(c.z, zMax, .5) + hd * .012;
    return { p, m: new T3.Matrix4().makeBasis(r2, u2, n) };
  };
  const fs = { lid: 0, es: 1, wh: false, pup: 0, gx: 0, gy: 0, gxL: 0, bl: 0, by: 0, ba: 0, browUp: 0, closed: false, spk: false, env: 0, pre: 0,
    M: { open: 0, wid: .45, round: 0, teeth: 0, tongue: 0, fv: 0, press: 0, smile: .5, asym: 0, wavy: 0, clench: 0, ms: 1 } };
  R.face.fs = fs;
  const C = s3FaceColors(o.skin, o.hairC, R.seed % 997, !!st.bean);
  const mk = (cw, ch, w, h, cx, cy) => {
    const cv = document.createElement('canvas'); cv.width = cw; cv.height = ch;
    const tex = new T3.CanvasTexture(cv); tex.colorSpace = T3.SRGBColorSpace; tex.anisotropy = 4;
    const mat = new T3.MeshBasicMaterial({ map: tex, transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -4 });
    const m = new T3.Mesh(K.G.plane(), mat); m.userData.live = 1; m.userData.s3face = 1; m.castShadow = m.receiveShadow = false; m.renderOrder = 2;
    const f = fit(cx, cy, w, h); if (!f) { m.position.set(cx, cy, hd / 2 + .004); } else { m.position.copy(f.p); m.quaternion.setFromRotationMatrix(f.m); }
    m.scale.set(w, h, 1); head.add(m); return { m, cv, g: cv.getContext('2d'), tex, key: '' };
  };
  const ew = st.ew * hw, mw = st.mw * hw;
  const eyes = [1, -1].map(sd => mk(128, 160, ew, ew * 1.25, sd * st.ex * hw, st.ey * hh + ew * 1.25 * .14));
  const mouth = mk(256, 160, mw, mw * .625, 0, st.my * hh - mw * .625 * .08);
  R.face.dec = { eyes, mouth, C, st };
  // legacy painted group (nose, blush, tears, sweat…) sits on the surface at eye level
  if (o.F) { const c = surf(0, st.ey * hh, z0); if (c) o.F.position.z = Math.min(o.F.position.z, c.z + hd * .01); }
  // tears and the "dust" veil live in that group but must sit ON the painted face (a curved head hid them behind the decals):
  // each piece is seated on the skin surface just above the decals and drawn after them
  if (o.F) {
    const Fm = o.F; Fm.updateMatrix(); const FM = Fm.matrix.clone(), inv = FM.clone().invert(), V = new T3.Vector3(), lift = hd * .035;
    const zAt = (x, y) => { V.set(x, y, 0).applyMatrix4(FM); const c = surf(V.x, V.y, z0); if (!c) return null; c.z += lift; return c.applyMatrix4(inv).z; };
    const over = m => m.traverse(x => { if (!x.isMesh) return; x.material = x.material.clone(); x.material.transparent = true; x.material.depthWrite = false; if (x.material.opacity >= 1) x.material.opacity = .96; x.renderOrder = 3; });
    const eh = ew * 1.25, fsc = Fm.scale.x || 1;
    (R.face.tears || []).forEach((g, k) => {
      const sd = k ? -1 : 1; V.set(sd * st.ex * hw, st.ey * hh + eh * .14 - eh * .46, 0).applyMatrix4(inv); g.position.x = V.x; g.position.y = V.y;
      let z = g.position.z; for (const dy of [0, -.1, -.2]) { const zz = zAt(g.position.x, g.position.y + dy); if (zz != null) z = Math.max(z, zz); }
      g.position.z = z; g.scale.setScalar(clamp(ew / (.105 * 1.6 * fsc), .7, 1.6)); g.userData.s = g.scale.y; over(g);
    });
    const du = R.face.dust;
    if (du) { du.children.forEach(m => { const zz = zAt(m.position.x, m.position.y); if (zz != null) m.position.z = Math.max(m.position.z, zz); }); over(du); }
  }
  s3FaceDraw(R, true);
}
// hair never hangs over the eyes or brows: front vertices of the hair meshes (built by 46b) are lifted to a fringe line
// above the brows, fading out toward the temples (geometry cloned per mesh; hull outlines follow their mesh)
function s3FaceFringeLift(K, R0, meshes) {
  const [hw, hh] = R0.B.head, st = S3F_STYLE[R0.style] || S3F_STYLE.chunky, ey = st.ey * hh, eh = st.ew * hw * 1.25, yF = ey + eh * .5;
  const T3 = K.T3, v = new T3.Vector3();
  meshes.forEach(m => {
    if (!m.isMesh || !m.geometry || !m.geometry.attributes.position) return;
    m.updateMatrix(); const M = m.matrix, inv = M.clone().invert(), g = m.geometry.clone(), pa = g.attributes.position; let hit = false;
    for (let i = 0; i < pa.count; i++) {
      v.fromBufferAttribute(pa, i).applyMatrix4(M);
      if (v.z <= 0 || v.y >= yF || v.y < ey - eh * .45) continue;
      const k = 1 - sst((Math.abs(v.x) - .3 * hw) / (.14 * hw)); if (k <= 0) continue;
      v.y = lerp(v.y, yF, k); v.applyMatrix4(inv); pa.setXYZ(i, v.x, v.y, v.z); hit = true;
    }
    if (!hit) { g.dispose(); return; }
    pa.needsUpdate = true; g.computeVertexNormals(); g.computeBoundingSphere(); m.geometry = g;
  });
}
// after hair/hats/glasses: is the eye or brow hidden by the fringe? (reported; the brow decal drops below a fringe)
function s3FaceCheckHair(K, R) {
  const D = R.face.dec; if (!D) return;
  const [hw, hh, hd] = R.B.head, all = s3FaceSurfer(K, R.root, R.head, false), skin = s3FaceSurfer(K, R.root, R.head, true);
  const occ = (x, y) => { const a = all(x, y, hd * 2), b = skin(x, y, hd * 2); return !!(a && b && a.z > b.z + hd * .03); };
  const st = D.st, ex = st.ex * hw, ey = st.ey * hh, eh = st.ew * hw * 1.25;
  R.face.occ = { eye: occ(ex, ey), brow: occ(ex, ey + eh * .38) };
  // lowest fringe point over the eye (head-local y), scanning up from the eye centre
  let fy = null; for (let y = ey; y < ey + eh * .6; y += eh * .02) if (occ(ex, y) || occ(ex + eh * .25, y) || occ(ex - eh * .25, y)) { fy = y; break; }
  R.face.fringeY = fy;
  if (fy != null) {   // canvas rows: decal spans [top, top - eh] with top = ey + .14 eh + eh / 2; brow default row .24
    const top = ey + eh * .64, row = (top - fy) / eh + .045, eyeTop = .64 - .215 * 1.05;
    R.face.browDrop = clamp(row - .24, 0, Math.max(0, eyeTop - .07 - .24)) / 2.3;
    R.face.fringeRow = row;
  }
}
// paint the decals when their state changed (quantised key) — 3D styles only; ink cards and the bot read fs directly
function s3FaceDraw(R, force) {
  const D = R.face && R.face.dec, fs = R.face && R.face.fs; if (!D || !fs || R.ink) return;
  const q = x => Math.round(x * 24);
  D.eyes.forEach((E, k) => {
    const sd = k ? -1 : 1, S = { lid: fs.lid, es: fs.es, wh: fs.wh, pup: fs.pup, gx: fs.gx, gxL: fs.gxL, gy: fs.gy, bl: fs.bl, by: fs.by - (R.face.browDrop || 0), ba: fs.ba, browUp: fs.browUp, closed: fs.closed };
    const key = [q(S.lid), q(S.es), S.wh ? 1 : 0, q(S.pup), q(S.gx + S.gxL), q(S.gy), Math.round(S.bl), q(S.by * 4), q(S.ba * 4), q(S.browUp * 4), S.closed ? 1 : 0].join(',');
    if (key === E.key && !force) return; E.key = key;
    s3FaceEyeDraw(E.g, 128, 160, S, D.C, sd); E.tex.needsUpdate = true;
  });
  const M = fs.M, mo = D.mouth, key = [q(M.open), q(M.wid), q(M.round), q(M.teeth), q(M.tongue), q(M.fv), q(M.press), q(M.smile), q(M.asym), M.wavy ? 1 : 0, M.clench ? 1 : 0, q(M.ms)].join(',');
  if (key !== mo.key || force) { mo.key = key; mo.g.clearRect(0, 0, 256, 160); s3FaceMouthDraw(mo.g, 128, 58, 112, M, D.C); mo.tex.needsUpdate = true; }
}

// ---------------------------------------------------------------- face fill light (3D looks): two soft point lights on the focus faces
function s3FaceFillK(Wd) {
  if (Wd._faceFillK != null) return Wd._faceFillK;
  const tod = Wd.tod || {}, dark = (tod.lit || 0) > .5 || /night/.test(String(Wd.setKind || '')) ? 1 : 0, interior = typeof S3SET_INTERIOR !== 'undefined' && S3SET_INTERIOR.has && S3SET_INTERIOR.has(Wd.setKind);
  return (Wd._faceFillK = dark ? .55 : interior ? .4 : .25);
}
function s3FaceLights(Wd, only) {
  const T3 = window.THREE; if (!T3 || !Wd.scene) return;
  if (!Wd._faceL) { Wd._faceL = [0, 1].map(() => { const l = new T3.PointLight(new T3.Color('#fff6ee'), 0, 2.4, 2); l.castShadow = false; Wd.scene.add(l); return l; }); }
  const k = s3FaceFillK(Wd), cam = S3F.cam;
  Wd._faceL.forEach((l, i) => {
    const c = S3F.focus[i]; if (!c || !cam) { l.intensity = 0; return; } if (only && c !== only) return;
    // head position from the pose at t (not the rig, which the live layer finishes later in the frame)
    const R = c.rig, ps = s3PosAt(c, S3F.ft), gy = Wd.groundY ? Wd.groundY(ps.x, ps.z) : 0, hp = (S3F.v1 || (S3F.v1 = new T3.Vector3())).set(ps.x, gy + (ps.y || 0) + R.height * .88, ps.z);
    const d = (S3F.v2 || (S3F.v2 = new T3.Vector3())).copy(cam.position).sub(hp); d.y = 0; const L = d.length() || 1; d.multiplyScalar(1 / L);
    // far enough out that the falloff across the head is gentle (no forehead hotspot), cut off just behind the subject
    const sc = R.sc || 1, D = 1.6 * sc; l.position.set(hp.x + d.x * D, hp.y + .35 * sc, hp.z + d.z * D);
    l.intensity = k * 5 * sc * sc; l.distance = D + 1.1 * sc;
  });
}

// ---------------------------------------------------------------- the sidekick (46d s3DuoApplyBot hooks)
function s3FaceBot(Wd, c, t, talking) {
  const R = c.rig, sp = s3FaceSpeech(Wd, c, t, talking);
  const M = R.fsM || (R.fsM = { open: 0, wid: .45, round: 0, teeth: 0, tongue: 0, fv: 0, press: 0, smile: 0, asym: 0, wavy: 0, clench: 0, ms: 1 });
  if (sp.spk) { const P = S3F_P, env = sp.env, k = clamp(env * 3), op = env > 0 ? clamp(.3 + .95 * env) : 0; M.open = P[0] * op; M.wid = lerp(.45, P[1], k); M.round = P[2] * k; M.teeth = 0; M.tongue = 0; M.fv = P[5] * k; M.press = P[6]; }
  else { M.open = .1 * sp.pre; M.wid = .45; M.round = 0; M.fv = 0; M.press = 0; }
  R.fsSpk = sp.spk; R.fsEnv = sp.spk ? sp.env : 0;
  if (S3_FACE_LOG) s3FaceLog(Wd, c, t, { spk: sp.spk, env: R.fsEnv, M, lid: 0 }, sp, null);
  return { talking: sp.spk, wE: R.fsEnv };
}
// while it speaks, the screen turns to within ~28° of the lens
function s3FaceBotYaw(Wd, c, t, yaw) {
  const R = c.rig, fn = S3.camAt && Wd.chain ? S3.camAt.get(Wd.chain) : null, cp = fn ? fn(t) : null; if (!cp) return yaw;
  let k = 0;
  for (const l of c.layers) if (l.kind === 'talk' && t >= l.t0 - .35 && t <= l.t1 + .35) k = Math.max(k, sst((t - l.t0 + .35) / .35) * (1 - sst((t - l.t1) / .35)));
  if (R.fsSpk) k = Math.max(k, 1);
  if (k <= 0) return yaw;
  const p = R.root.position, yc = Math.atan2(cp.pos.x - p.x, cp.pos.z - p.z), d = wrapA(yaw - yc), lim = lerp(Math.PI, 28 * D2R, k);
  return Math.abs(d) > lim ? yc + Math.sign(d) * lim : yaw;
}

// ---------------------------------------------------------------- QA: per-frame log, luminance probe, reports
function s3FaceLog(Wd, c, t, fs, sp, cam) {
  if (!fs.spk || c.extra) return;
  const R = c.rig, T3 = window.THREE, fn = S3.camAt && Wd.chain ? S3.camAt.get(Wd.chain) : null, cp = fn ? fn(t) : null;
  if (!T3 || !cp) return;
  const hp = R.kind === 'sidekick' ? R.shell.getWorldPosition(new T3.Vector3()) : R.head.getWorldPosition(new T3.Vector3());
  const fwd = new T3.Vector3(0, 0, 1).transformDirection((R.kind === 'sidekick' ? R.shell : R.head).matrixWorld); fwd.y = 0; fwd.normalize();
  const to = cp.pos.clone().sub(hp); to.y = 0; to.normalize();
  const yaw = Math.acos(clamp(fwd.dot(to), -1, 1)) / D2R;
  const dist = cp.pos.distanceTo(hp), fh = (R.kind === 'sidekick' ? R.headH : R.B.head[1] * (R.sc || 1)) / (2 * dist * Math.tan(cp.fov * D2R / 2));
  const tgt = cp.tgt.clone().sub(cp.pos).normalize(), ang = Math.acos(clamp(tgt.dot(hp.clone().sub(cp.pos).normalize()), -1, 1)) / D2R, onScr = ang < cp.fov * .5;
  const rec = { t: +t.toFixed(3), who: c.name, scene: sp.s ? sp.s.i : -1, env: +(sp.env || 0).toFixed(3), open: +fs.M.open.toFixed(3), shape: fs.M.round > .5 ? 'round' : fs.M.wid > .8 ? 'wide' : fs.M.press > .5 ? 'closed' : 'mid',
    yaw: +yaw.toFixed(1), fh: +fh.toFixed(3), eyes: (fs.lid || 0) < .85 && yaw < 80 && onScr, onScr, narr: !!sp.narr };
  if (onScr && cam) { const v = hp.clone().project(cam); rec.sx = (v.x + 1) / 2; rec.sy = (1 - v.y) / 2; }
  S3F.rep.push(rec); if (S3F.rep.length > 20000) S3F.rep.splice(0, 5000);
  if (rec.sx != null && R.kind !== 'sidekick') S3F.pend.push(rec);
}
// luminance of the previous frame around each logged face (face box vs. a ring of background)
function s3FaceProbe() {
  const P = S3F.pend; if (!P.length) return;
  S3F.pend = [];
  const src = S3.renderer && S3.renderer.domElement; if (!src || !src.width) return;
  const cv = S3F.probe || (S3F.probe = document.createElement('canvas')); cv.width = 48; cv.height = 48;
  const g = cv.getContext('2d', { willReadFrequently: true });
  P.forEach(r => {
    try {
      const fhpx = r.fh * src.height, cx = r.sx * src.width, cy = r.sy * src.height, b = fhpx * .32;
      g.clearRect(0, 0, 48, 48); g.drawImage(src, cx - b, cy - b, 2 * b, 2 * b, 0, 0, 24, 24); g.drawImage(src, cx - b * 3, cy - b * 2, b * 6, b * 4, 24, 24, 24, 24);
      const d = g.getImageData(0, 0, 48, 48).data, lum = (x0, y0) => { const a = []; for (let y = y0; y < y0 + 24; y++) for (let x = x0; x < x0 + 24; x++) { const i = (y * 48 + x) * 4; a.push((.2126 * d[i] + .7152 * d[i + 1] + .0722 * d[i + 2]) / 255); } return a.sort((p, q) => p - q); };
      const f = lum(0, 0), bg = lum(24, 24), med = a => a[a.length >> 1];
      r.faceLum = +med(f).toFixed(3); r.bgLum = +med(bg).toFixed(3); r.featC = +(f[Math.floor(f.length * .92)] - f[Math.floor(f.length * .08)]).toFixed(3);
    } catch (e) { }
  });
}
function s3FaceStats(a) {
  const n = a.length; if (n < 3) return null;
  const mean = k => a.reduce((s, x) => s + x[k], 0) / n, me = mean('env'), mo = mean('open');
  let ce = 0, vo = 0, ve = 0; a.forEach(x => { ce += (x.env - me) * (x.open - mo); vo += (x.open - mo) ** 2; ve += (x.env - me) ** 2; });
  return { corr: ve > 1e-6 && vo > 1e-6 ? ce / Math.sqrt(ve * vo) : 0, varOpen: vo / n };
}
window.__s3FaceReport = () => {
  const rs = S3F.rep.slice().sort((a, b) => a.t - b.t), out = [];
  let cur = null;
  rs.forEach(r => { if (!cur || cur.who !== r.who || r.t - cur.t1 > .5 || r.scene !== cur.scene || !!cur.narr !== !!r.narr) { cur = { who: r.who, scene: r.scene, t0: r.t, t1: r.t, f: [], narr: !!r.narr }; out.push(cur); } cur.t1 = r.t; cur.f.push(r); });
  const med = (a, k) => { const v = a.map(x => x[k]).filter(x => x != null).sort((p, q) => p - q); return v.length ? v[v.length >> 1] : null; };
  const stretches = out.map(s => { const st = s3FaceStats(s.f) || { corr: 0, varOpen: 0 }, shapes = new Set(s.f.map(x => x.shape));
    const fl = med(s.f, 'faceLum'), bl = med(s.f, 'bgLum');
    return { speaker: s.who, scene: s.scene, t0: s.t0, t1: s.t1, frames: s.f.length, narrator: s.f.every(x => x.narr), mouthVar: +st.varOpen.toFixed(4), corr: +st.corr.toFixed(3), shapes: shapes.size,
      closedFrac: +(s.f.filter(x => x.open < .05).length / s.f.length).toFixed(2), faceH: med(s.f, 'fh'), yaw: med(s.f, 'yaw'), maxYaw: Math.max(...s.f.map(x => x.yaw)),
      onScreen: +(s.f.filter(x => x.onScr).length / s.f.length).toFixed(2), eyesVisible: +(s.f.filter(x => x.eyes).length / s.f.length).toFixed(2),
      faceLum: fl, bgLum: bl, lumContrast: fl != null && bl != null ? +(fl - bl).toFixed(3) : null, featureContrast: med(s.f, 'featC') }; });
  const vis = stretches.filter(s => s.onScreen > .3 && s.frames > 5);
  return { stretches, frames: rs.length, minCorr: vis.length ? Math.min(...vis.map(s => s.corr)) : null, worstYaw: vis.length ? Math.max(...vis.map(s => s.yaw)) : null };
};
// shot solver helper: angle (degrees) between a character's face (the robot's screen) and the lens at t; null if unknown
function s3FaceSpeakerYaw(name, t, camPos) {
  const k = s3n(name); let c = null, Wd = null;
  (S3.chains || []).forEach(ch => { const w = ch.W || ch.Wd || null; const W2 = w || (typeof s3World === 'function' ? (() => { try { return s3World(ch); } catch (e) { return null; } })() : null); if (!W2 || c) return; const x = W2.byName && W2.byName.get(k); if (x && t >= ch.scenes[0].a - 1e-6 && t <= ch.scenes[ch.scenes.length - 1].b) { c = x; Wd = W2; } });
  if (!c) return null;
  let cp = camPos; if (!cp) { const fn = S3.camAt && S3.camAt.get(Wd.chain); const q = fn ? fn(t) : null; cp = q && q.pos; }
  if (!cp) return null;
  const p = s3PosAt(c, t); let yaw = p.yaw;
  if (c.kind === 'sidekick') { try { yaw = s3FaceBotYaw(Wd, c, t, s3DuoBotYaw(Wd, c, t)); } catch (e) { } }
  else { const yc = wrapA(Math.atan2(cp.x - p.x, cp.z - p.z) - yaw) / D2R, sp = s3FaceSpeech(Wd, c, t, c.layers.some(l => l.kind === 'talk' && t >= l.t0 && t <= l.t1)); if (sp.spk && Math.abs(yc) > 32) yaw += (yc - Math.sign(yc) * 32) * D2R; if (c._look && c._look.lk && c._look.lk.camera) return 0; }
  return Math.abs(wrapA(Math.atan2(cp.x - p.x, cp.z - p.z) - yaw)) / D2R;
}
// the speaker of the scene at t (by the track), or null
function s3FaceSpeakerAt(Wd, t) {
  const s = s3FaceSceneAt(t); if (!s || s.s3chain !== Wd.chain) return null; const tr = s3FaceTrack(s); if (!tr) return null; const u = t - s.a;
  for (const sp of tr.spk) if (u >= sp.a && u <= sp.b && sp.who) { const c = Wd.chars.find(x => !x.extra && x.key && (x.key === sp.who || x.key.startsWith(sp.who) || sp.who.startsWith(x.key))); if (c) return c; }
  for (const c of Wd.chars) if (!c.extra && c.layers.some(l => l.kind === 'talk' && t >= l.t0 && t <= l.t1)) return c;
  return null;
}
{ const prev = window.__s3MotionReport;
  if (typeof prev === 'function') window.__s3MotionReport = opt => {
    const r = prev(opt);
    try {
      (r.shots || []).forEach(x => {
        const chain = (S3.chains || []).find(ch => ch.scenes.some(s => s.i === x.scene)); if (!chain) return;
        const Wd = s3World(chain), fn = S3.camAt && S3.camAt.get(chain); let worst = null, who = null;
        for (let t = x.t0 + .05; t < x.t0 + x.len; t += .2) { const c = s3FaceSpeakerAt(Wd, t); if (!c) continue; const cp = fn ? fn(t) : null; const y = s3FaceSpeakerYaw(c.name, t, cp && cp.pos); if (y != null && (worst == null || y > worst)) { worst = y; who = c.name; } }
        if (worst != null) { x.speaker = who; x.speakerYaw = +worst.toFixed(1); x.speakerFacing = worst <= 45; }
      });
      r.speakerAway = (r.shots || []).filter(x => x.speakerFacing === false).length;
    } catch (e) { r.faceErr = String(e && e.message || e); }
    return r;
  };
}
