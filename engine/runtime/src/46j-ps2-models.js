// ---------- ps2real cast: authored, skinned human models (Microsoft Rocketbox, MIT) driven by real motion-capture clips ----------
// Authoring (a scene3d cast entry; everything else about scene3d — sets, places, shots, actions — is unchanged):
//   {"name": "Grant", "style": "ps2real", "model": "bm02" | "outfit": "suit|blazer|vest|jacket|shirt|sweater|hoodie|casual",
//    "sex": "m|f", "role": "hero", "at": "...", "expression": "deadpan"}
//   or "castStyle": "ps2real" on the visual / video (every person becomes a ps2real model), or "look": "ps2real" (46k) which
//   implies it. Avatars: see engine/runtime/ps2_assets.json ("avatar:<id>"). Unknown/absent models fall back to a seeded pick
//   that matches sex + outfit.
// How it moves (a pure function of the frame time, so any frame can be rendered alone and twice gives the same pixels):
//   * the 46b/46d skeleton is still built and posed (it carries position, facing, seats, looks, the face rule and every verb's
//     timing) but has no meshes; this file reads its state and plays motion-capture clips on the model's own 80-bone skeleton:
//     idle / talking gestures (sentence by sentence while the character speaks) / listening / sitting (chair, table) / typing /
//     walking (stride locked to the distance travelled) / one-shot gestures (point, present, shrug, laugh, wave, clap, cheer,
//     sip, phone, think, nod) — cross-faded with the same envelopes 46d uses for its layers;
//   * clips are sampled directly from their keyframes (binary search + slerp) at t — no AnimationMixer, no state carried
//     between frames; a seated body is aligned to the seat the 46d rig sits on;
//   * head: the 46b neck/spine turns (looks, the speaker-faces-the-lens rule, glances) are added on the model's neck/head;
//     eyes aim at the lens while speaking to it (and follow the 46g saccades otherwise);
//   * face: the model's morph targets — 15 visemes from the 46g speech track (faceTrack: viseme codes + envelope), blinks,
//     brows and smile from the 46g face state (expressions), jaw opening from the envelope.
// Assets are registered by prebuild (engine/ps2_assets.py) as assets/ps2/<16 hex>.glb.js; nothing else is ever loaded.
const PS2R = { gltf: new Map(), clipCache: new Map(), err: null, missing: [], meta: {}, ready: false, avatarInfo: new Map(), tries: 0 };
const PS2R_SRC_RE = /^assets\/ps2\/([0-9a-f]{16})\.glb\.js$/;
const ps2rWarn = m => { if (typeof s3warn === 'function') s3warn(m); else (window.__errors || []).push('scene3d: ' + m); };
// secondary notes (a page built without prebuild, a stand-in for one prop): the console only — a missing pack is already one page error
const ps2rNote = m => { try { console.warn('ps2real: ' + m); } catch (e) { } };
const ps2rIsKey = x => /^(ps2real|ps2realistic|realps2|ps2models|ps2hd|ps2out|maxim|ps2maxim|ps2capture|ps2cutscene2|ps2tv)$/.test(s3n(x));
function ps2rSpecWants() {
  if (ps2rIsKey(SPEC.look) || ps2rIsKey(SPEC.castStyle)) return true;
  return (SPEC.scenes || []).some(s => { const v = s && s.visual; if (!v || v.type !== 'scene3d') return false;
    const lk = v.look && typeof v.look === 'object' ? v.look.base : v.look;
    return ps2rIsKey(lk) || ps2rIsKey(v.castStyle) || (v.set && typeof v.set === 'object' && /^ps2/.test(s3n(v.set.kind))) || asArr(v.cast).some(c => c && (ps2rIsKey(c.style) || ps2rIsKey(c.castStyle))); });
}
function ps2rLoadScript(src) {
  if (!PS2R_SRC_RE.test(String(src))) return Promise.reject(new Error('refused to load ' + String(src).slice(0, 60)));
  return new Promise((res, rej) => { const s = document.createElement('script'); s.src = assetUrl(src); s.onload = () => res(); s.onerror = () => rej(new Error('could not load ' + src)); document.head.appendChild(s); });
}
PRELOAD.push(async () => {
  if (!ps2rSpecWants()) return;
  const P = SPEC.ps2assets;
  if (!P || typeof P !== 'object' || !P.assets || typeof P.assets !== 'object') { PS2R.err = 'ps2real: no assets staged — rebuild with `studio build` (prebuild copies ~/VideoStudio/assets/ps2; build the packs with engine/ps2assets/build.py)'; ps2rNote(PS2R.err); return; }
  if (Array.isArray(P.missing) && P.missing.length) { PS2R.missing = P.missing.map(x => String(x).slice(0, 20)); ps2rWarn(`ps2real: asset pack(s) missing: ${PS2R.missing.join(', ')} — run engine/ps2assets/build.py (docs/research/ps2-graphics.md)`); }
  PS2R.meta = P.meta && typeof P.meta === 'object' ? P.meta : {};
  try { if (!(window.THREE && window.THREE.BoxGeometry)) await (window.__s3load = window.__s3load || loadScript(M3D_LIB)); }
  catch (e) { PS2R.err = 'ps2real: three.js missing'; ps2rWarn(PS2R.err); return; }
  const T3 = window.THREE;
  const mgr = new (new T3.GLTFLoader().manager.constructor)(); mgr.setURLModifier(u => /^(data|blob):/.test(u) ? u : 'data:,');
  const reg = window.__PS2GLB || (window.__PS2GLB = {});
  const ents = Object.entries(P.assets).filter(([n, s]) => /^[a-z0-9_:.-]{1,80}$/i.test(n) && PS2R_SRC_RE.test(String(s)));
  await Promise.all(ents.map(async ([name, src]) => {
    try {
      const id = PS2R_SRC_RE.exec(src)[1];
      if (!reg[id]) await ps2rLoadScript(src);
      const b64 = reg[id]; if (typeof b64 !== 'string') throw new Error('data missing');
      const bin = atob(b64), u8 = new Uint8Array(bin.length); for (let i = 0; i < bin.length; i++) u8[i] = bin.charCodeAt(i);
      const gltf = await new Promise((res, rej) => new T3.GLTFLoader(mgr).parse(u8.buffer, '', res, rej));
      if (name === 'surfaces' && gltf.parser) gltf.materials = await gltf.parser.getDependencies('material');
      PS2R.gltf.set(name, gltf);
    } catch (e) { ps2rWarn(`ps2real: asset ${name}: ${e && e.message || e}`); }
  }));
  Object.keys(reg).forEach(k => { delete reg[k]; });
  PS2R.ready = true;
});
const ps2rAvatars = () => [...PS2R.gltf.keys()].filter(k => k.startsWith('avatar:')).map(k => k.slice(7)).sort();

// ---------------- avatars: measure once (bind pose), clone per character ----------------
const ps2rBoneName = s => String(s).replace(/\s/g, '_').replace(/[\[\]\.:\/]/g, '');
function ps2rAvatarInfo(T3, id) {
  if (PS2R.avatarInfo.has(id)) return PS2R.avatarInfo.get(id);
  const g = PS2R.gltf.get('avatar:' + id); if (!g) return null;
  const sc = g.scene; sc.updateMatrixWorld(true);
  const bones = new Map(); sc.traverse(o => { if (o.isBone) bones.set(o.name, o); });
  const wp = n => { const b = bones.get(n); return b ? b.getWorldPosition(new T3.Vector3()) : null; };
  const le = wp('Bip01_LEye'), re = wp('Bip01_REye');
  const yaw = le && re ? Math.atan2(le.z - re.z, le.x - re.x) : 0;   // rotate so the character's left (L - R) points +x: it then faces +z
  const box = new T3.Box3();
  sc.traverse(o => { if (!o.isMesh || !o.geometry) return; let bb; if (o.isSkinnedMesh && o.skeleton) { o.skeleton.update(); o.computeBoundingBox(); bb = o.boundingBox.clone().applyMatrix4(o.matrixWorld); } else { o.geometry.computeBoundingBox(); bb = o.geometry.boundingBox.clone().applyMatrix4(o.matrixWorld); } box.union(bb); });
  const rot = new T3.Matrix4().makeRotationY(yaw);
  const P = n => { const p = wp(n); return p ? p.applyMatrix4(rot).setY(p.y - box.min.y) : null; };
  const pel = P('Bip01_Pelvis'), thL = P('Bip01_L_Thigh'), caL = P('Bip01_L_Calf'), ftL = P('Bip01_L_Foot'), nk = P('Bip01_Neck'), hd = P('Bip01_Head'),
    uaL = P('Bip01_L_UpperArm'), faL = P('Bip01_L_Forearm'), haL = P('Bip01_L_Hand');
  const top = box.max.y - box.min.y;
  const inf = { id, yaw, footY: -box.min.y, height: top, pel, hipY: pel ? pel.y : .95, legT: thL && caL ? thL.distanceTo(caL) : .44, legS: caL && ftL ? caL.distanceTo(ftL) : .42,
    ankle: ftL ? ftL.y : .08, neckY: nk ? nk.y : 1.5, headY: hd ? hd.y : 1.6, shX: uaL ? Math.abs(uaL.x) : .17, shY: uaL ? uaL.y : 1.42, armU: uaL && faL ? uaL.distanceTo(faL) : .29, armL: faL && haL ? faL.distanceTo(haL) : .26,
    hipX: thL ? Math.abs(thL.x) : .09, sex: (PS2R.meta['avatar:' + id] || {}).sex || 'm' };
  // the pelvis bind position in its parent's space (clips' pelvis translation is rescaled by this skeleton's leg length)
  let rn = null; sc.traverse(o => { if (!rn && o.name === 'Bip01' && !o.isBone) rn = o; });
  const pb = rn || bones.get('Bip01_Pelvis'); inf.pelBind = pb ? pb.position.clone() : new T3.Vector3();
  // world "up" in the root's parent space (root-motion removal for walk clips)
  if (pb && pb.parent) { const q = pb.parent.getWorldQuaternion(new T3.Quaternion()).invert(); inf.upLocal = new T3.Vector3(0, 1, 0).applyQuaternion(q).normalize(); inf.parentScale = pb.parent.getWorldScale(new T3.Vector3()).x; }
  else { inf.upLocal = new T3.Vector3(0, 1, 0); inf.parentScale = 1; }
  // materials (shared by every clone): cut-out hair/lashes, no anisotropy (PS2 had none), mipmapped bilinear
  sc.traverse(o => { if (!o.isMesh) return; (Array.isArray(o.material) ? o.material : [o.material]).forEach(m => {
    if (!m || m.userData.ps2rFix) return; m.userData.ps2rFix = 1;
    if (m.transparent || m.alphaTest > 0 || /opacity|glasses/.test(m.name)) { m.transparent = false; m.alphaTest = .5; m.depthWrite = true; m.side = T3.DoubleSide; }
    if (m.map) { m.map.anisotropy = 1; m.map.needsUpdate = true; }
    m.userData.hex = '#ffffff'; m.userData.rxTex = 'none';
  }); });
  PS2R.avatarInfo.set(id, inf); return inf;
}
function ps2rClone(src) {
  const clone = src.clone(true), a = [], b = []; src.traverse(o => a.push(o)); clone.traverse(o => b.push(o));
  const map = new Map(a.map((o, i) => [o, b[i]]));
  b.forEach((o, i) => { const s = a[i]; if (s.isSkinnedMesh && s.skeleton) { const sk = s.skeleton; o.bind(new sk.constructor(sk.bones.map(x => map.get(x)), sk.boneInverses.map(m => m.clone())), s.bindMatrix.clone()); } });
  return clone;
}
// avatar choice: explicit model id, else the best outfit/sex match (seeded among equals)
const PS2R_OUTFIT = { suit: ['suit', 'business'], business: ['suit', 'business'], formal: ['suit'], blazer: ['blazer', 'suit'], jacket: ['jacket', 'blazer'], sportcoat: ['blazer'],
  vest: ['vest'], quarterzip: ['sweater', 'jacket'], sweater: ['sweater'], hoodie: ['hoodie'], shirt: ['shirt'], oxford: ['shirt'], tee: ['casual', 'shirt'], polo: ['shirt', 'casual'],
  casual: ['casual', 'shirt', 'sweater'], outdoor: ['outdoor', 'jacket'], ski: ['jacket', 'outdoor'], fleece: ['jacket', 'outdoor'] };
function ps2rPickAvatar(def, seed) {
  const all = ps2rAvatars(); if (!all.length) return null;
  const want = s3n(def.model || def.avatar || '').replace(/^rb/, '');
  if (want) { const hit = all.find(a => a === want) || all.find(a => want.includes(a)); if (hit) return hit; ps2rWarn(`ps2real: unknown model "${String(def.model || def.avatar).slice(0, 24)}" (models: ${all.join(' ')})`); }
  const fem = /^(f|female|woman|girl|she|her)$/.test(s3n(def.sex ?? def.gender ?? '')), sex = fem ? 'f' : 'm';
  const tags = PS2R_OUTFIT[s3n(def.outfit || def.wear || def.clothes)] || [];
  const elder = /elder|old|grand|senior/.test(s3n(def.body) + s3n(def.role) + s3n(def.age));
  const score = a => { const m = PS2R.meta['avatar:' + a] || {}, tg = m.tags || []; let s = (m.sex || 'm') === sex ? 10 : 0; tags.forEach((t, i) => { if (tg.includes(t)) s += 4 - i; }); if (elder && tg.includes('older')) s += 2; if (!elder && tg.includes('older')) s -= 1; return s; };
  const best = Math.max(...all.map(score)), pool = all.filter(a => score(a) === best);
  return pool[seed % pool.length];
}

// ---------------- clips: keyframes bound to one avatar's bones, sampled at any t ----------------
// clip keys are the source names without the sex prefix; the avatar's own sex is tried first, then the other
const PS2R_ST = {
  idle: ['idle_neutral_01', 'idle_neutral_02', 'idle_breathe_01'], talk: ['gestic_talk_neutral_01', 'gestic_talk_neutral_02', 'gestic_talk_neutral_03', 'gestic_talk_relaxed_01', 'gestic_talk_relaxed_02'],
  listen: ['gestic_listen_neutral_01'], sit: ['sit_chair_idle_neutral_01'], sitdesk: ['sit_table_idle_neutral_01'], type: ['work_table'], walk: ['walk_neutral_01'],
  point: ['gestic_presentation_right_01'], present: ['gestic_presentation_left_01', 'gestic_presentation_right_01'], pitch: ['gestic_talk_relaxed_02'], shrug: ['gestic_shrug_01'],
  laugh: ['gestic_laugh_low'], nod: ['gestic_listen_accept_01'], wave: ['wave_01'], clap: ['claphands_01'], cheer: ['cheer_01'], sip: ['drink_drinking'], take_call: ['cell_phone_talk_01'],
  phone: ['cell_phone_textmessage', 'cell_phone_talk_01'], think: ['gestic_thoughtful_01'], look_around: ['idle_look_around_01', 'sit_table_idle_look_around'], wait: ['idle_waiting_01'], check_watch: ['idle_waiting_01'],
};
const PS2R_SEATED_OK = new Set(['sip', 'phone', 'take_call', 'think', 'laugh', 'look_around']);
// standing gestures a seated body still shows from the waist up (46m's seated speakers), and how much of the talking clip a
// seated speaker's arms take
const PS2R_SEAT_GEST = new Set(['shrug', 'present', 'point', 'pitch', 'nod', 'wave', 'clap', 'cheer', 'check_watch']);
const PS2R_SEAT_TALK = .62;
// the bones a seated body keeps from its sit clip (root, pelvis, spine, legs) = everything but the arms, neck and head
function ps2rSeatMask(A) {
  if (A.seatLock) return A.seatLock;
  const m = new Uint8Array(A.bones.length);
  A.bones.forEach((b, i) => { if (!/_(Clavicle|UpperArm|Forearm|Hand|Finger\d+)|_Neck|_Head$/.test(b.name)) m[i] = 1; });
  return (A.seatLock = m);
}
// clips drive the body only: the facial bones (eyes, jaw, lips, brows) keep the avatar's own rest (other skeletons' face rests differ)
const PS2R_BODY_RE = /^Bip01(_(Pelvis|Spine\d?|Neck|Head|[LR]_(Clavicle|UpperArm|Forearm|Hand|Finger\d+|Thigh|Calf|Foot|Toe\d)))?$/;
function ps2rClip(T3, A, key, seed) {
  const names = PS2R_ST[key] || [key]; const nm = names[Math.abs(seed | 0) % names.length];
  for (const sx of [A.info.sex, A.info.sex === 'f' ? 'm' : 'f']) { const c = ps2rBind(T3, A, sx + '_' + nm); if (c) return c; }
  for (const n of names) for (const sx of ['m', 'f']) { const c = ps2rBind(T3, A, sx + '_' + n); if (c) return c; }
  return null;
}
function ps2rBind(T3, A, name) {
  const ck = name; if (A.clips.has(ck)) return A.clips.get(ck);
  const g = PS2R.gltf.get('anim:' + name), clip = g && g.animations && g.animations[0];
  if (!clip) { A.clips.set(ck, null); return null; }
  const meta = PS2R.meta['anim:' + name] || {}, inf = A.info;
  // the source skeleton's pelvis bind (for leg-length rescaling of the root translation)
  let srcPel = null; g.scene.traverse(o => { if (!srcPel && o.name === 'Bip01' && !o.isBone) srcPel = o.position; });
  const k = srcPel && srcPel.length() > 1e-6 ? inf.pelBind.length() / srcPel.length() : 1;
  const tr = []; let pos = null, dur = 0;
  for (const t of clip.tracks) {
    const dot = t.name.lastIndexOf('.'), node = t.name.slice(0, dot), prop = t.name.slice(dot + 1), bi = A.boneIdx.get(node);
    if (bi == null || !PS2R_BODY_RE.test(node)) continue;
    dur = Math.max(dur, t.times[t.times.length - 1] || 0);
    if (prop === 'quaternion') tr.push({ bi, times: t.times, values: t.values });
    else if (prop === 'position' && node === 'Bip01') {
      const v = Float32Array.from(t.values); for (let i = 0; i < v.length; i++) v[i] *= k;
      let cyc = 0;
      if (meta.loco && t.times.length > 1) {   // root motion: remove the linear drift along the ground (the body walks in place; 46d moves it)
        const n = t.times.length, U = inf.upLocal, t0 = t.times[0], t1 = t.times[n - 1];
        const dx = v[(n - 1) * 3] - v[0], dy = v[(n - 1) * 3 + 1] - v[1], dz = v[(n - 1) * 3 + 2] - v[2], du = dx * U.x + dy * U.y + dz * U.z;
        const hx = dx - U.x * du, hy = dy - U.y * du, hz = dz - U.z * du;
        for (let i = 0; i < n; i++) { const u = (t.times[i] - t0) / Math.max(1e-6, t1 - t0); v[i * 3] -= hx * u; v[i * 3 + 1] -= hy * u; v[i * 3 + 2] -= hz * u; }
        cyc = Math.hypot(hx, hy, hz) * inf.parentScale;
      }
      pos = { times: t.times, values: v, cyc };
    }
  }
  const c = { name, dur: Math.max(.1, dur), tr, pos, loco: !!meta.loco };
  A.clips.set(ck, c); return c;
}
function ps2rSeek(times, x) { let lo = 0, hi = times.length - 1; if (x <= times[0]) return [0, 0, 0]; if (x >= times[hi]) return [hi, hi, 0]; while (hi - lo > 1) { const m = (lo + hi) >> 1; if (times[m] <= x) lo = m; else hi = m; } return [lo, hi, (x - times[lo]) / Math.max(1e-9, times[hi] - times[lo])]; }
// sample clip c at time x (seconds, wrapped when loop) into pose S (quaternions per bone index + pelvis position)
function ps2rSample(T3, c, x, S, loop = true) {
  const d = c.dur; x = loop ? ((x % d) + d) % d : clamp(x, 0, d);
  S.has.fill(0);
  for (const tr of c.tr) { const [a, b, u] = ps2rSeek(tr.times, x); T3.Quaternion.slerpFlat(S.q, tr.bi * 4, tr.values, a * 4, tr.values, b * 4, u); S.has[tr.bi] = 1; }
  if (c.pos) { const [a, b, u] = ps2rSeek(c.pos.times, x), v = c.pos.values; for (let i = 0; i < 3; i++) S.p[i] = v[a * 3 + i] + (v[b * 3 + i] - v[a * 3 + i]) * u; S.hasP = 1; } else S.hasP = 0;
  return S;
}
function ps2rPose(n) { return { q: new Float32Array(n * 4), p: new Float32Array(3), has: new Uint8Array(n), hasP: 0 }; }
// out = out ⊕ S by weight w (slerp per bone S animates; linear for the pelvis); with `low` (a Uint8Array of lower-body bones,
// root included) those bones and the pelvis translation take weight lowW instead (a standing gesture on a seated body)
function ps2rBlend(T3, out, S, w, low, lowW) {
  if (w <= 1e-4) return; w = Math.min(1, w);
  const wl = low ? Math.min(1, Math.max(0, lowW)) : w;
  for (let i = 0; i < S.has.length; i++) if (S.has[i]) { const k = low && low[i] ? wl : w; if (k > 1e-4) T3.Quaternion.slerpFlat(out.q, i * 4, out.q, i * 4, S.q, i * 4, k); }
  if (S.hasP && wl > 1e-4) for (let i = 0; i < 3; i++) out.p[i] += (S.p[i] - out.p[i]) * wl;
}

// ---------------- the character ----------------
function ps2rWants(K, def) {
  const Wd = K.Wd; if (!Wd || !PS2R.ready || !ps2rAvatars().length) return false;
  const ck = typeof s3CastCreatureKind === 'function' ? s3CastCreatureKind(def.kind ?? def.species ?? def.type) : null; if (ck) return false;
  const st = def.style ?? def.bodyStyle ?? def.castStyle;
  if (st != null && s3n(st)) return ps2rIsKey(st);
  if (def.model != null && s3n(def.model)) return true;
  const cfg = typeof s3CastCfg === 'function' ? s3CastCfg(Wd) : {};
  const isExtra = /^x/.test(String(def.look_seed ?? '')) && /^extra/.test(String(def.name ?? ''));
  const cs = isExtra ? (cfg.crowdStyle ?? cfg.style) : cfg.style;
  if (cs != null && s3n(cs)) return ps2rIsKey(cs);
  return !!(Wd.look && Wd.look.ps2r);
}
if (typeof s3Person === 'function') {
  const base46 = s3Person;
  s3Person = function (K, def) {
    if (!ps2rWants(K, def)) {
      if (PS2R.err == null && ps2rSpecWants() && !ps2rAvatars().length && !PS2R.warnedNoAv) { PS2R.warnedNoAv = 1; ps2rNote('no avatar models loaded (asset pack "rocketbox" missing?) — using the procedural cast'); }
      return base46(K, ps2rFallbackDef(K, def));
    }
    try { return ps2rPerson(K, def, base46); } catch (e) { console.error(e); ps2rWarn('ps2real character: ' + (e && e.message || e)); return base46(K, ps2rFallbackDef(K, def)); }
  };
}
// no model available: a ps2real-styled person falls back to the 46h cinematic cast (never an "unknown style" warning)
function ps2rFallbackDef(K, def) {
  const cfg = typeof s3CastCfg === 'function' && K.Wd ? s3CastCfg(K.Wd) : {}, st = def.style ?? def.bodyStyle ?? def.castStyle;
  return (ps2rIsKey(st) || ((st == null || !s3n(st)) && ps2rIsKey(cfg.style))) ? { ...def, style: 'cinematic', castStyle: undefined } : def;
}
function ps2rPerson(K, def, base) {
  const T3 = K.T3, Wd = K.Wd;
  const seed = s3hash('ps2r:' + (def.look_seed ?? def.name ?? '') + ':' + (def.seed || 0));
  const id = ps2rPickAvatar(def, seed), inf = id && ps2rAvatarInfo(T3, id);
  if (!inf) throw new Error('no avatar');
  const R = base(K, { ...def, preset: null, outfit: 'casual', style: 'ps2', hair: 'bald', hat: '', accessory: [], accessories: [], glasses: false, beard: false });
  R.def = def;
  // strip every mesh of the procedural figure (joints, the face state and the held-prop groups stay)
  const J = new Set([R.root, R.body, R.pelvis, ...R.hip, ...R.kn, ...R.an, R.spine, ...R.sh, ...R.el, ...R.hand, R.neck, R.head].filter(Boolean));
  J.forEach(g => [...g.children].forEach(ch => { if (J.has(ch)) return; g.remove(ch); }));
  if (Array.isArray(R.sway)) R.sway.length = 0;
  R.glint = null; R.tie = false; R.watch = false; R.parts = []; R.iphone = null; R.fing = null;
  if (R.face) { R.face.powder = null; R.face.dust = null; R.face.blush = []; }
  // the 46b skeleton takes the model's proportions (seats, framing and the face rule then line up with the real body)
  const B = R.B, hh = Math.max(.2, (inf.height - inf.headY) * 1.25);
  Object.assign(B, { legT: inf.legT, legS: inf.legS, torH: Math.max(.4, inf.neckY - inf.hipY - .06), armU: inf.armU, armL: inf.armL, neck: Math.max(.02, inf.headY - inf.neckY - .02), head: [hh * .7, hh, hh * .85], hunch: 0 });
  R.ankleH = inf.ankle; R.hipY = inf.hipY;
  R.pelvis.position.set(0, R.hipY, 0); R.hip.forEach((g, k) => g.position.set((k ? -1 : 1) * inf.hipX, -.02, 0)); R.kn.forEach(g => g.position.set(0, -B.legT, 0)); R.an.forEach(g => g.position.set(0, -B.legS, 0));
  R.spine.position.set(0, .06, 0); R.sh.forEach((g, k) => g.position.set((k ? -1 : 1) * inf.shX, inf.shY - inf.hipY - .06, 0)); R.shB = R.sh.map(g => g.position.y);
  R.el.forEach(g => g.position.set(0, -B.armU, 0)); R.hand.forEach(g => g.position.set(0, -B.armL, 0));
  R.neck.position.set(0, B.torH + .005, 0); R.head.position.set(0, B.neck + hh / 2, 0);
  const sc = R.sc || 1;
  R.height = inf.height; R.headsTall = inf.height / hh; R.style = 'ps2real';
  // the model
  const holder = new T3.Group(); holder.name = 'ps2r:' + id; R.root.add(holder); holder.scale.setScalar(1 / sc);
  const yawG = new T3.Group(); yawG.rotation.y = inf.yaw; yawG.position.y = inf.footY; holder.add(yawG);
  const model = ps2rClone(PS2R.gltf.get('avatar:' + id).scene); yawG.add(model);
  const bones = [], boneIdx = new Map(), meshes = [];
  model.traverse(o => { if (o.isBone || (o.name === 'Bip01' && !boneIdx.has('Bip01'))) { boneIdx.set(o.name, bones.length); bones.push(o); } if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; o.frustumCulled = false; o.userData.rxChar = 1; if (o.morphTargetDictionary) meshes.push(o); } });
  const rest = ps2rPose(bones.length); bones.forEach((b, i) => { b.quaternion.toArray(rest.q, i * 4); });
  const low = new Uint8Array(bones.length); bones.forEach((b, i) => { if (/^Bip01(_(Pelvis|[LR]_(Thigh|Calf|Foot|Toe\d)))?$/.test(b.name)) low[i] = 1; });
  const bn = n => bones[boneIdx.get(n)] || null;
  const A = { id, info: inf, model, holder, yawG, bones, boneIdx, meshes, rest, clips: new Map(), S: ps2rPose(bones.length), O: ps2rPose(bones.length), Tmp: ps2rPose(bones.length),
    root: bn('Bip01'), pelvis: bn('Bip01_Pelvis'), spine2: bn('Bip01_Spine2'), spine1: bn('Bip01_Spine1'), neck: bn('Bip01_Neck'), head: bn('Bip01_Head'), eyes: [bn('Bip01_LEye'), bn('Bip01_REye')], hands: [bn('Bip01_L_Hand'), bn('Bip01_R_Hand')], jaw: bn('Bip01_MJaw'),
    seed, morph: new Map(), low };
  rest.p.set(A.root ? A.root.position.toArray() : [0, 0, 0]);
  // eye rest: which local axis points where the face looks (character +z) — measured in the bind pose
  model.updateMatrixWorld(true);
  A.headFwd = A.head ? (() => { const q = A.head.getWorldQuaternion(new T3.Quaternion()).invert(); return new T3.Vector3(0, 0, 1).applyQuaternion(R.root.getWorldQuaternion(new T3.Quaternion())).applyQuaternion(q).normalize(); })() : null;
  A.eyeFwd = A.eyes.map(e => { if (!e) return null; const q = e.getWorldQuaternion(new T3.Quaternion()).invert(); const f = new T3.Vector3(0, 0, 1).applyQuaternion(R.root.getWorldQuaternion(new T3.Quaternion())).applyQuaternion(q); return f.normalize(); });
  meshes.forEach(m => { A.morph.set(m, m.morphTargetDictionary); });
  R.ps2r = A; R.cut = { model: id };
  R.gests = ['shift', 'nod', 'shift', 'lookaround'];
  if (Array.isArray(Wd.anims)) Wd.anims.push(t => { if (R.root.visible) ps2rAnimate(Wd, R, t); });
  (Wd._ps2rCast || (Wd._ps2rCast = [])).push(R); (window.__ps2rWorlds || (window.__ps2rWorlds = new Set())).add(Wd);
  return R;
}

// ---------------- per frame ----------------
const PS2R_V = {};
function ps2rTmp(T3) { if (!PS2R_V.a) { PS2R_V.a = new T3.Vector3(); PS2R_V.b = new T3.Vector3(); PS2R_V.c = new T3.Vector3(); PS2R_V.q = new T3.Quaternion(); PS2R_V.q2 = new T3.Quaternion(); PS2R_V.q3 = new T3.Quaternion(); PS2R_V.m = new T3.Matrix4(); } return PS2R_V; }
// rotate a bone by a world-space rotation (keeps its children attached)
function ps2rRotWorld(T3, bone, qw) {
  const V = ps2rTmp(T3); bone.updateWorldMatrix(true, false);
  const pw = bone.parent.getWorldQuaternion(V.q2), bw = bone.getWorldQuaternion(V.q3);
  bw.premultiply(qw); bone.quaternion.copy(pw.invert().multiply(bw)); bone.updateMatrixWorld(true);
}
function ps2rAnimate(Wd, R, t) {
  const T3 = Wd.T3 || window.THREE, A = R.ps2r; if (!A) return;
  const c = R._c || (R._c = Wd.chars.find(x => x.rig === R)); if (!c) return;
  const V = ps2rTmp(T3), O = A.O, S = A.S, sd = A.seed;
  // ---- state (the same envelopes 46d uses) ----
  const ps = s3PosAt(c, t), pst = s3PostAt(c, t);
  let wSit = 0, seat = null;
  if (pst) { const k = pst.d > 0 ? sst((t - pst.t) / pst.d) : 1, prev = c.post[c.post.indexOf(pst) - 1];
    if (pst.kind === 'sit') { wSit = k; seat = pst.seat; if (prev && prev.kind === 'sit') wSit = 1; }
    else if (pst.kind === 'stand' && prev && prev.kind === 'sit' && k < 1) { wSit = 1 - k; seat = prev.seat; } }
  const wWalk = (c.walker && !(c.walkEnd != null && t >= c.walkEnd)) ? 1 : (ps.gait === 'drive' ? 0 : sst((ps.mv || 0) * 1.4));
  const talkL = c.layers.some(l => l.kind === 'talk' && t >= l.t0 && t <= l.t1);
  const sp = typeof s3FaceSpeech === 'function' ? s3FaceSpeech(Wd, c, t, talkL) : { spk: false, pre: 0, post: 0, env: 0 };
  const spk = sp.spk, wSpk = spk ? 1 : Math.max(sp.pre || 0, sp.post || 0), line = sp.line, spU = sp.u, spTr = sp.tr, env = sp.env || 0;
  // ---- body: base idle, talking, seated, gestures, walking ----
  O.q.set(A.rest.q); O.p.set(A.rest.p); O.has.fill(1); O.hasP = 1;
  const idle = ps2rClip(T3, A, 'idle', sd); if (idle) { ps2rSample(T3, idle, t + (sd % 97) * .37, S); ps2rBlend(T3, O, S, 1); }
  const someoneTalks = !spk && typeof s3CastSpeakers === 'function' && (s3CastSpeakers(Wd, t) || []).some(x => x !== c);
  if (someoneTalks && wSit < 1) { const L = ps2rClip(T3, A, 'listen', sd); if (L) { ps2rSample(T3, L, t + (sd % 53) * .21, S); ps2rBlend(T3, O, S, .55 * (1 - wSit)); } }
  if (wSpk > 0 && wSit < 1) {
    const k0 = line ? Math.round(line.a * 10) : 0, tk = ps2rClip(T3, A, 'talk', sd + k0);
    if (tk) { const x = (line ? spU - line.a : t) + ((sd + k0 * 7) % 23) * .41; ps2rSample(T3, tk, x, S); ps2rBlend(T3, O, S, wSpk * (1 - wSit) * .9); }
  }
  if (wSit > 0) {
    const desk = !!(seat && (seat.desk || /desk|table|work|laptop|computer|monitor/.test(s3n(seat.place || ''))));
    const sc = ps2rClip(T3, A, desk ? 'sitdesk' : 'sit', sd); if (sc) { ps2rSample(T3, sc, t + (sd % 41) * .53, S); ps2rBlend(T3, O, S, wSit); }
    // a seated speaker still talks with his hands: the talking clip on the arms, neck and head only (pelvis, legs and spine keep
    // the seat), sentence by sentence like a standing one; a seated listener breathes and shifts (the listening clip, same mask)
    const up = ps2rSeatMask(A);
    if (wSpk > 0 && !desk) {
      const k0 = line ? Math.round(line.a * 10) : 0, tk = ps2rClip(T3, A, 'talk', sd + k0);
      if (tk) { const x = (line ? spU - line.a : t) + ((sd + k0 * 7) % 23) * .41; ps2rSample(T3, tk, x, S); ps2rBlend(T3, O, S, wSpk * wSit * PS2R_SEAT_TALK, up, 0); }
    } else if (someoneTalks && !desk) { const L2 = ps2rClip(T3, A, 'listen', sd); if (L2) { ps2rSample(T3, L2, t + (sd % 53) * .21, S); ps2rBlend(T3, O, S, .35 * wSit, up, 0); } }
  }
  for (const l of c.layers) {
    if (t < l.t0 - .35 || t > l.t1 + .45) continue;
    const key = l.kind === 'talk' ? null : l.kind; if (!key || !PS2R_ST[key]) continue;
    const seatUp = wSit > .5 && !PS2R_SEATED_OK.has(key);   // a standing gesture (shrug, present, point, nod...) on a seated body: arms, neck, head only
    if (seatUp && !PS2R_SEAT_GEST.has(key)) continue;
    const e = S3_ENV(t, l.t0, l.t1, .35, .45) * (key === 'type' ? 1 : (1 - wWalk)); if (e <= 0) continue;
    const g = ps2rClip(T3, A, key, sd + Math.round(l.t0 * 10)); if (!g) continue;
    const loop = l.t1 - l.t0 > g.dur * .9 || key === 'type' || key === 'phone' || key === 'take_call';
    // a standing clip (phone, sip, think...) on a seated body moves the upper body only: the legs keep the seat
    const seatedClip = key === 'type' || /^sit/.test(g.name.slice(2));
    ps2rSample(T3, g, (t - l.t0) + (loop ? (sd % 17) * .3 : 0), S, loop);
    if (seatUp) ps2rBlend(T3, O, S, e * .85, ps2rSeatMask(A), 0);
    else ps2rBlend(T3, O, S, e, wSit > 0 && !seatedClip ? A.low : null, e * (1 - wSit));
  }
  if (wWalk > 0) {
    const wk = ps2rClip(T3, A, 'walk', sd);
    if (wk) { const cyc = wk.pos && wk.pos.cyc > .3 ? wk.pos.cyc : 1.4, x = frac((ps.d || 0) / cyc) * wk.dur; ps2rSample(T3, wk, x, S); ps2rBlend(T3, O, S, wWalk); }
  }
  const typing = wSit > .5 && c.layers.some(l => l.kind === 'type' && t >= l.t0 && t <= l.t1);
  // ---- write the pose ----
  const bones = A.bones;
  for (let i = 0; i < bones.length; i++) bones[i].quaternion.fromArray(O.q, i * 4);
  if (A.root) A.root.position.fromArray(O.p);
  A.holder.position.set(0, 0, 0);
  R.root.updateMatrixWorld(true);
  // seated: put the model's pelvis where the 46b rig's pelvis sits (the seat), by the sit weight
  if (wSit > 0 && A.pelvis) {
    const want = R.pelvis.getWorldPosition(V.a), have = A.pelvis.getWorldPosition(V.b), d = want.sub(have).multiplyScalar(wSit);
    d.y += .04 * wSit;
    const iq = R.root.getWorldQuaternion(V.q).invert(); d.applyQuaternion(iq).multiplyScalar(1 / (R.root.scale.x || 1));
    A.holder.position.copy(d); A.holder.updateMatrixWorld(true);
  }
  if (typing) A.hands.forEach((hb, k) => { if (!hb) return; const a = .1 * Math.max(0, Math.sin(t * TAU * (3.1 + k * .7) + sd % 7 + k * 1.9)); hb.rotateZ(a); });
  // ---- head and eyes: the 46b neck/spine turns (looks, the face-the-lens rule, glances) added on the real neck ----
  const rq = R.root.getWorldQuaternion(V.q), up = V.a.set(0, 1, 0), right = V.b.set(1, 0, 0).applyQuaternion(rq);
  const ny = R.neck.rotation.y, nx = R.neck.rotation.x, sy = R.spine.rotation.y;
  const turn = (bone, yaw, pitch) => { if (!bone || (Math.abs(yaw) < 1e-4 && Math.abs(pitch) < 1e-4)) return; const q = new T3.Quaternion().setFromAxisAngle(up, yaw).multiply(new T3.Quaternion().setFromAxisAngle(right, pitch)); ps2rRotWorld(T3, bone, q); };
  turn(A.spine2, sy * .8, 0); turn(A.neck, ny * .45, nx * .4); turn(A.head, ny * .55, nx * .6);
  const cam = (typeof S3 === 'object' && S3.curCam) || (typeof S3F !== 'undefined' && S3F.cam) || window.__s3cam;   // (the lens being rendered now)
  const fs = R.face && R.face.fs;
  // the ps2out (maxim) talk-to-camera format: the seated narrator holds the lens for the whole line, head as well as eyes
  // (the sit and talk clips carry the head down and to the side); off in every other look
  const lensHold = !!(cam && Wd.look && Wd.look.ps2out && wSit > .5 && c === Wd.hero && A.head && A.headFwd);
  if (lensHold) {
    const hw = A.head.getWorldPosition(V.c), cur = A.headFwd.clone().applyQuaternion(A.head.getWorldQuaternion(V.q3)).normalize(), dir = cam.position.clone().sub(hw).normalize();
    const ang = cur.angleTo(dir), lim = 38 * D2R, q = new T3.Quaternion().setFromUnitVectors(cur, dir);
    q.slerp(new T3.Quaternion(), ang > lim ? 1 - lim / ang * .85 : .15);
    ps2rRotWorld(T3, A.head, q);
  }
  if (cam && A.eyes[0]) {
    const toCam = spk || lensHold || (c._look && c._look.lk && c._look.lk.camera);
    A.eyes.forEach((e, i) => {
      if (!e || !A.eyeFwd[i]) return;
      const ew = e.getWorldPosition(V.c), cur = A.eyeFwd[i].clone().applyQuaternion(e.getWorldQuaternion(V.q3)).normalize();
      let dir;
      if (toCam) dir = cam.position.clone().sub(ew).normalize();
      else { dir = cur.clone(); if (fs) { dir.applyAxisAngle(up, (fs.gx || 0) * .35); dir.applyAxisAngle(right, -(fs.gy || 0) * .25); } }
      const ang = cur.angleTo(dir), lim = 24 * D2R, q = new T3.Quaternion().setFromUnitVectors(cur, dir);
      if (ang > lim) q.slerp(new T3.Quaternion(), 1 - lim / ang);
      ps2rRotWorld(T3, e, q);
    });
  }
  // ---- face: visemes from the speech track, expression and blinks from the 46g face state ----
  ps2rFace(A, fs, spk, spTr, spU, env, t, sd);
  // ---- held props follow the real hands ----
  // typing at a ps2 workstation: the desk already has the keyboard, so a held laptop is hidden there (kept anywhere else)
  const kbd = typing && !!(seat && seat.kbd);
  R.hand.forEach(h => { if (h) h.visible = !kbd; });
  if (typeof s3CutPropScale === 'function') s3CutPropScale(R);   // hand props at real size (modelled for the chunky cast)
  A.hands.forEach((hb, k) => { const h = R.hand[k === 0 ? 0 : 1]; if (!hb || !h || !h.children.length) return; const p = hb.getWorldPosition(V.c); h.parent.updateWorldMatrix(true, false); h.position.copy(h.parent.worldToLocal(p)); });
}
const PS2R_VIS = { X: 'AA_VI_00_Sil', M: 'AA_VI_01_PP', F: 'AA_VI_02_FF', L: 'AA_VI_03_TH', S: 'AA_VI_07_SS', C: 'AA_VI_06_CH', A: 'AA_VI_10_aa', E: 'AA_VI_11_E', O: 'AA_VI_13_O', U: 'AA_VI_14_U' };
const PS2R_VW = {};
function ps2rFace(A, fs, spk, tr, u, env, t, sd) {
  for (const k in PS2R_VW) PS2R_VW[k] = 0;
  const set = (n, v) => { PS2R_VW[n] = Math.max(PS2R_VW[n] || 0, clamp(v)); };
  if (spk && tr && typeof s3FaceVisAt === 'function') {
    let ws = 0; const acc = {};
    for (let j = -3; j <= 3; j++) { const code = s3FaceVisAt(tr, u + j * .07 / 3), w = (4 - Math.abs(j)) * (code === 'M' ? 2.4 : code === 'F' ? 1.5 : 1); acc[code] = (acc[code] || 0) + w; ws += w; }
    const op = env > 0 ? clamp(.35 + .9 * env) : .25;
    for (const code in acc) { const n = PS2R_VIS[code]; if (!n || code === 'X') continue; set(n, acc[code] / ws * (code === 'M' || code === 'F' ? 1 : op) * 1.15); }
    set('AK_25_JawOpen', env * .22);
  }
  if (fs) {
    const lid = clamp(fs.lid || 0); set('AK_09_EyeBlinkLeft', lid * .98); set('AK_10_EyeBlinkRight', lid * .98);
    if ((fs.es || 1) > 1.08) { set('AK_21_EyeWideLeft', (fs.es - 1) * 3); set('AK_22_EyeWideRight', (fs.es - 1) * 3); }
    const bl = (fs.bl || 0) / 30, by = (fs.by || 0) * 25;
    if (bl > 0) set('AK_03_BrowInnerUp', bl); else { set('AK_01_BrowDownLeft', -bl); set('AK_02_BrowDownRight', -bl); }
    if (by > 0) { set('AK_04_BrowOuterUpLeft', by + (fs.ba || 0) * 8); set('AK_05_BrowOuterUpRight', by); }
    const M = fs.M || {}; const sm = (M.smile || 0) * (spk ? .6 : 1);
    if (sm > 0) { set('AK_44_MouthSmileLeft', sm * (1 + (M.asym || 0) * .6) * .7); set('AK_45_MouthSmileRight', sm * (1 - (M.asym || 0) * .6) * .7); }
    else if (sm < 0) { set('AK_30_MouthFrownLeft', -sm * .8); set('AK_31_MouthFrownRight', -sm * .8); }
    if (!spk && (M.open || 0) > .05) set('AK_25_JawOpen', M.open * .5);
  }
  A.meshes.forEach(m => { const D = A.morph.get(m), inf = m.morphTargetInfluences; if (!D || !inf) return; inf.fill(0); for (const k in PS2R_VW) { const i = D[k]; if (i != null) inf[i] = PS2R_VW[k]; } });
}

// read-only view for tests / QA
if (typeof window !== 'undefined') window.__ps2r = {
  get ready() { return PS2R.ready; }, get err() { return PS2R.err; }, get missing() { return PS2R.missing.slice(); },
  gltf: k => PS2R.gltf.get(String(k)), avatars: () => ps2rAvatars(), clips: () => [...PS2R.gltf.keys()].filter(k => k.startsWith('anim:')).map(k => k.slice(5)),
  chars: () => [].concat(...[...(window.__ps2rWorlds || [])].map(W => (W._ps2rCast || []).map(R => ({ name: R.def && R.def.name, model: R.ps2r.id, height: +R.height.toFixed(3), visible: !!R.root.visible })))),
};
