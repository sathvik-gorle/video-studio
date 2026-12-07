// ---------- scene3d cast: jointed low-poly people (our own chunky, big-head proportions), creatures, hand props ----------
// Skeleton (three.js groups, no skinning): root(yaw) → body → pelvis → hips/knees/ankles, spine → shoulders/elbows/hands, neck → head(face).
// Pose = Float32Array of raw joint angles (degrees) + offsets; actions blend poses by time.
const S3_BODY = {
  base: { s: 1, legT: .3, legS: .28, legW: .19, pelW: .46, torH: .5, torTop: .54, torBot: .5, torD: .32, armU: .25, armL: .23, armW: .14, head: [.62, .56, .54], neck: .06, hunch: 0 },
  round: { torTop: .56, torBot: .72, torD: .46, pelW: .6, legW: .21, armW: .15 },
  slim: { torTop: .46, torBot: .4, torD: .27, pelW: .4, legW: .16, armW: .12, legT: .33, legS: .31, head: [.58, .54, .5] },
  tall: { legT: .37, legS: .35, torH: .58, armU: .29, armL: .27, head: [.58, .54, .52] },
  broad: { torTop: .74, torBot: .54, torD: .38, armW: .17, armU: .27, armL: .25, pelW: .5, legW: .2 },
  kid: { s: .72, head: [.68, .62, .58], legT: .25, legS: .23, torH: .42, torTop: .5, torBot: .5 },
  elder: { hunch: 12, torTop: .5, torBot: .56, torD: .34, legT: .28, legS: .26, head: [.6, .55, .52] },
};
const Q = { by: 0, bz: 1, brx: 2, bry: 3, brz: 4, hy: 5, spx: 6, spy: 7, spz: 8, nkx: 9, nky: 10, nkz: 11, lsx: 12, lsy: 13, lsz: 14, lex: 15, lez: 16,
  rsx: 17, rsy: 18, rsz: 19, rex: 20, rez: 21, lhx: 22, lhy: 23, lhz: 24, lkx: 25, lax: 26, rhx: 27, rhy: 28, rhz: 29, rkx: 30, rax: 31, bx: 32 };
const NQ = 33;
// side: +1 = the character's left (+x), -1 = right. sw = forward swing°, raise = sideways outward°, elbow = forward bend°, yaw = outward°
function armP(q, side, sw, raise, elbow, yaw = 0, ez = 0) {
  if (side > 0) { q[Q.lsx] = -sw; q[Q.lsz] = raise; q[Q.lsy] = yaw; q[Q.lex] = -elbow; q[Q.lez] = ez; }
  else { q[Q.rsx] = -sw; q[Q.rsz] = -raise; q[Q.rsy] = -yaw; q[Q.rex] = -elbow; q[Q.rez] = -ez; }
}
function legP(q, side, sw, out, knee, ankle) {
  if (side > 0) { q[Q.lhx] = -sw; q[Q.lhz] = out; q[Q.lkx] = knee; q[Q.lax] = ankle; }
  else { q[Q.rhx] = -sw; q[Q.rhz] = -out; q[Q.rkx] = knee; q[Q.rax] = ankle; }
}
function s3Rest(q, B) { q.fill(0); armP(q, 1, 0, 7, 10); armP(q, -1, 0, 7, 10); legP(q, 1, 0, 2, 0, 0); legP(q, -1, 0, 2, 0, 0); if (B && B.hunch) { q[Q.spx] = B.hunch; q[Q.nkx] = -B.hunch * .7; } }
// expressions: eye scale, lid (0 open … 1 shut), brow angle (+ = worried), brow lift, asym, mouth, mouth size, blush, closed (^ ^)
const S3_EXPR = {
  neutral: { e: 1, lid: .05, bl: 0, by: 0, m: 'smile', ms: .75 },
  happy: { e: 1, lid: 0, bl: 6, by: .02, m: 'grin', ms: 1, blush: 1 },
  smug: { e: 1, lid: .45, bl: -6, by: -.01, ba: .03, m: 'smirk', ms: 1 },
  bored: { e: 1, lid: .55, bl: 0, by: -.02, m: 'flat', ms: 1 },
  deadpan: { e: .95, lid: .32, bl: 0, by: -.01, m: 'flat', ms: .9 },
  confused: { e: 1, lid: .1, bl: 8, by: .01, ba: .05, m: 'wavy', ms: .8 },
  shock: { e: 1.3, lid: 0, bl: 10, by: .05, m: 'open', ms: 1.25 },
  surprised: { e: 1.18, lid: 0, bl: 6, by: .04, m: 'o', ms: 1.1 },
  panic: { e: 1.25, lid: 0, bl: 22, by: .04, m: 'wavy', ms: 1.2 },
  angry: { e: .95, lid: .25, bl: -24, by: -.03, m: 'frown', ms: 1 },
  sad: { e: .95, lid: .3, bl: 20, by: 0, m: 'frown', ms: .9 },
  determined: { e: 1, lid: .22, bl: -14, by: -.015, m: 'flat', ms: 1 },
  sleepy: { e: 1, lid: .82, bl: 4, by: -.02, m: 'o', ms: .6 },
  asleep: { e: 1, lid: 1, bl: 2, by: -.02, m: 'o', ms: .5 },
  in_love: { e: 1, lid: 0, bl: 8, by: .02, m: 'grin', ms: .9, blush: 1, closed: 1 },
  laugh: { e: 1, lid: 0, bl: 8, by: .03, m: 'open', ms: 1.2, blush: 1, closed: 1 },
  disgusted: { e: .95, lid: .4, bl: -8, by: 0, ba: .04, m: 'wavy', ms: 1 },
  proud: { e: 1, lid: .3, bl: -4, by: .01, m: 'smile', ms: 1.1, blush: 1 },
};
const S3_EXPR_ALIAS = { smile: 'happy', smiling: 'happy', glad: 'happy', joy: 'happy', excited: 'happy', cheerful: 'happy', delighted: 'happy', calm: 'neutral', normal: 'neutral',
  shocked: 'shock', surprise: 'surprised', gasp: 'shock', scared: 'panic', afraid: 'panic', fear: 'panic', worried: 'panic', nervous: 'panic', mad: 'angry', furious: 'angry', annoyed: 'angry',
  upset: 'sad', crying: 'sad', tired: 'sleepy', sleeping: 'asleep', love: 'in_love', blush: 'in_love', laughing: 'laugh', gross: 'disgusted', disgust: 'disgusted', unimpressed: 'deadpan',
  flat: 'deadpan', serious: 'determined', focused: 'determined', puzzled: 'confused', thinking: 'confused', smirk: 'smug', cocky: 'smug', satisfied: 'proud' };
const s3Expr = n => { const k = s3n(n).replace(/^(look|looks|feel|feels|be|is)/, ''); for (const nm of [k, S3_EXPR_ALIAS[k]]) if (nm && S3_EXPR[nm]) return nm; const hit = Object.keys(S3_EXPR).find(x => s3n(x) === k) || Object.keys(S3_EXPR_ALIAS).find(x => k.startsWith(x)); return hit ? (S3_EXPR[hit] ? hit : S3_EXPR_ALIAS[hit]) : null; };

function s3color(x, pal, fb) {
  if (x == null || x === '') return fb;
  if (typeof x === 'number') { const a = pal.cloth; return a[Math.abs(x | 0) % a.length]; }
  const s = String(x).trim();
  if (pal[s] && typeof pal[s] === 'string') return pal[s];
  if (/^#[0-9a-f]{3,8}$/i.test(s)) return s;
  const c = cssRGB(s); return '#' + c.map(v => Math.round(v * 255).toString(16).padStart(2, '0')).join('');
}
const s3dark = (hex, k) => { const c = cssRGB(hex); return '#' + c.map(v => Math.round(clamp(v * (1 - k)) * 255).toString(16).padStart(2, '0')).join(''); };
const s3mix = (a, b, k) => { const x = cssRGB(a), y = cssRGB(b); return '#' + x.map((v, i) => Math.round(clamp(v + (y[i] - v) * k) * 255).toString(16).padStart(2, '0')).join(''); };

// inverted-hull outline for one body mesh (back faces, dark, slightly larger)
function s3Hull(K, m, t) {
  if (!K.Wd.outline) return null;
  const mat = S3.mats.get('hull|' + K.Wd.outlineCol) || (S3.mats.set('hull|' + K.Wd.outlineCol, new K.T3.MeshBasicMaterial({ color: new K.T3.Color(K.Wd.outlineCol), side: K.T3.BackSide })), S3.mats.get('hull|' + K.Wd.outlineCol));
  const hm = new K.T3.Mesh(m.geometry, mat);
  hm.position.copy(m.position); hm.rotation.copy(m.rotation);
  hm.scale.set(m.scale.x + 2 * t, m.scale.y + 2 * t, m.scale.z + 2 * t); hm.castShadow = false; hm.receiveShadow = false;
  m.parent.add(hm); return hm;
}

function s3Person(K, def) {
  const T3 = K.T3, pal = K.pal, r = rng(s3hash('p:' + (def.look_seed ?? def.name ?? '') + ':' + (def.seed || 0)));
  const pick = a => a[Math.floor(r() * a.length) % a.length];
  const role = s3n(def.role);
  let bk = s3n(def.body || def.build || def.shape);
  bk = { chubby: 'round', big: 'round', plump: 'round', thin: 'slim', skinny: 'slim', lanky: 'tall', strong: 'broad', muscular: 'broad', child: 'kid', small: 'kid', old: 'elder', grandma: 'elder', grandpa: 'elder' }[bk] || bk;
  if (!S3_BODY[bk]) bk = ['kid', 'child'].includes(role) ? 'kid' : /grand|elder|old/.test(role + s3n(def.name)) ? 'elder' : pick(['base', 'base', 'round', 'slim', 'tall', 'broad', 'base']);
  const B = { ...S3_BODY.base, ...S3_BODY[bk] };
  const sc = s3num(def.scale, 1) * B.s;
  const skin = typeof def.skin === 'number' ? S3_SKIN[clamp(def.skin | 0, 0, 5)] : s3color(def.skin, pal, pick(S3_SKIN));
  const hairC = s3color(def.hairColor ?? def.hair_color, pal, bk === 'elder' ? pick(['#c9c9cf', '#a8a8b0', '#e8e4dc']) : pick(S3_HAIRC));
  const top = s3color(def.top ?? def.shirt ?? def.color ?? def.colour, pal, pick(pal.cloth));
  const bottom = s3color(def.bottom ?? def.pants ?? def.trousers, pal, pick(['#3b4a5e', '#4a4038', '#2f3640', '#5a6e8a', '#6b5a48', s3dark(pick(pal.cloth), .35)]));
  const shoes = s3color(def.shoes, pal, pick(['#2b2630', '#5a3f2e', '#f2efe8', '#7a2f2f', '#2f4a5e']));
  const sleeves = def.sleeves || (r() < .45 ? 'short' : 'long');
  const outfit = s3n(def.outfit || (r() < .16 && bk !== 'broad' ? 'dress' : ''));
  const OUT = .022;
  const root = new T3.Group(); root.rotation.order = 'YXZ';
  const body = K.grp(root); body.rotation.order = 'YXZ'; body.scale.setScalar(sc);
  const ankleH = .09, legLen = B.legT + B.legS, hipY = legLen + ankleH;
  const pelvis = K.grp(body, 0, hipY, 0);
  const parts = [];
  const add = m => { parts.push(m); s3Hull(K, m, OUT); return m; };
  const J = g => { g.rotation.order = 'YXZ'; return g; };
  if (outfit === 'dress') add(K.mesh(pelvis, K.G.taper(.78), top, B.pelW * 1.12, .34, B.torD * 1.15, 0, -.06, 0));
  else add(K.box(pelvis, bottom, B.pelW, .2, B.torD * .94, 0, .02, 0));
  const hip = [], kn = [], an = [], sh = [], el = [], hand = [];
  [1, -1].forEach((sd, k) => {
    const hg = J(K.grp(pelvis, sd * (B.legW / 2 + .035), 0, 0)); hip[k] = hg;
    add(K.cham(hg, outfit === 'dress' ? skin : bottom, B.legW, B.legT + .02, B.legW, 0, -B.legT / 2, 0));
    const kg = J(K.grp(hg, 0, -B.legT, 0)); kn[k] = kg;
    add(K.cham(kg, outfit === 'dress' || def.shorts ? skin : bottom, B.legW * .9, B.legS + .02, B.legW * .9, 0, -B.legS / 2, 0));
    const ag = J(K.grp(kg, 0, -B.legS, 0)); an[k] = ag;
    add(K.cham(ag, shoes, B.legW * 1.12, .12, .32, 0, -ankleH + .06, .05));
  });
  const spine = J(K.grp(pelvis, 0, .08, 0));
  add(K.mesh(spine, K.G.taper(B.torTop / B.torBot), top, B.torBot, B.torH, B.torD, 0, B.torH / 2, 0));
  [1, -1].forEach((sd, k) => {
    const sg = J(K.grp(spine, sd * (B.torTop / 2 + B.armW / 2 - .005), B.torH - B.armW * .55, 0)); sh[k] = sg;
    add(K.cham(sg, top, B.armW, B.armU + .02, B.armW, 0, -B.armU / 2 + .01, 0));
    const eg = J(K.grp(sg, 0, -B.armU, 0)); el[k] = eg;
    add(K.cham(eg, sleeves === 'short' ? skin : top, B.armW * .92, B.armL + .02, B.armW * .92, 0, -B.armL / 2, 0));
    const hgp = J(K.grp(eg, 0, -B.armL - .04, 0)); hand[k] = hgp;
    add(K.ico(hgp, skin, .085, 0, 0, 0));
  });
  const neck = J(K.grp(spine, 0, B.torH, 0));
  K.cyl(neck, skin, .085, .14, 0, .02, 0, 8);
  const [hw, hh, hd] = B.head;
  const head = J(K.grp(neck, 0, B.neck + hh / 2, 0));
  add(K.cham(head, skin, hw, hh, hd, 0, 0, 0));
  // ---- face (unlit painted features on the flat front of the head) ----
  const ink = '#2a2430', FB = { basic: true, cast: false, recv: false };
  const F = K.grp(head, 0, 0, hd / 2 + .004);
  K.cham(F, s3dark(skin, .08), .07, .06, .06, 0, -.045, .01);   // nose
  const eyes = [], hl = [], caret = [], brow = [];
  [1, -1].forEach((sd, k) => {
    const eg = K.grp(F, sd * .13, .035, .002); eyes[k] = eg;
    K.mesh(eg, K.G.circ(14), ink, .085, .11, 1, 0, 0, 0, FB);
    hl[k] = K.mesh(eg, K.G.circ(8), '#ffffff', .03, .03, 1, .016 * sd * -1 + .012, .026, .001, FB);
    const cg = K.grp(F, sd * .13, .035, .002); cg.visible = false; caret[k] = cg;
    K.box(cg, ink, .07, .022, .004, -.024, -.012, 0, { ...FB, rz: .6 }); K.box(cg, ink, .07, .022, .004, .024, -.012, 0, { ...FB, rz: -.6 });
    brow[k] = K.box(F, s3dark(hairC, .25), .12, .028, .006, sd * .13, .15, .003, FB);
  });
  const mouths = {}, mg = K.grp(F, 0, -.13, .003), mink = '#5b2834';
  mouths.smile = K.mesh(mg, K.G.ring(.3, 10, Math.PI, Math.PI), ink, .16, .16, 1, 0, .045, 0, FB);
  mouths.frown = K.mesh(mg, K.G.ring(.3, 10, 0, Math.PI), ink, .15, .15, 1, 0, -.04, 0, FB);
  mouths.flat = K.box(mg, ink, .12, .026, .004, 0, 0, 0, FB);
  mouths.o = K.mesh(mg, K.G.ring(.25, 12), ink, .075, .085, 1, 0, -.005, 0, FB);
  mouths.open = K.mesh(mg, K.G.circ(14), mink, .11, .09, 1, 0, -.01, 0, FB);
  { const g = K.grp(mg); K.mesh(g, K.G.circ(12, Math.PI, Math.PI), mink, .17, .17, 1, 0, .03, 0, FB); K.box(g, '#ffffff', .12, .024, .002, 0, .018, .001, FB); mouths.grin = g; }
  mouths.smirk = K.mesh(mg, K.G.ring(.3, 8, Math.PI * 1.2, Math.PI * .65), ink, .15, .15, 1, .03, .04, 0, { ...FB, rz: .22 });
  { const g = K.grp(mg); [-1, 0, 1].forEach(i => K.box(g, ink, .05, .022, .004, i * .04, 0, 0, { ...FB, rz: i === 0 ? -.55 : .55 })); mouths.wavy = g; }
  Object.values(mouths).forEach(m => { m.visible = false; });
  const blush = [1, -1].map(sd => K.mesh(F, K.G.circ(10), '#f29a96', .08, .05, 1, sd * .2, -.065, .001, FB));
  // ---- hair, hats, accessories ----
  const hairS = s3n(def.hair || (bk === 'elder' ? pick(['bun', 'short', 'bald']) : pick(['short', 'short', 'bob', 'bun', 'spiky', 'curly', 'long', 'ponytail', 'bald'])));
  const hatS = s3n(def.hat || '');
  s3Hair(K, head, hairS, hairC, hw, hh, hd, !!hatS && hatS !== 'none', add);
  if (hatS && hatS !== 'none') s3Hat(K, head, hatS, s3color(def.hatColor ?? def.hat_color, pal, pick(pal.awn)), hw, hh, hd, add);
  const acc = asArr(def.accessory ?? def.accessories ?? def.extras).map(s3n);
  if (def.glasses) acc.push('glasses');
  acc.forEach(a => s3Acc(K, { head, spine, neck, F }, a, def, B, hw, hh, hd, add, top));
  const height = (hipY + .08 + B.torH + B.neck + hh) * sc;
  return { kind: 'person', def, B, sc, root, body, pelvis, spine, neck, head, hip, kn, an, sh, el, hand, hipY, ankleH, height,
    face: { eyes, hl, caret, brow, mouths, blush, mg }, parts, q: new Float32Array(NQ), held: {}, propG: {} };
}
function s3Hair(K, head, st, col, hw, hh, hd, hat, add) {
  const top = hh / 2;
  if (st === 'bald' || st === 'none') { if (!hat) return; return; }
  const cap = () => add(K.cham(head, col, hw + .05, .14, hd + .05, 0, top + .01, -.005));
  const back = (h = .55) => add(K.box(head, col, hw + .05, hh * h, .09, 0, hh * (.5 - h / 2) - .005, -hd / 2 - .02));
  const sides = (h = .34) => [1, -1].forEach(sd => add(K.box(head, col, .07, hh * h, hd * .62, sd * (hw / 2 + .022), hh * (.5 - h / 2) - .01, -hd * .14)));
  const fringe = (w = .7) => add(K.box(head, col, hw * w, .075, .06, -hw * (1 - w) / 4, top - .045, hd / 2 + .012));
  if (!hat) cap();
  if (st === 'short' || st === 'buzz') { back(.5); sides(.3); if (!hat) fringe(.62); }
  else if (st === 'bob' || st === 'long') { back(st === 'long' ? 1.25 : .92); sides(st === 'long' ? .9 : .78); if (!hat) fringe(.9); }
  else if (st === 'bun') { back(.6); sides(.4); if (!hat) add(K.ico(head, col, .14, 0, top + .1, -hd * .22)); }
  else if (st === 'ponytail') { back(.55); sides(.3); if (!hat) fringe(.5); const g = K.grp(head, 0, top - .05, -hd / 2 - .06); g.rotation.x = -.5; add(K.cham(g, col, .14, .32, .13, 0, -.14, 0)); }
  else if (st === 'spiky') { back(.5); sides(.28); if (!hat) for (let i = 0; i < 5; i++) { const m = K.cone(head, col, .085, .2, (i - 2) * .11, top + .1, -.02 - Math.abs(i - 2) * .03, 5); m.rotation.x = -.35; m.rotation.z = (i - 2) * -.18; add(m); } }
  else if (st === 'curly' || st === 'afro') { back(.6); sides(.4); const n = st === 'afro' ? 9 : 7, R = st === 'afro' ? .15 : .1; for (let i = 0; i < n; i++) { const a = (i / (n - 1) - .5) * 2.6; add(K.ico(head, col, R, Math.sin(a) * hw * .45, top + .03 + Math.cos(a) * .05, -.05 - Math.abs(Math.sin(a)) * .08)); } }
  else { back(.5); sides(.3); }
}
function s3Hat(K, head, st, col, hw, hh, hd, add) {
  const top = hh / 2;
  if (st === 'beanie') { add(K.cham(head, col, hw + .07, .22, hd + .07, 0, top + .05, 0)); add(K.box(head, s3dark(col, .15), hw + .09, .07, hd + .09, 0, top - .05, 0)); add(K.ico(head, '#fbf7ef', .07, 0, top + .19, 0)); }
  else if (st === 'cap' || st === 'baseball') { add(K.cham(head, col, hw + .05, .16, hd + .05, 0, top + .04, 0)); add(K.box(head, s3dark(col, .12), hw * .8, .03, .24, 0, top - .02, hd / 2 + .1)); }
  else if (st === 'tophat') { add(K.cyl(head, '#2b2630', .22, .38, 0, top + .22, 0, 10)); add(K.cyl(head, '#2b2630', .33, .03, 0, top + .03, 0, 12)); add(K.cyl(head, col, .225, .06, 0, top + .09, 0, 10)); }
  else if (st === 'chef') { add(K.cyl(head, '#fbfaf6', .27, .22, 0, top + .1, 0, 10)); add(K.ico(head, '#fbfaf6', .3, 0, top + .28, 0, { sy: .7 })); }
  else if (st === 'hardhat') { add(K.mesh(head, K.G.sph(10), '#f2c53d', hw + .08, .34, hd + .08, 0, top + .02, 0)); add(K.box(head, '#e0b02f', hw + .16, .03, hd + .2, 0, top - .02, .03)); }
  else if (st === 'beret') { const m = K.cyl(head, col, .33, .09, .04, top + .04, 0, 10); m.rotation.z = -.2; add(m); }
  else if (st === 'crown') { add(K.cyl(head, '#f0c43f', .26, .13, 0, top + .06, 0, 8)); for (let i = 0; i < 5; i++) { const a = i / 5 * TAU; add(K.cone(head, '#f0c43f', .05, .1, Math.sin(a) * .23, top + .17, Math.cos(a) * .23, 4)); } }
  else if (st === 'party') { add(K.cone(head, col, .15, .38, 0, top + .19, 0, 8)); add(K.ico(head, '#fbf7ef', .05, 0, top + .39, 0)); }
  else if (st === 'bucket' || st === 'fishing') { add(K.cyl(head, col, .3, .2, 0, top + .06, 0, 10)); add(K.cyl(head, s3dark(col, .1), .4, .03, 0, top - .03, 0, 12)); }
  else if (st === 'cowboy' || st === 'sunhat') { add(K.cyl(head, col, .26, .22, 0, top + .1, 0, 10)); add(K.cyl(head, col, .5, .03, 0, top - .01, 0, 14)); }
  else if (st === 'helmet') { add(K.mesh(head, K.G.sph(10), col, hw + .1, .4, hd + .1, 0, top - .02, 0)); }
  else { const p = s3Prop(K, st, {}); p.position.set(0, top + .08, 0); head.add(p); }
}
function s3Acc(K, P, a, def, B, hw, hh, hd, add, top) {
  const ink = '#2a2430';
  if (a === 'glasses' || a === 'specs') { [1, -1].forEach(sd => K.mesh(P.F, K.G.ring(.36, 10), ink, .16, .15, 1, sd * .13, .035, .004, { basic: true, cast: false })); K.box(P.F, ink, .08, .02, .004, 0, .05, .004, { basic: true, cast: false }); }
  else if (a === 'sunglasses') { [1, -1].forEach(sd => K.box(P.F, ink, .15, .1, .01, sd * .12, .04, .006, { basic: true, cast: false })); K.box(P.F, ink, .08, .02, .004, 0, .07, .006, { basic: true, cast: false }); }
  else if (a === 'scarf') { const c = s3color(def.scarf ?? def.scarfColor, K.pal, K.pal.awn[0]); add(K.cham(P.spine, c, B.torTop + .08, .13, B.torD + .08, 0, B.torH - .02, 0)); add(K.box(P.spine, c, .13, .3, .05, B.torTop * .22, B.torH - .2, B.torD / 2 + .04)); }
  else if (a === 'backpack') { add(K.cham(P.spine, s3color(def.bag, K.pal, K.pal.awn[1]), B.torTop * .8, B.torH * .8, .18, 0, B.torH * .52, -B.torD / 2 - .09)); }
  else if (a === 'apron') { K.box(P.spine, '#fbf7ef', B.torBot * .78, B.torH * .95, .02, 0, B.torH * .42, B.torD / 2 + .015, { cast: false }); }
  else if (a === 'tie') { K.box(P.spine, s3color(def.tie, K.pal, K.pal.awn[0]), .07, .3, .02, 0, B.torH - .2, B.torD / 2 + .012, { cast: false }); }
  else if (a === 'bowtie') { [1, -1].forEach(sd => K.box(P.spine, s3color(def.tie, K.pal, K.pal.awn[0]), .09, .07, .03, sd * .05, B.torH - .05, B.torD / 2 + .02)); }
  else if (a === 'mustache' || a === 'moustache') { K.box(P.F, s3dark(s3color(def.hairColor, K.pal, '#4a3226'), .1), .17, .045, .02, 0, -.085, .012); }
  else if (a === 'beard') { add(K.cham(P.head, s3color(def.hairColor, K.pal, '#4a3226'), hw * .8, .2, .12, 0, -hh / 2 + .02, hd / 2 - .03)); }
  else if (a === 'badge') { K.mesh(P.spine, K.G.circ(10), '#f0c43f', .09, .09, 1, B.torTop * .22, B.torH * .72, B.torD / 2 + .01, { basic: true, cast: false }); }
  else if (a === 'cape') { add(K.box(P.spine, s3color(def.cape, K.pal, K.pal.awn[0]), B.torTop + .1, B.torH + .5, .04, 0, B.torH * .1, -B.torD / 2 - .04)); }
}

// ---------- props (hand-held or placed). Origin = grip; long axis +z, up +y ----------
const S3_PROP_ALIAS = { fishes: 'fish', salmon: 'fish', tuna: 'fish', cellphone: 'phone', smartphone: 'phone', mobile: 'phone', coffee: 'cup', tea: 'cup', mug: 'cup', drink: 'cup',
  novel: 'book', notebook: 'book', id: 'card', idcard: 'card', librarycard: 'card', ticket: 'card', bread: 'baguette', loaf: 'baguette', parcel: 'box', package: 'box', crate: 'box', present: 'box', gift: 'box',
  suitcase: 'briefcase', bag: 'briefcase', handbag: 'briefcase', placard: 'sign', poster: 'sign', computer: 'laptop', flowers: 'flower', bouquet: 'flower', icecream: 'icecream', cone: 'icecream', paper: 'newspaper', letter: 'newspaper' };
function s3PropKind(x) { const k = s3n(String(x ?? '').toLowerCase().replace(/^\s*(a|an|the|his|her|my|their|some)\s+/, '')); if (S3_PROP_KINDS.includes(k)) return k; if (S3_PROP_ALIAS[k]) return S3_PROP_ALIAS[k]; const s = k.replace(/(es|s)$/, ''); if (S3_PROP_KINDS.includes(s)) return s; const hit = S3_PROP_KINDS.find(p => k.includes(p)); return hit || k || 'box'; }
const S3_PROP_KINDS = ['fish', 'phone', 'cup', 'book', 'card', 'umbrella', 'balloon', 'baguette', 'box', 'briefcase', 'ball', 'flower', 'sign', 'laptop', 'broom', 'icecream', 'banana', 'newspaper', 'trophy', 'key', 'guitar', 'pizza', 'apple', 'lantern', 'kettle', 'plant'];
const S3_TWO_HANDED = new Set(['box', 'guitar', 'pizza', 'laptop', 'plant', 'trophy']);
function s3Prop(K, kind, o = {}) {
  const T3 = K.T3, g = new T3.Group(), k = s3PropKind(kind), pal = K.pal, c = o.color ? s3color(o.color, pal, '#888') : null;
  const ink = '#2a2430';
  if (k === 'fish') {
    const fc = c || ['#e98a5b', '#f0b84a', '#8fb3c9', '#e07a8a'][(o.seed >>> 0) % 4];
    K.mesh(g, K.G.ico(1), fc, .2, .34, .72, 0, 0, .3);
    K.mesh(g, K.G.ico(1), s3mix(fc, '#fbf3e4', .45), .16, .2, .6, 0, -.06, .33, { cast: false });
    const t = K.cone(g, s3dark(fc, .14), .22, .24, 0, 0, -.13, 3); t.rotation.x = Math.PI / 2; t.scale.x *= .28;
    K.cone(g, s3dark(fc, .14), .09, .16, 0, .17, .28, 3).scale.z = .35;
    [1, -1].forEach(sd => { K.mesh(g, K.G.circ(8), ink, .05, .05, 1, sd * .058, .04, .5, { basic: true, cast: false, ry: sd * Math.PI / 2 }); });
  } else if (k === 'phone') { K.box(g, '#2b2630', .09, .17, .02, 0, .06, .05); K.box(g, '#9fd0e6', .075, .14, .004, 0, .06, .062, { basic: true, cast: false }); }
  else if (k === 'cup') { K.cyl(g, c || '#fbf7ef', .055, .12, 0, .04, .07, 10); K.cyl(g, '#6b4430', .048, .01, 0, .1, .07, 10, { cast: false }); const hd = K.box(g, c || '#fbf7ef', .02, .06, .05, .06, .04, .07); hd.userData.k = 1; }
  else if (k === 'book') { K.box(g, c || pick2(pal.awn, o.seed), .05, .22, .17, 0, .05, .08); K.box(g, '#fbf7ef', .044, .2, .16, .006, .05, .08); }
  else if (k === 'card') { K.box(g, '#fbf7ef', .01, .09, .14, 0, .04, .08); K.box(g, c || pal.awn[1], .012, .03, .14, 0, .06, .08, { cast: false }); }
  else if (k === 'umbrella') { K.cyl(g, '#2b2630', .015, 1.0, 0, .45, 0, 6); K.cone(g, c || pal.awn[0], .55, .3, 0, 1.02, 0, 8); }
  else if (k === 'balloon') { K.cyl(g, '#fbf7ef', .006, 1.1, 0, .55, 0, 4, { cast: false }); K.ico(g, c || pal.awn[0], .2, 0, 1.25, 0, { sy: 1.15 }); }
  else if (k === 'baguette') { const m = K.cyl(g, '#d9a35a', .05, .55, 0, 0, .12, 7); m.rotation.x = Math.PI / 2 - .3; }
  else if (k === 'box') { K.cham(g, c || '#c99a62', .42, .34, .36, 0, .02, .16); K.box(g, '#e8d6b0', .43, .05, .37, 0, .1, .16, { cast: false }); }
  else if (k === 'briefcase') { K.cham(g, c || '#6b4430', .36, .26, .1, 0, -.18, 0); K.box(g, '#2b2630', .14, .03, .03, 0, -.03, 0); }
  else if (k === 'ball') { K.ico(g, c || pal.awn[0], .13, 0, 0, .1); }
  else if (k === 'flower') { K.cyl(g, '#5f9e57', .012, .35, 0, .14, .04, 4); K.ico(g, c || '#e98a9a', .08, 0, .34, .04); K.ico(g, '#f6d55c', .035, 0, .34, .1); }
  else if (k === 'sign') { K.cyl(g, '#8a5a3c', .02, 1.1, 0, .45, 0, 6); K.sign(g, o.text || '!!!', .6, .38, 0, 1.0, .03, { size: .5 }); K.box(g, '#fbf7ef', .62, .4, .03, 0, 1.0, .005); }
  else if (k === 'laptop') { K.box(g, '#9aa3ad', .36, .02, .25, 0, .02, .14); const s = K.grp(g, 0, .03, .02); s.rotation.x = -.35; K.box(s, '#9aa3ad', .36, .24, .015, 0, .12, 0); K.box(s, '#bfe3f2', .32, .2, .004, 0, .12, .009, { basic: true, cast: false }); }
  else if (k === 'broom') { K.cyl(g, '#a8754f', .02, 1.3, 0, .2, 0, 6); K.box(g, '#d9b26a', .26, .2, .08, 0, -.5, 0); }
  else if (k === 'icecream') { const cn = K.cone(g, '#d9a35a', .06, .18, 0, .05, .06, 7); cn.rotation.x = Math.PI; K.ico(g, c || '#f2b5c4', .075, 0, .17, .06); }
  else if (k === 'banana') { const m = K.cyl(g, '#f2d04a', .035, .3, 0, .03, .1, 6); m.rotation.x = 1.2; }
  else if (k === 'newspaper') { K.box(g, '#f2efe6', .02, .3, .22, 0, .08, .08); }
  else if (k === 'trophy') { K.cyl(g, '#f0c43f', .1, .18, 0, .18, .12, 8); K.cyl(g, '#f0c43f', .03, .1, 0, .05, .12, 6); K.box(g, '#6b4430', .14, .05, .14, 0, 0, .12); }
  else if (k === 'key') { K.box(g, '#f0c43f', .02, .03, .12, 0, 0, .06); K.mesh(g, K.G.ring(.25, 8), '#f0c43f', .08, .08, 1, 0, 0, .13, { ry: Math.PI / 2 }); }
  else if (k === 'guitar') { K.cham(g, c || '#c0563f', .1, .4, .3, 0, -.05, .15); K.box(g, '#6b4430', .05, .5, .05, 0, .35, .1); }
  else if (k === 'pizza') { K.box(g, '#e8b86a', .4, .03, .4, 0, .02, .18); K.box(g, '#d4574e', .34, .01, .34, 0, .04, .18, { cast: false }); }
  else if (k === 'apple') { K.ico(g, c || '#d4574e', .07, 0, .02, .06); }
  else if (k === 'lantern') { K.box(g, '#2b2630', .14, .2, .14, 0, -.12, 0); K.box(g, '#ffd27a', .1, .14, .1, 0, -.12, 0, { basic: true }); }
  else if (k === 'kettle') { K.cyl(g, c || '#c0563f', .12, .16, 0, .08, 0, 10); K.cone(g, c || '#c0563f', .12, .08, 0, .2, 0, 10); }
  else if (k === 'plant') { K.cyl(g, '#c0703f', .14, .2, 0, .1, .15, 8); K.ico(g, pal.leaf[0], .2, 0, .32, .15); }
  else { K.cham(g, c || pal.awn[2] || '#c99a62', .18, .18, .18, 0, .05, .1); }
  if (o.scale) g.scale.setScalar(+o.scale || 1);
  g.userData.kind = k;
  return g;
}
const pick2 = (a, s) => a[Math.abs((s | 0) % a.length)];

// ---------- creatures: birds (seagull, pigeon, duck) and four-legged pets (cat, dog) ----------
function s3Creature(K, def, kind) {
  const T3 = K.T3, r = rng(s3hash('c:' + (def.name || kind))), root = new T3.Group(); root.rotation.order = 'YXZ';
  const sc = s3num(def.scale, 1), body = K.grp(root); body.scale.setScalar(sc); body.rotation.order = 'YXZ';
  const ink = '#2a2430', parts = [], add = m => { parts.push(m); s3Hull(K, m, .018); return m; };
  const R = { kind, def, root, body, sc, parts, q: {}, held: {}, propG: {}, height: .7 * sc };
  if (kind === 'bird') {
    const isPigeon = /pigeon|dove/.test(s3n(def.species || def.name)), isDuck = /duck/.test(s3n(def.species || def.name));
    const bc = s3color(def.color, K.pal, isPigeon ? '#9aa0ae' : isDuck ? '#f2d04a' : '#f6f4ef'), wc = s3color(def.wing, K.pal, isPigeon ? '#7b8090' : isDuck ? '#e0b83a' : '#a9b2bc');
    const torso = K.grp(body, 0, .3, 0); torso.rotation.order = 'YXZ';
    add(K.ico(torso, bc, .5, 0, 0, 0, { sx: .3, sy: .3, sz: .5 }));
    const tail = K.grp(torso, 0, .03, -.22); add(K.box(tail, wc, .16, .04, .2, 0, 0, -.08)); tail.rotation.x = -.35;
    const head = K.grp(torso, 0, .17, .19); head.rotation.order = 'YXZ';
    add(K.ico(head, bc, .13, 0, 0, 0)); add(K.cone(head, isDuck ? '#e98a3b' : '#f0b43f', .045, .16, 0, -.02, .16, 5)).rotation.x = Math.PI / 2;
    [1, -1].forEach(sd => K.mesh(head, K.G.circ(8), ink, .045, .05, 1, sd * .1, .03, .06, { basic: true, cast: false, ry: sd * 1.2 }));
    const wings = [1, -1].map(sd => { const wg = K.grp(torso, sd * .14, .06, 0); wg.rotation.order = 'ZYX'; add(K.box(wg, wc, .3, .03, .3, sd * .15, 0, -.02)); K.box(wg, '#3a3a44', .1, .032, .22, sd * .32, 0, -.05); return wg; });
    const legs = [1, -1].map(sd => { const lg = K.grp(body, sd * .07, .2, 0); K.cyl(lg, '#f0b43f', .015, .2, 0, -.1, 0, 4); K.box(lg, '#f0b43f', .08, .015, .1, 0, -.2, .03); return lg; });
    Object.assign(R, { torso, head, tail, wings, legs, beak: head, height: .6 * sc });
  } else {
    const dog = kind === 'dog', bc = s3color(def.color, K.pal, dog ? '#c99a62' : pick2(['#e9a25a', '#3a3a44', '#d8d2c8', '#9a8a7a'], s3hash(def.name || 'cat')));
    const L = dog ? 1.25 : 1;
    const torso = K.grp(body, 0, .26 * L, 0); torso.rotation.order = 'YXZ';
    add(K.cham(torso, bc, .26 * L, .24 * L, .5 * L, 0, 0, 0));
    const head = K.grp(torso, 0, .14 * L, .27 * L); head.rotation.order = 'YXZ';
    add(K.cham(head, bc, .3 * L, .26 * L, .24 * L, 0, 0, .04));
    [1, -1].forEach(sd => { if (dog) { const e = K.box(head, s3dark(bc, .2), .07, .16, .1, sd * .16 * L, .02, 0); e.rotation.z = sd * .2; } else add(K.cone(head, bc, .065, .13, sd * .09, .16, .02, 4)); });
    const F = K.grp(head, 0, 0, .04 + .12 * L + .003); const eyes = [1, -1].map(sd => K.mesh(F, K.G.circ(10), ink, .055, .07, 1, sd * .07, .03, 0, { basic: true, cast: false }));
    K.mesh(F, K.G.circ(6), '#d97a7a', .04, .03, 1, 0, -.03, .001, { basic: true, cast: false });
    const tail = []; let tp = K.grp(torso, 0, .06 * L, -.25 * L);
    for (let i = 0; i < 3; i++) { tp.rotation.order = 'YXZ'; add(K.box(tp, bc, .06, .06, .16, 0, 0, -.08)); tail.push(tp); tp = K.grp(tp, 0, 0, -.15); }
    const legs = [[1, 1], [-1, 1], [1, -1], [-1, -1]].map(([sx, sz]) => { const lg = K.grp(torso, sx * .08 * L, -.08 * L, sz * .17 * L); lg.rotation.order = 'YXZ'; add(K.box(lg, bc, .08, .2 * L, .08, 0, -.1 * L, 0)); return lg; });
    Object.assign(R, { torso, head, tail, legs, eyes, L, height: .5 * sc * L });
  }
  return R;
}
