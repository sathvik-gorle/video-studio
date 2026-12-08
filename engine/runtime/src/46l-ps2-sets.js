// ---------- ps2real sets: places built from authored, textured models (Poly Haven, CC0) for the "ps2real" look ----------
// "set": {"kind": "ps2_trading_lodge"} — a timber lodge living room / trading den: plank floor and walls, a beamed ceiling,
//   three big windows onto a mountain meadow (a photographic sky dome), a masonry heater, bookshelf, sofa and armchairs,
//   a lantern chandelier, plants, and two desks with twin chart monitors and office chairs (seats: place "desks").
// "set": {"kind": "ps2_lodge_exterior"} — the same lodge from outside: plank siding, tiled roof, lit windows, a porch, a meadow
//   with boulders, mossy rocks, shrubs and pines under the same sky dome.
// Surfaces and props come from the ps2real asset packs (46j loads them); a missing pack leaves procedural stand-ins and a
// clear error. Floors, walls and the ground are subdivided so per-vertex lighting (46k) has vertices to light.
const PS2L_WARNED = new Set();
function ps2lWarnOnce(k, m) { if (PS2L_WARNED.has(k)) return; PS2L_WARNED.add(k); ps2rNote(m); }   // the missing pack itself is the page error (46j)
// a tiling surface material from the surfaces library (repeat per use); fallback: a flat colour
function ps2lSurf(K, id, col, rx = 1, ry = 1) {
  const Wd = K.Wd, key = `ps2s|${id}|${rx.toFixed(2)}|${ry.toFixed(2)}`; Wd.ps2Surf = Wd.ps2Surf || {}; if (Wd.ps2Surf[key]) return Wd.ps2Surf[key];
  const lib = PS2R.gltf.get('surfaces'), base = lib && (lib.materials || []).find(m => m && m.name === id);
  let m;
  if (base && base.map) {
    const tex = base.map.clone(); tex.wrapS = tex.wrapT = 1000; tex.repeat.set(rx, ry); tex.anisotropy = 1; tex.needsUpdate = true;
    m = new K.T3.MeshLambertMaterial({ color: new K.T3.Color(col || '#ffffff'), map: tex });
  } else { ps2lWarnOnce('surf', 'ps2real: surface textures missing (asset pack "polyhaven") — flat colours'); m = new K.T3.MeshLambertMaterial({ color: new K.T3.Color(col || '#8a7a6a') }); }
  m.userData.rxTex = 'none'; m.userData.hex = '#ffffff';
  return (Wd.ps2Surf[key] = m);
}
// a subdivided textured quad (floors, walls, ground): local +z faces out (rx -90deg for floors)
function ps2lQuad(K, p, mat, w, h, x, y, z, o = {}) {
  const T3 = K.T3, nx = Math.max(1, Math.min(64, Math.round(w / (o.step || .75)))), ny = Math.max(1, Math.min(64, Math.round(h / (o.step || .75))));
  const m = new T3.Mesh(new T3.PlaneGeometry(w, h, nx, ny), mat); m.position.set(x, y, z);
  if (o.rx != null) m.rotation.x = o.rx; if (o.ry != null) m.rotation.y = o.ry;
  m.receiveShadow = o.recv !== false; m.castShadow = !!o.cast; m.userData.live = 1; p.add(m); return m;
}
// an authored prop: cloned (geometry and materials shared), optionally fitted to a height / width, on the floor, registered as
// a solid; missing → null (the caller may build a stand-in)
function ps2lProp(K, p, id, x, z, ry = 0, o = {}) {
  const g = PS2R.gltf.get('prop:' + id);
  if (!g) { ps2lWarnOnce('prop:' + id, `ps2real: prop "${id}" missing (asset pack "polyhaven")`); return null; }
  const T3 = K.T3, Wd = K.Wd, holder = K.grp(p, x, o.y || 0, z, ry), m = g.scene.clone(true);
  holder.add(m);
  const bb = new T3.Box3().setFromObject(m), sz = bb.getSize(new T3.Vector3());
  let s = o.s || 1; if (o.h && sz.y > 1e-3) s = o.h / sz.y; else if (o.w && sz.x > 1e-3) s = o.w / sz.x;
  m.scale.multiplyScalar(s); m.position.y -= bb.min.y * s; if (o.center !== false) { m.position.x -= (bb.min.x + bb.max.x) / 2 * s; m.position.z -= (bb.min.z + bb.max.z) / 2 * s; }
  m.traverse(c => { if (!c.isMesh) return; c.userData.live = 1; c.castShadow = o.cast !== false; c.receiveShadow = true; (Array.isArray(c.material) ? c.material : [c.material]).forEach(mm => { if (!mm) return; mm.userData.rxTex = 'none'; mm.userData.hex = '#ffffff'; if (mm.map) mm.map.anisotropy = 1; if (mm.transparent && mm.alphaTest === 0 && /leaf|plant|shrub|foliage/i.test(mm.name + id)) { mm.transparent = false; mm.alphaTest = .5; mm.side = T3.DoubleSide; } }); });
  if (o.solid !== false) s3Reg(Wd, holder, { solid: true, occ: o.occ !== false });
  holder.userData.size = sz.multiplyScalar(s); return holder;
}
// the photographic sky: a dome with the tonemapped equirect sky (graded by 46e, never fogged)
function ps2lSky(K, id = 'sky_alps_field', yaw = 0, y = -6) {
  const T3 = K.T3, Wd = K.Wd, lib = PS2R.gltf.get('surfaces'), sm = lib && (lib.materials || []).find(m => m && m.name === id);
  if (!sm || !sm.map) { ps2lWarnOnce('sky', 'ps2real: sky texture missing (asset pack "polyhaven")'); return null; }
  // glTF textures are decoded unflipped (ImageBitmap, flipY ignored): flip the dome's v instead so the equirect sky is upright
  const geo = new T3.SphereGeometry(300, 48, 24), uv = geo.attributes.uv; for (let i = 0; i < uv.count; i++) uv.setY(i, 1 - uv.getY(i)); uv.needsUpdate = true;
  const m = new T3.Mesh(geo, new T3.MeshBasicMaterial({ map: sm.map, side: T3.BackSide, color: new T3.Color('#ffffff') }));
  m.material.userData.rxTex = 'none'; m.material.userData.hex = '#ffffff';
  m.rotation.y = yaw; m.position.y = y; m.castShadow = m.receiveShadow = false; m.renderOrder = -1; m.frustumCulled = false;
  m.onBeforeRender = () => { const mt = m.material; if (mt.fog) { mt.fog = false; mt.depthWrite = false; mt.needsUpdate = true; } };
  Wd.scene.add(m); return m;
}
// a slim flat-panel monitor on a foot (screen faces +z of its group)
function ps2lMonitor(K, p, kind, x, y, z, ry, text) {
  const g = K.grp(p, x, y, z, ry), w = .5, h = .3;
  K.box(g, '#1c1c22', w + .02, h + .02, .025, 0, .12 + h / 2, 0); K.mesh(g, K.G.plane(), s3SetScreen(K, kind, { text }), w - .015, h - .015, 1, 0, .12 + h / 2, .0135, { cast: false, recv: false });
  K.box(g, '#1c1c22', .04, .12, .03, 0, .06, -.02); K.box(g, '#1c1c22', .18, .012, .12, 0, .006, 0);
  return g;
}
// a desk workstation: desk, two chart monitors, keyboard, mouse, mug; an office chair (seat registered at place)
function ps2lDesk(K, S, x, z, ry, place, i) {
  const Wd = K.Wd, g = K.grp(S, x, 0, z, ry);
  const d = ps2lProp(K, g, 'metal_office_desk', 0, 0, 0, { h: .76, solid: false }) || (K.box(g, '#6a6e74', 1.4, .05, .7, 0, .74, 0), K.box(g, '#4a4e54', .05, .72, .6, -.65, .36, 0), K.box(g, '#4a4e54', .05, .72, .6, .65, .36, 0), null);
  const top = d && d.userData.size ? d.userData.size.y : .76;
  [-1, 0, 1].forEach(j => ps2lMonitor(K, g, ['candles', 'chart', 'candles'][(j + 1 + i) % 3], .5 * j, top, -.2 + Math.abs(j) * .06, -j * .28, j ? '' : '+12.4%'));
  K.box(g, '#26262c', .44, .02, .14, 0, top + .012, .12, { cast: false }); K.box(g, '#2c2c32', .06, .02, .09, .32, top + .012, .14, { cast: false });
  if (i % 2) s3CutMug(K, g, -.5, top, .15, '#e8e4dc'); else K.box(g, '#f2f0ea', .3, .004, .22, -.45, top + .003, .1, { cast: false, ry: .2 });
  s3Reg(Wd, g, { solid: true });
  const cz = .72, [cx, czw] = s3L2W(x, z, ry, 0, cz), ch = K.grp(S, cx, 0, czw, ry + Math.PI);
  ps2lProp(K, ch, 'dining_chair_02', 0, 0, 0, { h: .9, solid: false }) || s3CutChair(K, ch, 0, 0, 0, '#3a3a40');
  const [wx, wz] = s3L2W(x, z, ry, 0, cz - .02); s3Seat(Wd, wx, wz, ry + Math.PI, .47, { place }); Wd.seats[Wd.seats.length - 1].kbd = true;   // (46j: no held laptop here)
  return g;
}
if (typeof S3SET_BUILD === 'object') {
  Object.assign(S3SET_SET_KINDS, { ps2tradinglodge: 'ps2_trading_lodge', ps2lodge: 'ps2_trading_lodge', ps2interior: 'ps2_trading_lodge', ps2den: 'ps2_trading_lodge', ps2office: 'ps2_trading_lodge',
    ps2lodgeexterior: 'ps2_lodge_exterior', ps2exterior: 'ps2_lodge_exterior', ps2outside: 'ps2_lodge_exterior', ps2meadow: 'ps2_lodge_exterior' });
  S3SET_INTERIOR.add('ps2_trading_lodge');

  S3SET_BUILD.ps2_trading_lodge = (K, set) => {
    const { Wd, P, stand } = s3SetCtx(K, set), T3 = K.T3, night = Wd.tod.stars;
    const sh = s3SetShell(K, set, { w: 12, d: 10, h: 3.6, floor: '#7a5a40', wall: '#9a7656', base: '#4a3424' }), S = sh.S, { B, L, R, F } = sh;
    { const og = S.children.find(o => o.isMesh && o.scale.x > 100); if (og) S.remove(og); }   // the shell's flat outside ground: the sky dome is the view
    // floor, walls, ceiling (textured, subdivided)
    ps2lQuad(K, S, ps2lSurf(K, 'wood_floor_worn', '#a8a29a', 4, 3.4), sh.w, sh.d, 0, .04, 0, { rx: -Math.PI / 2 });
    const wallM = ps2lSurf(K, 'wood_plank_wall', '#e0d0bc', 4, 1.3), wallS = ps2lSurf(K, 'wood_plank_wall', '#e0d0bc', 3.3, 1.3);
    ['left', 'right', 'front'].forEach(k => { const wl = sh.walls[k]; if (wl) ps2lQuad(K, wl.g, k === 'front' ? wallM : wallS, wl.len, sh.h, 0, sh.h / 2, .006); });
    // back wall: three tall windows onto the meadow (real openings: the sky dome and the outside are behind)
    const bw = sh.walls.back.g; if (bw.children[0]) bw.remove(bw.children[0]);
    const wins = [-3.6, 0, 3.6], ww = 2.6, wy0 = .75, wy1 = 3.05, frame = '#3a2a1e';
    const pierM = ps2lSurf(K, 'wood_plank_wall', '#e0d0bc', .6, 1.3);
    const solidsX = []; let x0 = -sh.w / 2 - .2; wins.forEach(cx => { solidsX.push([x0, cx - ww / 2]); x0 = cx + ww / 2; }); solidsX.push([x0, sh.w / 2 + .2]);
    solidsX.forEach(([a, b]) => { K.box(bw, '#6a4e38', b - a, sh.h, .2, (a + b) / 2, sh.h / 2, -.1, { cast: false }); ps2lQuad(K, bw, pierM, b - a, sh.h, (a + b) / 2, sh.h / 2, .006); });
    wins.forEach(cx => {
      K.box(bw, '#6a4e38', ww, wy0, .2, cx, wy0 / 2, -.1, { cast: false }); ps2lQuad(K, bw, ps2lSurf(K, 'wood_plank_wall', '#e0d0bc', 1, .3), ww, wy0, cx, wy0 / 2, .006);
      K.box(bw, '#6a4e38', ww, sh.h - wy1, .2, cx, (sh.h + wy1) / 2, -.1, { cast: false });
      K.box(bw, frame, ww + .14, .1, .16, cx, wy1 + .02, .02); K.box(bw, frame, ww + .2, .08, .3, cx, wy0 - .02, .08);
      [-1, 0, 1].forEach(k => K.box(bw, frame, .07, wy1 - wy0, .1, cx + k * ww / 2, (wy0 + wy1) / 2, .02)); K.box(bw, frame, ww, .05, .08, cx, wy0 + (wy1 - wy0) * .72, .02);
    });
    const ceil = K.grp(Wd.scene, 0, sh.h, 0); ps2lQuad(K, ceil, ps2lSurf(K, 'rough_wood', '#b8a890', 3, 2.5), sh.w + .4, sh.d + .4, 0, 0, 0, { rx: Math.PI / 2, recv: false });
    for (let x = -5; x <= 5; x += 2.5) K.box(ceil, '#4a3424', .2, .26, sh.d, x, -.13, 0, { cast: false });
    K.box(ceil, '#3e2c1e', sh.w, .3, .26, 0, -.15, 0, { cast: false });
    // outside the windows: the meadow, pines, the sky dome
    // a short strip of real ground under the windows; past it the photographic dome is the meadow and the mountains
    ps2lQuad(K, Wd.scene, ps2lSurf(K, 'leafy_grass', '#b8bca4', 12, 2), 60, 8, 0, -.02, B - 4.2, { rx: -Math.PI / 2, step: 2 });
    ps2lProp(K, Wd.scene, 'shrub_01', -1.5, B - 2.4, .4, { h: .8, solid: false }); ps2lProp(K, Wd.scene, 'shrub_01', 5.5, B - 2.8, 2, { h: 1, solid: false });
    ps2lSky(K, 'sky_alps_field', Math.PI * .1, -1.2);
    // furniture: masonry heater + bookshelf on the left, lounge (rug, sofa, armchairs, coffee table), desks on the right
    ps2lProp(K, S, 'scandinavian_masonry_heater', L + .55, -2.2, Math.PI / 2, { h: 2.3 });
    ps2lProp(K, S, 'wooden_bookshelf_worn', L + .3, 1.4, Math.PI / 2, { h: 2.0 }) || s3SetF(K, S, 'bookshelf', L + .3, 1.4, Math.PI / 2);
    ps2lProp(K, S, 'rockingchair_01', L + 1.6, -.6, Math.PI / 2 + .5, { h: 1.05 });
    const rug = K.grp(S, -2.2, 0, 2.2); K.box(rug, s3CutSurf(K, 'rug', '#7a3e30', 1, 1), 3.2, .02, 2.2, 0, .05, 0, { cast: false });
    ps2lProp(K, S, 'sofa_01', -2.2, 3.9, Math.PI, { h: .85 }) || s3CutSofa(K, S, -2.2, 3.9, Math.PI, '#5a5e58', 2.2, 'couch');
    [[-2.6, 4.0], [-1.8, 4.0]].forEach(([sx, sz]) => s3Seat(Wd, sx, sz - .1, Math.PI, .45, { place: 'couch' }));
    ps2lProp(K, S, 'armchair_01', -4.1, 2.2, Math.PI / 2, { h: .9 }); s3Seat(Wd, -4.05, 2.2, Math.PI / 2, .45, { place: 'couch' });
    ps2lProp(K, S, 'coffee_table_round_01', -2.2, 2.2, 0, { h: .45 });
    ps2lProp(K, S, 'lantern_chandelier_01', 0, 0, 0, { h: 1.0, solid: false, y: sh.h - 1.0, cast: false });
    ps2lProp(K, S, 'potted_plant_01', R - .6, B + .6, 0, { h: 1.3 }); ps2lProp(K, S, 'potted_plant_02', L + .6, B + .7, 0, { h: .9 });
    ps2lProp(K, S, 'side_table_01', -.9, 3.9, 0, { h: .55 });
    ps2lProp(K, S, 'vintage_suitcase', R - .8, F - .8, .4, { h: .55 }); ps2lProp(K, S, 'cardboard_box_01', R - 1.6, F - .6, -.2, { h: .4 });
    ps2lDesk(K, S, R - .6, -2.3, -Math.PI / 2, 'desks', 0); ps2lDesk(K, S, R - .6, -.5, -Math.PI / 2, 'desks', 1);   // against the right wall: typists face the wall, the room sees screens and profiles
    ps2lProp(K, S, 'fancy_picture_frame_01', R - .04, 2.4, -Math.PI / 2, { h: .8, y: 1.3, solid: false, cast: false });
    // light: daylight from the windows, warm practicals, soft occlusion along the walls
    Wd.cutKeyDir = [.35, .7, -.6];
    s3CutGlow(K, s3CutDeco(K, bw), 0, 1.9, .1, 11, 2.4, 'rgba(255,240,220,.12)', null);
    s3CutAO(K, sh);
    s3CutBlob(K, S, -2.2, 3.9, 2.8, 1.4); s3CutBlob(K, S, R - .9, -1.4, 1.8, 4.2); s3CutBlob(K, S, L + .6, -2.2, 1.6, 2.4);
    { const pl = new T3.PointLight(new T3.Color('#ffd6a0'), night ? 2.2 : .9, 9, 2); pl.position.set(0, sh.h - 1.2, 0); pl.castShadow = false; Wd.scene.add(pl); }
    sh.done();
    if (Wd.scene.fog) { Wd.scene.fog.near = 30; Wd.scene.fog.far = 260; Wd.scene.fog.color && Wd.scene.fog.color.set(night ? '#1c2234' : '#c8d2da'); }
    Wd.scene.background = new T3.Color(night ? '#1c2234' : '#b8c8d8');
    P('speaker spot', [0, .9], .25, { aliases: ['center', 'middle', 'room', 'lodge', 'living room', 'hearth room'], r: 3, view: .35 });
    const dk = P('desks', [R - 2.0, -1.4], Math.PI / 2, { aliases: ['desk', 'monitors', 'computers', 'screens', 'trading', 'work', 'workstations', 'terminal'], r: 2.6, view: .4 });
    stand(dk, [[R - 2.4, -3.2, Math.PI * .3], [R - 2.4, .6, Math.PI * .7]]);
    P('window', [0, B + 1.4], Math.PI, { aliases: ['windows', 'view', 'meadow', 'mountains', 'glass'], r: 3.5, view: .1 });
    P('heater', [L + 1.6, -2.2], -Math.PI / 2, { aliases: ['fireplace', 'fire', 'stove', 'hearth'], view: .8 });
    P('couch', [-2.2, 3.0], 0, { aliases: ['sofa', 'lounge', 'rug', 'coffee table', 'armchair'], r: 3, view: -.3 });
    P('bookshelf', [L + 1.3, 1.4], -Math.PI / 2, { aliases: ['books', 'shelf'], view: .6 });
    P('door', [R - 1.4, F - 1.2], 0, { aliases: ['entrance', 'luggage', 'bags', 'entry'], r: 2.5, view: .4 });
    return { home: [0, 1.6], yaw: Math.PI, lanes: { kind: 'loop', xs: [-3, 3], zs: [.8, 1.4], y: 0 } };
  };

  S3SET_BUILD.ps2_lodge_exterior = (K, set) => {
    const { Wd, P, stand } = s3SetCtx(K, set), T3 = K.T3, sc = Wd.scene, S = K.grp(sc), night = Wd.tod.stars;
    ps2lQuad(K, S, ps2lSurf(K, 'leafy_grass', '#b8bca4', 240, 240), 900, 900, 0, 0, 0, { rx: -Math.PI / 2, step: 3 });
    // gravel path from the porch toward the lens
    ps2lQuad(K, S, ps2lSurf(K, 'gravel_road', '#d8d0c4', 1.2, 8), 2.4, 18, .5, .012, 1, { rx: -Math.PI / 2, step: 1, ry: 0 });
    // the lodge: plank siding, a tiled gable roof, windows (warm inside), a porch with posts
    const lg = K.grp(S, 0, 0, -9), lw = 11, ld = 7, lh = 3.4, side = ps2lSurf(K, 'weathered_plank_siding', '#e8dccc', 4, 1.4), sideS = ps2lSurf(K, 'weathered_plank_siding', '#e8dccc', 2.6, 1.4);
    K.box(lg, '#5a4434', lw, lh, ld, 0, lh / 2, 0);
    ps2lQuad(K, lg, side, lw, lh, 0, lh / 2, ld / 2 + .01); ps2lQuad(K, lg, sideS, ld, lh, lw / 2 + .01, lh / 2, 0, { ry: Math.PI / 2 }); ps2lQuad(K, lg, sideS, ld, lh, -lw / 2 - .01, lh / 2, 0, { ry: -Math.PI / 2 });
    K.box(lg, ps2lSurf(K, 'stacked_stone_wall', '#d8d4cc', 6, .4), lw + .2, .5, ld + .2, 0, .25, 0);
    const roofM = ps2lSurf(K, 'grey_roof_tiles', '#c8c4c0', 5, 2.2), rl = Math.hypot(ld / 2 + .6, 2.1);
    [1, -1].forEach(sd => { const r = ps2lQuad(K, lg, roofM, lw + 1.2, rl, 0, lh + 1.05, sd * (ld / 4 + .15), { rx: 0, step: 1 }); r.rotation.set(-sd * (Math.PI / 2 - Math.atan2(ld / 2 + .6, 2.1)), sd > 0 ? 0 : Math.PI, 0); r.material.side = T3.DoubleSide; r.castShadow = true; });
    [1, -1].forEach(sd => { const ge = new T3.BufferGeometry(); ge.setAttribute('position', new T3.Float32BufferAttribute([-ld / 2, 0, 0, ld / 2, 0, 0, 0, 2.1, 0], 3)); ge.setAttribute('uv', new T3.Float32BufferAttribute([0, 0, 2.6, 0, 1.3, .9], 2)); ge.setAttribute('normal', new T3.Float32BufferAttribute([0, 0, 1, 0, 0, 1, 0, 0, 1], 3));
      const m = new T3.Mesh(ge, sideS); m.position.set(sd * (lw / 2 + .01), lh, 0); m.rotation.y = sd * Math.PI / 2; m.material.side = T3.DoubleSide; m.userData.live = 1; lg.add(m); });
    const glow = K.M(night ? '#ffc070' : '#e8c890', { basic: true });
    [-3.6, -1.6, 2.2, 4.0].forEach(x => { K.box(lg, '#2e221a', 1.2, 1.5, .12, x, 1.75, ld / 2 + .03); K.box(lg, glow, 1.02, 1.32, .02, x, 1.75, ld / 2 + .1, { cast: false }); K.box(lg, '#2e221a', .06, 1.32, .04, x, 1.75, ld / 2 + .12); K.box(lg, '#2e221a', 1.02, .06, .04, x, 1.75, ld / 2 + .12); });
    K.box(lg, '#3e2c1e', 1.1, 2.2, .1, .3, 1.1, ld / 2 + .04); K.box(lg, '#c9a86a', .06, .06, .06, .7, 1.05, ld / 2 + .1);
    const porch = K.grp(lg, 0, 0, ld / 2); K.box(porch, ps2lSurf(K, 'brown_planks_05', '#e0d4c4', 3, 1), lw - 1, .3, 2.2, 0, .15, 1.1);
    [-4.6, -1.6, 1.6, 4.6].forEach(x => K.box(porch, '#4a3626', .16, 2.6, .16, x, 1.45, 2.05)); K.box(porch, '#4a3626', lw - .8, .2, .2, 0, 2.8, 2.05);
    K.box(porch, roofM, lw - .4, .08, 2.6, 0, 2.95, 1.1, { rx: -.12 });
    ps2lProp(K, porch, 'rockingchair_01', -3.2, 1.2, .3, { h: 1.05, solid: false });
    s3Reg(Wd, lg, { solid: true });
    // the meadow: boulders, mossy rocks, shrubs, pines; the sky dome
    [[-6, -2, 1.3, .3], [7, 1, .9, 2.1], [-9, 6, 1.6, 4], [10, -5, 1.4, 1]].forEach(([x, z, h, ry]) => ps2lProp(K, S, 'boulder_01', x, z, ry, { h }));
    [[-4, 4, 2.4, 1], [6, 6, 2, 2.6]].forEach(([x, z, w, ry]) => ps2lProp(K, S, 'rock_moss_set_01', x, z, ry, { w, solid: false }));
    [[-6.2, -6.6, .9], [6.4, -6.4, 1.0], [-3.2, -5.4, .7], [4.6, -5.6, .8], [-8.6, -3, 1.1], [9, -2.2, .9]].forEach(([x, z, h], i) => ps2lProp(K, S, 'shrub_01', x, z, i * 1.3, { h, solid: false }));
    for (let i = 0; i < 26; i++) { const a = -1.2 + i / 25 * 2.4 + ((s3hash('ea' + i) % 100) / 100 - .5) * .1, rr = 48 + (s3hash('er' + i) % 100) / 100 * 30; s3CutPine(K, S, Math.sin(a) * rr, -Math.cos(a) * rr - 4, 2.4 + (i % 4) * .45); }
    ps2lSky(K, 'sky_alps_field', Math.PI * .1);
    Wd.cutKeyDir = [.45, .7, .55];
    if (sc.fog) { sc.fog.near = 28; sc.fog.far = 220; sc.fog.color && sc.fog.color.set(night ? '#1c2234' : '#c4ccd4'); }
    sc.background = new T3.Color(night ? '#1c2234' : '#b8c8d8');
    Wd.groundY = () => 0;
    const md = P('meadow', [0, 4], 0, { aliases: ['field', 'outside', 'outdoors', 'grass', 'yard', 'mountains', 'view'], r: 6, view: .2 });
    stand(md, [[-3, 3, .3], [3, 5, -.4], [-1.5, 7, 0]]);
    P('lodge', [0, -3.6], Math.PI, { aliases: ['cabin', 'house', 'porch', 'front door', 'building'], r: 4, view: .4 });
    P('path', [.5, 1], Math.PI, { aliases: ['gravel', 'walkway', 'trail'], r: 3 });
    return { home: [0, 3], yaw: Math.PI, lanes: { kind: 'loop', xs: [-5, 5], zs: [2, 4], y: 0 } };
  };
}
