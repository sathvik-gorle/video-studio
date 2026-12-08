// ---------- scene3d: low-poly animated worlds — jointed characters, town/room kits, crowds with a rule, director shots ----------
// Authoring (spec.md has the full reference):
//   {"type":"scene3d", "set":"town"|{kind,time,world,weather,seed,shops}, "cast":[{name,role,body,hair,hat,top,…}],
//    "crowd":{count,rule,except}, "props":[…], "shots":[{shot,subject,camera,actions:[{who,do,to,cue|at,dur}],cue|at}], "loop":true}
// A later scene3d scene without "set" continues the same world (same clock, same people, same positions), so
// "one sentence = one scene = one shot" scripts work. Shots that are missing are planned per sentence.
// Everything on screen is a pure function of the page time; extras, blinks and cycles use seeded phases only.
// Uses the vendored three.js (loaded only when a scene3d exists) with its own WebGL renderer; every frame is drawn
// into the shared canvas and copied into the scene's own 2D canvas (so cross-fades between shots work).
const S3 = { renderer: null, err: null, chains: null, mats: new Map(), geos: new Map(), grad: null, cast: new Map(), warned: new Set(), comp: [], shotList: [], events: null };
window.__S3 = S3;   // (read-only debug handle: camera probes and tests)
// debug: per-shot composition reports to the console, failures to window.__errors ("debug": true or {"scene3d": true} at video level, or on a visual)
const S3_DEBUG = !!(SPEC.debug === true || (SPEC.debug && SPEC.debug.scene3d) || (SPEC.scenes || []).some(x => x && x.visual && x.visual.type === 'scene3d' && x.visual.debug));
const s3warn = m => { if (!S3.warned.has(m)) { S3.warned.add(m); (window.__errors || []).push('scene3d: ' + m); } };
// three.js always comes from the fixed vendored path through model3d's hardened loadScript (never from the spec)
PRELOAD.push(async () => {
  const vs = (SPEC.scenes || []).map(s => s && s.visual).filter(v => v && v.type === 'scene3d');
  if (!vs.length) return;
  try { if (!(window.THREE && window.THREE.BoxGeometry)) await (window.__s3load = window.__s3load || loadScript(M3D_LIB)); }
  catch (e) { S3.err = `three.js missing (${M3D_LIB}) — rebuild with \`studio build\``; s3warn(S3.err); return; }
  if (!window.THREE.BoxGeometry) { S3.err = 'the vendored three.js build is too old for scene3d'; s3warn(S3.err); }
  // SFX: add scene3d events to the page's event export (rig2d/chat define window.__sfxEvents at load; this runs after)
  const prev = window.__sfxEvents;
  window.__sfxEvents = () => { let a = []; try { a = prev ? prev() : []; } catch (e) { } let b = []; try { b = s3SfxEvents(); } catch (e) { console.error(e); } return a.concat(b).sort((x, y) => x.t - y.t); };
});
{ const st = document.createElement('style'); st.textContent = `
.s3-cv{position:absolute;inset:0;width:100%;height:100%;display:block}
.s3-ov{position:absolute;inset:0;pointer-events:none;overflow:hidden}
.s3-stk{position:absolute;left:0;top:0;font:900 calc(var(--u)*64)/1 var(--font-ui,'Avenir Next','Helvetica Neue',sans-serif);color:#fff;-webkit-text-stroke:calc(var(--u)*10) #1b1820;paint-order:stroke fill;letter-spacing:.02em;white-space:nowrap;text-transform:uppercase;transform-origin:50% 100%;opacity:0}
.s3-stk.y{color:#ffd23f}
.s3-card{position:absolute;left:0;right:0;top:38%;text-align:center;opacity:0}
.s3-card span{display:inline-block;background:#1b1820;color:#fff;font:900 calc(var(--u)*58)/1.15 var(--font-ui,'Avenir Next',sans-serif);padding:calc(var(--u)*16) calc(var(--u)*34);border-radius:calc(var(--u)*10);text-transform:uppercase;letter-spacing:.04em}
.s3-bub{position:absolute;left:0;top:0;max-width:62%;background:#fff;color:#1b1820;border:calc(var(--u)*5) solid #1b1820;border-radius:calc(var(--u)*26);padding:calc(var(--u)*12) calc(var(--u)*24);font:800 calc(var(--u)*40)/1.15 var(--font-ui,'Avenir Next',sans-serif);text-align:center;opacity:0;transform-origin:50% 100%}
.s3-bub:after{content:'';position:absolute;left:50%;bottom:calc(var(--u)*-22);margin-left:calc(var(--u)*-14);border:calc(var(--u)*14) solid transparent;border-top:calc(var(--u)*18) solid #1b1820}
.s3-top{position:absolute;left:6%;right:6%;top:calc(var(--u)*120);text-align:center;opacity:0}
.s3-top span{display:inline-block;background:#fffaf0;color:#1b1820;font:800 calc(var(--u)*42)/1.2 var(--font-ui,'Avenir Next',sans-serif);padding:calc(var(--u)*12) calc(var(--u)*26);border-radius:calc(var(--u)*12)}
.landscape .s3-top{top:calc(var(--u)*60)}
`; document.head.appendChild(st); }

// ---------- small utils ----------
const s3n = s => String(s ?? '').toLowerCase().replace(/[^a-z0-9]+/g, '');
function s3hash(s) { let x = 2166136261 >>> 0; s = String(s); for (let i = 0; i < s.length; i++) { x ^= s.charCodeAt(i); x = Math.imul(x, 16777619) >>> 0; } return x; }
const sst = t => t <= 0 ? 0 : t >= 1 ? 1 : t * t * (3 - 2 * t);
const D2R = Math.PI / 180, TAU = Math.PI * 2;
const wrapA = a => { a = (a + Math.PI) % TAU; if (a < 0) a += TAU; return a - Math.PI; };
const lerpA = (a, b, t) => a + wrapA(b - a) * t;
const frac = x => x - Math.floor(x);
const s3num = (x, d) => { const v = +x; return Number.isFinite(v) ? v : d; };

// ---------- palettes: one colour world per place; time of day only changes the light ----------
const S3_WORLDS = {
  seaside: { walls: ['#f3ead8', '#a9cfdc', '#f2cf8f', '#e9aaa0', '#bcd6ae', '#f6f1e7'], roofs: ['#c75b4c', '#3e6f8e', '#5b8a6b', '#8a5a7a'], trim: '#fbf7ef', doors: ['#3e6f8e', '#c75b4c', '#7b5a44', '#5b8a6b'],
    grass: '#9cc57d', road: '#5f6874', mark: '#f3e6c2', walk: '#ddd4c3', curb: '#bdb2a1', stone: '#d8cdb8', leaf: ['#5f9e57', '#7db35f', '#4f8a55'], trunk: '#7b5a44', awn: ['#d4574e', '#3c8db3', '#efb63f', '#5aa37a'],
    cloth: ['#d4574e', '#3c8db3', '#efb63f', '#5aa37a', '#f3ead8', '#2f4858', '#e98a5b', '#8a6fb0', '#e7d5b5', '#4c6e5d', '#c7a2c9', '#86b8d0'], metal: '#46525e', glass: '#9cc9db', water: '#5aa6cb', wood: '#a8754f', floor: '#c9a47c', wall2: '#efe4cf' },
  meadow: { walls: ['#f1e6cc', '#d9e4b8', '#f4d6a6', '#c9dccb', '#f2ddd0', '#e8dfc4'], roofs: ['#a6533f', '#6b7f4a', '#8c5f3d', '#c07a3c'], trim: '#fffaf0', doors: ['#6b7f4a', '#a6533f', '#4e6a7e', '#8c5f3d'],
    grass: '#a3c46c', road: '#6a6660', mark: '#f1e4c0', walk: '#e1d6bd', curb: '#c3b598', stone: '#dccfb2', leaf: ['#6a9e48', '#8cb552', '#557f3e'], trunk: '#7a5638', awn: ['#c0563f', '#e0a43a', '#6b8f4e', '#4e7fa0'],
    cloth: ['#c0563f', '#e0a43a', '#6b8f4e', '#4e7fa0', '#f1e6cc', '#3f4a3c', '#d9824f', '#8e6a9e', '#e3cfa8', '#9bb6c9', '#b55d6b', '#5c8a7c'], metal: '#4f5248', glass: '#a7cfd8', water: '#6aa9c0', wood: '#a47248', floor: '#c49c6e', wall2: '#f0e6d0' },
  terracotta: { walls: ['#f0d9c0', '#e6b49a', '#f3e3cf', '#d99b7f', '#efc9a0', '#e9d2b8'], roofs: ['#b4553c', '#8f4a3a', '#c9714a', '#6e5a4a'], trim: '#fbf2e6', doors: ['#3f6f73', '#8f4a3a', '#5d4a7a', '#2f5a4a'],
    grass: '#a9b874', road: '#6b5f5a', mark: '#f6e2c4', walk: '#e7d2bb', curb: '#c8ac93', stone: '#e3c9ad', leaf: ['#6f9450', '#8aa95a', '#557a44'], trunk: '#6e4e3a', awn: ['#c9503b', '#3f6f73', '#e3a33b', '#7a5a8e'],
    cloth: ['#c9503b', '#3f6f73', '#e3a33b', '#7a5a8e', '#f3e3cf', '#3a2f2c', '#e07b52', '#5d8c6a', '#d9b98f', '#9fb7c4', '#a8465a', '#4f6d8a'], metal: '#4a4340', glass: '#a8cbd1', water: '#5a9fb0', wood: '#9c6a46', floor: '#c48f68', wall2: '#f3e2cc' },
  lilac: { walls: ['#ece4f2', '#cfc5e6', '#f2dbe4', '#c9dbe8', '#e8e2d6', '#d9cfe9'], roofs: ['#6f5a9a', '#9a5a7a', '#4f6f9a', '#7a6a8a'], trim: '#fbf9ff', doors: ['#4f6f9a', '#9a5a7a', '#6f5a9a', '#5a7a6a'],
    grass: '#9fc08f', road: '#5e5c6e', mark: '#f0e6f6', walk: '#ddd8e4', curb: '#bdb5c8', stone: '#d9d2e2', leaf: ['#5f9a6a', '#7fb07a', '#4e8060'], trunk: '#6e5560', awn: ['#9a5a9a', '#4f8fb0', '#e0b04a', '#5aa08a'],
    cloth: ['#9a5a9a', '#4f8fb0', '#e0b04a', '#5aa08a', '#ece4f2', '#2f2a48', '#e07a8a', '#6a7ac0', '#e3d3b8', '#b4c8de', '#c06a5a', '#4a6a5a'], metal: '#4a4858', glass: '#b0c8e0', water: '#6a9ac8', wood: '#8e6a5e', floor: '#b89a8a', wall2: '#efe8f4' },
  snow: { walls: ['#f2ece4', '#c9d8e2', '#e9c9b8', '#d8e2cf', '#f0dfc9', '#e2e6ee'], roofs: ['#f4f6f8', '#f4f6f8', '#e9eef2', '#f4f6f8'], trim: '#ffffff', doors: ['#a6453c', '#2f5a7a', '#3f6a4a', '#7a4a3a'],
    grass: '#eef2f4', road: '#8a909a', mark: '#ffffff', walk: '#dfe4ea', curb: '#c4ccd6', stone: '#dfe3e8', leaf: ['#3f6f5a', '#4f7f62', '#2f5f4e'], trunk: '#5e4a3e', awn: ['#a6453c', '#2f5a7a', '#d9a23a', '#3f6a4a'],
    cloth: ['#a6453c', '#2f5a7a', '#d9a23a', '#3f6a4a', '#f2ece4', '#2a2e38', '#d9744a', '#6a5a8e', '#e0d0b4', '#9ab8cf', '#b8505a', '#5a7a8a'], metal: '#4a505a', glass: '#b8d0de', water: '#7aa8c8', wood: '#8e6448', floor: '#b88e68', wall2: '#efe9e2' },
};
// sky = flat colour (no gradients); far = flat silhouette hills; lit = how many windows/lamps glow (0..1)
const S3_TIMES = {
  day: { sky: '#a8d8ec', far: '#8fbf9c', hemiS: '#ffffff', hemiG: '#a8957a', hemi: 1.35, key: '#fff3df', keyI: 2.1, az: -38, el: 52, fog: [55, 150], lit: 0, clouds: '#ffffff' },
  morning: { sky: '#bfe0ea', far: '#9cc2a8', hemiS: '#fff6ea', hemiG: '#a8957a', hemi: 1.3, key: '#ffe9cf', keyI: 2.0, az: -70, el: 30, fog: [55, 150], lit: 0, clouds: '#ffffff' },
  golden: { sky: '#f5c99c', far: '#d49c80', hemiS: '#ffe6cc', hemiG: '#9a7a66', hemi: 1.2, key: '#ffc890', keyI: 2.3, az: -62, el: 22, fog: [50, 140], lit: .45, clouds: '#fff0de' },
  dusk: { sky: '#e9a48e', far: '#a0708c', hemiS: '#ffd0c0', hemiG: '#6e5a6e', hemi: 1.05, key: '#ff9f78', keyI: 1.5, az: -75, el: 12, fog: [45, 130], lit: .85, clouds: '#f6c4b4' },
  night: { sky: '#1f2a47', far: '#2c3b5f', hemiS: '#7f93cf', hemiG: '#2a2a40', hemi: 1.15, key: '#b0c2ff', keyI: .8, az: 35, el: 55, fog: [40, 120], lit: 1, stars: true },
  dawn: { sky: '#f1c6c9', far: '#b49cb8', hemiS: '#ffe6ea', hemiG: '#8a7a88', hemi: 1.2, key: '#ffd8c0', keyI: 1.6, az: 70, el: 14, fog: [50, 140], lit: .3, clouds: '#fff3f0' },
  overcast: { sky: '#b8c3ca', far: '#99a6ae', hemiS: '#f2f5f7', hemiG: '#8a8a86', hemi: 1.7, key: '#eef2f5', keyI: .75, az: -30, el: 60, fog: [35, 110], lit: .25, clouds: '#d8dee2' },
};
const S3_SKIN = ['#f7d7bd', '#efc39d', '#dca57d', '#bc7f58', '#93603f', '#6b4630'];
const S3_HAIRC = ['#2e2420', '#4a3226', '#7a4f2e', '#a8693a', '#d9b27a', '#9a9aa2', '#3a3a44', '#b8503c'];

// ---------- three.js plumbing ----------
// one WebGL context per pixel mode: full resolution with MSAA (toon, toy) and a no-AA one for low-res looks (ps2, ps1)
function s3LookGL(T3, aa) {
  const c = document.createElement('canvas'); c.width = W; c.height = H;
  const r = new T3.WebGLRenderer({ canvas: c, antialias: aa, alpha: false, preserveDrawingBuffer: true, powerPreference: 'high-performance' });
  r.setPixelRatio(1); r.setSize(W, H, false); r.__w = W; r.__h = H;
  r.outputColorSpace = T3.SRGBColorSpace; r.toneMapping = T3.NoToneMapping;
  r.shadowMap.enabled = true; r.shadowMap.type = T3.PCFShadowMap;
  return r;
}
// S3.renderer is a facade ({render(scene, cam), domElement}): 46e-scene3d-retro.js picks the context, internal size,
// material look and blob shadows per world/scene, so the director code (46d) renders the same way for every look
function s3Renderer(T3) {
  if (S3.renderer || S3.err) return S3.renderer;
  try { S3.renderer = s3LookRenderer(T3); }
  catch (e) { S3.err = 'WebGL is not available (' + (e && e.message || e) + ')'; s3warn(S3.err); }
  return S3.renderer;
}
function s3Geo(key, make) {
  let g = S3.geos.get(key);
  if (!g) { g = make(); if (g.index) g = g.toNonIndexed(); g.computeVertexNormals(); g.computeBoundingSphere(); S3.geos.set(key, g); }
  return g;
}
function s3Geos(T3) {
  const G = {
    box: () => s3Geo('box', () => new T3.BoxGeometry(1, 1, 1)),
    cyl: (n = 8) => s3Geo('cyl' + n, () => new T3.CylinderGeometry(.5, .5, 1, n)),
    cone: (n = 7) => s3Geo('cone' + n, () => new T3.ConeGeometry(.5, 1, n)),
    ico: (d = 0) => s3Geo('ico' + d, () => new T3.IcosahedronGeometry(.5, d)),
    sph: (n = 8) => s3Geo('sph' + n, () => new T3.SphereGeometry(.5, n, Math.max(4, Math.round(n * .6)))),
    plane: () => s3Geo('plane', () => new T3.PlaneGeometry(1, 1)),
    circ: (n = 16, a0 = 0, a1 = TAU) => s3Geo(`circ${n}|${a0.toFixed(3)}|${a1.toFixed(3)}`, () => new T3.CircleGeometry(.5, n, a0, a1)),
    ring: (r0, n = 10, a0 = 0, a1 = TAU) => s3Geo(`ring${r0}|${n}|${a0.toFixed(3)}|${a1.toFixed(3)}`, () => new T3.RingGeometry(r0, .5, n, 1, a0, a1)),
    // tapered box (square section, unit height): bottom width 1, top width k
    taper: k => s3Geo('taper' + k.toFixed(3), () => { const g = new T3.CylinderGeometry(k / Math.SQRT2, 1 / Math.SQRT2, 1, 4, 1); g.rotateY(Math.PI / 4); return g; }),
    // chamfered unit box (our characters' heads, hands, shoes — a softer, gem-cut block)
    cham: (c = .14) => s3Geo('cham' + c, () => {
      const b = c * .7, hs = .5 - b, k = c * .9, sh = new T3.Shape();
      sh.moveTo(-hs + k, -hs); sh.lineTo(hs - k, -hs); sh.lineTo(hs, -hs + k); sh.lineTo(hs, hs - k); sh.lineTo(hs - k, hs); sh.lineTo(-hs + k, hs); sh.lineTo(-hs, hs - k); sh.lineTo(-hs, -hs + k); sh.lineTo(-hs + k, -hs);
      const g = new T3.ExtrudeGeometry(sh, { depth: 1 - 2 * b, bevelEnabled: true, bevelThickness: b, bevelSize: b, bevelSegments: 1, curveSegments: 1 });
      g.translate(0, 0, -(1 - 2 * b) / 2); return g;
    }),
    // triangular prism along x (gable roofs, tents): unit length/height/depth, apex up
    prism: () => s3Geo('prism', () => { const sh = new T3.Shape(); sh.moveTo(-.5, 0); sh.lineTo(.5, 0); sh.lineTo(0, 1); sh.lineTo(-.5, 0); const g = new T3.ExtrudeGeometry(sh, { depth: 1, bevelEnabled: false }); g.translate(0, 0, -.5); g.rotateY(Math.PI / 2); return g; }),
    pyr: () => s3Geo('pyr', () => { const g = new T3.ConeGeometry(1 / Math.SQRT2, 1, 4, 1); g.rotateY(Math.PI / 4); g.translate(0, .5, 0); return g; }),
  };
  return G;
}
function s3Grad(T3) {
  if (!S3.grad) { const t = new T3.DataTexture(new Uint8Array([118, 188, 255]), 3, 1, T3.RedFormat); t.minFilter = t.magFilter = T3.NearestFilter; t.generateMipmaps = false; t.needsUpdate = true; S3.grad = t; }
  return S3.grad;
}
function s3MatFn(T3, style) {
  return (hex, o = {}) => {
    const key = [style, hex, o.basic ? 'b' : '', o.side || '', o.map ? o.map.uuid : '', o.tex || '', o.own ? Math.random() : ''].join('|');
    let m = o.own ? null : S3.mats.get(key); if (m) return m;
    const col = new T3.Color(hex);
    if (o.basic) m = new T3.MeshBasicMaterial({ color: col, map: o.map || null });
    else if (style === 'flat') m = new T3.MeshLambertMaterial({ color: col, flatShading: true, map: o.map || null });
    else m = new T3.MeshToonMaterial({ color: col, gradientMap: s3Grad(T3), map: o.map || null });
    if (o.side) m.side = o.side;
    // look hints (46e): the source colour, and an optional surface texture for retro looks ('brick', 'asphalt', 'grass',
    // 'fabric', 'paving', 'wood', 'plaster', 'tile', 'leaf', 'none'); without one the world palette decides
    m.userData.hex = String(hex); if (o.tex) m.userData.rxTex = String(o.tex);
    if (!o.own) S3.mats.set(key, m);
    return m;
  };
}
// text drawn once into a canvas texture (signs, boards, clocks): static, so deterministic
function s3TextTex(T3, text, o = {}) {
  const w = o.w || 512, hh = o.h || 128, c = document.createElement('canvas'); c.width = w; c.height = hh;
  const g = c.getContext('2d');
  g.fillStyle = o.bg || '#fbf7ef'; g.fillRect(0, 0, w, hh);
  if (o.border) { g.strokeStyle = o.border; g.lineWidth = hh * .08; g.strokeRect(hh * .06, hh * .06, w - hh * .12, hh - hh * .12); }
  g.fillStyle = o.fg || '#2b2630'; g.textAlign = 'center'; g.textBaseline = 'middle';
  const font = getComputedStyle(stage).getPropertyValue('--font-ui').trim() || "'Avenir Next', 'Helvetica Neue', Arial, sans-serif";
  let fs = hh * (o.size || .62); const s = String(text);
  do { g.font = `${o.weight || 800} ${fs}px ${font}`; fs *= .94; } while (g.measureText(s).width > w * .88 && fs > 8);
  g.fillText(s, w / 2, hh * .54);
  const t = new T3.CanvasTexture(c); t.colorSpace = T3.SRGBColorSpace; t.anisotropy = 4; return t;
}

// ---------- kit: a tiny procedural toolbox bound to one world ----------
function s3Kit(Wd) {
  if (!Wd.look) s3LookWorld(Wd);   // 46e: resolves "look" for this world (outline, shadow size, fog) before anything is built
  const T3 = Wd.T3, G = s3Geos(T3), M = s3MatFn(T3, Wd.style), pal = Wd.pal;
  const mesh = (parent, geo, col, sx, sy, sz, x = 0, y = 0, z = 0, o = {}) => {
    const m = new T3.Mesh(geo, typeof col === 'string' ? M(col, o) : col);
    m.scale.set(sx, sy, sz); m.position.set(x, y, z);
    if (o.ry) m.rotation.y = o.ry; if (o.rx) m.rotation.x = o.rx; if (o.rz) m.rotation.z = o.rz;
    m.castShadow = o.cast !== false && !o.basic; m.receiveShadow = o.recv !== false && !o.basic;
    parent.add(m); return m;
  };
  const K = {
    T3, G, M, pal, Wd, mesh,
    box: (p, col, w, h, d, x, y, z, o) => mesh(p, G.box(), col, w, h, d, x, y, z, o),
    cham: (p, col, w, h, d, x, y, z, o) => mesh(p, G.cham(), col, w, h, d, x, y, z, o),
    cyl: (p, col, r, h, x, y, z, n = 10, o) => mesh(p, G.cyl(n), col, 2 * r, h, 2 * r, x, y, z, o),
    cone: (p, col, r, h, x, y, z, n = 7, o) => mesh(p, G.cone(n), col, 2 * r, h, 2 * r, x, y, z, o),
    ico: (p, col, r, x, y, z, o) => mesh(p, G.ico(0), col, 2 * r * (o && o.sx || 1), 2 * r * (o && o.sy || 1), 2 * r * (o && o.sz || 1), x, y, z, o),
    sph: (p, col, r, x, y, z, o) => mesh(p, G.sph(8), col, 2 * r, 2 * r, 2 * r, x, y, z, o),
    grp: (p, x = 0, y = 0, z = 0, ry = 0) => { const g = new T3.Group(); g.position.set(x, y, z); g.rotation.y = ry; if (p) p.add(g); return g; },
    sign: (p, text, w, h, x, y, z, o = {}) => { const tex = s3TextTex(T3, text, { w: 512, h: Math.max(64, Math.round(512 * h / w)), bg: o.bg, fg: o.fg, size: o.size, border: o.border }); return mesh(p, G.plane(), M('#ffffff', { map: tex, basic: !!o.basic }), w, h, 1, x, y, z, { ...o, cast: false }); },
  };
  return K;
}
// merge the static meshes of a kit object into one mesh per material (far fewer draw calls); keeps the group
function s3Bake(K, grp) {
  const T3 = K.T3; if (!T3.mergeGeometries) return grp;
  grp.updateMatrixWorld(true);
  const inv = grp.matrixWorld.clone().invert(), buckets = new Map(), kill = [];
  grp.traverse(o => { if (o.isMesh && !o.userData.live && !o.isInstancedMesh) { const k = o.material.uuid + (o.castShadow ? 'c' : '') + (o.receiveShadow ? 'r' : ''); if (!buckets.has(k)) buckets.set(k, { mat: o.material, cast: o.castShadow, recv: o.receiveShadow, gs: [] }); buckets.get(k).gs.push(o.geometry.clone().applyMatrix4(inv.clone().multiply(o.matrixWorld))); kill.push(o); } });
  kill.forEach(o => o.parent.remove(o));
  buckets.forEach(b => { const g = T3.mergeGeometries(b.gs, false); if (!g) return; const m = new T3.Mesh(g, b.mat); m.castShadow = b.cast; m.receiveShadow = b.recv; grp.add(m); });
  return grp;
}
