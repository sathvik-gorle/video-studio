// ---------- scene3d direction: verbs → per-character tracks, poses blended by time, crowd with a rule, shot planner, camera ----------
const S3_VERBS = {
  walk: 'walk walks walking go goes going head heads move moves stroll strolls wander wanders approach approaches enter enters come comes step steps return returns leave leaves exit exits walkto goto arrive arrives cross crosses follow follows pace paces',
  teleport: 'teleport teleports warp warps placeat setat cutto jumpcut reappear startat isat',
  run: 'run runs running sprint sprints dash dashes rush rushes hurry hurries flee flees chase chases jog jogs race races bolt bolts runto',
  sneak: 'sneak sneaks tiptoe tiptoes creep creeps',
  backwards: 'backwards walkbackwards moonwalk moonwalks backup backsup reverse',
  hop: 'hop hops bounce bounces skip skips',
  fly: 'fly flies flyto swoop swoops soar soars land lands perch perches',
  turn: 'turn turns face faces turnto turnaround spin_around rotate',
  look: 'look looks lookat stare stares glance glances watch watches see sees notice notices observe observes eye eyes peek peeks',
  wave: 'wave waves greet greets hello hi bye goodbye salute salutes',
  point: 'point points pointat gesture_at indicate indicates aim',
  show: 'show shows present presents holdup holdsup offer offers give gives hand hands display displays flash flashes',
  shrug: 'shrug shrugs',
  jump: 'jump jumps leap leaps',
  fall: 'fall falls trip trips faint faints collapse collapses slip slips tumble',
  get_up: 'getup getsup standup standsup rise rises stand stands wakeup wakes',
  sit: 'sit sits sitdown seat seated rest rests',
  lie: 'lie lies liedown lay lays',
  sleep: 'sleep sleeps nap naps snore snores doze dozes',
  dance: 'dance dances dancing party parties groove grooves boogie',
  cheer: 'cheer cheers celebrate celebrates hooray yay armsup win wins triumph',
  clap: 'clap claps applaud applauds',
  facepalm: 'facepalm facepalms',
  cry: 'cry cries sob sobs weep weeps',
  laugh: 'laugh laughs giggle giggles chuckle chuckles',
  nod: 'nod nods agree agrees yes accept accepts approve approves',
  shake_head: 'shakehead shakeshead no refuse refuses deny denies disagree disagrees reject rejects decline declines',
  talk: 'talk talks say says speak speaks tell tells explain explains chat chats ask asks shout shouts yell yells whisper whispers argue argues reply replies answer answers announce announces',
  think: 'think thinks wonder wonders ponder ponders hmm consider considers',
  carry: 'carry carries hold holds grab grabs pickup picksup take takes bring brings holding catch catches steal steals',
  drop: 'drop drops putdown putsdown letgo release releases',
  wear: 'wear wears puton putson don dons dressup dressesup',
  eat: 'eat eats bite bites munch munches',
  drink: 'drink drinks sip sips',
  phone: 'phone phones call calls text texts scroll scrolls usephone dial dials',
  read: 'read reads study studies',
  type: 'type types typing work works code codes write writes',
  stretch: 'stretch stretches yawn yawns',
  bow: 'bow bows',
  crouch: 'crouch crouches kneel kneels duck ducks hide hides squat squats',
  stomp: 'stomp stomps',
  panic: 'panic panics freakout scream screams flail flails',
  spin: 'spin spins twirl twirls',
  idle: 'idle wait waits stay stays pause pauses stand_still standstill',
  react: 'react reacts feel feels expression emotion face_expr smile smiles frown frowns gasp gasps',
  sticker: 'sticker emote emoji caption label',
  bubble: 'bubble speech',
  wag: 'wag wags flick flicks purr purrs',
  appear: 'appear appears',
  vanish: 'vanish vanishes disappear disappears',
};
const S3_VMAP = new Map(); Object.entries(S3_VERBS).forEach(([k, s]) => { S3_VMAP.set(s3n(k), k); s.split(/\s+/).forEach(w => S3_VMAP.set(s3n(w), k)); });
function s3Verb(x) {
  const k = s3n(x); if (!k) return null;
  if (S3_VMAP.has(k)) return S3_VMAP.get(k);
  for (const suf of ['ing', 'es', 's', 'ed', 'd']) if (k.endsWith(suf) && S3_VMAP.has(k.slice(0, -suf.length))) return S3_VMAP.get(k.slice(0, -suf.length));
  const w = String(x).toLowerCase().split(/[^a-z]+/).filter(Boolean);
  for (const t of w) if (S3_VMAP.has(t)) return S3_VMAP.get(t);
  if (s3Expr(x)) return 'react';
  return null;
}
const S3_DUR = { wave: 1.8, point: 1.6, show: 1.8, shrug: 1.3, jump: .95, fall: 1.0, cheer: 1.6, clap: 1.6, facepalm: 1.7, cry: 2.2, laugh: 1.8, nod: .9, shake_head: 1.1, talk: 2.4, think: 2.2,
  eat: 2, drink: 2, phone: 2.6, read: 2.6, type: 3, stretch: 2.2, bow: 1.4, crouch: 1.6, stomp: 1.2, panic: 1.8, spin: 1.0, dance: 3, react: 1.8, sticker: 1.4, bubble: 2.2, wag: 1.2, look: 2.2, idle: 1 };

// ---------- chains: consecutive scene3d scenes share one world ----------
function s3Chains() {
  if (S3.chains) return S3.chains;
  S3.chains = []; let cur = null;
  SCN.forEach(s => { const v = s.spec.visual; if (!v || v.type !== 'scene3d') return; if (!cur || v.set || v.new === true) { cur = { scenes: [], W: null }; S3.chains.push(cur); } cur.scenes.push(s); s.s3chain = cur; });
  return S3.chains;
}
// caption words of the page (global times) — lip flaps and fuzzy cues
let S3_WORDS = null;
function s3Words() { if (!S3_WORDS) { S3_WORDS = []; (TL.captions || []).forEach(c => (c.words || []).forEach(w => S3_WORDS.push({ w: w.w, s: w.s, e: w.e, k: s3n(w.w) }))); S3_WORDS.sort((a, b) => a.s - b.s); } return S3_WORDS; }
function s3Cue(s, cue) {
  if (typeof cue === 'number' && Number.isFinite(cue)) return cue;
  if (typeof cue !== 'string' || !cue.trim()) return null;
  if (s.sc.cues && s.sc.cues[cue] != null) return s.sc.cues[cue];
  const want = cue.toLowerCase().split(/\s+/).map(s3n).filter(Boolean); if (!want.length) return null;
  const ws = s3Words().filter(w => w.s >= s.a - .01 && w.s < s.b + .01);
  let best = null, bk = 0;
  for (let i = 0; i < ws.length; i++) { let k = 0; while (k < want.length && i + k < ws.length && (ws[i + k].k === want[k] || (k === want.length - 1 && ws[i + k].k.startsWith(want[k])))) k++; if (k > bk) { bk = k; best = ws[i]; } }
  if (best && bk >= Math.min(2, want.length)) return best.s - s.a;
  const ph = (s.sc.phrases || []).find(p => s3n(p.text).includes(s3n(cue)));
  return ph ? ph.start : null;
}

// ---------- world ----------
function s3World(chain) {
  if (chain.W) return chain.W;
  const T3 = window.THREE, s0 = chain.scenes[0], v0 = s0.spec.visual;
  let set = v0.set; if (typeof set === 'string') set = { kind: set }; set = { ...(set || { kind: 'town' }) };
  ['time', 'weather', 'world', 'palette', 'seed', 'shops', 'room', 'clock'].forEach(k => { if (set[k] == null && v0[k] != null) set[k] = v0[k]; });
  let kind = s3n(set.kind || 'town');
  const ROOMS = ['room', 'bedroom', 'kitchen', 'living', 'livingroom', 'lounge', 'classroom', 'school', 'office'];
  if (ROOMS.includes(kind)) { set.room = set.room || kind; kind = 'room'; }
  else if (/diorama|iso|cozy|miniature/.test(kind)) { kind = 'room'; set.kind = 'diorama'; set.diorama = true; }
  else kind = 'town';
  const seed = s3num(set.seed, s3hash(JSON.stringify(v0.cast || '') + (set.shops || '')) % 1000);
  const wkey = s3n(set.world || set.palette); const worlds = Object.keys(S3_WORLDS);
  const pal = S3_WORLDS[wkey] || S3_WORLDS[worlds[seed % worlds.length]];
  let tkey = s3n(set.time); tkey = { sunset: 'golden', evening: 'dusk', midnight: 'night', sunrise: 'dawn', noon: 'day', afternoon: 'day', cloudy: 'overcast', grey: 'overcast', gray: 'overcast' }[tkey] || tkey;
  const weather = s3n(set.weather);
  const tod = { ...(S3_TIMES[tkey] || (set.diorama ? S3_TIMES.night : S3_TIMES.golden)) };
  if (weather === 'rain' && !S3_TIMES[tkey]) Object.assign(tod, S3_TIMES.overcast);
  const Wd = { T3, chain, set, kind, seed, pal, tod, scene: new T3.Scene(), style: v0.style === 'flat' ? 'flat' : 'toon', outline: v0.outline !== false, outlineCol: '#2a2430',
    lit: tod.lit, winLit: '#ffd27a', winDark: tod.stars ? '#33405c' : s3mix(pal.glass, '#4a6a86', .35), places: {}, placeList: [], solids: [], occ: [], seats: [], anims: [], chars: [], byName: new Map(),
    per: p => p, loopP: 0, groundY: () => 0, stickers: [], home: [0, 0], homeYaw: 0 };
  // seamless loops: every cycle snaps its period to a divisor of the loop length; the last frame equals frame 0
  const loopV = chain.scenes.map(s => s.spec.visual.loop).find(x => x != null && x !== false) ?? (SPEC.loop && SCN.length === chain.scenes.length ? true : null);
  if (loopV) { const total = chain.scenes[chain.scenes.length - 1].b - chain.scenes[0].a; const L = typeof loopV === 'number' && loopV > 0 ? loopV : Math.max(1, total - 1 / FPS); Wd.loopP = L; Wd.per = p => L / Math.max(1, Math.round(L / Math.max(.05, p))); }
  const sc = Wd.scene;
  sc.background = new T3.Color(tod.sky);
  if (kind === 'town') sc.fog = new T3.Fog(new T3.Color(tod.sky), tod.fog[0], tod.fog[1]);
  const hemi = new T3.HemisphereLight(new T3.Color(tod.hemiS), new T3.Color(tod.hemiG), tod.hemi); sc.add(hemi);
  const key = new T3.DirectionalLight(new T3.Color(tod.key), tod.keyI);
  key.castShadow = true; key.shadow.mapSize.set(2048, 2048); key.shadow.bias = -.0008; key.shadow.normalBias = .06; key.shadow.radius = 3;
  sc.add(key); sc.add(key.target); Wd.key = key; Wd.hemi = hemi;
  Wd.keyDir = new T3.Vector3(Math.sin(tod.az * D2R) * Math.cos(tod.el * D2R), Math.sin(tod.el * D2R), Math.cos(tod.az * D2R) * Math.cos(tod.el * D2R));
  const K = s3Kit(Wd); Wd.K = K;
  if (kind === 'town') { s3SetTown(K, set); Wd.home = [0, 4.3]; Wd.homeYaw = Math.PI; }
  else { if (set.diorama) sc.background = new T3.Color(tod.stars ? '#1c2540' : s3mix(tod.sky, '#ffffff', .1)); s3SetRoom(K, set); Wd.homeYaw = 0;
    // night interiors: cool moonlight through the window, warm lamp-lit room (cozy, not grey-blue)
    if (tod.stars) { hemi.color.set('#9a8fb8'); hemi.groundColor.set('#4a3a3a'); hemi.intensity = .85; key.intensity = .55; } }
  if (weather === 'rain' || weather === 'snow') Wd.weather = s3Weather(Wd, weather);
  // props placed in the world
  chain.scenes.forEach(s => asArr(s.spec.visual.props).forEach((p, i) => {
    if (typeof p === 'string') p = { kind: p };
    if (!p || typeof p !== 'object') return;
    const at = s3Target(Wd, p.at ?? p.to ?? p.place, null, 0) || { p: [Wd.home[0] + 1.5 + i, Wd.home[1]] };
    const g = s3Furn(K, sc, s3n(p.kind || p.type || p.item || 'box'), at.p[0] + s3num(p.dx, 0), at.p[1] + s3num(p.dz, 0), s3num(p.rot ?? p.ry, 0) * D2R, { text: p.text, color: p.color, y: s3num(p.y, at.y || 0) + Wd.groundY(at.p[0], at.p[1]) });
    if (p.scale) g.scale.setScalar(s3num(p.scale, 1));
  }));
  // cast (definitions persist across chains by name)
  const defs = new Map();
  chain.scenes.forEach(s => asArr(s.spec.visual.cast).forEach(d => { if (typeof d === 'string') d = { name: d }; if (!d || typeof d !== 'object') return; const nm = String(d.name || d.id || `Person ${defs.size + 1}`); defs.set(s3n(nm), { ...(S3.cast.get(s3n(nm)) || {}), ...(defs.get(s3n(nm)) || {}), ...d, name: nm }); }));
  defs.forEach((d, k) => S3.cast.set(k, d));
  let ci = 0;
  defs.forEach(d => { s3AddChar(Wd, d, false, ci++); });
  Wd.hero = Wd.chars.find(c => /hero|main|me|narrator|protagonist/.test(s3n(c.def.role))) || Wd.chars[0] || null;
  const crowdV = chain.scenes.map(s => s.spec.visual.crowd).find(x => x);
  s3Crowd(Wd, crowdV);
  s3Compile(Wd);
  chain.scenes.forEach(s => { s.s3shots = s3PlanShots(Wd, s); });
  chain.W = Wd;
  return Wd;
}
function s3AddChar(Wd, d, extra, idx) {
  const K = Wd.K, kd = s3n(d.kind || d.species || d.type || 'person');
  const kind = /gull|bird|pigeon|dove|duck|crow|chicken|parrot/.test(kd) ? 'bird' : /^cat|kitten/.test(kd) ? 'cat' : /dog|puppy/.test(kd) ? 'dog' : 'person';
  const rig = kind === 'person' ? s3Person(K, d) : s3Creature(K, { ...d, species: d.species || d.kind }, kind);
  Wd.scene.add(rig.root);
  let at = d.at ?? d.place ?? d.start;
  let p = null, yaw = null;
  const tg = at != null ? s3Target(Wd, at, null, 0) : null;
  if (tg) { p = tg.p.slice(); yaw = tg.face; }
  if (!p) { const k = extra ? 0 : idx; p = [Wd.home[0] + (k % 2 ? 1 : -1) * Math.ceil(k / 2) * 1.25, Wd.home[1] + (k ? .3 : 0)]; }
  if (d.facing != null || d.face != null) { const f = d.facing ?? d.face; if (typeof f === 'number') yaw = f * D2R; else { const t2 = s3Target(Wd, f, null, 0); if (t2) yaw = Math.atan2(t2.p[0] - p[0], t2.p[1] - p[1]); } }
  if (yaw == null) yaw = Wd.homeYaw;
  const c = { name: d.name || 'extra', key: s3n(d.name || ''), def: d, rig, kind, extra, x0: p[0], z0: p[1], yaw0: yaw, y0: s3num(d.y, 0),
    moves: [], yawK: [], post: [], layers: [], expr: [], props: [], looks: [], ph: (s3hash(d.name || idx) % 1000) / 1000, gait: null, rule: false, expr0: s3Expr(d.face || d.expression || d.mood || '') || (extra ? 'neutral' : 'neutral') };
  // starting props: "holds"/"item"/"carry" (one or two items), a hat-slot prop via "on_head"
  asArr(d.holds ?? d.item ?? d.items ?? d.carry ?? d.carries ?? d.holding).slice(0, 2).forEach(it => { if (it == null || typeof it === 'object') return; const k = s3PropKind(it); c.props.push({ t: -1e9, slot: S3_TWO_HANDED.has(k) ? 'both' : 'R', item: k }); });
  if (d.on_head) c.props.push({ t: -1e9, slot: 'head', item: s3PropKind(d.on_head) });
  Wd.chars.push(c); if (c.key) Wd.byName.set(c.key, c);
  return c;
}
// target → {p:[x,z], y, face, c, place}
function s3Target(Wd, x, self, t) {
  if (x == null || x === '') return null;
  if (Array.isArray(x) && x.length >= 2 && x.every(v => typeof v === 'number' || !isNaN(+v))) { const a = x.map(Number); return a.length >= 3 ? { p: [a[0], a[2]], y: a[1] } : { p: [a[0], a[1]] }; }
  if (typeof x === 'object' && !Array.isArray(x)) return s3Target(Wd, x.place ?? x.who ?? x.name ?? x.at, self, t);
  const k = s3n(x);
  if (!k) return null;
  const c = Wd.byName.get(k) || Wd.chars.find(c2 => c2.key && !c2.extra && (c2.key.startsWith(k) || k.startsWith(c2.key)));
  if (c && c !== self) { const q = s3PosAt(c, t); return { p: [q.x, q.z], y: c.rig.height * .85, c, face: q.yaw }; }
  if (['me', 'i', 'myself', 'self', 'hero', 'narrator'].includes(k) && Wd.hero && Wd.hero !== self) return s3Target(Wd, Wd.hero.name, self, t);
  // "behind the bakery counter" / "bakery keeper" / "baker spot": the shopkeeper's spot behind the counter
  if (/keeper|behind|bakerspot|serving|staff/.test(k)) { const k2 = k.replace(/keeper|behind|counter|the|spot|serving|staff/g, ''); const sp = Wd.placeList.find(p => p.spots && p.spots.keeper && k2 && (s3n(p.name).includes(k2) || k2.includes(s3n(p.name)) || p.aliases.some(a => a.length > 3 && k2.includes(a)))); if (sp) return { p: sp.spots.keeper.p.slice(), face: sp.spots.keeper.face, y: 1.2, keeper: sp }; }
  const pl = Wd.places[k] || Wd.placeList.find(p => p.aliases.includes(k) || s3n(p.name).includes(k) || k.includes(s3n(p.name)) || p.aliases.some(a => a && (k.includes(a) && a.length > 3)));
  if (pl) return { p: pl.p.slice(), face: pl.face, place: pl, y: 1.2 };
  if (self && ['left', 'right', 'forward', 'ahead', 'back', 'away', 'behind', 'around', 'camera', 'viewer', 'us'].includes(k)) {
    const q = s3PosAt(self, t), a = q.yaw + ({ left: Math.PI / 2, right: -Math.PI / 2, back: Math.PI, away: Math.PI, behind: Math.PI, around: Math.PI }[k] || 0);
    if (k === 'camera' || k === 'viewer' || k === 'us') return { camera: true, p: [q.x + Math.sin(q.yaw) * 4, q.z + Math.cos(q.yaw) * 4] };
    return { p: [q.x + Math.sin(a) * 3.5, q.z + Math.cos(a) * 3.5], face: a };
  }
  s3warn(`unknown target "${String(x).slice(0, 40)}" (places: ${Wd.placeList.map(p => p.name).join(', ')})`);
  return null;
}

// ---------- crowd: extras with their own place activities; a rule they all obey; one exception ----------
function s3Rule(r) {
  const out = { gait: null, carry: null, wear: null, loop: null, expr: null, text: '' };
  asArr(r).forEach(x => {
    if (!x) return;
    if (typeof x === 'object') { const v = s3Verb(x.do || x.action || x.verb || ''); const it = x.item || x.prop || x.with || x.what; apply(v, it, x.do); return; }
    const s = String(x); out.text += ' ' + s;
    const words = s.toLowerCase().split(/[^a-z]+/).filter(Boolean);
    let v = null; for (const w of words) { const k = s3Verb(w); if (k && k !== 'react') { v = k; break; } }
    if (/backward|moonwalk|reverse/.test(s.toLowerCase())) v = 'backwards';
    const it = words.find(w => S3_PROP_KINDS.includes(s3PropKind(w)) && w.length > 2 && !S3_VMAP.has(w));
    const ex = words.map(w => s3Expr(w)).find(Boolean);
    apply(v, it, s); if (ex && !out.expr) out.expr = ex;
  });
  function apply(v, it, raw) {
    if (v === 'backwards' || v === 'hop' || v === 'run' || v === 'sneak') out.gait = v;
    else if (v === 'carry' || v === 'show') out.carry = it ? s3PropKind(it) : 'box';
    else if (v === 'wear') out.wear = it ? s3n(it) : 'party';
    else if (v && !['walk', 'look', 'turn', 'react', 'idle'].includes(v)) out.loop = v;
    else if (!v && it) out.carry = s3PropKind(it);
    if (v === 'react' && raw) out.expr = s3Expr(raw) || out.expr;
  }
  return out;
}
function s3Crowd(Wd, cv) {
  const r = rng(Wd.seed * 101 + 9);
  let n = 0, rule = null, except = [];
  if (cv === true) n = Wd.kind === 'town' ? 22 : 6;
  else if (typeof cv === 'number') n = cv;
  else if (typeof cv === 'string') { n = Wd.kind === 'town' ? 22 : 6; rule = cv; }
  else if (cv && typeof cv === 'object') { n = s3num(cv.count ?? cv.n ?? cv.size, Wd.kind === 'town' ? 22 : 6); rule = cv.rule ?? cv.do ?? cv.all; except = asArr(cv.except ?? cv.exception ?? cv.except_for).map(s3n); }
  n = clamp(Math.round(n), 0, 48);
  const R = rule ? s3Rule(rule) : null; Wd.rule = R; Wd.ruleExcept = except;
  const pal = Wd.pal, extras = [];
  const mkExtra = i => { const c = s3AddChar(Wd, { name: `extra${i}`, look_seed: `x${Wd.seed}-${i}`, kind: 'person', hat: r() < .22 ? pick2(['cap', 'beanie', 'bucket', 'beret', 'sunhat'], i) : null, accessory: r() < .2 ? [pick2(['glasses', 'scarf', 'backpack', 'tie'], i)] : [] }, true, i); extras.push(c); return c; };
  if (Wd.kind === 'town' && n) {
    // places with their own people: queue at shops, waiting at the bus stop, chatting at the plaza, benches
    const spots = [];
    Wd.placeList.forEach(pl => { if (pl.kind === 'shop') (pl.spots.queue || []).forEach(q => spots.push({ ...q, act: r() < .5 ? 'look' : 'idle' })); });
    const bs = Wd.places.busstop; if (bs) { spots.push({ p: [bs.p[0] - 1.1, bs.p[1] + .1], face: 0, act: 'phone' }, { p: [bs.p[0] + 1.7, bs.p[1] + .2], face: -.4, act: 'idle' }); }
    spots.push({ p: [-2.3, -6.5], face: Math.PI / 2 + .2, act: 'talk' }, { p: [-1.2, -6.6], face: -Math.PI / 2 - .2, act: 'talk2' }, { p: [2.8, -12.2], face: .6, act: 'look' });
    const seats = Wd.seats.filter(s => s.place === 'plaza' || s.place === 'bus_stop');
    let k = 0;
    const nSit = Math.min(seats.length, Math.round(n * .15)), nStand = Math.min(spots.length, Math.round(n * .35)), nWalk = n - nSit - nStand;
    for (let i = 0; i < nStand; i++) { const sp = spots[i]; const c = mkExtra(k++); c.x0 = sp.p[0]; c.z0 = sp.p[1]; c.yaw0 = sp.face; c.activity = sp.act; }
    for (let i = 0; i < nSit; i++) { const st = seats[(i * 3) % seats.length]; if (st.taken) continue; st.taken = true; const c = mkExtra(k++); c.x0 = st.p[0]; c.z0 = st.p[1]; c.yaw0 = st.yaw; c.post.push({ t: -1e9, kind: 'sit', seat: st, d: 0 }); c.activity = r() < .5 ? 'read' : 'idle'; }
    // walkers: two sidewalk loops (round the block, crossing at the far crosswalks), opposite directions, evenly spaced
    const ln = Wd.lanes, mkLoop = (zIn, dirSign) => { const [x0, x1] = ln.xs, pts = [[x0, zIn], [x1, zIn], [x1 + 1.2, 0], [x1, -zIn], [x0, -zIn], [x0 - 1.2, 0], [x0, zIn]]; return s3Curve(dirSign > 0 ? pts : pts.slice().reverse(), .6); };
    const loops = [mkLoop(ln.zs[0], 1), mkLoop(ln.zs[1], -1)];
    for (let i = 0; i < nWalk; i++) {
      const c = mkExtra(k++), lp = loops[i % 2], m = Math.ceil(nWalk / 2), j = Math.floor(i / 2);
      let v = (.95 + (i % 2) * .12) * (c.rig.B ? (c.rig.B.legT + c.rig.B.legS) / .58 * c.rig.sc : 1);
      if (Wd.loopP) v = lp.len * Math.max(1, Math.round(Wd.loopP * v / lp.len)) / Wd.loopP;
      c.walker = { cv: lp, v, off: lp.len * (j + .5 + (r() - .5) * .4) / m, avoid: Wd.chars.filter(o => !o.extra) };
    }
  } else if (n) {
    // interiors: extras take free seats (classroom/office/café) or stand around the room
    const seats = Wd.seats.filter(s => !s.lie && !s.taken);
    for (let i = 0; i < n; i++) {
      const c = mkExtra(i);
      if (i < seats.length) { const st = seats[i]; st.taken = true; c.x0 = st.p[0]; c.z0 = st.p[1]; c.yaw0 = st.yaw; c.post.push({ t: -1e9, kind: 'sit', seat: st, d: 0 }); c.activity = Wd.set.room === 'office' ? 'type' : 'read'; }
      else { const a = i * 2.4; c.x0 = Math.sin(a) * 2.2; c.z0 = .8 + Math.cos(a) * 1.4; c.yaw0 = a + Math.PI; c.activity = 'idle'; }
    }
  }
  // the rule: everyone (extras and cast) except the named exception(s)
  if (R) Wd.chars.forEach(c => {
    if (c.kind !== 'person') return;
    if (!c.extra && (except.includes(c.key) || (cv && cv.cast === false))) return;
    if (!c.extra && !except.length && c === Wd.hero && cv && cv.hero !== true) return;
    c.rule = true;
    if (R.gait) c.gait = R.gait;
    if (R.carry) c.props.push({ t: -1e9, slot: S3_TWO_HANDED.has(R.carry) ? 'both' : 'R', item: R.carry, ruled: true });
    if (R.wear) c.props.push({ t: -1e9, slot: 'head', item: R.wear });
    if (R.loop && c.extra) c.activity = R.loop;
    if (R.loop && !c.extra) c.layers.push({ t0: -1e9, t1: 1e9, kind: R.loop, pri: -1 });
    if (R.expr) c.expr0 = R.expr;
  });
  Wd.extras = extras;
}

// ---------- paths ----------
function s3Curve(pts, round = .8) {
  // polyline with rounded corners (quadratic fillets), sampled densely; arc-length table
  const out = [];
  if (pts.length < 3) { out.push(...pts.map(p => p.slice())); }
  else {
    out.push(pts[0].slice());
    for (let i = 1; i < pts.length - 1; i++) {
      const a = pts[i - 1], b = pts[i], c = pts[i + 1];
      const la = Math.hypot(b[0] - a[0], b[1] - a[1]), lc = Math.hypot(c[0] - b[0], c[1] - b[1]), rr = Math.min(round, la / 2, lc / 2);
      const p0 = [b[0] + (a[0] - b[0]) * rr / Math.max(1e-6, la), b[1] + (a[1] - b[1]) * rr / Math.max(1e-6, la)], p1 = [b[0] + (c[0] - b[0]) * rr / Math.max(1e-6, lc), b[1] + (c[1] - b[1]) * rr / Math.max(1e-6, lc)];
      for (let k = 0; k <= 8; k++) { const u = k / 8; out.push([(1 - u) * (1 - u) * p0[0] + 2 * u * (1 - u) * b[0] + u * u * p1[0], (1 - u) * (1 - u) * p0[1] + 2 * u * (1 - u) * b[1] + u * u * p1[1]]); }
    }
    out.push(pts[pts.length - 1].slice());
  }
  const cum = [0]; for (let i = 1; i < out.length; i++) cum.push(cum[i - 1] + Math.hypot(out[i][0] - out[i - 1][0], out[i][1] - out[i - 1][1]));
  return { pts: out, cum, len: cum[cum.length - 1] };
}
function s3CurveAt(cv, d) {
  const { pts, cum, len } = cv; d = clamp(d, 0, len);
  let lo = 0, hi = cum.length - 1; while (hi - lo > 1) { const m = (lo + hi) >> 1; if (cum[m] <= d) lo = m; else hi = m; }
  const seg = Math.max(1e-9, cum[hi] - cum[lo]), u = (d - cum[lo]) / seg, a = pts[lo], b = pts[hi];
  return { x: a[0] + (b[0] - a[0]) * u, z: a[1] + (b[1] - a[1]) * u, yaw: Math.atan2(b[0] - a[0], b[1] - a[1]) };
}
function s3CurveYaw(cv, d, wdt = .35) {   // smoothed heading (averaged tangent) — turns are arcs, not snaps
  let sx = 0, sz = 0; for (let k = -2; k <= 2; k++) { const q = s3CurveAt(cv, d + k * wdt / 2); sx += Math.sin(q.yaw); sz += Math.cos(q.yaw); }
  return Math.atan2(sx, sz);
}
// trapezoid speed profile: accelerate, cruise, decelerate. Returns distance at tau.
function s3Dist(m, tau) {
  const v = m.v, ta = m.ta, T_ = m.T;
  if (tau <= 0) return 0; if (tau >= T_) return m.cv.len;
  if (tau < ta) return v * tau * tau / (2 * ta);
  if (tau > T_ - ta) return m.cv.len - v * (T_ - tau) * (T_ - tau) / (2 * ta);
  return v * ta / 2 + v * (tau - ta);
}
function s3Speed(m, tau) { if (tau <= 0 || tau >= m.T) return 0; if (tau < m.ta) return m.v * tau / m.ta; if (tau > m.T - m.ta) return m.v * (m.T - tau) / m.ta; return m.v; }
const S3_GAIT = {   // cycle length C (per leg-length unit), speed v, stance fraction, lift, bob, arm swing
  walk: { C: 1.55, v: 1.25, sf: .5, lift: .1, arm: 26, lean: 3, el: 18 },
  run: { C: 3.2, v: 3.6, sf: .36, lift: .26, arm: 46, lean: 13, el: 85 },
  sneak: { C: 1.1, v: .65, sf: .62, lift: .13, arm: 8, lean: 16, el: 80, crouch: .12 },
  backwards: { C: 1.3, v: .95, sf: .5, lift: .1, arm: 20, lean: -3, el: 14, dir: -1 },
  hop: { C: 1.5, v: 1.15, sf: .3, lift: .05, arm: 30, lean: 4, el: 30, hop: .28 },
  fly: { C: 2, v: 3.2, sf: .5, lift: 0, arm: 0, lean: 0, el: 0 },
};
function s3PosAt(c, t) {
  if (c.walker) { const w = c.walker, d = frac((w.off + w.v * t) / w.cv.len) * w.cv.len, q = s3CurveAt(w.cv, d);
    // step around the named cast (they never walk through a scene's actors): smooth sideways bulge, away from the actor
    if (w.avoid) { let ox = 0, oz = 0; const nx = Math.cos(q.yaw), nz = -Math.sin(q.yaw); for (const o of w.avoid) { if (o === c) continue; const p = s3PosAt(o, t), dx = q.x - p.x, dz = q.z - p.z, dd = Math.hypot(dx, dz); if (dd < 1.6) { const side = (dx * nx + dz * nz) >= 0 ? 1 : -1, k = (1 - dd / 1.6); ox += nx * side * 1.1 * k * k * (3 - 2 * k); oz += nz * side * 1.1 * k * k * (3 - 2 * k); } } q.x += ox; q.z += oz; }
    return { x: q.x, z: q.z, yaw: s3CurveYaw(w.cv, d) + (c.gait === 'backwards' ? Math.PI : 0), mv: 1, d: w.off + w.v * t, m: null, gait: c.gait || 'walk', y: 0 }; }
  let x = c.x0, z = c.z0, y = c.y0, yaw = null, mv = 0, d = 0, cur = null;
  for (const m of c.moves) {
    if (t < m.t0) break;
    const tau = t - m.t0;
    if (tau >= m.T) { const q = s3CurveAt(m.cv, m.cv.len); x = q.x; z = q.z; y = m.y1 ?? y; continue; }
    d = s3Dist(m, tau); const q = s3CurveAt(m.cv, d); x = q.x; z = q.z; cur = m;
    mv = s3Speed(m, tau) / m.v;
    let py = s3CurveYaw(m.cv, d) + (m.dir < 0 ? Math.PI : 0);
    const prev = s3YawK(c, m.t0);
    yaw = lerpA(prev, py, sst(tau / .45));
    if (m.y1 != null || m.fly) { const u = d / Math.max(1e-6, m.cv.len); y = lerp(m.y0 ?? 0, m.y1 ?? 0, u) + (m.fly ? m.arc * Math.sin(Math.PI * u) : 0); }
    break;
  }
  if (yaw == null) yaw = s3YawK(c, t);
  return { x, z, y, yaw, mv, d, m: cur, gait: cur ? cur.gait : null };
}
function s3YawK(c, t) {
  let y = c.yaw0;
  for (const k of c.yawK) { if (t < k.t) break; y = k.d > 0 ? lerpA(y, k.yaw, sst((t - k.t) / k.d)) : k.yaw; }
  return y;
}

// ---------- compile the script into per-character tracks ----------
function s3Act(raw, Wd) {
  if (raw == null) return null;
  if (typeof raw === 'string') {
    const s = raw.trim(); let who = null, rest = s;
    const m = /^([^:()]+)\s*:\s*(.+)$/.exec(s) || null, f = /^\s*([a-z_ ]+)\s*\(([^)]*)\)\s*$/i.exec(s);
    if (f) { const args = f[2].split(',').map(x => x.trim()).filter(Boolean); return { do: f[1], who: args[0], to: args[1] }; }
    if (m) { who = m[1]; rest = m[2]; }
    const words = rest.split(/\s+/);
    if (!who) { const c = Wd.chars.find(c2 => c2.key && !c2.extra && s3n(words[0]) === c2.key) || null; if (c) { who = c.name; words.shift(); } }
    const verbI = words.findIndex(w => s3Verb(w)); const verb = verbI >= 0 ? words[verbI] : words[0];
    const tail = words.slice(verbI + 1).join(' ');
    const tm = /\b(?:to|at|toward|towards|into|on|with|onto)\s+(?:the\s+|a\s+|an\s+)?(.+)$/i.exec(tail);
    return { who, do: verb, to: tm ? tm[1] : (tail || null), item: tail || null, _str: true };
  }
  if (typeof raw !== 'object') return null;
  const a = { ...raw };
  a.who = a.who ?? a.actor ?? a.character ?? a.by ?? a.subject ?? a.name;
  a.do = a.do ?? a.action ?? a.verb ?? a.act ?? a.anim ?? a.animation;
  const tg = a.to ?? a.target ?? a.toward ?? a.towards ?? a.place ?? a.where ?? a.destination ?? a.dest ?? a.on;
  a.to = tg ?? (typeof a.at === 'number' ? null : a.at);
  if (typeof a.at === 'number') a.time = a.at;
  a.time = a.time ?? (typeof a.t === 'number' ? a.t : null) ?? (typeof a.start === 'number' ? a.start : null);
  a.item = a.item ?? a.prop ?? a.with ?? a.object ?? a.what ?? a.holding;
  a.expr = a.expression ?? a.face ?? a.emotion ?? a.mood ?? a.feel ?? a.feeling;
  a.dur = a.dur ?? a.duration ?? a.for ?? a.seconds;
  a.text = a.text ?? a.say ?? a.line ?? a.words ?? a.label;
  return a;
}
function s3WhoList(Wd, who, fallback) {
  if (who == null || who === '') return fallback ? [fallback] : [];
  const out = [];
  asArr(who).forEach(w => {
    const k = s3n(w);
    if (['everyone', 'everybody', 'all', 'crowd', 'people', 'extras', 'town', 'townspeople', 'others', 'theothers', 'them', 'they'].includes(k)) { Wd.chars.forEach(c => { if (k === 'crowd' || k === 'extras' || k === 'others' || k === 'theothers' || k === 'them' || k === 'they' ? c.extra : true) { if (!(Wd.ruleExcept || []).includes(c.key) || c.extra) out.push(c); } }); return; }
    const c = Wd.byName.get(k) || Wd.chars.find(c2 => c2.key && !c2.extra && (c2.key.startsWith(k) || k.startsWith(c2.key)));
    if (c) out.push(c);
    else if (['me', 'i', 'hero', 'narrator', 'myself'].includes(k) && Wd.hero) out.push(Wd.hero);
    else s3warn(`unknown character "${String(w).slice(0, 30)}" — known: ${Wd.chars.filter(c2 => !c2.extra).map(c2 => c2.name).join(', ')}`);
  });
  return out.length ? out : (fallback ? [fallback] : []);
}
function s3Compile(Wd) {
  const list = [];
  Wd.chain.scenes.forEach(s => {
    const v = s.spec.visual, base = s.a;
    let ord = 0;
    const push = (raw, defT, shotEnd, shotKey) => { const a = s3Act(raw, Wd); if (!a) return; const lt = a.time != null ? +a.time : s3Cue(s, a.cue); a.t0 = lt != null ? base + lt : null; a.def = defT; a.shotEnd = shotEnd; a.sk = shotKey; a.ord = ord++; a.scene = s; list.push(a); };
    const shots = s3ShotList(v);
    const times = s3ShotTimes(s, shots);
    asArr(v.actions).forEach(a => push(a, base + .2, s.b, 'scene' + s.i));
    shots.forEach((sh, k) => asArr(sh.actions || sh.action).forEach(a => push(a, base + times[k] + .15, base + (times[k + 1] ?? (s.b - base)), `s${s.i}k${k}`)));
    asArr(v.stickers).forEach(st => { const a = s3Act(typeof st === 'string' ? { do: 'sticker', text: st } : { ...st, do: 'sticker' }, Wd); const lt = a.time != null ? +a.time : s3Cue(s, a.cue); a.t0 = base + (lt ?? .6); a.def = a.t0; a.ord = ord++; a.scene = s; list.push(a); });
  });
  // explicit times first in time order; untimed ones chain per character within their shot
  const busy = new Map();
  list.sort((a, b) => (a.t0 ?? a.def) - (b.t0 ?? b.def) || a.ord - b.ord);
  list.forEach(a => {
    const verb = s3Verb(a.do) || (a.do == null && a.expr ? 'react' : a.do == null && a.text ? 'bubble' : null);
    if (!verb) { if (a.do != null) s3warn(`unknown verb "${String(a.do).slice(0, 30)}" → gesture`); }
    const v = verb || 'gesture';
    if (v === 'sticker' || (v === 'bubble' && !a.who)) { Wd.stickers.push({ t0: a.t0 ?? a.def, dur: s3num(a.dur, v === 'bubble' ? 2.2 : 1.5), text: String(a.text ?? a.to ?? a.item ?? '!'), who: a.who ? s3WhoList(Wd, a.who, null)[0] : null, style: s3n(a.style || (a.who ? 'pop' : /later|hour|minute|day|week|year|ago|meanwhile/i.test(String(a.text)) ? 'card' : 'pop')), color: a.color }); return; }
    const whos = s3WhoList(Wd, a.who, Wd.hero);
    whos.forEach((c, wi) => {
      const k = c.name + '|' + a.sk;
      let t0 = a.t0 ?? Math.max(a.def, busy.get(k) ?? -1e9);
      if (a.t0 == null && whos.length > 1 && c.extra) t0 += (wi % 5) * .12;   // a crowd never moves in sync
      const end = s3Apply(Wd, c, v, a, t0);
      if (a.t0 == null) busy.set(k, end);
    });
  });
  Wd.chars.forEach(c => { c.moves.sort((a, b) => a.t0 - b.t0); c.yawK.sort((a, b) => a.t - b.t); c.post.sort((a, b) => a.t - b.t); c.expr.sort((a, b) => a.t - b.t); c.props.sort((a, b) => a.t - b.t); });
}
function s3LastMoveEnd(c) { return c.moves.length ? c.moves[c.moves.length - 1].t0 + c.moves[c.moves.length - 1].T : -1e9; }
function s3PostAt(c, t) { let p = null; for (const k of c.post) { if (k.t > t) break; p = k; } return p; }
function s3Move(Wd, c, a, t0, verb, tg) {
  t0 = Math.max(t0, s3LastMoveEnd(c));
  const pst = s3PostAt(c, t0); if (pst && pst.kind !== 'stand') { c.post.push({ t: t0, kind: 'stand', d: .5 }); t0 += .5; }
  const q = s3PosAt(c, t0);
  const pts = [[q.x, q.z]];
  asArr(a.path || a.via).forEach(p => { const tp = s3Target(Wd, p, c, t0); if (tp) pts.push(tp.p); });
  if (tg) {
    let p = tg.p.slice();
    if (tg.c) { const dx = q.x - p[0], dz = q.z - p[1], L = Math.hypot(dx, dz) || 1; p = [p[0] + dx / L * 1.05, p[1] + dz / L * 1.05]; }
    else if (tg.place) { const n = (tg.place.n = (tg.place.n || 0) + 1) - 1; if (n) { const a2 = n * 2.1; p = [p[0] + Math.sin(a2) * .9 * Math.ceil(n / 2), p[1] + Math.cos(a2) * .5]; } }
    pts.push(p);
  } else if (pts.length === 1) { const a2 = q.yaw; pts.push([q.x + Math.sin(a2) * 3, q.z + Math.cos(a2) * 3]); }
  const cv = s3Curve(pts, .8);
  if (cv.len < .05) return t0;
  let gait = verb === 'walk' ? (c.gait || 'walk') : verb;
  if (s3n(a.style || a.gait) && S3_GAIT[s3n(a.style || a.gait)]) gait = s3n(a.style || a.gait);
  if (c.kind === 'bird' && (verb === 'fly' || cv.len > 6)) gait = 'fly';
  const G = S3_GAIT[gait] || S3_GAIT.walk;
  const ls = c.rig.B ? (c.rig.B.legT + c.rig.B.legS) / .58 * c.rig.sc : (c.kind === 'bird' ? .5 : .7);
  let v = s3num(a.speed, 1) * G.v * (gait === 'fly' ? 1 : ls);
  if (a.dur != null && +a.dur > .3) v = Math.max(.3, cv.len / +a.dur);
  const ta = Math.min(gait === 'run' ? .45 : .35, cv.len / v * .5);
  const m = { t0, cv, v, ta, T: cv.len / v + ta, gait, dir: G.dir || 1, C: G.C * (gait === 'fly' ? 1 : ls) };
  if (gait === 'fly') { m.fly = true; m.arc = Math.max(1.5, cv.len * .18); m.y0 = q.y; m.y1 = s3num(a.height ?? a.y, tg && tg.y != null && tg.place == null && !tg.c ? tg.y : 0); }
  c.moves.push(m);
  const end = t0 + m.T;
  let fy = s3CurveYaw(cv, cv.len - .01) + (m.dir < 0 ? Math.PI : 0);
  if (tg && tg.c) fy = Math.atan2(tg.p[0] - pts[pts.length - 1][0], tg.p[1] - pts[pts.length - 1][1]);
  else if (tg && tg.place && tg.face != null && !/street|crosswalk/.test(tg.place.kind)) fy = tg.face;
  c.yawK.push({ t: end - .02, yaw: s3CurveYaw(cv, cv.len - .01) + (m.dir < 0 ? Math.PI : 0), d: 0 });
  if (Math.abs(wrapA(fy - c.yawK[c.yawK.length - 1].yaw)) > .05) c.yawK.push({ t: end, yaw: fy, d: .45 });
  return end;
}
function s3Face(c, t0, tg) { if (!tg) return; const q = s3PosAt(c, t0); if (Math.hypot(tg.p[0] - q.x, tg.p[1] - q.z) < .2) return; const y = Math.atan2(tg.p[0] - q.x, tg.p[1] - q.z); if (Math.abs(wrapA(y - q.yaw)) > .5) c.yawK.push({ t: t0, yaw: y, d: .4 }); }
function s3Apply(Wd, c, verb, a, t0) {
  const tg = a.to != null && verb !== 'react' ? s3Target(Wd, a.to, c, t0) : null;
  const dur = s3num(a.dur, S3_DUR[verb] ?? 1.6);
  const L = (kind, extra = {}) => { const l = { t0, t1: t0 + dur, kind, tg, item: a.item, text: a.text, ...extra }; c.layers.push(l); return l.t1; };
  const expr = a.expr ? s3Expr(a.expr) : null;
  if (expr && verb !== 'react') c.expr.push({ t: t0, name: expr, d: dur + .4 });
  switch (verb) {
    case 'walk': case 'run': case 'sneak': case 'backwards': case 'hop': case 'fly': {
      if (verb === 'walk' && a._str && tg == null && a.to) return t0;
      const end = s3Move(Wd, c, a, t0, verb, tg || (a.to == null ? null : null));
      if (a.text) Wd.stickers.push({ t0, dur: 1.6, text: String(a.text), who: c, style: 'bubble' });
      return end;
    }
    case 'teleport': { if (!tg) return t0; t0 = Math.max(t0, s3LastMoveEnd(c)); const q = s3PosAt(c, t0); const cv = s3Curve([[q.x, q.z], tg.p.slice()], 0); if (cv.len < .05) return t0; c.moves.push({ t0, cv, v: cv.len / .02, ta: .001, T: .021, gait: 'walk', dir: 1, C: 1, tp: true }); if (tg.face != null) c.yawK.push({ t: t0 + .02, yaw: tg.face, d: 0 }); return t0 + .03; }
    case 'turn': { const q = s3PosAt(c, t0); let y = typeof a.to === 'number' ? a.to * D2R : tg ? Math.atan2(tg.p[0] - q.x, tg.p[1] - q.z) : q.yaw + Math.PI; if (tg && tg.camera) y = null; if (y != null) c.yawK.push({ t: t0, yaw: y, d: .45 }); else c.looks.push({ t0, t1: t0 + 1e9, camera: true, body: true }); return t0 + .5; }
    case 'look': { if (tg && tg.camera) c.looks.push({ t0, t1: a.dur === 0 ? 1e9 : t0 + dur, camera: true }); else if (tg) { c.looks.push({ t0, t1: a.dur === 0 ? 1e9 : t0 + dur, tg }); const q = s3PosAt(c, t0); const y = Math.atan2(tg.p[0] - q.x, tg.p[1] - q.z); if (Math.abs(wrapA(y - q.yaw)) > 1.2) c.yawK.push({ t: t0, yaw: y, d: .5 }); } return t0 + .4; }
    case 'sit': case 'lie': case 'sleep': {
      // at the very start of a chain (or a loop), the character is already in place: no walk-in
      const instant = a.t0 != null && t0 <= Wd.chain.scenes[0].a + .05;
      const near = tg ? tg.p : (() => { const q = s3PosAt(c, t0); return [q.x, q.z]; })();
      const want = verb !== 'sit';
      let best = null, bd = want ? 8 : 5;
      Wd.seats.forEach(s => { if (!!s.lie !== want || (s.taken && s.taken !== c)) return; const dd = Math.hypot(s.p[0] - near[0], s.p[1] - near[1]); if (dd < bd) { bd = dd; best = s; } });
      let t = t0;
      if (best && instant && c.kind !== 'person') { best.taken = c; c.x0 = best.p[0] + (best.lie ? Math.sin(best.yaw) * .35 : 0); c.z0 = best.p[1] + (best.lie ? Math.cos(best.yaw) * .35 : 0); c.y0 = (best.h ?? .5) + .02; c.yaw0 = best.yaw + 2.2; c.post.push({ t: -1e9, kind: verb === 'sit' ? 'sit' : 'lie', d: 0 }); return t0; }
      if (best && instant) { best.taken = c; c.x0 = best.p[0] + Math.sin(best.yaw) * .55; c.z0 = best.p[1] + Math.cos(best.yaw) * .55; c.yaw0 = best.yaw; c.post.push({ t: -1e9, kind: verb === 'sit' ? 'sit' : 'lie', seat: best, d: 0 }); if (verb === 'sleep') c.expr.push({ t: -1e9, name: 'asleep', d: 1e12 }); return t0; }
      if (best) { best.taken = c; t = s3Move(Wd, c, {}, t0, 'walk', { p: [best.p[0] + Math.sin(best.yaw) * .55, best.p[1] + Math.cos(best.yaw) * .55] }); c.yawK.push({ t, yaw: best.yaw, d: .35 }); t += .3; }
      else if (instant && c.kind !== 'person' && tg) { c.x0 = tg.p[0]; c.z0 = tg.p[1]; c.post.push({ t: -1e9, kind: verb === 'sit' ? 'sit' : 'lie', d: 0 }); return t0; }
      c.post.push({ t, kind: verb === 'sit' ? 'sit' : 'lie', seat: best, d: .6 });
      if (verb === 'sleep') { c.expr.push({ t: t + .4, name: 'asleep', d: a.dur ? dur : 1e9 }); if (!Wd.loopP) Wd.stickers.push({ t0: t + .8, dur: 1.6, text: 'ZZZ', who: c, style: 'pop' }); }
      if (a.dur != null && +a.dur > 0) c.post.push({ t: t + dur, kind: 'stand', d: .6 });
      return t + .7;
    }
    case 'get_up': { c.post.push({ t: t0, kind: 'stand', d: .7 }); const pst = c.post.find(p => p.seat && p.t < t0); if (pst && pst.seat) pst.seat.taken = null; return t0 + .8; }
    case 'fall': { const back = /back/.test(s3n(a.to || a.style || '')); c.post.push({ t: t0, kind: back ? 'fallback' : 'fall', d: .55 }); c.expr.push({ t: t0, name: 'shock', d: 1.5 }); if (a.dur != null) c.post.push({ t: t0 + dur, kind: 'stand', d: .8 }); return t0 + 1.0; }
    case 'carry': case 'show': {
      const item = s3PropKind(a.item || (a._str ? a.to : null) || 'box');
      if (verb === 'carry' || a.item) { const slot = S3_TWO_HANDED.has(item) ? 'both' : 'R'; c.props.push({ t: t0, slot, item }); }
      if (verb === 'show') { s3Face(c, t0, tg); return L('show'); }
      return t0 + .4;
    }
    case 'drop': c.props.push({ t: t0, slot: 'R', item: null }); c.props.push({ t: t0, slot: 'both', item: null }); return t0 + .4;
    case 'wear': c.props.push({ t: t0, slot: 'head', item: s3n(a.item || a.to || 'party') }); return t0 + .4;
    case 'react': { const e = expr || s3Expr(a.do) || s3Expr(a.to) || 'surprised'; c.expr.push({ t: t0, name: e, d: a.dur === 0 ? 1e9 : (a.dur != null ? dur : 1e9) }); if (/shock|surprised|panic/.test(e)) L('flinch', { t1: t0 + .6 }); return t0 + .3; }
    case 'talk': { s3Face(c, t0, tg); const t1 = a.dur != null ? t0 + dur : Math.max(t0 + 1.2, (a.shotEnd ?? t0 + dur) - .1); c.layers.push({ t0, t1, kind: 'talk', tg }); if (a.text) Wd.stickers.push({ t0, dur: Math.min(t1 - t0, 3), text: String(a.text), who: c, style: 'bubble' }); return t1; }
    case 'bubble': Wd.stickers.push({ t0, dur, text: String(a.text ?? a.to ?? '...'), who: c, style: 'bubble' }); c.layers.push({ t0, t1: t0 + dur, kind: 'talk' }); return t0 + dur;
    case 'idle': return t0 + dur;
    case 'vanish': c.post.push({ t: t0, kind: 'gone', d: .25 }); return t0 + .3;
    case 'appear': c.post.push({ t: t0, kind: 'stand', d: .25 }); if (c.post.length === 1) c.post.unshift({ t: -1e9, kind: 'gone', d: 0 }); return t0 + .3;
    case 'dance': case 'type': case 'phone': case 'read': case 'crouch': { const t1 = a.dur === 0 || a.dur === 'loop' ? 1e9 : t0 + dur; c.layers.push({ t0, t1, kind: verb, tg, pre: a.t0 != null && t0 <= Wd.chain.scenes[0].a + .05 }); if (verb === 'phone') c.props.push({ t: t0, slot: 'R', item: 'phone', tmp: t1 }); if (verb === 'read') c.props.push({ t: t0, slot: 'both', item: 'book', tmp: t1 }); return t1; }
    default: { s3Face(c, t0, tg); return L(verb); }
  }
}

// ---------- poses ----------
const S3_TMP = new Float32Array(NQ);
function s3Gait(q, c, gait, ph, w, B) {
  const G = S3_GAIT[gait] || S3_GAIT.walk, a = B.legT, b = B.legS, ank = .09, dir = G.dir || 1;
  const S = G.sf * G.C * (G.hopS || 1) / ((c.rig.B.legT + c.rig.B.legS) / .58);   // stance length in rig units
  const reach = (a + b) * .985, drop = Math.max(.015, reach - Math.sqrt(Math.max(.01, reach * reach - (S / 2) * (S / 2))) + .012);
  const hop = G.hop || 0;
  let hy = hop ? 0 : -drop * (.5 + .5 * Math.cos(4 * Math.PI * ph)) - (G.crouch || 0);
  if (gait === 'run') hy = -.06 + .05 * Math.sin(4 * Math.PI * ph - .6);
  if (hop) { const u = frac(ph * 2); hy = u < G.sf ? -.08 * Math.sin(Math.PI * u / G.sf) : hop * Math.sin(Math.PI * (u - G.sf) / (1 - G.sf)); }
  [1, -1].forEach(sd => {
    let u = hop ? frac(ph * 2) : frac(ph + (sd < 0 ? .5 : 0)), fx, fy;
    const Sh = hop ? S * .5 : S;
    if (u < G.sf) { const k = u / G.sf; fx = Sh / 2 - Sh * k; fy = 0; }
    else { const k = (u - G.sf) / (1 - G.sf); fx = -Sh / 2 + Sh * sst(k); fy = (hop ? 0 : G.lift) * Math.sin(Math.PI * k); }
    fx *= dir;
    const ty = ank + fy - (ank + a + b + hy) + (hop && u >= G.sf ? hop * Math.sin(Math.PI * (u - G.sf) / (1 - G.sf)) : 0);
    const L_ = s3IK(a, b, fx, ty);
    const k0 = sd > 0 ? Q.lhx : Q.rhx;
    q[k0] = lerp(q[k0], -L_.sw * 180 / Math.PI, w); q[k0 + 3] = lerp(q[k0 + 3], L_.kn * 180 / Math.PI, w);
    q[k0 + 4] = lerp(q[k0 + 4], (L_.sw - L_.kn) * 180 / Math.PI - (u >= G.sf ? 14 * Math.sin(Math.PI * (u - G.sf) / (1 - G.sf)) : 0), w);
  });
  q[Q.hy] = lerp(q[Q.hy], hy, w);
  const sw = G.arm * Math.cos(TAU * ph) * dir;
  armP(S3_TMP, 1, -sw, 8, G.el + (gait === 'run' ? 0 : 6 * Math.max(0, -Math.cos(TAU * ph)))); armP(S3_TMP, -1, sw, 8, G.el + (gait === 'run' ? 0 : 6 * Math.max(0, Math.cos(TAU * ph))));
  if (gait === 'sneak') { armP(S3_TMP, 1, 45, 16, 95); armP(S3_TMP, -1, 45, 16, 95); }
  if (hop) { const u = frac(ph * 2), up = u >= G.sf ? Math.sin(Math.PI * (u - G.sf) / (1 - G.sf)) : 0; armP(S3_TMP, 1, 10, 25 + 45 * up, 30); armP(S3_TMP, -1, 10, 25 + 45 * up, 30); }
  for (const k of [Q.lsx, Q.lsy, Q.lsz, Q.lex, Q.lez, Q.rsx, Q.rsy, Q.rsz, Q.rex, Q.rez]) q[k] = lerp(q[k], S3_TMP[k], w);
  q[Q.spx] += G.lean * w; q[Q.nkx] -= G.lean * .6 * w;
  q[Q.spy] += 5 * Math.cos(TAU * ph) * w * dir; q[Q.bry] -= 3 * Math.cos(TAU * ph) * w * dir;
  q[Q.spz] += 1.5 * Math.sin(TAU * ph) * w;
}
function s3IK(a, b, fx, fy) {
  let d = Math.hypot(fx, fy); const dm = (a + b) * .999;
  if (d > dm) { fx *= dm / d; fy *= dm / d; d = dm; }
  d = Math.max(d, Math.abs(a - b) + 1e-3);
  const phi = Math.atan2(fx, -fy), al = Math.acos(clamp((a * a + d * d - b * b) / (2 * a * d), -1, 1)), kn = Math.PI - Math.acos(clamp((a * a + b * b - d * d) / (2 * a * b), -1, 1));
  return { sw: phi + al, kn };
}
const S3_ENV = (t, t0, t1, fi = .25, fo = .3) => Math.min(sst((t - t0) / fi), 1 - sst((t - t1) / fo));
// one gesture layer: writes its pose into q (caller blends by envelope). u = seconds since start.
function s3GestPose(q, c, l, u, t, Wd, look) {
  const k = l.kind, osc = (hz, ph = 0) => Math.sin(TAU * (Wd && Wd.loopP ? 1 / Wd.per(1 / hz) : hz) * u + ph);   // loops: every gesture rate divides the loop
  switch (k) {
    case 'wave': armP(q, -1, 15, 150, 15, 0, 35 + 28 * osc(2.4)); q[Q.nkz] += 6; q[Q.spz] -= 3; break;
    case 'point': case 'show': {
      let d = null;
      if (l.tg) { const ps = s3PosAt(c, t), dx = l.tg.p[0] - ps.x, dz = l.tg.p[1] - ps.z, f = [Math.sin(ps.yaw), Math.cos(ps.yaw)], lf = [Math.cos(ps.yaw), -Math.sin(ps.yaw)]; const lx = dx * lf[0] + dz * lf[1], lz = dx * f[0] + dz * f[1], ly = (l.tg.y ?? 1.2) - c.rig.height * .75; const n = Math.hypot(lx, ly, lz) || 1; d = [lx / n, ly / n, lz / n]; }
      if (k === 'show') { armP(q, -1, 78, 10, 35, -8); break; }
      if (!d) d = [-.25, .35, .9];
      const sw = Math.acos(clamp(-d[1], -1, 1)) * 180 / Math.PI, yw = Math.atan2(d[0], d[2]) * 180 / Math.PI;
      q[Q.rsx] = -sw; q[Q.rsy] = clamp(yw, -100, 60); q[Q.rsz] = 0; q[Q.rex] = -6; q[Q.rez] = 0; break;
    }
    case 'shrug': { const p = sst(u / .25) * (1 - sst((u - 1.0) / .3)); armP(q, 1, 20, 22, 80, 0, -45 * p); armP(q, -1, 20, 22, 80, 0, -45 * p); q[Q.nkz] += 10 * p; q[Q.by] += .03 * p; q[Q.nkx] -= 4 * p; break; }
    case 'cheer': armP(q, 1, 10, 160 + 8 * osc(2), 12); armP(q, -1, 10, 160 + 8 * osc(2, 1), 12); q[Q.by] += .05 * Math.abs(osc(1.6)); q[Q.nkx] -= 8; break;
    case 'clap': { const s = .5 + .5 * osc(4.5); armP(q, 1, 62, 10, 55, -28 + 14 * s); armP(q, -1, 62, 10, 55, -28 + 14 * s); break; }
    case 'facepalm': armP(q, -1, 105, 8, 140, -22); q[Q.nkx] += 16; q[Q.spx] += 4; break;
    case 'cry': armP(q, 1, 110, 6, 140, -25); armP(q, -1, 110, 6, 140, -25); q[Q.nkx] += 14; q[Q.by] += .01 * osc(5); break;
    case 'laugh': armP(q, 1, 22, 10, 95, -30); q[Q.nkx] -= 14 + 5 * osc(4); q[Q.spx] -= 5; q[Q.by] += .02 * Math.abs(osc(4)); break;
    case 'nod': q[Q.nkx] += 14 * Math.max(0, osc(2.2)); break;
    case 'shake_head': q[Q.nky] += 22 * osc(2.6); break;
    case 'talk': { q[Q.nkx] += 3 * osc(1.7, c.ph * 6); q[Q.nky] += 4 * osc(.7, c.ph * 3); const beat = Math.max(0, osc(1.1, c.ph * 4)); armP(q, -1, 28 + 18 * beat, 12, 70 + 10 * beat, -10); break; }
    case 'think': armP(q, -1, 72, 6, 138, -24); armP(q, 1, 30, 6, 95, -35); q[Q.nkz] += 9; q[Q.nkx] -= 5; break;
    case 'phone': armP(q, -1, 62, 6, 112, -14); q[Q.nkx] += 20; break;
    case 'read': armP(q, 1, 55, 8, 80, -26); armP(q, -1, 55, 8, 80, -26); q[Q.nkx] += 18; break;
    case 'type': { armP(q, 1, 48, 6, 62, -18 + 2 * osc(7)); armP(q, -1, 48, 6, 62 + 6 * Math.max(0, osc(7.3, 1)), -18); q[Q.nkx] += 10; q[Q.spx] += 6; break; }
    case 'eat': case 'drink': { const p = Math.max(0, osc(.6)); armP(q, -1, 40 + 60 * p, 6, 80 + 55 * p, -20); break; }
    case 'stretch': { const p = sst(u / .5) * (1 - sst((u - 1.6) / .5)); armP(q, 1, 10, 168 * p + 7 * (1 - p), 10); armP(q, -1, 10, 168 * p + 7 * (1 - p), 10); q[Q.spx] -= 9 * p; q[Q.nkx] -= 12 * p; q[Q.by] += .03 * p; break; }
    case 'bow': q[Q.spx] += 42 * Math.sin(Math.PI * clamp(u / 1.3)); q[Q.nkx] += 8; break;
    case 'crouch': legP(q, 1, 70, 6, 120, -50); legP(q, -1, 70, 6, 120, -50); q[Q.hy] -= .32; q[Q.spx] += 25; armP(q, 1, 40, 10, 60); armP(q, -1, 40, 10, 60); break;
    case 'stomp': { const p = Math.max(0, osc(2.4)); legP(q, -1, 40 * p, 2, 50 * p, -10 * p); armP(q, 1, -10, 25, 20); armP(q, -1, -10, 25, 20); q[Q.by] += .02 * p; break; }
    case 'panic': armP(q, 1, 20, 145 + 22 * osc(6), 25); armP(q, -1, 20, 145 + 22 * osc(6, 2), 25); q[Q.by] += .06 * Math.abs(osc(3)); q[Q.nky] += 12 * osc(2.7); break;
    case 'spin': q[Q.bry] += 360 * sst(u / 1.0); break;
    case 'jump': {
      const k = u / .95; let y = 0, cr = 0;
      if (k < .22) cr = sst(k / .22); else if (k < .3) cr = 1 - (k - .22) / .08; else if (k < .78) { const v = (k - .3) / .48; y = .55 * 4 * v * (1 - v); } else if (k < .9) cr = .7 * Math.sin(Math.PI * (k - .78) / .12);
      q[Q.by] += y; q[Q.hy] -= .16 * cr; legP(q, 1, 40 * cr + 25 * (y > 0) * Math.min(1, y * 4), 4, 75 * cr + 50 * Math.min(1, y * 4), -30 * cr); legP(q, -1, 40 * cr + 25 * (y > 0) * Math.min(1, y * 4), 4, 75 * cr + 50 * Math.min(1, y * 4), -30 * cr);
      q[Q.spx] += 18 * cr; armP(q, 1, -20 * cr + 30 * Math.min(1, y * 4), 30 + 110 * Math.min(1, y * 3), 20); armP(q, -1, -20 * cr + 30 * Math.min(1, y * 4), 30 + 110 * Math.min(1, y * 3), 20); break;
    }
    case 'dance': { const b = TAU * u * 2.0 + c.ph * 3; q[Q.by] += .05 * Math.abs(Math.sin(b / 2)); q[Q.spz] += 7 * Math.sin(b / 2); q[Q.nkz] += 8 * Math.sin(b / 2 + .6); q[Q.bry] += 12 * Math.sin(b / 4);
      armP(q, 1, 30 + 25 * Math.sin(b / 2), 60 + 60 * Math.max(0, Math.sin(b / 2)), 60); armP(q, -1, 30 - 25 * Math.sin(b / 2), 60 + 60 * Math.max(0, -Math.sin(b / 2)), 60);
      legP(q, 1, 10 * Math.max(0, Math.sin(b / 2)), 4, 25 * Math.max(0, Math.sin(b / 2)), -10 * Math.max(0, Math.sin(b / 2))); legP(q, -1, 10 * Math.max(0, -Math.sin(b / 2)), 4, 25 * Math.max(0, -Math.sin(b / 2)), -10 * Math.max(0, -Math.sin(b / 2))); break; }
    case 'flinch': q[Q.spx] -= 8; q[Q.nkx] -= 8; armP(q, 1, 25, 30, 60); armP(q, -1, 25, 30, 60); q[Q.by] += .03; break;
    case 'gesture': default: { const p = Math.sin(Math.PI * clamp(u / 1.2)); armP(q, -1, 30 + 25 * p, 12, 75, -12); q[Q.nkx] += 6 * p; break; }
  }
}
// carried items: arm poses per slot (persist while walking)
function s3CarryPose(q, slot, item) {
  if (slot === 'both') { armP(q, 1, 52, 10, 58, -22); armP(q, -1, 52, 10, 58, -22); }
  else if (item === 'umbrella' || item === 'balloon' || item === 'sign') armP(q, -1, 38, 8, 68, -8);
  else if (item === 'briefcase' || item === 'lantern') armP(q, -1, 4, 9, 6);
  else armP(q, -1, 34, 8, 62, -12);
}
function s3PersonPose(Wd, c, t) {
  const R = c.rig, B = R.B, q = R.q, ph = c.ph;
  s3Rest(q, B);
  const per = Wd.per;
  // idle life: breath, weight shift, head drift (moving holds, never dead freezes)
  const br = Math.sin(TAU * t / per(3.3) + ph * 7), sway = Math.sin(TAU * t / per(6.6) + ph * 5);
  q[Q.spx] += 1.2 * br; q[Q.by] += .004 * br; q[Q.spz] += 1.4 * sway; q[Q.brz] += .8 * sway; q[Q.nky] += 7 * Math.sin(TAU * t / per(7.9) + ph * 11) * Math.sin(TAU * t / per(4.3) + ph);
  q[Q.nkx] += 2 * Math.sin(TAU * t / per(5.1) + ph * 3);
  armP(S3_TMP, 1, 0, 7, 10); q[Q.lsx] += 2.5 * br; q[Q.rsx] -= 2.5 * br;
  const ps = s3PosAt(c, t);
  // extras' place activity
  if (c.activity && !ps.mv) { const k = c.activity === 'talk2' ? 'talk' : c.activity; if (k !== 'idle' && k !== 'look') { S3_TMP.set(q); s3GestPose(S3_TMP, c, { kind: k }, t + ph * 10, t, Wd); for (let i = 0; i < NQ; i++) q[i] = S3_TMP[i]; } }
  // locomotion
  const w = c.walker ? 1 : sst(ps.mv * 1.4);
  if (w > 0.001) { const g = ps.gait || 'walk', G = S3_GAIT[g] || S3_GAIT.walk; s3Gait(q, c, g, frac(ps.d / Math.max(.1, c.walker ? G.C * (B.legT + B.legS) / .58 * R.sc : ps.m.C) + ph), w, B); }
  // posture
  const pst = s3PostAt(c, t);
  let post = null;
  if (pst) {
    const prev = c.post[c.post.indexOf(pst) - 1], k = pst.d > 0 ? sst((t - pst.t) / pst.d) : 1;
    post = { cur: pst, prev, k };
    const apply = (kind, wgt, seat) => {
      if (wgt <= 0) return;
      S3_TMP.set(q);
      if (kind === 'sit') { const sh = (seat ? seat.h : .46) - (R.hipY - .02) * R.sc; S3_TMP[Q.by] = sh; S3_TMP[Q.bz] = -.12; legP(S3_TMP, 1, 88, 5, 92, 4); legP(S3_TMP, -1, 88, 5, 92, 4); S3_TMP[Q.hy] = 0; armP(S3_TMP, 1, 30, 10, 50, -10); armP(S3_TMP, -1, 30, 10, 50, -10); S3_TMP[Q.spx] -= 2; }
      else if (kind === 'lie') { S3_TMP[Q.brx] = -90; S3_TMP[Q.by] = (seat ? seat.h : 0) + .18; S3_TMP[Q.bz] = (R.hipY + .3) * R.sc * .0; legP(S3_TMP, 1, 0, 3, 4, 0); legP(S3_TMP, -1, 0, 3, 4, 0); armP(S3_TMP, 1, 0, 12, 10); armP(S3_TMP, -1, 0, 12, 10); S3_TMP[Q.nkx] = -6; S3_TMP[Q.hy] = 0; }
      else if (kind === 'fall' || kind === 'fallback') { const s = kind === 'fall' ? 1 : -1; S3_TMP[Q.brx] = 90 * s; S3_TMP[Q.by] = .17; armP(S3_TMP, 1, 160 * (s > 0 ? 1 : .2), 30, 10); armP(S3_TMP, -1, 160 * (s > 0 ? 1 : .2), 30, 10); legP(S3_TMP, 1, 0, 8, 10, 30); legP(S3_TMP, -1, 0, 8, 10, 30); S3_TMP[Q.nkx] = -20 * s; S3_TMP[Q.hy] = 0; }
      else if (kind === 'gone') { S3_TMP[Q.by] = -50; }
      for (let i = 0; i < NQ; i++) q[i] = lerp(q[i], S3_TMP[i], wgt);
    };
    if (pst.kind === 'stand') { if (prev && prev.kind !== 'stand' && k < 1) apply(prev.kind, 1 - k, prev.seat); }
    else { if (prev && prev.kind !== 'stand' && prev.kind !== pst.kind && k < 1) apply(prev.kind, 1, prev.seat); apply(pst.kind, k, pst.seat); }
    if ((pst.kind === 'fall' || pst.kind === 'fallback') && k < 1) { q[Q.by] += .25 * Math.sin(Math.PI * k); }
  }
  // carried items (arms)
  const held = s3Held(c, t);
  if (held.both) { S3_TMP.set(q); s3CarryPose(S3_TMP, 'both', held.both); for (const i of [Q.lsx, Q.lsy, Q.lsz, Q.lex, Q.lez, Q.rsx, Q.rsy, Q.rsz, Q.rex, Q.rez]) q[i] = S3_TMP[i]; }
  else if (held.R) { S3_TMP.set(q); s3CarryPose(S3_TMP, 'R', held.R); const wR = held.R === 'fish' && w > .5 ? .85 : 1; for (const i of [Q.rsx, Q.rsy, Q.rsz, Q.rex, Q.rez]) q[i] = lerp(q[i], S3_TMP[i], wR); }
  // gesture layers
  for (const l of c.layers) {
    if (t < l.t0 - .3 || t > l.t1 + .4) continue;
    const e = l.pre && t >= l.t0 && t <= l.t1 - .3 ? 1 : S3_ENV(t, l.t0, l.t1, l.kind === 'jump' || l.kind === 'spin' ? .01 : .22, l.kind === 'jump' || l.kind === 'spin' ? .01 : .3);
    if (e <= 0) continue;
    S3_TMP.set(q); s3GestPose(S3_TMP, c, l, t - l.t0, t, Wd);
    const ew = l.pri < 0 && (ps.mv > .1) ? e * .0 : e;
    for (let i = 0; i < NQ; i++) q[i] = lerp(q[i], S3_TMP[i], ew);
  }
  // look-at (head first, then a little body)
  let look = null;
  for (const lk of c.looks) if (t >= lk.t0 - .3 && t <= lk.t1 + .4) look = lk;
  c._look = look ? { lk: look, e: S3_ENV(t, look.t0, look.t1, .35, .4) } : null;
  if (look && look.tg) {
    const tp = look.tg.c ? s3PosAt(look.tg.c, t) : { x: look.tg.p[0], z: look.tg.p[1] };
    const ty = look.tg.c ? look.tg.c.rig.height * .9 : (look.tg.y ?? 1.2);
    const yaw = Math.atan2(tp.x - ps.x, tp.z - ps.z), dy = wrapA(yaw - ps.yaw) * 180 / Math.PI, dist = Math.hypot(tp.x - ps.x, tp.z - ps.z) + .01;
    const pitch = -Math.atan2(ty - R.height * .9, dist) * 180 / Math.PI, e = c._look.e;
    q[Q.nky] = lerp(q[Q.nky], clamp(dy * .75, -65, 65), e); q[Q.spy] += clamp(dy * .25, -20, 20) * e; q[Q.nkx] = lerp(q[Q.nkx], clamp(pitch, -30, 35), e);
  }
  return ps;
}
function s3Held(c, t) {
  const h = { R: null, both: null, head: null };
  for (const p of c.props) { if (p.t > t) break; if (p.tmp != null && t > p.tmp) { if (h[p.slot] === p.item) h[p.slot] = null; continue; } h[p.slot] = p.item; if (p.slot === 'both' && p.item) h.R = null; if (p.slot === 'R' && p.item) h.both = null; }
  return h;
}
function s3ApplyPerson(Wd, c, t, cam) {
  const R = c.rig, q = R.q, ps = s3PersonPose(Wd, c, t);
  const gy = Wd.groundY(ps.x, ps.z);
  R.root.position.set(ps.x, gy + ps.y, ps.z); R.root.rotation.y = ps.yaw;
  if (c._look && c._look.lk.camera && cam) { const dyaw = wrapA(Math.atan2(cam.position.x - ps.x, cam.position.z - ps.z) - ps.yaw) * 180 / Math.PI; const e = c._look.e; if (c._look.lk.body) R.root.rotation.y = lerpA(ps.yaw, ps.yaw + dyaw * D2R, e); else { q[Q.nky] = lerp(q[Q.nky], clamp(dyaw * .8, -70, 70), e); q[Q.spy] += clamp(dyaw * .2, -15, 15) * e; } }
  const r = D2R;
  R.body.position.set(q[Q.bx], q[Q.by], q[Q.bz]); R.body.rotation.set(q[Q.brx] * r, q[Q.bry] * r, q[Q.brz] * r);
  R.pelvis.position.y = R.hipY + q[Q.hy];
  R.spine.rotation.set(q[Q.spx] * r, q[Q.spy] * r, q[Q.spz] * r); R.neck.rotation.set(q[Q.nkx] * r, q[Q.nky] * r, q[Q.nkz] * r);
  R.sh[0].rotation.set(q[Q.lsx] * r, q[Q.lsy] * r, q[Q.lsz] * r); R.el[0].rotation.set(q[Q.lex] * r, 0, q[Q.lez] * r);
  R.sh[1].rotation.set(q[Q.rsx] * r, q[Q.rsy] * r, q[Q.rsz] * r); R.el[1].rotation.set(q[Q.rex] * r, 0, q[Q.rez] * r);
  R.hip[0].rotation.set(q[Q.lhx] * r, q[Q.lhy] * r, q[Q.lhz] * r); R.kn[0].rotation.x = q[Q.lkx] * r; R.an[0].rotation.x = q[Q.lax] * r;
  R.hip[1].rotation.set(q[Q.rhx] * r, q[Q.rhy] * r, q[Q.rhz] * r); R.kn[1].rotation.x = q[Q.rkx] * r; R.an[1].rotation.x = q[Q.rax] * r;
  R.root.visible = q[Q.by] > -10;
  // held props (built once per item, shown when held)
  const held = s3Held(c, t);
  const show = (slot, parent, item, setup) => {
    const key = slot + ':' + (item || ''); let cur = R.held[slot];
    if (cur && cur.key !== key) { cur.g.visible = false; cur = null; }
    if (!item) { R.held[slot] = null; return; }
    if (!cur) { const cache = R.propG[key] || (R.propG[key] = (() => { const g = s3Prop(Wd.K, item, { seed: slot === 'head' ? 0 : s3hash(c.name), alt: s3hash(c.name) % 2, scale: item === 'fish' ? (slot === 'head' ? 1.7 : c.extra ? .85 : 1) : 1 }); parent.add(g); setup(g); return { key, g }; })()); cache.g.visible = true; R.held[slot] = cache; }
  };
  show('R', R.hand[1], held.R, g => { g.rotation.set(-Math.PI / 2 + .25, 0, 0); g.position.set(0, -.04, .02); if (/umbrella|balloon|sign|briefcase|lantern/.test(held.R)) { g.rotation.set(0, 0, 0); } if (held.R === 'briefcase' || held.R === 'lantern') g.position.set(0, -.02, 0); if (held.R === 'phone') { g.rotation.set(-1.2, Math.PI, 0); } if (held.R === 'fish') { g.rotation.set(0, Math.PI / 2, 0); g.position.set(-.06, -.05, .02); } });
  show('both', R.spine, held.both, g => { g.position.set(0, R.B.torH * .45, R.B.torD / 2 + .1); g.rotation.set(0, 0, 0); });
  show('head', R.head, held.head, g => { g.position.set(0, R.B.head[1] / 2 + .02, 0); if (s3PropKind(held.head) === 'fish') { g.rotation.set(0, Math.PI / 2, 0); g.position.z = 0; g.position.x = -.3; } });
  // face
  let en = c.expr0;
  for (const e of c.expr) { if (e.t > t) break; if (t <= e.t + e.d) en = e.name; }
  if (ps.mv > .3 && ps.gait === 'run' && en === 'neutral') en = 'determined';
  for (const l of c.layers) if (t >= l.t0 && t <= l.t1) { const m = { wave: 'happy', cheer: 'happy', laugh: 'laugh', cry: 'sad', facepalm: 'bored', panic: 'panic', stomp: 'angry', shake_head: 'deadpan', think: 'confused', dance: 'happy', stretch: 'sleepy' }[l.kind]; if (m && !c.expr.some(e => e.t >= l.t0 - .1 && e.t <= l.t1)) en = m; }
  s3FaceSet(Wd, c, S3_EXPR[en] || S3_EXPR.neutral, t, c.layers.some(l => l.kind === 'talk' && t >= l.t0 && t <= l.t1));
}
function s3FaceSet(Wd, c, E_, t, talking) {
  const F = c.rig.face, per = Wd.per;
  const bp = per(3.1 + c.ph * 2.4), bu = frac(t / bp + c.ph * 3.7), blink = bu < .14 / bp ? Math.sin(Math.PI * bu * bp / .14) : 0;
  const closed = E_.closed && !talking ? 1 : 0;
  const lid = clamp(Math.max(E_.lid || 0, blink * .95));
  F.eyes.forEach((eg, k) => { eg.visible = !closed; eg.scale.set(E_.e, E_.e * Math.max(.08, 1 - lid), 1); eg.position.y = .035 - lid * .03; F.hl[k].visible = lid < .6; });
  F.caret.forEach(cg => { cg.visible = !!closed; });
  F.brow.forEach((b, k) => { const sd = k ? -1 : 1; b.rotation.z = -sd * (E_.bl || 0) * D2R; b.position.y = .15 + (E_.by || 0) + (k === 0 ? (E_.ba || 0) : 0); });
  let mk = E_.m, open = 0;
  if (talking) {
    const ws = s3Words(); let lo = 0, hi = ws.length - 1, k = -1; while (lo <= hi) { const m = (lo + hi) >> 1; if (ws[m].s <= t) { k = m; lo = m + 1; } else hi = m - 1; }
    const w = ws[k]; if (w && t <= w.e + .02) { const u = (t - w.s) / Math.max(.06, w.e - w.s); open = Math.sin(Math.PI * clamp(u)) * (.55 + .45 * ((s3hash(w.w) % 100) / 100)) * (.75 + .25 * Math.sin(TAU * 7 * t)); }
    else if (!ws.length) open = .5 + .5 * Math.sin(TAU * 4.3 * t + c.ph * 9);
    if (open > .15) mk = 'open';
  }
  for (const n in F.mouths) F.mouths[n].visible = n === mk;
  const ms = E_.ms || 1;
  if (mk === 'open') F.mouths.open.scale.set(.11 * (talking ? .9 : ms), .09 * (talking ? Math.max(.25, open * 1.3) : ms), 1);
  else F.mouths[mk].scale.x = (mk === 'flat' ? .12 : mk === 'o' ? .075 : mk === 'grin' ? .17 : mk === 'smile' ? .16 : F.mouths[mk].scale.x) * (mk === 'flat' || mk === 'o' ? ms : 1);
  F.blush.forEach(b => { b.visible = !!E_.blush; });
}
function s3ApplyCreature(Wd, c, t) {
  const R = c.rig, ps = s3PosAt(c, t), per = Wd.per, ph = c.ph;
  const gy = Wd.groundY(ps.x, ps.z);
  R.root.position.set(ps.x, gy + ps.y, ps.z); R.root.rotation.y = ps.yaw;
  const held = s3Held(c, t);
  if (c.kind === 'bird') {
    const fly = ps.y > .05 || (ps.m && ps.m.fly), wf = fly ? 1 : 0, mv = ps.mv;
    const flap = fly ? Math.sin(TAU * t / per(.32)) : 0;
    R.wings.forEach((wg, k) => { const sd = k ? -1 : 1; wg.rotation.z = sd * (fly ? 50 * flap * D2R + .2 : -.15); wg.rotation.y = fly ? 0 : sd * -.25; });
    R.torso.rotation.x = fly ? -.12 : mv * .1; R.torso.rotation.z = !fly && mv > .05 ? .14 * Math.sin(TAU * ps.d / .28) : 0;
    R.torso.position.y = .3 + (!fly && mv > .05 ? .025 * Math.abs(Math.sin(TAU * ps.d / .28)) : .006 * Math.sin(TAU * t / per(1.7) + ph));
    R.legs.forEach((lg, k) => { lg.visible = !fly || ps.y < .3; lg.rotation.x = !fly && mv > .05 ? .5 * Math.sin(TAU * ps.d / .56 + k * Math.PI) : 0; });
    R.head.rotation.y = .5 * Math.sin(TAU * t / per(3.7) + ph * 5) * Math.sin(TAU * t / per(2.3)); R.head.rotation.x = !fly && mv > .05 ? .25 * Math.sin(TAU * ps.d / .28) : 0;
    let lk = null; for (const l of c.looks) if (t >= l.t0 && t <= l.t1) lk = l;
    if (lk && lk.tg) R.head.rotation.y = clamp(wrapA(Math.atan2(lk.tg.p[0] - ps.x, lk.tg.p[1] - ps.z) - ps.yaw), -1.3, 1.3);
    for (const l of c.layers) if (t >= l.t0 && t <= l.t1) { if (l.kind === 'nod' || l.kind === 'talk' || l.kind === 'laugh') R.head.rotation.x = .3 * Math.max(0, Math.sin(TAU * 2.5 * (t - l.t0))); if (l.kind === 'jump' || l.kind === 'cheer' || l.kind === 'wave') R.wings.forEach((wg, k) => { wg.rotation.z = (k ? -1 : 1) * (.6 + .5 * Math.sin(TAU * 4 * (t - l.t0))); }); }
    const item = held.R || held.both;
    const key = 'beak:' + (item || ''); if (R.heldK !== key) { if (R.heldG) R.heldG.visible = false; R.heldK = key; R.heldG = null; if (item) { R.heldG = R.propG[key] || (R.propG[key] = (() => { const g = s3Prop(Wd.K, item, { scale: .6 }); g.rotation.y = Math.PI / 2; g.position.set(-.18, -.06, .2); R.head.add(g); return g; })()); R.heldG.visible = true; } }
  } else {
    const L = R.L, sl = c.post.length ? s3PostAt(c, t) : null, sleep = sl && (sl.kind === 'lie' || sl.kind === 'sit'), mv = ps.mv;
    const br = Math.sin(TAU * t / per(2.6) + ph * 4);
    R.torso.scale.set(1, 1 + .03 * br, 1);
    if (sleep) { R.torso.position.y = .14 * L; R.torso.rotation.x = 0; R.legs.forEach(lg => { lg.rotation.x = Math.PI / 2 * (lg.position.z > 0 ? -1 : 1); lg.scale.y = .5; }); R.head.rotation.set(.35, .5, .2); R.tail.forEach((tg, i) => { tg.rotation.y = .9; tg.rotation.x = .1; }); R.eyes.forEach(e => e.scale.y = .012); }
    else { R.torso.position.y = .26 * L; R.legs.forEach((lg, i) => { lg.scale.y = 1; lg.rotation.x = mv > .05 ? .55 * Math.sin(TAU * ps.d / .5 + (i === 0 || i === 3 ? 0 : Math.PI)) : 0; }); R.head.rotation.set(0, .4 * Math.sin(TAU * t / per(4.1) + ph * 3), 0);
      R.eyes.forEach(e => { const bp = per(3.4), bu = frac(t / bp + ph); e.scale.y = bu < .04 ? .012 : .07; }); R.tail.forEach((tg, i) => { tg.rotation.x = -.5 + .1 * i; tg.rotation.y = .25 * Math.sin(TAU * t / per(2.2) - i * .6 + ph); }); }
    for (const l of c.layers) if (t >= l.t0 - .2 && t <= l.t1 + .2) { const e = S3_ENV(t, l.t0, l.t1, .2, .3); if (l.kind === 'wag') R.tail.forEach((tg, i) => { tg.rotation.y += e * .7 * Math.sin(TAU * 3 * (t - l.t0) - i * .7); }); if (l.kind === 'stretch') { R.torso.rotation.x = e * .3; R.head.rotation.x = -e * .3; } if (l.kind === 'look' || l.kind === 'talk') R.head.rotation.x = -.2 * e; }
  }
}

// ---------- shots ----------
const S3_SHOT = {
  wide: { fh: 9, fov: 52, el: 24, ty: .45, up: .17 }, establishing: 'wide', drone: 'wide', aerial: 'wide', long: 'wide', ws: 'wide',
  full: { fh: 3.4, fov: 46, el: 14, ty: .5, mw: 3.1 }, fullbody: 'full', fs: 'full', two_shot: 'medium', twoshot: 'medium', group: 'full',
  medium: { fh: 2.0, fov: 40, el: 9, ty: .72, mw: 2.25 }, mid: 'medium', ms: 'medium', waist: 'medium',
  close: { fh: 1.08, fov: 34, el: 5, ty: .86, mw: 1.35 }, closeup: 'close', cu: 'close', face: 'close', reaction: 'close', punch: 'close', extreme: 'close',
  over_shoulder: { fh: 2.2, fov: 40, el: 8, ty: .8, mw: 2.4 }, overshoulder: 'over_shoulder', ots: 'over_shoulder', pov: 'over_shoulder',
  top_down: { fh: 11, fov: 45, el: 74, ty: 0 }, topdown: 'top_down', overhead: 'top_down', birdseye: 'top_down',
  tracking: { fh: 3.0, fov: 46, el: 15, ty: .55, mw: 3.4 }, follow: 'tracking', track: 'tracking',
  insert: { fh: 1.0, fov: 34, el: 28, ty: 0, mw: 1.1 }, detail: 'insert', object: 'insert',
  iso: { fh: 8.5, fov: 30, el: 32, ty: 0 }, diorama: 'iso',
};
const s3ShotType = s => { let k = s3n(s); if (S3_SHOT[k] && typeof S3_SHOT[k] === 'string') k = S3_SHOT[k]; return S3_SHOT[k] ? k : null; };
const S3_MOVES = ['glide', 'push', 'pull', 'orbit', 'static', 'handheld', 'drone', 'rise', 'snap', 'follow', 'pan'];
const s3Move_ = s => { const k = s3n(s); const m = { dolly: 'push', dollyin: 'push', pushin: 'push', zoomin: 'push', zoom: 'push', dollyout: 'pull', pullback: 'pull', zoomout: 'pull', reveal: 'pull', truck: 'glide', slide: 'glide', track: 'glide', tracking: 'glide', crane: 'rise', lift: 'rise', still: 'static', locked: 'static', shaky: 'handheld', snapzoom: 'snap', punchin: 'snap', whip: 'snap', aerial: 'drone', circle: 'orbit', arc: 'orbit' }[k] || k; return S3_MOVES.includes(m) ? m : null; };
function s3ShotList(v) {
  let shots = asArr(v.shots).filter(x => x && (typeof x === 'object' || typeof x === 'string')).map(x => typeof x === 'string' ? { shot: x } : x);
  if (!shots.length && (v.shot || v.subject || v.camera)) shots = [{ shot: v.shot, subject: v.subject, camera: v.camera, angle: v.angle }];
  return shots;
}
function s3ShotTimes(s, shots) {
  if (!shots.length) return [];
  const beats = (s.sc.phrases || []).map(p => p.start);
  const n = shots.length, dur = s.b - s.a;
  return shots.map((sh, i) => {
    if (i === 0) return 0;
    const at = typeof sh.at === 'number' ? sh.at : typeof sh.time === 'number' ? sh.time : s3Cue(s, sh.cue);
    if (at != null) return clamp(at, 0, dur);
    if (beats.length === n) return beats[i];
    return dur * i / n;
  });
}
// planner: one shot per sentence (long sentences split), framing chosen from what the sentence mentions
function s3PlanShots(Wd, s) {
  const v = s.spec.visual, base = s.a, dur = s.b - s.a, out = [];
  let shots = s3ShotList(v);
  const scIdx = Wd.chain.scenes.indexOf(s), first = scIdx === 0;
  const prevShots = scIdx > 0 ? (Wd.chain.scenes[scIdx - 1].s3shots || []) : [];
  if (!shots.length) {
    const ph = (s.sc.phrases || []).filter(p => p.end > p.start);
    const segs = [];
    if (!ph.length) segs.push({ a: 0, b: dur, text: s.spec.say || '' });
    ph.forEach((p, i) => { const a = i === 0 ? 0 : p.start - .05, b = i + 1 < ph.length ? ph[i + 1].start - .05 : dur; if (b - a > 3.2) { const m = (a + b) / 2; segs.push({ a, b: m, text: p.text }, { a: m, b, text: p.text, second: true }); } else segs.push({ a, b, text: p.text }); });
    shots = segs.map(g => ({ _auto: true, at: g.a, text: g.text, second: g.second }));
  }
  const times = shots.some(x => x._auto) ? shots.map(x => x.at) : s3ShotTimes(s, shots);
  const isLoop = !!Wd.loopP;
  shots.forEach((sh, i) => {
    const t0 = base + times[i], t1 = base + (i + 1 < shots.length ? times[i + 1] : dur + T);
    const rr = rng(s3hash(`${s.i}:${i}:${Wd.seed}`));
    let type = s3ShotType(sh.shot || sh.type || sh.size || sh.framing);
    let move = s3Move_(sh.camera || sh.move || sh.motion);
    let subj = sh.subject ?? sh.on ?? sh.target ?? sh.who ?? sh.focus;
    const text = String(sh.text || (!sh._auto && i === 0 ? s.spec.say || '' : ''));
    // subjects: named, else the people acting in this shot, else names/places in the sentence, else the hero
    let subs = [];
    if (subj != null) subs = asArr(subj).map(x => s3SubjOf(Wd, x, t0)).filter(Boolean);
    if (!subs.length) {
      const acts = asArr(sh.actions || sh.action).map(a => s3Act(a, Wd)).filter(Boolean);
      acts.forEach(a => s3WhoList(Wd, a.who, null).forEach(c => { if (!c.extra && !subs.some(x => x.c === c)) subs.push({ c }); }));
      if (!subs.length && text) {
        const words = text.toLowerCase().split(/[^a-z0-9']+/).map(s3n);
        Wd.chars.forEach(c => { if (!c.extra && c.key && words.includes(c.key)) subs.push({ c }); });
        if (!subs.length) { const pl = Wd.placeList.find(p => words.includes(s3n(p.name)) || p.aliases.some(a => a.length > 3 && words.includes(a))); if (pl && pl.kind !== 'street') subs.push({ place: pl, mentioned: true }); }
      }
      if (!subs.length && sh._auto && sh.second && out.length) subs = out[out.length - 1].subs;
      if (!subs.length) { const act = (Wd.chars.filter(c => !c.extra && (c.moves.some(m => m.t0 < t1 && m.t0 + m.T > t0) || c.layers.some(l => l.t0 < t1 && l.t1 > t0)))); subs = act.length ? act.slice(0, 2).map(c => ({ c })) : (Wd.hero ? [{ c: Wd.hero }] : [{ place: Wd.placeList[0] }]); }
    }
    if (!type) {
      const prev = out.length ? out[out.length - 1] : prevShots[prevShots.length - 1];
      const words = text.trim().split(/\s+/).filter(Boolean);
      const punch = /[!]$/.test(text.trim()) || (words.length && words.length <= 5 && !sh.second) || /\bexcept\b|\bbut\b.*\bme\b/i.test(text);
      const moving = subs.some(x => x.c && x.c.moves.some(m => m.t0 < t1 - .3 && m.t0 + m.T > t0 + .3 && m.cv.len > 2));
      if (isLoop) type = 'iso';
      else if (first && i === 0) type = 'medium';
      else if (subs.some(x => x.place)) type = 'wide';
      else if (punch && !(prev && prev.type === 'close') && !sh.second) type = 'close';
      else if (moving) type = 'tracking';
      else if (subs.length >= 2) type = prev && prev.type === 'medium' ? 'full' : 'medium';
      else { const mix = ['full', 'medium', 'wide', 'medium', 'full']; type = mix[(s.i + i) % mix.length]; if (prev && prev.type === type) type = type === 'medium' ? 'full' : 'medium'; }
    }
    if (!move) move = isLoop ? 'orbit' : type === 'wide' ? (rr() < .5 ? 'drone' : 'glide') : type === 'close' ? (sh._auto && /[!]$/.test(text.trim()) ? 'snap' : 'push') : type === 'tracking' ? 'follow' : type === 'top_down' ? 'rise' : ['glide', 'push', 'orbit', 'glide'][(s.i * 3 + i) % 4];
    const side = sh.side != null ? (s3n(sh.side) === 'left' || +sh.side < 0 ? -1 : 1) : ((s.i + i) % 2 ? 1 : -1);
    let ang = null; const an = s3n(sh.angle);
    if (an) ang = { front: 0, frontal: 0, side: 75, profile: 80, left: 70, right: -70, back: 180, behind: 180, threequarter: 35, low: 0, high: 0 }[an] ?? (Number.isFinite(+sh.angle) ? +sh.angle : null);
    out.push({ t0, t1, type, move, subs, explicitSubj: subj != null, side, ang, low: an === 'low', high: an === 'high', zoom: s3num(sh.zoom, 1), fov: sh.fov != null ? s3num(sh.fov, null) : null, glide: sh.transition === 'glide' || sh.glide === true || s3n(sh.camera) === 'glideto', height: sh.height, lookAt: sh.look_at ?? sh.lookAt });
  });
  return out;
}
function s3SubjOf(Wd, x, t) {
  const k = s3n(x);
  if (!k) return null;
  if (['everyone', 'everybody', 'crowd', 'all', 'people', 'town', 'them'].includes(k)) { const pl = Wd.places.plaza || Wd.places.room || Wd.placeList[0]; return { place: pl, crowd: true }; }
  const c = Wd.byName.get(k) || Wd.chars.find(c2 => c2.key && !c2.extra && (c2.key.startsWith(k) || k.startsWith(c2.key)));
  if (c) return { c };
  if (['me', 'i', 'hero', 'narrator'].includes(k) && Wd.hero) return { c: Wd.hero };
  const tg = s3Target(Wd, x, null, t);
  if (tg && tg.place) return { place: tg.place };
  if (tg) return { pt: tg.p };
  return Wd.hero ? { c: Wd.hero } : null;
}
// smoothed (low-passed) subject position: averaged over ±0.6 s, so the camera glides instead of jittering
function s3SmPos(c, t) {
  // never smooth across a teleport (a cut): clamp the window to the stretch between jumps
  let lo = -1e9, hi = 1e9; for (const m of c.moves) if (m.tp) { if (m.t0 + m.T <= t) lo = Math.max(lo, m.t0 + m.T); else if (m.t0 > t) hi = Math.min(hi, m.t0); else { lo = hi = m.t0 + m.T; } }
  let x = 0, z = 0, y = 0; for (let k = -3; k <= 3; k++) { const q = s3PosAt(c, clamp(t + k * .2, lo, hi)); x += q.x; z += q.z; y += q.y; } return { x: x / 7, z: z / 7, y: y / 7 };
}
function s3CamPose(Wd, sh, t, aspect) {
  const T3 = Wd.T3, P_ = S3_SHOT[sh.type] || S3_SHOT.medium;
  const dur = Math.max(.5, sh.t1 - sh.t0), p = clamp((t - sh.t0) / dur), e = lerp(p, E.inOutSine(p), .55);
  let fh = P_.fh, fov = sh.fov || P_.fov, el = P_.el, az = 0;
  const pts = [];
  let tgt = new T3.Vector3(), anchorYaw = null, hmax = 1.8;
  sh.subs.forEach(sb => {
    if (sb.c) { const q = s3SmPos(sb.c, t), h = sb.c.rig.height, gy = Wd.groundY(q.x, q.z); pts.push({ x: q.x, z: q.z, y: gy + q.y, h, c: sb.c }); hmax = Math.max(hmax * 0, h); }
    else if (sb.place) pts.push({ x: sb.place.p[0], z: sb.place.p[1], y: sb.place.y || 0, h: 1.8, place: sb.place });
    else if (sb.pt) pts.push({ x: sb.pt[0], z: sb.pt[1], y: 0, h: 1.2 });
  });
  if (!pts.length) pts.push({ x: Wd.home[0], z: Wd.home[1], y: 0, h: 1.8 });
  let cx = 0, cz = 0, cy = 0, hh = 0; pts.forEach(q => { cx += q.x; cz += q.z; cy += q.y; hh += q.h; }); cx /= pts.length; cz /= pts.length; cy /= pts.length; hh /= pts.length;
  const spread = Math.max(...pts.map(q => Math.hypot(q.x - cx, q.z - cz)));
  const persons = pts.filter(q => q.c);
  if (persons.length && sh.type !== 'wide' && sh.type !== 'top_down' && sh.type !== 'iso') fh *= clamp(hh / 1.87, .45, 1.3);
  if (pts.some(q => q.place) && (sh.type === 'wide' || sh.type === 'iso')) fh = Math.max(fh, pts.find(q => q.place).place.r * 1.7);
  if (sh.type === 'iso' && Wd.room) { const pw = Wd.room.w * Math.cos(.62) + Wd.room.d * Math.sin(.62); fh = Math.max(Math.max(Wd.room.w, Wd.room.d) * 1.05, pw * 1.12 / aspect); }
  // groups: the frame must hold everyone across its (narrow, in vertical) width
  if (pts.length > 1) fh = Math.max(fh, (2 * spread + 1.3) / aspect * 1.05, sh.type === 'close' ? 1.6 : 0);
  // vertical frames are narrow: chunky characters need a minimum frame WIDTH, not just height
  if (P_.mw && aspect < 1) fh = Math.max(fh, P_.mw * (persons.length ? clamp(hh / 1.87, .6, 1.3) : 1) / aspect);
  fh = fh / (sh.zoom || 1) * (sh._wideK || 1);   // _wideK: composition re-solve (wider)
  // people: eyes sit ~38% from the top of the frame (above the caption band); wide: look a little high so the ground does not fill the frame
  let ty = hh * P_.ty;
  if (persons.length && P_.mw && aspect < 1) ty = Math.min(hh * .9 - .12 * fh, hh * P_.ty + (fh - P_.fh) * .25);
  if (P_.up && aspect < 1) ty += P_.up * fh;
  if (sh.type === 'iso' && Wd.room && !sh.explicitSubj) { cx = 0; cz = 0; cy = aspect < 1 ? .9 : 0; }
  tgt.set(cx, cy + (sh.type === 'iso' ? .6 : sh.type === 'insert' ? .9 : ty), cz);
  // facing used for the azimuth: the main person's yaw at the start of the shot (stable through the shot)
  const main = persons[0] ? persons[0].c : null;
  if (main) { const q0 = s3PosAt(main, sh.t0 + .3), qm = s3PosAt(main, (sh.t0 + sh.t1) / 2); anchorYaw = q0.yaw; if (qm.mv > .2 || q0.mv > .2) { const q1 = s3PosAt(main, Math.max(sh.t0, sh.t1 - .3)); const dx = q1.x - q0.x, dz = q1.z - q0.z; if (Math.hypot(dx, dz) > .5) anchorYaw = Math.atan2(dx, dz) + sh.side * 12 * D2R; } if (persons.length > 1) { const o = persons[1]; anchorYaw = Math.atan2(o.x - persons[0].x, o.z - persons[0].z) + Math.PI / 2 * (sh.side > 0 ? 1 : -1); let fx = 0, fz = 0; persons.forEach(pp => { const y = s3PosAt(pp.c, sh.t0 + .3).yaw; fx += Math.sin(y); fz += Math.cos(y); }); if (Math.hypot(fx, fz) > .3 && fx * Math.sin(anchorYaw) + fz * Math.cos(anchorYaw) < 0) anchorYaw += Math.PI; } }
  const pl = pts.find(q => q.place);
  if (sh.ang != null && main) az = anchorYaw + sh.ang * D2R * (sh.ang === 0 || sh.ang === 180 ? 1 : 1);
  else if (pl && (!main || sh.type === 'wide')) az = (pl.place.view ?? 0) + sh.side * 18 * D2R;
  else if (main) az = anchorYaw + sh.side * (persons.length > 1 ? 18 : 32) * D2R;
  else az = (Wd.homeYaw || 0) + sh.side * .4;
  if (sh.type === 'tracking' && main) { const q = s3PosAt(main, t); if (q.mv > .2) az = lerpA(az, q.yaw + sh.side * 62 * D2R, .8); }
  if (sh.type === 'iso') az = (Wd.room ? .62 : az);
  az += sh._azOff || 0; el += sh._elAdd || 0;
  if (sh.low) el = 2; if (sh.high) el += 22; if (sh.height != null && Number.isFinite(+sh.height)) el = +sh.height;
  // camera move over the shot
  const mv = sh.move;
  let dk = 1;
  if (mv === 'glide' || mv === 'follow' || mv === 'pan') az += sh.side * (-8 + 16 * e) * D2R;
  else if (mv === 'push') dk = lerp(1.13, .9, e);
  else if (mv === 'pull') dk = lerp(.9, 1.15, e);
  else if (mv === 'orbit') { if (Wd.loopP) az += 9 * D2R * Math.sin(TAU * t / Wd.loopP); else az += sh.side * (-14 + 28 * e) * D2R; }
  else if (mv === 'drone') { el += 10; az += sh.side * (-10 + 20 * e) * D2R; dk = lerp(1.08, .96, e); }
  else if (mv === 'rise') el += lerp(-5, 8, e);
  else if (mv === 'static') az += 1.2 * Math.sin(TAU * t / 7) * D2R;
  else if (mv === 'snap') { const k = E.outExpo(clamp((t - sh.t0) / .2)); dk = lerp(1.55, 1, k) * lerp(1, .95, e); }
  const dist = (fh / 2) / Math.tan(fov * D2R / 2) * dk;
  const ce = Math.cos(el * D2R);
  const pos = new T3.Vector3(tgt.x + Math.sin(az) * ce * dist, tgt.y + Math.sin(el * D2R) * dist, tgt.z + Math.cos(az) * ce * dist);
  if (mv === 'handheld') { const n = (a, b) => Math.sin(TAU * t * a + b) * .6 + Math.sin(TAU * t * a * 2.3 + b * 2) * .4; pos.x += .05 * n(.31, 1); pos.y += .04 * n(.27, 2); tgt.x += .03 * n(.23, 3); tgt.y += .03 * n(.37, 4); }
  if (sh.type === 'over_shoulder' && persons.length) {
    const A = persons[0], Bp = persons[1] || (sh.lookAt ? (() => { const tg2 = s3Target(Wd, sh.lookAt, A.c, t); return tg2 ? { x: tg2.p[0], z: tg2.p[1], y: 0, h: 1.8 } : null; })() : null);
    const fy = Bp ? Math.atan2(Bp.x - A.x, Bp.z - A.z) : s3PosAt(A.c, t).yaw, rgt = [Math.cos(fy), -Math.sin(fy)];
    pos.set(A.x - Math.sin(fy) * 1.6 + rgt[0] * .78 * sh.side * -1, A.y + A.h * 1.0, A.z - Math.cos(fy) * 1.6 + rgt[1] * .78 * sh.side * -1);
    tgt.set(Bp ? Bp.x : A.x + Math.sin(fy) * 3, (Bp ? Bp.y + Bp.h * .82 : A.h * .8), Bp ? Bp.z : A.z + Math.cos(fy) * 3);
  }
  return { pos, tgt, fov, fh };
}
function s3Collide(Wd, pos, tgt) {
  // never inside a building: slide the camera toward the subject until it is outside every box (+margin)
  for (let it = 0; it < 4; it++) {
    let hit = false;
    for (const b of Wd.solids) {
      const m = .35;
      if (pos.x > b.min.x - m && pos.x < b.max.x + m && pos.y > b.min.y - m && pos.y < b.max.y + m && pos.z > b.min.z - m && pos.z < b.max.z + m) {
        if (pos.y > b.max.y - 1 && pos.y < b.max.y + m + 1.5) { pos.y = b.max.y + m + .05; hit = true; continue; }
        // otherwise leave it: the building is an occluder and is hidden while the lens is inside it (sliding in made giant close-ups)
      }
    }
    if (!hit) break;
  }
  if (pos.y < .35) pos.y = .35;
}

// ---------- SFX events (same shape as rig2d's: {t (video seconds), name, gain, dur?, kind, scene}; read by engine/sfx.py) ----------
function s3SfxEvents() {
  const out = [];
  if (S3.err || !window.THREE) return out;
  const push = (t, name, gain, kind, extra = {}) => { const s = SCN.find(x => t >= x.a - 1e-6 && t < x.b + 1e-6) || SCN[SCN.length - 1]; out.push({ t: +(t + OFFSET).toFixed(4), name, gain, kind, scene: s.i, ...extra }); };
  s3Chains().forEach(chain => {
    let Wd; try { Wd = s3World(chain); } catch (e) { return; }
    const A = chain.scenes[0].a, B = chain.scenes[chain.scenes.length - 1].b, inChain = t => t >= A && t < B - .05;
    const shots = chain.scenes.flatMap(s => s.s3shots || []);
    const shotAt = t => { let r = null; for (const sh of shots) if (t >= sh.t0 - 1e-6) r = sh; return r; };
    const surface = (x, z) => Wd.kind !== 'town' ? (Wd.room && Wd.room.kind === 'kitchen' ? 'tile' : 'wood') : Math.abs(z) < 3.06 ? 'asphalt' : (Math.abs(z) < 5.3 || (Math.abs(x) < 7.5 && z < -5 && z > -14.8)) ? 'stone' : 'grass';
    // beds: crowd murmur while a town has extras, rain/snow
    if (Wd.kind === 'town' && (Wd.extras || []).length) { push(A, 'crowd_murmur', .22, 'crowd', { dur: +(B - A).toFixed(3) }); push(B - .05, '_crowd_off', 0, 'crowd_off'); }
    if (Wd.set.weather === 'rain' || Wd.set.weather === 'snow') push(A, Wd.set.weather === 'rain' ? 'rain' : 'wind', .3, 'weather', { dur: +(B - A).toFixed(3) });
    // the passing car
    (Wd.vehicles || []).forEach(v => { for (let k = Math.floor((A - OFFSET) / v.P) - 1; ; k++) { const t = (.5 - v.ph + k) * v.P - .45; if (t > B) break; if (inChain(t)) push(t, 'whoosh', .3, 'vehicle', { dur: 1.6 }); } });
    Wd.chars.forEach(c => {
      if (c.extra) return;
      const isSubj = t => { const sh = shotAt(t); return !!(sh && sh.subs.some(x => x.c === c)); };
      c.moves.forEach(m => {
        if (m.tp) return;
        if (m.fly || c.kind === 'bird') { if (inChain(m.t0)) push(m.t0, 'swish_small', .35, 'bird', { who: c.name }); if (inChain(m.t0 + m.T)) push(m.t0 + m.T - .05, 'land', .25, 'bird', { who: c.name }); return; }
        if (c.kind !== 'person') return;
        // footsteps exactly where the gait plants a foot (phase crossings), only while the character is on screen as a subject
        let prev = null;
        for (let t = m.t0; t <= m.t0 + m.T; t += 1 / 60) {
          const q = s3PosAt(c, t), k = Math.floor(2 * (q.d / Math.max(.1, m.C) + c.ph));
          if (prev != null && k !== prev && inChain(t) && isSubj(t)) { const sf = surface(q.x, q.z); push(t, m.gait === 'run' || sf === 'stone' || sf === 'asphalt' || sf === 'tile' ? 'footstep_hard' : 'footstep_soft', m.gait === 'run' ? .5 : m.gait === 'sneak' ? .18 : .32, 'footstep', { surface: sf, who: c.name }); }
          prev = k;
        }
        // arriving at a shop / home / hall door
        const end = s3PosAt(c, m.t0 + m.T), pl = Wd.placeList.find(p => /shop|home|hall/.test(p.kind || '') && Math.hypot(p.p[0] - end.x, p.p[1] - end.z) < 1.2);
        if (pl && inChain(m.t0 + m.T)) push(m.t0 + m.T + .1, 'thud', .22, 'door', { place: pl.name });
      });
      c.post.forEach(p => { if ((p.kind === 'fall' || p.kind === 'fallback') && inChain(p.t + p.d * .8)) push(p.t + p.d * .8, 'thud', .7, 'impact', { who: c.name }); });
      c.layers.forEach(l => { if (l.kind === 'jump' && inChain(l.t0)) push(l.t0, 'jump', .45, 'impact', { who: c.name }); });
      c.props.forEach(p => { if (p.item === null && p.slot === 'R' && p.t > A && inChain(p.t)) push(p.t + .25, 'thud', .3, 'impact', { who: c.name, what: 'drop' }); });
    });
  });
  return out.sort((a, b) => a.t - b.t);
}

// ---------- composition check (per shot): subject inside the safe area, facing the lens, nothing covering the face ----------
function s3Comp(Wd, sh, tt, aspect, tcam) {
  const V = Wd.T3.Vector3, v = new V(), cp = s3CamPose(Wd, sh, tt, aspect); s3Collide(Wd, cp.pos, cp.tgt);
  tcam.fov = cp.fov; tcam.aspect = aspect; tcam.near = .1; tcam.far = 400; tcam.position.copy(cp.pos); tcam.up.set(0, 1, 0); tcam.lookAt(cp.tgt); tcam.updateProjectionMatrix(); tcam.updateMatrixWorld();
  const xr = aspect < 1 ? .7 : .85, right = new V().setFromMatrixColumn(tcam.matrixWorld, 0);
  const persons = sh.subs.filter(x => x.c).map(x => x.c);
  const noFace = sh.type === 'over_shoulder' || sh.type === 'top_down' || sh.type === 'wide' || sh.type === 'iso' || sh.type === 'insert' || (sh.ang != null && Math.abs(sh.ang) > 100);
  let frame = 0, face = 0, occ = 0;
  // over-the-shoulder: the near shoulder is meant to be cut; only the far subject must sit in the safe area
  for (const c of (sh.type === 'over_shoulder' ? persons.slice(1) : persons)) {
    const q = s3PosAt(c, tt), gy = Wd.groundY(q.x, q.z) + q.y, h = c.rig.height, hw = c.kind === 'person' ? .42 : .22;
    for (const [l, y] of [[0, h], [0, h * .82], [0, h * .5], [hw, h * .82], [-hw, h * .82], [hw, h * .5], [-hw, h * .5]]) { v.set(q.x + right.x * l, gy + y, q.z + right.z * l).project(tcam); if (v.z > 1 || Math.abs(v.x) > xr || v.y > .94 || v.y < -.92) frame++; }
    if (!noFace && c.kind === 'person') { const dy = Math.abs(wrapA(Math.atan2(cp.pos.x - q.x, cp.pos.z - q.z) - q.yaw)) * 180 / Math.PI; if (dy > 100) face += 1 + (dy - 100) / 30; }
    const fp = new V(q.x, gy + h * .82, q.z), d = fp.clone().sub(cp.pos), L2 = d.lengthSq() || 1;
    for (const o of Wd.chars) {
      if (o === c || persons.includes(o) || o.walker) continue;   // walkers in the way are hidden at render
      const p = s3PosAt(o, tt), oy = Wd.groundY(p.x, p.z) + p.y, u = ((p.x - cp.pos.x) * d.x + (oy + o.rig.height * .6 - cp.pos.y) * d.y + (p.z - cp.pos.z) * d.z) / L2;
      if (u > .02 && u < .95) { const px = cp.pos.x + d.x * u, py = cp.pos.y + d.y * u, pz = cp.pos.z + d.z * u; if (Math.hypot(px - p.x, pz - p.z) < .45 && py < oy + o.rig.height + .05) occ += o.extra ? .5 : 2; }
    }
  }
  // a named character right in front of the lens fills the frame (extras that close are hidden at render)
  for (const o of Wd.chars) { if (o.extra || persons.includes(o)) continue; const p = s3PosAt(o, tt); if (Math.hypot(p.x - cp.pos.x, p.z - cp.pos.z) < 1.8) { v.set(p.x, p.y + o.rig.height * .6, p.z).project(tcam); if (v.z < 1 && Math.abs(v.x) < 1.1 && Math.abs(v.y) < 1.1) occ += 2; } }
  return { frame, face, occ };
}

// segment a→b vs box: entry parameter in [0,1] or null (slab method)
function s3SegBox(a, b, box) {
  let t0 = 0, t1 = 1;
  for (const k of ['x', 'y', 'z']) {
    const d = b[k] - a[k];
    if (Math.abs(d) < 1e-9) { if (a[k] < box.min[k] || a[k] > box.max[k]) return null; continue; }
    let u0 = (box.min[k] - a[k]) / d, u1 = (box.max[k] - a[k]) / d; if (u0 > u1) [u0, u1] = [u1, u0];
    t0 = Math.max(t0, u0); t1 = Math.min(t1, u1); if (t0 > t1) return null;
  }
  return t0;
}
// ---------- the visual ----------
S.scene3d = (root, v, sc, ctx) => {
  root.classList.add('full');
  const s = SCN[ctx.id];
  const T3 = window.THREE;
  const fail = S3.err || (!T3 || !T3.BoxGeometry ? 'three.js not loaded' : null) || (!s3Renderer(T3) ? S3.err : null);
  if (fail) { s3warn(`scene ${ctx.id + 1}: ${fail}`); h('div', 'm3-err', root, esc('3D scene unavailable — ' + fail)); const st = h('div', 'statement', root, rich(v.caption || s.spec.say || '')); return lt => { setOp(st, E.outCubic(P(lt, 0, .4))); }; }
  s3Chains();
  const chain = s.s3chain; let Wd;
  try { Wd = s3World(chain); } catch (e) { console.error(e); s3warn('build failed: ' + e.message); h('div', 'm3-err', root, esc('3D scene failed: ' + e.message)); return () => { }; }
  const R = S3.renderer;
  const cv = h('canvas', 's3-cv', root), g2 = cv.getContext('2d'); cv.width = W; cv.height = H;
  const ov = h('div', 's3-ov', root);
  const top = v.caption ? h('div', 's3-top', ov, `<span>${rich(v.caption)}</span>`) : null;
  const cam = new T3.PerspectiveCamera(45, W / H, .1, 400);
  const shots = s.s3shots || [];
  S3.shotList.push(...shots.map((sh, k) => ({ scene: s.i, shot: k, t: (sh.t0 + Math.min(sh.t1, s.b) ) / 2 })));
  const stk = Wd.stickers.filter(x => x.t0 < s.b + T && x.t0 + x.dur > s.a).map(x => {
    const el = x.style === 'card' ? h('div', 's3-card', ov, `<span>${esc(x.text)}</span>`) : x.style === 'bubble' ? h('div', 's3-bub', ov, esc(x.text)) : h('div', 's3-stk' + (x.color === 'yellow' || /\?|!/.test(x.text) ? ' y' : ''), ov, esc(x.text));
    return { x, el, rot: ((s3hash(x.text + x.t0) % 13) - 6) };
  });
  const aspect = W / H, vtmp = new T3.Vector3();
  // per shot (once, so the camera never jumps mid-shot): swing the azimuth until the lens is outside buildings with a clear view
  // per shot (once, so the camera never jumps mid-shot): solve azimuth / height / width so the lens is outside buildings with
  // a clear view AND the composition passes (subject in the safe area, facing the lens, face uncovered). Deterministic search order.
  const tcam = new T3.PerspectiveCamera(45, aspect, .1, 400);
  function pickAz(sh, k) {
    if (sh._azOff != null) return;
    const person = sh.subs.some(x => x.c) && sh.type !== 'wide' && sh.type !== 'top_down';
    const cands = (person ? [0, 30, -30, 55, -55, 85, -85, 115, -115] : [0, 30, -30, 60, -60, 95, -95, 135, -135, 180]).map(d => d * D2R * (sh.side || 1));
    const vars = sh.type === 'iso' ? [[0, 1]] : [[0, 1], [12, 1], [0, 1.25], [14, 1.35]];
    let best = null, bs = 1e9;
    search: for (let vi = 0; vi < vars.length; vi++) for (const off of cands) {
      sh._azOff = off; sh._elAdd = vars[vi][0]; sh._wideK = vars[vi][1];
      let sc = Math.abs(off) * .02 + vi * .35, F = 0, Fa = 0, O = 0;
      for (const u of [.04, .5, .96]) {
        const tt = sh.t0 + (sh.t1 - sh.t0) * u, cp = s3CamPose(Wd, sh, tt, aspect);
        for (const b of Wd.solids) {
          const m = .3;
          if (cp.pos.x > b.min.x - m && cp.pos.x < b.max.x + m && cp.pos.z > b.min.z - m && cp.pos.z < b.max.z + m && cp.pos.y < b.max.y + m) sc += 6;
          else { const tq = s3SegBox(cp.pos, cp.tgt, b); if (tq != null && tq < .9) sc += b.max.y > 2.6 ? 3 : 1; }
        }
        const cm = s3Comp(Wd, sh, tt, aspect, tcam); F += cm.frame; Fa += cm.face; O += cm.occ;
      }
      sc += F * 1.2 + Fa * 3 + O * 2;
      if (sc < bs - 1e-9) { bs = sc; best = { off, vi, F, Fa, O, sc }; }
      if (sc < .7 + vi * .35) break search;
    }
    sh._azOff = best.off; sh._elAdd = vars[best.vi][0]; sh._wideK = vars[best.vi][1];
    const rep = { scene: s.i, shot: k, type: sh.type, subject: sh.subs.map(x => x.c ? x.c.name : x.place ? x.place.name : 'point').join('+'), t0: +sh.t0.toFixed(2),
      score: +best.sc.toFixed(2), outOfSafeArea: best.F, facingAway: +best.Fa.toFixed(2), occluded: +best.O.toFixed(2), az: Math.round(best.off / D2R), higher: vars[best.vi][0], wider: vars[best.vi][1],
      ok: best.F === 0 && best.Fa === 0 && best.O < 2 };
    S3.comp.push(rep);
    if (S3_DEBUG) { console.log('[scene3d] composition', JSON.stringify(rep)); if (!rep.ok) (window.__errors || []).push(`scene3d composition: scene ${s.i + 1} shot ${k + 1} (${rep.type} ${rep.subject}) safe-area misses ${rep.outOfSafeArea}, facing ${rep.facingAway}, occluded ${rep.occluded}`); }
  }
  function camAt(t) {
    let k = 0; for (let i = 0; i < shots.length; i++) if (t >= shots[i].t0 - 1e-6) k = i;
    const sh = shots[k]; if (!sh) return { pos: new T3.Vector3(0, 6, 12), tgt: new T3.Vector3(0, 1, 0), fov: 45 };
    pickAz(sh, k); if (k > 0) pickAz(shots[k - 1], k - 1);
    let cp = s3CamPose(Wd, sh, t, aspect);
    const prev = k > 0 ? shots[k - 1] : null;
    if (sh.glide && prev) { const g = Math.min(1.1, (sh.t1 - sh.t0) * .6), u = (t - sh.t0) / g; if (u < 1) { const pp = s3CamPose(Wd, prev, sh.t0, aspect), w = E.inOutCubic(clamp(u)); cp = { pos: pp.pos.lerp(cp.pos, w), tgt: pp.tgt.lerp(cp.tgt, w), fov: lerp(pp.fov, cp.fov, w), fh: lerp(pp.fh, cp.fh, w) }; } }
    s3Collide(Wd, cp.pos, cp.tgt);
    cp.sh = sh;
    return cp;
  }
  function render(t) {
    const cp = camAt(t);
    cam.fov = cp.fov; cam.aspect = aspect; cam.position.copy(cp.pos); cam.up.set(0, 1, 0); cam.lookAt(cp.tgt); cam.near = .1; cam.far = 400; cam.updateProjectionMatrix(); cam.updateMatrixWorld();
    Wd.chars.forEach(c => { if (c.kind === 'person') s3ApplyPerson(Wd, c, t, cam); else s3ApplyCreature(Wd, c, t); });
    Wd.anims.forEach(f => f(t));
    // moving vehicles never pass right in front of the lens or between it and the subject
    (Wd.movers || []).forEach(m => { const ab = cp.tgt.clone().sub(cam.position), L = ab.length() || 1, u = clamp(vtmp.copy(m.position).sub(cam.position).dot(ab) / (L * L)), px = cam.position.x + ab.x * u - m.position.x, pz = cam.position.z + ab.z * u - m.position.z; m.visible = cam.position.distanceTo(m.position) > 5 && !(u > 0 && u < .97 && Math.hypot(px, pz) < 2.2); });
    if (Wd.weather) Wd.weather(t, cp.tgt);
    // hide buildings/trees between the camera and its subjects; extras right on top of the lens
    const segs = [cp.tgt.clone()];
    (cp.sh ? cp.sh.subs : []).forEach(sb => { if (sb.c) { const r = sb.c.rig.root.position; segs.push(new T3.Vector3(r.x, r.y + sb.c.rig.height * .85, r.z), new T3.Vector3(r.x, r.y + .4, r.z)); } });
    // wide shots of a place: keep the named cast near it visible too
    if (cp.sh && cp.sh.subs.some(sb => !sb.c)) Wd.chars.forEach(c => { if (c.extra || !c.rig.root.visible) return; const r = c.rig.root.position; if (Math.hypot(r.x - cp.tgt.x, r.z - cp.tgt.z) < cp.fh) segs.push(new T3.Vector3(r.x, r.y + c.rig.height * .8, r.z)); });
    Wd.occ.forEach(o => { let hide = o.box.containsPoint(cam.position); if (!hide) for (const q of segs) { const L = q.distanceTo(cam.position); const tt = s3SegBox(cam.position, q, o.box); if (tt != null && tt * L < L - .4) { hide = true; break; } } o.obj.visible = !hide; });
    const subjC = new Set((cp.sh ? cp.sh.subs : []).filter(x => x.c).map(x => x.c));
    Wd.chars.forEach(c => { if (!c.extra || !c.rig.root.visible) return; const r = c.rig.root.position; const dc = Math.hypot(r.x - cam.position.x, r.z - cam.position.z); let hide = dc < (cp.sh && cp.sh.type !== 'wide' ? 2.3 : 1.1); if (!hide && subjC.size) for (const q of segs) { const ab = q.clone().sub(cam.position), L = ab.length(); const u = clamp(vtmp.set(r.x, q.y, r.z).sub(cam.position).dot(ab) / (L * L)); if (u > .02 && u * L < L - (cp.sh && cp.sh.type !== 'wide' ? .55 : 1.0)) { const pt = cam.position.clone().addScaledVector(ab, u); if (Math.hypot(pt.x - r.x, pt.z - r.z) < (cp.sh && cp.sh.type !== 'wide' ? .8 : .42) && pt.y < r.y + c.rig.height + .1) { hide = true; break; } } } if (hide) c.rig.root.visible = false; });
    // screen-space test: an extra nearer than a subject whose silhouette covers the subject's face/chest is hidden
    if (subjC.size && cp.sh.type !== 'wide') {
      const th = Math.tan(cam.fov * D2R / 2), sub = [...subjC].map(c => { const r = c.rig.root.position, d = cam.position.distanceTo(r); vtmp.set(r.x, r.y + c.rig.height * .7, r.z).project(cam); return { x: vtmp.x * aspect, y: vtmp.y, d, rr: (c.rig.height * .3) / (d * th) }; });
      Wd.chars.forEach(c => { if (!c.extra || !c.rig.root.visible) return; const r = c.rig.root.position, d = cam.position.distanceTo(r); vtmp.set(r.x, r.y + c.rig.height * .55, r.z).project(cam); const ex = vtmp.x * aspect, ey = vtmp.y, er = (c.rig.height * .42) / (d * th);
        if (sub.some(q => d < q.d - .3 && (Math.hypot(ex - q.x, (ey - q.y) * .8) < er + q.rr || (d < 4.5 && Math.abs(vtmp.x) > .62)))) c.rig.root.visible = false; });   // also: half-in-frame foreground clutter
    }
    // shadows follow the framing (texel-snapped so they never shimmer)
    const key = Wd.key, sr = clamp(cp.fh * 1.25 + 4, 6, 34), tg = cp.tgt;
    const snap = 2 * sr / 2048, sx = Math.round(tg.x / snap) * snap, sz = Math.round(tg.z / snap) * snap;
    key.target.position.set(sx, 0, sz); key.position.set(sx + Wd.keyDir.x * 60, Wd.keyDir.y * 60, sz + Wd.keyDir.z * 60);
    Object.assign(key.shadow.camera, { left: -sr, right: sr, top: sr, bottom: -sr, near: 1, far: 160 }); key.shadow.camera.updateProjectionMatrix(); key.target.updateMatrixWorld();
    S3.last = { pos: cp.pos.toArray().map(v => +v.toFixed(2)), tgt: cp.tgt.toArray().map(v => +v.toFixed(2)), type: cp.sh && cp.sh.type, az: cp.sh && cp.sh._azOff };
    R.render(Wd.scene, cam);
    g2.drawImage(R.domElement, 0, 0, W, H);
    return cp;
  }
  function overlays(t, lt) {
    if (top) { const p = E.outCubic(P(lt, .15, .45)); setOp(top, p); }
    stk.forEach(({ x, el, rot }) => {
      const a = x.t0, b = x.t0 + x.dur;
      const pin = P(t - s.a, a - s.a, .22), pout = P(t - s.a, b - s.a, .2);
      const vis = pin * (1 - pout);
      if (vis <= 0) { setOp(el, 0); return; }
      if (x.style === 'card') { setOp(el, vis); setTf(el, `scale(${lerp(.85, 1, E.outBack(pin)).toFixed(3)})`); return; }
      let px = W / 2, py = H * .32;
      if (x.who) { const r = x.who.rig.root.position; vtmp.set(r.x, r.y + x.who.rig.height + .35, r.z).project(cam); px = (vtmp.x + 1) / 2 * W; py = (1 - vtmp.y) / 2 * H; if (vtmp.z > 1) py = -999; }
      const mg = 60 * UNIT; px = clamp(px, mg + el.offsetWidth / 2, W - mg - el.offsetWidth / 2); py = clamp(py, mg + el.offsetHeight + (VERT ? 120 * UNIT : 0), H * .62);
      setOp(el, vis);
      setTf(el, `translate(${(px - el.offsetWidth / 2).toFixed(1)}px, ${(py - el.offsetHeight).toFixed(1)}px) rotate(${x.style === 'bubble' ? 0 : rot}deg) scale(${(x.style === 'bubble' ? lerp(.7, 1, E.outBack(pin)) : lerp(.3, 1, E.outBack(pin))).toFixed(3)})`);
    });
  }
  return lt => {
    live(0, s.b - s.a + T + 1);
    if (REC) return;
    const t = s.a + lt;
    render(t);
    overlays(t, lt);
  };
};
window.__s3 = S3;
