// ---------- rig2d (1/2): 2D character rig — skeleton, IK, poses, cycles, faces, body styles, props ----------
// Everything here is a pure function of time. Character space: facing right, y up, origin on the ground under the hip,
// lengths in world units (a standing stick figure is ~340 units tall). Angles in degrees.
const R2D = Math.PI / 180;
function r2hash(s) { let x = 2166136261; s = String(s); for (let i = 0; i < s.length; i++) { x ^= s.charCodeAt(i); x = Math.imul(x, 16777619); } return x >>> 0; }
function r2n(i, seed) { let x = Math.imul((i | 0) ^ (seed | 0), 2654435761) ^ 0x9e3779b9; x ^= x >>> 15; x = Math.imul(x, 2246822519); x ^= x >>> 13; x = Math.imul(x, 3266489917); x ^= x >>> 16; return (x >>> 0) / 4294967296; }
const r2sm = t => { t = clamp(t); return t * t * (3 - 2 * t); };
const r2dir = a => [Math.sin(a * R2D), -Math.cos(a * R2D)];        // arm/leg angle from straight down, + = forward
const r2lerpA = (a, b, t) => a + (b - a) * t;
// motion weight with anticipation, overshoot and settle: 0 → −ant → 1+over → 1 (research 6a: ant 4–8 f, overshoot 10–20 %, settle 6–12 f)
function r2in(t, t0, o = {}) {
  const a = o.ant ?? .12, m = o.move ?? .16, s = o.settle ?? .3, ant = o.antAmt ?? .14, ov = o.over ?? .14;
  const u = t - t0;
  if (u <= 0) return 0;
  if (u < a) return -ant * E.inOutSine(u / a);
  if (u < a + m) { const k = (u - a) / m; return lerp(-ant, 1 + ov, E.outCubic(k)); }
  if (u < a + m + s) { const k = (u - a - m) / s; return 1 + ov * Math.cos(k * Math.PI * 1.5) * (1 - k); }
  return 1;
}
function r2out(t, t1, d = .3) { const u = t - t1; if (u <= 0) return 1; if (u >= d) return 0; const k = u / d; return 1 - E.inOutCubic(k) - .06 * Math.sin(k * Math.PI); }
function r2win(t, t0, t1, o = {}) { return t < t0 ? 0 : (t1 == null ? r2in(t, t0, o) : r2in(t, t0, o) * r2out(t, t1, o.out ?? .3)); }

// ---------- body proportions per style ----------
const R2_BODY = {
  stick: { headR: 40, neck: 9, torso: 104, ua: 55, fa: 53, th: 70, sh: 68, shDrop: 12, lw: 6.4, shX: 0 },
  flat: { headR: 39, neck: 7, torso: 98, ua: 52, fa: 50, th: 67, sh: 64, shDrop: 15, lw: 4.6, shX: 3 },
  bean: { headR: 0, neck: 0, torso: 150, ua: 46, fa: 44, th: 42, sh: 40, shDrop: 62, lw: 5, shX: 52 },
  shape: { headR: 0, neck: 0, torso: 150, ua: 46, fa: 44, th: 42, sh: 40, shDrop: 62, lw: 5, shX: 58 },
  object: { headR: 0, neck: 0, torso: 170, ua: 44, fa: 42, th: 40, sh: 38, shDrop: 80, lw: 5, shX: 70 },
};
function r2body(style) { const b = R2_BODY[style] || R2_BODY.stick; return { ...b, hipH: (b.th + b.sh) * .975, legL: b.th + b.sh }; }

// ---------- poses (character space) ----------
// rx/ry root offset (whole body), y hip drop (feet stay planted), lean (spine, + forward), tilt (head),
// sx/sy squash about the feet, rot whole-body rotation about piv (x on the ground), fa/fb/ba/bb arm angles
// (front/back arm: upper angle + elbow bend), ff/fb foot targets [x, y], sh shrug
const R2_STAND = { rx: 0, ry: 0, y: 0, lean: 2, tilt: 0, sx: 1, sy: 1, rot: 0, piv: 0, fa: 9, fb: 14, ba: -8, bb: 12, ffx: 15, ffy: 0, fbx: -13, fby: 0, sh: 0 };
const R2_POSES = {
  stand: {},
  point: { fa: 88, fb: 2, ba: -6, bb: 14, lean: 5, tilt: 4 },
  thumbs_up: { fa: 52, fb: 88, ba: -8, bb: 16, lean: -3, tilt: -6 },
  salute: { fa: 120, fb: 120, ba: -4, bb: 12, lean: -4, tilt: -2 },
  clap: { fa: 62, fb: 40, ba: 58, bb: 44, lean: 2, tilt: -4 },
  wave: { fa: 148, fb: 26, ba: -4, bb: 10, tilt: 5 },
  shrug: { fa: 32, fb: 92, ba: 26, bb: 96, sh: 10, tilt: 12, lean: -3 },
  facepalm: { fa: 46, fb: 122, ba: -4, bb: 10, lean: 12, tilt: 16 },
  cross_arms: { fa: 24, fb: 108, ba: 18, bb: 112, lean: -4, tilt: -3 },
  cheer: { fa: 148, fb: 14, ba: 212, bb: -16, lean: -6, tilt: -12, ry: 6 },
  cry: { fa: 42, fb: 120, ba: 36, bb: 124, lean: 14, tilt: 18, y: -6 },
  think: { fa: 30, fb: 128, ba: 14, bb: 98, tilt: -10, lean: -2 },
  use_phone: { fa: 34, fb: 96, ba: 30, bb: 92, tilt: 16, lean: 6 },
  type: { fa: 48, fb: 44, ba: 44, bb: 48, lean: 10, tilt: 10 },
  stomp: { fa: -18, fb: -6, ba: -22, bb: -8, lean: 10, tilt: 6 },
  hold: { fa: 26, fb: 72, ba: -6, bb: 14 },
  carry: { fa: 40, fb: 60, ba: 36, bb: 64, lean: -5 },
  arms_out: { fa: 60, fb: -12, ba: -60, bb: 12 },
  push: { fa: 84, fb: 8, ba: 80, bb: 12, lean: 18, ffx: 30, fbx: -40 },
  shock: { fa: 52, fb: -14, ba: -48, bb: 16, lean: -14, tilt: -12, ry: 8, sh: 8 },
  angry: { fa: -14, fb: -4, ba: -18, bb: -6, lean: 12, tilt: 8, sh: 4 },
  sad: { fa: 4, fb: 6, ba: -2, bb: 6, lean: 14, tilt: 22, y: -5, sh: -4 },
  dance_a: { fa: 150, fb: 30, ba: -40, bb: 60, lean: 6, tilt: 10 },
  dance_b: { fa: 40, fb: 60, ba: 200, bb: -30, lean: -6, tilt: -10 },
  crouch: { y: -52, lean: 26, fa: 40, fb: 40, ba: 30, bb: 44, ffx: 24, fbx: -24 },
  sneak: { y: -26, lean: 20, fa: 62, fb: 92, ba: 40, bb: 102, tilt: -6 },
  dodge: { y: -22, lean: -26, tilt: -14, fa: 70, fb: 40, ba: 40, bb: 60, rx: -26 },
  sit: { y: 0, lean: 6, fa: 42, fb: 26, ba: 36, bb: 30, ffx: 48, fbx: 36 },
  nod: {}, shake_head: {},
};
function r2pose(name) { return { ...R2_STAND, ...(R2_POSES[name] || {}) }; }
const R2_KEYS = Object.keys(R2_STAND).filter(k => k !== 'piv');
function r2mix(a, b, w) { if (w === 0) return a; const o = { ...a }; for (const k of R2_KEYS) if (b[k] != null) o[k] = a[k] + (b[k] - a[k]) * w; if (w > .5 && b.piv != null) o.piv = b.piv; return o; }
// blend only the listed keys (gesture overlays leave the legs to the base layer)
function r2mixK(a, b, w, keys) { if (w === 0) return a; const o = { ...a }; for (const k of keys) if (b[k] != null) o[k] = a[k] + (b[k] - a[k]) * w; return o; }
const R2_ARMS = ['fa', 'fb', 'ba', 'bb', 'lean', 'tilt', 'sh', 'ry', 'y'];

// ---------- IK ----------
function r2ik(px, py, tx, ty, a, b, bend = 1) {
  const dx = tx - px, dy = ty - py; let d = Math.hypot(dx, dy) || 1e-6;
  const base = Math.atan2(dy, dx);
  const dd = clamp(d, Math.abs(a - b) + .01, a + b - .01);
  const A = Math.acos(clamp((a * a + dd * dd - b * b) / (2 * a * dd), -1, 1));
  const ang = base + bend * A;
  const kx = px + a * Math.cos(ang), ky = py + a * Math.sin(ang);
  const fx = d > a + b ? px + dx / d * (a + b) : tx, fy = d > a + b ? py + dy / d * (a + b) : ty;
  return [kx, ky, fx, fy];
}
// arm angles (upper angle a, elbow bend b) that put the hand at (hx, hy) relative to the shoulder
function r2armTo(hx, hy, ua, fa) {
  const [ex, ey] = r2ik(0, 0, hx, hy, ua, fa, -1);
  const a = Math.atan2(ex, -ey) / R2D, a2 = Math.atan2(hx - ex, -(hy - ey)) / R2D;
  let b = a2 - a; while (b > 180) b -= 360; while (b < -180) b += 360;
  return [a, b];
}

// ---------- locomotion cycles (phase from distance so planted feet never slide) ----------
const R2_GAITS = {
  walk: { speed: 230, cad: 2.1, lift: 26, bob: 7, lean: 4, swing: 36, bend: 14, stance: .5 },
  run: { speed: 560, cad: 3.4, lift: 54, bob: 16, lean: 17, swing: 56, bend: 92, stance: .38 },
  sneak: { speed: 120, cad: 1.5, lift: 34, bob: 4, lean: 20, swing: 10, bend: 90, stance: .55, y: -24 },
  tired: { speed: 120, cad: 1.4, lift: 12, bob: 5, lean: 14, swing: 8, bend: 10, stance: .55, tilt: 18 },
  slide: { speed: 400, cad: 0, lift: 0, bob: 0, lean: 0, swing: 0, bend: 0, stance: 1 },
};
const R2_WALKSTYLE = { bouncy: { bob: 1.9, swing: 1.25, lift: 1.25 }, sluggish: { bob: .6, swing: .4, lift: .6, lean: 2.4, tilt: 14 }, stiff: { bob: .3, swing: .25, lift: .8, lean: .2 }, normal: {} };
function r2gaitPose(g, dist, L, body, style, dirSign) {
  const ws = R2_WALKSTYLE[style] || {};
  const lift = g.lift * (ws.lift ?? 1), bob = g.bob * (ws.bob ?? 1), swing = g.swing * (ws.swing ?? 1);
  const ph = .25 + dist / (2 * L);
  const foot = u => {
    u = ((u % 1) + 1) % 1;
    if (u < g.stance) return [L / 2 - L * (u / g.stance), 0];
    const k = (u - g.stance) / (1 - g.stance);
    const x = -L / 2 + L * E.inOutSine(k);
    let y = lift * Math.sin(Math.PI * k);
    if (g === R2_GAITS.run) y += lift * .5 * Math.sin(Math.PI * clamp(k * 1.6)) * (1 - k);
    return [x, y];
  };
  const [ax, ay] = foot(ph), [bx, by] = foot(ph + .5);
  const u = ((ph % 1) + 1) % 1;
  const hipBob = g === R2_GAITS.run ? bob * Math.abs(Math.sin(2 * Math.PI * u)) - bob * .4 : -bob * (Math.cos(4 * Math.PI * (u - .25)) + 1) / 2 + bob * .3;
  const s = Math.sin(2 * Math.PI * (u - .25));
  return {
    ffx: ax, ffy: ay, fbx: bx, fby: by, y: (g.y || 0) + hipBob, ry: g === R2_GAITS.run ? Math.max(0, hipBob) * .6 : 0,
    lean: g.lean * (ws.lean ?? 1) + 2 * Math.sin(4 * Math.PI * u), tilt: (g.tilt || 0) + (ws.tilt || 0) - 2 * Math.sin(4 * Math.PI * u),
    fa: 6 - swing * s, fb: g.bend * .5 + 6 + Math.max(0, 6 - swing * s) * (g.bend > 40 ? .3 : .75), ba: -4 + swing * s, bb: g.bend * .5 + 6 + Math.max(0, -4 + swing * s) * (g.bend > 40 ? .3 : .75),
    ph: u,
  };
}

// ---------- expressions ----------
// eye: dot|oval|half|arc|line|x|heart|spiral|wide ; open 0..1 ; brow: angle (+ = inner end down = angry), y ; mouth: curve (-1 frown .. 1 smile), open, w, shape
const R2_EXPR = {
  neutral: { eye: 'dot', open: 1, bA: 0, bY: 0, mC: .18, mO: 0, mW: 1 },
  happy: { eye: 'arc', open: 1, bA: -8, bY: 4, mC: .95, mO: .35, mW: 1.25, blush: .5 },
  smug: { eye: 'half', open: .5, bA: 10, bY: -1, mC: .55, mO: 0, mW: 1, smirk: 1, browR: 14 },
  bored: { eye: 'half', open: .42, bA: 0, bY: -4, mC: 0, mO: 0, mW: .8 },
  deadpan: { eye: 'dot', open: 1, bA: 0, bY: -1, mC: 0, mO: 0, mW: .9 },
  confused: { eye: 'dot', open: 1, bA: -6, bY: 2, mC: -.15, mO: 0, mW: .8, wavy: 1, browR: 16, eyeSkew: .35 },
  shock: { eye: 'wide', open: 1, bA: -16, bY: 11, mC: 0, mO: .95, mW: .7, round: 1 },
  panic: { eye: 'wide', open: 1, bA: -20, bY: 9, mC: -.4, mO: .7, mW: 1.2, wavy: 1, sweat: 1, jitter: 1 },
  angry: { eye: 'dot', open: .9, bA: 26, bY: -5, mC: -.75, mO: .35, mW: 1.1, teeth: 1, vein: 1 },
  sad: { eye: 'dot', open: .9, bA: -24, bY: 3, mC: -.75, mO: 0, mW: .9, tear: .6 },
  determined: { eye: 'dot', open: .85, bA: 18, bY: -4, mC: -.1, mO: 0, mW: 1.1 },
  sleepy: { eye: 'line', open: .1, bA: -4, bY: -4, mC: 0, mO: .25, mW: .5, round: 1 },
  in_love: { eye: 'heart', open: 1, bA: -10, bY: 5, mC: .9, mO: .15, mW: 1.1, blush: 1 },
  disgusted: { eye: 'half', open: .55, bA: 14, bY: -2, mC: -.6, mO: .25, mW: 1, wavy: 1 },
  dizzy: { eye: 'spiral', open: 1, bA: -10, bY: 5, mC: -.2, mO: .3, mW: .9, wavy: 1 },
  pain: { eye: 'x', open: 1, bA: 20, bY: -3, mC: -.7, mO: .5, mW: 1.2, teeth: 1 },
  laugh: { eye: 'arc', open: 1, bA: -10, bY: 6, mC: 1, mO: .8, mW: 1.3, blush: .4 },
  sus: { eye: 'half', open: .48, bA: 16, bY: -3, mC: -.2, mO: 0, mW: .7, eyeSkew: .5, look: .6 },
};
const R2_EXPR_ALIAS = { surprised: 'shock', shocked: 'shock', scared: 'panic', afraid: 'panic', mad: 'angry', furious: 'angry', annoyed: 'determined', upset: 'sad', crying: 'sad', joy: 'happy', glad: 'happy', smile: 'happy', excited: 'happy', proud: 'smug', love: 'in_love', tired: 'sleepy', gross: 'disgusted', disgust: 'disgusted', calm: 'neutral', flat: 'deadpan', unimpressed: 'deadpan', suspicious: 'sus', skeptical: 'sus', hurt: 'pain', dazed: 'dizzy', laughing: 'laugh', lol: 'laugh', worried: 'sad', nervous: 'panic', embarrassed: 'confused' };
function r2expr(n) { n = String(n || 'neutral').toLowerCase().replace(/[\s-]+/g, '_'); n = R2_EXPR_ALIAS[n] || n; return R2_EXPR[n] ? n : 'neutral'; }

// ---------- lip flap: per-word syllable pulses, rounded/wide shapes from the vowels ----------
function r2mouth(words, t) {
  for (const w of words) {
    if (t < w.s - .02 || t > w.e + .03) continue;
    const s = String(w.w).toLowerCase().replace(/[^a-z]/g, '');
    const syl = Math.max(1, (s.match(/[aeiouy]+/g) || []).length);
    const u = clamp((t - w.s) / Math.max(.06, w.e - w.s));
    const open = .12 + .88 * Math.pow(Math.abs(Math.sin(Math.PI * syl * u)), .7);
    const v = (s.match(/[aeiouy]/g) || ['a'])[Math.min(syl - 1, Math.floor(u * syl))] || 'a';
    const closed = /^[mbp]/.test(s) && u < .12;
    return { open: closed ? 0 : open * (w.loud ? 1.25 : 1), round: v === 'o' || v === 'u' ? 1 : 0, wide: v === 'e' || v === 'i' ? 1 : 0, stress: w.stress ? 1 : 0 };
  }
  return null;
}

// ---------- drawing helpers (ctx already in character space: y up) ----------
function r2stroke(g, pts, w, col) {
  g.strokeStyle = col; g.lineWidth = w; g.lineCap = 'round'; g.lineJoin = 'round';
  g.beginPath(); g.moveTo(pts[0], pts[1]); for (let i = 2; i < pts.length; i += 2) g.lineTo(pts[i], pts[i + 1]); g.stroke();
}
// tapered limb: width w0 at the first point, w1 at the last (line-weight variation reads as hand-inked)
function r2taper(g, x0, y0, x1, y1, w0, w1, col) {
  const dx = x1 - x0, dy = y1 - y0, d = Math.hypot(dx, dy) || 1e-6, nx = -dy / d, ny = dx / d;
  g.fillStyle = col; g.beginPath();
  g.moveTo(x0 + nx * w0 / 2, y0 + ny * w0 / 2); g.lineTo(x1 + nx * w1 / 2, y1 + ny * w1 / 2);
  g.arc(x1, y1, w1 / 2, Math.atan2(ny, nx), Math.atan2(ny, nx) + Math.PI, true);
  g.lineTo(x0 - nx * w0 / 2, y0 - ny * w0 / 2);
  g.arc(x0, y0, w0 / 2, Math.atan2(-ny, -nx), Math.atan2(-ny, -nx) + Math.PI, true);
  g.fill();
}
function r2circle(g, x, y, r, fill, ink, lw) { g.beginPath(); g.arc(x, y, r, 0, 2 * Math.PI); if (fill) { g.fillStyle = fill; g.fill(); } if (ink) { g.strokeStyle = ink; g.lineWidth = lw; g.stroke(); } }
function r2wobblePath(g, pts, seed, amp, closed) {
  // pts: [[x,y],...] — subdivided and jittered so straight lines look drawn by hand
  g.beginPath();
  const n = pts.length, segs = closed ? n : n - 1;
  for (let i = 0; i < segs; i++) {
    const [x0, y0] = pts[i], [x1, y1] = pts[(i + 1) % n];
    const len = Math.hypot(x1 - x0, y1 - y0), k = Math.max(1, Math.round(len / 40));
    for (let j = 0; j <= k; j++) {
      if (j === 0 && i > 0) continue;
      const u = j / k, jit = (j === 0 || j === k) ? 0 : (r2n(i * 31 + j, seed) - .5) * 2 * amp;
      const x = x0 + (x1 - x0) * u - (y1 - y0) / len * jit, y = y0 + (y1 - y0) * u + (x1 - x0) / len * jit;
      if (i === 0 && j === 0) g.moveTo(x, y); else g.lineTo(x, y);
    }
  }
  if (closed) g.closePath();
}
function r2rrect(g, x, y, w, h, r) { r = Math.min(r, Math.abs(w) / 2, Math.abs(h) / 2); g.beginPath(); g.moveTo(x + r, y); g.lineTo(x + w - r, y); g.quadraticCurveTo(x + w, y, x + w, y + r); g.lineTo(x + w, y + h - r); g.quadraticCurveTo(x + w, y + h, x + w - r, y + h); g.lineTo(x + r, y + h); g.quadraticCurveTo(x, y + h, x, y + h - r); g.lineTo(x, y + r); g.quadraticCurveTo(x, y, x + r, y); g.closePath(); }

// ---------- face (drawn in face space: centre of the face, y up, scale k = 1 for a 40-unit head) ----------
function r2face(g, F, k, ink, opt = {}) {
  const ex = F.ex || R2_EXPR.neutral, fd = F.look || 0, sp = 13 * k * (opt.wide || 1);
  const blink = F.blink || 0, eyeY = 7 * k, ox = fd * 13 * k + (F.dx || 0) * k, oy = (F.dy || 0) * k;
  g.save(); g.translate(ox, oy);
  if (ex.blush && !opt.noBlush) { g.fillStyle = 'rgba(232,96,96,' + (.35 * ex.blush) + ')'; [-1, 1].forEach(s => { g.beginPath(); g.ellipse(s * sp * 1.45, -4 * k, 7 * k, 4 * k, 0, 0, 2 * Math.PI); g.fill(); }); }
  // eyes
  const pdx = (F.pdx || 0) * 2.4 * k, pdy = (F.pdy || 0) * 2 * k;
  [-1, 1].forEach((s, i) => {
    const x = s * sp + (s < 0 ? -1 : 1) * fd * 2 * k, y = eyeY + (ex.eyeSkew && i ? ex.eyeSkew * 2.5 * k : 0);
    const open = ex.open * (1 - blink);
    const jit = ex.jitter ? (r2n(Math.floor((F.t || 0) * 24) * 7 + i, 99) - .5) * 2.2 * k : 0;
    g.fillStyle = ink; g.strokeStyle = ink; g.lineCap = 'round'; g.lineWidth = 3.4 * k;
    if (blink > .5 || ex.eye === 'line' || open < .15) { g.beginPath(); g.moveTo(x - 6 * k, y - 1 * k); g.quadraticCurveTo(x, y - 3.5 * k, x + 6 * k, y - 1 * k); g.stroke(); return; }
    switch (ex.eye) {
      case 'arc': g.beginPath(); g.moveTo(x - 6.5 * k, y - 2 * k); g.quadraticCurveTo(x, y + 7 * k, x + 6.5 * k, y - 2 * k); g.stroke(); break;
      case 'x': g.beginPath(); g.moveTo(x - 5 * k, y - 5 * k); g.lineTo(x + 5 * k, y + 5 * k); g.moveTo(x + 5 * k, y - 5 * k); g.lineTo(x - 5 * k, y + 5 * k); g.stroke(); break;
      case 'heart': { const r = 4.6 * k; g.fillStyle = '#e0474c'; g.beginPath(); g.moveTo(x, y - r * 1.3); g.bezierCurveTo(x - r * 2.2, y + r * .2, x - r * .9, y + r * 1.9, x, y + r * .7); g.bezierCurveTo(x + r * .9, y + r * 1.9, x + r * 2.2, y + r * .2, x, y - r * 1.3); g.fill(); break; }
      case 'spiral': { g.lineWidth = 2.4 * k; g.beginPath(); const rot = (F.t || 0) * 9 * s; for (let a = 0; a < 12.5; a += .3) { const r = a * .62 * k; const px = x + r * Math.cos(a + rot), py = y + r * Math.sin(a + rot); a === 0 ? g.moveTo(px, py) : g.lineTo(px, py); } g.stroke(); break; }
      case 'wide': { g.fillStyle = opt.paper || '#fff'; g.lineWidth = 2.6 * k; g.beginPath(); g.ellipse(x, y, 7.5 * k, 9 * k * open, 0, 0, 2 * Math.PI); g.fill(); g.stroke(); g.fillStyle = ink; g.beginPath(); g.arc(x + pdx * .6 + jit, y + pdy * .6, 2.4 * k, 0, 2 * Math.PI); g.fill(); break; }
      case 'half': { g.beginPath(); g.ellipse(x + pdx * .5, y - 1 * k, 4.2 * k, 4.2 * k, 0, Math.PI, 2 * Math.PI); g.fill(); g.lineWidth = 3 * k; g.beginPath(); g.moveTo(x - 6.5 * k, y + (open < .5 ? -.5 : .8) * k); g.lineTo(x + 6.5 * k, y + (open < .5 ? -.5 : 1.6) * k); g.stroke(); break; }
      case 'oval': g.beginPath(); g.ellipse(x + pdx, y + pdy, 4.2 * k, 6.2 * k * open, 0, 0, 2 * Math.PI); g.fill(); break;
      default: g.beginPath(); g.ellipse(x + pdx + jit, y + pdy, 4.5 * k, 5.2 * k * Math.max(.2, open), 0, 0, 2 * Math.PI); g.fill();
    }
  });
  // brows
  if (!opt.noBrows) {
    g.lineWidth = 3.2 * k; g.strokeStyle = ink; g.lineCap = 'round';
    [-1, 1].forEach((s, i) => {
      const x = s * sp, y = eyeY + 11 * k + ex.bY * k * .8 + (i && ex.browR ? ex.browR * .4 * k : 0);
      const a = (ex.bA + (i && ex.browR ? -ex.browR : 0)) * R2D * (s < 0 ? -1 : 1);
      const dx = Math.cos(a) * 6.5 * k, dy = Math.sin(a) * 6.5 * k;
      g.beginPath(); g.moveTo(x - dx, y - dy); g.lineTo(x + dx, y + dy); g.stroke();
    });
  }
  // mouth
  const M = F.mouth, my = -11 * k, mw = 9 * k * ex.mW * (M && M.wide ? 1.15 : 1) * (M && M.round ? .7 : 1);
  const mo = Math.max(ex.mO * (M ? .5 : 1), M ? M.open : 0) * (opt.mouthK || 1);
  const curve = ex.mC * 7 * k * (M ? .6 : 1), smirk = ex.smirk ? 4 * k : 0;
  g.strokeStyle = ink; g.lineWidth = 3.2 * k; g.lineCap = 'round'; g.lineJoin = 'round';
  if (mo > .08) {
    const hh = mo * 13 * k, ww = (ex.round || (M && M.round)) ? Math.max(5 * k, mw * .65) : mw;
    g.fillStyle = opt.mouthFill || '#3a1f1f';
    g.beginPath();
    if (ex.round || (M && M.round)) g.ellipse(0, my - hh * .3, ww * .75, hh * .7 + 2 * k, 0, 0, 2 * Math.PI);
    else { g.moveTo(-ww, my + curve * .3 + smirk); g.quadraticCurveTo(0, my - curve * .4 + 1 * k, ww, my + curve * .3 - smirk); g.quadraticCurveTo(0, my - hh - curve * .5, -ww, my + curve * .3 + smirk); }
    g.fill(); g.stroke();
    if (ex.teeth && !(M && M.round)) { g.fillStyle = '#fff'; g.fillRect(-ww * .6, my - 1 * k, ww * 1.2, -Math.min(hh * .4, 4 * k)); }
  } else if (ex.wavy) {
    g.beginPath(); for (let i = 0; i <= 8; i++) { const x = -mw + 2 * mw * i / 8, y = my + Math.sin(i * Math.PI / 2) * 2 * k - curve * .2; i ? g.lineTo(x, y) : g.moveTo(x, y); } g.stroke();
  } else {
    g.beginPath(); g.moveTo(-mw, my + curve + smirk); g.quadraticCurveTo(0, my - curve, mw, my + curve - smirk * .6); g.stroke();
  }
  g.restore();
  // extras
  if (ex.sweat) { g.fillStyle = '#7cc4f0'; g.strokeStyle = ink; g.lineWidth = 2 * k; const x = (fd < 0 ? -1 : 1) * 26 * k, y = 20 * k; g.beginPath(); g.moveTo(x, y + 9 * k); g.quadraticCurveTo(x + 6 * k, y - 2 * k, x, y - 4 * k); g.quadraticCurveTo(x - 6 * k, y - 2 * k, x, y + 9 * k); g.fill(); g.stroke(); }
  if (ex.vein) { g.strokeStyle = '#d6403a'; g.lineWidth = 3 * k; const x = -(fd < 0 ? -1 : 1) * 20 * k, y = 26 * k; g.beginPath(); [[-1, 1], [1, 1], [1, -1], [-1, -1]].forEach(([a, b]) => { g.moveTo(x + a * 2 * k, y + b * 2 * k); g.quadraticCurveTo(x + a * 4 * k, y + b * 4 * k, x + a * 7 * k, y + b * 2.5 * k); }); g.stroke(); }
  if (ex.tear && F.t != null) { const tt = ((F.t * .9) % 1); g.fillStyle = 'rgba(110,180,235,.9)'; [-1, 1].forEach(s => { g.beginPath(); g.ellipse(s * sp + fd * 13 * k, eyeY - 6 * k - tt * 20 * k, 2.6 * k, 3.6 * k, 0, 0, 2 * Math.PI); g.fill(); }); }
}

// ---------- props (drawn with the grip at the origin, y up, ~unit scale) ----------
const R2_PROPS = {
  phone(g, c) { g.fillStyle = '#2b2d33'; r2rrect(g, -11, -4, 22, 40, 4); g.fill(); g.fillStyle = c.acc || '#8fd3ff'; r2rrect(g, -8, 1, 16, 30, 2); g.fill(); },
  mug(g, c) { g.fillStyle = c.acc || '#f2f2ee'; g.strokeStyle = c.ink; g.lineWidth = 3; r2rrect(g, -13, -12, 26, 30, 4); g.fill(); g.stroke(); g.beginPath(); g.arc(15, 3, 7, -1.4, 1.4); g.stroke(); g.strokeStyle = 'rgba(120,120,120,.6)'; g.lineWidth = 2; g.beginPath(); g.moveTo(-4, 24); g.bezierCurveTo(-8, 30, 0, 34, -4, 40); g.moveTo(4, 24); g.bezierCurveTo(0, 30, 8, 34, 4, 40); g.stroke(); },
  ball(g, c) { r2circle(g, 0, 14, 15, c.acc || '#e9553f', c.ink, 3); g.strokeStyle = c.ink; g.lineWidth = 2; g.beginPath(); g.arc(0, 14, 15, .4, 2.7); g.stroke(); },
  sign(g, c) { g.strokeStyle = c.ink; g.lineWidth = 4; g.beginPath(); g.moveTo(0, -12); g.lineTo(0, 70); g.stroke(); g.fillStyle = c.acc || '#fff8e1'; g.lineWidth = 3; r2rrect(g, -50, 55, 100, 56, 4); g.fill(); g.stroke(); if (c.text) { g.save(); g.scale(1, -1); g.fillStyle = c.ink; g.font = `700 ${c.text.length > 8 ? 13 : 18}px 'Marker Felt', 'Chalkboard SE', sans-serif`; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText(String(c.text).slice(0, 14), 0, -83); g.restore(); } },
  book(g, c) { g.fillStyle = c.acc || '#3f7cac'; g.strokeStyle = c.ink; g.lineWidth = 3; r2rrect(g, -16, -6, 32, 40, 2); g.fill(); g.stroke(); g.fillStyle = '#f6f1e3'; g.fillRect(-12, -3, 3, 34); },
  bag(g, c) { g.fillStyle = c.acc || '#c98a4b'; g.strokeStyle = c.ink; g.lineWidth = 3; r2rrect(g, -18, -44, 36, 34, 5); g.fill(); g.stroke(); g.beginPath(); g.moveTo(-10, -10); g.quadraticCurveTo(0, 8, 10, -10); g.stroke(); },
  umbrella(g, c) { g.strokeStyle = c.ink; g.lineWidth = 3.5; g.beginPath(); g.moveTo(0, -10); g.lineTo(0, 110); g.stroke(); g.beginPath(); g.arc(-6, -10, 6, 0, Math.PI, true); g.stroke(); g.fillStyle = c.acc || '#d64545'; g.beginPath(); g.moveTo(-60, 100); g.quadraticCurveTo(0, 165, 60, 100); g.quadraticCurveTo(45, 108, 30, 100); g.quadraticCurveTo(15, 108, 0, 100); g.quadraticCurveTo(-15, 108, -30, 100); g.quadraticCurveTo(-45, 108, -60, 100); g.fill(); g.stroke(); },
  stick(g, c) { g.strokeStyle = c.acc || '#8a5a2b'; g.lineWidth = 7; g.lineCap = 'round'; g.beginPath(); g.moveTo(0, -14); g.lineTo(4, 96); g.stroke(); g.strokeStyle = c.ink; g.lineWidth = 2; g.beginPath(); g.moveTo(2, 40); g.lineTo(10, 50); g.stroke(); },
  laptop(g, c) { g.fillStyle = '#c9ccd3'; g.strokeStyle = c.ink; g.lineWidth = 3; g.beginPath(); g.moveTo(-34, 0); g.lineTo(34, 0); g.lineTo(30, 6); g.lineTo(-30, 6); g.closePath(); g.fill(); g.stroke(); r2rrect(g, -28, 6, 56, 38, 3); g.fill(); g.stroke(); g.fillStyle = c.acc || '#5b8bd9'; g.fillRect(-23, 11, 46, 28); },
  sandwich(g, c) { g.strokeStyle = c.ink; g.lineWidth = 3; g.fillStyle = '#e8c27a'; g.beginPath(); g.moveTo(-26, -6); g.lineTo(26, -6); g.lineTo(0, 22); g.closePath(); g.fill(); g.stroke(); g.fillStyle = '#7ab55c'; g.fillRect(-20, -3, 40, 4); g.fillStyle = '#e45b4a'; g.fillRect(-16, 1, 32, 3); },
  pizza(g, c) { g.strokeStyle = c.ink; g.lineWidth = 3; g.fillStyle = '#f4c95d'; g.beginPath(); g.moveTo(0, -12); g.lineTo(-22, 40); g.quadraticCurveTo(0, 48, 22, 40); g.closePath(); g.fill(); g.stroke(); g.fillStyle = '#c8413b'; [[-6, 26], [6, 32], [0, 12]].forEach(([x, y]) => { g.beginPath(); g.arc(x, y, 4, 0, 6.3); g.fill(); }); },
  banana(g, c) { g.strokeStyle = c.ink; g.lineWidth = 3; g.fillStyle = '#f5d742'; g.beginPath(); g.moveTo(-4, -8); g.bezierCurveTo(-26, 10, -16, 44, 10, 50); g.bezierCurveTo(-6, 38, -10, 14, 6, -6); g.closePath(); g.fill(); g.stroke(); },
  peel(g, c) { g.strokeStyle = c.ink; g.lineWidth = 3; g.fillStyle = '#f5d742'; g.beginPath(); g.moveTo(0, 2); g.quadraticCurveTo(-26, 4, -30, -2); g.quadraticCurveTo(-14, 14, 0, 16); g.quadraticCurveTo(14, 14, 30, -2); g.quadraticCurveTo(26, 4, 0, 2); g.fill(); g.stroke(); },
  cake(g, c) { g.strokeStyle = c.ink; g.lineWidth = 3; g.fillStyle = '#f7d1dc'; r2rrect(g, -26, -4, 52, 30, 4); g.fill(); g.stroke(); g.fillStyle = '#fff'; g.fillRect(-26, 18, 52, 6); g.strokeStyle = '#4f86c6'; g.lineWidth = 4; g.beginPath(); g.moveTo(0, 26); g.lineTo(0, 40); g.stroke(); g.fillStyle = '#ffb703'; g.beginPath(); g.ellipse(0, 45, 3, 5, 0, 0, 6.3); g.fill(); },
  flower(g, c) { g.strokeStyle = '#4c8c4a'; g.lineWidth = 3.5; g.beginPath(); g.moveTo(0, -8); g.lineTo(2, 50); g.stroke(); g.fillStyle = c.acc || '#ef6f9a'; for (let i = 0; i < 6; i++) { const a = i * Math.PI / 3; g.beginPath(); g.arc(2 + 9 * Math.cos(a), 58 + 9 * Math.sin(a), 7, 0, 6.3); g.fill(); } r2circle(g, 2, 58, 6, '#ffd166'); },
  gift(g, c) { g.strokeStyle = c.ink; g.lineWidth = 3; g.fillStyle = c.acc || '#5aa36a'; r2rrect(g, -22, -10, 44, 38, 3); g.fill(); g.stroke(); g.fillStyle = '#f2c14e'; g.fillRect(-4, -10, 8, 38); g.beginPath(); g.ellipse(-8, 32, 8, 5, .4, 0, 6.3); g.ellipse(8, 32, 8, 5, -.4, 0, 6.3); g.fill(); g.stroke(); },
  pillow(g, c) { g.strokeStyle = c.ink; g.lineWidth = 3; g.fillStyle = c.acc || '#e8e3f4'; g.beginPath(); g.moveTo(-30, -10); g.quadraticCurveTo(0, -4, 30, -10); g.quadraticCurveTo(24, 10, 30, 30); g.quadraticCurveTo(0, 24, -30, 30); g.quadraticCurveTo(-24, 10, -30, -10); g.fill(); g.stroke(); },
  paper(g, c) { g.strokeStyle = c.ink; g.lineWidth = 2.5; g.fillStyle = '#fffdf6'; g.fillRect(-14, -4, 28, 36); g.strokeRect(-14, -4, 28, 36); g.lineWidth = 1.5; for (let y = 4; y < 28; y += 6) { g.beginPath(); g.moveTo(-9, y); g.lineTo(9, y); g.stroke(); } },
  balloon(g, c) { g.strokeStyle = c.ink; g.lineWidth = 1.5; g.beginPath(); g.moveTo(0, -6); g.bezierCurveTo(10, 30, -10, 60, 0, 90); g.stroke(); g.fillStyle = c.acc || '#e85d75'; g.lineWidth = 3; g.beginPath(); g.ellipse(0, 118, 24, 30, 0, 0, 6.3); g.fill(); g.stroke(); },
  coffee(g, c) { g.strokeStyle = c.ink; g.lineWidth = 3; g.fillStyle = '#fff'; g.beginPath(); g.moveTo(-12, -10); g.lineTo(12, -10); g.lineTo(15, 26); g.lineTo(-15, 26); g.closePath(); g.fill(); g.stroke(); g.fillStyle = c.acc || '#8c5a3c'; g.fillRect(-14, 4, 28, 10); g.fillStyle = '#3b3b3b'; g.fillRect(-16, 26, 32, 6); },
  crust(g, c) { g.strokeStyle = c.ink; g.lineWidth = 3; g.fillStyle = '#c98b4a'; g.beginPath(); g.moveTo(-24, -4); g.quadraticCurveTo(0, 14, 24, -4); g.quadraticCurveTo(26, 6, 22, 10); g.quadraticCurveTo(0, 26, -22, 10); g.quadraticCurveTo(-26, 6, -24, -4); g.fill(); g.stroke(); },
  remote(g, c) { g.fillStyle = '#34363c'; r2rrect(g, -7, -6, 14, 42, 4); g.fill(); g.fillStyle = '#e04a4a'; g.beginPath(); g.arc(0, 28, 3.5, 0, 6.3); g.fill(); },
  key(g, c) { g.strokeStyle = '#c9a227'; g.lineWidth = 4; g.beginPath(); g.arc(0, 24, 8, 0, 6.3); g.moveTo(0, 16); g.lineTo(0, -10); g.lineTo(6, -10); g.moveTo(0, -2); g.lineTo(5, -2); g.stroke(); },
};
const R2_PROP_ALIAS = { cup: 'mug', glass: 'mug', tea: 'mug', drink: 'coffee', smartphone: 'phone', cellphone: 'phone', mobile: 'phone', placard: 'sign', board: 'sign', notebook: 'book', backpack: 'bag', purse: 'bag', sword: 'stick', bat: 'stick', branch: 'stick', wand: 'stick', computer: 'laptop', food: 'sandwich', burger: 'sandwich', slice: 'pizza', present: 'gift', box: 'gift', note: 'paper', letter: 'paper', homework: 'paper', banana_peel: 'peel', rose: 'flower', toy: 'ball' };
function r2propKind(k) { k = String(k || 'ball').toLowerCase().replace(/[\s-]+/g, '_'); k = R2_PROP_ALIAS[k] || k; return R2_PROPS[k] ? k : 'ball'; }

// ---------- objects with faces (body drawn around the torso centre; returns the face anchor) ----------
const R2_OBJECTS = {
  toaster(g, c) { g.fillStyle = c.color || '#c7ccd4'; g.strokeStyle = c.ink; g.lineWidth = 5; r2rrect(g, -78, -70, 156, 130, 30); g.fill(); g.stroke(); g.fillStyle = c.ink; g.fillRect(-46, 58, 30, 10); g.fillRect(16, 58, 30, 10); g.fillStyle = '#e1b36b'; g.fillRect(-42, 64, 22, 14); g.fillStyle = 'rgba(255,255,255,.45)'; g.fillRect(-64, -50, 10, 70); g.strokeStyle = c.ink; g.lineWidth = 4; g.beginPath(); g.moveTo(78, 10); g.lineTo(92, 10); g.stroke(); return { y: 0, k: 1.35 }; },
  mug(g, c) { g.fillStyle = c.color || '#f1ece2'; g.strokeStyle = c.ink; g.lineWidth = 5; g.beginPath(); g.moveTo(-62, 72); g.lineTo(62, 72); g.lineTo(56, -70); g.quadraticCurveTo(0, -84, -56, -70); g.closePath(); g.fill(); g.stroke(); g.beginPath(); g.ellipse(70, 0, 26, 34, 0, -1.3, 1.3); g.lineWidth = 10; g.stroke(); g.lineWidth = 5; g.fillStyle = '#6b4226'; g.beginPath(); g.ellipse(0, 70, 58, 9, 0, 0, 6.3); g.fill(); g.stroke(); return { y: -4, k: 1.3 }; },
  phone(g, c) { g.fillStyle = '#2c2f36'; g.strokeStyle = c.ink; g.lineWidth = 5; r2rrect(g, -58, -100, 116, 200, 18); g.fill(); g.stroke(); g.fillStyle = c.color || '#bfe4ff'; r2rrect(g, -48, -86, 96, 172, 10); g.fill(); g.fillStyle = '#2c2f36'; r2rrect(g, -16, 80, 32, 7, 3); g.fill(); return { y: 10, k: 1.25, paper: c.color || '#bfe4ff' }; },
  plant(g, c) { g.fillStyle = '#c96f4a'; g.strokeStyle = c.ink; g.lineWidth = 5; g.beginPath(); g.moveTo(-60, 20); g.lineTo(60, 20); g.lineTo(46, -80); g.lineTo(-46, -80); g.closePath(); g.fill(); g.stroke(); g.fillRect(-66, 8, 132, 24); g.strokeRect(-66, 8, 132, 24); g.fillStyle = c.color || '#5fa35a'; [[-40, 70, -.5], [0, 92, 0], [40, 70, .5], [-18, 60, -.2], [20, 64, .3]].forEach(([x, y, a]) => { g.save(); g.translate(x, y); g.rotate(a); g.beginPath(); g.ellipse(0, 0, 16, 40, 0, 0, 6.3); g.fill(); g.stroke(); g.restore(); }); return { y: -32, k: 1.1 }; },
  egg(g, c) { g.fillStyle = c.color || '#fbf3dc'; g.strokeStyle = c.ink; g.lineWidth = 5; g.beginPath(); g.moveTo(0, 96); g.bezierCurveTo(70, 96, 78, -10, 70, -40); g.bezierCurveTo(60, -96, -60, -96, -70, -40); g.bezierCurveTo(-78, -10, -70, 96, 0, 96); g.fill(); g.stroke(); return { y: -4, k: 1.3 }; },
  toast(g, c) { g.fillStyle = '#b5773a'; g.strokeStyle = c.ink; g.lineWidth = 5; g.beginPath(); g.moveTo(-66, -80); g.lineTo(66, -80); g.lineTo(66, 40); g.bezierCurveTo(96, 50, 90, 110, 40, 100); g.quadraticCurveTo(0, 120, -40, 100); g.bezierCurveTo(-90, 110, -96, 50, -66, 40); g.closePath(); g.fill(); g.stroke(); g.fillStyle = c.color || '#f0cf8f'; g.beginPath(); g.moveTo(-54, -68); g.lineTo(54, -68); g.lineTo(54, 44); g.bezierCurveTo(76, 56, 70, 94, 38, 88); g.quadraticCurveTo(0, 104, -38, 88); g.bezierCurveTo(-70, 94, -76, 56, -54, 44); g.closePath(); g.fill(); return { y: 4, k: 1.3 }; },
  box(g, c) { g.fillStyle = c.color || '#d6a76c'; g.strokeStyle = c.ink; g.lineWidth = 5; g.fillRect(-74, -74, 148, 148); g.strokeRect(-74, -74, 148, 148); g.fillStyle = 'rgba(0,0,0,.12)'; g.fillRect(-14, -74, 28, 148); g.beginPath(); g.moveTo(-74, 74); g.lineTo(-50, 96); g.lineTo(98, 96); g.lineTo(74, 74); g.closePath(); g.fillStyle = c.color || '#d6a76c'; g.fill(); g.stroke(); return { y: -6, k: 1.3 }; },
  clock(g, c) { r2circle(g, 0, 0, 86, c.color || '#f4f0e6', c.ink, 6); g.strokeStyle = c.ink; g.lineWidth = 6; [[-50, 74], [50, 74]].forEach(([x, y]) => { g.beginPath(); g.arc(x, y, 22, Math.PI * .1, Math.PI * .9); g.stroke(); }); g.lineWidth = 3; for (let i = 0; i < 12; i++) { const a = i * Math.PI / 6; g.beginPath(); g.moveTo(74 * Math.cos(a), 74 * Math.sin(a)); g.lineTo(80 * Math.cos(a), 80 * Math.sin(a)); g.stroke(); } return { y: -8, k: 1.15 }; },
  sock(g, c) { g.fillStyle = c.color || '#e07a5f'; g.strokeStyle = c.ink; g.lineWidth = 5; g.beginPath(); g.moveTo(-40, 100); g.lineTo(40, 100); g.lineTo(40, -20); g.quadraticCurveTo(40, -70, 90, -72); g.quadraticCurveTo(110, -96, 80, -100); g.lineTo(-10, -100); g.quadraticCurveTo(-40, -96, -40, -50); g.closePath(); g.fill(); g.stroke(); g.fillStyle = '#fff'; g.fillRect(-40, 76, 80, 12); return { y: 20, k: 1.1 }; },
  lamp(g, c) { g.strokeStyle = c.ink; g.lineWidth = 6; g.beginPath(); g.moveTo(0, -60); g.lineTo(0, -100); g.stroke(); g.fillStyle = '#555'; r2rrect(g, -40, -106, 80, 14, 6); g.fill(); g.fillStyle = c.color || '#f6d36b'; g.lineWidth = 5; g.beginPath(); g.moveTo(-50, -60); g.lineTo(50, -60); g.lineTo(32, 70); g.lineTo(-32, 70); g.closePath(); g.fill(); g.stroke(); return { y: -10, k: 1 }; },
};
const R2_OBJ_ALIAS = { cup: 'mug', coffee: 'mug', smartphone: 'phone', pot: 'plant', cactus: 'plant', bread: 'toast', carton: 'box', package: 'box', alarm: 'clock', alarm_clock: 'clock' };

// ---------- one character: skeleton → world-space drawing ----------
// A: actor {id, style, color, ink, paper, acc:{hat,glasses,hair,…}, body}; st: evaluated state
function r2skeleton(A, P) {
  const B = A.body, lean = P.lean * R2D;
  const hip = [P.rx, B.hipH + P.y + P.ry];
  const sp = [Math.sin(lean), Math.cos(lean)];
  const chest = [hip[0] + sp[0] * B.torso, hip[1] + sp[1] * B.torso];
  const shoulder = [chest[0] - sp[0] * B.shDrop + 0, chest[1] - sp[1] * B.shDrop + P.sh];
  const ha = (P.lean + P.tilt * .9) * R2D;
  const head = [chest[0] + Math.sin(ha) * (B.neck + B.headR), chest[1] + Math.cos(ha) * (B.neck + B.headR)];
  const arm = (a, b, sx) => { const o = [shoulder[0] + sx * Math.cos(lean), shoulder[1] - sx * Math.sin(lean)]; const d1 = r2dir(a), d2 = r2dir(a + b); const e = [o[0] + d1[0] * B.ua, o[1] + d1[1] * B.ua]; return [e, [e[0] + d2[0] * B.fa, e[1] + d2[1] * B.fa], a + b, o]; };
  const [eF, hF, angF, shF] = arm(P.fa, P.fb, B.shX * (B.headR ? .55 : 1)), [eB, hB, angB, shB] = arm(P.ba, P.bb, -B.shX * (B.headR ? .55 : 1));
  const leg = (fx, fy) => { const [kx, ky, ax, ay] = r2ik(hip[0], hip[1], P.rx + fx, P.ry + fy, B.th, B.sh, 1); return [[kx, ky], [ax, ay]]; };
  const [kF, fF] = leg(P.ffx, P.ffy), [kB, fB] = leg(P.fbx, P.fby);
  return { hip, chest, shoulder, head, eF, hF, eB, hB, kF, fF, kB, fB, angF, angB, ha, shF, shB };
}

function r2drawActor(g, A, st, opts) {
  const P = st.pose, B = A.body, sk = r2skeleton(A, P), ink = A.ink, lw = B.lw * (A.weight || 1);
  const boil = opts.boil ? (i => (r2n(i * 13 + st.boilF, A.seed) - .5) * opts.boil) : (() => 0);
  const bp = (p, i) => [p[0] + boil(i), p[1] + boil(i + 7)];
  // smear ghosts (fast hands/feet) drawn first, faint
  if (st.smear) st.smear.forEach(sm => { g.globalAlpha = sm.a; r2stroke(g, sm.pts, lw * 2.2, ink); g.globalAlpha = 1; });
  const S = A.style, col = A.color;
  const limbW = S === 'flat' ? 15 : lw;
  const limb = (a, b, c, w0, w1, colr) => {
    if (S === 'stick') { r2taper(g, a[0], a[1], b[0], b[1], w0, (w0 + w1) / 2, colr); r2taper(g, b[0], b[1], c[0], c[1], (w0 + w1) / 2, w1, colr); }
    else if (S === 'flat') { r2stroke(g, [a[0], a[1], b[0], b[1], c[0], c[1]], w0 + 5, ink); r2stroke(g, [a[0], a[1], b[0], b[1], c[0], c[1]], w0, colr); }
    else r2stroke(g, [a[0], a[1], b[0], b[1], c[0], c[1]], w1, colr);
  };
  const handR = S === 'stick' ? 5 : S === 'flat' ? 8 : 6.5;
  const hand = (p, back) => { if (S === 'flat') r2circle(g, p[0], p[1], handR, A.skin, ink, 3); else r2circle(g, p[0], p[1], handR, back ? ink : ink); };
  const foot = (k, f, back) => {
    const L = S === 'stick' ? 15 : 20; const ang = Math.atan2(f[1] - k[1], f[0] - k[0]);
    const fx = f[0] + Math.cos(ang + Math.PI / 2) * 2 + L * .8, fy = f[1] + 1;
    if (S === 'stick') r2stroke(g, [f[0] - 2, f[1], fx, fy], lw * .9, ink);
    else { g.fillStyle = S === 'flat' ? (A.shoes || '#3b3b40') : ink; g.beginPath(); g.ellipse(f[0] + L * .35, f[1] + 3, L * .75, 7, 0, 0, 6.3); g.fill(); }
  };
  const shirt = A.shirt || col, pants = A.pants || '#3d4a5c';
  const hip = bp(sk.hip, 1), sh = bp(sk.shoulder, 2);
  // back limbs
  const backInk = S === 'stick' ? ink : ink;
  limb(bp(sk.shB, 2), bp(sk.eB, 3), bp(sk.hB, 4), S === 'flat' ? limbW : lw * 1.1, lw * .8, S === 'flat' ? shade(shirt, -.12) : backInk);
  if (S !== 'object' || A.legs !== false) { limb(hip, bp(sk.kB, 5), bp(sk.fB, 6), S === 'flat' ? limbW + 2 : lw * 1.15, lw * .9, S === 'flat' ? shade(pants, -.12) : backInk); foot(sk.kB, sk.fB, true); }
  hand(bp(sk.hB, 4), true);
  if (S !== 'object' || A.legs !== false) { limb(hip, bp(sk.kF, 8), bp(sk.fF, 9), S === 'flat' ? limbW + 2 : lw * 1.15, lw * .9, S === 'flat' ? pants : ink); foot(sk.kF, sk.fF); }
  // torso / body
  const chest = bp(sk.chest, 10);
  if (S === 'stick') r2taper(g, hip[0], hip[1], chest[0], chest[1], lw * 1.15, lw * 1.05, ink);
  else if (S === 'flat') {
    g.save(); g.translate(hip[0], hip[1]); g.rotate(-P.lean * R2D);
    g.fillStyle = shirt; g.strokeStyle = ink; g.lineWidth = 4.5;
    g.beginPath(); g.moveTo(-24, -4); g.lineTo(24, -4); g.lineTo(30, B.torso - 18); g.quadraticCurveTo(0, B.torso + 4, -30, B.torso - 18); g.closePath(); g.fill(); g.stroke();
    if (A.acc.tie) { g.fillStyle = A.acc.tieColor || '#c0392b'; g.beginPath(); g.moveTo(0, B.torso - 12); g.lineTo(6, B.torso - 52); g.lineTo(0, B.torso - 60); g.lineTo(-6, B.torso - 52); g.closePath(); g.fill(); }
    g.fillStyle = pants; g.fillRect(-25, -6, 50, 14); g.strokeRect(-25, -6, 50, 14);
    g.restore();
  } else {
    g.save(); g.translate(hip[0], hip[1]); g.rotate(-P.lean * R2D);
    const cy = B.torso * .5, bw = A.bodyW || 112, bh = B.torso + 40;
    g.translate(0, cy);
    if (S === 'object') { const anchor = (R2_OBJECTS[A.object] || R2_OBJECTS.box)(g, { color: col, ink }); A._face = anchor; }
    else {
      g.fillStyle = col; g.strokeStyle = ink; g.lineWidth = 5.5;
      const kind = S === 'bean' ? 'bean' : (A.shape || 'square');
      g.beginPath();
      if (kind === 'bean') { const w = bw / 2, hh = bh / 2; g.moveTo(0, -hh); g.bezierCurveTo(w * 1.25, -hh, w * 1.1, hh * .2, w * .95, hh * .55); g.bezierCurveTo(w * .8, hh * 1.05, -w * .8, hh * 1.05, -w * .95, hh * .55); g.bezierCurveTo(-w * 1.15, hh * .1, -w * 1.25, -hh, 0, -hh); }
      else if (kind === 'circle') g.arc(0, 0, bw * .62, 0, 6.3);
      else if (kind === 'triangle') { g.moveTo(-bw * .72, -bh / 2); g.lineTo(bw * .72, -bh / 2); g.quadraticCurveTo(bw * .1, bh * .55, 0, bh * .56); g.quadraticCurveTo(-bw * .1, bh * .55, -bw * .72, -bh / 2); }
      else if (kind === 'pill') r2rrect(g, -bw * .45, -bh / 2, bw * .9, bh, bw * .45);
      else r2rrect(g, -bw * .55, -bh / 2, bw * 1.1, bh, 16);
      g.closePath(); g.fill(); g.stroke();
      g.fillStyle = 'rgba(255,255,255,.22)'; g.beginPath(); g.ellipse(-bw * .25, bh * .18, bw * .09, bh * .16, -.2, 0, 6.3); g.fill();
      A._face = { y: bh * .16, k: 1.25 };
    }
    // face on the body
    const fa = A._face || { y: 0, k: 1.2 };
    g.save(); g.translate(0, fa.y); r2face(g, st.face, fa.k, ink, { paper: fa.paper || A.paper, wide: 1.1 }); g.restore();
    r2accBody(g, A, bw, bh);
    g.restore();
  }
  // head (stick / flat)
  if (S === 'stick' || S === 'flat') {
    const hd = bp(sk.head, 11), R = B.headR;
    g.save(); g.translate(hd[0], hd[1]); g.rotate(-(P.lean + P.tilt) * R2D);
    r2accBehind(g, A, R);
    if (S === 'stick') { r2circle(g, 0, 0, R, A.headFill || A.paper, ink, lw * .95); }
    else { r2circle(g, 0, 0, R, A.skin, ink, 4.5); g.fillStyle = shade(A.skin, -.1); g.beginPath(); g.ellipse(-st.face.look * 6 + (st.face.look > 0 ? -R * .9 : R * .9), -2, 6, 9, 0, 0, 6.3); g.fill(); }
    r2face(g, st.face, R / 40, ink, { paper: A.paper });
    r2accHead(g, A, R, st.face.look);
    g.restore();
  }
  // front arm last (over the head for facepalm / phone)
  limb(bp(sk.shF, 2), bp(sk.eF, 12), bp(sk.hF, 13), S === 'flat' ? limbW : lw * 1.1, lw * .85, S === 'flat' ? shirt : ink);
  if (st.held) st.held.forEach(hp => { const hh = hp.hand === 'back' ? sk.hB : sk.hF; g.save(); g.translate(hh[0], hh[1]); g.rotate(-(hp.rot || 0) * R2D); (R2_PROPS[hp.kind] || R2_PROPS.ball)(g, { ink, acc: hp.color, text: hp.text }); g.restore(); });
  hand(bp(sk.hF, 13));
  return sk;
}
function shade(hex, k) {
  const m = /^#?([0-9a-f]{6})$/i.exec(String(hex || '').trim()); if (!m) return hex;
  const n = parseInt(m[1], 16); let r = n >> 16, gg = (n >> 8) & 255, b = n & 255;
  const f = v => Math.round(clamp(k < 0 ? v * (1 + k) : v + (255 - v) * k, 0, 255));
  return '#' + ((1 << 24) + (f(r) << 16) + (f(gg) << 8) + f(b)).toString(16).slice(1);
}
// accessories
function r2accBehind(g, A, R) {
  const hair = A.acc.hair; if (!hair) return; g.fillStyle = A.acc.hairColor || '#2d2420'; g.strokeStyle = A.ink; g.lineWidth = 3.5;
  if (hair === 'bob') { g.beginPath(); g.moveTo(-R * 1.12, -R * .5); g.quadraticCurveTo(-R * 1.3, R * 1.25, 0, R * 1.22); g.quadraticCurveTo(R * 1.3, R * 1.25, R * 1.12, -R * .5); g.closePath(); g.fill(); g.stroke(); }
  if (hair === 'ponytail') { g.beginPath(); g.ellipse(-R * 1.05, R * .2, R * .35, R * .7, .6, 0, 6.3); g.fill(); g.stroke(); }
  if (hair === 'long') { g.beginPath(); g.moveTo(-R * 1.05, R * .3); g.quadraticCurveTo(-R * 1.3, -R * 1.6, -R * .2, -R * 1.5); g.lineTo(R * .6, -R * 1.2); g.quadraticCurveTo(R * 1.2, R * .2, R * .9, R * .6); g.closePath(); g.fill(); g.stroke(); }
}
function r2accHead(g, A, R, look) {
  const a = A.acc, ink = A.ink, c = a.hatColor || A.color;
  g.lineJoin = 'round';
  if (a.hair) {
    g.fillStyle = a.hairColor || '#2d2420'; g.strokeStyle = ink; g.lineWidth = 3.5;
    if (a.hair === 'spiky') { g.beginPath(); g.moveTo(-R * .95, R * .35); for (let i = 0; i <= 6; i++) { const x = -R * .95 + i * R * .32; g.lineTo(x + R * .08, R * (i % 2 ? .9 : 1.45)); } g.lineTo(R * .95, R * .35); g.quadraticCurveTo(0, R * .62, -R * .95, R * .35); g.fill(); g.stroke(); }
    else if (a.hair === 'bun') { r2circle(g, 0, R * 1.18, R * .38, a.hairColor || '#2d2420', ink, 3.5); g.beginPath(); g.arc(0, 0, R, Math.PI * .15, Math.PI * .85); g.lineTo(-R * .6, R * .5); g.quadraticCurveTo(0, R * .75, R * .6, R * .5); g.fill(); }
    else if (a.hair === 'curly') { for (let i = 0; i < 7; i++) { const ang = Math.PI * (.12 + i * .127); r2circle(g, Math.cos(ang) * R * .95, Math.sin(ang) * R * .95, R * .3, a.hairColor || '#2d2420', ink, 2.5); } }
    else if (a.hair === 'swoop' || a.hair === 'bob' || a.hair === 'long' || a.hair === 'ponytail') { g.beginPath(); g.arc(0, 0, R * 1.02, Math.PI * .08, Math.PI * .95); g.quadraticCurveTo(-R * .2, R * .35, R * .6 * (look >= 0 ? 1 : -1), R * .62); g.closePath(); g.fill(); g.stroke(); }
    else if (a.hair === 'mohawk') { g.beginPath(); for (let i = 0; i < 5; i++) { const x = -R * .45 + i * R * .22; g.lineTo(x, R * .85); g.lineTo(x + R * .1, R * 1.45); } g.lineTo(R * .55, R * .85); g.closePath(); g.fill(); g.stroke(); }
    else if (a.hair === 'tuft') { g.lineWidth = 4; g.beginPath(); g.moveTo(-2, R); g.quadraticCurveTo(-8, R * 1.4, -14, R * 1.5); g.moveTo(2, R); g.quadraticCurveTo(6, R * 1.45, 14, R * 1.38); g.stroke(); }
  }
  if (a.hat) {
    g.fillStyle = c; g.strokeStyle = ink; g.lineWidth = 4;
    const s = look >= 0 ? 1 : -1;
    if (a.hat === 'cap') { g.beginPath(); g.arc(0, R * .25, R * 1.02, Math.PI * .02, Math.PI * .98); g.closePath(); g.fill(); g.stroke(); g.beginPath(); g.moveTo(s * R * .6, R * .3); g.quadraticCurveTo(s * R * 1.5, R * .38, s * R * 1.55, R * .18); g.lineTo(s * R * .7, R * .18); g.closePath(); g.fill(); g.stroke(); }
    else if (a.hat === 'beanie') { g.beginPath(); g.arc(0, R * .3, R * 1.02, Math.PI * .02, Math.PI * .98); g.closePath(); g.fill(); g.stroke(); g.fillRect(-R * 1.04, R * .2, R * 2.08, R * .3); g.strokeRect(-R * 1.04, R * .2, R * 2.08, R * .3); r2circle(g, 0, R * 1.38, R * .2, c, ink, 3); }
    else if (a.hat === 'top') { g.fillStyle = a.hatColor || '#26262b'; g.fillRect(-R * .62, R * .7, R * 1.24, R * 1.1); g.strokeRect(-R * .62, R * .7, R * 1.24, R * 1.1); g.fillRect(-R * 1.05, R * .62, R * 2.1, R * .18); g.strokeRect(-R * 1.05, R * .62, R * 2.1, R * .18); }
    else if (a.hat === 'party') { g.beginPath(); g.moveTo(-R * .55, R * .78); g.lineTo(R * .1, R * 2.1); g.lineTo(R * .6, R * .7); g.closePath(); g.fill(); g.stroke(); r2circle(g, R * .1, R * 2.15, R * .14, '#ffd166', ink, 2); }
    else if (a.hat === 'bow') { g.beginPath(); g.moveTo(s * R * .3, R * .9); g.lineTo(s * R * .05, R * 1.25); g.lineTo(s * R * .05, R * .6); g.closePath(); g.moveTo(s * R * .3, R * .9); g.lineTo(s * R * .62, R * 1.22); g.lineTo(s * R * .64, R * .6); g.closePath(); g.fill(); g.stroke(); }
    else if (a.hat === 'headband') { g.lineWidth = R * .22; g.strokeStyle = c; g.beginPath(); g.arc(0, 0, R * .98, Math.PI * .12, Math.PI * .88); g.stroke(); }
    else if (a.hat === 'crown') { g.fillStyle = '#f2c14e'; g.beginPath(); g.moveTo(-R * .6, R * .8); g.lineTo(-R * .7, R * 1.4); g.lineTo(-R * .3, R * 1.1); g.lineTo(0, R * 1.5); g.lineTo(R * .3, R * 1.1); g.lineTo(R * .7, R * 1.4); g.lineTo(R * .6, R * .8); g.closePath(); g.fill(); g.stroke(); }
  }
  if (a.glasses) {
    g.strokeStyle = ink; g.lineWidth = 3; const ox = look * 13 * R / 40, y = 7 * R / 40, sp = 13 * R / 40;
    if (a.glasses === 'shades') { g.fillStyle = '#1d1d22'; [-1, 1].forEach(s => { r2rrect(g, ox + s * sp - 9 * R / 40, y - 6 * R / 40, 18 * R / 40, 12 * R / 40, 4); g.fill(); }); g.beginPath(); g.moveTo(ox - 4, y + 3); g.lineTo(ox + 4, y + 3); g.stroke(); }
    else { [-1, 1].forEach(s => { g.beginPath(); if (a.glasses === 'square') g.rect(ox + s * sp - 9 * R / 40, y - 7 * R / 40, 18 * R / 40, 14 * R / 40); else g.arc(ox + s * sp, y, 9 * R / 40, 0, 6.3); g.stroke(); }); g.beginPath(); g.moveTo(ox - sp + 9 * R / 40, y); g.lineTo(ox + sp - 9 * R / 40, y); g.stroke(); }
  }
  if (a.mustache) { g.fillStyle = ink; const ox = look * 13 * R / 40; g.beginPath(); g.ellipse(ox - 6, -5, 7, 3.5, .3, 0, 6.3); g.ellipse(ox + 6, -5, 7, 3.5, -.3, 0, 6.3); g.fill(); }
}
function r2accBody(g, A, bw, bh) {
  const a = A.acc, ink = A.ink;
  if (a.hat && (A.style === 'bean' || A.style === 'shape' || A.style === 'object')) {
    g.save(); g.translate(0, bh / 2 - 8); r2accHead(g, { ...A, acc: { hat: a.hat, hatColor: a.hatColor } }, bw * .36, 0); g.restore();
  }
  if (a.glasses && A.style !== 'stick' && A.style !== 'flat') { const fa = A._face || { y: 0, k: 1.2 }; g.save(); g.translate(0, fa.y); r2accHead(g, { ...A, acc: { glasses: a.glasses } }, 40 * fa.k * 1.1, 0); g.restore(); }
  if (a.tie && A.style !== 'flat') { g.fillStyle = a.tieColor || '#c0392b'; g.strokeStyle = ink; g.lineWidth = 3; g.beginPath(); g.moveTo(0, -bh * .12); g.lineTo(9, -bh * .3); g.lineTo(0, -bh * .42); g.lineTo(-9, -bh * .3); g.closePath(); g.fill(); g.stroke(); }
  if (a.scarf) { g.fillStyle = a.scarfColor || '#d1495b'; g.strokeStyle = ink; g.lineWidth = 3; r2rrect(g, -bw * .5, -4, bw, 16, 7); g.fill(); g.stroke(); }
}
