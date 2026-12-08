// ---------- the "ps2real" look: a PlayStation 2 cutscene rendered from authored models (46j cast, 46l sets) ----------
// "look": "ps2real" (aliases ps2realistic, realps2, ps2hd) on the video or a scene3d visual. What the PS2 actually did, and
// what this does (docs/research/ps2-graphics.md):
//   * a low internal resolution (~540x960 for a 1080x1920 video; ~540x450 inside a 4:5 letterbox band — the PS2's 640x448)
//     upscaled with bilinear filtering and a slight softening (composite / component output on a CRT);
//   * per-vertex (Gouraud) lighting for every lit surface, characters included (46e's retro Lambert; the PS2 GS had no pixel
//     shaders) — not 46h's per-pixel cinematic shading;
//   * perspective-correct, bilinear, mipmapped textures (no PS1 vertex snapping or affine texture swim: jitter 0, affine 0);
//   * a 16-bit-like colour depth with an ordered dither, distance fog, a muted, slightly warm grade with lifted blacks;
//   * cutscene staging from 46h (the slow lens arc, waist-crop framing, key / hemisphere / rim lights) because the preset
//     carries cine: 1; this file adds a soft face fill for ps2real characters and keeps them from idle phone business.
// The 46j cast is used for every person in a ps2real world (castStyle defaults to ps2real there).
if (typeof S3_LOOK_PRESETS === 'object') {
  S3_LOOK_PRESETS.ps2real = { family: 'retro', pixel: 2, jitter: 0, affine: 0, levels: 80, dither: .5, sat: .78, gamma: .98, lift: .03, grade: [.99, 1, 1.02], tex: 0,
    texFilter: 'linear', fog: .9, shadow: 2048, blob: .3, soft: .45, smooth: true, grain: .01, ambient: 1, scanlines: false, scanAlpha: .06, cine: 1, ps2r: 1 };
  Object.assign(S3_LOOK_ALIAS, { ps2real: 'ps2real', ps2realistic: 'ps2real', realps2: 'ps2real', ps2hd: 'ps2real', ps2models: 'ps2real' });
}
// materials: the retro (Gouraud) conversion of 46e, not 46h's per-pixel path, even though the world is "cine"
if (typeof s3LookMat === 'function') {
  const baseLMk = s3LookMat;
  s3LookMat = function (T3, src, Wd, isChar) {
    const L = Wd && Wd.look;
    if (!L || !L.ps2r || !src) return baseLMk(T3, src, Wd, isChar);
    const W2 = Object.create(Wd); W2.look = { ...L, cine: 0 };
    const m = baseLMk(T3, src, W2, isChar);
    if (m && m !== src && src.map && m.map) { m.map.anisotropy = 1; }
    return m;
  };
}
// a ps2real character never pulls out a phone or fidgets with props on its own (46d idle business): a small look instead
if (typeof s3dBiz === 'function') {
  const baseBizK = s3dBiz;
  s3dBiz = function (Wd, c, t0, t1, r, k, bs) {
    if (!c || !c.rig || c.rig.style !== 'ps2real') return baseBizK(Wd, c, t0, t1, r, k, bs);
    // never over the character's own lines (narration included): a speaker keeps the lens, not a glance at a bystander
    if (typeof s3FaceSpeech === 'function') for (let u = 0; u <= 8; u++) { const tt = t0 + (t1 - t0) * u / 8; if (s3FaceSpeech(Wd, c, tt, false).spk) return; }
    const q = s3PosAt(c, t0); let tg = null, nd = 3;
    Wd.chars.forEach(o => { if (o === c || o.kind !== 'person' || o.extra) return; const p = s3PosAt(o, t0), d = Math.hypot(p.x - q.x, p.z - q.z); if (d < nd && r() < .7) { nd = d; tg = { c: o, p: [p.x, p.z] }; } });
    if (!tg) { const a = q.yaw + (r() < .5 ? -1 : 1) * (.2 + r() * .35); tg = { p: [q.x + Math.sin(a) * 5, q.z + Math.cos(a) * 5] }; }
    c.looks.unshift({ t0, t1, tg, biz: true });
  };
}
// lights: 46h's cutscene key / hemisphere / rim (installed here: 46h only hooks it when it builds a cinematic person), plus a
// soft camera-side fill on the nearest ps2real face, so faces are never flat or backlit
function ps2rLightFrame(Wd, t) {
  const T3 = window.THREE; if (!T3 || !Wd.look || !Wd.look.ps2r) return;
  if (typeof s3CutLightFrame === 'function') s3CutLightFrame(Wd);
  const cam = (typeof S3 === 'object' && S3.curCam) || (typeof S3F !== 'undefined' && S3F.cam) || window.__s3cam;   // (the lens being rendered now) if (!cam) return;
  if (!Wd._ps2rFill) { Wd._ps2rFill = new T3.PointLight(new T3.Color('#ffeedd'), 0, 3.2, 2); Wd._ps2rFill.castShadow = false; Wd.scene.add(Wd._ps2rFill); }
  const fl = Wd._ps2rFill, cd = cam.getWorldDirection(new T3.Vector3()); let who = null, best = 1e9;
  for (const c of Wd.chars) {
    const R = c.rig; if (!R || R.style !== 'ps2real' || !R.root.visible || c.extra) continue;
    // the subject's head point from the staging (a pure function of t: never last frame's pose)
    const sp = s3dSubjPt(c, t), hp = new T3.Vector3(sp.head[0], (Wd.groundY ? s3num(Wd.groundY(sp.head[0], sp.head[2]), 0) : 0) + sp.head[1], sp.head[2]), v = hp.clone().sub(cam.position), dd = v.length(), ang = v.normalize().dot(cd);
    if (ang < .8) continue; const fs = R.face && R.face.fs, sc = dd * (fs && fs.spk ? .3 : 1) * (2 - ang); if (sc < best) { best = sc; who = hp; }
  }
  if (!who) { fl.intensity = 0; return; }
  const tc = cam.position.clone().sub(who); tc.y = 0; tc.normalize(); const side = new T3.Vector3(tc.z, 0, -tc.x);
  fl.position.copy(who).addScaledVector(tc, 1.0).addScaledVector(side, .4); fl.position.y += .3; fl.intensity = 1.2;
}
function ps2rHookWorld(Wd) {
  if (!Wd || !Wd.look || !Wd.look.ps2r || Wd._ps2rLit || !Array.isArray(Wd.anims)) return;
  Wd._ps2rLit = 1; Wd._cutLitHook = 1;   // 46h's own hook would call s3CutLightFrame a second time
  Wd.anims.push(t => ps2rLightFrame(Wd, t));
  (window.__ps2rWorlds || (window.__ps2rWorlds = new Set())).add(Wd);
}
// a ps2real world builds its people with the 46j cast by default
if (typeof s3Person === 'function') {
  const basePK = s3Person;
  s3Person = function (K, def) {
    ps2rHookWorld(K && K.Wd);
    return basePK(K, def);
  };
}
