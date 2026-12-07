// ---------- model3d: animated 3D models (Sculta GLB) drawn with a vendored, lazily loaded three.js ----------
// Authoring: {"type":"model3d","model":"<Sculta-Pipe>" | "src":"x.glb", heading, caption, style, colors, camera, steps:[…], labels:[…]}
// prebuild turns `model`/`src` into src:"assets/models/<key>.glb.js" (a script that registers the GLB as base64 —
// file:// pages cannot fetch()), poster (Sculta's own iso render, shown if WebGL is unavailable), _unit, _parts. Any other src, lib or poster is ignored.
// Everything on screen is a pure function of the scene-local time: the state is recomputed from the step list for
// every frame, drawn synchronously into one shared WebGL canvas, and copied into the scene's own 2D canvas.
// Author vectors use Sculta's Z-up axes (x right, y away from the default camera, z up).
const M3D = { models: new Map(), renderer: null, err: null, three: null };
const M3D_LIB = 'assets/vendor/three-r187.min.js';
const M3D_ACTIONS = ['orbit', 'focus', 'explode', 'highlight', 'hide', 'show', 'ghost', 'section', 'label', 'unlabel', 'move', 'rotate', 'spin', 'turntable', 'reset'];
// positional names for "name(a, b)" strings (local models sometimes write actions that way)
const M3D_POS = { orbit: ['az', 'el', 'zoom'], focus: ['part', 'zoom'], explode: ['amount', 'axis'], highlight: ['part', 'color'], hide: ['part'], show: ['part'],
  ghost: ['part', 'opacity'], section: ['axis', 'offset'], label: ['part', 'text'], unlabel: ['part'], move: ['part', 'x', 'y', 'z'], rotate: ['part', 'x', 'y', 'z'],
  spin: ['part', 'speed', 'axis'], turntable: ['speed'], reset: [] };
const M3D_DUR = { orbit: 2.2, focus: 1.6, explode: 1.8, highlight: .6, hide: .7, show: .7, ghost: .8, section: 1.8, label: .5, unlabel: .4, move: 1.4, rotate: 1.4, spin: 1, turntable: 1.2, reset: 1.6 };

function m3dVisuals() {
  const out = [];
  const walk = x => { if (Array.isArray(x)) x.forEach(walk); else if (x && typeof x === 'object') { if (x.type === 'model3d') out.push(x); for (const k in x) if (k !== 'fallback' && x[k] && typeof x[k] === 'object') walk(x[k]); } };
  (SPEC.scenes || []).forEach(s => walk(s.visual));
  return out;
}
// The spec is untrusted (it may be written by a model from web pages): the only scripts this file ever loads are the
// fixed three.js path and model files whose name matches exactly what prebuild emits (engine/prebuild.py MODEL_SRC_RE).
const M3D_SRC_RE = /^assets\/models\/([0-9a-f]{16})\.glb\.js$/;
const M3D_POSTER_RE = /^assets\/models\/[0-9a-f]{16}\.png$/;
const m3dId = src => { const m = typeof src === 'string' ? M3D_SRC_RE.exec(src) : null; return m ? m[1] : null; };
function loadScript(src) {
  if (src !== M3D_LIB && !m3dId(src)) return Promise.reject(new Error('refused to load script ' + String(src).slice(0, 80)));
  return new Promise((res, rej) => { const s = document.createElement('script'); s.src = assetUrl(src); s.onload = () => res(); s.onerror = () => rej(new Error('could not load ' + src)); document.head.appendChild(s); });
}
PRELOAD.push(async () => {
  const vs = m3dVisuals(); if (!vs.length) return;
  try { if (!window.THREE) await loadScript(M3D_LIB); } catch (e) { M3D.err = `three.js missing (${M3D_LIB}) — rebuild with \`studio build\``; (window.__errors || []).push('model3d: ' + M3D.err); return; }
  M3D.three = window.THREE;
  const ids = [...new Set(vs.map(v => m3dId(v.src)).filter(Boolean))];
  vs.filter(v => v.src && !m3dId(v.src)).forEach(v => (window.__errors || []).push(`model3d: refused src ${String(v.src).slice(0, 80)} (run \`studio build\`)`));
  // a GLB may name external buffers/images by URI: only embedded data is allowed
  const mgr = new (new M3D.three.GLTFLoader().manager.constructor)();   // a private LoadingManager
  mgr.setURLModifier(u => /^(data|blob):/.test(u) ? u : 'data:,');
  await Promise.all(ids.map(async id => {
    try {
      const reg = window.__GLB || (window.__GLB = {});
      if (!reg[id]) await loadScript(`assets/models/${id}.glb.js`);
      const b64 = reg[id]; if (typeof b64 !== 'string') throw new Error('model data missing for ' + id);
      const bin = atob(b64), u8 = new Uint8Array(bin.length);
      for (let i = 0; i < bin.length; i++) u8[i] = bin.charCodeAt(i);
      delete reg[id];
      const gltf = await new Promise((res, rej) => new M3D.three.GLTFLoader(mgr).parse(u8.buffer, '', res, rej));
      M3D.models.set(id, gltf);
    } catch (e) { M3D.models.set(id, { error: String(e && e.message || e) }); (window.__errors || []).push(`model3d: ${id}: ${e && e.message || e}`); }
  }));
});
function m3dRenderer() {
  if (M3D.renderer || M3D.err) return M3D.renderer;
  const T3 = M3D.three;
  if (!T3) { M3D.err = 'three.js not loaded'; return null; }
  try {
    const c = document.createElement('canvas'); c.width = W; c.height = H;
    const r = new T3.WebGLRenderer({ canvas: c, antialias: true, alpha: true, premultipliedAlpha: true, preserveDrawingBuffer: true, powerPreference: 'high-performance' });
    r.setPixelRatio(1); r.setSize(W, H, false);
    r.outputColorSpace = T3.SRGBColorSpace; r.toneMapping = T3.NoToneMapping;
    r.localClippingEnabled = true; r.shadowMap.enabled = true; r.shadowMap.type = T3.VSMShadowMap;
    r.setClearColor(0x000000, 0); r.autoClear = true;
    M3D.renderer = r;
  } catch (e) { M3D.err = 'WebGL is not available in this browser (' + (e && e.message || e) + ')'; (window.__errors || []).push('model3d: ' + M3D.err); }
  return M3D.renderer;
}

// ---------- colours (theme variables → sRGB triples) ----------
const _m3cc = document.createElement('canvas').getContext('2d');
function cssRGB(s) {
  _m3cc.fillStyle = '#808080'; _m3cc.fillStyle = String(s || '#808080'); const f = _m3cc.fillStyle;
  if (f[0] === '#') return [1, 3, 5].map(i => parseInt(f.slice(i, i + 2), 16) / 255);
  const m = f.match(/[\d.]+/g); return m ? [m[0] / 255, m[1] / 255, m[2] / 255] : [.5, .5, .5];
}
function themeRGB(c, fb = '#888') {
  if (Array.isArray(c)) return c.slice(0, 3).map(x => x > 1 ? x / 255 : +x);
  if (c === 'bg') c = 'var(--bg)';
  const v = colVar(c), m = /^var\((--[\w-]+)\)$/.exec(v);
  const s = m ? getComputedStyle(stage).getPropertyValue(m[1]).trim() : v;
  return cssRGB(s || fb);
}
const mixRGB = (a, b, t) => [0, 1, 2].map(i => a[i] + (b[i] - a[i]) * t);

// ---------- step normalisation ----------
function m3dStep(raw, i) {
  if (typeof raw === 'string') raw = { action: raw };
  if (!raw || typeof raw !== 'object') return null;
  const s = { ...raw };
  if (s.do && !s.action) s.action = s.do;
  if (!s.action) { const k = M3D_ACTIONS.find(a => a in s); if (k) { s.action = k; const val = s[k]; delete s[k]; m3dPos(s, k, val); } }
  if (typeof s.action === 'string') {
    const m = /^\s*([a-z]+)\s*(?:\((.*)\))?\s*$/i.exec(s.action);
    if (m) { s.action = m[1].toLowerCase(); if (m[2] != null && m[2].trim()) m[2].split(',').map(x => x.trim().replace(/^['"]|['"]$/g, '')).forEach((x, j) => { const n = (M3D_POS[s.action] || [])[j]; if (n && s[n] == null) s[n] = x === '' || isNaN(+x) ? x : +x; }); }
  }
  if (!M3D_ACTIONS.includes(s.action)) { (window.__errors || []).push(`model3d: step ${i + 1}: unknown action "${raw.action ?? JSON.stringify(raw).slice(0, 40)}"`); return null; }
  if (s.action === 'focus' && s.part == null && s.parts == null && s.target) s.part = s.target;
  return s;
}
function m3dPos(s, k, val) {
  if (val == null || val === true) return;
  if (Array.isArray(val) && (k === 'move' || k === 'rotate')) { s.by = val; return; }
  if (Array.isArray(val) && k !== 'move' && k !== 'rotate') { s.part = val; return; }
  if (typeof val === 'object') { for (const x in val) if (s[x] == null) s[x] = val[x]; return; }
  const first = (M3D_POS[k] || [])[0];
  if (first && s[first] == null) s[first] = val;
}

// ---------- model graph ----------
function m3dBuildModel(gltf, v, T3) {
  const root = gltf.scene; root.updateMatrixWorld(true);
  let top = root;
  while (top.children.length === 1 && !top.children[0].isMesh && top.children[0].children.length) top = top.children[0];
  const groups = new Map();
  const add = (name, mesh) => { if (!groups.has(name)) groups.set(name, []); groups.get(name).push(mesh); };
  top.children.forEach((c, k) => { const name = c.name || ('part' + (k + 1)); c.traverse(o => { if (o.isMesh && o.geometry) add(name, o); }); });
  if (!groups.size) top.traverse(o => { if (o.isMesh) add(o.name || 'model', o); });
  // bake world transforms, then normalise: centred on the ground plane, bounding radius 1
  const raw = [];
  groups.forEach((meshes, name) => {
    const geoms = meshes.map(o => { const g = o.geometry.clone(); g.applyMatrix4(o.matrixWorld); if (!g.attributes.normal) g.computeVertexNormals(); return { g, mat: Array.isArray(o.material) ? o.material[0] : o.material }; });
    raw.push({ name, geoms });
  });
  const box = new T3.Box3();
  raw.forEach(p => p.geoms.forEach(x => { x.g.computeBoundingBox(); box.union(x.g.boundingBox); }));
  const ctr = box.getCenter(new T3.Vector3()), size = box.getSize(new T3.Vector3());
  const scale = 1 / Math.max(1e-9, size.length() / 2);
  const parts = raw.map((p, i) => {
    const pb = new T3.Box3();
    p.geoms.forEach(x => { x.g.translate(-ctr.x, -box.min.y, -ctr.z); x.g.scale(scale, scale, scale); x.g.computeBoundingBox(); pb.union(x.g.boundingBox); });
    const c = pb.getCenter(new T3.Vector3()), half = pb.getSize(new T3.Vector3()).multiplyScalar(.5);
    p.geoms.forEach(x => { x.g.translate(-c.x, -c.y, -c.z); x.g.computeBoundingSphere(); });
    const m0 = p.geoms[0].mat || {};
    return { name: p.name, i, geoms: p.geoms, c, half, r: half.length(), src: { color: m0.color ? [m0.color.r, m0.color.g, m0.color.b] : null, metal: m0.metalness ?? 0, rough: m0.roughness ?? .6, op: m0.opacity ?? 1 } };
  });
  // m0.color is linear (three converts glTF factors); keep sRGB for mixing
  parts.forEach(p => { if (p.src.color) { const cc = new T3.Color(...p.src.color); const o = {}; cc.getRGB(o, T3.SRGBColorSpace); p.src.srgb = [o.r, o.g, o.b]; } });
  parts.forEach(p => {   // up to ~700 surface samples (position + normal, part-local) for visible label anchors
    const pos = [], nrm = [];
    p.geoms.forEach(x => { const a = x.g.attributes.position, n = x.g.attributes.normal; for (let k = 0; k < a.count; k++) { pos.push(a.getX(k), a.getY(k), a.getZ(k)); nrm.push(n.getX(k), n.getY(k), n.getZ(k)); } });
    const cnt = pos.length / 3, stp = Math.max(1, Math.floor(cnt / 700));
    p.samples = []; for (let k = 0; k < cnt; k += stp) p.samples.push([pos[3 * k], pos[3 * k + 1], pos[3 * k + 2], nrm[3 * k], nrm[3 * k + 1], nrm[3 * k + 2]]);
  });
  const C = new T3.Vector3(0, size.y * scale / 2, 0), off = new T3.Vector3(ctr.x, box.min.y, ctr.z);
  const toN = a => s2t(a, T3).multiplyScalar(v._unit || 1).sub(off).multiplyScalar(scale);
  return { parts, C, scale, toN, ext: new T3.Vector3(size.x * scale / 2, size.y * scale / 2, size.z * scale / 2), unit: (v._unit || 1) * scale };
}
// Sculta Z-up (x, y, z) → three Y-up (x, z, -y)
const s2t = (a, T3) => new T3.Vector3(+a[0] || 0, +a[2] || 0, -(+a[1] || 0));
const AXIS = { x: [1, 0, 0], y: [0, 1, 0], z: [0, 0, 1], '-x': [-1, 0, 0], '-y': [0, -1, 0], '-z': [0, 0, -1] };

S.model3d = (root, v, sc, ctx) => {
  const hd = header(root, v);
  const vp = h('div', 'm3-vp', root);
  const cap = v.caption ? h('div', 'clip-cap m3-cap', root, rich(v.caption)) : null;
  const T3 = M3D.three, mid = m3dId(v.src), gltf = mid && M3D.models.get(mid);
  const fail = !v.src ? 'no model (run `studio build`; model3d needs "model" or "src")' : !mid ? 'not a built model (run `studio build`)' :
    M3D.err || (!gltf ? 'model not loaded: ' + mid : gltf.error) || (!m3dRenderer() ? M3D.err : null);
  if (fail) {
    (window.__errors || []).push(`model3d (scene ${ctx.id + 1}): ${fail}`);
    if (typeof v.poster === 'string' && M3D_POSTER_RE.test(v.poster)) { const img = h('img', 'm3-poster', vp); img.alt = ''; setSrc(img, v.poster); ctx.img(img); }
    else h('div', 'm3-err', vp, esc('3D view unavailable — ' + fail));
    return lt => { hd(lt); setOp(vp, E.outCubic(P(lt, .05, .5))); if (cap) inUp(cap, E.outCubic(P(lt, .5, .5)), 10); };
  }
  const R = M3D.renderer;
  const cv = h('canvas', 'm3-cv', vp), g2 = cv.getContext('2d');
  const svg = svgEl('svg', { class: 'm3-lines' }, vp);
  const labLayer = h('div', 'm3-labs', vp);
  const M = m3dBuildModel(gltf, v, T3);
  const byName = new Map(M.parts.map(p => [p.name, p]));
  const norm = s => String(s).toLowerCase().replace(/[^a-z0-9]/g, '');
  const findPart = n => byName.get(n) || M.parts.find(p => norm(p.name) === norm(n));
  const partsOf = (s, all = true) => {
    let want = s.parts ?? s.part;
    if (want == null || want === '*' || want === 'all') return all ? M.parts : [];
    want = asArr(want);
    return want.map(n => { const p = findPart(n); if (!p) (window.__errors || []).push(`model3d: unknown part "${n}" (parts: ${M.parts.map(q => q.name).join(', ')})`); return p; }).filter(Boolean);
  };

  // ---- look ----
  const style = ['flat', 'technical', 'clay', 'wire'].includes(v.style) ? v.style : 'flat';
  const dark = (THEME_META[THEME] || {}).mode !== 'light';
  const BGc = themeRGB('bg'), FGc = themeRGB('fg');
  const neutral = mixRGB(BGc, FGc, dark ? .72 : .3);
  const pal = ['neutral', 'acc', 'acc2', 'teal', 'purple', 'orange', 'green', 'red'];
  const neutral2 = mixRGB(BGc, FGc, dark ? .5 : .5);
  const usesModel = v.colors === 'model';
  const colorOf = p => {
    const ov = v.colors && typeof v.colors === 'object' && !Array.isArray(v.colors) ? v.colors[p.name] : Array.isArray(v.colors) ? v.colors[p.i % v.colors.length] : null;
    if (ov) return themeRGB(ov);
    if (style === 'clay') return neutral;
    if (usesModel && p.src.srgb) return p.src.srgb;
    const k = pal[p.i % pal.length];
    return k === 'neutral' ? (p.i >= pal.length ? neutral2 : neutral) : mixRGB(themeRGB(k), neutral, dark ? .32 : .45);
  };
  const lineRGB = mixRGB(FGc, BGc, .12);
  const scene = new T3.Scene();
  const model = new T3.Group(); scene.add(model);
  const plane = new T3.Plane(new T3.Vector3(0, -1, 0), 1e6), clip = [plane];
  const res = new T3.Vector2(1, 1);
  const lw = (v.lineWidth ?? (style === 'wire' ? 2.2 : 1.8)) * UNIT;
  M.parts.forEach(p => {
    p.base = colorOf(p);
    p.grp = new T3.Group(); p.grp.position.copy(p.c); model.add(p.grp);
    const lit = style !== 'wire';
    p.mat = lit ? new T3.MeshStandardMaterial({ roughness: style === 'technical' ? .95 : (usesModel ? Math.max(.42, p.src.rough) : .62), metalness: usesModel ? Math.min(.25, p.src.metal) : 0,
      polygonOffset: true, polygonOffsetFactor: 1, polygonOffsetUnits: 1, clippingPlanes: clip, clipShadows: true })
      : new T3.MeshBasicMaterial({ polygonOffset: true, polygonOffsetFactor: 1, polygonOffsetUnits: 1, clippingPlanes: clip });
    p.capMat = new T3.MeshBasicMaterial({ side: T3.BackSide, clippingPlanes: clip });
    p.meshes = []; p.caps = []; p.edges = [];
    p.geoms.forEach(x => {
      const m = new T3.Mesh(x.g, p.mat); m.castShadow = style !== 'wire'; m.receiveShadow = style !== 'wire'; p.grp.add(m); p.meshes.push(m);
      const cm = new T3.Mesh(x.g, p.capMat); cm.visible = false; p.grp.add(cm); p.caps.push(cm);
      if (style === 'technical' || style === 'wire' || v.edges) {
        const eg = new T3.EdgesGeometry(x.g, v.edgeAngle ?? 28), lg = new T3.LineSegmentsGeometry();
        lg.setPositions(eg.attributes.position.array); eg.dispose();
        if (!p.lineMat) p.lineMat = new T3.LineMaterial({ linewidth: lw, resolution: res, clippingPlanes: clip, transparent: true, depthWrite: false });
        const ls = new T3.LineSegments2(lg, p.lineMat); ls.renderOrder = 2; p.grp.add(ls); p.edges.push(ls);
      }
    });
  });
  // light rig: soft sky/ground fill, one key light with a soft shadow on an invisible ground (contact shadow)
  const hemi = new T3.HemisphereLight(0xffffff, new T3.Color().setRGB(...mixRGB(BGc, [1, 1, 1], .25), T3.SRGBColorSpace), style === 'technical' ? 2.3 : 1.35);
  scene.add(hemi);
  const key = new T3.DirectionalLight(0xffffff, style === 'technical' ? 1.1 : 2.5);
  key.position.set(-1.6, 4.2, 2.4); key.castShadow = style !== 'wire' && v.shadow !== false;
  key.shadow.mapSize.set(2048, 2048); key.shadow.radius = 5; key.shadow.blurSamples = 16; key.shadow.bias = -0.0004; key.shadow.normalBias = .02;
  scene.add(key); scene.add(key.target);
  const fill = new T3.DirectionalLight(0xffffff, .55); fill.position.set(3, 1.2, -2); scene.add(fill);
  const ground = new T3.Mesh(new T3.PlaneGeometry(40, 40), new T3.ShadowMaterial({ opacity: dark ? .32 : .14, color: new T3.Color().setRGB(...mixRGB(BGc, [0, 0, 0], .7), T3.SRGBColorSpace) }));
  ground.rotation.x = -Math.PI / 2; ground.receiveShadow = true; ground.visible = key.castShadow; scene.add(ground);
  const cam = new T3.PerspectiveCamera(v.camera?.fov ?? 28, 1, .01, 200);

  // ---- program: steps with resolved times ----
  const rawSteps = asArr(v.steps).map(m3dStep).filter(Boolean);
  asArr(v.labels).forEach(l => rawSteps.push({ ...l, action: 'label' }));
  const times = revealTimes(rawSteps, sc, { lead: 1.0, endFrac: .78 });
  const steps = rawSteps.map((s, k) => ({ ...s, t: times[k], d: Math.max(0, +(s.dur ?? M3D_DUR[s.action] ?? 1)) })).sort((a, b) => a.t - b.t);
  steps.filter(s => s.action === 'label').forEach((s, k) => { s.k = k; });
  steps.forEach(s => { s.ps = ['orbit', 'turntable', 'reset'].includes(s.action) ? [] : partsOf(s, s.action !== 'label'); });
  // parts a section cuts (default: all); others keep no clipping plane
  const secSteps = steps.filter(s => s.action === 'section' && (s.part != null || s.parts != null));
  const clipped = new Set(secSteps.length ? secSteps.flatMap(s => s.ps) : M.parts);
  M.parts.forEach(p => { if (!clipped.has(p)) { p.mat.clippingPlanes = []; p.capMat.clippingPlanes = []; if (p.lineMat) p.lineMat.clippingPlanes = []; p.noclip = true; } });
  const hasLabels = steps.some(s => s.action === 'label');
  const pivotOf = (s, q) => Array.isArray(s.pivot) ? M.toN(s.pivot).sub(q.c) : null;
  const C0 = v.camera || {};
  const drift = +(C0.drift ?? C0.orbit ?? 26);
  const az0 = +(C0.azimuth ?? C0.az ?? -32), el0 = +(C0.elevation ?? C0.el ?? 24), zoom0 = +(C0.zoom ?? 1);
  // continuous rotations: piecewise speeds with a linear ramp
  const speedTrack = list => list.map(s => ({ t: s.t, v: s.off ? 0 : +(s.speed ?? (s.rpm != null ? s.rpm * 6 : 16)) || 0 })).sort((a, b) => a.t - b.t);
  const tt = speedTrack(steps.filter(s => s.action === 'turntable'));
  if (v.turntable) tt.unshift({ t: 0, v: +v.turntable === v.turntable ? v.turntable : 16 });
  const spins = new Map();
  steps.filter(s => s.action === 'spin').forEach(s => s.ps.forEach(p => { if (!spins.has(p)) spins.set(p, []); spins.get(p).push({ t: s.t, v: +(s.speed ?? (s.rpm != null ? s.rpm * 6 : 60)) || 0, axis: s.axis || 'z', pv: pivotOf(s, p) }); }));
  const integ = (ch, lt, r) => {
    let acc = 0, cur = 0; r = Math.max(1e-6, r);
    for (let k = 0; k < ch.length; k++) {
      const a = ch[k].t; if (lt <= a) break;
      const b = Math.min(lt, k + 1 < ch.length ? ch[k + 1].t : Infinity), re = Math.min(a + r, b);
      const vre = cur + (ch[k].v - cur) * (re - a) / r;
      acc += (cur + vre) / 2 * (re - a);
      if (b > re) acc += ch[k].v * (b - re);
      cur = b > re ? ch[k].v : vre;
    }
    return acc;
  };
  const liveTrack = (ch, r) => {
    let prev = 0;
    ch.forEach((c, k) => { const end = k + 1 < ch.length ? ch[k + 1].t : (c.v ? sc.dur + T + 1 : c.t + r); if (c.v || prev) live(c.t, Math.max(c.t + 1e-3, end)); prev = c.v; });
  };
  // explode direction for a part: from the assembly centre (optionally along one axis), in normalised units
  // along an axis: equal gaps opened between neighbours (order kept, nothing overlaps); else radial, proportional
  const exDir = (p, axis, list) => {
    const ax = AXIS[String(axis || '').replace('+', '')];
    if (!ax) return p.c.clone().sub(M.C);
    const a = s2t(ax, T3), ord = [...list].sort((x, y) => x.c.dot(a) - y.c.dot(a) || x.i - y.i), k = ord.indexOf(p);
    return a.multiplyScalar((k - (ord.length - 1) / 2) * .32);
  };

  function state(lt) {
    const st = { az: az0, el: el0, zoom: zoom0, focus: [], sec: { pos: null, axis: 'y', keep: 1, on: 0 }, labs: new Map() };
    const ps = M.parts.map(() => ({ off: new T3.Vector3(), ex: new T3.Vector3(), rots: [], op: 1, ghost: 0, hl: 0, hlc: null, dim: 0 }));
    for (const s of steps) {
      const raw = P(lt, s.t, s.d);
      const p = s.action === 'label' || s.action === 'unlabel' ? raw : E.inOutCubic(raw);
      const A = s.action;
      if (A === 'orbit') {
        const az = s.az ?? s.azimuth, el = s.el ?? s.elevation;
        if (az != null || s.turn != null) st.az = lerp(st.az, az != null ? +az : st.az + +s.turn, p);
        if (el != null) st.el = lerp(st.el, clamp(+el, -80, 85), p);
        if (s.zoom != null) st.zoom = lerp(st.zoom, +s.zoom, p);
      } else if (A === 'focus') {
        if (p > 0) st.focus.push({ p, ps: s.part == null && s.parts == null ? null : s.ps, zoom: +(s.zoom ?? 1) });
      } else if (A === 'explode') {
        const amt = +(s.amount ?? s.by ?? .8);
        s.ps.forEach(q => ps[q.i].ex.lerp(exDir(q, s.axis, s.ps).multiplyScalar(amt), p));
      } else if (A === 'highlight') {
        const clear = (s.part == null && s.parts == null) || s.part === 'none' || s.off;
        const col = themeRGB(s.color || 'acc2');
        M.parts.forEach(q => {
          const o = ps[q.i], on = !clear && s.ps.includes(q);
          if (on) { o.hlc = o.hlc && o.hl > 0 ? mixRGB(o.hlc, col, p) : col; }
          o.hl = lerp(o.hl, on ? 1 : 0, p);
          o.dim = lerp(o.dim, !clear && !on && s.dim !== false ? 1 : 0, p);
        });
      } else if (A === 'hide' || A === 'show') s.ps.forEach(q => { ps[q.i].op = lerp(ps[q.i].op, A === 'show' ? 1 : 0, p); });
      else if (A === 'ghost') s.ps.forEach(q => { ps[q.i].ghost = lerp(ps[q.i].ghost, s.off ? 0 : 1 - +(s.opacity ?? .18), p); });
      else if (A === 'move') {
        const by = s.by || s.to || [s.x || 0, s.y || 0, s.z || 0];
        const d = s2t(by, T3).multiplyScalar(s.units === 'size' ? 1 : M.unit);
        s.ps.forEach(q => ps[q.i].off.addScaledVector(d, p));
      } else if (A === 'rotate') {
        const by = s.by || [s.x || 0, s.y || 0, s.z || 0];
        if (s.axis && s.angle != null) s.ps.forEach(q => ps[q.i].rots.push([s2t(AXIS[s.axis] || AXIS.z, T3), +s.angle * p, pivotOf(s, q)]));
        else [0, 1, 2].forEach(k => { if (+by[k]) s.ps.forEach(q => ps[q.i].rots.push([s2t(AXIS['xyz'[k]], T3), +by[k] * p, pivotOf(s, q)])); });
      } else if (A === 'section') {
        const off = s.off || s.axis === 'off' || s.axis === null;
        if (!off) {
          const ax = String(s.axis || st.sec.axis || 'y').replace(/^[+-]/, '');
          const keep = s.keep != null ? (s.keep === '-' || s.keep < 0 ? -1 : 1) : (s.flip ? -1 : 1) * (ax === 'z' ? -1 : 1);
          if (st.sec.on === 0 || st.sec.axis !== ax) { st.sec.axis = ax; st.sec.keep = keep; st.sec.pos = null; }
          const edge = -st.sec.keep * 1.08, tgt = clamp(+(s.offset ?? 0), -1, 1);
          st.sec.pos = lerp(st.sec.pos ?? edge, tgt, p); st.sec.on = p > 0 ? 1 : st.sec.on;
        } else if (st.sec.on) { st.sec.pos = lerp(st.sec.pos, -st.sec.keep * 1.08, p); if (p >= 1) st.sec.on = 0; }
      } else if (A === 'label' || A === 'unlabel') {
        const text = A === 'unlabel' ? null : (s.text ?? s.label ?? null);
        const targets = s.ps.length ? s.ps : [];
        targets.forEach(q => {
          const cur = st.labs.get(q.name);
          if (raw <= 0) return;
          if (text == null) { if (cur) cur.p *= 1 - E.outCubic(P(lt, s.t, .4)); return; }
          const pin = E.outCubic(P(lt, s.t, .5));
          const hold = s.hold != null ? E.outCubic(P(lt, s.t + +s.hold, .4)) : 0;
          st.labs.set(q.name, { part: q, text, p: pin * (1 - hold), anchor: s.anchor, side: s.side, k: s.k });
        });
      } else if (A === 'reset') {
        st.az = lerp(st.az, az0, p); st.el = lerp(st.el, el0, p); st.zoom = lerp(st.zoom, zoom0, p); if (p > 0) st.focus.push({ p, ps: null, zoom: 1 });
        ps.forEach(o => { o.ex.multiplyScalar(1 - p); o.off.multiplyScalar(1 - p); o.hl *= 1 - p; o.dim *= 1 - p; o.op = lerp(o.op, 1, p); o.ghost *= 1 - p; o.rots.forEach(r => { r[1] *= 1 - p; }); });
        if (st.sec.on) { st.sec.pos = lerp(st.sec.pos, -st.sec.keep * 1.08, p); if (p >= 1) st.sec.on = 0; }
      }
    }
    // continuous motion
    if (tt.length) liveTrack(tt, 1.2);
    st.spin = integ(tt, lt, 1.2);
    spins.forEach((ch, q) => { liveTrack(ch, .8); const o = ps[q.i]; const last = ch[ch.length - 1]; o.rots.push([s2t(AXIS[last.axis] || AXIS.z, T3), integ(ch, lt, .8), last.pv, true]); });
    if (drift) live(0, sc.dur + T + 1);
    st.az += drift * (E.inOutSine(clamp(lt / Math.max(1, sc.dur + T))) - .5);
    st.ps = ps;
    return st;
  }

  // ---- drawing ----
  const geo = { w: 0, h: 0 };
  ctx.layout(() => { geo.w = Math.max(2, Math.round(vp.clientWidth)); geo.h = Math.max(2, Math.round(vp.clientHeight)); cv.width = geo.w; cv.height = geo.h; svg.setAttribute('viewBox', `0 0 ${geo.w} ${geo.h}`); });
  const labEls = new Map();
  const labEl = name => {
    if (!labEls.has(name)) {
      const el = h('div', 'm3-lab', labLayer), tx = h('span', 'm3-lab-t', el);
      const ln = svgEl('path', { class: 'm3-lead' }, svg), dot = svgEl('circle', { class: 'm3-dot', r: (4.5 * UNIT).toFixed(1) }, svg);
      labEls.set(name, { el, tx, ln, dot, html: null });
    }
    return labEls.get(name);
  };
  const qtmp = new T3.Quaternion(), vtmp = new T3.Vector3();
  const ray = new T3.Raycaster(), solids = [];
  M.parts.forEach(p => p.meshes.forEach(m => { m.userData.part = p; solids.push(m); }));
  function visibleOn(q, pt) {   // first unclipped surface along the camera ray belongs to q (and is not in front of pt)
    const d = pt.clone().sub(cam.position), len = d.length();
    ray.set(cam.position, d.divideScalar(len)); ray.far = len + .02;
    for (const hit of ray.intersectObjects(solids.filter(m => m.parent.visible), false)) {
      const hp = hit.object.userData.part;
      if (!hp.noclip && plane.distanceToPoint(hit.point) < 0) continue;
      if (st_op(hp) < .5) continue;
      return hp === q;
    }
    return true;
  }
  let st_op = () => 1;
  let lastKey = null;
  function draw(st, lt) {
    st_op = p => clamp(st.ps[p.i].op) * (1 - clamp(st.ps[p.i].ghost));
    const { w: vw, h: vh } = geo; if (!vw || !vh || vw > W || vh > H) return;
    model.rotation.y = st.spin * Math.PI / 180;
    // parts
    M.parts.forEach(p => {
      const o = st.ps[p.i];
      const tv = new T3.Vector3();
      p.grp.quaternion.identity();
      o.rots.forEach(([ax, deg, pv]) => { qtmp.setFromAxisAngle(ax, deg * Math.PI / 180); p.grp.quaternion.premultiply(qtmp); if (pv) tv.sub(pv).applyQuaternion(qtmp).add(pv); else tv.applyQuaternion(qtmp); });
      p.base0 = p.c.clone().add(o.ex).add(o.off);
      p.grp.position.copy(p.base0).add(tv);
      let col = p.base;
      if (o.hl > 0 && o.hlc) col = mixRGB(col, o.hlc, o.hl);
      if (o.dim > 0) col = mixRGB(col, BGc, .5 * o.dim);
      const fillCol = style === 'technical' ? mixRGB(mixRGB(mixRGB(BGc, neutral, dark ? .3 : .12), col, .28), col, .55 * o.hl) : style === 'wire' ? BGc : col;
      p.mat.color.setRGB(...fillCol, T3.SRGBColorSpace);
      p.capMat.color.setRGB(...mixRGB(col, style === 'wire' ? col : FGc, style === 'technical' ? .1 : .22), T3.SRGBColorSpace);
      const op = clamp(o.op) * (1 - clamp(o.ghost));
      const tr = op < .999;
      if (p.mat.transparent !== tr) { p.mat.transparent = tr; p.mat.depthWrite = !tr; p.mat.needsUpdate = true; }
      p.mat.opacity = op;
      p.grp.visible = o.op > .002;
      p.meshes.forEach(m => { m.castShadow = style !== 'wire' && op > .5; });
      if (p.lineMat) {
        const lc = style === 'wire' ? mixRGB(col, FGc, .1 * (1 - o.hl)) : mixRGB(lineRGB, col, .5 * o.hl);
        p.lineMat.color.setRGB(...(o.dim > 0 ? mixRGB(lc, BGc, .45 * o.dim) : lc), T3.SRGBColorSpace);
        p.lineMat.opacity = clamp(o.op) * (1 - .6 * clamp(o.ghost));
      }
    });
    // bounds of the current assembly (part spheres), ground under the lowest point
    let lo = Infinity;
    M.parts.forEach(p => { const c = p.grp.position, tilted = st.ps[p.i].rots.some(([ax, deg]) => Math.abs(ax.y) < .999 && Math.abs(deg) > 1e-3); lo = Math.min(lo, c.y - (tilted ? p.r : p.half.y)); });
    // camera: fit the rest-pose boxes of the parts (at their current offsets; spins ignored so nothing breathes)
    cam.aspect = vw / vh;
    const vf = cam.fov * Math.PI / 180, tV = Math.tan(vf / 2), tH = tV * cam.aspect;
    const az = st.az * Math.PI / 180, el = st.el * Math.PI / 180;
    const dir = new T3.Vector3(Math.sin(az) * Math.cos(el), Math.sin(el), Math.cos(az) * Math.cos(el));
    const rgt = new T3.Vector3(0, 1, 0).cross(dir).normalize(), upv = dir.clone().cross(rgt).normalize();
    const rotY = model.rotation.y, spinning = tt.length > 0;
    const pts = list => {
      const out = [];
      list.forEach(p => { const c = p.base0; for (let k = 0; k < 8; k++) out.push(new T3.Vector3(c.x + (k & 1 ? 1 : -1) * p.half.x, c.y + (k & 2 ? 1 : -1) * p.half.y, c.z + (k & 4 ? 1 : -1) * p.half.z)); });
      if (!spinning) { if (rotY) out.forEach(q => q.applyAxisAngle(new T3.Vector3(0, 1, 0), rotY)); return out; }
      const all = []; for (let k = 0; k < 8; k++) out.forEach(q => all.push(q.clone().applyAxisAngle(new T3.Vector3(0, 1, 0), k * Math.PI / 4))); return all;
    };
    const portrait = vw < vh * 1.6, mV = hasLabels && portrait ? .56 : .84, mH = hasLabels && !portrait ? .6 : .84;
    const frame = list => {
      const P_ = pts(list), a = new T3.Vector3(Infinity, Infinity, Infinity), b = new T3.Vector3(-Infinity, -Infinity, -Infinity);
      P_.forEach(q => { a.min(q); b.max(q); });
      const c = a.add(b).multiplyScalar(.5); let d = 0;
      P_.forEach(q => { vtmp.copy(q).sub(c); const zc = vtmp.dot(dir); d = Math.max(d, zc + Math.abs(vtmp.dot(rgt)) / (tH * mH), zc + Math.abs(vtmp.dot(upv)) / (tV * mV)); });
      return { c, d: Math.max(d, .2) };
    };
    const whole = frame(M.parts);
    let fc = whole.c.clone(), fd = whole.d, fz = 1;
    st.focus.forEach(f => { const g = f.ps && f.ps.length ? frame(f.ps) : whole; fc.lerp(g.c, f.p); fd = lerp(fd, g.d, f.p); fz = lerp(fz, f.zoom, f.p); });
    const zoom = st.zoom * fz;
    const dist = fd / Math.max(.05, zoom), fr = whole.d * tV;
    cam.position.copy(fc).addScaledVector(dir, dist);
    cam.near = Math.max(.01, dist - 6); cam.far = dist + 8;
    cam.up.set(0, 1, 0); cam.lookAt(fc); cam.updateProjectionMatrix(); cam.updateMatrixWorld();
    // ground + shadow camera follow the assembly
    ground.position.y = Math.min(0, lo) - 1e-3;
    const sr = Math.max(1.2, fr * 1.6);
    Object.assign(key.shadow.camera, { left: -sr, right: sr, top: sr, bottom: -sr, near: .1, far: 20 });
    key.position.set(fc.x - 1.6, fc.y + 4.2, fc.z + 2.4); key.target.position.copy(fc); key.target.updateMatrixWorld(); key.shadow.camera.updateProjectionMatrix();
    // section plane (model space → world)
    const sec = st.sec;
    const secOn = sec.on && sec.pos != null && Math.abs(sec.pos) < 1.07;
    if (secOn) {
      const a = s2t(AXIS[sec.axis] || AXIS.y, T3), n = a.clone().multiplyScalar(sec.keep);
      let e = Math.abs(a.x) * M.ext.x + Math.abs(a.y) * M.ext.y + Math.abs(a.z) * M.ext.z;
      M.parts.forEach(p => { e = Math.max(e, Math.abs(vtmp.copy(p.grp.position).sub(M.C).dot(a)) + Math.abs(a.x) * p.half.x + Math.abs(a.y) * p.half.y + Math.abs(a.z) * p.half.z); });
      plane.setFromNormalAndCoplanarPoint(n, M.C.clone().addScaledVector(a, sec.pos * e));
      if (model.rotation.y) plane.applyMatrix4(new T3.Matrix4().makeRotationY(model.rotation.y));
    } else plane.set(new T3.Vector3(0, -1, 0), 1e6);
    M.parts.forEach(p => p.caps.forEach(c => { c.visible = !!secOn && st.ps[p.i].op > .5; }));
    res.set(vw, vh);
    // labels (HTML text + SVG leaders), placed outside the model's screen footprint
    const proj = pt => { const q = pt.clone().project(cam); return [(q.x + 1) / 2 * vw, (1 - q.y) / 2 * vh, q.z]; };
    let sx0 = Infinity, sx1 = -Infinity, sy0 = Infinity, sy1 = -Infinity;
    pts(M.parts).forEach(q => { const [x, y] = proj(q); sx0 = Math.min(sx0, x); sx1 = Math.max(sx1, x); sy0 = Math.min(sy0, y); sy1 = Math.max(sy1, y); });
    const mcx = (sx0 + sx1) / 2;
    const want = [];
    const toCam = cam.position.clone();
    const ents = [];
    st.labs.forEach((L, name) => { if (L.p > .001) { const q = L.part, [cx0, cy0] = proj(q.base0.clone().applyAxisAngle(new T3.Vector3(0, 1, 0), rotY)); ents.push({ name, L, q, o: st.ps[q.i], cx0, cy0 }); } });
    // sides: explicit; else split labelled parts left/right around their mean screen x; a vertical stack alternates
    const auto = ents.filter(e => !['left', 'right', 'top', 'bottom'].includes(e.L.side));
    const xs = auto.map(e => e.cx0), spread = xs.length ? Math.max(...xs) - Math.min(...xs) : 0, meanX = xs.length ? xs.reduce((a, b) => a + b, 0) / xs.length : mcx;
    ents.forEach(e => {
      if (['left', 'right', 'top', 'bottom'].includes(e.L.side)) e.side = e.L.side;
      else if (portrait) e.side = auto.length > 2 && e.L.k % 2 ? 'top' : 'bottom';   // tall frames: labels in rows above/below
      else if (auto.length === 1) e.side = e.cx0 < mcx - .15 * (sx1 - sx0) ? 'left' : 'right';
      else if (spread > .15 * (sx1 - sx0)) e.side = e.cx0 < meanX ? 'left' : 'right';
      else e.side = e.L.k % 2 ? 'left' : 'right';
    });
    ents.forEach(({ name, L, q, o, cx0, cy0, side }) => {
      let a = null;
      if (Array.isArray(L.anchor)) a = q.grp.position.clone().add(new T3.Vector3((+L.anchor[0] || 0) * q.half.x, (+L.anchor[2] || 0) * q.half.y, -(+L.anchor[1] || 0) * q.half.z).applyQuaternion(q.grp.quaternion));
      if (!a) {   // anchor: a camera-facing, unclipped surface sample of the part toward the label side (spins ignored: no jitter)
        const sd = side === 'left' ? -1 : 1; let best = -Infinity;
        const rq = new T3.Quaternion(); o.rots.forEach(([ax, deg, pv, isSpin]) => { if (!isSpin) rq.premultiply(qtmp.setFromAxisAngle(ax, deg * Math.PI / 180)); });
        const base = q.grp.position, pt = new T3.Vector3(), nn = new T3.Vector3(), cands = [];
        for (const sm of q.samples) {
          pt.set(sm[0], sm[1], sm[2]).multiplyScalar(.97).applyQuaternion(rq).add(base); nn.set(sm[3], sm[4], sm[5]).applyQuaternion(rq);
          if (rotY) { pt.applyAxisAngle(new T3.Vector3(0, 1, 0), rotY); nn.applyAxisAngle(new T3.Vector3(0, 1, 0), rotY); }
          if (!q.noclip && plane.distanceToPoint(pt) < 0) continue;
          if (nn.dot(vtmp.copy(toCam).sub(pt).normalize()) < .25) continue;
          const [x, y] = proj(pt);
          cands.push([side === 'top' || side === 'bottom' ? (side === 'top' ? -1 : 1) * (y - cy0) - .9 * Math.abs(x - cx0) : sd * (x - cx0) - .9 * Math.abs(y - cy0), pt.clone()]);
        }
        cands.sort((u, w) => w[0] - u[0]);
        model.updateMatrixWorld(true);
        for (let k = 0; k < Math.min(cands.length, 24) && !a; k += 2) if (visibleOn(q, cands[k][1])) a = cands[k][1];
        if (!a && cands.length) a = cands[0][1];
        if (!a) a = q.grp.position.clone().applyAxisAngle(new T3.Vector3(0, 1, 0), rotY);
      } else if (rotY) a.applyAxisAngle(new T3.Vector3(0, 1, 0), rotY);
      const [ax, ay] = proj(a);
      want.push({ name, L, ax, ay, side, y: ay, vis: L.p * clamp(o.op * 2) });
    });
    labEls.forEach((e, name) => { if (!want.some(w => w.name === name)) { setOp(e.el, 0); e.ln.setAttribute('opacity', 0); e.dot.setAttribute('opacity', 0); } });
    const gap = 58 * UNIT, mg = 24 * UNIT;
    ['left', 'right'].forEach(side => {
      const L = want.filter(w => w.side === side).sort((a, b) => a.ay - b.ay || a.name.localeCompare(b.name));
      for (let i = 1; i < L.length; i++) L[i].y = Math.max(L[i].y, L[i - 1].y + gap);
      const over = L.length ? L[L.length - 1].y - (vh - mg) : 0;
      if (over > 0) L.forEach(w => { w.y -= over; });
      for (let i = L.length - 2; i >= 0; i--) L[i].y = Math.min(L[i].y, L[i + 1].y - gap);
      L.forEach(w => { w.y = clamp(w.y, mg, vh - mg); });
    });
    // rows above / below the model (portrait): greedy rows, left to right, no horizontal overlap
    const rows = { top: [], bottom: [] };
    want.filter(w => w.side === 'top' || w.side === 'bottom').sort((a, b) => a.ax - b.ax || a.name.localeCompare(b.name)).forEach(w => {
      const e = labEl(w.name), html = rich(w.L.text);
      if (e.html !== html) { e.html = html; e.tx.innerHTML = html; e.w = null; }
      e.el.classList.remove('left'); if (e.w == null) e.w = e.el.offsetWidth;
      const hw = e.w / 2 + 14 * UNIT, R_ = rows[w.side], dy = w.side === 'top' ? -1 : 1, yAt = k => (dy > 0 ? sy1 : sy0) + dy * (44 * UNIT + k * gap);
      const fits = (k, c) => !(R_[k] || []).some(([a, b]) => c - hw < b && c + hw > a);
      // rows that still fit inside the frame; within a row, slide sideways before stacking deeper
      const maxK = Math.max(0, Math.floor(((dy > 0 ? vh - mg - sy1 : sy0 - mg) - 44 * UNIT) / gap));
      let cx = clamp(w.ax, hw + 8 * UNIT, vw - hw - 8 * UNIT), k = 0, found = false;
      for (let kk = 0; kk <= maxK && !found; kk++) for (const s of [0, -1, 1, -2, 2]) {
        const c = clamp(w.ax + s * (hw + 12 * UNIT), hw + 8 * UNIT, vw - hw - 8 * UNIT);
        if (fits(kk, c)) { k = kk; cx = c; found = true; break; }
      }
      if (!found) { k = 0; while (!fits(k, cx)) k++; }
      (R_[k] = R_[k] || []).push([cx - hw, cx + hw]);
      const y = clamp(yAt(k), mg, vh - mg);
      e.el.style.left = cx.toFixed(1) + 'px'; e.el.style.top = y.toFixed(1) + 'px';
      setOp(e.el, w.vis); setTf(e.el, `translate(-50%, -50%) translateY(${((1 - w.vis) * dy * 10 * UNIT).toFixed(2)}px)`);
      const ly = y - dy * 24 * UNIT;
      e.ln.setAttribute('d', `M${w.ax.toFixed(1)},${w.ay.toFixed(1)} L${cx.toFixed(1)},${ly.toFixed(1)}`); e.ln.setAttribute('opacity', w.vis.toFixed(3));
      e.ln.style.strokeDasharray = '2000'; e.ln.style.strokeDashoffset = ((1 - clamp(w.L.p * 1.4)) * 2000).toFixed(1);
      e.dot.setAttribute('cx', w.ax.toFixed(1)); e.dot.setAttribute('cy', w.ay.toFixed(1)); e.dot.setAttribute('opacity', w.vis.toFixed(3));
    });
    want.filter(w => w.side === 'left' || w.side === 'right').forEach(w => {
      const e = labEl(w.name);
      const html = rich(w.L.text);
      if (e.html !== html) { e.html = html; e.tx.innerHTML = html; e.w = null; }
      e.el.classList.toggle('left', w.side === 'left');
      if (e.w == null) e.w = e.el.offsetWidth;
      const edgeX = w.side === 'left' ? Math.min(w.ax - 70 * UNIT, sx0 - 40 * UNIT) : Math.max(w.ax + 70 * UNIT, sx1 + 40 * UNIT);
      const mgx = 8 * UNIT, x = w.side === 'left' ? Math.max(edgeX, e.w + 18 * UNIT + mgx) : Math.min(edgeX, vw - e.w - 18 * UNIT - mgx);
      const dx = w.side === 'left' ? -1 : 1, tx = x + dx * 18 * UNIT;
      e.el.style.left = (w.side === 'left' ? tx : tx).toFixed(1) + 'px'; e.el.style.top = w.y.toFixed(1) + 'px';
      setOp(e.el, w.vis); setTf(e.el, `translate(${w.side === 'left' ? '-100%' : '0'}, -50%) translateX(${((1 - w.vis) * dx * 12 * UNIT).toFixed(2)}px)`);
      const d = `M${w.ax.toFixed(1)},${w.ay.toFixed(1)} L${(x - dx * 30 * UNIT).toFixed(1)},${w.y.toFixed(1)} L${x.toFixed(1)},${w.y.toFixed(1)}`;
      e.ln.setAttribute('d', d); e.ln.setAttribute('opacity', w.vis.toFixed(3));
      e.ln.style.strokeDasharray = '2000'; e.ln.style.strokeDashoffset = ((1 - clamp(w.L.p * 1.4)) * 2000).toFixed(1);
      e.dot.setAttribute('cx', w.ax.toFixed(1)); e.dot.setAttribute('cy', w.ay.toFixed(1)); e.dot.setAttribute('opacity', w.vis.toFixed(3));
    });
    // render into the shared WebGL canvas (bottom-left viewport) and copy into this scene's canvas
    const keyS = [vw, vh, st.az, st.el, st.spin, dist, fc.x, fc.y, fc.z, zoom, sec.on, sec.pos, sec.axis, sec.keep, ...st.ps.flatMap(o => [o.ex.x, o.ex.y, o.ex.z, o.off.x, o.off.y, o.off.z, o.op, o.ghost, o.hl, o.dim, ...o.rots.map(r => r[1])])].map(x => typeof x === 'number' ? Math.round(x * 1e5) : x).join(',');
    if (keyS === lastKey) return;
    lastKey = keyS;
    R.setViewport(0, 0, vw, vh); R.setScissor(0, 0, vw, vh); R.setScissorTest(true);
    R.render(scene, cam);
    R.setScissorTest(false);
    g2.clearRect(0, 0, vw, vh);
    g2.drawImage(R.domElement, 0, H - vh, vw, vh, 0, 0, vw, vh);
  }
  return lt => {
    hd(lt);
    setOp(vp, E.outCubic(P(lt, .05, .6)));
    if (cap) inUp(cap, E.outCubic(P(lt, .5, .5)), 10);
    const st = state(lt);
    if (REC) return;            // static-frame probing only needs the change record
    draw(st, lt);
  };
};
window.__m3d = M3D;
