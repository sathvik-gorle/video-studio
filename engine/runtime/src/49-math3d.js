// ---------- math3d: 3D math visuals in the chalk look (prefix m3) — surface3d vectors3d neural_net3d points3d curve3d ----------
// Same contract as 48-mathshort.js: compact data -> generated (or authored) `steps` -> snapshots, one scene plays a window
// of them ("span"/"from"/"to"/"cues"), and each step's motion ends on the narration word that names it (msClock). The
// shared layout (title, readout, stage, state line, note, text morphs) is msFrame's; the stage shows a WebGL picture
// instead of an SVG diagram, and every label is an SVG overlay projected from 3D so text stays vector-crisp.
//
// Rendering: three.js (the vendored r187 file, loaded through model3d's hardened loadScript, never from the spec) with ONE
// shared WebGL context and ONE shared scene of dynamic batches; each visual renders its frame into the shared context
// (super-sampled, MSAA on) and copies it into its own 2D canvas, so scenes cross-fade and seek independently. Lines are
// screen-space ribbons (constant pixel width, depth-tested, colour faded toward the background with depth), points are
// sphere impostors (alpha-to-coverage edges), fills are depth-sorted by draw order (floor -> surface fill -> lines ->
// translucent planes -> dots -> additive glow). Every frame is a pure function of time: camera, draw-on, pulses, noise
// (seeded) — no requestAnimationFrame state, no Math.random, no Date.
// All spec values are untrusted: numbers are clamped, enums whitelisted, colours go through msC, text is escaped.
const M3_TYPES = ['surface3d', 'vectors3d', 'neural_net3d', 'points3d', 'curve3d'];
const M3 = { err: null, R: null, warned: new Set(), probe: [], cols: new Map() };
window.__m3Probe = M3.probe;   // tests: per visual, the last frame's stage / subject / label rectangles (page px)
const m3warn = m => { if (!M3.warned.has(m)) { M3.warned.add(m); (window.__errors || []).push('math3d: ' + m); } };
const m3Visuals = () => { const out = []; const walk = sc => { const v = sc && sc.visual; if (v && M3_TYPES.includes(v.type)) out.push(v); }; (SPEC.scenes || []).forEach(walk); (SPEC.chapters || []).forEach(c => asArr(c && c.scenes).forEach(walk)); return out; };
PRELOAD.push(async () => {
  if (!m3Visuals().length) return;
  try { if (!(window.THREE && window.THREE.BufferGeometry)) await (window.__s3load = window.__s3load || loadScript(M3D_LIB)); }
  catch (e) { M3.err = `three.js missing (${M3D_LIB}) — rebuild with \`studio build\``; m3warn(M3.err); return; }
  if (!window.THREE || !window.THREE.LineMaterial) { M3.err = 'the vendored three.js build is too old for math3d'; m3warn(M3.err); }
});

// ---------- small math ----------
const m3n = (x, d, lo, hi) => { const v = typeof x === 'number' ? x : (typeof x === 'string' && x.trim() !== '' ? msNum(x, NaN) : NaN); return clamp(Number.isFinite(v) ? v : d, lo, hi); };
const m3i = (x, d, lo, hi) => Math.round(m3n(x, d, lo, hi));
const m3e = (x, ok, d) => ok.includes(x) ? x : d;      // enum whitelist
const m3v3 = (a, d = [0, 0, 0], lim = 50) => { a = asArr(a); return [0, 1, 2].map(i => m3n(a[i], d[i], -lim, lim)); };
const V3 = {
  add: (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]], sub: (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]],
  mul: (a, k) => [a[0] * k, a[1] * k, a[2] * k], dot: (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2],
  cross: (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]],
  len: a => Math.hypot(a[0], a[1], a[2]), lerp: (a, b, t) => [lerp(a[0], b[0], t), lerp(a[1], b[1], t), lerp(a[2], b[2], t)],
  norm: a => { const L = Math.hypot(a[0], a[1], a[2]) || 1; return [a[0] / L, a[1] / L, a[2] / L]; },
};
const M3x = {   // 3x3 matrices as flat row-major arrays
  I: () => [1, 0, 0, 0, 1, 0, 0, 0, 1],
  of: (m, d = M3x.I()) => { const a = asArr(m); if (a.length === 3 && a.every(r => Array.isArray(r))) return [0, 1, 2].flatMap(i => [0, 1, 2].map(j => m3n(asArr(a[i])[j], d[i * 3 + j], -20, 20))); if (a.length === 9) return a.map((x, i) => m3n(x, d[i], -20, 20)); return d.slice(); },
  ap: (M, v) => [M[0] * v[0] + M[1] * v[1] + M[2] * v[2], M[3] * v[0] + M[4] * v[1] + M[5] * v[2], M[6] * v[0] + M[7] * v[1] + M[8] * v[2]],
  det: M => M[0] * (M[4] * M[8] - M[5] * M[7]) - M[1] * (M[3] * M[8] - M[5] * M[6]) + M[2] * (M[3] * M[7] - M[4] * M[6]),
  lerp: (A, B, t) => A.map((x, i) => lerp(x, B[i], t)),
  mul: (A, B) => [0, 1, 2].flatMap(i => [0, 1, 2].map(j => A[i * 3] * B[j] + A[i * 3 + 1] * B[3 + j] + A[i * 3 + 2] * B[6 + j])),
};
// real eigen-pairs of a 3x3 (characteristic cubic, then the null space by cross products of rows); unit vectors
function m3Eigen(M) {
  const [a, b, c, d, e, f, g, h, i] = M;
  const p2 = -(a + e + i), p1 = a * e - b * d + a * i - c * g + e * i - f * h, p0 = -M3x.det(M);
  // x³ + p2 x² + p1 x + p0 = 0
  const q = (3 * p1 - p2 * p2) / 9, r = (9 * p2 * p1 - 27 * p0 - 2 * p2 * p2 * p2) / 54, D = q * q * q + r * r, roots = [];
  if (D <= 1e-12) { const th = Math.acos(clamp(r / Math.sqrt(Math.max(1e-30, -q * q * q)), -1, 1)), m = 2 * Math.sqrt(Math.max(0, -q)); for (let k = 0; k < 3; k++) roots.push(m * Math.cos((th + 2 * Math.PI * k) / 3) - p2 / 3); }
  else { const s = Math.cbrt(r + Math.sqrt(D)), t = Math.cbrt(r - Math.sqrt(D)); roots.push(s + t - p2 / 3); }
  const out = [];
  roots.sort((x, y) => Math.abs(y) - Math.abs(x)).forEach(l => {
    const R = [[a - l, b, c], [d, e - l, f], [g, h, i - l]]; let best = null, bl = 1e-9;
    for (const [u, w] of [[0, 1], [0, 2], [1, 2]]) { const x = V3.cross(R[u], R[w]), L = V3.len(x); if (L > bl) { bl = L; best = x; } }
    if (!best) { // repeated root: any vector orthogonal to the rows' span
      const r0 = R.find(x => V3.len(x) > 1e-9); best = r0 ? V3.cross(r0, Math.abs(r0[0]) < .9 ? [1, 0, 0] : [0, 1, 0]) : [1, 0, 0];
    }
    const v = V3.norm(best); if (v[0] + v[1] + v[2] < 0) v.forEach((x, k) => v[k] = -x);
    if (!out.some(o => Math.abs(V3.dot(o.v, v)) > .999)) out.push({ l, v });
  });
  return out;
}
// symmetric 3x3 eigen (Jacobi), descending eigenvalues
function m3SymEig(S) {
  const A = [[S[0], S[1], S[2]], [S[3], S[4], S[5]], [S[6], S[7], S[8]]], Vm = [[1, 0, 0], [0, 1, 0], [0, 0, 1]];
  for (let sweep = 0; sweep < 30; sweep++) {
    let off = Math.abs(A[0][1]) + Math.abs(A[0][2]) + Math.abs(A[1][2]); if (off < 1e-12) break;
    for (const [p, q] of [[0, 1], [0, 2], [1, 2]]) {
      if (Math.abs(A[p][q]) < 1e-15) continue;
      const th = .5 * Math.atan2(2 * A[p][q], A[q][q] - A[p][p]), c = Math.cos(th), s = Math.sin(th);
      for (let k = 0; k < 3; k++) { const x = A[k][p], y = A[k][q]; A[k][p] = c * x - s * y; A[k][q] = s * x + c * y; }
      for (let k = 0; k < 3; k++) { const x = A[p][k], y = A[q][k]; A[p][k] = c * x - s * y; A[q][k] = s * x + c * y; }
      for (let k = 0; k < 3; k++) { const x = Vm[k][p], y = Vm[k][q]; Vm[k][p] = c * x - s * y; Vm[k][q] = s * x + c * y; }
    }
  }
  return [0, 1, 2].map(k => ({ l: A[k][k], v: V3.norm([Vm[0][k], Vm[1][k], Vm[2][k]]) })).sort((x, y) => y.l - x.l)
    .map(o => { if (o.v[0] + o.v[1] + o.v[2] < 0) o.v = V3.mul(o.v, -1); return o; });
}
// seeded randomness (mulberry32) + normal deviates; every random thing in a visual comes from here
function m3Rng(seed) { let a = (seed >>> 0) || 1; const u = () => { a = (a + 0x6D2B79F5) >>> 0; let t = a; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; u.n = () => { const x = Math.max(1e-12, u()), y = u(); return Math.sqrt(-2 * Math.log(x)) * Math.cos(2 * Math.PI * y); }; return u; }
const m3Hide = (o, k, val) => { Object.defineProperty(o, k, { value: val, enumerable: false, writable: true }); return o; };   // kept out of msSnap's JSON clones

// ---------- colours: palette roles / #hex only (msC), resolved through the theme's CSS variables ----------
function m3Rgb(role, el) {
  const s = msC(role);
  let key = s; if (M3.cols.has(key)) return M3.cols.get(key);
  let str = s; const m = /^var\((--[a-z0-9-]+)\)$/.exec(s);
  if (m) str = getComputedStyle(el || stage).getPropertyValue(m[1]).trim();
  let out = [.92, .92, .89];
  let h = /^#([0-9a-f]{3,8})$/i.exec(str);
  if (h) { let x = h[1]; if (x.length <= 4) x = [...x].map(c => c + c).join(''); out = [0, 2, 4].map(i => parseInt(x.slice(i, i + 2), 16) / 255); }
  else { const r = /rgba?\(([\d.]+)[ ,]+([\d.]+)[ ,]+([\d.]+)/.exec(str); if (r) out = [+r[1] / 255, +r[2] / 255, +r[3] / 255]; }
  if (str) M3.cols.set(key, out);
  return out;
}
const m3Mix = (a, b, t) => [lerp(a[0], b[0], t), lerp(a[1], b[1], t), lerp(a[2], b[2], t)];
const m3A = (c, a = 1) => [c[0], c[1], c[2], a];

// ---------- the shared renderer + dynamic batches ----------
const M3_VS_LINE = `
uniform vec2 uRes; uniform float uSS; uniform float uBias; uniform vec3 uBg; uniform vec3 uFog;
attribute vec3 aB; attribute vec4 aSW; attribute vec4 aCol;
varying vec4 vCol;
void main() {
  vec4 mA = modelViewMatrix * vec4(position, 1.0), mB = modelViewMatrix * vec4(aB, 1.0);
  vec4 cA = projectionMatrix * mA, cB = projectionMatrix * mB;
  vec2 sA = cA.xy / cA.w * uRes * .5, sB = cB.xy / cB.w * uRes * .5;
  vec2 d = sB - sA; float L = length(d); d = L > 1e-4 ? d / L : vec2(1.0, 0.0);
  vec2 n = vec2(-d.y, d.x);
  bool atB = aSW.y > .5;
  vec4 c = atB ? cB : cA;
  float hw = aSW.z * .5 * uSS;
  vec2 off = n * aSW.x * hw + d * (atB ? 1.0 : -1.0) * aSW.w * hw;
  c.xy += off / (uRes * .5) * c.w;
  c.z -= uBias * c.w;
  gl_Position = c;
  float depth = atB ? -mB.z : -mA.z;
  float f = smoothstep(uFog.x, uFog.y, depth) * uFog.z;
  vCol = vec4(mix(aCol.rgb, uBg, f), aCol.a);
}`;
const M3_FS_FLAT = `
uniform float uAlpha;
varying vec4 vCol;
void main() { float a = vCol.a * uAlpha; gl_FragColor = vec4(vCol.rgb * a, a); }`;
const M3_VS_TRI = `
uniform vec3 uBg; uniform vec3 uFog; uniform float uBias;
attribute vec4 aCol;
varying vec4 vCol;
void main() {
  vec4 m = modelViewMatrix * vec4(position, 1.0);
  gl_Position = projectionMatrix * m; gl_Position.z -= uBias * gl_Position.w;
  float f = smoothstep(uFog.x, uFog.y, -m.z) * uFog.z;
  vCol = vec4(mix(aCol.rgb, uBg, f), aCol.a);
}`;
const M3_VS_DOT = `
uniform vec3 uBg; uniform vec3 uFog; uniform float uPxW; uniform float uBias;
attribute vec4 aC; attribute float aR; attribute vec4 aCol;
varying vec2 vUv; varying vec4 vCol; varying float vKind;
void main() {
  vec4 m = modelViewMatrix * vec4(position, 1.0);
  float r = aR + aC.w * (-m.z) * uPxW;
  m.xy += aC.xy * r * 1.04;
  gl_Position = projectionMatrix * m; gl_Position.z -= uBias * gl_Position.w;
  vUv = aC.xy * 1.04; vKind = aC.z;
  float f = smoothstep(uFog.x, uFog.y, -m.z) * uFog.z * .8;
  vCol = vec4(mix(aCol.rgb, uBg, f), aCol.a);
}`;
const M3_FS_DOT = `
uniform float uAlpha;
varying vec2 vUv; varying vec4 vCol; varying float vKind;
void main() {
  float r = length(vUv); float aa = max(fwidth(r), 1e-4);
  float edge = 1.0 - smoothstep(1.0 - aa, 1.0 + aa * .5, r);
  if (edge <= 0.0) discard;
  vec3 col = vCol.rgb; float a = vCol.a * uAlpha;
  if (vKind < .5) {          // shaded sphere impostor
    vec3 n = vec3(vUv, sqrt(max(0.0, 1.0 - r * r)));
    vec3 L = normalize(vec3(-.45, .55, .75));
    float l = .5 + .5 * max(0.0, dot(n, L));
    float sp = pow(max(0.0, dot(reflect(-L, n), vec3(0.0, 0.0, 1.0))), 22.0) * .45;
    col = col * l + vec3(sp);
    float rim = smoothstep(.78, 1.0, r); col = mix(col, col * .55, rim * .6);
  } else if (vKind < 1.5) {  // flat disc with a darker rim
    col = mix(col, col * .62, smoothstep(.74 - aa, .74 + aa, r));
  } else if (vKind < 2.5) {  // ring
    edge *= smoothstep(.70 - aa, .70 + aa, r);
  }
  gl_FragColor = vec4(col, a * edge);
}`;
const M3_FS_HALO = `
uniform float uAlpha;
varying vec2 vUv; varying vec4 vCol; varying float vKind;
void main() { float r2 = dot(vUv, vUv); if (r2 >= 1.0) discard; float g = exp(-r2 * 4.0) * (1.0 - r2) * vCol.a * uAlpha; gl_FragColor = vec4(vCol.rgb * g, g); }`;

function m3Renderer() {
  if (M3.R || M3.err) return M3.R;
  const T3 = window.THREE;
  if (!T3 || !T3.BufferGeometry || !T3.LineMaterial) { M3.err = 'three.js not loaded'; m3warn(M3.err); return null; }
  try {
    const SM = Object.getPrototypeOf(T3.LineMaterial.prototype).constructor;   // ShaderMaterial (the vendored build exports LineMaterial, which extends it)
    if (!SM || !SM.prototype || !new SM().isShaderMaterial) throw new Error('ShaderMaterial unavailable');
    const cv = document.createElement('canvas'); cv.width = 16; cv.height = 16;
    const r = new T3.WebGLRenderer({ canvas: cv, antialias: true, alpha: true, premultipliedAlpha: true, preserveDrawingBuffer: true, powerPreference: 'high-performance' });
    r.setPixelRatio(1); r.setSize(16, 16, false); r.setClearColor(0x000000, 0); r.sortObjects = false; r.__w = 16; r.__h = 16;
    const U = { uRes: { value: new T3.Vector2(1, 1) }, uSS: { value: 1 }, uBg: { value: new T3.Vector3(.04, .04, .05) }, uFog: { value: new T3.Vector3(1, 2, 0) }, uPxW: { value: .001 } };
    const mat = (vs, fs, o = {}) => new SM({ vertexShader: vs, fragmentShader: fs, side: T3.DoubleSide, depthTest: o.depthTest !== false, depthWrite: o.depthWrite !== false, transparent: !!o.transparent,
      blending: o.blend ?? 1, premultipliedAlpha: true, alphaToCoverage: !!o.a2c, polygonOffset: !!o.po, polygonOffsetFactor: o.po ? o.po[0] : 0, polygonOffsetUnits: o.po ? o.po[1] : 0,
      uniforms: { uRes: U.uRes, uSS: U.uSS, uBg: U.uBg, uFog: U.uFog, uPxW: U.uPxW, uBias: { value: o.bias ?? 0 }, uAlpha: { value: 1 } } });
    const scene = new T3.Scene();
    const B = {};
    let order = 0;
    const add = (name, kind, m) => { B[name] = m3Batch(T3, kind, m); B[name].mesh.renderOrder = order++; scene.add(B[name].mesh); };
    // draw order = depth layering (see header)
    add('floor', 'line', mat(M3_VS_LINE, M3_FS_FLAT, { bias: 0 }));
    add('shadow', 'dot', mat(M3_VS_DOT, M3_FS_DOT, { a2c: true, bias: 0 }));   // floor shadows (dynamic)
    add('fill', 'tri', mat(M3_VS_TRI, M3_FS_FLAT, { transparent: true, po: [1, 2] }));
    add('wire', 'line', mat(M3_VS_LINE, M3_FS_FLAT, { bias: .00012 }));
    add('lines', 'line', mat(M3_VS_LINE, M3_FS_FLAT, { bias: .0003 }));
    add('dots', 'dot', mat(M3_VS_DOT, M3_FS_DOT, { a2c: true, bias: .0004 }));
    add('glass', 'tri', mat(M3_VS_TRI, M3_FS_FLAT, { transparent: true, depthWrite: false }));
    add('top', 'line', mat(M3_VS_LINE, M3_FS_FLAT, { bias: .0006 }));   // arrows and highlights over the glass
    add('glow', 'line', mat(M3_VS_LINE, M3_FS_FLAT, { transparent: true, depthWrite: false, blend: 2, bias: .0006 }));
    add('halo', 'dot', mat(M3_VS_DOT, M3_FS_HALO, { transparent: true, depthWrite: false, blend: 2, bias: .0006 }));
    const cam = new T3.PerspectiveCamera(30, 1, .1, 100); cam.up.set(0, 0, 1);
    M3.R = { T3, r, U, scene, B, cam, maxSamples: r.capabilities.maxSamples };
  } catch (e) { M3.err = 'WebGL is not available (' + (e && e.message || e) + ')'; m3warn(M3.err); }
  return M3.R;
}
// A batch: preallocated attribute arrays, refilled per frame (or kept while its content key is unchanged)
function m3Batch(T3, kind, material) {
  const per = kind === 'tri' ? 3 : 4, layout = kind === 'line' ? { position: 3, aB: 3, aSW: 4, aCol: 4 } : kind === 'dot' ? { position: 3, aC: 4, aR: 1, aCol: 4 } : { position: 3, aCol: 4 };
  const B = { kind, n: 0, cap: 0, key: null, mesh: null, geo: null, A: {} };
  const alloc = cap => {
    if (B.geo) B.geo.dispose();
    const g = new T3.BufferGeometry();
    for (const [k, w] of Object.entries(layout)) { const a = new T3.Float32BufferAttribute(new Float32Array(cap * per * w), w); a.setUsage(T3.DynamicDrawUsage); g.setAttribute(k, a); B.A[k] = a.array; }
    if (kind !== 'tri') { const I = new Uint32Array(cap * 6); for (let q = 0; q < cap; q++) { const o = q * 4; I.set([o, o + 1, o + 2, o + 2, o + 1, o + 3], q * 6); } const BA = Object.getPrototypeOf(T3.Float32BufferAttribute); g.setIndex(new BA(I, 1)); }   // BufferAttribute (parent class of the exported one)
    B.geo = g; B.cap = cap; if (B.mesh) B.mesh.geometry = g;
  };
  alloc(kind === 'tri' ? 4096 : 2048);
  B.mesh = new T3.Mesh(B.geo, material); B.mesh.frustumCulled = false;
  B.grow = need => { if (need <= B.cap) return; const keep = {}; for (const k in B.A) keep[k] = B.A[k].slice(0, B.n * per * layout[k]); let c = B.cap; while (c < need) c *= 2; alloc(c); for (const k in keep) B.A[k].set(keep[k]); };
  B.reset = () => { B.n = 0; };
  B.commit = () => {
    const cnt = B.n * per;
    for (const k in layout) { const a = B.geo.getAttribute(k); a.clearUpdateRanges && a.clearUpdateRanges(); if (a.addUpdateRange) a.addUpdateRange(0, Math.max(1, cnt * layout[k])); a.needsUpdate = true; }
    B.geo.setDrawRange(0, kind === 'tri' ? cnt : B.n * 6);
    B.mesh.visible = B.n > 0;
  };
  return B;
}
// line segment (ribbon) A->B: colour [r,g,b,a], width in design px; cap 1 = square ends (joins close), 0 = flat
function m3Seg(B, a, b, c, w, cap = 1) {
  if (B.n >= B.cap) B.grow(B.n + 1);
  const q = B.n++, P = B.A.position, Q = B.A.aB, S = B.A.aSW, C = B.A.aCol;
  for (let v = 0; v < 4; v++) {
    const o = (q * 4 + v), atB = v >= 2;
    P[o * 3] = a[0]; P[o * 3 + 1] = a[1]; P[o * 3 + 2] = a[2]; Q[o * 3] = b[0]; Q[o * 3 + 1] = b[1]; Q[o * 3 + 2] = b[2];
    S[o * 4] = v % 2 ? 1 : -1; S[o * 4 + 1] = atB ? 1 : 0; S[o * 4 + 2] = w; S[o * 4 + 3] = cap;
    const cc = Array.isArray(c[0]) ? c[atB ? 1 : 0] : c; C[o * 4] = cc[0]; C[o * 4 + 1] = cc[1]; C[o * 4 + 2] = cc[2]; C[o * 4 + 3] = cc[3] ?? 1;
  }
}
// arrowhead: a flat triangle in screen space from base (width hw px) to tip
function m3Head(B, base, tip, c, hw) {
  if (B.n >= B.cap) B.grow(B.n + 1);
  const q = B.n++, P = B.A.position, Q = B.A.aB, S = B.A.aSW, C = B.A.aCol;
  for (let v = 0; v < 4; v++) {
    const o = q * 4 + v, atB = v >= 2;
    P[o * 3] = base[0]; P[o * 3 + 1] = base[1]; P[o * 3 + 2] = base[2]; Q[o * 3] = tip[0]; Q[o * 3 + 1] = tip[1]; Q[o * 3 + 2] = tip[2];
    S[o * 4] = atB ? 0 : (v % 2 ? 1 : -1); S[o * 4 + 1] = atB ? 1 : 0; S[o * 4 + 2] = hw; S[o * 4 + 3] = 0;
    C[o * 4] = c[0]; C[o * 4 + 1] = c[1]; C[o * 4 + 2] = c[2]; C[o * 4 + 3] = c[3] ?? 1;
  }
}
// polyline: pts [[x,y,z]…]; col = [r,g,b,a] or fn(i, u) -> colour; reveal (0..1 of its length) draws it on
function m3Poly(B, pts, col, w, reveal = 1, o = {}) {
  const n = pts.length; if (n < 2 || reveal <= 0) return;
  let L = 0; const cum = [0]; for (let i = 1; i < n; i++) { L += V3.len(V3.sub(pts[i], pts[i - 1])); cum.push(L); }
  const stop = L * clamp(reveal), dash = o.dash;
  const cf = typeof col === 'function' ? col : () => col;
  for (let i = 1; i < n; i++) {
    if (cum[i - 1] >= stop) break;
    let a = pts[i - 1], b = pts[i];
    if (cum[i] > stop) b = V3.lerp(a, b, (stop - cum[i - 1]) / Math.max(1e-9, cum[i] - cum[i - 1]));
    if (dash && Math.floor(cum[i - 1] / dash) % 2 === 1) continue;
    m3Seg(B, a, b, [cf(i - 1, cum[i - 1] / (L || 1)), cf(i, cum[i] / (L || 1))], w, 1);
  }
}
// arrow a->b: shaft ribbon + a screen-facing head (world-space length m3Arrow.hk, at most 45 % of the arrow)
function m3Arrow(B, a, b, c, w, Bh = null, hk = m3Arrow.hk) {
  const d = V3.sub(b, a), L = V3.len(d); if (L < 1e-6) return;
  const hl = Math.min(hk, L * .45), base = V3.sub(b, V3.mul(d, hl / L));
  m3Seg(B, a, V3.lerp(a, base, .97), c, w, 1);
  m3Head(Bh || B, base, b, c, w * 2.6 + 9);
}
m3Arrow.hk = .26;   // world-space head length (set per frame from the subject's size)
function m3Tri(B, a, b, c, col) {
  if (B.n >= B.cap) B.grow(B.n + 1);
  const q = B.n++, P = B.A.position, C = B.A.aCol, cs = Array.isArray(col[0]) ? col : [col, col, col];
  [a, b, c].forEach((p, v) => { const o = q * 3 + v; P[o * 3] = p[0]; P[o * 3 + 1] = p[1]; P[o * 3 + 2] = p[2]; const cc = cs[v]; C[o * 4] = cc[0]; C[o * 4 + 1] = cc[1]; C[o * 4 + 2] = cc[2]; C[o * 4 + 3] = cc[3] ?? 1; });
}
const m3Quad = (B, a, b, c, d, col) => { m3Tri(B, a, b, c, col); m3Tri(B, a, c, d, col); };
// static batches keep their content while its key is unchanged (big surfaces are not refilled every frame)
const M3_STATIC = ['floor', 'fill', 'wire'];
function m3Static(B, key, fill) { B.used = true; if (B.key === key) return; B.reset(); fill(); B.key = key; B.dirty = true; }
// dot: kind 0 sphere, 1 flat disc, 2 ring, 3 halo; r world radius (+ px pixels, screen-constant)
function m3Dot(B, p, r, col, kind = 0, px = 0) {
  if (B.n >= B.cap) B.grow(B.n + 1);
  const q = B.n++, P = B.A.position, Cc = B.A.aC, R = B.A.aR, C = B.A.aCol;
  for (let v = 0; v < 4; v++) {
    const o = q * 4 + v;
    P[o * 3] = p[0]; P[o * 3 + 1] = p[1]; P[o * 3 + 2] = p[2];
    Cc[o * 4] = v % 2 ? 1 : -1; Cc[o * 4 + 1] = v >= 2 ? 1 : -1; Cc[o * 4 + 2] = kind; Cc[o * 4 + 3] = px;
    R[o] = r; C[o * 4] = col[0]; C[o * 4 + 1] = col[1]; C[o * 4 + 2] = col[2]; C[o * 4 + 3] = col[3] ?? 1;
  }
}

// ---------- camera: orbit keys (azimuth / elevation / subject box / zoom), fitted to the stage every frame ----------
// key: {az, el (degrees), box [x0,y0,z0,x1,y1,z1], zoom, fov, mx, my}. The distance is solved in closed form so every
// box corner projects inside the stage (with margins): d_i = z_i + max(|x_i|/(mx·tan fx), |y_i|/(my·tan fy)); a soft max
// over the corners keeps the dolly smooth when the limiting corner changes.
function m3Pose(key, aspect) {
  const az = key.az * D2R, el = clamp(key.el, -85, 85) * D2R, fov = key.fov || 30, ty = Math.tan(fov * D2R / 2), tx = ty * aspect;
  const u = [Math.cos(el) * Math.cos(az), Math.cos(el) * Math.sin(az), Math.sin(el)];
  const f = V3.mul(u, -1), r = V3.norm(V3.cross(f, [0, 0, 1])), up = V3.cross(r, f);
  const pts = key.pts, bb = m3BBox(pts), mx = key.mx ?? .9, my = key.my ?? .86, pw = 12;
  let ctr = key.tgt || [(bb[0] + bb[3]) / 2, (bb[1] + bb[4]) / 2, (bb[2] + bb[5]) / 2], d = 1;
  const solve = () => {
    let s = 0, dmax = 0;
    for (const P0 of pts) {
      const q = V3.sub(P0, ctr);
      const di = Math.max(1e-3, V3.dot(q, u) + Math.max(Math.abs(V3.dot(q, r)) / (mx * tx), Math.abs(V3.dot(q, up)) / (my * ty)));
      dmax = Math.max(dmax, di); s += Math.pow(di, pw);
    }
    return Math.max(dmax, Math.pow(s / pts.length, 1 / pw));   // ≥ the hard max: never clips
  };
  // centre the projected subject (its bounding box is rarely symmetric about its 3D centre), then fit the distance again
  for (let it = 0; it < 3; it++) {
    d = solve();
    let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
    for (const P0 of pts) { const q = V3.sub(P0, ctr), zc = Math.max(1e-3, d - V3.dot(q, u)), nx = V3.dot(q, r) / (zc * tx), ny = V3.dot(q, up) / (zc * ty); x0 = Math.min(x0, nx); x1 = Math.max(x1, nx); y0 = Math.min(y0, ny); y1 = Math.max(y1, ny); }
    if (key.tgt) break;
    ctr = V3.add(ctr, V3.add(V3.mul(r, (x0 + x1) / 2 * tx * d), V3.mul(up, (y0 + y1) / 2 * ty * d)));
  }
  d = solve() / Math.max(.2, key.zoom || 1);
  const rad = .5 * Math.hypot(bb[3] - bb[0], bb[4] - bb[1], bb[5] - bb[2]);
  return { pos: V3.add(ctr, V3.mul(u, d)), tgt: ctr, fov, d, rad, u };
}
const m3BBox = pts => { const b = [Infinity, Infinity, Infinity, -Infinity, -Infinity, -Infinity]; for (const q of pts) for (let i = 0; i < 3; i++) { b[i] = Math.min(b[i], q[i]); b[i + 3] = Math.max(b[i + 3], q[i]); } return b; };
const m3BoxPts = b => { const o = []; for (let i = 0; i < 8; i++) o.push([b[i & 1 ? 3 : 0], b[i & 2 ? 4 : 1], b[i & 4 ? 5 : 2]]); return o; };
// every key fits a point set; two keys with different counts are interpolated after up-sampling both (no point dropped)
function m3KeyNorm(K) { const pts = K.pts && K.pts.length ? K.pts : m3BoxPts(K.box || [-1, -1, -1, 1, 1, 1]); return { fov: 30, zoom: 1, ...K, pts }; }
const m3Up = (pts, n) => { if (pts.length === n) return pts; const o = []; for (let i = 0; i < n; i++) o.push(pts[Math.floor(i * pts.length / n)]); return o; };
const m3Wrap = a => { a = (a + 180) % 360; if (a < 0) a += 360; return a - 180; };
function m3KeyLerp(A, B, t) {
  if (t <= 0) return A; if (t >= 1) return B;
  const o = { az: A.az + m3Wrap(B.az - A.az) * t, el: lerp(A.el, B.el, t), fov: lerp(A.fov || 30, B.fov || 30, t), zoom: Math.exp(lerp(Math.log(A.zoom || 1), Math.log(B.zoom || 1), t)),
    pts: (n => { const pa = m3Up(A.pts, n), pb = m3Up(B.pts, n); return pa.map((q, i) => V3.lerp(q, pb[i], t)); })(Math.max(A.pts.length, B.pts.length)), mx: lerp(A.mx ?? .9, B.mx ?? .9, t), my: lerp(A.my ?? .86, B.my ?? .86, t), sway: lerp(A.sway ?? 13, B.sway ?? 13, t) };
  if (A.tgt || B.tgt) { const c0 = K => { const b = m3BBox(K.pts); return [(b[0] + b[3]) / 2, (b[1] + b[4]) / 2, (b[2] + b[5]) / 2]; }; o.tgt = V3.lerp(A.tgt || c0(A), B.tgt || c0(B), t); }
  return o;
}

// ---------- labels: an SVG overlay in stage pixels, projected from 3D ----------
// L.add(p3, text, {c, size, dx, dy, anchor, op, pri, font, italic}); placed at render time: clamped inside the stage,
// lower-priority labels fade (continuously) where they overlap higher-priority ones — no greedy re-placement, so no pops
function m3Labels() {
  const L = []; L.add = (p, text, o = {}) => { if (text == null || text === '' || (o.op ?? 1) <= .004) return; L.push({ p, text: msStr(text, 36), ...o }); }; return L;
}

// label text: escaped; "x_1" / "x_{ij}" become a lowered, smaller subscript
const M3_LSIZE = VERT ? 46 : 32, M3_LMIN = VERT ? 40 : 28;   // 3D label sizes (design px at 1080): default, minimum
let m3Ctx2 = null;
const m3TextW = (t, font) => { m3Ctx2 = m3Ctx2 || document.createElement('canvas').getContext('2d'); m3Ctx2.font = font; return m3Ctx2.measureText(t).width; };
const m3LabTxt = t => esc(t).replace(/_(\{([^}]{1,6})\}|([A-Za-z0-9]))/g, (m, a, b, c) => `<tspan baseline-shift="sub" style="font-size:72%">${b ?? c}</tspan>`);
// ---------- narration → steps, across the whole short ----------
// The scenes of a short that show this visual each carry a span (their share of the step list, by words). That gives
// every step a prior time; each step is then pinned to the spoken word that names it (msKeys / msHit — the 2D types'
// matching), searched near its prior and after the previous step's word. Unmatched steps are placed between their
// matched neighbours in proportion to their priors. A scene plays the steps whose motion starts inside it, each pinned
// (a cue time) so it ends on its word. Returns null without word timings (spans then decide alone).
function m3Sync(steps, v0, sc) {
  const W = [];
  (TL.captions || []).forEach(c => (c.words || []).forEach(w => { if (typeof w.s === 'number' && Number.isFinite(w.s)) W.push({ w: msNorm(w.w), s: w.s }); }));
  const scs = TL.scenes || [], mine = [];
  scs.forEach((t, i) => { const sv = (SPEC.scenes || [])[i] && SPEC.scenes[i].visual; if (sv && sv.type === v0.type && sv.title === v0.title && Array.isArray(sv.span) && sv.span.length === 2) mine.push({ a: t.start, b: t.start + t.dur, s0: m3n(sv.span[0], 0, 0, 1), s1: m3n(sv.span[1], 1, 0, 1) }); });
  if (W.length < 4 || !mine.length || !mine.some(m => Math.abs(m.a - (sc.start || 0)) < 1e-3)) return null;
  mine.sort((x, y) => x.a - y.a);
  const N = steps.length, lead = .6;
  // prior: where the spans put the middle of step i
  const prior = i => { const f = (i + .5) / N; let m = mine.find(q => f >= q.s0 && f < q.s1) || (f < mine[0].s0 ? mine[0] : mine[mine.length - 1]); const u = clamp((f - m.s0) / Math.max(1e-6, m.s1 - m.s0)); return m.a + u * (m.b - m.a); };
  const T = [], pr = [], pin = [], fq = new Map();
  W.forEach(w => fq.set(w.w, (fq.get(w.w) || 0) + 1));   // a word said once names its step; one said often ("point") is weak evidence
  // candidates: every spoken word that names step i, scored by how close it is to where the spans expect the step, how
  // rare the word is in the narration and whether it matches exactly
  const C = [];
  for (let i = 1; i < N; i++) {
    pr[i] = prior(i); C[i] = [];
    const keys = msKeys(steps[i]); if (!keys.size) continue;
    W.forEach(w => { if (Math.abs(w.s - pr[i]) > 12 || !msHit(keys, w.w)) return;
      // a phrase beats a lone word: +3 for every other key of the step spoken within 2 s
      const near = new Set(W.filter(u => Math.abs(u.s - w.s) < 2 && u.w !== w.w && msHit(keys, u.w)).map(u => u.w));
      const c = 10 - .4 * Math.abs(w.s - pr[i]) - 4 * Math.min(2, (fq.get(w.w) || 1) - 1) - (keys.has(w.w) ? 0 : 1.5) + 3 * Math.min(3, near.size); if (c > 0) C[i].push({ s: w.s, c }); });
  }
  // the best in-order assignment (each pinned step at least 0.45 s after the previous pinned one): a small DP
  const best = [];   // best[i][j] = {v, k, l}
  let top = { v: 0, i: -1, j: -1 };
  for (let i = 1; i < N; i++) { best[i] = C[i].map((cd, j) => { let o = { v: cd.c, k: -1, l: -1 };
      for (let k = 1; k < i; k++) C[k].forEach((ck, l) => { if (ck.s < cd.s - .45 && best[k][l].v + cd.c > o.v) o = { v: best[k][l].v + cd.c, k, l }; });
      if (o.v > top.v) top = { v: o.v, i, j }; return o; }); }
  for (let i = top.i, j = top.j; i >= 1 && j >= 0;) { T[i] = C[i][j].s; pin[i] = 1; const o = best[i][j]; i = o.k; j = o.l; }
  // the rest fall between their pinned neighbours, in proportion to the spans (the visual's start and end bound them)
  const end0 = mine[mine.length - 1].b, P0 = [mine[0].a, mine[0].a], PN = [end0, end0 - .3];
  for (let i = 1; i < N; i++) {
    if (pin[i]) continue;
    let a = i - 1; while (a >= 1 && !pin[a]) a--;
    let b = i + 1; while (b < N && !pin[b]) b++;
    const A = a >= 1 ? [pr[a], T[a]] : P0, B = b < N ? [pr[b], T[b]] : PN;
    T[i] = A[1] + (B[1] - A[1]) * clamp((pr[i] - A[0]) / Math.max(1e-6, B[0] - A[0]));
  }
  for (let i = 2; i < N; i++) if (T[i] < T[i - 1] + .45) T[i] = T[i - 1] + .45;
  const end = mine[mine.length - 1].b;
  // a scene plays the steps whose motion starts inside it (the last scene takes whatever is left)
  const me = mine.findIndex(m => Math.abs(m.a - (sc.start || 0)) < 1e-3), m = mine[me], isLast = me === mine.length - 1;
  const st = i => Math.min(T[i] - lead, end - .8);
  let from = 1; while (from < N && st(from) < m.a) from++;
  const nb = isLast ? m.b : Math.min(m.b, mine[me + 1].a);   // scenes can overlap (a cross-fade): the next one's start is the cut
  let to = from; while (to < N && (isLast || st(to) < nb)) to++;
  if (me === 0) from = 0;
  const cues = []; for (let i = Math.max(1, from); i < to; i++) cues.push(Math.max(.1, st(i) - m.a));
  return { from, to, cues, T };
}
// ---------- the frame wrapper (msFrame + a WebGL stage) ----------
// T: {init(v), gen(v, I), apply(s, d), draw(ctx), live?(v, s, sp, p, c), key(v, I, s) -> camera key}
function m3Mk(type, T) {
  return (root, v0, sc, ctx) => {
    const mo0 = (v0.motion && typeof v0.motion === 'object') ? v0.motion : {};
    // the 2D viewBox camera / emphasis layer of msFrame are SVG-only: off here (the 3D camera and our own emphasis replace them)
    const v = { ...v0, motion: { ...mo0, camera: 'off', emphasis: 'none' } };
    const I = T.init(v), D = Array.isArray(v.steps) && v.steps.length ? v.steps : T.gen(v, I);
    const steps = msSnap(I, D, (s, d, i) => T.apply(s, d, i, I));
    // narration → steps: each step is pinned to the spoken word that names it (m3Sync, across the whole short); without
    // word timings, a span plays step k when it covers k + 0.3 of the list (no step skipped or replayed)
    if (Array.isArray(v0.span) && v0.span.length === 2 && !Number.isInteger(v0.from) && !Number.isInteger(v0.to)) {
      const sy = m3Sync(steps, v0, sc);
      if (sy) { v.from = sy.from; v.to = sy.to; v.cues = sy.cues; }
      else { const N = steps.length, q = x => clamp(Math.round(m3n(x, 0, 0, 1) * N + .2), 0, N), a = q(v0.span[0]); v.from = a; v.to = m3n(v0.span[1], 1, 0, 1) >= 1 ? N : Math.max(a, q(v0.span[1])); }
      delete v.span;
    }
    let job = null;
    const upd = msFrame(root, v, sc, ctx, steps, (s, sp, p, praw, uid, lt, c) => { if (!c.scratch) job = { s, sp, p, praw, lt, c }; return ''; }, { live: T.live ? (v_, s, sp, p, c) => T.live(v, I, s, sp, p, c) : undefined, cls: 'm3-root m3-' + type });
    const box = root.querySelector('.ms-root');
    // (msFrame fits a long title to one line and gives the text under the stage one height for the whole scene, so the
    // stage never resizes mid-scene)
    const camEl = root.querySelector('.ms-cam');
    const cv = document.createElement('canvas'); cv.className = 'm3-cv'; camEl.insertBefore(cv, camEl.firstChild);
    const lab = svgEl('svg', { class: 'm3-lab' }, camEl);
    const g2 = cv.getContext('2d');
    const probe = { type, scene: ctx.id }; M3.probe.push(probe);
    // the opening (same rules as msFrame): teaser shows the finished state, un-draws, then draws the opening state on
    const mo = v.motion, first = !(sc.start > 0) && msWindow(steps, v)[0] === 0;
    const teaser = VERT && v.teaser !== false && first && steps.length > 2, intro = first && mo.create !== false;
    const iStart = teaser ? .25 : 0, iUn = teaser ? .45 : 0, iDraw = Math.min(1.5, Math.max(.8, (sc.dur || 4) * .3));
    const keys = new Map(), keyOf = i => { if (!keys.has(i)) keys.set(i, m3KeyNorm(T.key(v, I, steps[i] || steps[0]))); return keys.get(i); };
    const hero = steps.length - 1;
    const orbit = v.orbit === 'off' ? 'off' : v.orbit === 'spin' ? 'spin' : 'sway', rate = m3n(v.orbitRate, orbit === 'spin' ? 3 : 1, -8, 8);
    const ssWant = m3n(v.quality, 2, 1, 2.5);
    let fail = false;
    return lt => {
      job = null;
      upd(lt);
      if (REC || !job) return;
      const R = m3Renderer();
      if (!R) { if (!fail) { fail = true; h('div', 'm3-err', camEl, esc('3D unavailable — ' + (M3.err || 'no WebGL'))); } return; }
      const { s, sp, p, praw, c } = job;
      // stage size in layout px (a scene transform may scale the page rect)
      const rect = camEl.getBoundingClientRect(), sx = camEl.offsetWidth ? rect.width / camEl.offsetWidth : 1;
      const w = Math.max(8, rect.width / (sx || 1)), hgt = Math.max(8, rect.height / (sx || 1));
      const k = Math.min(W, H) / 1080, ss = ssWant;
      const rw = Math.max(8, Math.round(w * ss)), rh = Math.max(8, Math.round(hgt * ss));
      if (cv.width !== rw || cv.height !== rh) { cv.width = rw; cv.height = rh; }
      // intro draw-on progress (0..1) of everything in the picture
      let ia = 1;
      if (intro) ia = teaser && lt < iUn ? 1 - moSmooth(P(lt, iStart, iUn - iStart)) : P(lt, iUn, iDraw);
      // camera: chained step keys (each move ≥ 1.2 s, finishing before the scene ends), plus a slow sway / spin
      const dur = Math.max(.5, sc.dur || 4);
      const camAt = (kk, depth) => {
        if (kk < 0 || depth > 5) return keyOf(kk < 0 ? c.base : c.idx[kk]);
        const A1 = keyOf(c.idx[kk]), t0 = c.times[kk], room = Math.max(.35, ((kk + 1 < c.times.length ? c.times[kk + 1] : dur) - t0) * .96);
        const pc = moSmooth(P(lt, t0, Math.min(room, Math.max(c.durs[kk] * 1.25, 1.2)) + (kk + 1 < c.times.length ? .6 : 0) * 0));
        return pc >= 1 ? A1 : m3KeyLerp(camAt(kk - 1, depth + 1), A1, pc);
      };
      let K = (teaser && c.k < 0 && lt < iUn) ? keyOf(hero) : camAt(c.k, 0);
      const gt = c.gt || 0;
      const sway = orbit === 'off' ? 0 : orbit === 'spin' ? rate * gt : (K.sway ?? 13) * rate * Math.sin(2 * Math.PI * gt / 20);   // a full sway every 20 s: a held picture still visibly turns
      K = { ...K, az: K.az + sway, el: K.el + (orbit === 'off' ? 0 : 3 * Math.sin(2 * Math.PI * gt / 29 + 1)) };
      if (ia < 1) K.zoom = (K.zoom || 1) / (1 + .12 * (1 - moSmooth(ia)));   // a slow dolly in while it draws on
      const pose = m3Pose(K, w / hgt);
      const cam = R.cam; cam.fov = pose.fov; cam.aspect = w / hgt; cam.position.set(...pose.pos); cam.up.set(0, 0, 1); cam.lookAt(...pose.tgt);
      cam.near = Math.max(.02, pose.d - pose.rad * 2.2); cam.far = pose.d + pose.rad * 3 + 1; cam.updateProjectionMatrix(); cam.updateMatrixWorld();
      const bg = m3Rgb('bg', box);
      R.U.uBg.value.set(...bg); R.U.uRes.value.set(rw, rh); R.U.uSS.value = k * ss;
      R.U.uFog.value.set(pose.d - pose.rad * .35, pose.d + pose.rad * 1.25, m3n(v.fog, .62, 0, .9));
      R.U.uPxW.value = 2 * Math.tan(pose.fov * D2R / 2) / rh * ss;   // world per render px at depth 1 (× ss: px are design px)
      const Bt = R.B;
      for (const nm in Bt) { const b = Bt[nm]; b.mesh.material.uniforms.uAlpha.value = 1; if (M3_STATIC.includes(nm)) { b.used = false; b.dirty = false; } else { b.reset(); b.dirty = true; } }
      const labels = m3Labels();
      const col = r => m3Rgb(r, box);
      const X = { v, I, s, sp, p, praw, lt, c, ia, B: Bt, L: labels, col, bg, k, cam, pose, gt, scale: pose.rad, R };
      m3Arrow.hk = pose.rad * .075;
      try { T.draw(X); } catch (e) { if (!m3Mk.err) { m3Mk.err = 1; (window.__errors || []).push(`math3d ${type}: ${e.message}`); console.error(e); } }
      for (const nm of M3_STATIC) { const b = Bt[nm]; if (!b.used && (b.n || b.key != null)) { b.reset(); b.key = null; b.dirty = true; } }
      for (const nm in Bt) if (Bt[nm].dirty) Bt[nm].commit();
      // render into the shared context (grow-only), then copy the viewport into this scene's canvas
      const r = R.r; if (rw > r.__w || rh > r.__h) { r.__w = Math.max(rw, r.__w); r.__h = Math.max(rh, r.__h); r.setSize(r.__w, r.__h, false); }
      r.setViewport(0, 0, rw, rh); r.setScissor(0, 0, rw, rh); r.setScissorTest(true);
      r.clear(); r.render(R.scene, cam); r.setScissorTest(false);
      g2.clearRect(0, 0, rw, rh); g2.drawImage(r.domElement, 0, r.__h - rh, rw, rh, 0, 0, rw, rh);
      // labels
      const vec = new R.T3.Vector3(), place = [];
      const proj = q => { vec.set(q[0], q[1], q[2]).project(cam); return [(vec.x + 1) / 2 * w, (1 - vec.y) / 2 * hgt, vec.z]; };
      labels.sort((a, b) => (b.pri ?? 0) - (a.pri ?? 0));
      let out = '';
      const mono = /^[\d−\-+.,=() a-z|∇]*$/i;
      if (!M3.fam) { const cs = getComputedStyle(box); M3.fam = { serif: cs.getPropertyValue('--ms-serif').trim() || 'Georgia, serif', mono: cs.getPropertyValue('--ms-mono').trim() || 'monospace' }; }
      for (const Lb of labels) {
        const [px, py, pz] = proj(Lb.p); if (pz > 1 || !Number.isFinite(px)) continue;
        const size = Math.max(M3_LMIN, (Lb.size || M3_LSIZE)) * k;
        const serif = Lb.font !== 'mono' && !(Lb.font == null && mono.test(Lb.text) && /\d/.test(Lb.text));
        // the real ink width (measured with the same font), plus the outline stroke and an italic overhang
        const tw = m3TextW(String(Lb.text).replace(/_\{?([^}]{1,6})\}?/g, '$1'), `${Lb.italic ? 'italic ' : ''}400 ${size}px ${serif ? M3.fam.serif : M3.fam.mono}`) + size * (.24 + (Lb.italic ? .14 : 0)), th = size * 1.22;
        let anchor = Lb.anchor || 'middle';
        let x = px + (Lb.dx || 0) * k, y = py + (Lb.dy || 0) * k;
        // the anchor point of the measured box (the stroke half-width sits outside the glyphs on both sides)
        let x0 = (anchor === 'start' ? x : anchor === 'end' ? x - tw : x - tw / 2) - size * .06;
        const m = 12 * k; const cx0 = clamp(x0, m, Math.max(m, w - tw - m)); x += cx0 - x0; x0 = cx0;
        y = clamp(y, th / 2 + m, hgt - th / 2 - m);
        const hit = (yy, q) => Math.max(0, Math.min(x0 + tw, q.x + q.w) - Math.max(x0, q.x)) * Math.max(0, Math.min(yy + th / 2, q.y + q.h) - Math.max(yy - th / 2, q.y)) / (tw * th);
        const busy = yy => place.reduce((a, q) => a + (q.op > .05 ? hit(yy, q) : 0), 0);
        // a label that would mostly cover one already placed moves a line down or up (nearest free spot); only if none is
        // free does it fade where it is
        if (busy(y) > .3) for (const d of [1.05, -1.05, 2.1, -2.1]) { const yy = y + d * th; if (yy < th / 2 + m || yy > hgt - th / 2 - m) continue; if (busy(yy) <= .05) { y = yy; break; } }
        const rr = { x: x0, y: y - th / 2, w: tw, h: th };
        let op = (Lb.op ?? 1) * (T.occ ? T.occ(I, Lb.p, pose.pos) : 1);
        for (const q of place) { const ox = Math.max(0, Math.min(rr.x + rr.w, q.x + q.w) - Math.max(rr.x, q.x)), oy = Math.max(0, Math.min(rr.y + rr.h, q.y + q.h) - Math.max(rr.y, q.y)); const f = ox * oy / (rr.w * rr.h); if (f > 0) op *= clamp(1 - f * 2.2 * q.op); }
        if (op < .02) continue;
        place.push({ ...rr, op });
        out += `<text x="${msR(x)}" y="${msR(y)}" text-anchor="${anchor}" dominant-baseline="central" style="font:${Lb.italic ? 'italic ' : ''}400 ${msR(size)}px ${serif ? 'var(--ms-serif)' : 'var(--ms-mono)'};fill:${msC(Lb.c || 'fg')};opacity:${msOp(op)};paint-order:stroke;stroke:var(--bg);stroke-width:${msR(size * .22)}px;stroke-linejoin:round">${m3LabTxt(Lb.text)}</text>`;
      }
      const vb = `0 0 ${msR(w)} ${msR(hgt)}`; if (lab.__vb !== vb) { lab.__vb = vb; lab.setAttribute('viewBox', vb); }
      if (lab.__o !== out) { lab.__o = out; lab.innerHTML = out; }
      // probe (tests): subject box projected to page px, stage rect, label rects
      const pts = K.pts.map(proj);
      const toPage = (x, y) => [rect.left + x * sx, rect.top + y * sx];
      const [bx0, by0] = toPage(Math.min(...pts.map(q => q[0])), Math.min(...pts.map(q => q[1]))), [bx1, by1] = toPage(Math.max(...pts.map(q => q[0])), Math.max(...pts.map(q => q[1])));
      Object.assign(probe, { t: c.gt, stage: [rect.left, rect.top, rect.right, rect.bottom], subject: [bx0, by0, bx1, by1], labels: place.filter(q => q.op > .3).map(q => [...toPage(q.x, q.y), ...toPage(q.x + q.w, q.y + q.h)]),
        minLabelPx: labels.length ? Math.max(M3_LMIN, Math.min(...labels.map(L => L.size || M3_LSIZE))) * k : null, ss, size: [rw, rh], ia, az: K.az, el: K.el, d: pose.d });
    };
  };
}
// a shared list of the generated step captions (tests / director checks), like window.__msSteps
const M3_DEFS = {};
window.__m3Sync = (v, i) => { const T = M3_DEFS[v && v.type], I = T.init(v), D = T.gen(v, I), st = msSnap(I, D, (s, d, k) => T.apply(s, d, k, I)); return { keys: st.map(s => [...msKeys(s)]), sy: m3Sync(st, v, TL.scenes[i]) }; };   // tests
window.__m3Steps = v => { const T = M3_DEFS[v && v.type]; if (!T) return null; const I = T.init(v); const D = Array.isArray(v.steps) && v.steps.length ? v.steps : T.gen(v, I); return msSnap(I, D, (s, d, i) => T.apply(s, d, i, I)).map(s => ({ cap: s.cap, read: s.read, note: s.note, g: s.g, ...(T.facts ? T.facts(v, I, s) : {}) })); };

// =====================================================================================================
// surface3d — a loss surface z = f(x, y) (wire grid + shaded fill + floor contours) with balls doing gradient descent
// data: fn bowl|valley|saddle|two_minima|rosenbrock|ripples (a fixed whitelist — never a formula string), a, b, rot,
//   domain disc|square, height, grid, iters, lr, momentum, noise, seed, start [x,y], runs [{lr, momentum, noise, start,
//   color, label}] (≤ 4: step-size or optimiser comparisons), contours (true), az, el.
// steps: {it: n | [n per run], grad: 0|1|2, focus: 0|1, on: [0|1 per run], cap, read, note}
// =====================================================================================================
const M3_FN = {
  // 0.5·(a·u² + b·w²) in a frame rotated by rot
  bowl: { disc: 1, a: 1, b: 1, start: [-2.3, 1.2],
    f: (P, x, y) => { const u = P.cr * x + P.sr * y, w = -P.sr * x + P.cr * y; return .5 * (P.a * u * u + P.b * w * w); },
    g: (P, x, y) => { const u = P.cr * x + P.sr * y, w = -P.sr * x + P.cr * y, gu = P.a * u, gw = P.b * w; return [P.cr * gu - P.sr * gw, P.sr * gu + P.cr * gw]; } },
  // a saddle at the origin between two valleys (y = ±1.5): curving up along x, down along y
  saddle: { disc: 1, a: 1, b: .6, start: [-2.6, .03],
    f: (P, x, y) => { const Y = y / 1.5, q = Y * Y - 1; return .5 * P.a * x * x + P.b * q * q; },
    g: (P, x, y) => { const Y = y / 1.5, q = Y * Y - 1; return [P.a * x, P.b * 4 * q * Y / 1.5]; } },
  // a gentle bowl with two wells: a shallow local minimum and a deeper global one
  two_minima: { disc: 0, a: 1, b: 1, start: [-2.6, 2.2],
    f: (P, x, y) => { const e1 = Math.exp(-((x + 1.3) ** 2 + (y - .9) ** 2) / (2 * .75 * .75)), e2 = Math.exp(-((x - 1.3) ** 2 + (y + .8) ** 2) / (2 * .95 * .95)); return .045 * P.a * (x * x + y * y) - .9 * P.b * e1 - 1.6 * P.b * e2; },
    g: (P, x, y) => { const e1 = Math.exp(-((x + 1.3) ** 2 + (y - .9) ** 2) / (2 * .75 * .75)), e2 = Math.exp(-((x - 1.3) ** 2 + (y + .8) ** 2) / (2 * .95 * .95)); const k1 = .9 * P.b * e1 / (.75 * .75), k2 = 1.6 * P.b * e2 / (.95 * .95); return [.09 * P.a * x + k1 * (x + 1.3) + k2 * (x - 1.3), .09 * P.a * y + k1 * (y - .9) + k2 * (y + .8)]; } },
  // Rosenbrock's banana valley, scaled to the domain: (1 − X)² + b·(Y − X²)², X = x/1.5, Y = y/1.5; minimum at (1.5, 1.5)
  rosenbrock: { disc: 0, a: 1, b: 4, start: [-2.4, 2.6], sqrt: 1,
    f: (P, x, y) => { const X = x / 1.5, Y = y / 1.5; return P.a * (1 - X) ** 2 + P.b * (Y - X * X) ** 2; },
    g: (P, x, y) => { const X = x / 1.5, Y = y / 1.5; return [(-2 * P.a * (1 - X) - 4 * P.b * X * (Y - X * X)) / 1.5, 2 * P.b * (Y - X * X) / 1.5]; } },
  // a bowl with ripples: many small local minima, one global minimum at the centre
  ripples: { disc: 1, a: 1, b: 1, start: [-2.5, 1.6],
    f: (P, x, y) => .06 * P.a * (x * x + y * y) + .32 * P.b * (2 - Math.cos(2.4 * x) - Math.cos(2.4 * y)),
    g: (P, x, y) => [.12 * P.a * x + .32 * P.b * 2.4 * Math.sin(2.4 * x), .12 * P.a * y + .32 * P.b * 2.4 * Math.sin(2.4 * y)] },
};
const M3_FN_ALIAS = { valley: 'bowl', elongated: 'bowl', elongated_bowl: 'bowl', ravine: 'bowl', local_minima: 'two_minima', twominima: 'two_minima', banana: 'rosenbrock', rosenbrock_like: 'rosenbrock', egg_crate: 'ripples', bumpy: 'ripples' };
const M3_RUNCOL = ['hot', 'ok', 'no', 'v'];
const m3Role = (x, d) => (typeof x === 'string' && (Object.prototype.hasOwnProperty.call(MS_COL, x) || /^#[0-9a-f]{3,8}$/i.test(x))) ? x : d;
function m3SurfInit(v) {
  let name = String(v.fn ?? v.surface ?? 'bowl').toLowerCase().replace(/[\s-]/g, '_');
  const alias = M3_FN_ALIAS[name]; if (alias) name = alias; if (!M3_FN[name]) name = 'bowl';
  const F = M3_FN[name], valley = /valley|elongat|ravine/.test(String(v.fn || ''));
  const P = { a: m3n(v.a, F.a, .05, 20), b: m3n(v.b, valley ? 6 : F.b, .05, 20), rot: m3n(v.rot, valley ? .5 : 0, -7, 7) };
  P.cr = Math.cos(P.rot); P.sr = Math.sin(P.rot);
  const disc = v.domain === 'disc' ? 1 : v.domain === 'square' ? 0 : F.disc, R = 3, Hh = m3n(v.height, 2.3, .8, 4);
  const inside = (x, y) => disc ? x * x + y * y <= R * R + 1e-9 : Math.abs(x) <= R + 1e-9 && Math.abs(y) <= R + 1e-9;
  // value range over the domain (fine grid; the minimum refined by a few descent steps)
  let fmin = Infinity, fmax = -Infinity, at = [0, 0];
  for (let i = 0; i <= 80; i++) for (let j = 0; j <= 80; j++) { const x = -R + 2 * R * i / 80, y = -R + 2 * R * j / 80; if (!inside(x, y)) continue; const f = F.f(P, x, y); if (f < fmin) { fmin = f; at = [x, y]; } if (f > fmax) fmax = f; }
  for (let k = 0; k < 400; k++) { const g = F.g(P, at[0], at[1]); at = [at[0] - .02 * g[0], at[1] - .02 * g[1]]; }
  fmin = Math.min(fmin, F.f(P, at[0], at[1]));
  const N = m3i(v.iters, 14, 1, 120), seed = m3i(v.seed, 7, 0, 1e9);
  const rs = (Array.isArray(v.runs) && v.runs.length ? v.runs : [v]).slice(0, 4);
  const runs = rs.map((r, i) => {
    r = r && typeof r === 'object' ? r : {};
    const st = asArr(r.start ?? v.start), s0 = F.start;
    const o = { lr: m3n(r.lr ?? (rs.length > 1 ? undefined : v.lr), .1, 1e-4, 5), mom: m3n(r.momentum ?? (rs.length > 1 ? undefined : v.momentum), 0, 0, .99), noise: m3n(r.noise ?? (rs.length > 1 ? undefined : v.noise), 0, 0, 5),
      start: [m3n(st[0], s0[0], -R, R), m3n(st[1], s0[1], -R, R)], col: m3Role(r.color, M3_RUNCOL[i]), lab: r.label != null ? msStr(r.label, 16) : (rs.length > 1 ? 'lr ' + msG(m3n(r.lr, .1, 1e-4, 5), 3) : '') };
    // the iterates: v ← β·v − η·(∇f + noise),  p ← p + v   (noise: seeded normal deviates)
    const rnd = m3Rng(seed * 31 + i * 7 + 1), path = [o.start.slice()]; let [x, y] = o.start, vx = 0, vy = 0, div = false, exit = false, far = 0;
    const RX = R * 1.12;   // the picture keeps balls on (or just past) the surface: a run leaving it stops there and fades out
    for (let k = 0; k < N * 4 && !div; k++) {
      const g = F.g(P, x, y), nx = o.noise ? o.noise * rnd.n() : 0, ny = o.noise ? o.noise * rnd.n() : 0;
      const px = x, py = y;
      vx = o.mom * vx - o.lr * (g[0] + nx); vy = o.mom * vy - o.lr * (g[1] + ny); x += vx; y += vy;
      const r = Math.hypot(x, y);
      if (!Number.isFinite(r) || r > R * 3) div = true;
      if (k >= N || exit) { far = Math.max(far, Number.isFinite(r) ? r : 1e9); continue; }
      if (!Number.isFinite(r) || r > RX) {   // crossing point on the RX circle
        let t = 1; if (Number.isFinite(r)) { let lo = 0, hi = 1; for (let q = 0; q < 30; q++) { const m = (lo + hi) / 2; if (Math.hypot(lerp(px, x, m), lerp(py, y, m)) > RX) hi = m; else lo = m; } t = lo; }
        path.push(Number.isFinite(r) ? [lerp(px, x, t), lerp(py, y, t)] : [px * RX / (Math.hypot(px, py) || 1), py * RX / (Math.hypot(px, py) || 1)]); exit = true; continue;
      }
      path.push([x, y]);
    }
    // a run that left the surface is called diverged only if its iterates really keep growing
    div = exit && (div || far > R * 1.6); o.exit = exit;
    const end = path[path.length - 1], fe = F.f(P, end[0], end[1]), g = F.g(P, end[0], end[1]);
    o.div = div; o.n = path.length - 1;
    o.out = div ? 'diverged' : (fe - fmin) < .04 * (fmax - fmin) * (name === 'rosenbrock' ? .1 : 1) && (name !== 'rosenbrock' || Math.hypot(end[0] - at[0], end[1] - at[1]) < .45) ? 'minimum' : Math.hypot(g[0], g[1]) < .05 ? (name === 'saddle' && Math.abs(end[1]) < .4 ? 'saddle' : 'local') : 'moving';
    m3Hide(o, 'path', path);
    return o;
  });
  const multi = runs.length > 1, seq = multi && (v.sequence === true || v.play === 'sequence');
  const I = { fn: name, R, H: Hh, disc, fmin, fmax, minAt: at, it: runs.map(() => 0), on: runs.map((_, i) => seq && i > 0 ? 0 : 1), grad: 0, focus: 0, multi, seq };
  m3Hide(I, 'F', F); m3Hide(I, 'P', P); m3Hide(I, 'runs', runs); m3Hide(I, 'inside', inside);
  return I;
}
const M3_FLOOR = -.24;   // the contour floor sits this far (× height) below the surface's lowest point
const m3SurfZ = (I, f) => { const t = clamp((f - I.fmin) / Math.max(1e-9, I.fmax - I.fmin), 0, 1.6); return I.H * (I.F.sqrt ? Math.sqrt(t) : t); };
const m3SurfAt = (I, x, y) => [x, y, m3SurfZ(I, I.F.f(I.P, x, y))];
function m3SurfApply(s, d, i, I) {
  const n = s.it.length;
  if (d.it !== undefined) { const a = asArr(d.it); s.it = s.it.map((x, r) => clamp(Math.round(m3n(a.length > 1 ? a[r] : a[0], x, 0, 120)), 0, I.runs[r].n)); }
  if (d.on !== undefined) { const a = asArr(d.on); s.on = s.on.map((x, r) => { const q = a[Math.min(r, a.length - 1)]; return q === true ? 1 : typeof q === 'number' ? m3n(q, 0, 0, 1) : q ? 1 : 0; }); }   // 0 hidden, (0, 1) dimmed, 1 shown
  if (d.grad !== undefined) s.grad = m3i(d.grad, 0, 0, 2);
  if (d.focus !== undefined) s.focus = d.focus ? 1 : 0;
  void n; return s;
}
function m3SurfLoss(I, r, it) { const R0 = I.runs[r], q = R0.path[clamp(it, 0, R0.n)]; return Math.max(0, I.F.f(I.P, q[0], q[1]) - I.fmin); }   // loss = f − min f (0 at the best point)
const m3L = x => msF(x, Math.abs(x) >= 100 ? 0 : Math.abs(x) >= 10 ? 1 : 3);
function m3SurfGen(v, I) {
  const D = [], runs = I.runs, R0 = runs[0], L = it => m3L(m3SurfLoss(I, 0, it));
  const sizes = [1, 1, 1, 2, 2, 3, 4, 6, 8, 12, 16, 24, 32];
  if (!I.multi) {
    const lrs = `learning rate = ${msG(R0.lr, 3)}${R0.mom ? `,  momentum = ${msG(R0.mom, 2)}` : ''}${R0.noise ? ',  noisy (SGD)' : ''}`;
    D.push({ cap: 'height is the loss', read: `step 0 · loss = ${L(0)}`, note: lrs });
    D.push({ g: 1, grad: 1, cap: 'the gradient points uphill' });
    let it = 0, k = 0;
    while (it < R0.n && k < 40) {
      const nx = Math.min(R0.n, it + sizes[Math.min(k, sizes.length - 1)]), l0 = m3SurfLoss(I, 0, it), l1 = m3SurfLoss(I, 0, nx);
      const gm = (() => { const q = R0.path[nx], g = I.F.g(I.P, q[0], q[1]); return Math.hypot(g[0], g[1]); })();
      const cap = k === 0 ? 'step downhill, against the gradient' : R0.div && nx === R0.n ? 'it blew up: loss is exploding' : l1 > l0 * 1.001 ? 'overshoot: the loss went up' : I.fn === 'saddle' && gm < .08 && Math.abs(R0.path[nx][1]) < .5 ? 'the slope flattens: almost no push' : `loss ${m3L(l0)} → ${m3L(l1)}`;
      D.push({ g: k % 3 === 0 ? 1 : 0, it: nx, grad: k === 0 ? 2 : 0, cap, read: `step ${nx} · loss = ${L(nx)}`, ...(I.fn === 'saddle' ? { note: `|gradient| = ${msF(gm, 3)}` } : {}) });
      it = nx; k++;
    }
    const outc = { minimum: 'settled at the bottom', local: 'stuck in a local minimum', saddle: 'stalled at the saddle', diverged: 'it diverged', moving: 'still rolling downhill' }[R0.out];
    D.push({ g: 1, focus: R0.out === 'diverged' ? 0 : 1, cap: outc, note: R0.out === 'local' ? 'a valley, but not the deepest one' : R0.out === 'minimum' ? `${R0.n} steps` : undefined });
  } else if (I.seq) {
    // one run at a time (a step-size comparison told in order): each run is introduced by its role and its label, plays
    // its iterations while the earlier runs stay dimmed on the surface, and ends on its outcome; the last step shows all
    const names = runs.map(r => r.lab), n = runs.length, DIM = .3;
    const role = runs.map(r => ({ moving: 'too small', minimum: 'about right', diverged: 'too large', local: 'stuck', saddle: 'stalls' })[r.out]);
    const its = runs.map(() => 0), ons = runs.map((_, i) => i === 0 ? 1 : 0);
    const rd = (r, it) => `${names[r]} · loss = ${m3L(m3SurfLoss(I, r, it))}`;
    D.push({ cap: `same start, ${n} step sizes`, read: names.join(' · '), on: ons.slice(), it: its.slice() });
    // while the setup is narrated: the slope at the shared start (every run's first step follows it)
    D.push({ g: 1, grad: 1, on: ons.slice(), it: its.slice(), cap: 'the slope here sets every first step' });
    runs.forEach((run, r) => {
      for (let q = 0; q < r; q++) ons[q] = DIM;
      ons[r] = 1;
      D.push({ g: 1, grad: 0, on: ons.slice(), it: its.slice(), cap: `${role[r]}: ${names[r]}`, read: rd(r, 0) });
      // its iterations: one hop per step while that is the story (a crawl, an overshoot, a blow-up: every hop is seen and
      // the motion fills the narration), in growing chunks for a run that settles
      const cuts = (run.out === 'minimum' ? [1, 2, 3, 4, 6, 9, 14, 20, 30, 45, 60, 90, 120] : Array.from({ length: Math.min(run.n, 40) }, (_, q) => q + 1)).filter(x => x < run.n).concat([run.n]);
      let a = 0;
      cuts.forEach((b, j) => {
        const l0 = m3SurfLoss(I, r, a), l1 = m3SurfLoss(I, r, b);
        const cap = run.div && b === run.n ? 'it blew up: off the surface' : l1 > l0 * 1.001 ? 'overshoots: the loss went up' : run.out === 'moving' ? (j === 0 ? 'one tiny step' : 'still crawling') : `loss ${m3L(l0)} → ${m3L(l1)}`;
        its[r] = b; D.push({ g: j === 0 ? 1 : 0, on: ons.slice(), it: its.slice(), cap, read: rd(r, b) });
        a = b;
      });
      const word = { minimum: 'reaches the bottom', local: 'gets stuck', saddle: 'stalls', diverged: 'blows up', moving: `crawls: ${run.n} steps, still far` }[run.out];
      D.push({ g: 1, on: ons.slice(), it: its.slice(), cap: `${names[r]} ${word}`, read: rd(r, run.n) });
    });
    const best = runs.filter(r => r.out === 'minimum');
    D.push({ g: 1, focus: runs.some(r => r.div) ? 0 : 1, on: runs.map(() => 1), it: its.slice(), cap: best.length === 1 ? `only ${best[0].lab} lands` : 'same surface, different fates',
      read: names.join(' · ') });
  } else {
    const names = runs.map(r => r.lab);
    const L0 = i => m3L(m3SurfLoss(I, i, 0));
    D.push({ cap: `same surface, ${runs.length} runs`, read: runs.map((r, i) => `${names[i]}: ${L0(i)}`).join(' · '), note: runs.map(r => r.mom ? `momentum ${msG(r.mom, 2)}` : r.noise ? 'noisy' : `lr ${msG(r.lr, 3)}`).join('  ·  ') });
    const N = Math.max(...runs.map(r => r.n)); let it = 0, k = 0;
    while (it < N && k < 40) {
      const nx = Math.min(N, it + sizes[Math.min(k, sizes.length - 1)]);
      const its = runs.map(r => Math.min(r.n, nx));
      let cap = k === 0 ? 'every run takes its first step' : `step ${nx}`;
      const big = runs.findIndex((r, i) => r.div && its[i] === r.n && Math.min(r.n, it) < r.n);
      const up = runs.findIndex((r, i) => m3SurfLoss(I, i, its[i]) > m3SurfLoss(I, i, Math.min(r.n, it)) * 1.001 && its[i] > Math.min(r.n, it));
      if (big >= 0) cap = `${names[big]}: blew up`;
      else if (up >= 0 && k > 0) cap = `${names[up]}: overshoots`;
      D.push({ g: k % 3 === 0 ? 1 : 0, it: its, cap, read: runs.map((r, i) => `${names[i]}: ${m3L(m3SurfLoss(I, i, its[i]))}`).join(' · ') });
      it = nx; k++;
    }
    const word = { minimum: 'lands', local: 'gets stuck', saddle: 'stalls', diverged: 'blows up', moving: 'crawls' };
    const outs = runs.map(r => r.out), best = runs.filter(r => r.out === 'minimum');
    const cap = outs.includes('moving') && outs.includes('diverged') ? 'small crawls, big blows up' : best.length === 1 ? `only ${best[0].lab} reaches the bottom` : best.length > 1 ? `${best[0].lab} gets there first` : `${runs[0].lab} ${word[outs[0]]}`;
    D.push({ g: 1, focus: outs.includes('diverged') ? 0 : 1, cap, read: runs.map((r, i) => `${names[i]}: ${word[r.out]}`).join(' · ') });
  }
  return D;
}
// mid-step: single iterations show the step arrow first, then the ball hops along it (like the 2D descent)
function m3SurfU(s, sp, praw, r) {
  const a = sp.it[r], b = s.it[r];
  if (b === a) return { u: b, mv: 1, moving: false };
  if (b - a === 1) { const mv = moSmooth(clamp((praw - .22) / .78)); return { u: a + mv, mv, moving: true, single: true }; }
  return { u: lerp(a, b, moSmooth(praw)), mv: moSmooth(praw), moving: true };
}
// a point along the hop from iterate i to i+1 (s in 0..1): the chord lifted into a low arc, never under the surface
function m3Hop(I, r, i, s, lift) {
  const pa = I.runs[r].path[i], pb = I.runs[r].path[Math.min(i + 1, I.runs[r].n)];
  const A = m3SurfAt(I, pa[0], pa[1]), B = m3SurfAt(I, pb[0], pb[1]), x = lerp(pa[0], pb[0], s), y = lerp(pa[1], pb[1], s);
  const d = Math.hypot(pb[0] - pa[0], pb[1] - pa[1]), arc = 4 * s * (1 - s) * Math.min(.9, .22 * d + .02);
  const zs = m3SurfZ(I, I.F.f(I.P, x, y)), zc = lerp(A[2], B[2], s) + arc;
  return [x, y, Math.max(zc, zs) + lift];
}
function m3SurfPos(I, r, u, lift) { const n = I.runs[r].n; u = clamp(u, 0, n); const i = Math.min(n - 1, Math.floor(u)); if (n === 0) { const q = I.runs[r].path[0]; const P0 = m3SurfAt(I, q[0], q[1]); P0[2] += lift; return P0; } return m3Hop(I, r, Math.max(0, i), u - Math.max(0, i), lift); }
function m3SurfKey(v, I, s) {
  const R = I.R, z0 = M3_FLOOR * I.H, fl = v.contours === true;
  if (!I.kp) {   // what must stay in frame: the rim (at its height), the floor outline (when drawn), the axes and their tips
    const pts = [];
    for (let k = 0; k < 24; k++) { const th = 2 * Math.PI * k / 24, x = R * (I.disc ? Math.cos(th) : clamp(Math.cos(th) * 1.42, -1, 1)), y = R * (I.disc ? Math.sin(th) : clamp(Math.sin(th) * 1.42, -1, 1)); pts.push(m3SurfAt(I, x, y)); if (fl) pts.push([x, y, z0]); }
    for (let i = 0; i <= 8; i++) for (let j = 0; j <= 8; j++) { const x = -R + 2 * R * i / 8, y = -R + 2 * R * j / 8; if (I.inside(x, y)) pts.push(m3SurfAt(I, x, y)); }
    const ax = m3SurfAxes(I, fl); pts.push(ax.w1[1], ax.w2[1], ax.loss[1], V3.add(ax.loss[1], [0, 0, I.H * .12]));
    I.runs.forEach((run, r) => { for (let i = 0; i < run.n; i++) pts.push(m3Hop(I, r, i, 0, 0), m3Hop(I, r, i, .5, R * .1)); pts.push(m3SurfPos(I, r, run.n, R * .1)); });
    m3Hide(I, 'kp', pts);
  }
  // a long narrow valley is seen along its trough (from the end the balls roll toward), so its walls never hide them
  let az0 = -58, el0 = I.fn === 'two_minima' || I.fn === 'ripples' ? 46 : I.fn === 'saddle' ? 36 : 40;
  const P = I.P, ratio = P.b / P.a;
  if (I.fn === 'bowl' && (ratio > 2.5 || ratio < .4)) {
    const th = P.rot + (ratio > 1 ? 0 : Math.PI / 2), ax = [Math.cos(th), Math.sin(th)], st = I.runs[0].path[0], side = Math.sign(ax[0] * st[0] + ax[1] * st[1]) || 1;
    az0 = Math.atan2(-side * ax[1], -side * ax[0]) / D2R + 34; el0 = 40;
  }
  const base = { az: m3n(v.az, az0, -360, 360), el: m3n(v.el, el0, 5, 80), pts: I.kp, sway: 12, mx: .94, my: .92 };
  if (s.focus) return { ...base, el: Math.min(75, base.el + 12), az: base.az + 14 };   // the finish: a swing higher, into the bowl
  // while the ball is under way the camera leans in: the region the runs travel through (the rim stays mostly in view)
  const its = s.it, moving = !I.multi && its[0] > 0 && its[0] < I.runs[0].n;
  if (moving || s.grad) {
    const run = I.runs[0], q = run.path[Math.min(run.n, its[0])], P0 = m3SurfAt(I, q[0], q[1]), near = [];
    for (const p0 of I.kp) near.push(V3.lerp(p0, P0, .22));
    return { ...base, pts: near, az: base.az + 6, el: base.el + 2 };
  }
  return base;
}
// the weight axes and the loss axis: on the floor (with contours) or, by default, short arrows standing off the rim
function m3SurfAxes(I, fl) {
  const R = I.R, H = I.H, z0 = M3_FLOOR * H;
  if (fl) return { w1: [[-R * 1.08, 0, z0], [R * 1.2, 0, z0]], w2: [[0, -R * 1.08, z0], [0, R * 1.2, z0]], loss: [[-R * 1.05, R * 1.05, z0], [-R * 1.05, R * 1.05, H * 1.1]] };
  const rim = (x, y) => m3SurfAt(I, x, y), c = I.disc ? Math.SQRT1_2 : 1;
  const a1 = rim(R, 0), a2 = rim(0, R), a3 = rim(-R * c, R * c);
  return { w1: [V3.add(a1, [R * .06, 0, 0]), V3.add(a1, [R * .42, 0, 0])], w2: [V3.add(a2, [0, R * .06, 0]), V3.add(a2, [0, R * .42, 0])],
    loss: [V3.add(a3, [-R * .05, R * .05, 0]), V3.add(a3, [-R * .05, R * .05, H * .5])] };
}
// a label is hidden (continuously) when the surface lies between it and the camera
function m3SurfOcc(I, p, cam) {
  let m = 0;
  for (let k = 1; k < 28; k++) { const t = k / 28, x = lerp(p[0], cam[0], t), y = lerp(p[1], cam[1], t), z = lerp(p[2], cam[2], t); if (!I.inside(x, y)) continue; m = Math.max(m, m3SurfZ(I, I.F.f(I.P, x, y)) - z); }
  return 1 - smoothstepM3(0, I.H * .12, m);
}
const smoothstepM3 = (a, b, x) => { const t = clamp((x - a) / (b - a)); return t * t * (3 - 2 * t); };
function m3SurfDraw(X) {
  const { I, s, sp, p, praw, lt, c, ia, B, L, col, bg, v } = X, R = I.R, H = I.H, F = I.F, P = I.P, z0 = M3_FLOOR * H;
  const blue = col('a'), fg = col('fg'), mut = col('mut');
  // height colour: deep blue in the valleys → blue → lilac → pale on the peaks (the amber ball stays the hottest thing)
  const vio = col('v'), deep = m3Mix(m3Mix(bg, blue, .62), [0.12, 0.3, 0.85], .25);
  const ramp = zn => { zn = clamp(zn); return zn < .4 ? m3Mix(deep, blue, zn / .4) : zn < .8 ? m3Mix(blue, vio, (zn - .4) / .4) : m3Mix(vio, m3Mix(vio, fg, .6), (zn - .8) / .2); };
  const iaQ = Math.round(ia * 300) / 300, base = `${I.fn}|${P.a}|${P.b}|${P.rot}|${I.disc}|${H}|${m3i(v.grid, 18, 8, 40)}|${bg}|${blue}|${VERT}`, key = base + '|' + iaQ, fl = v.contours === true;
  const xr = y => I.disc ? Math.sqrt(Math.max(0, R * R - y * y)) : R;
  // ---- the surface: fill, wire grid, rim (static while nothing about it changes) ----
  m3Static(B.fill, 'f' + base, () => {
    const NR = I.disc ? 30 : 56, NS = I.disc ? 120 : 56, Lt = V3.norm([-.45, -.6, .75]);
    const vert = (x, y) => { const z = m3SurfZ(I, F.f(P, x, y)), e = .02, dx = (m3SurfZ(I, F.f(P, x + e, y)) - m3SurfZ(I, F.f(P, x - e, y))) / (2 * e), dy = (m3SurfZ(I, F.f(P, x, y + e)) - m3SurfZ(I, F.f(P, x, y - e))) / (2 * e);
      const n = V3.norm([-dx, -dy, 1]), lam = Math.max(0, V3.dot(n, Lt)), hc = ramp(z / H); return { p: [x, y, z], c: m3A(m3Mix(bg, hc, .16 + .3 * lam), .86) }; };
    const G = [];
    for (let i = 0; i <= NR; i++) { const row = []; for (let j = 0; j <= NS; j++) { let x, y; if (I.disc) { const rr = R * i / NR, th = 2 * Math.PI * j / NS; x = rr * Math.cos(th); y = rr * Math.sin(th); } else { x = -R + 2 * R * j / NS; y = -R + 2 * R * i / NR; } row.push(vert(x, y)); } G.push(row); }
    for (let i = 0; i < NR; i++) for (let j = 0; j < NS; j++) { const a = G[i][j], b = G[i][j + 1], cc = G[i + 1][j + 1], d = G[i + 1][j]; m3Tri(B.fill, a.p, b.p, cc.p, [a.c, b.c, cc.c]); m3Tri(B.fill, a.p, cc.p, d.p, [a.c, cc.c, d.c]); }
  });
  B.fill.mesh.material.uniforms.uAlpha.value = moSmooth(clamp((ia - .25) / .75));
  m3Static(B.wire, 'w' + key, () => {
    const NG = m3i(v.grid, 18, 8, 40), NP = 80, lw = 3.2;
    const line = (fix, along) => {   // fix = coordinate held, along = 'x' or 'y'
      const lim = xr(fix); if (lim < .05) return;
      const pts = []; for (let k = 0; k <= NP; k++) { const t = -lim + 2 * lim * k / NP, x = along === 'x' ? t : fix, y = along === 'x' ? fix : t; pts.push(m3SurfAt(I, x, y)); }
      // drawn on from the middle outward, lagged by distance from the centre
      const q = clamp((ia - .45 * Math.abs(fix) / R) / .55);
      const mid = NP / 2, cf = pts.map(q3 => m3A(ramp(q3[2] / H)));
      m3Poly(B.wire, pts.slice(mid), (i) => cf[mid + i], lw, q); m3Poly(B.wire, pts.slice(0, mid + 1).reverse(), (i) => cf[mid - i], lw, q);
    };
    for (let i = 0; i <= NG; i++) { const t = -R + 2 * R * i / NG; if (Math.abs(t) > R - 1e-6 && I.disc) continue; line(t, 'x'); line(t, 'y'); }
    // rim
    const rim = []; if (I.disc) for (let k = 0; k <= 240; k++) { const th = 2 * Math.PI * k / 240; rim.push(m3SurfAt(I, R * Math.cos(th), R * Math.sin(th))); }
    else for (const [ax, ay, bx, by] of [[-R, -R, R, -R], [R, -R, R, R], [R, R, -R, R], [-R, R, -R, -R]]) for (let k = 0; k < 60; k++) rim.push(m3SurfAt(I, lerp(ax, bx, k / 60), lerp(ay, by, k / 60)));
    if (!I.disc) rim.push(rim[0]);
    m3Poly(B.wire, rim, q3 => m3A(ramp(rim[q3][2] / H)), 5, ia);
  });
  // ---- floor: contour lines of the same function, the domain outline and the two weight axes ----
  if (fl) m3Static(B.floor, 'c' + key, () => {
    const N = 72, levels = 11, val = [], xs = i => -R + 2 * R * i / N;
    for (let i = 0; i <= N; i++) { val.push([]); for (let j = 0; j <= N; j++) val[i].push(I.inside(xs(i), xs(j)) ? m3SurfZ(I, F.f(P, xs(i), xs(j))) / H : NaN); }
    const fc = clamp((ia - .2) / .8);
    for (let l = 1; l <= levels; l++) {
      const lev = Math.pow(l / (levels + 1), 1.6), cc = m3A(m3Mix(bg, ramp(lev), .8));
      for (let i = 0; i < N; i++) for (let j = 0; j < N; j++) {
        const q = [val[i][j], val[i + 1][j], val[i + 1][j + 1], val[i][j + 1]]; if (q.some(x => !Number.isFinite(x))) continue;
        const P4 = [[xs(i), xs(j)], [xs(i + 1), xs(j)], [xs(i + 1), xs(j + 1)], [xs(i), xs(j + 1)]], cut = [];
        for (let e = 0; e < 4; e++) { const a = q[e], b = q[(e + 1) % 4]; if ((a < lev) !== (b < lev)) { const t = (lev - a) / (b - a); cut.push([lerp(P4[e][0], P4[(e + 1) % 4][0], t), lerp(P4[e][1], P4[(e + 1) % 4][1], t), z0]); } }
        // reveal: contours appear from the centre outward during the opening
        for (let e = 0; e + 1 < cut.length; e += 2) { const rr = Math.hypot(cut[e][0], cut[e][1]) / R; if (rr / 1.42 <= fc) m3Seg(B.floor, cut[e], cut[e + 1], cc, 2.6, 1); }
      }
    }
    const out = []; if (I.disc) for (let k = 0; k <= 160; k++) { const th = 2 * Math.PI * k / 160; out.push([R * Math.cos(th), R * Math.sin(th), z0]); } else out.push([-R, -R, z0], [R, -R, z0], [R, R, z0], [-R, R, z0], [-R, -R, z0]);
    m3Poly(B.floor, out, m3A(m3Mix(bg, mut, .55)), 2.4, ia);
  });
  // axes: w₁, w₂ (the two weights) and the loss, as short arrows off the rim (or on the floor with contours)
  const AX = m3SurfAxes(I, fl), axc = m3A(m3Mix(bg, mut, .9 * clamp(ia * 1.4 - .3))), aq = moSmooth(clamp(ia * 1.4 - .3));
  if (aq > .01) for (const [nm, lab] of [['w1', 'w_1'], ['w2', 'w_2'], ['loss', 'loss']]) {
    const [A0, B0] = AX[nm]; m3Arrow(B.lines, A0, V3.lerp(A0, B0, aq), axc, 3.4, null, R * .08);
    L.add(V3.add(B0, V3.mul(V3.norm(V3.sub(B0, A0)), R * (nm === 'loss' ? .14 : .2))), lab, { c: 'mut', italic: true, op: aq, pri: 1 });
  }
  // ---- runs: trails (with a glow), the floor shadow of the path, iterate dots, the ball ----
  const lift = R * .055, idle = c.idle || 0;
  I.runs.forEach((run, r) => {
    const on = lerp(sp.on[r], s.on[r], p) * clamp(ia * 1.6 - .4); if (on <= .01) return;
    const U = m3SurfU(s, sp, praw, r), u = U.u, rc = col(run.col), i0 = Math.floor(u);
    const pts = [], flr = [];
    for (let i = 0; i < Math.min(i0, run.n); i++) for (let k = 0; k < 12; k++) pts.push(m3Hop(I, r, i, k / 12, lift * .35));
    if (u > i0 && i0 < run.n) for (let k = 0; k <= 12; k++) { const t = (u - i0) * k / 12; pts.push(m3Hop(I, r, i0, t, lift * .35)); }
    else pts.push(m3SurfPos(I, r, Math.min(u, run.n), lift * .35));
    pts.forEach(q => flr.push([q[0], q[1], z0]));
    if (pts.length > 1) {
      const n = pts.length, cf = i => m3A(m3Mix(bg, rc, (.45 + .55 * Math.pow(i / (n - 1), 1.5)) * on));
      m3Poly(B.lines, pts, cf, 7, 1);
      m3Poly(B.glow, pts, i => m3A(rc, .2 * on * Math.pow(i / (n - 1), 2)), 26, 1);
      if (fl) m3Poly(B.lines, flr, m3A(m3Mix(bg, rc, .55 * on)), 3, 1, { dash: R * .05 });
      // while a step holds: a bright pulse retraces the path from the start to the ball
      const hq = c.scratch || U.moving ? 0 : idle * on;
      if (hq > .01 && n > 12) { const ph = ((c.gt || 0) / 2.4) % 1, h = Math.round(moSmooth(clamp(ph / .85)) * (n - 1)), fo = hq * Math.sin(Math.PI * clamp(ph / .95));
        if (fo > .02) m3Poly(B.glow, pts.slice(Math.max(0, h - 10), h + 1), i => m3A(rc, .7 * fo * (i + 1) / 11), 30, 1); }
    }
    for (let i = 1; i <= Math.min(i0, run.n); i++) { const q = run.path[i]; const P0 = m3SurfAt(I, q[0], q[1]); P0[2] += lift * .35; m3Dot(B.dots, P0, 0, m3A(m3Mix(bg, rc, .85 * on)), 1, 8.5); }
    const gone = run.exit ? clamp((u - (run.n - .4)) / .4) : 0, onB = on * (1 - gone);
    const bp = m3SurfPos(I, r, u, lift), br = R * .088 * (1 + .05 * Math.sin(2 * Math.PI * (c.gt || 0) / 1.6) * idle) * clamp(ia * 2 - .6);
    if (br > 0) {
      if (onB > .01) { m3Dot(B.dots, bp, br * (1 - .5 * gone), m3A(m3Mix(bg, rc, onB), 1), 0); m3Dot(B.halo, bp, br * 3, m3A(rc, .6 * onB), 3); }
      // drop line to the floor (the 2D contour picture below)
      if (fl && onB > .01) m3Poly(B.lines, [bp, [bp[0], bp[1], z0]], m3A(m3Mix(bg, rc, .35 * onB)), 2, 1, { dash: R * .03 });
      if (run.lab && I.multi) L.add(bp, run.lab, { c: run.col, dy: -64, op: onB, pri: 3 - r * .1, font: 'mono' });
    }
    // the step arrow (main run): grows first, the ball then hops along it
    if (r === 0 && U.moving && U.single) {
      const a = Math.floor(sp.it[r]), A0 = m3SurfPos(I, r, a, lift), B0 = m3SurfPos(I, r, a + 1, lift);
      const g = moSmooth(clamp(praw / .3)), fade = 1 - clamp((praw - .7) / .3);
      if (fade > 0 && V3.len(V3.sub(B0, A0)) > 1e-3) m3Arrow(B.top, A0, V3.lerp(A0, B0, g), m3A(m3Mix(bg, rc, fade)), 6);
    }
  });
  // ---- while a step holds (one run): the level set through the ball, and a ring rising from the bottom up to it —
  // every point on that ring has the ball's loss, so "height is the loss" keeps moving on screen ----
  const r0 = I.runs[0], hold = idle * (c.scratch ? 0 : 1);
  if (hold > .01 && I.runs.length === 1 && r0 && lerp(sp.on[0], s.on[0], p) > .5) {
    const U = m3SurfU(s, sp, praw, 0);
    if (!U.moving) {
      if (!I._lv) { const N = 44, xs = i => -R + 2 * R * i / N, val = []; let zmin = Infinity;
        for (let i = 0; i <= N; i++) { val.push([]); for (let j = 0; j <= N; j++) { const z = I.inside(xs(i), xs(j)) ? m3SurfZ(I, F.f(P, xs(i), xs(j))) : NaN; val[i].push(z); if (z < zmin) zmin = z; } }
        m3Hide(I, '_lv', { N, xs, val, zmin }); }
      const G = I._lv, q = r0.path[Math.min(r0.n, Math.round(U.u))], zb = m3SurfZ(I, F.f(P, q[0], q[1])), rc = col(r0.col);
      const ring = (lev, cc, w) => { for (let i = 0; i < G.N; i++) for (let j = 0; j < G.N; j++) {
        const v4 = [G.val[i][j], G.val[i + 1][j], G.val[i + 1][j + 1], G.val[i][j + 1]]; if (v4.some(x => !Number.isFinite(x))) continue;
        const P4 = [[G.xs(i), G.xs(j)], [G.xs(i + 1), G.xs(j)], [G.xs(i + 1), G.xs(j + 1)], [G.xs(i), G.xs(j + 1)]], cut = [];
        for (let e = 0; e < 4; e++) { const a = v4[e], b = v4[(e + 1) % 4]; if ((a < lev) !== (b < lev)) { const t = (lev - a) / (b - a); cut.push([lerp(P4[e][0], P4[(e + 1) % 4][0], t), lerp(P4[e][1], P4[(e + 1) % 4][1], t), lev + lift * .2]); } }
        for (let e = 0; e + 1 < cut.length; e += 2) m3Seg(B.lines, cut[e], cut[e + 1], cc, w); } };
      if (zb - G.zmin > H * .04) {
        ring(zb, m3A(m3Mix(bg, rc, .55 * hold)), 2.4);
        const ph = ((c.gt || 0) / 2.6) % 1, fo = hold * Math.sin(Math.PI * clamp(ph * 1.15));
        if (fo > .02) ring(lerp(G.zmin + H * .01, zb, moSmooth(clamp(ph * 1.15))), m3A(m3Mix(bg, rc, .8 * fo)), 3);
      }
    }
  }
  // ---- the gradient at the ball: ∇L uphill (coral) and −∇L downhill (amber), in the tangent plane ----
  const gq = Math.max(lerp(sp.grad ? 1 : 0, s.grad ? 1 : 0, p), 0) * (s.grad === 1 || (sp.grad === 1 && p < 1) ? 1 : 0);
  if (gq > .01 && I.runs[0]) {
    const run = I.runs[0], q = run.path[Math.round(s.it[0])], g = F.g(P, q[0], q[1]), gl = Math.hypot(g[0], g[1]) || 1;
    const P0 = m3SurfAt(I, q[0], q[1]); P0[2] += lift;
    const len = R * .42, dx = g[0] / gl * len, dy = g[1] / gl * len, e = .01;
    const dz = (m3SurfZ(I, F.f(P, q[0] + dx * e, q[1] + dy * e)) - m3SurfZ(I, F.f(P, q[0], q[1]))) / e;
    const up = V3.add(P0, [dx, dy, dz]), dn = V3.add(P0, [-dx, -dy, -dz]);
    const gr = moSmooth(clamp(gq * 1.2));
    // the tangent plane patch the gradient lives in
    const t1 = V3.norm([dx, dy, dz]), nrm = V3.norm(V3.cross(t1, [-dy, dx, 0])), t2 = V3.norm(V3.cross(nrm, t1)), hs = R * .32;
    const corner = (a, b) => V3.add(P0, V3.add(V3.mul(t1, a * hs), V3.mul(t2, b * hs)));
    m3Quad(B.glass, corner(-1, -1), corner(1, -1), corner(1, 1), corner(-1, 1), m3A(col('v'), .16 * gr));
    m3Poly(B.lines, [corner(-1, -1), corner(1, -1), corner(1, 1), corner(-1, 1), corner(-1, -1)], m3A(m3Mix(bg, col('v'), .7 * gr)), 2.6, gr);
    m3Arrow(B.top, P0, V3.lerp(P0, up, gr), m3A(col('no')), 6.4);
    m3Arrow(B.top, P0, V3.lerp(P0, dn, gr), m3A(col('hot')), 6.4);
    L.add(up, '∇L', { c: 'no', dy: -40, op: gr, pri: 4 }); L.add(dn, '−∇L', { c: 'hot', dy: 44, op: gr, pri: 4 });
  }
  void lt; void mut;
}
function m3SurfLive(v, I, s, sp, p, c) {
  const moving = s.it.some((x, r) => x !== sp.it[r]); if (!moving) return null;
  const val = r => { const U = m3SurfU(s, sp, c.praw, r), q = m3SurfPos(I, r, U.u, 0); return Math.max(0, I.F.f(I.P, q[0], q[1]) - I.fmin); };
  if (!I.multi) return `step ${s.it[0]} · loss = ${m3L(val(0))}`;
  if (I.seq) { const r = s.it.findIndex((x, i) => x !== sp.it[i]); return `${I.runs[r].lab} · loss = ${m3L(val(r))}`; }
  return I.runs.map((r, i) => `${r.lab}: ${m3L(val(i))}`).join(' · ');
}
M3_DEFS.surface3d = { init: m3SurfInit, gen: m3SurfGen, apply: m3SurfApply, draw: m3SurfDraw, live: m3SurfLive, key: m3SurfKey, occ: m3SurfOcc,
  facts: (v, I, s) => ({ out: I.runs.map(r => r.out), n: I.runs.map(r => r.n), it: s.it }) };
S.surface3d = m3Mk('surface3d', M3_DEFS.surface3d);

// =====================================================================================================
// shared furniture: axes through the origin, a floor grid
// =====================================================================================================
function m3Axes(X, Lx, o = {}) {
  const { B, L, col, bg } = X, a = o.op ?? X.ia, c = m3A(m3Mix(bg, col('mut'), .75 * clamp(a * 1.5))), nm = o.names || ['x', 'y', 'z'], neg = o.neg ?? .7;
  const org = o.at || [0, 0, 0];
  for (let i = 0; i < 3; i++) {
    const e = [0, 0, 0]; e[i] = 1;
    const A0 = V3.add(org, V3.mul(e, -Lx * neg)), B0 = V3.add(org, V3.mul(e, Lx));
    m3Arrow(B.lines, A0, V3.lerp(A0, B0, moSmooth(clamp(a * 1.25))), c, 3, null, Lx * .07);
    if (nm[i]) L.add(V3.add(org, V3.mul(e, Lx * 1.13)), nm[i], { c: 'mut', italic: true, op: clamp(a * 1.5 - .5), pri: 1 });
  }
}
function m3FloorGrid(X, n, step, z, key, alpha = .2) {
  const { B, col, bg, ia } = X, iq = Math.round(ia * 120) / 120;
  m3Static(B.floor, `g${n}|${step}|${z}|${key}|${iq}|${bg}`, () => {
    const c = m3A(m3Mix(bg, col('a'), alpha)), Lg = n * step;
    for (let i = -n; i <= n; i++) {
      const t = i * step, q = clamp(iq * 1.5 - Math.abs(i) / n * .5); if (q <= 0) continue;
      m3Poly(B.floor, [[t, 0, z], [t, Lg, z]], c, 1.8, q); m3Poly(B.floor, [[t, 0, z], [t, -Lg, z]], c, 1.8, q);
      m3Poly(B.floor, [[0, t, z], [Lg, t, z]], c, 1.8, q); m3Poly(B.floor, [[0, t, z], [-Lg, t, z]], c, 1.8, q);
    }
  });
}
const m3Num = x => msG(Math.abs(x) < 5e-3 ? 0 : x, 2);
const m3Vec = q => `(${q.map(m3Num).join(', ')})`;

// =====================================================================================================
// vectors3d — arrows in 3D: components, span, a 3x3 matrix acting on the grid and the unit cube, the cross
// product, projection, eigenvectors.
// data: mode vectors|span|transform|cross|project|eigen, vectors [{v: [x,y,z], label, color}] (≤ 6; |entries| ≤ 9),
//   matrix [[a,b,c],[d,e,f],[g,h,i]] (|entries| ≤ 20), names [x,y,z] axis labels, az, el.
// steps: {on: n (first n vectors) | [0|1 …], t: 0..1 (how far the matrix has acted), basis, cube, span, cross, proj,
//   eig, guide, sum (0|1), cap, read, note}
// =====================================================================================================
const M3_VMODES = ['vectors', 'span', 'transform', 'cross', 'project', 'eigen'];
const M3_VDEF = { vectors: [[2, 1.2, 1.6]], span: [[2, .4, .5], [.3, 1.8, .7], [.6, .5, 2]], cross: [[1.8, .3, 0], [.6, 1.6, 0]], project: [[2.6, .7, .2], [1.1, 1.5, 1.6]], transform: [], eigen: [] };
const M3_VMAT = { transform: [[1.5, 1, 0], [0, 1, 0], [0, .5, 1.2]], eigen: [[2, 1, 0], [1, 2, 0], [0, 0, .5]] };
const M3_VCOL = ['a', 'hot', 'ok', 'no', 'v', 'fg'], M3_EIGL = 2.1;
function m3VecInit(v) {
  const mode = m3e(v.mode, M3_VMODES, v.matrix ? 'transform' : 'vectors');
  let raw = asArr(v.vectors).slice(0, 6); if (!raw.length) raw = M3_VDEF[mode];
  const names = mode === 'cross' || mode === 'project' ? ['a', 'b', 'c'] : mode === 'span' ? ['u', 'v', 'w'] : ['v', 'w', 'u'];
  const vecs = raw.map((q, i) => { const o = q && typeof q === 'object' && !Array.isArray(q) ? q : { v: q }; const vv = m3v3(o.v ?? o.to, [1, 1, 1], 9);
    return { v: vv, col: m3Role(o.color, mode === 'project' || mode === 'cross' ? ['a', 'ok', 'v'][i] || M3_VCOL[i] : M3_VCOL[i]), lab: o.label != null ? msStr(o.label, 12) : (raw.length > 1 || mode !== 'vectors' ? names[i] || '' : 'v') }; });
  const M = M3x.of(v.matrix, M3x.of(M3_VMAT[mode] || [[1, 0, 0], [0, 1, 0], [0, 0, 1]]));
  const Mn = M.map(x => clamp(x, -20, 20)), det = M3x.det(Mn), eig = m3Eigen(Mn);
  const a = vecs[0] ? vecs[0].v : [1, 0, 0], b = vecs[1] ? vecs[1].v : [0, 1, 0];
  const cr = V3.cross(a, b), aa = Math.max(1e-9, V3.dot(a, a)), pr = V3.mul(a, V3.dot(a, b) / aa);
  const nrm = V3.len(cr), w3 = vecs[2] ? Math.abs(V3.dot(V3.norm(cr), vecs[2].v)) : 0;
  // how big the picture is: every arrow, before and after the matrix, and the grid's reach
  const ext = [3];
  vecs.forEach(q => { ext.push(...q.v.map(Math.abs)); if (mode === 'transform' || mode === 'eigen') ext.push(...M3x.ap(Mn, q.v).map(Math.abs)); });
  if (mode === 'transform' || mode === 'eigen') for (const c of [[1, 0, 0], [0, 1, 0], [0, 0, 1], [1, 1, 1]]) ext.push(...M3x.ap(Mn, c).map(Math.abs));
  if (mode === 'cross') ext.push(...cr.map(Math.abs));
  const Lx = clamp(Math.max(...ext) * 1.08, mode === 'transform' || mode === 'eigen' ? 2.2 : 2.5, 12);
  const I = { mode, t: 0, on: vecs.map(() => 0), basis: 0, cube: 0, span: 0, cross: 0, proj: 0, eig: 0, guide: 0, sum: 0, area: 0 };
  m3Hide(I, 'vecs', vecs); m3Hide(I, 'M', Mn); m3Hide(I, 'det', det); m3Hide(I, 'eigs', eig); m3Hide(I, 'Lx', Lx);
  m3Hide(I, 'cr', cr); m3Hide(I, 'pr', pr); m3Hide(I, 'area', nrm); m3Hide(I, 'inPlane', vecs[2] ? w3 < .05 * Math.max(1, V3.len(vecs[2].v)) : null);
  return I;
}
function m3VecApply(s, d, i, I) {
  const n = I.vecs.length;
  if (d.on !== undefined) { if (Array.isArray(d.on)) s.on = s.on.map((x, k) => d.on[k] ? 1 : 0); else { const m = m3i(d.on, 0, 0, n); s.on = s.on.map((x, k) => k < m ? 1 : 0); } }
  if (d.t !== undefined) s.t = m3n(d.t, 0, 0, 1);
  for (const k of ['basis', 'cube', 'span', 'cross', 'proj', 'eig', 'guide', 'sum', 'area']) if (d[k] !== undefined) s[k] = m3i(d[k], 0, 0, 2);
  return s;
}
function m3VecGen(v, I) {
  const D = [], V = I.vecs, M = I.M, L = i => V[i] ? V[i].lab : '';
  const rows = `[${[0, 1, 2].map(r => [0, 1, 2].map(c => m3Num(M[r * 3 + c])).join('  ')).join(']\n[')}]`;
  switch (I.mode) {
    case 'vectors':
      D.push({ cap: 'three axes, one origin' });
      V.forEach((q, i) => D.push({ g: 1, on: i + 1, guide: 1, cap: i === 0 ? 'a vector: three numbers, one arrow' : 'another arrow, another three numbers', read: `${q.lab} = ${m3Vec(q.v)}` }));
      if (V.length > 1) { const s = V3.add(V[0].v, V[1].v); D.push({ g: 1, guide: 0, sum: 1, cap: 'add them coordinate by coordinate', read: `${L(0)} + ${L(1)} = ${m3Vec(s)}` }); }
      break;
    case 'span':
      D.push({ g: 1, on: 1, cap: `one arrow ${L(0)}`, read: `${L(0)} = ${m3Vec(V[0].v)}` });
      if (V[1]) D.push({ g: 1, on: 2, cap: `a second arrow ${L(1)}`, read: `${L(1)} = ${m3Vec(V[1].v)}` });
      D.push({ g: 1, span: 1, cap: 'every mix of the two fills a plane', read: `a·${L(0)} + b·${L(1)}` });
      if (V[2]) D.push({ g: 1, on: 3, cap: I.inPlane ? `${L(2)} lies in that plane: nothing new` : `${L(2)} sticks out of the plane`, read: `${L(2)} = ${m3Vec(V[2].v)}` });
      if (V[2] && !I.inPlane) D.push({ g: 1, span: 2, cap: 'three independent arrows reach all of space' });
      break;
    case 'transform': {
      D.push({ g: 1, basis: 1, cube: 1, cap: 'the basis arrows and the unit cube', read: rows });
      D.push({ g: 1, t: 1, long: 1, cap: 'the matrix moves the whole grid' });
      D.push({ g: 1, cap: 'each basis arrow lands on a column', note: `î → ${m3Vec([M[0], M[3], M[6]])}` });
      const dd = I.det;
      D.push({ g: 1, cap: Math.abs(dd) < .02 ? 'det 0: space is squashed flat' : dd < 0 ? 'negative: space is flipped inside out' : `the cube's volume becomes ${m3Num(dd)}`, read: `det = ${m3Num(dd)}` });
      if (V.length) D.push({ g: 1, on: V.length, cap: 'any arrow rides along', read: `${L(0)} → ${m3Vec(M3x.ap(M, V[0].v))}` });
      break; }
    case 'eigen': {
      const E = I.eigs;
      D.push({ g: 1, basis: 1, cap: 'a matrix moves almost every arrow off its line', read: rows });
      D.push({ g: 1, eig: 1, basis: 0, cap: E.length > 1 ? `but ${E.length} directions are special` : 'but one direction is special' });
      D.push({ g: 1, t: 1, long: 1, cap: 'they only stretch: eigenvectors', read: E.map((e, i) => `λ${i + 1} = ${m3Num(e.l)}`).join(' · ') });
      D.push({ g: 1, cap: 'the stretch factor is the eigenvalue' });
      break; }
    case 'cross':
      D.push({ g: 1, on: 2, cap: `two arrows ${L(0)} and ${L(1)}`, read: `${L(0)} = ${m3Vec(V[0].v)}\n${L(1)} = ${m3Vec(V[1] ? V[1].v : [0, 1, 0])}` });
      D.push({ g: 1, cross: 1, cap: 'they span a parallelogram' });
      D.push({ g: 1, cross: 2, long: 1, cap: 'the cross product stands perpendicular to both', read: `${L(0)} × ${L(1)} = ${m3Vec(I.cr)}` });
      D.push({ g: 1, area: 1, cap: 'its length is the area', read: `|${L(0)} × ${L(1)}| = ${m3Num(I.area)}` });
      break;
    case 'project':
      D.push({ g: 1, on: 2, cap: `two arrows ${L(0)} and ${L(1)}`, read: `${L(0)} = ${m3Vec(V[0].v)}\n${L(1)} = ${m3Vec(V[1] ? V[1].v : [0, 1, 0])}` });
      D.push({ g: 1, proj: 1, cap: `drop ${L(1)} straight onto ${L(0)}'s line` });
      D.push({ g: 1, proj: 2, cap: 'the shadow is the projection', read: `proj = ${m3Vec(I.pr)}` });
      D.push({ g: 1, cap: 'the leftover is perpendicular', note: `(${L(1)} − proj) · ${L(0)} = 0` });
      break;
  }
  return D;
}
const M3_XAX = .62;   // cross mode: axis length (× the picture's reach)
function m3VecKey(v, I, s) {
  const Lx = I.Lx, Mt = M3x.lerp(M3x.I(), I.M, s.t), pts = [], moved = I.mode === 'transform' || I.mode === 'eigen';
  // the axes' reach (a tighter frame when a matrix acts: the cube, the arrows and the eigen-lines are the subject)
  // cross: the two arrows, their parallelogram and a × b are the subject; the axes are drawn short so the arrows fill the stage
  const cx = I.mode === 'cross', ax = moved ? .82 : cx ? M3_XAX : 1.02, an = moved ? .45 : cx ? .12 : .4;
  for (let i = 0; i < 3; i++) { const e = [0, 0, 0]; e[i] = Lx * ax; pts.push(e); const n = [0, 0, 0]; n[i] = -Lx * an; pts.push(n); }
  if (cx && s.cross && I.vecs[1]) pts.push(V3.add(I.vecs[0].v, I.vecs[1].v));
  I.vecs.forEach((q, i) => { if (s.on[i]) pts.push(M3x.ap(Mt, q.v)); });
  if (s.cube || s.basis) for (let i = 0; i < 8; i++) pts.push(M3x.ap(Mt, [i & 1, i & 2 ? 1 : 0, i & 4 ? 1 : 0]));
  if (s.cross > 1) pts.push(I.cr);
  if (s.eig) I.eigs.forEach(e => pts.push(M3x.ap(Mt, V3.mul(e.v, M3_EIGL)), V3.mul(e.v, Lx * .95)));
  return { az: m3n(v.az, I.mode === 'eigen' ? -20 : -52, -360, 360), el: m3n(v.el, I.mode === 'eigen' ? 28 : cx ? 32 : 26, -10, 80), pts, sway: 12, mx: cx ? .86 : .92, my: cx ? .86 : .9 };
}
function m3VecDraw(X) {
  const { I, s, sp, p, ia, B, L, col, bg } = X, Lx = I.Lx, V = I.vecs;
  const tt = lerp(sp.t, s.t, p), Mt = M3x.lerp(M3x.I(), I.M, tt), ap = q => M3x.ap(Mt, q);
  const fade = k => lerp(sp[k] ? 1 : 0, s[k] ? 1 : 0, p);
  const moved = I.mode === 'transform' || I.mode === 'eigen';
  // the floor grid: a still ghost, and (when a matrix acts) the moving grid
  m3FloorGrid(X, Math.ceil(Lx * (moved ? 1 : .8)), 1, 0, 'v', moved ? .1 : .2);
  if (moved) {
    const n = Math.ceil(Lx * .75), cg = m3A(m3Mix(bg, col('a'), .5)), cz = m3A(m3Mix(bg, col('a'), .78));
    for (let i = -n; i <= n; i++) {
      const q = clamp(ia * 1.5 - Math.abs(i) / n * .5); if (q <= 0) continue;
      m3Poly(B.lines, [ap([i, 0, 0]), ap([i, n, 0])], i ? cg : cz, i ? 2 : 3, q); m3Poly(B.lines, [ap([i, 0, 0]), ap([i, -n, 0])], i ? cg : cz, i ? 2 : 3, q);
      m3Poly(B.lines, [ap([0, i, 0]), ap([n, i, 0])], i ? cg : cz, i ? 2 : 3, q); m3Poly(B.lines, [ap([0, i, 0]), ap([-n, i, 0])], i ? cg : cz, i ? 2 : 3, q);
    }
    // the vertical lattice lines through the grid's middle rows, so depth moves too
    for (const [x, y] of [[0, 0], [1, 0], [0, 1], [1, 1]]) m3Poly(B.lines, [ap([x, y, -1]), ap([x, y, 2])], m3A(m3Mix(bg, col('a'), .35)), 1.2, ia);
  }
  const cx = I.mode === 'cross', aw = cx ? 10 : 7, lsz = cx ? 60 : undefined;
  m3Axes(X, cx ? Lx * M3_XAX : Lx, { neg: moved ? .7 : cx ? .12 / M3_XAX : .4, names: asArr(X.v.names).slice(0, 3).map(x => msStr(x, 6)).concat(['x', 'y', 'z']).slice(0, 3) });
  // basis arrows î ĵ k̂ (green, coral, blue) and the unit cube (amber; its volume is the determinant)
  const fb = fade('basis');
  if (fb > .01) [['ok', 'î'], ['no', 'ĵ'], ['a', 'k̂']].forEach(([r, nm], i) => { const e = [0, 0, 0]; e[i] = 1; const tip = ap(e); m3Arrow(B.top, [0, 0, 0], V3.mul(tip, moSmooth(fb)), m3A(m3Mix(bg, col(r), fb)), 6.4); L.add(tip, nm, { c: r, dy: -30, op: fb, pri: 5 }); });
  const fc = fade('cube');
  if (fc > .01) {
    const C = i => ap([i & 1, i & 2 ? 1 : 0, i & 4 ? 1 : 0]), hot = col('hot'), gl = m3A(hot, .13 * fc), ed = m3A(m3Mix(bg, hot, .8 * fc));
    for (const f of [[0, 1, 3, 2], [4, 5, 7, 6], [0, 1, 5, 4], [2, 3, 7, 6], [0, 2, 6, 4], [1, 3, 7, 5]]) m3Quad(B.glass, C(f[0]), C(f[1]), C(f[2]), C(f[3]), gl);
    for (const [a, b] of [[0, 1], [1, 3], [3, 2], [2, 0], [4, 5], [5, 7], [7, 6], [6, 4], [0, 4], [1, 5], [2, 6], [3, 7]]) m3Seg(B.lines, C(a), C(b), ed, 3.2);
  }
  // eigen-lines: through the origin; an arrow on each only stretches by λ while the matrix acts
  const fe = fade('eig');
  if (fe > .01) I.eigs.forEach((e, i) => {
    const vcol = col('v'), Lq = Lx * 1.05;
    m3Poly(B.lines, [V3.mul(e.v, -Lq * fe), V3.mul(e.v, Lq * fe)], m3A(m3Mix(bg, vcol, .55 * fe)), 2.6, 1, { dash: Lx * .04 });
    const base = V3.mul(e.v, M3_EIGL), tip = ap(base);
    m3Arrow(B.top, [0, 0, 0], V3.mul(tip, moSmooth(fe)), m3A(m3Mix(bg, vcol, fe)), 6.4);
    // λ at the far end of its own line (the arrows all start at the origin, so their tips can crowd)
    L.add(V3.mul(e.v, Lq * fe * .97), `λ${i + 1} = ${m3Num(e.l)}`, { c: 'v', dy: -34, op: fe * clamp(tt * 3), pri: 4 - i * .1, font: 'mono' });
  });
  // span: the plane of every a·u + b·v (a translucent sheet with its own grid)
  const fs = fade('span');
  if (fs > .01 && V[1]) {
    const u = V[0].v, w = V[1].v, S = Lx * 1.1 / Math.max(.3, Math.min(V3.len(u), V3.len(w))) * .75 * moSmooth(fs), pc = col('a');
    const Pq = (a, b) => V3.add(V3.mul(u, a * S), V3.mul(w, b * S));
    m3Quad(B.glass, Pq(-1, -1), Pq(1, -1), Pq(1, 1), Pq(-1, 1), m3A(pc, .12 * fs));
    for (let k = -4; k <= 4; k++) { m3Seg(B.lines, Pq(k / 4, -1), Pq(k / 4, 1), m3A(m3Mix(bg, pc, .3 * fs)), 1.1); m3Seg(B.lines, Pq(-1, k / 4), Pq(1, k / 4), m3A(m3Mix(bg, pc, .3 * fs)), 1.1); }
    m3Poly(B.lines, [Pq(-1, -1), Pq(1, -1), Pq(1, 1), Pq(-1, 1), Pq(-1, -1)], m3A(m3Mix(bg, pc, .7 * fs)), 1.8, 1);
  }
  const f3 = lerp(sp.span > 1 ? 1 : 0, s.span > 1 ? 1 : 0, p);
  if (f3 > .01 && V[2]) { const c = col('ok'); for (let k = 0; k < 3; k++) m3Dot(B.halo, V3.mul(V[k].v, 1), Lx * .09, m3A(c, .5 * f3), 3); }
  // cross product: the parallelogram, then the perpendicular arrow
  const fx = fade('cross'), fx2 = lerp(sp.cross > 1 ? 1 : 0, s.cross > 1 ? 1 : 0, p);
  if (fx > .01 && V[1]) {
    const a = V[0].v, b = V[1].v, ab = V3.add(a, b), hc = col('hot');
    m3Quad(B.glass, [0, 0, 0], V3.mul(a, 1), V3.lerp(a, ab, fx), V3.mul(b, fx), m3A(hc, .24 * fx));
    m3Poly(B.lines, [a, V3.lerp(a, ab, fx)], m3A(m3Mix(bg, hc, .7 * fx)), 1.6, 1, { dash: Lx * .03 }); m3Poly(B.lines, [b, V3.lerp(b, ab, fx)], m3A(m3Mix(bg, hc, .7 * fx)), 1.6, 1, { dash: Lx * .03 });
    // while the parallelogram step holds: b slides along a and sweeps out the area, again and again
    const c1 = X.c || {}, sw = s.cross === 1 && !c1.scratch ? (c1.idle || 0) * fx : 0;
    if (sw > .01) { const ph = ((c1.gt || 0) / 2.6) % 1, t = moSmooth(clamp(ph / .8)), fo = sw * (1 - clamp((ph - .85) / .15)), o = V3.mul(a, t);
      m3Quad(B.glass, [0, 0, 0], o, V3.add(o, b), b, m3A(hc, .2 * fo)); m3Seg(B.lines, o, V3.add(o, b), m3A(m3Mix(bg, col('ok'), .8 * fo)), 4); }
    if (fx2 > .01) { const c = I.cr, vc = col('v'); m3Arrow(B.top, [0, 0, 0], V3.mul(c, moSmooth(fx2)), m3A(m3Mix(bg, vc, fx2)), aw);
      L.add(c, `${V[0].lab} × ${V[1].lab}`, { c: 'v', dy: -40, op: fx2, pri: 5, size: lsz });
      // right-angle ticks at the origin
      const e1 = V3.mul(V3.norm(c), Lx * .07), ea = V3.mul(V3.norm(a), Lx * .07), eb = V3.mul(V3.norm(b), Lx * .07), wc = m3A(m3Mix(bg, vc, .8 * fx2));
      m3Poly(B.lines, [ea, V3.add(ea, e1), e1], wc, 1.5, 1); m3Poly(B.lines, [eb, V3.add(eb, e1), e1], wc, 1.5, 1);
      // while a step holds: the right-hand turn from a toward b, swept again and again around a × b
      const c0 = X.c || {}, idle = c0.scratch ? 0 : (c0.idle || 0) * fx2;
      if (idle > .01) {
        const u = V3.norm(a), w = V3.norm(V3.sub(b, V3.mul(u, V3.dot(b, u)))), th = Math.atan2(V3.dot(b, w), V3.dot(b, u));
        const r = Math.min(V3.len(a), V3.len(b)) * .5, ph = ((c0.gt || 0) / 2.4) % 1, q = moSmooth(clamp(ph / .7)), fo = idle * (1 - clamp((ph - .8) / .2));
        const P = t => V3.add(V3.mul(u, r * Math.cos(t)), V3.mul(w, r * Math.sin(t))), arc = [];
        for (let k = 0; k <= 24; k++) arc.push(P(th * (.08 + .84 * q) * k / 24));
        if (fo > .01 && q > .05) { const ac = m3A(m3Mix(bg, vc, .85 * fo)), e = arc[24], d = V3.norm(V3.sub(e, arc[22])); m3Poly(B.top, arc, ac, 5, 1); m3Arrow(B.top, V3.sub(e, V3.mul(d, r * .22)), e, ac, 7); }
      } }
    // its length is the area: the number sits on the parallelogram, which breathes while the step holds
    const fa = fade('area');
    if (fa > .01) { const c0 = X.c || {}, br = c0.scratch ? 0 : .07 * (c0.idle || 0) * Math.sin(2 * Math.PI * (c0.gt || 0) / 1.8);
      m3Quad(B.glass, [0, 0, 0], a, ab, b, m3A(hc, Math.max(0, (.14 + br) * fa)));
      L.add(V3.mul(ab, .5), `area ${m3Num(I.area)}`, { c: 'hot', op: fa, pri: 6, size: lsz }); }
  }
  // projection of b onto a: a drop line, the shadow arrow, a right-angle tick
  const fp = fade('proj'), fp2 = lerp(sp.proj > 1 ? 1 : 0, s.proj > 1 ? 1 : 0, p);
  if (fp > .01 && V[1]) {
    const a = V[0].v, b = V[1].v, pr = I.pr, hc = col('hot');
    m3Poly(B.lines, [V3.mul(a, -Lx / Math.max(.1, V3.len(a))), V3.mul(a, Lx * 1.05 / Math.max(.1, V3.len(a)))], m3A(m3Mix(bg, col('mut'), .45 * fp)), 1.4, 1, { dash: Lx * .03 });
    m3Poly(B.lines, [b, V3.lerp(b, pr, moSmooth(fp))], m3A(m3Mix(bg, hc, .85 * fp)), 2.2, 1, { dash: Lx * .025 });
    if (fp2 > .01) { m3Arrow(B.top, [0, 0, 0], V3.mul(pr, moSmooth(fp2)), m3A(m3Mix(bg, hc, fp2)), 7.6); L.add(V3.mul(pr, .6), 'proj', { c: 'hot', dy: 40, op: fp2, pri: 5, italic: true }); }
    const dn = V3.sub(b, pr); if (V3.len(dn) > 1e-3) { const e1 = V3.mul(V3.norm(dn), Lx * .06), e2 = V3.mul(V3.norm(a), -Lx * .06 * Math.sign(V3.dot(a, pr) || 1)); m3Poly(B.lines, [V3.add(pr, e1), V3.add(V3.add(pr, e1), e2), V3.add(pr, e2)], m3A(m3Mix(bg, hc, .7 * fp)), 1.5, 1); }
  }
  // the arrows themselves (with component guides: tip → floor → axis)
  V.forEach((q, i) => {
    const f = lerp(sp.on[i], s.on[i], p) * clamp(ia * 1.5 - .4); if (f <= .01) return;
    const tip = ap(q.v), c = col(q.col);
    m3Arrow(B.top, [0, 0, 0], V3.mul(tip, moSmooth(f)), m3A(m3Mix(bg, c, f)), aw);
    m3Dot(B.halo, tip, Lx * .03, m3A(c, .35 * f), 3);
    if (q.lab) L.add(tip, q.lab, { c: q.col, dy: -36, dx: 10, op: f, pri: 6 - i * .1, italic: true, size: lsz });
    const fg = lerp(sp.guide ? 1 : 0, s.guide ? 1 : 0, p) * f * (i === V.length - 1 || I.mode === 'vectors' ? 1 : 0);
    if (fg > .01) { const gc = m3A(m3Mix(bg, c, .55 * fg)), fl = [tip[0], tip[1], 0];
      m3Poly(B.lines, [tip, fl], gc, 1.5, 1, { dash: Lx * .025 }); m3Poly(B.lines, [fl, [tip[0], 0, 0]], gc, 1.5, 1, { dash: Lx * .025 }); m3Poly(B.lines, [fl, [0, tip[1], 0]], gc, 1.5, 1, { dash: Lx * .025 }); }
  });
  if (V.length > 1) {
    const f = fade('sum') * (s.on[0] && s.on[1] ? 1 : 0);
    if (f > .01) { const a = V[0].v, b = V[1].v, sm = V3.add(a, b), c = col('v');
      m3Poly(B.lines, [a, V3.lerp(a, sm, moSmooth(f))], m3A(m3Mix(bg, col(V[1].col), .6 * f)), 2, 1, { dash: Lx * .03 });
      m3Arrow(B.top, [0, 0, 0], V3.mul(sm, moSmooth(f)), m3A(m3Mix(bg, c, f)), 7); L.add(sm, `${V[0].lab} + ${V[1].lab}`, { c: 'v', dy: -36, op: f, pri: 6 }); }
  }
}
M3_DEFS.vectors3d = { init: m3VecInit, gen: m3VecGen, apply: m3VecApply, draw: m3VecDraw, key: m3VecKey,
  facts: (v, I) => ({ det: I.det, eig: I.eigs.map(e => e.l), cross: I.cr, area: I.area, proj: I.pr }) };
S.vectors3d = m3Mk('vectors3d', M3_DEFS.vectors3d);

// =====================================================================================================
// neural_net3d — a small fully connected network laid out in depth: neurons light up with their activations as the
// forward pass flows through; weights are line width (|w|) and colour (blue +, coral −); backprop flows back in amber.
// data: layers [n…] (2–6 layers, 1–8 neurons), input [x…], inputs [labels], outputs [labels], activation relu|sigmoid|tanh,
//   target (index of the right answer), lr, seed, az, el.  The weights are seeded (never code); every number shown is computed.
// steps: {f: −1..L−1 (layers lit), b: 0..L (backprop reached: 1 = the output error, L = back to the inputs), hl: [layer, neuron] | −1,
//   upd: 0|1 (weights nudged by one gradient step), cap, read, note}
// =====================================================================================================
const M3_ACT = { relu: [z => Math.max(0, z), z => z > 0 ? 1 : 0], sigmoid: [z => 1 / (1 + Math.exp(-z)), z => { const q = 1 / (1 + Math.exp(-z)); return q * (1 - q); }], tanh: [Math.tanh, z => 1 - Math.tanh(z) ** 2] };
function m3NetFwd(N, W, Bv, x) {
  const act = M3_ACT[N.act][0], A = [x.slice()], Z = [x.slice()];
  for (let l = 0; l < W.length; l++) {
    const z = W[l].map((row, j) => row.reduce((s, w, i) => s + w * A[l][i], Bv[l][j]));
    Z.push(z);
    if (l === W.length - 1) { if (z.length > 1) { const m = Math.max(...z), e = z.map(q => Math.exp(q - m)), S0 = e.reduce((a, b) => a + b, 0); A.push(e.map(q => q / S0)); } else A.push(z.map(q => 1 / (1 + Math.exp(-q)))); }
    else A.push(z.map(act));
  }
  return { A, Z };
}
function m3NetInit(v) {
  let Ls = asArr(v.layers).slice(0, 6).map(n => m3i(n, 3, 1, 8)); if (Ls.length < 2) Ls = [3, 4, 4, 2];
  const act = m3e(v.activation, Object.keys(M3_ACT), 'relu'), rnd = m3Rng(m3i(v.seed, 3, 0, 1e9) * 13 + 5), nL = Ls.length;
  const W = [], Bv = [];
  for (let l = 0; l + 1 < nL; l++) { W.push(Array.from({ length: Ls[l + 1] }, () => Array.from({ length: Ls[l] }, () => rnd.n() * 1.25 / Math.sqrt(Ls[l])))); Bv.push(Array.from({ length: Ls[l + 1] }, () => rnd.n() * .1)); }
  const xin = asArr(v.input), x = Array.from({ length: Ls[0] }, (_, i) => m3n(xin[i], +(.15 + .85 * rnd()).toFixed(2), -3, 3));
  const N = { act, Ls, nL };
  const out = Ls[nL - 1], tgt = m3i(v.target, out > 1 ? 1 : 0, 0, out - 1);
  const F0 = m3NetFwd(N, W, Bv, x), pOut = F0.A[nL - 1], y = pOut.map((_, j) => j === tgt ? 1 : 0);
  const loss = out > 1 ? -Math.log(Math.max(1e-12, pOut[tgt])) : -(tgt ? Math.log(pOut[0]) : Math.log(1 - pOut[0]));
  // backprop (softmax / sigmoid + cross-entropy): δ_out = p − y;  δ_l = (Wᵀ δ_{l+1}) ⊙ act′(z_l);  ∂L/∂W_l = δ_{l+1} a_lᵀ
  const dlt = Array(nL); dlt[nL - 1] = out > 1 ? pOut.map((q, j) => q - y[j]) : [pOut[0] - tgt];
  for (let l = nL - 2; l >= 1; l--) dlt[l] = Array.from({ length: Ls[l] }, (_, i) => W[l].reduce((s, row, j) => s + row[i] * dlt[l + 1][j], 0) * M3_ACT[act][1](F0.Z[l][i]));
  dlt[0] = Array.from({ length: Ls[0] }, (_, i) => W[0].reduce((s, row, j) => s + row[i] * dlt[1][j], 0));
  const dW = W.map((Wl, l) => Wl.map((row, j) => row.map((w, i) => dlt[l + 1][j] * F0.A[l][i])));
  let lr = m3n(v.lr, .5, .01, 5), W1, B1, p1;
  for (let k = 0; k < 6; k++) { W1 = W.map((Wl, l) => Wl.map((row, j) => row.map((w, i) => w - lr * dW[l][j][i]))); B1 = Bv.map((bl, l) => bl.map((b, j) => b - lr * dlt[l + 1][j])); p1 = m3NetFwd(N, W1, B1, x).A[nL - 1]; if ((out > 1 ? p1[tgt] : (tgt ? p1[0] : 1 - p1[0])) > (out > 1 ? pOut[tgt] : (tgt ? pOut[0] : 1 - pOut[0]))) break; lr /= 2; }
  // positions. Landscape: layers along x (left → right), neurons stacked in z. Vertical (a tall stage): the signal flows
  // top → bottom, layers stacked in z, neurons side by side in x. Past 5 neurons a layer folds into two staggered rows in depth.
  const flow = VERT ? 'down' : 'right', gap = VERT ? clamp(6.3 / Math.max(1, nL - 1), 1.3, 2.3) : 2.2;   // vertical: layers spread down the tall stage
  const pos = Ls.map((n, l) => Array.from({ length: n }, (_, j) => {
    const two = n > 5, r = two ? Math.floor(j / 2) : j, rows = two ? Math.ceil(n / 2) : n, across = ((rows - 1) / 2 - r) * (two ? (VERT ? 1.7 : 1.25) : (VERT ? 2.1 : 1.15)) + (two && j % 2 ? -.28 : 0), depth = two ? (j % 2 ? .45 : -.45) : 0, along = (l - (nL - 1) / 2) * gap;
    return flow === 'down' ? [-across, depth, -along] : [along, depth, across];
  }));
  const labs = (a, n, d) => Array.from({ length: n }, (_, i) => asArr(a)[i] != null ? msStr(asArr(a)[i], 10) : d(i));
  const I = { f: -1, b: 0, hl: -1, upd: 0 };
  m3Hide(I, 'flow', flow); m3Hide(I, 'N', N); m3Hide(I, 'W', W); m3Hide(I, 'B', Bv); m3Hide(I, 'W1', W1); m3Hide(I, 'x', x); m3Hide(I, 'F', F0); m3Hide(I, 'p0', pOut); m3Hide(I, 'p1', p1); m3Hide(I, 'tgt', tgt);
  m3Hide(I, 'loss', loss); m3Hide(I, 'dlt', dlt); m3Hide(I, 'dW', dW); m3Hide(I, 'pos', pos); m3Hide(I, 'lr', lr);
  m3Hide(I, 'inL', labs(v.inputs, Ls[0], i => `x_${i + 1}`)); m3Hide(I, 'outL', labs(v.outputs, Ls[nL - 1], i => `y_${i + 1}`));
  m3Hide(I, 'wmax', Math.max(1e-6, ...W.flat(2).map(Math.abs))); m3Hide(I, 'gmax', Math.max(1e-9, ...dW.flat(2).map(Math.abs)));
  return I;
}
function m3NetApply(s, d, i, I) {
  const nL = I.N.nL;
  if (d.f !== undefined) s.f = m3i(d.f, -1, -1, nL - 1);
  if (d.b !== undefined) s.b = m3i(d.b, 0, 0, nL);
  if (d.upd !== undefined) s.upd = d.upd ? 1 : 0;
  if (d.hl !== undefined) { const a = asArr(d.hl); const l = m3i(a[0], -1, -1, nL - 1); s.hl = Array.isArray(d.hl) && l >= 0 ? l * 16 + m3i(a[1], 0, 0, I.N.Ls[l] - 1) : -1; }
  return s;
}
const m3NetProbs = (I, p) => I.outL.map((nm, j) => `${nm} ${msF(p[j], 2)}`).join(' · ');
function m3NetGen(v, I) {
  const D = [], { Ls, nL, act } = I.N, mode = m3e(v.mode, ['forward', 'backprop', 'both'], 'both'), F = I.F;
  // the neuron to open up: the most active one in the first hidden layer
  const l1 = 1, j1 = F.A[1].reduce((b, a, j) => a > F.A[1][b] ? j : b, 0);
  const zz = F.Z[1][j1], aa = F.A[1][j1], best = I.p0.reduce((b, q, j) => q > I.p0[b] ? j : b, 0);
  if (mode !== 'backprop') {
    D.push({ cap: 'a network: layers of neurons', read: Ls.join(' → ') });
    D.push({ g: 1, f: 0, cap: 'the input goes in', read: `x = (${I.x.map(q => msG(q, 2)).join(', ')})` });
    for (let l = 1; l < nL; l++) {
      D.push({ g: 1, f: l, long: 1, cap: l === 1 ? `weighted sums, then ${act}` : l === nL - 1 ? 'the last layer gives the answer' : 'and again, layer by layer', read: l === nL - 1 ? m3NetProbs(I, I.p0) : undefined });
      if (l === 1 && nL > 2) { D.push({ g: 1, hl: [l1, j1], cap: 'one neuron, up close', read: `z = ${msF(zz, 2)} → ${act}(z) = ${msF(aa, 2)}` }); D.push({ hl: -1, cap: 'every neuron does the same' }); }
    }
    if (mode === 'forward') D.push({ g: 1, cap: `its guess: ${I.outL[best]}`, read: m3NetProbs(I, I.p0) });
  } else D.push({ f: nL - 1, cap: 'the forward pass made a guess', read: m3NetProbs(I, I.p0) });
  if (mode !== 'forward') {
    const pt = Ls[nL - 1] > 1 ? I.p0[I.tgt] : (I.tgt ? I.p0[0] : 1 - I.p0[0]), p1 = Ls[nL - 1] > 1 ? I.p1[I.tgt] : (I.tgt ? I.p1[0] : 1 - I.p1[0]);
    // the shown probability carries enough digits that −log of it gives the shown loss (−log 0.06 is 2.81, not 2.89)
    let ptS = msF(pt, 2); for (let d = 3; d <= 4 && msF(-Math.log(Math.max(1e-9, +ptS)), 2) !== msF(I.loss, 2); d++) ptS = msF(pt, d);
    D.push({ g: 1, b: 1, cap: `the right answer: ${I.outL[I.tgt]}`, read: `loss = −log ${ptS} = ${msF(I.loss, 2)}` });
    for (let k = 2; k <= nL; k++) D.push({ g: k === 2 ? 1 : 0, b: k, cap: 'the error flows backward' });
    D.push({ g: 1, cap: 'each weight gets its share of the blame', note: 'bright = big gradient' });
    D.push({ g: 1, upd: 1, long: 1, cap: 'nudge every weight downhill', read: `${I.outL[I.tgt]}: ${msF(pt, 2)} → ${msF(p1, 2)}` });
  }
  return D;
}
function m3NetKey(v, I, s) {
  const pos = I.pos, nL = I.N.nL, pts = [];
  const down = I.flow === 'down';
  // every neuron (with room for its sphere) and its labels: inputs above / left, outputs below / right
  pos.forEach((L0, l) => L0.forEach(q => {
    for (const d of [[.36, 0, 0], [-.36, 0, 0], [0, 0, .36], [0, 0, -.36]]) pts.push(V3.add(q, d));
    if (l === 0) pts.push(V3.add(q, down ? [0, 0, .78] : [-1.2, 0, 0]));
    if (l === nL - 1) pts.push(...(down ? [V3.add(q, [0, 0, -1.25]), V3.add(q, [.45, 0, -1.25]), V3.add(q, [-.45, 0, -1.25])] : [V3.add(q, [1.5, 0, 0])]));
  }));
  const base = { az: m3n(v.az, down ? -80 : -68, -360, 360), el: m3n(v.el, down ? 10 : 14, -20, 70), pts, sway: 9, mx: .93, my: .92 };
  if (s.hl >= 0) {   // one neuron up close: the camera fills the stage with its layer and the layer feeding it
    const l = Math.floor(s.hl / 16), sub = [...pos[l - 1] || [], ...pos[l]].flatMap(q => [V3.add(q, [0, 0, .45]), V3.add(q, [0, 0, -.45]), V3.add(q, [-.5, 0, 0]), V3.add(q, [.5, 0, 0])]);
    return { ...base, pts: sub, az: base.az + 14, el: base.el + 6, mx: .9, my: .86 };
  }
  return base;
}
function m3NetDraw(X) {
  const { I, s, sp, p, praw, ia, B, L, col, bg, c } = X, { Ls, nL } = I.N, pos = I.pos, F = I.F;
  const Ff = lerp(sp.f, s.f, p), Bf = lerp(sp.b, s.b, p), up = lerp(sp.upd, s.upd, p);
  const lit = l => moSmooth(clamp((Ff - l) / .25 + 1));                       // 0..1, layer l lights as the signal arrives
  const amax = F.A.map(a => Math.max(1e-6, ...a.map(Math.abs)));
  const hlOf = q => q >= 0 ? [Math.floor(q / 16), q % 16] : null, H0 = hlOf(sp.hl), H1 = hlOf(s.hl);
  const hlA = (l, j) => lerp(H0 && H0[0] === l && H0[1] === j ? 1 : 0, H1 && H1[0] === l && H1[1] === j ? 1 : 0, p);
  const anyHl = lerp(H0 ? 1 : 0, H1 ? 1 : 0, p);
  const blue = col('a'), red = col('no'), hot = col('hot'), fg = col('fg'), mut = col('mut');
  // reaching back: the edge layer l→l+1 is crossed by the backward pulse while Bf goes from L−1−l to L−l
  const back = l => clamp(Bf - (nL - 1 - l));
  const idle = c && !c.scratch ? (c.idle || 0) : 0, ph = c ? ((c.gt || 0) / 2.4) % 1 : -1;
  for (let l = 0; l + 1 < nL; l++) {
    const Wl = I.W[l], W1 = I.W1[l], g = I.dW[l];
    const into = lit(l + 1), passing = clamp(Ff - l), bk = back(l);
    for (let j = 0; j < Ls[l + 1]; j++) for (let i = 0; i < Ls[l]; i++) {
      const w = lerp(Wl[j][i], W1[j][i], up), aw = Math.abs(w) / I.wmax, dd = V3.norm(V3.sub(pos[l + 1][j], pos[l][i])), A0 = V3.add(pos[l][i], V3.mul(dd, .29)), B0 = V3.sub(pos[l + 1][j], V3.mul(dd, .31));
      const sig = Math.abs(w * F.A[l][i]) / Math.max(1e-6, ...Wl.flat().map(Math.abs)) / amax[l];   // how much flows on this edge
      const h1 = hlA(l + 1, j);
      let a = (.16 + .5 * aw) * (1 + .9 * into * clamp(sig)) * (1 - .75 * anyHl * (1 - h1));
      let cc = m3Mix(bg, w >= 0 ? blue : red, clamp(a));
      const gb = Math.abs(g[j][i]) / I.gmax * clamp(bk * 1.5 - .5) * (1 - up * .6);
      if (gb > .01) cc = m3Mix(cc, hot, clamp(gb * 1.2));
      const rev = clamp(ia * 1.6 - .35 - l * .12);
      if (rev > 0) m3Seg(B.lines, A0, V3.lerp(A0, B0, moSmooth(rev)), m3A(cc), (1.6 + 3.6 * aw) * (1 + .5 * h1));
      // forward pulse
      if (passing > 0 && passing < 1 && Ff > sp.f - 1e-6 && s.f > sp.f) { const u = moSmooth(passing), q = V3.lerp(A0, B0, u), st = clamp(sig) * Math.sin(Math.PI * u);
        if (st > .03) { m3Dot(B.halo, q, .32, m3A(blue, .6 * st), 3); m3Dot(B.dots, q, .055 + .04 * clamp(sig), m3A(m3Mix(bg, fg, st)), 0); } }
      // while a finished pass is held, its signal keeps flowing (a looping pulse every 2.4 s: blue forward, amber backward
      // weighted by the blame), so a long narrated hold never sits still; it fades out before the next step moves
      if (idle > .01 && ph >= 0) {
        const bw = Bf >= nL - 1 - 1e-3 && up < .999, fw = !bw && Ff >= nL - 1 - 1e-3 && Bf < .001;
        if (bw || fw) { const uu = clamp(ph * (nL - 1) - (bw ? nL - 2 - l : l)), u = moSmooth(uu), q = bw ? V3.lerp(B0, A0, u) : V3.lerp(A0, B0, u);
          const st = idle * Math.sin(Math.PI * uu) * (bw ? Math.abs(g[j][i]) / I.gmax * (1 - up) : clamp(sig)), cl = bw ? hot : blue;
          if (st > .03) { m3Dot(B.halo, q, .3, m3A(cl, .55 * st), 3); m3Dot(B.dots, q, .05, m3A(m3Mix(bg, bw ? hot : fg, st)), 0); } }
      }
      // backward pulse (amber)
      if (bk > 0 && bk < 1 && s.b > sp.b) { const u = moSmooth(bk), q = V3.lerp(B0, A0, u), st = Math.abs(g[j][i]) / I.gmax * Math.sin(Math.PI * u);
        if (st > .03) { m3Dot(B.halo, q, .34, m3A(hot, .65 * st), 3); m3Dot(B.dots, q, .06, m3A(m3Mix(bg, hot, st)), 0); } }
    }
  }
  // neurons
  const pOut = I.p0.map((q, j) => lerp(q, I.p1[j], up));
  const dmax = I.dlt.map(d => Math.max(1e-9, ...asArr(d).map(Math.abs)));
  pos.forEach((L0, l) => L0.forEach((q, j) => {
    const rev = clamp(ia * 1.8 - .2 - l * .1); if (rev <= 0) return;
    const on = lit(l), act = l === nL - 1 ? pOut[j] : Math.abs(F.A[l][j]) / amax[l], h1 = hlA(l, j);
    const base = m3Mix(bg, fg, .07), body = m3Mix(base, l === nL - 1 ? hot : fg, clamp(on * (.12 + .88 * act)));
    const r = .27 * moSmooth(rev) * (1 + .15 * h1);
    m3Dot(B.dots, q, r, m3A(body), 0);
    m3Dot(B.dots, q, r * 1.08, m3A(m3Mix(bg, h1 > .01 ? hot : mut, (.5 + .5 * h1) * (1 - .6 * anyHl * (1 - h1)))), 2, 2.2);
    if (on * act > .05) m3Dot(B.halo, q, r * 2.2, m3A(l === nL - 1 ? hot : fg, .22 * on * act), 3);
    // backprop: an amber ring on every neuron the error has reached, brighter for a bigger error signal
    const rb = clamp(Bf - (nL - 1 - l)), dv = Math.abs(asArr(I.dlt[l])[j] || 0) / dmax[l];
    if (rb > .01) m3Dot(B.dots, q, r * (1.32 + .2 * dv), m3A(m3Mix(bg, hot, rb * (.35 + .65 * dv) * (1 - .7 * up))), 2, 2.6);
    // values beside the neurons: inputs on the left, output probabilities on the right
    const down = I.flow === 'down', oc = j === I.tgt && Bf >= 1 ? 'hot' : 'fg', oo = rev * clamp(on * 1.2 - .1);
    if (l === 0) L.add(q, `${I.inL[j]}`, down ? { dy: -62, c: 'mut', italic: true, op: rev * (1 - .6 * anyHl), pri: 2 } : { dx: -44, anchor: 'end', c: 'mut', italic: true, op: rev * (1 - .6 * anyHl), pri: 2 });
    if (l === nL - 1) {
      if (down) { L.add(q, `${I.outL[j]}`, { dy: 64, c: oc, op: oo, pri: 3, italic: true }); L.add(q, msF(pOut[j], 2), { dy: 122, c: oc, op: oo, pri: 3, font: 'mono' }); }
      else L.add(q, `${I.outL[j]} ${msF(pOut[j], 2)}`, { dx: 44, anchor: 'start', c: oc, op: oo, pri: 3, font: 'mono' });
    }
    if (h1 > .01) L.add(q, msF(F.A[l][j], 2), { dy: -60, c: 'hot', op: h1, pri: 5, font: 'mono' });
  }));
  void praw; void c;
}
M3_DEFS.neural_net3d = { init: m3NetInit, gen: m3NetGen, apply: m3NetApply, draw: m3NetDraw, key: m3NetKey,
  facts: (v, I) => ({ p0: I.p0, p1: I.p1, loss: I.loss, target: I.tgt }) };
S.neural_net3d = m3Mk('neural_net3d', M3_DEFS.neural_net3d);

// =====================================================================================================
// points3d — data in 3D: k-means clustering, PCA (cloud → principal axes → plane → flatten), a linear classifier's
// decision plane, k nearest neighbours. Points float over a floor grid with soft shadows (the depth cue).
// data: mode cloud|kmeans|pca|classify|knn, points [[x,y,z,class]] (≤ 300; |coords| ≤ 10) or clusters [{center, n, spread}]
//   (≤ 5), n, seed, k (k-means), init [[x,y,z]…] (k-means start), sd [3 spreads] (pca), query [x,y,z] + kn (knn),
//   classes [names], az, el.  Every number shown is computed from the points.
// steps: {km: −1..2T (k-means: 0 centroids, odd = assign, even = move), pc: 0..3, plane, flat, norm, side, q, nn: 0..kn, vote, cap, read, note}
// =====================================================================================================
const M3_PMODES = ['cloud', 'kmeans', 'pca', 'classify', 'knn'];
const M3_PCOL = ['ok', 'no', 'a', 'hot', 'v'], M3_PNAME = { ok: 'green', no: 'coral', a: 'blue', hot: 'amber', v: 'violet' };
const M3_PCL = { kmeans: [[[-1.7, -1.1, .5], .55], [[1.6, -.9, -.3], .55], [[.1, 1.7, 1.1], .55]], classify: [[[-1.1, -.8, -.6], .75], [[1.1, .8, .6], .75]],
  knn: [[[-1.5, -1, .3], .65], [[1.4, -.8, -.2], .65], [[0, 1.5, .8], .65]], cloud: [[[-1.2, -.6, 0], .6], [[1.2, .7, .4], .6]] };
function m3PtsInit(v) {
  const mode = m3e(v.mode, M3_PMODES, 'cloud'), rnd = m3Rng(m3i(v.seed, 11, 0, 1e9) * 7 + 3);
  let P = [], cls = [];
  if (Array.isArray(v.points) && v.points.length) v.points.slice(0, 300).forEach(q => { const a = asArr(q); P.push(m3v3(a, [0, 0, 0], 10)); cls.push(m3i(a[3], 0, 0, 4)); });
  else if (mode === 'pca') {
    const n = m3i(v.n, 110, 20, 300), sd = m3v3(v.sd, [1.9, 1.1, .4], 5).map(x => Math.max(.02, Math.abs(x)));
    const a1 = .55, a2 = .85, c1 = Math.cos(a1), s1 = Math.sin(a1), c2 = Math.cos(a2), s2 = Math.sin(a2);
    for (let i = 0; i < n; i++) { const x = sd[0] * rnd.n(), y = sd[1] * rnd.n(), z = sd[2] * rnd.n(); const y2 = c2 * y - s2 * z, z2 = s2 * y + c2 * z; P.push([c1 * x - s1 * y2, s1 * x + c1 * y2, z2 + .2 * x]); cls.push(0); }
  } else {
    const def = M3_PCL[mode] || M3_PCL.cloud, cl = Array.isArray(v.clusters) && v.clusters.length ? v.clusters.slice(0, 5) : def.map(([c, s]) => ({ center: c, spread: s }));
    cl.forEach((c, ci) => { c = c && typeof c === 'object' ? c : {}; const ctr = m3v3(c.center, [0, 0, 0], 8), sp = m3n(c.spread, .6, .05, 4), n = m3i(c.n ?? v.n, mode === 'knn' ? 22 : mode === 'classify' ? 32 : 28, 2, Math.floor(300 / cl.length));
      for (let i = 0; i < n; i++) { P.push([ctr[0] + sp * rnd.n(), ctr[1] + sp * rnd.n(), ctr[2] + sp * rnd.n()]); cls.push(ci); } });
  }
  if (!P.length) { P = [[0, 0, 0]]; cls = [0]; }
  const n = P.length, mean = [0, 1, 2].map(k => P.reduce((s, q) => s + q[k], 0) / n);
  const bb = m3BBox(P), ext = Math.max(1, bb[3] - bb[0], bb[4] - bb[1], bb[5] - bb[2]), zf = bb[2] - ext * .18;
  const I = { mode, km: -1, pc: 0, plane: 0, flat: 0, edge: 0, norm: 0, side: 0, q: 0, nn: 0, vote: 0 };
  m3Hide(I, 'P', P); m3Hide(I, 'cls', cls); m3Hide(I, 'mean', mean); m3Hide(I, 'bb', bb); m3Hide(I, 'ext', ext); m3Hide(I, 'zf', zf);
  m3Hide(I, 'names', Array.from({ length: 5 }, (_, i) => asArr(v.classes)[i] != null ? msStr(asArr(v.classes)[i], 12) : M3_PNAME[M3_PCOL[i]]));
  const d2 = (a, b) => (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2;
  if (mode === 'kmeans') {
    const k = m3i(v.k, 3, 1, 5), init = asArr(v.init);
    let C = Array.from({ length: k }, (_, j) => init[j] ? m3v3(init[j], [0, 0, 0], 10) : P[Math.floor(rnd() * n)].slice());
    const Cs = [C], As = [], In = [];
    for (let t = 0; t < 15; t++) {
      const A = P.map(q => { let b = 0; for (let j = 1; j < k; j++) if (d2(q, C[j]) < d2(q, C[b])) b = j; return b; });
      As.push(A); In.push(P.reduce((s, q, i) => s + d2(q, C[A[i]]), 0));
      const C1 = C.map((c, j) => { const m = P.filter((_, i) => A[i] === j); return m.length ? [0, 1, 2].map(x => m.reduce((s, q) => s + q[x], 0) / m.length) : c; });
      const moved = C1.some((c, j) => d2(c, C[j]) > 1e-10); C = C1; Cs.push(C);
      if (!moved) break;
    }
    m3Hide(I, 'k', k); m3Hide(I, 'Cs', Cs); m3Hide(I, 'As', As); m3Hide(I, 'In', In);
  }
  if (mode === 'pca') {
    const Cv = [0, 1, 2].flatMap(a => [0, 1, 2].map(b => P.reduce((s, q) => s + (q[a] - mean[a]) * (q[b] - mean[b]), 0) / Math.max(1, n - 1)));
    const E = m3SymEig(Cv), tot = Math.max(1e-12, E.reduce((s, e) => s + Math.max(0, e.l), 0));
    m3Hide(I, 'E', E); m3Hide(I, 'frac', E.map(e => Math.max(0, e.l) / tot));
  }
  if (mode === 'classify') {
    // Fisher's linear discriminant: w = S_w⁻¹ (m₁ − m₀), the plane halfway between the class means
    const g = c => P.filter((_, i) => (cls[i] ? 1 : 0) === c), m = c => { const q = g(c); return [0, 1, 2].map(x => q.reduce((s, p) => s + p[x], 0) / Math.max(1, q.length)); };
    const m0 = m(0), m1 = m(1), Sw = [0, 1, 2].flatMap(a => [0, 1, 2].map(b => [0, 1].reduce((s, c) => { const mc = c ? m1 : m0; return s + g(c).reduce((t, p) => t + (p[a] - mc[a]) * (p[b] - mc[b]), 0); }, 0) + (a === b ? 1e-3 : 0)));
    const det = M3x.det(Sw), inv = Math.abs(det) < 1e-12 ? M3x.I() : [0, 1, 2].flatMap(i => [0, 1, 2].map(j => { const r = [0, 1, 2].filter(x => x !== j), c = [0, 1, 2].filter(x => x !== i); return ((i + j) % 2 ? -1 : 1) * (Sw[r[0] * 3 + c[0]] * Sw[r[1] * 3 + c[1]] - Sw[r[0] * 3 + c[1]] * Sw[r[1] * 3 + c[0]]) / det; }));
    let w = V3.norm(M3x.ap(inv, V3.sub(m1, m0))); const b = -V3.dot(w, V3.lerp(m0, m1, .5));
    const pred = P.map(q => V3.dot(w, q) + b > 0 ? 1 : 0), ok = pred.filter((y, i) => y === (cls[i] ? 1 : 0)).length;
    m3Hide(I, 'w', w); m3Hide(I, 'b', b); m3Hide(I, 'pred', pred); m3Hide(I, 'acc', ok / n); m3Hide(I, 'n01', [g(0).length, g(1).length]);
  }
  if (mode === 'knn') {
    const q = m3v3(v.query, [-.35, -.15, .45], 10), kn = Math.min(n, m3i(v.kn, 5, 1, 15));
    const order = P.map((p, i) => [d2(p, q), i]).sort((a, b) => a[0] - b[0]).slice(0, kn).map(x => x[1]);
    const votes = [0, 0, 0, 0, 0]; order.forEach(i => votes[cls[i]]++);
    const win = votes.reduce((b, x, j) => x > votes[b] ? j : b, 0);
    m3Hide(I, 'query', q); m3Hide(I, 'kn', kn); m3Hide(I, 'order', order); m3Hide(I, 'votes', votes); m3Hide(I, 'win', win);
  }
  return I;
}
function m3PtsApply(s, d, i, I) {
  if (d.km !== undefined && I.Cs) s.km = m3i(d.km, -1, -1, 2 * (I.Cs.length - 1));
  if (d.pc !== undefined) s.pc = m3i(d.pc, 0, 0, 3);
  if (d.flat !== undefined) s.flat = m3n(d.flat, 0, 0, 1);
  if (d.nn !== undefined) s.nn = m3i(d.nn, 0, 0, I.kn || 0);
  for (const k of ['plane', 'norm', 'side', 'q', 'vote', 'edge']) if (d[k] !== undefined) s[k] = d[k] ? 1 : 0;
  return s;
}
const m3Pct = f => `${msG(f * 100, f > .995 || f < .005 ? 1 : 0)}%`;
function m3PtsGen(v, I) {
  const D = [], n = I.P.length, nm = I.names;
  switch (I.mode) {
    case 'kmeans': {
      const T = I.Cs.length - 1, sp = t => msF(I.In[Math.min(t, I.In.length - 1)], 1);
      D.push({ cap: 'points in 3D, no labels', read: `${n} points` });
      D.push({ g: 1, km: 0, cap: `drop ${I.k} centroids at random` });
      D.push({ g: 1, km: 1, cap: 'each point joins its nearest centroid', read: `spread = ${sp(0)}` });
      D.push({ g: 1, km: 2, long: 1, cap: 'each centroid moves to its group\'s mean' });
      for (let t = 1; t < T; t++) D.push({ g: t === 1 ? 1 : 0, km: 2 * t + 2, cap: t === 1 ? 'repeat: assign, then move' : `round ${t + 1}`, read: `spread = ${sp(t)}` });
      D.push({ g: 1, cap: 'nothing moves: converged', read: `spread = ${sp(T)}`, note: `${T} rounds` });
      break; }
    case 'pca': {
      const f = I.frac;
      D.push({ cap: 'a cloud: three numbers per point', read: `${n} points` });
      D.push({ g: 1, pc: 1, cap: 'the direction of most spread', read: `PC1 ${m3Pct(f[0])}` });
      D.push({ g: 1, pc: 2, cap: 'the most spread at right angles', read: `PC1 ${m3Pct(f[0])} · PC2 ${m3Pct(f[1])}` });
      D.push({ g: 1, pc: 3, cap: 'what is left is thin', read: `PC1 ${m3Pct(f[0])} · PC2 ${m3Pct(f[1])} · PC3 ${m3Pct(f[2])}` });
      D.push({ g: 1, plane: 1, cap: 'keep the top two: a plane' });
      // seen edge-on while the points drop onto the plane (face-on, the drop is along the line of sight and invisible),
      // then face-on again: what is left is a flat, two-number picture
      D.push({ g: 1, edge: 1, cap: 'seen from the side: nearly flat' });
      D.push({ g: 1, flat: 1, long: 1, cap: 'project every point onto it' });
      D.push({ g: 1, edge: 0, cap: `two numbers each, ${m3Pct(f[0] + f[1])} of the spread kept`, read: `kept: ${m3Pct(f[0] + f[1])}` });
      break; }
    case 'classify':
      D.push({ cap: 'two kinds of points', read: `${I.n01[0]} ${nm[0]}, ${I.n01[1]} ${nm[1]}` });
      D.push({ g: 1, plane: 1, long: 1, cap: 'a flat plane splits the space', read: 'w·x + b = 0' });
      D.push({ g: 1, norm: 1, cap: `w points to the ${nm[1]} side` });
      D.push({ g: 1, side: 1, cap: `${m3Pct(I.acc)} land on the right side`, read: `accuracy = ${m3Pct(I.acc)}` });
      break;
    case 'knn': {
      const vs = I.votes.map((x, j) => x ? `${nm[j]} ${x}` : '').filter(Boolean).join(' · ');
      D.push({ cap: 'labelled points, three kinds' });
      D.push({ g: 1, q: 1, cap: 'a new point: which kind is it?', read: `query = ${m3Vec(I.query)}` });
      D.push({ g: 1, nn: I.kn, long: 1, cap: `find its ${I.kn} nearest neighbours`, read: `k = ${I.kn}` });
      D.push({ g: 1, vote: 1, cap: `they vote: ${nm[I.win]} wins`, read: vs });
      break; }
    default:
      D.push({ cap: 'points in 3D', read: `${n} points` });
      D.push({ g: 1, cap: 'turn it, and the structure shows' });
  }
  return D;
}
function m3PtsKey(v, I, s) {
  // the frame hugs the points themselves and their floor shadows (not the bounding box, whose corners are empty air)
  const P = I.P, st = Math.max(1, Math.floor(P.length / 90)), pts = [];
  for (let i = 0; i < P.length; i += st) pts.push(P[i], [P[i][0], P[i][1], I.zf]);
  // k-means: the centroids (and their halos) stay in frame, wherever the random start dropped them
  if (I.mode === 'kmeans' && I.Cs && s.km >= 0) { const C = I.Cs[Math.min(I.Cs.length - 1, Math.floor(Math.max(0, s.km) / 2))], e = I.ext * .06; C.forEach(q => pts.push(V3.add(q, [e, e, e]), V3.sub(q, [e, e, e]))); }
  if (I.mode === 'classify' && s.plane) { const w = I.w, m = I.mean, ctr = V3.sub(m, V3.mul(w, V3.dot(w, m) + I.b)), t1 = V3.norm(V3.cross(w, Math.abs(w[2]) < .9 ? [0, 0, 1] : [1, 0, 0])), t2 = V3.cross(w, t1), S0 = I.ext * .42;
    for (const [x, y] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) pts.push(V3.add(ctr, V3.add(V3.mul(t1, x * S0), V3.mul(t2, y * S0)))); }
  const K = { az: m3n(v.az, I.mode === 'classify' ? -15 : -50, -360, 360), el: m3n(v.el, I.mode === 'pca' ? 26 : 22, -10, 80), pts, sway: 14, mx: .93, my: .9 };
  if (I.mode === 'pca' && s.edge && I.E && I.E[2]) {
    // the view direction turned into the PC1–PC2 plane, then tipped 9° out of it (so the sheet reads as a thin slab)
    const n = V3.norm(I.E[2].v), az = K.az * D2R, el = K.el * D2R, u0 = [Math.cos(el) * Math.cos(az), Math.cos(el) * Math.sin(az), Math.sin(el)];
    let u = V3.sub(u0, V3.mul(n, V3.dot(u0, n))); if (V3.len(u) < 1e-6) u = V3.cross(n, [0, 0, 1]);
    u = V3.norm(V3.add(V3.norm(u), V3.mul(n, Math.tan(9 * D2R) * Math.sign(V3.dot(u0, n) || 1))));
    return { ...K, az: Math.atan2(u[1], u[0]) / D2R, el: clamp(Math.asin(clamp(u[2], -1, 1)) / D2R, -10, 80), sway: 4 };
  }
  return K;
}
function m3PtsDraw(X) {
  const { I, s, sp, p, ia, B, L, col, bg } = X, P = I.P, n = P.length, ext = I.ext, r0 = ext * (n > 150 ? .022 : .027);
  const fade = k => lerp(sp[k] ? 1 : 0, s[k] ? 1 : 0, p);
  const b = I.bb, gs = Math.max(.5, Math.round(ext / 6 * 2) / 2), gn = Math.ceil(Math.max(Math.abs(b[0]), Math.abs(b[3]), Math.abs(b[1]), Math.abs(b[4])) / gs) + 1;
  m3FloorGrid(X, gn, gs, I.zf, 'p', .16);
  // colours per point (by mode / step)
  let ptCol = i => col(M3_PCOL[I.cls[i]] || 'fg');
  let pos = i => P[i];
  if (I.mode === 'pca') ptCol = () => col('a');
  if (I.mode === 'kmeans') {
    const fg = m3Mix(bg, col('fg'), .55), T = I.Cs.length - 1;
    const asgAt = q => q < 1 ? null : I.As[Math.min(I.As.length - 1, Math.floor((q - 1) / 2))];
    const A0 = asgAt(sp.km), A1 = asgAt(s.km), cAt = i => (A => A ? col(M3_PCOL[A[i]]) : fg);
    ptCol = i => m3Mix(cAt(i)(A0), cAt(i)(A1), p);
    // centroids: lerp between step positions; their trail; assignment spokes while assigning
    const CAt = q => I.Cs[Math.max(0, Math.min(T, Math.floor(Math.max(0, q) / 2)))];
    const C0 = CAt(sp.km), C1 = CAt(s.km), on = lerp(sp.km >= 0 ? 1 : 0, s.km >= 0 ? 1 : 0, p);
    const spoke = lerp(sp.km > 0 && sp.km % 2 ? 1 : 0, s.km > 0 && s.km % 2 ? 1 : 0, p);
    for (let j = 0; j < I.k && on > .01; j++) {
      const cj = V3.lerp((sp.km >= 0 ? C0 : C1)[j], C1[j], moSmooth(p)), cc = col(M3_PCOL[j]);
      const last = Math.floor(Math.max(0, s.km) / 2), trail = []; for (let t = 0; t <= last; t++) trail.push(I.Cs[t][j]);
      trail[trail.length - 1] = cj; if (trail.length > 1) m3Poly(B.lines, trail, m3A(m3Mix(bg, cc, .55 * on)), 2, 1, { dash: ext * .02 });
      m3Dot(B.dots, cj, r0 * 2.6 * moSmooth(on), m3A(m3Mix(bg, cc, on)), 0); m3Dot(B.dots, cj, r0 * 3.4, m3A(m3Mix(bg, col('fg'), on)), 2, 2.5);
      m3Dot(B.halo, cj, r0 * 8, m3A(cc, .35 * on), 3);
      if (spoke > .01 && A1) for (let i = 0; i < n; i++) if (A1[i] === j) m3Seg(B.lines, P[i], cj, m3A(m3Mix(bg, cc, .34 * spoke)), 1.6);
      m3Seg(B.lines, [cj[0], cj[1], I.zf], cj, m3A(m3Mix(bg, cc, .25 * on)), 1);
    }
    // while a step holds: a ripple runs out from each centroid through the points nearest to it (its territory)
    const c0 = X.c || {}, hold = c0.scratch || p < 1 ? 0 : (c0.idle || 0) * on;
    if (hold > .01) {
      const near = i => { let b = 0, bd = Infinity; for (let j = 0; j < I.k; j++) { const e = V3.sub(P[i], C1[j]), d = V3.dot(e, e); if (d < bd) { bd = d; b = j; } } return [b, Math.sqrt(bd)]; };
      const N = P.map((q, i) => near(i)), dm = Math.max(1e-6, ...N.map(x => x[1])), ph = ((c0.gt || 0) / 2.4) % 1, t = ph * 1.15 * dm, sg = dm * .09, fo = hold * Math.sin(Math.PI * clamp(ph * 1.1));
      for (let i = 0; i < n; i++) { const w = Math.exp(-(((N[i][1] - t) / sg) ** 2)) * fo; if (w > .03) m3Dot(B.halo, P[i], r0 * 3, m3A(col(M3_PCOL[N[i][0]]), .6 * w), 3); }
    }
  }
  if (I.mode === 'pca') {
    const E = I.E, m = I.mean, f = moSmooth(lerp(sp.flat, s.flat, p)), u1 = E[0].v, u2 = E[1].v;
    pos = i => { const d = V3.sub(P[i], m), pr = V3.add(m, V3.add(V3.mul(u1, V3.dot(d, u1)), V3.mul(u2, V3.dot(d, u2)))); return V3.lerp(P[i], pr, f); };
    const drop = 4 * f * (1 - f); if (drop > .02) for (let i = 0; i < n; i++) m3Seg(B.lines, P[i], pos(i), m3A(m3Mix(bg, col('a'), .3 * drop)), 1);
    const pl = fade('plane');
    if (pl > .01) { const a = 2.6 * Math.sqrt(Math.max(1e-6, E[0].l)) * moSmooth(pl), c2 = 2.6 * Math.sqrt(Math.max(1e-6, E[1].l)) * moSmooth(pl), Q = (x, y) => V3.add(m, V3.add(V3.mul(u1, x * a), V3.mul(u2, y * c2))), vc = col('v');
      m3Quad(B.glass, Q(-1, -1), Q(1, -1), Q(1, 1), Q(-1, 1), m3A(vc, .1 * pl));
      for (let k = -4; k <= 4; k++) { m3Seg(B.lines, Q(k / 4, -1), Q(k / 4, 1), m3A(m3Mix(bg, vc, .22 * pl)), 1); m3Seg(B.lines, Q(-1, k / 4), Q(1, k / 4), m3A(m3Mix(bg, vc, .22 * pl)), 1); }
      m3Poly(B.lines, [Q(-1, -1), Q(1, -1), Q(1, 1), Q(-1, 1), Q(-1, -1)], m3A(m3Mix(bg, vc, .7 * pl)), 1.8, 1); }
    const shown = lerp(sp.pc, s.pc, p);
    E.forEach((e, k) => { const a = clamp(shown - k); if (a <= .01) return; const Lq = 2 * Math.sqrt(Math.max(1e-6, e.l)) * moSmooth(a), cc = ['ok', 'no', 'hot'][k];
      m3Arrow(B.top, m, V3.add(m, V3.mul(e.v, Lq)), m3A(m3Mix(bg, col(cc), a)), 6.6); m3Seg(B.lines, m, V3.sub(m, V3.mul(e.v, Lq)), m3A(m3Mix(bg, col(cc), .5 * a)), 3.2);
      L.add(V3.add(m, V3.mul(e.v, Lq * 1.08)), `PC${k + 1}`, { c: cc, dy: -30, op: a, pri: 5 - k * .1, font: 'mono' }); });
    // while a step holds: a bright slab sweeps along the newest axis and lights the points it passes, so the spread
    // along that direction reads as motion (wide sweep on PC1, a short one on PC3)
    const c0 = X.c || {}, idle = c0.scratch ? 0 : (c0.idle || 0) * (1 - 4 * f * (1 - f)), raw = shown < .5;   // before PC1: x, y, z in turn (three numbers per point)
    if (idle > .01) {
      const ax = Math.floor((c0.gt || 0) / 2.6) % 3, k = s.flat ? 0 : Math.max(0, Math.min(2, Math.round(shown) - 1));
      const e = raw ? { v: [0, 1, 2].map(j => j === ax ? 1 : 0), l: P.reduce((t, q) => t + (q[ax] - m[ax]) ** 2, 0) / Math.max(1, n - 1) } : E[k], sd = Math.sqrt(Math.max(1e-6, e.l)), cc = raw ? m3Mix(col('a'), col('fg'), .7) : col(['ok', 'no', 'hot'][k]);
      const ph = ((c0.gt || 0) / 2.6) % 1, t = (ph * 1.2 - .1) * 4 * sd - 2 * sd, sg = Math.max(sd * .22, ext * .025), fo = idle * Math.sin(Math.PI * clamp(ph * 1.1));
      for (let i = 0; i < n; i++) { const q = pos(i), w = Math.exp(-(((V3.dot(V3.sub(q, m), e.v) - t) / sg) ** 2)) * fo; if (w > .03) m3Dot(B.halo, q, r0 * 3, m3A(cc, .55 * w), 3); }
      if (Math.abs(t) < 2 * sd) m3Dot(B.dots, V3.add(m, V3.mul(e.v, t)), r0 * 1.2, m3A(m3Mix(bg, cc, fo)), 0);
    }
  }
  if (I.mode === 'classify') {
    const pl = fade('plane'), nv = fade('norm'), sd = fade('side'), w = I.w, c0 = V3.mul(w, -I.b), m = I.mean;
    const ctr = V3.sub(m, V3.mul(w, V3.dot(w, m) + I.b));   // the plane point nearest the data's centre
    const t1 = V3.norm(V3.cross(w, Math.abs(w[2]) < .9 ? [0, 0, 1] : [1, 0, 0])), t2 = V3.cross(w, t1), S0 = ext * .42 * moSmooth(pl), vc = col('v');
    const Q = (x, y) => V3.add(ctr, V3.add(V3.mul(t1, x * S0), V3.mul(t2, y * S0)));
    if (pl > .01) { m3Quad(B.glass, Q(-1, -1), Q(1, -1), Q(1, 1), Q(-1, 1), m3A(vc, .13 * pl));
      for (let k = -4; k <= 4; k++) { m3Seg(B.lines, Q(k / 4, -1), Q(k / 4, 1), m3A(m3Mix(bg, vc, .22 * pl)), 1); m3Seg(B.lines, Q(-1, k / 4), Q(1, k / 4), m3A(m3Mix(bg, vc, .22 * pl)), 1); }
      m3Poly(B.lines, [Q(-1, -1), Q(1, -1), Q(1, 1), Q(-1, 1), Q(-1, -1)], m3A(m3Mix(bg, vc, .75 * pl)), 2, 1); }
    if (nv > .01) { m3Arrow(B.top, ctr, V3.add(ctr, V3.mul(w, ext * .3 * moSmooth(nv))), m3A(m3Mix(bg, vc, nv)), 6.6); L.add(V3.add(ctr, V3.mul(w, ext * .33)), 'w', { c: 'v', italic: true, dy: -30, op: nv, pri: 5 }); }
    if (sd > .01) for (let i = 0; i < n; i++) if (I.pred[i] !== (I.cls[i] ? 1 : 0)) m3Dot(B.dots, P[i], r0 * 2.2, m3A(m3Mix(bg, col('hot'), sd)), 2, 2.5);
    void c0;
  }
  if (I.mode === 'knn') {
    const qa = fade('q'), q = I.query, vt = fade('vote'), nnF = lerp(sp.nn, s.nn, p);
    if (qa > .01) {
      const wc = col(M3_PCOL[I.win]), qc = m3Mix(col('fg'), wc, vt);
      I.order.forEach((i, k) => { const a = clamp(nnF - k); if (a <= .01) return; m3Seg(B.lines, q, V3.lerp(q, P[i], moSmooth(a)), m3A(m3Mix(bg, col(M3_PCOL[I.cls[i]]), .8 * a)), 3.4); m3Dot(B.dots, P[i], r0 * 1.9, m3A(m3Mix(bg, col('fg'), a)), 2, 2.4); });
      const kk = Math.min(I.order.length - 1, Math.max(0, Math.ceil(nnF) - 1)), rad = I.order.length && nnF > .01 ? Math.sqrt(I.order.slice(0, kk + 1).reduce((mx, i) => Math.max(mx, V3.dot(V3.sub(P[i], q), V3.sub(P[i], q))), 0)) : 0;
      if (rad > 0) { m3Dot(B.halo, q, rad * 1.04, m3A(m3Mix(bg, col('mut'), .6), .5 * qa), 2, 1.6); }
      m3Dot(B.dots, q, r0 * 2.3 * moSmooth(qa), m3A(m3Mix(bg, qc, qa)), 0); m3Dot(B.halo, q, r0 * 7, m3A(qc, .45 * qa), 3);
      L.add(q, vt > .5 ? I.names[I.win] : '?', { c: vt > .5 ? M3_PCOL[I.win] : 'fg', dy: -44, op: qa, pri: 6, italic: vt <= .5 });
      m3Seg(B.lines, [q[0], q[1], I.zf], q, m3A(m3Mix(bg, col('fg'), .3 * qa)), 1);
    }
  }
  // the points (sphere impostors) with soft shadows on the floor; drawn on in a quick random order
  for (let i = 0; i < n; i++) {
    const a = clamp(ia * 2.2 - .3 - ((i * 0.6180339) % 1) * .9); if (a <= .01) continue;
    const q = pos(i), c = ptCol(i);
    m3Dot(B.dots, q, r0 * moSmooth(a), m3A(m3Mix(bg, c, .4 + .6 * a)), 0);
    m3Dot(B.shadow, [q[0], q[1], I.zf], r0 * .9, m3A(m3Mix(bg, c, .2 * a)), 1);
  }
}
M3_DEFS.points3d = { init: m3PtsInit, gen: m3PtsGen, apply: m3PtsApply, draw: m3PtsDraw, key: m3PtsKey,
  facts: (v, I) => ({ n: I.P.length, ...(I.In ? { spread: I.In, rounds: I.Cs.length - 1 } : {}), ...(I.frac ? { frac: I.frac } : {}), ...(I.acc != null ? { acc: I.acc } : {}), ...(I.votes ? { votes: I.votes, kn: I.kn } : {}) }) };
S.points3d = m3Mk('points3d', M3_DEFS.points3d);
// tests: the mathshort text morph on an element of the page's own
window.__moMorph = el => moTextMorph(el, s => rich(msStr(s, 140)));
