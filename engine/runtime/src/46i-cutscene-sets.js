// ---------- cutscene sets: detailed, realistic-scale places for cinematic shorts (registered into the 46c set kit) ----------
// mountain_house (lake house / chalet living room with a laptop-covered table), ski_slope (chairlift, pines, lodge),
// golf_course (fairway, green, bunker, pond, carts), frat_living (party living room), coffee_house (brick café),
// stone_quad (old stone college hall on a lawn, plain-text name, no crests). Original designs; no brands, logos or real places.
// Surfaces are small procedural canvas textures (wood, stone, snow, grass, brick, carpet, plaster) with nearest filtering.
// Props: open laptops (spreadsheet / chart / slides / call screens that scroll), monitors, mugs and paper cups, golf carts,
// suitcases and ski bags, a fireplace that flickers, string lights, a chairlift whose chairs travel (loop-safe).

// ---------------- surfaces ----------------
const S3_CUT_SURF = {
  // planks: per-plank tone, staggered butt joints, wavy grain lines, knots, dark seams
  wood: (g, w, h, c, r) => { const n = 4, ph = h / n; for (let i = 0; i < n; i++) { const pc = s3mix(c, r() < .5 ? '#000000' : '#ffffff', .03 + r() * .07); g.fillStyle = pc; g.fillRect(0, i * ph, w, ph);
      for (let k = 0; k < 7; k++) { const y0 = i * ph + 2 + r() * (ph - 4), a = .6 + r() * 1.4, f = 2 + r() * 4, sh = r() * 6; g.strokeStyle = s3dark(pc, .1 + r() * .12); g.lineWidth = .8; g.beginPath(); for (let x = 0; x <= w; x += 4) { const y = y0 + Math.sin(x / w * TAU * f / 3 + sh) * a; x ? g.lineTo(x, y) : g.moveTo(x, y); } g.stroke(); }
      if (r() < .6) { const kx = r() * w, ky = i * ph + ph * (.3 + r() * .4); g.fillStyle = s3dark(pc, .3); g.beginPath(); g.ellipse(kx, ky, 2.5 + r() * 2, 1.2, 0, 0, TAU); g.fill(); g.strokeStyle = s3dark(pc, .18); g.beginPath(); g.ellipse(kx, ky, 5, 2.4, 0, 0, TAU); g.stroke(); }
      g.fillStyle = s3dark(c, .38); g.fillRect(0, i * ph, w, 1); const jx = (i * .37 + r() * .2) % 1 * w; g.fillRect(jx, i * ph, 1, ph); } },
  // irregular stones with mortar, a lit top edge and a shadowed bottom edge per stone
  stone: (g, w, h, c, r) => { g.fillStyle = s3dark(c, .35); g.fillRect(0, 0, w, h); const rows = 5; for (let j = 0; j < rows; j++) { let x = -r() * w * .2; const y0 = j * h / rows; while (x < w) { const sw = w * (.18 + r() * .22), sc = s3mix(c, r() < .5 ? '#000000' : '#ffffff', .04 + r() * .12), yy = y0 + 1 + r() * 1.5, hh = h / rows - 2 - r() * 1.5;
      g.fillStyle = sc; g.beginPath(); g.moveTo(x + 2, yy); g.lineTo(x + sw - 2, yy + r()); g.lineTo(x + sw - 1, yy + hh - 1); g.lineTo(x + 1, yy + hh); g.closePath(); g.fill();
      g.fillStyle = s3mix(sc, '#ffffff', .15); g.fillRect(x + 2, yy, sw - 4, 1); g.fillStyle = s3dark(sc, .2); g.fillRect(x + 2, yy + hh - 1, sw - 4, 1);
      for (let k = 0; k < 14; k++) { g.fillStyle = s3dark(sc, r() * .18); g.fillRect(x + r() * sw, yy + r() * hh, 1, 1); } x += sw; } } },
  brick: (g, w, h, c, r) => { g.fillStyle = '#c9c0b0'; g.fillRect(0, 0, w, h); const rows = 8; for (let j = 0; j < rows; j++) { const off = j % 2 ? w / 8 : 0; for (let i = -1; i < 4; i++) { g.fillStyle = s3mix(c, r() < .5 ? '#000000' : '#ffffff', .03 + r() * .1); g.fillRect(off + i * w / 4 + 1, j * h / rows + 1, w / 4 - 2, h / rows - 2); } } },
  // snow with blue-grey ripples and ski / boot tracks
  snow: (g, w, h, c, r) => { for (let k = 0; k < 900; k++) { g.fillStyle = r() < .5 ? s3mix(c, '#9fb2c8', .1 + r() * .2) : '#ffffff'; g.fillRect(r() * w, r() * h, 1 + r() * 2, 1); }
      g.strokeStyle = s3mix(c, '#8aa0bc', .35); g.lineWidth = 1; for (let t = 0; t < 3; t++) { const x0 = r() * w, dx = (r() - .5) * w * .5; [0, 4].forEach(o => { g.beginPath(); g.moveTo(x0 + o, 0); g.bezierCurveTo(x0 + o + dx, h * .33, x0 + o - dx, h * .66, x0 + o + dx * .3, h); g.stroke(); }); }
      for (let k = 0; k < 18; k++) { g.fillStyle = s3mix(c, '#7f96b4', .3); g.fillRect(r() * w, r() * h, 3, 2); } },
  // grass: blades in two tones, clumps, a few clover-dark patches
  grass: (g, w, h, c, r) => { for (let k = 0; k < 14; k++) { g.fillStyle = s3mix(c, r() < .5 ? '#2a4a1a' : '#c8d890', .06 + r() * .08); g.beginPath(); g.ellipse(r() * w, r() * h, 6 + r() * 14, 4 + r() * 8, 0, 0, TAU); g.fill(); }
      for (let k = 0; k < 1500; k++) { g.fillStyle = s3mix(c, r() < .55 ? '#1e3a12' : '#d8e8a0', .08 + r() * .2); g.fillRect(r() * w, r() * h, 1, 2 + r() * 3); } },
  stripes: (g, w, h, c, r) => { g.fillStyle = s3mix(c, '#ffffff', .07); g.fillRect(0, 0, w / 2, h); S3_CUT_SURF.grass(g, w, h, c, r); },
  rug: (g, w, h, c, r) => { g.fillStyle = s3dark(c, .25); g.fillRect(0, 0, w, h); g.fillStyle = c; g.fillRect(6, 6, w - 12, h - 12); g.strokeStyle = s3mix(c, '#e8d8b0', .5); g.lineWidth = 2; g.strokeRect(10, 10, w - 20, h - 20); g.strokeRect(16, 16, w - 32, h - 32);
    g.fillStyle = s3mix(c, '#e8d8b0', .35); for (let i = 0; i < 4; i++) { const cx = w * (.3 + (i % 2) * .4), cy = h * (.3 + (i >> 1) * .4); g.beginPath(); g.moveTo(cx, cy - 10); g.lineTo(cx + 8, cy); g.lineTo(cx, cy + 10); g.lineTo(cx - 8, cy); g.closePath(); g.fill(); }
    for (let k = 0; k < 1400; k++) { g.fillStyle = s3mix(c, r() < .5 ? '#000000' : '#ffffff', .04 + r() * .06); g.fillRect(r() * w, r() * h, 1, 1); } },
  carpet: (g, w, h, c, r) => { for (let k = 0; k < 2000; k++) { g.fillStyle = s3mix(c, r() < .5 ? '#000000' : '#ffffff', .05 + r() * .08); g.fillRect(r() * w, r() * h, 1, 1); } },
  plaster: (g, w, h, c, r) => { for (let k = 0; k < 40; k++) { g.fillStyle = s3mix(c, r() < .5 ? '#3a3028' : '#ffffff', .03 + r() * .04); g.beginPath(); g.ellipse(r() * w, r() * h, 6 + r() * 16, 4 + r() * 10, r() * 3, 0, TAU); g.fill(); } for (let k = 0; k < 900; k++) { g.fillStyle = s3mix(c, r() < .5 ? '#000000' : '#ffffff', .02 + r() * .05); g.fillRect(r() * w, r() * h, 1 + (r() < .2), 1); } },
  sand: (g, w, h, c, r) => { for (let k = 0; k < 400; k++) { g.fillStyle = s3mix(c, r() < .5 ? '#8a6a3a' : '#ffffff', .08 + r() * .1); g.fillRect(r() * w, r() * h, 1, 1); } },
  water: (g, w, h, c, r) => { for (let k = 0; k < 60; k++) { g.fillStyle = s3mix(c, '#ffffff', .1 + r() * .15); g.fillRect(r() * w, r() * h, 4 + r() * 8, 1); } },
  paving: (g, w, h, c, r) => { for (let j = 0; j < 4; j++) for (let i = 0; i < 4; i++) { g.fillStyle = s3mix(c, r() < .5 ? '#000000' : '#ffffff', .03 + r() * .06); g.fillRect(i * w / 4 + 1, j * h / 4 + 1, w / 4 - 1, h / 4 - 1); } },
};
function s3CutSurf(K, kind, col, rx = 1, ry = 1, o = {}) {
  const T3 = K.T3, Wd = K.Wd, key = [kind, col, rx.toFixed(2), ry.toFixed(2), o.basic ? 'b' : ''].join('|'); Wd.cutSurf = Wd.cutSurf || {};
  if (Wd.cutSurf[key]) return Wd.cutSurf[key];
  const r = rng(s3hash(kind + col));
  const tex = s3SetCanvas(K, 128, 128, (g, w, h) => { g.fillStyle = col; g.fillRect(0, 0, w, h); (S3_CUT_SURF[kind] || S3_CUT_SURF.plaster)(g, w, h, col, r); }, { wrap: true });
  tex.wrapS = tex.wrapT = 1000; tex.repeat.set(rx, ry); tex.magFilter = T3.NearestFilter; tex.minFilter = 1008; tex.generateMipmaps = true; tex.needsUpdate = true;
  const m = o.basic ? new T3.MeshBasicMaterial({ color: new T3.Color('#ffffff'), map: tex }) : new T3.MeshLambertMaterial({ color: new T3.Color('#ffffff'), map: tex });
  m.userData.hex = col; m.userData.rxTex = 'none';
  return (Wd.cutSurf[key] = m);
}
const s3CutM = (K, hex, o) => { const m = K.M(hex, { ...(o || {}), tex: 'none' }); return m; };

// ---------------- screens (spreadsheet, slides, chat, chart via 46c) ----------------
function s3CutScreen(K, kind, o = {}) {
  if (kind === 'chart' || kind === 'candles' || kind === 'code' || kind === 'call') return s3SetScreen(K, kind, o);
  const Wd = K.Wd, T3 = K.T3; Wd.cutScr = Wd.cutScr || {}; const key = kind + '|' + (o.text || ''); if (Wd.cutScr[key]) return Wd.cutScr[key];
  const r = rng(s3hash(key) + Wd.seed);
  const tex = s3SetCanvas(K, 256, 160, (g, w, h) => {
    if (kind === 'sheet') {   // a spreadsheet: header band, grid, numbers as short bars, a highlighted column
      g.fillStyle = '#f4f6f4'; g.fillRect(0, 0, w, h); g.fillStyle = '#2f7a4a'; g.fillRect(0, 0, w, 14);
      g.fillStyle = '#dfe8df'; g.fillRect(0, 14, 22, h); g.fillRect(0, 14, w, 10);
      g.strokeStyle = '#c4ccc4'; g.lineWidth = 1; for (let x = 22; x < w; x += 34) { g.beginPath(); g.moveTo(x + .5, 14); g.lineTo(x + .5, h); g.stroke(); } for (let y = 24; y < h; y += 9) { g.beginPath(); g.moveTo(0, y + .5); g.lineTo(w, y + .5); g.stroke(); }
      g.fillStyle = 'rgba(80,150,220,.18)'; g.fillRect(124, 24, 34, h);
      for (let y = 26; y < h; y += 9) for (let x = 26; x < w; x += 34) { g.fillStyle = r() < .12 ? '#c0453f' : '#2b2630'; g.fillRect(x + 30 - (8 + r() * 18), y + 2, 8 + r() * 18 | 0, 4); }
      g.fillStyle = '#ffffff'; g.fillRect(4, 4, 60, 6);
    } else if (kind === 'slides') {
      g.fillStyle = '#eef0f4'; g.fillRect(0, 0, w, h); g.fillStyle = '#1f3a5a'; g.fillRect(0, 0, w, 26); g.fillStyle = '#ffffff'; g.fillRect(10, 9, 110, 8);
      g.fillStyle = '#3c6e9e'; [50, 80, 64, 104, 92].forEach((v, i) => g.fillRect(24 + i * 30, h - 18 - v, 20, v)); g.fillStyle = '#2b2630'; g.fillRect(180, 40, 64, 5); g.fillRect(180, 52, 52, 5); g.fillRect(180, 64, 58, 5);
    } else if (kind === 'flash') {   // study flashcards / notes
      g.fillStyle = '#fbfaf4'; g.fillRect(0, 0, w, h); g.strokeStyle = '#a8c8e8'; for (let y = 20; y < h; y += 12) { g.beginPath(); g.moveTo(0, y + .5); g.lineTo(w, y + .5); g.stroke(); }
      g.fillStyle = '#2b2630'; for (let y = 24; y < h; y += 12) g.fillRect(12, y - 7, 40 + r() * 180, 4);
    } else { g.fillStyle = '#1b2230'; g.fillRect(0, 0, w, h); g.fillStyle = '#4fd18b'; for (let y = 10; y < h; y += 14) g.fillRect(10, y, 40 + r() * 160, 5); }
  }, { wrap: true });
  const mat = new T3.MeshBasicMaterial({ map: tex, color: new T3.Color('#f2f2f2') });
  const P = s3num(o.P, 14);
  if (s3SetAmb(Wd) > 0 && kind !== 'slides') Wd.anims.push(t => { tex.offset.y = s3SetU(Wd, t, P, (s3hash(key) % 97) / 97); });
  return (Wd.cutScr[key] = mat);
}
// an open laptop on a surface (y = surface height), screen facing +z of its group (toward whoever sits at +z)
function s3CutLaptop(K, p, x, y, z, ry, kind = 'sheet', o = {}) {
  const g = K.grp(p, x, y, z, ry), c = o.color || '#9aa0a8';
  K.box(g, c, .33, .016, .23, 0, .008, 0); K.box(g, '#2b2b30', .29, .004, .12, 0, .017, .02, { cast: false });
  const lid = K.grp(g, 0, .016, -.115); lid.rotation.x = -.32;
  K.box(lid, c, .33, .22, .012, 0, .11, 0); K.mesh(lid, K.G.plane(), s3CutScreen(K, kind, o), .3, .19, 1, 0, .115, .0065, { cast: false, recv: false, ry: 0 });
  return g;
}
function s3CutMug(K, p, x, y, z, col) { const g = K.grp(p, x, y, z); K.cyl(g, col || '#e8e4dc', .04, .09, 0, .045, 0, 10); K.cyl(g, '#3a2418', .034, .005, 0, .088, 0, 10, { cast: false }); return g; }
function s3CutCup(K, p, x, y, z, col) { const g = K.grp(p, x, y, z); K.mesh(g, K.G.taper(1.25), col || '#c0392b', .075, .12, .075, 0, .06, 0); return g; }
function s3CutSuitcase(K, p, x, z, ry, col, o = {}) {
  const g = K.grp(p, x, 0, z, ry), h = o.h || .62;
  K.cham(g, col, .42, h, .25, 0, h / 2 + .05, 0); K.box(g, s3dark(col, .2), .43, .02, .26, 0, h * .55, 0, { cast: false });
  K.box(g, '#2b2630', .03, .32, .03, -.1, h + .2, -.08); K.box(g, '#2b2630', .03, .32, .03, .1, h + .2, -.08); K.box(g, '#2b2630', .23, .03, .04, 0, h + .36, -.08);
  [[-.15, -.08], [.15, -.08]].forEach(([a, b]) => K.cyl(g, '#1f1f24', .03, .03, a, .03, b, 8));
  s3Bake(K, g); return g;
}
function s3CutChair(K, p, x, z, ry, wood, place) {
  const g = K.grp(p, x, 0, z, ry), Wd = K.Wd;
  K.box(g, wood, .44, .05, .44, 0, .46, 0); [[-.19, -.19], [.19, -.19], [-.19, .19], [.19, .19]].forEach(([a, b]) => K.box(g, s3dark(wood, .15), .04, .46, .04, a, .23, b));
  K.box(g, wood, .44, .5, .04, 0, .72, -.2); s3Bake(K, g);
  const [wx, wz] = s3L2W(x, z, ry, 0, .02); s3Seat(Wd, wx, wz, ry, .47, { place }); return g;
}
function s3CutSofa(K, p, x, z, ry, col, w = 2.2, place) {
  const g = K.grp(p, x, 0, z, ry), Wd = K.Wd, m = s3CutSurf(K, 'carpet', col, 2, 1);
  K.box(g, m, w, .42, .9, 0, .21, 0); K.box(g, m, w, .5, .22, 0, .62, -.34); [1, -1].forEach(sd => K.box(g, m, .2, .62, .9, sd * (w / 2 - .1), .31, 0));
  for (let i = 0; i < Math.round(w / .75); i++) K.cham(g, s3mix(col, '#ffffff', .06), w / Math.round(w / .75) - .06, .14, .7, -w / 2 + .1 + (i + .5) * (w - .2) / Math.round(w / .75), .48, .05);
  s3Bake(K, g);
  const n = Math.max(1, Math.round(w / .8)); for (let i = 0; i < n; i++) { const lx = -w / 2 + .3 + (i + .5) * (w - .6) / n, [wx, wz] = s3L2W(x, z, ry, lx, .1); s3Seat(Wd, wx, wz, ry, .5, { place }); }
  return g;
}
function s3CutPine(K, p, x, z, s = 1, snow = false) {
  const g = K.grp(p, x, 0, z), r = rng(s3hash(`pine${x.toFixed(1)},${z.toFixed(1)}`)), dark = pick2(['#2f4a3a', '#2a4434', '#35503e'], s3hash(x + ',' + z));
  K.cyl(g, '#4a3628', .12 * s, 1.2 * s, 0, .6 * s, 0, 6);
  for (let i = 0; i < 4; i++) { const rr = (1.25 - i * .27) * s, hh = 1.4 * s, y = (1.2 + i * .78) * s; K.cone(g, dark, rr, hh, 0, y, 0, 8); if (snow) K.cone(g, '#f2f5f8', rr * .78, hh * .42, 0, y + hh * .32, 0, 8); }
  g.rotation.y = r() * TAU; s3Bake(K, g); s3Reg(K.Wd, g, { solid: false }); s3SetSway(K, g, .01, 4.2); return g;
}
function s3CutRoundTree(K, p, x, z, s = 1, col) {
  const g = K.grp(p, x, 0, z), r = rng(s3hash(`rt${x.toFixed(1)},${z.toFixed(1)}`)), c = col || pick2(['#4a6a3a', '#56763e', '#3f5e34', '#6a7a3a'], s3hash(x + '/' + z));
  K.cyl(g, '#4a3a2e', .16 * s, 2.2 * s, 0, 1.1 * s, 0, 7);
  for (let k = 0; k < 5; k++) K.ico(g, k % 2 ? c : s3mix(c, '#000000', .1), (.9 + r() * .5) * s, (r() - .5) * 1.4 * s, (2.6 + r() * 1.2) * s, (r() - .5) * 1.4 * s);
  s3Bake(K, g); s3Reg(K.Wd, g, { solid: false }); s3SetSway(K, g, .012, 4.6); return g;
}
// a painted view for big windows: sky, layered snowy mountains, pines, a lake. 1024 px wide (fine steps under the nearest
// filter, not staircase blocks). layer 'far' = sky and far peaks, 'mid' = near ridge, lake and pines on a clear sky (parallax).
function s3CutViewTex(K, kind, layer) {
  const Wd = K.Wd, key = kind + (layer ? '|' + layer : ''); Wd.cutView = Wd.cutView || {}; if (Wd.cutView[key]) return Wd.cutView[key];
  const r = rng(s3hash(kind) + 5), night = Wd.tod.stars, W0 = 1024, H0 = 512;
  return (Wd.cutView[key] = s3SetCanvas(K, W0, H0, (g, w, h) => {
    const sky = layer !== 'mid', lakeK = kind === 'lake' || kind === 'mountains', farOnly = layer === 'far';
    if (sky) { const gr = g.createLinearGradient(0, 0, 0, h * .62); gr.addColorStop(0, night ? '#1a2238' : '#8fb0c8'); gr.addColorStop(1, night ? '#2a3350' : '#e2e8ea'); g.fillStyle = gr; g.fillRect(0, 0, w, h);
      if (!night) { g.fillStyle = 'rgba(255,255,255,.55)'; for (let i = 0; i < 7; i++) { const cx = r() * w, cy = h * (.08 + r() * .22), cw = 60 + r() * 110; for (let j = 0; j < 5; j++) { g.beginPath(); g.ellipse(cx + (j - 2) * cw * .22, cy + (j % 2) * 4, cw * (.22 + r() * .12), 7 + r() * 6, 0, 0, TAU); g.fill(); } } } }
    const prof = (x, base, amp, seed) => base - amp * (.55 + .3 * Math.sin(x / w * TAU * 1.3 + seed) * Math.sin(x / w * TAU * 2.7 + seed * 3) + .12 * Math.sin(x / w * TAU * 7.1 + seed * 5) + .05 * Math.sin(x / w * TAU * 17 + seed));
    const ridge = (base, amp, col, snow, seed) => {
      const pts = []; for (let x = -2; x <= w + 2; x += 2) pts.push([x, prof(x, base, amp, seed)]);
      const path = () => { g.beginPath(); g.moveTo(-2, h); pts.forEach(([x, y]) => g.lineTo(x, y)); g.lineTo(w + 2, h); g.closePath(); };
      path(); const gr = g.createLinearGradient(0, base - amp, 0, base + 20); gr.addColorStop(0, s3mix(col, '#ffffff', .08)); gr.addColorStop(1, s3dark(col, .12)); g.fillStyle = gr; g.fill();
      if (snow) { g.save(); path(); g.clip(); g.fillStyle = night ? '#9aa8c0' : '#f2f5f8'; const sl = base - amp * .62; g.beginPath(); g.moveTo(-2, sl);
        for (let x = -2; x <= w + 2; x += 6) g.lineTo(x, sl + 10 * Math.sin(x * .09 + seed) + 6 * Math.sin(x * .23 + seed * 2)); g.lineTo(w + 2, 0); g.lineTo(-2, 0); g.closePath(); g.fill();
        g.fillStyle = 'rgba(60,80,110,.18)'; for (let x = 0; x < w; x += 24) { const y0 = prof(x, base, amp, seed); g.beginPath(); g.moveTo(x, y0); g.lineTo(x + 10, sl + 14); g.lineTo(x + 4, sl + 14); g.closePath(); g.fill(); } g.restore(); }
    };
    if (layer !== 'mid') ridge(h * .56, h * .4, night ? '#3a4560' : '#8796aa', true, 1.3);
    if (!farOnly) {
      ridge(h * .66, h * .2, night ? '#283048' : '#5e7186', kind !== 'lake', 2.1);
      if (lakeK) { const lg = g.createLinearGradient(0, h * .7, 0, h); lg.addColorStop(0, night ? '#22304a' : '#8aa4b8'); lg.addColorStop(1, night ? '#162036' : '#5f7d94'); g.fillStyle = lg; g.fillRect(0, h * .7, w, h * .3);
        g.fillStyle = night ? 'rgba(160,180,220,.25)' : 'rgba(255,255,255,.35)'; for (let i = 0; i < 70; i++) g.fillRect(r() * w, h * .72 + r() * h * .26, 12 + r() * 40, 1); }
      const yb = lakeK ? h * .72 : h * .82;
      for (let row = 0; row < 2; row++) { g.fillStyle = night ? (row ? '#10161e' : '#18202a') : (row ? '#26392c' : '#34503e');
        for (let x = -6; x < w + 6; x += 7 + r() * 9) { const th = (row ? 34 : 22) + r() * (row ? 30 : 18), y1 = yb + row * 6, tw = th * .28; g.beginPath(); g.moveTo(x, y1 - th); for (let k = 1; k <= 3; k++) { g.lineTo(x + tw * k / 3 + 2, y1 - th + th * k / 3.2); g.lineTo(x + tw * k / 3 * .55, y1 - th + th * k / 3.2); } g.lineTo(x + tw, y1); g.lineTo(x - tw, y1); for (let k = 3; k >= 1; k--) { g.lineTo(x - tw * k / 3 * .55, y1 - th + th * k / 3.2); g.lineTo(x - tw * k / 3 - 2, y1 - th + th * k / 3.2); } g.closePath(); g.fill(); } }
      if (!lakeK) { g.fillStyle = night ? '#1a2230' : '#6f8a5a'; g.fillRect(0, yb + 6, w, h - yb); }
    }
  }));
}
function s3CutWindowWall(K, wg, kind, x, y, w, h, o = {}) {
  if (o.parallax) {
    // a deep view: the far peaks and the near ridge / lake / pines are separate planes behind the glass, so they slide past each
    // other as the camera moves (the wall box behind the opening is hidden by the caller)
    const vg = K.grp(K.Wd.scene, wg.position.x, wg.position.y, wg.position.z, wg.rotation.y);   // its own group: not baked into the wall, not a keep-out box
    const far = K.mesh(vg, K.G.plane(), K.M('#ffffff', { map: s3CutViewTex(K, kind, 'far'), basic: true }), w * 3.6, h * 2.6, 1, x, y + h * .3, -16, { cast: false, recv: false });
    const mid = K.mesh(vg, K.G.plane(), K.M('#ffffff', { map: s3CutViewTex(K, kind, 'mid'), basic: true }), w * 1.9, h * 1.5, 1, x, y - h * .05, -4.5, { cast: false, recv: false });
    mid.material.transparent = true; mid.material.alphaTest = .5; mid.renderOrder = 1;
    [far, mid].forEach(m => { m.material.fog = false; });
  } else K.mesh(wg, K.G.plane(), K.M('#ffffff', { map: s3CutViewTex(K, kind), basic: true }), w, h, 1, x, y, .02, { cast: false, recv: false });
  const fr = o.frame || '#3a2a20', n = o.mull ?? Math.max(1, Math.round(w / 1.4));
  K.box(wg, fr, w + .16, .12, .12, x, y + h / 2, .05); K.box(wg, fr, w + .16, .14, .16, x, y - h / 2, .06);
  for (let k = 0; k <= n; k++) K.box(wg, fr, .09, h, .1, x - w / 2 + w * k / n, y, .05);
  if (o.transom) K.box(wg, fr, w, .07, .08, x, y + h * .22, .05);
}
// fire: flickering basic-colour flames (loop-safe)
function s3CutFire(K, p, x, y, z) {
  const Wd = K.Wd, g = K.grp(p, x, y, z), ms = [];
  [['#f2a23a', .16, .34, 0], ['#e8682a', .12, .26, .09], ['#f6d36a', .08, .2, -.07], ['#e8682a', .1, .22, -.14]].forEach(([c, rr, hh, dx], i) => { const m = K.cone(g, c, rr, hh, dx, hh / 2, (i % 2) * .05, 6, { basic: true, cast: false }); m.material = m.material.clone(); s3SetLive(m); ms.push(m); });
  K.box(g, '#3a2418', .6, .08, .14, 0, .02, .05); K.box(g, '#4a2e1c', .55, .08, .14, 0, .04, -.05, { ry: .3 });
  ms.forEach(m => { m.userData.sy = m.scale.y; });
  if (s3SetAmb(Wd) > 0) Wd.anims.push(t => ms.forEach((m, i) => { m.scale.y = m.userData.sy * (1 + .18 * s3SetSin(Wd, t, .37 + i * .11, i * .3) + .08 * s3SetSin(Wd, t, .23, i)); }));
  return g;
}
// baked-looking ambient occlusion: dark gradient strips on the floor and up the wall along every wall, a soft band under the
// ceiling; contact blobs under furniture; a window glow with warm light pools on the floor (cinematic sets only)
function s3CutGrad(K, key, stops, radial) {
  const Wd = K.Wd; Wd.cutGrad = Wd.cutGrad || {}; if (Wd.cutGrad[key]) return Wd.cutGrad[key];
  const tex = s3SetCanvas(K, radial ? 64 : 8, 64, (g, w, h) => { const gr = radial ? g.createRadialGradient(w / 2, h / 2, 0, w / 2, h / 2, w / 2) : g.createLinearGradient(0, 0, 0, h); stops.forEach(([o, c]) => gr.addColorStop(o, c)); g.fillStyle = gr; g.fillRect(0, 0, w, h); });
  return (Wd.cutGrad[key] = tex);
}
function s3CutShadeMat(K, tex, o = {}) {
  const T3 = K.T3, m = new T3.MeshBasicMaterial({ map: tex, transparent: true, depthWrite: false, color: new T3.Color(o.color || '#ffffff'), polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -2 });
  if (o.add) m.blending = T3.AdditiveBlending; m.userData.rxTex = 'none'; m.userData.hex = o.color || '#ffffff'; return m;
}
// a sibling of a wall group for flat dressing (occlusion strips, glow): same transform, but not part of the wall's solid /
// occluder box (a 0.9 m floor strip inside the wall group pushed the wall's keep-out box 0.9 m into the room)
function s3CutDeco(K, wg) { return wg.userData.deco || (wg.userData.deco = K.grp(K.Wd.scene, wg.position.x, wg.position.y, wg.position.z, wg.rotation.y)); }
function s3CutAO(K, sh, o = {}) {
  const dark = s3CutShadeMat(K, s3CutGrad(K, 'ao', [[0, 'rgba(0,0,0,.6)'], [.5, 'rgba(0,0,0,.18)'], [1, 'rgba(0,0,0,0)']]));
  Object.entries(sh.walls).forEach(([k, wl]) => { if (!wl) return; const len = k === 'left' || k === 'right' ? sh.d : sh.w;
    const g = s3CutDeco(K, wl.g);
    K.mesh(g, K.G.plane(), dark, len, .9, 1, 0, .045, .45, { rx: -Math.PI / 2, cast: false, recv: false });
    K.mesh(g, K.G.plane(), dark, len, .8, 1, 0, .4, .03, { rz: Math.PI, cast: false, recv: false });
    K.mesh(g, K.G.plane(), dark, len, .7, 1, 0, sh.h - .35, .03, { cast: false, recv: false }); });
}
function s3CutBlob(K, p, x, z, w, d, a = 1) {
  const m = s3CutShadeMat(K, s3CutGrad(K, 'blob', [[0, `rgba(0,0,0,${.55 * a})`], [.6, `rgba(0,0,0,${.3 * a})`], [1, 'rgba(0,0,0,0)']], true));
  K.mesh(p, K.G.plane(), m, w, d, 1, x, .048, z, { rx: -Math.PI / 2, cast: false, recv: false });
}
function s3CutGlow(K, p, x, y, z, w, h, col, pools) {
  const g = s3CutShadeMat(K, s3CutGrad(K, 'glow' + col, [[0, col], [1, 'rgba(0,0,0,0)']], true), { add: true });
  K.mesh(p, K.G.plane(), g, w * 1.3, h * 1.5, 1, x, y, z, { cast: false, recv: false });
  if (pools) { const pm = s3CutShadeMat(K, s3CutGrad(K, 'pool', [[0, 'rgba(255,214,160,.32)'], [.7, 'rgba(255,214,160,.12)'], [1, 'rgba(0,0,0,0)']], true), { add: true }); pools.forEach(([px, pz, pw, pd]) => K.mesh(p, K.G.plane(), pm, pw, pd, 1, px, .05, pz, { rx: -Math.PI / 2, cast: false, recv: false })); }
}
function s3CutFog(K, near, far, col) { const f = K.Wd.scene.fog; if (f) { f.near = near; f.far = far; if (col) f.color && f.color.set(col); } }

// ---------------- the sets ----------------
if (typeof S3SET_BUILD === 'object') {
  Object.assign(S3SET_SET_KINDS, { mountainhouse: 'mountain_house', lakehouse: 'mountain_house', chalet: 'mountain_house', cabin: 'mountain_house', skihouse: 'mountain_house', skilodge: 'mountain_house', retreat: 'mountain_house', vacationhouse: 'mountain_house',
    skislope: 'ski_slope', slope: 'ski_slope', skiresort: 'ski_slope', ski: 'ski_slope', chairlift: 'ski_slope', skiing: 'ski_slope', piste: 'ski_slope',
    golfcourse: 'golf_course', golf: 'golf_course', fairway: 'golf_course', countryclub: 'golf_course', puttinggreen: 'golf_course',
    fratliving: 'frat_living', fratroom: 'frat_living', partyroom: 'frat_living', livingroomparty: 'frat_living', frathouseinside: 'frat_living', houseparty2: 'frat_living', dormparty: 'frat_living',
    coffeehouse: 'coffee_house', coffeeshop2: 'coffee_house', espressobar: 'coffee_house', studycafe: 'coffee_house',
    stonequad: 'stone_quad', oldquad: 'stone_quad', collegequad: 'stone_quad', ivyquad: 'stone_quad', stonehall: 'stone_quad', oldmain: 'stone_quad' });
  ['mountain_house', 'frat_living', 'coffee_house'].forEach(k => S3SET_INTERIOR.add(k));

  S3SET_BUILD.mountain_house = (K, set) => {
    const { Wd, P, stand, txt } = s3SetCtx(K, set), night = Wd.tod.stars;
    const sh = s3SetShell(K, set, { w: 14, d: 11, h: 4.2, floor: '#8a6446', wall: '#b88a5e', base: '#5a3e2a' }), S = sh.S, { B, L, R, F } = sh;
    const wood = '#9a6e48', dk = '#5a3e2a', floorM = s3CutSurf(K, 'wood', '#8a6446', 9, 7), wallM = s3CutSurf(K, 'wood', '#b5875a', 7, 5.2);
    K.box(S, floorM, sh.w - .02, .02, sh.d - .02, 0, .035, 0, { cast: false });
    // timber walls (vertical boards), a beam ceiling, a window wall onto mountains and a lake
    ['left', 'right', 'front'].forEach(k => { const wl = sh.walls[k]; if (wl) K.box(wl.g, wallM, wl.len, sh.h, .04, 0, sh.h / 2, .02, { cast: false }); });
    const bw = sh.walls.back.g; K.box(bw, wallM, sh.w, .5, .04, 0, sh.h - .25, .02, { cast: false });
    // the lake view is real depth: hide the shell's solid back wall and rebuild it around the window opening
    if (bw.children[0]) bw.remove(bw.children[0]);
    K.box(bw, wallM, sh.w + .4, .32, .2, 0, .16, -.1, { cast: false }); [-1, 1].forEach(sd => K.box(bw, wallM, .6, sh.h, .2, sd * (sh.w / 2 - .1), sh.h / 2, -.1, { cast: false })); K.box(bw, wallM, sh.w + .4, .6, .2, 0, sh.h - .3, -.1, { cast: false });
    s3CutWindowWall(K, bw, 'lake', 0, 1.95, 12.6, 3.3, { mull: 7, frame: '#4a3222', transom: 1, parallax: true });
    const ceil = K.grp(Wd.scene, 0, sh.h, 0); K.box(ceil, s3CutSurf(K, 'wood', '#a0764e', 5, 14), sh.w + .4, .12, sh.d + .4, 0, .06, 0, { cast: false });
    for (let x = -6; x <= 6; x += 2) K.box(ceil, dk, .22, .3, sh.d, x, -.12, 0, { cast: false });
    K.box(ceil, dk, sh.w, .34, .3, 0, -.14, 0, { cast: false }); s3Bake(K, ceil);
    // stone fireplace on the left wall
    const lw = sh.walls.left.g, stoneM = s3CutSurf(K, 'stone', '#9a948a', 2, 4);
    K.box(lw, stoneM, 2.4, sh.h, .5, 1.5, sh.h / 2, .25); K.box(lw, '#1c1614', 1.1, .8, .2, 1.5, .55, .45, { cast: false }); K.box(lw, s3dark('#9a948a', .2), 2.6, .12, .7, 1.5, 1.2, .3);
    s3CutFire(K, lw, 1.5, .2, .42);
    // long dining table with laptops: the "relaxing trip" that became a work retreat
    const tx = -.8, tz = -1.4, tw = 3.6, tableM = s3CutSurf(K, 'wood', '#6e4a30', 1.5, 1.2);
    const T = K.grp(S, tx, 0, tz); K.box(T, tableM, tw, .08, 1.0, 0, .76, 0); [[-1, -1], [1, -1], [-1, 1], [1, 1]].forEach(([a, b]) => K.box(T, dk, .08, .72, .08, a * (tw / 2 - .15), .36, b * .38)); s3Bake(K, T);
    const scr = ['sheet', 'chart', 'sheet', 'slides', 'sheet', 'call'];
    [-1.2, 0, 1.2].forEach((dx, i) => [1, -1].forEach((sd, j) => {
      s3CutChair(K, S, tx + dx, tz + sd * .78, sd > 0 ? Math.PI : 0, wood, 'table');
      s3CutLaptop(K, S, tx + dx + (j ? .1 : -.1), .8, tz + sd * .22, sd > 0 ? Math.PI : 0, scr[(i * 2 + j) % scr.length]);
      if ((i + j) % 2) s3CutMug(K, S, tx + dx + .3, .8, tz + sd * .3, ['#e8e4dc', '#2f4a5e', '#c0453f'][i]);
    }));
    K.box(S, '#f4f2ea', .3, .005, .21, tx + .6, .805, tz - .05, { cast: false, ry: .3 }); K.box(S, '#f4f2ea', .3, .005, .21, tx + .5, .81, tz + .02, { cast: false, ry: -.2 });
    // monitor on a stand at the head of the table (a chart someone insisted on bringing)
    s3SetDisplay(K, S, 'chart', 1.1, .62, tx + tw / 2 + .6, 1.35, tz, -Math.PI / 2, { stand: .55, text: txt('screen', 'Q3 MODEL', 12) });
    // lounge: sofa, rug, coffee table with mugs and a laptop, floor lamp
    const rug = K.grp(S, 3.6, 0, 2.6); K.box(rug, s3CutSurf(K, 'rug', '#8a4a3a', 1, 1), 3.4, .02, 2.6, 0, .05, 0, { cast: false }); s3Bake(K, rug);
    s3CutSofa(K, S, 3.6, 4.0, Math.PI, '#6a6e66', 2.6, 'couch'); s3CutSofa(K, S, 5.6, 2.4, -Math.PI / 2, '#6a6e66', 1.8, 'couch');
    const ct = K.grp(S, 3.6, 0, 2.5); K.box(ct, tableM, 1.4, .06, .7, 0, .42, 0); [[-1, -1], [1, -1], [-1, 1], [1, 1]].forEach(([a, b]) => K.box(ct, dk, .06, .4, .06, a * .62, .2, b * .28)); s3Bake(K, ct);
    s3CutLaptop(K, S, 3.4, .45, 2.5, Math.PI, 'sheet'); s3CutMug(K, S, 3.95, .45, 2.4, '#e8e4dc');
    { const fl = K.grp(S, 5.8, 0, 4.3); K.cyl(fl, '#2b2630', .015, 1.6, 0, .8, 0, 6); K.cone(fl, '#e8d8b8', .2, .28, 0, 1.65, 0, 10); K.sph(fl, '#ffe2a0', .06, 0, 1.55, 0, { basic: true, cast: false }); }
    // kitchen island (right back): coffee maker, cups, a fruit bowl
    const isl = K.grp(S, 4.4, 0, -2.4); K.box(isl, s3CutSurf(K, 'wood', '#5a4030', 3, 1), 2.6, .9, .9, 0, .45, 0); K.box(isl, '#e8e4dc', 2.7, .05, 1.0, 0, .92, 0); s3Bake(K, isl);
    s3CutMug(K, S, 3.6, .95, -2.3, '#2f4a5e'); s3CutMug(K, S, 3.8, .95, -2.5, '#e8e4dc'); s3CutLaptop(K, S, 4.6, .95, -2.1, Math.PI, 'sheet');
    { const cm = K.grp(S, 5.3, .95, -2.6); K.box(cm, '#2b2630', .25, .35, .25, 0, .175, 0); K.box(cm, '#d8d8dc', .12, .1, .1, 0, .1, .12); }
    K.cyl(S, '#e8e4dc', .18, .08, 4.9, .99, -2.2, 12); [0, 1, 2].forEach(i => K.sph(S, ['#d8a03a', '#c0453f', '#8ab04a'][i], .05, 4.85 + i * .05, 1.05, -2.2 + (i % 2) * .05));
    for (let i = 0; i < 3; i++) s3SetPendant(K, S, tx - 1.2 + i * 1.2, sh.h, tz, '#2b2630');
    // luggage by the door (front left): suitcases, a ski bag, boots
    const door = K.grp(sh.walls.front.g, 4.6, 0, 0); K.box(door, s3CutSurf(K, 'wood', '#5a3e2a', 1, 3), 1.1, 2.2, .08, 0, 1.1, .05); K.box(door, '#c9b48a', .06, .06, .06, -.4, 1.05, .1);
    s3CutSuitcase(K, S, -4.8, 4.2, .3, '#2f3a4d'); s3CutSuitcase(K, S, -4.2, 4.5, -.2, '#7a2f3a', { h: .5 }); s3CutSuitcase(K, S, -5.4, 3.8, .8, '#3a3a40');
    K.box(S, '#2a4a7a', .22, 1.9, .14, -5.8, .95, 4.6, { rz: .2 });
    // a bookshelf, a plant, a deer-free antler-free wall: framed mountain photos instead
    s3SetF(K, S, 'bookshelf', L + .3, -3.2, Math.PI / 2); s3SetF(K, S, 'plant', R - .5, B + .6);
    [-1.6, 1.6].forEach(dx => { K.box(sh.walls.right.g, '#2b2630', 1.0, .7, .04, dx, 2.0, .03); K.mesh(sh.walls.right.g, K.G.plane(), K.M('#ffffff', { map: s3CutViewTex(K, 'mountains'), basic: true }), .9, .6, 1, dx, 2.0, .06, { cast: false }); });
    // dressing: an iron chandelier over the table, a second monitor, chargers and cables, notebooks, a backpack, pillows,
    // shelves of books and jars along the right wall, a stack of firewood, a side table with a lamp
    { const ch = K.grp(S, tx, sh.h - 1.05, tz); K.cyl(ch, '#2b2630', .012, 1.05, 0, .52, 0, 4); for (let i = 0; i < 12; i++) { const a = i / 12 * TAU; K.box(ch, '#2b2630', .26, .03, .03, Math.cos(a) * .5, 0, Math.sin(a) * .5, { ry: -a + Math.PI / 2 }); }
      for (let i = 0; i < 6; i++) { const a = i / 6 * TAU; K.cyl(ch, '#e8d8b8', .028, .1, Math.cos(a) * .5, .06, Math.sin(a) * .5, 6); K.sph(ch, '#ffe2a0', .035, Math.cos(a) * .5, .14, Math.sin(a) * .5, { basic: true, cast: false }); } }
    s3SetDisplay(K, S, 'sheet', .8, .48, tx - tw / 2 - .3, 1.15, tz - .3, Math.PI / 2, { stand: .38 });
    for (let i = 0; i < 5; i++) { const cx = tx - 1.3 + i * .62; K.box(S, '#18181c', .012, .012, .7, cx, .45, tz - .15, { rx: 1.2, cast: false }); K.box(S, '#18181c', .012, .012, .9, cx + .1, .015 + .045, tz + .35 + (i % 2) * .2, { ry: .4 + i * .3, cast: false }); }
    [[-1.6, .8, '#c0453f'], [.4, -.9, '#2f4a5e'], [1.1, .7, '#e0a020']].forEach(([dx, dz, cc]) => { K.box(S, cc, .21, .015, .29, tx + dx, .81, tz + dz * .4, { ry: dx, cast: false }); });
    { const bp = K.grp(S, tx + 1.9, 0, tz + 1.15, .4); K.cham(bp, '#3a4a3a', .34, .44, .2, 0, .22, 0); K.cham(bp, '#2f3d2f', .26, .16, .08, 0, .18, .13); s3Bake(K, bp); }
    [[2.6, 4.0], [3.6, 4.0], [4.6, 4.0]].forEach(([x, z], i) => K.cham(S, ['#c9b48a', '#7a2f3a', '#3a5a6a'][i], .42, .38, .12, x, .78, z - .22, { rx: -.25 }));
    { const sv = K.grp(sh.walls.right.g, 3.2, 0, .02); for (let j = 0; j < 4; j++) { K.box(sv, '#5a3e2a', 1.8, .04, .32, 0, .6 + j * .55, .16); let x = -.85; while (x < .8) { const bw = .04 + (s3hash(`b${j}${x.toFixed(2)}`) % 5) * .012, bh = .26 + (s3hash(`h${j}${x.toFixed(2)}`) % 7) * .025; K.box(sv, ['#7a2f3a', '#2f4a5e', '#c9b48a', '#3f5a3a', '#e8e4dc', '#4a3a5a'][s3hash(`c${j}${x.toFixed(2)}`) % 6], bw, bh, .22, x + bw / 2, .62 + j * .55 + bh / 2, .15, { cast: false }); x += bw + .008; if ((s3hash(`g${j}${x.toFixed(2)}`) % 9) === 0) { K.cyl(sv, '#cfd8d0', .06, .2, x + .1, .72 + j * .55, .15, 8, { cast: false }); x += .22; } } } s3Bake(K, sv); }
    { const fw = K.grp(sh.walls.left.g, -.2, 0, .25); for (let j = 0; j < 4; j++) for (let i = 0; i < 5 - (j % 2); i++) { const lg = K.cyl(fw, ['#6a4a30', '#7a5a3a', '#5a3e2a'][(i + j) % 3], .07, .5, -.3 + i * .15 + (j % 2) * .075, .08 + j * .13, 0, 7, { cast: false }); lg.rotation.x = Math.PI / 2; } s3Bake(K, fw); }
    { const st = K.grp(S, 1.9, 0, 4.3); K.box(st, tableM, .5, .55, .5, 0, .275, 0); K.cyl(st, '#2b2630', .015, .4, 0, .75, 0, 6); K.cone(st, '#e8d8b8', .17, .24, 0, 1.02, 0, 10); s3Bake(K, st); }
    // the front wall is never bare: a window onto the pines, a coat rail with jackets and a scarf, framed photos, sconces
    { const fwg = sh.walls.front.g; s3CutWindowWall(K, fwg, 'mountains', -1.2, 1.9, 3.2, 1.9, { mull: 2, frame: '#4a3222' }); K.box(fwg, '#4a3222', 3.5, .08, .3, -1.2, .92, .12);
      K.box(fwg, '#3a2a20', 1.8, .08, .08, 2.4, 1.75, .06); [['#2f3a4d', 1.8], ['#7a2f3a', 2.25], ['#c9b48a', 2.75], ['#3a4a3a', 3.1]].forEach(([cc, x], i) => { K.cham(fwg, cc, .36, .7 - i * .05, .12, x, 1.36 + i * .025, .12); K.box(fwg, s3dark(cc, .2), .1, .1, .1, x, 1.7, .1); });
      K.box(fwg, '#b8463a', .12, .8, .04, 2.05, 1.3, .2);
      [[-4.6, 2.2], [-3.6, 1.7], [-5.4, 1.6]].forEach(([x, y], i) => { K.box(fwg, '#2b2630', .62 - i * .1, .46 - i * .06, .03, x, y, .03); K.mesh(fwg, K.G.plane(), K.M('#ffffff', { map: s3CutViewTex(K, i % 2 ? 'lake' : 'mountains'), basic: true }), .54 - i * .1, .38 - i * .06, 1, x, y, .05, { cast: false }); });
      [-3.2, .6].forEach(x => { K.box(fwg, '#2b2630', .08, .2, .08, x, 2.6, .06); K.cone(fwg, '#f0e0c0', .11, .18, x, 2.78, .14, 8, { basic: true, cast: false }); }); }
    // light: the key comes in from the lake windows' side of the room; glow on the glass, warm pools on the floor, occlusion
    Wd.cutKeyDir = [.55, .62, .56];
    s3CutGlow(K, s3CutDeco(K, bw), 0, 1.95, .1, 12.6, 3.3, 'rgba(255,236,210,.16)', null);
    s3CutGlow(K, S, 0, 0, 0, 1, 1, 'rgba(0,0,0,0)', [[-3, B + 1.6, 2.4, 2.6], [0, B + 1.8, 2.6, 3], [3, B + 1.6, 2.4, 2.6]]);
    s3CutAO(K, sh);
    s3CutBlob(K, S, tx, tz, tw + 1.2, 2.6); s3CutBlob(K, S, 3.6, 4.0, 3.2, 1.6); s3CutBlob(K, S, 5.6, 2.4, 1.6, 2.4); s3CutBlob(K, S, 4.4, -2.4, 3.2, 1.6); s3CutBlob(K, S, 3.6, 2.5, 1.8, 1.1, .7);
    sh.done();
    if (Wd.scene.fog) { Wd.scene.fog.near = 30; Wd.scene.fog.far = 90; }
    Wd.scene.background = new K.T3.Color(night ? '#1c2234' : '#c9d4da');
    const tb = P('table', [tx, tz + 2.2], Math.PI, { aliases: ['laptops', 'desk', 'work', 'dining', 'spreadsheets', 'everyone', 'retreat'], r: 4, view: .25 });
    stand(tb, [[tx - 2.4, tz + .2, Math.PI / 2], [tx + 2.6, tz + .9, -Math.PI / 2 - .4], [tx - 1.8, tz + 1.6, Math.PI * .8]]);
    P('window', [0, B + 1.6], Math.PI, { aliases: ['view', 'lake', 'mountains', 'glass'], r: 3.5, view: .1 });
    P('fireplace', [L + 1.6, 1.5], -Math.PI / 2, { aliases: ['fire', 'hearth', 'stone'], view: .8 });
    P('couch', [3.6, 2.0], 0, { aliases: ['sofa', 'lounge', 'living room', 'rug', 'coffee table'], r: 3, view: -.3 });
    P('kitchen', [4.4, -1.2], Math.PI, { aliases: ['island', 'counter', 'coffee', 'mugs'], view: .3 });
    P('door', [-4.6, 3.4], 0, { aliases: ['entrance', 'luggage', 'suitcases', 'bags', 'arrive', 'entry'], r: 3, view: .4 });
    P('screen', [tx + tw / 2 - .2, tz + .9], -Math.PI / 2, { aliases: ['monitor', 'chart', 'tv'], view: .5 });
    P('speaker spot', [-3.0, 1.0], -.45, { aliases: ['center', 'middle', 'room', 'house'], r: 3 });
    return { home: [-2.4, 2.2], yaw: Math.PI, lanes: { kind: 'loop', xs: [-3, 3], zs: [1.2, 1.6], y: 0 } };
  };

  S3SET_BUILD.ski_slope = (K, set) => {
    const { Wd, P, stand, txt } = s3SetCtx(K, set), sc = Wd.scene, S = K.grp(sc), amb = s3SetAmb(Wd);
    const snowM = s3CutSurf(K, 'snow', '#eef2f6', 60, 60), slopeM = s3CutSurf(K, 'snow', '#e6ecf2', 20, 40);
    K.box(S, snowM, 400, .1, 400, 0, -.05, 0, { cast: false });
    // the slope rises behind (−z), a groomed run between the trees
    const sl = K.grp(S, 0, 0, -10); sl.rotation.x = .22; K.box(sl, slopeM, 60, .2, 90, 0, -.1, -45, { cast: false });
    // distant peaks
    for (let i = 0; i < 9; i++) { const x = -90 + i * 22 + (i % 2) * 6, h = 40 + (i * 37 % 25); K.cone(S, '#b8c4d0', 22, h, x, h / 2 - 4, -150 - (i % 3) * 15, 7, { basic: true, cast: false, recv: false }); K.cone(S, '#f4f6f8', 9, h * .42, x, h - 4 - h * .21, -150 - (i % 3) * 15 + 1, 7, { basic: true, cast: false, recv: false }); }
    // pines along both sides of the run, a few in front
    const r = rng(Wd.seed * 17 + 3);
    for (let i = 0; i < 60; i++) { const sd = i % 2 ? 1 : -1, z = 8 - i * 1.6 - r() * 2, x = sd * (9 + r() * 14); const y = z < -10 ? Math.tan(.22) * (-10 - z) : 0; const g = s3CutPine(K, S, x, z, .9 + r() * .9, true); g.position.y = y; }
    for (let i = 0; i < 6; i++) s3CutPine(K, S, -14 + i * 5.5 + r() * 2, 14 + r() * 4, 1 + r() * .4, true);
    // chairlift: towers up the slope, two cables, chairs that travel; one chair parked low at the loading ramp (sittable)
    const lx = 4.2, z0 = 2, z1 = -70, H0 = 4.2, yAt = z => (z < -10 ? Math.tan(.22) * (-10 - z) : 0);
    for (let z = z0 - 6; z > z1; z -= 14) { const y = yAt(z), tg = K.grp(S, lx, y, z); K.cyl(tg, '#6a7078', .22, H0 + 2.6, 0, (H0 + 2.6) / 2, 0, 8); K.box(tg, '#6a7078', 3.2, .2, .3, 0, H0 + 2.4, 0); [-1.3, 1.3].forEach(sx => K.cyl(tg, '#2b2630', .12, .12, sx, H0 + 2.25, 0, 8)); s3Bake(K, tg); s3Reg(Wd, tg, { solid: false }); }
    const cab = (sx) => { const len = Math.hypot(z1 - z0, yAt(z1) - yAt(z0)) + 2, m = K.box(S, '#1f1f24', .04, .04, len, lx + sx, 0, 0, { cast: false }); const zc = (z0 + z1) / 2; m.position.set(lx + sx, (yAt(z0) + yAt(z1)) / 2 + H0 + 2.2, zc); m.rotation.x = Math.atan2(yAt(z1) - yAt(z0), -(z1 - z0)); };
    cab(-1.3); cab(1.3);
    const chair = (p, cushion) => { const g = K.grp(p); K.box(g, '#2b2630', .05, 2.0, .05, 0, -1.0, 0); K.box(g, cushion, 1.5, .1, .5, 0, -2.05, .08); K.box(g, cushion, 1.5, .55, .08, 0, -1.8, -.16); K.box(g, '#2b2630', 1.5, .04, .04, 0, -1.55, .42); [-.75, .75].forEach(sx => K.box(g, '#2b2630', .04, .5, .04, sx, -1.8, .3)); return g; };
    const nCh = 10, chairs = [];
    for (let i = 0; i < nCh; i++) { const sx = i % 2 ? 1.3 : -1.3, g = chair(S, i % 3 ? '#2f4a7a' : '#7a2f3a'); s3SetLive(g); chairs.push({ g, sx, ph: i / nCh }); }
    const place = (c, u) => { const up = c.sx > 0, z = up ? lerp(z0, z1, u) : lerp(z1, z0, u); c.g.position.set(lx + c.sx, yAt(z) + H0 + 2.2, z); c.g.rotation.y = up ? Math.PI : 0; };
    chairs.forEach(c => place(c, c.ph));
    if (amb > 0) Wd.anims.push(t => chairs.forEach(c => place(c, s3SetU(Wd, t, 60, c.ph))));
    // loading station with a parked chair (seat height 0.5 m on a low platform)
    const st = K.grp(S, lx, 0, z0 + 3); K.box(st, '#6a7078', 4.4, .3, 3, 0, .15, 0); K.box(st, s3CutSurf(K, 'wood', '#6e5040', 3, 1), 4.4, 3.4, .3, 0, 1.7, -1.6); K.box(st, '#7a2f3a', 4.8, .3, 3.4, 0, 3.5, 0); s3Bake(K, st); s3Reg(Wd, st, { solid: false });
    const parked = chair(S, '#2f4a7a'); parked.position.set(lx - 1.3, 2.55, z0 + 1.2); parked.rotation.y = 0;
    s3Seat(Wd, lx - 1.3 - .35, z0 + 1.28, 0, .5, { place: 'chairlift' }); s3Seat(Wd, lx - 1.3 + .35, z0 + 1.28, 0, .5, { place: 'chairlift' });
    // lodge: an A-frame with warm windows, a deck, skis in a rack
    const lg = K.grp(S, -9, 0, 6, .5), woodM = s3CutSurf(K, 'wood', '#7a5434', 3, 2);
    K.box(lg, woodM, 8, 3.2, 6, 0, 1.6, 0); K.mesh(lg, K.G.prism(), '#e8ecf0', 9, 3.6, 6.6, 0, 3.2, 0);
    for (let i = 0; i < 3; i++) K.box(lg, Wd.lit > .2 ? '#ffd98a' : '#3a4a5a', 1.3, 1.2, .06, -2.5 + i * 2.5, 1.7, 3.02, { basic: Wd.lit > .2, cast: false });
    K.box(lg, s3CutSurf(K, 'wood', '#5a3e2a', 4, 1), 9, .2, 2.2, 0, .5, 4.1); s3Bake(K, lg); s3Reg(Wd, lg);
    const rack = K.grp(S, -4.6, 0, 8.6, .5); K.box(rack, '#5a3e2a', 3, .1, .1, 0, 1.2, 0); for (let i = 0; i < 8; i++) K.box(rack, pick2(['#c0392b', '#2a6fb0', '#e0a020', '#2b2630'], i), .08, 1.7, .03, -1.3 + i * .37, .85, .08, { rz: .05 }); s3Bake(K, rack);
    // distant skiers coming down the run (loop-safe), a snowcat track, a patrol hut
    { const sk = []; for (let i = 0; i < 9; i++) { const g = K.grp(S); K.box(g, pick2(['#c0392b', '#2a6fb0', '#e0a020', '#2f2f36', '#1f7a6a'], i), .35, .6, .25, 0, .75, 0); K.box(g, '#2b2630', .3, .45, .2, 0, .25, 0); K.sph(g, '#e0c0a0', .12, 0, 1.18, 0); K.box(g, '#2b2630', .08, .04, 1.6, -.12, .02, 0); K.box(g, '#2b2630', .08, .04, 1.6, .12, .02, 0); s3SetLive(g); sk.push({ g, ph: i / 9, x0: -6 + (i * 37 % 12), sw: 2 + (i % 3) }); }
      const pl = (c, u) => { const z = lerp(-70, -6, u), x = c.x0 + Math.sin(u * TAU * 3 + c.ph * 9) * c.sw; c.g.position.set(x, z < -10 ? Math.tan(.22) * (-10 - z) : 0, z); c.g.rotation.y = Math.cos(u * TAU * 3 + c.ph * 9) * .6; };
      sk.forEach(c => pl(c, c.ph)); if (amb > 0) Wd.anims.push(t => sk.forEach(c => pl(c, s3SetU(Wd, t, 40, c.ph)))); }
    { const ph = K.grp(S, 12, 0, -2, -.6); K.box(ph, s3CutSurf(K, 'wood', '#7a2f2a', 2, 1), 3, 2.6, 2.4, 0, 1.3, 0); K.mesh(ph, K.G.prism(), '#eef2f6', 3.4, 1, 2.8, 0, 2.6, 0); K.box(ph, '#f4f2ea', 1.2, .5, .05, 0, 2, 1.21, { cast: false }); s3Bake(K, ph); s3Reg(Wd, ph); }
    // orange safety net, trail sign (plain text)
    for (let i = 0; i < 8; i++) K.box(S, '#e8762a', .06, 1.1, .06, 9 + i * 1.6, .55, 4 - i * .4);
    K.box(S, '#e8762a', 12.5, .5, .02, 14.6, .8, 2.6, { ry: .25, cast: false });
    K.box(S, '#5a3e2a', .1, 2, .1, 1.5, 1, 7); K.sign(S, txt('sign', 'EASY STREET', 14), 1.3, .4, 1.5, 1.9, 7.07, { bg: '#2f7a4a', fg: '#ffffff', size: .55 });
    // falling snow flecks drifting (cheap, loop-safe)
    if (amb > 0 && set.weather !== 'clear') { const n = 160, geo = K.G.box(), m = new K.T3.InstancedMesh(geo, K.M('#ffffff', { basic: true }), n), mx = new K.T3.Matrix4(), rr = rng(9); const seeds = Array.from({ length: n }, () => [rr() * 30 - 15, rr() * 12, rr() * 30 - 15, rr()]); s3SetLive(m); m.userData.rxSkip = 0; S.add(m);
      Wd.anims.push(t => { seeds.forEach(([x, y, z, ph], i) => { const u = s3SetU(Wd, t, 8, ph), yy = ((y - u * 12) % 12 + 12) % 12; mx.makeScale(.03, .03, .03).setPosition(x + Math.sin(TAU * u + i) * .4, yy, z); m.setMatrixAt(i, mx); }); m.instanceMatrix.needsUpdate = true; }); }
    if (sc.fog) { sc.fog.near = 18; sc.fog.far = 95; sc.fog.color && sc.fog.color.set('#d8e0e8'); }
    sc.background = new K.T3.Color(Wd.tod.stars ? '#1c2234' : '#d3dce4');
    Wd.groundY = (x, z) => (z < -10 ? Math.tan(.22) * (-10 - z) : 0);
    P('chairlift', [lx - 1.3, z0 + 4.2], Math.PI, { aliases: ['lift', 'chair', 'loading', 'ride'], r: 3, view: .2 });
    const sp = P('slope', [0, -2], Math.PI, { aliases: ['run', 'piste', 'mountain', 'snow', 'hill', 'ski', 'skiing'], r: 6, view: .1 });
    stand(sp, [[-2, 1, Math.PI], [1.5, -.5, Math.PI * .9], [-3.5, -3, Math.PI], [2.5, 3, -Math.PI / 2], [-1, 4, 0], [5.5, 7, Math.PI]]);
    P('lodge', [-6.5, 10.5], -Math.PI / 2 - .5, { aliases: ['cabin', 'deck', 'base'], r: 4, view: .5 });
    P('ski rack', [-4.6, 9.6], Math.PI, { aliases: ['rack', 'skis'] });
    P('trees', [-9, -4], Math.PI / 2, { aliases: ['pines', 'forest', 'woods'], r: 4 });
    return { home: [0, 4], yaw: Math.PI, lanes: { kind: 'loop', xs: [-5, 2], zs: [2.5, 3.5], y: 0 } };
  };

  S3SET_BUILD.golf_course = (K, set) => {
    const { Wd, P, stand, txt } = s3SetCtx(K, set), sc = Wd.scene, S = K.grp(sc), amb = s3SetAmb(Wd);
    K.box(S, s3CutSurf(K, 'grass', '#5a7a3e', 80, 80), 400, .1, 400, 0, -.05, 0, { cast: false });
    const fw = K.grp(S, 0, 0, -20); K.box(fw, s3CutSurf(K, 'stripes', '#76a04a', 4, 18), 22, .02, 70, 0, .01, 0, { cast: false }); s3Bake(K, fw);
    // green with a pin and a waving flag
    const gr = K.grp(S, 2, 0, -40); K.mesh(gr, K.G.circ(28), s3CutSurf(K, 'grass', '#86b452', 6, 6), 16, 13, 1, 0, .025, 0, { rx: -Math.PI / 2, cast: false }); K.mesh(gr, K.G.circ(12), '#1f1f24', .14, .14, 1, 1, .03, 0, { rx: -Math.PI / 2, cast: false });
    K.cyl(gr, '#f4f2ea', .02, 2.2, 1, 1.1, 0, 6); const flag = K.grp(gr, 1, 1.95, 0); K.box(flag, '#d4382e', .55, .34, .01, .28, 0, 0, { cast: false }); s3SetLive(flag);
    if (amb > 0) Wd.anims.push(t => { flag.rotation.y = .3 * s3SetSin(Wd, t, 1.7); flag.scale.x = 1 + .06 * s3SetSin(Wd, t, .9, .3); });
    // bunker and pond
    K.mesh(S, K.G.circ(20), s3CutSurf(K, 'sand', '#d8c49a', 3, 3), 7, 3.6, 1, -5, .03, -30, { rx: -Math.PI / 2, cast: false });
    const pond = K.mesh(S, K.G.circ(24), s3CutSurf(K, 'water', '#5f7f8a', 4, 3), 14, 7, 1, 11, .03, -12, { rx: -Math.PI / 2, cast: false, basic: false });
    K.mesh(S, K.G.ring(.92, 24), '#4a6a3a', 14.6, 7.4, 1, 11, .035, -12, { rx: -Math.PI / 2, cast: false });
    // tee box with markers, a bench and a ball washer
    K.box(S, s3CutSurf(K, 'stripes', '#7aa64c', 2, 2), 5, .06, 4, 0, .03, 6, { cast: false }); [-1, 1].forEach(sd => K.sph(S, '#f4f2ea', .08, sd * 1.2, .1, 5));
    s3Bench(K, S, -3.6, 7.4, Math.PI / 2); K.box(S, '#2b2630', .06, .9, .06, 3.2, .45, 6.4); K.box(S, '#2f5a3a', .22, .3, .16, 3.2, .95, 6.4);
    // trees: rows of rounds and pines, morning haze
    const r = rng(Wd.seed * 23 + 1);
    for (let i = 0; i < 26; i++) { const sd = i % 2 ? 1 : -1, z = 12 - i * 3.6, x = sd * (13 + r() * 8); if (r() < .6) s3CutRoundTree(K, S, x, z, .9 + r() * .5); else s3CutPine(K, S, x, z, 1 + r() * .5); }
    for (let i = 0; i < 12; i++) s3CutRoundTree(K, S, -40 + i * 7 + r() * 3, -75 - r() * 6, 1.2 + r() * .4, '#5a6e4a');
    // clubhouse in the distance (plain, white with a dark roof)
    const ch = K.grp(S, -26, 0, -26, .6); K.box(ch, s3CutSurf(K, 'plaster', '#ece8de', 3, 1), 14, 4, 8, 0, 2, 0); K.mesh(ch, K.G.prism(), '#3a3f48', 15, 2.4, 9, 0, 4, 0); for (let i = 0; i < 5; i++) K.box(ch, '#4a5a68', 1.2, 1.6, .06, -5 + i * 2.5, 2, 4.03, { cast: false }); s3Bake(K, ch); s3Reg(Wd, ch);
    // golf carts: one by the tee (sittable), one on the path
    const cart = (x, z, ry, col, sit) => {
      const g = K.grp(S, x, 0, z, ry), body = s3CutM(K, col), dk = '#2b2630';
      K.cham(g, body, 1.2, .5, 2.3, 0, .55, 0); K.box(g, dk, 1.1, .12, .9, 0, .86, .15); K.box(g, s3dark(col, .1), 1.1, .5, .12, 0, 1.12, -.25);
      [[-.55, .9], [.55, .9], [-.55, -1.0], [.55, -1.0]].forEach(([a, b]) => K.box(g, dk, .05, 1.35, .05, a, 1.55, b));
      K.box(g, col, 1.3, .06, 2.2, 0, 2.24, 0); K.mesh(g, K.G.box(), s3SetGlass(K, '#cfe0ea', .3), 1.1, .6, .03, 0, 1.75, .92, { cast: false, rx: -.1 });
      [[-.58, .3, .75], [.58, .3, .75], [-.58, .3, -.75], [.58, .3, -.75]].forEach(([a, y, b]) => { const w = K.cyl(g, '#1f1f24', .26, .18, a, y, b, 12); w.rotation.z = Math.PI / 2; });
      const bag = K.grp(g, 0, .7, -1.05); K.cyl(bag, '#2f4a7a', .16, .9, 0, .4, 0, 10).rotation.x = -.25; for (let i = 0; i < 4; i++) K.cyl(bag, '#c9ccd2', .02, .35, -.06 + i * .04, .95, -.1, 6);
      s3Bake(K, g); s3Reg(Wd, g, { solid: false, occ: !sit });   // a rider sits inside the box: never hide the cart for them
      if (sit) { [-.28, .28].forEach(lx => { const [wx, wz] = s3L2W(x, z, ry, lx, .05); s3Seat(Wd, wx, wz, ry, .82, { place: 'cart' }); }); }
      return g;
    };
    cart(3.2, 9.2, Math.PI * .92, '#f2f0ea', true); cart(-8, -6, .2, '#e8e4dc', false); cart(-9.4, -2.4, .3, '#f2f0ea', false);
    // golf bags on stands by the tee, a second flag, a starter's hut, trees behind the tee, a yardage post, a rake in the bunker
    [[2.4, 4.4, '#2f4a7a'], [-2.6, 5.0, '#7a2f3a'], [5.4, 6.0, '#2b2630']].forEach(([x, z, cc], i) => { const bg = K.grp(S, x, 0, z, i); K.cyl(bg, cc, .14, .85, 0, .5, 0, 10).rotation.x = .25; K.cyl(bg, '#f4f2ea', .145, .06, 0, .9, .1, 10).rotation.x = .25; for (let j = 0; j < 5; j++) K.cyl(bg, '#c9ccd2', .015, .4, -.06 + j * .03, 1.05, .14, 5); K.box(bg, '#2b2630', .02, .6, .02, -.12, .3, -.2, { rx: -.35 }); K.box(bg, '#2b2630', .02, .6, .02, .12, .3, -.2, { rx: -.35 }); s3Bake(K, bg); });
    { const g2 = K.grp(S, -12, 0, -52); K.mesh(g2, K.G.circ(24), s3CutSurf(K, 'grass', '#86b452', 4, 4), 10, 8, 1, 0, .025, 0, { rx: -Math.PI / 2, cast: false }); K.cyl(g2, '#f4f2ea', .02, 2.2, 0, 1.1, 0, 6); K.box(g2, '#e0a020', .5, .32, .01, .25, 1.95, 0, { cast: false }); }
    { const hut = K.grp(S, -6.5, 0, 9.5, .4); K.box(hut, s3CutSurf(K, 'wood', '#e8e4dc', 2, 1), 2.4, 2.4, 2, 0, 1.2, 0); K.mesh(hut, K.G.prism(), '#3a5a3a', 2.8, .8, 2.4, 0, 2.4, 0); K.box(hut, '#3a4a5a', 1.2, .7, .05, 0, 1.5, 1.01, { cast: false }); s3Bake(K, hut); s3Reg(Wd, hut); }
    for (let i = 0; i < 10; i++) { const x = -18 + i * 4 + r() * 2, z = 16 + r() * 6; if (r() < .5) s3CutRoundTree(K, S, x, z, 1 + r() * .4); else s3CutPine(K, S, x, z, 1 + r() * .4); }
    K.box(S, '#f4f2ea', .1, .7, .1, -2.2, .35, -8); K.box(S, '#c0392b', .14, .14, .14, -2.2, .74, -8);
    K.box(S, s3CutSurf(K, 'paving', '#a8a49a', 2, 30), 2.4, .03, 60, -7.5, .02, -12, { cast: false, ry: .12 });
    if (sc.fog) { sc.fog.near = 22; sc.fog.far = 110; sc.fog.color && sc.fog.color.set('#c8d2c8'); }
    sc.background = new K.T3.Color(Wd.tod.stars ? '#1c2234' : '#c9d3cc');
    P('cart', [3.6, 7.6], Math.PI * .92 + Math.PI, { aliases: ['golfcart', 'buggy', 'golf cart'], r: 3, view: .2 });
    const tee = P('tee', [0, 4.6], Math.PI, { aliases: ['teebox', 'drive', 'swing', 'course', 'golf'], r: 4, view: .1 });
    stand(tee, [[-1.6, 5.4, Math.PI], [1.8, 5.6, Math.PI], [-2.8, 7.4, Math.PI / 2], [4.6, 7.2, -Math.PI / 2]]);
    P('green', [1.4, -35], Math.PI, { aliases: ['flag', 'hole', 'putt', 'pin'], r: 6 });
    P('pond', [6, -9], Math.PI / 2, { aliases: ['water', 'lake', 'hazard'], r: 5 });
    P('bunker', [-4, -27], Math.PI, { aliases: ['sand', 'trap'], r: 4 });
    P('clubhouse', [-20, -20], -Math.PI / 2, { aliases: ['club', 'house'], r: 8 });
    P('bench', [-3.6, 7.4], -Math.PI / 2, { aliases: ['seat'] });
    return { home: [0, 3.6], yaw: Math.PI, lanes: { kind: 'loop', xs: [-6, -5], zs: [6, -20], y: 0 } };
  };

  S3SET_BUILD.frat_living = (K, set) => {
    const { Wd, P, stand, lines, txt } = s3SetCtx(K, set), amb = s3SetAmb(Wd);
    const sh = s3SetShell(K, set, { w: 12, d: 10, h: 3.0, floor: '#6a5a4a', wall: '#c8c0ae', base: '#4a3a2e' }), S = sh.S, { B, L, R, F } = sh;
    K.box(S, s3CutSurf(K, 'carpet', '#6a5e52', 6, 5), sh.w - .02, .02, sh.d - .02, 0, .035, 0, { cast: false });
    ['back', 'left', 'right', 'front'].forEach(k => { const wl = sh.walls[k]; if (!wl) return; K.box(wl.g, s3CutSurf(K, 'plaster', '#c8c0ae', 3, 1), wl.len, sh.h, .03, 0, sh.h / 2, .015, { cast: false }); K.box(wl.g, s3CutSurf(K, 'wood', '#6a4a32', wl.len / 1.2, 1), wl.len, .9, .05, 0, .45, .03, { cast: false }); });
    const bw = sh.walls.back.g, lw = sh.walls.left.g;
    // posters (plain text only), a banner, a window at night
    const pst = lines('posters', ['CLASS OF SOMETIME', 'NO SLEEP CLUB', 'ORGO? NO'], 3, 18);
    pst.forEach((s, i) => K.sign(bw, s, 1.1, .75, -4 + i * 1.6, 1.9, .05, { bg: ['#2f3a4d', '#7a2f3a', '#e0a020'][i % 3], fg: '#f4f2ea', size: .32 }));
    K.sign(bw, txt('banner', 'WELCOME BACK', 20), 3.4, .5, 2.8, 2.55, .05, { bg: '#f4f2ea', fg: '#2f4a7a', size: .55 });
    s3SetViewWin(K, lw, 'night', 0, 1.7, 2.4, 1.4, { frame: '#e8e4dc' });
    // couch, TV with a game paused, coffee table with cans (plain), a desk where someone is studying
    s3CutSofa(K, S, -2.6, 3.0, Math.PI, '#4a4f5a', 2.6, 'couch');
    const tv = K.grp(S, -2.6, 0, B + .5); K.box(tv, '#2b2630', 2.0, .5, .5, 0, .25, 0); s3SetDisplay(K, tv, 'sky', 1.7, .95, 0, 1.15, .05, 0); s3Bake(K, tv);
    const ct = K.grp(S, -2.6, 0, 1.7); K.box(ct, '#5a4030', 1.2, .05, .6, 0, .4, 0); K.box(ct, '#5a4030', 1.1, .38, .5, 0, .2, 0); s3Bake(K, ct);
    for (let i = 0; i < 5; i++) K.cyl(S, ['#c0392b', '#c9ccd2', '#2f4a7a'][i % 3], .033, .12, -3.0 + i * .2, .48, 1.6 + (i % 2) * .15, 8);
    // pong table with a triangle of red cups at each end
    const pt = K.grp(S, 2.6, 0, -.4, Math.PI / 2); K.box(pt, s3CutSurf(K, 'wood', '#d8c8a8', 4, 1), 2.4, .05, .62, 0, .74, 0); [-1.05, 1.05].forEach(a => [-.25, .25].forEach(b => K.box(pt, '#3a3a40', .04, .72, .04, a, .36, b))); s3Bake(K, pt);
    [-1, 1].forEach(sd => { let k = 0; for (let row = 0; row < 4; row++) for (let c = 0; c <= row; c++) { s3CutCup(K, S, 2.6 + (c - row / 2) * .085, .765, -.4 + sd * (1.05 - row * .075), '#c0392b'); k++; } });
    // kitchen counter (right back) with cups, pizza boxes, a speaker tower pulsing
    const kc = K.grp(S, 4.4, 0, B + .45); K.box(kc, '#5a4a3e', 3, .9, .7, 0, .45, 0); K.box(kc, '#d8d2c4', 3.1, .05, .75, 0, .92, 0); s3Bake(K, kc);
    for (let i = 0; i < 8; i++) s3CutCup(K, S, 3.2 + i * .28, .95, B + .4 + (i % 2) * .12, '#c0392b');
    [0, 1, 2].forEach(i => K.box(S, '#d8c49a', .45, .05, .45, 5.4, .97 + i * .055, B + .5, { ry: i * .2 }));
    const spk = K.grp(S, R - .5, 0, 1.2); K.box(spk, '#1f1f24', .5, 1.1, .45, 0, .55, 0); const cone = K.cyl(spk, '#3a3a40', .17, .04, 0, .4, .23, 12); cone.rotation.x = Math.PI / 2; s3SetLive(cone);
    if (amb > 0) Wd.anims.push(t => { const b = Math.max(0, s3SetSin(Wd, t, .5)); cone.scale.set(1 + .06 * b, 1, 1 + .06 * b); });
    // desk with a laptop and a lamp (the one person studying)
    const dsk = K.grp(S, L + .6, 0, -2.6, Math.PI / 2); K.box(dsk, '#7a5a3e', 1.3, .05, .65, 0, .74, 0); [[-.6, -.28], [.6, -.28], [-.6, .28], [.6, .28]].forEach(([a, b]) => K.box(dsk, '#4a3a2e', .04, .72, .04, a, .36, b)); s3Bake(K, dsk);
    s3CutLaptop(K, S, L + .7, .77, -2.6, Math.PI / 2, 'flash'); { const lp = K.grp(S, L + .45, .77, -3.1); K.cyl(lp, '#2b2630', .01, .35, 0, .17, 0, 6); K.cone(lp, '#e0a020', .09, .12, .04, .36, 0, 8); K.sph(lp, '#ffe2a0', .03, .05, .31, 0, { basic: true, cast: false }); }
    s3CutChair(K, S, L + 1.2, -2.6, -Math.PI / 2, '#3a3a40', 'desk');
    // string lights along the ceiling edges (flicker), a dim warm wash
    const bulbs = [], bm = ['#ffd27a', '#ff8a6a', '#8ad0ff', '#b6ff8a'].map(c => { const m = new K.T3.MeshBasicMaterial({ color: new K.T3.Color(c) }); return m; });
    for (let i = 0; i < 28; i++) { const u = i / 27, x = L + .3 + u * (sh.w - .6), y = sh.h - .25 - .12 * Math.sin(Math.PI * ((u * 4) % 1)); const b = K.mesh(S, K.G.sph(6), bm[i % 4], .07, .07, .07, x, y, B + .3, { cast: false }); bulbs.push(b); }
    if (amb > 0) Wd.anims.push(t => bm.forEach((m, i) => m.color.setScalar(1).multiplyScalar(.75 + .25 * Math.max(0, s3SetSin(Wd, t, .8, i * .25)))));
    // a ceiling, and dressing on every wall: shelves with bottles and trophies, jackets on hooks, a dartboard, a bean bag,
    // a second couch, pizza boxes, a recycling bin of cans, a rug under the coffee table
    { const cl = K.grp(Wd.scene, 0, sh.h, 0); K.box(cl, s3CutSurf(K, 'plaster', '#d8d2c4', 4, 4), sh.w + .4, .1, sh.d + .4, 0, .05, 0, { cast: false }); for (let x = -4; x <= 4; x += 4) K.box(cl, '#4a3a2e', .14, .16, sh.d, x, -.08, 0, { cast: false }); s3Bake(K, cl); }
    { const fw = sh.walls.front.g; for (let j = 0; j < 3; j++) { K.box(fw, '#5a4030', 2.2, .04, .26, -2.6, 1.2 + j * .5, .14); for (let i = 0; i < 9; i++) K.cyl(fw, ['#2f6a3a', '#7a4a2a', '#c9ccd2', '#2f4a7a'][(i + j) % 4], .035, .22 + (i % 3) * .04, -3.5 + i * .22, 1.33 + j * .5 + (i % 3) * .02, .14, 7, { cast: false }); }
      K.cyl(fw, '#e0b04a', .06, .3, -1.7, 2.37, .14, 8); K.box(fw, '#3a2a20', 1.6, .06, .06, 1.4, 1.75, .05); [['#7a2f3a', .9], ['#2f3a4d', 1.4], ['#c9b48a', 1.9]].forEach(([cc, x]) => K.cham(fw, cc, .38, .7, .12, x, 1.36, .12));
      K.cyl(fw, '#1f1f24', .3, .04, -.4, 1.7, .03, 16).rotation.x = Math.PI / 2; K.cyl(fw, '#c0392b', .2, .045, -.4, 1.7, .04, 16).rotation.x = Math.PI / 2; K.cyl(fw, '#f2efe8', .09, .05, -.4, 1.7, .05, 12).rotation.x = Math.PI / 2; }
    { const rw = sh.walls.right.g; K.sign(rw, txt('flag', 'HOUSE CUP 2ND PLACE', 22), 2.6, .7, -1.5, 2.0, .05, { bg: '#2f4a7a', fg: '#f4f2ea', size: .3 }); for (let i = 0; i < 4; i++) K.box(rw, ['#e0a020', '#c0392b', '#3a5a6a', '#e8e4dc'][i], .5, .65, .02, 1.4 + i * .6, 1.9 + (i % 2) * .15, .04, { cast: false }); }
    s3CutSofa(K, S, -5.2, .6, Math.PI / 2, '#5a3a3a', 2.0, 'couch');
    K.box(S, s3CutSurf(K, 'rug', '#3a4a6a', 1, 1), 3.2, .02, 2.4, -2.6, .05, 1.9, { cast: false });
    { const bb = K.grp(S, -.6, 0, 3.6); K.sph(bb, '#c0392b', .45, 0, .3, 0).scale.set(1, .65, 1); }
    [0, 1].forEach(i => K.box(S, '#d8c49a', .45, .05, .45, 4.8 + i * .3, .06 + i * .055, 3.6, { ry: i * .4 }));
    { const bin = K.grp(S, R - .5, 0, -1.2); K.cyl(bin, '#2f6a8a', .25, .7, 0, .35, 0, 12); for (let i = 0; i < 6; i++) K.cyl(bin, ['#c9ccd2', '#c0392b'][i % 2], .033, .12, -.1 + (i % 3) * .1, .74, -.05 + (i >> 1) * .05, 8); }
    Wd.cutKeyDir = [.45, .7, .55];
    s3CutAO(K, sh); s3CutBlob(K, S, -2.6, 3.0, 3.2, 1.4); s3CutBlob(K, S, 2.6, -.4, 1.2, 3); s3CutBlob(K, S, 4.4, B + .45, 3.4, 1.2); s3CutBlob(K, S, -5.2, .6, 1.4, 2.6); s3CutBlob(K, S, -2.6, B + .5, 2.4, .9);
    sh.done();
    if (Wd.hemi) Wd.hemi.intensity *= .8;
    P('couch', [-2.6, 1.0], 0, { aliases: ['sofa', 'tv', 'living room', 'game'], r: 3, view: -.2 });
    const pg = P('pong table', [1.2, -.4], Math.PI / 2, { aliases: ['pong', 'cups', 'table', 'game', 'party', 'everyone'], r: 3.5, view: .3 });
    stand(pg, [[2.6, -2.0, 0], [2.6, 1.3, Math.PI], [1.6, 2.2, Math.PI], [3.8, 2.4, -2.6], [.2, -2.6, .6], [-.6, 2.6, Math.PI], [4.6, -1.0, -Math.PI / 2], [-.2, -1.0, Math.PI / 2]]);
    P('kitchen', [4.4, B + 1.6], Math.PI, { aliases: ['counter', 'drinks', 'pizza', 'cups'], view: .2 });
    P('desk', [L + 1.8, -2.6], -Math.PI / 2, { aliases: ['studying', 'laptop', 'notes', 'flashcards', 'study'], r: 2.5, view: .6 });
    P('speaker', [R - 1.2, 1.2], Math.PI / 2, { aliases: ['music', 'speakers'] });
    P('door', [3, F - .8], 0, { aliases: ['entrance', 'front door', 'arrive'] });
    return { home: [0, 2.6], yaw: Math.PI, lanes: { kind: 'loop', xs: [-1, 4], zs: [2.6, 3.4], y: 0 } };
  };

  S3SET_BUILD.coffee_house = (K, set) => {
    const { Wd, P, stand, lines, txt } = s3SetCtx(K, set);
    const sh = s3SetShell(K, set, { w: 12, d: 9, h: 3.4, floor: '#6e4a30', wall: '#d8ccb8', base: '#3a2a20' }), S = sh.S, { B, L, R, F } = sh;
    K.box(S, s3CutSurf(K, 'wood', '#6e4a30', 4, 11), sh.w - .02, .02, sh.d - .02, 0, .035, 0, { cast: false });
    const bw = sh.walls.back.g; K.box(bw, s3CutSurf(K, 'brick', '#9a5a44', 6, 3), sh.w, sh.h, .04, 0, sh.h / 2, .02, { cast: false });
    ['left', 'right'].forEach(k => K.box(sh.walls[k].g, s3CutSurf(K, 'plaster', '#d8ccb8', 3, 1), sh.walls[k].len, sh.h, .03, 0, sh.h / 2, .015, { cast: false }));
    s3SetBoard(K, bw, lines('menu', ['MENU', 'DRIP 3', 'LATTE 5', 'TEA 3'], 5, 16), 2.4, 1.2, -3.4, 2.4, .06, { bg: '#2b2630', fg: '#f3f1e6', colors: ['#e0b04a', '#f3f1e6'] });
    K.sign(bw, txt('sign', 'THE DAILY CUP', 16), 3.0, .5, 1.6, 2.7, .06, { bg: '#2b2630', fg: '#e8d8b8', size: .5 });
    for (let i = 0; i < 4; i++) K.box(bw, '#3a2a20', 1.6, .04, .25, 2.8, 1.2 + i * .42, .14); for (let i = 0; i < 14; i++) s3CutMug(K, bw, 2.1 + (i % 7) * .22, 1.22 + Math.floor(i / 7) * .42, .14, ['#e8e4dc', '#2f4a5e', '#c9b48a'][i % 3]);
    // counter with an espresso machine, a pastry case, paper cups
    const ctrM = s3CutSurf(K, 'wood', '#4a3222', 4, 1); const ctr = K.grp(S, -1.6, 0, B + 1.6); K.box(ctr, ctrM, 5, 1.0, .7, 0, .5, 0); K.box(ctr, '#2b2630', 5.1, .05, .8, 0, 1.02, 0); s3Bake(K, ctr);
    s3SetF(K, S, 'espresso', -3.2, B + 1.55, 0, { y: 1.05 }); s3SetF(K, S, 'pastry', -.4, B + 1.6, 0, { y: 0 });
    for (let i = 0; i < 6; i++) s3CutCup(K, S, .6 + (i % 3) * .1, 1.05, B + 1.45 + Math.floor(i / 3) * .1, '#f4f2ea');
    // the front window onto a street (sky + skyline view band from 46c)
    s3SetViewWin(K, sh.walls.front.g, 'sky', 0, 1.6, 9, 2.2, { frame: '#2b2630', mull: 5 });
    // tables with laptops (study / work), chairs, a bench along the right wall
    const tabs = [[-3.6, 1.6, 'sheet'], [-1.0, 2.6, 'flash'], [1.6, 1.4, 'slides'], [3.8, 2.8, 'sheet'], [1.8, -.8, 'call']];
    tabs.forEach(([x, z, kind], i) => { const g = K.grp(S, x, 0, z); K.cyl(g, '#2b2630', .05, .72, 0, .36, 0, 8); K.cyl(g, '#2b2630', .3, .03, 0, .02, 0, 12); K.cyl(g, s3dark('#8a6446', .1), .42, .04, 0, .74, 0, 18); s3Bake(K, g);
      s3CutChair(K, S, x, z + .62, Math.PI, '#3a2a20', 'table'); s3CutChair(K, S, x, z - .62, 0, '#3a2a20', 'table');
      s3CutLaptop(K, S, x, .76, z + .12, Math.PI, kind); s3CutCup(K, S, x + .22, .76, z - .1, i % 2 ? '#f4f2ea' : '#e8e4dc'); });
    tabs.forEach(([x, z]) => { const pg = K.grp(S, x, sh.h, z); K.cyl(pg, '#2b2630', .008, 1.1, 0, -.55, 0, 4); K.cone(pg, '#2b2630', .13, .16, 0, -1.15, 0, 10); K.sph(pg, '#ffe2a0', .045, 0, -1.22, 0, { basic: true, cast: false }); });
    s3SetF(K, S, 'plant', R - .5, B + .5); s3SetF(K, S, 'plant', L + .5, F - .6); s3SetF(K, S, 'bookshelf', R - .3, -1.4, -Math.PI / 2);
    { const cl = K.grp(Wd.scene, 0, sh.h, 0); K.box(cl, s3CutSurf(K, 'plaster', '#3a2e28', 4, 4), sh.w + .4, .1, sh.d + .4, 0, .05, 0, { cast: false }); for (let z = -3; z <= 3; z += 1.5) K.box(cl, '#2b2018', sh.w, .18, .12, 0, -.09, z, { cast: false }); s3Bake(K, cl); }
    { const lw = sh.walls.left.g; for (let i = 0; i < 5; i++) { K.box(lw, '#2b2630', .7, .5, .03, -3.2 + i * 1.6, 1.9 + (i % 2) * .2, .03); K.mesh(lw, K.G.plane(), K.M('#ffffff', { map: s3CutViewTex(K, i % 2 ? 'lake' : 'mountains'), basic: true }), .62, .42, 1, -3.2 + i * 1.6, 1.9 + (i % 2) * .2, .05, { cast: false }); } }
    Wd.cutKeyDir = [.4, .65, .62];
    s3CutAO(K, sh); s3CutBlob(K, S, -1.6, B + 1.6, 5.6, 1.4); tabs.forEach(([x, z]) => s3CutBlob(K, S, x, z, 1.6, 1.9, .8));
    s3CutGlow(K, s3CutDeco(K, sh.walls.front.g), 0, 1.6, .1, 9, 2.2, 'rgba(255,240,215,.14)', null);
    sh.done();
    const ctrP = P('counter', [-1.6, B + 2.7], Math.PI, { aliases: ['barista', 'order', 'coffee', 'register', 'espresso'], view: .2, spots: { keeper: { p: [-1.6, B + .9], face: 0 }, front: { p: [-1.6, B + 2.5], face: Math.PI } } });
    stand(ctrP, [[-.8, B + 3.2, Math.PI - .3], [-.2, B + 3.8, Math.PI - .4], [.4, B + 4.4, Math.PI - .5]]);
    const tb = P('table', [1.6, 2.4], Math.PI, { aliases: ['tables', 'laptop', 'study', 'studying', 'seat', 'everyone'], r: 3, view: .3 });
    P('window', [0, F - 1.2], 0, { aliases: ['window table', 'street', 'front'], r: 3, view: .2 });
    P('menu', [-3.4, B + 3.6], Math.PI - .6, { aliases: ['menuboard', 'prices'] });   // a three-quarter turn to the board: a lens fits in front
    P('speaker spot', [-1.0, .2], .3, { aliases: ['center', 'middle', 'room', 'cafe'], r: 3 });   // the counter and menu board stack up behind him
    P('door', [R - 1.2, F - .8], 0, { aliases: ['entrance', 'arrive'] });
    stand(tb, [[0, .4, Math.PI], [3, .6, -Math.PI / 2]]);
    return { home: [0, 3.2], yaw: Math.PI, lanes: { kind: 'loop', xs: [-2, 3], zs: [.3, .5], y: 0 } };
  };

  S3SET_BUILD.stone_quad = (K, set) => {
    const { Wd, P, stand, txt } = s3SetCtx(K, set), sc = Wd.scene, S = K.grp(sc);
    K.box(S, s3CutSurf(K, 'grass', '#5f8044', 70, 70), 400, .1, 400, 0, -.05, 0, { cast: false });
    const pav = s3CutSurf(K, 'paving', '#b8b0a0', 1, 14);
    // crossing paths
    K.box(S, pav, 2.6, .03, 50, 0, .015, -6, { cast: false }); const d1 = K.box(S, pav, 2.2, .03, 40, 0, .016, 2, { cast: false }); d1.rotation.y = .75; const d2 = K.box(S, pav, 2.2, .03, 40, 0, .017, 2, { cast: false }); d2.rotation.y = -.75;
    // the hall: stone, buttresses, tall arched windows, a central tower with a spire, a plain-text name over the door
    const stone = s3CutSurf(K, 'stone', '#b8ae9c', 8, 4), stone2 = s3CutSurf(K, 'stone', '#a89e8c', 2, 6), hall = K.grp(S, 0, 0, -22), w = 30, d = 10, h = 11;
    K.box(hall, stone, w, h, d, 0, h / 2, 0); K.mesh(hall, K.G.prism(), '#4a4e56', w + .6, 4, d + .8, 0, h, 0);
    for (let i = 0; i < 9; i++) { const x = -w / 2 + 1.6 + i * (w - 3.2) / 8; K.box(hall, stone2, .7, h + .4, .9, x, (h + .4) / 2, d / 2 + .3); }
    for (let f = 0; f < 2; f++) for (let i = 0; i < 8; i++) { const x = -w / 2 + 3.3 + i * (w - 6.6) / 7; if (Math.abs(x) < 2.5) continue; const y = 3 + f * 4.4; K.box(hall, '#2f3640', 1.2, 2.6, .1, x, y, d / 2 + .02, { cast: false }); K.mesh(hall, K.G.circ(10, 0, Math.PI), '#2f3640', 1.2, 1.2, 1, x, y + 1.3, d / 2 + .03, { cast: false }); K.box(hall, '#d8d0c0', .08, 2.6, .12, x, y, d / 2 + .06, { cast: false }); K.box(hall, '#d8d0c0', 1.2, .08, .12, x, y + .3, d / 2 + .06, { cast: false }); }
    const tw = K.grp(hall, 0, 0, d / 2 - 1); K.box(tw, stone2, 5, h + 9, 5, 0, (h + 9) / 2, 0); K.cone(tw, '#4a4e56', 3.8, 7, 0, h + 12.5, 0, 4).rotation.y = Math.PI / 4;
    for (let k = 0; k < 2; k++) { K.box(tw, '#2f3640', 1.4, 3.2, .1, 0, h + 3 + k * 0, 2.52, { cast: false }); }
    K.mesh(tw, K.G.circ(20), '#f4f0e4', 2, 2, 1, 0, h + 6.6, 2.53, { basic: true, cast: false }); const mh = K.grp(tw, 0, h + 6.6, 2.56); K.box(mh, '#2b2630', .08, .8, .02, 0, .36, 0, { cast: false }); s3SetSpin(K, mh, 'z', 60);
    K.box(tw, '#3a2a20', 2.2, 3.4, .12, 0, 1.7, 2.56); K.mesh(tw, K.G.circ(12, 0, Math.PI), '#3a2a20', 2.2, 2.2, 1, 0, 3.4, 2.57, { cast: false });
    K.sign(tw, s3SetTxt(set.name ?? set.hall, 'OLD HALL', 18).toUpperCase(), 4.2, .5, 0, 5.4, 2.56, { bg: '#b8ae9c', fg: '#2b2630', size: .55 });
    // steps
    for (let i = 0; i < 4; i++) K.box(hall, stone2, 8 - i * .4, .18, 1.2 - i * .2 + 2, 0, .09 + i * .18, d / 2 + 2.2 - i * .3);
    s3Bake(K, hall); s3Reg(Wd, hall, { core: { cx: 0, cz: -22, hx: w / 2, hz: d / 2 } });
    // side wings at an angle, trees, benches, lamps
    [[-1, 1]].forEach(() => { [-1, 1].forEach(sd => { const wg = K.grp(S, sd * 22, 0, -10, -sd * Math.PI / 2); K.box(wg, stone, 18, 8, 8, 0, 4, 0); K.mesh(wg, K.G.prism(), '#4a4e56', 18.6, 3, 8.6, 0, 8, 0); for (let i = 0; i < 6; i++) { K.box(wg, '#2f3640', 1.1, 2.2, .1, -7 + i * 2.8, 2.6, 4.02, { cast: false }); K.box(wg, '#2f3640', 1.1, 2.2, .1, -7 + i * 2.8, 5.6, 4.02, { cast: false }); } s3Bake(K, wg); s3Reg(Wd, wg); }); });
    const r = rng(Wd.seed * 29 + 5);
    [[-8, -4], [8, -5], [-9, 6], [9, 7], [-14, 14], [14, 13], [-4, 16], [5, 18]].forEach(([x, z]) => s3CutRoundTree(K, S, x + r(), z + r(), 1.1 + r() * .4, pick2(['#6a7a3a', '#8a6a2a', '#5a7040', '#a8742e'], s3hash(x + '' + z))));
    [[-3.6, 1, Math.PI / 2], [3.6, 1.6, -Math.PI / 2], [-3.6, 6, Math.PI / 2]].forEach(([x, z, ry]) => s3Bench(K, S, x, z, ry));
    [[-2, -6], [2, -6], [-2, 5], [2, 5]].forEach(([x, z]) => s3Lamp(K, S, x, z, 0));
    if (sc.fog) { sc.fog.near = 30; sc.fog.far = 120; }
    const q = P('quad', [0, 4], Math.PI, { aliases: ['lawn', 'campus', 'grass', 'college', 'university', 'everyone'], r: 6, view: .1 });
    stand(q, [[-5, 2, Math.PI / 2], [5, 3, -Math.PI / 2], [-2, 9, Math.PI], [3, 10, Math.PI], [-6, -2, 0], [6, -1, Math.PI], [1, -4, Math.PI]]);
    P('steps', [0, -12.4], Math.PI, { aliases: ['hall', 'building', 'stairs', 'entrance', 'door', 'old hall', 'tower'], r: 5, view: .1 });
    P('bench', [-3.0, 1], -Math.PI / 2, { aliases: ['seat', 'benches'], r: 2.5 });
    P('path', [0, -2], Math.PI, { aliases: ['walkway', 'walk'], r: 4 });
    return { home: [0, 3], yaw: Math.PI, lanes: { kind: 'loop', xs: [-1.2, 1.2], zs: [-8, 12], y: 0 } };
  };
}
