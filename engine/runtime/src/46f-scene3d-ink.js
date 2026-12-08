// ---------- scene3d "ink": 2D ink-outlined cast on camera-facing cards in a painted 3D world ----------
// look "ink" (painted surfaces + world ink + lens blur on close/medium shots + bloom + grade; "ink-sharp" = no lens blur), castStyle "ink" (default in an ink world), cameraStyle "glide".
// Style study: github.com/mromidev/claude-animated-shorts (MIT). No code, art or assets are copied: this is our own implementation of the
// look and its measured craft rules (see docs/THIRD_PARTY.md). Every name here starts with s3Ink / S3_INK.
//
// Cast: an ink character keeps the full jointed rig of 46b (built hidden, re-proportioned to ~3.5 heads tall), so every verb, gait, gesture,
// look-at, prop and face change of 46b/46d drives it unchanged. Each frame its joints are projected along the camera rays onto a card through
// its feet (so the drawing lands exactly where the 3D joints are) and redrawn with Canvas2D pen routines: pebble heads, noodle limbs, round
// hands, plum ink with a two-tone painted crescent away from the key light, blinks on a 0.5–2.3 s schedule (4 frames), a contact shadow.
// Look: Canvas2D brush textures (seams painted in as dark tints), cool two-tone toon shade, a painted sky, world-only ink from the depth
// buffer (relative 2nd difference of 1/z: silhouettes, depth jumps and convex creases; no lines on wall/floor joins), cards composited after
// the ink (they keep their own plum line), then lens blur focused on the subject's eyes (wides stay sharp), gentle bloom, grade. No grain.
// Camera "glide": hard cuts on big jumps, otherwise smootherstep glides of 18–40 frames centred on the cut, every hold creeps in
// (0.15–0.35 %/frame, 0.6 %/frame on punch words), 4–5° rolls on some shots, impact kicks that flip sign each frame and decay over 7 frames.
// Everything is a pure function of the page time (seeded hashes only).

const S3_INK = { layer: 3, ink: '#2a1a2c', world: '#0b0a0c' };

// ---------- registry: the look preset (46e reads these tables) ----------
if (typeof S3_LOOK_PRESETS === 'object') {
  // lens blur (dof) is on by default: measured +13–38 % (median ~+27 %) per blurred frame at 1080x1920, under the 40 % budget, and it
  // only runs on close/medium shots. "ink-sharp" (or {"base":"ink","dof":0}) turns it off.
  S3_LOOK_PRESETS.ink = { family: 'ink', pixel: 1, shadow: 2048, blob: 0, sat: 1.1, fog: 1.3, dof: 1, bloom: .3, ink: 1, grade: [1.02, 1, .97], tex: .55, contrast: .12 };
  S3_LOOK_PRESETS.inksharp = { ...S3_LOOK_PRESETS.ink, dof: 0 };
  Object.assign(S3_LOOK_ALIAS, { inksharp: 'inksharp', inknodof: 'inksharp', inkflat: 'inksharp', inklens: 'ink', inkdof: 'ink', ink: 'ink', inkworld: 'ink', painted: 'ink', storybook: 'ink', cartoon3d: 'ink', inkstory: 'ink', cartoonshort: 'ink', inkshort: 'ink' });
  Object.assign(S3_LOOK_NUM, { dof: [0, 2], bloom: [0, 2], ink: [0, 3], contrast: [0, .5] });
  S3_LOOK_POST.push('dof', 'bloom', 'ink', 'contrast');
}

// ---------- small helpers ----------
const s3InkRGB = c => { try { return cssRGB(c); } catch (e) { return [.5, .5, .5]; } };
const s3InkHexOf = a => '#' + a.map(v => Math.round(clamp(v) * 255).toString(16).padStart(2, '0')).join('');
const s3InkMul = (c, m) => { const x = s3InkRGB(c); return s3InkHexOf([x[0] * m[0], x[1] * m[1], x[2] * m[2]]); };
const s3InkShadeOf = c => s3InkMul(c, [.8, .79, .92]);   // painted crescent: darker, cooler (never brown)
const s3InkSmoother = u => { u = clamp(u); return u * u * u * (u * (u * 6 - 15) + 10); };
const s3InkH01 = (a, b) => { let x = Math.imul((a ^ Math.imul((b | 0) + 0x27d4eb2f, 0x9E3779B1)) >>> 0, 0x85EBCA6B); x ^= x >>> 13; x = Math.imul(x, 0xC2B2AE35); x ^= x >>> 16; return (x >>> 0) / 4294967296; };

// ---------- cue lead: visual reactions land 2 frames before their word in ink worlds ("lead": frames, 0–3, on the visual) ----------
if (typeof s3Cue === 'function') {
  const base = s3Cue;
  s3Cue = function (s, cue) {
    const r = base(s, cue);
    if (r == null || typeof cue !== 'string') return r;
    const n = s3InkLead(s); return n > 0 ? Math.max(0, r - n / FPS) : r;
  };
}
function s3InkLead(s) {
  if (s.__inkLead != null) return s.__inkLead;
  const sc = (s.s3chain && s.s3chain.scenes) || [s], v = (s.spec && s.spec.visual) || {};
  let n = 0;
  if (v.lead != null) n = clamp(s3num(v.lead, 0), 0, 3);
  else { const lk = sc.map(x => x.spec && x.spec.visual && x.spec.visual.look).find(x => x != null) ?? SPEC.look; n = typeof s3LookResolve === 'function' && s3LookResolve(lk).family === 'ink' ? 2 : 0; }
  return (s.__inkLead = n);
}

// ---------- cast: "ink" characters (the 46b rig, hidden, plus a drawn card) ----------
const S3_INK_SKIN = ['#fde3cc', '#f6cfae', '#e8b48c', '#c98e66', '#9c6744', '#74492f'];
const S3_INK_CLOTH = ['#e2533f', '#2f7fc1', '#f2b33a', '#3e9a6a', '#8a5cc2', '#ee7c4a', '#2c5f7a', '#d94a7a', '#6aa84f', '#f4e3c3', '#33415c', '#c2464e'];
const S3_INK_HATS = ['cap', 'beanie', 'tophat', 'hardhat', 'chef', 'crown', 'party', 'beret', 'fedora', 'cowboy', 'bucket', 'helmet', 'wizard', 'peaked', 'flatcap', 'snapback', 'visor', 'headband'];
function s3InkWants(K, def) {
  const Wd = K.Wd; if (!Wd) return false;
  const ck = typeof s3CastCreatureKind === 'function' ? s3CastCreatureKind(def.kind ?? def.species ?? def.type) : null; if (ck) return false;
  const cfg = typeof s3CastCfg === 'function' ? s3CastCfg(Wd) : {};
  const isExtra = /^x/.test(String(def.look_seed ?? '')) && /^extra/.test(String(def.name ?? ''));
  const st = def.style ?? def.bodyStyle ?? def.body_style ?? (isExtra ? (cfg.crowdStyle ?? cfg.style) : cfg.style);
  if (st != null && s3n(st)) return /^(ink|inkcast|2d|flat|card|cards|paper|cartoon2d|drawn)$/.test(s3n(st));
  return !!(Wd.look && Wd.look.family === 'ink');
}
if (typeof s3Person === 'function') {
  const base = s3Person;
  s3Person = function (K, def) { return s3InkWants(K, def) ? s3InkPerson(K, def, base) : base(K, def); };
}
function s3InkPerson(K, def, base) {
  const d2 = { ...def, style: 'chunky' };
  const R = base(K, d2), D = R.def || d2, pal = K.pal, Wd = K.Wd;
  // hide every mesh of the rig (held props added later stay visible: they are real 3D props in the hands)
  R.root.traverse(o => { if (o.isMesh) o.visible = false; });
  if (R.face && R.face.mg && R.face.mg.parent) R.face.mg.parent.visible = false;
  R.glint = null;
  // looks
  const r = rng(s3hash('ink:' + (D.look_seed ?? D.name ?? '') + ':' + (D.seed || 0)));
  const pick = a => Array.isArray(a) ? a[Math.floor(r() * a.length) % a.length] : a;
  const ok = typeof s3CastOutfitKey === 'function' ? s3CastOutfitKey(D.outfit || D.wear || D.clothes) : null;
  const O = (ok && S3_CAST_OUTFIT[ok]) || {};
  const bk = s3n(D.body || D.build || D.shape), role = s3n(D.role);
  const kid = bk === 'kid' || bk === 'child' || bk === 'small' || role === 'kid' || role === 'child';
  const wide = /round|boss|chubby|fat|plump|heavy|portly/.test(bk) ? 1.28 : /slim|lanky|thin|skinny|gangly/.test(bk) ? .84 : 1;
  const shK = /broad|jacked|buff|strong|muscular|swole|ripped/.test(bk) ? 1.3 : 1;
  const skin = typeof D.skin === 'number' ? S3_INK_SKIN[clamp(D.skin | 0, 0, 5)] : s3color(D.skin, pal, pick(S3_INK_SKIN));
  const top = s3color(D.top ?? D.shirt ?? D.color ?? D.colour, pal, O.top ? pick(O.top) : pick(S3_INK_CLOTH));
  const bottom = s3color(D.bottom ?? D.pants ?? D.trousers, pal, O.bottom === 'top' ? top : O.bottom ? pick(O.bottom) : pick(['#36435e', '#4a3c34', '#2c3240', '#5574a6', '#6f5a43', '#3d5a4a']));
  const shoes = s3color(D.shoes, pal, O.shoes ? pick(O.shoes) : pick(['#2a2230', '#5d3c2a', '#f1ede4', '#8a2f2f', '#2f4b63']));
  const elder = /elder|old|grand/.test(bk + role + s3n(D.name));
  const hairC = s3color(D.hairColor ?? D.hair_color, pal, elder ? pick(['#cfcfd6', '#a9a9b3', '#eeeae2']) : pick(['#2e2420', '#4a3226', '#7a4f2e', '#a8693a', '#d9b27a', '#3a3a44', '#b8503c', '#1d1a22']));
  let hair = s3n(D.hair || (elder ? pick(['bun', 'short', 'bald']) : pick(['short', 'short', 'bob', 'bun', 'spiky', 'curly', 'long', 'ponytail', 'bald', 'afro', 'slick'])));
  hair = { slicked: 'slick', slickback: 'slick', combover: 'slick', crew: 'buzz', crewcut: 'buzz', fade: 'buzz', buzzcut: 'buzz', shaved: 'bald', none: 'bald', quiff: 'pompadour', topknot: 'manbun', ponytails: 'ponytail', pigtail: 'ponytail' }[hair] || hair;
  if (!['short', 'buzz', 'bob', 'long', 'bun', 'ponytail', 'spiky', 'curly', 'afro', 'bald', 'slick', 'pompadour', 'mohawk', 'manbun'].includes(hair)) hair = 'short';
  let hat = s3n(D.hat || O.hat || ''); if (hat && !S3_INK_HATS.includes(hat)) hat = /cap|snap|base/.test(hat) ? 'cap' : /hard|construct/.test(hat) ? 'hardhat' : /top/.test(hat) ? 'tophat' : 'cap';
  const hatC = s3color(D.hatColor ?? D.hat_color, pal, hat === 'tophat' || hat === 'fedora' ? pick(['#2e2a36', '#4a3a2e', '#2b2f3a']) : hat === 'hardhat' ? '#f2c230' : hat === 'chef' ? '#fbfaf6' : hat === 'crown' ? '#f2c230' : pick(['#e2533f', '#2f7fc1', '#f2b33a', '#3e9a6a', '#8a5cc2']));
  const acc = new Set(asArr(D.accessory ?? D.accessories ?? D.extras).map(s3n));
  if (D.glasses) acc.add('glasses'); if (D.beard) acc.add('beard');
  if (O.tie) acc.add('tie'); if (O.apron) acc.add('apron');
  const sleeves = D.sleeves || O.sleeves || (r() < .45 ? 'short' : 'long');
  R.ink = { skin, top, bottom, shoes, hairC, hair, hat, hatC, acc, sleeves, shorts: !!(D.shorts || O.shorts), dress: !!O.dress, coat: !!O.coat, shirt: O.shirt ? pick(O.shirt) : null,
    lapels: !!O.lapels, kid, wide, shK, headK: kid ? 1.14 : 1, tieC: s3color(D.tie, pal, pick(['#c2464e', '#2f7fc1', '#3e9a6a', '#33415c'])), seed: s3hash('blink:' + (D.name ?? D.look_seed ?? '')), card: null };
  // re-proportion the skeleton to ~3.5 heads (head 0.5, torso 0.5, legs 0.73): the director reads these fields (gait cycle, carry height, hats)
  const B = R.B;
  Object.assign(B, { legT: .35, legS: .33, torH: .5, torTop: .36 * wide * shK, torBot: .32 * wide, torD: .24 * wide, neck: .04, head: [.5, .5, .42], armU: .29, armL: .27, pelW: .3 * wide, legW: .1 });
  R.ankleH = .05; R.hipY = B.legT + B.legS + R.ankleH;
  R.pelvis.position.set(0, R.hipY, 0);
  R.hip.forEach((g, k) => g.position.set((k ? -1 : 1) * .085 * wide, 0, 0)); R.kn.forEach(g => g.position.set(0, -B.legT, 0)); R.an.forEach(g => g.position.set(0, -B.legS, 0));
  R.spine.position.set(0, .06, 0);
  R.sh.forEach((g, k) => g.position.set((k ? -1 : 1) * (B.torTop / 2 - .015), B.torH - .05, 0)); R.shB = R.sh.map(g => g.position.y);
  R.el.forEach(g => g.position.set(0, -B.armU, 0)); R.hand.forEach(g => g.position.set(0, -B.armL, 0));
  R.neck.position.set(0, B.torH, 0); R.head.position.set(0, B.neck + B.head[1] / 2, 0);
  R.height = (R.hipY + .06 + B.torH + B.neck + B.head[1]) * R.sc;
  R.style = 'ink';
  Wd.inkChars = (Wd.inkChars || 0) + 1;
  return R;
}

// ---------- per frame: pose the card from the rig ----------
const S3_INK_V = {};
function s3InkVecs(T3) { if (!S3_INK_V.a) for (const k of ['a', 'b', 'c', 'n', 'rt', 'up', 'cf', 'tmp', 'p']) S3_INK_V[k] = new T3.Vector3(); return S3_INK_V; }
function s3InkCards(T3, Wd, cam, inkLook) {
  const V = s3InkVecs(T3), t = S3.inkT ?? S3.lookT ?? 0;
  // card tint = how lit the world is (key + sky), so the cards sit in the scene light (no emissive look)
  let tint = Wd.__inkTint || (Wd.__inkTint = new T3.Color(1, 1, 1));
  if (Wd.hemi && Wd.key) {
    const hc = Wd.hemi.color, kc = Wd.key.color, hi = Wd.hemi.intensity, ki = Wd.key.intensity;
    tint.setRGB(hc.r * hi * .55 + kc.r * ki * .3, hc.g * hi * .55 + kc.g * ki * .3, hc.b * hi * .55 + kc.b * ki * .3).multiplyScalar(1 / 1.37);
    tint.r = clamp(tint.r, .25, 1.06); tint.g = clamp(tint.g, .25, 1.06); tint.b = clamp(tint.b, .25, 1.1);
  }
  cam.updateMatrixWorld(); V.cf.set(0, 0, -1).transformDirection(cam.matrixWorld);
  const th = Math.tan(cam.fov * D2R / 2), Hpx = S3.renderer && S3.renderer.domElement ? S3.renderer.domElement.height : H;
  for (const c of Wd.chars) if (c.rig && c.rig.ink) {
    try { s3InkCard(T3, Wd, c, cam, V, t, tint, th, Hpx, inkLook); }
    catch (e) { if (!c.rig.ink.err) { c.rig.ink.err = 1; s3warn('ink card ' + c.name + ': ' + (e && e.message || e)); console.error(e); } }
  }
}
const S3_INK_SIZES = [64, 96, 128, 192, 256, 384, 512, 768, 1024];
function s3InkCard(T3, Wd, c, cam, V, t, tint, th, Hpx, inkLook) {
  const R = c.rig, I = R.ink;
  if (!I.card) {
    const cv = document.createElement('canvas'); cv.width = cv.height = 64;
    const mat = new T3.MeshBasicMaterial({ color: new T3.Color(1, 1, 1), transparent: true, alphaTest: .02, depthWrite: true, side: T3.DoubleSide });
    mat.userData.inkCard = 1; mat.userData.rx = 1;
    const m = new T3.Mesh(s3InkUnitPlane(T3), mat); m.matrixAutoUpdate = false; m.userData.rxSkip = 1; m.castShadow = m.receiveShadow = false; m.frustumCulled = false;
    Wd.scene.add(m);
    const sh = new T3.Mesh(s3InkShadowGeo(T3), s3InkShadowMat(T3)); sh.userData.rxSkip = 1; sh.renderOrder = 1; sh.castShadow = sh.receiveShadow = false; Wd.scene.add(sh);
    I.card = m; I.cv = cv; I.g = cv.getContext('2d'); I.tex = null; I.shadow = sh;
  }
  const root = R.root, card = I.card;
  const vis = root.visible && root.parent === Wd.scene && root.scale.x > .02;
  card.visible = vis; I.shadow.visible = vis;
  card.layers.set(inkLook ? S3_INK.layer : 0);
  if (!vis) return;
  root.updateMatrixWorld(true);
  const C = cam.position, Op = root.position, sc = R.sc * root.scale.x;
  // contact shadow: tight dark ellipse under the feet, fading when airborne
  const gy = Wd.groundY ? s3num(Wd.groundY(Op.x, Op.z), 0) : 0, air = clamp(1 - (Op.y - gy) / 1.2);
  I.shadow.position.set(Op.x, gy + .025, Op.z); I.shadow.scale.set(.78 * sc * (.6 + .4 * air), 1, .5 * sc * (.6 + .4 * air)); I.shadow.rotation.y = Math.atan2(C.x - Op.x, C.z - Op.z);
  I.shadow.material.opacity = .3 * air;
  // card basis: half-way between upright and facing the camera, through the feet
  const hgt = R.height * root.scale.x;
  V.n.set(C.x - Op.x, 0, C.z - Op.z); const nh = V.n.length();
  if (nh < 1e-4) V.n.set(-V.cf.x, 0, -V.cf.z); V.n.normalize();
  V.a.set(C.x - Op.x, C.y - Op.y - hgt * .5, C.z - Op.z).normalize();
  V.n.add(V.a).normalize();
  V.rt.set(V.n.z, 0, -V.n.x).normalize(); V.up.crossVectors(V.n, V.rt).normalize();
  const dC = (Op.x - C.x) * V.n.x + (Op.y - C.y) * V.n.y + (Op.z - C.z) * V.n.z;
  // depth along the view axis -> screen pixels per metre at the character
  V.tmp.set(Op.x, Op.y + hgt * .6, Op.z).sub(C); const depth = V.tmp.dot(V.cf);
  if (depth < .15) { card.visible = false; return; }
  V.tmp.set(Op.x, Op.y + hgt * .5, Op.z).project(cam);
  if (Math.abs(V.tmp.x) > 1.6 || Math.abs(V.tmp.y) > 1.6) { card.visible = false; return; }
  const ppmS = Hpx / (2 * th * depth);
  // project a world point along the camera ray onto the card: [u, v, depth toward the lens, ray scale]
  const P = (p, out) => {
    const dx = p.x - C.x, dy = p.y - C.y, dz = p.z - C.z, den = dx * V.n.x + dy * V.n.y + dz * V.n.z;
    const s = Math.abs(den) > 1e-6 ? dC / den : 1, X = C.x + dx * s - Op.x, Y = C.y + dy * s - Op.y, Z = C.z + dz * s - Op.z;
    out[0] = X * V.rt.x + Y * V.rt.y + Z * V.rt.z; out[1] = X * V.up.x + Y * V.up.y + Z * V.up.z;
    out[2] = (p.x - Op.x) * V.n.x + (p.y - Op.y) * V.n.y + (p.z - Op.z) * V.n.z; out[3] = s; return out;
  };
  const J = I.J || (I.J = {}), wp = (g, x, y, z, key) => { V.p.set(x, y, z); g.localToWorld(V.p); return P(V.p, J[key] || (J[key] = [0, 0, 0, 1])); };
  wp(R.pelvis, 0, 0, 0, 'pel'); wp(R.spine, 0, 0, 0, 'sp'); wp(R.neck, 0, 0, 0, 'nk');
  const hh = R.B.head[1];
  wp(R.head, 0, 0, 0, 'hd'); wp(R.head, 0, hh / 2, 0, 'cr'); wp(R.head, 0, 0, .3, 'fw'); wp(R.head, .3, 0, 0, 'hr');
  wp(R.spine, .3, 0, 0, 'sr');
  for (let k = 0; k < 2; k++) {
    wp(R.hip[k], 0, 0, 0, 'hp' + k); wp(R.kn[k], 0, 0, 0, 'kn' + k); wp(R.an[k], 0, 0, 0, 'an' + k);
    wp(R.an[k], 0, -.035, .14, 'to' + k); wp(R.an[k], 0, -.035, -.05, 'he' + k);
    wp(R.sh[k], 0, 0, 0, 'sh' + k); wp(R.el[k], 0, 0, 0, 'el' + k); wp(R.hand[k], 0, 0, 0, 'ha' + k);
  }
  // head orientation on screen: toward the lens (fc), sideways (sn), roll
  V.p.set(0, 0, 1).transformDirection(R.head.matrixWorld); const fc = V.p.dot(V.n), sn = V.p.dot(V.rt);
  V.p.set(1, 0, 0).transformDirection(R.spine.matrixWorld); const wf = Math.abs(V.p.dot(V.rt));
  // the face
  const F = R.face, eyes = F.eyes[0];
  let lid = eyes ? clamp(1 - eyes.scale.y / Math.max(.01, eyes.scale.x)) : 0;
  const bp = 1.4, ph = (I.seed % 997) / 997 * bp, tt = t + ph, si = Math.floor(tt / bp), off = s3InkH01(I.seed, si) * .9, bu = tt - si * bp - off;
  if (bu >= 0 && bu < 4 / FPS) lid = Math.max(lid, Math.sin(Math.PI * (bu * FPS + .5) / 4));
  let mouth = 'smile'; for (const k in F.mouths) if (F.mouths[k].visible) { mouth = k; break; }
  const face = { lid, eyeS: eyes ? eyes.scale.x : 1, closed: !!(F.caret && F.caret[0] && F.caret[0].visible), whites: !!(F.scl && F.scl[0] && F.scl[0].visible),
    pup: F.pup && F.pup[0] && F.eW ? F.pup[0].scale.x / F.eW : 1, gaze: F.pup && F.pup[0] ? F.pup[0].position.x : 0,
    bl: F.brow && F.brow[0] ? -F.brow[0].rotation.z / D2R : 0, by: F.brow && F.brow[0] ? F.brow[0].position.y - .15 : 0,
    mouth, open: F.mouths.open ? F.mouths.open.scale.y / .09 : 1, tears: !!(F.tears && F.tears[0].visible), sweat: !!(F.sweat && F.sweat.visible),
    vein: !!(F.vein && F.vein.visible), flush: !!(F.flush && F.flush[0].visible), phone: !!(R.iphone && R.iphone.visible) };
  const fs = F.fs;   // F-FACE: speech-driven state from 46g (lids/blinks, gaze, brows, viseme mouth)
  if (fs) Object.assign(face, { lid: fs.lid, eyeS: fs.es, closed: fs.closed, whites: fs.wh, pup: fs.pup || .5, gaze: clamp((fs.gx + fs.gxL) * .045, -.06, .06), bl: fs.bl, by: fs.by + fs.browUp, M: fs.M });
  // light side on screen (+1 = from the right)
  const kd = Wd.keyDir, lx = kd ? Math.sign(kd.x * V.rt.x + kd.z * V.rt.z) || 1 : 1;
  // bounds (metres on the card) with room for the head, hair and hats
  const hs = J.hd[3], hR = .25 * sc * I.headK * hs;
  let u0 = 1e9, u1 = -1e9, v0 = 1e9, v1 = -1e9;
  for (const k in J) { const q = J[k]; u0 = Math.min(u0, q[0]); u1 = Math.max(u1, q[0]); v0 = Math.min(v0, q[1]); v1 = Math.max(v1, q[1]); }
  const m = .14 * sc * hs; u0 = Math.min(u0 - m, J.hd[0] - hR * 2.2); u1 = Math.max(u1 + m, J.hd[0] + hR * 2.2); v0 -= m; v1 = Math.max(v1 + m, J.hd[1] + hR * 2.6);
  const bw = u1 - u0, bh = v1 - v0;
  let ppm = ppmS; if (Math.max(bw, bh) * ppm > 1024) ppm = 1024 / Math.max(bw, bh);
  const need = x => S3_INK_SIZES.find(s => s >= x) || 1024;
  const cw = need(bw * ppm), ch = need(bh * ppm);
  if (I.cv.width !== cw || I.cv.height !== ch || !I.tex) {
    I.cv.width = cw; I.cv.height = ch;
    if (I.tex) I.tex.dispose();
    I.tex = new T3.CanvasTexture(I.cv); I.tex.colorSpace = T3.SRGBColorSpace; I.tex.anisotropy = 2;
    card.material.map = I.tex; card.material.needsUpdate = true;
  }
  const wm = cw / ppm, hm = ch / ppm, uc = (u0 + u1) / 2;
  const ua = uc - wm / 2, va = v0;   // card's bottom-left on the card plane
  const g = I.g;
  g.setTransform(1, 0, 0, 1, 0, 0); g.clearRect(0, 0, cw, ch);
  g.setTransform(ppm, 0, 0, -ppm, -ua * ppm, (va + hm) * ppm);
  const Sx = Math.min(W, H) / 1080, ow = clamp(.02 * sc * ppmS, 1.6 * Sx, 8 * Sx) / ppmS;
  s3InkDraw(g, I, J, { sc, hs, fc, sn, wf, lx, ow, face, t, B: R.B });
  I.tex.needsUpdate = true;
  // place the card
  const M = card.matrix, cx = ua + wm / 2, cy = va + hm / 2;
  M.makeBasis(V.rt, V.up, V.n); M.scale(V.a.set(wm, hm, 1));
  M.setPosition(Op.x + V.rt.x * cx + V.up.x * cy, Op.y + V.rt.y * cx + V.up.y * cy, Op.z + V.rt.z * cx + V.up.z * cy);
  card.matrixWorld.copy(M); card.matrixWorldNeedsUpdate = false;
  card.material.color.copy(tint);
}
function s3InkUnitPlane(T3) { return S3.geos.get('inkPlane') || (S3.geos.set('inkPlane', new T3.PlaneGeometry(1, 1)), S3.geos.get('inkPlane')); }
function s3InkShadowGeo(T3) { let g = S3.geos.get('inkShadow'); if (!g) { g = new T3.PlaneGeometry(1, 1); g.rotateX(-Math.PI / 2); S3.geos.set('inkShadow', g); } return g; }
function s3InkShadowMat(T3) {
  const cv = document.createElement('canvas'); cv.width = cv.height = 64; const g = cv.getContext('2d');
  // a soft-edged flat disc (contact shadow), not a background gradient
  for (let i = 0; i < 6; i++) { g.beginPath(); g.ellipse(32, 32, 30 - i * 3, 30 - i * 3, 0, 0, TAU); g.fillStyle = `rgba(0,0,0,${.18 + i * .14})`; g.fill(); }
  const tex = new T3.CanvasTexture(cv);
  const m = new T3.MeshBasicMaterial({ color: new T3.Color('#1c1430'), map: tex, transparent: true, depthWrite: false, opacity: .3, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 });
  m.userData.rx = 1; m.userData.inkCard = 1; return m;
}

// ---------- the pen: draws one character on its card (metres, y up) ----------
function s3InkPath(g, pts, close) { g.beginPath(); pts.forEach((p, i) => i ? g.lineTo(p[0], p[1]) : g.moveTo(p[0], p[1])); if (close) g.closePath(); }
function s3InkLimb(g, pts, w, cols, ow) {
  g.lineCap = 'round'; g.lineJoin = 'round';
  s3InkPath(g, pts, false); g.strokeStyle = S3_INK.ink; g.lineWidth = w + 2 * ow; g.stroke();
  for (let i = 0; i < pts.length - 1; i++) { g.beginPath(); g.moveTo(pts[i][0], pts[i][1]); g.lineTo(pts[i + 1][0], pts[i + 1][1]); g.strokeStyle = cols[Math.min(i, cols.length - 1)]; g.lineWidth = w; g.stroke(); }
}
function s3InkDot(g, x, y, r, fill, ow) { g.beginPath(); g.arc(x, y, r, 0, TAU); g.fillStyle = fill; g.fill(); if (ow) { g.lineWidth = ow; g.strokeStyle = S3_INK.ink; g.stroke(); } }
// a two-tone painted fill: shade colour everywhere, base colour on the shape shifted toward the light, then the ink ring
function s3InkTwoTone(g, path, base, dx, ow) {
  path(); g.fillStyle = s3InkShadeOf(base); g.fill();
  g.save(); path(); g.clip(); g.translate(dx, 0); path(); g.fillStyle = base; g.fill(); g.restore();
  if (ow) { path(); g.lineWidth = ow; g.lineJoin = 'round'; g.strokeStyle = S3_INK.ink; g.stroke(); }
}
// rounded polygon (corners cut with arcs)
function s3InkRound(g, pts, r) {
  const n = pts.length; g.beginPath();
  const mid = (a, b) => [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2], m0 = mid(pts[n - 1], pts[0]);
  g.moveTo(m0[0], m0[1]);
  for (let i = 0; i < n; i++) { const p = pts[i], q = pts[(i + 1) % n]; g.arcTo(p[0], p[1], q[0], q[1], r); }
  g.closePath();
}
// the pebble head: flat-ish crown, rounder chin, slightly narrower jaw (unit half-width)
function s3InkHeadPath(g, b, k = 1) {
  g.beginPath();
  for (let i = 0; i <= 44; i++) {
    const a = i / 44 * TAU, c = Math.cos(a), s = Math.sin(a), e = 2 / (s >= 0 ? 3.1 : 2.25);
    let x = Math.sign(c) * Math.abs(c) ** e; const y = Math.sign(s) * Math.abs(s) ** e * b;
    if (s < 0) x *= 1 - .1 * (-y / b);
    i ? g.lineTo(x * k, y * k) : g.moveTo(x * k, y * k);
  }
  g.closePath();
}
function s3InkDraw(g, I, J, o) {
  const { sc, hs, fc, sn, wf, lx, ow, face } = o, B = o.B;
  const lw = .088 * sc * hs, aw = .074 * sc * hs, back = fc < -.35;
  const depthOf = k => J[k][2];
  // legs (far first), shoes as ellipses along heel -> toe
  const legs = [0, 1].sort((a, b) => (depthOf('kn' + a) + depthOf('an' + a)) - (depthOf('kn' + b) + depthOf('an' + b)));
  const legCols = I.dress || I.shorts ? [I.dress ? I.skin : I.bottom, I.skin] : [I.bottom, I.bottom];
  const drawLeg = k => {
    const h = J['hp' + k], kn = J['kn' + k], an = J['an' + k];
    s3InkLimb(g, [[h[0], h[1]], [kn[0], kn[1]], [an[0], an[1]]], lw, legCols, ow);
    const he = J['he' + k], to = J['to' + k], mx = (he[0] + to[0]) / 2, my = (he[1] + to[1]) / 2, L = Math.hypot(to[0] - he[0], to[1] - he[1]);
    g.beginPath(); g.ellipse(mx, my + .015 * sc, Math.max(L / 2 + .035 * sc, .065 * sc), .045 * sc, Math.atan2(to[1] - he[1], to[0] - he[0]), 0, TAU);
    g.fillStyle = I.shoes; g.fill(); g.lineWidth = ow; g.strokeStyle = S3_INK.ink; g.stroke();
  };
  legs.forEach(drawLeg);
  // torso frame: neck base -> hips
  const T = J.nk, Pl = J.pel, ax0 = T[0] - Pl[0], ay0 = T[1] - Pl[1], al = Math.hypot(ax0, ay0) || 1, ax = ax0 / al, ay = ay0 / al, px = ay, py = -ax;
  const wTop = lerp(B.torD * 1.05, B.torTop + .02, wf) * sc * hs, wBot = lerp(B.torD, B.torBot + .02, wf) * sc * hs;
  const bot = [Pl[0] - ax * .07 * sc, Pl[1] - ay * .07 * sc], topP = [T[0] - ax * .01 * sc, T[1] - ay * .01 * sc];
  const tq = (w1, w2, b0, t0) => [[b0[0] - px * w1 / 2, b0[1] - py * w1 / 2], [b0[0] + px * w1 / 2, b0[1] + py * w1 / 2], [t0[0] + px * w2 / 2, t0[1] + py * w2 / 2], [t0[0] - px * w2 / 2, t0[1] - py * w2 / 2]];
  // skirt / coat tail (behind the torso, over the legs)
  if (I.dress || I.coat) {
    const kneeY = (J.kn0[1] + J.kn1[1]) / 2, kb = [Pl[0] - ax * (Pl[1] - kneeY + .04 * sc), kneeY - .04 * sc];
    const sk = tq(wBot * (I.dress ? 1.6 : 1.25), wBot * 1.02, kb, [Pl[0] + ax * .05 * sc, Pl[1] + ay * .05 * sc]);
    s3InkTwoTone(g, () => s3InkRound(g, sk, .05 * sc), I.top, lx * .06 * sc, ow);
  }
  const arms = [0, 1].map(k => ({ k, d: (depthOf('el' + k) + depthOf('ha' + k)) / 2 - depthOf('sp') }));
  const armCols = I.sleeves === 'none' ? [I.skin, I.skin] : I.sleeves === 'short' ? [I.top, I.skin] : [I.top, I.top];
  const drawArm = k => {
    const s = J['sh' + k], e = J['el' + k], h = J['ha' + k];
    s3InkLimb(g, [[s[0], s[1]], [e[0], e[1]], [h[0], h[1]]], aw, armCols, ow);
    s3InkDot(g, h[0], h[1], .046 * sc * hs, I.skin, ow);
    if (k === 0 && face.phone) { g.save(); g.translate(h[0], h[1] + .03 * sc); g.rotate(.2); s3InkRound(g, [[-.035 * sc, -.06 * sc], [.035 * sc, -.06 * sc], [.035 * sc, .06 * sc], [-.035 * sc, .06 * sc]], .012 * sc); g.fillStyle = '#26222c'; g.fill(); g.lineWidth = ow * .7; g.strokeStyle = S3_INK.ink; g.stroke(); g.restore(); }
  };
  const behind = arms.filter(a => a.d < -.03 * sc), front = arms.filter(a => a.d >= -.03 * sc);
  // backpack: on the back side of the torso
  if (I.acc.has('backpack') && !back) { const sd = -Math.sign(sn || 1) * (1 - wf), bc = [(T[0] + Pl[0]) / 2 + px * sd * wTop * .55, (T[1] + Pl[1]) / 2 + py * sd * wTop * .55];
    s3InkTwoTone(g, () => s3InkRound(g, tq(wTop * .8, wTop * .8, [bc[0] - ax * .17 * sc, bc[1] - ay * .17 * sc], [bc[0] + ax * .15 * sc, bc[1] + ay * .15 * sc]), .05 * sc), '#4f6d8f', lx * .04 * sc, ow); }
  behind.forEach(a => drawArm(a.k));
  // torso with clothing details clipped to it
  const torso = tq(wBot, wTop, bot, topP), tpath = () => s3InkRound(g, torso, .07 * sc);
  s3InkTwoTone(g, tpath, I.top, lx * .07 * sc * hs, 0);
  g.save(); tpath(); g.clip();
  const cX = (topP[0] + bot[0]) / 2, along = (k2, w2) => [topP[0] - ax * k2 * al + px * w2, topP[1] - ay * k2 * al + py * w2];
  if (!back) {
    if (I.shirt && I.lapels) { const v = [along(0, -wTop * .22), along(0, wTop * .22), along(.55, 0)]; s3InkPath(g, v, true); g.fillStyle = I.shirt; g.fill(); g.lineWidth = ow * .6; g.strokeStyle = S3_INK.ink; g.stroke(); }
    if (I.acc.has('tie') || I.acc.has('bowtie')) {
      if (I.acc.has('bowtie')) { const c0 = along(.04, 0); s3InkPath(g, [[c0[0] - .05 * sc, c0[1] + .025 * sc], [c0[0] + .05 * sc, c0[1] - .025 * sc], [c0[0] + .05 * sc, c0[1] + .025 * sc], [c0[0] - .05 * sc, c0[1] - .025 * sc]], true); g.fillStyle = I.tieC; g.fill(); }
      else { const tw = .028 * sc; s3InkPath(g, [along(0, -tw), along(0, tw), along(.55, tw * 1.3), along(.63, 0), along(.55, -tw * 1.3)], true); g.fillStyle = I.tieC; g.fill(); g.lineWidth = ow * .6; g.strokeStyle = S3_INK.ink; g.stroke(); }
    }
    if (I.acc.has('apron')) { s3InkPath(g, [along(.3, -wTop * .32), along(.3, wTop * .32), along(1.05, wBot * .4), along(1.05, -wBot * .4)], true); g.fillStyle = '#f4efe3'; g.fill(); g.lineWidth = ow * .6; g.strokeStyle = S3_INK.ink; g.stroke(); }
    if (I.acc.has('badge')) s3InkDot(g, ...along(.3, wTop * .24 * (sn >= 0 ? -1 : 1)), .025 * sc, '#f2c230', ow * .5);
  }
  // belt line
  { const b1 = along(.86, -wBot), b2 = along(.86, wBot); g.beginPath(); g.moveTo(b1[0], b1[1]); g.lineTo(b2[0], b2[1]); g.lineWidth = .03 * sc; g.strokeStyle = s3InkMul(I.bottom, [.8, .8, .85]); if (!I.dress) g.stroke(); }
  g.restore();
  tpath(); g.lineWidth = ow; g.lineJoin = 'round'; g.strokeStyle = S3_INK.ink; g.stroke();
  if (I.acc.has('scarf')) { const s1 = along(.02, -wTop * .5), s2 = along(.02, wTop * .5); s3InkLimb(g, [s1, s2], .07 * sc, ['#d94a4a'], ow * .8); }
  if (I.acc.has('backpack') && back) s3InkTwoTone(g, () => s3InkRound(g, tq(wTop * .78, wTop * .74, along(.85, 0), along(.12, 0)), .05 * sc), '#4f6d8f', lx * .04 * sc, ow);
  // arms in front: before the head unless raised in front of it
  const hd = J.hd, raised = a => J['ha' + a.k][1] > J.nk[1] && depthOf('ha' + a.k) > depthOf('hd') + .02;
  front.filter(a => !raised(a)).forEach(a => drawArm(a.k));
  // neck + head
  s3InkLimb(g, [[J.nk[0], J.nk[1]], [hd[0], hd[1] - .1 * sc]], .09 * sc * hs, [I.skin], ow);
  s3InkHead(g, I, J, o);
  front.filter(a => raised(a)).forEach(a => drawArm(a.k));
}
function s3InkHead(g, I, J, o) {
  const { sc, hs, fc, sn, lx, ow, face } = o, hd = J.hd, cr = J.cr;
  const a = .25 * sc * hs * I.headK, b = 1, roll = Math.atan2(-(cr[0] - hd[0]), cr[1] - hd[1]);
  const ang = Math.atan2(sn, fc), A = Math.abs(ang), prof = A > 55 * D2R && A < 125 * D2R, back = A >= 125 * D2R;
  const side = sn >= 0 ? 1 : -1;
  g.save(); g.translate(hd[0], hd[1]); g.rotate(roll); g.scale(a, a);
  const w = ow / a, L = -lx;   // L: shade side in head units (sign)
  if (prof && side < 0) g.scale(-1, 1);
  const lxx = prof && side < 0 ? -lx : lx;
  const fx = prof ? 0 : clamp(Math.sin(ang), -.82, .82) * .46;
  // hair behind the head
  s3InkHairBack(g, I, w, prof, back, fx, lxx);
  // ears (behind the head outline in front view)
  if (!prof) for (const s of [-1, 1]) if (back || Math.abs(fx) < .2 || Math.sign(fx) !== s) { g.beginPath(); g.ellipse(s * .97, -.02, .16, .2, 0, 0, TAU); g.fillStyle = I.skin; g.fill(); g.lineWidth = w; g.strokeStyle = S3_INK.ink; g.stroke(); }
  s3InkTwoTone(g, () => s3InkHeadPath(g, b), I.skin, lxx * .14, 0);
  if (prof) { g.beginPath(); g.ellipse(.96, -.12, .15, .13, 0, -Math.PI / 2, Math.PI / 2, true); g.fillStyle = I.skin; g.fill(); }   // nose bump
  s3InkHeadPath(g, b); g.lineWidth = w; g.strokeStyle = S3_INK.ink; g.stroke();
  if (prof) { g.beginPath(); g.ellipse(.96, -.12, .15, .13, 0, -Math.PI / 2 + .25, Math.PI / 2 - .25, false); g.lineWidth = w; g.stroke();
    g.beginPath(); g.arc(-.22, -.1, .11, -Math.PI * .65, Math.PI * .65); g.lineWidth = w * .7; g.strokeStyle = s3mix(S3_INK.ink, I.skin, .35); g.stroke(); }   // ear: one soft curve (a full ring reads as a second eye)
  // facial hair under the hair line
  if (!back && (I.acc.has('beard') || I.acc.has('fullbeard') || I.acc.has('goatee') || I.acc.has('stubble'))) {
    g.save(); s3InkHeadPath(g, b); g.clip(); g.beginPath();
    const full = I.acc.has('beard') || I.acc.has('fullbeard');
    if (full) { g.ellipse(prof ? .35 : fx, -.75, prof ? .75 : 1.05, .55, 0, 0, TAU); } else g.ellipse(prof ? .6 : fx * 1.1, -.82, .28, .22, 0, 0, TAU);
    g.fillStyle = I.acc.has('stubble') && !full ? s3mix(I.skin, I.hairC, .35) : I.hairC; g.fill(); g.restore();
  }
  if (!back) s3InkFace(g, I, face, prof, fx, w);
  s3InkHairFront(g, I, w, prof, back, fx, lxx);
  if (I.hat) s3InkHat(g, I, w, prof, back, fx, lxx);
  if (!back && (I.acc.has('glasses') || I.acc.has('specs') || I.acc.has('sunglasses') || I.acc.has('shades'))) {
    const dark = I.acc.has('sunglasses') || I.acc.has('shades');
    const xs = prof ? [.5] : [fx - .36 * (1 - .3 * Math.abs(fx)), fx + .36 * (1 - .3 * Math.abs(fx))];
    xs.forEach(x => { g.beginPath(); g.ellipse(x, .05, .2, dark ? .15 : .18, 0, 0, TAU); if (dark) { g.fillStyle = '#1d1a22'; g.fill(); } g.lineWidth = w * .9; g.strokeStyle = S3_INK.ink; g.stroke(); });
    g.beginPath(); if (xs.length > 1) { g.moveTo(xs[0] + .2, .07); g.lineTo(xs[1] - .2, .07); } else { g.moveTo(xs[0] - .2, .07); g.lineTo(-.2, .1); } g.lineWidth = w * .8; g.stroke();
  }
  g.restore();
}
function s3InkFace(g, I, F, prof, fx, w) {
  const ink = S3_INK.ink, mono = .04;
  const eyeY = .05, k = 1 - .3 * Math.abs(fx), es = clamp(F.eyeS, .8, 1.4);
  const ex = prof ? [.5] : [fx - .36 * k, fx + .36 * k];
  g.lineCap = 'round'; g.lineJoin = 'round';
  ex.forEach((x, i) => {
    const far = !prof && ((fx > .1 && i === 0) || (fx < -.1 && i === 1)), sx = far ? .8 : 1;
    if (F.closed) { g.beginPath(); g.ellipse(x, eyeY - .06, .13 * sx, .1, 0, Math.PI * .15, Math.PI * .85); g.lineWidth = w * 1.1; g.strokeStyle = ink; g.stroke(); return; }
    if (F.whites) {
      g.beginPath(); g.ellipse(x, eyeY, .19 * sx * es, .21 * es, 0, 0, TAU); g.fillStyle = '#fbfbf6'; g.fill(); g.lineWidth = w * .8; g.strokeStyle = ink; g.stroke();
      const pr = .09 * clamp(F.pup * 1.5, .4, 1.2); g.beginPath(); g.ellipse(x + F.gaze * 2.2 + (prof ? .06 : 0), eyeY - .02, pr * sx, pr, 0, 0, TAU); g.fillStyle = ink; g.fill();
      return;
    }
    const rx = .085 * sx * es, ry = .13 * es, lid = F.lid;
    if (lid > .88) { g.beginPath(); g.moveTo(x - .12 * sx, eyeY); g.lineTo(x + .12 * sx, eyeY); g.lineWidth = w * 1.1; g.strokeStyle = ink; g.stroke(); return; }
    const gx = x + F.gaze * 1.6 + (prof ? .04 : fx * .08);
    if (I._dk == null) { try { const c = new window.THREE.Color(I.skin); I._dk = .2126 * c.r + .7152 * c.g + .0722 * c.b < .2 ? 1 : 0; } catch (e) { I._dk = 0; } }   // F-FACE: deep skin
    g.save(); if (lid > .1) { const ly = eyeY + ry - 2 * ry * lid; g.beginPath(); g.rect(gx - 1, eyeY - 1, 2, ly - eyeY + 1); g.clip(); }
    if (I._dk) { g.beginPath(); g.ellipse(x + (gx - x) * .4, eyeY, rx * 1.85, ry * 1.25, 0, 0, TAU); g.fillStyle = '#f6f1e6'; g.fill(); }   // F-FACE: eye whites so ink pupils read on deep skin
    g.beginPath(); g.ellipse(gx, eyeY, rx, ry, 0, 0, TAU); g.fillStyle = ink; g.fill();
    if (I._dk) { g.beginPath(); g.arc(gx + rx * .3, eyeY + ry * .35, rx * .32, 0, TAU); g.fillStyle = '#ffffff'; g.fill(); }
    g.restore();
    if (lid > .1) { const ly = eyeY + ry - 2 * ry * lid; g.beginPath(); g.moveTo(gx - rx * 1.6, ly); g.lineTo(gx + rx * 1.6, ly); g.lineWidth = w * .9; g.strokeStyle = ink; g.stroke(); }
  });
  // brows: inner end up when worried (+bl), down when angry (-bl); lifted by surprise
  const lift = clamp(F.by * 3, -.15, .3), tilt = clamp(F.bl / 24, -1, 1) * .1;
  ex.forEach((x, i) => {
    const inner = prof ? -1 : (i === 0 ? 1 : -1), y = eyeY + .3 + lift + (F.whites ? .08 : 0);
    g.beginPath(); g.moveTo(x - inner * .14, y - tilt * .3); g.lineTo(x + inner * .1, y + tilt); g.lineWidth = w * 1.25; g.strokeStyle = ink; g.stroke();
  });
  // nose
  if (!prof) { g.beginPath(); g.arc(fx * 1.25 + .02, -.17, .07, Math.PI * .6, Math.PI * 1.5, fx < 0); g.lineWidth = w * .8; g.strokeStyle = s3mix(ink, I.skin, .3); g.stroke(); }
  // mouth
  const mx = prof ? .66 : fx * 1.12, my = -.46, mk = prof ? .62 : 1 - .25 * Math.abs(fx), mouthC = '#5c2232';
  g.lineWidth = w * 1.05; g.strokeStyle = ink;
  if (F.M && typeof s3FaceMouthDraw === 'function') {   // F-FACE: the shared viseme mouth, drawn with the pen (y-up card space)
    g.save(); g.translate(mx, my + .07); g.scale(mk, -1);   // ~30% of the face width at a neutral mouth
    s3FaceMouthDraw(g, 0, 0, .36, F.M, { line: ink, lip: null, inner: mouthC, teeth: '#fbfbf6', tongue: '#d8606c', shade: null, lw: w * 1.1 / .36 });
    g.restore();
  } else
  switch (F.mouth) {
    case 'frown': g.beginPath(); g.ellipse(mx, my - .08, .17 * mk, .1, 0, Math.PI * .15, Math.PI * .85, false); g.stroke(); break;
    case 'flat': g.beginPath(); g.moveTo(mx - .14 * mk, my); g.lineTo(mx + .14 * mk, my - .01); g.stroke(); break;
    case 'o': g.beginPath(); g.ellipse(mx, my, .06, .075, 0, 0, TAU); g.fillStyle = mouthC; g.fill(); g.stroke(); break;
    case 'open': { const op = clamp(F.open, .25, 1.5); g.beginPath(); g.ellipse(mx, my - .02, .13 * mk, .055 + .1 * op, 0, 0, TAU); g.fillStyle = mouthC; g.fill(); g.stroke(); break; }
    case 'grin': case 'wail': {
      const big = F.mouth === 'wail', rx = (big ? .24 : .2) * mk, ry = big ? .24 : .16;
      g.beginPath(); g.moveTo(mx - rx, my + .03); g.lineTo(mx + rx, my + .03); g.ellipse(mx, my + .03, rx, ry, 0, 0, Math.PI, true); g.closePath(); g.fillStyle = mouthC; g.fill();
      g.save(); g.clip(); g.fillStyle = '#fbfbf6'; g.fillRect(mx - rx, my - .03, rx * 2, .06); g.restore(); g.stroke(); break;
    }
    case 'smirk': g.beginPath(); g.ellipse(mx + .04, my + .05, .15 * mk, .08, -.25, Math.PI * 1.15, Math.PI * 1.85); g.stroke(); break;
    case 'wavy': g.beginPath(); for (let i = 0; i <= 8; i++) { const x = mx - .15 * mk + i * .0375 * mk, y = my + .025 * Math.sin(i * 1.6); i ? g.lineTo(x, y) : g.moveTo(x, y); } g.stroke(); break;
    case 'teeth': g.beginPath(); g.rect(mx - .17 * mk, my - .06, .34 * mk, .12); g.fillStyle = '#fbfbf6'; g.fill(); g.stroke(); g.beginPath(); g.moveTo(mx - .17 * mk, my); g.lineTo(mx + .17 * mk, my); g.lineWidth = w * .5; g.stroke(); break;
    default: g.beginPath(); g.ellipse(mx, my + .06, .16 * mk, .1, 0, Math.PI * 1.15, Math.PI * 1.85); g.stroke();
  }
  if (I.acc.has('mustache') || I.acc.has('moustache')) { g.beginPath(); g.ellipse(mx, my + .13, .17 * mk, .06, 0, 0, TAU); g.fillStyle = I.hairC; g.fill(); }
  // extras
  if (F.flush) for (const x of ex) { g.beginPath(); g.ellipse(x, eyeY - .22, .13, .07, 0, 0, TAU); g.fillStyle = 'rgba(226,80,78,.55)'; g.fill(); }
  if (F.tears) for (const x of ex) { g.beginPath(); g.moveTo(x, eyeY - .14); g.lineTo(x + .02, eyeY - .55); g.lineWidth = w * 1.4; g.strokeStyle = '#6fc3f0'; g.stroke(); }
  if (F.sweat) { const x = prof ? -.35 : (fx > 0 ? -.72 : .72); g.beginPath(); g.moveTo(x, .55); g.quadraticCurveTo(x + .12, .3, x, .26); g.quadraticCurveTo(x - .12, .3, x, .55); g.fillStyle = '#8fd3f5'; g.fill(); g.lineWidth = w * .6; g.strokeStyle = ink; g.stroke(); }
  if (F.vein) { const x = prof ? .1 : fx + .55, y = .62; g.strokeStyle = '#d23c3c'; g.lineWidth = w * 1.1; for (const [dx, dy] of [[1, 1], [1, -1]]) { g.beginPath(); g.moveTo(x - .1 * dx, y - .1 * dy); g.lineTo(x - .03 * dx, y - .03 * dy); g.moveTo(x + .1 * dx, y + .1 * dy); g.lineTo(x + .03 * dx, y + .03 * dy); g.stroke(); } }
}
// hair: a part behind the head and a cap in front; the cut line tilts toward the back in profile
function s3InkHairBack(g, I, w, prof, back, fx, lx) {
  const h = I.hair, c = I.hairC; if (h === 'bald') return;
  const two = (path) => s3InkTwoTone(g, path, c, lx * .12, w);
  if (h === 'long') two(() => s3InkRound(g, [[prof ? -1.25 : -1.18, -1.9], [prof ? .45 : 1.18, -1.9], [prof ? .6 : 1.14, .6], [prof ? -1.2 : -1.14, .6]], .35));
  else if (h === 'bob') two(() => s3InkRound(g, [[prof ? -1.22 : -1.2, -.75], [prof ? .55 : 1.2, -.75], [prof ? .7 : 1.16, .7], [prof ? -1.18 : -1.16, .7]], .4));
  else if (h === 'afro' || h === 'curly') { const R0 = h === 'afro' ? 1.5 : 1.2; two(() => { g.beginPath(); for (let i = 0; i < 14; i++) { const a = i / 14 * TAU, x = Math.cos(a) * R0 * (prof ? .95 : 1) - (prof ? .25 : 0), y = Math.sin(a) * R0 * .95 + .25; g.moveTo(x + .38, y); g.arc(x, y, .38, 0, TAU); } }); }
  else if (h === 'ponytail') { const sx = prof ? -1.15 : (fx > .05 ? -1 : 1) * 1.05; if (prof || back || Math.abs(fx) > .05) two(() => { g.beginPath(); g.ellipse(sx, -.25, .28, .55, prof ? -.4 : 0, 0, TAU); }); }
  else if (h === 'bun' || h === 'manbun') two(() => { g.beginPath(); g.arc(prof ? -.35 : 0, 1.12, .36, 0, TAU); });
}
function s3InkHairFront(g, I, w, prof, back, fx, lx) {
  const h = I.hair, c = I.hairC; if (h === 'bald' || h === 'afro' && !back && false) return;
  if (I.hat && /tophat|chef|helmet|cowboy|bucket|fedora|beanie|wizard/.test(I.hat) && !back) return;   // a full hat covers the top
  const cut = back ? -.35 : h === 'buzz' ? .5 : h === 'mohawk' ? .9 : .32;
  const col = h === 'buzz' ? s3mix(c, I.skin, .3) : c;
  g.save(); g.beginPath();
  // keep the region above a tilted cut line (lower toward the back in profile; a fringe dip toward the parting in front)
  if (prof) { g.moveTo(-2, cut - .55); g.lineTo(.55, cut + .05); g.lineTo(.9, cut + .2); g.lineTo(2, 3); g.lineTo(-2, 3); }
  else { g.moveTo(-2, cut); g.lineTo(-1, cut - (back ? 0 : .12)); g.lineTo(fx - .2, cut + .02); g.lineTo(fx + .5, cut + .18); g.lineTo(1, cut + .02); g.lineTo(2, cut); g.lineTo(2, 3); g.lineTo(-2, 3); }
  g.closePath(); g.clip();
  if (h === 'mohawk') { g.beginPath(); g.rect(prof ? -.9 : fx - .18, .4, prof ? 1.6 : .36, 1.2); g.fillStyle = col; g.fill(); g.restore(); s3InkPath(g, prof ? [[-.9, .95], [-.6, 1.35], [-.2, 1.1], [.1, 1.4], [.5, 1.05]] : [[fx - .18, .98], [fx, 1.38], [fx + .18, .98]], false); g.lineWidth = w; g.strokeStyle = S3_INK.ink; g.stroke(); return; }
  s3InkTwoTone(g, () => s3InkHeadPath(g, 1, 1.07), col, lx * .1, w);
  g.restore();
  if (h === 'spiky') { const s = []; for (let i = 0; i <= 8; i++) s.push([-1 + i * .25, .9 + (i % 2 ? .32 : 0)]); s3InkPath(g, [[-1.02, .78], ...s, [1.02, .78]], true); g.fillStyle = c; g.fill(); g.lineWidth = w; g.strokeStyle = S3_INK.ink; g.stroke(); }
  if (h === 'pompadour' && !back) { g.beginPath(); g.ellipse(prof ? .45 : fx * .6, 1.02, .55, .28, prof ? -.2 : 0, 0, TAU); g.fillStyle = c; g.fill(); g.lineWidth = w; g.strokeStyle = S3_INK.ink; g.stroke(); }
  if (h === 'slick' && !back) { g.beginPath(); g.moveTo(prof ? .4 : fx - .4, .85); g.quadraticCurveTo(prof ? 0 : fx, 1.0, prof ? -.5 : fx + .5, .8); g.lineWidth = w * .6; g.strokeStyle = s3mix(c, '#ffffff', .35); g.stroke(); }
}
function s3InkHat(g, I, w, prof, back, fx, lx) {
  const c = I.hatC, ink = S3_INK.ink, h = I.hat;
  const fill = (path, col = c) => s3InkTwoTone(g, path, col, lx * .1, w);
  const dome = (cut, k = 1.08) => { g.save(); g.beginPath(); g.rect(-3, cut, 6, 4); g.clip(); fill(() => s3InkHeadPath(g, 1, k)); g.restore(); s3InkPath(g, [[-1.04 * k, cut], [1.04 * k, cut]], false); g.lineWidth = w; g.strokeStyle = ink; g.stroke(); };
  const brim = (y, rx, ry, dx = 0, col = s3InkMul(c, [.85, .85, .9])) => { g.beginPath(); g.ellipse(dx, y, rx, ry, 0, 0, TAU); g.fillStyle = col; g.fill(); g.lineWidth = w; g.strokeStyle = ink; g.stroke(); };
  switch (h) {
    case 'beanie': dome(.2, 1.1); s3InkRound(g, [[-1.12, .12], [1.12, .12], [1.12, .42], [-1.12, .42]], .1); g.fillStyle = s3InkMul(c, [.82, .82, .9]); g.fill(); g.lineWidth = w; g.strokeStyle = ink; g.stroke(); break;
    case 'tophat': brim(.62, 1.35, .14); fill(() => s3InkRound(g, [[-.78, .64], [.78, .64], [.84, 1.9], [-.84, 1.9]], .06), c); g.fillStyle = I.tieC; g.fillRect(-.78, .7, 1.56, .2); break;
    case 'hardhat': dome(.3, 1.14); brim(.32, 1.3, .1); break;
    case 'helmet': dome(-.1, 1.15); break;
    case 'chef': s3InkRound(g, [[-.9, .45], [.9, .45], [.9, .85], [-.9, .85]], .08); g.fillStyle = c; g.fill(); g.lineWidth = w; g.strokeStyle = ink; g.stroke(); fill(() => { g.beginPath(); for (const [x, y, r] of [[-.55, 1.2, .45], [0, 1.42, .52], [.55, 1.2, .45]]) { g.moveTo(x + r, y); g.arc(x, y, r, 0, TAU); } }); break;
    case 'crown': s3InkPath(g, [[-.75, .65], [.75, .65], [.85, 1.35], [.42, .98], [0, 1.45], [-.42, .98], [-.85, 1.35]], true); g.fillStyle = c; g.fill(); g.lineWidth = w; g.strokeStyle = ink; g.stroke(); break;
    case 'party': case 'wizard': { const t2 = h === 'wizard' ? 2.3 : 1.9; fill(() => s3InkPath(g, [[-.62, .7], [.62, .7], [prof ? -.1 : .12, t2]], true)); if (h === 'wizard') brim(.72, 1.4, .16); else s3InkDot(g, prof ? -.1 : .12, t2, .14, '#f2c230', w); break; }
    case 'beret': g.beginPath(); g.ellipse(prof ? -.15 : .1, .9, 1.15, .32, prof ? .15 : -.12, 0, TAU); g.fillStyle = c; g.fill(); g.lineWidth = w; g.strokeStyle = ink; g.stroke(); break;
    case 'fedora': case 'cowboy': case 'bucket': {
      const wide = h === 'cowboy' ? 1.65 : h === 'bucket' ? 1.32 : 1.45, hy = h === 'bucket' ? 1.25 : 1.4;
      fill(() => s3InkRound(g, [[-.82, .6], [.82, .6], [.7, hy], [-.7, hy]], .2)); brim(.6, wide, h === 'bucket' ? .2 : .13); break;
    }
    case 'headband': s3InkRound(g, [[-1.04, .38], [1.04, .38], [1.04, .58], [-1.04, .58]], .05); g.fillStyle = c; g.fill(); g.lineWidth = w; g.strokeStyle = ink; g.stroke(); break;
    case 'visor': brim(.5, prof ? 0 : 0, 0); if (!back) { g.beginPath(); g.ellipse(prof ? .9 : fx * 1.2, .48, .8, .16, 0, 0, TAU); g.fillStyle = c; g.fill(); g.lineWidth = w; g.strokeStyle = ink; g.stroke(); } break;
    default: {   // cap / snapback / peaked / flatcap
      dome(.32, 1.1);
      if (!back) { if (prof) { g.beginPath(); g.ellipse(1.15, .36, .62, .12, .08, 0, TAU); } else { g.beginPath(); g.ellipse(fx * 1.25, .3, .95, .2, 0, Math.PI, TAU); } g.fillStyle = s3InkMul(c, [.8, .8, .88]); g.fill(); g.lineWidth = w; g.strokeStyle = ink; g.stroke(); }
    }
  }
}

// ---------- materials: painted toon surfaces ----------
function s3InkGrad(T3) {
  let t = S3.mats.get('inkGrad');
  if (!t) { t = new T3.DataTexture(new Uint8Array([86, 86, 86, 96, 205, 255, 255, 255]), 8, 1, T3.RedFormat); t.minFilter = t.magFilter = T3.LinearFilter; t.generateMipmaps = false; t.needsUpdate = true; S3.mats.set('inkGrad', t); }
  return t;
}
function s3InkU(T3) {
  if (!S3.inkU) S3.inkU = { uInkAmt: { value: .55 }, uInkShade: { value: new T3.Vector3(.86, .9, 1.14) } };
  return S3.inkU;
}
function s3InkMat(T3, src, Wd, isChar) {
  if (src.isMeshBasicMaterial || src.userData.inkCard) return src;
  const L = Wd.look, col = src.color ? src.color.clone() : new T3.Color('#ffffff');
  const hsl = {}; col.getHSL(hsl); col.setHSL(hsl.h, clamp(hsl.s * (L.sat || 1.1)), hsl.l);
  const m = new T3.MeshToonMaterial({ color: col, gradientMap: s3InkGrad(T3), map: src.map || null });
  const tk = !src.map && (L.tex ?? .55) > 0 ? ((typeof s3LookTexKind === 'function' && s3LookTexKind(src, Wd, isChar)) || 'plaster') : null;
  m.defines = tk ? { INK_TEX: '' } : {};
  if (tk) { m.userData.inkTex = s3InkPaint(T3, tk); m.userData.inkScale = (S3_INK_PAINT[tk] || S3_INK_PAINT.plaster).scale; }
  s3InkU(T3).uInkAmt.value = (L.tex ?? .55);
  m.onBeforeCompile = s3InkInject; m.customProgramCacheKey = () => 's3ink' + (tk ? 'T' : '');
  return m;
}
function s3InkInject(sh) {
  const U = S3.inkU; for (const k in U) sh.uniforms[k] = U[k];
  if (this.userData.inkTex) { sh.uniforms.uInkTex = { value: this.userData.inkTex }; sh.uniforms.uInkScale = { value: this.userData.inkScale || 1 }; }
  sh.vertexShader = sh.vertexShader.replace('void main() {', `#ifdef INK_TEX
uniform float uInkScale; varying vec2 vInkUv;
#endif
void main() {`).replace('#include <fog_vertex>', `#include <fog_vertex>
#ifdef INK_TEX
{ vec3 lp = position, ln = objectNormal;
#ifdef USE_INSTANCING
  lp = ( instanceMatrix * vec4( lp, 1.0 ) ).xyz; ln = mat3( instanceMatrix ) * ln;
#endif
  vec3 sc = vec3( length( modelMatrix[ 0 ].xyz ), length( modelMatrix[ 1 ].xyz ), length( modelMatrix[ 2 ].xyz ) );
  lp *= sc; ln = ln / max( sc, vec3( 1e-4 ) ); vec3 an = abs( ln );
  vInkUv = ( an.y >= max( an.x, an.z ) ? lp.xz : ( an.x >= an.z ? lp.zy : lp.xy ) ) * uInkScale; }
#endif`);
  sh.fragmentShader = sh.fragmentShader.replace('void main() {', `uniform float uInkAmt; uniform vec3 uInkShade;
#ifdef INK_TEX
uniform sampler2D uInkTex; varying vec2 vInkUv;
#endif
void main() {`).replace('#include <map_fragment>', `#include <map_fragment>
#ifdef INK_TEX
  diffuseColor.rgb *= 1.0 + uInkAmt * ( texture2D( uInkTex, vInkUv ).r - 0.5 );
#endif`).replace('vec3 outgoingLight = reflectedLight.directDiffuse + reflectedLight.indirectDiffuse + totalEmissiveRadiance;',
    'vec3 outgoingLight = reflectedLight.directDiffuse + reflectedLight.indirectDiffuse * uInkShade + totalEmissiveRadiance;');
}
// painted 256 px tiles (grey, mean ~0.5): brush strokes with slight variation, seams painted in as dark tints
const S3_INK_PAINT = {
  brick: { scale: .5 }, wood: { scale: .55 }, paving: { scale: .42 }, tile: { scale: .55 }, grass: { scale: .3 },
  asphalt: { scale: .25 }, leaf: { scale: .7 }, plaster: { scale: .3 }, fabric: { scale: 2 },
};
function s3InkPaint(T3, kind) {
  const key = 'inkPaint|' + kind; let t = S3.mats.get(key); if (t) return t;
  const n = 256, cv = document.createElement('canvas'); cv.width = cv.height = n; const g = cv.getContext('2d'), r = rng(s3hash('paint:' + kind));
  const grey = v => { const x = Math.round(clamp(v) * 255); return `rgb(${x},${x},${x})`; };
  const wrap = fn => { for (const dx of [-n, 0, n]) for (const dy of [-n, 0, n]) { g.save(); g.translate(dx, dy); fn(); g.restore(); } };
  const strokes = (count, w0, w1, l0, l1, dv, ang, aj, alpha = .45) => { for (let i = 0; i < count; i++) { const x = r() * n, y = r() * n, a = ang + (r() - .5) * aj, l = l0 + r() * (l1 - l0), v = .5 + (r() - .5) * 2 * dv, w = w0 + r() * (w1 - w0);
    g.globalAlpha = alpha; g.strokeStyle = grey(v); g.lineWidth = w; g.lineCap = 'round'; wrap(() => { g.beginPath(); g.moveTo(x, y); g.lineTo(x + Math.cos(a) * l, y + Math.sin(a) * l); g.stroke(); }); } g.globalAlpha = 1; };
  g.fillStyle = grey(.5); g.fillRect(0, 0, n, n);
  const seam = (x0, y0, x1, y1, w = 3) => { g.strokeStyle = grey(.1); g.globalAlpha = .85; g.lineWidth = w; g.beginPath(); g.moveTo(x0, y0); g.lineTo(x1, y1); g.stroke(); g.globalAlpha = 1; };
  switch (kind) {
    case 'brick': for (let row = 0; row < 8; row++) for (let i = -1; i < 4; i++) { const x = i * 64 + (row % 2) * 32; g.fillStyle = grey(.5 + (r() - .5) * .3); g.fillRect(x, row * 32, 64, 32); }
      strokes(140, 3, 7, 8, 22, .12, 0, .4, .35); for (let row = 0; row <= 8; row++) seam(0, row * 32, n, row * 32); for (let row = 0; row < 8; row++) for (let i = 0; i < 5; i++) { const x = i * 64 + (row % 2) * 32; seam(x % n, row * 32, x % n, row * 32 + 32); } break;
    case 'wood': for (let row = 0; row < 8; row++) { g.fillStyle = grey(.5 + (r() - .5) * .22); g.fillRect(0, row * 32, n, 32); } strokes(220, 1.5, 3, 30, 90, .16, 0, .06, .5); for (let row = 0; row <= 8; row++) seam(0, row * 32, n, row * 32, 2.5); break;
    case 'paving': for (let y = 0; y < 4; y++) for (let x = 0; x < 4; x++) { g.fillStyle = grey(.5 + (r() - .5) * .2); g.fillRect(x * 64, y * 64, 64, 64); } strokes(160, 4, 10, 6, 18, .1, 0, 6.3, .3); for (let i = 0; i <= 4; i++) { seam(i * 64, 0, i * 64, n, 2.5); seam(0, i * 64, n, i * 64, 2.5); } break;
    case 'tile': for (let row = 0; row < 8; row++) { g.fillStyle = grey(.5 + (r() - .5) * .18); g.fillRect(0, row * 32, n, 32); for (let i = 0; i < 9; i++) { g.strokeStyle = grey(.18); g.lineWidth = 2.5; g.beginPath(); g.arc(i * 32 + (row % 2) * 16, row * 32 + 32, 16, Math.PI, TAU); g.stroke(); } } strokes(80, 2, 5, 8, 20, .1, 0, .5, .3); break;
    case 'grass': strokes(900, 2, 4, 5, 12, .22, -Math.PI / 2, .7, .5); break;
    case 'asphalt': strokes(500, 2, 5, 2, 6, .14, 0, 6.3, .4); for (let i = 0; i < 60; i++) { g.fillStyle = grey(r() < .5 ? .75 : .3); g.fillRect(r() * n, r() * n, 2, 2); } break;
    case 'leaf': for (let i = 0; i < 160; i++) { const x = r() * n, y = r() * n, rr = 6 + r() * 14; g.fillStyle = grey(.5 + (r() - .5) * .5); g.globalAlpha = .5; wrap(() => { g.beginPath(); g.arc(x, y, rr, 0, TAU); g.fill(); }); } g.globalAlpha = 1; break;
    case 'fabric': strokes(400, 1, 2, 4, 10, .1, Math.PI / 4, .1, .4); strokes(400, 1, 2, 4, 10, .1, -Math.PI / 4, .1, .4); break;
    default: strokes(260, 8, 20, 20, 60, .08, .2, .5, .3);
  }
  t = new T3.CanvasTexture(cv); t.wrapS = t.wrapT = 1000; t.anisotropy = 4; t.minFilter = 1008; t.magFilter = T3.LinearFilter; t.generateMipmaps = true; t.needsUpdate = true;
  S3.mats.set(key, t); return t;
}

// ---------- painted sky: a flat sky colour with brushy variation and painted two-tone clouds (no gradient background) ----------
function s3InkSky(T3, Wd, cam) {
  const bg = Wd.scene.background;
  if (Wd.interior || !bg || !bg.isColor || Wd.room) return;
  if (!Wd.inkSky) {
    const mk = (draw, rad, order, transparent) => {
      const cv = document.createElement('canvas'); cv.width = 1024; cv.height = 512; draw(cv.getContext('2d'));
      const tex = new T3.CanvasTexture(cv); tex.colorSpace = T3.SRGBColorSpace;
      const m = new T3.MeshBasicMaterial({ map: tex, side: T3.BackSide, depthWrite: false, depthTest: false, fog: false, alphaTest: transparent ? .5 : 0 });   // opaque pass: drawn first, behind everything
      m.userData.rx = 1; m.userData.inkCard = 1;
      const s = new T3.Mesh(new T3.SphereGeometry(rad, 32, 16), m); s.renderOrder = order; s.frustumCulled = false; s.userData.rxSkip = 1; s.castShadow = s.receiveShadow = false; Wd.scene.add(s); return s;
    };
    const r = rng(s3hash('sky:' + (Wd.seed || 0)));
    const sky = mk(g => { g.fillStyle = '#ffffff'; g.fillRect(0, 0, 1024, 512);
      for (let i = 0; i < 420; i++) { const x = r() * 1024, y = r() * 300, l = 40 + r() * 140, v = 236 + Math.round(r() * 19); g.globalAlpha = .45; g.strokeStyle = `rgb(${v},${v},${Math.min(255, v + 4)})`; g.lineWidth = 6 + r() * 14; g.lineCap = 'round'; g.beginPath(); g.moveTo(x, y); g.lineTo(x + l, y + (r() - .5) * 6); g.stroke(); }
      g.globalAlpha = 1; }, 380, -20, false);
    const clouds = mk(g => {
      for (let k = 0; k < 14; k++) {
        const cx = (k + r() * .6) / 14 * 1024, cy = 222 + r() * 26, wdt = 16 + r() * 22, puffs = [];
        for (let i = 0; i < 6; i++) puffs.push([cx + (i / 5 - .5) * wdt * 1.6 + (r() - .5) * 6, cy - Math.sin(i / 5 * Math.PI) * (3 + r() * 3), 3.5 + r() * 3.5]);
        for (const dx of [-1024, 0, 1024]) {
          g.fillStyle = '#d9dceb'; puffs.forEach(([x, y, rr]) => { g.beginPath(); g.arc(x + dx, y + 1.5, rr, 0, TAU); g.fill(); });
          g.fillStyle = '#ffffff'; puffs.forEach(([x, y, rr]) => { g.beginPath(); g.arc(x + dx - 1, y - 1, rr * .88, 0, TAU); g.fill(); });
        }
      } }, 370, -19, true);
    Wd.inkSky = { sky, clouds };
    // the set's low-poly cloud blobs give way to the painted ones
    const ck = Wd.tod && Wd.tod.clouds ? String(Wd.tod.clouds).toLowerCase() : null, v = new T3.Vector3();
    if (ck) Wd.scene.traverse(o => { if (o.isMesh && o.material && o.material.userData && String(o.material.userData.hex || '').toLowerCase() === ck && o.getWorldPosition(v).y > 18) o.visible = false; });
  }
  const S = Wd.inkSky;
  S.sky.position.copy(cam.position); S.clouds.position.copy(cam.position);
  S.sky.material.color.copy(bg); S.clouds.material.color.set(Wd.tod && Wd.tod.clouds ? Wd.tod.clouds : '#ffffff'); S.clouds.visible = !(Wd.tod && Wd.tod.stars) && !!(Wd.tod && Wd.tod.clouds);
  S.clouds.rotation.y = (S3.inkT || 0) * .004;
}

// ---------- the post chain: world pass (MSAA) -> cards pass -> ink + cards + grade -> [bloom] -> [lens blur] ----------
const S3_INK_VS = 'varying vec2 vUv;\nvoid main() { vUv = uv; gl_Position = vec4( position.xy, 0.0, 1.0 ); }';
const S3_INK_COMP = `
uniform sampler2D tA; uniform sampler2D tDA; uniform sampler2D tC; uniform sampler2D tDC;
uniform vec2 uTexel; uniform float uNear; uniform float uFar; uniform float uInkW; uniform float uInkA; uniform float uPxAng; uniform float uCards;
uniform vec3 uInkCol; uniform vec3 uFogCol; uniform float uFogNear; uniform float uFogFar; uniform float uSat; uniform vec3 uGrade; uniform float uContrast; uniform float uDepthOut;
varying vec2 vUv;
float inkDist( float d ) { return ( uNear * uFar ) / ( uFar - ( uFar - uNear ) * d ); }
float inkIz( vec2 uv ) { return 1.0 / inkDist( texture2D( tDA, uv ).r ); }
// convex edge test along one direction: relative 2nd difference of 1/z is exactly 0 on any plane, negative on the near side of a jump
float inkEdge( vec2 uv, vec2 dir, float c, float s ) {
  vec2 o = dir * uTexel * s;
  float v = ( inkIz( uv - o ) + inkIz( uv + o ) - 2.0 * c ) / c;
  return smoothstep( 0.55, 1.05, -v / ( s * length( dir ) * uPxAng ) );
}
void main() {
  vec3 col = texture2D( tA, vUv ).rgb;
  float d0 = texture2D( tDA, vUv ).r, dist = inkDist( d0 ), ink = 0.0;
  if ( d0 < 0.99999 && uInkA > 0.0 ) {
    float c = 1.0 / dist, w = uInkW * mix( 1.0, 0.7, smoothstep( 8.0, 60.0, dist ) );
    vec2 D[ 4 ]; D[ 0 ] = vec2( 1.0, 0.0 ); D[ 1 ] = vec2( 0.0, 1.0 ); D[ 2 ] = vec2( 0.7071, 0.7071 ); D[ 3 ] = vec2( 0.7071, -0.7071 );
    for ( int i = 0; i < 4; i ++ ) ink = max( ink, 0.5 * inkEdge( vUv, D[ i ], c, 0.5 * w ) + 0.5 * inkEdge( vUv, D[ i ], c, w ) );
    ink *= uInkA * ( 1.0 - smoothstep( 110.0, 260.0, dist ) );
  }
  vec3 ic = mix( uInkCol, uFogCol, 0.35 * smoothstep( uFogNear, uFogFar, dist ) );
  col = mix( col, ic, ink );
  float dOut = dist;
  if ( uCards > 0.5 ) {
    vec4 cc = texture2D( tC, vUv );
    if ( cc.a > 0.002 ) {
      float dc = inkDist( texture2D( tDC, vUv ).r );
      // slack: the card leans toward the lens, its feet must not sink into the ground
      if ( dc < dist + 0.12 + 0.025 * dc ) { col = col * ( 1.0 - cc.a ) + cc.rgb; if ( cc.a > 0.5 ) dOut = dc; }
    }
  }
  col = max( col, 0.0 );
  float l = dot( col, vec3( 0.2126, 0.7152, 0.0722 ) );
  col = max( mix( vec3( l ), col, uSat ), 0.0 ) * uGrade;
  vec3 cl = clamp( col, 0.0, 1.0 );
  col = mix( col, cl * cl * ( 3.0 - 2.0 * cl ), uContrast );
  if ( uDepthOut > 0.5 ) gl_FragColor = vec4( col, dOut );
  else gl_FragColor = linearToOutputTexel( vec4( col, 1.0 ) );
}`;
const S3_INK_BRIGHT = `
uniform sampler2D tB; uniform vec2 uTexel; varying vec2 vUv;
void main() {
  vec3 s = vec3( 0.0 );
  for ( int i = 0; i < 4; i ++ ) { vec2 o = vec2( i == 0 || i == 2 ? -1.0 : 1.0, i < 2 ? -1.0 : 1.0 ) * uTexel; vec3 c = texture2D( tB, vUv + o ).rgb; float l = dot( c, vec3( 0.2126, 0.7152, 0.0722 ) ); s += c * smoothstep( 0.82, 1.1, l ); }
  gl_FragColor = vec4( s * 0.25, 1.0 );
}`;
const S3_INK_FINAL = `
uniform sampler2D tB; uniform sampler2D tBl; uniform vec2 uTexel; uniform vec2 uTexelBl; uniform float uFocus; uniform float uCInf; uniform float uMaxC; uniform float uDof; uniform float uBloom;
varying vec2 vUv;
float inkCoc( float d ) { return clamp( uCInf * abs( 1.0 - uFocus / max( d, 0.01 ) ), 0.0, uMaxC ); }
void main() {
  vec4 c0 = texture2D( tB, vUv ); vec3 col = c0.rgb;
  if ( uDof > 0.5 ) {
    float r0 = inkCoc( c0.a );
    if ( r0 > 0.6 ) {
      vec3 acc = col; float ws = 1.0;
      for ( int i = 0; i < 40; i ++ ) {
        float rr = sqrt( ( float( i ) + 0.5 ) / 40.0 ) * r0, a = float( i ) * 2.39996323;
        vec4 s = texture2D( tB, vUv + vec2( cos( a ), sin( a ) ) * rr * uTexel );
        float rs = inkCoc( s.a ); if ( s.a > c0.a ) rs = min( rs, r0 );
        float w = clamp( rs - rr + 0.5, 0.0, 1.0 );
        acc += s.rgb * w; ws += w;
      }
      col = acc / ws;
    }
  }
  if ( uBloom > 0.0 ) {
    vec3 b = vec3( 0.0 ); float wt = 0.0;
    for ( int y = -1; y <= 1; y ++ ) for ( int x = -1; x <= 1; x ++ ) { float w = ( x == 0 ? 2.0 : 1.0 ) * ( y == 0 ? 2.0 : 1.0 ); b += texture2D( tBl, vUv + vec2( float( x ), float( y ) ) * uTexelBl * 1.6 ).rgb * w; wt += w; }
    col += b / wt * uBloom;
  }
  gl_FragColor = linearToOutputTexel( vec4( col, 1.0 ) );
}`;
function s3InkQuadMat(T3, frag, U, key) {
  const m = new T3.MeshBasicMaterial(); m.depthTest = false; m.depthWrite = false;
  m.onBeforeCompile = sh => { for (const k in U) sh.uniforms[k] = U[k]; sh.vertexShader = S3_INK_VS; sh.fragmentShader = frag; };
  m.customProgramCacheKey = () => 's3inkq' + key; m.userData.rx = 1; return m;
}
function s3InkGL(T3, r) {
  if (r.__ink !== undefined) return r.__ink;
  r.__ink = null;
  // three's render-target classes are not exported by the vendored build: take them from a throwaway shadow map
  const sc = new T3.Scene(), l = new T3.DirectionalLight(); l.castShadow = true; l.shadow.mapSize.set(16, 16); sc.add(l);
  const b = new T3.Mesh(new T3.BoxGeometry(), new T3.MeshLambertMaterial()); b.castShadow = true; sc.add(b);
  const cm = new T3.PerspectiveCamera(); cm.position.z = 5; r.render(sc, cm);
  const map = l.shadow.map; if (!map || !map.isWebGLRenderTarget || !map.depthTexture) { s3warn('ink look: render targets unavailable, drawing without the ink pass'); return null; }
  const RT = map.constructor, DT = map.depthTexture.constructor;
  l.shadow.map.dispose(); b.geometry.dispose(); b.material.dispose();
  const U = {
    tA: { value: null }, tDA: { value: null }, tC: { value: null }, tDC: { value: null }, tB: { value: null }, tBl: { value: null },
    uTexel: { value: new T3.Vector2() }, uTexelBl: { value: new T3.Vector2() }, uNear: { value: .1 }, uFar: { value: 400 }, uInkW: { value: 3 }, uInkA: { value: 1 }, uPxAng: { value: .001 }, uCards: { value: 0 },
    uInkCol: { value: new T3.Color(S3_INK.world) }, uFogCol: { value: new T3.Color() }, uFogNear: { value: 50 }, uFogFar: { value: 200 }, uSat: { value: 1.1 }, uGrade: { value: new T3.Vector3(1, 1, 1) },
    uContrast: { value: .1 }, uDepthOut: { value: 0 }, uFocus: { value: 5 }, uCInf: { value: 0 }, uMaxC: { value: 0 }, uDof: { value: 0 }, uBloom: { value: 0 },
  };
  const quad = new T3.Mesh(new T3.PlaneGeometry(2, 2)); quad.frustumCulled = false;
  const qs = new T3.Scene(); qs.add(quad);
  const G = { RT, DT, U, quad, qs, qc: new T3.OrthographicCamera(-1, 1, 1, -1, 0, 1), w: 0, h: 0,
    comp: s3InkQuadMat(T3, S3_INK_COMP, U, 'comp'), bright: s3InkQuadMat(T3, S3_INK_BRIGHT, U, 'bright'), fin: s3InkQuadMat(T3, S3_INK_FINAL, U, 'final'), clear: new T3.Color() };
  r.__ink = G; return G;
}
function s3InkTargets(T3, G, w, h) {
  if (G.w === w && G.h === h) return;
  ['A', 'C', 'B', 'Bl'].forEach(k => { if (G[k]) { if (G[k].depthTexture) G[k].depthTexture.dispose(); G[k].dispose(); } });
  const dt = () => { const d = new G.DT(w, h); d.type = 1015; return d; };   // FloatType depth
  const HF = 1016;   // HalfFloatType
  G.A = new G.RT(w, h, { samples: 4, type: HF, depthTexture: dt() });
  G.C = new G.RT(w, h, { type: HF, depthTexture: dt() });
  G.B = new G.RT(w, h, { type: HF, depthBuffer: false });
  G.Bl = new G.RT(Math.max(8, w >> 2), Math.max(8, h >> 2), { type: HF, depthBuffer: false });
  G.w = w; G.h = h;
}
function s3InkRender(T3, r, scene, cam, Wd, L) {
  const G = s3InkGL(T3, r); if (!G) return false;
  const w = r.__w || W, h = r.__h || H; s3InkTargets(T3, G, w, h);
  const U = G.U, Sx = Math.min(w, h) / 1080;
  // 1. the world (cards live on their own layer)
  cam.layers.set(0);
  r.setRenderTarget(G.A); r.render(scene, cam);
  // 2. the cards, into their own target (premultiplied colour + depth), without re-rendering shadows
  let cards = false; for (const c of Wd.chars) if (c.rig && c.rig.ink && c.rig.ink.card && c.rig.ink.card.visible) { cards = true; break; }
  if (cards) {
    const bg = scene.background, au = r.shadowMap.autoUpdate, ca = r.getClearAlpha(); r.getClearColor(G.clear);
    scene.background = null; r.shadowMap.autoUpdate = false; r.setClearColor(0x000000, 0);
    cam.layers.set(S3_INK.layer); r.setRenderTarget(G.C); r.render(scene, cam);
    cam.layers.set(0); scene.background = bg; r.shadowMap.autoUpdate = au; r.setClearColor(G.clear, ca);
  }
  // 3. ink + cards + grade
  const fog = scene.fog;
  U.tA.value = G.A.texture; U.tDA.value = G.A.depthTexture; U.tC.value = G.C.texture; U.tDC.value = G.C.depthTexture; U.uCards.value = cards ? 1 : 0;
  U.uTexel.value.set(1 / w, 1 / h); U.uNear.value = cam.near; U.uFar.value = cam.far;
  U.uInkW.value = 3.1 * Sx * (L.ink ?? 1); U.uInkA.value = (L.ink ?? 1) > 0 ? 1 : 0; U.uPxAng.value = 2 * Math.tan(cam.fov * D2R / 2) / h;
  if (fog && fog.color) { U.uFogCol.value.copy(fog.color); U.uFogNear.value = fog.near; U.uFogFar.value = fog.far; } else U.uFogCol.value.set(S3_INK.world);
  U.uSat.value = 1 + ((L.sat ?? 1.1) - 1) * .5; const gr = L.grade || [1, 1, 1]; U.uGrade.value.set(gr[0], gr[1], gr[2]); U.uContrast.value = L.contrast ?? .12;
  const dof = s3InkFocus(T3, Wd, cam, L, h), bloom = L.bloom ?? 0;
  const post = dof > 0 || bloom > 0;
  U.uDepthOut.value = post ? 1 : 0;
  G.quad.material = G.comp; r.setRenderTarget(post ? G.B : null); r.render(G.qs, G.qc);
  if (post) {
    U.tB.value = G.B.texture;
    if (bloom > 0) { U.uTexel.value.set(1 / w, 1 / h); G.quad.material = G.bright; r.setRenderTarget(G.Bl); r.render(G.qs, G.qc); }
    U.tBl.value = G.Bl.texture; U.uTexelBl.value.set(1 / G.Bl.width, 1 / G.Bl.height); U.uBloom.value = bloom * .6;
    U.uDof.value = dof > 0 ? 1 : 0; U.uFocus.value = Wd.__inkFocus || 5; U.uCInf.value = dof * Sx; U.uMaxC.value = dof * 1.3 * Sx;
    G.quad.material = G.fin; r.setRenderTarget(null); r.render(G.qs, G.qc);
  }
  return true;
}
// lens blur: focus on the eyes of the shot's (first) person subject; close/medium framings blur the background, wides stay sharp
function s3InkFocus(T3, Wd, cam, L, h) {
  const k = L.dof ?? 0; if (!(k > 0)) return 0;
  const sh = s3InkShotAt(Wd, S3.inkT ?? 0); if (!sh || /^(wide|iso|top_down|aftermath|insert)$/.test(sh.type || '')) return 0;
  const c = (sh.subs || []).map(x => x.c).find(x => x && x.kind === 'person' && x.rig && x.rig.root.visible); if (!c) return 0;
  const R = c.rig, p = R.root.position, V = s3InkVecs(T3);
  V.cf.set(0, 0, -1).transformDirection(cam.matrixWorld);
  const d = V.tmp.set(p.x, p.y + R.height * .88, p.z).sub(cam.position).dot(V.cf); if (d < .2) return 0;
  const hf = R.height / (2 * Math.tan(cam.fov * D2R / 2) * d);   // subject height / frame height
  Wd.__inkFocus = d; S3.inkFocus = { d: +d.toFixed(2), hf: +hf.toFixed(3) };
  const cInf = 14 * sst((hf - .28) / .34) * k;
  if (cInf < .5) return 0;
  return cInf;
}
function s3InkShotAt(Wd, t) {
  const L = Wd.inkShots || (Wd.chain ? (Wd.inkShots = Wd.chain.scenes.flatMap(s => s.s3shots || []).sort((a, b) => a.t0 - b.t0)) : []);
  let r = null; for (const sh of L) if (t >= sh.t0 - 1e-6) r = sh; return r || L[0] || null;
}

// ---------- camera grammar "glide" ----------
function s3InkCamStyle(Wd) {
  const sc = (Wd.chain && Wd.chain.scenes) || [];
  const v = sc.map(s => s.spec && s.spec.visual && (s.spec.visual.cameraStyle ?? s.spec.visual.camera_style)).find(x => x != null) ?? SPEC.cameraStyle ?? SPEC.camera_style;
  if (v != null) return /^(glide|glides|inkglide|reference|cartoonshort)$/.test(s3n(v)) ? 'glide' : null;
  return Wd.look && Wd.look.family === 'ink' ? 'glide' : null;
}
function s3InkSetup(Wd) {
  if (Wd.__inkSetup) return; Wd.__inkSetup = 1;
  Wd.inkShots = Wd.chain ? Wd.chain.scenes.flatMap(s => s.s3shots || []).sort((a, b) => a.t0 - b.t0) : [];
  if (s3InkCamStyle(Wd) !== 'glide' || !Wd.inkShots.length) return;
  Wd.inkCam = true;
  // the shots become holds (the grammar adds creeping push-ins, rolls and the transitions); 46d's sine shakes become flip kicks
  Wd.inkShots.forEach((sh, k) => {
    sh._inkPunch = sh.snapAt; sh.snapAt = null;
    if (sh.move !== 'flyin') sh.move = 'static';
    sh.glide = false;
    const hsh = s3InkH01(s3hash('roll' + (Wd.seed || 0)), k);
    sh._inkRoll = /^(iso|top_down)$/.test(sh.type || '') || hsh > .42 ? 0 : (k % 2 ? 1 : -1) * (4 + hsh * 1.4) * D2R;
    sh._inkRate = .0016 + .0016 * s3InkH01(s3hash('push' + (Wd.seed || 0)), k);
  });
  Wd.inkKicks = (Wd.shakes || []).map(s => ({ t: s.t, amp: s.amp }));
  Wd.chars.forEach(c => (c.post || []).forEach(p => { if (p.kind === 'fall' || p.kind === 'fallback') Wd.inkKicks.push({ t: p.t + p.d * .8, amp: .6 }); }));
  if (Wd.shakes) Wd.shakes.length = 0;
}
function s3InkPose(Wd, sh, t, aspect) {
  if (typeof s3CamPose !== 'function') return null;
  const cp = s3CamPose(Wd, sh, t, aspect); if (typeof s3Collide === 'function') s3Collide(Wd, cp.pos, cp.tgt);
  // the creeping push-in (dolly toward the aim), faster for ~1 s after a punch word
  const f = (t - sh.t0) * FPS; let k = sh._inkRate * Math.max(-20, f);
  if (sh._inkPunch != null) { const fp = (t - sh._inkPunch) * FPS; if (fp > 0) k += .0045 * (Math.min(fp, 30) - (fp > 22 ? (Math.min(fp, 30) - 22) / 2 : 0)); }
  const kp = clamp(Math.exp(-k), .5, 1.2);
  cp.pos.sub(cp.tgt).multiplyScalar(kp).add(cp.tgt);
  cp.roll = sh._inkRoll || 0;
  return cp;
}
function s3InkTrans(Wd, j, aspect, camAt) {
  const sh = Wd.inkShots[j]; if (sh._inkTr) return sh._inkTr;
  const prev = Wd.inkShots[j - 1];
  if (camAt) { camAt(prev.t0 + 1e-3); camAt(sh.t0 + 1e-3); }   // makes 46d solve both shots' angles first
  const a = s3InkPose(Wd, prev, sh.t0, aspect), b = s3InkPose(Wd, sh, sh.t0, aspect);
  let tr = { glide: false, D: 0 };
  if (a && b) {
    const va = a.tgt.clone().sub(a.pos), vb = b.tgt.clone().sub(b.pos), la = va.length(), lb = vb.length();
    const ang = Math.acos(clamp(va.dot(vb) / Math.max(1e-6, la * lb), -1, 1)), sc = Math.max(la, lb, .5);
    const jump = Math.max(ang / (34 * D2R), a.pos.distanceTo(b.pos) / (.7 * sc), a.tgt.distanceTo(b.tgt) / (.55 * sc), Math.abs(Math.log(a.fov / b.fov)) / .35);
    const room = Math.min(prev.t1 - prev.t0, sh.t1 - sh.t0) * FPS * .9;
    const D = Math.round(clamp(18 + 22 * jump, 18, 40));
    if (jump < 1 && D <= room) tr = { glide: true, D };
  }
  return (sh._inkTr = tr);
}
function s3InkCamApply(T3, Wd, cam) {
  const shots = Wd.inkShots, t = S3.inkT; if (!shots || !shots.length || t == null) return;
  const camAt = S3.camAt && Wd.chain ? S3.camAt.get(Wd.chain) : null;
  let k = 0; for (let i = 0; i < shots.length; i++) if (t >= shots[i].t0 - 1e-6) k = i;
  const aspect = cam.aspect;
  let cp = s3InkPose(Wd, shots[k], t, aspect); if (!cp) return;
  // a glide is centred on the cut: half before (still in the old shot), half after
  const blend = (j) => { const tr = s3InkTrans(Wd, j, aspect, camAt); if (!tr.glide) return false; const half = tr.D / 2 / FPS, tb = shots[j].t0; if (t < tb - half || t > tb + half) return false;
    const u = s3InkSmoother((t - (tb - half)) / (2 * half)), A = s3InkPose(Wd, shots[j - 1], t, aspect), Bp = s3InkPose(Wd, shots[j], t, aspect);
    cp = { pos: A.pos.lerp(Bp.pos, u), tgt: A.tgt.lerp(Bp.tgt, u), fov: lerp(A.fov, Bp.fov, u), roll: lerp(A.roll, Bp.roll, u) }; return true; };
  if (!(k + 1 < shots.length && blend(k + 1))) { if (k > 0) blend(k); }
  cam.position.copy(cp.pos); cam.up.set(0, 1, 0); cam.fov = cp.fov; cam.lookAt(cp.tgt);
  if (cp.roll) cam.rotateZ(cp.roll);
  // impact kicks: flip sign every frame, decaying over 7 frames
  for (const q of Wd.inkKicks || []) { const j = Math.floor((t - q.t) * FPS + 1e-6); if (j < 0 || j > 6) continue;
    const a = q.amp * .02 * cam.position.distanceTo(cp.tgt) * Math.pow(1 - j / 7, 1.5) * (j % 2 ? -1 : 1); cam.translateY(a); cam.translateX(a * .35); }
  cam.updateProjectionMatrix(); cam.updateMatrixWorld();
  S3.inkCam = { k, t: +t.toFixed(3), glide: !!(shots[k]._inkTr && shots[k]._inkTr.glide), roll: +(cp.roll / D2R).toFixed(2), pos: cam.position.toArray().map(v => +v.toFixed(3)) };   // read-only debug
}

// ---------- hooks: the frame (called from 46e's s3LookRender) and the visual wrapper ----------
function s3InkFrame(T3, r, scene, cam, Wd, L) {
  if (!Wd) return false;
  try {
    if (!Wd.__inkSetup) s3InkSetup(Wd);
    if (Wd.inkCam) s3InkCamApply(T3, Wd, cam);
    const ink = L && L.family === 'ink' && Wd.look && Wd.look.family === 'ink';
    if (ink) s3InkSky(T3, Wd, cam);
    if (Wd.inkChars) s3InkCards(T3, Wd, cam, ink);
    if (!ink) return false;
    return s3InkRender(T3, r, scene, cam, Wd, L);
  } catch (e) { if (!Wd.__inkErr) { Wd.__inkErr = 1; s3warn('ink: ' + (e && e.message || e)); console.error(e); } cam.layers.set(0); r.setRenderTarget(null); return false; }
}
if (S.scene3d) {
  const base = S.scene3d;
  S.scene3d = (root, v, sc, ctx) => {
    const upd = base(root, v, sc, ctx), s = SCN[ctx.id];
    const Wd = s && s.s3chain && s.s3chain.W;
    if (Wd) { try { s3InkSetup(Wd); } catch (e) { s3warn('ink setup: ' + e.message); } }
    return lt => { S3.inkT = s.a + lt; upd(lt); };
  };
}
