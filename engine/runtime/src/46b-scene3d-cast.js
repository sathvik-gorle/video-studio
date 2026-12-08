// ---------- scene3d cast: jointed low-poly people, creatures, hand props, wardrobe presets and the "always alive" layer ----------
// Skeleton (three.js groups, no skinning): root(yaw) → body → pelvis → hips/knees/ankles, spine → shoulders/elbows/hands, neck → head(face).
// Pose = Float32Array of raw joint angles (degrees) + offsets; actions blend poses by time (46d). After 46d has posed every rig,
// s3CastLive (registered in Wd.anims) layers idle life on top: breathing, weight shifts, glances at whoever talks, blinks/gaze,
// idle gestures (phone, watch, scratch head, adjust tie, sip, cross arms…), talk beats on stressed words, face extras
// (tears, sweat, vein, glint) and secondary motion (hair, tie, chain, hood, bags). Pure function of time + seed.
// Body styles: chunky (default, big head), blocky (toy-like boxes, our own proportions), ps2 (realistic ~7 heads, smooth low-poly).
const S3_BODY = {
  base: { s: 1, legT: .3, legS: .28, legW: .19, pelW: .46, torH: .5, torTop: .54, torBot: .5, torD: .32, armU: .25, armL: .23, armW: .14, head: [.62, .56, .54], neck: .06, hunch: 0 },
  round: { torTop: .56, torBot: .72, torD: .46, pelW: .6, legW: .21, armW: .15 },
  slim: { torTop: .46, torBot: .4, torD: .27, pelW: .4, legW: .16, armW: .12, legT: .33, legS: .31, head: [.58, .54, .5] },
  tall: { legT: .37, legS: .35, torH: .58, armU: .29, armL: .27, head: [.58, .54, .52] },
  broad: { torTop: .74, torBot: .54, torD: .38, armW: .17, armU: .27, armL: .25, pelW: .5, legW: .2 },
  kid: { s: .72, head: [.68, .62, .58], legT: .25, legS: .23, torH: .42, torTop: .5, torBot: .5 },
  elder: { hunch: 12, torTop: .5, torBot: .56, torD: .34, legT: .28, legS: .26, head: [.6, .55, .52] },
  jacked: { torTop: .8, torBot: .54, torD: .42, torH: .55, armW: .21, armU: .27, armL: .25, pelW: .46, legW: .21, head: [.56, .52, .5], neck: .03 },
  lanky: { s: 1.05, legT: .41, legS: .39, torH: .6, torTop: .43, torBot: .37, torD: .25, armU: .32, armL: .3, armW: .11, legW: .15, pelW: .37, head: [.55, .56, .5] },
  boss: { torTop: .64, torBot: .84, torD: .54, pelW: .66, legW: .22, armW: .16, torH: .55, head: [.64, .56, .56] },
  intern: { s: .9, torTop: .45, torBot: .41, torD: .27, legW: .16, armW: .12, pelW: .4, head: [.63, .58, .55], hunch: 5 },
};
// realistic ("ps2") proportions: ~7 heads tall, metres
const S3_CAST_BODY_PS2 = {
  base: { s: 1, legT: .43, legS: .41, legW: .13, pelW: .32, torH: .58, torTop: .44, torBot: .34, torD: .23, armU: .3, armL: .27, armW: .09, head: [.215, .27, .24], neck: .035, hunch: 0 },
  round: { torTop: .46, torBot: .46, torD: .32, pelW: .42, legW: .15 }, slim: { torTop: .38, torBot: .3, torD: .2, legW: .115, armW: .08 },
  tall: { s: 1.06 }, broad: { torTop: .52, torBot: .38, torD: .26, armW: .105 }, kid: { s: .7, head: [.2, .25, .22] },
  elder: { hunch: 10, torBot: .38, torD: .25 }, jacked: { torTop: .58, torBot: .38, torD: .28, armW: .12, legW: .15, neck: .06 },
  lanky: { s: 1.08, torTop: .38, torBot: .3, torD: .2, armW: .075, legW: .11 }, boss: { torTop: .46, torBot: .5, torD: .36, pelW: .44, legW: .155 },
  intern: { s: .95, torTop: .38, torBot: .32, hunch: 4 },
};
const S3_CAST_BODY_ALIAS = { chubby: 'round', big: 'round', plump: 'round', fat: 'round', thin: 'slim', skinny: 'slim', gangly: 'lanky', strong: 'broad', muscular: 'broad',
  buff: 'jacked', ripped: 'jacked', swole: 'jacked', bodybuilder: 'jacked', huge: 'jacked', child: 'kid', small: 'kid', old: 'elder', grandma: 'elder', grandpa: 'elder',
  heavy: 'boss', portly: 'boss', young: 'intern', average: 'base', normal: 'base' };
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
// live-layer extras (46b): wh = whites with a small pupil (pup = pupil size), gx = gaze sideways (-1 … 1, + = their left),
// tears, sweat, vein (anger mark), flush (red cheeks), shake (head tremble)
const S3_EXPR = {
  neutral: { e: 1, lid: .05, bl: 0, by: 0, m: 'smile', ms: .75 },
  happy: { e: 1, lid: 0, bl: 6, by: .02, m: 'grin', ms: 1, blush: 1 },
  smug: { e: 1, lid: .45, bl: -6, by: -.01, ba: .04, m: 'smirk', ms: 1.1 },
  smirk: { e: 1, lid: .22, bl: -2, by: 0, ba: .05, m: 'smirk', ms: 1.2 },
  bored: { e: 1, lid: .55, bl: 0, by: -.02, m: 'flat', ms: 1 },
  deadpan: { e: .95, lid: .42, bl: 0, by: -.015, m: 'flat', ms: .95 },
  confused: { e: 1, lid: .1, bl: 8, by: .01, ba: .05, m: 'wavy', ms: .8 },
  shock: { e: 1.3, lid: 0, bl: 12, by: .06, m: 'open', ms: 1.3, wh: 1, pup: .34 },
  surprised: { e: 1.18, lid: 0, bl: 6, by: .04, m: 'o', ms: 1.1, wh: 1, pup: .5 },
  panic: { e: 1.25, lid: 0, bl: 22, by: .04, m: 'wavy', ms: 1.2, wh: 1, pup: .38, sweat: 1 },
  angry: { e: .95, lid: .25, bl: -24, by: -.03, m: 'frown', ms: 1 },
  rage: { e: 1.05, lid: .15, bl: -34, by: -.045, m: 'teeth', ms: 1.25, wh: 1, pup: .36, vein: 1, flush: 1, shake: 1 },
  sad: { e: .95, lid: .3, bl: 20, by: 0, m: 'frown', ms: .9 },
  crying: { e: 1, lid: .42, bl: 26, by: .01, m: 'wail', ms: 1.15, tears: 1 },
  sus: { e: 1, lid: .52, bl: -12, by: -.015, ba: .07, m: 'flat', ms: .75, wh: 1, pup: .62, gx: .85 },
  side_eye: { e: 1, lid: .4, bl: -5, by: -.01, m: 'flat', ms: .7, wh: 1, pup: .6, gx: -.9 },
  sweat: { e: 1.12, lid: 0, bl: 16, by: .025, m: 'teeth', ms: .95, wh: 1, pup: .5, sweat: 1 },
  determined: { e: 1, lid: .22, bl: -14, by: -.015, m: 'flat', ms: 1 },
  sleepy: { e: 1, lid: .82, bl: 4, by: -.02, m: 'o', ms: .6 },
  asleep: { e: 1, lid: 1, bl: 2, by: -.02, m: 'o', ms: .5 },
  in_love: { e: 1, lid: 0, bl: 8, by: .02, m: 'grin', ms: .9, blush: 1, closed: 1 },
  laugh: { e: 1, lid: 0, bl: 8, by: .03, m: 'open', ms: 1.2, blush: 1, closed: 1 },
  disgusted: { e: .95, lid: .4, bl: -8, by: 0, ba: .04, m: 'wavy', ms: 1 },
  proud: { e: 1, lid: .3, bl: -4, by: .01, m: 'smile', ms: 1.1, blush: 1 },
  // B-BAG: the forced smile with tears running ("I'm fine"), and the wide-eyed after-sniff stare
  pennface: { e: 1.12, lid: 0, bl: 16, by: .03, m: 'grin', ms: 1.3, wh: 1, pup: .42, tears: 1 },
  wired: { e: 1.28, lid: 0, bl: 10, by: .05, m: 'flat', ms: .9, wh: 1, pup: .3 },
  // duo (S-DUO): one brow up, eyes slid sideways / eyes up and away (gy = gaze up, 0 … 1)
  skeptical: { e: 1, lid: .34, bl: -12, by: -.005, ba: .075, m: 'flat', ms: .7, wh: 1, pup: .55, gx: .55 },
  thinking: { e: 1, lid: .12, bl: 7, by: .015, ba: .045, m: 'wavy', ms: .65, wh: 1, pup: .55, gx: -.55, gy: .8 },
};
const S3_EXPR_ALIAS = { smile: 'happy', smiling: 'happy', glad: 'happy', joy: 'happy', excited: 'happy', cheerful: 'happy', delighted: 'happy', calm: 'neutral', normal: 'neutral',
  shocked: 'shock', surprise: 'surprised', gasp: 'shock', scared: 'panic', afraid: 'panic', fear: 'panic', worried: 'panic', mad: 'angry', annoyed: 'angry',
  furious: 'rage', rage: 'rage', raging: 'rage', livid: 'rage', fuming: 'rage', enraged: 'rage', upset: 'sad', crying: 'crying', cry: 'crying', sobbing: 'crying', tears: 'crying', weeping: 'crying',
  tired: 'sleepy', sleeping: 'asleep', love: 'in_love', blush: 'in_love', laughing: 'laugh', gross: 'disgusted', disgust: 'disgusted', unimpressed: 'deadpan',
  flat: 'deadpan', serious: 'determined', focused: 'determined', puzzled: 'confused', thinking: 'confused', smirking: 'smirk', cocky: 'smug', satisfied: 'proud',
  sus: 'sus', suspicious: 'sus', skeptical: 'sus', doubtful: 'sus', sideeye: 'side_eye', sideeyes: 'side_eye', judging: 'side_eye', judgy: 'side_eye',
  sweating: 'sweat', sweaty: 'sweat', nervous: 'sweat', anxious: 'sweat', awkward: 'sweat', cringe: 'sweat' };
const S3_CAST_SUFFIX = ['', 's', 'd', 'ed', 'ing', 'ly', 'y', 'ish'];
const s3Expr = n => { const k = s3n(n).replace(/^(look|looks|feel|feels|be|is)/, ''); if (!k) return null; for (const nm of [k, S3_EXPR_ALIAS[k]]) if (nm && S3_EXPR[nm]) return nm;
  const full = Object.keys(S3_EXPR).find(x => s3n(x) === k); if (full) return full;
  // prefix matches only with a real word ending ("smugly", "panicked"), never "made" → mad or "sushi" → sus
  const hit = Object.keys(S3_EXPR).concat(Object.keys(S3_EXPR_ALIAS)).find(x => { const sx = s3n(x); return sx.length >= 3 && k.startsWith(sx) && S3_CAST_SUFFIX.includes(k.slice(sx.length)) || (sx.length >= 5 && k.startsWith(sx) && k.length - sx.length <= 3); });
  return hit ? (S3_EXPR[hit] ? hit : S3_EXPR_ALIAS[hit]) : null; };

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
// ps2 style: smooth-shaded (indexed, averaged normals) low-poly shapes and plain Lambert materials (no outline, no toon bands)
function s3CastSmoothGeo(T3, key, make) { let g = S3.geos.get('sm|' + key); if (!g) { g = make(); g.computeVertexNormals(); g.computeBoundingSphere(); S3.geos.set('sm|' + key, g); } return g; }
function s3CastPs2Mat(K, hex) { const key = 'ps2|' + hex; let m = S3.mats.get(key); if (!m) { m = new K.T3.MeshLambertMaterial({ color: new K.T3.Color(hex) }); S3.mats.set(key, m); } return m; }

// ---------- wardrobe ----------
const S3_CAST_OUTFIT = {
  casual: {}, dress: { dress: 1 },
  suit: { top: ['#1f2430', '#2b2f3a', '#3a3f4f', '#4a3f3a'], bottom: 'top', sleeves: 'long', shirt: ['#f4f1ea'], lapels: 1, tie: 1, shoes: ['#1f1b1f', '#3a2a22'] },
  blazer: { top: ['#3a4a6a', '#6a4a3a', '#2f3640', '#7a6a58', '#5a3f5e'], bottom: ['#2f3a55', '#26262c', '#3b4a6e'], sleeves: 'long', shirt: ['#f4f1ea', '#1f1f24', '#e9d6c0'], lapels: 1, shoes: ['#3a2a22', '#f2efe8'] },
  tweed: { top: ['#7a5a3a', '#6b5a48', '#5a5040'], bottom: ['#4a4038', '#3b3a40'], sleeves: 'long', shirt: ['#e8e4da', '#cfd8e0'], lapels: 1, patches: '#4a3426', tie: 1, shoes: ['#3a2a22'] },
  sweater: { top: ['#4a5a7a', '#7a3a3a', '#5a6a4a', '#8a7a5a', '#3a4a5a'], bottom: ['#4a4a50', '#5a5048', '#2f3640'], sleeves: 'long', collarPts: ['#f4f1ea', '#cfdcea'], knit: 1, shoes: ['#3a2a22', '#2b2630'] },
  quarterzip: { top: ['#2b2f3a', '#3a4a6a', '#5a5f66', '#6a7a5a'], bottom: ['#c9b48a', '#3b4a5e'], sleeves: 'long', zipCollar: 1, shoes: ['#5a3f2e', '#2b2630'] },
  hoodie: { sleeves: 'long', hood: 1, pocket: 1, strings: 1 },
  tracksuit: { top: ['#3a3a8a', '#2b2630', '#a63a3a', '#2f6a5a'], bottom: 'top', sleeves: 'long', stripes: '#f4f1ea', zip: 1, shoes: ['#f2efe8'] },
  gym: { top: ['#2b2630', '#d4574e', '#3c8db3', '#5a5a64', '#f2efe6'], sleeves: 'none', shorts: 1, bottom: ['#2b2630', '#3a3a44', '#3c5a8d'], shoes: ['#f2efe8', '#d4574e'] },
  finance: { top: ['#bcd6ea', '#f2efe6', '#e9c9d3', '#d8e2ea'], sleeves: 'long', vest: ['#2b2f3a', '#3a4a6a', '#5a5f66', '#1f2430'], collar: 1, bottom: ['#c9b48a', '#3b4a5e', '#5a5f66'], shoes: ['#5a3f2e', '#2b2630'] },
  polo: { sleeves: 'short', collar: 1, bottom: ['#c9b48a', '#3b4a5e'] },
  turtleneck: { top: ['#1f1f24', '#2b2630', '#3a3a44'], sleeves: 'long', turtle: 1, bottom: ['#26262c', '#3b4a6e'], shoes: ['#f2efe8', '#2b2630'] },
  streetwear: { top: ['#e98a5b', '#f0c43f', '#8a6fb0', '#f4f1ea', '#2b2630'], sleeves: 'short', baggy: 1, graphic: 1, bottom: ['#5a5a4a', '#3a3a44', '#6b5a48'], cargo: 1, shoes: ['#f2efe8'], chunky: 1 },
  cardigan: { top: ['#c9567a', '#9a8a6a', '#5a7a8a', '#a8693a'], sleeves: 'long', shirt: ['#f4f1ea', '#f2e6c8'], open: 1, bottom: ['#3b4a5e', '#5a4a3a'] },
  longcoat: { top: ['#3a3a40', '#4a3f38', '#2b2f3a', '#5a4a3a'], sleeves: 'long', coat: 1, lapels: 1, shirt: ['#e8e4da'], bottom: ['#2b2630', '#3a3a40'], shoes: ['#1f1b1f'] },
  trench: { top: ['#b89a6a', '#a88a5a', '#c9ad7a'], sleeves: 'long', coat: 1, lapels: 1, belt: 1, shirt: ['#e8e4da'], bottom: ['#2b2630', '#3a3a40'], shoes: ['#3a2a22'] },
  labcoat: { top: ['#f6f6f2'], sleeves: 'long', coat: 1, lapels: 1, shirt: ['#bcd6ea', '#f4f1ea'], tie: 1, pen: 1, bottom: ['#4a4a50', '#3b4a5e'], shoes: ['#2b2630'] },
  chef: { top: ['#fbfaf6'], sleeves: 'long', buttons: 1, bottom: ['#2f2f36', '#3a3a44'], hat: 'chef', shoes: ['#2b2630'] },
  barista: { top: ['#f4f1ea', '#2b2630', '#3a3a44'], sleeves: 'short', apron: ['#5a3a2a', '#2b2630', '#6a4a3a'], bottom: ['#2b2630', '#3b4a5e'] },
  courier: { top: ['#f0a43a', '#3a8a5a', '#d4574e', '#3a6ab0'], sleeves: 'short', reflect: 1, thermal: 1, bottom: ['#2b2630', '#3a3a44'], hat: 'cap' },
  security: { top: ['#1f2228'], bottom: 'top', sleeves: 'short', badge: 1, armband: '#f0c43f', shoes: ['#1f1b1f'] },
  cop: { top: ['#2f4060', '#24304a'], bottom: ['#1f2838'], sleeves: 'short', badge: 1, belt: 1, hat: 'peaked', shoes: ['#1f1b1f'] },
};
const S3_CAST_OUTFIT_ALIAS = { suitandtie: 'suit', business: 'suit', formal: 'suit', tux: 'suit', tuxedo: 'suit', jacket: 'blazer', sportcoat: 'blazer', openblazer: 'blazer',
  hood: 'hoodie', sweatshirt: 'hoodie', athleisure: 'tracksuit', sweats: 'tracksuit', tank: 'gym', tanktop: 'gym', gymwear: 'gym', workout: 'gym', fleece: 'finance', vest: 'finance',
  financevest: 'finance', quarterzipvest: 'finance', financebro: 'finance', quarter: 'quarterzip', halfzip: 'quarterzip', zip: 'quarterzip', street: 'streetwear', hypebeast: 'streetwear',
  guard: 'security', bouncer: 'security', police: 'cop', officer: 'cop', delivery: 'courier', rider: 'courier', cook: 'chef', knit: 'sweater', jumper: 'sweater', pullover: 'sweater',
  sweateroveracollar: 'sweater', sweateroveracollaredshirt: 'sweater', overcoat: 'longcoat', coat: 'longcoat', topcoat: 'longcoat', raincoat: 'trench', trenchcoat: 'trench',
  lab: 'labcoat', scientist: 'labcoat', doctor: 'labcoat', professor: 'tweed', tweedjacket: 'tweed', tshirt: 'casual', tee: 'casual', plain: 'casual', shirt: 'casual', gown: 'dress', skirt: 'dress' };
const s3CastOutfitKey = x => { const k = s3n(x); if (!k) return null; return S3_CAST_OUTFIT[k] ? k : S3_CAST_OUTFIT_ALIAS[k] || null; };
// presets: a sensible outfit/look/item for a type; any field in the cast entry overrides (accessories add up). Arrays = seeded pick.
const S3_CAST_PRESET = {
  hustler: { outfit: 'blazer', accessory: ['chain', 'watch', 'sunglasses'], hair: ['slick', 'fade'], holds: 'phone', expression: 'smug' },
  ceo: { outfit: 'suit', body: 'boss', tie: ['#b83a3a', '#2f5a9a', '#7a2f5a'], hair: ['slick', 'short', 'bald'], accessory: ['watch'], holds: 'coffee', expression: 'smug' },
  intern: { outfit: 'casual', body: 'intern', top: ['#bcd6ea', '#f2efe6', '#e9d6c0'], bottom: ['#c9b48a', '#3b4a5e'], sleeves: 'long', accessory: ['lanyard', 'glasses'], hair: ['short', 'curly', 'bob'], holds: 'coffee', expression: 'sweat' },
  gymbro: { outfit: 'gym', body: 'jacked', hair: ['fade', 'buzz'], accessory: ['earbuds', 'chain'], holds: 'shaker', expression: 'determined' },
  podcaster: { outfit: 'hoodie', top: ['#3a3a44', '#5a6e8a', '#7a5a48'], hair: ['manbun', 'slick'], accessory: ['headphones', 'beard'], holds: 'mic', expression: 'smug' },
  investor: { outfit: 'finance', hair: ['slick', 'short'], accessory: ['watch'], holds: 'phone', expression: 'deadpan' },
  barista: { outfit: 'barista', hair: ['bun', 'ponytail', 'short'], holds: 'coffee', expression: 'deadpan' },
  landlord: { outfit: 'polo', body: 'boss', top: ['#e9e2d0', '#bcd6ea', '#d8c8e0'], hair: 'bald', accessory: ['mustache', 'watch', 'sunglasses'], holds: 'clipboard', expression: 'smug' },
  mom: { outfit: 'cardigan', hair: ['ponytail', 'bob'], holds: 'phone', expression: 'deadpan' },
  dad: { outfit: 'polo', body: 'round', hair: ['short', 'bald'], accessory: ['sunglasses', 'mustache'], holds: 'carkeys', expression: 'proud' },
  grandpa: { outfit: 'cardigan', body: 'elder', hair: ['bald', 'short'], hairColor: '#d8d8dc', hat: 'flatcap', accessory: ['glasses', 'mustache'], holds: 'newspaper', expression: 'neutral' },
  grandma: { outfit: 'cardigan', body: 'elder', hair: 'bun', hairColor: '#e8e4dc', accessory: ['glasses'], holds: 'cup', expression: 'happy' },
  cop: { outfit: 'cop', hair: 'short', accessory: ['sunglasses'], expression: 'deadpan' },
  mayor: { outfit: 'suit', body: 'boss', tie: '#c9a23a', accessory: ['sash', 'watch'], hair: ['short', 'slick'], expression: 'proud' },
  influencer: { outfit: 'streetwear', hair: ['long', 'ponytail', 'fade'], accessory: ['sunglasses', 'earbuds'], holds: 'phone', expression: 'happy' },
  courier: { outfit: 'courier', hair: 'short', holds: 'box', expression: 'determined' },
  chef: { outfit: 'chef', hat: 'chef', expression: 'determined' },
  security: { outfit: 'security', body: 'jacked', accessory: ['earpiece', 'sunglasses'], hair: 'buzz', expression: 'deadpan' },
  founder: { outfit: 'turtleneck', hair: ['short', 'slick'], accessory: ['glasses'], holds: 'laptop', expression: 'smug' },
  guru: { outfit: 'blazer', hair: 'manbun', accessory: ['beard', 'watch'], holds: 'mindset', expression: 'smug' },
  kid: { body: 'kid', outfit: 'hoodie', hat: 'backwards', holds: 'phone', expression: 'happy' },
  professor: { outfit: ['sweater', 'tweed'], hair: ['short', 'bald'], hairColor: ['#c9c9cf', '#e8e4dc'], accessory: ['glasses'], bottom: ['#4a4a50', '#5a5048'], holds: 'marker', expression: 'neutral' },
  trader: { outfit: 'finance', accessory: ['headset', 'watch'], hair: ['slick', 'short'], holds: 'phone', expression: 'panic' },
  analyst: { outfit: 'quarterzip', accessory: ['glasses'], hair: ['short', 'bob'], holds: 'laptop', expression: 'deadpan' },
  dean: { outfit: 'suit', body: 'boss', hair: ['short', 'bald'], hairColor: ['#c9c9cf', '#a8a8b0'], accessory: ['glasses'], tie: '#7a2f3a', expression: 'proud' },
  student: { outfit: 'hoodie', body: 'slim', accessory: ['backpack', 'earbuds'], hair: ['curly', 'short', 'ponytail'], holds: 'book', expression: 'bored' },
  recruiter: { outfit: 'blazer', hair: ['bob', 'ponytail', 'slick'], accessory: ['lanyard'], holds: 'clipboard', expression: 'happy' },
  banker: { outfit: 'suit', hair: ['slick', 'short'], accessory: ['watch'], tie: '#2f5a9a', holds: 'briefcase', expression: 'deadpan' },
  scientist: { outfit: 'labcoat', hair: ['short', 'bun'], accessory: ['glasses'], holds: 'clipboard', expression: 'confused' },
  commuter: { outfit: ['longcoat', 'trench'], hat: ['fedora', 'fedora', 'flatcap', ''], hair: 'short', holds: ['briefcase', 'newspaper', ''], expression: 'deadpan' },
};
const S3_CAST_PRESET_ALIAS = { entrepreneur: 'hustler', grindset: 'hustler', hustle: 'hustler', boss: 'ceo', executive: 'ceo', exec: 'ceo', gym: 'gymbro', bro: 'gymbro', lifter: 'gymbro',
  host: 'podcaster', podcast: 'podcaster', vc: 'investor', financebro: 'investor', finbro: 'investor', techbro: 'founder', startup: 'founder', police: 'cop', officer: 'cop',
  grandfather: 'grandpa', grandmother: 'grandma', granny: 'grandma', mother: 'mom', father: 'dad', delivery: 'courier', guard: 'security', bouncer: 'security', coach: 'guru',
  lifecoach: 'guru', teacher: 'professor', prof: 'professor', lecturer: 'professor', stockbroker: 'trader', broker: 'trader', quant: 'analyst', hr: 'recruiter', pedestrian: 'commuter', passerby: 'commuter', businessman: 'banker' };
const s3CastPresetKey = x => { const k = s3n(x); if (!k) return null; return S3_CAST_PRESET[k] ? k : S3_CAST_PRESET_ALIAS[k] || null; };
const S3_CAST_PICK_KEYS = new Set(['outfit', 'body', 'top', 'bottom', 'hair', 'hairColor', 'hat', 'holds', 'tie', 'shoes', 'expression', 'vest']);
// fill a cast entry from its preset in place (46d reads holds/expression from the same entry after the rig is built)
function s3CastApplyPreset(def, key) {
  const P = S3_CAST_PRESET[key]; if (!P) return;
  const r = rng(s3hash('pre:' + key + ':' + (def.look_seed ?? def.name ?? '')));
  for (const k in P) {
    if (k === 'accessory') { const have = asArr(def.accessory ?? def.accessories).map(String); def.accessory = [...new Set([...P.accessory, ...have])]; delete def.accessories; continue; }
    if (k === 'expression') { if (def.face == null && def.expression == null && def.mood == null) def.expression = P.expression; continue; }
    if (k === 'holds') { if (def.holds === undefined && def.item == null && def.items == null && def.carry == null && def.carries == null && def.holding == null) { const v = Array.isArray(P.holds) ? P.holds[Math.floor(r() * P.holds.length)] : P.holds; if (v) def.holds = v; } continue; }
    if (k === 'hairColor' && (def.hair_color != null)) continue;
    if (def[k] == null) { const v = Array.isArray(P[k]) && S3_CAST_PICK_KEYS.has(k) ? P[k][Math.floor(r() * P[k].length)] : P[k]; if (v !== '') def[k] = v; }
  }
}
// visual-level cast options (read from the world's scenes): "castStyle", crowd {"preset(s)", "outfits", "style"}
function s3CastCfg(Wd) {
  if (Wd._castCfg) return Wd._castCfg;
  const cfg = { style: null, crowdStyle: null, presets: [], outfits: [] };
  ((Wd.chain && Wd.chain.scenes) || []).forEach(s => { const v = (s.spec && s.spec.visual) || {};
    const st = v.castStyle ?? v.cast_style; if (st != null && cfg.style == null) cfg.style = st;
    const cr = v.crowd; if (cr && typeof cr === 'object' && !Array.isArray(cr)) {
      if (cr.style != null && cfg.crowdStyle == null) cfg.crowdStyle = cr.style;
      asArr(cr.preset ?? cr.presets ?? cr.types).forEach(p => { const k = s3CastPresetKey(p); if (k) cfg.presets.push(k); else if (p) s3warn(`unknown crowd preset "${String(p).slice(0, 30)}"`); });
      asArr(cr.outfit ?? cr.outfits).forEach(p => { const k = s3CastOutfitKey(p); if (k) cfg.outfits.push(k); else if (p) s3warn(`unknown crowd outfit "${String(p).slice(0, 30)}"`); });
    } });
  return (Wd._castCfg = cfg);
}
const s3CastStyleKey = (x, warn) => { const k = s3n(x); if (!k) return null; if (/^(faceted|facet|lowpoly|polygon|poly|lowpolyfaceted|triangles|angular)$/.test(k)) return 'faceted'; if (/^(blocky|block|blocks|toy|boxy|cubic)$/.test(k)) return 'blocky'; if (/^(ps2|ps1|realistic|real|retro|console|cutscene|ps2style|lowpolyreal)$/.test(k)) return 'ps2'; if (/^(chunky|default|cute|bighead|classic)$/.test(k)) return 'chunky'; if (warn) s3warn(`unknown cast style "${String(x).slice(0, 20)}" (chunky, blocky, ps2, faceted)`); return null; };
// creature kinds by name (S-DIRECT may route kinds through this)
function s3CastCreatureKind(x) { const k = s3n(x); if (!k || k === 'person' || k === 'human') return null;
  if (/^(rat|rats|mouse|mice|rodent|hamster)$/.test(k)) return 'rat'; if (/^(goat|goats|billygoat|sheep|ram|lamb)$/.test(k)) return 'goat';
  if (/^(pigeon|dove)/.test(k)) return 'bird'; if (/gull|bird|duck|crow|chicken|parrot/.test(k)) return 'bird'; if (/^(cat|kitten|kitty)/.test(k)) return 'cat'; if (/^(dog|puppy|doggo|pup)/.test(k)) return 'dog'; return null; }
const S3_CAST_HAIRS = ['short', 'buzz', 'bob', 'long', 'bun', 'ponytail', 'spiky', 'curly', 'afro', 'bald', 'none', 'slick', 'fade', 'manbun', 'pompadour', 'mohawk'];
const S3_CAST_HAIR_ALIAS = { slicked: 'slick', slickback: 'slick', slickedback: 'slick', greased: 'slick', combover: 'slick', crew: 'fade', crewcut: 'fade', taper: 'fade', skinfade: 'fade', topknot: 'manbun', samurai: 'manbun', quiff: 'pompadour', buzzcut: 'buzz', shaved: 'bald', ponytails: 'ponytail', pigtail: 'ponytail' };
const S3_CAST_ACCS = new Set(['glasses', 'specs', 'sunglasses', 'shades', 'scarf', 'backpack', 'apron', 'tie', 'bowtie', 'mustache', 'moustache', 'beard', 'fullbeard', 'stubble', 'goatee', 'chinstrap', 'badge', 'cape',
  'chain', 'goldchain', 'watch', 'rolex', 'earbuds', 'airpods', 'headset', 'headphones', 'podcastheadphones', 'laptopbag', 'messengerbag', 'briefcase', 'gymbag', 'duffel', 'duffelbag', 'lanyard', 'sash', 'earpiece', 'thermalbag', 'deliverybag', 'none']);

function s3Person(K, def) {
  const ck = s3CastCreatureKind(def.kind ?? def.species ?? def.type);
  if (ck === 'rat' || ck === 'goat') return s3CastCreatureShim(K, def, ck);
  const T3 = K.T3, pal = K.pal, Wd = K.Wd, cfg = s3CastCfg(Wd);
  const isExtra = /^x/.test(String(def.look_seed ?? '')) && /^extra/.test(String(def.name ?? ''));
  // crowd presets / outfits from the visual, then the entry's own preset
  if (isExtra && def.preset == null && cfg.presets.length) def.preset = cfg.presets[s3hash(def.look_seed) % cfg.presets.length];
  if (isExtra && def.outfit == null && cfg.outfits.length) def.outfit = cfg.outfits[s3hash('o' + def.look_seed) % cfg.outfits.length];
  if (def.preset != null) { const pk = s3CastPresetKey(def.preset); if (pk) s3CastApplyPreset(def, pk); else s3warn(`unknown cast preset "${String(def.preset).slice(0, 30)}" (presets: ${Object.keys(S3_CAST_PRESET).join(' ')})`); }
  const r = rng(s3hash('p:' + (def.look_seed ?? def.name ?? '') + ':' + (def.seed || 0)));
  const pick = a => Array.isArray(a) ? a[Math.floor(r() * a.length) % a.length] : a;
  const style = s3CastStyleKey(def.style ?? def.bodyStyle ?? def.body_style, true) || s3CastStyleKey(isExtra ? (cfg.crowdStyle ?? cfg.style) : cfg.style, true) || 'chunky';
  const blk = style === 'blocky', fac = style === 'faceted', ps2 = style === 'ps2' || fac;   // faceted = the ps2 skeleton, flat-shaded and chiselled (S-DUO)
  const role = s3n(def.role);
  let bk = s3n(def.body || def.build || def.shape);
  bk = S3_CAST_BODY_ALIAS[bk] || bk;
  if (bk && !S3_BODY[bk]) s3warn(`unknown body "${String(def.body ?? def.build ?? def.shape).slice(0, 20)}" (${Object.keys(S3_BODY).join(' ')})`);
  if (!S3_BODY[bk]) bk = ['kid', 'child'].includes(role) ? 'kid' : /grand|elder|old/.test(role + s3n(def.name)) ? 'elder' : pick(['base', 'base', 'round', 'slim', 'tall', 'broad', 'base']);
  const B = ps2 ? { ...S3_CAST_BODY_PS2.base, ...(S3_CAST_BODY_PS2[bk] || {}) } : { ...S3_BODY.base, ...S3_BODY[bk] };
  B.head = B.head.slice(); B.style = style;
  if (fac) { B.head = [B.head[0] * 1.42, B.head[1] * 1.3, B.head[2] * 1.36]; B.armW *= 1.15; B.legW *= 1.08; B.neck = .03; }
  if (blk) { B.head = [B.head[0] * 1.2, B.head[1] * 1.28, B.head[2] * 1.2]; B.legT *= .78; B.legS *= .78; const tw = Math.max(B.torTop, B.torBot); B.torTop = B.torBot = tw * 1.02; B.armW *= 1.18; B.legW *= 1.12; B.torH *= .9; B.neck = .015; }
  // outfit
  let ok = s3CastOutfitKey(def.outfit || def.wear || def.clothes);
  if (!ok && (def.outfit || def.clothes)) s3warn(`unknown outfit "${String(def.outfit || def.clothes).slice(0, 24)}" (${Object.keys(S3_CAST_OUTFIT).join(' ')})`);
  if (!ok) { const x = r(); ok = x < .16 && bk !== 'broad' && bk !== 'jacked' ? 'dress' : x < .26 ? 'hoodie' : x < .31 ? 'blazer' : x < .34 ? 'sweater' : 'casual'; }
  const O = S3_CAST_OUTFIT[ok];
  if (O.baggy) { B.torTop += .06; B.torBot += .08; B.torD += .04; B.armW *= 1.12; }
  const sc = s3num(def.scale, 1) * B.s;
  const skin = typeof def.skin === 'number' ? S3_SKIN[clamp(def.skin | 0, 0, 5)] : s3color(def.skin, pal, pick(S3_SKIN));
  const hairC = s3color(def.hairColor ?? def.hair_color, pal, bk === 'elder' ? pick(['#c9c9cf', '#a8a8b0', '#e8e4dc']) : pick(S3_HAIRC));
  const top = s3color(def.top ?? def.shirt ?? def.color ?? def.colour, pal, O.top ? pick(O.top) : pick(pal.cloth));
  const bottom = s3color(def.bottom ?? def.pants ?? def.trousers, pal, O.bottom === 'top' ? top : O.bottom ? pick(O.bottom) : pick(['#3b4a5e', '#4a4038', '#2f3640', '#5a6e8a', '#6b5a48', s3dark(pick(pal.cloth), .35)]));
  const shoes = s3color(def.shoes, pal, O.shoes ? pick(O.shoes) : pick(['#2b2630', '#5a3f2e', '#f2efe8', '#7a2f2f', '#2f4a5e']));
  const sleeves = def.sleeves || O.sleeves || (r() < .45 ? 'short' : 'long');
  const shorts = !!(def.shorts || O.shorts), dress = !!O.dress;
  const OUT = ps2 ? 0 : .022;
  const root = new T3.Group(); root.rotation.order = 'YXZ';
  const body = K.grp(root); body.rotation.order = 'YXZ'; body.scale.setScalar(sc);
  const ankleH = ps2 ? .07 : .09, legLen = B.legT + B.legS, hipY = legLen + ankleH;
  const pelvis = K.grp(body, 0, hipY, 0);
  const parts = [], sway = [];
  const mc = col => ps2 && typeof col === 'string' ? (fac ? s3DuoFacMat(K, col) : s3CastPs2Mat(K, col)) : col;
  const add = m => { parts.push(m); if (!ps2) s3Hull(K, m, OUT); return m; };
  const J = g => { g.rotation.order = 'YXZ'; return g; };
  // shape helpers per style: limb segments, blocks, tapered torso, ball (hands)
  const G = K.G;
  const gLimb = fac ? s3CastSmoothGeo(T3, 'flimb', () => new T3.CylinderGeometry(.5, .5, 1, 5, 1)) : ps2 ? s3CastSmoothGeo(T3, 'limb', () => new T3.CylinderGeometry(.5, .5, 1, 7, 1)) : blk ? G.cham(.05) : G.cham();
  const seg = (p, col, w, h, d, x, y, z) => add(K.mesh(p, gLimb, mc(col), w, h, d, x, y, z));
  const blkG = blk ? G.cham(.05) : G.cham();
  const block = (p, col, w, h, d, x, y, z) => add(K.mesh(p, ps2 ? s3CastSmoothGeo(T3, 'rbox', () => new T3.BoxGeometry(1, 1, 1, 1, 1, 1)) : blkG, mc(col), w, h, d, x, y, z));
  const flat = (p, col, w, h, d, x, y, z, o) => K.box(p, mc(col), w, h, d, x, y, z, { cast: false, ...(o || {}) });   // thin overlays: no hull, no shadow
  const kTor = blk ? 1 : B.torTop / B.torBot;
  const torGeo = blk ? G.cham(.05) : fac ? s3CastSmoothGeo(T3, 'ftor' + kTor.toFixed(3), () => s3DuoJit(new T3.CylinderGeometry(kTor * .5, .5, 1, 6, 2, false, Math.PI / 6), .035, 7)) : ps2 ? s3CastSmoothGeo(T3, 'tor' + kTor.toFixed(3), () => new T3.CylinderGeometry(kTor * .5, .5, 1, 8, 1, false, Math.PI / 8)) : G.taper(kTor);
  // legs / skirt
  const longCoat = !!O.coat;
  if (dress) add(K.mesh(pelvis, G.taper(.78), mc(top), B.pelW * 1.12, .34, B.torD * 1.15, 0, -.06, 0));
  else block(pelvis, bottom, B.pelW * (ps2 ? .92 : 1), .2, B.torD * (ps2 ? .82 : .94), 0, .02, 0);
  const hip = [], kn = [], an = [], sh = [], el = [], hand = [];
  const shoeW = O.chunky ? 1.3 : 1.12;
  [1, -1].forEach((sd, k) => {
    const hg = J(K.grp(pelvis, sd * (B.legW / 2 + .035 * (ps2 ? .5 : 1)), 0, 0)); hip[k] = hg;
    seg(hg, dress ? skin : bottom, B.legW, B.legT + .02, B.legW * (ps2 ? 1.05 : 1), 0, -B.legT / 2, 0);
    if (O.cargo) flat(hg, s3dark(bottom, .15), .03, .14, .13, sd * (B.legW / 2 + .012), -B.legT * .55, 0);
    if (O.stripes) flat(hg, O.stripes, .012, B.legT, .04, sd * (B.legW / 2 + .006), -B.legT / 2, 0);
    const kg = J(K.grp(hg, 0, -B.legT, 0)); kn[k] = kg;
    seg(kg, dress || shorts ? skin : bottom, B.legW * .9, B.legS + .02, B.legW * (ps2 ? .95 : .9), 0, -B.legS / 2, 0);
    if (O.stripes && !shorts) flat(kg, O.stripes, .012, B.legS, .04, sd * (B.legW * .45 + .006), -B.legS / 2, 0);
    const ag = J(K.grp(kg, 0, -B.legS, 0)); an[k] = ag;
    block(ag, shoes, B.legW * shoeW, ps2 ? .08 : .12 * (O.chunky ? 1.15 : 1), ps2 ? .26 : .32 * (O.chunky ? 1.08 : 1), 0, -ankleH + (ps2 ? .04 : .06), ps2 ? .04 : .05);
  });
  // torso
  const spine = J(K.grp(pelvis, 0, .08, 0));
  add(K.mesh(spine, torGeo, mc(top), B.torBot, B.torH, B.torD, 0, B.torH / 2, 0));
  const zf = y => B.torD / 2 * (1 + (kTor - 1) * y / B.torH) * (ps2 ? .93 : 1) + .006, rxF = Math.atan((B.torD / 2) * (kTor - 1) / B.torH), wAt = y => B.torBot * (1 + (kTor - 1) * y / B.torH);
  const front = (col, w, h, yc, o = {}) => flat(spine, col, w, h, .02, o.x || 0, yc, zf(yc) + (o.dz || 0), { rx: rxF, rz: o.rz, basic: o.basic });
  const back = (col, w, h, yc, o = {}) => flat(spine, col, w, h, .02, o.x || 0, yc, -zf(yc) - (o.dz || 0), { rx: -rxF, rz: o.rz });
  const swayG = (parent, x, y, z, k, o = {}) => { const g = K.grp(parent, x, y, z); g.rotation.order = 'XYZ'; if (o.bx) g.rotation.x = o.bx; sway.push({ g, k, kz: o.kz ?? .6, bx: o.bx || 0, bz: 0, front: !!o.front }); return g; };
  const shirtC = O.shirt ? s3color(def.shirtColor ?? def.shirt_color, pal, pick(O.shirt)) : null;
  const H = B.torH;
  // coat skirt (long coat / trench / lab coat): hangs from the waist to the knees, sways with the walk
  if (longCoat) { const cg = swayG(pelvis, 0, .06, 0, .12, { kz: .2 }); add(K.mesh(cg, G.taper(1 / 1.18), mc(top), B.pelW * 1.28, B.legT * .95, B.torD * 1.12, 0, -B.legT * .45, 0)); if (O.belt) flat(spine, s3dark(top, .2), wAt(.06) + .02, .06, B.torD + .03, 0, .06, 0); }
  if (shirtC && O.lapels) { // V of shirt between lapels
    front(shirtC, B.torTop * .3, H * .42, H * .76);
    [1, -1].forEach(sd => front(s3dark(top, .22), .07, H * .5, H * .72, { x: sd * B.torTop * .16, rz: sd * .32, dz: .006 }));
  }
  if (shirtC && O.open) { front(shirtC, B.torTop * .22, H * .95, H * .5); for (let i = 0; i < 3; i++) front('#2a2430', .025, .025, H * (.25 + i * .22), { x: B.torTop * .14, dz: .004, basic: true }); }
  const tieWanted = O.tie || asArr(def.accessory ?? def.accessories).map(s3n).includes('tie');
  let tieG = null;
  if (tieWanted && (O.tie || shirtC)) { const tc = s3color(def.tie, pal, pal.awn[0]); tieG = swayG(spine, 0, H - .035, zf(H - .035) + .012, .5, { front: true, kz: .5 }); flat(tieG, s3dark(tc, .1), .06, .05, .025, 0, -.02, 0); flat(tieG, tc, .065, H * .5, .018, 0, -H * .27, 0); }
  if (O.collar) [1, -1].forEach(sd => front(top === '#f2efe6' ? '#e6e2d8' : s3mix(top, '#ffffff', .25), .1, .06, H - .03, { x: sd * .06, rz: sd * .5, dz: .006 }));
  if (O.collarPts) { const cc = pick(O.collarPts); [1, -1].forEach(sd => front(cc, .08, .05, H - .035, { x: sd * .05, rz: sd * .55, dz: .008 })); flat(spine, s3dark(top, .1), B.torTop * .5, .05, B.torD * .55, 0, H - .015, 0); }
  if (O.knit) { front(s3dark(top, .12), wAt(.05) * .98, .05, .05); }
  if (O.vest) { const vc = s3color(def.vest, pal, pick(O.vest)); add(K.mesh(spine, torGeo, mc(vc), B.torBot + .045, H * .86, B.torD + .05, 0, H * .45, 0)); front(s3dark(vc, .25), .012, H * .8, H * .45, { dz: .03 }); }
  if (O.zipCollar) { flat(spine, top, B.torTop * .55, .09, B.torD * .7, 0, H + .02, 0); front('#c9ccd2', .014, H * .3, H * .82, { dz: .004 }); }
  if (O.turtle) add(K.cyl(spine, mc(top), .11 * (ps2 ? .5 : 1), .13, 0, H + .04, 0, 8));
  if (O.hood) { const hg = swayG(spine, 0, H - .02, -zf(H) - .02, .25, { kz: .3 }); add(K.cham(hg, mc(s3dark(top, .06)), B.torTop * .62, .2, .16, 0, .05, -.04)); }
  if (O.strings) [1, -1].forEach(sd => { const g = swayG(spine, sd * .06, H - .06, zf(H - .06) + .01, .7, { front: true }); flat(g, '#f4f1ea', .02, .14, .02, 0, -.07, 0); });
  if (O.pocket) front(s3dark(top, .08), wAt(.18) * .62, H * .24, H * .18);
  if (O.zip) front(O.stripes || '#f4f1ea', .014, H * .95, H * .5);
  if (O.graphic) { const gc = s3mix(top, top === '#2b2630' ? '#f0c43f' : '#2a2430', .8); front(gc, B.torTop * .42, H * .3, H * .62); front(s3mix(top, '#ffffff', .6), B.torTop * .2, H * .14, H * .62, { dz: .004, rz: .785 }); }
  if (O.buttons) [1, -1].forEach(sd => { for (let i = 0; i < 3; i++) front('#d8d2c4', .035, .035, H * (.38 + i * .18), { x: sd * B.torTop * .14, dz: .004 }); });
  if (O.apron) { const ac = pick(O.apron); front(ac, wAt(.3) * .8, H * .7, H * .38); flat(pelvis, ac, B.pelW * .9, .3, .02, 0, -.12, B.torD / 2 + .01); flat(spine, ac, .03, .1, .02, -.08, H + .01, zf(H) * .9); flat(spine, ac, .03, .1, .02, .08, H + .01, zf(H) * .9); }
  if (O.reflect) { front('#e8eef2', wAt(H * .42) * .98, .05, H * .42); back('#e8eef2', wAt(H * .42) * .98, .05, H * .42); }
  if (O.thermal) { const bg = swayG(spine, 0, H * .95, -zf(H * .5) - .02, .12, { kz: .25 }); add(K.cham(bg, mc(pick(['#3a8a5a', '#d4574e', '#f0a43a']).replace(top, '#2b2630')), B.torTop * 1.05, .48, .36, 0, -.24, -.18)); }
  if (O.badge || O.belt) {
    if (O.badge) K.mesh(spine, G.circ(6), '#f0c43f', .08, .09, 1, B.torTop * .22, H * .72, zf(H * .72) + .008, { basic: true, cast: false });
    if (O.belt && !longCoat) { flat(pelvis, '#1f1b1f', B.pelW + .02, .06, B.torD * .98, 0, .1, 0); flat(pelvis, '#c9ccd2', .06, .045, .02, 0, .1, B.torD * .49 + .01); }
  }
  if (O.pen) front('#3c5a8d', .02, .1, H * .66, { x: B.torTop * .24, dz: .01 });
  // arms
  function el_(sd) { return el[sd > 0 ? 0 : 1] || spine; }
  [1, -1].forEach((sd, k) => {
    const sg = J(K.grp(spine, sd * (ps2 ? B.torTop / 2 * .9 + B.armW / 2 - .01 : B.torTop / 2 + B.armW / 2 - .005), H - B.armW * .55, 0)); sh[k] = sg;
    seg(sg, sleeves === 'none' ? skin : top, B.armW, B.armU + .02, B.armW, 0, -B.armU / 2 + .01, 0);
    if (O.stripes) flat(sg, O.stripes, .012, B.armU, .04, sd * (B.armW / 2 + .006), -B.armU / 2, 0);
    if (O.reflect) flat(sg, '#e8eef2', B.armW + .012, .04, B.armW + .012, 0, -B.armU * .55, 0);
    if (O.armband && sd > 0) flat(sg, O.armband, B.armW + .014, .05, B.armW + .014, 0, -B.armU * .4, 0);
    const eg = J(K.grp(sg, 0, -B.armU, 0)); el[k] = eg;
    seg(eg, sleeves === 'short' || sleeves === 'none' ? skin : top, B.armW * .92, B.armL + .02, B.armW * .92, 0, -B.armL / 2, 0);
    if (O.stripes && sleeves === 'long') flat(eg, O.stripes, .012, B.armL, .04, sd * (B.armW * .46 + .006), -B.armL / 2, 0);
    const hgp = J(K.grp(eg, 0, -B.armL - .04 * (ps2 ? .6 : 1), 0)); hand[k] = hgp;
    if (blk) block(hgp, skin, .15, .14, .15, 0, .01, 0);
    else if (fac) s3DuoHand(K, hgp, mc(skin), sd, B.armW, add);
    else if (ps2) add(K.mesh(hgp, s3CastSmoothGeo(T3, 'hand', () => new T3.IcosahedronGeometry(.5, 1)), mc(skin), .075, .1, .06, 0, -.01, 0));
    else add(K.ico(hgp, skin, .085, 0, 0, 0));
  });
  if (O.patches) [1, -1].forEach(sd => flat(el_(sd), O.patches, B.armW * .7, .09, .03, 0, -B.armL * .35, -B.armW * .45));
  if (O.collarPts) [1, -1].forEach(sd => flat(el_(sd), s3mix(top, '#ffffff', .1), B.armW, .035, B.armW, 0, -B.armL + .03, 0));
  const neck = J(K.grp(spine, 0, H, 0));
  add(K.cyl(neck, mc(skin), ps2 ? .045 : .085, .14, 0, .02, 0, 8));
  const [hw, hh, hd] = B.head;
  const head = J(K.grp(neck, 0, B.neck + hh / 2, 0));
  if (fac) add(K.mesh(head, s3CastSmoothGeo(T3, 'fhead', () => s3DuoHeadGeo(T3)), mc(skin), hw, hh, hd, 0, 0, 0));
  else if (ps2) add(K.mesh(head, s3CastSmoothGeo(T3, 'head', () => { const g = new T3.IcosahedronGeometry(.5, 1); return g; }), mc(skin), hw, hh, hd, 0, 0, 0));
  else if (blk) add(K.mesh(head, G.cham(.07), skin, hw, hh, hd, 0, 0, 0));
  else add(K.cham(head, skin, hw, hh, hd, 0, 0, 0));
  if (fac) { add(K.mesh(head, s3CastSmoothGeo(T3, 'fjaw', () => s3DuoJit(new T3.IcosahedronGeometry(.5, 0), .04, 3)), mc(s3dark(skin, .03)), hw * .74, hh * .36, hd * .7, 0, -hh * .3, hd * .1)); [1, -1].forEach(sd => add(K.mesh(head, s3CastSmoothGeo(T3, 'ear', () => new T3.IcosahedronGeometry(.5, 0)), mc(s3dark(skin, .06)), .035, .07, .045, sd * hw * .5, -hh * .02, 0))); }
  else if (ps2) { add(K.mesh(head, s3CastSmoothGeo(T3, 'jaw', () => new T3.IcosahedronGeometry(.5, 1)), mc(skin), hw * .78, hh * .42, hd * .82, 0, -hh * .26, hd * .06)); [1, -1].forEach(sd => add(K.mesh(head, s3CastSmoothGeo(T3, 'ear', () => new T3.IcosahedronGeometry(.5, 0)), mc(s3dark(skin, .05)), .03, .06, .04, sd * hw * .5, 0, 0))); }
  // ---- face (unlit painted features on the front of the head; bold so they survive low-res looks) ----
  const ink = '#2a2430', FB = { basic: true, cast: false, recv: false };
  const fs = ps2 ? hw / .52 : hw / .62;
  const F = K.grp(head, 0, fac ? hh * .04 : ps2 ? hh * .02 : 0, hd / 2 + (fac ? -.012 : ps2 ? -.005 : .004)); F.scale.setScalar(fac ? fs * 1.08 : fs);
  if (!ps2) K.cham(F, s3dark(skin, .08), .07, .06, .06, 0, -.045, .01);   // nose
  else if (fac) K.mesh(F, s3CastSmoothGeo(T3, 'fnose', () => new T3.ConeGeometry(.5, 1, 3)), mc(s3dark(skin, .1)), .06, .1, .06, 0, -.04, .02, { cast: false, rx: -.35 });
  else K.box(F, s3dark(skin, .12), .05, .09, .04, 0, -.05, .0, { cast: false });
  // B-BAG "powder nose": white dusting on the nose tip and a little under it (hidden until the director turns it on)
  const powder = K.grp(F, 0, 0, 0); { const W_ = '#fbfbf8', P_ = { basic: true, cast: false, recv: false };
    if (!ps2) { K.cham(powder, W_, .1, .05, .074, 0, -.028, .016, P_); K.box(powder, W_, .085, .026, .012, 0, -.086, .04, P_);
      const hz = new T3.MeshBasicMaterial({ color: new T3.Color('#ffffff'), transparent: true, opacity: .45, depthWrite: false }); K.mesh(powder, K.G.circ(16), hz, .24, .17, 1, 0, -.05, .046, { cast: false }); }
    else { K.box(powder, W_, .062, .04, .03, 0, -.07, fac ? .05 : .025, P_); K.box(powder, W_, .045, .016, .01, 0, -.11, fac ? .045 : .03, P_); }
    [[-.055, -.105], [.05, -.1], [.075, -.06], [-.075, -.05], [.02, -.12], [-.02, .005]].forEach(([px, py], i) => K.box(powder, W_, .02, .02, .006, px, py, (ps2 ? .03 : .048) + i * .001, P_)); }
  powder.visible = false;
  // B-BAG "dust": a whole-face white dusting (after a sneeze cloud) - a pale veil plus flecks over brows, cheeks and chin
  const dust = K.grp(F, 0, 0, 0); { const W_ = '#fbfbf8', P_ = { basic: true, cast: false, recv: false }, z0 = ps2 ? .034 : .05, r = rng(7349);
    // a soft veil (radial falloff, no hard rim) and round flecks of mixed size and strength - powder, not pixels
    const vt = S3.dustVeil || (S3.dustVeil = (() => { const cv = document.createElement('canvas'); cv.width = cv.height = 64; const g = cv.getContext('2d'), gr = g.createRadialGradient(32, 32, 4, 32, 32, 31);
      gr.addColorStop(0, 'rgba(255,255,255,.55)'); gr.addColorStop(.6, 'rgba(255,255,255,.35)'); gr.addColorStop(1, 'rgba(255,255,255,0)'); g.fillStyle = gr; g.fillRect(0, 0, 64, 64); const tx = new T3.CanvasTexture(cv); if (T3.SRGBColorSpace) tx.colorSpace = T3.SRGBColorSpace; return tx; })());
    K.mesh(dust, K.G.plane ? K.G.plane() : K.G.circ(20), new T3.MeshBasicMaterial({ map: vt, transparent: true, depthWrite: false }), .56, .5, 1, 0, -.01, z0 - .002, { cast: false });
    const fm = [.95, .7, .45].map(op => new T3.MeshBasicMaterial({ color: new T3.Color(W_), transparent: true, opacity: op, depthWrite: false }));
    for (let i = 0; i < 46; i++) { const a = r() * TAU, d = Math.sqrt(r()), sz = .006 + r() * r() * .02; K.mesh(dust, K.G.circ(8), fm[i % 3], sz, sz * (.8 + r() * .4), 1, Math.cos(a) * d * .22, -.02 + Math.sin(a) * d * .19, z0 + i * .0003, { cast: false }); } }
  dust.visible = false;
  const LG = K.grp(F); LG.visible = false;   // F-FACE: the old painted eyes/brows/mouths stay as hidden state holders (46g draws the face)
  const eyes = [], hl = [], caret = [], brow = [], pup = [], scl = [], hlx = [];
  const eW = fac ? .075 : ps2 ? .09 : .105, eH = fac ? .085 : ps2 ? .1 : .135, eX = fac ? .105 : ps2 ? .1 : .14, eZ = fac ? .004 : 0, nC = fac ? 6 : 14;
  [1, -1].forEach((sd, k) => {
    const eg = K.grp(LG, sd * eX, .035, .002 + eZ); eyes[k] = eg;
    scl[k] = K.grp(eg); K.mesh(scl[k], G.circ(nC), '#fbfbf6', eW * (fac ? 1.9 : 1.6), eH * (fac ? 1.25 : 1.3), 1, 0, 0, 0, FB); K.mesh(scl[k], G.ring(.4, nC), ink, eW * (fac ? 2.05 : 1.75), eH * (fac ? 1.38 : 1.42), 1, 0, 0, .0005, FB); scl[k].visible = false;
    pup[k] = K.mesh(eg, G.circ(nC), ink, eW, eH, 1, 0, 0, .001, FB);
    hlx[k] = .02 * sd * -1 + .014; hl[k] = K.mesh(eg, G.circ(8), '#ffffff', .038 * (ps2 ? .7 : 1), .038 * (ps2 ? .7 : 1), 1, hlx[k], .032, .002, FB);
    const cg = K.grp(LG, sd * eX, .035, .002 + eZ); cg.visible = false; caret[k] = cg;
    K.box(cg, ink, .085, .028, .004, -.028, -.014, 0, { ...FB, rz: .6 }); K.box(cg, ink, .085, .028, .004, .028, -.014, 0, { ...FB, rz: -.6 });
    brow[k] = fac ? K.mesh(LG, G.circ(3, sd > 0 ? 0 : Math.PI), s3dark(hairC, .35), .2, .06, 1, sd * eX, .15, .004 + eZ, FB) : K.box(LG, s3dark(hairC, .3), ps2 ? .12 : .15, ps2 ? .03 : .042, .006, sd * eX, .15, .003 + eZ, FB);
  });
  const mouths = {}, mg = K.grp(LG, 0, ps2 ? -.16 : -.13, ps2 ? .012 : .003), mink = '#5b2834';
  if (!ps2) mg.scale.setScalar(1.15);
  mouths.smile = K.mesh(mg, G.ring(.3, 10, Math.PI, Math.PI), ink, .16, .16, 1, 0, .045, 0, FB);
  mouths.frown = K.mesh(mg, G.ring(.3, 10, 0, Math.PI), ink, .15, .15, 1, 0, -.04, 0, FB);
  mouths.flat = K.box(mg, ink, .12, .026, .004, 0, 0, 0, FB);
  mouths.o = K.mesh(mg, G.ring(.25, 12), ink, .075, .085, 1, 0, -.005, 0, FB);
  mouths.open = K.mesh(mg, G.circ(14), mink, .11, .09, 1, 0, -.01, 0, FB);
  { const g = K.grp(mg); K.mesh(g, G.circ(12, Math.PI, Math.PI), mink, .17, .17, 1, 0, .03, 0, FB); K.box(g, '#ffffff', .12, .024, .002, 0, .018, .001, FB); mouths.grin = g; }
  mouths.smirk = K.mesh(mg, G.ring(.3, 8, Math.PI * 1.2, Math.PI * .65), ink, .15, .15, 1, .03, .04, 0, { ...FB, rz: .22 });
  { const g = K.grp(mg); [-1, 0, 1].forEach(i => K.box(g, ink, .05, .022, .004, i * .04, 0, 0, { ...FB, rz: i === 0 ? -.55 : .55 })); mouths.wavy = g; }
  { const g = K.grp(mg); K.box(g, ink, .2, .09, .002, 0, 0, 0, FB); K.box(g, '#fbfbf6', .17, .06, .002, 0, 0, .001, FB); [-1, 1].forEach(i => K.box(g, ink, .012, .06, .002, i * .045, 0, .002, FB)); K.box(g, ink, .17, .01, .002, 0, 0, .002, FB); mouths.teeth = g; }
  { const g = K.grp(mg); K.mesh(g, G.circ(5, Math.PI / 2 + Math.PI / 5), mink, .22, .17, 1, 0, -.02, 0, FB); K.box(g, '#fbfbf6', .13, .028, .002, 0, .035, .001, FB); mouths.wail = g; }
  Object.values(mouths).forEach(m => { m.visible = false; });
  const cx = ps2 ? .14 : .2; const blush = [1, -1].map(sd => K.mesh(F, G.circ(10), '#f29a96', .08, .05, 1, sd * cx, -.065, .001 + eZ * .5, FB));
  // live face extras (hidden until an expression asks)
  const xf = {};
  xf.flush = [1, -1].map(sd => K.mesh(F, G.circ(10), '#e0544e', .13, .08, 1, sd * cx, -.06, .0015 + eZ * .5, FB));
  xf.tears = [1, -1].map(sd => { const g = K.grp(F, sd * eX, -.02, .004 + eZ); K.box(g, '#6fc3f0', .05, .2, .002, 0, -.1, 0, FB); K.box(g, '#bfe6fb', .018, .16, .002, -.012 * sd, -.09, .001, FB); return g; });
  xf.sweat = K.grp(F, ps2 ? -.19 : -.27, .17, .01); K.mesh(xf.sweat, G.circ(10), '#8fd3f5', .07, .1, 1, 0, 0, 0, FB); K.mesh(xf.sweat, G.circ(3, Math.PI / 2), '#8fd3f5', .07, .07, 1, 0, .05, 0, FB); K.mesh(xf.sweat, G.circ(6), '#ffffff', .022, .03, 1, -.012, .008, .001, FB);
  xf.vein = K.grp(F, ps2 ? .13 : .2, .23, .01); [[0, .02, .5], [0, -.02, -.5], [.02, 0, -.5 + Math.PI / 2], [-.02, 0, .5 + Math.PI / 2]].forEach(([x, y, a]) => K.box(xf.vein, '#d23c3c', .055, .02, .002, x * 1.4, y * 1.4, 0, { ...FB, rz: a }));
  [...xf.flush, ...xf.tears, xf.sweat, xf.vein].forEach(m => { m.visible = false; });
  head.children.forEach(m => { if (m.isMesh) m.userData.s3skin = 1; });   // F-FACE: the decals fit to these (not hair/hats)
  // ---- hair, hats, accessories ----
  let hairS = s3n(def.hair || (bk === 'elder' ? pick(['bun', 'short', 'bald']) : pick(['short', 'short', 'bob', 'bun', 'spiky', 'curly', 'long', 'ponytail', 'bald', 'fade', 'slick'])));
  hairS = S3_CAST_HAIR_ALIAS[hairS] || hairS;
  if (!S3_CAST_HAIRS.includes(hairS)) { s3warn(`unknown hair "${String(def.hair).slice(0, 20)}" (${S3_CAST_HAIRS.join(' ')})`); hairS = 'short'; }
  let hatS = s3n(def.hat || O.hat || '');
  if (def.backwards && /cap|snapback|baseball/.test(hatS)) hatS = 'backwards';
  const P = { head, spine, neck, F, el, sh, pelvis, hand, swayG, sway, front, back, zf, flat, block, mc, ps2, blk, skin, hairC, top, isExtra };
  const nH0 = head.children.length;
  if (ps2) s3CastHairPs2(K, { ...P, fac }, hairS, hairC, hw, hh, hd, !!hatS && hatS !== 'none', add);
  else s3Hair(K, head, hairS, hairC, hw, hh, hd, !!hatS && hatS !== 'none', add, P);
  if (typeof s3FaceFringeLift === 'function') s3FaceFringeLift(K, { B: { head: [hw, hh, hd] }, style }, head.children.slice(nH0));   // F-FACE: no fringe over eyes/brows
  if (hatS && hatS !== 'none') s3Hat(K, head, hatS, s3color(def.hatColor ?? def.hat_color, pal, hatS === 'fedora' ? pick(['#3a3a40', '#5a4a3a', '#2b2f3a']) : pick(pal.awn)), hw, hh, hd, add, P);
  const acc = asArr(def.accessory ?? def.accessories ?? def.extras).map(s3n);
  if (def.glasses) acc.push('glasses');
  if (def.beard) acc.push(typeof def.beard === 'string' ? s3n(def.beard) + (/beard$/.test(s3n(def.beard)) ? '' : s3n(def.beard) === 'full' ? 'beard' : '') : 'beard');
  const R = { kind: 'person', def, B, sc, root, body, pelvis, spine, neck, head, hip, kn, an, sh, el, hand, hipY, ankleH, height: 0, style,
    face: { eyes, hl, caret, brow, mouths, blush, mg, pup, scl, hlx, eW, eH, powder, dust, ...xf }, parts, q: new Float32Array(NQ), held: {}, propG: {},
    sway, seed: s3hash('live:' + (def.look_seed ?? def.name ?? '')), tie: !!tieG, watch: false, glint: null, iphone: null, fac, fing: fac ? hand.map(h => h.userData.fing) : null };
  acc.forEach(a => { if (a === 'tie' && tieG) return; s3Acc(K, P, a, def, B, hw, hh, hd, add, top, R); });
  if (typeof s3FaceBuild === 'function') { try { s3FaceBuild(K, R, { skin, hairC, F }); s3FaceCheckHair(K, R); } catch (e) { s3warn('face: ' + (e && e.message || e)); } }   // F-FACE decals
  // idle phone (left hand) for the "check phone" idle gesture
  { const g = K.grp(hand[0], 0, -.04, .03); g.rotation.set(-1.2, Math.PI, 0); K.box(g, '#2b2630', .09, .17, .02, 0, .06, .05); K.box(g, '#9fd0e6', .075, .14, .004, 0, .06, .062, { basic: true, cast: false }); g.visible = false; R.iphone = g; if (ps2) g.scale.setScalar(.75); }
  R.height = (hipY + .08 + B.torH + B.neck + hh) * sc;
  R.shB = sh.map(g => g.position.y);
  // the gesture menu for idle life (what fits this character)
  R.gests = ['phone', 'scratch', 'lookaround', 'neckroll', 'behind', 'shift', 'cross', 'watch', 'nod'];
  if (R.tie) R.gests.push('tie', 'tie');
  if (R.watch) R.gests.push('watch', 'watch');
  if (/blazer|suit|tweed/.test(ok)) R.gests.push('cuffs');
  // author override: "idle": ["phone", "watch"] (menu of idle gestures) or "idle": "none"
  if (def.idle != null) { const ls = asArr(def.idle).map(s3n).filter(x => S3_CAST_GESTS.includes(x)); if (def.idle === false || s3n(def.idle) === 'none') R.gests = []; else if (ls.length) { R.gests = ls; R.idleForce = true; } else s3warn(`unknown idle gesture "${String(def.idle).slice(0, 24)}" (${S3_CAST_GESTS.join(' ')})`); }
  // fewer draw calls: merge the static meshes of each joint (one mesh per material + one outline per joint)
  s3CastMergeRig(K, [pelvis, ...hip, ...kn, ...an, spine, ...sh, ...el, ...hand, neck, head, ...sway.map(s => s.g)]);
  s3CastLiveInstall(K, R);
  return R;
}
function s3CastMergeRig(K, groups) {
  const T3 = K.T3; if (!T3.mergeGeometries) return;
  for (const g of groups) {
    const buckets = new Map();
    for (const o of g.children) {
      if (!o.isMesh || o.userData.live) continue;
      o.updateMatrix();
      const geo = o.geometry, key = o.material.uuid + (o.castShadow ? 'c' : '') + (o.receiveShadow ? 'r' : '') + (geo.index ? 'i' : 'n') + Object.keys(geo.attributes).sort().join(',');
      let b = buckets.get(key); if (!b) buckets.set(key, b = { mat: o.material, cast: o.castShadow, recv: o.receiveShadow, list: [] }); b.list.push(o);
    }
    buckets.forEach(b => {
      if (b.list.length < 2) return;
      const gs = b.list.map(o => o.geometry.clone().applyMatrix4(o.matrix));
      let m = null; try { m = T3.mergeGeometries(gs, false); } catch (e) { m = null; }
      gs.forEach(x => x.dispose()); if (!m) return;
      const mesh = new T3.Mesh(m, b.mat); mesh.castShadow = b.cast; mesh.receiveShadow = b.recv;
      b.list.forEach(o => g.remove(o)); g.add(mesh);
    });
  }
}
function s3Hair(K, head, st, col, hw, hh, hd, hat, add, P) {
  const top = hh / 2;
  if (st === 'bald' || st === 'none') return;
  const cap = (h = .14) => add(K.cham(head, col, hw + .05, h, hd + .05, 0, top + .01 - (.14 - h) / 2, -.005));
  const back = (h = .55) => add(K.box(head, col, hw + .05, hh * h, .09, 0, hh * (.5 - h / 2) - .005, -hd / 2 - .02));
  const sides = (h = .34, c = col) => [1, -1].forEach(sd => add(K.box(head, c, .07, hh * h, hd * .62, sd * (hw / 2 + .022), hh * (.5 - h / 2) - .01, -hd * .14)));
  const fringe = (w = .7) => add(K.box(head, col, hw * w, .075, .06, -hw * (1 - w) / 4, top - .045, hd / 2 + .012));
  const sw = (x, y, z, k, o) => P ? P.swayG(head, x, y, z, k, o) : K.grp(head, x, y, z);
  if (st === 'fade') { if (!hat) cap(.1); back(.35); sides(.28, s3mix(col, P ? P.skin : '#c9a080', .45)); return; }
  if (st === 'slick') { if (!hat) { add(K.cham(head, col, hw + .06, .16, hd + .07, 0, top + .02, -.02)); K.box(head, s3mix(col, '#ffffff', .35), hw * .5, .02, hd * .6, -hw * .12, top + .1, -.02, { cast: false }); } back(.55); sides(.3); return; }
  if (st === 'pompadour' || st === 'mohawk') { if (!hat) cap(.1); back(.45); if (st === 'pompadour') sides(.3); if (!hat) add(K.cham(head, col, st === 'mohawk' ? .14 : hw * .8, .2, hd * .8, 0, top + .1, .03)); return; }
  if (!hat) cap();
  if (st === 'short' || st === 'buzz') { back(.5); sides(.3); if (!hat) fringe(.62); }
  else if (st === 'bob' || st === 'long') { const h = st === 'long' ? 1.25 : .92; const g = sw(0, top, -hd / 2 - .02, st === 'long' ? .3 : .15, { kz: .2 }); add(K.box(g, col, hw + .05, hh * h, .09, 0, -hh * h / 2 - .005, 0)); sides(st === 'long' ? .9 : .78); if (!hat) fringe(.9); }
  else if (st === 'bun' || st === 'manbun') { back(st === 'manbun' ? .45 : .6); sides(st === 'manbun' ? .26 : .4); if (!hat || st === 'manbun') { const g = sw(0, top + .02, -hd * .2, .35, { bx: 0 }); add(K.ico(g, col, st === 'manbun' ? .1 : .14, 0, .08, -.02)); } }
  else if (st === 'ponytail') { back(.55); sides(.3); if (!hat) fringe(.5); const g = sw(0, top - .05, -hd / 2 - .06, .8, { bx: -.5, kz: .9 }); add(K.cham(g, col, .14, .32, .13, 0, -.14, 0)); }
  else if (st === 'spiky') { back(.5); sides(.28); if (!hat) for (let i = 0; i < 5; i++) { const m = K.cone(head, col, .085, .2, (i - 2) * .11, top + .1, -.02 - Math.abs(i - 2) * .03, 5); m.rotation.x = -.35; m.rotation.z = (i - 2) * -.18; add(m); } }
  else if (st === 'curly' || st === 'afro') { back(.6); sides(.4); const n = st === 'afro' ? 9 : 7, R = st === 'afro' ? .15 : .1; for (let i = 0; i < n; i++) { const a = (i / (n - 1) - .5) * 2.6; add(K.ico(head, col, R, Math.sin(a) * hw * .45, top + .03 + Math.cos(a) * .05, -.05 - Math.abs(Math.sin(a)) * .08)); } }
  else { back(.5); sides(.3); }
}
// ps2 hair: smooth shells around a realistic head
function s3CastHairPs2(K, P, st, col, hw, hh, hd, hat, add) {
  if (st === 'none') return;
  const T3 = K.T3, sg = P.fac ? s3CastSmoothGeo(T3, 'fhair', () => s3DuoJit(new T3.IcosahedronGeometry(.5, 1), .045, 11)) : s3CastSmoothGeo(T3, 'hair', () => new T3.IcosahedronGeometry(.5, 1)), m = P.mc(col), head = P.head;
  const shell = (sx, sy, sz, x, y, z) => add(K.mesh(head, sg, m, sx, sy, sz, x, y, z));
  if (st === 'bald') { shell(hw * 1.04, hh * .45, hd * .9, 0, -hh * .02, -hd * .08); return; }   // a fringe of hair around the back and sides
  if (!hat) shell(hw * 1.08, hh * (st === 'fade' || st === 'buzz' ? .62 : .72), hd * 1.06, 0, hh * (st === 'slick' ? .32 : .29), -hd * .06);
  shell(hw * 1.05, hh * .7, hd * .8, 0, hh * .04, -hd * .14);
  if (st === 'long' || st === 'bob') { const g = P.swayG(head, 0, hh * .2, -hd * .3, .25, { kz: .2 }); add(K.mesh(g, sg, m, hw * 1.1, hh * (st === 'long' ? 1.1 : .75), hd * .45, 0, -hh * (st === 'long' ? .45 : .3), 0)); }
  if (st === 'bun' || st === 'manbun') { const g = P.swayG(head, 0, hh * .4, -hd * .38, .3); add(K.mesh(g, sg, m, .08, .08, .08, 0, .02, -.02)); }
  if (st === 'ponytail') { const g = P.swayG(head, 0, hh * .2, -hd * .48, .8, { bx: -.4, kz: .9 }); add(K.mesh(g, sg, m, .06, .2, .06, 0, -.09, 0)); }
  if (st === 'curly' || st === 'afro') shell(hw * 1.3, hh * .8, hd * 1.2, 0, hh * .28, -hd * .1);
  if (st === 'spiky' || st === 'pompadour' || st === 'mohawk') shell(hw * .7, hh * .35, hd * .6, 0, hh * .48, hd * .1);
}
function s3Hat(K, head, st, col, hw, hh, hd, add, P) {
  const top = hh / 2, mc = P ? P.mc : (c => c), ps2 = P && P.ps2;
  if (ps2) { const k = hw / .62; const g = K.grp(head, 0, top * .35, 0); g.scale.setScalar(k * 1.05); const P2 = { ...P, ps2: false }; return s3Hat(K, g, st, col, .62, .56, .54, add, P2); }
  if (st === 'beanie') { add(K.cham(head, col, hw + .07, .22, hd + .07, 0, top + .05, 0)); add(K.box(head, s3dark(col, .15), hw + .09, .07, hd + .09, 0, top - .05, 0)); add(K.ico(head, '#fbf7ef', .07, 0, top + .19, 0)); }
  else if (st === 'cap' || st === 'baseball' || st === 'snapback') { add(K.cham(head, col, hw + .05, .16, hd + .05, 0, top + .04, 0)); add(K.box(head, s3dark(col, .12), hw * .8, .03, .24, 0, top - .02, hd / 2 + .1)); }
  else if (st === 'backwards' || st === 'backwardscap' || st === 'capbackwards') { add(K.cham(head, col, hw + .05, .16, hd + .05, 0, top + .04, 0)); add(K.box(head, s3dark(col, .12), hw * .7, .03, .2, 0, top + .0, -hd / 2 - .08)); }
  else if (st === 'peaked' || st === 'police' || st === 'policehat' || st === 'officer') { const c = col === '#2f4060' ? col : '#24304a'; add(K.cyl(head, c, .32, .16, 0, top + .08, 0, 10)); add(K.box(head, '#1f1b1f', hw * .8, .03, .22, 0, top - .01, hd / 2 + .08)); add(K.cyl(head, '#1f1b1f', .325, .04, 0, top + .01, 0, 10)); K.mesh(head, K.G.circ(6), '#f0c43f', .08, .09, 1, 0, top + .09, .325, { basic: true, cast: false }); }
  else if (st === 'flatcap' || st === 'newsboy') { add(K.cham(head, col, hw + .08, .12, hd + .1, 0, top + .02, .02)); add(K.box(head, s3dark(col, .1), hw * .75, .03, .14, 0, top - .01, hd / 2 + .06)); }
  else if (st === 'fedora' || st === 'trilby') { add(K.cyl(head, col, .26, .2, 0, top + .1, 0, 10)); add(K.cyl(head, col, .42, .03, 0, top + .0, 0, 12)); add(K.cyl(head, s3dark(col, .35), .262, .05, 0, top + .04, 0, 10)); }
  else if (st === 'headband' || st === 'sweatband') { add(K.box(head, col, hw + .03, .07, hd + .03, 0, top - .07, 0)); }
  else if (st === 'visor') { add(K.box(head, col, hw + .03, .07, hd + .03, 0, top - .05, 0)); add(K.box(head, s3dark(col, .12), hw * .8, .03, .24, 0, top - .07, hd / 2 + .1)); }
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
function s3Acc(K, P, a, def, B, hw, hh, hd, add, top, R) {
  const ink = '#2a2430', FB = { basic: true, cast: false }, ps2 = P.ps2, H = B.torH, pal = K.pal;
  const hairC = P.hairC, gold = '#e8b830';
  if (!S3_CAST_ACCS.has(a)) { s3warn(`unknown accessory "${a}"`); return; }
  if (a === 'glasses' || a === 'specs') { [1, -1].forEach(sd => K.mesh(P.F, K.G.ring(.36, 10), ink, ps2 ? .17 : .19, ps2 ? .15 : .18, 1, sd * (ps2 ? .1 : .14), .035, .004 + 0, FB)); K.box(P.F, ink, .08, .02, .004, 0, .05, .004 + 0, FB); }
  else if (a === 'sunglasses' || a === 'shades') { const z = .006 + 0; [1, -1].forEach(sd => K.box(P.F, ink, .18, .12, .01, sd * .13, .04, z, FB)); K.box(P.F, ink, .1, .025, .004, 0, .075, z, FB); const g = K.grp(P.F, .13, .04, z + .007); K.box(g, '#ffffff', .03, .16, .002, 0, 0, 0, { ...FB, rz: .6 }); K.box(g, '#ffffff', .012, .16, .002, .035, 0, 0, { ...FB, rz: .6 }); g.visible = false; R.glint = g; }
  else if (a === 'scarf') { const c = s3color(def.scarf ?? def.scarfColor, pal, pal.awn[0]); add(K.cham(P.spine, c, B.torTop + .08, .13, B.torD + .08, 0, H - .02, 0)); const g = P.swayG(P.spine, B.torTop * .22, H - .06, B.torD / 2 + .04, .5, { front: true }); add(K.box(g, c, .13, .3, .05, 0, -.14, 0)); }
  else if (a === 'backpack') { const g = P.swayG(P.spine, 0, H * .92, -B.torD / 2 - .02, .15, { kz: .3 }); add(K.cham(g, P.mc(s3color(def.bag, pal, pal.awn[1])), B.torTop * .8, H * .8, .18, 0, -H * .4, -.07)); }
  else if (a === 'apron') { K.box(P.spine, '#fbf7ef', B.torBot * .78, H * .95, .02, 0, H * .42, B.torD / 2 + .015, { cast: false }); }
  else if (a === 'tie') { const g = P.swayG(P.spine, 0, H - .035, P.zf(H - .035) + .012, .5, { front: true }); K.box(g, s3color(def.tie, pal, pal.awn[0]), .07, .3, .02, 0, -.15, 0, { cast: false }); R.tie = true; }
  else if (a === 'bowtie') { [1, -1].forEach(sd => K.box(P.spine, s3color(def.tie, pal, pal.awn[0]), .09, .07, .03, sd * .05, H - .05, B.torD / 2 + .02)); }
  else if (a === 'mustache' || a === 'moustache') { K.box(P.F, s3dark(s3color(def.hairColor, pal, hairC), .1), .2, .05, .02, 0, -.09, .012 + 0); }
  else if (a === 'beard' || a === 'fullbeard') { const c = s3color(def.beardColor ?? def.hairColor, pal, hairC); if (ps2) add(K.mesh(P.head, s3CastSmoothGeo(K.T3, 'hair', () => new K.T3.IcosahedronGeometry(.5, 1)), P.mc(c), hw * .82, hh * .42, hd * .7, 0, -hh * .3, hd * .2)); else { add(K.cham(P.head, c, hw * .86, .22, .13, 0, -hh / 2 + .03, hd / 2 - .02)); [1, -1].forEach(sd => add(K.box(P.head, c, .07, hh * .45, hd * .5, sd * (hw / 2 + .01), -hh * .12, hd * .2))); K.box(P.F, c, .2, .05, .02, 0, -.085, .012); } }
  else if (a === 'stubble') { K.box(P.F, s3mix(P.skin, hairC, .45), ps2 ? .38 : .44, .14, .002, 0, -.15, .0005, FB); }
  else if (a === 'goatee') { K.box(P.F, s3dark(hairC, .05), .1, .1, .02, 0, -.22, .012 + 0); K.box(P.F, s3dark(hairC, .05), .18, .04, .02, 0, -.09, .012 + 0); }
  else if (a === 'chinstrap') { [1, -1].forEach(sd => K.box(P.F, hairC, .05, .22, .006, sd * .26, -.12, .0005, FB)); K.box(P.F, hairC, .46, .05, .006, 0, -.24, .0005, FB); }
  else if (a === 'badge') { K.mesh(P.spine, K.G.circ(10), '#f0c43f', .09, .09, 1, B.torTop * .22, H * .72, B.torD / 2 + .01, FB); }
  else if (a === 'cape') { const g = P.swayG(P.spine, 0, H, -B.torD / 2 - .04, .5, { kz: .4 }); add(K.box(g, s3color(def.cape, pal, pal.awn[0]), B.torTop + .1, H + .5, .04, 0, -(H + .5) / 2 + .02, 0)); }
  else if (a === 'chain' || a === 'goldchain') { const g = P.swayG(P.spine, 0, H - .02, P.zf(H - .02) + .01, .35, { front: true, kz: .4 }); const n = 7; for (let i = 0; i < n; i++) { const u = i / (n - 1) - .5, x = u * B.torTop * .5, y = -(1 - 4 * u * u) * H * .26 - .01; K.box(g, gold, .045, .03, .02, x, y, 0, { cast: false, rz: -u * 1.6 }); } K.box(g, gold, .07, .08, .025, 0, -H * .3, .004, { cast: false }); }
  else if (a === 'watch' || a === 'rolex') { const e = P.el[0]; K.box(e, def.watch === 'silver' ? '#c9ccd2' : gold, B.armW * 1.02, .06, B.armW * 1.02, 0, -B.armL + .035, 0, { cast: false }); K.box(e, '#1f2a3a', .02, .07, .07, B.armW * .52, -B.armL + .035, 0, { cast: false }); R.watch = true; }
  else if (a === 'earbuds' || a === 'airpods') { [1, -1].forEach(sd => K.box(P.head, '#fbfbf6', .04, .07, .04, sd * (hw / 2 + .015), -hh * .08, hd * .05, { cast: false })); }
  else if (a === 'earpiece') { K.box(P.head, '#1f1b1f', .04, .06, .04, -(hw / 2 + .015), -hh * .05, hd * .05, { cast: false }); K.box(P.head, '#d8d2c4', .012, .2, .012, -(hw / 2 + .01), -hh * .3, -hd * .05, { cast: false }); }
  else if (a === 'headset') { add(K.box(P.head, '#2b2630', .04, hh * .45, .05, -(hw / 2 + .03), hh * .12, 0)); add(K.box(P.head, '#2b2630', hw + .08, .04, .05, 0, hh / 2 + .02, 0)); add(K.box(P.head, '#2b2630', .07, .12, .1, -(hw / 2 + .03), -hh * .06, 0)); const m = K.box(P.head, '#2b2630', .025, .025, hd * .55, -(hw / 2 - .02), -hh * .25, hd * .3, { cast: false }); m.rotation.y = .5; K.box(P.head, '#2b2630', .05, .04, .05, -hw * .18, -hh * .28, hd / 2 + .02, { cast: false }); }
  else if (a === 'headphones' || a === 'podcastheadphones') { [1, -1].forEach(sd => add(K.cyl(P.head, '#2b2630', .11 * (ps2 ? .5 : 1), .1 * (ps2 ? .6 : 1), sd * (hw / 2 + .04 * (ps2 ? .5 : 1)), -hh * .02, 0, 10, { rz: Math.PI / 2 }))); add(K.box(P.head, '#2b2630', hw + .1 * (ps2 ? .5 : 1), .06 * (ps2 ? .6 : 1), .07, 0, hh / 2 + .05 * (ps2 ? .5 : 1), 0)); [1, -1].forEach(sd => add(K.box(P.head, '#2b2630', .05, hh * .5, .06, sd * (hw / 2 + .04 * (ps2 ? .5 : 1)), hh * .28, 0))); }
  else if (a === 'laptopbag' || a === 'messengerbag' || a === 'gymbag' || a === 'duffel' || a === 'duffelbag') {
    const gym = /gym|duffel/.test(a), c = s3color(def.bag, pal, gym ? pick2(['#2b2630', '#d4574e', '#3c5a8d'], R.seed) : pick2(['#3a3a44', '#5a3f2e', '#2f3640'], R.seed));
    [1, -1].forEach(z => K.box(P.spine, '#2b2630', .045, H * 1.25, .02, 0, H * .5, z * (P.zf(H * .5) + .008), { cast: false, rz: .72, rx: z * 0 }));
    const g = P.swayG(P.pelvis, -(B.pelW / 2 + .1), .12, 0, .1, { kz: .5 });
    if (gym) add(K.cyl(g, P.mc(c), .13, .42, 0, -.05, 0, 8, { rx: Math.PI / 2 })); else add(K.cham(g, P.mc(c), .08, .28, .36, 0, -.08, 0));
  }
  else if (a === 'briefcase') { if (def.holds === undefined) def.holds = 'briefcase'; }
  else if (a === 'lanyard') { const g = P.swayG(P.spine, 0, H - .01, P.zf(H) + .008, .4, { front: true }); [1, -1].forEach(sd => K.box(g, '#3c5a8d', .02, H * .4, .01, sd * .05, -H * .2, 0, { cast: false, rz: -sd * .14 })); K.box(g, '#fbfbf6', .1, .13, .01, 0, -H * .44, .005, { cast: false }); K.box(g, '#3c8db3', .1, .035, .012, 0, -H * .4, .006, { cast: false }); }
  else if (a === 'sash') { [1, -1].forEach(z => K.box(P.spine, '#c9392f', .09, H * 1.2, .02, 0, H * .5, z * (P.zf(H * .5) + .01), { cast: false, rz: -.6 })); }
  else if (a === 'thermalbag' || a === 'deliverybag') { const g = P.swayG(P.spine, 0, H * .95, -B.torD / 2 - .02, .12, { kz: .25 }); add(K.cham(g, '#3a8a5a', B.torTop * 1.05, .48, .36, 0, -.24, -.18)); }
}

// ---------- props (hand-held or placed). Origin = grip; long axis +z, up +y ----------
const S3_PROP_ALIAS = { fishes: 'fish', salmon: 'fish', tuna: 'fish', cellphone: 'phone', smartphone: 'phone', mobile: 'phone', tea: 'cup', mug: 'cup', drink: 'cup',
  coffee: 'coffee', latte: 'coffee', espresso: 'coffee', coffeecup: 'coffee', takeaway: 'coffee', icedcoffee: 'coffee', americano: 'coffee',
  novel: 'book', notebook: 'book', id: 'card', idcard: 'card', librarycard: 'card', ticket: 'card', bread: 'baguette', loaf: 'baguette', parcel: 'box', package: 'box', crate: 'box', present: 'box', gift: 'box',
  suitcase: 'briefcase', handbag: 'briefcase', bag: 'bag', paperbag: 'bag', lunchbag: 'bag', baggie: 'bag', sack: 'bag', brownbag: 'bag', bagofbag: 'bag', placard: 'sign', poster: 'sign', computer: 'laptop', macbook: 'laptop', flowers: 'flower', bouquet: 'flower', icecream: 'icecream', cone: 'icecream', paper: 'newspaper', letter: 'newspaper',
  proteinshaker: 'shaker', shake: 'shaker', protein: 'shaker', proteinshake: 'shaker', weight: 'dumbbell', weights: 'dumbbell', dumbell: 'dumbbell', kettlebell: 'dumbbell',
  money: 'cash', bills: 'cash', stackofcash: 'cash', cashstack: 'cash', dollars: 'cash', bankroll: 'cash', moneystack: 'cash', wad: 'cash',
  briefcaseofcash: 'cashcase', moneycase: 'cashcase', cashbriefcase: 'cashcase', briefcasefullofcash: 'cashcase', briefcaseofmoney: 'cashcase',
  microphone: 'mic', mike: 'mic', whiteboardmarker: 'marker', pen: 'marker', sharpie: 'marker', mindsetbook: 'mindset', selfhelp: 'mindset', selfhelpbook: 'mindset', bestseller: 'mindset',
  carkey: 'carkeys', keys: 'carkeys', keyfob: 'carkeys', energydrink: 'energy', can: 'energy', soda: 'energy', energycan: 'energy', award: 'trophy', cup_trophy: 'trophy',
  none: '', nothing: '', false: '', empty: '', null: '' };
function s3PropKind(x) { const k = s3n(String(x ?? '').toLowerCase().replace(/^\s*(a|an|the|his|her|my|their|some)\s+/, '')); if (S3_PROP_ALIAS[k] !== undefined) return S3_PROP_ALIAS[k]; if (S3_PROP_KINDS.includes(k)) return k; const s = k.replace(/(es|s)$/, ''); if (S3_PROP_KINDS.includes(s)) return s; if (S3_PROP_ALIAS[s]) return S3_PROP_ALIAS[s]; const hit = S3_PROP_KINDS.find(p => p.length > 2 && k.includes(p)); return hit || k || 'box'; }
const S3_PROP_KINDS = ['fish', 'phone', 'cup', 'coffee', 'book', 'mindset', 'card', 'umbrella', 'balloon', 'baguette', 'box', 'cashcase', 'briefcase', 'ball', 'flower', 'sign', 'laptop', 'broom', 'icecream', 'banana', 'newspaper', 'trophy', 'carkeys', 'key', 'guitar', 'pizza', 'apple', 'lantern', 'kettle', 'plant',
  'shaker', 'dumbbell', 'cash', 'mic', 'marker', 'clipboard', 'energy', 'bag'];
const S3_TWO_HANDED = new Set(['box', 'guitar', 'pizza', 'laptop', 'plant', 'trophy', 'cashcase']);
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
  else if (k === 'coffee') { K.cyl(g, c || '#fbf7ef', .055, .17, 0, .05, .07, 10); K.cyl(g, '#a8754f', .058, .065, 0, .04, .07, 10, { cast: false }); K.cyl(g, '#3a3a40', .06, .03, 0, .145, .07, 10, { cast: false }); }
  else if (k === 'shaker') { K.cyl(g, c || '#e8eef2', .06, .2, 0, .06, .07, 10); K.cyl(g, '#d8c8b0', .058, .1, 0, .01, .07, 10, { cast: false }); K.cyl(g, '#2b2630', .063, .05, 0, .18, .07, 10); K.cyl(g, '#2b2630', .02, .04, 0, .22, .07, 6, { cast: false }); }
  else if (k === 'energy') { K.cyl(g, c || pick2(['#7ad04a', '#8a4ad0', '#d04a6a', '#2b2630'], o.seed || 0), .042, .15, 0, .05, .07, 10); K.cyl(g, '#c9ccd2', .04, .015, 0, .13, .07, 10, { cast: false }); K.box(g, '#f0f0f0', .05, .06, .002, 0, .05, .112, { basic: true, cast: false, rz: .5 }); }
  else if (k === 'dumbbell') { const b = K.cyl(g, '#5a5a64', .02, .34, 0, 0, .04, 6); b.rotation.z = Math.PI / 2; [1, -1].forEach(sd => { const p = K.cyl(g, '#2b2630', .075, .07, sd * .14, 0, .04, 8); p.rotation.z = Math.PI / 2; }); }
  else if (k === 'cash') { K.box(g, '#7fae6a', .17, .07, .09, 0, .03, .07); K.box(g, '#5f8f4e', .175, .005, .095, 0, .05, .07, { cast: false }); K.box(g, '#f2efe6', .04, .075, .095, 0, .03, .07, { cast: false }); }
  else if (k === 'cashcase') { K.cham(g, c || '#2b2630', .54, .09, .34, 0, 0, 0); const lid = K.grp(g, 0, .04, -.17); lid.rotation.x = -.35; K.cham(lid, c || '#2b2630', .54, .32, .06, 0, .16, 0); K.box(lid, '#c9ccd2', .5, .28, .004, 0, .16, .032, { cast: false });
    for (let i = 0; i < 8; i++) { const x = (i % 4 - 1.5) * .12, z = (Math.floor(i / 4) - .5) * .13; K.box(g, '#7fae6a', .11, .05, .11, x, .065, z, { cast: false }); K.box(g, '#f2efe6', .03, .052, .112, x, .065, z, { cast: false }); } }
  else if (k === 'mic') { K.cyl(g, '#2b2630', .022, .2, 0, 0, .1, 8, { rx: Math.PI / 2 }); K.ico(g, '#8a8f98', .05, 0, 0, .22); }
  else if (k === 'marker') { K.cyl(g, '#f4f1ea', .016, .14, 0, 0, .07, 6, { rx: Math.PI / 2 }); K.cyl(g, c || '#2f5a9a', .018, .04, 0, 0, .15, 6, { rx: Math.PI / 2 }); }
  else if (k === 'mindset') { K.box(g, c || pick2(['#d4574e', '#f0c43f', '#2b2630'], o.seed || 0), .06, .26, .19, 0, .06, .08); K.box(g, '#fbf7ef', .062, .05, .19, 0, .1, .08, { cast: false }); K.box(g, '#fbf7ef', .054, .24, .18, .004, .06, .08, { cast: false }); }
  else if (k === 'clipboard') { K.box(g, '#a8754f', .02, .3, .22, 0, .08, .08); K.box(g, '#fbfbf6', .022, .24, .19, .002, .06, .08, { cast: false }); K.box(g, '#c9ccd2', .03, .04, .08, 0, .22, .08, { cast: false }); [0, 1, 2].forEach(i => K.box(g, '#8a8f98', .024, .012, .14, .002, .12 - i * .05, .08, { cast: false })); }
  else if (k === 'carkeys') { K.cham(g, '#2b2630', .03, .09, .05, 0, 0, .05); K.box(g, '#c9ccd2', .012, .02, .08, 0, 0, .12); K.mesh(g, K.G.ring(.3, 8), '#c9ccd2', .06, .06, 1, 0, .05, .03, { ry: Math.PI / 2 }); }
  else if (k === 'book') { K.box(g, c || pick2(pal.awn, o.seed), .05, .22, .17, 0, .05, .08); K.box(g, '#fbf7ef', .044, .2, .16, .006, .05, .08); }
  else if (k === 'card') { K.box(g, '#fbf7ef', .01, .09, .14, 0, .04, .08); K.box(g, c || pal.awn[1], .012, .03, .14, 0, .06, .08, { cast: false }); }
  else if (k === 'umbrella') { K.cyl(g, '#2b2630', .015, 1.0, 0, .45, 0, 6); K.cone(g, c || pal.awn[0], .55, .3, 0, 1.02, 0, 8); }
  else if (k === 'balloon') { K.cyl(g, '#fbf7ef', .006, 1.1, 0, .55, 0, 4, { cast: false }); K.ico(g, c || pal.awn[0], .2, 0, 1.25, 0, { sy: 1.15 }); }
  else if (k === 'baguette') { const m = K.cyl(g, '#d9a35a', .05, .55, 0, 0, .12, 7); m.rotation.x = Math.PI / 2 - .3; }
  else if (k === 'box') { K.cham(g, c || '#c99a62', .42, .34, .36, 0, .02, .16); K.box(g, '#e8d6b0', .43, .05, .37, 0, .1, .16, { cast: false }); }
  else if (k === 'bag') {   // small paper bag (kraft or white) hanging from the grip by its folded top; "open" child = rolled-back top + glow
    const col = c || (o.white ? '#f4f1ea' : ((o.seed >>> 0) % 5 === 3 ? '#f4f1ea' : '#c9a172')), dk = s3dark(col, .16);
    const body = K.grp(g, 0, 0, 0); body.userData.bagBody = 1;
    K.box(body, col, .17, .2, .11, 0, -.15, 0); K.box(body, dk, .172, .012, .112, 0, -.248, 0, { cast: false });
    [1, -1].forEach(sd => K.box(body, dk, .006, .19, .05, sd * .086, -.15, 0, { cast: false }));   // side gussets
    const shut = K.grp(body, 0, 0, 0); shut.userData.bagShut = 1;
    K.box(shut, s3dark(col, .08), .172, .05, .112, 0, -.03, 0); K.box(shut, dk, .174, .012, .03, 0, -.012, .045, { cast: false }); K.box(shut, col, .172, .03, .02, 0, -.06, .058, { cast: false });
    const op = K.grp(body, 0, 0, 0); op.userData.bagOpen = 1; op.visible = false;
    K.box(op, col, .17, .03, .006, 0, -.035, .055, { cast: false, rx: -.5 }); K.box(op, col, .17, .03, .006, 0, -.035, -.055, { cast: false, rx: .5 });
    K.box(op, '#ffffff', .15, .012, .09, 0, -.055, 0, { basic: true, cast: false });
    g.userData.bag = { shut, op };
  }
  else if (k === 'briefcase') { K.cham(g, c || '#6b4430', .36, .26, .1, 0, -.18, 0); K.box(g, '#2b2630', .14, .03, .03, 0, -.03, 0); }
  else if (k === 'ball') { K.ico(g, c || pal.awn[0], .13, 0, 0, .1); }
  else if (k === 'flower') { K.cyl(g, '#5f9e57', .012, .35, 0, .14, .04, 4); K.ico(g, c || '#e98a9a', .08, 0, .34, .04); K.ico(g, '#f6d55c', .035, 0, .34, .1); }
  else if (k === 'sign') { K.cyl(g, '#8a5a3c', .02, 1.1, 0, .45, 0, 6); K.sign(g, o.text || '!!!', .6, .38, 0, 1.0, .03, { size: .5 }); K.box(g, '#fbf7ef', .62, .4, .03, 0, 1.0, .005); }
  else if (k === 'laptop') { K.box(g, '#9aa3ad', .36, .02, .25, 0, .02, .14); const s = K.grp(g, 0, .03, .02); s.rotation.x = -.35; K.box(s, '#9aa3ad', .36, .24, .015, 0, .12, 0); K.box(s, '#bfe3f2', .32, .2, .004, 0, .12, .009, { basic: true, cast: false }); }
  else if (k === 'broom') { K.cyl(g, '#a8754f', .02, 1.3, 0, .2, 0, 6); K.box(g, '#d9b26a', .26, .2, .08, 0, -.5, 0); }
  else if (k === 'icecream') { const cn = K.cone(g, '#d9a35a', .06, .18, 0, .05, .06, 7); cn.rotation.x = Math.PI; K.ico(g, c || '#f2b5c4', .075, 0, .17, .06); }
  else if (k === 'banana') { const m = K.cyl(g, '#f2d04a', .035, .3, 0, .03, .1, 6); m.rotation.x = 1.2; }
  else if (k === 'newspaper') { K.box(g, '#f2efe6', .02, .3, .22, 0, .08, .08); }
  else if (k === 'trophy') { K.cyl(g, '#f0c43f', .1, .18, 0, .18, .12, 8); K.cyl(g, '#f0c43f', .03, .1, 0, .05, .12, 6); K.box(g, '#6b4430', .14, .05, .14, 0, 0, .12); [1, -1].forEach(sd => K.box(g, '#f0c43f', .03, .1, .03, sd * .12, .2, .12)); }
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

// ---------- creatures: birds (seagull, pigeon, duck) and four-legged animals (cat, dog, rat, goat) ----------
function s3Creature(K, def, kind) {
  const T3 = K.T3, root = new T3.Group(); root.rotation.order = 'YXZ';
  const sc = s3num(def.scale, 1), body = K.grp(root); body.scale.setScalar(sc); body.rotation.order = 'YXZ';
  const ink = '#2a2430', parts = [], add = m => { parts.push(m); s3Hull(K, m, .018); return m; };
  const nm = s3n(def.species || def.kind || def.name);
  const R = { kind, def, root, body, sc, parts, q: {}, held: {}, propG: {}, height: .7 * sc, seed: s3hash('live:' + (def.name || kind)) };
  if (kind === 'bird') {
    const isPigeon = /pigeon|dove/.test(nm), isDuck = /duck/.test(nm);
    const bc = s3color(def.color, K.pal, isPigeon ? '#9aa0ae' : isDuck ? '#f2d04a' : '#f6f4ef'), wc = s3color(def.wing, K.pal, isPigeon ? '#7b8090' : isDuck ? '#e0b83a' : '#a9b2bc');
    const torso = K.grp(body, 0, .3, 0); torso.rotation.order = 'YXZ';
    add(K.ico(torso, bc, .5, 0, 0, 0, { sx: .3, sy: .3, sz: .5 }));
    const tail = K.grp(torso, 0, .03, -.22); add(K.box(tail, wc, .16, .04, .2, 0, 0, -.08)); tail.rotation.x = -.35;
    const head = K.grp(torso, 0, .17, .19); head.rotation.order = 'YXZ';
    add(K.ico(head, bc, .13, 0, 0, 0)); add(K.cone(head, isDuck ? '#e98a3b' : '#f0b43f', .045, .16, 0, -.02, .16, 5)).rotation.x = Math.PI / 2;
    if (isPigeon) { add(K.ico(head, '#6a8f86', .12, 0, -.09, -.01, { sx: 1.05, sy: .7 })); K.mesh(head, K.G.circ(8), '#e98a3b', .06, .065, 1, .1, .03, .055, { basic: true, cast: false, ry: 1.2 }); K.mesh(head, K.G.circ(8), '#e98a3b', .06, .065, 1, -.1, .03, .055, { basic: true, cast: false, ry: -1.2 }); }
    [1, -1].forEach(sd => K.mesh(head, K.G.circ(8), ink, .045, .05, 1, sd * .1, .03, .06 + (isPigeon ? .002 : 0), { basic: true, cast: false, ry: sd * 1.2 }));
    const wings = [1, -1].map(sd => { const wg = K.grp(torso, sd * .14, .06, 0); wg.rotation.order = 'ZYX'; add(K.box(wg, wc, .3, .03, .3, sd * .15, 0, -.02)); K.box(wg, '#3a3a44', .1, .032, .22, sd * .32, 0, -.05); return wg; });
    const legs = [1, -1].map(sd => { const lg = K.grp(body, sd * .07, .2, 0); K.cyl(lg, isPigeon ? '#d4574e' : '#f0b43f', .015, .2, 0, -.1, 0, 4); K.box(lg, isPigeon ? '#d4574e' : '#f0b43f', .08, .015, .1, 0, -.2, .03); return lg; });
    Object.assign(R, { torso, head, tail, wings, legs, beak: head, height: .6 * sc, pigeon: isPigeon });
  } else {
    const V = { dog: { L: 1.25, col: '#c99a62' }, cat: { L: 1, col: pick2(['#e9a25a', '#3a3a44', '#d8d2c8', '#9a8a7a'], s3hash(def.name || 'cat')) }, rat: { L: .55, col: '#8a8580' }, goat: { L: 1.35, col: '#e8e2d6' } }[kind] || { L: 1, col: '#9a8a7a' };
    const L = V.L, bc = s3color(def.color, K.pal, V.col), rat = kind === 'rat', goat = kind === 'goat', dog = kind === 'dog';
    const torso = K.grp(body, 0, .26 * L, 0); torso.rotation.order = 'YXZ';
    add(K.cham(torso, bc, (rat ? .32 : goat ? .3 : .26) * L, (rat ? .26 : .24) * L, (rat ? .62 : .5) * L, 0, 0, 0));
    const head = K.grp(torso, 0, (rat ? .06 : goat ? .2 : .14) * L, (rat ? .32 : .27) * L); head.rotation.order = 'YXZ';
    add(K.cham(head, bc, (rat ? .26 : goat ? .22 : .3) * L, (rat ? .22 : .26) * L, (goat ? .3 : .24) * L, 0, 0, .04));
    const ears = [];
    [1, -1].forEach(sd => {
      if (dog) { const e = K.box(head, s3dark(bc, .2), .07, .16, .1, sd * .16 * L, .02, 0); e.rotation.z = sd * .2; ears.push(e); }
      else if (rat) { const e = K.mesh(head, K.G.circ(10), '#e8a8a8', .14, .14, 1, sd * .11, .12, -.02, { ry: sd * .3 }); ears.push(e); add(K.ico(head, bc, .07, sd * .11, .12, -.04, { sz: .4 })); }
      else if (goat) { const e = K.box(head, bc, .14, .05, .08, sd * .16 * L, .06, -.02); e.rotation.z = sd * -.4; ears.push(e); const h = K.cone(head, '#8a7a62', .035, .2, sd * .06, .2, -.05, 5); h.rotation.x = -.6; add(h); }
      else { const e = add(K.cone(head, bc, .065, .13, sd * .09, .16, .02, 4)); ears.push(e); }
    });
    if (rat) { add(K.cone(head, bc, .07, .14, 0, -.02, .2, 6)).rotation.x = Math.PI / 2; K.ico(head, '#e8a8a8', .025, 0, -.02, .27); }
    if (goat) { add(K.box(head, s3dark(bc, .15), .07, .14, .06, 0, -.16, .14)); K.box(head, '#c8bfb0', .2, .1, .1, 0, -.05, .22); }
    const F = K.grp(head, 0, 0, (rat ? .03 : .04) + (rat ? .12 * L : goat ? .15 * L : .12 * L) + .003);
    const eyes = [1, -1].map(sd => K.mesh(F, K.G.circ(10), goat ? '#7a5a2a' : ink, .055, .07, 1, sd * (rat ? .06 : goat ? .09 : .07), rat ? .05 : .03, rat ? -.05 : 0, { basic: true, cast: false }));
    if (!rat && !goat) K.mesh(F, K.G.circ(6), '#d97a7a', .04, .03, 1, 0, -.03, .001, { basic: true, cast: false });
    if (goat) eyes.forEach(e => K.box(e.parent, '#2a2430', .04, .012, .002, e.position.x, e.position.y, .001, { basic: true, cast: false }));
    const tail = []; let tp = K.grp(torso, 0, (rat ? 0 : .06) * L, -(rat ? .31 : .25) * L);
    const nT = rat ? 4 : goat ? 1 : 3;
    for (let i = 0; i < nT; i++) { tp.rotation.order = 'YXZ'; add(K.box(tp, rat ? '#d8a0a0' : bc, rat ? .03 : .06, rat ? .03 : .06, rat ? .14 : .16, 0, 0, -.08)); tail.push(tp); tp = K.grp(tp, 0, 0, rat ? -.13 : -.15); }
    const legs = [[1, 1], [-1, 1], [1, -1], [-1, -1]].map(([sx, sz]) => { const lg = K.grp(torso, sx * (rat ? .1 : .08) * L, -.08 * L, sz * (rat ? .2 : .17) * L); lg.rotation.order = 'YXZ'; add(K.box(lg, rat ? '#d8a0a0' : bc, .08 * (rat ? .7 : 1), .2 * L, .08 * (rat ? .7 : 1), 0, -.1 * L, 0)); if (goat) K.box(lg, '#3a3030', .085, .05, .085, 0, -.2 * L + .02, 0); return lg; });
    Object.assign(R, { torso, head, tail, legs, eyes, ears, L, height: .5 * sc * L, quad: true });
  }
  if (kind !== 'person') s3CastLiveInstall(K, R);
  return R;
}
// rat/goat routed as "person" by the director: a creature rig wearing the person interface (dummy joints and face)
const S3_CAST_MOUTH_KEYS = ['smile', 'frown', 'flat', 'o', 'open', 'grin', 'smirk', 'wavy', 'teeth', 'wail'];
function s3CastCreatureShim(K, def, kind) {
  const T3 = K.T3, R = s3Creature(K, def, kind), g = () => new T3.Group(), d2 = () => [g(), g()];
  const mouths = {}; S3_CAST_MOUTH_KEYS.forEach(k => { mouths[k] = g(); });
  Object.assign(R, { shim: true, B: { ...S3_BODY.base }, q: new Float32Array(NQ), pelvis: g(), spine: g(), neck: g(), hip: d2(), kn: d2(), an: d2(), sh: d2(), el: d2(), hand: d2(), hipY: .4, ankleH: .09,
    face: { eyes: d2(), hl: d2(), caret: d2(), brow: d2(), mouths, blush: d2(), mg: g() } });
  return R;
}

// ---------- the "always alive" layer (runs after the director has posed every rig; pure function of time + seed) ----------
function s3CastLiveInstall(K, R) {
  const Wd = K.Wd; if (!Wd || !Array.isArray(Wd.anims) || R._live) return; R._live = true;
  Wd.anims.push(t => { try { s3CastLive(Wd, R, t); } catch (e) { if (!R._lerr) { R._lerr = 1; s3warn('cast live layer: ' + (e && e.message || e)); console.error(e); } } });
}
const S3_CAST_LQ = new Float32Array(NQ), S3_CAST_LS = { i: 0, u: 0, p: 1, N: 0 };
const s3CastHash01 = (a, b) => { let x = Math.imul((a ^ Math.imul((b | 0) + 0x632BE5AB, 0x9E3779B1)) >>> 0, 0x85EBCA6B); x ^= x >>> 13; x = Math.imul(x, 0xC2B2AE35); x ^= x >>> 16; return (x >>> 0) / 4294967296; };
// time slots: a repeating window whose length divides a loop (so loops stay seamless); i = slot index, u = 0..1 inside it
function s3CastSlot(Wd, t, P) { const p = Wd.per(P); let i = Math.floor(t / p); S3_CAST_LS.u = t / p - i; S3_CAST_LS.N = 0; if (Wd.loopP) { const N = Math.max(1, Math.round(Wd.loopP / p)); i = ((i % N) + N) % N; S3_CAST_LS.N = N; } S3_CAST_LS.i = i; S3_CAST_LS.p = p; return S3_CAST_LS; }
const s3CastSlotPrev = (S, i) => S.N ? (i - 1 + S.N) % S.N : i - 1;
function s3CastSpeakers(Wd, t) {
  if (Wd._lvT === t) return Wd._lvS;
  const a = Wd._lvS || (Wd._lvS = []); a.length = 0;
  for (const c of Wd.chars) for (const l of c.layers) if (l.kind === 'talk' && t >= l.t0 && t <= l.t1) { a.push(c); break; }
  Wd._lvT = t; return a;
}
function s3CastWordAt(t) {
  if (typeof s3Words !== 'function') return -1;
  const ws = s3Words(); let lo = 0, hi = ws.length - 1, k = -1;
  while (lo <= hi) { const m = (lo + hi) >> 1; if (ws[m].s <= t) { k = m; lo = m + 1; } else hi = m - 1; }
  return k;
}
// arms: blend a temp pose (S3_CAST_LQ, armP semantics) into the rig's joint rotations
function s3CastBlendArm(R, side, e) {
  if (e <= 0) return; const q = S3_CAST_LQ, r = D2R;
  if (side > 0) { const a = R.sh[0].rotation, b = R.el[0].rotation; a.x = lerp(a.x, q[Q.lsx] * r, e); a.y = lerp(a.y, q[Q.lsy] * r, e); a.z = lerp(a.z, q[Q.lsz] * r, e); b.x = lerp(b.x, q[Q.lex] * r, e); b.z = lerp(b.z, q[Q.lez] * r, e); }
  else { const a = R.sh[1].rotation, b = R.el[1].rotation; a.x = lerp(a.x, q[Q.rsx] * r, e); a.y = lerp(a.y, q[Q.rsy] * r, e); a.z = lerp(a.z, q[Q.rsz] * r, e); b.x = lerp(b.x, q[Q.rex] * r, e); b.z = lerp(b.z, q[Q.rez] * r, e); }
}
const S3_CAST_DRINKS = new Set(['cup', 'coffee', 'shaker', 'energy']);
const S3_CAST_GESTS = ['phone', 'watch', 'scratch', 'tie', 'cuffs', 'sip', 'cross', 'behind', 'neckroll', 'lookaround', 'nod', 'shift'];
// idle gesture → arm pose + head offsets (degrees). side: free hand (+1 left / -1 right). Exposed for the director (verbs may call it).
function s3CastIdleGesture(R, g, e, u, side, t) {
  if (e <= 0) return; const N = R.neck.rotation, q = S3_CAST_LQ, r = D2R; let arms = 0;
  switch (g) {
    case 'phone': armP(q, side, 62, 6, 112, -14); N.x += 18 * e * r; N.y += side * 6 * e * r; arms = side; if (side > 0 && R.iphone) R.iphone.visible = e > .35; break;
    case 'watch': armP(q, side, 52, 24, 108, -42); N.x += 16 * e * r; N.y += side * 20 * e * r; arms = side; break;
    case 'scratch': armP(q, side, 108, 38, 148 + 8 * Math.sin(TAU * 5 * u), -6); N.z += -side * 9 * e * r; N.x -= 4 * e * r; arms = side; break;
    case 'tie': { const p2 = R.style === 'ps2', s0 = p2 ? 12 : 72, e0 = p2 ? 140 : 144; armP(q, 1, s0, 4, e0 + 4 * Math.sin(TAU * 3 * u), -40); armP(q, -1, s0, 4, e0 - 4 * Math.sin(TAU * 3 * u), -40); } N.x -= 10 * e * r; N.z += 4 * Math.sin(TAU * 1.5 * u) * e * r; arms = 2; break;
    case 'cuffs': armP(q, 1, 40, 8, 100, -45); armP(q, -1, 46, 8, 96 + 6 * Math.sin(TAU * 2.5 * u), -35); N.x += 12 * e * r; N.y += 10 * e * r; arms = 2; break;
    case 'sip': armP(q, -1, 98, 6, 138, -22); N.x -= 12 * e * r; arms = -1; break;
    case 'cross': armP(q, 1, 46, 14, 118, -62); armP(q, -1, 50, 14, 112, -60); arms = 2; break;
    case 'behind': armP(q, 1, -26, 10, 38); armP(q, -1, -26, 10, 38); R.spine.rotation.x -= 3 * e * r; arms = 2; break;
    case 'neckroll': N.z += 14 * Math.sin(TAU * u / 1.6) * e * r; N.x += 6 * Math.cos(TAU * u / 1.6) * e * r; break;
    case 'lookaround': N.y += 38 * Math.sin(TAU * u / 2.4) * e * r; break;
    case 'nod': N.x += 9 * Math.max(0, Math.sin(TAU * 1.8 * u)) * e * r; break;
    case 'shift': R.pelvis.position.x += .03 * e * side; { const a = Math.atan2(.03 * e * side, R.hipY); R.hip[0].rotation.z -= a; R.hip[1].rotation.z -= a; R.spine.rotation.z -= a * .8; } N.z += side * 6 * e * r; break;
  }
  if (arms === 2) { s3CastBlendArm(R, 1, e); s3CastBlendArm(R, -1, e); } else if (arms) s3CastBlendArm(R, arms, e);
}
function s3CastLive(Wd, R, t) {
  if (!R.root.visible) return;
  const c = R._c || (R._c = Wd.chars.find(x => x.rig === R)); if (!c) return;
  if (R.kind !== 'person') return s3CastLiveCreature(Wd, R, c, t);
  const per = Wd.per, sd = R.seed, ph = (sd % 1000) / 1000, r = D2R, N = R.neck.rotation, F = R.face;
  const ps = typeof s3PosAt === 'function' ? s3PosAt(c, t) : null;
  const mv = ps ? clamp(ps.mv * 1.5) : 0;
  const pst = typeof s3PostAt === 'function' ? s3PostAt(c, t) : null, pk = pst ? pst.kind : 'stand';
  const down = pk === 'lie' || pk === 'fall' || pk === 'fallback' || pk === 'gone', sit = pk === 'sit';
  let busy = 0, talking = false, crying = false;
  for (const l of c.layers) { if (t < l.t0 - .3 || t > l.t1 + .4) continue; if (l.kind === 'talk') { if (t >= l.t0 && t <= l.t1) talking = true; } else if (l.kind !== 'look' && l.kind !== 'react' && l.kind !== 'idle' && l.kind !== 'bubble' && l.kind !== 'sticker') busy = 1; if (l.kind === 'cry' && t >= l.t0 && t <= l.t1) crying = true; }
  if (F && F.fs) talking = F.fs.spk;   // F-FACE: the speaker rule (only the voice's owner talks)
  const act = c.activity && c.activity !== 'idle' && c.activity !== 'look' ? c.activity : null;
  const held = typeof s3Held === 'function' ? s3Held(c, t) : { R: null, both: null };
  const lookE = c._look ? c._look.e : 0;
  let en = c.expr0; for (const e of c.expr) { if (e.t > t) break; if (t <= e.t + e.d) en = e.name; }
  const E = S3_EXPR[en] || S3_EXPR.neutral;
  if (R.iphone) R.iphone.visible = false;
  // 1. breathing (shoulders rise, chest) and weight shift with planted feet
  const still = (1 - mv) * (down ? 0 : 1);
  const br = Math.sin(TAU * t / per(3.4 + ph * .8) + ph * 9);
  R.sh[0].position.y = R.shB[0] + .009 * br * (1 - mv * .5); R.sh[1].position.y = R.shB[1] + .009 * br * (1 - mv * .5);
  R.spine.rotation.x += 1.2 * br * still * r;
  R.pelvis.position.x = 0;
  if (!sit && still > .01) { const dx = .024 * Math.sin(TAU * t / per(7.1 + 2.3 * ph) + ph * 4) * still; R.pelvis.position.x = dx; const a = Math.atan2(dx, R.hipY); R.hip[0].rotation.z -= a; R.hip[1].rotation.z -= a; R.spine.rotation.z -= a * .7; N.z += a * .4; }
  // 2. glances: at whoever is talking nearby, else wander; seeded windows, smooth turns
  let yawD = 0;
  if (!down && en !== 'asleep') {
    const spk = s3CastSpeakers(Wd, t), me = R.root.position; let tgt = null, best = 81;
    for (const s of spk) { if (s === c) continue; const p = s.rig.root.position, d2 = (p.x - me.x) ** 2 + (p.z - me.z) ** 2; if (d2 < best) { best = d2; tgt = s; } }
    const S = s3CastSlot(Wd, t + ph * 7, 2.4 + 2.4 * s3CastHash01(sd, 1)), i1 = S.i, i0 = s3CastSlotPrev(S, i1), k = sst(S.u * S.p / .45);
    const yawOf = j => { if (tgt && s3CastHash01(sd, j * 3 + 11) < (c.extra ? .6 : .85)) { const p = tgt.rig.root.position; return clamp(wrapA(Math.atan2(p.x - me.x, p.z - me.z) - R.root.rotation.y) / r, -75, 75); } return s3CastHash01(sd, j * 3 + 13) < .35 ? 0 : (s3CastHash01(sd, j * 3 + 12) - .5) * 90; };
    yawD = lerp(yawOf(i0), yawOf(i1), k) * (1 - lookE) * (1 - .55 * mv) * (busy || act ? .35 : 1) * (talking ? .45 : 1);
    N.y += yawD * .8 * r; R.spine.rotation.y += yawD * .2 * r;
  }
  // 3. idle gestures (phone, watch, scratch head, tie, sip, cross arms, …) in seeded slots, never in unison
  if (!down && !busy && !act && mv < .25 && !talking && en !== 'asleep') {
    const S = s3CastSlot(Wd, t + ph * 13, 5.5 + 4.5 * s3CastHash01(sd, 2)), gi = S.i;
    if (R.gests.length && s3CastHash01(sd, gi * 7 + 3) < (R.idleForce ? .97 : c.extra ? .75 : .6)) {
      const D = Math.min(S.p * .85, 1.8 + 1.8 * s3CastHash01(sd, gi * 7 + 4)), st0 = (S.p - D) * s3CastHash01(sd, gi * 7 + 5), u = S.u * S.p - st0;
      if (u > 0 && u < D) {
        const e = sst(u / .4) * (1 - sst((u - D + .45) / .45)) * (1 - mv * 4);
        let list = R.gests, g;
        const drink = held.R && S3_CAST_DRINKS.has(held.R);
        if (drink && !R.idleForce && s3CastHash01(sd, gi * 7 + 8) < .55) g = 'sip';
        else g = list[Math.floor(s3CastHash01(sd, gi * 7 + 6) * list.length) % list.length];
        let side = s3CastHash01(sd, gi * 7 + 9) < .5 ? 1 : -1;
        if (held.both) { if (!['neckroll', 'lookaround', 'nod', 'shift'].includes(g)) g = 'lookaround'; }
        else if (held.R && g !== 'sip') { side = 1; if (['tie', 'cross', 'behind', 'cuffs'].includes(g)) g = 'watch'; }
        if (sit && (g === 'shift' || g === 'behind')) g = 'neckroll';
        if (g === 'nod' && !s3CastSpeakers(Wd, t).length) g = 'lookaround';
        s3CastIdleGesture(R, g, e, u, side, t);
      }
    }
  }
  // small hand fidgets
  R.hand[1].rotation.x = held.R ? 0 : .3 * Math.pow(Math.max(0, Math.sin(TAU * t / per(4.3 + ph) + ph * 3)), 6) * Math.sin(TAU * t / per(0.3226));
  R.hand[0].rotation.x = .3 * Math.pow(Math.max(0, Math.sin(TAU * t / per(5.1 + ph) + ph * 5)), 6) * Math.sin(TAU * t / per(0.3704));
  // 4. talking: beats on stressed words (nod, brows, an open-hand gesture alternating hands), head bob
  let browUp = 0;
  if (talking) {
    const k = s3CastWordAt(t), ws = k >= 0 ? s3Words() : null, w = ws && ws[k];
    if (w && t <= w.e + .3) {
      const stress = w.w.length >= 6 || /[!?]/.test(w.w) || s3CastHash01(s3hash(w.k || w.w), 5) < .25, u = t - w.s, env = Math.sin(Math.PI * clamp(u / Math.max(.3, w.e - w.s + .22)));
      N.x += (stress ? 8 : 3) * env * r; browUp = (stress ? .04 : .014) * env;
      if (stress && !held.both) { const side = held.R ? 1 : (k % 2 ? 1 : -1); armP(S3_CAST_LQ, side, 38 + 18 * env, 26, 72 - 22 * env, 34, 0); s3CastBlendArm(R, side, env * .85); }
    }
    N.z += 3 * Math.sin(TAU * t / per(1.1111) + ph * 5) * r; N.y += 4 * Math.sin(TAU * t / per(2.2222) + ph * 2) * r;
  }
  // 5. face extras: gaze, whites, brows, tears, sweat, vein, flush, shake, sunglasses glint
  if (F.fs) {   // F-FACE: glances and brow beats go into the face state; 46g paints it
    F.fs.gxL = clamp(yawD / 60, -1, 1) * (F.fs.spk ? .3 : 1);
    const flick = Math.pow(Math.max(0, Math.sin(TAU * t / per(6.3 + 3 * ph) + ph * 8)), 12) * .03;
    F.fs.browUp = browUp + flick;
    const tears = !!E.tears || crying; F.tears[0].visible = F.tears[1].visible = tears;
    if (tears) for (let k = 0; k < 2; k++) F.tears[k].scale.y = (F.tears[k].userData.s || 1) * (.7 + .35 * frac(t / per(.8) + k * .5));
    const sw = !!E.sweat || en === 'panic'; F.sweat.visible = sw; if (sw) { const u = frac(t / per(1.4) + ph); F.sweat.position.y = .17 - .16 * u; F.sweat.scale.setScalar(.6 + .5 * Math.min(1, u * 3)); }
    F.vein.visible = !!E.vein; if (E.vein) F.vein.scale.setScalar(1 + .3 * Math.max(0, Math.sin(TAU * t / per(0.4167))));
    F.flush[0].visible = F.flush[1].visible = !!E.flush;
    if (E.shake) { N.z += 2.5 * Math.sin(TAU * t / per(0.0769)) * r; N.x += 1.5 * Math.sin(TAU * t / per(0.1111) + 1) * r; }
    if (R.glint) { const S = s3CastSlot(Wd, t + ph * 3, 4.2 + 2 * ph), u = S.u * S.p; R.glint.visible = u < .4; if (u < .4) R.glint.position.x = -.1 + .55 * (u / .4) - .13; }
  } else if (F.pup) {
    const gx = clamp((E.gx || 0) + yawD / 60, -1, 1), wh = !!E.wh || !!R.fac, pz = wh ? (E.pup || (R.fac ? .62 : .5)) : 1, dx = gx * (wh ? .045 : .02), dy = (E.gy || 0) * (wh ? .03 : .015);
    for (let k = 0; k < 2; k++) { F.scl[k].visible = wh; F.pup[k].scale.set(F.eW * pz, F.eH * pz, 1); F.pup[k].position.x = dx; F.pup[k].position.y = dy; F.hl[k].position.x = F.hlx[k] * (wh ? .5 : 1) + dx; F.hl[k].position.y = .032 + dy; F.hl[k].scale.setScalar(.038 * (wh ? .6 : 1)); }
    const flick = Math.pow(Math.max(0, Math.sin(TAU * t / per(6.3 + 3 * ph) + ph * 8)), 12) * .03;
    F.brow[0].position.y += browUp + flick; F.brow[1].position.y += browUp + flick * .6;
    const tears = !!E.tears || crying; F.tears[0].visible = F.tears[1].visible = tears;
    if (tears) for (let k = 0; k < 2; k++) F.tears[k].scale.y = (F.tears[k].userData.s || 1) * (.7 + .35 * frac(t / per(.8) + k * .5));
    const sw = !!E.sweat || en === 'panic'; F.sweat.visible = sw; if (sw) { const u = frac(t / per(1.4) + ph); F.sweat.position.y = .17 - .16 * u; F.sweat.scale.setScalar(.6 + .5 * Math.min(1, u * 3)); }
    F.vein.visible = !!E.vein; if (E.vein) F.vein.scale.setScalar(1 + .3 * Math.max(0, Math.sin(TAU * t / per(0.4167))));
    F.flush[0].visible = F.flush[1].visible = !!E.flush;
    if (E.shake) { N.z += 2.5 * Math.sin(TAU * t / per(0.0769)) * r; N.x += 1.5 * Math.sin(TAU * t / per(0.1111) + 1) * r; }
    if (R.glint) { const S = s3CastSlot(Wd, t + ph * 3, 4.2 + 2 * ph), u = S.u * S.p; R.glint.visible = u < .4; if (u < .4) R.glint.position.x = -.1 + .55 * (u / .4) - .13; }
  }
  // 6. secondary motion: hair, tie, chain, hood strings, bags lag behind moves and bounce with steps
  if (R.sway.length && ps) {
    const dt = .1, p0 = s3PosAt(c, t - dt), pm = s3PosAt(c, t - 2 * dt), fx = Math.sin(ps.yaw), fz = Math.cos(ps.yaw);
    const v1 = ((ps.x - p0.x) * fx + (ps.z - p0.z) * fz) / dt, v0 = ((p0.x - pm.x) * fx + (p0.z - pm.z) * fz) / dt;
    const acc = (v1 - v0) / dt, yawR = wrapA(ps.yaw - p0.yaw) / dt;
    const bob = mv * Math.sin(TAU * (ps.d || 0) / (.62 * R.sc)), idle = Math.sin(TAU * t / per(2.9) + ph * 6) * (1 - mv);
    const drag = clamp(v1 * .22 + acc * .05, -.6, .9), side = clamp(-yawR * .12, -.5, .5);
    for (const s of R.sway) {
      const a = s.front ? -(Math.abs(bob) * .22 + Math.max(0, -drag) * .5 + .03 * (idle + 1)) * s.k : s.k * (drag + .18 * Math.abs(bob) + .06 * idle);
      s.g.rotation.x = s.bx + a; s.g.rotation.z = s.bz + (side + .1 * bob) * s.kz;
    }
  }
  if (F.fs && typeof s3FaceDraw === 'function') s3FaceDraw(R);   // F-FACE: paint eyes/brows/mouth decals
}
// creatures: idle extras on top of the director (dog/cat sniff + ear twitch + tail wag, pigeon pecks and jerky head turns);
// rat/goat routed as people get their whole animation here
function s3CastLiveCreature(Wd, R, c, t) {
  const per = Wd.per, sd = R.seed, ph = (sd % 1000) / 1000;
  const ps = typeof s3PosAt === 'function' ? s3PosAt(c, t) : { mv: 0, d: 0, yaw: 0 }, mv = ps.mv || 0;
  if (R.shim) { R.body.rotation.set(0, 0, 0); R.body.position.set(0, 0, 0); }
  let talking = false; for (const l of c.layers) if (l.kind === 'talk' && t >= l.t0 && t <= l.t1) talking = true;
  if (R.quad) {
    const L = R.L, sleep = c.post && c.post.length && typeof s3PostAt === 'function' && /lie|sit/.test((s3PostAt(c, t) || {}).kind || '');
    if (R.shim) {   // full gait + idle for rigs the director treats as people
      R.torso.position.y = .26 * L + (mv > .05 ? .015 * L * Math.abs(Math.sin(TAU * ps.d / (.5 * L))) : 0);
      R.legs.forEach((lg, i) => { lg.rotation.x = mv > .05 ? .6 * Math.sin(TAU * ps.d / (.5 * L) + (i === 0 || i === 3 ? 0 : Math.PI)) : 0; });
      R.head.rotation.set(0, .4 * Math.sin(TAU * t / per(4.1) + ph * 3), 0);
      R.tail.forEach((tg, i) => { tg.rotation.x = R.kind === 'goat' ? -.9 : -.15 + .05 * i; tg.rotation.y = (R.kind === 'rat' ? .35 : .25) * Math.sin(TAU * t / per(2.2) - i * .7 + ph); });
      R.eyes.forEach(e => { const bu = frac(t / per(3.4) + ph); e.scale.y = bu < .04 ? .012 : .07; });
    }
    if (sleep) return;
    // sniff / graze: head dips in seeded slots while standing still
    const S = s3CastSlot(Wd, t + ph * 5, 3.2 + 2 * s3CastHash01(sd, 1)), u = S.u * S.p;
    if (mv < .1 && s3CastHash01(sd, S.i * 5 + 2) < .6 && u < 1.4) { const e = Math.sin(Math.PI * u / 1.4); R.head.rotation.x += (R.kind === 'goat' ? .6 : .4) * e; R.head.rotation.y *= 1 - e; if (R.kind !== 'cat') R.head.position.y -= 0; R.head.rotation.z += .06 * Math.sin(TAU * t / per(0.1429)) * e; }
    if (R.kind === 'rat') R.head.rotation.x += .05 * Math.sin(TAU * t / per(0.1111)) * (1 - mv);
    if (R.kind === 'goat') R.head.rotation.z += .04 * Math.sin(TAU * t / per(0.3333)) * (1 - mv);   // chewing sway
    R.ears && R.ears.forEach((e, k) => { const tw = Math.pow(Math.max(0, Math.sin(TAU * t / per(2.7 + k * .9) + ph * 7 + k)), 16); e.rotation.x = .5 * tw; });
    if (R.kind === 'dog') R.tail.forEach((tg, i) => { tg.rotation.y += .45 * Math.sin(TAU * t / per(0.2222) - i * .6) * (s3CastSpeakers(Wd, t).length ? 1 : .35); });
    if (talking) R.head.rotation.x -= .25 * Math.max(0, Math.sin(TAU * t / per(0.3333)));
    // look at a speaker
    const spk = s3CastSpeakers(Wd, t); if (spk.length && spk[0] !== c) { const p = spk[0].rig.root.position, me = R.root.position, a = clamp(wrapA(Math.atan2(p.x - me.x, p.z - me.z) - R.root.rotation.y), -1.1, 1.1); R.head.rotation.y = lerp(R.head.rotation.y, a, .6); }
  } else if (R.kind === 'bird') {
    const fly = ps.y > .05 || (ps.m && ps.m.fly);
    if (!fly && mv < .05) {
      // jerky head turns (holds, then snaps to a new angle) and quick pecks
      const S = s3CastSlot(Wd, t + ph * 3, .9 + .8 * s3CastHash01(sd, 4)), j = S.i, ang = (s3CastHash01(sd, j * 3 + 1) - .5) * 1.6;
      R.head.rotation.y = lerp((s3CastHash01(sd, s3CastSlotPrev(S, j) * 3 + 1) - .5) * 1.6, ang, sst(S.u * S.p / .08));
      const P2 = s3CastSlot(Wd, t + ph * 11, 2.6 + 1.5 * s3CastHash01(sd, 5)), u = P2.u * P2.p;
      if (s3CastHash01(sd, P2.i * 3 + 7) < (R.pigeon ? .8 : .45) && u < .9) { const pk = Math.max(0, Math.sin(TAU * u / .3)); R.torso.rotation.x = .55 * pk * Math.sin(Math.PI * u / .9); R.head.rotation.x = .5 * pk; }
      if (R.pigeon) R.torso.scale.set(1, 1 + .04 * Math.sin(TAU * t / per(1.3) + ph), 1);
    }
  }
}

// ---------- duo (S-DUO): the "faceted" cast style (flat-shaded, chiselled, finger hands) and the sidekick drone ----------
// flat-shaded Lambert: every triangle reads (cached per colour)
function s3DuoFacMat(K, hex) { const key = 'fac|' + hex; let m = S3.mats.get(key); if (!m) { m = new K.T3.MeshLambertMaterial({ color: new K.T3.Color(hex), flatShading: true }); m.userData.hex = String(hex); S3.mats.set(key, m); } return m; }
// deterministic vertex jitter (shared corners move together, so the shape stays closed)
function s3DuoJit(g, amt, seed) {
  const p = g.attributes.position, h = (x, k) => { let v = Math.imul((Math.round(x * 1000) | 0) ^ Math.imul(k + seed * 977, 0x9E3779B1), 0x85EBCA6B); v ^= v >>> 13; v = Math.imul(v, 0xC2B2AE35); v ^= v >>> 16; return ((v >>> 0) / 4294967296 - .5) * 2; };
  for (let i = 0; i < p.count; i++) { const x = p.getX(i), y = p.getY(i), z = p.getZ(i), k = Math.round(x * 97) * 7919 + Math.round(y * 97) * 104729 + Math.round(z * 97) * 13; p.setXYZ(i, x + h(k, 1) * amt, y + h(k, 2) * amt, z + h(k, 3) * amt); }
  p.needsUpdate = true; return g;
}
// head: an icosphere with a flattened face plane, a squarer jaw and a little chisel noise
function s3DuoHeadGeo(T3) {
  const g = new T3.IcosahedronGeometry(.5, 1), p = g.attributes.position;
  for (let i = 0; i < p.count; i++) { let x = p.getX(i), y = p.getY(i), z = p.getZ(i); if (z > .26) z = .26 + (z - .26) * .35; if (y < -.2) { x *= .88; z *= .94; } if (y > .3) { x *= 1.04; } p.setXYZ(i, x, y, z); }
  p.needsUpdate = true; return s3DuoJit(g, .018, 5);
}
// a hand with a palm, four two-segment fingers and a thumb (curl per finger; see s3DuoFingers)
// side sd: +1 = the character's left hand. Fingers hang along -y; the palm faces the body (-x for the left hand).
function s3DuoHand(K, hg, mat, sd, armW, add) {
  const T3 = K.T3, gb = s3CastSmoothGeo(T3, 'fbox', () => new T3.BoxGeometry(1, 1, 1)), s = clamp(armW / .1, .8, 1.4);
  add(K.mesh(hg, gb, mat, .04 * s, .075 * s, .075 * s, 0, -.03 * s, 0));
  const f = [], tip = [];
  [.026, .009, -.008, -.025].forEach((z, i) => {
    const L = (i === 0 || i === 3 ? .036 : .042) * s * (i === 3 ? .85 : 1);
    const g = K.grp(hg, 0, -.066 * s, z * s); g.rotation.order = 'ZXY';
    const m1 = K.mesh(g, gb, mat, .019 * s, L, .016 * s, 0, -L / 2, 0); parts(m1);
    const g2 = K.grp(g, 0, -L, 0); const m2 = K.mesh(g2, gb, mat, .017 * s, L * .8, .015 * s, 0, -L * .4, 0); parts(m2);
    f.push(g); tip.push(g2);
  });
  const th = K.grp(hg, -sd * .012 * s, -.03 * s, .04 * s); th.rotation.order = 'ZXY';
  const m3 = K.mesh(th, gb, mat, .02 * s, .036 * s, .018 * s, 0, -.018 * s, 0); parts(m3);
  const th2 = K.grp(th, 0, -.036 * s, 0); parts(K.mesh(th2, gb, mat, .018 * s, .03 * s, .016 * s, 0, -.014 * s, 0));
  hg.userData.fing = { f, tip, th, th2, sd, cur: [.35, .4, .45, .5, .3], tw: 0 };
  function parts(m) { m.userData.live = 1; add(m); }
}
// hand shapes: curl per finger (index, middle, ring, pinky, thumb; 0 straight … 1 closed) + palm twist (0 … 1: palm up/out)
const S3_DUO_HANDS = { relax: [.3, .38, .45, .52, .25], open: [0, .04, .08, .12, 0], point: [0, 1, 1, 1, .75], fist: [1, 1, 1, 1, .85],
  c1: [0, 1, 1, 1, .85], c2: [0, 0, 1, 1, .85], c3: [0, 0, 0, 1, .85], c4: [0, 0, 0, 0, .9], c5: [0, 0, 0, 0, 0], rest: [.5, .55, .6, .65, .35] };
// blend hand k (0 = left, 1 = right) toward a shape with weight e; twist rotates the palm up (open-palm gestures)
function s3DuoFingers(R, k, shape, e = 1, twist = 0) {
  const F = R.fing && R.fing[k]; if (!F) return;
  const tg = S3_DUO_HANDS[shape] || S3_DUO_HANDS.relax;
  for (let i = 0; i < 5; i++) F.cur[i] = lerp(F.cur[i], tg[i], e);
  F.tw = lerp(F.tw, twist, e);
}
// write the blended hand pose into the joints (called once per frame after the director's pose)
function s3DuoFingersApply(R) {
  if (!R.fing) return;
  R.fing.forEach((F, k) => {
    if (!F) return; const sd = F.sd;
    for (let i = 0; i < 4; i++) { const c = F.cur[i]; F.f[i].rotation.z = -sd * c * 1.45; F.f[i].rotation.x = (i - 1.5) * .07 * (1 - c); F.tip[i].rotation.z = -sd * c * 1.55; }
    const ct = F.cur[4]; F.th.rotation.z = sd * (.55 - ct * .45); F.th.rotation.x = -.5 * ct; F.th2.rotation.z = -sd * ct * 1.1;
    R.hand[k].rotation.y = sd * F.tw * 1.35;
  });
}

// ---------- the sidekick: a floating cube-ish drone with a screen face (original design: rounded cube, coral side
// thrusters, a diamond-tipped antenna, a dashed orbit halo, an under-glow). Face drawn on a small canvas, redrawn only on change.
const S3_DUO_BOT_PAL = { shell: '#ece4d0', trim: '#2e3a46', accent: '#ff8a5c', screen: '#0f1a22', glow: '#7ff6e6', tip: '#ffd75e' };
function s3DuoBot(K, def) {
  const T3 = K.T3, Wd = K.Wd, pal = { ...S3_DUO_BOT_PAL };
  if (def.color != null) pal.shell = s3color(def.color, K.pal, pal.shell);
  if (def.accent != null) pal.accent = s3color(def.accent, K.pal, pal.accent);
  if (def.glow != null) pal.glow = s3color(def.glow, K.pal, pal.glow);
  const sc = clamp(s3num(def.scale, 1), .5, 2);
  const root = new T3.Group(); root.rotation.order = 'YXZ';
  const body = K.grp(root); body.scale.setScalar(sc);          // hover bob + tilt
  const shell = K.grp(body, 0, .29, 0); shell.rotation.order = 'YXZ';
  const fm = hex => s3DuoFacMat(K, hex);
  const gc = K.G.cham(.12);
  K.mesh(shell, gc, fm(pal.shell), .5, .42, .42, 0, 0, 0);
  K.mesh(shell, gc, fm(pal.trim), .52, .06, .44, 0, -.17, 0);                       // a slate belly band
  K.mesh(shell, gc, fm(pal.trim), .44, .33, .03, 0, .02, .205);                     // screen bezel
  const cv = document.createElement('canvas'); cv.width = 256; cv.height = 192;
  const tex = new T3.CanvasTexture(cv); if (T3.SRGBColorSpace) tex.colorSpace = T3.SRGBColorSpace; tex.anisotropy = 4;
  const scr = new T3.Mesh(K.G.plane(), new T3.MeshBasicMaterial({ map: tex })); scr.scale.set(.4, .29, 1); scr.position.set(0, .02, .222); shell.add(scr);
  // side thrusters (coral pods with a dark vent)
  const pods = [1, -1].map(sd => { const g = K.grp(shell, sd * .27, -.02, 0); g.rotation.z = sd * Math.PI / 2; K.mesh(g, K.G.cyl(10), fm(pal.accent), .15, .08, .15, 0, 0, 0); K.mesh(g, K.G.cyl(10), fm(pal.trim), .09, .02, .09, 0, sd * 0 + .045, 0); return g; });
  // antenna: slate stalk, diamond tip that blinks
  const ant = K.grp(shell, .1, .21, -.04); ant.rotation.order = 'ZXY';
  K.mesh(ant, K.G.cyl(6), fm(pal.trim), .022, .16, .022, 0, .08, 0);
  const tipM = new T3.MeshBasicMaterial({ color: new T3.Color(pal.tip) });
  const tip = new T3.Mesh(s3CastSmoothGeo(T3, 'octa', () => { const g = new T3.BufferGeometry(), v = [[.5, 0, 0], [-.5, 0, 0], [0, .5, 0], [0, -.5, 0], [0, 0, .5], [0, 0, -.5]], f = [[0, 2, 4], [0, 4, 3], [0, 3, 5], [0, 5, 2], [1, 2, 5], [1, 5, 3], [1, 3, 4], [1, 4, 2]]; g.setAttribute('position', new T3.Float32BufferAttribute(f.flatMap(t => t.flatMap(i => v[i])), 3)); return g; }), tipM); tip.scale.set(.06, .085, .06); tip.position.y = .19; ant.add(tip);
  // under-glow puck
  K.mesh(shell, K.G.cyl(12), fm(pal.trim), .2, .05, .2, 0, -.225, 0);
  const glowM = new T3.MeshBasicMaterial({ color: new T3.Color(pal.glow), transparent: true, opacity: .85 });
  const glow = new T3.Mesh(K.G.sph ? K.G.sph(10) : new T3.SphereGeometry(.5, 10, 6), glowM); glow.scale.set(.14, .05, .14); glow.position.y = -.255; shell.add(glow);
  // dashed orbit halo (tilted, slowly turning); optional
  let ring = null;
  if (def.ring !== false && s3n(def.ring) !== 'none') {
    ring = K.grp(body, 0, .29, 0); ring.rotation.order = 'ZXY'; ring.rotation.z = -.32; ring.rotation.x = .38;
    const spin = K.grp(ring); ring.userData.spin = spin;
    for (let i = 0; i < 3; i++) { const b = K.mesh(spin, K.G.ring(.47, 18, i * TAU / 3, TAU / 3 - .5), new T3.MeshBasicMaterial({ color: new T3.Color(i ? pal.glow : pal.accent), side: T3.DoubleSide }), .86, .86, 1, 0, 0, 0); b.rotation.x = -Math.PI / 2; }
  }
  root.traverse(o => { if (o.isMesh) { o.castShadow = o !== glow && o !== scr; o.receiveShadow = false; } });
  const R = { kind: 'sidekick', def, root, body, shell, ring, ant, tip, tipM, glow, glowM, pods, scr, cv, g2: cv.getContext('2d'), tex, key: '', pal, sc,
    height: .58 * sc, headH: .48 * sc, seed: s3hash('bot:' + (def.name ?? '')), faceYaw: null, parts: [] };
  s3DuoScreen(R, { e: 'neutral', talk: 0, blink: 0, icon: null, fr: 0 });
  return R;
}
const S3_DUO_ICONS = ['question', 'exclaim', 'check', 'cross', 'loading', 'heart', 'money', 'idea'];
const s3DuoIcon = x => { const k = s3n(x); if (!k) return null; if (/^(\?|question|huh|what|q)$/.test(k) || x === '?') return 'question'; if (x === '!' || /^(exclaim|exclamation|alert|bang|wow)$/.test(k)) return 'exclaim';
  if (x === '✓' || /^(check|tick|yes|correct|true|ok|okay)$/.test(k)) return 'check'; if (x === '✗' || x === '×' || /^(cross|x|no|wrong|false|nope)$/.test(k)) return 'cross';
  if (/^(loading|dots|thinking|wait|processing|ellipsis)$/.test(k) || x === '...') return 'loading'; if (/^(heart|love)$/.test(k)) return 'heart'; if (/^(money|cash|dollar|\$)$/.test(k) || x === '$') return 'money'; if (/^(idea|bulb|lightbulb)$/.test(k)) return 'idea'; return null; };
// draw the screen face: st = {e: expression, talk: 0..3, blink: 0/1, icon, fr: loading frame}
function s3DuoScreen(R, st) {
  const fm = R.fsM && (R.fsSpk || R.fsM.open > .02) ? R.fsM : null, q = x => Math.round(x * 20);   // F-FACE: viseme mouth (46g s3FaceBot)
  const key = [st.e, fm ? [q(fm.open), q(fm.wid), q(fm.round), q(fm.press), q(fm.fv)].join(',') : st.talk, st.blink, st.icon || '', st.icon === 'loading' || st.e === 'thinking' ? st.fr : 0].join('|');
  if (key === R.key) return; R.key = key;
  const g = R.g2, W = 256, H = 192, G = R.pal.glow, bg = R.pal.screen;
  g.setTransform(1, 0, 0, 1, 0, 0); g.globalAlpha = 1; g.fillStyle = bg; g.fillRect(0, 0, W, H);
  const rg = g.createRadialGradient(W / 2, H / 2, 10, W / 2, H / 2, 150); rg.addColorStop(0, 'rgba(127,246,230,.10)'); rg.addColorStop(1, 'rgba(127,246,230,0)'); g.fillStyle = rg; g.fillRect(0, 0, W, H);
  g.strokeStyle = G; g.fillStyle = G; g.lineCap = 'round'; g.lineJoin = 'round';
  const rr = (x, y, w, h, r) => { g.beginPath(); g.moveTo(x + r, y); g.arcTo(x + w, y, x + w, y + h, r); g.arcTo(x + w, y + h, x, y + h, r); g.arcTo(x, y + h, x, y, r); g.arcTo(x, y, x + w, y, r); g.closePath(); };
  const line = (pts, w) => { g.lineWidth = w; g.beginPath(); pts.forEach(([x, y], i) => (i ? g.lineTo(x, y) : g.moveTo(x, y))); g.stroke(); };
  const e = st.e, ic = st.icon;
  if (ic) {   // an icon takes the whole screen (small eyes stay on top)
    [86, 170].forEach(x => rr(x - 12, 30, 24, 16, 6)); g.fill();
    g.save(); if (fm) { g.translate(128, 84); g.scale(.52, .52); g.translate(-128, -118); }   // F-FACE: while it speaks the icon shrinks above the mouth
    g.lineWidth = 16;
    if (ic === 'question' || ic === 'exclaim') { g.font = '900 104px "Avenir Next","Helvetica Neue",Arial,sans-serif'; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText(ic === 'question' ? '?' : '!', W / 2, 124); }
    else if (ic === 'check') line([[88, 120], [118, 150], [172, 84]], 18);
    else if (ic === 'cross') { line([[94, 78], [162, 146]], 18); line([[162, 78], [94, 146]], 18); }
    else if (ic === 'loading') for (let i = 0; i < 3; i++) { g.globalAlpha = i === st.fr % 3 ? 1 : .3; g.beginPath(); g.arc(88 + i * 40, 118, 13, 0, TAU); g.fill(); }
    else if (ic === 'heart') { g.beginPath(); g.moveTo(128, 156); g.bezierCurveTo(60, 110, 84, 62, 128, 92); g.bezierCurveTo(172, 62, 196, 110, 128, 156); g.fill(); }
    else if (ic === 'money') { g.font = '900 100px "Avenir Next","Helvetica Neue",Arial,sans-serif'; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText('$', W / 2, 122); }
    else if (ic === 'idea') { g.beginPath(); g.arc(128, 106, 30, 0, TAU); g.fill(); rr(112, 136, 32, 20, 5); g.fill(); }
    g.globalAlpha = 1; g.restore();
    if (fm) s3FaceMouthDraw(g, 128, 146, 40, { ...fm, teeth: 0, tongue: 0 }, { line: G, lip: null, inner: 'rgba(127,246,230,.22)', teeth: null, tongue: null, lw: .2 });
  } else {
    // eyes
    const L = 86, Rx = 170, Y = 72;
    const happy = /^(happy|laugh|in_love|proud|cheerful)$/.test(e), shock = /^(shock|surprised|panic)$/.test(e), skept = /^(skeptical|sus|side_eye|deadpan|bored)$/.test(e);
    const think = /^(thinking|confused)$/.test(e), smug = /^(smug|smirk)$/.test(e), sad = /^(sad|crying)$/.test(e), mad = /^(angry|rage|determined)$/.test(e);
    if (st.blink && !happy) { line([[L - 18, Y], [L + 18, Y]], 9); line([[Rx - 18, Y], [Rx + 18, Y]], 9); }
    else if (happy) { line([[L - 20, Y + 10], [L, Y - 10], [L + 20, Y + 10]], 11); line([[Rx - 20, Y + 10], [Rx, Y - 10], [Rx + 20, Y + 10]], 11); }
    else if (shock) { g.lineWidth = 9; [L, Rx].forEach(x => { g.beginPath(); g.arc(x, Y, 26, 0, TAU); g.stroke(); g.beginPath(); g.arc(x, Y, 7, 0, TAU); g.fill(); }); }
    else if (skept) { rr(L - 18, Y - 4, 36, 14, 6); g.fill(); rr(Rx - 16, Y - 22, 32, 42, 10); g.fill(); line([[Rx - 24, Y - 38], [Rx + 22, Y - 30]], 7); line([[L - 22, Y - 16], [L + 20, Y - 22]], 7); }
    else if (think) { [L, Rx].forEach(x => { rr(x - 14 - 10, Y - 26, 28, 34, 10); g.fill(); }); line([[Rx - 26, Y - 40], [Rx + 18, Y - 46]], 7); }
    else if (smug) { [L, Rx].forEach(x => { rr(x - 18, Y - 6, 36, 22, 8); g.fill(); }); line([[L - 22, Y - 12], [L + 20, Y - 12]], 7); line([[Rx - 22, Y - 12], [Rx + 20, Y - 12]], 7); }
    else if (sad) { [L, Rx].forEach(x => { rr(x - 15, Y - 14, 30, 34, 10); g.fill(); }); line([[L - 22, Y - 22], [L + 16, Y - 34]], 7); line([[Rx + 22, Y - 22], [Rx - 16, Y - 34]], 7); }
    else if (mad) { [L, Rx].forEach(x => { rr(x - 16, Y - 14, 32, 34, 10); g.fill(); }); line([[L - 22, Y - 34], [L + 18, Y - 22]], 8); line([[Rx + 22, Y - 34], [Rx - 18, Y - 22]], 8); }
    else { [L, Rx].forEach(x => { rr(x - 16, Y - 24, 32, 46, 12); g.fill(); }); }
    // mouth
    const M = 140, tk = st.talk;
    if (fm) {   // shaped mouth in glow: outline, faint interior, a waveform riding the opening
      s3FaceMouthDraw(g, 128, M - 6, 46, { ...fm, smile: happy ? .5 : sad ? -.4 : 0, teeth: 0, tongue: 0 }, { line: G, lip: null, inner: 'rgba(127,246,230,.22)', teeth: null, tongue: null, lw: .2 });
      if (fm.open > .08) { g.lineWidth = 4; g.beginPath(); for (let i = 0; i <= 16; i++) { const x = 128 - 30 + i * 3.75, y = M - 6 + fm.open * 46 * .2 + Math.sin(i * 1.3) * fm.open * 9; i ? g.lineTo(x, y) : g.moveTo(x, y); } g.stroke(); }
    } else if (tk > 0) { rr(128 - 22 - tk * 4, M - 6 - tk * 7, 44 + tk * 8, 12 + tk * 14, 10); g.fill(); g.fillStyle = bg; rr(128 - 12 - tk * 3, M - 2 - tk * 4, 24 + tk * 6, 4 + tk * 8, 5); g.fill(); g.fillStyle = G; }
    else if (happy) { g.lineWidth = 10; g.beginPath(); g.arc(128, M - 18, 30, .2 * Math.PI, .8 * Math.PI); g.stroke(); if (e === 'laugh') { g.beginPath(); g.arc(128, M - 8, 26, 0, Math.PI); g.fill(); } }
    else if (shock) { g.lineWidth = 9; g.beginPath(); g.ellipse(128, M, 16, 20, 0, 0, TAU); g.stroke(); }
    else if (think) for (let i = 0; i < 3; i++) { g.globalAlpha = i === st.fr % 3 ? 1 : .35; g.beginPath(); g.arc(104 + i * 24, M, 7, 0, TAU); g.fill(); g.globalAlpha = 1; }
    else if (smug) line([[100, M + 4], [140, M + 2], [160, M - 10]], 9);
    else if (skept) line([[108, M + 2], [156, M - 4]], 9);
    else if (sad) { g.lineWidth = 9; g.beginPath(); g.arc(128, M + 26, 26, 1.2 * Math.PI, 1.8 * Math.PI); g.stroke(); }
    else if (mad) line([[104, M + 4], [128, M - 2], [152, M + 4]], 9);
    else line([[110, M], [146, M]], 9);
  }
  // scanlines
  g.globalAlpha = .12; g.fillStyle = '#000'; for (let y = 0; y < H; y += 4) g.fillRect(0, y, W, 2); g.globalAlpha = 1;
  R.tex.needsUpdate = true;
}
