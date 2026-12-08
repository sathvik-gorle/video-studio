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
  s3Bake(K, g); s3Reg(K.Wd, g, { solid: false }); s3SetSway(K, g, .018, 3.8); return g;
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
  const rh = o.variant === 'flat' ? 0 : Math.min(2.4, w * .38), roofKind = o.roofKind || (r() < .7 ? 'gable' : 'hip');
  if (o.variant === 'flat') { }
  else if (roofKind === 'gable') { K.mesh(g, K.G.prism(), roof, w + .55, rh, d + .6, 0, h, 0); K.box(g, wall, w - .1, .01, d - .1, 0, h, 0, { cast: false }); }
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
  if (o.variant === 'porch') { K.box(g, pal.trim, w * .9, .12, 1.6, 0, 2.55, fz + .8); [-1, 1].forEach(sd => K.box(g, pal.trim, .12, 2.5, .12, sd * w * .42, 1.25, fz + 1.5)); K.box(g, s3dark(pal.walk, .1), w * .9, .16, 1.6, 0, .08, fz + .8); }
  if (o.variant === 'flat') { K.box(g, s3dark(wall, .18), w + .2, .5, d + .2, 0, h + .25, 0); K.box(g, '#8e9aa6', 1.2, .6, 1, -w * .2, h + .6, -d * .2); }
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
  if (T.clouds) for (let i = 0; i < 9; i++) { const cg = K.grp(sc, (r() - .5) * 160, 26 + r() * 10, (r() - .5) * 160); for (let k = 0; k < 4; k++) K.mesh(cg, K.G.ico(0), T.clouds, 7 - k, 4 - k * .5, 5 - k * .6, (k - 1.5) * 3.2, Math.sin(k) * .6, (r() - .5) * 2, { basic: true, cast: false, recv: false }); s3SetCloudDrift(K, cg, i); }
  if (T.stars) { const geo = K.G.box(), m = new K.T3.InstancedMesh(geo, K.M('#f4f0dc', { basic: true }), 160), mx = new K.T3.Matrix4(); for (let i = 0; i < 160; i++) { const a = r() * TAU, e = .12 + r() * 1.2, R = 160, s = .35 + r() * .5; mx.makeScale(s, s, s).setPosition(Math.sin(a) * Math.cos(e) * R, Math.sin(e) * R, Math.cos(a) * Math.cos(e) * R); m.setMatrixAt(i, mx); } m.frustumCulled = false; sc.add(m);
    K.mesh(sc, K.G.circ(20), '#f5efd8', 12, 12, 1, -60, 70, -110, { basic: true, cast: false, recv: false }).lookAt(0, 0, 0); }
}

function s3SetTown(K, set) {
  { const k0 = s3n(set.kind || 'town'), sk = S3SET_SET_KINDS[k0]; K.Wd.amb = s3SetAmbOf(K.Wd, set);
    if (sk && sk !== 'town' && S3SET_BUILD[sk]) return s3SetBuildSet(K, set, sk);
    if (!sk) s3warn(`unknown set kind "${String(set.kind).slice(0, 30)}" — using town (kinds: ${Object.keys(S3SET_BUILD).join(', ')}, town)`); }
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
    const fl = rr() < .55 ? 2 : 1, w = 5.2 + rr() * 1.4, d = 4.8 + rr() * .8, vr = rr(), variant = kind === 'home' ? null : vr < .22 ? 'porch' : vr < .36 ? 'flat' : null;
    const o = s3House(K, { variant, w, d, floors: variant === 'flat' ? 3 : fl, wall: pick2(pal.walls, Math.floor(rr() * 97)), roof: pick2(pal.roofs, Math.floor(rr() * 89)), door: pick2(pal.doors, Math.floor(rr() * 83)), seed: s3hash(`${x}h${side}`), number: kind === 'home' ? 12 : (num++ % 9 === 0 ? null : num) });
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
    const veh = { P: Wd.per(17), ph: .23, x0: -62, x1: 62, z: -1.45 }; (Wd.vehicles = Wd.vehicles || []).push(veh); (Wd.movers = Wd.movers || []).push(mc);
    Wd.anims.push(t => { mc.position.x = veh.x0 + (veh.x1 - veh.x0) * frac(t / veh.P + veh.ph); }); }
  [[-11, 5.0, 'trash'], [3.5, -5.0, 'hydrant'], [13, 5.0, 'mail'], [-30, -5.0, 'trash'], [29, 5.0, 'hydrant']].forEach(([x, z, k]) => { const g = K.grp(sc, x, .08, z); if (k === 'trash') { K.cyl(g, pal.metal, .3, .9, 0, .45, 0, 8); K.cyl(g, s3dark(pal.metal, .2), .33, .08, 0, .92, 0, 8); } else if (k === 'hydrant') { K.cyl(g, '#d4574e', .16, .6, 0, .3, 0, 8); K.sph(g, '#d4574e', .17, 0, .62, 0); K.box(g, '#d4574e', .42, .1, .1, 0, .4, 0); } else { K.cyl(g, pal.metal, .05, 1.0, 0, .5, 0, 6); K.cham(g, pal.awn[1], .45, .4, .6, 0, 1.15, 0); } s3Bake(K, g); });
  Wd.lanes = { kind: 'loop', xs: [-21, 27], zs: [3.75, 4.55], y: .08 };
  Wd.home = Wd.places.street.p;
  const n0 = Wd.anims.length, unwrap = s3SetTexWrap(K); try { s3SetTownExtras(K, set); } finally { unwrap(); }
  { const uw = s3SetTexWrap(K); try { s3SetSpecVehicles(K, set); } finally { uw(); } } s3SetFreeze(Wd, n0); s3SetLightDrift(Wd); s3SetAutoSpots(Wd);
}
// make sure the crowd planner has enough standing spots inside the set (it falls back to town-plaza coordinates otherwise)
function s3SetAutoSpots(Wd) {
  const have = Wd.placeList.reduce((n, p) => n + (p.kind === 'shop' ? (p.spots.queue || []).length : 0), 0); if (have >= 18) return;
  const R = Wd.room, inside = (x, z) => !R || (Math.abs(x) < R.w / 2 - .5 && Math.abs(z) < R.d / 2 - .5);
  const free = (x, z) => inside(x, z) && !Wd.solids.some(b => x > b.min.x - .3 && x < b.max.x + .3 && z > b.min.z - .3 && z < b.max.z + .3) && !Wd.seats.some(st => Math.hypot(st.p[0] - x, st.p[1] - z) < .6);
  const out = [];
  Wd.placeList.forEach(p => { if (p.kind === 'vehicle') return; for (let k = 0; k < 6; k++) { const a = k / 6 * TAU + .3, d = 1.2 + (k % 2) * .6, x = p.p[0] + Math.sin(a) * d, z = p.p[1] + Math.cos(a) * d; if (free(x, z) && !out.some(q => Math.hypot(q[0] - x, q[1] - z) < .9)) out.push([x, z, a + Math.PI]); } });
  const host = Wd.placeList.find(p => p.kind === 'shop') || Wd.placeList.find(p => p.kind !== 'vehicle'); if (!host) return;
  host.kind = 'shop'; host.spots.queue = (host.spots.queue || []).concat(out.slice(0, 18 - have).map(([x, z, f]) => ({ p: [x, z], face: f })));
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
  else if (S3SET_KIT_KINDS.has(kind)) { p.remove(g); return s3SetF(K, p, kind, x, z, ry || 0, o); }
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
  { const sk = S3SET_SET_KINDS[s3n(set.kind)]; K.Wd.amb = s3SetAmbOf(K.Wd, set); if ((sk === 'office' || sk === 'classroom') && !set.diorama && s3n(set.kind) !== 'room') return s3SetBuildSet(K, set, sk); }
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

// =====================================================================================================================
// World kits (Shorts wave): office gym mansion garage podcast downtown cafe bedroom_5am classroom lecture suburb rooftop
// parking bank airport jet beach, plus ambient motion (traffic, birds, clouds, sway, screens, fans…) and drivable vehicles.
// All procedural and seeded; every animated thing is a pure function of time through Wd.per() (loop-safe).
// Spec text (signs, boards, screens) is clamped and drawn into canvas textures; nothing is ever loaded or evaluated.
// =====================================================================================================================
const S3SET_SET_KINDS = { town: 'town', village: 'town', office: 'office', startup: 'office', openplan: 'office', openoffice: 'office', coworking: 'office', workspace: 'office',
  gym: 'gym', fitness: 'gym', weightroom: 'gym', mansion: 'mansion', villa: 'mansion', estate: 'mansion', garage: 'garage', showroom: 'garage', podcast: 'podcast', podcaststudio: 'podcast', studio: 'podcast',
  downtown: 'downtown', city: 'downtown', citycenter: 'downtown', citycentre: 'downtown', cbd: 'downtown', cafe: 'cafe', coffeeshop: 'cafe', coffee: 'cafe',
  bedroom5am: 'bedroom_5am', '5am': 'bedroom_5am', '5ambedroom': 'bedroom_5am', morningroutine: 'bedroom_5am', classroom: 'classroom', school: 'classroom', lecturehall: 'lecture', lecture: 'lecture', auditorium: 'lecture',
  suburb: 'suburb', suburbs: 'suburb', culdesac: 'suburb', neighborhood: 'suburb', neighbourhood: 'suburb', rooftop: 'rooftop', roof: 'rooftop', parkinglot: 'parking', parking: 'parking', carpark: 'parking',
  bank: 'bank', atm: 'bank', tradingfloor: 'trading_floor', trading: 'trading_floor', tradingdesk: 'trading_floor', financeoffice: 'trading_floor', wallstreet: 'trading_floor', hedgefund: 'trading_floor',
  campus: 'campus', quad: 'campus', university: 'campus', college: 'campus', library: 'library', dormroom: 'dorm_room', dorm: 'dorm_room', careerfair: 'career_fair', jobfair: 'career_fair', expo: 'career_fair',
  boardroom: 'boardroom', meetingroom: 'boardroom', elevator: 'elevator', lift: 'elevator', lobby: 'elevator', coffeechat: 'cafe', serverroom: 'server_room', datacenter: 'server_room', servers: 'server_room', airport: 'airport', airportgate: 'airport', gate: 'airport', privatejet: 'jet', jet: 'jet', jetcabin: 'jet', beach: 'beach', coast: 'beach' };
const S3SET_INTERIOR = new Set(['office', 'trading_floor', 'gym', 'garage', 'podcast', 'cafe', 'bedroom_5am', 'dorm_room', 'classroom', 'lecture', 'library', 'career_fair', 'boardroom', 'elevator', 'server_room', 'bank', 'airport', 'jet']);
// spec text → short plain string (canvas only; control chars and markup stripped)
const s3SetTxt = (x, def, n = 28) => { let s = x == null || typeof x === 'object' ? '' : String(x); s = s.replace(/[\u0000-\u001f\u007f<>`]/g, ' ').replace(/\s+/g, ' ').trim(); return (s || def).slice(0, n); };
const s3SetLines = (x, def, n = 5, len = 30) => { const a = Array.isArray(x) ? x : x == null ? def : String(x).split(/\n|\|/); return a.slice(0, n).map(s => s3SetTxt(s, '', len)).filter(Boolean); };
const s3SetAmb = Wd => Wd.amb == null ? .85 : Wd.amb;
const s3SetLive = o => { o.traverse ? o.traverse(m => { m.userData.live = 1; }) : (o.userData.live = 1); return o; };
const s3SetU = (Wd, t, P, ph = 0) => frac(t / Wd.per(P) + ph);       // loop-safe phase 0..1
const s3SetSin = (Wd, t, P, ph = 0) => Math.sin(TAU * s3SetU(Wd, t, P, ph));
function s3SetGlass(K, col, op = .35) {
  const Wd = K.Wd; Wd.glassM = Wd.glassM || {}; const k = col + op;
  return Wd.glassM[k] || (Wd.glassM[k] = new K.T3.MeshLambertMaterial({ color: new K.T3.Color(col), transparent: true, opacity: op, depthWrite: false }));
}
function s3SetCanvas(K, w, h, draw, o = {}) {
  const c = document.createElement('canvas'); c.width = w; c.height = h; const g = c.getContext('2d'); draw(g, w, h);
  const t = new K.T3.CanvasTexture(c); t.colorSpace = K.T3.SRGBColorSpace; t.magFilter = K.T3.NearestFilter; t.minFilter = K.T3.LinearFilter; t.generateMipmaps = false;
  if (o.wrap) t.wrapS = t.wrapT = K.T3.RepeatWrapping;
  return t;
}
const s3SetFont = () => (getComputedStyle(stage).getPropertyValue('--font-ui').trim() || "'Avenir Next', 'Helvetica Neue', Arial, sans-serif");
// fit one line of text in a box on a 2D context
function s3SetFitText(g, s, x, y, maxW, fs, weight = 800, align = 'center') {
  g.textAlign = align; g.textBaseline = 'middle'; const f = s3SetFont();
  do { g.font = `${weight} ${fs}px ${f}`; fs *= .93; } while (g.measureText(s).width > maxW && fs > 6);
  g.fillText(s, x, y);
}
// multi-line board (whiteboard, menu, departures, slides): lines from the spec, drawn once
function s3SetBoard(K, p, lines, w, h, x, y, z, o = {}) {
  const pw = 512, ph = Math.max(64, Math.round(512 * h / w));
  const tex = s3SetCanvas(K, pw, ph, (g) => {
    g.fillStyle = o.bg || '#f7f7f2'; g.fillRect(0, 0, pw, ph);
    if (o.border) { g.strokeStyle = o.border; g.lineWidth = 10; g.strokeRect(5, 5, pw - 10, ph - 10); }
    const n = Math.max(1, lines.length), lh = (ph - 40) / Math.max(n, o.minLines || 3);
    lines.forEach((s, i) => { g.fillStyle = (o.colors || [])[i % ((o.colors || []).length || 1)] || o.fg || '#2b2630'; s3SetFitText(g, s, o.align === 'left' ? 28 : pw / 2, 20 + lh * (i + .5), pw - 56, lh * .72, i === 0 ? 900 : 700, o.align || 'center'); });
    if (o.arrow) { g.strokeStyle = o.arrow; g.lineWidth = 8; g.beginPath(); g.moveTo(pw * .62, ph * .86); g.lineTo(pw * .9, ph * .62); g.stroke(); g.beginPath(); g.moveTo(pw * .9, ph * .62); g.lineTo(pw * .84, ph * .63); g.moveTo(pw * .9, ph * .62); g.lineTo(pw * .885, ph * .69); g.stroke(); }
  });
  return K.mesh(p, K.G.plane(), K.M('#ffffff', { map: tex, basic: !!o.basic }), w, h, 1, x, y, z, { cast: false, ry: o.ry || 0 });
}
// animated screen: a wrapping canvas strip whose offset scrolls (no texture re-upload), with a seeded flicker
function s3SetScreen(K, kind, o = {}) {
  const Wd = K.Wd, T3 = K.T3; Wd.scr = Wd.scr || {}; const key = kind + '|' + (o.text || '');
  if (Wd.scr[key]) return Wd.scr[key];
  const r = rng(s3hash(key) + Wd.seed), up = '#4fd18b', dn = '#e5545a';
  const tex = s3SetCanvas(K, 256, 128, (g, w, h) => {
    g.fillStyle = kind === 'sky' ? '#9fd0ec' : kind === 'dawn' ? '#2a3156' : '#13202b'; g.fillRect(0, 0, w, h);
    if (kind === 'chart' || kind === 'candles') {
      g.strokeStyle = '#22394a'; g.lineWidth = 1; for (let x = 0; x < w; x += 32) { g.beginPath(); g.moveTo(x + .5, 0); g.lineTo(x + .5, h); g.stroke(); } for (let y = 16; y < h; y += 28) { g.beginPath(); g.moveTo(0, y + .5); g.lineTo(w, y + .5); g.stroke(); }
      // periodic price path (integer harmonics), candles up/down
      const f = x => h * .55 - 22 * Math.sin(TAU * x / w * 2 + 1) - 12 * Math.sin(TAU * x / w * 5) - 7 * Math.sin(TAU * x / w * 11 + 2);
      if (kind === 'candles') for (let x = 4; x < w; x += 10) { const a = f(x - 5), b = f(x + 5), c = b < a ? up : dn; g.fillStyle = c; g.fillRect(x - 3, Math.min(a, b), 6, Math.max(2, Math.abs(a - b))); g.fillRect(x - .5, Math.min(a, b) - 5, 1.5, Math.abs(a - b) + 10); }
      else { g.strokeStyle = up; g.lineWidth = 3; g.beginPath(); for (let x = 0; x <= w; x += 2) { const y = f(x); x ? g.lineTo(x, y) : g.moveTo(x, y); } g.stroke(); }
      g.fillStyle = up; g.font = `800 16px ${s3SetFont()}`; g.textAlign = 'left'; g.fillText(o.text || '+420%', 8, 18);
    } else if (kind === 'code') {
      for (let y = 6; y < h; y += 9) { let x = 6 + (r() * 4 | 0) * 10; const n = 1 + (r() * 4 | 0); for (let k = 0; k < n; k++) { const L = 10 + r() * 40; g.fillStyle = ['#7fc8f8', '#f2c14e', '#e8eef2', '#b48ead', '#4fd18b'][r() * 5 | 0]; g.fillRect(x, y, L, 4); x += L + 6; } }
    } else if (kind === 'call') {
      const cols = ['#d9a37a', '#8a5a44', '#f0c8a0', '#c08a64'];
      for (let i = 0; i < 4; i++) { const cx = (i % 2) * 128 + 4, cy = (i >> 1) * 64 + 3; g.fillStyle = ['#2f4858', '#4c6e5d', '#5d4a7a', '#7a4a3a'][i]; g.fillRect(cx, cy, 120, 58); g.fillStyle = cols[i]; g.fillRect(cx + 46, cy + 16, 28, 28); g.fillRect(cx + 36, cy + 46, 48, 12); }
    } else if (kind === 'wave') {
      g.fillStyle = '#ef6b5b'; for (let x = 2; x < w; x += 4) { const a = 8 + 30 * Math.abs(Math.sin(TAU * x / w * 3) * Math.sin(TAU * x / w * 7 + 1)); g.fillRect(x, h / 2 - a, 2, 2 * a); }
    } else if (kind === 'sky') {
      g.fillStyle = '#ffffff'; for (let i = 0; i < 6; i++) { const x = r() * w, y = 30 + r() * 70, s = 10 + r() * 14; for (let k = 0; k < 3; k++) { [0, w].forEach(dx => { g.beginPath(); g.ellipse(x + k * s - dx, y - (k === 1 ? s * .4 : 0), s, s * .55, 0, 0, TAU); g.fill(); }); } }
    } else if (kind === 'dept') {
      g.fillStyle = '#f2c14e'; for (let i = 0; i < 6; i++) { g.fillRect(6, 8 + i * 20, 36, 10); g.fillStyle = '#e8eef2'; g.fillRect(50, 8 + i * 20, 90 + r() * 50, 10); g.fillStyle = i % 3 ? '#4fd18b' : '#e5545a'; g.fillRect(200, 8 + i * 20, 46, 10); g.fillStyle = '#f2c14e'; }
    } else { g.fillStyle = '#3c8db3'; g.fillRect(0, 0, w, h); g.fillStyle = '#ffffff'; g.fillRect(20, 20, 90, 60); g.fillRect(130, 30, 100, 8); g.fillRect(130, 48, 70, 8); }
  }, { wrap: true });
  const mat = new T3.MeshBasicMaterial({ map: tex, color: new T3.Color('#ffffff') });
  const P = s3num(o.P, kind === 'code' ? 9 : kind === 'sky' ? 6 : 12), vert = kind === 'code' || kind === 'dept';
  if (s3SetAmb(Wd) > 0) Wd.anims.push(t => {
    const u = s3SetU(Wd, t, P, (s3hash(key) % 97) / 97);
    if (vert) tex.offset.y = u; else tex.offset.x = u;
    const fl = s3hash(key + (u * 48 | 0)) % 23 === 0 ? .82 : 1; mat.color.setScalar(fl * (kind === 'sky' ? 1 : .96));
  });
  return (Wd.scr[key] = mat);
}
// a screen panel (monitor, TV, wall display): dark bezel + animated face
function s3SetDisplay(K, p, kind, w, h, x, y, z, ry = 0, o = {}) {
  const g = K.grp(p, x, y, z, ry);
  K.box(g, '#23232b', w + .06, h + .06, .05, 0, 0, -.03);
  const m = K.mesh(g, K.G.plane(), s3SetScreen(K, kind, o), w, h, 1, 0, 0, .002, { cast: false, recv: false });
  if (o.stand) { K.box(g, '#23232b', .06, o.stand, .06, 0, -h / 2 - o.stand / 2, -.04); K.box(g, '#23232b', .25, .02, .16, 0, -h / 2 - o.stand, -.04); }
  return g;
}

// ---------- ambient motion kit ----------
function s3SetSway(K, g, amp = .04, P = 3.2) {
  const Wd = K.Wd, ph = (s3hash(`${g.position.x.toFixed(1)},${g.position.z.toFixed(1)}`) % 100) / 100, a = amp * s3SetAmb(Wd);
  if (a > 0) Wd.anims.push(t => { g.rotation.z = a * s3SetSin(Wd, t, P, ph); g.rotation.x = a * .6 * s3SetSin(Wd, t, P * 1.37, ph + .3); });
}
function s3SetSpin(K, g, axis = 'y', P = 1, amb = true) {
  const Wd = K.Wd; if (amb && !(s3SetAmb(Wd) > 0)) return; s3SetLive(g);
  const r0 = g.rotation[axis]; Wd.anims.push(t => { g.rotation[axis] = r0 + TAU * s3SetU(Wd, t, P); });
}
// a blinking light (visibility duty cycle)
function s3SetBlink(K, m, P = 1.2, duty = .5, ph = 0) { const Wd = K.Wd; s3SetLive(m); Wd.anims.push(t => { m.visible = s3SetAmb(Wd) <= 0 || s3SetU(Wd, t, P, ph) < duty; }); }
// birds: small flapping low-poly birds circling (or crossing) at a height
function s3SetBirds(K, cx, cz, R = 14, y = 9, n = 5, o = {}) {
  const Wd = K.Wd; n = Math.round(n * s3SetAmb(Wd)); if (!n) return;
  const col = o.color || (Wd.tod.stars ? '#3a3f55' : '#f4f2ee'), wc = o.wing || (Wd.tod.stars ? '#2c3044' : '#d6d8de');
  for (let i = 0; i < n; i++) {
    const g = K.grp(Wd.scene); s3SetLive(g);
    K.cham(g, col, .16, .14, .42, 0, 0, 0, { cast: false }); K.box(g, '#f0b84a', .05, .05, .1, 0, 0, .24, { cast: false });
    const wg = [1, -1].map(sd => { const w = K.grp(g, sd * .06, .03, 0); K.box(w, wc, .5, .03, .2, sd * .25, 0, 0, { cast: false }); return w; });
    s3SetLive(g);
    const P = s3num(o.P, 16) * (1 + (i % 3) * .15), ph = i / n, rr = R * (.75 + (i % 4) * .1), yy = y + (i % 3) * .8, fl = .32 + (i % 2) * .06, dir = i % 2 ? 1 : -1;
    Wd.anims.push(t => {
      const a = TAU * s3SetU(Wd, t, P, ph) * dir, x = cx + Math.sin(a) * rr, z = cz + Math.cos(a) * rr * .7;
      g.position.set(x, yy + .4 * s3SetSin(Wd, t, P / 3, ph), z); g.rotation.y = a + dir * Math.PI / 2; g.rotation.z = -dir * .25;
      const f = s3SetSin(Wd, t, fl, ph * 3); wg[0].rotation.z = .6 * f; wg[1].rotation.z = -.6 * f;
    });
  }
}
// falling leaves / paper / confetti: instanced, each on its own loop-snapped fall cycle
function s3SetFall(K, cx, cz, area = 10, n = 24, o = {}) {
  const Wd = K.Wd, T3 = K.T3; n = Math.round(n * s3SetAmb(Wd)); if (!n) return;
  const cols = o.colors || ['#d9823a', '#e0b23a', '#b8502f', '#9cae4a'];
  const ims = cols.map(c => { const m = new T3.InstancedMesh(s3Geos(T3).box(), new T3.MeshLambertMaterial({ color: new T3.Color(c), side: T3.DoubleSide }), n); m.frustumCulled = false; m.castShadow = false; Wd.scene.add(m); return m; });
  const r = rng(s3hash(`fall${cx},${cz}`) + Wd.seed), ds = [];
  for (let i = 0; i < n; i++) ds.push({ x: cx + (r() - .5) * area, z: cz + (r() - .5) * area, ph: r(), c: i % cols.length, P: s3num(o.P, 7) * (.8 + r() * .5), s: o.size || .16 });
  const mx = new T3.Matrix4(), q = new T3.Quaternion(), e = new T3.Euler(), sc = new T3.Vector3(), ps = new T3.Vector3(), H = o.h || 6;
  const cnt = cols.map(() => 0);
  Wd.anims.push(t => {
    cnt.fill(0);
    ds.forEach(d => { const u = s3SetU(Wd, t, d.P, d.ph), k = cnt[d.c]++; ps.set(d.x + .6 * Math.sin(TAU * u * 3 + d.ph * 9), H * (1 - u) + .02, d.z + .4 * Math.cos(TAU * u * 2 + d.ph * 5)); e.set(TAU * u * 2, d.ph * 6, TAU * u * 3); q.setFromEuler(e); sc.set(d.s, .01, d.s * (o.paper ? 1.3 : .8)); mx.compose(ps, q, sc); ims[d.c].setMatrixAt(k, mx); });
    ims.forEach((m, i) => { m.count = cnt[i]; m.instanceMatrix.needsUpdate = true; });
  });
}
// water: a small low-poly grid whose vertices ripple (flat-shaded facets catch the light)
function s3SetWater(K, p, w, d, x, y, z, o = {}) {
  const Wd = K.Wd, T3 = K.T3, nx = o.nx || 12, nz = o.nz || 8;
  const geo = new T3.PlaneGeometry(w, d, nx, nz); geo.rotateX(-Math.PI / 2);
  const mat = new T3.MeshLambertMaterial({ color: new T3.Color(o.color || K.pal.water), flatShading: true, transparent: o.op != null, opacity: o.op ?? 1 });
  const m = new T3.Mesh(geo, mat); m.position.set(x, y, z); m.receiveShadow = true; m.userData.live = 1; p.add(m);
  const pos = geo.attributes.position, base = Float32Array.from(pos.array), A = (o.amp || .05) * Math.max(.25, s3SetAmb(Wd));
  Wd.anims.push(t => {
    const u1 = TAU * s3SetU(Wd, t, o.P || 3), u2 = TAU * s3SetU(Wd, t, (o.P || 3) * 1.5);
    for (let i = 0; i < pos.count; i++) { const bx = base[i * 3], bz = base[i * 3 + 2]; pos.array[i * 3 + 1] = A * (Math.sin(bx * 1.3 + u1) + .7 * Math.sin(bz * 1.7 - u2 + bx * .4)); }
    pos.needsUpdate = true; geo.computeVertexNormals();
  });
  return m;
}
// steam / smoke puffs (reuses s3Steam's cycle, bigger and slower when asked)
function s3SetSmoke(K, p, x, y, z, o = {}) {
  const Wd = K.Wd, puffs = [], n = o.n || 5, s0 = o.s || .25, col = o.color || '#eef0f2';
  for (let i = 0; i < n; i++) { const m = K.ico(p, col, .5, x, y, z, { cast: false, recv: false }); m.userData.live = 1; puffs.push(m); }
  Wd.anims.push(t => { puffs.forEach((m, i) => { const u = s3SetU(Wd, t, o.P || 3.2, i / n); m.position.set(x + .2 * Math.sin(u * 6 + i), y + u * (o.rise || 1.6), z + .15 * Math.cos(u * 4 + i)); const s = s0 * (.5 + u * 1.5) * (1 - sst((u - .6) / .4)) * sst(u / .12); m.scale.setScalar(Math.max(.001, s)); }); });
}
// a vehicle crossing the sky or the background on a straight line (plane, train, blimp); hidden off its run
function s3SetPass(K, g, a, b, P, o = {}) {
  const Wd = K.Wd; s3SetLive(g); const run = o.run ?? .45, ph = o.ph || 0, yaw = Math.atan2(b[0] - a[0], b[2] - a[2]);
  Wd.anims.push(t => { const u = s3SetU(Wd, t, P, ph) / run; g.visible = u < 1 && s3SetAmb(Wd) > 0; const k = clamp(u); g.position.set(lerp(a[0], b[0], k), lerp(a[1], b[1], k), lerp(a[2], b[2], k)); g.rotation.y = yaw; });
}
function s3SetPlane(K, p, s = 1, o = {}) {
  const g = K.grp(p), wc = o.color || '#f2f2ee', ac = o.accent || K.pal.awn[1];
  K.cyl(g, wc, .9 * s, 12 * s, 0, 0, 0, 8).rotation.x = Math.PI / 2; K.cone(g, wc, .9 * s, 1.6 * s, 0, 0, 6.8 * s, 8).rotation.x = Math.PI / 2;
  K.cone(g, wc, .9 * s, 2.4 * s, 0, .2 * s, -7.2 * s, 8).rotation.x = -Math.PI / 2;
  K.box(g, wc, 14 * s, .18 * s, 2.2 * s, 0, -.3 * s, .5 * s); K.box(g, wc, 4.6 * s, .14 * s, 1.2 * s, 0, .3 * s, -6.6 * s); K.box(g, ac, .16 * s, 2.4 * s, 1.6 * s, 0, 1.3 * s, -6.8 * s);
  [1, -1].forEach(sd => K.cyl(g, '#c9ccd2', .35 * s, 1.4 * s, sd * 3 * s, -.7 * s, .8 * s, 8).rotation.x = Math.PI / 2);
  K.box(g, ac, .05, .35 * s, 9 * s, .92 * s, .1 * s, 0, { cast: false }); K.box(g, ac, .05, .35 * s, 9 * s, -.92 * s, .1 * s, 0, { cast: false });
  if (o.lights !== false) { const l = K.sph(g, '#ff4a4a', .12 * s, 7 * s, -.25 * s, .5 * s, { basic: true, cast: false }); s3SetBlink(K, l, 1.1, .3); }
  return g;
}
function s3SetTrain(K, p, cars = 4, o = {}) {
  const g = K.grp(p), cols = [o.color || '#e8e6df', o.stripe || K.pal.awn[1]];
  for (let i = 0; i < cars; i++) { const z = -i * 9.4; K.cham(g, cols[0], 2.8, 3.1, 9, 0, 1.9, z); K.box(g, cols[1], 2.84, .5, 9, 0, 1.2, z, { cast: false }); K.box(g, '#2f3a48', 2.86, .8, 7.8, 0, 2.4, z, { cast: false }); }
  K.box(g, '#2f3a48', 2.6, 1.0, .1, 0, 2.5, 4.52, { cast: false });
  return g;
}
// daylight drift (set.drift): the light slides toward the next time of day across the world's chain (ping-pong in loops)
const S3SET_NEXT_TIME = { morning: 'day', day: 'golden', golden: 'dusk', dusk: 'night', night: 'dawn', dawn: 'morning', overcast: 'dusk' };
function s3SetLightDrift(Wd) {
  const set = Wd.set; if (!set.drift || !Wd.key || !Wd.hemi) return;
  const T3 = Wd.T3, cur = Object.keys(S3_TIMES).find(k => S3_TIMES[k] === Wd.tod) || Object.keys(S3_TIMES).find(k => S3_TIMES[k].sky === Wd.tod.sky) || 'day';
  const to = S3_TIMES[s3n(set.driftTo)] || S3_TIMES[S3SET_NEXT_TIME[cur] || 'dusk'], fr = Wd.tod;
  const ch = Wd.chain && Wd.chain.scenes, A = ch ? ch[0].a : 0, D = ch ? Math.max(1, ch[ch.length - 1].b - A) : 10;
  const c = k => new T3.Color(k), ks = [c(fr.key), c(to.key)], hs = [c(fr.hemiS), c(to.hemiS)], hg = [c(fr.hemiG), c(to.hemiG)], sk = [c(fr.sky), c(to.sky)], tmp = new T3.Color();
  const dir = (T) => new T3.Vector3(Math.sin(T.az * D2R) * Math.cos(T.el * D2R), Math.sin(T.el * D2R), Math.cos(T.az * D2R) * Math.cos(T.el * D2R));
  const d0 = dir(fr), d1 = dir(to), bg = Wd.scene.background && Wd.scene.background.isColor ? Wd.scene.background : null, outdoor = !Wd.interior;
  Wd.anims.push(t => {
    const u = Wd.loopP ? (1 - Math.cos(TAU * (t - A) / Wd.loopP)) / 2 : sst((t - A) / D);
    Wd.key.color.copy(ks[0]).lerp(ks[1], u); Wd.key.intensity = lerp(fr.keyI, to.keyI, u);
    Wd.hemi.color.copy(hs[0]).lerp(hs[1], u); Wd.hemi.groundColor.copy(hg[0]).lerp(hg[1], u); Wd.hemi.intensity = lerp(fr.hemi, to.hemi, u);
    if (Wd.keyDir) Wd.keyDir.copy(d0).lerp(d1, u).normalize();
    if (outdoor && bg) { tmp.copy(sk[0]).lerp(sk[1], u); bg.copy(tmp); if (Wd.scene.fog) Wd.scene.fog.color.copy(tmp); }
  });
}

// ---------- vehicles: drivable props (our own blocky designs; no makes, no logos) ----------
// s3SetVehicle(K, kind, o) → vehicle record { kind, name, g, body, seats:[{p:[lx,ly,lz], yaw, pose}], legs, park, poseAt(t), update(t) }
// built at the origin facing +z (+x is the driver's side). Directors move it with s3SetVehicleDrive(Wd, veh, pts, {t0, dur|speed, ease})
// and put a character in it with s3SetVehicleSeat(veh, i, t) → {x, y, z, yaw, pose} (world, at time t).
const S3SET_VEH_KINDS = { car: 'car', sedan: 'car', hatchback: 'car', suv: 'car', supercar: 'supercar', sportscar: 'supercar', lambo: 'supercar', racecar: 'supercar', van: 'van', minivan: 'van', truck: 'van',
  scooter: 'scooter', escooter: 'scooter', kickscooter: 'scooter', bus: 'bus', taxi: 'taxi', cab: 'taxi', bike: 'bike', bicycle: 'bike', cart: 'cart', golfcart: 'cart' };
function s3SetWheel(K, g, x, y, z, r, w, wheels) {
  const wg = K.grp(g, x, y, z); K.cyl(wg, '#2b2630', r, w, 0, 0, 0, 10).rotation.z = Math.PI / 2; K.cyl(wg, '#c9ccd2', r * .55, w + .03, 0, 0, 0, 5).rotation.z = Math.PI / 2;
  s3SetLive(wg); wheels.push({ g: wg, r }); return wg;
}
function s3SetVehicle(K, kind0, o = {}) {
  const Wd = K.Wd, pal = K.pal, kind = S3SET_VEH_KINDS[s3n(kind0)] || 'car', g = K.grp(o.parent || Wd.scene), body = K.grp(g), wheels = [], seats = [];
  const dark = '#2f3a48', glass = o.glass ? K.M(Wd.winDark || dark) : s3SetGlass(K, '#bfe0ee', .3), trim = '#2b2630';
  const col = o.color ? s3color(o.color, pal, pal.awn[0]) : kind === 'taxi' ? '#efc23a' : kind === 'supercar' ? pick2(['#e8c33a', '#d4574e', '#4fae6a', '#f08a3c'], Wd.seed) : kind === 'bus' ? pal.awn[1] : pick2(pal.awn.concat(pal.cloth.slice(0, 4)), s3hash(o.name || kind) + Wd.seed);
  let len = 3.8, wid = 1.8;
  const lights = (zf, zb, y, xs) => [1, -1].forEach(sd => { K.box(body, '#fbf3d8', .32, .13, .05, sd * xs, y, zf, { cast: false, basic: Wd.lit > .4 }); K.box(body, '#d4574e', .3, .11, .05, sd * xs, y + .04, zb, { cast: false }); });
  if (kind === 'car' || kind === 'taxi') {
    K.cham(body, col, 1.8, .62, 3.8, 0, .62, 0); K.box(body, s3dark(col, .25), 1.82, .14, 3.82, 0, .38, 0);
    [[.82, 1.05], [-.82, 1.05], [.82, -.95], [-.82, -.95]].forEach(([x, z]) => K.box(body, col, .09, .82, .09, x, 1.32, z));
    K.box(body, col, 1.74, .1, 2.15, 0, 1.76, 0); K.mesh(body, K.G.box(), glass, 1.6, .7, .04, 0, 1.33, 1.08, { cast: false, rx: -.35 });
    if (o.glass) { [1, -1].forEach(sd => K.mesh(body, K.G.box(), glass, .04, .62, 1.9, sd * .84, 1.32, .05, { cast: false })); K.mesh(body, K.G.box(), glass, 1.6, .62, .04, 0, 1.32, -.97, { cast: false }); }
    [.42, -.42].forEach(x => { K.box(body, '#3a3640', .55, .5, .14, x, 1.05, -.45); K.box(body, '#3a3640', .55, .12, .5, x, .86, -.2); });
    lights(1.91, -1.91, .72, .58);
    if (kind === 'taxi') { K.box(body, trim, .7, .26, .32, 0, 1.94, 0); K.sign(body, 'TAXI', .62, .2, 0, 1.94, .17, { bg: '#fbf3d8', fg: trim, size: .8 }); K.box(body, trim, 1.82, .1, 3.0, 0, .78, 0, { cast: false }); }
    [[.84, .34, 1.25], [-.84, .34, 1.25], [.84, .34, -1.2], [-.84, .34, -1.2]].forEach(([x, y, z]) => s3SetWheel(K, g, x, y, z, .34, .26, wheels));
    seats.push({ p: [.42, .82, -.25], yaw: 0, pose: 'sit' }, { p: [-.42, .82, -.25], yaw: 0, pose: 'sit' });
  } else if (kind === 'supercar') {
    len = 4.5; wid = 2.0;
    K.cham(body, col, 2.0, .5, 4.5, 0, .5, 0); K.box(body, '#22222a', 2.02, .14, 4.4, 0, .28, 0);
    const hood = K.box(body, col, 1.9, .14, 1.7, 0, .74, 1.35); hood.rotation.x = .16;
    K.box(body, col, 1.9, .3, 1.5, 0, .85, -1.45); K.box(body, '#22222a', 1.5, .06, 1.1, 0, 1.01, -1.45);
    [1, -1].forEach(sd => { K.box(body, '#22222a', .06, .3, 1.0, sd * 1.0, .6, -.6, { cast: false }); K.box(body, col, .1, .4, .9, sd * .92, .92, .1); });
    K.mesh(body, K.G.box(), glass, 1.7, .5, .04, 0, 1.05, .45, { cast: false, rx: -.95 }); K.box(body, trim, 1.74, .05, .05, 0, 1.24, .25);
    [1, -1].forEach(sd => K.box(body, '#22222a', .07, .38, .07, sd * .6, 1.18, -2.05)); K.box(body, s3dark(col, .15), 1.9, .07, .45, 0, 1.38, -2.05);
    [.4, -.4].forEach(x => { K.box(body, '#2b2630', .5, .45, .12, x, .9, -.55); K.box(body, '#2b2630', .5, .1, .55, x, .6, -.3); });
    [1, -1].forEach(sd => { K.box(body, '#fbf3d8', .45, .06, .05, sd * .62, .72, 2.26, { cast: false, basic: Wd.lit > .4 }); });
    K.box(body, '#e5545a', 1.6, .06, .05, 0, .82, -2.26, { cast: false, basic: true });
    [[.9, .36, 1.4], [-.9, .36, 1.4], [.9, .38, -1.35], [-.9, .38, -1.35]].forEach(([x, y, z], i) => s3SetWheel(K, g, x, y, z, i < 2 ? .34 : .38, .3, wheels));
    seats.push({ p: [.4, .6, -.35], yaw: 0, pose: 'sit' }, { p: [-.4, .6, -.35], yaw: 0, pose: 'sit' });
  } else if (kind === 'van') {
    len = 4.9; wid = 2.0;
    K.cham(body, col, 2.0, 1.75, 4.9, 0, 1.3, -.1); K.box(body, s3dark(col, .25), 2.02, .14, 4.92, 0, .48, -.1);
    K.mesh(body, K.G.box(), glass, 1.8, .7, .05, 0, 1.68, 2.36, { cast: false, rx: -.12 });
    [1, -1].forEach(sd => { K.mesh(body, K.G.box(), glass, .05, .6, 1.0, sd * 1.01, 1.7, 1.6, { cast: false }); K.mesh(body, K.G.box(), o.glass ? glass : K.M(dark), .05, .55, 2.4, sd * 1.01, 1.7, -.6, { cast: false }); });
    lights(2.36, -2.56, .9, .7);
    if (o.text) K.sign(body, s3SetTxt(o.text, 'DELIVERY', 18), 2.0, .45, 1.02, 1.1, -.6, { bg: '#fbf7ef', fg: s3dark(col, .4), size: .6, ry: Math.PI / 2 });
    [[.86, .38, 1.5], [-.86, .38, 1.5], [.86, .38, -1.6], [-.86, .38, -1.6]].forEach(([x, y, z]) => s3SetWheel(K, g, x, y, z, .38, .28, wheels));
    seats.push({ p: [.45, .95, 1.25], yaw: 0, pose: 'sit' }, { p: [-.45, .95, 1.25], yaw: 0, pose: 'sit' });
  } else if (kind === 'bus') {
    len = 10.4; wid = 2.5;
    K.cham(body, col, 2.5, 2.5, 10.4, 0, 1.75, 0); K.box(body, '#fbf7ef', 2.52, .5, 10.42, 0, .75, 0);
    [1, -1].forEach(sd => K.mesh(body, K.G.box(), o.glass ? glass : s3SetGlass(K, '#bfe0ee', .3), .05, .9, 9.2, sd * 1.26, 2.15, -.3, { cast: false }));
    K.mesh(body, K.G.box(), glass, 2.3, 1.2, .05, 0, 2.0, 5.21, { cast: false });
    K.box(body, trim, 1.8, .36, .06, 0, 2.8, 5.22); K.sign(body, s3SetTxt(o.text, 'EXPRESS', 14), 1.7, .3, 0, 2.8, 5.26, { bg: trim, fg: '#f2c14e', size: .75, basic: true });
    K.box(body, '#2b2630', .05, 1.9, 1.0, -1.27, 1.45, 4.0, { cast: false });
    lights(5.21, -5.21, .75, .9);
    [[1.1, .5, 3.4], [-1.1, .5, 3.4], [1.1, .5, -3.2], [-1.1, .5, -3.2]].forEach(([x, y, z]) => s3SetWheel(K, g, x, y, z, .5, .34, wheels));
    seats.push({ p: [.75, 1.05, 4.2], yaw: 0, pose: 'sit' }); for (let i = 0; i < 4; i++) [.7, -.7].forEach(x => seats.push({ p: [x, 1.05, 2.4 - i * 1.6], yaw: 0, pose: 'sit' }));
  } else if (kind === 'scooter') {
    len = 1.2; wid = .5;
    K.box(body, '#2b2630', .18, .06, .95, 0, .17, 0); const st = K.grp(body, 0, .17, .45); st.rotation.x = .18; K.cyl(st, '#9aa3ad', .025, 1.0, 0, .5, 0, 6); K.box(st, '#2b2630', .55, .04, .04, 0, 1.0, 0); K.box(body, col, .2, .12, .16, 0, .3, .5);
    [[0, .1, .48], [0, .1, -.45]].forEach(([x, y, z]) => s3SetWheel(K, g, x, y, z, .1, .07, wheels));
    seats.push({ p: [0, .2, -.08], yaw: 0, pose: 'stand' });
  } else if (kind === 'bike') {
    len = 1.7; wid = .5;
    const fr = (x1, y1, z1, x2, y2, z2) => { const m = K.box(body, col, .045, .045, Math.hypot(y2 - y1, z2 - z1), 0, (y1 + y2) / 2, (z1 + z2) / 2); m.rotation.x = -Math.atan2(y2 - y1, z2 - z1); };
    fr(0, .34, -.52, 0, .85, -.18); fr(0, .34, -.52, 0, .38, 0); fr(0, .38, 0, 0, .85, -.18); fr(0, .38, 0, 0, .95, .38); fr(0, .85, -.18, 0, .95, .38); fr(0, .34, .52, 0, 1.0, .4);
    K.box(body, '#2b2630', .14, .05, .26, 0, .9, -.2); K.box(body, '#2b2630', .5, .04, .04, 0, 1.02, .4);
    [[0, .34, .52], [0, .34, -.52]].forEach(([x, y, z]) => s3SetWheel(K, g, x, y, z, .33, .05, wheels));
    seats.push({ p: [0, .92, -.22], yaw: 0, pose: 'ride' });
  } else {   // cart
    len = 2.4; wid = 1.3;
    K.cham(body, col, 1.3, .4, 2.4, 0, .45, 0); [[.58, .95], [-.58, .95], [.58, -.95], [-.58, -.95]].forEach(([x, z]) => K.box(body, '#d8dadc', .05, 1.2, .05, x, 1.2, z)); K.box(body, '#fbf7ef', 1.35, .08, 2.2, 0, 1.82, 0);
    K.box(body, '#3a3640', 1.1, .45, .12, 0, .9, -.15); K.box(body, '#3a3640', 1.1, .12, .5, 0, .72, .1);
    [[.58, .22, .8], [-.58, .22, .8], [.58, .22, -.8], [-.58, .22, -.8]].forEach(([x, y, z]) => s3SetWheel(K, g, x, y, z, .22, .16, wheels));
    seats.push({ p: [.3, .72, .1], yaw: 0, pose: 'sit' }, { p: [-.3, .72, .1], yaw: 0, pose: 'sit' });
  }
  s3Bake(K, body);
  const veh = { kind, name: o.name || kind, g, body, wheels, seats, len, wid, legs: [], park: { x: 0, z: 0, yaw: 0 }, spin: 0 };
  veh.poseAt = t => s3SetVehiclePose(Wd, veh, t);
  veh.update = t => { const p = veh.poseAt(t), gy = Wd.groundY(p.x, p.z); g.position.set(p.x, gy, p.z); g.rotation.y = p.yaw; wheels.forEach(w => { w.g.rotation.x = p.dist / w.r; }); body.position.y = p.moving ? .02 * Math.sin(p.dist * 2.1) : 0; body.rotation.z = p.moving ? .012 * Math.sin(p.dist * 1.3) : 0; };
  return veh;
}
// polyline with arc length (open), sampled by distance
function s3SetPoly(pts) { const P = pts.map(p => [+p[0] || 0, +p[1] || 0]), cum = [0]; for (let i = 1; i < P.length; i++) cum.push(cum[i - 1] + Math.hypot(P[i][0] - P[i - 1][0], P[i][1] - P[i - 1][1])); return { P, cum, len: cum[cum.length - 1] }; }
function s3SetPolyAt(pl, s) { const { P, cum } = pl; s = clamp(s, 0, pl.len); let i = 1; while (i < cum.length - 1 && cum[i] < s) i++; const a = P[i - 1], b = P[i] || a, L = (cum[i] - cum[i - 1]) || 1, u = (s - cum[i - 1]) / L; return [lerp(a[0], b[0], u), lerp(a[1], b[1], u)]; }
function s3SetVehiclePose(Wd, veh, t) {
  let pose = { x: veh.park.x, z: veh.park.z, yaw: veh.park.yaw, dist: 0, moving: false };
  if (veh.spin) pose.yaw += TAU * s3SetU(Wd, t, veh.spin);
  let d0 = 0;
  for (const L of veh.legs) {
    let s;
    if (L.loop) s = L.pl.len * s3SetU(Wd, t, L.loop, L.ph || 0);
    else { if (t < L.t0) break; const u = clamp((t - L.t0) / L.T); s = L.pl.len * (L.ease === 'linear' ? u : L.ease === 'in' ? u * u : L.ease === 'out' ? 1 - (1 - u) * (1 - u) : sst(u)); }
    const [x, z] = s3SetPolyAt(L.pl, s), [ax, az] = s3SetPolyAt(L.pl, s - .6), [bx, bz] = s3SetPolyAt(L.pl, s + .6);
    pose = { x, z, yaw: Math.hypot(bx - ax, bz - az) > 1e-4 ? Math.atan2(bx - ax, bz - az) : pose.yaw, dist: d0 + s, moving: L.loop ? true : (t < L.t0 + L.T) };
    if (L.reverse) pose.yaw += Math.PI;
    d0 += L.pl.len;
  }
  return pose;
}
// S-DIRECT entry point: drive a vehicle along [[x,z],…] starting at t0 (seconds, chain time), for dur seconds or at speed m/s
function s3SetVehicleDrive(Wd, veh, pts, o = {}) {
  if (!veh || !Array.isArray(pts) || pts.length < 1) return null;
  const last = veh.legs.length ? veh.legs[veh.legs.length - 1] : null, start = last && !last.loop ? s3SetPolyAt(last.pl, last.pl.len) : [veh.park.x, veh.park.z];
  const pl = s3SetPoly([start].concat(pts.slice(0, 64)));
  const T = Math.max(.1, s3num(o.dur, pl.len / Math.max(.5, s3num(o.speed, 6))));
  const leg = { t0: s3num(o.t0, 0), T, pl, ease: o.ease || 'inout', reverse: !!o.reverse };
  if (o.loop) { leg.loop = s3num(o.loop, T); leg.ph = s3num(o.ph, 0); }
  veh.legs.push(leg); veh.legs.sort((a, b) => (a.loop ? -1e9 : a.t0) - (b.loop ? -1e9 : b.t0));
  return leg;
}
function s3SetVehicleSeat(veh, i = 0, t = 0) {
  const p = veh.poseAt(t), s = veh.seats[clamp(i | 0, 0, veh.seats.length - 1)], [wx, wz] = s3L2W(p.x, p.z, p.yaw, s.p[0], s.p[2]);
  return { x: wx, y: (veh.g.parent ? veh.g.position.y : 0) + s.p[1], z: wz, yaw: p.yaw + s.yaw, pose: s.pose, h: s.p[1] };
}
function s3SetFindVehicle(Wd, name) { const k = s3n(name); return (Wd.vehicleList || []).find(v => s3n(v.name) === k) || (Wd.vehicleList || []).find(v => v.kind === (S3SET_VEH_KINDS[k] || k)) || null; }
// park a drivable vehicle in the world: it becomes a place (walk "to" it; spots.door beside the driver's door)
function s3SetPlaceVehicle(K, kind, x, z, yaw, o = {}) {
  const Wd = K.Wd, veh = s3SetVehicle(K, kind, o); veh.park = { x, z, yaw }; if (o.spin) veh.spin = o.spin;
  (Wd.vehicleList = Wd.vehicleList || []).push(veh); const vu = t => veh.update(t); vu.keep = 1; Wd.anims.push(vu); veh.update(0);
  const door = s3L2W(x, z, yaw, veh.wid / 2 + .75, -.2);
  const pl = s3Place(Wd, veh.name, { kind: 'vehicle', p: door, face: yaw - Math.PI / 2, view: yaw + .9, r: Math.max(3, veh.len * .8), aliases: [veh.kind, 'car', 'ride', 'vehicle', 'wheels'].concat(o.aliases || []), spots: { door: { p: door, face: yaw - Math.PI / 2 } } });
  pl.vehicle = veh;
  return veh;
}
// ambient traffic along open lanes: lanes [{a:[x,z], b:[x,z], n, P, kinds}] — wraps off-screen, wheels turn, a few make a passing sound
function s3SetTraffic(K, lanes, o = {}) {
  const Wd = K.Wd, amb = s3SetAmb(Wd); if (!(amb > 0)) return [];
  Wd.movers = Wd.movers || []; Wd.vehicles = Wd.vehicles || []; const out = [];
  lanes.forEach((ln, li) => {
    const n = Math.max(ln.min || 0, Math.round((ln.n || 2) * amb)), P = ln.P || 14;
    for (let i = 0; i < n; i++) {
      const kd = pick2(ln.kinds || ['car', 'car', 'taxi', 'van'], i * 7 + li * 3 + Wd.seed), ph = (i + (li * .37)) / n + (s3hash(`tr${li}${i}`) % 10) / 100;
      const veh = s3SetVehicle(K, kd, { glass: kd !== 'bike' && kd !== 'scooter', color: ln.colors ? pick2(ln.colors, i + li) : undefined, text: ln.text });
      veh.legs.push({ loop: P, ph, pl: s3SetPoly([ln.a, ln.b]) });
      if (kd === 'bike' || kd === 'scooter') s3SetRider(K, veh, i + li * 5);
      Wd.anims.push(t => veh.update(t)); Wd.movers.push(veh.g); out.push(veh);
      if (i === 0 && li < 2) Wd.vehicles.push({ P: Wd.per(P), ph: frac(ph), x0: ln.a[0], x1: ln.b[0], z: ln.a[1] });
    }
  });
  return out;
}
// a background rider on a bike/scooter: one of our blocky people, pedalling (legs/arms posed directly; no director needed)
function s3SetRider(K, veh, i) {
  const Wd = K.Wd; if (typeof s3Person !== 'function') return;
  let rig; try { rig = s3Person(K, { name: `rider${i}`, look_seed: `rider${Wd.seed}-${i}`, kind: 'person', hat: i % 2 ? 'helmet' : null }); } catch (e) { return; }
  const s = veh.seats[0], ride = s.pose === 'ride'; veh.g.add(rig.root); rig.root.position.set(s.p[0], 0, s.p[2]);
  rig.body.position.y = ride ? s.p[1] - rig.hipY * rig.sc : s.p[1];
  rig.root.traverse(m => { m.userData.live = 1; m.userData.rxChar = 1; });
  Wd.anims.push(t => {
    const u = TAU * s3SetU(Wd, t, .9, i * .3);
    if (ride) [0, 1].forEach(k => { const a = u + k * Math.PI; rig.hip[k].rotation.x = -1.25 + .38 * Math.sin(a); rig.kn[k].rotation.x = 1.25 + .38 * Math.sin(a + 1.6); });
    else { rig.hip[0].rotation.x = -.15; rig.hip[1].rotation.x = .2; rig.kn[1].rotation.x = .25; }
    [0, 1].forEach(k => { rig.sh[k].rotation.x = ride ? -1.05 : -.9; });
    rig.spine.rotation.x = ride ? .28 : .08;
  });
}

// ---------- interior shell: floor, four walls (each its own occluder/solid), optional ceiling with light panels ----------
// walls are groups whose local +z points into the room; decorate them in wall-local coords (x along the wall, y up, z>0 inside)
function s3SetShell(K, set, o) {
  const Wd = K.Wd, sc = Wd.scene, w = o.w, d = o.d, h = o.h || 3.2, B = -d / 2, F = d / 2, L = -w / 2, R = w / 2;
  const floorC = s3color(set.floor, K.pal, o.floor), wallC = s3color(set.wall, K.pal, o.wall);
  const S = K.grp(sc);
  K.box(S, o.outside || s3mix(K.Wd.tod.stars ? '#2a3150' : K.Wd.tod.far, '#ffffff', .25), 160, .1, 160, 0, -.08, 0, { cast: false });
  K.box(S, floorC, w, .06, d, 0, 0, 0, { cast: false, tex: o.lines ? 'wood' : o.tiles ? 'tile' : 'none' });
  if (o.lines) for (let i = -w / 2 + o.lines; i < w / 2; i += o.lines) K.box(S, s3dark(floorC, .08), .02, .005, d, i, .032, 0, { cast: false });
  if (o.tiles) for (let j = -d / 2 + o.tiles; j < d / 2; j += o.tiles) K.box(S, s3dark(floorC, .08), w, .005, .02, 0, .033, j, { cast: false });
  const walls = {};
  [['back', 0, B, 0, w], ['left', L, 0, Math.PI / 2, d], ['right', R, 0, -Math.PI / 2, d], ['front', 0, F, Math.PI, w]].forEach(([k, x, z, ry, len]) => {
    if ((o.open || []).includes(k)) return;
    const g = K.grp(sc, x, 0, z, ry), c = k === 'left' || k === 'right' ? s3dark(wallC, .06) : wallC;
    K.box(g, c, len + .4, h, .2, 0, h / 2, -.1, { cast: false, tex: 'plaster' }); K.box(g, o.base || s3dark(wallC, .3), len + .4, .14, .24, 0, .07, -.1, { cast: false });
    walls[k] = { g, len };
  });
  let ceil = null;
  if (o.ceiling) {
    ceil = K.grp(sc, 0, h, 0); K.box(ceil, o.ceiling === true ? '#e9e7e1' : o.ceiling, w + .4, .14, d + .4, 0, .07, 0, { cast: false });
    const pc = o.panelC || '#f6f7f0';
    for (let x = -w / 2 + 2; x < w / 2 - 1; x += o.panelGap || 3) for (let z = -d / 2 + 1.8; z < d / 2 - 1; z += o.panelGap || 3) K.box(ceil, pc, 1.2, .04, .6, x, -.01, z, { cast: false, basic: true });
  }
  const sh = { S, walls, ceil, w, d, h, B, F, L, R, wallC, floorC,
    done() {
      s3Bake(K, S);
      // walls: normal keep-out boxes, but occluder boxes reach up high, so a lens looking in over a wall top hides that wall
      Object.values(walls).forEach(({ g }) => { s3Bake(K, g); s3Reg(Wd, g, { occ: false }); g.updateMatrixWorld(true); const b = new K.T3.Box3().setFromObject(g); b.max.y = 80; Wd.occ.push({ box: b, obj: g }); });
      if (ceil) { s3Bake(K, ceil); s3Reg(Wd, ceil); }
      Wd.room = { w, d, h, dio: false, kind: set.kind }; Wd.interior = true; Wd.groundY = o.groundY || (() => 0);
      if (sc.fog) { sc.fog.near = 60; sc.fog.far = 200; }
      sc.background = new K.T3.Color(o.bg || (Wd.tod.stars ? '#1c2540' : s3mix(Wd.tod.sky, '#ffffff', .15)));
    } };
  return sh;
}
// window with a flat-band view (skyline / sky / pre-dawn) drawn once; optional floor-to-ceiling
function s3SetViewTex(K, kind) {
  const Wd = K.Wd; Wd.viewT = Wd.viewT || {}; if (Wd.viewT[kind]) return Wd.viewT[kind];
  const r = rng(s3hash(kind) + Wd.seed), night = Wd.tod.stars;
  return (Wd.viewT[kind] = s3SetCanvas(K, 512, 256, (g, w, h) => {
    const bands = kind === 'predawn' ? ['#1b2246', '#2b2f5e', '#4a3b6e', '#8a4f6e', '#e08a5a'] : night ? ['#18203c', '#1f2a47', '#2c3b5f'] : kind === 'haze' ? ['#b9c7cf', '#c7d2d6', '#d5dcdc', '#e2e2da'] : [s3mix(Wd.tod.sky, '#ffffff', .05), s3mix(Wd.tod.sky, '#ffffff', .2), s3mix(Wd.tod.sky, '#ffffff', .35)];
    bands.forEach((c, i) => { g.fillStyle = c; g.fillRect(0, h * i / bands.length * .8, w, h); });
    if (kind === 'predawn' || night) { g.fillStyle = '#f4f0dc'; for (let i = 0; i < 40; i++) g.fillRect(r() * w, r() * h * .45, 2, 2); }
    if (kind === 'sky') return;
    const layers = kind === 'haze' ? [['#a9b6bf', .35], ['#8e9ba6', .5], ['#6f7d8a', .62]] : kind === 'predawn' || night ? [['#2a2850', .45], ['#1a1a36', .6]] : [[s3mix(Wd.tod.far, '#ffffff', .2), .45], [s3dark(Wd.tod.far, .15), .6]];
    layers.forEach(([c, base], li) => { let x = 0; while (x < w) { const bw = 18 + r() * 40, bh = h * (base * .5 + r() * base * .7); g.fillStyle = c; g.fillRect(x, h - bh, bw - 2, bh); if (li === layers.length - 1) { g.fillStyle = kind === 'haze' ? '#c8d2d8' : '#ffd27a'; for (let y = h - bh + 6; y < h - 4; y += 9) for (let xx = x + 3; xx < x + bw - 6; xx += 7) if (r() < (kind === 'haze' ? .5 : .3)) g.fillRect(xx, y, 3, 4); } x += bw; } });
  }));
}
function s3SetViewWin(K, wg, kind, x, y, w, h, o = {}) {
  const m = K.mesh(wg, K.G.plane(), K.M('#ffffff', { map: s3SetViewTex(K, kind), basic: true }), w, h, 1, x, y, .02, { cast: false, recv: false });
  const fr = o.frame || '#e8e6df';
  K.box(wg, fr, w + .14, .1, .08, x, y + h / 2, .04, { cast: false }); K.box(wg, fr, w + .14, .14, .14, x, y - h / 2, .06, { cast: false });
  for (let k = 0; k <= (o.mull ?? Math.max(1, Math.round(w / 1.6))); k++) K.box(wg, fr, .08, h, .08, x - w / 2 + w * k / (o.mull ?? Math.max(1, Math.round(w / 1.6))), y, .04, { cast: false });
  return m;
}
// ceiling fan (spins), pendant lamp
function s3SetFan(K, p, x, y, z, P = .8) { const g = K.grp(p, x, y, z); K.cyl(g, '#d8dadc', .03, .4, 0, -.2, 0, 6); const bl = K.grp(g, 0, -.42, 0); K.cyl(bl, '#d8dadc', .12, .1, 0, 0, 0, 8); for (let i = 0; i < 4; i++) { const b = K.box(bl, '#a8754f', .16, .02, .7, 0, 0, 0); b.position.set(Math.sin(i * Math.PI / 2) * .4, 0, Math.cos(i * Math.PI / 2) * .4); b.rotation.y = i * Math.PI / 2; } s3SetSpin(K, bl, 'y', P); return g; }
function s3SetPendant(K, p, x, y, z, col) { const g = K.grp(p, x, y, z); K.cyl(g, '#2b2630', .01, .8, 0, -.4, 0, 4); K.cone(g, col || '#2b2630', .22, .2, 0, -.85, 0, 8); K.sph(g, '#ffe2a0', .07, 0, -.96, 0, { basic: true, cast: false }); return g; }

// ---------- furniture & fixtures (all built in a parent group; seats registered in world coords — parent must sit at the origin) ----------
function s3SetF(K, p, kind, x, z, ry = 0, o = {}) {
  const Wd = K.Wd, pal = K.pal, g = K.grp(p, x, o.y || 0, z, ry), dk = '#2b2630', wood = o.wood || pal.wood;
  const W2 = (lx, lz) => s3L2W(x, z, ry, lx, lz);
  const seat = (lx, lz, yaw, h, place) => { const [wx, wz] = W2(lx, lz); s3Seat(Wd, wx, wz, ry + yaw, h + (o.y || 0), { place: place ?? o.place }); };
  switch (kind) {
    case 'odesk': {   // desk with one or more monitors (animated screens), keyboard, optional cabinet
      const dw = o.w || 1.6; K.box(g, o.top || '#e9e4d8', dw, .06, .8, 0, .76, 0); [1, -1].forEach(sd => K.box(g, '#5a5f68', .05, .74, .7, sd * (dw / 2 - .05), .37, 0));
      const n = o.mon || 1, kinds = o.screens || ['chart', 'code', 'candles', 'call'];
      for (let i = 0; i < n; i++) { const a = (i - (n - 1) / 2) * .22, mx = (i - (n - 1) / 2) * .58; const mg = K.grp(g, mx, .79, -.18 - Math.abs(a) * .3, -a); s3SetDisplay(K, mg, kinds[(i + (o.si || 0)) % kinds.length], .52, .3, 0, .36, 0, 0, { stand: .2 }); }
      K.box(g, '#3a3640', .5, .02, .16, 0, .8, .15); K.box(g, '#3a3640', .07, .02, .1, .38, .8, .16);
      if (o.mug) { K.cyl(g, pick2(pal.awn, x * 7 + z), .05, .1, -dw / 2 + .2, .84, .1, 8); }
      break; }
    case 'ochair': { const c = o.color || '#3a3f4a'; K.cham(g, c, .52, .1, .5, 0, .48, 0); K.cham(g, c, .5, .6, .08, 0, .85, -.24); K.cyl(g, '#5a5f68', .04, .4, 0, .25, 0, 6); for (let i = 0; i < 5; i++) { const a = i * TAU / 5; K.box(g, '#5a5f68', .04, .04, .3, Math.sin(a) * .14, .05, Math.cos(a) * .14).rotation.y = a; } seat(0, .03, 0, .53); break; }
    case 'cabinet': { const c = o.color || '#8a929c'; K.box(g, c, .5, o.h || 1.3, .6, 0, (o.h || 1.3) / 2, 0); const n = Math.round((o.h || 1.3) / .42); for (let i = 0; i < n; i++) { K.box(g, s3dark(c, .1), .44, .02, .01, 0, .42 * (i + 1) - .04, .305, { cast: false }); K.box(g, '#d8dadc', .14, .03, .03, 0, .42 * i + .25, .31, { cast: false }); } break; }
    case 'whiteboard': { K.box(g, '#c9ccd2', o.w || 3, 1.5, .06, 0, 1.55, 0); s3SetBoard(K, g, o.lines || ['PLAN'], (o.w || 3) - .12, 1.38, 0, 1.55, .035, { bg: '#fbfbf7', fg: '#2a5a9a', colors: ['#2a5a9a', '#2b2630', '#c0453f', '#2b2630', '#3f8a4a'], arrow: o.arrow !== false ? '#c0453f' : null }); K.box(g, '#c9ccd2', (o.w || 3) * .6, .04, .1, 0, .78, .05); break; }
    case 'pingpong': {
      K.box(g, '#2f6e5a', 1.5, .05, 2.7, 0, .76, 0); K.box(g, '#fbf7ef', .02, .052, 2.7, 0, .762, 0, { cast: false }); K.box(g, '#fbf7ef', 1.5, .052, .02, 0, .762, 1.34, { cast: false }); K.box(g, '#fbf7ef', 1.5, .052, .02, 0, .762, -1.34, { cast: false });
      K.box(g, '#f4f2ee', 1.6, .15, .02, 0, .86, 0, { cast: false }); [[.65, 1.15], [-.65, 1.15], [.65, -1.15], [-.65, -1.15]].forEach(([a, b]) => K.box(g, dk, .05, .74, .05, a, .37, b));
      const ball = K.sph(g, '#f6a23a', .035, 0, 1, 0, { cast: false }); ball.userData.live = 1;
      Wd.anims.push(t => { const u = s3SetU(Wd, t, 1.6), s = u < .5 ? u * 2 : 2 - u * 2, k = frac(u * 2); ball.position.set(.3 * Math.sin(TAU * u), .8 + .4 * Math.sin(Math.PI * k), lerp(-1.1, 1.1, s)); ball.visible = s3SetAmb(Wd) > 0; });
      break; }
    case 'snackwall': { const sw = o.w || 3; K.box(g, wood, sw, 2.1, .4, 0, 1.05, 0); for (let r = 0; r < 4; r++) { K.box(g, s3dark(wood, .3), sw - .12, .42, .34, 0, .3 + r * .48, .04); for (let b = 0; b < sw * 4; b++) K.box(g, pick2(['#e5545a', '#f2c14e', '#4fae6a', '#3c8db3', '#f08a3c', '#b48ead'], b * 3 + r * 5), .17, .22 + (b % 3) * .04, .2, -sw / 2 + .2 + b * .24, .23 + r * .48 + (b % 3) * .02, .08); } break; }
    case 'standdesk': { K.box(g, '#e9e4d8', 1.4, .06, .7, 0, 1.08, 0); [1, -1].forEach(sd => K.box(g, '#5a5f68', .08, 1.05, .08, sd * .6, .53, 0)); K.box(g, '#5a5f68', 1.3, .05, .5, 0, .03, 0); s3SetDisplay(K, g, 'chart', .55, .32, 0, 1.45, -.15, 0, { stand: .15 }); break; }
    case 'beanbag': { K.ico(g, o.color || pal.awn[2], .45, 0, .3, 0, { sy: .65 }); K.ico(g, o.color || pal.awn[2], .3, 0, .48, -.25, { sy: .9 }); seat(0, .05, 0, .38); break; }
    case 'squatrack': {
      [[.65, .5], [-.65, .5], [.65, -.5], [-.65, -.5]].forEach(([a, b]) => K.box(g, '#2b2630', .08, 2.3, .08, a, 1.15, b)); [[.5], [-.5]].forEach(([b]) => K.box(g, '#2b2630', 1.38, .08, .08, 0, 2.3, b));
      K.cyl(g, '#c9ccd2', .025, 2.2, 0, 1.45, .5, 6).rotation.z = Math.PI / 2; [1, -1].forEach(sd => { K.cyl(g, '#2b2630', .23, .06, sd * .9, 1.45, .5, 12).rotation.z = Math.PI / 2; K.cyl(g, o.color || '#d4574e', .2, .05, sd * .82, 1.45, .5, 12).rotation.z = Math.PI / 2; });
      break; }
    case 'gbench': { K.cham(g, o.color || '#2b2630', .32, .1, 1.2, 0, .45, 0); K.box(g, '#5a5f68', .08, .4, .08, 0, .2, .4); K.box(g, '#5a5f68', .08, .4, .08, 0, .2, -.4); K.box(g, '#5a5f68', .5, .04, .06, 0, .02, 0); seat(0, 0, Math.PI / 2, .5); break; }
    case 'treadmill': {
      K.box(g, '#3a3f4a', .85, .18, 1.9, 0, .09, 0); [1, -1].forEach(sd => K.box(g, '#5a5f68', .05, 1.2, .05, sd * .4, .7, .8)); K.box(g, '#3a3f4a', .9, .3, .12, 0, 1.3, .82); s3SetDisplay(K, g, 'chart', .3, .16, 0, 1.32, .76, Math.PI + .3);
      const bt = s3SetCanvas(K, 16, 64, (c, w, h) => { c.fillStyle = '#1f1f26'; c.fillRect(0, 0, w, h); c.fillStyle = '#3a3a44'; for (let y = 0; y < h; y += 8) c.fillRect(0, y, w, 3); }, { wrap: true }); bt.repeat.set(1, 3);
      const bm = new K.T3.MeshBasicMaterial({ map: bt, color: '#888888' }); K.mesh(g, K.G.plane(), bm, .62, 1.6, 1, 0, .185, -.05, { rx: -Math.PI / 2, cast: false });
      const P = 1.1 + (s3hash(`${x}${z}`) % 5) * .1; Wd.anims.push(t => { bt.offset.y = s3SetU(Wd, t, P) * (s3SetAmb(Wd) > 0 ? 1 : 0); });
      break; }
    case 'dbrack': { const rw = o.w || 2.4; K.box(g, '#3a3f4a', rw, .08, .5, 0, .55, 0); K.box(g, '#3a3f4a', rw, .08, .45, 0, .95, -.1); [1, -1].forEach(sd => K.box(g, '#3a3f4a', .08, .95, .5, sd * rw / 2, .47, 0));
      for (let i = 0; i < rw / .3 - 1; i++) [[.62, .08], [1.02, -.08]].forEach(([y, zz], k) => { const xx = -rw / 2 + .3 + i * .3, s = .06 + i * .006 + k * .02; K.box(g, '#2b2630', .1, s * 2, s * 2, xx - .06, y, zz); K.box(g, '#2b2630', .1, s * 2, s * 2, xx + .06, y, zz); K.cyl(g, '#c9ccd2', .015, .1, xx, y, zz, 5).rotation.z = Math.PI / 2; }); break; }
    case 'punchbag': { K.box(g, '#2b2630', .06, .06, 1, 0, 2.95, -.5); const sw = K.grp(g, 0, 2.9, 0); K.cyl(sw, '#5a5f68', .01, .5, 0, -.25, 0, 4); K.cyl(sw, o.color || '#c0453f', .22, 1.1, 0, -1.05, 0, 10); s3SetLive(sw); Wd.anims.push(t => { const a = .12 * s3SetAmb(Wd); sw.rotation.x = a * s3SetSin(Wd, t, 2.2); sw.rotation.z = a * .5 * s3SetSin(Wd, t, 3.1, .2); }); break; }
    case 'armchair': { const c = o.color || pal.awn[3]; K.cham(g, c, .8, .42, .75, 0, .3, 0); K.cham(g, c, .8, .7, .18, 0, .72, -.3); [1, -1].forEach(sd => K.cham(g, c, .14, .5, .75, sd * .38, .48, 0)); seat(0, .05, 0, .52); break; }
    case 'boommic': { K.box(g, dk, .12, .04, .12, 0, .79, 0); const a = K.grp(g, 0, .8, 0); a.rotation.x = .5; K.cyl(a, dk, .015, .55, 0, .27, 0, 4); const b = K.grp(a, 0, .55, 0); b.rotation.x = 1.1; K.cyl(b, dk, .015, .45, 0, .22, 0, 4); K.cyl(b, '#4a4a54', .045, .18, 0, .5, 0, 8); K.sph(b, '#6a6a74', .05, 0, .6, 0); break; }
    case 'panel': { const c = o.color || '#3a4a5e'; for (let i = 0; i < (o.n || 6); i++) { const px = (i % 3 - 1) * .62, py = (i / 3 | 0) * .62; K.box(g, i % 2 ? c : s3dark(c, .18), .56, .56, .08, px, py, 0); for (let k = 0; k < 3; k++) K.box(g, s3dark(c, .3), .5, .05, .1, px, py - .18 + k * .18, .01, { cast: false }); } break; }
    case 'onair': { K.box(g, dk, 1.1, .38, .1, 0, 0, 0); const on = K.sign(g, o.text || 'ON AIR', 1.0, .3, 0, 0, .055, { bg: '#e5303a', fg: '#ffffff', size: .7, basic: true }); s3SetLive(on); Wd.anims.push(t => { const u = s3SetU(Wd, t, 2.4); const k = s3SetAmb(Wd) > 0 ? (u < .5 ? 1 : .7) : 1; on.material.color && on.material.color.setScalar(k); }); on.material = on.material.clone(); break; }
    case 'cafetable': { K.cyl(g, o.top || '#fbf7ef', .38, .05, 0, .74, 0, 10); K.cyl(g, dk, .04, .72, 0, .36, 0, 6); K.cyl(g, dk, .22, .03, 0, .015, 0, 8);
      if (o.chairs !== 0) [[0, .68, Math.PI], [0, -.68, 0]].slice(0, o.chairs || 2).forEach(([cx, cz, cy]) => { const c = K.grp(g, cx, 0, cz, cy); K.box(c, o.chair || wood, .42, .05, .42, 0, .46, 0); K.box(c, o.chair || wood, .42, .42, .04, 0, .7, -.2); [[1, 1], [-1, 1], [1, -1], [-1, -1]].forEach(([a, b]) => K.box(c, dk, .03, .46, .03, a * .18, .23, b * .18)); seat(cx, cz + (cz > 0 ? -.03 : .03), cy, .49); });
      if (o.cup !== false) { K.cyl(g, '#fbf7ef', .05, .1, .12, .82, .05, 8); s3Steam(K, g, .12, .88, .05); }
      break; }
    case 'stool': { K.cyl(g, o.color || wood, .18, .05, 0, .74, 0, 8); K.cyl(g, dk, .03, .72, 0, .36, 0, 5); K.cyl(g, dk, .14, .02, 0, .3, 0, 8); seat(0, 0, 0, .77); break; }
    case 'espresso': { K.box(g, '#c9ccd2', .7, .5, .45, 0, .25, 0); K.box(g, '#2b2630', .5, .08, .1, 0, .3, .23); [1, -1].forEach(sd => K.cyl(g, '#2b2630', .03, .12, sd * .15, .2, .25, 6)); K.cyl(g, '#fbf7ef', .04, .07, .15, .07, .25, 6); s3SetSmoke(K, g, .25, .55, .1, { s: .07, rise: .6, P: 2.6, n: 4 }); break; }
    case 'counter': { const cw = o.w || 3; K.box(g, o.color || wood, cw, 1.0, .7, 0, .5, 0); K.box(g, o.top || '#e9e4d8', cw + .08, .06, .78, 0, 1.03, 0); break; }
    case 'pastry': { K.box(g, '#e9e4d8', 1.3, .7, .6, 0, .35, 0); K.mesh(g, K.G.box(), s3SetGlass(K, '#dff0f6', .35), 1.3, .4, .6, 0, .9, 0, { cast: false }); for (let i = 0; i < 6; i++) K.ico(g, pick2(['#d9a35a', '#e98a9a', '#8a5a3c', '#f2d04a'], i), .08, -.5 + i * .2, .78, (i % 2) * .15 - .07); break; }
    case 'nightstand': { K.box(g, wood, .5, .55, .45, 0, .275, 0); K.box(g, s3dark(wood, .2), .44, .02, .01, 0, .3, .23, { cast: false }); break; }
    case 'alarm': {   // digital alarm clock showing the spec time; the colon blinks, the screen glows
      const tm = s3SetTxt(o.text, '5:00', 8), dg = K.grp(g, 0, 0, 0); K.box(dg, dk, .34, .16, .14, 0, .08, 0);
      const [hh, mm] = tm.includes(':') ? tm.split(':') : [tm, ''];
      const tex = (colon) => s3SetCanvas(K, 128, 48, (c, w, h) => { c.fillStyle = '#120b0b'; c.fillRect(0, 0, w, h); c.fillStyle = '#ff4a3a'; s3SetFitText(c, mm ? `${hh}${colon ? ':' : ' '}${mm}` : tm, w / 2, h / 2 + 2, w - 12, 36, 800); });
      const m1 = K.mesh(dg, K.G.plane(), new K.T3.MeshBasicMaterial({ map: tex(1) }), .3, .11, 1, 0, .085, .072, { cast: false }); const t2 = tex(0);
      if (mm) { s3SetLive(m1); const t1 = m1.material.map; Wd.anims.push(t => { m1.material.map = s3SetU(Wd, t, 1) < .5 || !(s3SetAmb(Wd) > 0) ? t1 : t2; }); }
      break; }
    case 'lectern': { K.mesh(g, K.G.taper(.8), wood, .7, 1.1, .5, 0, .55, 0); K.box(g, s3dark(wood, .2), .8, .06, .55, 0, 1.12, -.02).rotation.x = -.2; if (o.text) K.sign(g, o.text, .55, .22, 0, .75, .26, { bg: '#fbf7ef', size: .6 }); break; }
    case 'bookshelf': { const bw = o.w || 2, bh = o.h || 2.4; K.box(g, wood, bw, bh, .4, 0, bh / 2, 0); const rows = Math.round(bh / .45); for (let r = 0; r < rows; r++) { K.box(g, s3dark(wood, .35), bw - .1, .38, .34, 0, .25 + r * .45, .04); let bx = -bw / 2 + .1; let i = 0; while (bx < bw / 2 - .15) { const t = .06 + (s3hash(`${x}${z}${r}${i}`) % 5) * .012, hh = .26 + (s3hash(`${z}${r}${i}`) % 4) * .025; K.box(g, pick2(['#c0453f', '#3c6e8e', '#d9a23a', '#4f7f5a', '#7a5a8e', '#e8e0cc', '#2f4858'], s3hash(`${x}${r}${i}`)), t, hh, .26, bx + t / 2, .1 + r * .45 + hh / 2, .06); bx += t + .01; i++; } } break; }
    case 'readtable': { const tw = o.w || 3; K.box(g, wood, tw, .07, 1.1, 0, .76, 0); [[1, 1], [-1, 1], [1, -1], [-1, -1]].forEach(([a, b]) => K.box(g, s3dark(wood, .3), .08, .74, .08, a * (tw / 2 - .15), .37, b * .45));
      for (let i = 0; i < Math.floor(tw / 1.2); i++) { const lx = -tw / 2 + .6 + i * 1.2; K.cyl(g, '#3f6a4a', .12, .1, lx, 1.12, 0, 8); K.cyl(g, '#c9a23a', .015, .3, lx, .94, 0, 4); [[.75, Math.PI], [-.75, 0]].forEach(([cz, cy]) => { const c = K.grp(g, lx, 0, cz, cy); K.box(c, wood, .44, .05, .42, 0, .46, 0); K.box(c, wood, .44, .45, .04, 0, .7, -.2); [[1, 1], [-1, 1], [1, -1], [-1, -1]].forEach(([a, b]) => K.box(c, s3dark(wood, .3), .03, .46, .03, a * .18, .23, b * .18)); seat(lx, cz + (cz > 0 ? -.03 : .03), cy, .49); }); if (i % 2 === 0) K.box(g, pick2(pal.awn, i), .2, .04, .28, lx + .3, .81, .2); }
      break; }
    case 'booth': {   // career-fair booth: back banner with spec text, table with skirt, flyers, a little screen
      const c = o.color || pal.awn[0], bw = 2.6; K.box(g, '#d8dadc', .06, 2.4, .06, -bw / 2, 1.2, -.9); K.box(g, '#d8dadc', .06, 2.4, .06, bw / 2, 1.2, -.9);
      K.box(g, c, bw, 1.0, .05, 0, 1.9, -.9); K.sign(g, o.text || 'NOW HIRING', bw - .2, .7, 0, 1.9, -.87, { bg: c, fg: '#ffffff', size: .55 });
      K.box(g, '#fbf7ef', 1.8, .05, .7, 0, .76, -.1); K.box(g, c, 1.8, .7, .02, 0, .4, .25); K.sign(g, (o.tag || 'INTERNSHIPS'), 1.4, .3, 0, .45, .265, { bg: c, fg: '#ffffff', size: .55 });
      for (let i = 0; i < 4; i++) K.box(g, pick2(['#fbf7ef', '#f2c14e', '#9fd0e6'], i), .2, .02, .28, -.6 + i * .25, .8, 0);
      const bal = K.grp(g, bw / 2 - .1, 0, -.8); K.cyl(bal, '#fbf7ef', .006, 1.6, 0, 1.3, 0, 4); K.ico(bal, s3mix(c, '#ffffff', .2), .22, 0, 2.2, 0, { sy: 1.15 }); s3SetSway(K, bal, .08, 2.6);
      break; }
    case 'boardtable': { const tw = o.w || 5; K.cham(g, o.top || '#3a2a24', 1.6, .08, tw, 0, .76, 0); K.box(g, '#2b2630', 1.0, .7, tw - 1, 0, .38, 0);
      for (let i = 0; i < Math.floor(tw / 1.1); i++) [1, -1].forEach(sd => { const lz = -tw / 2 + .65 + i * 1.1, c = K.grp(g, sd * 1.15, 0, lz, -sd * Math.PI / 2); const cc = o.chair || '#2b2630'; K.cham(c, cc, .55, .1, .52, 0, .5, 0); K.cham(c, cc, .55, .75, .1, 0, .95, -.25); K.cyl(c, '#5a5f68', .04, .42, 0, .25, 0, 5); seat(sd * 1.12, lz, -sd * Math.PI / 2, .55); });
      [1, -1].forEach(sd => { const c = K.grp(g, 0, 0, sd * (tw / 2 + .55), sd > 0 ? Math.PI : 0); K.cham(c, o.chair || '#2b2630', .6, .1, .55, 0, .5, 0); K.cham(c, o.chair || '#2b2630', .6, .95, .1, 0, 1.05, -.26); seat(0, sd * (tw / 2 + .52), sd > 0 ? Math.PI : 0, .55); });
      break; }
    case 'teller': { const n = o.n || 3, tw = n * 1.8; K.box(g, o.color || '#7a5a44', tw, 1.1, .7, 0, .55, 0); K.box(g, '#e9e4d8', tw + .1, .06, .8, 0, 1.12, 0); for (let i = 0; i <= n; i++) K.box(g, '#c9a23a', .05, 1.0, .05, -tw / 2 + i * 1.8, 1.65, -.1); K.mesh(g, K.G.box(), s3SetGlass(K, '#dff0f6', .25), tw, 1.0, .03, 0, 1.65, -.1, { cast: false }); for (let i = 0; i < n; i++) K.sign(g, String(i + 1), .25, .25, -tw / 2 + .9 + i * 1.8, 2.3, -.08, { bg: '#2b2630', fg: '#f2c14e', size: .7, basic: true }); break; }
    case 'stanchion': { const n = o.n || 4; for (let i = 0; i < n; i++) { K.cyl(g, '#c9a23a', .03, .9, i * 1.1, .45, 0, 6); K.cyl(g, '#c9a23a', .12, .03, i * 1.1, .015, 0, 8); if (i) K.box(g, '#8a2f3a', 1.05, .05, .03, i * 1.1 - .55, .82, 0); } break; }
    case 'vault': { K.box(g, '#5a5f68', 3, 3, .3, 0, 1.5, -.1); K.cyl(g, '#9aa3ad', 1.15, .4, 0, 1.4, .15, 16).rotation.x = Math.PI / 2; K.cyl(g, '#c9ccd2', .9, .42, 0, 1.4, .16, 16).rotation.x = Math.PI / 2; const wh = K.grp(g, 0, 1.4, .42); for (let i = 0; i < 3; i++) K.box(wh, '#c9a23a', 1.1, .07, .07, 0, 0, 0).rotation.z = i * Math.PI / 3; K.cyl(wh, '#c9a23a', .12, .12, 0, 0, 0, 8).rotation.x = Math.PI / 2; s3SetSpin(K, wh, 'z', 14); break; }
    case 'atm': { K.box(g, '#4a5260', .9, 1.7, .5, 0, .85, 0); K.box(g, '#2b2630', .8, .45, .1, 0, 1.25, .22); const sc = s3SetDisplay(K, g, 'ui', .55, .32, 0, 1.3, .29); K.box(g, '#c9ccd2', .5, .2, .2, 0, .92, .3); K.box(g, '#2b2630', .3, .03, .05, 0, .72, .27); K.sign(g, o.text || 'ATM', .8, .22, 0, 1.6, .26, { bg: '#3c8db3', fg: '#ffffff', size: .7, basic: true }); break; }
    case 'column': { K.cyl(g, o.color || '#efe9df', .32, o.h || 4, 0, (o.h || 4) / 2, 0, 10); K.box(g, o.color || '#efe9df', .85, .2, .85, 0, .1, 0); K.box(g, o.color || '#efe9df', .85, .2, .85, 0, (o.h || 4) - .1, 0); break; }
    case 'gateseats': { const n = o.n || 5; K.box(g, '#5a5f68', n * .62, .06, .1, 0, .25, 0); for (let i = 0; i < n; i++) { const sx = -n * .31 + .31 + i * .62; K.cham(g, o.color || '#3c6e8e', .54, .08, .5, sx, .46, 0); K.cham(g, o.color || '#3c6e8e', .54, .55, .08, sx, .78, -.24); K.box(g, '#5a5f68', .04, .2, .4, sx + .3, .6, 0); seat(sx, .03, 0, .5); } [1, -1].forEach(sd => K.box(g, '#5a5f68', .06, .45, .45, sd * n * .28, .22, 0)); break; }
    case 'recliner': { const c = o.color || '#efe3cf'; K.cham(g, c, .75, .4, .8, 0, .32, 0); K.cham(g, c, .75, .95, .22, 0, .95, -.35).rotation.x = -.15; [1, -1].forEach(sd => K.cham(g, s3dark(c, .08), .14, .35, .8, sd * .38, .6, 0)); seat(0, .05, 0, .55); break; }
    case 'lounger': { const c = o.color || '#fbf7ef'; K.box(g, c, .7, .1, 1.5, 0, .35, .2); const b = K.box(g, c, .7, .1, .7, 0, .6, -.75); b.rotation.x = .9; [[.3, .8], [-.3, .8], [.3, -.6], [-.3, -.6]].forEach(([a, bb]) => K.box(g, '#d8dadc', .04, .3, .04, a, .15, bb)); s3Seat(Wd, ...W2(0, -.1), ry + Math.PI, .45, { lie: true, place: o.place }); break; }
    case 'umbrella': { K.cyl(g, '#fbf7ef', .03, 2.4, 0, 1.2, 0, 5); const c = K.grp(g, 0, 2.3, 0); K.cone(c, o.color || pal.awn[0], 1.3, .5, 0, 0, 0, 8); K.cone(c, '#fbf7ef', .25, .2, 0, .3, 0, 8); break; }
    case 'palm': { const tg = K.grp(g, 0, 0, 0); const n = 6, hh = o.h || 5.5; let px = 0, py = 0; for (let i = 0; i < n; i++) { const seg = K.cyl(tg, i % 2 ? '#a8865a' : '#8e6e48', .16 - i * .012, hh / n + .05, px, py + hh / n / 2, 0, 6); seg.rotation.z = -.05 * i; px += Math.sin(.05 * i) * hh / n; py += hh / n; }
      const cr = K.grp(tg, px, py, 0); for (let i = 0; i < 7; i++) { const a = i * TAU / 7, f = K.grp(cr, 0, 0, 0, a); const fr = K.box(f, i % 2 ? pal.leaf[0] : pal.leaf[1], .5, .05, 2.2, 0, -.25, 1.0); fr.rotation.x = .45; } K.ico(cr, '#6b4a2e', .2, .1, -.2, .1); s3SetSway(K, tg, .03, 3.6); break; }
    case 'cartfood': {   // food cart with umbrella, steam, sign text
      K.box(g, '#d8dadc', 1.8, .9, .9, 0, .75, 0); K.box(g, o.color || pal.awn[0], 1.82, .3, .92, 0, .45, 0); [[.7, .45], [-.7, .45]].forEach(([a, b]) => { const w = K.cyl(g, dk, .3, .1, a, .3, b, 10); w.rotation.x = Math.PI / 2; });
      K.cyl(g, '#d8dadc', .03, 1.4, .6, 1.9, 0, 5); const um = K.cone(g, o.color || pal.awn[0], 1.2, .5, .6, 2.6, 0, 8); K.sign(g, o.text || 'HOT DOGS', 1.4, .32, 0, .78, .46, { bg: '#fbf7ef', fg: o.color || pal.awn[0], size: .62 });
      s3SetSmoke(K, g, -.4, 1.25, 0, { s: .14, rise: 1, P: 2.8, n: 4 }); break; }
    case 'trafficlight': { K.cyl(g, '#3a3f4a', .07, 3.2, 0, 1.6, 0, 6); K.box(g, '#2b2630', .32, .9, .3, 0, 3.3, 0); const cols = ['#e5303a', '#f2c14e', '#4fd18b'], ls = cols.map((c, i) => K.sph(g, c, .1, 0, 3.6 - i * .28, .16, { basic: true, cast: false })); cols.forEach((c, i) => K.sph(g, '#3a3640', .095, 0, 3.6 - i * .28, .155, { cast: false })); ls.forEach(l => s3SetLive(l));
      const ph = o.ph || 0; Wd.anims.push(t => { const u = s3SetU(Wd, t, 9, ph), on = u < .45 ? 2 : u < .55 ? 1 : 0; ls.forEach((l, i) => { l.visible = i === on; }); }); break; }
    case 'streetlamp': { K.cyl(g, '#3a3f4a', .07, 4.4, 0, 2.2, 0, 6); K.box(g, '#3a3f4a', .08, .08, 1.2, 0, 4.4, .55); K.box(g, Wd.lit > .4 ? '#ffe2a0' : '#e8e4d8', .3, .1, .45, 0, 4.32, 1.1, { basic: Wd.lit > .4, cast: false }); break; }
    case 'acunit': { K.box(g, '#c9ccd2', 1.4, .9, 1.0, 0, .45, 0); K.cyl(g, '#5a5f68', .4, .05, 0, .92, 0, 12); const f = K.grp(g, 0, .95, 0); [0, 1, 2].forEach(i => { const b = K.box(f, '#2b2630', .7, .02, .14, 0, 0, 0); b.rotation.y = i * Math.PI / 3; }); s3SetSpin(K, f, 'y', .4); break; }
    case 'stall': {   // market stall: striped canopy, crates of produce, keeper behind
      const c = o.color || pal.awn[0]; [[1.1, .7], [-1.1, .7], [1.1, -.7], [-1.1, -.7]].forEach(([a, b]) => K.box(g, wood, .07, 2.2, .07, a, 1.1, b)); for (let i = 0; i < 6; i++) K.box(g, i % 2 ? '#fbf7ef' : c, .4, .06, 1.7, -1.0 + i * .4, 2.25, 0).rotation.x = .12;
      K.box(g, wood, 2.2, .8, .9, 0, .4, .2); for (let i = 0; i < 6; i++) K.ico(g, pick2(['#d4574e', '#f2c14e', '#7db35f', '#f08a3c', '#b48ead'], i + (o.si || 0)), .13, -.85 + i * .34, .9, .3 + (i % 2) * .15 - .07);
      K.sign(g, o.text || 'MARKET', 1.6, .3, 0, 1.95, .75, { bg: '#fbf7ef', fg: s3dark(c, .3), size: .62 }); break; }
    case 'printer': case 'copier': {
      K.box(g, '#e9e6de', 1.1, .95, .75, 0, .475, 0); K.box(g, '#c9ccd2', 1.0, .12, .7, 0, 1.0, 0); K.box(g, '#5a5f68', .5, .05, .3, .3, 1.07, .2).rotation.x = -.3; s3SetDisplay(K, g, 'ui', .22, .12, .3, 1.1, .3, 0); K.box(g, '#c9ccd2', .7, .04, .5, -.75, .7, 0); for (let i = 0; i < 3; i++) K.box(g, '#d8dadc', .9, .02, .02, 0, .2 + i * .22, .38, { cast: false });
      if (s3SetAmb(Wd) > 0) { const sh = []; for (let i = 0; i < 3; i++) { const m = K.box(g, '#fbfbf7', .42, .01, .58, 0, .75, 0, { cast: false }); s3SetLive(m); sh.push(m); } Wd.anims.push(t => sh.forEach((m, i) => { const u = s3SetU(Wd, t, 2.4, i / 3); m.position.set(-.3 - .5 * sst(u / .5), .74 + .01 * i - .02 * sst(u), 0); m.visible = u < .92; })); }
      break; }
    case 'blower': case 'cannon': case 'snowmachine': case 'moneygun': case 'confetticannon': case 'leafblower': {   // wheeled machine with a nozzle; sprays while on
      const c = o.color || pal.awn[1]; K.box(g, '#5a5f68', 1.1, .12, 1.4, 0, .35, 0); [[.55, .5], [-.55, .5], [.55, -.5], [-.55, -.5]].forEach(([a, b]) => K.cyl(g, dk, .2, .12, a, .2, b, 10).rotation.z = Math.PI / 2);
      K.cyl(g, c, .38, .9, 0, .85, -.3, 12); K.cone(g, s3dark(c, .2), .35, .3, 0, 1.45, -.3, 12);
      const bar = K.grp(g, 0, 1.0, .1); bar.rotation.x = -(o.tilt ?? .55); K.cyl(bar, '#9aa3ad', .16, 1.2, 0, .6, 0, 10); K.cyl(bar, dk, .21, .25, 0, 1.2, 0, 10); K.box(g, dk, .06, .9, .06, 0, .8, .55).rotation.x = .4;
      const spray = s3n(o.spray || { snowmachine: 'snow', moneygun: 'cash', confetticannon: 'confetti', leafblower: 'leaves' }[kind] || 'confetti');
      g.updateMatrixWorld(true); const nz = bar.localToWorld(new K.T3.Vector3(0, 1.35, 0)), tip = bar.localToWorld(new K.T3.Vector3(0, 2.35, 0));
      const rec = { kind: 'blower', spray, windows: asArr(o.on).length === 2 && typeof o.on[0] === 'number' ? [o.on.slice()] : [], g, place: o.place };
      s3SetSpray(K, rec, nz, tip.sub(nz).normalize(), spray); (Wd.blowers = Wd.blowers || []).push(rec); g.userData.blower = rec;
      break; }
    case 'pile': case 'heap': case 'snowpile': case 'cashpile': case 'paperpile': case 'foampile': { s3SetPile(K, g, o.pile || o.text || { snowpile: 'snow', cashpile: 'cash', paperpile: 'paper', foampile: 'foam' }[kind] || 'snow', 0, 0, { ...o, y: 0 }); break; }
    case 'djbooth': case 'decks': case 'turntables': { p.remove(g); return s3SetDJBooth(K, p, x, z, ry, o); }
    case 'banner': {   // wide hanging banner (company photo backdrop): spec text, two poles + top bar
      const bw = o.w || 6, c = o.color || pal.awn[1]; [1, -1].forEach(sd => { K.cyl(g, '#5a5f68', .05, 3.4, sd * (bw / 2 + .1), 1.7, 0, 6); K.cyl(g, '#5a5f68', .25, .05, sd * (bw / 2 + .1), .03, 0, 8); }); K.cyl(g, '#5a5f68', .03, bw + .3, 0, 3.3, 0, 5).rotation.z = Math.PI / 2;
      const cloth = K.grp(g, 0, 3.3, 0); K.box(cloth, c, bw, 1.3, .03, 0, -.68, 0); K.sign(cloth, s3SetTxt(o.text, 'NOVA LABS · TEAM PHOTO', 30), bw - .3, 1.0, 0, -.68, .02, { bg: c, fg: '#ffffff', size: .5 }); s3SetLive(cloth);
      Wd.anims.push(t => { cloth.rotation.x = .04 * s3SetAmb(Wd) * s3SetSin(Wd, t, 3.3, (x + z) % 1); }); break; }
    default:
      if (S3SET_VEH_KINDS[kind]) { g.parent && g.parent.remove(g); const v = s3SetPlaceVehicle(K, kind, x, z, ry, { name: o.name || o.text || kind, color: o.color }); return v.g; }
      return s3Furn(K, p, kind, x, z, ry, o);
  }
  return g;
}

// ---------- outdoor kit: towers with window textures, far skyline ring, brick halls ----------
function s3SetWinTex(K, wall, lit, kind = 'office') {
  const Wd = K.Wd; Wd.winT = Wd.winT || {}; const key = wall + lit + kind; if (Wd.winT[key]) return Wd.winT[key];
  const r = rng(s3hash(key) + Wd.seed);
  return (Wd.winT[key] = s3SetCanvas(K, 128, 128, (g, w, h) => {
    g.fillStyle = wall; g.fillRect(0, 0, w, h);
    for (let i = 0; i < 4; i++) for (let j = 0; j < 4; j++) { const on = r() < lit; g.fillStyle = on ? '#ffd27a' : kind === 'glass' ? '#4a6a86' : '#33405c'; if (kind === 'glass') g.fillRect(i * 32 + 2, j * 32 + 4, 28, 24); else g.fillRect(i * 32 + 7, j * 32 + 7, 18, 19); g.fillStyle = s3dark(wall, .2); g.fillRect(i * 32 + (kind === 'glass' ? 15 : 15), j * 32 + 7, 2, 19); }
    g.fillStyle = wall; g.fillRect(0, 0, 3, 3);
  }, { wrap: true }));
}
function s3SetBoxUV(T3, w, h, d, cw, ch) {
  const g = new T3.BoxGeometry(w, h, d).toNonIndexed(), uv = g.attributes.uv;
  for (let f = 0; f < 6; f++) { const top = f === 2 || f === 3, su = f < 2 ? d / cw : w / cw, sv = h / ch; for (let k = 0; k < 6; k++) { const i = f * 6 + k; if (top) uv.setXY(i, .005, .005); else uv.setXY(i, uv.getX(i) * su, uv.getY(i) * sv); } }
  return g;
}
function s3SetTower(K, p, x, z, w, d, h, o = {}) {
  const Wd = K.Wd, T3 = K.T3, g = K.grp(p, x, o.y || 0, z, o.ry || 0), col = o.color || pick2(['#c9c3b8', '#a9b4bf', '#d8cbb4', '#8e9aa6', '#b8a99a', '#7f8c99'], s3hash(`${x},${z}`) + Wd.seed);
  const kind = o.kind || (s3hash(`k${x},${z}`) % 3 === 0 ? 'glass' : 'office'), tex = s3SetWinTex(K, col, Wd.lit * .7 + .12, kind);
  const m = new T3.Mesh(s3SetBoxUV(T3, w, h, d, 12.8, 14), K.M('#ffffff', { map: tex })); m.position.y = h / 2; m.castShadow = true; m.receiveShadow = true; g.add(m);
  K.box(g, s3dark(col, .3), w + .3, .4, d + .3, 0, h + .2, 0); if (h > 14) K.box(g, '#8e9aa6', w * .4, 1.4, d * .4, w * .15, h + 1.1, 0);
  if (o.shop !== false) { K.box(g, s3dark(col, .45), w + .02, 3.4, d + .02, 0, 1.7, 0); K.box(g, Wd.lit > .3 ? Wd.winLit : '#6f8ea6', w * .8, 2.2, .06, 0, 1.4, d / 2 + .02, { basic: Wd.lit > .3, cast: false }); K.box(g, pick2(K.pal.awn, s3hash(`${z}${x}`)), w * .86, .25, 1.0, 0, 2.95, d / 2 + .5).rotation.x = .3; }
  if (o.bake !== false) { s3Bake(K, g); s3Reg(Wd, g); }
  return g;
}
function s3SetSkyline(K, R = 110, n = 30, o = {}) {
  const Wd = K.Wd, r = rng(Wd.seed * 7 + 3), g = K.grp(Wd.scene), far = Wd.tod.stars ? '#26324e' : s3mix(Wd.tod.far, Wd.tod.sky, .35);
  for (let i = 0; i < n; i++) { const a = i / n * TAU + r() * .1, RR = R + r() * 25, w = 8 + r() * 10, h = (o.h || 25) + r() * (o.h || 25) * 1.4; K.box(g, i % 2 ? far : s3dark(far, .08), w, h, w, Math.sin(a) * RR, h / 2 + (o.y || 0), Math.cos(a) * RR, { basic: true, cast: false, recv: false }); }
  s3Bake(K, g); return g;
}
function s3SetHall2(K, p, x, z, ry, o = {}) {   // old brick/stone campus hall: steps, columns, plain-text name, clock
  const Wd = K.Wd, g = K.grp(p, x, 0, z, ry), w = o.w || 16, d = o.d || 9, h = o.h || 9, brick = o.color || pick2(['#a8553f', '#9a5a44', '#b8a48a', '#c9b89a'], s3hash(o.name || x) + Wd.seed), stone = '#e8e0cc';
  K.box(g, brick, w, h, d, 0, h / 2, 0); K.box(g, stone, w + .3, .5, d + .3, 0, h, 0); K.mesh(g, K.G.prism(), s3dark(brick, .35), w + .4, 2.6, d + .4, 0, h + .5, 0);
  for (let f = 0; f < 3; f++) for (let i = 0; i < Math.floor(w / 2.4); i++) { const wx = -w / 2 + 1.4 + i * 2.4; if (f === 0 && Math.abs(wx) < 2.5) continue; K.box(g, stone, 1.2, 1.9, .1, wx, 1.8 + f * 2.7, d / 2 + .02, { cast: false }); K.box(g, Wd.lit > .4 ? Wd.winLit : '#4a5a70', .95, 1.65, .1, wx, 1.8 + f * 2.7, d / 2 + .05, { basic: Wd.lit > .4, cast: false }); }
  K.box(g, stone, 6, .3, 2.4, 0, .15, d / 2 + 1.2); K.box(g, stone, 5, .3, 1.6, 0, .45, d / 2 + .8); [-2, -.7, .7, 2].forEach(cx => K.cyl(g, stone, .3, 4.4, cx, 2.8, d / 2 + 1.4, 10));
  K.box(g, stone, 5.4, .5, 2.6, 0, 5.2, d / 2 + 1.1); K.mesh(g, K.G.prism(), stone, 5.6, 1.4, 2.8, 0, 5.45, d / 2 + 1.1);
  K.box(g, '#3a2a24', 1.8, 2.8, .1, 0, 2.0, d / 2 + .03); K.sign(g, s3SetTxt(o.name, 'HALL', 22).toUpperCase(), 4.6, .45, 0, 4.4, d / 2 + .08, { bg: stone, fg: '#2b2630', size: .62 });
  if (o.clock) { K.mesh(g, K.G.circ(20), '#fbf7ef', 1.6, 1.6, 1, 0, h - 1.3, d / 2 + .08, { basic: true, cast: false }); const mh = K.grp(g, 0, h - 1.3, d / 2 + .1); K.box(mh, '#2b2630', .06, .62, .02, 0, .28, 0, { cast: false }); s3SetSpin(K, mh, 'z', 60); K.box(g, '#2b2630', .08, .42, .02, .14, h - 1.15, d / 2 + .1, { cast: false }).rotation.z = -.8; }
  s3Bake(K, g); s3Reg(Wd, g, { core: { cx: x, cz: z, hx: (Math.abs(Math.sin(ry)) > .5 ? d : w) / 2, hz: (Math.abs(Math.sin(ry)) > .5 ? w : d) / 2 } });
  return { g, door: s3L2W(x, z, ry, 0, d / 2 + 3) };
}
// outdoor base: big ground, hills or skyline, clouds, birds
function s3SetOutdoor(K, set, o = {}) {
  const Wd = K.Wd, sc = Wd.scene, S = K.grp(sc);
  K.box(S, o.ground || K.pal.grass, 400, .1, 400, 0, (o.groundY || 0) - .05, 0, { cast: false });
  if (o.skyline) s3SetSkyline(K, o.skylineR || 110, 34, { h: o.skylineH || 25, y: o.skylineY || 0 }); else if (o.hills !== false) s3Hills(K, sc);
  if (o.skyline && Wd.tod.clouds) s3SetClouds(K);
  return S;
}
function s3SetClouds(K) { const Wd = K.Wd, r = rng(Wd.seed * 3 + 11), T = Wd.tod; for (let i = 0; i < 8; i++) { const cg = K.grp(Wd.scene, (r() - .5) * 160, 32 + r() * 12, (r() - .5) * 160); for (let k = 0; k < 4; k++) K.mesh(cg, K.G.ico(0), T.clouds, 7 - k, 4 - k * .5, 5 - k * .6, (k - 1.5) * 3.2, Math.sin(k) * .6, (r() - .5) * 2, { basic: true, cast: false, recv: false }); s3SetCloudDrift(K, cg, i); } }
function s3SetCloudDrift(K, cg, i) {
  const Wd = K.Wd, x0 = cg.position.x, amb = s3SetAmb(Wd); if (!(amb > 0)) return; s3SetLive(cg);
  const v = (.8 + (i % 3) * .3) * amb, span = 220;
  Wd.anims.push(t => { cg.position.x = Wd.loopP ? x0 + 3 * amb * Math.sin(TAU * s3SetU(Wd, t, Wd.loopP, i / 9)) : ((x0 + v * t + span * 1.5) % span) - span / 2; });
}

// ---------- set builders: each returns { home:[x,z], yaw, lanes? } and registers named places, seats and crowd spots ----------
function s3SetCtx(K, set) {
  const Wd = K.Wd;
  const P = (name, p, face, o = {}) => s3Place(Wd, name, { p, face, view: o.view ?? .35, r: o.r ?? 3, aliases: o.aliases || [], kind: o.kind, spots: o.spots, y: o.y });
  // standing spots for extras (the crowd planner takes queue spots of 'shop' places first)
  const stand = (pl, spots) => { pl.kind = pl.kind === 'vehicle' ? pl.kind : 'shop'; pl.spots.queue = (pl.spots.queue || []).concat(spots.map(([x, z, f]) => ({ p: [x, z], face: f }))); return pl; };
  return { Wd, P, stand, txt: (k, d, n) => s3SetTxt(set[k], d, n), lines: (k, d, n, l) => s3SetLines(set[k], d, n, l) };
}
const S3SET_BUILD = {};
S3SET_BUILD.office = (K, set) => {
  const { Wd, P, txt, lines } = s3SetCtx(K, set), pal = K.pal;
  const sh = s3SetShell(K, set, { w: 14, d: 11, h: 3.4, floor: '#b9b2a6', wall: '#f1eee8', ceiling: true, lines: 1.2 }), S = sh.S, { B, L, R, F } = sh;
  const acc = pal.awn[1], acc2 = pal.awn[0];
  // back wall: company sign (spec text), whiteboard; right wall: city windows; left wall: elevator
  const bw = sh.walls.back.g; K.box(bw, acc, 4.6, .9, .06, 1.2, 2.5, .03); K.sign(bw, txt('sign', 'GRINDSET INC.', 22), 4.4, .75, 1.2, 2.5, .07, { bg: acc, fg: '#ffffff', size: .6 });
  s3SetF(K, bw, 'whiteboard', -4.2, .02, 0, { w: 3.2, lines: lines('board', ['Q4 PLAN', '1. DISRUPT', '2. ???', '3. PROFIT'], 5, 22) });
  s3SetViewWin(K, sh.walls.right.g, 'haze', 1.5, 1.7, 7, 2.6, { mull: 4 });
  const lw = sh.walls.left.g; K.box(lw, '#c9ccd2', 2.2, 2.7, .08, -3.6, 1.35, .04); const doors = [1, -1].map(sd => { const m = K.box(lw, '#9aa3ad', .95, 2.4, .06, -3.6 + sd * .48, 1.22, .1); s3SetLive(m); return m; }); K.box(lw, '#2b2630', .5, .2, .05, -3.6, 2.85, .06, { cast: false });
  Wd.anims.push(t => { const u = s3SetU(Wd, t, 11, .3), o = s3SetAmb(Wd) > 0 ? sst(u / .15) * (1 - sst((u - .55) / .15)) : 0; doors.forEach((m, i) => { m.position.x = -3.6 + (i ? -1 : 1) * (.48 + o * .9); }); });
  // desks with monitors, chairs behind
  [-.6, 2.2].forEach((dz, j) => [-5, -2.9, -.8].forEach((dx, i) => { s3SetF(K, S, 'odesk', dx, dz, 0, { mon: 2, si: i + j, mug: (i + j) % 2 }); s3SetF(K, S, 'ochair', dx, dz + .75, Math.PI, { color: pick2([acc, '#3a3f4a', acc2], i + j) }); }));
  // glass meeting room (back right)
  const mx0 = 2.6, mz0 = -1.8; K.mesh(S, K.G.box(), s3SetGlass(K, '#cfe6ee', .28), R - mx0, 2.6, .05, (R + mx0) / 2, 1.3, mz0, { cast: false }); K.mesh(S, K.G.box(), s3SetGlass(K, '#cfe6ee', .28), .05, 2.6, mz0 - B, mx0, 1.3, (mz0 + B) / 2, { cast: false });
  K.box(S, '#9aa3ad', R - mx0, .08, .08, (R + mx0) / 2, 2.62, mz0); K.box(S, '#9aa3ad', .08, .08, mz0 - B, mx0, 2.62, (mz0 + B) / 2);
  s3SetF(K, S, 'boardtable', 4.8, -3.6, Math.PI / 2, { w: 2.4, top: '#e9e4d8', chair: '#3a3f4a' }); s3SetDisplay(K, bw, 'chart', 1.6, .9, 4.8, 1.7, .06, 0, { text: '+1000%' });
  s3SetF(K, S, 'standdesk', 5.6, 1.6, -Math.PI / 2); s3SetF(K, S, 'pingpong', 3.2, 3.6, Math.PI / 2);
  s3SetF(K, S, 'snackwall', L + .25, -2.2, Math.PI / 2, { w: 2.6 }); s3SetF(K, S, 'fridge', L + .45, -.4, Math.PI / 2);
  s3SetF(K, S, 'plant', L + .5, B + .5); s3SetF(K, S, 'plant', R - .5, F - .5); s3SetF(K, S, 'beanbag', -4.6, 4.4, Math.PI * .8, { color: acc2 }); s3SetF(K, S, 'beanbag', -3.4, 4.7, Math.PI * 1.1);
  s3Furn(K, S, 'clock', -1.4, B + .02, 0, { h: 2.6 });
  sh.done();
  P('desks', [-2.0, 4.5], Math.PI, { aliases: ['desk', 'work', 'computer', 'laptop', 'monitors', 'team', 'office', 'everyone'], r: 4.5, view: .2 });
  P('whiteboard', [-4.2, B + 1.6], Math.PI, { aliases: ['board', 'plan', 'pitch', 'strategy'], view: .25 });
  P('meeting room', [4.6, -1.2], Math.PI, { aliases: ['meeting', 'glass', 'conference', 'boardroom', 'call'], r: 3.5, view: -.4 });
  P('standing desk', [4.9, 1.6], Math.PI / 2, { aliases: ['standing'], view: -.5 });
  P('ping pong', [1.6, 3.6], Math.PI / 2, { aliases: ['pingpong', 'tabletennis', 'game', 'break'], r: 3.5 });
  P('snack wall', [L + 1.3, -1.6], -Math.PI / 2, { aliases: ['snacks', 'kitchen', 'fridge', 'food', 'drinks'], view: .9 });
  P('elevator', [L + 1.2, 3.6], -Math.PI / 2, { aliases: ['lift', 'entrance', 'door', 'arrive', 'exit'], view: .9 });
  P('sign', [1.2, B + 1.8], Math.PI, { aliases: ['logo', 'company', 'wall'] });
  P('window', [R - 1.2, 2], Math.PI / 2, { aliases: ['view', 'city', 'skyline'], view: -.9 });
  return { home: [-1, 3.8], yaw: Math.PI };
};
S3SET_BUILD.trading_floor = (K, set) => {
  const { Wd, P, stand, txt } = s3SetCtx(K, set);
  const sh = s3SetShell(K, set, { w: 18, d: 13, h: 3.6, floor: '#5a6470', wall: '#d8d6d0', ceiling: true, panelGap: 2.6, tiles: 1.3 }), S = sh.S, { B, L, R, F } = sh;
  // floor-to-ceiling windows with a hazy skyline, ticker walls
  s3SetViewWin(K, sh.walls.back.g, 'haze', 0, 1.8, 16.5, 3.3, { mull: 8, frame: '#9aa3ad' });
  const lw = sh.walls.left.g; s3SetDisplay(K, lw, 'candles', 4.2, 1.6, 0, 2.2, .06, 0, { text: txt('ticker', 'MKT +3.2%', 14) }); s3SetDisplay(K, sh.walls.right.g, 'chart', 4.2, 1.6, 0, 2.2, .06, 0, { text: txt('ticker2', 'BUY BUY BUY', 14) });
  K.box(sh.walls.front.g, '#1b2230', 14, .5, .06, 0, 3.0, .04); s3SetDisplay(K, sh.walls.front.g, 'dept', 13.6, .4, 0, 3.0, .08);
  const rows = [-4.4, -2.0, 2.0, 4.4];
  rows.forEach((rz, j) => [-6, -3, 0, 3, 6].forEach((rx, i) => { const flip = rz > 0 ? 0 : 0; s3SetF(K, S, 'odesk', rx, rz, flip, { w: 2.2, mon: 4, si: i * 2 + j, top: '#3a3f4a', screens: ['candles', 'chart', 'code', 'chart'] }); s3SetF(K, S, 'ochair', rx, rz + .78, Math.PI, { color: '#2b2630', place: 'plaza' }); }));
  [L + .4, R - .4].forEach((cx, k) => [-5.2, -4.6, 4.6, 5.2].forEach(cz => s3SetF(K, S, 'cabinet', cx, cz, k ? -Math.PI / 2 : Math.PI / 2)));
  s3SetF(K, S, 'plant', L + .6, 0); s3SetF(K, S, 'cooler', R - .5, -.6, -Math.PI / 2);
  sh.done();
  P('trading desks', [0, -1.1], Math.PI, { aliases: ['desk', 'desks', 'monitors', 'screens', 'trading', 'floor', 'work', 'everyone'], r: 6, view: .15 });
  P('window', [0, B + 1.0], Math.PI, { aliases: ['windows', 'skyline', 'view', 'city'], r: 4, view: .1 });
  P('ticker', [L + 2, 0], -Math.PI / 2, { aliases: ['wallscreen', 'chart', 'bigscreen'], view: .8 });
  const ais = P('aisle', [0, 0], Math.PI / 2, { aliases: ['walkway', 'center', 'centre', 'hallway'], r: 5 });
  stand(ais, [[-7.6, .5, Math.PI / 2], [-7.2, -.4, -Math.PI / 2], [7.4, .3, -Math.PI / 2], [7.6, -.5, Math.PI], [-4.5, -.6, 0], [4.5, .6, Math.PI], [1.5, -.7, .3], [-1.5, .7, Math.PI]]);
  P('water cooler', [R - 1.3, -.6], Math.PI / 2, { aliases: ['cooler', 'water', 'break'] });
  return { home: [0, .6], yaw: Math.PI, lanes: { kind: 'loop', xs: [-7, 7], zs: [.45, .8], y: 0 } };
};
S3SET_BUILD.gym = (K, set) => {
  const { Wd, P, stand, txt } = s3SetCtx(K, set);
  const sh = s3SetShell(K, set, { w: 16, d: 12, h: 4, floor: '#2f3238', wall: '#d8d6d0', base: '#e5545a', tiles: 1 }), S = sh.S, { B, L, R, F } = sh;
  const bw = sh.walls.back.g;
  for (let i = 0; i < 6; i++) { K.box(bw, '#a9c2cf', 2.3, 2.6, .04, -6.6 + i * 2.4, 1.5, .03, { basic: true, cast: false }); K.box(bw, '#d8e6ec', .25, 2.4, .05, -7.2 + i * 2.4, 1.5, .05, { basic: true, cast: false }).rotation.z = .35; K.box(bw, '#5a5f68', .06, 2.7, .07, -5.4 + i * 2.4, 1.5, .05, { cast: false }); }
  K.box(bw, '#e5545a', 7, .7, .05, 0, 3.4, .04); K.sign(bw, txt('sign', 'NO DAYS OFF', 22), 6.8, .6, 0, 3.4, .07, { bg: '#2b2630', fg: '#ffffff', size: .62 });
  s3SetViewWin(K, sh.walls.right.g, 'sky', 0, 2.3, 8, 2.2, { mull: 4 }); s3SetDisplay(K, sh.walls.left.g, 'chart', 2.4, 1.3, -2, 2.6, .06, 0, { text: 'GAINS' });
  [[-5, -3.2], [-1.6, -3.2]].forEach(([x, z], i) => s3SetF(K, S, 'squatrack', x, z, 0, { color: i ? '#3c8db3' : '#e5545a' }));
  [[2.2, -3.6], [4.4, -3.6]].forEach(([x, z]) => s3SetF(K, S, 'gbench', x, z, 0, { place: 'plaza' }));
  for (let i = 0; i < 4; i++) s3SetF(K, S, 'treadmill', R - 1.3, -2 + i * 1.5, -Math.PI / 2);
  s3SetF(K, S, 'dbrack', -2, 1.4, 0, { w: 3 }); s3SetF(K, S, 'punchbag', -6.2, 3.2, 0); s3SetF(K, S, 'punchbag', -4.6, 3.2, 0, { color: '#2b2630' });
  [[0, 3.8], [1.2, 3.8]].forEach(([x, z]) => K.cyl(S, '#2b2630', .15, .3, x, .15, z, 8));
  s3SetFan(K, S, -2, 4, 0, .7); s3SetFan(K, S, 3, 4, 1, .75);
  sh.done();
  P('squat rack', [-3.3, -1.6], Math.PI, { aliases: ['rack', 'squat', 'barbell', 'lift', 'weights', 'bar'], view: .2 });
  P('bench', [3.3, -2.4], Math.PI, { aliases: ['benchpress', 'press'], view: .3 });
  P('treadmill', [R - 2.6, .2], Math.PI / 2, { aliases: ['treadmills', 'cardio', 'run', 'running'], view: -.9, r: 3.5 });
  P('mirror', [0, B + 1.6], Math.PI, { aliases: ['mirrors', 'selfie', 'reflection', 'flex'], view: .15, r: 4 });
  P('dumbbells', [-2, 2.4], Math.PI, { aliases: ['dumbbell', 'dumbbellrack', 'weightrack', 'curls'] });
  P('punching bag', [-5.4, 4.6], Math.PI, { aliases: ['bag', 'boxing', 'punch'] });
  const fl = P('gym floor', [0, .2], Math.PI, { aliases: ['gym', 'floor', 'center', 'everyone'], r: 6 });
  stand(fl, [[-6.6, -.6, .4], [-.4, -1.2, Math.PI], [2.6, 2.5, -.6], [5.0, -1.6, Math.PI], [-6.8, 1.0, 1.2], [1.0, -1.3, -.4], [3.6, .6, 2.6], [-3.6, 4.6, Math.PI]]);
  return { home: [0, 1.6], yaw: Math.PI, lanes: { kind: 'loop', xs: [-5, 3], zs: [.2, .5], y: 0 } };
};
S3SET_BUILD.podcast = (K, set) => {
  const { Wd, P, txt } = s3SetCtx(K, set);
  const sh = s3SetShell(K, set, { w: 8, d: 7, h: 3.2, floor: '#4a3a34', wall: '#2f3540', lines: .6 }), S = sh.S, { B, L, R } = sh;
  const bw = sh.walls.back.g, pc = set.color ? s3color(set.color, K.pal, '#c0563f') : '#c0563f';
  [-2.6, 2.6].forEach(x => s3SetF(K, bw, 'panel', x, 1.4, .05, { color: pc }));
  s3SetF(K, bw, 'onair', 0, 2.65, .08, { text: txt('sign', 'ON AIR', 12) }); K.box(bw, '#e9e4d8', 1.4, .05, .25, 0, 1.6, .12); [0, 1, 2].forEach(i => K.box(bw, pick2(['#f2c14e', '#d8dadc', '#c08a5a'], i), .22, .3, .1, -.4 + i * .4, 1.78, .14));
  [sh.walls.left.g, sh.walls.right.g].forEach(wg => s3SetF(K, wg, 'panel', 0, 1.3, .05, { color: s3dark(pc, .2) }));
  K.cyl(S, '#2b2630', .9, .06, 0, .7, -.4, 14); K.cyl(S, '#2b2630', .08, .68, 0, .34, -.4, 6); K.box(S, '#3a2a24', 4.6, .02, 3.2, 0, .012, -.2, { cast: false });
  s3SetF(K, S, 'armchair', -1.55, -.1, Math.PI / 2 - .35, { color: '#6a4a3a' }); s3SetF(K, S, 'armchair', 1.55, -.1, -Math.PI / 2 + .35, { color: '#3a4a5e' });
  s3SetF(K, S, 'boommic', -.75, -.4, -Math.PI / 2 - .2); s3SetF(K, S, 'boommic', .75, -.4, Math.PI / 2 + .2);
  [[-.5, -.2], [.5, -.2]].forEach(([x, z]) => K.cyl(S, '#fbf7ef', .05, .1, x, .78, z, 8));
  s3SetDisplay(K, S, 'wave', .8, .45, 0, 1.2, -1.15, 0, { stand: .35 });
  s3SetF(K, S, 'plant', L + .5, B + .5); s3SetF(K, S, 'lamp', R - .5, B + .6); s3SetF(K, S, 'shelf', R - .25, .8, -Math.PI / 2);
  sh.done();
  const pl = new K.T3.PointLight(new K.T3.Color('#ffc98a'), 1.4, 8, 1.6); pl.position.set(0, 2.6, .5); Wd.scene.add(pl);
  P('host chair', [-1.55, -.1], Math.PI / 2 - .35, { aliases: ['host', 'left', 'chair'], view: .9, r: 1.8 });
  P('guest chair', [1.55, -.1], -Math.PI / 2 + .35, { aliases: ['guest', 'right'], view: -.9, r: 1.8 });
  P('table', [0, .9], Math.PI, { aliases: ['mics', 'microphone', 'mic', 'podcast', 'studio', 'desk', 'everyone'], r: 2.6, view: 0 });
  P('on air sign', [0, B + 1.4], Math.PI, { aliases: ['onair', 'sign', 'light'], view: 0 });
  return { home: [0, 1.4], yaw: Math.PI };
};
S3SET_BUILD.cafe = (K, set) => {
  const { Wd, P, stand, txt, lines } = s3SetCtx(K, set), pal = K.pal, chat = /chat/.test(s3n(set.kind)) || set.chat;
  const sh = s3SetShell(K, set, { w: 12, d: 9, h: 3.4, floor: '#a8754f', wall: '#efe4cf', lines: .5 }), S = sh.S, { B, L, R, F } = sh;
  const bw = sh.walls.back.g; K.box(bw, '#2b2630', 3.4, 1.5, .06, -3, 2.3, .03); s3SetBoard(K, bw, lines('menu', ['MENU', 'OAT LATTE 6', 'COLD BREW 5', 'HUSTLE SHOT 9'], 5, 18), 3.2, 1.3, -3, 2.3, .07, { bg: '#2b2630', fg: '#f3f1e6', colors: ['#f2c14e', '#f3f1e6'] });
  K.sign(bw, txt('sign', 'DAILY GRIND', 18), 3.4, .6, 2.4, 2.6, .05, { bg: '#efe4cf', fg: '#6b4430', size: .62 });
  s3SetViewWin(K, sh.walls.left.g, 'sky', 0, 1.7, 6, 2.0, { frame: '#3a2a24' });
  s3SetF(K, S, 'counter', -2.2, B + 2.0, 0, { w: 4.6, color: '#3a2a24' }); s3SetF(K, S, 'espresso', -3.4, B + 1.95, 0, { y: 1.05 }); s3SetF(K, S, 'pastry', -.6, B + 2.0, 0);
  s3SetF(K, S, 'counter', -2.2, B + .45, 0, { w: 4.6, color: '#6b4430' });
  [[1.6, -.6], [4.0, -.6], [1.6, 1.8], [4.0, 1.8]].forEach(([x, z], i) => s3SetF(K, S, 'cafetable', x, z, i % 2 ? .3 : 0, { place: 'plaza' }));
  K.box(S, '#3a2a24', .5, .06, 5.4, L + .45, 1.05, .8); for (let i = 0; i < 4; i++) s3SetF(K, S, 'stool', L + 1.0, -1.2 + i * 1.3, -Math.PI / 2, { place: 'plaza' });
  for (let i = 0; i < 4; i++) s3SetPendant(K, S, -3.6 + i * 1.6, 3.4, B + 2.0, pal.awn[i % pal.awn.length]);
  s3SetFan(K, S, 2.8, 3.4, .6, .9); s3SetF(K, S, 'plant', R - .5, B + .5); s3SetF(K, S, 'plant', R - .5, F - .5);
  // the coffee-chat table stands out on the open floor (chairs east-west), so a two-shot from the room and an over-the-shoulder
  // from behind either chair all have floor behind the lens (it used to sit in the corner against the window bar and the wall)
  const CX = -1.4, CZ = 2.7;
  if (chat) { s3SetF(K, S, 'cafetable', CX, CZ, Math.PI / 2, { top: '#e9e4d8' }); s3SetF(K, S, 'laptop', CX + .12, CZ - .14, Math.PI / 2, { y: .77 }); }
  sh.done();
  const ctr = P('counter', [-2.2, B + 3.1], Math.PI, { aliases: ['barista', 'order', 'coffee', 'register', 'cashier', 'espresso'], view: .2,
    spots: { keeper: { p: [-2.2, B + 1.2], face: 0 }, front: { p: [-2.2, B + 3.0], face: Math.PI }, counter: { p: [-2.2, B + 2.0], y: 1.06 } } });
  stand(ctr, [[-1.4, B + 3.7, Math.PI - .4], [-.8, B + 4.4, Math.PI - .5], [-.4, B + 5.1, Math.PI - .5], [chat ? 2.8 : 1, 3.6, Math.PI], [-4.8, 3.6, 2.4]]);
  P('table', [2.8, .6], Math.PI, { aliases: ['tables', 'seat', 'sit', 'laptop'], r: 3 });
  P('window seat', [L + 1.6, .8], -Math.PI / 2, { aliases: ['window', 'stools', 'bar'], view: .9 });
  P('menu', [-3, B + 3.4], Math.PI, { aliases: ['menuboard', 'prices'] });
  if (chat) P('coffee chat', [CX - .95, CZ], Math.PI / 2, { aliases: ['coffeechat', 'chat', 'meeting', 'corner', 'mentor', 'networking'], r: 2.2, view: Math.PI,
    spots: { across: { p: [CX + .95, CZ], face: -Math.PI / 2 } } });
  return { home: [0, 2.4], yaw: Math.PI, lanes: { kind: 'loop', xs: [-2.5, 3.5], zs: [.35, .55], y: 0 } };
};
S3SET_BUILD.bedroom_5am = (K, set) => {
  const { Wd, P, txt, lines } = s3SetCtx(K, set), pal = K.pal, dorm = /dorm/.test(s3n(set.kind)) || set.dorm;
  const sh = s3SetShell(K, set, { w: dorm ? 8 : 7, d: 6, h: 3, floor: dorm ? '#9a8a7a' : '#8a6a52', wall: dorm ? '#e8e2d6' : '#cfc5e6', lines: .5, bg: '#141a30' }), S = sh.S, { B, L, R, F } = sh;
  const bw = sh.walls.back.g;
  s3SetViewWin(K, bw, Wd.set.time ? 'skyline' : 'predawn', 1.4, 1.75, 1.8, 1.4, { frame: '#e8e2d6' });
  if (dorm) {
    s3Furn(K, S, 'bed', L + 1.0, B + 1.5, 0, { place: 'bed', color: pal.awn[1] }); s3Furn(K, S, 'bed', R - 1.0, 1.2, Math.PI, { place: 'bed2', color: pal.awn[2] });
    s3Furn(K, S, 'desk', 1.6, B + .5, 0); s3SetF(K, S, 'ochair', 1.6, B + 1.2, Math.PI); s3Furn(K, S, 'laptop', 1.5, B + .45, 0, { y: .82 }); s3Furn(K, S, 'mug', 2.2, B + .5, 0, { y: .82 });
    s3Furn(K, S, 'fridge', R - .5, B + .45, 0); s3SetF(K, bw, 'poster', -1.4, .02, 0, { text: txt('poster', 'GRIND', 12), color: pal.awn[0] }); s3SetF(K, sh.walls.left.g, 'poster', 0, .02, 0, { text: txt('poster2', 'CEO MINDSET', 12), color: pal.awn[3] });
    for (let i = 0; i < 6; i++) K.ico(S, pick2(['#fbf7ef', '#3c8db3', '#e5545a', '#f2c14e'], i), .25, -.6 + (i % 3) * .3, .15, 1.6 + (i / 3 | 0) * .3, { sy: .5 });
    const bulbs = []; for (let i = 0; i < 12; i++) { const b = K.sph(S, pick2(['#ffd27a', '#ff9a8a', '#9ad0ff'], i), .05, L + .4 + i * .5, 2.6 - .12 * Math.sin(i / 11 * Math.PI), B + .12, { basic: true, cast: false }); s3SetBlink(K, b, 1.6, .7, i / 12); }
  } else {
    s3Furn(K, S, 'bed', L + 1.1, B + 1.5, 0, { place: 'bed', color: '#3a4a6e' }); s3SetF(K, S, 'nightstand', L + 2.4, B + .45, 0);
    s3SetF(K, S, 'alarm', L + 2.4, B + .45, 0, { y: .56, text: set.clock || set.alarm || '5:00' });
    const ph = K.grp(S, L + 2.55, .57, B + .45); K.box(ph, '#2b2630', .09, .015, .17, 0, 0, 0); const glow = K.box(ph, '#9fd0e6', .08, .016, .15, 0, .003, 0, { basic: true, cast: false }); s3SetBlink(K, glow, 3.5, .25, .4);
    s3Furn(K, S, 'desk', 1.6, B + .5, 0); s3SetF(K, S, 'ochair', 1.6, B + 1.2, Math.PI); s3Furn(K, S, 'laptop', 1.5, B + .45, 0, { y: .82 }); s3Furn(K, S, 'mug', 2.2, B + .5, 0, { y: .82 });
    K.box(S, '#2b2630', .3, .12, .12, 2.6, .06, 1); K.box(S, '#2b2630', .3, .12, .12, 2.9, .06, 1.2);   // dumbbells
    s3SetF(K, bw, 'poster', -1.2, .02, 0, { text: txt('poster', 'WAKE UP', 12), color: '#e5545a' });
    K.box(sh.walls.right.g, '#c9d8e2', .9, 1.7, .04, .5, 1.25, .03, { basic: true, cast: false }); K.box(sh.walls.right.g, '#e8e2d6', 1.0, 1.8, .03, .5, 1.25, .015);
  }
  s3SetFan(K, S, 0, 3, .3, 1.1); s3Furn(K, S, 'rug', 0, .9, 0, { w: 2.6, d: 1.8, color: pal.awn[2] }); s3Furn(K, S, 'lamp', R - .4, F - .5, 0);
  sh.done();
  // pre-dawn light: cool blue room, warm lamp (unless the spec chose a time)
  if (!Wd.set.time) { Wd.hemi.color.set('#7f8fc8'); Wd.hemi.groundColor.set('#3a3048'); Wd.hemi.intensity = .9; Wd.key.color.set('#9fb0ff'); Wd.key.intensity = .45; }
  const pl = new K.T3.PointLight(new K.T3.Color('#ffc98a'), 1.5, 7, 1.6); pl.position.set(R - .6, 1.6, F - .8); Wd.scene.add(pl);
  P('bed', [L + 2.3, B + 2.2], -Math.PI / 2, { aliases: ['sleep', 'pillow', 'wake', 'wakeup', 'snooze'], view: .5 });
  if (!dorm) P('alarm clock', [L + 2.6, B + 1.2], Math.PI, { aliases: ['alarm', 'clock', 'nightstand', 'time', 'phone'], view: .3, r: 1.5 });
  P('window', [1.4, B + 1.2], Math.PI, { aliases: ['sunrise', 'outside', 'dawn', 'view'], view: .1 });
  P('desk', [1.6, B + 1.9], Math.PI, { aliases: ['laptop', 'computer', 'work', 'journal', 'study', 'homework'] });
  if (!dorm) P('mirror', [R - 1.2, .5], Math.PI / 2, { aliases: ['affirmations', 'reflection'], view: -.9 }); else P('mini fridge', [R - 1.4, B + 1.2], Math.PI, { aliases: ['fridge', 'snack', 'ramen'] });
  P(dorm ? 'dorm' : 'bedroom', [0, .8], Math.PI, { aliases: ['room', 'here', 'everyone', 'center', 'centre'], r: 3.2 });
  return { home: [0, 1], yaw: Math.PI, lanes: { kind: 'loop', xs: [-1, 1.5], zs: [.6, .8], y: 0 } };
};
S3SET_BUILD.dorm_room = (K, set) => S3SET_BUILD.bedroom_5am(K, { ...set, dorm: true });
S3SET_BUILD.classroom = (K, set) => {
  const { Wd, P, lines } = s3SetCtx(K, set), pal = K.pal;
  const sh = s3SetShell(K, set, { w: 12, d: 10, h: 3.3, floor: '#c9a47c', wall: '#e9e2cf', lines: .6 }), S = sh.S, { B, L, R, F } = sh;
  const bw = sh.walls.back.g; K.box(bw, '#6b4430', 5.2, 1.9, .05, -.5, 1.75, .03); s3SetBoard(K, bw, lines('board', ['TODAY:', 'HOW TO GET RICH', '(SLOWLY)'], 5, 24), 5, 1.7, -.5, 1.75, .065, { bg: '#2f4a3e', fg: '#f3f1e6', colors: ['#f2c14e', '#f3f1e6'] });
  [-3.2, 1.6].forEach(z => s3SetViewWin(K, sh.walls.left.g, 'sky', -z, 1.75, 2.0, 1.5, { mull: 2 }));
  s3SetF(K, sh.walls.right.g, 'poster', -2.5, .02, 0, { text: 'READ', color: pal.awn[1] }); s3SetF(K, sh.walls.right.g, 'poster', 1.5, .02, 0, { text: 'THINK', color: pal.awn[2] });
  s3Furn(K, S, 'desk', 3.6, B + 1.5, 0); s3SetF(K, S, 'ochair', 3.6, B + .85, 0);
  for (let i = 0; i < 4; i++) for (let j = 0; j < 3; j++) { const x = -4.2 + i * 2.5, z = B + 3.6 + j * 1.9; s3Furn(K, S, 'desk', x, z, 0); s3Furn(K, S, 'chair', x, z + .65, Math.PI, { place: 'desks', color: pick2(pal.awn, i + j) }); }
  s3Furn(K, S, 'clock', 3.4, B + .02, 0, { h: 2.8 }); s3SetFan(K, S, -1.5, 3.3, 1, .9); s3SetFan(K, S, 2.5, 3.3, 1, .95);
  // a paper plane looping over the desks (ambient)
  if (s3SetAmb(Wd) > 0) { const pp = K.grp(Wd.scene); K.mesh(pp, K.G.cone(3), '#fbf7ef', .3, .5, .08, 0, 0, 0, { rx: Math.PI / 2, cast: false }); s3SetLive(pp); Wd.anims.push(t => { const a = TAU * s3SetU(Wd, t, 7); pp.position.set(Math.sin(a) * 3.6, 2.2 + .3 * Math.sin(2 * a), .8 + Math.cos(a) * 2); pp.rotation.y = a + Math.PI / 2; pp.rotation.z = .4; }); }
  sh.done();
  P('board', [-.5, B + 1.4], Math.PI, { aliases: ['blackboard', 'chalkboard', 'whiteboard', 'front', 'lesson'], view: .15 });
  P('teacher desk', [3.6, B + 2.4], Math.PI, { aliases: ['teacher', 'professor', 'desk'], view: .3 });
  P('desks', [0, B + 5.6], Math.PI, { aliases: ['students', 'seat', 'seats', 'class', 'everyone'], r: 4.5 });
  P('window', [L + 1.2, -1], -Math.PI / 2, { aliases: ['windows', 'outside'], view: .9 });
  return { home: [0, 3.4], yaw: Math.PI };
};
S3SET_BUILD.lecture = (K, set) => {
  const { Wd, P, stand, lines, txt } = s3SetCtx(K, set);
  const tiers = 6, tz0 = -1.5, td = 1.2, th = .35;
  const gy = (x, z) => z < tz0 ? 0 : Math.min(tiers, Math.floor((z - tz0) / td) + 1) * th;
  const sh = s3SetShell(K, set, { w: 16, d: 16, h: 5.6, floor: '#7a5a44', wall: '#d8cbb4', groundY: gy }), S = sh.S, { B, L, R, F } = sh;
  for (let i = 1; i <= tiers; i++) { const z0 = tz0 + (i - 1) * td; K.box(S, i % 2 ? '#7a5a44' : '#6e5040', sh.w, i * th, F - z0, 0, i * th / 2, (z0 + F) / 2, { cast: false }); }
  const bw = sh.walls.back.g; K.box(bw, '#fbfbf7', 7.4, 3.6, .04, 0, 3.0, .03, { cast: false }); s3SetBoard(K, bw, lines('slide', ['LECTURE 1', txt('topic', 'THE HUSTLE ECONOMY', 26), 'SUPPLY & DEMAND', '(WILL BE ON EXAM)'], 5, 26), 7.0, 3.3, 0, 3.0, .06, { bg: '#fbfbf7', fg: '#2b2630', colors: ['#3c6e8e', '#2b2630'], arrow: '#c0453f' });
  [-6, 6].forEach(x => { K.box(bw, '#2f4a3e', 2.6, 1.6, .05, x, 1.9, .03); });
  s3SetF(K, S, 'lectern', -3.2, B + 2.4, 0, { text: txt('podium', 'ECON 101', 10) }); K.box(S, '#3a2a24', 4, .8, .9, 2.8, .4, B + 2.6);
  for (let i = 1; i <= tiers; i++) { const z = tz0 + (i - 1) * td + .35, y = i * th; [-4.4, 4.4].forEach(cx => { K.box(S, '#a8754f', 6, .06, .4, cx, y + .74, z - .35); K.box(S, '#6e5040', 6, .7, .05, cx, y + .37, z - .55); s3SetF(K, S, 'gateseats', cx, z + .25, 0, { n: 9, color: '#8a2f3a', y }); }); }
  // a projector light cone flicker, a fan
  s3SetFan(K, S, 0, 5.6, 0, 1);
  sh.done();
  Wd.seats.forEach(s => { if (!s.place) s.place = 'plaza'; });
  P('podium', [-3.2, B + 3.2], Math.PI, { aliases: ['lectern', 'professor', 'stage', 'front', 'teacher', 'speaker'], view: .2 });
  P('screen', [0, B + 2.2], Math.PI, { aliases: ['slide', 'slides', 'projector', 'board'], view: 0, r: 4 });
  const ais = P('aisle', [0, 2], Math.PI, { aliases: ['stairs', 'steps', 'seats', 'students', 'everyone', 'hall', 'lecturehall'], r: 6 });
  stand(ais, [[0, -1, Math.PI], [-.3, 1.2, Math.PI], [.3, 3.8, Math.PI], [-7.4, -2, 0], [7.4, -2.2, 0], [-1, B + 3.6, 0], [1.6, B + 3.4, Math.PI], [-.2, 6, Math.PI]]);
  return { home: [0, -2.4], yaw: Math.PI, lanes: { kind: 'loop', xs: [-6, 6], zs: [-3.0, -2.6], y: 0 } };
};
S3SET_BUILD.garage = (K, set) => {
  const { Wd, P, txt } = s3SetCtx(K, set);
  const sh = s3SetShell(K, set, { w: 12, d: 9, h: 3.8, floor: '#8a8f96', wall: '#d8d6d0', ceiling: true, panelGap: 3, panelC: '#f8fbff', tiles: 3 }), S = sh.S, { B, L, R, F } = sh;
  K.mesh(S, K.G.circ(14), '#5a5f68', 1.2, .9, 1, -2.5, .035, 1.8, { rx: -Math.PI / 2, cast: false });   // oil stain
  // roller door in the back wall: rolls up and down slowly; outside light behind it
  const bw = sh.walls.back.g; K.box(bw, '#e9eef2', 5.4, 3.0, .02, 1.5, 1.5, -.25, { basic: true, cast: false }); K.box(bw, '#5a5f68', 5.6, .3, .3, 1.5, 3.2, .15);
  const rd = K.grp(bw, 1.5, 3.0, .08); for (let i = 0; i < 10; i++) K.box(rd, i % 2 ? '#c9ccd2' : '#b8bcc2', 5.3, .3, .05, 0, -.15 - i * .3, 0); s3SetLive(rd);
  Wd.anims.push(t => { const u = s3SetAmb(Wd) > 0 ? .5 + .5 * Math.sin(TAU * s3SetU(Wd, t, 16)) : .6; rd.scale.y = .25 + .75 * u; });
  // tool wall: pegboard with tool silhouettes; workbench; tool chest; tyres; sign
  const lw = sh.walls.left.g; K.box(lw, '#c9a47c', 4, 1.8, .04, 0, 1.9, .03); for (let i = 0; i < 12; i++) { const tx = -1.7 + (i % 6) * .68, ty = 2.4 - (i / 6 | 0) * .8; K.box(lw, pick2(['#e5545a', '#2b2630', '#3c8db3', '#f2c14e'], i), .08, .5 - (i % 3) * .1, .05, tx, ty, .07, { cast: false }); K.box(lw, '#2b2630', .22, .07, .05, tx, ty + .25 - (i % 3) * .05, .07, { cast: false }); }
  s3SetF(K, S, 'counter', L + .5, 0, Math.PI / 2, { w: 3.6, color: '#5a5f68', top: '#a8754f' }); s3Furn(K, S, 'desklamp', L + .5, .9, Math.PI / 2, { y: 1.06 });
  K.box(S, '#d4574e', 1.2, 1.1, .6, L + .45, .55, -3); for (let i = 0; i < 4; i++) K.box(S, '#c9ccd2', 1.1, .02, .02, L + .76, .2 + i * .25, -3, { cast: false });
  [[R - .8, 3.2], [R - .8, 2.4]].forEach(([x, z], k) => { for (let i = 0; i < 3 - k; i++) { const ty = K.cyl(S, '#2b2630', .38, .26, x, .14 + i * .27, z, 10); K.cyl(S, '#5a5f68', .2, .27, x, .14 + i * .27, z, 6); } });
  K.box(sh.walls.right.g, '#2b2630', 3.4, .6, .05, 0, 2.8, .04); K.sign(sh.walls.right.g, txt('sign', 'GARAGE NO. 1', 16), 3.2, .5, 0, 2.8, .08, { bg: '#2b2630', fg: '#f2c14e', size: .6, basic: true });
  // fluorescent tube flicker
  const tube = K.box(S, '#f8fbff', 1.6, .06, .1, 0, 3.7, 1.5, { basic: true, cast: false }); s3SetBlink(K, tube, 2.3, .93, .2);
  K.cyl(S, '#5a5f68', 2.3, .1, 1.5, .05, -.3, 20);   // turntable
  sh.done();
  const sc = s3SetPlaceVehicle(K, set.car || 'supercar', 1.5, -.3, .5, { name: 'supercar', color: set.carColor, spin: set.turntable === false ? 0 : 24, aliases: ['lambo', 'sportscar', 'dreamcar'] });
  P('tool wall', [L + 1.4, 0], -Math.PI / 2, { aliases: ['tools', 'workbench', 'bench', 'pegboard', 'fix'], view: .9 });
  P('roller door', [1.5, B + 1.6], Math.PI, { aliases: ['door', 'garagedoor', 'exit', 'driveway', 'outside'], view: .2 });
  P('tires', [R - 1.8, 2.8], Math.PI / 2, { aliases: ['tyres', 'wheels'], view: -.6 });
  P('garage', [0, 2.6], Math.PI, { aliases: ['center', 'centre', 'everyone', 'here', 'showroom'], r: 4.5 });
  return { home: [-1.5, 2.8], yaw: Math.PI, lanes: { kind: 'loop', xs: [-3, 3], zs: [3.2, 3.5], y: 0 } };
};
S3SET_BUILD.bank = (K, set) => {
  const { Wd, P, stand, txt } = s3SetCtx(K, set);
  const sh = s3SetShell(K, set, { w: 16, d: 13, h: 4.6, floor: '#e9e4d8', wall: '#efe9df', ceiling: '#e2dccf', tiles: 1.6, lines: 1.6, base: '#7a5a44' }), S = sh.S, { B, L, R, F } = sh;
  const bw = sh.walls.back.g; K.box(bw, '#2b3a4e', 8, .8, .06, 0, 3.9, .03); K.sign(bw, txt('sign', 'FIRST BANK OF TOWN', 24), 7.8, .7, 0, 3.9, .07, { bg: '#2b3a4e', fg: '#e8c870', size: .55 });
  s3SetF(K, S, 'teller', -1.5, B + 2.2, 0, { n: 3 });
  const qn = K.grp(bw, 4.6, 3.0, .06); const nums = [0, 1, 2, 3].map(i => { const m = K.sign(qn, `NOW SERVING ${(+set.number || 41) + i}`, 2.4, .4, 0, 0, 0, { bg: '#1b1820', fg: '#ff4a3a', size: .55, basic: true }); s3SetLive(m); m.visible = !i; return m; });
  Wd.anims.push(t => { const k = s3SetAmb(Wd) > 0 ? Math.floor(s3SetU(Wd, t, 16) * 4) : 0; nums.forEach((m, i) => { m.visible = i === k; }); });
  s3SetF(K, sh.walls.right.g, 'vault', -2.5, .12, 0); s3SetF(K, S, 'atm', L + .35, 2.6, Math.PI / 2, { text: txt('atm', 'ATM', 10) }); s3SetF(K, S, 'atm', L + .35, 3.8, Math.PI / 2, { text: txt('atm', 'ATM', 10) });
  [-5, 5].forEach(x => [-1, 3].forEach(z => s3SetF(K, S, 'column', x, z, 0, { h: 4.6 })));
  s3SetF(K, S, 'stanchion', -3.2, 0, 0, { n: 5 }); s3SetF(K, S, 'stanchion', -3.2, 1.4, 0, { n: 5 });
  K.box(S, '#8a2f3a', 3, .02, 6, 0, .035, 3.2, { cast: false }); s3Furn(K, S, 'clock', 3.2, B + .03, 0, { h: 3.3 }); s3SetF(K, S, 'plant', R - .6, F - .6); s3SetF(K, S, 'plant', L + .6, F - .6);
  sh.done();
  const tl = P('teller', [-1.5, B + 3.4], Math.PI, { aliases: ['counter', 'cashier', 'window', 'loan', 'deposit', 'banker'], view: .2,
    spots: { keeper: { p: [-1.5, B + 1.4], face: 0 }, front: { p: [-1.5, B + 3.1], face: Math.PI }, counter: { p: [-1.5, B + 2.2], y: 1.15 } } });
  stand(tl, [[-2.6, .7, Math.PI / 2], [-1.5, .7, Math.PI / 2], [-.4, .7, Math.PI / 2], [.7, .7, Math.PI / 2], [-6.6, 4.6, 1], [6.2, 2, -1.6], [2.5, 4.8, Math.PI]]);
  P('atm', [L + 1.3, 3.2], -Math.PI / 2, { aliases: ['cash', 'cashmachine', 'withdraw', 'money'], view: .9, r: 2 });
  P('vault', [R - 1.6, 2.5], Math.PI / 2, { aliases: ['safe', 'gold', 'money'], view: -.9 });
  P('lobby', [0, 3], Math.PI, { aliases: ['bank', 'everyone', 'center', 'centre', 'door', 'entrance'], r: 5 });
  return { home: [0, 3.6], yaw: Math.PI, lanes: { kind: 'loop', xs: [-2, 3], zs: [2.6, 3] } };
};
S3SET_BUILD.airport = (K, set) => {
  const { Wd, P, stand, txt, lines } = s3SetCtx(K, set), pal = K.pal;
  const sh = s3SetShell(K, set, { w: 18, d: 12, h: 4.4, floor: '#b8bcc2', wall: '#e9eef2', ceiling: '#dfe3e8', tiles: 1.5, open: ['back'] }), S = sh.S, { B, L, R, F } = sh;
  // window wall onto the apron: mullions + glass; a parked plane, planes taking off behind
  const wg = K.grp(Wd.scene, 0, 0, B); for (let i = 0; i <= 9; i++) K.box(wg, '#5a5f68', .12, 4.4, .14, L + i * 2, 2.2, 0); K.box(wg, '#5a5f68', 18, .14, .14, 0, 4.35, 0); K.box(wg, '#5a5f68', 18, .4, .2, 0, .2, 0); K.mesh(wg, K.G.box(), s3SetGlass(K, '#cfe6ee', .18), 18, 4.2, .04, 0, 2.2, 0, { cast: false }); s3Bake(K, wg); s3Reg(Wd, wg);
  const ap = K.grp(Wd.scene); K.box(ap, '#8a8f96', 200, .05, 60, 0, -.02, B - 30, { cast: false }); for (let x = -40; x < 40; x += 6) K.box(ap, '#f2c14e', 3, .02, .2, x, .02, B - 22, { cast: false }); s3Bake(K, ap);
  const pk = s3SetPlane(K, Wd.scene, 1.1, { lights: true }); pk.position.set(3, 1.6, B - 12); pk.rotation.y = -Math.PI / 2 + .3;
  const jb = K.grp(Wd.scene, 7.6, 0, B - 3.5); K.box(jb, '#c9ccd2', 2.4, 2.6, 5, 0, 2.6, 0); K.box(jb, '#5a5f68', .3, 1.3, .3, 0, .65, 1); s3Bake(K, jb);
  const to = s3SetPlane(K, Wd.scene, 1, { accent: pal.awn[0] }); s3SetPass(K, to, [-120, 2, B - 40], [120, 40, B - 40], 18, { run: .55 });
  // gate desk + departures board (spec text), seats, carpet, luggage
  s3SetF(K, S, 'counter', 5.5, -1.6, 0, { w: 3, color: '#3c6e8e' }); s3SetDisplay(K, S, 'dept', 1.6, .5, 5.5, 2.1, -2.2, 0, { stand: 1 });
  K.box(S, '#2b2630', 3.2, 1.1, .1, -5.5, 3.3, -3.2); s3SetBoard(K, S, lines('board', [txt('gate', 'GATE 12', 10) + '  ' + txt('flight', 'TO: SUCCESS', 16), 'BOARDING NOW', 'GROUP: HUSTLERS'], 3, 28), 3.0, 1.0, -5.5, 3.3, -3.14, { bg: '#1b1820', fg: '#f2c14e', colors: ['#f2c14e', '#4fd18b', '#e8eef2'], basic: true });
  [[-6, .4], [-6, 2.6], [-1.6, .4], [-1.6, 2.6]].forEach(([x, z], i) => { s3SetF(K, S, 'gateseats', x, z, i % 2 ? Math.PI : 0, { n: 6, place: 'plaza', color: '#3c6e8e' }); });
  K.box(S, '#5a6a8a', 14, .02, 1.6, -1, .035, 4.6, { cast: false }); for (let i = 0; i < 3; i++) K.cham(S, pick2(pal.awn, i), .45, .6, .25, -3 + i * 2.8, .35, 1.5);
  sh.done();
  const gd = P('gate desk', [5.5, -.4], Math.PI, { aliases: ['gate', 'desk', 'boarding', 'counter', 'agent', 'checkin'], view: .2,
    spots: { keeper: { p: [5.5, -2.3], face: 0 }, front: { p: [5.5, -.6], face: Math.PI }, counter: { p: [5.5, -1.6], y: 1.06 } } });
  stand(gd, [[5.2, .3, Math.PI], [5, 1.0, Math.PI], [4.8, 1.7, Math.PI], [8, 3, -1.2], [-8, 4.4, 1.6], [1.2, 4.2, Math.PI], [-3.8, 1.5, 1.6]]);
  P('seats', [-3.8, 1.5], Math.PI, { aliases: ['waiting', 'wait', 'seat', 'everyone', 'lounge'], r: 4.5 });
  P('window', [0, B + 1.2], Math.PI, { aliases: ['planes', 'plane', 'runway', 'outside', 'apron'], view: .1, r: 4 });
  P('departures board', [-5.5, -1.8], Math.PI, { aliases: ['board', 'departures', 'screen', 'flight'], view: .2 });
  P('jet bridge', [7.6, B + 1.2], Math.PI, { aliases: ['jetbridge', 'boardingdoor', 'door', 'board'], view: -.3 });
  return { home: [0, 3.8], yaw: Math.PI, lanes: { kind: 'loop', xs: [-6, 6], zs: [4.2, 4.6] } };
};
S3SET_BUILD.jet = (K, set) => {
  const { Wd, P, txt } = s3SetCtx(K, set);
  const sh = s3SetShell(K, set, { w: 3.6, d: 12, h: 2.4, floor: '#3a2a24', wall: '#f2ede4', ceiling: '#f6f2ea', panelGap: 2, open: [], bg: '#9fd0ec', outside: '#cfe6f2' }), S = sh.S, { B, L, R, F } = sh;
  K.box(S, '#5a4a6e', 1.2, .02, 11, 0, .035, 0, { cast: false });
  [sh.walls.left.g, sh.walls.right.g].forEach(wg => { for (let i = 0; i < 6; i++) { const lz = -4.5 + i * 1.8; K.box(wg, '#d8d2c6', .62, .82, .04, lz, 1.35, .02, { cast: false }); K.mesh(wg, K.G.plane(), s3SetScreen(K, 'sky', { P: 4 }), .48, .66, 1, lz, 1.35, .045, { cast: false, recv: false }); } });
  [-3.6, -1.6, 2.2].forEach((z, j) => [-1, 1].forEach(sd => { s3SetF(K, S, 'recliner', sd * 1.05, z - .5, 0, { place: 'plaza' }); s3SetF(K, S, 'recliner', sd * 1.05, z + 1.1, Math.PI, { place: 'plaza' }); K.box(S, '#6b4430', .7, .05, .6, sd * 1.05, .7, z + .3); }));
  [-1.6].forEach(z => [-.9, 1.1].forEach(x => { K.cyl(S, '#e8f4f8', .035, .18, x, .82, z + .3, 6); K.cyl(S, '#f2c14e', .03, .08, x, .77, z + .3, 6); }));
  K.box(S, '#6b4430', 3.4, 1.0, .7, 0, .5, B + .5); K.box(sh.walls.back.g, '#2b2630', 1.4, .5, .05, 0, 1.8, .03); K.sign(sh.walls.back.g, txt('sign', 'WELCOME ABOARD', 16), 1.3, .4, 0, 1.8, .06, { bg: '#2b2630', fg: '#e8c870', size: .55, basic: true });
  K.box(sh.walls.front.g, '#d8d2c6', .9, 1.9, .05, 0, .95, .03);
  sh.done();
  // gentle cabin roll (turbulence) on the whole interior? keep the floor still: sway the drinks instead
  P('seat', [1.05, -2.6], Math.PI, { aliases: ['recliner', 'windowseat', 'chair', 'leather'], view: .3, r: 1.8 });
  P('aisle', [0, 1.5], Math.PI, { aliases: ['cabin', 'jet', 'plane', 'everyone', 'center', 'privatejet'], r: 3.5, view: 0 });
  P('galley', [0, B + 1.4], Math.PI, { aliases: ['bar', 'champagne', 'drinks', 'kitchen'], view: 0 });
  P('cockpit door', [0, F - 1], 0, { aliases: ['cockpit', 'door', 'pilot', 'front'], view: Math.PI });
  P('window', [-1.2, .7], -Math.PI / 2, { aliases: ['windows', 'clouds', 'sky', 'view'], view: .6 });
  return { home: [0, 1.6], yaw: Math.PI, lanes: { kind: 'loop', xs: [-.2, .2], zs: [.25, .3] } };
};
S3SET_BUILD.library = (K, set) => {
  const { Wd, P, stand, txt } = s3SetCtx(K, set);
  const sh = s3SetShell(K, set, { w: 16, d: 13, h: 5, floor: '#8a6a52', wall: '#e8dcc4', ceiling: '#d8ccb4', panelC: '#fff3d8', lines: .8 }), S = sh.S, { B, L, R, F } = sh;
  const bw = sh.walls.back.g; [-5.5, 0, 5.5].forEach(x => { s3SetViewWin(K, bw, 'sky', x, 2.6, 2.4, 3.2, { frame: '#6b4430', mull: 2 }); K.mesh(bw, K.G.circ(14, 0, Math.PI), '#6b4430', 2.6, 2.6, 1, x, 4.2, .03, { cast: false }); K.mesh(bw, K.G.circ(14, 0, Math.PI), s3mix(Wd.tod.sky, '#ffffff', .3), 2.3, 2.3, 1, x, 4.22, .04, { basic: true, cast: false }); });
  [-2.75, 2.75].forEach(x => s3SetF(K, bw, 'bookshelf', x, .22, 0, { w: 2.8, h: 3.4 }));
  [sh.walls.left.g, sh.walls.right.g].forEach(wg => [-4, -1.2, 1.6, 4.4].forEach(lx => s3SetF(K, wg, 'bookshelf', lx, .22, 0, { w: 2.6, h: 3.6 })));
  [-3.2, 3.2].forEach(x => [-1.5, 2].forEach(z => s3SetF(K, S, 'bookshelf', x, z, Math.PI / 2, { w: 2.4, h: 2.2 })));
  [[0, -2.4], [0, .6], [0, 3.6]].forEach(([x, z]) => s3SetF(K, S, 'readtable', x, z, 0, { w: 3.6, place: 'plaza' }));
  s3SetF(K, S, 'counter', -5.5, 4.4, 0, { w: 2.6, color: '#6b4430' }); K.ico(S, '#3c8db3', .25, 6.2, 1.2, 4.6); K.cyl(S, '#6b4430', .05, 1, 6.2, .5, 4.6, 5);
  sh.done();
  s3SetFall(K, 0, 1, 6, 6, { colors: ['#fbf7ef'], paper: true, P: 9, h: 4.5, size: .14 });
  P('reading tables', [0, -.9], Math.PI, { aliases: ['table', 'tables', 'study', 'studying', 'books', 'everyone', 'read'], r: 4.5 });
  P('stacks', [-5, 0], -Math.PI / 2, { aliases: ['bookshelf', 'bookshelves', 'shelves', 'shelf', 'aisle'], view: .9 });
  const desk = P('front desk', [-5.5, 3.2], Math.PI, { aliases: ['librarian', 'checkout', 'desk', 'counter'], spots: { keeper: { p: [-5.5, 5.2], face: Math.PI }, front: { p: [-5.5, 3.3], face: 0 } } });
  stand(desk, [[-5.3, 2.6, 0], [-5.1, 1.9, 0], [6, 3.6, -1], [-6.6, -4.6, Math.PI], [6.6, -4, Math.PI], [1.8, 5.2, Math.PI], [-1.8, 5.3, Math.PI]]);
  P('window', [0, B + 1.3], Math.PI, { aliases: ['windows', 'light'], view: 0 });
  return { home: [0, 5], yaw: Math.PI, lanes: { kind: 'loop', xs: [-2, 2], zs: [5.2, 5.5] } };
};
S3SET_BUILD.career_fair = (K, set) => {
  const { Wd, P, stand, txt } = s3SetCtx(K, set), pal = K.pal;
  const sh = s3SetShell(K, set, { w: 22, d: 16, h: 6, floor: '#6a7a8e', wall: '#e9e4d8', ceiling: '#dfdcd4', panelGap: 4, tiles: 2, lines: 2 }), S = sh.S, { B, L, R, F } = sh;
  const bw = sh.walls.back.g; K.box(bw, pal.awn[1], 12, 1.4, .05, 0, 4.4, .03); K.sign(bw, txt('sign', 'CAREER FAIR', 24), 11.6, 1.2, 0, 4.4, .07, { bg: pal.awn[1], fg: '#ffffff', size: .6 });
  const names = s3SetLines(set.booths, ['NOVA LABS', 'BLUEFIN CAPITAL', 'PIXELWORKS', 'GREENLEAF CO.', 'ORBITAL AI', 'SUMMIT PARTNERS', 'BRIGHTPATH', 'RIVERSTONE'], 8, 18);
  const spots = [[-7.5, -5.4, 0], [-2.5, -5.4, 0], [2.5, -5.4, 0], [7.5, -5.4, 0], [-7.5, 2.6, 0], [-2.5, 2.6, 0], [2.5, 2.6, 0], [7.5, 2.6, 0]];
  spots.forEach(([x, z, ry], i) => { s3SetF(K, S, 'booth', x, z, ry, { text: names[i % names.length], color: pick2(pal.awn.concat(['#2f4858', '#8a6fb0']), i), tag: pick2(['NOW HIRING', 'INTERNSHIPS', 'FREE SWAG', 'APPLY TODAY'], i) }); });
  sh.done();
  const pl = (i) => { const [x, z] = spots[i]; return [x, z + 1.4]; };
  names.slice(0, 8).forEach((n, i) => { const [x, z] = spots[i]; P(n, pl(i), Math.PI, { aliases: ['booth' + (i + 1)], view: .2, spots: { keeper: { p: [x, z - .6], face: 0 }, front: { p: pl(i), face: Math.PI } } }); });
  const hall = P('booths', [0, -1.2], Math.PI, { aliases: ['booth', 'fair', 'careerfair', 'recruiters', 'recruiter', 'everyone', 'hall', 'aisle'], r: 7 });
  stand(hall, spots.map(([x, z], i) => [x + .5, z + 1.8, Math.PI + .3]).concat(spots.slice(0, 4).map(([x, z]) => [x - .7, z + 2.0, Math.PI - .3])));
  return { home: [0, -1.2], yaw: Math.PI, lanes: { kind: 'loop', xs: [-9, 9], zs: [.4, .9] } };
};
S3SET_BUILD.boardroom = (K, set) => {
  const { Wd, P, txt } = s3SetCtx(K, set);
  const sh = s3SetShell(K, set, { w: 10, d: 10, h: 3.4, floor: '#4a3a34', wall: '#e9e4d8', ceiling: true, panelGap: 2.5, lines: .7 }), S = sh.S, { B, L, R, F } = sh;
  s3SetViewWin(K, sh.walls.left.g, 'haze', 0, 1.7, 8.6, 3.0, { mull: 4, frame: '#3a3f4a' });
  const bw = sh.walls.back.g; s3SetDisplay(K, bw, 'chart', 3.4, 1.9, 0, 1.75, .06, 0, { text: txt('screen', 'Q4: UP ONLY', 14) }); K.box(bw, '#3a2a24', 4, .8, .5, 0, .4, .25);
  s3SetF(K, S, 'boardtable', 0, .6, 0, { w: 5.2 });
  for (let i = 0; i < 4; i++) { K.cyl(S, '#e8f4f8', .04, .2, -.4 + (i % 2) * .8, .9, -1 + i * .9, 6); K.box(S, '#fbf7ef', .3, .01, .4, (i % 2 ? .45 : -.45), .81, -.8 + i * .9, { cast: false }); }
  s3SetF(K, S, 'plant', R - .6, B + .6); s3SetF(K, S, 'plant', R - .6, F - .6); K.sign(sh.walls.right.g, txt('sign', 'NORTHSTAR HOLDINGS', 22), 3.6, .45, 0, 2.6, .04, { bg: '#e9e4d8', fg: '#2b3a4e', size: .6 });
  sh.done();
  P('table', [0, 3.9], Math.PI, { aliases: ['boardroom', 'meeting', 'board', 'everyone', 'center', 'investors'], r: 3.8, view: 0 });
  P('head of the table', [0, -3.15], 0, { aliases: ['head', 'ceo', 'chair', 'boss'], view: Math.PI - .3 });
  P('screen', [2.3, B + 1.15], -.45, { aliases: ['presentation', 'chart', 'slides', 'tv', 'pitch'], view: -.5 });
  P('window', [L + 1.2, 0], -Math.PI / 2, { aliases: ['windows', 'skyline', 'view', 'city'], view: .9 });
  return { home: [2.2, 3.6], yaw: Math.PI };
};
S3SET_BUILD.elevator = (K, set) => {
  const { Wd, P, txt } = s3SetCtx(K, set), sc = Wd.scene;
  const sh = s3SetShell(K, set, { w: 10, d: 9, h: 4, floor: '#c9c3b8', wall: '#e9e4d8', tiles: 1.5, lines: 1.5 }), S = sh.S, { B, L, R, F } = sh;
  // the car stands open-fronted against the back wall: walls, mirror, rail, button panel; ceiling and doors are separate occluders
  const cz = B + 1.25, cw = 2.6, cd = 2.3, ch = 2.8;
  const cg = K.grp(sc, 0, 0, cz); K.box(cg, '#b8bcc2', cw, .08, cd, 0, .04, 0, { cast: false }); [-1, 1].forEach(sd => K.box(cg, '#c9ccd2', .1, ch, cd, sd * cw / 2, ch / 2, 0, { cast: false }));
  K.box(cg, '#a9c2cf', cw - .2, 2.2, .04, 0, 1.4, -cd / 2 + .06, { basic: true, cast: false }); [-1, 1].forEach(sd => K.box(cg, '#c9a23a', .05, .05, cd - .3, sd * (cw / 2 - .1), .95, 0));
  K.box(cg, '#2b2630', .22, .5, .04, cw / 2 - .08, 1.3, .7); for (let i = 0; i < 6; i++) K.sph(cg, '#f2c14e', .025, cw / 2 - .1, 1.15 + i * .06, .68, { basic: true, cast: false });
  s3Bake(K, cg); s3Reg(Wd, cg, { solid: false });
  const cc = K.grp(sc, 0, ch, cz); K.box(cc, '#d8dadc', cw + .2, .12, cd + .1, 0, .06, 0, { cast: false }); K.box(cc, '#f6f7f0', 1.2, .02, .8, 0, -.01, 0, { basic: true, cast: false }); s3Bake(K, cc); s3Reg(Wd, cc, { solid: false });
  const fr = K.grp(sc, 0, 0, cz + cd / 2 + .05); K.box(fr, '#9aa3ad', .3, ch + .3, .14, -cw / 2 - .1, (ch + .3) / 2, 0); K.box(fr, '#9aa3ad', .3, ch + .3, .14, cw / 2 + .1, (ch + .3) / 2, 0); K.box(fr, '#9aa3ad', cw + .5, .4, .14, 0, ch + .2, 0); s3Bake(K, fr); s3Reg(Wd, fr, { solid: false });
  const dg = K.grp(sc, 0, 0, cz + cd / 2 + .1), ds = [1, -1].map(sd => { const m = K.box(dg, '#c9ccd2', cw / 2, ch, .05, sd * cw / 4, ch / 2, 0, { cast: false }); s3SetLive(m); return m; }); s3Reg(Wd, dg, { solid: false });
  const open = set.doors === 'open' ? () => 1 : set.doors === 'closed' ? () => 0 : t => s3SetAmb(Wd) > 0 ? sst(s3SetU(Wd, t, 12) / .12) * (1 - sst((s3SetU(Wd, t, 12) - .62) / .12)) : 1;
  Wd.anims.push(t => { const o = open(t); ds.forEach((m, i) => { m.position.x = (i ? -1 : 1) * (cw / 4 + o * cw * .48); }); });
  // floor indicator above the car (counts while the doors are shut)
  const fl = []; for (let n = 0; n < 6; n++) { const m = K.sign(fr, String((+set.floor0 || 1) + n * 7), .5, .3, 0, ch + .2, .08, { bg: '#1b1820', fg: '#ff9a3a', size: .7, basic: true }); s3SetLive(m); fl.push(m); }
  Wd.anims.push(t => { const i = Math.min(5, Math.floor(s3SetU(Wd, t, 12) * 7)); fl.forEach((m, j) => { m.visible = j === (s3SetAmb(Wd) > 0 ? i : 0); }); });
  // a second (closed) elevator in the side wall, lobby sign, desk, plants
  const lw = sh.walls.left.g; K.box(lw, '#9aa3ad', 2.8, 3.1, .06, 1, 1.55, .02); [1, -1].forEach(sd => K.box(lw, '#c9ccd2', 1.1, 2.6, .06, 1 + sd * .56, 1.3, .07));
  K.sign(sh.walls.back.g, txt('sign', 'LOBBY', 16), 2.2, .45, -3.4, 2.8, .04, { bg: '#e9e4d8', fg: '#2b3a4e', size: .6 }); s3SetF(K, S, 'plant', L + .6, B + .6); s3SetF(K, S, 'plant', R - .6, B + .6);
  s3SetF(K, S, 'counter', R - 1.2, 2, -Math.PI / 2, { w: 2.4, color: '#2b3a4e' });
  sh.done();
  P('elevator', [0, cz + .1], 0, { aliases: ['lift', 'inside', 'elevatorpitch', 'pitch', 'car'], view: 0, r: 1.6 });
  P('elevator doors', [0, cz + 2.4], Math.PI, { aliases: ['doors', 'wait', 'button', 'outside'], view: .3 });
  P('lobby', [0, 2.2], Math.PI, { aliases: ['entrance', 'everyone', 'center', 'centre', 'hall', 'reception'], r: 4 });
  return { home: [0, 2.4], yaw: Math.PI, lanes: { kind: 'loop', xs: [-2, 2], zs: [2.8, 3.1] } };
};
S3SET_BUILD.server_room = (K, set) => {
  const { Wd, P, txt } = s3SetCtx(K, set);
  const sh = s3SetShell(K, set, { w: 12, d: 10, h: 3.4, floor: '#c9ccd2', wall: '#3a4250', ceiling: '#2b3038', panelC: '#cfe6ff', tiles: .6, lines: .6, base: '#2b3038' }), S = sh.S, { B, L, R, F } = sh;
  const ledG = [0, 1, 2, 3].map(() => K.grp(Wd.scene)), leds = { push: () => { } };
  [-3.2, 0, 3.2].forEach((rx, j) => { const rg = K.grp(Wd.scene); for (let i = 0; i < 6; i++) { const z = B + 1.6 + i * .7; K.box(rg, '#23262e', .8, 2.3, .66, rx, 1.15, z); for (let u = 0; u < 7; u++) { K.box(rg, '#33373f', .02, .22, .6, rx + .41, .35 + u * .28, z, { cast: false }); [0, 1, 2].forEach(q => { K.box(ledG[(i * 7 + u * 3 + q + j) % 4], pick2(['#4fd18b', '#4fd18b', '#f2c14e', '#7fc8f8', '#e5545a'], i * 13 + u * 5 + q + j), .02, .03, .03, rx + .42, .4 + u * .28, z - .2 + q * .1, { basic: true, cast: false }); }); } } s3Bake(K, rg); s3Reg(Wd, rg); });
  ledG.forEach((lg, i) => { s3Bake(K, lg); s3SetBlink(K, lg, .5 + i * .17, .55, i * .23); });
  // glass door in the front wall, a console, cables in the ceiling tray
  K.mesh(sh.walls.front.g, K.G.box(), s3SetGlass(K, '#cfe6ee', .3), 1.4, 2.4, .05, 3.6, 1.2, .03, { cast: false }); K.box(sh.walls.front.g, '#9aa3ad', 1.5, .08, .08, 3.6, 2.44, .03);
  s3SetF(K, S, 'odesk', R - 1.2, 2.6, -Math.PI / 2, { mon: 2, screens: ['code', 'wave'] }); s3SetF(K, S, 'ochair', R - 1.95, 2.6, Math.PI / 2);
  K.sign(sh.walls.back.g, txt('sign', 'SERVER ROOM', 18), 2.6, .4, 3.6, 2.8, .04, { bg: '#2b3038', fg: '#7fc8f8', size: .6, basic: true });
  s3SetF(K, S, 'acunit', L + .9, 3.4, 0);
  sh.done();
  Wd.hemi.color.set('#cfe0ff');
  P('racks', [1.6, 1.2], Math.PI, { aliases: ['servers', 'server', 'rack', 'cloud', 'data'], r: 3.5, view: .25 });
  P('console', [R - 2.6, 2.6], -Math.PI / 2, { aliases: ['desk', 'terminal', 'computer', 'monitor'], view: -.6 });
  P('glass door', [3.6, F - 1.2], 0, { aliases: ['door', 'entrance', 'exit'], view: Math.PI - .4 });
  P('server room', [0, 3.2], Math.PI, { aliases: ['room', 'everyone', 'center', 'centre', 'here'], r: 4 });
  return { home: [0, 3.4], yaw: Math.PI, lanes: { kind: 'loop', xs: [-3, 3], zs: [3.6, 3.8] } };
};
S3SET_BUILD.mansion = (K, set) => {
  const { Wd, P, stand, txt } = s3SetCtx(K, set), pal = K.pal, sc = Wd.scene;
  const S = s3SetOutdoor(K, set, { ground: '#8fbf5a' });
  K.box(S, '#d8d2c6', 7, .04, 18, -6, .02, 5, { cast: false }); K.box(S, '#d8d2c6', 14, .04, 4, 0, .021, -1.2, { cast: false });
  for (let z = -3; z < 14; z += 1) K.box(S, '#c9c3b8', 7, .005, .04, -6, .045, z, { cast: false });
  // the house: two stacked white volumes, big lit glass, flat roofs, side balcony
  const hg = K.grp(sc, 0, 0, -8), wall = '#f4f2ec', dk = '#2b2630';
  K.box(hg, wall, 16, 3.6, 8, 0, 1.8, 0); K.box(hg, s3dark(wall, .1), 16.4, .25, 8.4, 0, 3.7, 0); K.box(hg, wall, 10, 3.2, 7, 3, 5.3, -.3); K.box(hg, s3dark(wall, .1), 10.4, .25, 7.4, 3, 7.0, -.3);
  const gl = Wd.lit > .3 ? '#ffd9a0' : '#7fa6bf'; K.box(hg, gl, 5, 2.6, .06, -5, 1.6, 4.02, { basic: Wd.lit > .3, cast: false }); K.box(hg, gl, 4, 2.6, .06, 5, 1.6, 4.02, { basic: Wd.lit > .3, cast: false }); K.box(hg, gl, 8, 2.2, .06, 3, 5.2, 3.22, { basic: Wd.lit > .3, cast: false });
  for (let i = 0; i < 4; i++) K.box(hg, dk, .08, 2.6, .08, -7.5 + i * 1.66, 1.6, 4.05, { cast: false });
  K.box(hg, '#6b4430', 1.6, 2.8, .1, -.5, 1.4, 4.03); K.box(hg, '#c9a23a', .06, .9, .06, .1, 1.4, 4.1);
  K.box(hg, '#e9e6de', 4.2, .2, 2.0, 5, 3.6, 5.0); for (let i = 0; i <= 8; i++) K.box(hg, dk, .04, 1, .04, 3 + i * .5, 4.2, 5.95); K.box(hg, dk, 4.2, .06, .06, 5, 4.7, 5.95); K.mesh(hg, K.G.box(), s3SetGlass(K, '#cfe6ee', .25), 4.2, .9, .03, 5, 4.2, 5.98, { cast: false });
  K.sign(hg, txt('sign', 'VILLA', 10), 1.6, .4, -3.6, 3.2, 4.06, { bg: wall, fg: dk, size: .7 });
  s3Bake(K, hg); s3Reg(Wd, hg, { core: { cx: 0, cz: -8, hx: 8, hz: 4 } });
  [0, 1, 2].forEach(i => K.box(S, '#e9e6de', 4, .2, .8, -.5, .1 + i * .2, -2.4 - i * .8 + 1.6));
  // pool with rippling water, loungers, palms
  K.box(S, '#e9e6de', 10, .2, 5.6, 9, .1, 2.6, { cast: false }); K.box(S, '#3a9ac8', 8.6, .1, 4.2, 9, .15, 2.6, { cast: false });
  s3SetWater(K, sc, 8.4, 4, 9, .22, 2.6, { color: '#4fb6e0', amp: .04, nx: 14, nz: 7, op: .9 });
  if (s3SetAmb(Wd) > 0) { const fl = K.grp(sc); K.mesh(fl, K.G.ring(.5, 12), '#f08a3c', 1, 1, 1, 0, 0, 0, { rx: -Math.PI / 2, cast: false }); K.cyl(fl, '#f08a3c', .5, .12, 0, 0, 0, 12); s3SetLive(fl); Wd.anims.push(t => { const a = TAU * s3SetU(Wd, t, 20); fl.position.set(9 + 2.6 * Math.sin(a), .3, 2.6 + 1.2 * Math.cos(a)); fl.rotation.y = a; }); }
  [10, 12].forEach(x => s3SetF(K, S, 'lounger', x, 7, Math.PI, { place: 'plaza', color: '#fbf7ef' })); s3SetF(K, S, 'umbrella', 11, 8.4, 0, { color: pal.awn[0] });
  [[3.6, 1], [14.6, 0], [14.6, 6], [-11, 2], [-11, 9], [4, 10]].forEach(([x, z], i) => s3SetF(K, S, 'palm', x, z, i, { h: 5 + (i % 3) }));
  for (let x = -16; x <= 16; x += 1.6) if (Math.abs(x + 6) > 3.6) K.cham(S, '#4f8a55', 1.5, 1.0, .9, x, .5, 14);
  [-9.6, -2.4].forEach(x => { K.box(S, '#e9e6de', .6, 2, .6, x, 1, 14); K.ico(S, '#f2d04a', .15, x, 2.1, 14, { basic: true, cast: false }); });
  for (let i = 0; i < 9; i++) K.box(S, dk, .06, 1.8, .06, -9.2 + i * .8, .9, 14.1);
  s3Bake(K, S); s3SetBirds(K, 0, 0, 18, 12, 6); s3SetFall(K, 9, 2, 10, 6, { colors: [pal.leaf[0], pal.leaf[1]], P: 9, h: 6 });
  Wd.groundY = (x, z) => (x > 3 && x < 7 && z > -4.5 && z < -2.8) ? 3.7 : (x > -2.5 && x < 1.5 && z < -1.6 && z > -4) ? (z > -2.4 ? .2 : z > -3.2 ? .4 : .6) : 0;
  s3SetPlaceVehicle(K, set.car || 'supercar', -6, 3, Math.PI * .92, { name: 'supercar', color: set.carColor, aliases: ['lambo', 'sportscar', 'dreamcar'] });
  P('front steps', [-.5, -1.2], Math.PI, { aliases: ['steps', 'door', 'entrance', 'frontdoor', 'house', 'mansion', 'home'], view: .45, r: 7.5 });
  P('driveway', [-6, 7], Math.PI, { aliases: ['drive'], view: .3, r: 5 });
  const pool = P('pool', [9, 5.4], Math.PI, { aliases: ['poolside', 'swim', 'swimming', 'water'], view: .2, r: 5 });
  stand(pool, [[6.4, 5.6, 1], [13.2, 4.8, -1.4], [6, -.2, 1.6], [-2, 3, Math.PI], [1.5, 6, Math.PI], [-9.5, 8, 1], [4.8, 3.4, -.8], [12.8, .2, -1.6]]);
  P('balcony', [5, -3.4], Math.PI, { aliases: ['upstairs', 'terrace'], view: 0, y: 3.7, r: 3 });
  P('lawn', [2, 7], Math.PI, { aliases: ['garden', 'yard', 'grass', 'outside', 'everyone'], r: 6 });
  P('gate', [-6, 12.6], 0, { aliases: ['entrance', 'gates'], view: Math.PI });
  return { home: [-1, 2], yaw: Math.PI, lanes: { kind: 'loop', xs: [-2, 4], zs: [.8, 1.2] } };
};
S3SET_BUILD.downtown = (K, set) => {
  const { Wd, P, stand, txt } = s3SetCtx(K, set), pal = K.pal, sc = Wd.scene, S = s3SetOutdoor(K, set, { ground: '#6a6e76', skyline: true, skylineH: 40 }), X = 70;
  K.box(S, '#4a4e56', 2 * X + 40, .02, 12, 0, .01, 0, { cast: false }); K.box(S, '#4a4e56', 12, .021, 2 * X + 40, 0, .011, 0, { cast: false });
  for (let x = -X; x <= X; x += 4) if (Math.abs(x) > 8) { K.box(S, '#f3e6c2', 2, .01, .12, x, .025, 0, { cast: false }); [-3, 3].forEach(z => K.box(S, '#e8e8e8', 1.4, .01, .1, x, .025, z, { cast: false })); }
  [1, -1].forEach(sd => { K.box(S, '#a8a6a0', 2 * X + 40, .16, 3.8, 0, .08, sd * 7.9, { cast: false }); K.box(S, '#a8a6a0', 3.8, .161, 2 * X + 40, sd * 7.9, .081, 0, { cast: false }); });
  [[7.5, 0, 1], [-7.5, 0, 1], [0, 7.5, 0], [0, -7.5, 0]].forEach(([cx, cz, ax]) => { for (let k = -2; k <= 2; k++) K.box(S, '#f4f2ee', ax ? 2.2 : .5, .02, ax ? .5 : 2.2, cx + (ax ? 0 : k * 1.15), .03, cz + (ax ? k * 1.15 : 0), { cast: false }); });
  s3Bake(K, S);
  const swk = v => v > 6 && v < 9.8; Wd.groundY = (x, z) => ((swk(Math.abs(z)) && Math.abs(x) > 6) || (swk(Math.abs(x)) && Math.abs(z) > 6)) ? .16 : 0;
  // towers along both sides (seeded widths/heights), a billboard, lobby with a revolving door
  const r = rng(Wd.seed * 5 + 2);
  [1, -1].forEach(sd => { for (let x = -X + 4; x < X; ) { const w = 8 + r() * 6; if (Math.abs(x + w / 2) < 11 || Math.abs(x) < 11) { x += 2; continue; } s3SetTower(K, sc, x + w / 2, sd * (10 + 4), w, 8, 14 + r() * 30); x += w + 1.2; } });
  [1, -1].forEach(sd => [16, 28].forEach(z => s3SetTower(K, sc, sd * 14, -z * 1, 8, 8, 18 + r() * 20)));
  const bb = K.grp(sc, -16, 0, -9.6); [1, -1].forEach(s2 => K.box(bb, '#3a3f4a', .3, 8, .3, s2 * 3.5, 4, 0)); K.box(bb, '#2b2630', 8.4, 4.4, .3, 0, 9.6, 0); K.sign(bb, txt('billboard', 'SLEEP IS FOR THE BROKE', 26), 8, 4, 0, 9.6, .17, { bg: pal.awn[2], fg: '#2b2630', size: .3 });
  s3Bake(K, bb); s3Reg(Wd, bb);
  const rv = K.grp(sc, 18, 0, -10.05); for (let i = 0; i < 2; i++) { const pn = K.mesh(rv, K.G.box(), s3SetGlass(K, '#cfe6ee', .4), 2.2, 2.4, .05, 0, 1.3, 0, { cast: false }); pn.rotation.y = i * Math.PI / 2; } K.cyl(rv, '#9aa3ad', .05, 2.6, 0, 1.3, 0, 6); s3SetSpin(K, rv, 'y', 9);
  // street life: lights, lamps, food cart, bus stop, steam from a manhole
  [[-9, -9, 0], [9, 9, Math.PI], [9, -9, 0], [-9, 9, Math.PI]].forEach(([x, z, ry], i) => s3SetF(K, sc, 'trafficlight', x, z, ry, { ph: i % 2 ? .5 : 0 }));
  for (let x = -60; x <= 60; x += 15) [1, -1].forEach(sd => { if (Math.abs(x) > 11) s3SetF(K, sc, 'streetlamp', x, sd * 6.6, sd > 0 ? Math.PI : 0); });
  s3SetF(K, sc, 'cartfood', 14, 7.4, Math.PI, { text: txt('cart', 'HOT DOGS', 12) });
  s3BusStop(K, sc, -22, 6.8, Math.PI);
  K.cyl(sc, '#3a3a40', .5, .03, -4, .02, 3.2, 10); s3SetSmoke(K, sc, -4, .1, 3.2, { s: .5, rise: 2.2, P: 4, n: 6, color: '#e8eaee' });
  // traffic both ways, an elevated train and a plane overhead, pigeons
  s3SetTraffic(K, [{ a: [-90, -1.6], b: [90, -1.6], n: 4, P: 13, kinds: ['car', 'taxi', 'van', 'taxi', 'bus'] }, { a: [90, 1.6], b: [-90, 1.6], n: 4, P: 15, kinds: ['taxi', 'car', 'bus', 'car'] }, { a: [-90, -4.4], b: [90, -4.4], n: 2, P: 10, kinds: ['taxi', 'car'] }, { a: [90, 4.6], b: [-90, 4.6], n: 2, P: 11, kinds: ['bike', 'scooter'] }]);
  const tr = K.grp(sc, 0, 0, -48); for (let x = -120; x <= 120; x += 12) K.box(tr, '#8e9aa6', .8, 9, .8, x, 4.5, 0); K.box(tr, '#8e9aa6', 240, .6, 3, 0, 9.2, 0); s3Bake(K, tr);
  const train = s3SetTrain(K, sc, 5); train.position.y = 9.5; s3SetPass(K, train, [-160, 9.5, -48], [160, 9.5, -48], 22, { run: .6, ph: .2 });
  const pln = s3SetPlane(K, sc, 1.2); s3SetPass(K, pln, [-200, 70, -60], [200, 75, -30], 30, { run: .5, ph: .6 });
  s3SetBirds(K, 4, 4, 10, 14, 6, { color: '#9aa0ae', wing: '#7b8090' });
  const bus = s3SetPlaceVehicle(K, 'bus', -30, 4.6, -Math.PI / 2, { name: 'bus', aliases: ['citybus'] });
  s3SetPlaceVehicle(K, 'taxi', 14, -4.5, Math.PI / 2, { name: 'taxi', aliases: ['cab'] });
  P('street', [3, 8], Math.PI, { aliases: ['avenue', 'road', 'downtown', 'city', 'sidewalk', 'everyone', 'outside'], r: 9, view: 0 });
  P('crosswalk', [7.5, 7.2], Math.PI, { aliases: ['crossing', 'zebra', 'intersection', 'corner'], view: -.5, r: 5 });
  const cart = P('food cart', [14, 9.4], 0, { aliases: ['hotdog', 'hotdogs', 'cart', 'food', 'lunch'], view: Math.PI,
    spots: { keeper: { p: [14, 6.4], face: 0 }, front: { p: [14, 8.9], face: Math.PI } } });
  stand(cart, [[15.2, 9.2, Math.PI + .4], [16.2, 9.5, Math.PI + .6], [-10, 8.6, Math.PI], [24, -8.4, 0], [-28, -8.2, 0], [30, 8.8, Math.PI], [-6, -8.6, .3], [6, -8.5, -.3]]);
  P('billboard', [-16, -7.6], Math.PI, { aliases: ['ad', 'sign', 'advert', 'poster'], view: 0, r: 8 });
  P('lobby', [18, -8.5], Math.PI, { aliases: ['building', 'office', 'entrance', 'revolvingdoor', 'tower', 'skyscraper'], view: 0, r: 4 });
  P('bus stop', [-21.4, 5.9], Math.PI, { aliases: ['busstop', 'stop', 'station'], view: 0 });
  return { home: [2, 7.8], yaw: Math.PI, lanes: { kind: 'loop', xs: [-6.3, 6.3], zs: [7.4, 8.6], y: .16 } };
};
S3SET_BUILD.suburb = (K, set) => {
  const { Wd, P, stand, txt } = s3SetCtx(K, set), pal = K.pal, sc = Wd.scene, S = s3SetOutdoor(K, set, {});
  K.cyl(S, pal.road, 9, .02, 0, .01, 0, 24, { cast: false }); K.box(S, pal.road, 6, .021, 60, 0, .011, 36, { cast: false }); K.cyl(S, pal.grass, 2.6, .03, 0, .02, 0, 16, { cast: false });
  K.mesh(S, K.G.ring(.95, 28), pal.curb, 19.4, 19.4, 1, 0, .03, 0, { rx: -Math.PI / 2, cast: false });
  const angs = [-2.3, -1.4, -.45, .45, 1.4, 2.3], R = 17;
  const houses = angs.map((a, i) => {
    const x = Math.sin(a + Math.PI) * R, z = Math.cos(a + Math.PI) * R, ry = a, rr = rng(s3hash(`sub${i}`) + Wd.seed);
    const o = s3House(K, { w: 6.4, d: 5.6, floors: 1 + (rr() < .6), wall: pick2(pal.walls, i * 3 + Wd.seed), roof: pick2(pal.roofs, i + Wd.seed), door: pick2(pal.doors, i), seed: s3hash(`subh${i}`), number: 10 + i * 2 });
    K.box(o.g, '#e9e6de', 3.0, 2.6, 4.8, 4.6, 1.3, 0); K.box(o.g, '#d8d2c6', 2.6, 2.1, .06, 4.6, 1.05, 2.42); for (let k = 0; k < 5; k++) K.box(o.g, '#c9c3b8', 2.6, .03, .07, 4.6, .3 + k * .42, 2.45, { cast: false });
    o.g.position.set(x, 0, z); o.g.rotation.y = ry; sc.add(o.g); s3Bake(K, o.g); s3Reg(Wd, o.g, { core: { cx: x, cz: z, hx: 4.5, hz: 4.5 } });
    const at = (lx, lz) => s3L2W(x, z, ry, lx, lz);
    const [dx, dz] = at(4.6, 6.5); K.box(S, '#c9c3b8', 2.8, .03, 7, dx, .02, dz, { cast: false, ry }); const [mx, mz] = at(-2.4, 8.6); const mb = K.grp(S, mx, 0, mz, ry); K.cyl(mb, '#6b4430', .05, 1.0, 0, .5, 0, 5); K.cham(mb, pick2(pal.awn, i), .3, .3, .5, 0, 1.1, 0);
    for (let k = 0; k < 8; k++) { const [fx, fz] = at(-3.2 + k * .2 - 2.2, 4.2); K.box(S, '#fbf7ef', .08, .8, .05, fx, .4, fz, { ry }); }
    s3Tree(K, sc, ...at(-4.5, 3.5), { kind: 'round' });
    return { x, z, ry, at, door: at(o.door[0], o.door[1] + .6), drive: at(4.6, 5.5) };
  });
  // hoop, sprinkler, robot mower, kid's bike
  const h2 = houses[2], [hx, hz] = h2.at(6.4, 5.2), hp = K.grp(S, hx, 0, hz, h2.ry + Math.PI); K.cyl(hp, '#3a3f4a', .07, 3, 0, 1.5, 0, 6); K.box(hp, '#fbf7ef', 1.1, .7, .05, 0, 3.0, .35); K.mesh(hp, K.G.ring(.8, 10), '#e5545a', .45, .45, 1, 0, 2.75, .6, { rx: -Math.PI / 2 });
  const h4 = houses[4], [sx, sz] = h4.at(-1.5, 6.5), spr = K.grp(sc, sx, .1, sz); K.cyl(spr, '#3a3f4a', .06, .2, 0, 0, 0, 6); for (let k = 0; k < 6; k++) { const d = K.box(spr, '#bfe3f2', .04, .04, 1.5, 0, .15 + k * .02, .4 + k * .2, { cast: false }); d.rotation.x = -.3; } s3SetSpin(K, spr, 'y', 3);
  if (s3SetAmb(Wd) > 0) { const h0 = houses[0], mw = K.grp(sc); K.cham(mw, '#4fae6a', .55, .22, .7, 0, .15, 0); K.box(mw, '#2b2630', .5, .05, .3, 0, .28, -.1); s3SetLive(mw); const pts = [h0.at(-4, 5), h0.at(-1, 5), h0.at(-1, 7.4), h0.at(-4, 7.4)], pl = s3SetPoly(pts.concat([pts[0]])); Wd.anims.push(t => { const s = pl.len * s3SetU(Wd, t, 16), [x, z] = s3SetPolyAt(pl, s), [ax, az] = s3SetPolyAt(pl, s + .3); mw.position.set(x, 0, z); mw.rotation.y = Math.atan2(ax - x, az - z); }); }
  const bk = s3SetVehicle(K, 'bike', { color: pal.awn[0] }); const [bx, bz] = houses[1].at(-1, 6); bk.park = { x: bx, z: bz, yaw: 1 }; bk.update(0); bk.g.rotation.z = 1.4; bk.g.position.y = .3;
  s3Bake(K, S); s3SetBirds(K, 0, 0, 16, 11, 5);
  // a car comes into the court, loops round and leaves; the van sits in a driveway (drivable)
  s3SetTraffic(K, [{ a: [1.6, 70], b: [-1.6, 70], n: 1, min: 1, P: 26, kinds: ['car'] }]).forEach(v => { const c = []; for (let k = 0; k <= 16; k++) { const a = k / 16 * TAU * .9 + .3; c.push([Math.sin(a) * 6.2, Math.cos(a) * 6.2]); } v.legs[0].pl = s3SetPoly([[1.6, 70], [1.6, 8]].concat(c.map(([x, z]) => [x, z])).concat([[-1.6, 8], [-1.6, 70]])); });
  const hv = houses[3]; s3SetPlaceVehicle(K, 'van', ...hv.drive, hv.ry + Math.PI, { name: 'van', aliases: ['minivan'], text: set.van });
  P('cul-de-sac', [0, 4], Math.PI, { aliases: ['culdesac', 'court', 'street', 'road', 'neighborhood', 'neighbourhood', 'suburb', 'everyone', 'outside'], r: 9, view: 0 });
  P('home', houses[2].door, houses[2].ry + Math.PI, { aliases: ['house', 'myhouse', 'door', 'frontdoor'], view: houses[2].ry, r: 4 });
  houses.forEach((h, i) => { if (i !== 2) P(`house ${10 + i * 2}`, h.door, h.ry + Math.PI, { aliases: [`house${i + 1}`, `number${10 + i * 2}`, i === 4 ? 'neighbor' : `h${i}`], view: h.ry, r: 4 }); });
  P('driveway', houses[2].drive, houses[2].ry, { aliases: ['drive', 'garage'], view: houses[2].ry, r: 4 }); P('hoop', [hx, hz], h2.ry, { aliases: ['basketball', 'hoops'], view: h2.ry });
  const lawn = P('lawn', houses[4].at(-1.5, 5.6), h4.ry, { aliases: ['yard', 'grass', 'sprinkler', 'mailbox'], view: h4.ry, r: 4 });
  stand(lawn, houses.slice(0, 6).map(h => { const [x, z] = h.at(1.5, 8.6); return [x, z, h.ry]; }).concat([[3, 9, Math.PI], [-3, 9, Math.PI]]));
  return { home: [0, 6], yaw: Math.PI, lanes: { kind: 'loop', xs: [-1.4, 1.4], zs: [10.2, 10.6] } };
};
S3SET_BUILD.rooftop = (K, set) => {
  const { Wd, P, stand, txt } = s3SetCtx(K, set), pal = K.pal, sc = Wd.scene, S = K.grp(sc), Y = -42;
  K.box(S, '#5a6068', 400, .1, 400, 0, Y, 0, { cast: false }); s3SetSkyline(K, 120, 34, { h: 30, y: Y }); if (Wd.tod.clouds) s3SetClouds(K);
  const r = rng(Wd.seed * 9 + 1);
  for (let i = 0; i < 22; i++) { const a = i / 22 * TAU + r() * .2, d = 24 + r() * 30, w = 8 + r() * 8, h = 36 + r() * 16; s3SetTower(K, sc, Math.sin(a) * d, Math.cos(a) * d, w, w, h, { y: Y, shop: false }); }
  K.box(S, '#a8a6a0', 20, .3, 16, 0, -.15, 0, { cast: false }); K.box(S, '#8a8f96', 20.4, 42, 16.4, 0, -21.3, 0, { cast: false });
  [[0, -8, 20, .2], [0, 8, 20, .2], [-10, 0, .2, 16], [10, 0, .2, 16]].forEach(([x, z, w, d]) => K.box(S, '#c9c3b8', w + .2, 1.1, d + .2, x, .55, z));
  K.mesh(S, K.G.circ(24), '#4a4e56', 7, 7, 1, -4, .02, -2, { rx: -Math.PI / 2, cast: false }); K.mesh(S, K.G.ring(.9, 24), '#f2c14e', 7, 7, 1, -4, .025, -2, { rx: -Math.PI / 2, cast: false });
  K.box(S, '#fbf7ef', .4, .01, 2.2, -4.7, .03, -2, { cast: false }); K.box(S, '#fbf7ef', .4, .01, 2.2, -3.3, .03, -2, { cast: false }); K.box(S, '#fbf7ef', 1.0, .01, .4, -4, .03, -2, { cast: false });
  // helicopter on the pad (rotor turns slowly), water tower, AC units, antenna, string lights, lounge, stair hut
  const hc = K.grp(sc, -4, 0, -2, .6); K.cham(hc, pal.awn[1], 1.8, 1.6, 3.4, 0, 1.2, 0); K.mesh(hc, K.G.box(), s3SetGlass(K, '#bfe0ee', .5), 1.6, .9, 1.2, 0, 1.5, 1.2, { cast: false }); K.box(hc, pal.awn[1], .3, .35, 3.6, 0, 1.4, -3.2); K.box(hc, pal.awn[1], .08, 1.0, .5, 0, 1.8, -4.9); [1, -1].forEach(sd => K.box(hc, '#3a3f4a', .08, .08, 3.4, sd * .85, .15, 0)); K.cyl(hc, '#3a3f4a', .06, .5, 0, 2.2, 0, 6);
  const rot = K.grp(hc, 0, 2.45, 0); K.box(rot, '#2b2630', .25, .05, 7.6, 0, 0, 0); K.box(rot, '#2b2630', 7.6, .05, .25, 0, 0, 0); s3SetSpin(K, rot, 'y', 3); s3Bake(K, hc); s3Reg(Wd, hc, { solid: false });
  const wt = K.grp(sc, 6.5, 0, -5); [[1, 1], [-1, 1], [1, -1], [-1, -1]].forEach(([a, b]) => K.box(wt, '#6b4430', .15, 3, .15, a * .9, 1.5, b * .9)); K.cyl(wt, '#8a6a52', 1.4, 2.6, 0, 4.3, 0, 12); K.cone(wt, '#5a4a3e', 1.5, 1, 0, 6.1, 0, 12); s3Bake(K, wt); s3Reg(Wd, wt);
  [[7.5, 1], [7.5, 3.5]].forEach(([x, z]) => s3SetF(K, S, 'acunit', x, z, 0));
  K.cyl(S, '#9aa3ad', .06, 6, -8.5, 3, 6.5, 5); const bl = K.sph(S, '#ff3a3a', .14, -8.5, 6.1, 6.5, { basic: true, cast: false }); s3SetBlink(K, bl, 1.4, .35);
  for (let i = 0; i < 14; i++) { const b = K.sph(S, '#ffd27a', .07, 1 + i * .45, 2.4 - .25 * Math.sin(i / 13 * Math.PI), 5.6, { basic: true, cast: false }); s3SetBlink(K, b, 2.2, .8, i / 14); }
  [1.5, 3.2, 4.9].forEach(x => s3SetF(K, S, 'lounger', x, 3.6, Math.PI, { place: 'plaza', color: pal.awn[0] }));
  const hut = K.grp(sc, -7.5, 0, 5.5); K.box(hut, '#c9c3b8', 3, 2.8, 2.6, 0, 1.4, 0); K.box(hut, '#6b4430', 1, 2.1, .06, 1.2, 1.05, 1.31); K.sign(hut, txt('sign', 'ROOF', 8), 1, .3, -.6, 2.3, 1.32, { bg: '#c9c3b8', size: .7 }); s3Bake(K, hut); s3Reg(Wd, hut);
  s3Bake(K, S); s3SetBirds(K, 0, 0, 16, 6, 6, { color: '#9aa0ae', wing: '#7b8090' });
  const pln = s3SetPlane(K, sc, 1.2); s3SetPass(K, pln, [-200, 40, -80], [200, 48, -40], 26, { run: .5, ph: .3 });
  Wd.groundY = () => 0;
  P('ledge', [0, -6.6], 0, { aliases: ['edge', 'view', 'skyline', 'city', 'railing', 'parapet'], view: Math.PI, r: 4 });
  P('helipad', [-4, .8], Math.PI, { aliases: ['helicopter', 'chopper', 'heli', 'pad'], view: .2, r: 4.5 });
  P('water tower', [6.5, -2.4], Math.PI, { aliases: ['tower', 'tank'], view: .2 });
  const lg = P('lounge', [3.2, 2.2], 0, { aliases: ['chairs', 'loungers', 'party', 'lights', 'everyone', 'roof', 'rooftop'], view: Math.PI - .3, r: 4 });
  stand(lg, [[1, 1.2, -.5], [2.2, .6, -.2], [-1, 5, 2], [4, -4, 0], [-1.5, -5.8, 0], [1.5, -5.9, 0], [8, -1, -1.4], [-6, 3, 2]]);
  P('door', [-6.3, 7.2], Math.PI, { aliases: ['stairs', 'exit', 'entrance', 'hut'], view: 0 });
  return { home: [1.5, 0], yaw: Math.PI, lanes: { kind: 'loop', xs: [-2, 5], zs: [5.8, 6.4] } };
};
S3SET_BUILD.parking = (K, set) => {
  const { Wd, P, stand, txt } = s3SetCtx(K, set), pal = K.pal, sc = Wd.scene, S = s3SetOutdoor(K, set, {});
  K.box(S, '#55595f', 60, .02, 44, 0, .01, 0, { cast: false });
  const rows = [-10, -2, 6]; rows.forEach(z => { for (let x = -24; x <= 24; x += 3) { K.box(S, '#f4f2ee', .1, .01, 5, x, .025, z, { cast: false }); } K.box(S, '#f4f2ee', 48, .01, .1, 0, .025, z, { cast: false }); });
  for (let x = -20; x <= 20; x += 8) K.box(S, '#f2c14e', .3, .01, 2, x, .026, 10.5, { cast: false });
  // store front (big box, spec sign), cart corral, light poles, booth + barrier arm
  const st = K.grp(sc, 0, 0, -21); K.box(st, '#d8d2c6', 44, 8, 8, 0, 4, 0); K.box(st, pal.awn[1], 44.4, 1, 8.4, 0, 8.2, 0); K.box(st, Wd.lit > .3 ? Wd.winLit : '#7f9fb6', 10, 3, .06, 0, 1.5, 4.02, { basic: Wd.lit > .3, cast: false });
  K.box(st, pal.awn[1], 16, 2, .1, 0, 6, 4.05); K.sign(st, txt('sign', 'MEGA MART', 18), 15, 1.7, 0, 6, 4.12, { bg: pal.awn[1], fg: '#ffffff', size: .6 }); s3Bake(K, st); s3Reg(Wd, st);
  const cc = K.grp(S, 8, 0, 1.6); K.box(cc, '#9aa3ad', 3, 1, .05, 0, .5, -.6); K.box(cc, '#9aa3ad', 3, 1, .05, 0, .5, .6); for (let i = 0; i < 4; i++) { K.box(cc, '#c9ccd2', .6, .45, .9, -1 + i * .4, .6, 0); }
  [[-16, 2], [0, 2], [16, 2], [-16, -14], [16, -14]].forEach(([x, z]) => { s3SetF(K, sc, 'streetlamp', x, z, 0); });
  const bo = K.grp(sc, 26, 0, 14); K.box(bo, '#e9e6de', 1.6, 2.4, 1.6, 0, 1.2, 0); K.box(bo, '#9fd0e6', 1.5, .8, 1.62, 0, 1.6, 0, { cast: false }); K.box(bo, '#e5545a', 1.7, .2, 1.7, 0, 2.5, 0); s3Bake(K, bo); s3Reg(Wd, bo);
  const arm = K.grp(sc, 25, 1, 12.6); K.box(arm, '#e5545a', 6, .12, .12, -3, 0, 0); for (let i = 0; i < 3; i++) K.box(arm, '#fbf7ef', .5, .13, .13, -1 - i * 2, 0, 0, { cast: false }); s3SetLive(arm); K.box(sc, '#3a3f4a', .3, 1, .3, 25, .5, 12.6);
  Wd.anims.push(t => { const u = s3SetU(Wd, t, 10), up = s3SetAmb(Wd) > 0 ? sst((u - .1) / .1) * (1 - sst((u - .5) / .1)) : 0; arm.rotation.z = -up * 1.35; });
  s3Bake(K, S);
  const r = rng(Wd.seed * 41 + 3), cols = pal.awn.concat(pal.cloth.slice(0, 5), ['#e8e6df', '#2b2630', '#9aa3ad']);
  rows.forEach((z, j) => { for (let x = -22.5; x <= 22.5; x += 3) [1, -1].forEach(sd => { if (r() < .45 || (j === 1 && x === 1.5 && sd < 0)) return; s3Car(K, sc, x, z + sd * 2.6, sd > 0 ? Math.PI : 0, pick2(cols, r() * 99 | 0)); }); });
  s3SetTraffic(K, [{ a: [-34, 9.5], b: [34, 9.5], n: 2, P: 16, kinds: ['car', 'van'] }, { a: [34, 2.4], b: [-34, 2.4], n: 1, P: 20, kinds: ['car'] }]);
  s3SetBirds(K, 0, -6, 14, 10, 4, { color: '#9aa0ae', wing: '#7b8090' });
  s3SetPlaceVehicle(K, set.car || 'car', 1.5, -4.6, 0, { name: 'car', color: set.carColor, aliases: ['mycar', 'parkingspot', 'spot'] });
  P('parking spot', [3.2, -1], 0, { aliases: ['lot', 'parking', 'parkinglot', 'carpark', 'everyone', 'outside'], view: Math.PI - .3, r: 7 });
  const ent = P('store', [0, -15.2], Math.PI, { aliases: ['entrance', 'shop', 'megamart', 'doors', 'mall'], view: 0, r: 5 });
  stand(ent, [[1.6, -15, Math.PI], [-1.4, -14.8, Math.PI], [3, -13.8, Math.PI], [-6, -15.6, 0], [6, -15.4, 0], [8.8, 2.6, Math.PI], [-12, 1.5, 1], [12, -5.6, -1.4]]);
  P('barrier', [23.6, 15], Math.PI / 2, { aliases: ['booth', 'gate', 'exit', 'ticket', 'arm'], view: .5 });
  P('cart corral', [8, 5.7], Math.PI, { aliases: ['carts', 'trolleys', 'cart'], view: 0 });
  return { home: [3, 2.4], yaw: Math.PI, lanes: { kind: 'loop', xs: [-8, 8], zs: [1.6, 2.0] } };
};
S3SET_BUILD.beach = (K, set) => {
  const { Wd, P, stand, txt } = s3SetCtx(K, set), pal = K.pal, sc = Wd.scene, S = s3SetOutdoor(K, set, { ground: '#2f7fa0', groundY: -1.2 });
  K.box(S, '#ecd9a8', 400, 1.2, 210, 0, -.6, 95, { cast: false });
  K.box(S, '#e2cc94', 200, .02, 6, 0, .01, -7, { cast: false });
  s3SetWater(K, sc, 240, 100, 0, -.12, -60, { color: '#3aa6c8', amp: .08, nx: 30, nz: 12, P: 4 });
  const foam = K.box(sc, '#f4f8f8', 200, .03, 1.2, 0, .03, -9.6, { cast: false }); s3SetLive(foam); Wd.anims.push(t => { const u = s3SetSin(Wd, t, 5); foam.position.z = -9.6 + .9 * u * s3SetAmb(Wd); foam.scale.z = 1 + .4 * u; });
  [[-9, -2], [-4, 1], [4, -1], [9, 2]].forEach(([x, z], i) => { s3SetF(K, S, 'umbrella', x, z, 0, { color: pick2(pal.awn, i) }); s3SetF(K, S, 'lounger', x + .8, z + .6, Math.PI + .2, { place: 'plaza', color: pick2(['#fbf7ef', pal.awn[2]], i) }); K.box(S, pick2(pal.awn.concat(['#fbf7ef']), i + 2), 1, .02, 2, x - .9, .03, z + .6, { cast: false }); });
  [[-14, 4], [-11, 7], [13, 5], [16, 8], [-2, 9]].forEach(([x, z], i) => s3SetF(K, S, 'palm', x, z, i, { h: 5 + (i % 3) }));
  const lt = K.grp(sc, 0, 0, -3); [[1, 1], [-1, 1], [1, -1], [-1, -1]].forEach(([a, b]) => K.box(lt, '#fbf7ef', .12, 2.4, .12, a * .7, 1.2, b * .7)); K.box(lt, '#e5545a', 1.8, 1.2, 1.8, 0, 3.0, 0); K.mesh(lt, K.G.pyr(), '#fbf7ef', 2.3, .8, 2.3, 0, 3.6, 0); K.box(lt, '#fbf7ef', .6, .05, 2.2, 0, 1.2, 1.6).rotation.x = .9; K.sign(lt, 'LIFEGUARD', 1.6, .3, 0, 3.0, .91, { bg: '#e5545a', fg: '#ffffff', size: .6 }); s3Bake(K, lt); s3Reg(Wd, lt, { solid: false });
  const vn = K.grp(S, -10, 0, -6); [1, -1].forEach(sd => K.cyl(vn, '#fbf7ef', .05, 2.5, sd * 4, 1.25, 0, 5)); K.box(vn, '#2b2630', 8, .8, .02, 0, 2.0, 0, { cast: false }); K.box(vn, '#fbf7ef', 8, .06, .03, 0, 2.42, 0);
  if (s3SetAmb(Wd) > 0) { const ball = K.ico(sc, '#f2d04a', .13, 0, 0, 0); s3SetLive(ball); Wd.anims.push(t => { const u = s3SetU(Wd, t, 2.4), s = u < .5 ? u * 2 : 2 - u * 2, k = frac(u * 2); ball.position.set(-10 + .6 * Math.sin(TAU * u), 2.2 + 2.4 * Math.sin(Math.PI * k), -6 + lerp(-3, 3, s)); }); }
  const sh = K.grp(sc, 12, 0, -1); K.box(sh, '#a8754f', 4, 2.4, 2.6, 0, 1.2, 0); K.box(sh, '#6b4430', 4.2, 1, .6, 0, 1.05, 1.5); K.mesh(sh, K.G.prism(), '#d9b26a', 4.8, 1.2, 3.4, 0, 2.4, 0); K.sign(sh, txt('sign', 'TIKI BAR', 12), 2.6, .5, 0, 2.05, 1.32, { bg: '#f2c14e', fg: '#6b4430', size: .65 }); s3Bake(K, sh); s3Reg(Wd, sh);
  for (let i = 0; i < 3; i++) { const b = K.box(S, pick2(pal.awn, i + 1), .5, 2.2, .1, -16 + i * .6, 1.1, -1); b.rotation.z = .1; }
  s3Bake(K, S);
  const boat = K.grp(sc); K.cham(boat, '#fbf7ef', 2, 1, 5, 0, .3, 0); K.box(boat, pal.awn[1], 1.6, 1, 1.6, 0, 1.1, -.5); s3SetPass(K, boat, [-90, .1, -30], [90, .1, -34], 24, { run: .7 });
  const js = K.grp(sc); K.cham(js, pal.awn[0], .8, .5, 2, 0, .25, 0); K.box(js, '#2b2630', .3, .4, .3, 0, .7, .2); s3SetPass(K, js, [70, .05, -16], [-70, .05, -18], 14, { run: .45, ph: .4 });
  s3SetBirds(K, 0, -8, 16, 8, 7);
  P('shore', [0, -7.4], 0, { aliases: ['water', 'sea', 'ocean', 'waves', 'surf', 'swim'], view: Math.PI - .2, r: 6 });
  P('umbrella', [-3.2, 2.6], Math.PI, { aliases: ['towel', 'lounger', 'sunbathe', 'chill', 'relax'], view: .2 });
  P('lifeguard tower', [0, -1], Math.PI, { aliases: ['lifeguard', 'tower'], view: .2 });
  const bar = P('beach bar', [12, 1.6], Math.PI, { aliases: ['bar', 'tiki', 'shack', 'drinks', 'smoothie'], view: .2, spots: { keeper: { p: [12, -.4], face: 0 }, front: { p: [12, 1.6], face: Math.PI } } });
  stand(bar, [[13.2, 2.2, Math.PI - .4], [10.8, 2.3, Math.PI + .4], [-7, -6.8, 0], [-13, -6.4, 0], [6, -8, 0], [2, 4.6, Math.PI], [-6, 5, Math.PI], [7, 5.5, Math.PI]]);
  P('volleyball', [-10, -3], Math.PI, { aliases: ['net', 'game'], view: .3, r: 5 });
  P('beach', [0, 3], Math.PI, { aliases: ['sand', 'everyone', 'outside'], r: 8 });
  return { home: [0, 3.5], yaw: Math.PI, lanes: { kind: 'loop', xs: [-6, 6], zs: [5.6, 6.2] } };
};
S3SET_BUILD.campus = (K, set) => {
  const { Wd, P, stand } = s3SetCtx(K, set), pal = K.pal, sc = Wd.scene, S = s3SetOutdoor(K, set, {});
  const stone = '#ddd2bc';
  [[0, -5.3, 22, 1.8], [0, 5.3, 22, 1.8], [-11, 0, 1.8, 12.4], [11, 0, 1.8, 12.4], [0, 0, 1.8, 30], [0, -13, 1.8, 6]].forEach(([x, z, w, d]) => K.box(S, stone, w, .04, d, x, .02, z, { cast: false }));
  K.mesh(S, K.G.circ(20), stone, 7, 7, 1, 0, .03, 0, { rx: -Math.PI / 2, cast: false });
  const names = s3SetLines(set.halls, ['OLD MAIN', 'SCIENCE HALL', 'COMMERCE HALL'], 3, 20);
  const halls = [s3SetHall2(K, sc, 0, -21, 0, { name: names[0], clock: true, w: 20 }), s3SetHall2(K, sc, -21, 0, Math.PI / 2, { name: names[1] || 'HALL', w: 18 }), s3SetHall2(K, sc, 21, 0, -Math.PI / 2, { name: names[2] || 'HALL', w: 18 })];
  // statue: an abstract figure on a plinth (no likeness), plaque text from the spec
  const sg = K.grp(sc, 0, 0, 0); K.box(sg, stone, 1.6, 1.4, 1.6, 0, .7, 0); K.box(sg, s3dark(stone, .1), 2, .2, 2, 0, .1, 0); K.sign(sg, s3SetTxt(set.plaque, 'THE FOUNDER', 18), 1.3, .3, 0, .85, .81, { bg: stone, fg: '#2b2630', size: .6 });
  const br = '#7a6a4a'; K.mesh(sg, K.G.taper(.5), br, .8, 1.4, .6, 0, 2.1, 0); K.cham(sg, br, .4, .45, .4, 0, 3.05, 0); K.box(sg, br, .18, .8, .18, .45, 2.6, .1).rotation.z = -.9; K.box(sg, br, .5, .35, .06, .9, 3.0, .15);
  s3Bake(K, sg); s3Reg(Wd, sg);
  [[-6, -6.6, 0], [6, -6.6, 0], [-6, 6.6, Math.PI], [6, 6.6, Math.PI], [-12.6, -3, Math.PI / 2], [12.6, 3, -Math.PI / 2]].forEach(([x, z, ry]) => s3Bench(K, sc, x, z, ry, { place: 'plaza' }));
  [[-7, -9], [7, -9], [-7, 9], [7, 9], [-14, -8], [14, -8], [-14, 8], [14, 8], [-4, 13], [4, 13]].forEach(([x, z]) => { const tr = s3Tree(K, sc, x, z, { kind: 'round' }); s3SetSway(K, tr, .025, 3.4); });
  [[-3, -6.4], [3, 6.4], [-10, 4], [10, -4]].forEach(([x, z], i) => s3SetF(K, sc, 'streetlamp', x, z, i % 2 ? Math.PI : 0));
  s3Bake(K, S); s3SetBirds(K, 0, -4, 15, 13, 6); s3SetFall(K, 0, 0, 22, 16, { P: 8, h: 7 });
  P('quad', [0, 3.6], Math.PI, { aliases: ['campus', 'lawn', 'green', 'university', 'college', 'school', 'everyone', 'outside'], r: 9, view: 0 });
  P('statue', [0, 2.2], Math.PI, { aliases: ['founder', 'plinth', 'monument'], view: 0, r: 2.6 });
  [[names[0], halls[0]], [names[1], halls[1]], [names[2], halls[2]]].forEach(([n, h], i) => n && P(n.toLowerCase(), h.door, [Math.PI, Math.PI / 2, -Math.PI / 2][i], { aliases: i ? ['hall' + (i + 1)] : ['oldmain', 'hall', 'steps', 'clock', 'building', 'class'], view: [0, Math.PI / 2, -Math.PI / 2][i], r: 6 }));
  const bn = P('bench', [-6, -5.6], 0, { aliases: ['benches', 'sit'], view: Math.PI - .3 });
  stand(bn, [[-2.4, 5.6, 1.4], [-1.3, 5.4, -1.6], [8.6, -5.6, 2.6], [-9.4, 5, 1], [11.4, 4.4, -1.6], [-11.6, -6, 1.6], [3, -12, 0], [-3, -13.5, .4]]);
  return { home: [0, 5.6], yaw: Math.PI, lanes: { kind: 'loop', xs: [-9.8, 9.8], zs: [5.1, 5.5] } };
};
// kinds s3SetF knows (props in the spec reach them through s3Furn)
const S3SET_KIT_KINDS = new Set(['odesk', 'ochair', 'cabinet', 'whiteboard', 'pingpong', 'snackwall', 'standdesk', 'beanbag', 'squatrack', 'gbench', 'treadmill', 'dbrack', 'punchbag', 'armchair', 'boommic', 'panel', 'onair', 'cafetable', 'stool', 'espresso', 'pastry',
  'nightstand', 'alarm', 'lectern', 'bookshelf', 'readtable', 'booth', 'boardtable', 'teller', 'stanchion', 'vault', 'atm', 'column', 'gateseats', 'recliner', 'lounger', 'umbrella', 'palm', 'cartfood', 'trafficlight', 'streetlamp', 'acunit', 'stall',
  'djbooth', 'decks', 'turntables', 'printer', 'copier', 'blower', 'cannon', 'snowmachine', 'moneygun', 'confetticannon', 'leafblower', 'pile', 'heap', 'snowpile', 'cashpile', 'paperpile', 'foampile', 'banner'].concat(Object.keys(S3SET_VEH_KINDS)));
// spray of particles from a nozzle (snow, confetti, cash, leaves, foam): instanced, loop-snapped; on when rec.windows is empty or t is inside one
function s3SetSpray(K, rec, o, dir, kind) {
  const Wd = K.Wd, T3 = K.T3; if (kind === 'air' || kind === 'none') return;
  const n = 48, cols = { snow: ['#ffffff'], foam: ['#f4f8fb'], cash: ['#5fae5a', '#7cc46a'], leaves: ['#d9823a', '#e0b23a', '#b8502f'], paper: ['#fbfbf7'] }[kind] || ['#e5545a', '#f2c14e', '#3c8db3', '#4fd18b', '#b48ead'];
  const m = new T3.InstancedMesh(s3Geos(T3).box(), new T3.MeshLambertMaterial({ color: '#ffffff' }), n); m.frustumCulled = false; Wd.scene.add(m);
  for (let i = 0; i < n; i++) m.setColorAt(i, new T3.Color(cols[i % cols.length])); m.instanceColor.needsUpdate = true;
  const mx = new T3.Matrix4(), q = new T3.Quaternion(), e = new T3.Euler(), sc = new T3.Vector3(), ps = new T3.Vector3(), r = rng(s3hash(kind) + Wd.seed), jit = [];
  for (let i = 0; i < n; i++) jit.push([r() - .5, r() - .5, r() - .5, r()]);
  const sz = kind === 'cash' ? [.16, .01, .08] : kind === 'foam' ? [.22, .22, .22] : kind === 'snow' ? [.07, .07, .07] : [.09, .01, .06], v0 = kind === 'foam' ? 4 : 7.5, grav = kind === 'snow' || kind === 'confetti' || kind === 'cash' ? 3 : 9.8;
  Wd.anims.push(Object.assign(t => {
    const on = !rec.windows.length ? s3SetAmb(Wd) > 0 : rec.windows.some(([a, b]) => t >= a && t <= b);
    m.visible = on; if (!on) return;
    for (let i = 0; i < n; i++) {
      const j = jit[i], u = s3SetU(Wd, t, 1.8, i / n), T = u * 1.8;
      ps.set(o.x + (dir.x + j[0] * .35) * v0 * T, o.y + (dir.y + j[1] * .2) * v0 * T - .5 * grav * T * T, o.z + (dir.z + j[2] * .35) * v0 * T);
      if (ps.y < .02) ps.y = .02;
      e.set(T * 6 + j[3] * 6, T * 4, T * 5); q.setFromEuler(e); sc.set(...sz).multiplyScalar(kind === 'foam' ? (.6 + u) : 1); mx.compose(ps, q, sc); m.setMatrixAt(i, mx);
    }
    m.instanceMatrix.needsUpdate = true;
  }, { keep: 1 }));
  return m;
}
// S-DIRECT: turn a blower on for [t0, t1] (chain seconds); several windows allowed
function s3SetBlowerSet(Wd, rec, t0, t1) { if (rec && Number.isFinite(+t0) && Number.isFinite(+t1)) rec.windows.push([+t0, +t1]); return rec; }
// piles that can grow: snow, foam, paper, cash, leaves. s3SetPile → record { g, kind, k (0..1) }; s3SetPileGrow(Wd, pile, t0, dur, to, from)
function s3SetPile(K, p, kind, x, z, o = {}) {
  const Wd = K.Wd, k0 = s3n(kind), g = K.grp(p, x, o.y || 0, z), inner = K.grp(g), r = rng(s3hash(k0 + x + z) + Wd.seed), R = s3num(o.r ?? o.size, 1.2);
  if (k0 === 'cash' || k0 === 'money') { for (let i = 0; i < 26; i++) { const a = r() * TAU, d = r() * R * .8, h = (1 - d / R) * R * .7; const b = K.box(inner, i % 3 ? '#5fae5a' : '#7cc46a', .32, .08, .16, Math.sin(a) * d, h * r() + .04, Math.cos(a) * d); b.rotation.y = r() * 3; } }
  else if (k0 === 'paper') { for (let i = 0; i < 24; i++) { const a = r() * TAU, d = r() * R * .8; const b = K.box(inner, '#fbfbf7', .42, .02, .3, Math.sin(a) * d, (1 - d / R) * R * .6 * r() + .02, Math.cos(a) * d); b.rotation.set(r() * .3, r() * 3, r() * .3); } }
  else { const col = k0 === 'foam' ? '#f4f8fb' : k0 === 'leaves' ? '#d9823a' : '#ffffff', c2 = k0 === 'leaves' ? '#e0b23a' : s3mix(col, '#c9d8e2', .3); K.ico(inner, col, R, 0, 0, 0, { sy: .55 }); for (let i = 0; i < 6; i++) { const a = i / 6 * TAU + r(); K.ico(inner, i % 2 ? col : c2, R * (.35 + r() * .25), Math.sin(a) * R * .7, R * .12, Math.cos(a) * R * .7, { sy: .6 }); } K.ico(inner, col, R * .5, 0, R * .4, 0, { sy: .8 }); }
  s3Bake(K, inner);
  const pile = { kind: 'pile', pile: k0, g, inner, k: s3num(o.grow, 1), legs: [] };
  pile.set = k => { pile.k = clamp(k); inner.scale.set(.15 + .85 * pile.k, Math.max(.001, pile.k), .15 + .85 * pile.k); inner.visible = pile.k > .002; };
  pile.set(pile.k); s3SetLive(g);
  Wd.anims.push(Object.assign(t => { if (!pile.legs.length) return; let k = pile.legs[0].from; for (const L of pile.legs) { if (t < L.t0) break; k = lerp(L.from, L.to, sst((t - L.t0) / L.dur)); } pile.set(k); }, { keep: 1 }));
  (Wd.piles = Wd.piles || []).push(pile);
  return pile;
}
function s3SetPileGrow(Wd, pile, t0, dur = 2, to = 1, from) { if (!pile) return; pile.legs.push({ t0: +t0 || 0, dur: Math.max(.05, +dur || 2), to: clamp(+to), from: from == null ? (pile.legs.length ? pile.legs[pile.legs.length - 1].to : 0) : clamp(+from) }); pile.legs.sort((a, b) => a.t0 - b.t0); return pile; }

// ---------- dispatch (called from s3SetTown / s3SetRoom, which s3World in 46d calls) ----------
function s3SetAmbOf(Wd, set) { const v0 = Wd.chain && Wd.chain.scenes && Wd.chain.scenes[0].spec.visual || {}; return clamp(s3num(set.ambient ?? v0.ambient, .85), 0, 1); }
// ambient 0: everything this kit animates is held at its t = 0 pose (director-driven things: vehicles, piles, blowers still run)
function s3SetFreeze(Wd, n0) { if (s3SetAmb(Wd) > 0) return; for (let i = n0; i < Wd.anims.length; i++) { const f = Wd.anims[i]; if (!f.keep && !f.frozen) { const g = () => f(0); g.frozen = 1; Wd.anims[i] = g; } } }
// retro looks (46e) pick a surface texture from the material's colour; inside these kits only ground colours keep one
// (road → asphalt, grass, walk → paving, leaf, wood), everything else is flat unless it asks with o.tex (no brick sofas)
function s3SetTexWrap(K) {
  const p = K.pal, map = new Map(), add = (c, k) => asArr(c).forEach(x => { if (typeof x === 'string' && !map.has(x.toLowerCase())) map.set(x.toLowerCase(), k); });
  add(p.road, 'asphalt'); add(p.grass, 'grass'); add([p.walk, p.curb, p.stone], 'paving'); add(p.leaf, 'leaf'); add([p.wood, p.trunk], 'wood');
  const keep = {}, spec = { box: [1, 8], cham: [1, 8], cyl: [1, 8], cone: [1, 8], ico: [1, 6], sph: [1, 6], mesh: [2, 9] };
  Object.entries(spec).forEach(([k, [ci, oi]]) => { const f = keep[k] = K[k]; K[k] = (...a) => { const c = a[ci]; if (typeof c === 'string' && !(a[oi] && a[oi].tex)) a[oi] = { ...(a[oi] || {}), tex: map.get(c.toLowerCase()) || 'none' }; return f(...a); }; });
  return () => Object.assign(K, keep);
}
function s3SetBuildSet(K, set, sk) {
  const Wd = K.Wd; Wd.amb = s3SetAmbOf(Wd, set); Wd.setKind = sk; const n0 = Wd.anims.length;
  const unwrap = s3SetTexWrap(K); let out;
  try { out = S3SET_BUILD[sk](K, set) || {}; } finally { unwrap(); }
  Wd.lanes = out.lanes ? { y: 0, ...out.lanes } : { kind: 'loop', xs: [-2, 2], zs: [1.2, 1.5], y: 0 };
  // s3World assigns home/homeYaw after the town/room builder returns; keep this set's values (until 46d asks S3SET_BUILD directly)
  const home = (out.home || [0, 2]).slice(), yaw = out.yaw ?? Math.PI;
  Object.defineProperty(Wd, 'home', { get: () => home, set: () => { }, configurable: true, enumerable: true });
  Object.defineProperty(Wd, 'homeYaw', { get: () => yaw, set: () => { }, configurable: true, enumerable: true });
  { const uw = s3SetTexWrap(K); try { s3SetSpecVehicles(K, set); } finally { uw(); } } s3SetFreeze(Wd, n0); s3SetLightDrift(Wd); s3SetAutoSpots(Wd);
}
// make sure the crowd planner has enough standing spots inside the set (it falls back to town-plaza coordinates otherwise)
function s3SetAutoSpots(Wd) {
  const have = Wd.placeList.reduce((n, p) => n + (p.kind === 'shop' ? (p.spots.queue || []).length : 0), 0); if (have >= 18) return;
  const R = Wd.room, inside = (x, z) => !R || (Math.abs(x) < R.w / 2 - .5 && Math.abs(z) < R.d / 2 - .5);
  const free = (x, z) => inside(x, z) && !Wd.solids.some(b => x > b.min.x - .3 && x < b.max.x + .3 && z > b.min.z - .3 && z < b.max.z + .3) && !Wd.seats.some(st => Math.hypot(st.p[0] - x, st.p[1] - z) < .6);
  const out = [];
  Wd.placeList.forEach(p => { if (p.kind === 'vehicle') return; for (let k = 0; k < 6; k++) { const a = k / 6 * TAU + .3, d = 1.2 + (k % 2) * .6, x = p.p[0] + Math.sin(a) * d, z = p.p[1] + Math.cos(a) * d; if (free(x, z) && !out.some(q => Math.hypot(q[0] - x, q[1] - z) < .9)) out.push([x, z, a + Math.PI]); } });
  const host = Wd.placeList.find(p => p.kind === 'shop') || Wd.placeList.find(p => p.kind !== 'vehicle'); if (!host) return;
  host.kind = 'shop'; host.spots.queue = (host.spots.queue || []).concat(out.slice(0, 18 - have).map(([x, z, f]) => ({ p: [x, z], face: f })));
}
// set.vehicles: [{kind, name, at, color, text}] — parked drivable vehicles (each becomes a place)
function s3SetSpecVehicles(K, set) {
  const Wd = K.Wd;
  asArr(set.vehicles).slice(0, 4).forEach((v, i) => {
    if (typeof v === 'string') v = { kind: v }; if (!v || typeof v !== 'object') return;
    const kind = S3SET_VEH_KINDS[s3n(v.kind || v.type || 'car')] || 'car';
    let p = null, yaw = s3num(v.rot ?? v.yaw, null); if (yaw != null) yaw *= D2R;
    if (Array.isArray(v.at) && v.at.length >= 2) p = [s3num(v.at[0], 0), s3num(v.at[1], 0)];
    else if (v.at != null) { const k = s3n(v.at), pl = Wd.places[k] || Wd.placeList.find(q => q.aliases.includes(k) || s3n(q.name).includes(k)); if (pl) { p = s3L2W(pl.p[0], pl.p[1], pl.face, 2.2, 1.5); if (yaw == null) yaw = pl.face + Math.PI / 2; } }
    if (!p) { const h = Wd.home || [0, 0]; p = [h[0] + 3 + i * 3, h[1] + 1.5]; }
    s3SetPlaceVehicle(K, kind, p[0], p[1], yaw ?? Math.PI / 2, { name: s3SetTxt(v.name, kind, 20), color: v.color, text: v.text });
  });
}
// town: second street with market stalls and a playground, more traffic, signals, birds, leaves, a train and a plane
function s3SetTownExtras(K, set) {
  const Wd = K.Wd, pal = K.pal, sc = Wd.scene, Z = -36, X = 60, st = K.grp(sc);
  K.box(st, pal.road, 2 * X + 20, .02, 6, 0, .012, Z, { cast: false }); for (let x = -X; x <= X; x += 3.2) K.box(st, pal.mark, 1.5, .01, .14, x, .026, Z, { cast: false });
  [1, -1].forEach(sd => { K.box(st, pal.walk, 2 * X + 20, .08, 2.3, 0, .04, Z + sd * 4.15, { cast: false }); K.box(st, pal.curb, 2 * X + 20, .11, .16, 0, .055, Z + sd * 3.06, { cast: false }); });
  K.box(st, pal.road, 6, .015, 30, 40, .011, -18, { cast: false });
  // playground (south of the second street)
  K.box(st, '#e2cc94', 16, .04, 9, 0, .02, Z - 10, { cast: false });
  const sw = K.grp(st, -4, 0, Z - 10); [[-1.6, 1], [1.6, 1], [-1.6, -1], [1.6, -1]].forEach(([a, b]) => { const l = K.box(sw, pal.awn[1], .1, 2.8, .1, a, 1.3, b * .5); l.rotation.x = -b * .18; }); K.box(sw, pal.awn[1], 3.4, .12, .12, 0, 2.6, 0);
  [-.7, .7].forEach((sx, i) => { const sg = K.grp(sw, sx, 2.6, 0); K.box(sg, '#3a3f4a', .02, 2, .02, -.25, -1, 0); K.box(sg, '#3a3f4a', .02, 2, .02, .25, -1, 0); K.box(sg, pal.awn[0], .6, .06, .3, 0, -2, 0); s3SetLive(sg); Wd.anims.push(t => { sg.rotation.x = .5 * s3SetAmb(Wd) * s3SetSin(Wd, t, 2.6, i * .5); }); });
  const sl = K.grp(st, 3, 0, Z - 10); K.box(sl, pal.awn[2], 1, 2, 1, 0, 1, -1.4); const ch = K.box(sl, pal.awn[0], .9, .08, 3.2, 0, 1.0, .2); ch.rotation.x = .62; for (let i = 0; i < 5; i++) K.box(sl, '#5a5f68', .9, .06, .2, 0, .3 + i * .4, -2.0);
  const mg = K.grp(sc, 0, .1, Z - 13); K.cyl(mg, '#e5545a', 1.5, .12, 0, .2, 0, 12); K.cyl(mg, '#3a3f4a', .06, 1, 0, .7, 0, 6); for (let i = 0; i < 4; i++) { const b = K.box(mg, '#f2c14e', .05, .05, 2.6, 0, .9, 0); b.rotation.y = i * Math.PI / 4; } s3SetSpin(K, mg, 'y', 8);
  s3SetBench(); function s3SetBench() { s3Bench(K, sc, -7, Z - 6.5, 0, { place: 'plaza' }); s3Bench(K, sc, 7, Z - 6.5, 0, { place: 'plaza' }); }
  // market stalls on the north side of the second street, facing it
  const names = s3SetLines(set.stalls, ['FRUIT', 'FLOWERS', 'BREAD', 'CHEESE'], 4, 14);
  names.forEach((nm, i) => { const x = -13 + i * 8.6, z = Z + 6.2; s3SetF(K, st, 'stall', x, z, Math.PI, { text: nm, color: pal.awn[i % pal.awn.length], si: i });
    const pl = s3Place(Wd, nm.toLowerCase() + ' stall', { kind: 'shop', p: [x, z - 1.9], face: 0, view: Math.PI, r: 3.5, aliases: i ? ['stall' + (i + 1)] : ['market', 'stall', 'stalls', 'marketstall'], spots: { keeper: { p: [x, z + .3], face: Math.PI }, front: { p: [x, z - 1.6], face: 0 }, queue: [{ p: [x + 1.2, z - 2.1], face: .4 }] } }); });
  for (let x = -48; x <= 48; x += 9.5) { if (Math.abs(x) < 12) continue; const rr = rng(s3hash(`st2${x}`)); const o = s3House(K, { w: 5.4, d: 5, floors: 1 + (rr() < .5), wall: pick2(pal.walls, x + 7), roof: pick2(pal.roofs, x + 3), door: pick2(pal.doors, x), seed: s3hash(`h2${x}`), variant: rr() < .3 ? 'porch' : null }); o.g.position.set(x, 0, Z - 9); sc.add(o.g); s3Bake(K, o.g); s3Reg(Wd, o.g, { core: { cx: x, cz: Z - 9, hx: 2.7, hz: 2.5 } }); }
  s3Bake(K, st);
  const prevG = Wd.groundY; Wd.groundY = (x, z) => { const az = Math.abs(z - Z); if (Math.abs(x) < X + 10 && az > 3.06 && az < 5.3) return .08; return prevG(x, z); };
  s3Place(Wd, 'market', { kind: 'market', p: [0, Z + 3.6], face: 0, view: Math.PI, r: 9, aliases: ['secondstreet', 'backstreet', 'stalls', 'farmersmarket'] });
  s3Place(Wd, 'playground', { kind: 'playground', p: [0, Z - 6], face: Math.PI, view: 0, r: 7, aliases: ['swings', 'swing', 'slide', 'kids', 'park'] });
  // ambient: more traffic both ways, bikes, signals, birds, leaves, a train and a plane
  s3SetTraffic(K, [{ a: [70, 1.45], b: [-70, 1.45], n: 3, P: 19, kinds: ['car', 'bus', 'van'] }, { a: [-70, -2.55], b: [70, -2.55], n: 1, P: 12, kinds: ['bike'] }, { a: [-70, Z - 1.45], b: [70, Z - 1.45], n: 2, P: 15, kinds: ['car', 'van'] }, { a: [70, Z + 1.45], b: [-70, Z + 1.45], n: 1, P: 13, kinds: ['scooter'] }]);
  [[24.5, 3.4, Math.PI], [29.5, -3.4, 0], [-24.5, -3.4, 0], [-29.5, 3.4, Math.PI]].forEach(([x, z, ry], i) => s3SetF(K, sc, 'trafficlight', x, z, ry, { ph: i % 2 ? .5 : 0 }));
  s3SetBirds(K, 0, -9, 13, 9, 6);
  if (Wd.pal !== S3_WORLDS.snow) s3SetFall(K, 0, -10, 14, 18, { P: 8, h: 5 });
  const tr = K.grp(sc, 0, 0, 62); K.box(tr, s3dark(pal.grass, .15), 260, 1.2, 6, 0, .6, 0, { cast: false }); K.box(tr, '#5a5f68', 260, .2, 2.6, 0, 1.3, 0, { cast: false }); s3Bake(K, tr);
  const train = s3SetTrain(K, sc, 4, { stripe: pal.awn[0] }); s3SetPass(K, train, [-150, 1.3, 62], [150, 1.3, 62], 24, { run: .6, ph: .1 });
  const pln = s3SetPlane(K, sc, 1.1); s3SetPass(K, pln, [-200, 60, -90], [200, 66, -50], 28, { run: .5, ph: .55 });
}

// ---------- duo (S-DUO, additive): a night desk room for a host and a floating sidekick ----------
// host chair behind a walnut desk (turned a little toward the sidekick's hover spot over the desk's right end), a night
// window, a lit shelf, a desk lamp as the warm side key, a cool rim from behind the sidekick
S3SET_BUILD.studio_night = (K, set) => {
  const { Wd, P } = s3SetCtx(K, set), pal = K.pal;
  const sh = s3SetShell(K, set, { w: 7, d: 6.5, h: 3.0, floor: '#3b3034', wall: '#2e2c3d', lines: .55, base: '#1f1d29' }), S = sh.S, { B, L, R } = sh;
  const wood = '#5b4033', dk = '#1f1d29';
  s3SetViewWin(K, sh.walls.back.g, 'skyline', -1.45, 1.7, 2.2, 1.45, { frame: '#1b1a24', mull: 2 });
  s3SetF(K, S, 'bookshelf', 1.85, B + .3, 0, { w: 1.7, h: 2.1, wood: '#4a3a40' });
  K.box(S, '#ff5ca8', 1.6, .03, .03, 1.85, 2.2, B + .52, { basic: true, cast: false }); K.box(S, '#5ce1ff', 2.4, .03, .03, -1.45, .9, B + .14, { basic: true, cast: false });
  s3Furn(K, S, 'plant', L + .55, B + .6, 0); s3Furn(K, S, 'rug', -.1, -.4, 0, { w: 3.2, d: 2.4, color: '#4a3a5e' });
  // desk: walnut top on two slab legs, a laptop off to the side, a mug, a desk lamp (warm key from the host's left)
  const dx = -.12, dz = -.12, dw = 1.9;
  K.box(S, wood, dw, .07, .74, dx, .765, dz); [1, -1].forEach(sd => K.box(S, s3dark(wood, .25), .06, .73, .66, dx + sd * (dw / 2 - .08), .365, dz)); K.box(S, s3dark(wood, .35), dw - .2, .4, .03, dx, .5, dz - .3);
  K.box(S, '#e9e4d8', .26, .02, .2, dx + .1, .81, dz + .1, { ry: .3 }); K.box(S, '#c0453f', .26, .025, .2, dx + .1, .79 + .005, dz + .1, { ry: .3 });   // a notebook (nothing tall in front of the faces)
  K.cyl(S, '#f2efe6', .045, .1, dx - .62, .85, dz + .12, 8);
  { const lp = K.grp(S, dx - .78, .8, dz - .2, .6); K.cyl(lp, dk, .08, .03, 0, .015, 0, 8); const arm = K.grp(lp, 0, .03, 0); arm.rotation.z = -.35; K.cyl(arm, dk, .012, .42, 0, .21, 0, 5); const hd = K.grp(arm, 0, .42, 0); hd.rotation.z = 1.5; K.cone(hd, '#e8b04a', .09, .12, 0, -.03, 0, 8); K.sph(hd, '#fff3c8', .035, 0, -.08, 0, { basic: true, cast: false }); }
  // ambient: a slow-blinking status LED on the shelf, steam off the mug
  { const led = K.sph(S, '#ff4f6d', .025, 1.2, 1.95, B + .5, { basic: true, cast: false }); s3SetBlink(K, led, 2.4, .7); }
  if (s3SetAmb(Wd) > 0) s3SetSmoke(K, S, dx - .62, .92, dz + .12, { n: 4, s: .035, rise: .35, P: 3.6 });
  // host chair (a seat at the desk)
  const cx = -.62, cz = -1.18, cry = .6;
  s3SetF(K, S, 'ochair', cx, cz, cry, { color: '#2f3540' }); const st = Wd.seats[Wd.seats.length - 1]; if (st) st.desk = true;
  sh.done();
  const key = new K.T3.PointLight(new K.T3.Color('#ffc98a'), 2.2, 6.5, 1.5); key.position.set(dx - .95, 1.55, dz + .55); Wd.scene.add(key);
  const rim = new K.T3.PointLight(new K.T3.Color('#7f9cff'), 1.3, 6, 1.6); rim.position.set(1.4, 2.1, -1.7); Wd.scene.add(rim);
  const fill = new K.T3.PointLight(new K.T3.Color('#c9b8ff'), .35, 6, 1.6); fill.position.set(.2, 1.6, 2.4); Wd.scene.add(fill);
  // faces: a short-throw warm key just in front of the host's face and a cool rim behind (falls off before the walls: night stays in the background)
  { const fx = Math.sin(cry), fz = Math.cos(cry), hx = cx, hz = cz;
    const fk = new K.T3.PointLight(new K.T3.Color('#ffd9b0'), 3.2, 2.4, 2); fk.position.set(hx + fx * .95 - fz * .25, 1.5, hz + fz * .95 + fx * .25); Wd.scene.add(fk);
    const fr = new K.T3.PointLight(new K.T3.Color('#9fbcff'), 2.4, 2.2, 2); fr.position.set(hx - fx * .7 + fz * .35, 1.85, hz - fz * .7 - fx * .35); Wd.scene.add(fr);
    const bk = new K.T3.PointLight(new K.T3.Color('#fff0dc'), 1.4, 1.8, 2); bk.position.set(.9 + .15, 1.3, -.85 + .85); Wd.scene.add(bk); }
  const hp = s3L2W(cx, cz, cry, 0, .55);
  P('host chair', hp, cry, { aliases: ['host', 'desk', 'chair', 'seat', 'left'], view: .25, r: 1.6 });
  P('bot spot', [.9, -.85], 0, { aliases: ['sidekick', 'robot', 'bot', 'drone', 'hover', 'right', 'float'], view: -.25, r: 1.4 });
  P('standing spot', [-.3, .75], 0, { aliases: ['stand', 'standing', 'floor', 'center', 'centre', 'middle'], view: 0, r: 2 });
  P('window', [-1.45, B + .7], Math.PI, { aliases: ['skyline', 'view', 'outside'], view: 0 });
  P('shelf', [1.85, B + .9], Math.PI, { aliases: ['books', 'bookshelf', 'shelves'], view: 0 });
  return { home: [0, -.2], yaw: 0 };
};
Object.assign(S3SET_SET_KINDS, { studionight: 'studio_night', nightstudio: 'studio_night', deskroom: 'studio_night', desknight: 'studio_night', nightdesk: 'studio_night', duo: 'studio_night', duostudio: 'studio_night', latenight: 'studio_night' });
S3SET_INTERIOR.add('studio_night');

// handles for tests, debugging and other streams (no spec input reaches these)
// =====================================================================================================================
// B-BAG: dj_booth prop and the house_party set (night lawn party in front of a porch-and-columns house)
// Spec text (sign over the door, banner) goes through s3SetTxt (clamped, control chars and markup stripped) into canvas only.
// Every animated part is a pure function of time through Wd.per / the beat clock (s3dBeat in 46d when present).
// =====================================================================================================================
const S3SET_BEAM_COLS = ['#ff3da8', '#3de0ff', '#a66bff', '#ffcf3d', '#3dff9e', '#ff6b3d'];
function s3SetBeatOf(Wd, t) { if (typeof s3dBeat === 'function') return s3dBeat(Wd, t); const bp = .5, P = Wd.per(bp), x = t / P, n = Math.floor(x); return { u: x - n, n, on: 1, P }; }
// a DJ booth: table with a lit front panel (spec text), two decks with spinning platters, a mixer, a laptop, two speaker
// stacks that pump on the beat, and (o.truss !== false) a light truss with moving-head beams. Built facing +z; the DJ
// stands at local z = -0.75. Returns the group; only the table is a camera keep-out (never an occluder).
function s3SetDJBooth(K, p, x, z, ry = 0, o = {}) {
  const Wd = K.Wd, T3 = K.T3, g = K.grp(p, x, o.y || 0, z, ry), dk = '#1d1b24', met = '#4a4e58';
  const tb = K.grp(g); K.box(tb, dk, 3.0, .95, .75, 0, .475, 0); K.box(tb, '#2a2733', 3.04, .06, .8, 0, .97, 0);
  K.box(tb, '#121118', 3.02, .82, .03, 0, .48, .385, { cast: false });
  K.sign(tb, s3SetTxt(o.text, 'DJ', 18), 2.5, .52, 0, .52, .405, { bg: '#121118', fg: o.fg || '#ffe14d', size: .72, basic: true });
  s3Bake(K, tb); g.updateMatrixWorld(true); Wd.solids.push(new T3.Box3().setFromObject(tb));
  const led = K.box(g, '#ff3da8', 3.0, .035, .02, 0, .86, .405, { basic: true, own: true, cast: false }); const led2 = K.box(g, '#3de0ff', 3.0, .035, .02, 0, .14, .405, { basic: true, own: true, cast: false }); s3SetLive(led); s3SetLive(led2);
  // decks + platters (spinning, with a white marker so the spin reads), mixer between, laptop on a stand
  const plat = [];
  [-.68, .68].forEach((dx, i) => {
    K.box(g, '#2f2c38', .58, .07, .5, dx, 1.035, 0); K.box(g, '#c9ccd2', .07, .02, .12, dx + .22, 1.08, .17, { cast: false });
    const pg = K.grp(g, dx - .03, 1.075, -.01); s3SetLive(pg);
    K.cyl(pg, '#8a8f98', .2, .015, 0, 0, 0, 20); K.cyl(pg, '#151419', .19, .014, 0, .012, 0, 20, { cast: false }); K.cyl(pg, i ? '#ff3da8' : '#3de0ff', .065, .016, 0, .014, 0, 14, { cast: false }); K.box(pg, '#fbf7ef', .02, .006, .12, 0, .024, .1, { cast: false });
    s3SetLive(pg); plat.push(pg);
  });
  K.box(g, '#24222c', .42, .09, .46, 0, 1.04, 0); for (let i = 0; i < 6; i++) K.cyl(g, '#c9ccd2', .022, .03, -.12 + (i % 3) * .12, 1.1, -.12 + Math.floor(i / 3) * .1, 6, { cast: false }); [-.1, 0, .1].forEach(fx => K.box(g, '#e8e4d8', .025, .02, .06, fx, 1.095, .13, { cast: false }));
  const lp = K.grp(g, 1.22, 1.0, -.05); K.box(lp, met, .06, .18, .06, 0, .09, 0); K.box(lp, '#b8bcc4', .36, .02, .25, 0, .19, 0); const scr = K.grp(lp, 0, .2, .12); scr.rotation.x = .35; K.box(scr, '#b8bcc4', .36, .24, .015, 0, .12, 0); K.box(scr, '#6fd0ff', .32, .2, .004, 0, .12, -.01, { basic: true, cast: false });
  // speaker stacks with pumping cones
  const cones = [];
  [-1, 1].forEach(sd => {
    const sx = sd * 2.0, sp = K.grp(g, sx, 0, .1); K.cham(sp, '#1a1920', .78, 1.05, .66, 0, .525, 0); K.cham(sp, '#1a1920', .62, .72, .56, 0, 1.42, 0);
    [[.5, .27], [1.5, .12], [1.25, .16]].forEach(([y, r], k) => { const cg = K.grp(sp, 0, y, k ? .285 : .335); s3SetLive(cg); K.mesh(cg, K.G.circ(18), '#3a3944', r * 2, r * 2, 1, 0, 0, 0, { cast: false }); K.mesh(cg, K.G.circ(14), '#0e0d12', r * 1.2, r * 1.2, 1, 0, 0, .004, { cast: false }); K.mesh(cg, K.G.circ(10), '#5a5966', r * .5, r * .5, 1, 0, 0, .008, { cast: false }); cones.push(cg); });
    s3Bake(K, sp);
  });
  // light truss + moving heads + beams
  const beams = [];
  if (o.truss !== false) {
    const tr = K.grp(g, 0, 0, -1.05); [-1.75, 1.75].forEach(tx => { K.box(tr, met, .14, 3.4, .14, tx, 1.7, 0); K.box(tr, met, .5, .05, .5, tx, .025, 0); });
    K.box(tr, met, 3.64, .14, .14, 0, 3.4, 0); K.box(tr, met, 3.64, .05, .05, 0, 3.26, .08); s3Bake(K, tr);
    const n = Math.round(clamp(s3num(o.beams, 5), 4, 6));
    for (let i = 0; i < n; i++) {
      const hx = -1.4 + 2.8 * i / (n - 1), hd = K.grp(g, hx, 3.18, -1.05); K.box(hd, '#2b2a33', .16, .12, .16, 0, .06, 0); s3SetLive(hd);
      const aim = K.grp(hd, 0, -.04, 0); s3SetLive(aim); K.cyl(aim, '#2b2a33', .07, .16, 0, -.08, 0, 8);
      const geo = new T3.ConeGeometry(.42, 7, 16, 1, true); geo.translate(0, -3.5, 0);
      const bm = new T3.MeshBasicMaterial({ color: new T3.Color(S3SET_BEAM_COLS[i % S3SET_BEAM_COLS.length]), transparent: true, opacity: .16, depthWrite: false, blending: T3.AdditiveBlending, side: T3.DoubleSide, fog: false });
      const beam = new T3.Mesh(geo, bm); beam.userData.live = 1; beam.castShadow = false; beam.receiveShadow = false; beam.renderOrder = 4; aim.add(beam);
      const lens = K.sph(aim, '#ffffff', .05, 0, -.17, 0, { basic: true, own: true, cast: false });
      beams.push({ hd, aim, bm, lens, i, n });
    }
  }
  const amb = s3SetAmb(Wd) > 0;
  Wd.anims.push(t => {
    const b = s3SetBeatOf(Wd, t), on = amb ? b.on : 0, kick = on * Math.pow(1 - b.u, 3), bar = Math.floor(b.n / 4);
    plat.forEach((pg, i) => { pg.rotation.y = on ? -TAU * s3SetU(Wd, t, 1.8, i * .37) : 0; });
    cones.forEach(cg => { const s = 1 + .07 * kick; cg.scale.set(s, s, 1); });
    led.material.color.set(S3SET_BEAM_COLS[(bar + 0) % S3SET_BEAM_COLS.length]); led2.material.color.set(S3SET_BEAM_COLS[(bar + 2) % S3SET_BEAM_COLS.length]);
    beams.forEach(B => {
      const k = B.i - (B.n - 1) / 2, sweep = Math.sin(TAU * (b.n % 8 + b.u) / 8 + B.i * .9);
      B.hd.rotation.y = on ? .45 * sweep + k * .12 : k * .12; B.aim.rotation.x = -(.62 + .22 * Math.sin(TAU * (b.n % 4 + b.u) / 4 + B.i)) ;
      B.aim.rotation.z = k * .14;
      const col = S3SET_BEAM_COLS[(B.i + bar) % S3SET_BEAM_COLS.length]; B.bm.color.set(col); B.bm.opacity = on ? .1 + .12 * kick + .04 : .03; B.lens.material.color.set(on ? col : '#3a3a44');
    });
  });
  return g;
}
S3SET_BUILD.house_party = (K, set) => {
  const { Wd, P, stand, txt } = s3SetCtx(K, set), pal = K.pal, sc = Wd.scene, T3 = K.T3;
  Wd.bpm = clamp(s3num(set.bpm, 120), 80, 160); Wd.crowdStandK = .9;
  const S = s3SetOutdoor(K, set, { ground: '#3d5f3a' });
  // the house: brick front, white trim, two floors of lit windows, a porch with four columns, the sign over the door, a banner
  const brick = '#7a3e33', trim = '#f2efe6', hg = K.grp(sc, 0, 0, -11.5);
  K.box(hg, brick, 15, 7.4, 7, 0, 3.7, 0); K.box(hg, trim, 15.4, .3, 7.4, 0, 7.45, 0); K.box(hg, '#3a3440', 14.6, 1.6, 5.4, 0, 8.3, 0); K.box(hg, '#3a3440', 12.4, .8, 3.6, 0, 9.4, 0);
  for (let y = .5; y < 7.2; y += .42) K.box(hg, s3dark(brick, .12), 15.02, .025, .02, 0, y, 3.505, { cast: false });
  const winC = ['#ffd27a', '#ff7ac0', '#ffd27a', '#8fd8ff', '#ffd27a', '#c9a0ff'];
  [[-5.6, 1.9], [5.6, 1.9], [-5.6, 5.3], [-2.4, 5.3], [2.4, 5.3], [5.6, 5.3]].forEach(([wx, wy], i) => { K.box(hg, trim, 1.5, 1.9, .08, wx, wy, 3.52, { cast: false }); K.box(hg, winC[i % winC.length], 1.26, 1.66, .06, wx, wy, 3.56, { basic: true, cast: false }); K.box(hg, trim, .06, 1.66, .04, wx, wy, 3.6, { cast: false }); K.box(hg, trim, 1.26, .06, .04, wx, wy + .2, 3.6, { cast: false }); });
  K.box(hg, '#1f3a2e', 1.3, 2.4, .08, 0, .5 + 1.2, 3.54); K.box(hg, trim, 1.6, 2.6, .05, 0, .5 + 1.25, 3.51, { cast: false }); K.sph(hg, '#d9b35a', .05, .45, 1.6, 3.62, { cast: false }); K.box(hg, '#ffe7b0', .9, .3, .05, 0, 3.15, 3.55, { basic: true, cast: false });
  s3Bake(K, hg); s3Reg(Wd, hg, { core: { cx: 0, cz: -11.5, hx: 7.5, hz: 3.5 } });
  const pg = K.grp(sc, 0, 0, 0);
  K.box(pg, '#d9d2c2', 9.4, .5, 2.4, 0, .25, -6.8); K.box(pg, s3dark('#d9d2c2', .15), 9.4, .04, 2.4, 0, .51, -6.8, { cast: false });
  [0, 1].forEach(i => K.box(pg, '#cfc8b8', 3, .17, .4, 0, .085 + i * .17 - .0, -5.45 + i * -.0 - i * .35 + .0));
  [-3.9, -1.35, 1.35, 3.9].forEach(cx => { K.cyl(pg, trim, .17, 3.15, cx, .5 + 1.575, -5.85, 12); K.box(pg, trim, .44, .16, .44, cx, .58, -5.85); K.box(pg, trim, .44, .16, .44, cx, 3.6, -5.85); });
  K.box(pg, trim, 9.8, .5, 2.9, 0, 3.92, -6.75); K.box(pg, '#3a3440', 10, .12, 3.0, 0, 4.22, -6.75);
  for (let i = 0; i < 9; i++) if (Math.abs(-4 + i) > 1.4) K.box(pg, trim, .05, .7, .05, -4.3 + i * 1.07, .85, -5.75, { cast: false });
  K.box(pg, trim, 3.2, .06, .06, -2.9, 1.2, -5.75, { cast: false }); K.box(pg, trim, 3.2, .06, .06, 2.9, 1.2, -5.75, { cast: false });
  s3Bake(K, pg); s3Reg(Wd, pg, { occ: false });
  K.sign(sc, txt('sign', 'THE HOUSE', 14), 3.6, .78, 0, 3.92, -5.28, { bg: trim, fg: '#1d1b24', size: .82, basic: true });
  const bnr = K.grp(sc, 0, 6.4, -7.92); s3SetLive(bnr);
  K.box(bnr, '#f4f1ea', 5.6, 1.15, .03, 0, -.6, 0, { basic: true, cast: false }); K.sign(bnr, txt('banner', 'PARTY TONIGHT', 22), 5.3, .95, 0, -.6, .02, { bg: '#f4f1ea', fg: '#c0213a', size: .62, basic: true });
  Wd.anims.push(t => { bnr.rotation.x = .035 * s3SetAmb(Wd) * s3SetSin(Wd, t, 3.1); });
  // the DJ booth on the lawn facing the dance floor
  const bz = -3.4; s3SetDJBooth(K, sc, 0, bz, 0, { text: txt('banner', txt('dj', 'DJ', 18), 18) });
  // a low white haze hanging over the booth (soft sprites, slow drift; set.haze: 0 turns it off)
  if (typeof s3dPuffTex === 'function' && s3num(set.haze, 1) > 0) { const tx = s3dPuffTex(T3), hz = [];
    for (let i = 0; i < 9; i++) { const r = rng(s3hash('hz' + i)), m = s3dSoftQuad(T3, tx, .1 + .06 * r()); const b0 = [(r() - .5) * 4.4, 2.1 + r() * 1.2, bz - .6 + r() * 1.6], s0 = 1.6 + r() * 1.4; m.scale.set(s0 * 1.5, s0, 1); m.renderOrder = 3; sc.add(m); hz.push({ m, b0, ph: r() }); }
    Wd.anims.push(t => { hz.forEach(H => { const u = s3SetU(Wd, t, 14, H.ph); H.m.position.set(H.b0[0] + .5 * Math.sin(TAU * u), H.b0[1] + .15 * Math.sin(TAU * u * 2 + 1), H.b0[2]); }); }); }
  // light-up dance floor (tiles flash on the beat), string lights, drinks table with cups, neighbours' dark houses, trees, fence
  const tiles = [], fx0 = -3, fz0 = -1.6, NX = 6, NZ = 5;
  for (let i = 0; i < NX; i++) for (let j = 0; j < NZ; j++) { const m = K.box(sc, '#2a2a36', .96, .04, .96, fx0 + i + .5, .02, fz0 + j + .5, { basic: true, own: true, cast: false }); s3SetLive(m); tiles.push({ m, i, j }); }
  const lights = K.grp(sc), strands = [[[-7.5, -5.2], [7.5, -1.2]], [[7.5, -1.2], [-7.5, 2.6]], [[-7.5, 2.6], [7.5, 6]], [[-6.8, -7.7], [6.8, -7.7]]];
  const bulb = ['#ffe2a8', '#ffe2a8', '#ff9ad0', '#ffe2a8', '#9ad8ff'];
  strands.forEach(([a, b], si) => { const h0 = si === 3 ? 4.6 : 3.9, n = 26; for (let k = 0; k <= n; k++) { const u = k / n, y = h0 - .55 * Math.sin(Math.PI * u); K.sph(lights, bulb[(k + si) % bulb.length], .055, lerp(a[0], b[0], u), y, lerp(a[1], b[1], u), { basic: true, cast: false }); if (k < n) { const u2 = (k + .5) / n, L = Math.hypot(b[0] - a[0], b[1] - a[1]) / n; const w = K.box(lights, '#141318', L, .012, .012, lerp(a[0], b[0], u2), h0 - .55 * Math.sin(Math.PI * u2) + .04, lerp(a[1], b[1], u2), { cast: false }); w.rotation.y = -Math.atan2(b[1] - a[1], b[0] - a[0]); } } });
  [[-7.5, -5.2], [7.5, -1.2], [-7.5, 2.6], [7.5, 6]].forEach(([px, pz]) => K.cyl(lights, '#3a3440', .06, 4, px, 2, pz, 6));
  s3Bake(K, lights);
  const tbl = K.grp(sc, -5.4, 0, -1.4, .3); K.box(tbl, '#e9e4d8', 1.9, .05, .75, 0, .74, 0); [[1, 1], [-1, 1], [1, -1], [-1, -1]].forEach(([a, b]) => K.box(tbl, '#5a5f68', .04, .72, .04, a * .88, .36, b * .32));
  for (let i = 0; i < 12; i++) K.cyl(tbl, i % 5 === 4 ? '#f2efe6' : '#d23a3a', .045, .12, -.75 + (i % 6) * .3, .82, -.15 + Math.floor(i / 6) * .28, 8);
  K.cham(tbl, '#2f6fb3', .6, .4, .4, .55, .2, .6); s3Bake(K, tbl); s3Reg(Wd, tbl, { occ: false });
  for (let i = 0; i < 14; i++) { const r = rng(s3hash('cup' + i)); K.cyl(sc, '#d23a3a', .045, .12, (r() - .5) * 13, .06, -4 + r() * 10, 8, { cast: false }); }
  [[-13, -10, '#4a4f63'], [13, -10, '#55505e']].forEach(([hx, hz, col], i) => { const o2 = s3House(K, { w: 7, d: 6, floors: 2, wall: col, roof: '#2b2a33', door: '#2b2a33', seed: s3hash('nb' + i) }); o2.g.position.set(hx, 0, hz); o2.g.rotation.y = i ? -.25 : .25; sc.add(o2.g); s3Bake(K, o2.g); s3Reg(Wd, o2.g); });
  [[-10, 4], [10, 5], [-11, -3], [11, -4], [-7, 9], [7, 10]].forEach(([tx, tz]) => s3Tree(K, sc, tx, tz, { kind: 'round' }));
  for (let x = -12; x <= 12; x += .5) K.box(S, '#e9e4d8', .08, .9, .06, x, .45, 11.5); K.box(S, '#e9e4d8', 24, .06, .06, 0, .8, 11.5);
  s3Bake(K, S);
  Wd.groundY = (x2, z2) => (Math.abs(x2) < 4.7 && z2 < -5.6 && z2 > -8) ? .5 : (x2 > fx0 && x2 < fx0 + NX && z2 > fz0 && z2 < fz0 + NZ) ? .04 : 0;
  // lights: low neutral moonlight, warm porch, a warm face key at the booth, warm/neutral front keys on the floor and the
  // side lawn so skin stays natural; the magenta/cyan washes sit high and wide so their colour lands on rims, hair and ground
  Wd.hemi.color.set('#a59fc4'); Wd.hemi.groundColor.set('#3a2a40'); Wd.key.intensity *= .7;
  const L = (col, i, d, x2, y2, z2) => { const l = new T3.PointLight(new T3.Color(col), i, d, 1.6); l.position.set(x2, y2, z2); sc.add(l); return l; };
  L('#ffd6a0', 9, 11, 0, 3.4, -5.2); L('#ffe0c0', 7, 6, .8, 2.4, bz + 1.6);
  const wm = L('#ff4fb0', 9, 12, -8, 5.2, -2.2), wc = L('#3fd8ff', 7, 12, 8, 5.2, -2.2); L('#fff1e0', 9, 14, 0, 2.8, 6.5);
  L('#ffe6cc', 5, 7.5, 3.6, 2.5, 5.2); L('#ffe6cc', 4, 7.5, -3.6, 2.5, 5.2); L('#ffe2c4', 3.5, 6, 0, 2.3, -1.2);
  Wd.anims.push(t => {
    const b = s3SetBeatOf(Wd, t), on = s3SetAmb(Wd) > 0 ? b.on : 0, kick = on * Math.pow(1 - b.u, 2.4), bar = Math.floor(b.n / 4);
    wm.intensity = 6 + 7 * kick; wc.intensity = 5 + 6 * on * Math.pow(1 - frac(b.u + .5), 2.4);
    tiles.forEach(T => { const h = s3hash(`${T.i},${T.j},${b.n}`) % 7; T.m.material.color.set(on && h < 2 ? S3SET_BEAM_COLS[(T.i + T.j + bar) % S3SET_BEAM_COLS.length] : (T.i + T.j) % 2 ? '#2a2a36' : '#34303f'); if (on && h < 2) T.m.material.color.multiplyScalar(.45 + .55 * (1 - b.u)); });
  });
  // places
  P('booth', [0, bz - .75], 0, { aliases: ['dj', 'djbooth', 'decks', 'turntables', 'stage', 'speakers'], view: 0, r: 2.6 });
  const floor = P('dance floor', [0, .9], Math.PI, { aliases: ['dancefloor', 'floor', 'crowd', 'everyone', 'party', 'dance'], view: 0, r: 4 });
  P('porch', [2.4, -6.7], 0, { aliases: ['frontporch', 'steps', 'house', 'frat', 'fratHouse', 'columns'], view: 0, r: 3, y: .5 });
  P('door', [0, -7.5], 0, { aliases: ['frontdoor', 'entrance', 'inside'], view: 0, r: 2, y: .5 });
  P('lawn edge', [5.8, 3.6], -2.2, { aliases: ['lawnedge', 'edge', 'lawn', 'yard', 'grass', 'outside', 'side'], view: -.6, r: 3 });
  P('drinks', [-5.0, -.2], Math.PI + .3, { aliases: ['table', 'cups', 'drinkstable', 'beerpong', 'cooler'], view: -.3, r: 2 });
  // dancers face the booth: rings on the floor, a corridor kept clear in front of the decks
  const spots = []; for (let k = 0; k < 26; k++) { const ring = k < 9 ? 1 : k < 18 ? 2 : 3, a = ((k % 9) / 9 - .5) * (ring === 1 ? 2.2 : 2.6) + (ring === 2 ? .17 : 0), d = 1.1 + ring * 1.05; const px = Math.sin(a) * d * 1.25, pz = bz + 1.2 + Math.cos(a) * d; if (Math.abs(px) < .7 && pz < bz + 2.6) continue; if (px < -4.1 && pz > -2.4 && pz < -.4) continue; spots.push([px, pz, Math.atan2(-px, bz - pz)]); }   // (none inside the drinks table)
  stand(floor, spots);
  return { home: [0, 2.2], yaw: Math.PI, lanes: { kind: 'loop', xs: [-6.5, 6.5], zs: [5.2, 5.6] } };
};
Object.assign(S3SET_SET_KINDS, { houseparty: 'house_party', frat: 'house_party', frathouse: 'house_party', fratparty: 'house_party', party: 'house_party', lawnparty: 'house_party', partyhouse: 'house_party', djparty: 'house_party' });

window.__s3sets = { kinds: () => Object.keys(S3SET_BUILD), drive: s3SetVehicleDrive, seat: s3SetVehicleSeat, find: s3SetFindVehicle, pileGrow: s3SetPileGrow, blowerSet: s3SetBlowerSet };
