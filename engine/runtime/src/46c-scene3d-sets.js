// ---------- scene3d sets: town kit (houses, shops, town hall, plaza, bus stop, street furniture), interior room kit, sky, weather ----------
// Every kit object is built at the origin facing +z, baked into one mesh per material, then placed. Buildings register an
// axis-aligned box: the camera is never put inside one, and any that stand between the camera and its subject are hidden.
function s3Reg(Wd, grp, o = {}) {
  grp.updateMatrixWorld(true);
  const b = new Wd.T3.Box3().setFromObject(grp);
  // solids (camera keep-out) use the building core when given; the occluder box (hidden when in the way) is the whole group
  if (o.solid !== false) Wd.solids.push(o.core ? new Wd.T3.Box3(new Wd.T3.Vector3(o.core.cx - o.core.hx, 0, o.core.cz - o.core.hz), new Wd.T3.Vector3(o.core.cx + o.core.hx, b.max.y, o.core.cz + o.core.hz)) : b);
  if (o.occ !== false) Wd.occ.push({ box: b, obj: grp });
  return b;
}
function s3Place(Wd, name, o) {
  const p = { name, kind: o.kind || name, p: o.p, face: o.face ?? 0, view: o.view ?? null, r: o.r ?? 3, spots: o.spots || {}, aliases: (o.aliases || []).map(s3n), y: o.y ?? 0 };
  Wd.places[s3n(name)] = p; Wd.placeList.push(p); return p;
}
function s3Seat(Wd, x, z, yaw, h = .46, o = {}) { Wd.seats.push({ p: [x, z], yaw, h, lie: !!o.lie, place: o.place || null, id: Wd.seats.length }); }
// local (kit) point → world for an object at (ox, oz) rotated ry
const s3L2W = (ox, oz, ry, lx, lz) => [ox + lx * Math.cos(ry) + lz * Math.sin(ry), oz - lx * Math.sin(ry) + lz * Math.cos(ry)];

function s3Win(K, p, x, y, z, w, h, lit, o = {}) {
  const pal = K.pal, Wd = K.Wd;
  K.box(p, pal.trim, w + .16, h + .16, .06, x, y, z, { cast: false });
  K.box(p, lit ? Wd.winLit : Wd.winDark, w, h, .06, x, y, z + .03, { basic: !!lit, cast: false });
  K.box(p, pal.trim, w, .05, .05, x, y + (o.bar ? 0 : 0), z + .065, { cast: false });
  K.box(p, pal.trim, .05, h, .05, x, y, z + .065, { cast: false });
  K.box(p, pal.trim, w + .3, .08, .2, x, y - h / 2 - .1, z + .08, { cast: false });
  if (o.shutters) [1, -1].forEach(sd => K.box(p, o.shutters, .28, h + .1, .05, x + sd * (w / 2 + .25), y, z + .03, { cast: false }));
}
function s3Tree(K, p, x, z, o = {}) {
  const pal = K.pal, r = rng(s3hash(`tree${x},${z}`)), g = K.grp(p, x, 0, z), s = o.s || (.85 + r() * .35);
  const kind = o.kind || (pal === S3_WORLDS.snow || r() < .25 ? 'pine' : 'round');
  K.cyl(g, pal.trunk, .13 * s, 1.5 * s, 0, .75 * s, 0, 6);
  if (kind === 'pine') [0, 1, 2].forEach(i => K.cone(g, pal.leaf[(i + (r() * 3 | 0)) % pal.leaf.length], (1.05 - i * .25) * s, 1.3 * s, 0, (1.7 + i * .75) * s, 0, 7));
  else { const c = pal.leaf[r() * pal.leaf.length | 0]; K.ico(g, c, .95 * s, 0, 2.15 * s, 0); K.ico(g, s3dark(c, .06), .7 * s, .45 * s, 2.55 * s, .2 * s); K.ico(g, s3mix(c, '#ffffff', .08), .62 * s, -.45 * s, 2.4 * s, -.3 * s); }
  s3Bake(K, g); s3Reg(K.Wd, g, { solid: false }); return g;
}
function s3Bench(K, p, x, z, ry, o = {}) {
  const g = K.grp(p, x, o.y || 0, z, ry), wood = K.pal.wood, met = K.pal.metal;
  K.box(g, wood, 1.7, .08, .5, 0, .44, 0); K.box(g, wood, 1.7, .4, .07, 0, .72, -.24); [1, -1].forEach(sd => { K.box(g, met, .07, .44, .46, sd * .75, .22, 0); });
  s3Bake(K, g);
  [-.42, .42].forEach(lx => { const [wx, wz] = s3L2W(x, z, ry, lx, .05); s3Seat(K.Wd, wx, wz, ry, .48 + (o.y || 0), { place: o.place }); });
  return g;
}
function s3Lamp(K, p, x, z, ry) {
  const g = K.grp(p, x, 0, z, ry), met = K.pal.metal, Wd = K.Wd;
  K.cyl(g, met, .06, 3.4, 0, 1.7, 0, 6); K.box(g, met, .08, .08, .6, 0, 3.35, .26); K.box(g, met, .34, .12, .34, 0, 3.3, .55);
  K.box(g, Wd.lit > .4 ? Wd.winLit : '#e8e4d8', .26, .1, .26, 0, 3.2, .55, { basic: Wd.lit > .4, cast: false });
  K.cyl(g, met, .12, .2, 0, .1, 0, 6);
  s3Bake(K, g); return g;
}
function s3Car(K, p, x, z, ry, col) {
  const g = K.grp(p, x, 0, z, ry), glass = K.Wd.winDark;
  K.cham(g, col, 1.75, .62, 3.5, 0, .58, 0); K.cham(g, col, 1.5, .62, 1.9, 0, 1.12, -.25);
  K.box(g, glass, 1.52, .42, .06, 0, 1.15, .72, { cast: false }); K.box(g, glass, 1.52, .42, .06, 0, 1.15, -1.22, { cast: false });
  [1, -1].forEach(sd => { K.box(g, glass, .06, .4, 1.6, sd * .755, 1.14, -.25, { cast: false }); K.box(g, '#fbf3d8', .32, .14, .06, sd * .55, .66, 1.76, { cast: false }); K.box(g, '#d4574e', .3, .12, .06, sd * .58, .7, -1.76, { cast: false }); });
  [[1, 1], [-1, 1], [1, -1], [-1, -1]].forEach(([sx, sz]) => { const w = K.cyl(g, '#2b2630', .34, .26, sx * .8, .34, sz * 1.15, 10); w.rotation.z = Math.PI / 2; });
  s3Bake(K, g); s3Reg(K.Wd, g, { occ: true });
  return g;
}
function s3House(K, o) {
  const pal = K.pal, r = rng(o.seed), Wd = K.Wd;
  const g = K.grp(null), w = o.w, d = o.d, fl = o.floors, h = fl * 2.6 + .3, wall = o.wall, roof = o.roof, door = o.door;
  K.box(g, wall, w, h, d, 0, h / 2, 0); K.box(g, s3dark(wall, .12), w + .08, .3, d + .08, 0, .15, 0);
  const rh = Math.min(2.4, w * .38), roofKind = o.roofKind || (r() < .7 ? 'gable' : 'hip');
  if (roofKind === 'gable') { K.mesh(g, K.G.prism(), roof, w + .55, rh, d + .6, 0, h, 0); K.box(g, wall, w - .1, .01, d - .1, 0, h, 0, { cast: false }); }
  else K.mesh(g, K.G.pyr(), roof, (w + .6) * Math.SQRT2 * .72, rh * .8, (d + .6) * Math.SQRT2 * .72, 0, h, 0);
  if (r() < .6) K.box(g, s3dark(wall, .25), .5, 1.2, .5, w * .25, h + rh * .55, -d * .15);
  const dx = (r() < .5 ? -1 : 1) * w * .22, fz = d / 2;
  K.box(g, pal.trim, 1.15, 2.05, .07, dx, 1.02, fz); K.box(g, door, .92, 1.85, .1, dx, .98, fz + .03); K.box(g, '#f0c43f', .07, .07, .06, dx + .3, .95, fz + .1, { cast: false });
  K.box(g, s3dark(pal.walk, .05), 1.4, .14, .6, dx, .07, fz + .3);
  const shut = r() < .5 ? door : null;
  for (let f = 0; f < fl; f++) {
    const y = 1.45 + f * 2.6;
    const xs = f === 0 ? [-dx * 1.05] : [-w * .25, w * .25];
    xs.forEach(x => s3Win(K, g, x, y + (f === 0 ? .05 : 0), fz + .01, .95, 1.05, s3hash(`${o.seed}w${f}${x}`) % 100 < Wd.lit * 85, { shutters: shut }));
  }
  if (o.side !== false) for (let f = 0; f < fl; f++) [1, -1].forEach(sd => { const wg = K.grp(g, sd * (w / 2 + .01), 0, 0, sd * Math.PI / 2); s3Win(K, wg, 0, 1.45 + f * 2.6, 0, .8, .95, s3hash(`${o.seed}s${f}${sd}`) % 100 < Wd.lit * 60); });
  if (o.number != null) K.sign(g, String(o.number), .34, .26, dx, 2.25, fz + .05, { bg: pal.trim, size: .75 });
  [-1, 1].forEach(sd => { if (r() < .7) K.ico(g, pal.leaf[r() * 3 | 0], .42, sd * w * .38, .3, fz + .55, { sy: .8 }); });
  return { g, h: h + rh, door: [dx, fz + .7] };
}
const S3_SHOP_KIND = n => { const k = s3n(n); return /bak|bread|pastr/.test(k) ? 'bakery' : /fish|sea|sushi/.test(k) ? 'fish' : /caf|coffee|tea/.test(k) ? 'cafe' : /hat|cap/.test(k) ? 'hats' : /book|libr/.test(k) ? 'books' : /flower|florist|garden/.test(k) ? 'flowers' : /ice|cream|gelat/.test(k) ? 'icecream' : /toy/.test(k) ? 'toys' : /pizza/.test(k) ? 'pizza' : 'shop'; };
function s3Shop(K, o) {
  const pal = K.pal, Wd = K.Wd, g = K.grp(null), w = o.w, d = o.d, h = 5.4, wall = o.wall, awn = o.awn, kind = S3_SHOP_KIND(o.name);
  K.box(g, wall, w, h, d, 0, h / 2, 0); K.box(g, s3dark(wall, .14), w + .08, .3, d + .08, 0, .15, 0);
  K.box(g, s3dark(wall, .2), w + .3, .3, d + .3, 0, h + .15, 0);
  const fz = d / 2;
  // shop front: big window, door
  K.box(g, pal.trim, w * .5, 1.9, .07, -w * .18, 1.35, fz); K.box(g, Wd.lit > .3 ? Wd.winLit : Wd.winDark, w * .46, 1.7, .08, -w * .18, 1.35, fz + .02, { basic: Wd.lit > .3, cast: false });
  K.box(g, pal.trim, 1.15, 2.2, .07, w * .3, 1.1, fz); K.box(g, o.door, .95, 2.05, .1, w * .3, 1.05, fz + .03);
  // awning (stripes), sign board with the shop name
  const ag = K.grp(g, 0, 2.95, fz + .02); ag.rotation.x = .38; const n = 7, sw = (w + .2) / n;
  for (let i = 0; i < n; i++) K.box(ag, i % 2 ? pal.trim : awn, sw, .06, 1.5, -w / 2 - .1 + sw * (i + .5), 0, .74);
  K.box(ag, awn, w + .2, .22, .05, 0, -.1, 1.5);
  K.box(g, s3dark(awn, .35), w * .74, .82, .12, 0, 3.75, fz + .06);
  K.sign(g, o.name, w * .7, .7, 0, 3.75, fz + .125, { bg: pal.trim, fg: s3dark(awn, .45), size: .62 });
  // upper floor windows
  [-w * .25, w * .25].forEach((x, i) => s3Win(K, g, x, 4.55, fz + .01, .9, .62, s3hash(`${o.seed}u${i}`) % 100 < Wd.lit * 80));
  // counter in front, with goods
  const cz = fz + 1.28;
  K.box(g, pal.wood, 2.6, .98, .66, 0, .49, cz); K.box(g, s3mix(pal.wood, '#ffffff', .25), 2.85, .08, .82, 0, 1.02, cz);
  K.box(g, awn, 2.62, .2, .02, 0, .8, cz + .34, { cast: false });
  const goods = { bakery: 'baguette', fish: 'fish', cafe: 'cup', hats: 'box', books: 'book', flowers: 'flower', icecream: 'icecream', toys: 'ball', pizza: 'pizza', shop: 'box' }[kind];
  for (let i = 0; i < 4; i++) { const pr = s3Prop(K, goods, { seed: i, alt: i % 2, scale: goods === 'fish' ? .55 : goods === 'box' ? .55 : 1 }); pr.position.set(-.9 + i * .6, 1.08, cz); pr.rotation.y = goods === 'fish' ? Math.PI / 2 : .4; if (goods === 'baguette') { pr.rotation.set(0, Math.PI / 2, -1.3); } g.add(pr); }
  if (kind === 'cafe' || kind === 'bakery') { K.cyl(g, '#fbf7ef', .4, .05, w * .42 + .9, .75, cz + 1.4, 10); K.cyl(g, pal.metal, .04, .75, w * .42 + .9, .375, cz + 1.4, 6); }
  return { g, kind, cz, h: h + .3 };
}
function s3Hall(K, o) {
  const pal = K.pal, Wd = K.Wd, g = K.grp(null), w = 9.5, d = 6.5, h = 5.6, wall = o.wall, stone = pal.stone;
  K.box(g, wall, w, h, d, 0, h / 2, 0); K.box(g, s3dark(wall, .14), w + .1, .4, d + .1, 0, .2, 0); K.box(g, s3dark(wall, .1), w + .4, .35, d + .4, 0, h + .17, 0);
  const fz = d / 2;
  K.box(g, stone, w * .7, .3, 2.2, 0, .15, fz + 1.1); [0, 1, 2].forEach(i => K.box(g, stone, w * .5, .15, .4, 0, .075, fz + 2.4 + i * .0 + (2 - i) * .0 + .2 * i));
  [-1, -.35, .35, 1].forEach(k => K.cyl(g, pal.trim, .22, 3.7, k * w * .3, 2.15, fz + 1.7, 10));
  K.box(g, pal.trim, w * .74, .35, 2.4, 0, 4.15, fz + 1.05); K.mesh(g, K.G.prism(), o.roof, w * .76, 1.3, 2.5, 0, 4.32, fz + 1.05);
  K.box(g, pal.trim, 1.9, 2.8, .07, 0, 1.6, fz); K.box(g, o.door, 1.6, 2.6, .1, 0, 1.5, fz + .03);
  K.sign(g, o.name || 'TOWN HALL', 3.6, .55, 0, 3.55, fz + .06, { bg: pal.trim, fg: '#2b2630', size: .6 });
  [-1, 1].forEach(sd => [1.5, 4.3].forEach((y, i) => s3Win(K, g, sd * w * .33, y, fz + .01, 1.1, 1.3, s3hash('hall' + sd + i) % 100 < Wd.lit * 90)));
  // clock tower with a real clock face (time from set.clock, default 10:10)
  const tg = K.grp(g, 0, h, -.6);
  K.box(tg, wall, 2.6, 3.2, 2.6, 0, 1.6, 0); K.mesh(tg, K.G.pyr(), o.roof, 3.3, 2.2, 3.3, 0, 3.2, 0);
  K.mesh(tg, K.G.circ(20), '#fbf7ef', 1.8, 1.8, 1, 0, 1.75, 1.31, { basic: true, cast: false }); K.mesh(tg, K.G.ring(.42, 20), '#2b2630', 1.86, 1.86, 1, 0, 1.75, 1.315, { basic: true, cast: false });
  const [hh_, mm_] = String(o.clock || '10:10').split(':').map(x => +x || 0);
  const hand = (len, wd, ang) => { const hg = K.grp(tg, 0, 1.75, 1.33); hg.rotation.z = -ang; K.box(hg, '#2b2630', wd, len, .02, 0, len / 2 - .05, 0, { basic: true, cast: false }); return hg; };
  hand(.5, .09, ((hh_ % 12) + mm_ / 60) / 12 * TAU); hand(.78, .06, mm_ / 60 * TAU);
  const fl = K.grp(g, w * .38, h + .2, -d * .3); K.cyl(fl, pal.metal, .04, 3, 0, 1.5, 0, 6);
  return { g, w, d, h, flagPole: fl };
}
function s3BusStop(K, p, x, z, ry) {
  const pal = K.pal, g = K.grp(p, x, .08, z, ry);
  K.box(g, pal.metal, 3.3, .12, 1.4, 0, 2.35, 0); [1, -1].forEach(sd => K.box(g, pal.metal, .1, 2.3, .1, sd * 1.5, 1.15, -.55));
  K.box(g, pal.glass, 3.0, 1.8, .05, 0, 1.25, -.6, { cast: false }); K.box(g, pal.metal, 3.1, .08, .08, 0, .35, -.6);
  K.box(g, pal.awn[1], 1.0, 1.3, .06, -.8, 1.35, -.56, { cast: false });
  K.sign(g, 'BUS', .62, .62, -.8, 1.35, -.52, { bg: pal.awn[1], fg: '#ffffff', size: .55 });
  K.cyl(g, pal.metal, .05, 2.8, 2.0, 1.4, .2, 6); K.mesh(g, K.G.circ(16), pal.awn[1], .7, .7, 1, 2.0, 2.6, .24, { basic: true, cast: false }); K.sign(g, 'BUS', .5, .26, 2.0, 2.6, .25, { bg: pal.awn[1], fg: '#ffffff', size: .8, basic: true });
  s3Bake(K, g); s3Reg(K.Wd, g, { solid: false });
  s3Bench(K, p, ...s3L2W(x, z, ry, .4, -.15), ry, { y: .08, place: 'bus_stop' });
  return g;
}
function s3Fountain(K, p, x, z) {
  const pal = K.pal, g = K.grp(p, x, .08, z);
  K.cyl(g, pal.stone, 1.8, .55, 0, .27, 0, 14); K.cyl(g, K.pal.water, 1.55, .06, 0, .5, 0, 14, { cast: false });
  K.cyl(g, pal.stone, .26, 1.3, 0, .9, 0, 8); K.cyl(g, pal.stone, .7, .2, 0, 1.55, 0, 10); K.cyl(g, K.pal.water, .6, .05, 0, 1.64, 0, 10, { cast: false });
  s3Bake(K, g); s3Reg(K.Wd, g, { occ: false });
  const jet = K.cone(g, s3mix(K.pal.water, '#ffffff', .5), .12, .5, 0, 1.9, 0, 6, { cast: false }); jet.userData.live = 1;
  K.Wd.anims.push(t => { const s = 1 + .12 * Math.sin(t * TAU / K.Wd.per(.9)); jet.scale.set(.24 * s, .5 / s, .24 * s); });
  return g;
}
function s3Hills(K, sc) {
  const T = K.Wd.tod, r = rng(K.Wd.seed * 13 + 1), far = T.far, near = s3mix(far, K.pal.grass, .45);
  for (let i = 0; i < 26; i++) { const a = i / 26 * TAU + r() * .2, R = 95 + r() * 25, s = 18 + r() * 22; K.mesh(sc, K.G.ico(0), i % 2 ? far : s3mix(far, T.sky, .25), s * 2, s * (.55 + r() * .4), s * 2, Math.sin(a) * R, -2, Math.cos(a) * R, { basic: true, cast: false, recv: false, ry: r() * 3 }); }
  for (let i = 0; i < 18; i++) { const a = i / 18 * TAU + r() * .3, R = 68 + r() * 10, s = 9 + r() * 9; K.mesh(sc, K.G.ico(0), near, s * 2, s * (.5 + r() * .35), s * 2, Math.sin(a) * R, -1.5, Math.cos(a) * R, { basic: true, cast: false, recv: false, ry: r() * 3 }); }
  if (T.clouds) for (let i = 0; i < 9; i++) { const cg = K.grp(sc, (r() - .5) * 160, 26 + r() * 10, (r() - .5) * 160); for (let k = 0; k < 4; k++) K.mesh(cg, K.G.ico(0), T.clouds, 7 - k, 4 - k * .5, 5 - k * .6, (k - 1.5) * 3.2, Math.sin(k) * .6, (r() - .5) * 2, { basic: true, cast: false, recv: false }); }
  if (T.stars) { const geo = K.G.box(), m = new K.T3.InstancedMesh(geo, K.M('#f4f0dc', { basic: true }), 160), mx = new K.T3.Matrix4(); for (let i = 0; i < 160; i++) { const a = r() * TAU, e = .12 + r() * 1.2, R = 160, s = .35 + r() * .5; mx.makeScale(s, s, s).setPosition(Math.sin(a) * Math.cos(e) * R, Math.sin(e) * R, Math.cos(a) * Math.cos(e) * R); m.setMatrixAt(i, mx); } m.frustumCulled = false; sc.add(m);
    K.mesh(sc, K.G.circ(20), '#f5efd8', 12, 12, 1, -60, 70, -110, { basic: true, cast: false, recv: false }).lookAt(0, 0, 0); }
}

function s3SetTown(K, set) {
  const Wd = K.Wd, pal = K.pal, sc = Wd.scene, r = rng(Wd.seed * 31 + 7), X = 52;
  const statics = K.grp(sc);
  K.box(statics, pal.grass, 400, .1, 400, 0, -.05, 0, { cast: false });
  K.box(statics, pal.road, 2 * X + 30, .02, 6, 0, .01, 0, { cast: false });
  for (let x = -X; x <= X; x += 3.2) K.box(statics, pal.mark, 1.5, .01, .14, x, .025, 0, { cast: false });
  [1, -1].forEach(sd => {
    K.box(statics, pal.walk, 2 * X + 30, .08, 2.3, 0, .04, sd * 4.15, { cast: false });
    K.box(statics, pal.curb, 2 * X + 30, .11, .16, 0, .055, sd * 3.06, { cast: false });
    for (let x = -X; x <= X; x += 1.6) K.box(statics, s3dark(pal.walk, .07), .035, .005, 2.3, x, .082, sd * 4.15, { cast: false });
  });
  [-27, 27].forEach(cx => { for (let k = -2; k <= 2; k++) K.box(statics, pal.mark, 2.2, .012, .5, cx, .026, k * 1.15, { cast: false }); });
  // plaza (south centre)
  K.box(statics, pal.stone, 15, .08, 9.4, 0, .04, -10, { cast: false });
  for (let i = -7; i <= 7; i += 1.5) K.box(statics, s3dark(pal.stone, .06), .035, .005, 9.4, i, .082, -10, { cast: false });
  s3Bake(K, statics);
  Wd.groundY = (x, z) => { const az = Math.abs(z); let y = 0; if (Math.abs(x) < X + 15) y = Math.max(y, .08 * sst((az - 3.0) / .14) * (1 - sst((az - 5.3) / .1))); if (Math.abs(x) < 7.5 && z < -5 && z > -14.8) y = .08; return y; };
  s3Hills(K, sc);
  // lots
  const shops = asArr(set.shops != null ? set.shops : ['Bakery', 'Fish Market', 'Hat Shop', 'Café']).map(String);
  const north = [[-48, 'house'], [-40, 'house'], [-32, 'house'], [-24, 'home'], [-16, 'shop0'], [-8, 'house'], [0, 'hall'], [8, 'shop1'], [16, 'house'], [24, 'shop2'], [32, 'house'], [40, 'house'], [48, 'house']];
  const south = [[-48, 'house'], [-40, 'house'], [-32, 'house'], [-24, 'house'], [-16, 'house'], [16, 'shop3'], [24, 'house'], [32, 'house'], [40, 'house'], [48, 'house']];
  let num = 1;
  const lot = (x, side, kind) => {
    const ry = side > 0 ? Math.PI : 0, rr = rng(s3hash(`${Wd.seed}lot${x}${side}`)), front = 6.3;
    if (kind.startsWith('shop')) {
      const name = shops[+kind.slice(4)];
      if (name == null) kind = 'house';
      else {
        const w = 6.4, d = 6, o = s3Shop(K, { name, w, d, wall: pick2(pal.walls, x * 3 + side), awn: pal.awn[+kind.slice(4) % pal.awn.length], door: pick2(pal.doors, x + 1), seed: x * 7 + side });
        o.g.position.set(x, 0, side * (front + d / 2)); o.g.rotation.y = ry; sc.add(o.g); s3Bake(K, o.g); s3Reg(Wd, o.g, { core: { cx: x, cz: side * (front + d / 2), hx: w / 2, hz: d / 2 } });
        const at = (lx, lz) => s3L2W(x, side * (front + d / 2), ry, lx, lz);
        const keeper = at(0, d / 2 + .42), cust = at(0, d / 2 + 2.25);
        const pl = s3Place(Wd, name, { kind: 'shop', p: cust, face: ry + Math.PI, view: side > 0 ? Math.PI : 0, r: 4, aliases: [o.kind, o.kind === 'bakery' ? 'bread' : o.kind, 'shop', 'store', 'counter'],
          spots: { keeper: { p: keeper, face: ry }, front: { p: cust, face: ry + Math.PI }, queue: [{ p: at(1.2, d / 2 + 2.5), face: ry + Math.PI - .45 }, { p: at(2.35, d / 2 + 2.65), face: ry + Math.PI - .55 }], counter: { p: at(0, d / 2 + 1.28), y: 1.06 } } });
        pl.sign = name; return;
      }
    }
    if (kind === 'hall') {
      const o = s3Hall(K, { wall: pal.wall2 || pal.walls[0], roof: pal.roofs[1], door: pal.doors[0], clock: set.clock, name: set.hall });
      o.g.position.set(x, 0, side * (front + 3.25)); o.g.rotation.y = ry; sc.add(o.g); s3Bake(K, o.g); s3Reg(Wd, o.g, { core: { cx: x, cz: side * (front + 3.25), hx: 4.2, hz: 3.25 } });
      const flag = K.box(sc, pal.awn[0], 1.2, .7, .04, 0, 0, 0, { cast: false }); flag.userData.live = 1;
      const fp = o.flagPole.getWorldPosition(new K.T3.Vector3());
      Wd.anims.push(t => { flag.position.set(fp.x + .62 * Math.cos(.25 * Math.sin(t * TAU / Wd.per(1.7))), fp.y + 2.6, fp.z + .62 * Math.sin(.25 * Math.sin(t * TAU / Wd.per(1.7)))); flag.rotation.y = -.25 * Math.sin(t * TAU / Wd.per(1.7)); });
      const at = (lx, lz) => s3L2W(x, side * (front + 3.25), ry, lx, lz);
      s3Place(Wd, set.hall || 'town hall', { kind: 'hall', p: at(0, 3.25 + 3.4), face: ry + Math.PI, view: side > 0 ? Math.PI : 0, r: 5.5, aliases: ['hall', 'townhall', 'council', 'mayor', 'cityhall', 'clock', 'steps'], spots: { steps: { p: at(0, 3.25 + 2.0), face: ry } } });
      return;
    }
    const fl = rr() < .55 ? 2 : 1, w = 5.2 + rr() * 1.4, d = 4.8 + rr() * .8;
    const o = s3House(K, { w, d, floors: fl, wall: pick2(pal.walls, Math.floor(rr() * 97)), roof: pick2(pal.roofs, Math.floor(rr() * 89)), door: pick2(pal.doors, Math.floor(rr() * 83)), seed: s3hash(`${x}h${side}`), number: kind === 'home' ? 12 : (num++ % 9 === 0 ? null : num) });
    o.g.position.set(x, 0, side * (front + d / 2)); o.g.rotation.y = ry; sc.add(o.g); s3Bake(K, o.g); s3Reg(Wd, o.g, { core: { cx: x, cz: side * (front + d / 2), hx: w / 2, hz: d / 2 } });
    if (kind === 'home') { const p = s3L2W(x, side * (front + d / 2), ry, o.door[0], o.door[1] + .6); s3Place(Wd, 'home', { kind: 'home', p, face: ry + Math.PI, view: side > 0 ? Math.PI : 0, r: 3.5, aliases: ['house', 'myhouse', 'door', 'homes'] }); }
  };
  north.forEach(([x, k]) => lot(x, 1, k)); south.forEach(([x, k]) => lot(x, -1, k));
  // second row of simple blocks so wide shots never look into a void
  for (let x = -52; x <= 52; x += 7.5) [1, -1].forEach(sd => { const rr = rng(s3hash(`back${x}${sd}`)); const o = s3House(K, { w: 5 + rr() * 2, d: 5, floors: 1 + (rr() < .5), wall: pick2(pal.walls, Math.floor(rr() * 50)), roof: pick2(pal.roofs, Math.floor(rr() * 50)), door: pal.doors[0], seed: s3hash(`b${x}${sd}`), side: false }); o.g.position.set(x + rr() * 2, 0, sd * (20 + rr() * 3)); o.g.rotation.y = sd > 0 ? Math.PI : 0; sc.add(o.g); s3Bake(K, o.g); s3Reg(Wd, o.g); });
  // plaza: fountain, benches, trees, flower beds
  s3Fountain(K, sc, 0, -10.2);
  [[0, -6.3, Math.PI], [-4.2, -10.2, Math.PI / 2], [4.2, -10.2, -Math.PI / 2], [0, -14.1, 0]].forEach(([bx, bz, ry]) => s3Bench(K, sc, bx, bz, ry, { y: .08, place: 'plaza' }));
  [[-6, -6.6], [6, -6.6], [-6, -13.6], [6, -13.6]].forEach(([tx, tz]) => s3Tree(K, sc, tx, tz, { kind: 'round' }));
  [[-3.4, -13.7], [3.4, -13.7], [-6.2, -10.2], [6.2, -10.2]].forEach(([fx, fz], i) => { const g = K.grp(sc, fx, .08, fz); K.box(g, s3dark(pal.stone, .2), 1.6, .3, .8, 0, .15, 0); for (let k = 0; k < 5; k++) K.ico(g, pick2(['#e98a9a', '#f6d55c', '#fbf7ef', '#c7a2c9'], k + i), .14, -.6 + k * .3, .38, (k % 2 - .5) * .3); K.ico(g, pal.leaf[1], .3, 0, .3, 0, { sx: 2.2, sy: .6 }); s3Bake(K, g); });
  s3Place(Wd, set.plaza || 'plaza', { kind: 'plaza', p: [0, -7.4], face: Math.PI, view: 0, r: 6, aliases: ['square', 'townsquare', 'fountain', 'park', 'center', 'centre', 'crowd'], y: .08,
    spots: { fountain: { p: [0, -7.9], face: Math.PI } } });
  // bus stop, street furniture, trees, lamps, parked cars
  s3BusStop(K, sc, -16, -4.95, 0);
  s3Place(Wd, 'bus stop', { kind: 'bus_stop', p: [-15.4, -4.0], face: 0, view: 0, r: 3.5, aliases: ['bus', 'busstop', 'stop', 'station'], y: .08 });
  s3Place(Wd, 'street', { kind: 'street', p: [0, 3.5], face: 0, view: Math.PI, r: 9, aliases: ['road', 'town', 'main', 'mainstreet', 'sidewalk', 'everyone', 'everybody', 'outside'] });
  s3Place(Wd, 'crosswalk', { kind: 'crosswalk', p: [27, 0], face: 0, view: Math.PI / 2, r: 4, aliases: ['crossing', 'zebra'] });
  for (let x = -44; x <= 44; x += 8) [1, -1].forEach(sd => { if (sd < 0 && Math.abs(x) < 9) return; if (r() < .8) s3Tree(K, sc, x + 4 + (r() - .5), sd * 5.85); });
  for (let x = -42; x <= 42; x += 12) [1, -1].forEach(sd => { if (Math.abs(x + 16) < 3 && sd < 0) return; s3Lamp(K, sc, x, sd * 3.45, sd > 0 ? Math.PI : 0); });
  [[-6, 1], [12, 1], [20, -1], [-28, -1], [34, 1]].forEach(([bx, sd]) => s3Bench(K, sc, bx, sd * 5.0, sd > 0 ? Math.PI : 0, { y: .08, place: 'street' }));
  const carCols = [pal.awn[0], pal.awn[1], pal.awn[2], pal.cloth[5], pal.walls[1], pal.awn[3]];
  [[-36, 1], [-4.5, 1], [19, 1], [-22, -1], [12, -1], [36, -1], [44, 1]].forEach(([cx, sd], i) => s3Car(K, sc, cx, sd * 2.25, sd > 0 ? -Math.PI / 2 : Math.PI / 2, carCols[i % carCols.length]));
  // one car drives through town on a fixed (loop-snapped) period: life in the background, and a 'vehicle' sound event
  if (set.traffic !== false) { const ns = Wd.solids.length, no = Wd.occ.length, mc = s3Car(K, sc, 0, -1.45, Math.PI / 2, carCols[3 % carCols.length]); Wd.solids.length = ns; Wd.occ.length = no;
    const veh = { P: Wd.per(17), ph: .23, x0: -62, x1: 62, z: -1.45 }; Wd.vehicles = [veh]; Wd.movers = [mc];
    Wd.anims.push(t => { mc.position.x = veh.x0 + (veh.x1 - veh.x0) * frac(t / veh.P + veh.ph); }); }
  [[-11, 5.0, 'trash'], [3.5, -5.0, 'hydrant'], [13, 5.0, 'mail'], [-30, -5.0, 'trash'], [29, 5.0, 'hydrant']].forEach(([x, z, k]) => { const g = K.grp(sc, x, .08, z); if (k === 'trash') { K.cyl(g, pal.metal, .3, .9, 0, .45, 0, 8); K.cyl(g, s3dark(pal.metal, .2), .33, .08, 0, .92, 0, 8); } else if (k === 'hydrant') { K.cyl(g, '#d4574e', .16, .6, 0, .3, 0, 8); K.sph(g, '#d4574e', .17, 0, .62, 0); K.box(g, '#d4574e', .42, .1, .1, 0, .4, 0); } else { K.cyl(g, pal.metal, .05, 1.0, 0, .5, 0, 6); K.cham(g, pal.awn[1], .45, .4, .6, 0, 1.15, 0); } s3Bake(K, g); });
  Wd.lanes = { kind: 'loop', xs: [-21, 27], zs: [3.75, 4.55], y: .08 };
  Wd.home = Wd.places.street.p;
}

// ---------- interior rooms (story sets) and dioramas (a cutaway room on a slab) ----------
function s3Furn(K, p, kind, x, z, ry, o = {}) {
  const pal = K.pal, Wd = K.Wd, g = K.grp(p, x, o.y || 0, z, ry || 0), wood = pal.wood, dw = s3dark(wood, .25);
  const seat = (lx, lz, yaw, hgt) => { const [wx, wz] = s3L2W(x, z, ry || 0, lx, lz); s3Seat(Wd, wx, wz, (ry || 0) + yaw, hgt + (o.y || 0), { place: o.place }); };
  if (kind === 'bed') { K.box(g, wood, 1.7, .4, 2.6, 0, .2, 0); K.box(g, '#fbf7ef', 1.6, .2, 2.4, 0, .5, .05); K.box(g, o.color || pal.awn[1], 1.64, .22, 1.6, 0, .52, .45); K.cham(g, '#fbf7ef', .9, .2, .45, 0, .66, -.95); K.box(g, wood, 1.8, 1.1, .12, 0, .55, -1.32);
    const [wx, wz] = s3L2W(x, z, ry || 0, 0, -.2); s3Seat(Wd, wx, wz, (ry || 0) + Math.PI, .62, { lie: true, place: o.place }); }
  else if (kind === 'desk') { K.box(g, wood, 1.8, .08, .8, 0, .78, 0); [[1, 1], [-1, 1], [1, -1], [-1, -1]].forEach(([a, b]) => K.box(g, dw, .07, .78, .07, a * .82, .39, b * .34)); K.box(g, dw, .5, .5, .72, .6, .5, 0); }
  else if (kind === 'chair') { K.box(g, o.color || wood, .5, .07, .5, 0, .46, 0); K.box(g, o.color || wood, .5, .55, .06, 0, .76, -.24); [[1, 1], [-1, 1], [1, -1], [-1, -1]].forEach(([a, b]) => K.box(g, dw, .05, .46, .05, a * .21, .23, b * .21)); seat(0, .04, 0, .5); }
  else if (kind === 'couch') { const c = o.color || pal.awn[3]; K.cham(g, c, 2.4, .45, .95, 0, .32, 0); K.cham(g, c, 2.4, .6, .3, 0, .75, -.36); [1, -1].forEach(sd => K.cham(g, c, .3, .55, .95, sd * 1.12, .5, 0)); [-.5, .5].forEach(lx => seat(lx, .12, 0, .55)); }
  else if (kind === 'shelf') { K.box(g, wood, 1.6, 2.0, .38, 0, 1.0, 0); for (let i = 0; i < 4; i++) { K.box(g, s3dark(wood, .3), 1.48, .44, .32, 0, .3 + i * .48, .04); for (let b = 0; b < 6; b++) K.box(g, pick2(pal.awn.concat(pal.cloth), i * 7 + b * 3), .16, .3 + (b % 3) * .04, .26, -.6 + b * .2 + (i % 2) * .05, .24 + i * .48 + (b % 3) * .02, .06); } }
  else if (kind === 'counter') { K.box(g, pal.walls[0], o.w || 3, .9, .7, 0, .45, 0); K.box(g, s3mix(pal.stone, '#ffffff', .3), (o.w || 3) + .06, .06, .76, 0, .93, 0); }
  else if (kind === 'fridge') { K.cham(g, '#f2f2ee', .85, 2.0, .75, 0, 1.0, 0); K.box(g, '#b8bcc0', .05, .4, .05, .3, 1.3, .39); K.box(g, '#d8dadc', .84, .02, .02, 0, 1.25, .38, { cast: false }); }
  else if (kind === 'stove') { K.box(g, '#e8e6e0', .8, .9, .7, 0, .45, 0); K.box(g, '#2b2630', .7, .02, .6, 0, .91, 0); K.box(g, '#2b2630', .6, .4, .02, 0, .5, .36, { cast: false }); }
  else if (kind === 'table') { K.cyl(g, wood, .65, .07, 0, .75, 0, 12); K.cyl(g, dw, .06, .75, 0, .37, 0, 6); K.cyl(g, dw, .3, .04, 0, .02, 0, 10); }
  else if (kind === 'tv') { K.box(g, wood, 1.6, .5, .5, 0, .25, 0); K.box(g, '#2b2630', 1.4, .8, .08, 0, .95, 0); K.box(g, Wd.lit > .5 ? '#7fb3d0' : '#3a4250', 1.3, .7, .01, 0, .95, .045, { basic: Wd.lit > .5, cast: false }); }
  else if (kind === 'rug') { K.box(g, o.color || pal.awn[2], o.w || 2.6, .02, o.d || 1.8, 0, .012, 0, { cast: false }); K.box(g, s3mix(o.color || pal.awn[2], '#ffffff', .3), (o.w || 2.6) - .3, .022, (o.d || 1.8) - .3, 0, .013, 0, { cast: false }); }
  else if (kind === 'plant') { K.cyl(g, '#c0703f', .2, .4, 0, .2, 0, 8); K.ico(g, pal.leaf[0], .35, 0, .7, 0); K.ico(g, pal.leaf[1], .25, .15, .95, .05); }
  else if (kind === 'lamp') { K.cyl(g, pal.metal, .03, 1.5, 0, .75, 0, 6); K.cyl(g, pal.metal, .18, .04, 0, .02, 0, 8); K.cone(g, Wd.lit > .4 ? '#ffe2a0' : '#f3ead8', .3, .35, 0, 1.55, 0, 8, { basic: Wd.lit > .4 }); }
  else if (kind === 'desklamp') { K.cyl(g, pal.metal, .1, .03, 0, .015, 0, 8); const a = K.grp(g, 0, 0, 0); a.rotation.x = -.3; K.cyl(a, pal.metal, .02, .45, 0, .22, 0, 5); K.cone(g, pal.awn[0], .13, .16, 0, .45, .14, 8).rotation.x = -2.4; K.sph(g, Wd.lit > .2 ? '#ffe2a0' : '#f3ead8', .05, 0, .4, .18, { basic: Wd.lit > .2 }); }
  else if (kind === 'monitor') { K.box(g, '#2b2630', .6, .38, .04, 0, .34, 0); K.box(g, '#bfe3f2', .55, .33, .005, 0, .34, .022, { basic: true, cast: false }); K.box(g, '#2b2630', .06, .15, .06, 0, .08, 0); }
  else if (kind === 'board') { K.box(g, wood, 3.4, 1.6, .06, 0, 1.6, 0); K.sign(g, o.text || 'TODAY: ???', 3.2, 1.4, 0, 1.6, .04, { bg: '#2f4a3e', fg: '#f3f1e6', size: .26 }); }
  else if (kind === 'window') { K.box(g, pal.trim, 1.5, 1.4, .1, 0, 1.7, 0); K.box(g, o.glass || Wd.winDark, 1.3, 1.2, .1, 0, 1.7, .01, { basic: true, cast: false }); K.box(g, pal.trim, .06, 1.2, .12, 0, 1.7, .02); K.box(g, pal.trim, 1.3, .06, .12, 0, 1.7, .02); K.box(g, pal.trim, 1.7, .08, .22, 0, 1.0, .08); }
  else if (kind === 'door') { K.box(g, pal.trim, 1.1, 2.15, .08, 0, 1.07, 0); K.box(g, pal.doors[0], .9, 2.0, .1, 0, 1.0, .01); K.box(g, '#f0c43f', .06, .06, .06, .3, 1.0, .07); }
  else if (kind === 'poster') { K.sign(g, o.text || '★', .8, 1.0, 0, 1.8, 0, { bg: o.color || pal.awn[0], fg: '#fbf7ef', size: .35 }); }
  else if (kind === 'cooler') { K.box(g, '#e8e6e0', .4, 1.0, .4, 0, .5, 0); K.cyl(g, '#a8d4ec', .18, .45, 0, 1.25, 0, 8); }
  else if (kind === 'partition') { K.box(g, pal.awn[1], .06, 1.2, 1.6, 0, .6, 0); }
  else if (kind === 'clock') { const cg = K.grp(g, 0, o.h || 2.3, 0); K.mesh(cg, K.G.circ(16), '#fbf7ef', .55, .55, 1, 0, 0, .01, { basic: true, cast: false }); K.mesh(cg, K.G.ring(.4, 16), '#2b2630', .58, .58, 1, 0, 0, .012, { basic: true, cast: false });
    const mh = K.grp(cg, 0, 0, .02), hh = K.grp(cg, 0, 0, .021); K.box(mh, '#2b2630', .025, .22, .01, 0, .09, 0, { basic: true, cast: false }); K.box(hh, '#2b2630', .035, .14, .01, 0, .06, 0, { basic: true, cast: false });
    mh.userData.live = hh.userData.live = 1; hh.rotation.z = -1.1; K.Wd.anims.push(t => { mh.rotation.z = -TAU * (t / K.Wd.per(o.period || 12)); }); return g; }
  else if (kind === 'kettle' || kind === 'mug') { const pr = s3Prop(K, kind === 'mug' ? 'cup' : 'kettle', { color: o.color }); pr.position.y = 0; g.add(pr); if (o.steam !== false) s3Steam(K, g, 0, kind === 'mug' ? .15 : .32, kind === 'mug' ? .07 : 0); return g; }
  else { const pr = s3Prop(K, kind, o); g.add(pr); return g; }
  s3Bake(K, g);
  return g;
}
function s3Steam(K, p, x, y, z) {
  const Wd = K.Wd, puffs = [];
  for (let i = 0; i < 4; i++) { const m = K.ico(p, '#f4f2ee', .05, x, y, z, { cast: false, recv: false, basic: true }); m.userData.live = 1; puffs.push(m); }
  Wd.anims.push(t => { const P_ = Wd.per(2.4); puffs.forEach((m, i) => { const u = frac(t / P_ + i / puffs.length); m.position.set(x + .03 * Math.sin(u * 7 + i), y + u * .5, z + .02 * Math.cos(u * 5)); const s = (.6 + u * 1.4) * (1 - sst((u - .6) / .4)) * sst(u / .15); m.scale.setScalar(.1 * Math.max(.001, s)); }); });
}
function s3SetRoom(K, set) {
  const Wd = K.Wd, pal = K.pal, sc = Wd.scene, kind = s3n(set.room || set.kind), dio = /diorama|iso|cozy|loop/.test(s3n(set.kind)) || set.diorama;
  const small = dio && VERT && !(kind === 'classroom' || kind === 'office');   // vertical dioramas: a compact room fills the narrow frame
  const w = s3num(set.w, kind === 'classroom' || kind === 'office' ? 10 : small ? 6 : 8), d = s3num(set.d, kind === 'classroom' || kind === 'office' ? 9 : small ? 5.4 : 7), h = 3.2;
  const floorC = s3color(set.floor, pal, pal.floor), wallC = s3color(set.wall, pal, pal.wall2 || pal.walls[0]), wallC2 = s3dark(wallC, .07);
  const room = K.grp(sc);
  if (dio) { K.box(room, s3dark(floorC, .45), w + .5, .7, d + .5, 0, -.38, 0); K.box(room, pal.grass, w + .52, .08, d + .52, 0, -.06, 0, { cast: false }); K.box(room, s3dark(pal.trunk, .2), w + .5, .4, d + .5, 0, -.55, 0, { cast: false }); }
  else K.box(room, s3dark(floorC, .3), 80, .1, 80, 0, -.06, 0, { cast: false });
  K.box(room, floorC, w, .06, d, 0, .0, 0, { cast: false });
  for (let i = -w / 2 + .5; i < w / 2; i += .5) K.box(room, s3dark(floorC, .08), .02, .005, d, i, .032, 0, { cast: false });
  s3Bake(K, room);
  const wallBack = K.grp(sc, 0, 0, -d / 2 - .1); K.box(wallBack, wallC, w + .4, h, .2, 0, h / 2, 0); K.box(wallBack, s3dark(wallC, .25), w + .4, .14, .24, 0, .07, 0); s3Bake(K, wallBack); s3Reg(Wd, wallBack);
  const wallL = K.grp(sc, -w / 2 - .1, 0, 0); K.box(wallL, wallC2, .2, h, d, 0, h / 2, 0); K.box(wallL, s3dark(wallC, .25), .24, .14, d, 0, .07, 0); s3Bake(K, wallL); s3Reg(Wd, wallL);
  if (!dio) { const wallR = K.grp(sc, w / 2 + .1, 0, 0); K.box(wallR, wallC2, .2, h, d, 0, h / 2, 0); s3Bake(K, wallR); s3Reg(Wd, wallR); const wallF = K.grp(sc, 0, 0, d / 2 + .1); K.box(wallF, wallC, w + .4, h, .2, 0, h / 2, 0); s3Bake(K, wallF); s3Reg(Wd, wallF); }
  const B = -d / 2, L = -w / 2, P = (name, p, face, o = {}) => s3Place(Wd, name, { p, face, view: o.view ?? .55, r: o.r ?? 2.5, aliases: o.aliases, kind: o.kind });
  const glass = Wd.tod.stars ? '#26345a' : s3mix(Wd.tod.sky, '#ffffff', .1);
  s3Place(Wd, 'room', { p: [0, .5], face: 0, view: .6, r: Math.max(w, d) * .55, aliases: ['center', 'centre', 'inside', 'here', 'everyone', 'everybody', 'class', 'office', 'kitchen', 'bedroom'] });
  if (kind === 'bedroom' || kind === 'room' || kind === 'diorama' || !kind) {
    s3Furn(K, sc, 'bed', L + 1.05, B + 1.5, 0, { place: 'bed' }); P('bed', [L + 2.3, B + 1.8], -Math.PI / 2, { aliases: ['sleep', 'pillow'] });
    s3Furn(K, sc, 'desk', w / 2 - 1.5, B + .55, 0); s3Furn(K, sc, 'chair', w / 2 - 1.5, B + 1.25, Math.PI, { place: 'desk', color: pal.awn[0] });
    s3Furn(K, sc, 'laptop', w / 2 - 1.55, B + .5, 0, { y: .82 }); s3Furn(K, sc, 'desklamp', w / 2 - .85, B + .35, -.4, { y: .82 }); s3Furn(K, sc, 'mug', w / 2 - 2.15, B + .55, 0, { y: .82 });
    P('desk', [w / 2 - 1.5, B + 1.9], Math.PI, { aliases: ['laptop', 'computer', 'work', 'homework'] });
    s3Furn(K, sc, 'window', w / 2 - 1.5, B + .02, 0, { glass }); P('window', [w / 2 - 1.5, B + 1.4], Math.PI, { aliases: ['rain', 'outside'] });
    s3Furn(K, sc, 'shelf', L + .22, .6, Math.PI / 2); s3Furn(K, sc, 'plant', L + .5, d / 2 - .6, 0); s3Furn(K, sc, 'rug', .3, .4, 0, { w: 2.8, d: 2 });
    s3Furn(K, sc, 'poster', -.6, B + .02, 0, { text: set.poster || 'DREAM BIG', color: pal.awn[2] }); s3Furn(K, sc, 'clock', L + .02, -1.6, Math.PI / 2, { period: set.clockPeriod || 0 });
    s3Furn(K, sc, 'lamp', L + .45, B + 3.1, 0);
  } else if (kind === 'kitchen') {
    s3Furn(K, sc, 'counter', .5, B + .4, 0, { w: 4.6 }); s3Furn(K, sc, 'stove', 1.3, B + .4, 0); s3Furn(K, sc, 'kettle', 1.15, B + .4, 0, { y: .92 }); s3Furn(K, sc, 'fridge', L + .6, B + .5, 0);
    s3Furn(K, sc, 'window', -.6, B + .02, 0, { glass }); s3Furn(K, sc, 'table', 1.2, 1.0, 0); s3Furn(K, sc, 'chair', .3, 1.0, Math.PI / 2); s3Furn(K, sc, 'chair', 2.1, 1.0, -Math.PI / 2);
    s3Furn(K, sc, 'clock', L + .02, 0, Math.PI / 2); P('stove', [1.3, B + 1.3], Math.PI, { aliases: ['kettle', 'cook', 'counter'] }); P('fridge', [L + .7, B + 1.5], Math.PI, { aliases: ['food', 'snack'] }); P('table', [1.2, 2.0], Math.PI, { aliases: ['dinner', 'breakfast'] });
  } else if (kind === 'living' || kind === 'livingroom' || kind === 'lounge') {
    s3Furn(K, sc, 'couch', -.4, B + .7, 0, { place: 'couch' }); s3Furn(K, sc, 'rug', -.4, .3, 0, { w: 3.2, d: 2.2 }); s3Furn(K, sc, 'table', -.4, .4, 0, { y: -.4 }); s3Furn(K, sc, 'tv', 2.6, .8, -Math.PI / 2);
    s3Furn(K, sc, 'shelf', L + .22, 1.2, Math.PI / 2); s3Furn(K, sc, 'plant', w / 2 - .6, B + .6, 0); s3Furn(K, sc, 'lamp', -2.2, B + .5, 0); s3Furn(K, sc, 'window', 1.6, B + .02, 0, { glass });
    P('couch', [-.4, B + 1.8], Math.PI, { aliases: ['sofa', 'tv'] });
  } else if (kind === 'classroom' || kind === 'school') {
    s3Furn(K, sc, 'board', 0, B + .05, 0, { text: set.board || set.text || 'TODAY: ???' }); s3Furn(K, sc, 'desk', -2.2, B + 1.6, 0); P('board', [0, B + 1.3], 0, { aliases: ['blackboard', 'teacher', 'front', 'chalkboard'] });
    for (let i = 0; i < 3; i++) for (let j = 0; j < 2; j++) { const x = (i - 1) * 2.4, z = B + 3.6 + j * 2.0; s3Furn(K, sc, 'desk', x, z, 0); s3Furn(K, sc, 'chair', x, z + .65, Math.PI, { place: 'desks' }); }
    [B + 2, B + 5].forEach(z => s3Furn(K, sc, 'window', L + .02, z, Math.PI / 2, { glass })); s3Furn(K, sc, 'clock', 2.6, B + .02, 0, { h: 2.7 });
    P('desks', [0, B + 4.6], Math.PI, { aliases: ['students', 'seat', 'seats'] });
  } else if (kind === 'office') {
    for (let i = 0; i < 2; i++) for (let j = 0; j < 2; j++) { const x = (i - .5) * 3.6, z = B + 2.2 + j * 2.8; s3Furn(K, sc, 'desk', x, z, 0); s3Furn(K, sc, 'monitor', x - .2, z - .1, 0, { y: .82 }); s3Furn(K, sc, 'chair', x, z + .7, Math.PI, { place: 'desks', color: pal.cloth[5] }); s3Furn(K, sc, 'partition', x + 1.05, z, 0); }
    s3Furn(K, sc, 'cooler', L + .5, B + .5, 0); s3Furn(K, sc, 'plant', w / 2 - .6, B + .6, 0); s3Furn(K, sc, 'window', 0, B + .02, 0, { glass }); s3Furn(K, sc, 'clock', 2.6, B + .02, 0, { h: 2.6 });
    P('desks', [0, B + 3], Math.PI, { aliases: ['desk', 'work', 'computer', 'cubicle'] }); P('cooler', [L + .8, B + 1.3], Math.PI, { aliases: ['water', 'watercooler', 'break'] });
  }
  s3Furn(K, sc, 'door', w / 2 + (dio ? -1e3 : 0), d / 2 - 1.4, -Math.PI / 2);
  Wd.groundY = () => 0;
  Wd.room = { w, d, h, dio, kind };
  Wd.home = [0, .5];
  // the warm practical light of the room
  if (Wd.tod.lit > .3) { const pl = new K.T3.PointLight(new K.T3.Color('#ffc98a'), 1.6 * Wd.tod.lit, 9, 1.6); pl.position.set(w / 2 - 1, 1.6, B + .8); sc.add(pl); }
}
// rain / snow: instanced streaks in a volume (around the camera target, or around a diorama); periodic in loops
function s3Weather(Wd, kind) {
  const T3 = Wd.T3, snow = kind === 'snow', n = snow ? 500 : 900, geo = snow ? s3Geos(T3).ico(0) : s3Geos(T3).box();
  const mat = new T3.MeshBasicMaterial({ color: new T3.Color(snow ? '#ffffff' : (Wd.tod.stars ? '#8fa2c8' : '#d6e2ee')) });
  const im = new T3.InstancedMesh(geo, mat, n); im.frustumCulled = false; Wd.scene.add(im);
  const r = rng(Wd.seed * 17 + 5), D = Wd.room && Wd.room.dio ? null : 24, Hh = 14, drops = [];
  for (let i = 0; i < n; i++) {
    let x = (r() - .5) * (D || 26), z = (r() - .5) * (D || 26);
    if (!D) { const R = Wd.room, mx = R.w / 2 + .6, mz = R.d / 2 + .6; if (R.dio) { if (r() < .5) { x = -(mx + r() * 7); z = (r() - .5) * (R.d + 8); } else { z = -(mz + r() * 7); x = (r() - .5) * (R.w + 8); } } else if (Math.abs(x) < mx && Math.abs(z) < mz) { if (r() < .5) x = Math.sign(x || 1) * (mx + r() * 6); else z = Math.sign(z || 1) * (mz + r() * 6); } }
    drops.push([x, z, r(), .8 + r() * .4]);
  }
  const mx = new T3.Matrix4(), sp = snow ? 1.2 : 11;
  return (t, tgt) => {
    const Pd = Wd.per(Hh / sp);
    drops.forEach((d, i) => {
      const u = frac(t / Pd * (snow ? 1 : 1) + d[2]);
      let x = d[0], z = d[1];
      if (D) { x = tgt.x + ((x - tgt.x) % D + D * 1.5) % D - D / 2; z = tgt.z + ((z - tgt.z) % D + D * 1.5) % D - D / 2; }
      const y = (D ? 0 : -.3) + Hh * (1 - u) - (D ? 0 : 0);
      if (snow) { x += .3 * Math.sin(TAU * (u * 2 + d[2])); mx.makeScale(.07, .07, .07); }
      else mx.makeScale(.018, .42 * d[3], .018);
      mx.setPosition(x, y, z); im.setMatrixAt(i, mx);
    });
    im.instanceMatrix.needsUpdate = true;
  };
}
