// ---------- cutscene: realistic "cinematic" cast, the "cinematic" look, a letterboxed picture inside a vertical video, captions ----------
// Cast: "castStyle": "cinematic" (or a character's "style": "cinematic"; every character in a "look": "cinematic" world by default)
// keeps the 46b skeleton (so every verb, gait, prop and the face system work) but replaces its meshes with a ~7.6-heads-tall
// figure: lofted torso/limbs with smooth normals, knees and elbows skinned on the CPU (two bones per vertex, blended around the
// joint), finger hands (the duo hand poses), a sculpted head with nose and ears, hair shells with a real hairline, and clothing
// painted into small canvas textures (lapels, shirt and tie, zips, quilting, plackets, stripes). Original designs only.
// Look: "cinematic" = the retro family tuned for an early-2000s game cutscene (soft 480p-ish picture, muted grade, fog, soft
// shadows, faint grain, optional vertex jitter). Picture: "letterbox": "6:5" | "16:9" | "4:5" | {"aspect","y"} puts the 3D into
// a centred band of a vertical video (46e draws the bars). Captions: "captionLook": "cutscene" (clean white sans, soft shadow)
// or "cutscene-serif" (white serif italic). Every number is clamped; spec text only ever reaches the page through textContent.

// ---------------- look ----------------
if (typeof S3_LOOK_PRESETS === 'object') {
  S3_LOOK_PRESETS.cinematic = { family: 'retro', pixel: 1.9, jitter: 0, affine: 0, levels: 128, dither: .08, sat: .8, gamma: .96, lift: .035, grade: [1.01, 1, .97], tex: .3,
    texFilter: 'linear', fog: .8, shadow: 2048, blob: .4, soft: .5, smooth: true, grain: .012, ambient: .95, scanlines: false, scanAlpha: .08, cine: 1 };
  Object.assign(S3_LOOK_ALIAS, { cinematic: 'cinematic', cine: 'cinematic', film: 'cinematic', metme: 'cinematic', cutscenehd: 'cinematic', gamecutscene: 'cinematic', cutscene2: 'cinematic' });
}

// ---------------- letterbox: the picture as a band inside the frame ----------------
// pure: aspect a (w/h), canvas W×H, optional centre y (fraction of H) → rect; vertical canvases only (landscape uses 46e "frame")
function s3CutFrameRect(a, w0, h0, cy) {
  a = clamp(+a || 1.2, .5, 2.5);
  let w = w0, hh = Math.round(w0 / a); if (hh > h0) { hh = h0; w = Math.round(h0 * a); }
  const c = cy == null || !Number.isFinite(+cy) ? .5 : clamp(+cy, .2, .8);
  const y = clamp(Math.round(h0 * c - hh / 2), 0, h0 - hh);
  return { a: w / hh, x: Math.round((w0 - w) / 2), y, w, h: hh };
}
function s3CutAspect(x) {
  if (x === true) return 1.2;
  if (typeof x === 'number') return clamp(x, .5, 2.5);
  const m = String(x ?? '').match(/^\s*(\d{1,2}(?:\.\d+)?)\s*[:x/]\s*(\d{1,2}(?:\.\d+)?)\s*$/);
  if (m) return +m[1] / Math.max(.01, +m[2]);
  const k = s3n(x); return { wide: 16 / 9, cinema: 16 / 9, tv: 4 / 3, classic: 4 / 3, tall: .8, portrait: .8, square: 1, cutscene: 1.2, metme: 1.2 }[k] || 0;
}
// 46e hook: s3LookFrameOf asks this first; null = no letterbox (then "frame" works as before)
function s3CutFrame(v) {
  const lb = v && v.letterbox != null ? v.letterbox : SPEC.letterbox;
  if (lb == null || lb === false || !VERT) return null;
  const o = typeof lb === 'object' && !Array.isArray(lb) ? lb : { aspect: lb };
  const a = s3CutAspect(o.aspect ?? true); if (!a) return null;
  const r = s3CutFrameRect(a, W, H, o.y);
  return { ...r, title: o.title, sub: o.sub, color: o.color };
}

// ---------------- captions ----------------
(function s3CutCaps() {
  const k = s3n(SPEC.captionLook || ''); if (!/^cutscene/.test(k) || typeof stage === 'undefined' || !stage) return;
  stage.classList.add('cut-caps'); if (/serif/.test(k)) stage.classList.add('cut-serif');
  const st = document.createElement('style');
  st.textContent = `.cut-caps .captions .cap-in{font:700 calc(var(--u)*60)/1.16 'Helvetica Neue','Avenir Next',Arial,sans-serif;color:#fff;-webkit-text-stroke:0;letter-spacing:.01em;text-transform:none;
text-shadow:0 0 calc(var(--u)*5) rgba(0,0,0,.85),0 calc(var(--u)*3) calc(var(--u)*6) rgba(0,0,0,.7);max-width:86%;background:none}
.cut-caps .captions.cap-word .cap-in{font-size:calc(var(--u)*72)}
.cut-caps .captions .cw,.cut-caps .captions .cw.now{color:#fff}
.cut-serif .captions .cap-in{font:italic 500 calc(var(--u)*56)/1.2 Georgia,'Times New Roman',serif;letter-spacing:0}`;
  document.head.appendChild(st);
})();

// ---------------- cast: geometry helpers ----------------
// loft: rings bottom→top [y, rx, rz, cz, cx, p] (p = superellipse power, 2 = ellipse); u = 0.5 at the front (+z), seam at the back
function s3CutLoft(T3, rings, n, o = {}) {
  const pos = [], uv = [], idx = [], m = rings.length, L = [0];
  for (let i = 1; i < m; i++) L[i] = L[i - 1] + Math.hypot(rings[i][0] - rings[i - 1][0], (rings[i][1] - rings[i - 1][1]) * .7, (rings[i][2] - rings[i - 1][2]) * .7) + 1e-6;
  for (let i = 0; i < m; i++) {
    const [y, rx, rz, cz = 0, cx = 0, pe = 2] = rings[i];
    for (let j = 0; j <= n; j++) {
      const u = j / n, th = (u - .5) * TAU, s = Math.sin(th), c = Math.cos(th), e = 2 / pe;
      pos.push(cx + rx * Math.sign(s) * Math.abs(s) ** e, y, cz + rz * Math.sign(c) * Math.abs(c) ** e); uv.push(u, L[i] / L[m - 1]);
    }
  }
  for (let i = 0; i < m - 1; i++) for (let j = 0; j < n; j++) { const a = i * (n + 1) + j, b = a + 1, c = a + n + 1, d = c + 1; idx.push(a, b, c, b, d, c); }
  const cap = (i, up) => { const [y, , , cz = 0, cx = 0] = rings[i], ci = pos.length / 3; pos.push(cx, y, cz); uv.push(.5, up ? 1 : 0); for (let j = 0; j < n; j++) { const a = i * (n + 1) + j; if (up) idx.push(ci, a, a + 1); else idx.push(ci, a + 1, a); } };
  if (o.capBot) cap(0, false); if (o.capTop) cap(m - 1, true);
  const g = new T3.BufferGeometry();
  g.setAttribute('position', new T3.Float32BufferAttribute(pos, 3)); g.setAttribute('uv', new T3.Float32BufferAttribute(uv, 2)); g.setIndex(idx);
  g.computeVertexNormals();
  const nm = g.attributes.normal;   // weld the seam normals
  for (let i = 0; i < m; i++) { const a = i * (n + 1), b = a + n; const x = nm.getX(a) + nm.getX(b), y = nm.getY(a) + nm.getY(b), z = nm.getZ(a) + nm.getZ(b), l = Math.hypot(x, y, z) || 1; nm.setXYZ(a, x / l, y / l, z / l); nm.setXYZ(b, x / l, y / l, z / l); }
  g.computeBoundingSphere(); return g;
}
// CPU two-bone skinning: a mesh in the parent joint's space; vertices blend toward the child joint's transform by weight
function s3CutSkin(T3, mesh, child, wFn) {
  const g = mesh.geometry, pa = g.attributes.position, na = g.attributes.normal, n = pa.count;
  const P0 = pa.array.slice(), N0 = na.array.slice(), Wt = new Float32Array(n);
  for (let i = 0; i < n; i++) Wt[i] = clamp(wFn(P0[i * 3], P0[i * 3 + 1], P0[i * 3 + 2]));
  child.updateMatrix(); mesh.frustumCulled = false;
  return { mesh, child, P0, N0, Wt, inv: child.matrix.clone().invert(), S: new T3.Matrix4(), key: '' };
}
function s3CutSkinUpdate(sk) {
  sk.child.updateMatrix(); sk.S.multiplyMatrices(sk.child.matrix, sk.inv);
  const e = sk.S.elements, key = e.map(v => v.toFixed(5)).join(','); if (key === sk.key) return; sk.key = key;
  const pa = sk.mesh.geometry.attributes.position, na = sk.mesh.geometry.attributes.normal, P = pa.array, N = na.array, P0 = sk.P0, N0 = sk.N0, Wt = sk.Wt;
  for (let i = 0; i < Wt.length; i++) {
    const w = Wt[i], j = i * 3; if (w <= 0) continue;
    const x = P0[j], y = P0[j + 1], z = P0[j + 2], nx = N0[j], ny = N0[j + 1], nz = N0[j + 2];
    const X = e[0] * x + e[4] * y + e[8] * z + e[12], Y = e[1] * x + e[5] * y + e[9] * z + e[13], Z = e[2] * x + e[6] * y + e[10] * z + e[14];
    const NX = e[0] * nx + e[4] * ny + e[8] * nz, NY = e[1] * nx + e[5] * ny + e[9] * nz, NZ = e[2] * nx + e[6] * ny + e[10] * nz;
    P[j] = x + (X - x) * w; P[j + 1] = y + (Y - y) * w; P[j + 2] = z + (Z - z) * w;
    let a = nx + (NX - nx) * w, b = ny + (NY - ny) * w, c = nz + (NZ - nz) * w; const l = Math.hypot(a, b, c) || 1; N[j] = a / l; N[j + 1] = b / l; N[j + 2] = c / l;
  }
  pa.needsUpdate = true; na.needsUpdate = true;
}
// head: a sphere sculpted into a skull, cheekbones, a narrower jaw and a chin (shared by hair so shells follow the skull)
function s3CutHeadDeform(x, y, z) {
  if (y < 0) { const k = Math.min(1, -y / .5); x *= 1 - .3 * k * k; if (z < 0) z *= 1 - .25 * k; else z *= 1 - .06 * k; if (y < -.36 && z > 0) z += .035 * (-y - .36) / .14; }
  if (z > .2 && Math.abs(y) < .3) z -= .035 * (z - .2) / .3;   // flatter face
  if (z < 0 && y > -.15) z *= 1.06;                             // fuller back of the skull
  if (z > .25 && y > .02 && y < .14 && Math.abs(x) > .07 && Math.abs(x) < .3) z -= .012;   // eye sockets
  if (z > .2 && y > .12 && y < .2) z += .008;                   // brow
  return [x, y, z];
}
function s3CutHeadGeo(T3) {
  return s3CastSmoothGeo(T3, 'cuthead', () => {
    const g = new T3.SphereGeometry(.5, 26, 20), p = g.attributes.position;
    for (let i = 0; i < p.count; i++) { const [x, y, z] = s3CutHeadDeform(p.getX(i), p.getY(i), p.getZ(i)); p.setXYZ(i, x, y, z); }
    return g;
  });
}
// hair shell over the skull, cut at a hairline (front/side/back polar angles), optional hang (long hair), volume and noise
function s3CutHairGeo(T3, o) {
  const nA = 28, nS = o.hang ? 16 : 11, pos = [], uv = [], idx = [], r = rng(o.seed || 7);
  const thMax = c => (c > 0 ? lerp(o.ts, o.tf, c ** 1.4) : lerp(o.ts, o.tb, (-c) ** .9)) - (o.temple ?? .12) * Math.exp(-(((c - .55) / .16) ** 2));
  for (let i = 0; i <= nS; i++) for (let j = 0; j <= nA; j++) {
    const u = j / nA, ph = (u - .5) * TAU, c = Math.cos(ph), s = i / nS, tm = thMax(c), tEdge = Math.min(tm, o.hang ? 1.95 : tm);
    let th = s * tm, x, y, z;
    const edge = sst((1 - s) / .28), k = 1 + ((o.k || 1.07) - 1) * (.35 + .65 * edge) + (o.vol || 0) * Math.max(0, Math.cos(th * 1.3)) * (c > -.2 ? 1 : .6) + (o.lift || 0) * Math.max(0, c) * Math.max(0, Math.cos(th * 1.8)) + (o.noise ? (r() - .5) * o.noise : 0);
    const t2 = Math.min(th, tEdge);
    [x, y, z] = s3CutHeadDeform(Math.sin(t2) * Math.sin(ph) * .5, Math.cos(t2) * .5, Math.sin(t2) * c * .5);
    x *= k; y = y * (1 + (k - 1) * .8); z *= k;
    if (th > tEdge) { y -= (th - tEdge) * 1.3; x *= 1 + (th - tEdge) * .08; z = z * (1 + (th - tEdge) * .05) - (c > 0 ? (th - tEdge) * .02 : 0); }
    if (i === nS) { x *= .96; z *= .96; }   // tuck the edge in
    pos.push(x, y, z); uv.push(u, 1 - s);
  }
  for (let i = 0; i < nS; i++) for (let j = 0; j < nA; j++) { const a = i * (nA + 1) + j, b = a + 1, c = a + nA + 1, d = c + 1; idx.push(a, c, b, b, c, d); }
  const g = new T3.BufferGeometry(); g.setAttribute('position', new T3.Float32BufferAttribute(pos, 3)); g.setAttribute('uv', new T3.Float32BufferAttribute(uv, 2)); g.setIndex(idx); g.computeVertexNormals(); g.computeBoundingSphere();
  return g;
}

// ---------------- cast: canvas textures (small, nearest-filtered, deterministic) ----------------
function s3CutCanvasTex(T3, key, w, h, draw) {
  const C = S3.cutTex || (S3.cutTex = new Map()); if (C.has(key)) return C.get(key);
  const cv = document.createElement('canvas'); cv.width = w; cv.height = h; const g = cv.getContext('2d');
  draw(g, w, h);
  const t = new T3.CanvasTexture(cv); t.colorSpace = T3.SRGBColorSpace; t.magFilter = T3.NearestFilter; t.minFilter = 1008; t.generateMipmaps = true; t.anisotropy = 2;
  C.set(key, t); return t;
}
function s3CutNoise(g, w, h, amt, seed) {
  const d = g.getImageData(0, 0, w, h), a = d.data, r = rng(seed);
  for (let i = 0; i < a.length; i += 4) { const k = 1 + (r() - .5) * amt; a[i] = clamp(a[i] * k, 0, 255); a[i + 1] = clamp(a[i + 1] * k, 0, 255); a[i + 2] = clamp(a[i + 2] * k, 0, 255); }
  g.putImageData(d, 0, 0);
}
function s3CutMat(T3, map, hex) {
  const m = new T3.MeshLambertMaterial({ color: new T3.Color(map ? '#ffffff' : hex), map: map || null });
  m.userData.hex = map ? '#ffffff' : String(hex); m.userData.rxTex = 'none'; return m;
}
// wardrobe: original designs, no logos or marks
const S3_CUT_OUTFIT = {
  suit: { top: ['#262a33', '#2f3440', '#3a3631', '#22252c', '#3b4150'], shirt: ['#eef0f2', '#dfe8f2'], tie: ['#7a2633', '#2a3d66', '#4a4f58', '#5a4a2a'], bottom: 'top', shoes: '#1b1716', lapel: 1, bulk: .014, hip: 1 },
  blazer: { top: ['#2e3a55', '#3f3a33', '#4a4f5a'], shirt: ['#eef0f2', '#dfe8f2'], open: 1, bottom: ['#c8b892', '#2f3440', '#8a8a82'], shoes: '#3a2a22', lapel: 1, bulk: .012, hip: 1 },
  quarterzip: { top: ['#2c3442', '#4a5566', '#6b6f63', '#3d4a3f', '#7b8796', '#1f2430'], zip: .3, collar: 'up', bottom: ['#c8b892', '#2f3a4d', '#8a8a82'], shoes: '#5a4030', bulk: .01, belt: 0 },
  vest: { top: ['#1f2430', '#2c3442', '#4a5566'], arms: ['#dfe8f2', '#eef0f2', '#c9d6e6'], zip: 1, collar: 'shirt', bottom: ['#c8b892', '#2f3a4d'], shoes: '#5a4030', bulk: .012 },
  track: { top: ['#1f3f8a', '#7a1f2a', '#1f1f24', '#2f5a46', '#4a2f6a'], stripes: '#f2f2ee', zip: 1, collar: 'up', bottom: 'top', shoes: '#f0efe8', bulk: .012 },
  ski: { top: ['#c0392b', '#2a6fb0', '#e0a020', '#2f2f36', '#1f7a6a'], quilt: 1, zip: 1, collar: 'high', bottom: ['#24262c', '#3a3f4a', '#2f3a4d'], shoes: '#2a2a30', bulk: .034, legBulk: .02, boots: 1, gloves: '#1f1f24' },
  polo: { top: ['#f2f0ea', '#2a4a7a', '#9cc0d8', '#d9e0c8', '#e9c9c9', '#1f2a3a'], collar: 'polo', placket: 1, sleeves: 'short', bottom: ['#c8b892', '#e8e4d8', '#2f3a4d'], shoes: '#f0efe8', bulk: .004, belt: 1 },
  oxford: { top: ['#dfe8f2', '#f2f0ea', '#c9d6e6'], collar: 'shirt', placket: 1, bottom: ['#c8b892', '#2f3a4d', '#4a4f58'], shoes: '#5a4030', bulk: .003, belt: 1 },
  sweater: { top: ['#4a5a7a', '#6a3a3a', '#5a6a4a', '#8a7a5a', '#3a4a5a'], collar: 'shirt', shirt: ['#eef0f2', '#dfe8f2'], rib: 1, bottom: ['#c8b892', '#2f3a4d'], shoes: '#3a2a22', bulk: .01 },
  hoodie: { top: ['#5a5f66', '#2f3440', '#7a2f3a', '#3f5a4a', '#c9c3b6'], hood: 1, pocket: 1, rib: 1, bottom: ['#2f3a4d', '#3a3a40'], shoes: '#f0efe8', bulk: .016 },
  tee: { top: ['#f2f0ea', '#2f3440', '#7a8a9a', '#a85a4a', '#4a6a5a'], sleeves: 'short', collar: 'crew', bottom: ['#3b4a6e', '#2f3a4d', '#4a4038'], jeans: 1, shoes: '#f0efe8', bulk: .004 },
  dress: { top: ['#2f3440', '#6a3a4a', '#3a5a6a'], skirt: 1, collar: 'crew', bottom: 'top', shoes: '#1b1716', bulk: .004 },
};
const S3_CUT_OUTFIT_ALIAS = { business: 'suit', formal: 'suit', suitandtie: 'suit', jacket: 'blazer', sportcoat: 'blazer', qz: 'quarterzip', halfzip: 'quarterzip', quarter: 'quarterzip', zip: 'quarterzip',
  fleece: 'vest', financevest: 'vest', puffervest: 'vest', tracksuit: 'track', trackjacket: 'track', windbreaker: 'track', skijacket: 'ski', skigear: 'ski', parka: 'ski', puffer: 'ski', snow: 'ski',
  golf: 'polo', poloshirt: 'polo', shirt: 'oxford', buttondown: 'oxford', dressshirt: 'oxford', knit: 'sweater', jumper: 'sweater', pullover: 'sweater', sweatshirt: 'hoodie', hood: 'hoodie',
  tshirt: 'tee', casual: 'tee', plain: 'tee', gown: 'dress' };
const s3CutOutfitKey = x => { const k = s3n(x); if (!k) return null; return S3_CUT_OUTFIT[k] ? k : S3_CUT_OUTFIT_ALIAS[k] || (typeof s3CastOutfitKey === 'function' && { finance: 'vest', tracksuit: 'track', casual: 'tee', streetwear: 'tee', gym: 'tee', cardigan: 'sweater', turtleneck: 'sweater', longcoat: 'suit', trench: 'suit', labcoat: 'oxford', tweed: 'blazer' }[s3CastOutfitKey(x)]) || null; };
const S3_CUT_HAIRS = { short: { tf: .96, ts: 1.72, tb: 2.3, k: 1.06, vol: .035, part: 1 }, side: { tf: .96, ts: 1.72, tb: 2.3, k: 1.06, vol: .04, lift: .035, part: 1 },
  slick: { tf: .9, ts: 1.68, tb: 2.25, k: 1.05, vol: .03, lift: .045, comb: 1 }, messy: { tf: 1.0, ts: 1.72, tb: 2.3, k: 1.075, vol: .05, noise: .04 },
  buzz: { tf: .9, ts: 1.7, tb: 2.3, k: 1.022, vol: 0 }, curly: { tf: 1.0, ts: 1.75, tb: 2.32, k: 1.12, vol: .06, noise: .07, curly: 1 },
  long: { tf: .9, ts: 2.5, tb: 2.95, k: 1.07, vol: .03, hang: 1, part: 1, temple: .5 }, bob: { tf: .9, ts: 2.2, tb: 2.3, k: 1.08, vol: .03, hang: 1, part: 1, temple: .45 },
  ponytail: { tf: .85, ts: 1.5, tb: 1.9, k: 1.05, vol: .02, tail: 1 }, bun: { tf: .85, ts: 1.5, tb: 1.9, k: 1.05, vol: .02, bun: 1 }, bald: null };
const S3_CUT_HAIR_ALIAS = { sidepart: 'side', parted: 'side', classic: 'side', slicked: 'slick', slickback: 'slick', swept: 'slick', sweptback: 'slick', textured: 'messy', tousled: 'messy', shaggy: 'messy',
  crew: 'buzz', crewcut: 'buzz', fade: 'buzz', buzzcut: 'buzz', shaved: 'bald', none: 'bald', afro: 'curly', curls: 'curly', spiky: 'messy', pompadour: 'slick', manbun: 'bun', longhair: 'long' };

function s3CutTorsoTex(T3, O, C, key) {
  return s3CutCanvasTex(T3, 'tor|' + key, 128, 128, (g, w, h) => {
    const X = u => u * w, Y = v => (1 - v) * h;
    g.fillStyle = C.top; g.fillRect(0, 0, w, h);
    if (O.rib) { g.fillStyle = s3dark(C.top, .12); g.fillRect(0, Y(.07), w, Y(0) - Y(.07)); }
    if (O.quilt) { g.strokeStyle = s3dark(C.top, .2); g.lineWidth = 1.5; for (let v = .1; v < .9; v += .11) { g.beginPath(); g.moveTo(0, Y(v)); g.lineTo(w, Y(v)); g.stroke(); } }
    if (O.lapel) {   // jacket: shirt V, tie, lapels, buttons, pockets, back seam
      const vb = O.open ? .18 : .5;
      g.fillStyle = C.shirt; g.beginPath(); g.moveTo(X(.43), Y(1)); g.lineTo(X(.57), Y(1)); g.lineTo(X(.5), Y(vb)); g.closePath(); g.fill();
      if (C.tie && !O.open) { g.fillStyle = C.tie; g.fillRect(X(.49), Y(.93), X(.02) + 1, Y(.5) - Y(.93)); g.fillStyle = s3dark(C.tie, .15); g.fillRect(X(.487), Y(.95), X(.026) + 1, 3); }
      g.strokeStyle = s3dark(C.top, .38); g.lineWidth = 2.2;
      [-1, 1].forEach(sd => { g.beginPath(); g.moveTo(X(.5 + sd * .07), Y(1)); g.lineTo(X(.5 + sd * .115), Y(.72)); g.lineTo(X(.5 + sd * .04), Y(vb + .02)); g.stroke(); });
      g.fillStyle = s3dark(C.top, .1); [-1, 1].forEach(sd => { g.beginPath(); g.moveTo(X(.5 + sd * .07), Y(1)); g.lineTo(X(.5 + sd * .115), Y(.72)); g.lineTo(X(.5 + sd * .04), Y(vb + .02)); g.lineTo(X(.5), Y(vb)); g.closePath(); g.fill(); });
      g.fillStyle = '#16161a'; if (!O.open) [.38, .26].forEach(v => g.fillRect(X(.5) - 1.5, Y(v) - 1.5, 3, 3));
      g.fillStyle = s3dark(C.top, .3); [-1, 1].forEach(sd => g.fillRect(X(.5 + sd * .14) - 6, Y(.17), 12, 1.5)); g.fillRect(X(.5 - .13) - 4, Y(.66), 8, 1.2);
      g.fillStyle = s3dark(C.top, .22); g.fillRect(0, 0, 1, h); g.fillRect(w - 1, 0, 1, h);
    }
    if (O.zip) { const v0 = O.zip === 1 ? 0 : 1 - O.zip; g.fillStyle = s3dark(C.top, .3); g.fillRect(X(.5) - 1.5, Y(1), 3, Y(v0) - Y(1)); g.fillStyle = '#a8acb4'; g.fillRect(X(.5) - .5, Y(1), 1, Y(v0) - Y(1)); g.fillRect(X(.5) - 1.5, Y(v0 + .03), 3, 4); }
    if (O.stripes) { g.fillStyle = O.stripes; g.fillRect(X(.44), Y(1), 1.5, Y(0) - Y(1)); g.fillRect(X(.56), Y(1), 1.5, Y(0) - Y(1)); }
    if (O.placket) { g.fillStyle = s3dark(C.top, .08); g.fillRect(X(.5) - 3, Y(1), 6, Y(O.collar === 'polo' ? .78 : 0) - Y(1)); g.fillStyle = '#f4f2ee'; (O.collar === 'polo' ? [.88, .82] : [.9, .74, .58, .42, .26, .1]).forEach(v => g.fillRect(X(.5) - 1, Y(v) - 1, 2, 2)); }
    if (O.pocket) { g.fillStyle = s3dark(C.top, .1); g.fillRect(X(.38), Y(.36), X(.24), Y(.08) - Y(.36)); }
    if (O.hood) { g.fillStyle = s3dark(C.top, .18); g.fillRect(0, Y(1), w, Y(.93) - Y(1)); g.fillStyle = '#f4f1ea'; [-1, 1].forEach(sd => g.fillRect(X(.5 + sd * .03) - 1, Y(.95), 2, Y(.72) - Y(.95))); }
    if (O.vest !== undefined || C.arms) { g.fillStyle = C.arms || C.shirt; if (C.arms) { g.fillRect(X(.44), Y(1), X(.12), Y(.95) - Y(1)); } }
    if (O.collar === 'shirt' || O.collar === 'polo') { const cc = O.collar === 'polo' ? s3mix(C.top, '#ffffff', .15) : C.shirt || C.arms || '#eef0f2'; g.fillStyle = cc; [-1, 1].forEach(sd => { g.beginPath(); g.moveTo(X(.5), Y(.9)); g.lineTo(X(.5 + sd * .1), Y(.985)); g.lineTo(X(.5 + sd * .13), Y(.88)); g.closePath(); g.fill(); }); g.fillRect(0, Y(1), w, Y(.975) - Y(1)); }
    if (O.collar === 'up' || O.collar === 'high') { g.fillStyle = s3dark(C.top, .12); g.fillRect(0, Y(1), w, Y(O.collar === 'high' ? .9 : .94) - Y(1)); }
    if (O.collar === 'crew') { g.fillStyle = s3dark(C.top, .15); g.fillRect(0, Y(1), w, 3); }
    if (O.bottomBelt) { g.fillStyle = '#2a2220'; g.fillRect(0, Y(.05), w, 4); }
    g.fillStyle = 'rgba(0,0,0,.12)'; g.fillRect(0, Y(.03), w, Y(0) - Y(.03));
    // painted folds: pulls from the armpits toward the waist, creases where the top gathers at the waist, side seam shade
    { const fr = rng(s3hash(key + 'tf')); g.lineWidth = 1.4;
      [.27, .73].forEach(u0 => { for (let i = 0; i < 4; i++) { g.strokeStyle = `rgba(0,0,0,${.1 + fr() * .08})`; g.beginPath(); g.moveTo(X(u0 + (u0 < .5 ? -1 : 1) * .02), Y(.74 - i * .03)); g.quadraticCurveTo(X(u0 + (u0 < .5 ? 1 : -1) * .06), Y(.55 - i * .05), X(u0 + (u0 < .5 ? 1 : -1) * (.1 + fr() * .06)), Y(.32 - i * .04)); g.stroke(); } });
      for (let i = 0; i < 6; i++) { const v = .1 + fr() * .12, u = .2 + fr() * .6; g.strokeStyle = 'rgba(0,0,0,.13)'; g.beginPath(); g.moveTo(X(u - .08), Y(v)); g.quadraticCurveTo(X(u), Y(v + .03), X(u + .08), Y(v - .01)); g.stroke(); }
      [0, .5, 1].forEach(u => { const sg = g.createLinearGradient(X(u - .07), 0, X(u + .07), 0); sg.addColorStop(0, 'rgba(0,0,0,0)'); sg.addColorStop(.5, 'rgba(0,0,0,.16)'); sg.addColorStop(1, 'rgba(0,0,0,0)'); if (u === .5) return; g.fillStyle = sg; g.fillRect(X(u - .07), 0, X(.14), h); });
      const vg = g.createLinearGradient(0, Y(.85), 0, Y(0)); vg.addColorStop(0, 'rgba(255,255,255,.07)'); vg.addColorStop(.6, 'rgba(0,0,0,0)'); vg.addColorStop(1, 'rgba(0,0,0,.2)'); g.fillStyle = vg; g.fillRect(0, Y(.85), w, Y(0) - Y(.85));
      g.strokeStyle = 'rgba(0,0,0,.3)'; g.lineWidth = 1.2; [.25, .75].forEach(u => { g.beginPath(); g.moveTo(X(u), Y(.86)); g.quadraticCurveTo(X(u + (u < .5 ? .03 : -.03)), Y(.95), X(u + (u < .5 ? .1 : -.1)), Y(1)); g.stroke(); });
      g.strokeStyle = 'rgba(255,255,255,.18)'; g.setLineDash([2, 2]); g.beginPath(); g.moveTo(0, Y(.055)); g.lineTo(w, Y(.055)); g.stroke(); g.setLineDash([]); }
    s3CutNoise(g, w, h, .07, s3hash(key));
  });
}
function s3CutArmTex(T3, O, C, key, sd) {
  return s3CutCanvasTex(T3, 'arm|' + key + sd, 64, 128, (g, w, h) => {
    const X = u => u * w, Y = v => (1 - v) * h, sleeve = C.arms || C.top;
    g.setTransform(1, 0, 0, -1, 0, h);   // the arm loft runs shoulder (v 0) → wrist (v 1): draw with v measured from the wrist
    g.fillStyle = sleeve; g.fillRect(0, 0, w, h);
    if (O.sleeves === 'short') { g.fillStyle = C.skin; g.fillRect(0, Y(.66), w, h); g.fillStyle = s3dark(sleeve, .12); g.fillRect(0, Y(.68), w, 3); }
    else {
      if (O.lapel) { g.fillStyle = C.shirt; g.fillRect(0, Y(.05), w, Y(0) - Y(.05)); g.fillStyle = s3dark(sleeve, .3); g.fillRect(0, Y(.07), w, 1.5); [.48, .52].forEach(u => g.fillRect(X(u), Y(.1), 2, 2)); }
      else if (O.rib || O.quilt || O.zip) { g.fillStyle = s3dark(sleeve, .15); g.fillRect(0, Y(.05), w, Y(0) - Y(.05)); }
      else { g.fillStyle = s3dark(sleeve, .06); g.fillRect(0, Y(.05), w, 1.2); }
      if (O.quilt) { g.strokeStyle = s3dark(sleeve, .2); g.lineWidth = 1.2; for (let v = .15; v < .95; v += .12) { g.beginPath(); g.moveTo(0, Y(v)); g.lineTo(w, Y(v)); g.stroke(); } }
      if (O.stripes) { g.fillStyle = O.stripes; const u0 = sd > 0 ? .75 : .25; [-.035, .035].forEach(du => g.fillRect(X(u0 + du) - 1, 0, 2.5, h)); }
      // painted folds: crease fans at the inner elbow, bunching above the cuff, a soft seam shade under the arm
      const fr = rng(s3hash(key + 'f' + sd)); g.lineWidth = 1.3;
      for (let i = 0; i < 7; i++) { const v = .42 + fr() * .2, u = .38 + fr() * .24; g.strokeStyle = `rgba(0,0,0,${.12 + fr() * .1})`; g.beginPath(); g.moveTo(X(u - .12), Y(v + .03)); g.quadraticCurveTo(X(u), Y(v - .02), X(u + .12), Y(v + .03 + (fr() - .5) * .04)); g.stroke(); g.strokeStyle = 'rgba(255,255,255,.06)'; g.beginPath(); g.moveTo(X(u - .1), Y(v + .05)); g.lineTo(X(u + .1), Y(v + .05)); g.stroke(); }
      for (let i = 0; i < 4; i++) { const v = .08 + i * .03 + fr() * .02; g.strokeStyle = 'rgba(0,0,0,.14)'; g.beginPath(); g.moveTo(X(fr() * .3), Y(v)); g.lineTo(X(.5 + fr() * .5), Y(v + (fr() - .5) * .03)); g.stroke(); }
      const sg = g.createLinearGradient(X(0), 0, X(.25), 0); sg.addColorStop(0, 'rgba(0,0,0,.18)'); sg.addColorStop(1, 'rgba(0,0,0,0)'); g.fillStyle = sg; g.fillRect(0, 0, X(.25), h);
      const sg2 = g.createLinearGradient(X(1), 0, X(.75), 0); sg2.addColorStop(0, 'rgba(0,0,0,.18)'); sg2.addColorStop(1, 'rgba(0,0,0,0)'); g.fillStyle = sg2; g.fillRect(X(.75), 0, X(.25), h);
    }
    s3CutNoise(g, w, h, .07, s3hash(key + 'a' + sd));
  });
}
function s3CutLegTex(T3, O, C, key) {
  return s3CutCanvasTex(T3, 'leg|' + key, 64, 128, (g, w, h) => {
    const X = u => u * w, Y = v => (1 - v) * h;
    g.setTransform(1, 0, 0, -1, 0, h);   // the leg loft runs hip (v 0) → ankle (v 1): draw with v measured from the ankle
    g.fillStyle = C.bottom; g.fillRect(0, 0, w, h);
    if (O.skirt) { g.fillStyle = C.skin; g.fillRect(0, Y(.55), w, h); }
    if (O.shorts) { g.fillStyle = C.skin; g.fillRect(0, Y(.62), w, h); g.fillStyle = s3dark(C.bottom, .15); g.fillRect(0, Y(.64), w, 2); }
    if (O.jeans) { g.strokeStyle = s3mix(C.bottom, '#d8b070', .4); g.lineWidth = 1; [.25, .75].forEach(u => { g.beginPath(); g.moveTo(X(u), 0); g.lineTo(X(u), h); g.stroke(); }); }
    else if (!O.quilt && !O.skirt) { g.fillStyle = s3dark(C.bottom, .1); g.fillRect(X(.5) - .5, 0, 1, Y(.04)); g.fillStyle = s3mix(C.bottom, '#ffffff', .14); g.fillRect(X(.5) + .5, 0, 1, Y(.04)); g.fillStyle = s3dark(C.bottom, .12); [0, 1].forEach(i => g.fillRect(X(i ? .97 : 0), 0, X(.03), h)); }
    if (O.quilt || O.legBulk) { g.fillStyle = s3dark(C.bottom, .2); g.fillRect(0, Y(.55), w, 1.5); }
    g.fillStyle = s3dark(C.bottom, .18); g.fillRect(0, Y(.03), w, Y(0) - Y(.03));
    s3CutNoise(g, w, h, .06, s3hash(key + 'l'));
  });
}
function s3CutPelvisTex(T3, O, C, key) {
  return s3CutCanvasTex(T3, 'pel|' + key, 64, 64, (g, w, h) => {
    g.fillStyle = C.bottom; g.fillRect(0, 0, w, h);
    if (O.belt !== 0 && !O.hip && !O.ski && !O.skirt) { g.fillStyle = '#2a2220'; g.fillRect(0, 2, w, 6); g.fillStyle = '#b8b0a0'; g.fillRect(w / 2 - 3, 2, 6, 6); }
    g.fillStyle = s3dark(C.bottom, .12); g.fillRect(w / 2 - .5, 10, 1, h);
    s3CutNoise(g, w, h, .06, s3hash(key + 'p'));
  });
}
function s3CutHairTex(T3, hairC, st, key) {
  return s3CutCanvasTex(T3, 'hair|' + key, 64, 64, (g, w, h) => {
    const r = rng(s3hash(key));
    g.fillStyle = hairC; g.fillRect(0, 0, w, h);
    for (let i = 0; i < 260; i++) { const x = r() * w, y = r() * h, l = 4 + r() * (st.curly ? 4 : 14); g.strokeStyle = r() < .5 ? s3dark(hairC, .12 + r() * .12) : s3mix(hairC, '#ffffff', .04 + r() * .06); g.lineWidth = st.curly ? 1.6 : .9; g.beginPath(); g.moveTo(x, y); if (st.curly) g.arc(x, y, 1.5 + r() * 2, 0, TAU); else g.lineTo(x + (r() - .5) * (st.comb ? 1 : 3), y + l); g.stroke(); }
    if (st.part) { g.fillStyle = s3dark(hairC, .45); g.fillRect(Math.round(w * .62), 0, 1, h * .45); }
    // darker towards the hairline edge
    const gr = g.createLinearGradient(0, h * .7, 0, h); gr.addColorStop(0, 'rgba(0,0,0,0)'); gr.addColorStop(1, 'rgba(0,0,0,.18)'); g.fillStyle = gr; g.fillRect(0, 0, w, h);
  });
}
// head skin, painted in face coordinates (nx, ny: the unit head, ±.5; front of the sphere at u .5): tone variation, socket and
// brow shade, nose sides and nostrils, nasolabial folds, cheek warmth, shade under the lip and chin, stubble or beard
function s3CutSkinTex(T3, skin, o, key) {
  return s3CutCanvasTex(T3, 'skin2|' + key, 256, 128, (g, w, h) => {
    const r = rng(s3hash(key + 'sk'));
    g.fillStyle = skin; g.fillRect(0, 0, w, h);
    const P = (nx, ny) => { const nz = Math.sqrt(Math.max(1e-4, .25 - nx * nx - ny * ny)); return [(.5 + Math.atan2(nx, nz) / TAU) * w, Math.acos(clamp(2 * ny, -1, 1)) / Math.PI * h]; };
    const K = w / (2 * Math.PI * .5);   // px per head unit at the front
    const blob = (nx, ny, rx, ry, rgb, a, both) => { (both ? [1, -1] : [1]).forEach(sd => { const [x, y] = P(nx * sd, ny), R0 = rx * K; const gr = g.createRadialGradient(x, y, 0, x, y, R0); gr.addColorStop(0, `rgba(${rgb},${a})`); gr.addColorStop(1, `rgba(${rgb},0)`); g.save(); g.translate(x, y); g.scale(1, ry / rx); g.translate(-x, -y); g.fillStyle = gr; g.fillRect(x - R0, y - R0 * rx / ry, 2 * R0, 2 * R0 * rx / ry); g.restore(); }); };
    // low-frequency tone variation (blotches a little warmer / cooler)
    for (let i = 0; i < 26; i++) blob((r() - .5) * .9, (r() - .5) * .9, .06 + r() * .1, .05 + r() * .08, r() < .5 ? '150,70,60' : '60,50,40', .05 + r() * .04);
    blob(.25, -.1, .1, .07, '200,90,80', .16, 1);    // cheek warmth
    blob(0, -.12, .05, .03, '190,85,75', .12);       // nose tip
    blob(.2, .05, .1, .05, '45,25,20', .2, 1);       // socket shade under the brow
    blob(.2, .085, .07, .02, '40,22,18', .16, 1);    // lid crease
    blob(.05, -.05, .025, .09, '50,30,25', .14, 1);  // nose sides
    blob(.025, -.155, .02, .012, '20,10,8', .55, 1); // nostrils
    blob(0, -.34, .1, .03, '40,22,18', .2);          // under the lower lip
    blob(0, -.2, .05, .02, '60,30,25', .1);          // philtrum
    blob(.4, -.2, .12, .2, '40,25,20', .12, 1);      // jaw sides
    blob(.44, -.04, .05, .07, '60,30,25', .14, 1);   // ear root
    blob(.5, 0, .22, .5, '45,28,22', .2, 1);         // painted turn of the head at the sides
    // nasolabial folds
    g.strokeStyle = 'rgba(50,28,22,.22)'; g.lineWidth = 1.4;
    [1, -1].forEach(sd => { g.beginPath(); const a = P(sd * .085, -.13), b = P(sd * .14, -.22), c = P(sd * .16, -.29); g.moveTo(...a); g.quadraticCurveTo(...b, ...c); g.stroke(); });
    // under the chin and the hairline darker
    const gr = g.createLinearGradient(0, P(0, -.42)[1], 0, h); gr.addColorStop(0, 'rgba(40,22,18,0)'); gr.addColorStop(1, 'rgba(40,22,18,.35)'); g.fillStyle = gr; g.fillRect(0, P(0, -.42)[1], w, h);
    const gt = g.createLinearGradient(0, 0, 0, P(0, .3)[1]); gt.addColorStop(0, 'rgba(40,25,20,.18)'); gt.addColorStop(1, 'rgba(40,25,20,0)'); g.fillStyle = gt; g.fillRect(0, 0, w, P(0, .3)[1]);
    if (o.stubble) {
      const beard = o.stubble === 'beard', n = beard ? 3200 : 2400;
      for (let i = 0; i < n; i++) {
        const nx = (r() - .5) * .96, ny = -.5 + r() * .5;
        const lip = Math.abs(nx) < .15 && ny > -.31 && ny < -.215, mus = Math.abs(nx) < .14 && ny > -.215 && ny < -.16, burn = Math.abs(nx) > .38 && ny < .02;
        if (!((ny < -.22 && !lip) || mus || burn)) continue;
        if (ny > -.22 && !mus && !burn) continue;
        const [x, y] = P(nx, ny); g.fillStyle = `rgba(28,20,16,${beard ? .55 + r() * .3 : .16 + r() * .14})`; g.fillRect(Math.round(x), Math.round(y), 1, 1);
      }
    }
    s3CutNoise(g, w, h, .05, s3hash(key + 'n'));
  });
}
// ---------------- cast: the face (geometry) ----------------
// skull from 46h's sphere deform plus: brow ridge, eye sockets, cheekbones and the hollow under them, muzzle, lip groove, chin,
// squarer jaw corners. Units: the unit head (±.5); the person scales it by [hw, hh, hd] (baked in, so eyes and lips are round).
const s3CutG = (dx, dy, sx, sy) => Math.exp(-((dx / sx) ** 2 + (dy / sy) ** 2));
function s3CutFaceDeform(x, y, z) {
  const ax = Math.abs(x), G = s3CutG;
  if (y < 0) x *= 1 + .16 * G(0, y + .3, 1, .11) * clamp((z + .05) / .25, 0, 1);   // the jaw widens at the front only (the back stays under the hair)
  const p = s3CutHeadDeform(x, y, z);
  if (z > 0) {
    let d = 0;
    d += .03 * G(ax, y - .125, .27, .035);       // brow ridge
    d -= .055 * G(ax - .225, y - .03, .09, .065); // eye sockets
    d += .03 * G(ax - .265, y + .08, .08, .06);   // cheekbones
    d -= .02 * G(ax - .24, y + .23, .07, .07);    // under them
    d += .02 * G(ax, y + .27, .13, .08);          // muzzle
    d -= .012 * G(ax, y + .37, .1, .022);         // groove under the lip
    d += .028 * G(ax, y + .44, .08, .045);        // chin
    d += .012 * G(ax, y - .03, .04, .06);         // root of the nose
    p[2] += d * sst(z / .3);
  }
  return p;
}
const S3_CUT_FACE = { ey: .03, ex: .225, my: -.27, nt: .06, ntip: -.12, nb: -.155, by: .118 };   // eye / mouth / nose / brow heights (unit head)
function s3CutHeadGeo2(T3, hw, hh, hd) {
  const key = 'sm|cuthead2|' + [hw, hh, hd].map(v => v.toFixed(4)).join('|');
  let g = S3.geos.get(key);
  if (!g) {
    g = new T3.SphereGeometry(.5, 30, 24, -Math.PI / 2);   // seam at the back (under the hair); front at u .5
    const p = g.attributes.position;
    for (let i = 0; i < p.count; i++) { const [x, y, z] = s3CutFaceDeform(p.getX(i), p.getY(i), p.getZ(i)); p.setXYZ(i, x * hw, y * hh, z * hd); }
    g.computeVertexNormals();
    const nm = g.attributes.normal, n = 31;   // weld the seam
    for (let i = 0; i <= 24; i++) { const a = i * n, b = a + 30; const x = nm.getX(a) + nm.getX(b), y = nm.getY(a) + nm.getY(b), z = nm.getZ(a) + nm.getZ(b), l = Math.hypot(x, y, z) || 1; nm.setXYZ(a, x / l, y / l, z / l); nm.setXYZ(b, x / l, y / l, z / l); }
    g.computeBoundingSphere(); S3.geos.set(key, g);
  }
  return g.clone();
}
// builds nose, ears, eyes (eyeball, iris, pupil, lids, lash line), brows and lips on R.head; returns the per-frame updater
function s3CutFace(K, R, o) {
  const T3 = K.T3, hw = o.hw, hh = o.hh, hd = o.hd, F = S3_CUT_FACE, skin = o.skin, r = rng(s3hash('face:' + o.seed)), k = hw / .17;
  const S = (x, y) => { const nx = x / hw, ny = y / hh, tp = ny < 0 ? 1 - .3 * Math.min(1, -ny / .5) ** 2 : 1, ix = nx / tp, nz = Math.sqrt(Math.max(4e-4, .25 - ix * ix - ny * ny)); return s3CutFaceDeform(ix, ny, nz)[2] * hd; };
  const add = (p, geo, mat, pos, cast) => { const m = new T3.Mesh(geo, mat); m.castShadow = !!cast; m.receiveShadow = true; if (pos) m.position.set(...pos); p.add(m); R.parts.push(m); return m; };
  const lam = hex => s3CutMat(T3, null, hex);
  // head (per person: the jaw drops with speech)
  const hg = s3CutHeadGeo2(T3, hw, hh, hd), head = add(R.head, hg, o.mHead, null, true); head.userData.s3skin = 1; head.frustumCulled = false;
  const P0 = hg.attributes.position.array.slice(), JW = new Float32Array(P0.length / 3), my = F.my * hh;
  for (let i = 0; i < JW.length; i++) JW[i] = sst((my - .003 - P0[i * 3 + 1]) / .03) * sst((P0[i * 3 + 2] / hd + .1) / .3);
  // nose: dorsum, tip, wings and nostril planes (flat shaded, nostrils darker)
  {
    const yT = F.nt * hh, yTip = F.ntip * hh, yB = F.nb * hh, L = yT - yTip, pr = .021 * k * (o.nose || 1);
    const V = [[0, yT, .001], [.0072 * k, yT - .3 * L, .0015], null, [0, yTip, pr], [.0075 * k, yTip + .002, pr * .7], null, [.0165 * k, yTip - .002, .0045], null, [0, yB, pr * .42], [.0118 * k, yB + .0012, .0016]].map(v => v && [v[0], v[1], S(v[0], v[1]) + v[2]]);
    const tri = [[0, 3, 1], [1, 3, 4], [1, 4, 6], [4, 9, 6], [3, 8, 4], [4, 8, 9]], pos = [], uv = [], idx = [];
    V.forEach(v => { pos.push(...(v || [0, 0, 0])); }); V.forEach(v => { pos.push(v ? -v[0] : 0, v ? v[1] : 0, v ? v[2] : 0); });
    const R2 = i => V[i][0] === 0 ? i : i + 10;
    tri.forEach(([a, b, c]) => { idx.push(a, b, c, R2(a), R2(c), R2(b)); });
    for (let i = 0; i < pos.length; i += 3) { const nx = pos[i] / hw, ny = pos[i + 1] / hh; uv.push(.5 + Math.atan2(nx, Math.sqrt(Math.max(1e-4, .25 - nx * nx - ny * ny))) / TAU, 1 - Math.acos(clamp(2 * ny, -1, 1)) / Math.PI); }
    const g = new T3.BufferGeometry(); g.setAttribute('position', new T3.Float32BufferAttribute(pos, 3)); g.setAttribute('uv', new T3.Float32BufferAttribute(uv, 2)); g.setIndex(idx); g.computeVertexNormals();
    add(R.head, g, o.mHead, null, true);
  }
  // ears: an outer rim and a darker bowl
  [1, -1].forEach(sd => {
    const e = new T3.Group(); e.position.set(sd * hw * .485, -.035 * hh, -.03 * hd); e.rotation.set(0, sd * .35, sd * -.08); R.head.add(e);
    add(e, s3CastSmoothGeo(T3, 'cutear2', () => new T3.SphereGeometry(.5, 10, 8)), lam(s3dark(skin, .05)), [sd * .004, 0, 0], true).scale.set(.012, .06, .034);
    add(e, s3CastSmoothGeo(T3, 'cutear2', () => new T3.SphereGeometry(.5, 10, 8)), lam(s3dark(skin, .3)), [sd * .008, -.004, .002], false).scale.set(.004, .036, .02);
  });
  // eyes
  const re = .0118 * k * 1.2 * (o.eyeK || 1), irisC = o.iris || ['#3a2a1e', '#4a3324', '#2e2620', '#3f566a', '#4d5a36', '#5a4430'][Math.floor(r() * 6)];
  const mWhite = lam('#e4ded4'), mIris = lam(irisC), mPup = new T3.MeshBasicMaterial({ color: new T3.Color('#0a0808') }), mLid = lam(s3dark(skin, .06)), mLash = lam('#1a1210'), mGlint = new T3.MeshBasicMaterial({ color: new T3.Color('#ffffff') });
  const sph = (k, ws, hs, t0, tl) => s3CastSmoothGeo(T3, `cuteye|${k}`, () => { const g = new T3.SphereGeometry(1, ws, hs, 0, TAU, t0, tl); return g; });
  const eyes = [1, -1].map(sd => {
    const x = sd * F.ex * hw, y = F.ey * hh, z = S(x, y) + re * .2;
    const ball = new T3.Group(); ball.position.set(x, y, z); ball.rotation.order = 'YXZ'; R.head.add(ball);
    add(ball, sph('ball', 14, 10, 0, Math.PI), mWhite).scale.setScalar(re);
    const ir = add(ball, sph('iris2', 14, 3, 0, .62), mIris); ir.scale.setScalar(re * 1.004); ir.rotation.x = Math.PI / 2;
    const pu = add(ball, sph('pup2', 10, 2, 0, .24), mPup); pu.scale.setScalar(re * 1.008); pu.rotation.x = Math.PI / 2;
    const lids = new T3.Group(); lids.position.copy(ball.position); R.head.add(lids);
    const up = new T3.Group(); lids.add(up); add(up, sph('lidU', 16, 6, 0, Math.PI / 2), mLid, null, true).scale.setScalar(re * 1.07); add(up, sph('lash', 16, 1, Math.PI / 2 - .2, .2), mLash).scale.setScalar(re * 1.1);
    const lo = new T3.Group(); lids.add(lo); add(lo, sph('lidL', 16, 5, Math.PI / 2, Math.PI / 2), mLid).scale.setScalar(re * 1.05);
    const gl = add(lids, s3CastSmoothGeo(T3, 'cutglint', () => new T3.SphereGeometry(1, 6, 4)), mGlint, [-.0035 * k, .0038 * k, re * .93]); gl.scale.setScalar(.0013 * k);
    return { sd, ball, up, lo, gl };
  });
  R.cutEye = { x: F.ex * hw, y: F.ey * hh, z: eyes[0].ball.position.z + re, re };
  // brows: four tapered blocks along the ridge, in a group that lifts and tilts
  const mBrow = lam(o.browC);
  const brows = [1, -1].map(sd => {
    const cx = sd * .2 * hw, cy = F.by * hh, g = new T3.Group(); g.position.set(cx, cy, S(cx, cy)); R.head.add(g);
    for (let i = 0; i < 4; i++) {
      const s = (i + .5) / 4, x = sd * lerp(.08, .36, s) * hw, yy = cy + .0042 * k * Math.sin(Math.PI * Math.min(1, s * 1.25)) - .002 * s, z = S(x, yy) + .0014, x2 = sd * lerp(.08, .36, s + .1) * hw, dz = S(x2, yy) - S(x, yy);
      const b = add(g, s3CastSmoothGeo(T3, 'cutbrow', () => new T3.BoxGeometry(1, 1, 1)), mBrow, [x - cx, yy - cy, z - g.position.z]); b.scale.set(.016 * k, lerp(.0115, .006, s) * k * (o.browK || 1), .0045 * k); b.rotation.set(0, -Math.atan2(dz, x2 - x) * sd * sd, sd * (-.08 - .1 * s));
    }
    return { g, sd, y0: cy };
  });
  // lips: tubes along x; positions rebuilt from base data by the updater (open, width, smile, smirk)
  const mw = .025 * k * 1.18 * (o.mouthK || 1), lipC = s3mix(skin, '#9a4a44', .32);
  const lipGeo = (ry, rz, lower) => {
    const n = 12, m = 8, pos = [], idx = [], meta = [];
    for (let i = 0; i <= n; i++) {
      const s = i / n * 2 - 1, x = s * mw, k = 1 - .62 * s * s, yc = my + (lower ? -.0034 : .0028) - (lower ? 0 : .0008 * Math.exp(-((s / .2) ** 2))), zc = S(x, yc) + rz * .3 * k;
      for (let j = 0; j < m; j++) { const a = j / m * TAU; pos.push(x, yc + Math.sin(a) * ry * k, zc + Math.cos(a) * rz * k); meta.push(s, Math.sin(a)); }
    }
    for (let i = 0; i < n; i++) for (let j = 0; j < m; j++) { const a = i * m + j, b = i * m + (j + 1) % m, c = a + m, d = b + m; idx.push(a, c, b, b, c, d); }
    const g = new T3.BufferGeometry(); g.setAttribute('position', new T3.Float32BufferAttribute(pos, 3)); g.setIndex(idx); g.computeVertexNormals();
    return { g, base: Float32Array.from(pos), meta };
  };
  const uL = lipGeo(.0029 * k, .0034 * k, false), lL = lipGeo(.0038 * k, .0042 * k, true);
  const uM = add(R.head, uL.g, lam(s3dark(lipC, .08))), lM = add(R.head, lL.g, lam(lipC)); uM.frustumCulled = lM.frustumCulled = false;
  const zM = S(0, my);
  const inner = add(R.head, s3CastSmoothGeo(T3, 'cutmouth', () => new T3.CircleGeometry(1, 20)), new T3.MeshBasicMaterial({ color: new T3.Color('#2a0f0d') }), [0, my, zM + .0012]);
  const teeth = add(R.head, s3CastSmoothGeo(T3, 'cutbrow', () => new T3.BoxGeometry(1, 1, 1)), lam('#e6e0d2'), [0, my + .001, zM + .0016]);
  let last = '';
  const st = { open: 0, wid: .5, smile: 0, asym: 0, lid: 0, es: 1, by: 0, bl: 0, ba: 0, gx: 0, gy: 0, spk: false };
  const vC = new T3.Vector3();
  return function update() {
    const fs = R.face && R.face.fs; if (!fs) return;
    const M = fs.M, D = R.face.dec;
    if (D) { D.eyes.forEach(E => { E.m.visible = false; }); D.mouth.m.visible = false; }
    // mouth
    const open = clamp(M.open || 0), wk = .84 + .3 * (M.wid ?? .5) - .3 * (M.round || 0) + .05 * (M.smile || 0), smile = clamp((M.smile || 0) * .5, -.6, .6), asym = clamp(M.asym || 0);
    const drop = open * .013 * k, lift = open * .0017 * k, key = [open, wk, smile, asym].map(v => v.toFixed(3)).join(',');
    if (key !== last) {
      last = key;
      const hp = hg.attributes.position.array; for (let i = 0; i < JW.length; i++) { const w = JW[i]; if (w <= 0) continue; hp[i * 3 + 1] = P0[i * 3 + 1] - drop * w; hp[i * 3 + 2] = P0[i * 3 + 2] - drop * .3 * w; } hg.attributes.position.needsUpdate = true;
      [[uL, lift, 1], [lL, -drop, 0]].forEach(([L, dy, up]) => {
        const a = L.g.attributes.position.array, b = L.base;
        for (let i = 0; i < L.meta.length / 2; i++) {
          const s = L.meta[i * 2], c = .0036 * smile * s * s + .0045 * asym * Math.max(0, s) ** 2, sq = up ? 1 : 1 - .25 * open;
          a[i * 3] = b[i * 3] * wk; a[i * 3 + 1] = my + (b[i * 3 + 1] - my) * (up ? 1 : sq) + c + dy * (1 - .55 * s * s); a[i * 3 + 2] = b[i * 3 + 2] - (1 - wk) * .004 * s * s;
        }
        L.g.attributes.position.needsUpdate = true; L.g.computeVertexNormals();
      });
      const gap = lift + drop * .9;
      inner.visible = gap > .0006; inner.scale.set(mw * wk * .86, Math.max(.0004, gap / 2 + .0012), 1); inner.position.y = my + (lift - drop) / 2;
      teeth.visible = gap > .0015; teeth.scale.set(mw * wk * 1.15, Math.min(.0048, gap * .6), .003); teeth.position.y = my + lift + .0004 - Math.min(.0048, gap * .6) / 2 + .0016;
    }
    // eyes: lids from the expression + blinks, gaze at the lens while talking (else the 46g saccades / glances)
    const lid0 = clamp(fs.closed ? 1 : fs.lid || 0), lid = lid0 > .9 ? lid0 : lid0 * .6, wide = clamp((fs.es || 1) - 1, -.2, .3) + (fs.wh ? .12 : 0);
    let yaw = clamp((fs.gx || 0) * .5 + (fs.gxL || 0), -1, 1) * .3, pitch = clamp(fs.gy || 0, -1, 1) * .12;
    const cam = typeof S3F !== 'undefined' && S3F.cam;
    if (cam && (fs.spk || fs.pre > .3)) {
      R.head.updateWorldMatrix(true, false); vC.copy(cam.position); R.head.worldToLocal(vC);
      const e = eyes[0].ball.position, dx = vC.x - e.x, dy = vC.y - e.y, dz = vC.z - e.z;
      if (dz > .05) { yaw = clamp(Math.atan2(dx, dz), -.42, .42) + yaw * .15; pitch = clamp(Math.atan2(dy, Math.hypot(dx, dz)), -.3, .3); }
    }
    eyes.forEach(E => {
      E.ball.rotation.set(-pitch, yaw, 0);
      E.up.rotation.x = lerp(-.5 - wide * 1.4, .3, lid) - pitch * .45;
      E.lo.rotation.x = .36 + wide * .5 - lid * .08 - pitch * .2;
      E.gl.visible = lid < .5;
    });
    // brows: lift (stressed words, surprise), tilt (inner end up = worried / surprised, down = cross), one-brow raise (ba)
    brows.forEach(B => {
      const lift2 = clamp(((fs.by || 0) + (fs.browUp || 0) + (B.sd > 0 ? (fs.ba || 0) : 0)) * .16 + wide * .012, -.004, .009);
      B.g.position.y = B.y0 + lift2 - lid * .0012; B.g.rotation.z = -B.sd * clamp(fs.bl || 0, -40, 40) * D2R * .35;
    });
  };
}

function s3CutHairChunks(T3, st, seed, hw, hh, hd) {
  // layered chunks: tapered, arched ribbons that start inside the hair area and follow the skull in the style's flow direction;
  // their tips break the hairline into tufts. Unit-head coordinates (the mesh is scaled by [hw, hh, hd] like the shell).
  const r = rng(seed), pos = [], uv = [], col = [], idx = [];
  const thMax = c => (c > 0 ? lerp(st.ts, st.tf, c ** 1.4) : lerp(st.ts, st.tb, (-c) ** .9)) - (st.temple ?? .12) * Math.exp(-(((c - .55) / .16) ** 2));
  const onSkull = (v, k) => { const l = Math.hypot(v[0], v[1], v[2]) || 1, p = s3CutHeadDeform(v[0] / l * .5, v[1] / l * .5, v[2] / l * .5); return [p[0] * k, p[1] * k, p[2] * k]; };
  const N = st.curly ? 90 : st.hang ? 80 : st.comb ? 64 : 72, part = st.part ? .13 : 0, k0 = (st.k || 1.06) + (st.vol || 0) * .9;
  for (let q = 0; q < N; q++) {
    const ph = (r() - .5) * TAU, c = Math.cos(ph), tm = thMax(c), th = Math.sqrt(r()) * Math.min(tm, st.hang ? 1.6 : tm) * .92;
    let p = [Math.sin(th) * Math.sin(ph), Math.cos(th), Math.sin(th) * c];
    const len = (st.curly ? .16 : st.comb ? .5 : .36) * (.7 + r() * .6) * (st.hang && c < .3 ? 1.6 : 1), wid = (st.curly ? .24 : .22) * (.75 + r() * .5), steps = 5;
    const layer = q / N, kq = k0 + .006 + layer * .02 + (st.noise || 0) * .3 * r();
    const flow = pp => {
      let v;
      if (st.comb) v = [-(pp[0]) * .2, -.25, -1];
      else if (st.hang) v = [pp[0] - part, -.5, pp[2] * .25];
      else if (st.part) v = [pp[0] - part, pp[1] > .3 ? .1 : -.4, pp[2] > 0 ? .45 : -.2];
      else if (st.curly) v = [r() - .5, r() - .5, r() - .5];
      else v = [pp[0], pp[1] * .1 - .2, pp[2] + .15];
      if (!st.curly) { v[0] += (r() - .5) * (st.noise ? .9 : .3); v[2] += (r() - .5) * .3; }
      const l = Math.hypot(pp[0], pp[1], pp[2]), n = [pp[0] / l, pp[1] / l, pp[2] / l], dn = v[0] * n[0] + v[1] * n[1] + v[2] * n[2];
      const t = [v[0] - dn * n[0], v[1] - dn * n[1], v[2] - dn * n[2]], tl = Math.hypot(...t) || 1; return [t[0] / tl, t[1] / tl, t[2] / tl, n];
    };
    let d = flow(p); const base = pos.length / 3, lift0 = (st.lift || 0) * Math.max(0, c) * 1.4;
    for (let i = 0; i <= steps; i++) {
      const s = i / steps, n = d[3];
      const side = [d[1] * n[2] - d[2] * n[1], d[2] * n[0] - d[0] * n[2], d[0] * n[1] - d[1] * n[0]], w2 = wid * .5 * (1 - s) ** .6 + .004, arch = .026 * (1 - s * .6);
      // stop a chunk over the face: tips may cross the hairline at the sides and back, barely at the front
      const cc = n[2] / (Math.hypot(n[0], n[2]) || 1), lim = thMax(cc) + (cc > .4 ? .04 : .14), thN = Math.acos(clamp(n[1], -1, 1));
      const kk = kq + lift0 * (1 - s) + (thN > lim ? -.01 : 0);
      [-1, 0, 1].forEach(j => { const v = onSkull([p[0] + side[0] * w2 * j, p[1] + side[1] * w2 * j, p[2] + side[2] * w2 * j], kk + (j === 0 ? arch : 0)); pos.push(...v); uv.push((j + 1) / 2, s); const sh = .72 + .28 * s + (j === 0 ? .06 : 0); col.push(sh, sh, sh); });
      if (i < steps) { const stp = len / steps; p = [p[0] + d[0] * stp, p[1] + d[1] * stp, p[2] + d[2] * stp]; if (Math.acos(clamp(p[1] / Math.hypot(...p), -1, 1)) > lim + .1) break; d = flow(p); }
    }
    const rows = (pos.length / 3 - base) / 3;
    for (let i = 0; i < rows - 1; i++) for (let j = 0; j < 2; j++) { const a = base + i * 3 + j, b = a + 1, c2 = a + 3, d2 = c2 + 1; idx.push(a, b, c2, b, d2, c2); }
  }
  const g = new T3.BufferGeometry(); g.setAttribute('position', new T3.Float32BufferAttribute(pos, 3)); g.setAttribute('uv', new T3.Float32BufferAttribute(uv, 2)); g.setAttribute('color', new T3.Float32BufferAttribute(col, 3)); g.setIndex(idx); g.computeVertexNormals(); g.computeBoundingSphere();
  return g;
}

// ---------------- cast: the cinematic person ----------------
function s3CutWants(K, def) {
  const Wd = K.Wd; if (!Wd) return false;
  const ck = typeof s3CastCreatureKind === 'function' ? s3CastCreatureKind(def.kind ?? def.species ?? def.type) : null; if (ck) return false;
  const cfg = typeof s3CastCfg === 'function' ? s3CastCfg(Wd) : {};
  const isExtra = /^x/.test(String(def.look_seed ?? '')) && /^extra/.test(String(def.name ?? ''));
  const st = def.style ?? def.bodyStyle ?? def.body_style ?? (isExtra ? (cfg.crowdStyle ?? cfg.style) : cfg.style);
  if (st != null && s3n(st)) return /^(cinematic|cine|cutscenehd|metme|film|realistic2|hd)$/.test(s3n(st));
  return !!(Wd.look && Wd.look.cine);
}
if (typeof s3Person === 'function') {
  const base = s3Person;
  s3Person = function (K, def) { return s3CutWants(K, def) ? s3CutPerson(K, def, base) : base(K, def); };
}
function s3CutPerson(K, def, base) {
  const T3 = K.T3, Wd = K.Wd, pal = K.pal;
  if (def.preset != null && typeof s3CastPresetKey === 'function') { const pk = s3CastPresetKey(def.preset); if (pk) s3CastApplyPreset(def, pk); }
  const R = base(K, { ...def, preset: null, outfit: 'casual', style: 'ps2', hair: 'bald', hat: '', accessory: [], accessories: [], glasses: false, beard: false, holds: def.holds });
  const D = def; R.def = def;
  const r = rng(s3hash('cut:' + (D.look_seed ?? D.name ?? '') + ':' + (D.seed || 0)));
  const pick = a => Array.isArray(a) ? a[Math.floor(r() * a.length) % a.length] : a;
  // ---- strip the base meshes (keep joints, the legacy face group and the idle phone) ----
  const F = R.face && R.face.powder ? R.face.powder.parent : null;
  const J = new Set([R.pelvis, ...R.hip, ...R.kn, ...R.an, R.spine, ...R.sh, ...R.el, ...R.hand, R.neck, R.head]);
  J.forEach(g => [...g.children].forEach(ch => { if (J.has(ch) || ch === F || ch === R.iphone) return; g.remove(ch); }));
  if (Array.isArray(R.sway)) R.sway.length = 0;
  R.glint = null; R.tie = false; R.watch = false; R.parts = [];
  // ---- look ----
  const bk = s3n(D.body || D.build || D.shape), role = s3n(D.role);
  const fem = /^(f|female|woman|girl|she|her)$/.test(s3n(D.sex ?? D.gender ?? D.figure ?? ''));
  const wide = /round|boss|chubby|heavy|portly|big|stocky/.test(bk) ? 1.16 : /slim|lanky|thin|skinny/.test(bk) ? .92 : 1;
  const shK = /broad|jacked|strong|muscular|athletic/.test(bk) ? 1.1 : fem ? .9 : 1;
  const tall = /tall|lanky/.test(bk) ? 1.05 : /short|small/.test(bk) ? .95 : fem ? .95 : 1;
  const elder = /elder|old|grand/.test(bk + role);
  let ok = s3CutOutfitKey(D.outfit || D.wear || D.clothes);
  if (!ok && (D.outfit || D.clothes)) s3warn(`unknown cinematic outfit "${String(D.outfit || D.clothes).slice(0, 24)}" (${Object.keys(S3_CUT_OUTFIT).join(' ')})`);
  if (!ok) ok = pick(['tee', 'oxford', 'quarterzip', 'hoodie', 'polo', 'sweater']);
  const O = { ...S3_CUT_OUTFIT[ok], shorts: !!D.shorts, ski: ok === 'ski' };
  const skinT = typeof D.skin === 'number' ? S3_SKIN[clamp(D.skin | 0, 0, 5)] : s3color(D.skin, pal, pick(S3_SKIN));
  const top = s3color(D.top ?? D.color ?? D.colour, pal, pick(O.top));
  const C = { skin: skinT, top, shirt: s3color(D.shirt ?? D.shirtColor, pal, O.shirt ? pick(O.shirt) : null), tie: O.lapel ? s3color(D.tie, pal, pick(O.tie || ['#7a2633'])) : null,
    arms: O.arms ? s3color(D.shirt ?? D.arms, pal, pick(O.arms)) : null,
    bottom: s3color(D.bottom ?? D.pants ?? D.trousers, pal, O.bottom === 'top' ? top : pick(O.bottom)), shoes: s3color(D.shoes, pal, O.shoes) };
  if (O.collar === 'shirt' && !C.shirt && !C.arms) C.shirt = '#eef0f2';
  const hairC = s3color(D.hairColor ?? D.hair_color, pal, elder ? pick(['#c9c9cf', '#a8a8b0', '#e0ddd6']) : pick(['#2a1f1a', '#3a2a20', '#4a3426', '#6a4a2e', '#8a6a40', '#1f1a18', '#b89a6a']));
  const key = [ok, top, C.bottom, C.shirt, C.tie, C.arms, skinT, O.shorts ? 's' : ''].join('|');
  const mT = s3CutMat(T3, s3CutTorsoTex(T3, O, C, key)), mP = s3CutMat(T3, s3CutPelvisTex(T3, O, C, key)), mL = s3CutMat(T3, s3CutLegTex(T3, O, C, key));
  const mA = [1, -1].map(sd => s3CutMat(T3, s3CutArmTex(T3, O, C, key, sd)));
  const mSkin = s3CutMat(T3, null, skinT), mShoe = s3CutMat(T3, null, C.shoes), mHand = O.gloves && !D.bare_hands ? s3CutMat(T3, null, O.gloves) : mSkin;
  // ---- proportions (~7.6 heads: head 0.235 of a 1.80 m figure) ----
  const B = R.B, hh = .285 * (fem ? .97 : 1), hw = .19 * (fem ? .95 : 1), hd = .238 * (fem ? .97 : 1);
  Object.assign(B, { legT: .44 * tall, legS: .42 * tall, legW: .12 * wide, pelW: (fem ? .36 : .33) * wide, torH: .52 * tall, torTop: .33 * shK * wide, torBot: .27 * wide, torD: .22 * wide, armU: .29 * tall, armL: .26 * tall, armW: .1, head: [hw, hh, hd], neck: .028, hunch: elder ? 8 : 0 });
  const bulk = O.bulk || 0, lb = O.legBulk || 0;
  R.ankleH = .07; R.hipY = B.legT + B.legS + R.ankleH;
  R.pelvis.position.set(0, R.hipY, 0);
  const hx = .088 * wide * (fem ? 1.04 : 1);
  R.hip.forEach((g, k) => g.position.set((k ? -1 : 1) * hx, -.02, 0)); R.kn.forEach(g => g.position.set(0, -B.legT, 0)); R.an.forEach(g => g.position.set(0, -B.legS, 0));
  R.spine.position.set(0, .06, 0);
  const shX = .152 * shK * wide, shY = B.torH - .075;
  R.sh.forEach((g, k) => g.position.set((k ? -1 : 1) * shX, shY, 0)); R.shB = R.sh.map(g => g.position.y);
  R.el.forEach(g => g.position.set(0, -B.armU, 0)); R.hand.forEach(g => g.position.set(0, -B.armL, 0));
  R.neck.position.set(0, B.torH + .005, 0); R.head.position.set(0, B.neck + hh / 2, 0);
  R.height = (R.hipY + .06 + B.torH + B.neck + hh) * R.sc; R.headsTall = R.height / (hh * R.sc);
  R.style = 'cinematic';
  const M = (p, geo, mat, o = {}) => { const m = new T3.Mesh(geo, mat); m.castShadow = o.cast !== false; m.receiveShadow = true; if (o.p) m.position.set(...o.p); if (o.s) m.scale.set(...o.s); if (o.r) m.rotation.set(...o.r); p.add(m); R.parts.push(m); return m; };
  const skins = [];
  // ---- pelvis (trouser seat) and legs (skinned at the knee) ----
  const pw = .165 * wide * (fem ? 1.08 : 1) + lb, pd = .11 * wide + lb * .8;
  M(R.pelvis, s3CutLoft(T3, [[-.13, pw * .72, pd * .82, 0, 0, 2.2], [-.07, pw * .96, pd, 0, 0, 2.3], [0, pw, pd, 0, 0, 2.4], [.06, pw * .97, pd * .97, 0, 0, 2.4], [.1, pw * .97, pd * .97, 0, 0, 2.4]], 16, { capBot: true }), mP);
  if (O.skirt) M(R.pelvis, s3CutLoft(T3, [[-.5, pw * 1.35, pd * 1.5], [-.25, pw * 1.18, pd * 1.3], [0, pw * 1.02, pd * 1.04], [.1, pw * .92, pd * .94]], 18), mT);
  [1, -1].forEach((sd, k) => {
    const L = B.legT, S = B.legS, r0 = .082 * wide + lb, trou = O.jeans ? .0 : .006;
    const rings = [[.06, r0 * .95, r0 * .9, 0, -sd * .01], [-.04, r0, r0 * .96], [-.16, r0 * .9, r0 * .88], [-.3, r0 * .74 + trou, r0 * .76 + trou], [-L + .04, .056 + trou + lb, .058 + trou + lb], [-L, .054 + trou + lb, .057 + trou + lb], [-L - .05, .054 + trou + lb, .058 + trou + lb, -.004],
      [-L - .14, .056 + trou * 1.5 + lb, .062 + trou + lb, -.01], [-L - .26, .048 + trou * 2 + lb, .052 + trou + lb], [-L - S + .06, .042 + trou * 2.4 + lb, .046 + trou * 2 + lb], [-L - S + .01, .044 + trou * 2.6 + lb, .05 + trou * 2.2 + lb]];
    const leg = M(R.hip[k], s3CutLoft(T3, rings, 12), mL);
    skins.push(s3CutSkin(T3, leg, R.kn[k], (x, y) => sst((-L + .045 - y) / .09)));
    // shoe: a lofted last along z, on the ankle
    const boot = O.boots, sw = boot ? .062 : .05, sh = boot ? .11 : .07;
    const shoe = new T3.Group(); R.an[k].add(shoe); shoe.position.set(0, -R.ankleH, .03); shoe.rotation.x = -Math.PI / 2;
    M(shoe, s3CutLoft(T3, [[-.11, sw * .8, sh * .5, sh * .42, 0, 2.6], [-.08, sw, sh * .7, sh * .55, 0, 2.6], [.02, sw * 1.05, sh * .8, sh * .55, 0, 2.6], [.1, sw * .95, sh * .5, sh * .45, 0, 2.4], [.15, sw * .6, sh * .3, sh * .32, 0, 2.2]], 10, { capBot: true, capTop: true }), mShoe);
    if (!boot) M(shoe, s3CutLoft(T3, [[-.105, sw * .82, .012, .006, 0, 3], [.15, sw * .66, .012, .006, 0, 3]], 10, { capBot: true, capTop: true }), s3CutMat(T3, null, C.shoes === '#f0efe8' ? '#dedbd2' : '#1a1412'));
  });
  // ---- torso (rigid, in the spine) ----
  const tw = B.torTop / 2 * 1.03 + bulk, tb = B.torBot / 2 + bulk, td = B.torD / 2 + bulk * .9, H = B.torH;
  // tucked shirts go inside the trousers (the belt line shows); jackets and untucked tops hang over them
  const tuck = !!O.belt && !O.hip, hipW = Math.max(O.hip ? tb * 1.08 : tb * 1.02, pw + .012 + bulk * .5), hipD = Math.max(td * 1.02, pd + .01 + bulk * .5);
  const low = tuck ? [[-.04, pw * .86, pd * .86, 0, 0, 2.4]] : [[-.15, hipW * 1.05, (hipD + (O.hip ? .006 : 0)) * 1.05, 0, 0, 2.4], [-.02, Math.max(tb, pw + .008), Math.max(td * .96, pd + .008), 0, 0, 2.4]];
  const torso = [...low, [.1, tb * .97, td * .97, .004, 0, 2.4], [.24, tb * 1.04 + (tw - tb) * .35, td * 1.06, .01, 0, 2.5], [.34, tw * .98, td * 1.05, .01, 0, 2.6],
    [H - .1, tw, td * 1.02, .006, 0, 2.8], [H - .05, tw * .99, td * .94, 0, 0, 3.2], [H - .02, tw * .93, td * .8, -.004, 0, 3.2], [H + .004, tw * .62, td * .62, -.008, 0, 2.4], [H + .02, .078 + bulk * .5, .07 + bulk * .5, -.006]];
  if (O.collar === 'up' || O.collar === 'high' || O.hood) torso.push([H + (O.collar === 'high' ? .075 : .05), .074 + bulk * .4, .068 + bulk * .4, -.006]);
  else torso.push([H + .03, .068, .062, -.006]);
  M(R.spine, s3CutLoft(T3, torso, 20, { capBot: true }), mT);
  if (O.hood) M(R.spine, s3CutLoft(T3, [[H - .01, .1, .05, -.11], [H + .06, .12, .07, -.12], [H + .12, .09, .05, -.11]], 12, { capTop: true }), s3CutMat(T3, null, s3dark(top, .1)));
  // shirt collar points over a jacket / sweater, tie knot
  if (O.lapel && C.shirt) { [1, -1].forEach(sd => M(R.spine, s3CastSmoothGeo(T3, 'cutcol', () => new T3.BoxGeometry(1, 1, 1)), s3CutMat(T3, null, C.shirt), { p: [sd * .03, H + .02, td * .55 + .012], s: [.045, .028, .006], r: [-.5, 0, sd * .5], cast: false })); }
  // ---- arms (skinned at the elbow), deltoid caps, hands with fingers ----
  [1, -1].forEach((sd, k) => {
    const U = B.armU, Lw = B.armL, a0 = .045 + bulk * .7, sl = O.sleeves === 'short' ? 0 : bulk * .6;
    const rings = [[.06, a0 * .3, a0 * .3, 0, -sd * .012], [.05, a0 * .72, a0 * .74, 0, -sd * .006], [.03, a0 * .94, a0 * .95], [-.03, a0, a0 * .98], [-.14, a0 * .88, a0 * .86], [-U + .05, .034 + sl, .036 + sl], [-U, .033 + sl, .035 + sl], [-U - .04, .037 + sl, .037 + sl, .004], [-U - .1, .036 + sl * .9, .034 + sl * .9], [-U - Lw + .04, .025 + sl * .8, .028 + sl * .8], [-U - Lw + .006, .026 + sl * .7, .029 + sl * .7]];
    const arm = M(R.sh[k], s3CutLoft(T3, rings, 12, { capBot: true, capTop: true }), mA[k]);
    skins.push(s3CutSkin(T3, arm, R.el[k], (x, y) => sst((-U + .04 - y) / .08)));
    s3CutHand(K, R.hand[k], mHand, sd, R); R.hand[k].scale.setScalar(1.12);
    // deltoid cap: a clear shoulder line over the arm root
  });
  R.fing = R.hand.map(h => h.userData.fing);
  // ---- neck, head, face ----
  M(R.neck, s3CutLoft(T3, [[-.03, .068, .064], [.02, .062, .058, .004], [B.neck + .045, .058, .056, .012]], 12), mSkin);
  const stub = D.beard ? (/stubble/.test(s3n(D.beard)) ? 'stubble' : 'beard') : asArr(D.accessory ?? D.accessories).map(s3n).find(a => /beard|stubble|goatee/.test(a)) ? 'stubble' : (!fem && r() < .3 ? 'stubble' : null);
  const mHead = s3CutMat(T3, s3CutSkinTex(T3, skinT, { stubble: stub }, skinT + '|' + stub), skinT);
  mHead.color.set('#ffffff'); mHead.userData.hex = skinT;
  const faceUp = s3CutFace(K, R, { hw, hh, hd, skin: skinT, mHead, seed: s3hash(String(D.look_seed ?? D.name ?? '') + (D.seed || 0)), browC: elder ? s3mix(hairC, '#888888', .3) : s3mix(s3dark(hairC, .15), skinT, .2), browK: fem ? .8 : 1, nose: fem ? .85 : 1 + (r() - .5) * .2, mouthK: fem ? .92 : 1 });
  if (F) { F.scale.setScalar(hw / .52 * 1.0); F.position.set(0, hh * .02, hd / 2 - .005); }
  // no cartoon blush discs on a realistic face: the live layer toggles stand-ins
  if (R.face && Array.isArray(R.face.blush)) R.face.blush = R.face.blush.map(m => { if (m && m.parent) m.parent.remove(m); return new T3.Object3D(); });
  // hair, hats, glasses (accessories never cover the eyes' decals: glasses sit in front, hair is lifted off the brows)
  let hk = s3n(D.hair || (elder ? pick(['short', 'bald']) : fem ? pick(['long', 'ponytail', 'bob', 'bun']) : pick(['short', 'side', 'slick', 'messy', 'buzz', 'curly'])));
  hk = S3_CUT_HAIR_ALIAS[hk] || hk; if (!(hk in S3_CUT_HAIRS)) { s3warn(`unknown hair "${String(D.hair).slice(0, 20)}" (${Object.keys(S3_CUT_HAIRS).join(' ')})`); hk = 'short'; }
  const hat = s3n(D.hat || (O.ski && D.hat !== false && D.hat !== '' ? 'beanie' : ''));
  const st = S3_CUT_HAIRS[hk];
  const hairMeshes = [];
  if (st && !/beanie|helmet/.test(hat)) {
    const mH = s3CutMat(T3, s3CutHairTex(T3, hairC, st, hk + hairC), hairC); mH.side = T3.DoubleSide;
    const g = s3CutHairGeo(T3, { ...st, seed: s3hash(D.name || 'h') });
    const hm = M(R.head, g, s3CutMat(T3, mH.map, hairC), { s: [hw, hh, hd] }); hm.material.side = T3.DoubleSide; hm.material.color.set(s3dark('#ffffff', .25)); hairMeshes.push(hm);
    if (!/^(buzz)$/.test(hk)) { const mC = s3CutMat(T3, mH.map, hairC); mC.vertexColors = true; mC.side = T3.DoubleSide; hairMeshes.push(M(R.head, s3CutHairChunks(T3, st, s3hash(D.name || 'h') + 3, hw, hh, hd), mC, { s: [hw, hh, hd] })); }
    if (st.tail) { const tg = s3CutLoft(T3, [[-.22, .015, .015, -.06], [-.12, .032, .03, -.035], [-.02, .028, .028, -.02], [.03, .022, .022, -.01]], 8, { capBot: true }); hairMeshes.push(M(R.head, tg, mH, { p: [0, -hh * .05, -hd * .52], r: [.3, 0, 0] })); }
    if (st.bun) hairMeshes.push(M(R.head, s3CastSmoothGeo(T3, 'cutbun', () => new T3.SphereGeometry(.5, 10, 8)), mH, { p: [0, hh * .3, -hd * .45], s: [.07, .06, .06] }));
  }
  if (typeof s3FaceFringeLift === 'function' && hairMeshes.length) s3FaceFringeLift(K, { B: { head: [hw, hh, hd] }, style: 'cinematic' }, hairMeshes);
  if (hat === 'beanie' || hat === 'helmet' || hat === 'cap' || hat === 'golfcap' || hat === 'visor') s3CutHat(K, R, hat, s3color(D.hatColor ?? D.hat_color, pal, pick(['#2f2f36', '#7a1f2a', '#2a4a7a', '#d8d4c8', '#3f5a4a'])), hw, hh, hd, M);
  const acc = asArr(D.accessory ?? D.accessories).map(s3n);
  const gl = D.glasses === true || acc.includes('glasses') ? 'glasses' : s3n(D.glasses) === 'sun' || acc.includes('sunglasses') || acc.includes('shades') ? 'sun' : acc.includes('goggles') ? 'goggles' : s3n(D.glasses) || null;
  if (gl) s3CutGlasses(K, R, gl, hw, hh, hd, M);
  if (acc.includes('watch')) M(R.el[0], s3CastSmoothGeo(T3, 'cutwatch', () => new T3.CylinderGeometry(.5, .5, 1, 12)), s3CutMat(T3, null, '#c9c4b8'), { p: [0, -B.armL + .03, 0], s: [.05, .012, .05], cast: false });
  // ---- face decals over the new head ----
  if (typeof s3FaceBuild === 'function') {
    try { s3FaceBuild(K, R, { skin: skinT, hairC, F }); if (typeof s3FaceCheckHair === 'function') s3FaceCheckHair(K, R); } catch (e) { s3warn('cinematic face: ' + (e && e.message || e)); }
  }
  // ---- per frame: skin the knees and elbows after the director and the live layer have posed the joints ----
  R.cutSkins = skins;
  if (Wd.look && Wd.look.cine && !Wd._cutLitHook && Array.isArray(Wd.anims)) { Wd._cutLitHook = 1; Wd.anims.push(() => s3CutLightFrame(Wd)); }
  if (Array.isArray(Wd.anims)) Wd.anims.push(() => { for (const s of skins) s3CutSkinUpdate(s); s3CutPropScale(R); if (R.root.visible) faceUp(); });
  R.gests = ['shift', 'nod', 'shift', 'lookaround'];   // idle business: weight shifts, small nods and head turns (blinks and breathing come from 46b/46g); no phone
  R.cut = { outfit: ok, hair: hk, glasses: gl, hat };
  return R;
}
// hand props are modelled for the chunky cast: shrink them to real size in a cinematic hand (once per prop group)
const S3_CUT_PROP_K = { phone: .42, iphone: .42, coffee: .55, cup: .55, mug: .55, laptop: .62, book: .6, briefcase: .7, suitcase: .8, clipboard: .6, card: .5, cash: .55, mic: .55, marker: .5, newspaper: .6, carkeys: .5, shaker: .55, energy: .55 };
function s3CutPropScale(R) {
  const pg = R.propG; if (!pg) return;
  for (const k in pg) { const e = pg[k]; if (!e || !e.g || e.g.userData.cutK) continue; const item = s3n(k.split(':')[1] || ''); const f = S3_CUT_PROP_K[item] ?? .6; e.g.scale.multiplyScalar(f); e.g.userData.cutK = f; }
}
// a hand with a palm, four two-segment fingers and a thumb in the duo layout (so s3DuoHandPose drives it)
function s3CutHand(K, hg, mat, sd, R) {
  const T3 = K.T3, cy = s3CastSmoothGeo(T3, 'cutfing', () => { const g = new T3.CylinderGeometry(.5, .45, 1, 6, 1); g.translate(0, -.5, 0); return g; });
  const palm = s3CastSmoothGeo(T3, 'cutpalm', () => { const g = new T3.SphereGeometry(.5, 10, 8); const p = g.attributes.position; for (let i = 0; i < p.count; i++) { const y = p.getY(i); p.setY(i, y * (y > 0 ? .8 : 1)); } return g; });
  const add = (p, geo, s, pos, cast = true) => { const m = new T3.Mesh(geo, mat); m.scale.set(...s); m.position.set(...pos); m.castShadow = cast; p.add(m); R.parts.push(m); return m; };
  add(hg, palm, [.03, .085, .078], [0, -.04, .002]);
  const f = [], tip = [];
  [.026, .009, -.008, -.024].forEach((z, i) => {
    const L = (i === 0 ? .042 : i === 1 ? .047 : i === 2 ? .044 : .034);
    const g = new T3.Group(); g.position.set(0, -.076, z); g.rotation.order = 'ZXY'; hg.add(g);
    add(g, cy, [.019, L, .017], [0, 0, 0], false);
    const g2 = new T3.Group(); g2.position.set(0, -L, 0); g.add(g2); add(g2, cy, [.017, L * .78, .015], [0, 0, 0], false);
    f.push(g); tip.push(g2);
  });
  const th = new T3.Group(); th.position.set(-sd * .01, -.026, .036); th.rotation.order = 'ZXY'; hg.add(th);
  add(th, cy, [.021, .04, .019], [0, 0, 0], false);
  const th2 = new T3.Group(); th2.position.set(0, -.04, 0); th.add(th2); add(th2, cy, [.019, .032, .017], [0, 0, 0], false);
  hg.userData.fing = { f, tip, th, th2, sd, cur: [.35, .4, .45, .5, .3], tw: 0 };
}
function s3CutHat(K, R, kind, col, hw, hh, hd, M) {
  const T3 = K.T3, m = s3CutMat(T3, null, col);
  if (kind === 'beanie' || kind === 'helmet') {
    const g = s3CutHairGeo(T3, { tf: kind === 'helmet' ? 1.15 : 1.02, ts: 1.45, tb: 1.75, k: kind === 'helmet' ? 1.2 : 1.12, vol: .03 });
    M(R.head, g, m, { s: [hw, hh, hd] });
    M(R.head, s3CutLoft(T3, [[0, .5, .5], [.12, .5, .5]], 20), s3CutMat(T3, null, s3dark(col, .15)), { s: [hw * (kind === 'helmet' ? 1.2 : 1.14), hh, hd * 1.14], p: [0, hh * .1, -hd * .02] });
  } else {
    const g = s3CutHairGeo(T3, { tf: 1.05, ts: 1.4, tb: 1.6, k: 1.1, vol: .02 });
    M(R.head, g, m, { s: [hw, hh, hd] });
    M(R.head, s3CastSmoothGeo(T3, 'cutbill', () => { const g2 = new T3.CylinderGeometry(.5, .5, 1, 14, 1, false, -Math.PI / 2, Math.PI); g2.rotateY(Math.PI / 2); return g2; }), m, { s: [hw * .9, .008, hd * .55], p: [0, hh * .24, hd * .5], r: [-.12, 0, 0] });
  }
}
function s3CutGlasses(K, R, kind, hw, hh, hd, M) {
  const T3 = K.T3, st = S3F_STYLE.cinematic || { ex: .2, ey: .03 }, E = R.cutEye, y = E ? E.y + E.re * .15 : st.ey * hh + hh * .035, z = E ? E.z + E.re * .5 : hd * .5 + .008, ex = E ? E.x : st.ex * hw * 1.05, lr = E ? E.re * 1.45 : .05, dark = s3CutMat(T3, null, '#1c1a1c');
  const G = new T3.Group(); G.position.set(0, y, z); R.head.add(G);
  if (kind === 'goggles') { M(G, s3CastSmoothGeo(T3, 'cutgog', () => new T3.SphereGeometry(.5, 14, 8, 0, TAU, 0, Math.PI / 2)), s3CutMat(T3, null, '#e0a040'), { p: [0, .045, -.012], s: [hw * 1.05, .05, .06], r: [Math.PI / 2, 0, 0] }); return; }
  const lens = kind === 'sun' ? new T3.MeshBasicMaterial({ color: new T3.Color('#141418'), transparent: true, opacity: .92 }) : new T3.MeshBasicMaterial({ color: new T3.Color('#ffffff'), transparent: true, opacity: .08, depthWrite: false });
  [1, -1].forEach(sd => {
    M(G, K.G.ring(.4, 16), dark, { p: [sd * ex, 0, .002], s: [lr * 2.3, lr * 1.75, 1], cast: false });
    M(G, K.G.circ(16), lens, { p: [sd * ex, 0, 0], s: [lr * 2.1, lr * 1.6, 1], cast: false });
    // temple arm from the outer rim back to the ear
    const ox = sd * (ex + lr * 1.1), ex2 = sd * hw * .5, zb = -z - hd * .05, len = Math.hypot(ex2 - ox, zb);
    const bar = M(G, s3CastSmoothGeo(T3, 'cutbar', () => new T3.BoxGeometry(1, 1, 1)), dark, { p: [(ox + ex2) / 2, .002, zb / 2], s: [.003, .004, len], cast: false }); bar.rotation.y = Math.atan2(ex2 - ox, zb) + Math.PI;
  });
  M(G, s3CastSmoothGeo(T3, 'cutbar', () => new T3.BoxGeometry(1, 1, 1)), dark, { p: [0, .003, .002], s: [ex * 2 - lr * 2.2, .004, .004], cast: false });
}
// the 46g face layout for this head (eyes a little above the head's middle, mouth a third of the way to the chin)
if (typeof S3F_STYLE === 'object') S3F_STYLE.cinematic = { ex: .21, ey: .035, my: -.3, ew: .31, mw: .42, bean: 0 };

// ---------------- gestures: hands in pockets (others come from 46d: point, shrug, palms, look, phone, carry, walk) ----------------
if (typeof S3_VMAP !== 'undefined') { ['pockets', 'handsinpockets', 'pocket', 'pocketed', 'handsinpocket'].forEach(w => S3_VMAP.set(w, 'pockets')); if (typeof S3_DUR === 'object') S3_DUR.pockets = 3; }
if (typeof s3GestPose === 'function') {
  const baseG = s3GestPose;
  s3GestPose = function (q, c, l, u, t, Wd, look) {
    if (l.kind !== 'pockets') return baseG(q, c, l, u, t, Wd, look);
    const e = sst(u / .35);
    [1, -1].forEach(sd => armP(q, sd, lerp(0, -10, e), lerp(7, 13, e), lerp(10, 38, e), lerp(0, -12, e)));
    q[Q.spx] -= 2 * e; q[Q.nkx] += 2 * e;
    if (c.rig && c.rig.fing) { s3DuoFingers(c.rig, 0, 'fist', e * .7, 0); s3DuoFingers(c.rig, 1, 'fist', e * .7, 0); }
  };
}

// ---------------- idle business: a cinematic person never pulls out a phone, fidgets or reads on its own ----------------
// 46d's s3dBiz fills idle stretches with props and fidgets; for cinematic rigs an idle stretch is a small head turn (toward a
// nearby person, else a little to one side). Breathing, weight shifts, nods and blinks come from the live layer and 46g.
if (typeof s3dBiz === 'function') {
  const baseBiz = s3dBiz;
  s3dBiz = function (Wd, c, t0, t1, r, k, bs) {
    if (!c || !c.rig || c.rig.style !== 'cinematic') return baseBiz(Wd, c, t0, t1, r, k, bs);
    const q = s3PosAt(c, t0); let tg = null, nd = 3;
    Wd.chars.forEach(o => { if (o === c || o.kind !== 'person' || o.extra) return; const p = s3PosAt(o, t0), d = Math.hypot(p.x - q.x, p.z - q.z); if (d < nd && r() < .7) { nd = d; tg = { c: o, p: [p.x, p.z] }; } });
    if (!tg) { const a = q.yaw + (r() < .5 ? -1 : 1) * (.2 + r() * .35); tg = { p: [q.x + Math.sin(a) * 5, q.z + Math.cos(a) * 5] }; }
    c.looks.unshift({ t0, t1, tg, biz: true });
  };
}

// ---------------- composition: a cinematic medium / address / close shot crops at the waist by design ----------------
// 46d's s3Comp counts body points (hips, shoulders) outside the picture as framing faults; inside the 6:5 band that pushes the
// solver to high, looking-down angles. For cinematic-look worlds only, those crop points are not faults (the head safe area,
// head size, line of sight and wall checks still apply unchanged).
if (typeof s3Comp === 'function') {
  const baseComp = s3Comp;
  s3Comp = function (Wd, sh, tt, aspect, tcam, rays) {
    const r = baseComp(Wd, sh, tt, aspect, tcam, rays);
    if (r && Wd && Wd.look && Wd.look.cine && sh && /^(address|medium|close|over_shoulder)$/.test(sh.type)) r.frame = 0;
    return r;
  };
}

// ---------------- a lens that never stops (cinematic-look worlds only) ----------------
// 46d eases every camera move in and out, so a held cutaway reads as frozen at both ends (the motion gate measures lens
// speed / distance against 0.08 per second). In a cinematic world every shot also arcs slowly around its target, at a
// constant 0.12 rad/s in the shot's side direction (with 46d's own sweep), centred on the shot's middle. It is laid on the
// SOLVED lens path (46d's per-scene camAt, after the shot solver has placed the lens), which the renderer and the frame /
// motion reports all read; the solver itself never sees it (an arc fed back into the solver made it chase its own tail).
// Per shot the arc runs with the sweep, against it, or at half size: the first whose lens path stays out of every solid
// (+0.45 m); none clear: no arc (the solver's own path). Shots that glide in from the last one keep 46d's path.
if (typeof S3 === 'object' && S3) {
  const arcAt = (cp, a) => { const dx = cp.pos.x - cp.tgt.x, dz = cp.pos.z - cp.tgt.z, c = Math.cos(a), s_ = Math.sin(a), pos = cp.pos.clone(); pos.x = cp.tgt.x + dx * c - dz * s_; pos.z = cp.tgt.z + dx * s_ + dz * c; return pos; };
  const M = .45;   // clearance kept from every solid (46d's s3Collide lifts a lens within .35 of a box onto its top)
  const blocked = (Wd, pos, tgt) => (Wd.solids || []).some(b => !s3dEncl(b, tgt) && b.max.y > .5 && pos.x > b.min.x - M && pos.x < b.max.x + M && pos.z > b.min.z - M && pos.z < b.max.z + M && pos.y < b.max.y + M && pos.y > b.min.y - M);
  // indoors that lift puts the lens on top of a room wall, above the ceiling, looking at the ceiling's back (a grey frame no
  // gate sees): bring it back down inside the room and slide it toward its target until it clears every wall
  const unlift = (Wd, cp) => {
    const wall = (Wd.solids || []).find(b => b.max.y >= 2.4 && b.max.y < 8 && cp.tgt.y < b.max.y && !s3dEncl(b, cp.tgt) && cp.pos.y >= b.max.y - .01 && cp.pos.y < b.max.y + 1.2
      && cp.pos.x > b.min.x - .5 && cp.pos.x < b.max.x + .5 && cp.pos.z > b.min.z - .5 && cp.pos.z < b.max.z + .5);
    if (!wall) return cp;
    const pos = cp.pos.clone(); pos.y = Math.min(wall.max.y - .6, Math.max(cp.tgt.y + .25, .4));
    const dx = cp.tgt.x - pos.x, dz = cp.tgt.z - pos.z, L = Math.hypot(dx, dz) || 1;
    for (let i = 0; i < 60 && blocked(Wd, pos, cp.tgt) && Math.hypot(cp.tgt.x - pos.x, cp.tgt.z - pos.z) > .9; i++) { pos.x += dx / L * .05; pos.z += dz / L * .05; }
    return { ...cp, pos };
  };
  const worldOf = k => { try { const ch = s3Chains().find(c => c.scenes.some(x => x.i === +k)); return ch ? s3World(ch) : null; } catch (e) { return null; } };
  const wrap = (k, f) => {
    if (typeof f !== 'function' || f.__arc) return f;
    let Wd;
    const g = t => {
      const cp0 = f(t), sh = cp0 && cp0.sh;
      if (!cp0 || !cp0.pos || !cp0.tgt) return cp0;
      Wd = Wd || worldOf(k);
      if (!Wd || !Wd.look || !Wd.look.cine) return cp0;
      const cp = unlift(Wd, cp0);
      if (!sh || sh.still || sh.glide || /^(iso|top_down|insert)$/.test(sh.type || '')) return cp;
      const t0 = sh.t0 ?? t, dur = Math.max(.5, (sh.t1 ?? t) - t0), at = tt => clamp(.12 * (clamp((tt - t0) / dur, 0, 1) - .5) * dur, -.3, .3);   // rad
      if (sh._arcK == null) {
        const ts = [0, .06, .12, .2, .3, .4, .5, .6, .7, .8, .88, .94, 1].map(u => Math.min(t0 + u * dur, (sh.t1 ?? t) - 1e-3));
        const base = ts.map(tt => f(tt)).map(q => q && q.sh === sh && q.pos && q.tgt ? unlift(Wd, q) : null);
        sh._arcK = [1, -1, .5, -.5].find(kk => base.every((q, i) => !q || !blocked(Wd, arcAt(q, -(sh.side || 1) * kk * at(ts[i])), q.tgt))) || 0;
      }
      const a = -(sh.side || 1) * sh._arcK * at(t);   // -side: the same turn as 46d's glide / pan / orbit (az += side * ...), adding to them
      return a ? { ...cp, pos: arcAt(cp, a) } : cp;
    };
    g.__arc = true;
    return g;
  };
  const store = {};
  S3.camAtScene = new Proxy(store, { set(o, k, f) { o[k] = wrap(k, f); return true; } });
}

// ---------------- per-pixel shading for cinematic-look worlds ----------------
// 46e converts every lit material of a retro-family world to a per-vertex Lambert. In a cinematic-look world lit materials
// become per-pixel Standard instead (rough, no metal), keeping 46e's colour post (levels, grade, grain); unlit ones go to 46e.
if (typeof s3LookMat === 'function') {
  const baseLM = s3LookMat;
  s3LookMat = function (T3, src, Wd, isChar) {
    const L = Wd && Wd.look;
    if (!L || !L.cine || L.family !== 'retro' || !src || src.isMeshBasicMaterial || src.isShaderMaterial) return baseLM(T3, src, Wd, isChar);
    const ck = 'cinePh|' + src.uuid + (isChar ? '|c' : ''), cache = S3.lookMats || (S3.lookMats = new Map()); let m = cache.get(ck); if (m) return m;
    s3LookU(T3);
    m = new T3.MeshStandardMaterial({ color: src.color ? src.color.clone() : new T3.Color('#ffffff'), map: src.map || null, roughness: isChar ? .72 : .86, metalness: 0, flatShading: !!src.flatShading });
    m.onBeforeCompile = s3LookRxInject(false); m.customProgramCacheKey = () => 's3rxPh';
    ['side', 'transparent', 'opacity', 'depthWrite', 'depthTest', 'alphaTest', 'vertexColors', 'visible', 'polygonOffset', 'polygonOffsetFactor', 'polygonOffsetUnits'].forEach(k => { if (src[k] !== undefined) m[k] = src[k]; });
    m.userData.rx = 1; m.userData.src = src; cache.set(ck, m); return m;
  };
}

// ---------------- cinematic lighting (cinematic-look worlds only) ----------------
// warm key with soft shadow maps (characters and furniture shadow the floor and walls; in interiors the room's own big shell
// pieces don't, so the key reads as light from the room's windows and lamps), a cool hemisphere fill, a cool rim light set
// behind the subject every frame (from the lens's point of view), a little more contact shadow. Sets may give Wd.cutKeyDir.
function s3CutLightFrame(Wd) {
  const T3 = window.THREE; if (!T3 || !Wd.look || !Wd.look.cine || !Wd.key || !Wd.hemi) return;
  if (!Wd._cutLit) {
    Wd._cutLit = 1;
    const interior = typeof S3SET_INTERIOR !== 'undefined' && S3SET_INTERIOR.has(Wd.setKind), night = !!(Wd.tod && Wd.tod.stars);
    if (Wd.cutKeyDir) Wd.keyDir.set(...Wd.cutKeyDir).normalize();
    Wd.key.color.lerp(new T3.Color(night ? '#ffc58a' : '#ffd8a8'), .75); Wd.key.intensity *= interior ? 1.55 : 1.25;
    Wd.hemi.color.lerp(new T3.Color(night ? '#6a7aa8' : '#a6bad6'), .55); Wd.hemi.groundColor.lerp(new T3.Color('#463a34'), .5); Wd.hemi.intensity *= interior ? .62 : .7;
    Wd.key.shadow.radius = 3; Wd.key.shadow.bias = -.0004; Wd.key.shadow.normalBias = .03;
    if (Wd.key.shadow.mapSize.x < 2048) { Wd.key.shadow.mapSize.set(2048, 2048); if (Wd.key.shadow.map) { Wd.key.shadow.map.dispose(); Wd.key.shadow.map = null; } }
    if (interior) {   // the shell (floor, walls, ceiling) never blocks the key; everything smaller still casts
      const bb = new T3.Box3(), v = new T3.Vector3();
      Wd.scene.traverse(o => { if (!o.isMesh || !o.castShadow || o.userData.s3face) return; bb.setFromObject(o); bb.getSize(v); if (Math.max(v.x, v.y, v.z) > 4.5 && Math.min(v.x, v.y, v.z) < .6) o.castShadow = false; });
    }
    const rim = new T3.DirectionalLight(new T3.Color(night ? '#9fb4ff' : '#e6eeff'), interior ? 1.1 : .85); rim.castShadow = false;
    Wd.scene.add(rim); Wd.scene.add(rim.target); Wd._cutRim = rim;
  }
  const cam = typeof S3F !== 'undefined' && S3F.cam, rim = Wd._cutRim; if (!cam || !rim) return;
  const d = cam.getWorldDirection(new T3.Vector3()); d.y = 0; if (d.lengthSq() < 1e-6) d.set(0, 0, -1); d.normalize();
  rim.target.position.set(0, 0, 0); rim.position.set(d.x * 10 + d.z * 3, 7, d.z * 10 - d.x * 3); rim.target.updateMatrixWorld();
  // a soft camera-side fill on the speaker's face (a little to one side, a little above), so a face is never flat or backlit
  if (!Wd._cutFill) { Wd._cutFill = new T3.PointLight(new T3.Color('#fff0e2'), 0, 2.8, 2); Wd._cutFill.castShadow = false; Wd.scene.add(Wd._cutFill); }
  const fl = Wd._cutFill; let who = null, best = 1e9;
  for (const c of Wd.chars) { const R = c.rig; if (!R || R.style !== 'cinematic' || !R.root.visible || c.extra) continue; const fs = R.face && R.face.fs; const hp = R.head.getWorldPosition(new T3.Vector3()); const v = hp.clone().sub(cam.position), dd = v.length(); const ang = v.normalize().dot(cam.getWorldDirection(new T3.Vector3())); if (ang < .8) continue; const sc = dd * (fs && fs.spk ? .3 : 1) * (2 - ang); if (sc < best) { best = sc; who = hp; } }
  if (!who) { fl.intensity = 0; return; }
  const tc = cam.position.clone().sub(who); tc.y = 0; tc.normalize(); const side = new T3.Vector3(tc.z, 0, -tc.x);
  fl.position.copy(who).addScaledVector(tc, .95).addScaledVector(side, .35); fl.position.y += .28; fl.intensity = 1.5;
}

// read-only view for tests / QA harnesses (no behaviour)
if (typeof window !== 'undefined') window.__s3cut = { frameRect: s3CutFrameRect, aspect: s3CutAspect, outfits: Object.keys(S3_CUT_OUTFIT), hairs: Object.keys(S3_CUT_HAIRS) };
