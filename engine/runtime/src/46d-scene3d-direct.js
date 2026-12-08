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
  // shorts genres (hustle / gym / office / game parodies). Listed after the base verbs: shared synonyms map here.
  enter: 'enter enters walkin walksin comein comesin',
  exit: 'exit exits leave leaves walkout walksout',
  flex: 'flex flexes flexing showoff showsoff muscles bicep biceps pose poses',
  lift: 'lift lifts lifting deadlift deadlifts weights workout workouts press presses overheadpress gym pump',
  curl: 'curl curls bicepcurl dumbbell dumbbells',
  bench: 'bench benches benchpress',
  laptop: 'laptop grind grinds grinding hustle hustles emails coding',
  present: 'present presents presenting whiteboard slides teach teaches lecture lectures pointboard',
  pitch: 'pitch pitches pitching sell sells selling negotiate negotiates convince convinces',
  handshake: 'handshake handshakes shakehands shakeshands deal',
  high_five: 'highfive highfives hifive',
  fist_bump: 'fistbump fistbumps dap daps',
  count_money: 'countmoney countsmoney count counts counting cash money',
  throw_money: 'throwmoney throwsmoney makeitrain makesitrain throwcash',
  check_watch: 'checkwatch checkswatch lookatwatch checktime',
  sip: 'sip sips sipping',
  take_call: 'takecall takescall answerphone phonecall onthephone',
  record: 'record records recording podcast podcasts mic microphone broadcast livestream',
  selfie: 'selfie selfies filmselfie vlog vlogs film films filming',
  drive: 'drive drives driving ride rides cruise cruises',
  get_in: 'getin getsin hopin hopsin',
  get_out: 'getout getsout hopout hopsout',
  slam: 'slam slams slamdesk bang bangs',
  mic_drop: 'micdrop micdrops dropmic dropsmic',
  sprint: 'sprint sprints dash dashes bolt bolts',
  trip: 'trip trips stumble stumbles slip slips',
  faint: 'faint faints passout passesout swoon swoons collapse collapses',
  kneel: 'kneel kneels kneeling propose proposes',
  pray: 'pray prays praying beg begs plead pleads',
  meditate: 'meditate meditates meditating zen',
  cold_plunge: 'coldplunge plunge plunges icebath shiver shivers',
  wake_up: 'wakeup wakesup wake wakes awaken awakens',
  alarm: 'alarm alarms beep beeps',
  double_facepalm: 'doublefacepalm headinhands despair despairs',
  point_at_camera: 'pointatcamera pointsatcamera pointatyou pointsatyou',
  walk_and_talk: 'walkandtalk walksandtalks walktalk strut struts swagger swaggers',
  entourage: 'entourage squad posse',
  scatter: 'scatter scatters disperse disperses',
  freeze_frame: 'freezeframe recordscratch',
  slowmo: 'slowmo slowmotion',
  spawn: 'spawn spawns respawn respawns',
  despawn: 'despawn despawns',
  letterbox: 'letterbox cutscene',
  mission_start: 'missionstart mission queststart',
  spray: 'spray sprays spraying hose hoses blast blasts cannon',
  pile: 'pile piles heap heaps',
  group_photo: 'groupphoto teamphoto photo photos picture',
  pose_row: 'poserow posearow lineup lineupforcamera standinarow',
  palms: 'palms openpalms openhands explainhands',   // duo (S-DUO): open-palm explaining beat
  count_fingers: 'countfingers countonfingers fingercount tally',
  // party / handoff kit (B-BAG): a real hand-over, a DJ at the decks, a paper bag opened (a soft puff), everyone holding still
  give: 'give gives hand hands handover handsover handto pass passes',
  dj: 'dj djs djing deejay deejays mix mixes scratch scratches spinrecords',
  open_bag: 'openbag opensbag open opens unroll unrolls peek_in peekin peeksin',
  still: 'still freeze freezes halt halts stop stops stopdancing hold_still holdstill',
  sniff: 'sniff sniffs sniffing snort snorts snorting',
  sneeze: 'sneeze sneezes achoo',
  dust: 'dust dusted dusts powdered whiteface white_face coated',   // a white dusting over the whole face from that moment on
};
// verbs a small local model can use without care (catalog.json "robust_verbs" mirrors the shorts ones)
const S3_ROBUST_SHORTS = ['flex', 'lift', 'laptop', 'present', 'pitch', 'handshake', 'high_five', 'count_money', 'throw_money', 'check_watch', 'take_call', 'selfie', 'slam', 'sprint', 'trip', 'faint', 'facepalm', 'point_at_camera', 'walk_and_talk', 'freeze_frame'];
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
  eat: 2, drink: 2, phone: 2.6, read: 2.6, type: 3, stretch: 2.2, bow: 1.4, crouch: 1.6, stomp: 1.2, panic: 1.8, spin: 1.0, dance: 3, react: 1.8, sticker: 1.4, bubble: 2.2, wag: 1.2, look: 2.2, idle: 1,
  flex: 2.2, lift: 2.6, curl: 2.6, bench: 3, laptop: 3, present: 2.8, pitch: 2.6, handshake: 1.6, high_five: 1.1, fist_bump: 1.1, count_money: 2.4, throw_money: 2.6, check_watch: 1.5, sip: 1.3,
  take_call: 2.6, record: 2.8, selfie: 2.6, slam: 1.1, mic_drop: 1.8, kneel: 2, pray: 2.4, meditate: 3, cold_plunge: 2.4, alarm: 1.4, double_facepalm: 1.8, point_at_camera: 1.6, freeze_frame: 1.6,
  palms: 2.2, count_fingers: 2.8, give: 2.2, dj: 6, open_bag: 1.6, still: 2, sniff: .9, sneeze: 1.6, dust: .1, slowmo: 1.8, letterbox: 3, spray: 3, group_photo: 3, pose_row: 3, chat: 2.6, wipe: 2.6, admire: 2, fidget: 2.4, hips: 2.4, shiver: 2, drive: 1, wake_up: 2.2 };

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
  if (kind === 'town') { s3SetTown(K, set); try { if (Wd.home == null) Wd.home = [0, 4.3]; } catch (e) { /* the set pins it */ } Wd.homeYaw = Math.PI; }
  else { if (set.diorama) sc.background = new T3.Color(tod.stars ? '#1c2540' : s3mix(tod.sky, '#ffffff', .1)); s3SetRoom(K, set); Wd.homeYaw = 0;
    // night interiors: cool moonlight through the window, warm lamp-lit room (cozy, not grey-blue)
    if (tod.stars) { hemi.color.set('#9a8fb8'); hemi.groundColor.set('#4a3a3a'); hemi.intensity = .85; key.intensity = .55; } }
  if (weather === 'rain' || weather === 'snow') Wd.weather = s3Weather(Wd, weather);
  // cast (definitions persist across chains by name: the look does; where someone stands belongs to its own set, so an
  // "at": "street" from a town chain never reaches a cafe)
  const defs = new Map();
  chain.scenes.forEach(s => asArr(s.spec.visual.cast).forEach(d => { if (typeof d === 'string') d = { name: d }; if (!d || typeof d !== 'object') return; const nm = String(d.name || d.id || `Person ${defs.size + 1}`); defs.set(s3n(nm), { ...s3dLookOnly(S3.cast.get(s3n(nm))), ...(defs.get(s3n(nm)) || {}), ...d, name: nm }); }));
  defs.forEach((d, k) => S3.cast.set(k, d));
  let ci = 0;
  defs.forEach(d => { s3AddChar(Wd, d, false, ci++); });
  // props placed in the world (after the cast: a prop "at" a character stands beside them, on their right, not inside them)
  chain.scenes.forEach(s => asArr(s.spec.visual.props).forEach((p, i) => {
    if (typeof p === 'string') p = { kind: p };
    if (!p || typeof p !== 'object') return;
    const at = s3Target(Wd, p.at ?? p.to ?? p.place, null, 0) || { p: [Wd.home[0] + 1.5 + i, Wd.home[1]] };
    let ox = 0, oz = 0;
    if (at.c && p.dx == null && p.dz == null) { const f = at.face ?? 0; ox = Math.cos(f) * -1.1 + Math.sin(f) * .3; oz = -Math.sin(f) * -1.1 + Math.cos(f) * .3; }
    const x = at.p[0] + s3num(p.dx, 0) + ox, z = at.p[1] + s3num(p.dz, 0) + oz;
    const g = s3Furn(K, sc, s3n(p.kind || p.type || p.item || 'box'), x, z, s3num(p.rot ?? p.ry, 0) * D2R, { text: p.text, color: p.color, y: s3num(p.y, at.c ? 0 : (at.y || 0)) + Wd.groundY(x, z) });
    if (p.scale) g.scale.setScalar(s3num(p.scale, 1));
  }));
  Wd.hero = Wd.chars.find(c => /hero|main|me|narrator|protagonist/.test(s3n(c.def.role))) || Wd.chars[0] || null;
  const crowdV = chain.scenes.map(s => s.spec.visual.crowd).find(x => x);
  s3Crowd(Wd, crowdV);
  s3Compile(Wd);
  chain.scenes.forEach(s => { s.s3shots = s3PlanShots(Wd, s); });
  Wd.warp = s3dWarp(Wd);
  chain.W = Wd;
  return Wd;
}
// held props read in a vertical close-up: small things in the hand are drawn larger than life (a phone, a banana, a slice
// stay legible at medium/close framing); big two-handed things only a little
const S3D_HELD_SMALL = new Set(['phone', 'card', 'key', 'carkeys', 'marker', 'banana', 'apple', 'cup', 'coffee', 'energy', 'icecream', 'cash', 'mic', 'flower', 'shaker']);
function s3dHeldBoost(item) { const k = typeof s3PropKind === 'function' ? s3PropKind(item) : item; return k === 'fish' ? 1 : S3D_HELD_SMALL.has(k) ? 1.6 : S3_TWO_HANDED.has(k) ? 1.3 : 1.4; }
const S3D_PLACE_KEYS = ['at', 'place', 'start', 'to', 'facing', 'face', 'x', 'z', 'pos', 'seat', 'sit'];
function s3dLookOnly(d) { const o = { ...(d || {}) }; S3D_PLACE_KEYS.forEach(k => { delete o[k]; }); return o; }
function s3AddChar(Wd, d, extra, idx) {
  const K = Wd.K, kd = s3n(d.kind || d.species || d.type || 'person');
  const kind = /^(sidekick|robot|bot|drone|droid|assistant)/.test(kd) ? 'sidekick' : /gull|bird|pigeon|dove|duck|crow|chicken|parrot/.test(kd) ? 'bird' : /^cat|kitten/.test(kd) ? 'cat' : /dog|puppy/.test(kd) ? 'dog' : 'person';
  const rig = kind === 'sidekick' ? s3DuoBot(K, d) : kind === 'person' ? s3Person(K, d) : s3Creature(K, { ...d, species: d.species || d.kind }, kind);
  Wd.scene.add(rig.root);
  let at = d.at ?? d.place ?? d.start;
  let p = null, yaw = null;
  const tg = at != null ? s3Target(Wd, at, null, 0) : null;
  if (tg) { p = tg.p.slice(); yaw = tg.face; }
  // never spawn inside someone: "at: <person>" (or a spot already taken) stands beside them, facing them
  if (p && kind !== 'sidekick' && !extra) {
    const busy = (x, z) => Wd.chars.some(o => !o.extra && o.kind !== 'sidekick' && Math.hypot(o.x0 - x, o.z0 - z) < .7) || (Wd.solids || []).some(b => x > b.min.x - .25 && x < b.max.x + .25 && z > b.min.z - .25 && z < b.max.z + .25 && b.max.y > .5);
    // a place with an "across" spot (a two-person table) that is already taken seats the newcomer across from them
    // (also "at: <person>" when that person stands at such a place)
    const tpl = tg && (tg.place || (tg.c && tg.c.def && (tg.c.def.at ?? tg.c.def.place) != null && (s3Target(Wd, tg.c.def.at ?? tg.c.def.place, tg.c, 0) || {}).place));
    const acr = tpl && tpl.spots && tpl.spots.across;
    if (acr && Math.hypot(tpl.p[0] - p[0], tpl.p[1] - p[1]) < .7 && busy(p[0], p[1]) && !busy(acr.p[0], acr.p[1])) { p = acr.p.slice(); yaw = acr.face ?? yaw; }
    else if ((tg && tg.c) || busy(p[0], p[1])) {
      const cx = p[0], cz = p[1], f = tg && tg.c ? (tg.face ?? 0) : (yaw ?? Wd.homeYaw ?? 0);
      for (const r of [S3_TALK_DIST - .1, 1.3]) { let hit = false; for (const da of [70, -70, 120, -120, 35, -35, 180]) { const a = f + da * D2R, x = cx + Math.sin(a) * r, z = cz + Math.cos(a) * r; if (!busy(x, z)) { p = [x, z]; if (tg && tg.c) { yaw = Math.atan2(cx - x, cz - z); const ta = tg.c.def.at ?? tg.c.def.place, placed = ta != null && !Wd.byName.get(s3n(ta)); if (!placed && tg.c.def.facing == null && tg.c.def.face == null && tg.c.kind === 'person') tg.c.yaw0 = Math.atan2(x - cx, z - cz); } hit = true; break; } } if (hit) break; }
    }
  }
  if (!p) { const k = extra ? 0 : idx; p = [Wd.home[0] + (k % 2 ? 1 : -1) * Math.ceil(k / 2) * 1.25, Wd.home[1] + (k ? .3 : 0)]; }
  if (d.facing != null || d.face != null) { const f = d.facing ?? d.face; if (typeof f === 'number') yaw = f * D2R; else { const t2 = s3Target(Wd, f, null, 0); if (t2) yaw = Math.atan2(t2.p[0] - p[0], t2.p[1] - p[1]); } }
  if (yaw == null) yaw = Wd.homeYaw;
  const c = { name: d.name || 'extra', key: s3n(d.name || ''), def: d, rig, kind, extra, x0: p[0], z0: p[1], yaw0: yaw, y0: s3num(d.y, 0),
    moves: [], yawK: [], post: [], layers: [], expr: [], props: [], looks: [], pops: [], ph: (s3hash(d.name || idx) % 1000) / 1000, gait: null, rule: false, expr0: s3Expr(d.face || d.expression || d.mood || '') || (extra ? 'neutral' : 'neutral') };
  if (kind === 'sidekick') { c.y0 = clamp(s3num(d.y ?? d.hover, 1.0), .2, 4); c.hover = c.y0; }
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
// head-slot items that are hats: drawn with the cast kit's hat meshes (s3Hat), never a stand-in prop box
const S3_HAT_STYLES = new Set(['party', 'cap', 'baseball', 'snapback', 'backwards', 'beanie', 'peaked', 'police', 'flatcap', 'newsboy', 'fedora', 'trilby', 'headband', 'sweatband', 'visor', 'tophat', 'chef', 'hardhat', 'beret', 'crown', 'bucket', 'fishing', 'cowboy', 'sunhat', 'helmet']);
function s3HatStyle(x) {
  const k = s3n(x); if (!k) return null;
  if (S3_HAT_STYLES.has(k)) return k;
  const m = k.replace(/hats?$/, ''); if (S3_HAT_STYLES.has(m)) return m;
  if (/party|birthday|cone/.test(k)) return 'party';
  if (/^(a)?hats?$/.test(k)) return 'party';
  return null;
}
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
    else if (v === 'wear') out.wear = (typeof raw === 'string' && String(raw).toLowerCase().split(/[^a-z]+/).map(s3HatStyle).find(Boolean)) || (it ? (s3HatStyle(it) || s3n(it)) : 'party');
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
  const mkExtra = i => { const c = s3AddChar(Wd, { name: `extra${i}`, look_seed: `x${Wd.seed}-${i}`, kind: 'person', hat: (r() < .22 && !(R && R.wear)) ? pick2(['cap', 'beanie', 'bucket', 'beret', 'sunhat'], i) : null, accessory: r() < .2 ? [pick2(['glasses', 'scarf', 'backpack', 'tie'], i)] : [] }, true, i); extras.push(c); return c; };
  if (Wd.kind === 'town' && n) {
    // places with their own people: queue at shops, waiting at the bus stop, chatting at the plaza, benches
    const spots = [];
    Wd.placeList.forEach(pl => { if (pl.kind === 'shop') (pl.spots.queue || []).forEach(q => spots.push({ ...q, act: r() < .5 ? 'look' : 'idle' })); });
    const bs = Wd.places.busstop; if (bs) { spots.push({ p: [bs.p[0] - 1.1, bs.p[1] + .1], face: 0, act: 'phone' }, { p: [bs.p[0] + 1.7, bs.p[1] + .2], face: -.4, act: 'idle' }); }
    spots.push({ p: [-2.3, -6.5], face: Math.PI / 2 + .2, act: 'talk' }, { p: [-1.2, -6.6], face: -Math.PI / 2 - .2, act: 'talk2' }, { p: [2.8, -12.2], face: .6, act: 'look' });
    const seats = Wd.seats.filter(s => s.place === 'plaza' || s.place === 'bus_stop');
    let k = 0;
    const nSit = Math.min(seats.length, Math.round(n * .15)), nStand = Math.min(spots.length, Math.round(n * clamp(s3num(cv && cv.stand, Wd.crowdStandK ?? .35), 0, 1))), nWalk = n - nSit - nStand;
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
  if (c.follow && t >= c.follow.t0) {   // entourage: hold a slot behind the leader, a beat late
    const F = c.follow, q = s3PosAt(F.L, t - F.lag), rx = Math.cos(q.yaw), rz = -Math.sin(q.yaw), fx = Math.sin(q.yaw), fz = Math.cos(q.yaw);
    return { x: q.x + rx * F.off[0] + fx * F.off[1], z: q.z + rz * F.off[0] + fz * F.off[1], y: 0, yaw: q.yaw, mv: q.mv, d: q.d + F.off[1] * .3, m: q.m, gait: q.gait === 'drive' ? 'run' : q.gait };
  }
  if (c.walker && !(c.walkEnd != null && t >= c.walkEnd)) { const w = c.walker, d = frac((w.off + w.v * t) / w.cv.len) * w.cv.len, q = s3CurveAt(w.cv, d);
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
  a.expr = a.expr ?? a.expression ?? a.face ?? a.emotion ?? a.mood ?? a.feel ?? a.feeling;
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
  Wd.events = []; Wd.warps = []; Wd.shakes = []; Wd.boxes = []; Wd.flyins = []; Wd.walkTalk = []; Wd.vfx = [];
  Wd.chain.scenes.forEach(s => {
    const v = s.spec.visual, base = s.a;
    let ord = 0;
    const push = (raw, defT, shotEnd, shotKey) => { const a = s3Act(raw, Wd); if (!a) return; const lt = a.time != null ? +a.time : s3Cue(s, a.cue); a.t0 = lt != null ? base + lt : null; a.def = defT; a.shotEnd = shotEnd; a.sk = shotKey; a.ord = ord++; a.scene = s; list.push(a); };
    const shots = s3ShotList(v);
    const times = s3ShotTimes(s, shots);
    asArr(v.actions).forEach(a => push(a, base + .2, s.b, 'scene' + s.i));
    shots.forEach((sh, k) => asArr(sh.actions || sh.action).forEach(a => push(a, base + times[k] + .15, base + (times[k + 1] ?? (s.b - base)), `s${s.i}k${k}`)));
    s3DuoCompile(Wd, s, push);
    asArr(v.stickers).forEach(st => { const a = s3Act(typeof st === 'string' ? { do: 'sticker', text: st } : { ...st, do: 'sticker' }, Wd); const lt = a.time != null ? +a.time : s3Cue(s, a.cue); a.t0 = base + (lt ?? .6); a.def = a.t0; a.ord = ord++; a.scene = s; list.push(a); });
  });
  // explicit times first in time order; untimed ones chain per character within their shot
  const busy = new Map();
  list.sort((a, b) => (a.t0 ?? a.def) - (b.t0 ?? b.def) || a.ord - b.ord);
  list.forEach(a => {
    const verb = s3Verb(a.do) || (a.do == null && a.expr ? 'react' : a.do == null && a.text ? 'bubble' : null);
    if (!verb) { if (a.do != null) s3warn(`unknown verb "${String(a.do).slice(0, 30)}" → gesture`); }
    const v = verb || 'gesture';
    if (v === 'sticker' || (v === 'bubble' && !a.who)) { Wd.stickers.push({ t0: a.t0 ?? a.def, dur: s3num(a.dur, v === 'bubble' ? 2.2 : 1.5), text: String(a.text ?? a.to ?? a.item ?? '!'), who: a.who ? s3WhoList(Wd, a.who, null)[0] : null, style: s3n(a.style || (a.who ? 'pop' : /later|hour|minute|day|week|year|ago|meanwhile/i.test(String(a.text)) ? 'card' : 'pop')), color: a.color, tone: a.tone != null ? s3DuoTone(a.tone, a.text) : undefined }); return; }
    let whos = s3WhoList(Wd, a.who, Wd.hero);
    if (['group_photo', 'pose_row', 'freeze_frame', 'letterbox', 'mission_start', 'slowmo'].includes(v)) whos = whos.filter(c => !c.extra).slice(0, 1).concat(whos.length && whos.every(c => c.extra) ? whos.slice(0, 1) : []).slice(0, 1);   // world-level beats run once
    whos.forEach((c, wi) => {
      const k = c.name + '|' + a.sk;
      let t0 = a.t0 ?? Math.max(a.def, busy.get(k) ?? -1e9);
      if (a.t0 == null && whos.length > 1 && c.extra) t0 += (wi % 5) * .12;   // a crowd never moves in sync
      const end = s3Apply(Wd, c, v, a, t0);
      if (a.t0 == null) busy.set(k, end);
    });
  });
  const srt = () => Wd.chars.forEach(c => { c.moves.sort((a, b) => a.t0 - b.t0); c.yawK.sort((a, b) => a.t - b.t); c.post.sort((a, b) => a.t - b.t); c.expr.sort((a, b) => a.t - b.t); c.props.sort((a, b) => a.t - b.t); c.pops.sort((a, b) => a.t - b.t); });
  srt();
  // letterbox windows: a visual's "letterbox": true covers its scene
  Wd.chain.scenes.forEach(s => { const lb = s.spec.visual.letterbox; if (lb === true || lb === 'on') Wd.boxes.push({ a: s.a, b: s.b }); });
  // everyone does something: background business in free time, crowd reactions to big moments
  try { s3dBusiness(Wd); s3dCrowdReact(Wd); } catch (e) { console.error(e); s3warn('background business failed: ' + e.message); }
  srt();
  Wd.chars.forEach(c => c.layers.sort((a, b) => (b.biz ? 1 : 0) - (a.biz ? 1 : 0) || a.t0 - b.t0));   // business first, scripted layers blend over it
  try { s3dSniffPlan(Wd); } catch (e) { console.error(e); s3warn('sniff plan failed: ' + e.message); }
  Wd.anims.push(t => Wd.chars.forEach(c => { if (c._bagG) { s3dBagPose(Wd, c, c._bagG, t); c._bagG = null; } }));   // after the live layers, before the puffs
  try { s3dPuffInstall(Wd); } catch (e) { console.error(e); s3warn('bag puffs failed: ' + e.message); }
}
function s3LastMoveEnd(c) { return c.moves.length ? c.moves[c.moves.length - 1].t0 + c.moves[c.moves.length - 1].T : -1e9; }
function s3PostAt(c, t) { let p = null; for (const k of c.post) { if (k.t > t) break; p = k; } return p; }
const S3_TALK_DIST = 1.05;   // metres between two people talking (walk "to" / "at" a person stops here)
function s3Move(Wd, c, a, t0, verb, tg) {
  t0 = Math.max(t0, s3LastMoveEnd(c));
  const pst = s3PostAt(c, t0); if (pst && pst.kind !== 'stand') { c.post.push({ t: t0, kind: 'stand', d: .5 }); t0 += .5; }
  const q = s3PosAt(c, t0);
  const pts = [[q.x, q.z]];
  asArr(a.path || a.via).forEach(p => { const tp = s3Target(Wd, p, c, t0); if (tp) pts.push(tp.p); });
  if (tg) {
    let p = tg.p.slice();
    if (tg.c) {
      // stop beside the target on the approach side, but never inside someone already standing there (swing round the target)
      const dx = q.x - p[0], dz = q.z - p[1], L = Math.hypot(dx, dz) || 1, a0 = Math.atan2(dx / L, dz / L), cx = p[0], cz = p[1];
      const taken = (x, z) => Wd.chars.some(o => o !== c && o !== tg.c && !o.extra && o.kind !== 'sidekick' && (() => { const r = s3PosAt(o, t0); return Math.hypot(r.x - x, r.z - z) < .75; })());
      p = [cx + Math.sin(a0) * S3_TALK_DIST, cz + Math.cos(a0) * S3_TALK_DIST];
      if (taken(p[0], p[1])) for (const da of [45, -45, 90, -90, 135, -135]) { const a1 = a0 + da * D2R, x = cx + Math.sin(a1) * S3_TALK_DIST, z = cz + Math.cos(a1) * S3_TALK_DIST; if (!taken(x, z)) { p = [x, z]; break; } }
    }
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
  if (tg && tg.c) { fy = Math.atan2(tg.p[0] - pts[pts.length - 1][0], tg.p[1] - pts[pts.length - 1][1]);
    // the one walked up to turns to the newcomer: a conversation, two people facing each other
    const o = tg.c, ps = s3PostAt(o, end); if (o.kind === 'person' && !o.extra && !(ps && ps.kind !== 'stand')) o.yawK.push({ t: end - .2, yaw: fy + Math.PI, d: .45 }); }
  else if (tg && tg.place && tg.face != null && !/street|crosswalk/.test(tg.place.kind)) fy = tg.face;
  c.yawK.push({ t: end - .02, yaw: s3CurveYaw(cv, cv.len - .01) + (m.dir < 0 ? Math.PI : 0), d: 0 });
  if (Math.abs(wrapA(fy - c.yawK[c.yawK.length - 1].yaw)) > .05) c.yawK.push({ t: end, yaw: fy, d: .45 });
  return end;
}
function s3Face(c, t0, tg) {
  if (!tg) return;
  // "to camera" (show it to us, wave at us): the body turns to the lens while it plays (a seated body only turns its head)
  if (tg.camera) { const ps0 = s3PostAt(c, t0); c.looks.push({ t0, t1: t0 + 3.6, camera: true, body: !(ps0 && (ps0.kind === 'sit' || ps0.kind === 'lie')) }); return; }
  const q = s3PosAt(c, t0); if (Math.hypot(tg.p[0] - q.x, tg.p[1] - q.z) < .2) return; const y = Math.atan2(tg.p[0] - q.x, tg.p[1] - q.z); if (Math.abs(wrapA(y - q.yaw)) > .5) c.yawK.push({ t: t0, yaw: y, d: .4 }); }
function s3Apply(Wd, c, verb, a, t0) {
  const tg = a.to != null && verb !== 'react' ? s3Target(Wd, a.to, c, t0) : null;
  const dur = s3num(a.dur, S3_DUR[verb] ?? 1.6);
  const L = (kind, extra = {}) => { const l = { t0, t1: t0 + dur, kind, tg, item: a.item, text: a.text, ...extra }; c.layers.push(l); return l.t1; };
  const expr = a.expr ? s3Expr(a.expr) : null;
  if (expr && verb !== 'react') c.expr.push({ t: t0, name: expr, d: dur + .4 });
  s3dEvent(Wd, c, verb, t0);
  // an action "with" an item (eat the banana, count the cash, run with the baguette) puts it in hand if it is not there yet
  if (a.item && c.kind === 'person' && !['show', 'carry', 'give', 'take', 'wear', 'pile', 'spray', 'drop', 'throw', 'pick_up', 'pickup', 'laptop', 'count_money', 'take_call', 'selfie', 'phone'].includes(verb)) {
    const it = s3PropKind(a.item), cur = c.props.filter(p => p.t <= t0 + 1e-3 && p.slot !== 'head').pop();
    if (it && (!cur || cur.item !== it)) c.props.push({ t: t0, slot: S3_TWO_HANDED.has(it) ? 'both' : 'R', item: it });
  }
  if (a.slowmo != null && a.slowmo !== false && !Wd.loopP) { const k = clamp(typeof a.slowmo === 'number' ? a.slowmo : .35, .1, .9); Wd.warps.push({ a: t0 - .15, b: t0 - .15 + Math.min(3.2, (dur + .3) / k), k }); }
  switch (verb) {
    case 'walk': case 'run': case 'sneak': case 'backwards': case 'hop': case 'fly': {
      if (verb === 'walk' && a._str && tg == null && a.to) return t0;
      // "arrive": cut on action. A long way to a new place inside one set is not walked in full on screen: at the cut the
      // character is already on the way (a jump hidden by the cut) and walks the last `arrive` metres in the new shot
      if (a.arrive != null && tg) { const ts = Math.max(t0, s3LastMoveEnd(c)), q = s3PosAt(c, ts), dx = tg.p[0] - q.x, dz = tg.p[1] - q.z, L = Math.hypot(dx, dz), keep = clamp(s3num(a.arrive, 2.2), .8, 6);
        if (L > keep + 1) { const k = (L - keep) / L; c.moves.push({ t0: ts - .03, cv: s3Curve([[q.x, q.z], [q.x + dx * k, q.z + dz * k]], 0), v: 1e3, ta: .001, T: .021, gait: 'walk', dir: 1, C: 1, tp: true }); } }
      const end = s3Move(Wd, c, a, t0, verb, tg || (a.to == null ? null : null));
      if (a.text) Wd.stickers.push({ t0, dur: 1.6, text: String(a.text), who: c, style: 'bubble' });
      return end;
    }
    case 'teleport': { if (!tg) return t0; t0 = Math.max(t0, s3LastMoveEnd(c)); const q = s3PosAt(c, t0); const cv = s3Curve([[q.x, q.z], tg.p.slice()], 0); if (cv.len < .05) return t0; c.moves.push({ t0, cv, v: cv.len / .02, ta: .001, T: .021, gait: 'walk', dir: 1, C: 1, tp: true }); if (tg.face != null) c.yawK.push({ t: t0 + .02, yaw: tg.face, d: 0 }); return t0 + .03; }
    case 'turn': { const q = s3PosAt(c, t0); let y = typeof a.to === 'number' ? a.to * D2R : tg ? Math.atan2(tg.p[0] - q.x, tg.p[1] - q.z) : q.yaw + Math.PI; if (tg && tg.camera) y = null; if (y != null) c.yawK.push({ t: t0, yaw: y, d: .45 }); else c.looks.push({ t0, t1: t0 + 1e9, camera: true, body: true }); return t0 + .5; }
    case 'look': { if (tg && tg.camera) c.looks.push({ t0, t1: a.dur === 0 ? 1e9 : t0 + dur, camera: true }); else if (tg) { c.looks.push({ t0, t1: a.dur === 0 ? 1e9 : t0 + dur, tg }); const q = s3PosAt(c, t0); const y = Math.atan2(tg.p[0] - q.x, tg.p[1] - q.z), ps0 = s3PostAt(c, t0); if (Math.abs(wrapA(y - q.yaw)) > 1.2 && !(ps0 && ps0.kind === 'sit' && c.kind === 'person')) c.yawK.push({ t: t0, yaw: y, d: .5 }); } return t0 + .4; }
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
    case 'wear': c.props.push({ t: t0, slot: 'head', item: s3HatStyle(a.item || a.to || 'party') || s3n(a.item || a.to) }); return t0 + .4;
    case 'react': { const e = expr || s3Expr(a.do) || s3Expr(a.to) || 'surprised'; c.expr.push({ t: t0, name: e, d: a.dur === 0 ? 1e9 : (a.dur != null ? dur : 1e9) }); if (/shock|surprised|panic/.test(e)) L('flinch', { t1: t0 + .6 }); return t0 + .3; }
    case 'talk': { s3Face(c, t0, tg); const t1 = a.dur != null ? t0 + dur : Math.max(t0 + 1.2, (a.shotEnd ?? t0 + dur) - .1); c.layers.push({ t0, t1, kind: 'talk', tg }); if (a.text) Wd.stickers.push({ t0, dur: Math.min(t1 - t0, 3), text: String(a.text), who: c, style: 'bubble' }); return t1; }
    case 'bubble': Wd.stickers.push({ t0, dur, text: String(a.text ?? a.to ?? '...'), who: c, style: 'bubble' }); c.layers.push({ t0, t1: t0 + dur, kind: 'talk' }); return t0 + dur;
    case 'idle': return t0 + dur;
    case 'vanish': c.post.push({ t: t0 + .3, kind: 'gone', d: 0 }); c.pops.push({ t: t0, dir: -1 }); return t0 + .35;
    case 'appear': c.post.push({ t: t0, kind: 'stand', d: 0 }); if (c.post.length === 1) c.post.unshift({ t: -1e9, kind: 'gone', d: 0 }); c.pops.push({ t: t0, dir: 1 }); return t0 + .4;
    case 'dance': case 'type': case 'phone': case 'read': case 'crouch': { const t1 = a.dur === 0 || a.dur === 'loop' ? 1e9 : t0 + dur; c.layers.push({ t0, t1, kind: verb, tg, pre: a.t0 != null && t0 <= Wd.chain.scenes[0].a + .05 }); if (verb === 'phone') c.props.push({ t: t0, slot: 'R', item: 'phone', tmp: t1 }); if (verb === 'read') c.props.push({ t: t0, slot: 'both', item: 'book', tmp: t1 }); return t1; }
    default: { const r = s3dApply(Wd, c, verb, a, t0, tg, dur, L); if (r != null) return r; s3Face(c, t0, tg); return L(verb); }
  }
}

// ---------- shorts direction: genre verbs, events the crowd reacts to, background business, time warps ----------
// optional props from the cast kit (S-CAST): used when present, otherwise a stand-in or empty hands
const s3dProp = (want, fb) => (typeof S3_PROP_KINDS !== 'undefined' && S3_PROP_KINDS.includes(want)) ? want : fb;
// moments that make the crowd turn and react: r = radius (m), hold = look time, react = gesture for some of them, p = share, expr = face
const S3D_EVENTS = {
  fall: { r: 14, hold: 2.2, react: 'flinch', p: .45, expr: 'shock' }, trip: { r: 14, hold: 2.2, react: 'flinch', p: .45, expr: 'shock' }, faint: { r: 14, hold: 2.4, react: 'flinch', p: .4, expr: 'shock' },
  jump: { r: 8, hold: 1.6 }, flex: { r: 9, hold: 2, react: 'clap', p: .25, expr: 'shock' }, dance: { r: 10, hold: 2.4, react: 'clap', p: .3, expr: 'happy' },
  cheer: { r: 10, hold: 1.8, react: 'clap', p: .45, expr: 'happy' }, slam: { r: 12, hold: 1.8, react: 'flinch', p: .5, expr: 'shock' }, alarm: { r: 10, hold: 1.4, react: 'flinch', p: .4 },
  mic_drop: { r: 14, hold: 2.2, react: 'cheer', p: .45, expr: 'shock' }, throw_money: { r: 14, hold: 2.6, react: 'cheer', p: .6, expr: 'happy' },
  panic: { r: 12, hold: 2, react: 'flinch', p: .35, expr: 'shock' }, appear: { r: 10, hold: 1.6, expr: 'surprised' }, spawn: { r: 10, hold: 1.6, expr: 'surprised' },
  walk_and_talk: { r: 8, hold: 2.5 }, entourage: { r: 10, hold: 3 }, drive: { r: 10, hold: 2.4 }, sprint: { r: 9, hold: 1.8 }, high_five: { r: 7, hold: 1.4, react: 'clap', p: .3 },
  stomp: { r: 8, hold: 1.4 }, bubble: { r: 0 }, spray: { r: 12, hold: 2.6, react: 'flinch', p: .3, expr: 'shock' },
};
function s3dEvent(Wd, c, verb, t0) {
  const ev = S3D_EVENTS[verb]; if (!ev || !ev.r || c.extra || !Wd.events) return;
  Wd.events.push({ t: t0, c, kind: verb, ...ev });
  if (verb === 'slam' || verb === 'mic_drop') Wd.shakes.push({ t: t0 + (verb === 'slam' ? .42 : .75), amp: verb === 'slam' ? 1 : .6, c });
}
// world time: slow-motion windows run at k, freeze frames at 0; the clock jumps back to real time at the window's end (a cut)
function s3dWarp(Wd) {
  const ws = (Wd.warps || []).filter(w => w.b > w.a).sort((a, b) => a.a - b.a);
  if (!ws.length || Wd.loopP) return null;
  return t => { for (const w of ws) if (t >= w.a && t < w.b) return w.a + (t - w.a) * w.k; return t; };
}
// "frame": "4:3" | 1.333 | {"aspect": "4:3"} → width / height of the visible picture
function s3dAspect(f) {
  if (f == null || f === false || VERT) return null;   // vertical output never insets (no letterbox): the picture is the page
  if (typeof f === 'number' && f > .2 && f < 5) return f;
  if (typeof f === 'object') return s3dAspect(f.aspect ?? f.ratio);
  const m = /^\s*(\d+(?:\.\d+)?)\s*[:x\/]\s*(\d+(?:\.\d+)?)\s*$/.exec(String(f)); if (m && +m[2] > 0) return +m[1] / +m[2];
  const k = s3n(f); return { inset: 4 / 3, tv: 4 / 3, crt: 4 / 3, ps2: 4 / 3, retro: 4 / 3, square: 1, wide: 16 / 9, cinema: 2.35 }[k] || null;
}
// a two-person verb: walk to the partner if far, face each other, both play the layer
function s3dPair(Wd, c, a, t0, tg, kind, dur, walkTo = 1.6) {
  let t = t0;
  if (tg && tg.c) {
    const q = s3PosAt(c, t), p = s3PosAt(tg.c, t);
    if (Math.hypot(p.x - q.x, p.z - q.z) > walkTo) t = s3Move(Wd, c, {}, t, 'walk', { p: [p.x, p.z], c: tg.c });
    const q2 = s3PosAt(c, t), p2 = s3PosAt(tg.c, t);
    c.yawK.push({ t: t, yaw: Math.atan2(p2.x - q2.x, p2.z - q2.z), d: .3 });
    tg.c.yawK.push({ t: t, yaw: Math.atan2(q2.x - p2.x, q2.z - p2.z), d: .3 });
    tg.c.layers.push({ t0: t + .05, t1: t + .05 + dur, kind, tg: { c, p: [q2.x, q2.z] }, partner: true });
    s3dEvent(Wd, c, kind, t);
  }
  c.layers.push({ t0: t, t1: t + dur, kind, tg });
  return t + dur;
}
// money rain / sparks: deterministic flat particles (a pure function of time)
function s3dParticles(Wd, c, t0, dur, o = {}) {
  const T3 = Wd.T3, n = o.n || 28, grp = new T3.Group(), col = o.color || '#6dbb5a';
  const geo = new T3.PlaneGeometry(o.w || .2, o.h || .1), mat = new T3.MeshBasicMaterial({ color: new T3.Color(col), side: T3.DoubleSide });
  const ms = []; for (let i = 0; i < n; i++) { const m = new T3.Mesh(geo, mat); m.visible = false; grp.add(m); ms.push(m); }
  Wd.scene.add(grp);
  const r = rng(s3hash('pt' + c.name + t0.toFixed(2)));
  const P = ms.map((m, i) => ({ ts: t0 + .2 + (dur - .2) * i / n, vx: (r() - .5) * 2.6, vz: (r() - .5) * 2.6, vy: 2.2 + r() * 1.6, sp: (r() - .5) * 9, life: 1.8 + r() * .8 }));
  Wd.anims.push(t => {
    ms.forEach((m, i) => {
      const pp = P[i], u = t - pp.ts; if (u < 0 || u > pp.life) { m.visible = false; return; }
      const q = s3PosAt(c, pp.ts), hy = c.rig.height * 1.05, fall = Math.max(0, u - .35);
      m.visible = true;
      m.position.set(q.x + Math.sin(q.yaw) * .35 + pp.vx * u * .6, Wd.groundY(q.x, q.z) + hy + pp.vy * Math.min(u, .35) - 1.1 * fall * fall * .9 + .1 * Math.sin(u * 7 + i), q.z + Math.cos(q.yaw) * .35 + pp.vz * u * .6);
      m.rotation.set(u * pp.sp, u * pp.sp * .7, u * 3);
      if (m.position.y < .02) m.visible = false;
    });
  });
}
// the vehicle for drive / get_in / get_out: S-SETS' hook when present, else the parked-car kit made movable
function s3dVehicle(Wd, kind, color) {
  if (typeof s3Vehicle === 'function') { try { const g = s3Vehicle(Wd, { kind, color }); if (g) return g; } catch (e) { s3warn('vehicle hook failed: ' + e.message); } }
  if (typeof s3Car !== 'function') return null;
  const n0 = Wd.solids.length, n1 = Wd.occ.length;
  const g = s3Car(Wd.K, Wd.scene, 0, 0, 0, s3color(color, Wd.pal, Wd.pal.awn ? Wd.pal.awn[0] : '#c9567a'));
  Wd.solids.splice(n0); Wd.occ.splice(n1);   // a moving car is not a keep-out box
  return g;
}
function s3dApply(Wd, c, verb, a, t0, tg, dur, L) {
  const lay = (kind, extra = {}) => { const l = { t0, t1: t0 + dur, kind, tg, item: a.item, text: a.text, ...extra }; c.layers.push(l); return l.t1; };
  const hold = (item, slot = 'R', t1 = t0 + dur) => { if (item) c.props.push({ t: t0, slot, item, tmp: t1 }); };
  const ex = n => c.expr.push({ t: t0, name: n, d: dur + .3 });
  switch (verb) {
    case 'enter': {   // walk in from off to the side instead of popping in
      const q = s3PosAt(c, t0), end = tg ? tg.p : [q.x, q.z], sd = s3hash(c.name) % 2 ? 1 : -1, yw = q.yaw + sd * Math.PI / 2;
      const st = [end[0] + Math.sin(yw) * 6, end[1] + Math.cos(yw) * 6];
      c.moves.push({ t0: t0 - .03, cv: s3Curve([[q.x, q.z], st], 0), v: 1e3, ta: .001, T: .021, gait: 'walk', dir: 1, C: 1, tp: true });
      return s3Move(Wd, c, {}, t0, 'walk', { p: end, face: tg && tg.face });
    }
    case 'exit': {
      const q = s3PosAt(c, t0), yw = tg ? Math.atan2(tg.p[0] - q.x, tg.p[1] - q.z) : q.yaw + (s3hash(c.name) % 2 ? 1 : -1) * Math.PI / 2;
      const end = s3Move(Wd, c, {}, t0, 'walk', { p: [q.x + Math.sin(yw) * 7, q.z + Math.cos(yw) * 7] });
      c.post.push({ t: end, kind: 'gone', d: 0 }); return end;
    }
    case 'sprint': return s3Move(Wd, c, { ...a, speed: s3num(a.speed, 1) * 1.35 }, t0, 'run', tg);
    case 'trip': { c.post.push({ t: t0 + .25, kind: 'fall', d: .45 }); c.layers.push({ t0, t1: t0 + .35, kind: 'flinch' }); c.expr.push({ t: t0, name: 'shock', d: 1.6 }); if (a.dur != null) c.post.push({ t: t0 + dur, kind: 'stand', d: .8 }); Wd.shakes.push({ t: t0 + .6, amp: .5, c }); return t0 + 1.2; }
    case 'faint': { c.layers.push({ t0, t1: t0 + .6, kind: 'shiver' }); c.post.push({ t: t0 + .5, kind: 'fallback', d: 1.0 }); c.expr.push({ t: t0, name: s3Expr('dizzy') ? 'dizzy' : 'shock', d: a.dur != null ? dur : 1e9 }); if (a.dur != null) c.post.push({ t: t0 + dur, kind: 'stand', d: .9 }); Wd.shakes.push({ t: t0 + 1.4, amp: .4, c }); return t0 + 1.6; }
    case 'wake_up': { const p = s3PostAt(c, t0); let t = t0; if (p && p.kind !== 'stand') { c.post.push({ t, kind: 'stand', d: .8 }); t += .8; } c.expr.push({ t: t0, name: 'sleepy', d: 1.8 }); c.layers.push({ t0: t, t1: t + 2, kind: 'stretch' }); return t + 2; }
    case 'alarm': { c.layers.push({ t0, t1: t0 + .5, kind: 'flinch' }, { t0: t0 + .4, t1: t0 + dur, kind: 'panic' }); c.expr.push({ t: t0, name: 'shock', d: dur }); Wd.stickers.push({ t0, dur: Math.min(1.4, dur), text: 'BEEP BEEP', who: c, style: 'pop', color: 'yellow' }); return t0 + dur; }
    case 'flex': ex(a.expr ? s3Expr(a.expr) : 'smug'); return lay('flex');
    case 'lift': hold(s3dProp('barbell', s3dProp('dumbbell', null)), 'both'); ex('determined'); return lay('lift');
    case 'curl': hold(s3dProp('dumbbell', null)); ex('determined'); return lay('curl');
    case 'bench': ex('determined'); return lay('bench');
    case 'laptop': { let t = t0; if (tg && tg.place) { const r = s3Apply(Wd, c, 'sit', { ...a, dur: null }, t0); t = r; } c.props.push({ t, slot: 'both', item: 'laptop', tmp: t + dur }); c.layers.push({ t0: t, t1: t + dur, kind: 'type' }); return t + dur; }
    case 'present': s3Face(c, t0, tg && !tg.place ? null : null); return lay('present');
    case 'pitch': { s3Face(c, t0, tg); c.layers.push({ t0, t1: t0 + dur, kind: 'talk', tg }); if (a.text) Wd.stickers.push({ t0, dur: Math.min(dur, 3), text: String(a.text), who: c, style: 'bubble' }); return lay('pitch'); }
    case 'handshake': return s3dPair(Wd, c, a, t0, tg, 'handshake', dur);
    case 'high_five': return s3dPair(Wd, c, a, t0, tg, 'high_five', dur);
    case 'fist_bump': return s3dPair(Wd, c, a, t0, tg, 'fist_bump', dur);
    case 'count_money': hold(s3dProp('cash', s3dProp('money', 'card'))); ex('smug'); return lay('count_money');
    case 'throw_money': { hold(s3dProp('cash', s3dProp('money', 'card'))); ex('happy'); s3dParticles(Wd, c, t0, dur); return lay('throw_money'); }
    case 'check_watch': return lay('check_watch');
    case 'sip': hold(s3dProp('cup', 'cup')); return lay('sip');
    case 'take_call': hold('phone'); return lay('take_call');
    case 'record': { hold(s3dProp('mic', null)); c.layers.push({ t0, t1: t0 + dur, kind: 'talk' }); return lay('record'); }
    case 'selfie': { hold('phone'); c.layers.push({ t0, t1: t0 + dur, kind: 'talk' }); c.looks.push({ t0, t1: t0 + dur, camera: true }); return lay('selfie'); }
    case 'slam': ex('angry'); return lay('slam');
    case 'mic_drop': { const mic = s3dProp('mic', null); if (mic) c.props.push({ t: t0, slot: 'R', item: mic }, { t: t0 + .75, slot: 'R', item: null }); ex('smug'); return lay('mic_drop'); }
    case 'kneel': return lay('kneel');
    case 'pray': ex('sad'); return lay('pray');
    case 'meditate': c.expr.push({ t: t0, name: s3Expr('asleep') ? 'asleep' : 'sleepy', d: dur }); return lay('meditate');
    case 'cold_plunge': ex('shock'); return lay('shiver');
    case 'double_facepalm': return lay('double_facepalm');
    case 'point_at_camera': { c.looks.push({ t0, t1: t0 + dur, camera: true }); const q = s3PosAt(c, t0); return lay('point', { tg: { camera: true, p: [q.x + Math.sin(q.yaw) * 4, q.z + Math.cos(q.yaw) * 4], y: c.rig.height * .9 } }); }
    case 'walk_and_talk': {
      const q = s3PosAt(c, t0), far = Math.max(4, s3num(a.dist ?? a.distance, 1.25 * Math.max(dur, 3.5)));
      const end = s3Move(Wd, c, { ...a, dur: a.dur != null ? dur : null }, t0, 'walk', tg || { p: [q.x + Math.sin(q.yaw) * far, q.z + Math.cos(q.yaw) * far] });
      c.layers.push({ t0, t1: end, kind: 'talk' }); Wd.walkTalk.push({ c, t0, t1: end });
      if (a.text) Wd.stickers.push({ t0, dur: Math.min(end - t0, 3), text: String(a.text), who: c, style: 'bubble' });
      return end;
    }
    case 'entourage': {
      const names = asArr(a.with ?? a.followers ?? a.crew);
      let fol = names.length ? s3WhoList(Wd, names, null) : [];
      const n = clamp(Math.round(s3num(a.count ?? a.n, fol.length ? 0 : 3)), 0, 6);
      for (let i = 0; i < n; i++) fol.push(s3AddChar(Wd, { name: `crew${c.name}${i}`, look_seed: `crew${Wd.seed}-${i}`, kind: 'person', accessory: ['sunglasses'], top: i % 2 ? '#2b2b33' : '#3a3a44', body: i % 3 === 1 ? 'broad' : 'base' }, true, 200 + i));
      fol.forEach((f, i) => { const row = 1 + Math.floor(i / 2), sd = i % 2 ? 1 : -1; f.follow = { L: c, t0: f.crosser ? t0 : -1e9, lag: .25 * row, off: [sd * .75 * row, -1.1 * row] }; f.walker = null; f.activity = null; });
      if (tg || a.to) return s3Move(Wd, c, a, t0, 'walk', tg);
      return t0 + .3;
    }
    case 'scatter': {   // run away from a point (or the hero) — used with who: crowd / everyone
      const src = tg ? tg.p : Wd.hero ? (() => { const q = s3PosAt(Wd.hero, t0); return [q.x, q.z]; })() : [0, 0];
      if (c.walker || c === Wd.hero) return t0;
      const q = s3PosAt(c, t0), dx = q.x - src[0], dz = q.z - src[1], d = Math.hypot(dx, dz) || 1;
      if (d > 14) return t0;
      c.expr.push({ t: t0, name: 'panic', d: 2.5 }); c.activity = null;
      return s3Move(Wd, c, { speed: 1 }, t0 + (s3hash(c.name) % 7) * .05, 'run', { p: [q.x + dx / d * 6, q.z + dz / d * 6] });
    }
    case 'freeze_frame': {
      Wd.warps.push({ a: t0, b: t0 + dur, k: 0 }); Wd.vfx.push({ kind: 'freeze', a: t0, b: t0 + dur });
      if (a.text) Wd.stickers.push({ t0: t0 + .1, dur: dur - .1, text: String(a.text), who: null, style: 'card' });
      return t0 + dur;
    }
    case 'slowmo': Wd.warps.push({ a: t0, b: t0 + dur, k: clamp(s3num(a.speed ?? a.k, .35), .1, .9) }); return t0;
    case 'spawn': { c.post.push({ t: t0, kind: 'stand', d: 0 }); if (!c.post.some(p => p.t < t0)) c.post.unshift({ t: -1e9, kind: 'gone', d: 0 }); c.pops.push({ t: t0, dir: 1 }); return t0 + .4; }
    case 'despawn': c.post.push({ t: t0 + .3, kind: 'gone', d: 0 }); c.pops.push({ t: t0, dir: -1 }); return t0 + .35;
    case 'letterbox': Wd.boxes.push({ a: t0, b: t0 + (a.dur != null ? dur : 1e9) }); return t0;
    case 'mission_start': Wd.flyins.push(t0); Wd.boxes.push({ a: t0, b: t0 + 1.6 }); return t0;
    case 'drive': case 'get_in': case 'get_out': return s3dDrive(Wd, c, verb, a, t0, tg, dur);
    case 'spray': return s3dSpray(Wd, c, a, t0, tg, a.dur != null ? dur : 3);
    case 'pile': { const stk = a.stack === true || /stack|neat|tower/.test(s3n(a.arrange || a.style || a.shape || ''));
      const front = o => { const q = s3PosAt(o, t0); return { p: [q.x + Math.sin(q.yaw) * .85 + Math.cos(q.yaw) * .35, q.z + Math.cos(q.yaw) * .85 - Math.sin(q.yaw) * .35] }; };   // a stack stands in front of them, not on them
      const at = tg ? (tg.c ? (stk ? front(tg.c) : { p: [0, 0], c: tg.c }) : { p: tg.p.slice() }) : stk ? front(c) : (() => { const q = s3PosAt(c, t0); return { p: [q.x + Math.sin(q.yaw) * 1.5, q.z + Math.cos(q.yaw) * 1.5] }; })(); s3dPile(Wd, at, { what: a.what || a.item, size: a.size, t0: a.instant || a.dur === 0 ? -1e9 : t0, dur: a.dur != null ? dur : 2.5, name: a.name, stack: stk, count: a.count }); return t0; }
    case 'group_photo': return s3dGroupPhoto(Wd, a, t0, tg, a.dur != null ? dur : 3);
    case 'pose_row': return s3dGroupPhoto(Wd, { ...a, row: true, extras: a.extras ?? 0 }, t0, tg, a.dur != null ? dur : 3);
    case 'give': return s3dGive(Wd, c, a, t0, tg, dur);
    case 'dj': { const t1 = a.dur === 0 || a.dur === 'loop' ? 1e9 : t0 + dur; c.layers.push({ t0, t1, kind: 'dj', pre: a.t0 != null && t0 <= Wd.chain.scenes[0].a + .05 }); if (!c.expr.some(e => e.t <= t0 && e.t + e.d > t0)) c.expr.push({ t: t0, name: 'happy', d: Math.min(t1 - t0, 1e6) }); return Math.min(t1, t0 + 1.5); }
    case 'open_bag': { const h = s3Held(c, t0); if (h.R !== 'bag') c.props.push({ t: t0 - .01, slot: 'R', item: 'bag' }); (c.bagOpen = c.bagOpen || []).push({ a: t0 + .25, b: t0 + dur + 1e-3 }); (c.puffs = c.puffs || []).push({ t0: t0 + .35, n: s3num(a.puffs ?? a.n, 4), big: a.big ? 1 : 0 }); return lay('open_bag'); }
    case 'sniff': { s3dSniff(c, t0, a.big ? 1 : 0, s3PropKind(a.item || '') === 'bag'); return t0 + .9; }
    case 'sneeze': { c.layers.push({ t0, t1: t0 + 1.4, kind: 'sneeze' }); (c.puffs = c.puffs || []).push({ t0: t0 + .62, n: 8, big: 1, head: 1, life: a.cloud != null && Number.isFinite(+a.cloud) ? clamp(+a.cloud, .2, .32) : .3 }); c.expr.push({ t: t0, name: 'wired', d: .6 }, { t: t0 + .6, name: 'shock', d: 1.2 }); Wd.shakes.push({ t: t0 + .62, amp: .5, c }); return t0 + 1.4; }   // "cloud": a brief puff (clamped so the whole burst is gone within 0.4 s; never a whiteout)
    case 'dust': { (c.dusts = c.dusts || []).push({ a: t0, b: a.dur != null && Number.isFinite(+a.dur) ? t0 + Math.max(.1, +a.dur) : 1e9 }); return t0; }
    case 'still': { (c.stills = c.stills || []).push({ a: t0, b: t0 + dur }); if (!c.extra || !(Wd.hush || []).some(w => Math.abs(w.a - t0) < .05)) (Wd.hush = Wd.hush || []).push({ a: t0, b: t0 + dur }); return t0 + .1; }
  }
  return null;
}
// drive: the character sits in a vehicle that moves along the path; get_in walks to it, get_out steps out
function s3dDrive(Wd, c, verb, a, t0, tg, dur) {
  if (c.kind !== 'person') return t0;
  if (!c.car) {
    const q = s3PosAt(c, t0), g = s3dVehicle(Wd, a.vehicle || a.with || 'car', a.color);
    if (!g) { s3warn('drive: no vehicle kit — walking instead'); return s3Move(Wd, c, a, t0, 'run', tg); }
    const rgt = [Math.cos(q.yaw), -Math.sin(q.yaw)];
    c.car = { g, in: [], park: [q.x + rgt[0] * 1.3, q.z + rgt[1] * 1.3], yaw: q.yaw };
    const car = c.car;
    Wd.anims.push(t => {   // the car is wherever its driver sits; parked otherwise
      let inside = false; for (const w of car.in) if (t >= w.a && t < w.b) inside = true;
      const ps = s3PosAt(c, Wd.warp ? Wd.warp(t) : t);
      if (inside) { car.g.position.set(ps.x - Math.cos(ps.yaw) * .35, Wd.groundY(ps.x, ps.z), ps.z + Math.sin(ps.yaw) * .35); car.g.rotation.y = ps.yaw; car.last = [car.g.position.x, car.g.position.z, ps.yaw]; }
      else { const lw = car.in.filter(w => w.b <= t).pop(), p = lw ? lw.at : [car.park[0], car.park[1], car.yaw]; car.g.position.set(p[0], Wd.groundY(p[0], p[1]), p[1]); car.g.rotation.y = p[2]; }
    });
  }
  const car = c.car;
  const open = car.in.find(w => w.b >= 1e8);
  const seat = { h: .62 };
  if (verb === 'get_out') {
    if (!open) return t0;
    const q = s3PosAt(c, t0); open.b = t0 + .2; open.at = [q.x - Math.cos(q.yaw) * .35, q.z + Math.sin(q.yaw) * .35, q.yaw];
    c.post.push({ t: t0, kind: 'stand', d: .4 });
    c.moves.push({ t0: t0 + .15, cv: s3Curve([[q.x, q.z], [q.x + Math.cos(q.yaw) * -1.4, q.z - Math.sin(q.yaw) * -1.4]], 0), v: 2.4, ta: .2, T: 1.4 / 2.4 + .2, gait: 'walk', dir: 1, C: 1.55 });
    c.drive = null; return t0 + .9;
  }
  let t = t0;
  if (!open) {
    // walk to the driver's door, then sit in
    const pk = car.in.length ? car.in[car.in.length - 1].at : [car.park[0], car.park[1], car.yaw];
    if (verb === 'get_in' || car.in.length || true) { const door = [pk[0] - Math.cos(pk[2]) * 1.25 + Math.cos(pk[2]) * .35, pk[1] + Math.sin(pk[2]) * 1.25 - Math.sin(pk[2]) * .35]; const q = s3PosAt(c, t); if (Math.hypot(door[0] - q.x, door[1] - q.z) > .4 && verb === 'get_in') t = s3Move(Wd, c, {}, t, 'walk', { p: door }); }
    const q = s3PosAt(c, t), seatP = [pk[0] + Math.cos(pk[2]) * .35, pk[1] - Math.sin(pk[2]) * .35];
    c.moves.push({ t0: t, cv: s3Curve([[q.x, q.z], seatP], 0), v: 1e3, ta: .001, T: .021, gait: 'walk', dir: 1, C: 1, tp: true });
    c.yawK.push({ t: t + .02, yaw: pk[2], d: 0 });
    c.post.push({ t: t + .02, kind: 'sit', seat, d: .25 });
    car.in.push({ a: t, b: 1e9 }); t += .3;
    if (verb === 'get_in') return t;
  }
  // drive along the path / to the target (or ahead), car-speed profile, no footsteps
  const q = s3PosAt(c, t), far = s3num(a.dist ?? a.distance, 18);
  const pts = [[q.x, q.z]]; asArr(a.path || a.via).forEach(p => { const tp = s3Target(Wd, p, c, t); if (tp) pts.push(tp.p); });
  pts.push(tg ? tg.p.slice() : [q.x + Math.sin(q.yaw) * far, q.z + Math.cos(q.yaw) * far]);
  const cv = s3Curve(pts, 2.2); if (cv.len < .5) return t;
  const v = s3num(a.speed, 1) * 6.5, ta = Math.min(1.2, cv.len / v * .5);
  c.moves.push({ t0: t, cv, v, ta, T: cv.len / v + ta, gait: 'drive', dir: 1, C: 9 });
  Wd.events.push({ t, c, kind: 'drive', ...S3D_EVENTS.drive });
  return t + cv.len / v + ta;
}
// background business: anyone with nothing scripted does something that fits where they are and what they hold
function s3dBusiness(Wd) {
  const sc = Wd.chain.scenes, A = sc[0].a, B = sc[sc.length - 1].b + (Wd.loopP ? 0 : 1);
  const bs = Wd.places.busstop;
  Wd.chars.forEach((c, ci) => {
    if (c.kind !== 'person' || c.walker || c.follow || c.crosser) return;
    if (c.extra && c.activity && !['idle', 'look'].includes(c.activity)) return;   // already busy at their place
    if (c.layers.some(l => l.t1 >= 1e8 && l.t0 <= A + .1)) return;               // a loop runs all the time (rule / type loop)
    const busy = [];
    c.layers.forEach(l => busy.push([l.t0 - .35, l.t1 + .45]));
    c.moves.forEach(m => busy.push([m.t0 - .4, m.t0 + m.T + .5]));
    if (typeof s3FaceBusy === 'function') s3FaceBusy(Wd, c).forEach(x => busy.push(x));   // [F-FACE hook] no phone/book business over the character's own lines
    c.post.forEach((p, i) => { if (p.kind !== 'stand' && p.kind !== 'sit') busy.push([p.t - .2, (c.post[i + 1] ? c.post[i + 1].t : 1e9) + .6]); else busy.push([p.t - .2, p.t + Math.max(.6, p.d + .3)]); });
    busy.sort((a, b) => a[0] - b[0]);
    const r = rng(s3hash('biz' + c.name + Wd.seed));
    let t = A + (Wd.loopP ? .4 : .15 + r() * .8), k = 0;
    while (t < B - 1.4 && k < 60) {
      const L = 2.2 + r() * 1.6, b = busy.find(x => x[1] > t && x[0] < t + L);
      if (b) { t = Math.max(t + .2, b[1]); continue; }
      const t1 = Math.min(t + L, B - (Wd.loopP ? .4 : 0)); if (t1 - t < 1.2) break;
      s3dBiz(Wd, c, t, t1, r, k, bs);
      t = t1 + .5 + r() * .9; k++;
    }
  });
}
function s3dBiz(Wd, c, t0, t1, r, k, bs) {
  const q = s3PosAt(c, t0), held = s3Held(c, t0), pst = s3PostAt(c, t0), seated = pst && pst.kind === 'sit', free = !held.R && !held.both;
  const L = (kind, x = {}) => c.layers.push({ t0, t1, kind, pri: -1, biz: true, ...x });
  const look = tg => c.looks.unshift({ t0, t1, tg, biz: true });
  // a neighbour to chat with
  let nb = null, nd = 2.6;
  Wd.chars.forEach(o => { if (o === c || o.kind !== 'person' || o.walker || s3dGone(o, t0)) return; const p = s3PosAt(o, t0); if (p.mv) return; const d = Math.hypot(p.x - q.x, p.z - q.z); if (d < nd) { nd = d; nb = o; } });
  const keeper = Wd.placeList.find(p => p.spots && p.spots.keeper && Math.hypot(p.spots.keeper.p[0] - q.x, p.spots.keeper.p[1] - q.z) < 1.3);
  const pool = [];
  if (held.R === 'phone') pool.push('phone', 'phone'); else if (held.R === 'cup') pool.push('sip', 'sip'); else if (held.R === 'book' || held.both === 'book' || held.R === 'newspaper') pool.push('read', 'read');
  else if (held.R || held.both) pool.push('admire', 'fidget');
  if (keeper) pool.push('wipe', 'wipe', 'look_around');
  if (bs && Math.hypot(bs.p[0] - q.x, bs.p[1] - q.z) < 3.5) pool.push('check_watch', 'look_street');
  if (nb) pool.push('chat', 'chat', 'chat');
  if (seated) pool.push(free ? 'phone' : 'fidget', 'look_around', free ? 'read' : 'fidget');
  else pool.push('fidget', 'look_around', 'hips', free ? 'phone' : 'check_watch', 'check_watch');
  const pick = pool[Math.floor(r() * pool.length) % pool.length];
  switch (pick) {
    case 'phone': if (free) c.props.push({ t: t0, slot: 'R', item: 'phone', tmp: t1 }); L('phone'); break;
    case 'read': if (free) c.props.push({ t: t0, slot: 'both', item: 'book', tmp: t1 }); L('read'); break;
    case 'sip': L('sip'); break;
    case 'chat': { const p = s3PosAt(nb, t0); look({ c: nb, p: [p.x, p.z] }); L('chat', { tg: { c: nb, p: [p.x, p.z] } }); if (!seated && Math.abs(wrapA(Math.atan2(p.x - q.x, p.z - q.z) - q.yaw)) > 1.1 && c.extra) c.yawK.push({ t: t0, yaw: Math.atan2(p.x - q.x, p.z - q.z), d: .5 }); break; }
    case 'look_street': look({ p: [q.x + (bs ? -8 : 0), q.z] }); L('fidget'); break;
    case 'look_around': { const a = q.yaw + (r() < .5 ? -1 : 1) * (.6 + r() * .6); look({ p: [q.x + Math.sin(a) * 5, q.z + Math.cos(a) * 5] }); break; }
    default: L(pick);
  }
}
// the crowd turns to look at big moments; some react (clap, cheer, flinch), faces follow
function s3dCrowdReact(Wd) {
  (Wd.events || []).forEach(ev => {
    if (!ev.r) return;
    const q = s3PosAt(ev.c, ev.t);
    Wd.chars.forEach(o => {
      if (o === ev.c || o.kind !== 'person' || o.follow) return;
      if (s3dGone(o, ev.t)) return;
      if (!o.extra && o.layers.some(l => !l.biz && l.t0 < ev.t + 2 && l.t1 > ev.t - .2)) return;   // busy with the script
      const p = s3PosAt(o, ev.t), d = Math.hypot(p.x - q.x, p.z - q.z);
      if (d > ev.r || d < .4) return;
      const r = rng(s3hash(ev.t.toFixed(2) + o.name + ev.kind)), t0 = ev.t + .1 + r() * .35 + d * .03;
      o.looks.push({ t0, t1: t0 + ev.hold, tg: { c: ev.c, p: [q.x, q.z] }, crowd: true });
      if (!o.walker && !p.mv && !o.post.some(pp => pp.kind === 'sit' && pp.t <= t0)) { const y = Math.atan2(q.x - p.x, q.z - p.z); if (Math.abs(wrapA(y - p.yaw)) > 1.3) { o.yawK.push({ t: t0, yaw: y, d: .5 }); if (o.extra) o.yawK.push({ t: t0 + ev.hold + .6, yaw: p.yaw, d: .7 }); } }
      if (ev.react && r() < ev.p && !o.walker) o.layers.push({ t0: t0 + .15, t1: t0 + .15 + (S3_DUR[ev.react] || 1.4), kind: ev.react, pri: -1, biz: true });
      if (ev.expr && r() < .7) o.expr.push({ t: t0, name: ev.expr, d: ev.hold });
    });
  });
}
// gesture poses of the shorts verbs (written into q, blended by the caller's envelope); true when handled
function s3dGest(q, c, l, u, osc, t, Wd) {
  switch (l.kind) {
    case 'flex': { const p = sst(u / .35); armP(q, 1, 80 * p, 72 * p + 7, 118 * p, 0); armP(q, -1, 80 * p, 72 * p + 7, 118 * p, 0); q[Q.spx] -= 4 * p; q[Q.nkx] -= 6 * p; q[Q.lex] -= 10 * Math.max(0, osc(1.3)) * p; q[Q.rex] -= 10 * Math.max(0, osc(1.3, 1)) * p; q[Q.by] += .02 * Math.abs(osc(1.3)) * p; return true; }
    case 'curl': { const a = .5 + .5 * osc(.75), b = .5 + .5 * osc(.75, Math.PI); armP(q, 1, 8, 9, 20 + 120 * a, 0); armP(q, -1, 8, 9, 20 + 120 * b, 0); q[Q.spx] -= 3; return true; }
    case 'lift': { const a = .5 + .5 * osc(.6); armP(q, 1, 0, 95 + 70 * a, 95 - 85 * a); armP(q, -1, 0, 95 + 70 * a, 95 - 85 * a); q[Q.hy] -= .06 * (1 - a); legP(q, 1, 12 * (1 - a), 6, 25 * (1 - a), -12 * (1 - a)); legP(q, -1, 12 * (1 - a), 6, 25 * (1 - a), -12 * (1 - a)); q[Q.nkx] -= 6; return true; }
    case 'bench': { const a = .5 + .5 * osc(.55); q[Q.brx] = -82; q[Q.by] += .3; q[Q.hy] = 0; legP(q, 1, 85, 10, 95, 0); legP(q, -1, 85, 10, 95, 0); armP(q, 1, 90, 14, 90 - 80 * a); armP(q, -1, 90, 14, 90 - 80 * a); return true; }
    case 'present': { const beat = Math.floor(u / 1.6) % 2; if (beat === 0) { armP(q, 1, 20, 70, 15, 0); q[Q.nky] += 20; } else { armP(q, -1, 40 + 15 * Math.max(0, osc(1.2)), 30, 60, 10); armP(q, 1, 30, 25, 50); } q[Q.nkx] += 2 * osc(1.7); return true; }
    case 'pitch': { const a = Math.max(0, osc(1.8)), b = Math.max(0, osc(1.8, Math.PI)); armP(q, 1, 38 + 20 * a, 14, 80 - 25 * a, -12); armP(q, -1, 38 + 20 * b, 14, 80 - 25 * b, -12); q[Q.spx] += 6; q[Q.nkx] += 5 * a; return true; }
    case 'handshake': { const p = sst(u / .4); armP(q, -1, 55 * p, 6, 40, -8); q[Q.rsx] -= 7 * osc(3) * sst((u - .4) / .2); return true; }
    case 'high_five': { const p = sst(u / .35); armP(q, -1, 145 * p, 18, 15, -5); if (u > .42 && u < .55) q[Q.by] += .02; return true; }
    case 'fist_bump': { const p = sst(u / .35), x = sst((u - .55) / .2); armP(q, -1, 78 * p, 6 + 60 * x, 25 + 40 * x, -6); return true; }
    case 'count_money': armP(q, 1, 50, 8, 85, -20); armP(q, -1, 55, 8, 88 + 14 * Math.max(0, osc(4.5)), -26); q[Q.nkx] += 18; return true;
    case 'throw_money': { const f = Math.max(0, osc(2.2)); armP(q, -1, 60 + 85 * f, 20, 40 - 25 * f, 0); armP(q, 1, 48, 10, 80, -18); q[Q.nkx] -= 6; q[Q.by] += .02 * f; return true; }
    case 'check_watch': { const p = sst(u / .3); armP(q, 1, 68 * p, 8, 118 * p, -34 * p); q[Q.nkx] += 22 * p; q[Q.nky] += 14 * p; return true; }
    case 'sip': { const p = Math.max(0, Math.sin(Math.PI * clamp(u / Math.max(.8, (l.t1 - l.t0))))); armP(q, -1, 40 + 55 * p, 6, 80 + 55 * p, -20); q[Q.nkx] -= 10 * p; return true; }
    case 'take_call': armP(q, -1, 40, 26, 150, -8); q[Q.nkz] -= 9; q[Q.nkx] += 3 * osc(.9); armP(q, 1, 20 + 15 * Math.max(0, osc(1.1)), 12, 60); return true;
    case 'record': armP(q, -1, 62, 6, 142, -14); q[Q.spx] += 9; q[Q.nkx] += 2 * osc(1.6); armP(q, 1, 30 + 18 * Math.max(0, osc(1.1)), 12, 70); return true;
    case 'selfie': armP(q, -1, 118, 24, 12, 10); armP(q, 1, 40, 60, 140 - 20 * Math.max(0, osc(1)), 10); q[Q.nkz] += 8; q[Q.nkx] -= 4; return true;
    case 'slam': { const up = u < .38 ? sst(u / .3) : 1 - sst((u - .38) / .06), hit = u >= .42 ? 1 - sst((u - .42) / .5) : 0; armP(q, 1, 40 + 95 * up, 12, 40 + 50 * up); armP(q, -1, 40 + 95 * up, 12, 40 + 50 * up); q[Q.spx] += 18 * hit - 6 * up; q[Q.by] -= .03 * hit; return true; }
    case 'mic_drop': { const p = sst(u / .3); armP(q, -1, 30 * p, 78 * p, 15, 0); q[Q.nkz] += 10 * p; q[Q.nkx] -= 6 * p; if (u > .8) { q[Q.rez] -= 30; } armP(q, 1, 0, 10, 15); return true; }
    case 'kneel': { q[Q.hy] -= .3; legP(q, 1, 88, 4, 92, 2); legP(q, -1, -8, 4, 98, 30); q[Q.spx] += 2; return true; }
    case 'pray': { q[Q.hy] -= .3; legP(q, 1, 0, 4, 100, 30); legP(q, -1, 0, 4, 100, 30); q[Q.by] -= .04; armP(q, 1, 62, 4, 112, -40); armP(q, -1, 62, 4, 112, -40); q[Q.nkx] += 16; return true; }
    case 'meditate': { q[Q.hy] -= .42; legP(q, 1, 88, 42, 135, 0); legP(q, -1, 88, 42, 135, 0); armP(q, 1, 28, 28, 40, 10); armP(q, -1, 28, 28, 40, 10); q[Q.by] += .03 + .02 * osc(.25); q[Q.spx] -= 2 * osc(.25); return true; }
    case 'shiver': { armP(q, 1, 58, -4, 125, 40); armP(q, -1, 58, -4, 125, 40); q[Q.bry] += 3 * Math.sin(TAU * 12 * u); q[Q.hy] -= .06; q[Q.nkx] += 8; return true; }
    case 'double_facepalm': armP(q, 1, 105, 8, 140, -22); armP(q, -1, 105, 8, 140, -22); q[Q.nkx] += 18; q[Q.spx] += 8; q[Q.nky] += 8 * osc(1.4); return true;
    case 'chat': { q[Q.nkx] += 3 * osc(1.5, c.ph * 6); q[Q.nky] += 4 * osc(.6, c.ph * 3); const sp = Math.floor((u + c.ph * 3) / 2.2) % 2 === 0; if (sp) { const beat = Math.max(0, osc(1.1, c.ph * 4)); armP(q, -1, 28 + 22 * beat, 14, 70 + 12 * beat, -10); } else q[Q.nkx] += 7 * Math.max(0, osc(1.6)); return true; }
    case 'wipe': { armP(q, -1, 52 + 8 * Math.sin(TAU * 1.1 * u), 12 + 12 * Math.cos(TAU * 1.1 * u), 40); q[Q.spx] += 12; q[Q.nkx] += 12; return true; }
    case 'admire': { armP(q, -1, 48, 8, 85, -12); q[Q.nkx] += 14; q[Q.nkz] += 6 * osc(.5); return true; }
    case 'fidget': { const s = Math.sin(TAU * u / 2.6); q[Q.spz] += 4 * s; q[Q.hy] -= .015 * Math.abs(s); q[Q.nky] += 10 * Math.sin(TAU * u / 3.4 + 1); armP(q, 1, 6 + 8 * Math.max(0, s), 9, 18); armP(q, -1, 6 + 8 * Math.max(0, -s), 9, 18); legP(q, s > 0 ? 1 : -1, 6 * Math.abs(s), 3, 12 * Math.abs(s), -4 * Math.abs(s)); return true; }
    case 'hips': { const p = sst(u / .4); armP(q, 1, -8 * p, 38 * p + 7, 95 * p, 30 * p); armP(q, -1, -8 * p, 38 * p + 7, 95 * p, 30 * p); q[Q.spz] += 3 * Math.sin(TAU * u / 3); q[Q.nky] += 9 * Math.sin(TAU * u / 2.8); return true; }
    case 'spray': { const jit = 2 * Math.sin(TAU * 9 * u); armP(q, 1, 72 + jit, 14, 30, -18); armP(q, -1, 66 + jit, 10, 22, -10); q[Q.spx] += 8; q[Q.hy] -= .04; legP(q, 1, 18, 5, 14, -6); return true; }
    case 'drive': armP(q, 1, 62, 12, 55, -10); armP(q, -1, 62, 12, 55, -10); q[Q.nky] += 6 * Math.sin(TAU * u / 3.1); return true;
    case 'sniff': { const p = Math.sin(Math.PI * clamp(u / .9)), bag = l.bag;
      if (bag) { armP(q, -1, 40 + 50 * p, 10, 70 + 55 * p, -24 * p); q[Q.nkx] += 22 * p; q[Q.nky] -= 10 * p; q[Q.spx] += 5 * p; }
      else { armP(q, 1, 30 + 70 * p, 12, 80 + 60 * p, -30 * p); q[Q.nkx] -= 6 * p; }
      const sh = u > .55 && u < .95 ? Math.sin(TAU * 14 * u) * (1 - (u - .55) / .4) : 0; q[Q.nkz] += 5 * sh; q[Q.bry] += 2.5 * sh; q[Q.by] += .015 * Math.max(0, Math.sin(Math.PI * clamp((u - .3) / .25))); return true; }
    case 'sneeze': { const a1 = sst(u / .5), b1 = u > .55 ? sst((u - .55) / .1) * (1 - sst((u - .9) / .5)) : 0; q[Q.nkx] += -22 * a1 * (1 - b1) + 30 * b1; q[Q.spx] += -8 * a1 * (1 - b1) + 18 * b1; armP(q, 1, 40 * a1, 20, 60, -10); q[Q.by] += .03 * b1; return true; }
    case 'give': case 'take': { const D = Math.max(.6, l.t1 - l.t0), p = sst(u / .35) * (1 - sst((u - D + .3) / .3)); armP(q, -1, 72 * p, 8, 22 + 20 * (1 - p), -6 * p); q[Q.spx] += 5 * p; q[Q.nkx] += 4 * p; return true; }
    case 'open_bag': { const p = sst(u / .3); armP(q, -1, 62 * p, 8, 58 * p, -10 * p); armP(q, 1, 50 * p, 10, 70 * p, -18 * p); q[Q.nkx] += 14 * p; q[Q.spx] += 4 * p; return true; }
    case 'dj': { const b = s3dBeat(Wd, t), bob = b.on * Math.pow(Math.sin(Math.PI * b.u), 2), bar = Math.floor(b.n / 8) % 2;
      armP(q, 1, 52, 12, 62 + 6 * Math.sin(TAU * b.u), -16); q[Q.spx] += 7;   // left hand on the deck (a little scratch)
      if (bar === 0 || !b.on) armP(q, -1, 18, 150 - 14 * bob, 22, 0); else armP(q, -1, 40, 120 - 30 * bob, 70, -10);   // right hand up (pumping)
      q[Q.nkx] += 9 * bob - 2; q[Q.nkz] += 7; q[Q.by] -= .03 * bob; q[Q.hy] -= .02 * bob; q[Q.spz] += 3 * Math.sin(TAU * (b.n % 2 + b.u) / 2); return true; }
  }
  return false;
}
// motion self-check: per shot, seconds with no camera motion and no visible body motion (QA flags static shots)
function s3dMotionReport(opt = {}) {
  const out = [], dt = opt.dt || .1;
  if (S3.err || !window.THREE) return { shots: out, staticShots: 0, note: 'scene3d unavailable' };
  s3Chains().forEach(chain => {
    let Wd; try { Wd = s3World(chain); } catch (e) { return; }
    const camAt = S3.camAt && S3.camAt.get(chain);
    chain.scenes.forEach(s => (s.s3shots || []).forEach((sh, k) => {
      const a = Math.max(sh.t0, s.a), b = Math.min(sh.t1, s.b); if (b - a < .15) return;
      let camStill = 0, bodyStill = 0, dead = 0, n = 0, prev = null;
      for (let t = a; t < b - dt / 2; t += dt) {
        const cp = (camAt && camAt(t)) || s3CamPose(Wd, sh, t, W / H), d = cp.pos.distanceTo(cp.tgt) || 1;
        const tw = Wd.warp ? Wd.warp(t) : t;
        const st = Wd.chars.filter(c => !s3dGone(c, tw)).map(c => { if (c.kind === 'person') { s3PersonPose(Wd, c, tw); return { c, q: Float32Array.from(c.rig.q), p: s3PosAt(c, tw) }; } const p = s3PosAt(c, tw); return { c, q: null, p }; });
        if (prev) {
          const cam = (cp.pos.distanceTo(prev.cp.pos) + cp.tgt.distanceTo(prev.cp.tgt)) / d / dt;
          const fx = cp.tgt.x - cp.pos.x, fy = cp.tgt.y - cp.pos.y, fz = cp.tgt.z - cp.pos.z, fl = Math.hypot(fx, fy, fz) || 1;
          let body = 0;
          st.forEach(x => {
            const o = prev.st.find(y => y.c === x.c); if (!o) return;
            const h = x.c.rig.height || .5, dx = x.p.x - cp.pos.x, dy = x.p.y + h * .6 - cp.pos.y, dz = x.p.z - cp.pos.z, D = Math.hypot(dx, dy, dz) || 1;
            if ((fx * dx + fy * dy + fz * dz) / (fl * D) < Math.cos(cp.fov * D2R * .62)) return;      // off screen
            if (h / (D * 2 * Math.tan(cp.fov * D2R / 2)) < .12) return;                               // too small to read
            let j = 0; if (x.q && o.q) for (let i = 0; i < NQ; i++) j += Math.abs(x.q[i] - o.q[i]) * (i === Q.by || i === Q.bz || i === Q.hy || i === Q.bx ? 100 : 1);
            const root = Math.hypot(x.p.x - o.p.x, x.p.z - o.p.z) / dt, turn = Math.abs(wrapA(x.p.yaw - o.p.yaw)) / dt;
            body = Math.max(body, j / dt / 60, root / .35, turn / .8);
          });
          const cs = cam < .08, bs = body < 1;
          camStill += cs ? dt : 0; bodyStill += bs ? dt : 0; dead += cs && bs ? dt : 0; n++;
        }
        prev = { cp: { pos: cp.pos.clone(), tgt: cp.tgt.clone() }, st };
      }
      const len = b - a;
      out.push({ scene: s.i, shot: k, t0: +a.toFixed(2), len: +len.toFixed(2), type: sh.type, move: sh.move, subject: sh.subs.map(x => x.c ? x.c.name : x.place ? x.place.name : 'point').join('+'),
        cameraStill: +camStill.toFixed(2), bodyStill: +bodyStill.toFixed(2), dead: +dead.toFixed(2), static: !sh.still && dead > Math.max(.8, len * .5), ...(sh.still ? { still: true } : {}),
        ...(sh._guard ? { subjectVisible: sh._guard.subjectVisible, faceAngle: sh._guard.faceAngle, occluded: sh._guard.occluded, fallback: sh._guard.fallback, headFrac: sh._guard.headFrac, tooSmall: sh._guard.tooSmall, offCentre: sh._guard.offCentre, wallOnLens: sh._guard.wallOnLens } : {}) });
    }));
  });
  const tot = out.reduce((a, x) => a + x.len, 0);
  return { shots: out, staticShots: out.filter(x => x.static).length, deadSeconds: +out.reduce((a, x) => a + x.dead, 0).toFixed(2), cameraStillSeconds: +out.reduce((a, x) => a + x.cameraStill, 0).toFixed(2),
    avgShot: out.length ? +(tot / out.length).toFixed(2) : 0, total: +tot.toFixed(2) };
}
window.__s3MotionReport = opt => { const r = s3dMotionReport(opt); if (S3_DEBUG) r.shots.filter(x => x.static).forEach(x => (window.__errors || []).push(`scene3d motion: scene ${x.scene + 1} shot ${x.shot + 1} (${x.type} ${x.subject}) static for ${x.dead}s of ${x.len}s`)); return r; };

// ---------- frame report (QA): per shot, every named character's head box on screen, facing vs the lens, safe-box fit ----------
// Boxes are in reference pixels of a 1080-wide picture (1080x1920 vertical). The safe box for faces/heads (vertical): the
// central 900x1400, minus the bottom 20% (captions) and the right 10% (platform buttons) → x 90..972, y 260..1536.
// Rules checked per shot (see skills/video-studio/references/spec.md, "scene3d frame report"):
//   headInSafe   the head of every named subject sits inside the safe box (the near shoulder of an over-the-shoulder is exempt)
//   facing       a speaking subject faces the lens within 60° (over-the-shoulder / third-person / authored back angles exempt)
//   fill         dialogue shots (close / medium / address / two-shot with a speaker): the subject spans >= 35% of the height
//   clipped      no named character's head is cut by the picture edge; subjects' shoulders stay inside the picture
//   letterbox    no inset bars / letterbox in vertical format
const S3_SAFE = { x0: 90, x1: 972, y0: 260, y1: 1536 };
function s3dSafeNdc(aspect) {   // the safe box in NDC of a picture of this aspect (vertical: the box above; otherwise 8% margins)
  if (aspect >= 1) return { x0: -.84, x1: .84, y0: -.62, y1: .84 };
  const RW = 1080, RH = RW / aspect; return { x0: S3_SAFE.x0 / RW * 2 - 1, x1: S3_SAFE.x1 / RW * 2 - 1, y1: 1 - S3_SAFE.y0 / RH * 2, y0: 1 - Math.min(S3_SAFE.y1, RH * .8) / RH * 2 };
}
// a character's head as an NDC box (8 corners of its head block), its shoulder line and full-body vertical extent
function s3dHeadBox(Wd, c, tt, cam, V) {
  const sp = s3dSubjPt(c, tt), R = c.rig, gy = Wd.groundY(sp.head[0], sp.head[2]), hy = gy + sp.head[1];
  const hw = c.kind === 'person' && R.B ? R.B.head[0] * (R.sc || 1) / 2 : (R.headW || sp.hh) / 2, hh = sp.hh / 2;
  let x0 = 9, x1 = -9, y0 = 9, y1 = -9, behind = false, nb = 0;
  for (const dx of [-hw, hw]) for (const dy of [-hh, hh]) for (const dz of [-hw, hw]) { V.set(sp.head[0] + dx, hy + dy, sp.head[2] + dz).project(cam); if (V.z > 1) { behind = true; nb++; } x0 = Math.min(x0, V.x); x1 = Math.max(x1, V.x); y0 = Math.min(y0, V.y); y1 = Math.max(y1, V.y); }
  // a head right at the lens (some corners behind it): it fills the picture rather than vanishing from the checks
  if (nb && nb < 8) { x0 = y0 = -2; x1 = y1 = 2; behind = false; }
  // shoulders: the body's width at chest height, across the lens's right vector
  const right = new Wd.T3.Vector3().setFromMatrixColumn(cam.matrixWorld, 0), sw = c.kind === 'person' && R.B ? Math.max(R.B.head[0] / 2, (R.B.torTop || .54) / 2 + (R.B.armW || .14)) * (R.sc || 1) : hw * 1.2, by = gy + sp.y + sp.h * .7;
  let sx0 = 9, sx1 = -9; for (const s of [-1, 1]) { V.set(sp.x + right.x * sw * s, by, sp.z + right.z * sw * s).project(cam); sx0 = Math.min(sx0, V.x); sx1 = Math.max(sx1, V.x); }
  V.set(sp.x, gy + sp.y, sp.z).project(cam); const feet = V.y;
  return { x0, x1, y0, y1, behind, sx0, sx1, feet, top: y1 };
}
function s3dFrameReport(opt = {}) {
  const shots = [], RW = 1080;
  const out = { canvas: { w: W, h: H }, ref: { w: RW, h: Math.round(RW * H / W) }, safe: { ...S3_SAFE }, vertical: VERT, letterbox: false, shots };
  if (S3.err || !window.THREE) return { ...out, note: 'scene3d unavailable' };
  const T3 = window.THREE, V = new T3.Vector3(), cam = new T3.PerspectiveCamera(45, 1, .1, 400);
  // scenes are built lazily: build any scene3d scene not built yet (its shot solver and camera live in the scene's closure)
  SCN.forEach(s => { const v = s.spec.visual; if (v && v.type === 'scene3d' && !(S3.camAtScene && S3.camAtScene[s.i]) && !s.built && typeof build === 'function') { try { build(s); } catch (e) { } } });
  if (typeof evict === 'function' && typeof sceneAt === 'function' && typeof lastT === 'number') evict(sceneAt(lastT));
  s3Chains().forEach(chain => {
    let Wd; try { Wd = s3World(chain); } catch (e) { return; }
    const camAt = S3.camAt && S3.camAt.get(chain);
    chain.scenes.forEach(s => (s.s3shots || []).forEach((sh, k) => {
      const a = Math.max(sh.t0, s.a), b = Math.min(sh.t1, s.b); if (b - a < .15) return;
      const fi = (S3.frameInfo || {})[s.i] || { aspect: W / H, fr: null, bars: false }, aspect = fi.aspect, RH = RW / aspect;
      if (VERT && (fi.fr || fi.bars)) out.letterbox = true;
      const sn = s3dSafeNdc(aspect), toPx = (x, y) => [Math.round((x + 1) / 2 * RW), Math.round((1 - y) / 2 * RH)];
      const subj = sh.subs.filter(x => x.c).map(x => x.c), near = sh.type === 'over_shoulder' && subj.length > 1 ? subj[0] : null;
      const backOk = /^(over_shoulder|third_person|top_down|iso|insert)$/.test(sh.type) || (sh.ang != null && Math.abs(sh.ang) > 100);
      const fillReq = /^(close|medium|address|over_shoulder)$/.test(sh.type);
      const named = Wd.chars.filter(c => !c.extra && !c.crosser && (c.kind === 'person' || c.kind === 'sidekick' || subj.includes(c)));
      const rec = new Map(), us = opt.samples || [.15, .5, .85];
      let camIn = 0, subjSeen = 0, camWhere = null;
      us.forEach(u => {
        const t = a + (b - a) * u, tw = Wd.warp ? Wd.warp(t) : t, cp = (camAt && camAt(t)) || s3CamPose(Wd, sh, t, aspect);
        cam.fov = cp.fov; cam.aspect = aspect; cam.position.copy(cp.pos); cam.up.set(0, 1, 0); cam.lookAt(cp.tgt); cam.updateProjectionMatrix(); cam.updateMatrixWorld();
        const ci = s3dCamInside(Wd, cp.pos, cp.tgt); if (ci) { camIn++; camWhere = camWhere || ci; }
        // the shot's subject on screen: a named subject's head inside the picture, or a subject place's centre in front of the lens
        if (sh.subs.some(x => { if (x.c) { if (s3dGone(x.c, tw)) return false; const hb = s3dHeadBox(Wd, x.c, tw, cam, V); return !hb.behind && hb.x1 > -1 && hb.x0 < 1 && hb.y1 > -1 && hb.y0 < 1; }
          const p = x.place ? x.place.p : x.pt; if (!p) return false; V.set(p[0], Wd.groundY(p[0], p[1]) + 1, p[1]).project(cam); return V.z < 1 && Math.abs(V.x) < 1 && Math.abs(V.y) < 1; })) subjSeen++;
        const seen = [];
        named.forEach(c => {
          if (s3dGone(c, tw)) return;
          const hb = s3dHeadBox(Wd, c, tw, cam, V), isSub = subj.includes(c), q0 = s3PosAt(c, tw); hb.d = Math.hypot(q0.x - cp.pos.x, q0.z - cp.pos.z); seen.push([c, hb]);
          const inFrame = !hb.behind && hb.x1 > -1 && hb.x0 < 1 && hb.y1 > -1 && hb.y0 < 1;
          if (!isSub && !inFrame) return;
          const r = rec.get(c) || { name: c.name, subject: isSub, nearShoulder: c === near, speaking: false, samples: 0, inSafe: true, clipped: false, shoulderCut: false, covered: 0, facing: 0, speakFacing: null, fill: 1, head: null };
          r.samples++; if (inFrame) r.seenN = (r.seenN || 0) + 1;
          const inSafe = !hb.behind && hb.x0 >= sn.x0 && hb.x1 <= sn.x1 && hb.y0 >= sn.y0 && hb.y1 <= sn.y1;
          if (!inSafe) r.inSafe = false;
          if (inFrame && (hb.x0 < -1 || hb.x1 > 1 || hb.y0 < -1 || hb.y1 > 1)) r.clipped = true;
          if (isSub && inFrame && (hb.sx0 < -.985 || hb.sx1 > .985)) r.shoulderCut = true;
          const q = s3PosAt(c, tw), body = c.kind === 'sidekick' ? s3DuoBotYaw(Wd, c, tw) : q.yaw;
          let fa = Math.abs(wrapA(Math.atan2(cp.pos.x - q.x, cp.pos.z - q.z) - body)) / D2R;
          const sy = s3dSpeakFace(Wd, c, t, cp.pos), speaking = sy != null; if (speaking) fa = sy;
          if (c._look && c._look.lk && c._look.lk.camera) fa = Math.min(fa, 20);
          r.facing = Math.max(r.facing, Math.round(fa));
          if (speaking) { r.speaking = true; r.speakFacing = Math.max(r.speakFacing || 0, Math.round(fa)); }
          // vertical span of the body inside the picture (head top to feet, clipped to the frame)
          const span = c.kind === 'sidekick' ? (Math.min(1, hb.y1) - Math.max(-1, hb.y0)) : (Math.min(1, hb.top) - Math.max(-1, hb.feet)) / 2; r.fill = Math.min(r.fill, +Math.max(0, span).toFixed(3));   // a floating sidekick is all face: its screen counts twice
          if (Math.abs(u - .5) < 1e-6 || !r.head) { const p0 = toPx(hb.x0, hb.y1), p1 = toPx(hb.x1, hb.y0); r.head = { x0: p0[0], y0: p0[1], x1: p1[0], y1: p1[1] }; }
          rec.set(c, r);
        });
        // a face covered by someone nearer the lens (head block or torso): the covered fraction of the head box
        seen.forEach(([c, hb]) => { const r = rec.get(c); if (!r || hb.behind) return; const A = Math.max(1e-6, (hb.x1 - hb.x0) * (hb.y1 - hb.y0));
          let cov = 0; seen.forEach(([o, ob]) => { if (o === c || ob.behind || ob.d > hb.d - .05) return; for (const bx of [[ob.x0, ob.x1, ob.y0, ob.y1], [ob.sx0, ob.sx1, ob.feet, ob.y0]]) { const w = Math.min(hb.x1, bx[1]) - Math.max(hb.x0, bx[0]), h2 = Math.min(hb.y1, bx[3]) - Math.max(hb.y0, bx[2]); if (w > 0 && h2 > 0) cov = Math.max(cov, w * h2 / A); } });
          r.covered = Math.max(r.covered, +cov.toFixed(2)); });
      });
      const chars = [...rec.values()], problems = [];
      chars.forEach(r => {
        if (r.subject && !r.nearShoulder && !r.inSafe && !/^(wide|iso|top_down|aftermath|insert)$/.test(sh.type)) problems.push(`head of ${r.name} outside the safe box`);
        if (r.clipped && !r.nearShoulder) problems.push(`head of ${r.name} cut by the frame edge`);
        if (r.subject && !r.nearShoulder && !r.seenN && subj.length > 1) problems.push(`${r.name} (a subject) is out of the picture`);
        if (r.subject && !r.nearShoulder && r.covered > .4) problems.push(`face of ${r.name} ${Math.round(r.covered * 100)}% covered by someone nearer the lens`);
        if (r.shoulderCut && !r.nearShoulder && /^(medium|full|address)$/.test(sh.type) && subj.length > 1) problems.push(`shoulder of ${r.name} at the frame edge`);
        if (r.speaking && r.subject && !r.nearShoulder && !backOk && r.speakFacing > 60) problems.push(`${r.name} speaks ${r.speakFacing}° away from the lens`);
        if (r.speaking && !r.subject && !backOk && !/^(wide|aftermath)$/.test(sh.type) && r.speakFacing > 100) problems.push(`the back of ${r.name}'s head while ${r.name} speaks`);
      });
      const cameraInside = camIn > 0, noSubject = sh.subs.length > 0 && subjSeen === 0;
      if (cameraInside) problems.push('camera inside geometry: ' + camWhere);
      if (noSubject) problems.push('no subject visible');
      const spkSub = chars.filter(r => r.subject && !r.nearShoulder && r.speaking);
      if (fillReq && spkSub.length && Math.max(...spkSub.map(r => r.fill)) < .35) problems.push(`speaker fills ${Math.round(Math.max(...spkSub.map(r => r.fill)) * 100)}% of the height`);
      shots.push({ scene: s.i, shot: k, t0: +a.toFixed(2), t1: +b.toFixed(2), type: sh.type, move: sh.move, subjects: subj.map(c => c.name), fallback: !!sh._fb, solve: { zoom: +(sh.zoom || 1).toFixed(2), wider: sh._wideK ?? 1, higher: sh._elAdd ?? 0, az: sh._azOff == null ? null : Math.round(sh._azOff / D2R), fit: sh._fit ? { k: +sh._fit.k.toFixed(2), x: +sh._fit.x.toFixed(2), y: +sh._fit.y.toFixed(2), with: sh._fitInc } : null }, chars, cameraInside, noSubject, ok: !problems.length, problems });
    }));
  });
  out.bad = shots.filter(x => !x.ok).length;
  return out;
}
window.__s3FrameReport = opt => s3dFrameReport(opt || {});
// set audit (tests): every place of every chain's set whose standing point lies inside a solid's footprint (a table, a
// screen, a counter; margin m) -> [{set, place, p, solid}] ; places that are meant to be on a solid (none today) would be listed
window.__s3PlaceAudit = (m = .2) => {
  const out = [], P = new window.THREE.Vector3();
  s3Chains().forEach(chain => { let Wd; try { Wd = s3World(chain); } catch (e) { out.push({ set: String(chain.scenes[0].spec.visual.set && chain.scenes[0].spec.visual.set.kind), error: e.message }); return; }
    Wd.placeList.forEach(pl => { const pts = [pl.p].concat(pl.spots ? Object.values(pl.spots).flatMap(sp => Array.isArray(sp) ? sp.map(x => x.p) : sp && sp.p && sp.y == null ? [sp.p] : []) : []);
      pts.forEach(p => { if (!p) return; P.set(p[0], 1, p[1]);
        const b = Wd.solids.find(b => b.max.y > .45 && b.min.y < 1.6 && !s3dEncl(b, P) && p[0] > b.min.x - m && p[0] < b.max.x + m && p[1] > b.min.z - m && p[1] < b.max.z + m);
        const b2 = b || Wd.solids.find(b => b.max.y > .45 && b.max.y < 2.6 && p[0] > b.min.x - m && p[0] < b.max.x + m && p[1] > b.min.z - m && p[1] < b.max.z + m && (b.max.x - b.min.x) < 8 && (b.max.z - b.min.z) < 8);
        if (b2) out.push({ set: Wd.set.kind, place: pl.name, p: p.map(v => +v.toFixed(2)), solid: [[b2.min.x, b2.min.z], [b2.max.x, b2.max.z]].map(a => a.map(v => +v.toFixed(2))) }); }); }); });
  return out;
};

// ---------- cutaway gags: spray streams, growing piles, group photos ----------
const S3D_STUFF = {
  foam: { cols: ['#f4f1ea', '#e6eef2', '#ffffff'], blob: 1, flat: 0 }, snow: { cols: ['#ffffff', '#e3eefa', '#cfe0f2'], blob: 1, flat: 0 },
  confetti: { cols: ['#e8574e', '#f2c23a', '#4fa3d9', '#6cc26a', '#c46ad1'], blob: .35, flat: 1 }, cash: { cols: ['#6dbb5a', '#58a24a', '#86cf72'], blob: .6, flat: 1 },
  paper: { cols: ['#f7f5ef', '#e9e6dc', '#ffffff'], blob: .7, flat: 1 }, water: { cols: ['#5aa7d8', '#7cc0e8', '#4b93c4'], blob: .5, flat: 0, puddle: true },
};
const s3dStuff = w => S3D_STUFF[{ money: 'cash', bills: 'cash', dollars: 'cash', paperwork: 'paper', papers: 'paper', documents: 'paper', bubbles: 'foam', soap: 'foam', ice: 'snow', glitter: 'confetti' }[s3n(w)] || s3n(w)] || S3D_STUFF.foam;
// a pile that grows over [t0, t0+dur] (world time) at a point or around a character's feet; stays as aftermath; optional name = a place
function s3dPile(Wd, at, o) {
  const K = Wd.K, T3 = Wd.T3, st = s3dStuff(o.what), size = clamp(s3num(o.size, .9), .3, 4), n = Math.round(clamp(26 * size, 14, 70));
  const g = new T3.Group(); Wd.scene.add(g);
  const r = rng(s3hash('pile' + at.p.join(',') + o.what + (o.t0 || 0).toFixed(2)));
  const parts = [];
  if (o.stack && !st.puddle) {   // a tall neat stack: `count` sheets (bills, cards, notes) squared up, in columns of 40, growing upward
    const cnt = Math.round(clamp(s3num(o.count, 40), 3, 160)), th = st.flat ? .022 : .07, cols = Math.ceil(cnt / 40), sw = st.flat ? .34 : .22;
    for (let i = 0; i < cnt; i++) { const ci = Math.floor(i / 40), li = i % 40, cx = (ci - (cols - 1) / 2) * (sw + .08), col = st.cols[i % st.cols.length];
      const m = st.flat ? K.box(g, col, sw, th * .9, sw * .72, cx + (r() - .5) * .012, th * (li + .5), (r() - .5) * .012, { ry: (r() - .5) * .05, cast: li % 8 === 0 }) : K.box(g, col, sw, th * .9, sw, cx, th * (li + .5), 0, { cast: li % 4 === 0 });
      parts.push({ m, lv: i / cnt, s: m.scale.clone() }); m.visible = false; }
    const P = { g, at, t0: o.t0 ?? -1e9, dur: Math.max(.1, s3num(o.dur, 2.5)), c: at.c || null, size, stack: cnt };
    Wd.anims.push(t => { const k = clamp((t - P.t0) / P.dur), base = P.c ? s3PosAt(P.c, Math.min(t, P.t0 + P.dur)) : { x: at.p[0], z: at.p[1] };
      g.position.set(base.x, Wd.groundY(base.x, base.z), base.z); parts.forEach(pp => { pp.m.visible = k > pp.lv; }); });
    if (o.name) { const pl = { name: String(o.name), kind: 'pile', p: at.p.slice(), face: 0, view: null, r: 1.6, spots: {}, aliases: [s3n(o.name), 'pile', 'stack'], y: 0 }; Wd.places[s3n(o.name)] = pl; Wd.placeList.push(pl); P.place = pl; }
    (Wd.piles = Wd.piles || []).push(P);
    return P;
  }
  if (st.puddle) { const m = K.cyl(g, st.cols[0], size, .03, 0, .015, 0, 16, { cast: false }); parts.push({ m, lv: 0, s: 1, puddle: true }); }
  for (let i = 0; i < n; i++) {
    const lv = i / n, a = r() * TAU, d = size * Math.sqrt(r()) * (1 - lv * .55), h = size * .62 * (1 - (d / size) ** 2) * (.25 + lv * .85);
    const col = st.cols[i % st.cols.length], sz = (st.flat ? .14 : .2 + r() * .14) * Math.sqrt(size) * (st.puddle ? .5 : 1);
    const m = st.flat ? K.box(g, col, sz * 1.6, sz * .18, sz, Math.sin(a) * d, h, Math.cos(a) * d, { ry: r() * 3, rx: (r() - .5) * .6, cast: false }) : K.ico(g, col, sz, Math.sin(a) * d, h, Math.cos(a) * d, { cast: i % 3 === 0 });
    parts.push({ m, lv, s: m.scale.clone() }); m.visible = false;
  }
  const P = { g, at, t0: o.t0 ?? -1e9, dur: Math.max(.1, s3num(o.dur, 2.5)), c: at.c || null, size };
  Wd.anims.push(t => {
    const k = clamp((t - P.t0) / P.dur);
    const base = P.c ? s3PosAt(P.c, Math.min(t, P.t0 + P.dur)) : { x: at.p[0], z: at.p[1] };
    g.position.set(base.x, Wd.groundY(base.x, base.z), base.z);
    parts.forEach(pp => { const u = pp.puddle ? k : clamp((k - pp.lv * .92) / .08); pp.m.visible = u > 0; if (u > 0) pp.m.scale.copy(pp.s).multiplyScalar(pp.puddle ? Math.max(.05, k) : E.outBack(u)); });
  });
  if (o.name) { const pl = { name: String(o.name), kind: 'pile', p: at.p.slice(), face: 0, view: null, r: size * 1.6 + 1, spots: {}, aliases: [s3n(o.name), 'pile', 'mess', 'aftermath'], y: 0 }; Wd.places[s3n(o.name)] = pl; Wd.placeList.push(pl); P.place = pl; }
  (Wd.piles = Wd.piles || []).push(P);
  return P;
}
// a stream of stuff from the actor's hands to the target (arcing, deterministic), plus a nozzle; feeds a pile at the target
function s3dSpray(Wd, c, a, t0, tg, dur) {
  const T3 = Wd.T3, K = Wd.K, st = s3dStuff(a.what || a.item || 'foam'), N = 46, flight = .7;
  const g = new T3.Group(); Wd.scene.add(g);
  const geo = new T3.IcosahedronGeometry(1, 0), mats = st.cols.map(col => new T3.MeshBasicMaterial({ color: new T3.Color(col) }));
  const ms = []; for (let i = 0; i < N; i++) { const m = new T3.Mesh(geo, mats[i % mats.length]); m.visible = false; m.scale.setScalar(st.flat ? .05 : .09); g.add(m); ms.push(m); }
  const noz = new T3.Group(); K.cyl(noz, '#3a3a44', .07, .5, 0, 0, .25, 8); K.cone(noz, '#e8574e', .1, .16, 0, 0, .52, 8); noz.children.forEach(m => { m.rotation.x = Math.PI / 2; }); noz.visible = false; Wd.scene.add(noz);
  const rate = N / flight, end = t0 + dur;
  const dst = t => tg ? (tg.c ? (() => { const q = s3PosAt(tg.c, t); return [q.x, (tg.c.rig.height || 1) * .55, q.z]; })() : [tg.p[0], (tg.y && !tg.place ? tg.y : .4), tg.p[1]]) : (() => { const q = s3PosAt(c, t); return [q.x + Math.sin(q.yaw) * 4, .3, q.z + Math.cos(q.yaw) * 4]; })();
  Wd.anims.push(t => {
    const on = t >= t0 && t < end + flight;
    noz.visible = t >= t0 - .2 && t < end + .3;
    const q = s3PosAt(c, t), d = dst(t), src = [q.x + Math.sin(q.yaw) * .55, Wd.groundY(q.x, q.z) + (c.rig.height || 1) * .5, q.z + Math.cos(q.yaw) * .55];
    if (noz.visible) { noz.position.set(src[0] - Math.sin(q.yaw) * .3, src[1], src[2] - Math.cos(q.yaw) * .3); noz.rotation.y = Math.atan2(d[0] - src[0], d[2] - src[2]); }
    ms.forEach((m, i) => {
      if (!on) { m.visible = false; return; }
      const cyc = Math.floor(((t - t0) * rate - i) / N), te = t0 + (cyc * N + i) / rate, s = (t - te) / flight;
      if (te < t0 || te > end || s < 0 || s > 1) { m.visible = false; return; }
      const h = s3hash(i + ':' + cyc), jx = ((h % 100) / 100 - .5) * .5, jz = (((h >> 7) % 100) / 100 - .5) * .5, arc = .9 + ((h >> 13) % 50) / 100;
      m.visible = true;
      m.position.set(lerp(src[0], d[0] + jx, s), lerp(src[1], d[1], s) + arc * 4 * s * (1 - s), lerp(src[2], d[2] + jz, s));
      m.rotation.set(s * 6 + i, s * 4, 0);
    });
  });
  c.layers.push({ t0, t1: end, kind: 'spray', tg });
  if (a.pile !== false && tg) s3dPile(Wd, tg.c ? { p: [0, 0], c: tg.c } : { p: tg.p.slice() }, { what: a.what || a.item || 'foam', size: a.size, t0: t0 + flight * .8, dur: dur, name: a.name || a.pile_name });
  s3dEvent(Wd, c, 'spray', t0);
  return end;
}
// everyone assembles in staggered rows facing the lens, front row kneeling; then a flash and a freeze frame
function s3dGroupPhoto(Wd, a, t0, tg, dur) {
  let mem = a.who != null && !['everyone', 'everybody', 'all'].includes(s3n(a.who)) ? s3WhoList(Wd, a.who, null) : Wd.chars.filter(c => !c.extra && c.kind === 'person');
  const named = Wd.chars.filter(c => !c.extra);
  const ctr = tg ? tg.p.slice() : (() => { let x = 0, z = 0; named.forEach(c => { const q = s3PosAt(c, t0); x += q.x; z += q.z; }); return named.length ? [x / named.length, z / named.length] : Wd.home.slice(); })();
  const extraN = clamp(Math.round(s3num(a.extras ?? a.count, 8)), 0, 16);
  if (s3n(a.who) !== '' && !['everyone', 'everybody', 'all', ''].includes(s3n(a.who ?? 'everyone'))) { /* named group only */ }
  else Wd.chars.filter(c => c.extra && c.kind === 'person' && !c.crosser && !c.follow).map(c => { const q = s3PosAt(c, t0); return { c, d: Math.hypot(q.x - ctr[0], q.z - ctr[1]) }; }).sort((x, y) => x.d - y.d).slice(0, extraN).forEach(x => mem.push(x.c));
  mem = [...new Set(mem)].filter(c => c.kind === 'person');
  if (!mem.length) return t0;
  const f = tg && tg.face != null ? tg.face : (Wd.kind === 'town' ? (Math.abs(ctr[1]) > 3 ? (ctr[1] > 0 ? 0 : Math.PI) : Math.PI / 2) : 0);
  const fw = [Math.sin(f), Math.cos(f)], rt = [Math.cos(f), -Math.sin(f)];
  // named cast in the middle of the front rows, extras around
  mem.sort((x, y) => (x.extra ? 1 : 0) - (y.extra ? 1 : 0));
  const per = a.row ? Math.max(1, Math.min(8, mem.length)) : 5, rows = []; mem.forEach((c, i) => { const r = Math.floor(i / per); (rows[r] = rows[r] || []).push(c); });
  let last = t0;
  rows.forEach((row, ri) => row.forEach((c, j) => {
    const k = j - (row.length - 1) / 2, x = ctr[0] + rt[0] * (k * .82 + (ri % 2) * .41) - fw[0] * ri * .75, z = ctr[1] + rt[1] * (k * .82 + (ri % 2) * .41) - fw[1] * ri * .75;
    if (c.walker && c.walkEnd == null) { const q = s3PosAt(c, t0); c.x0 = q.x; c.z0 = q.z; c.yaw0 = q.yaw; c.walkEnd = t0; }
    c.activity = null;
    const q = s3PosAt(c, t0), far = Math.hypot(q.x - x, q.z - z);
    let t = t0 + (ri * per + j) * .06;
    if (far > 14) { c.moves.push({ t0: t, cv: s3Curve([[q.x, q.z], [x, z]], 0), v: 1e3, ta: .001, T: .021, gait: 'walk', dir: 1, C: 1, tp: true }); t += .05; }
    else if (far > .2) t = s3Move(Wd, c, { speed: far > 5 ? 1.25 : 1 }, t, far > 5 ? 'run' : 'walk', { p: [x, z] });
    c.yawK.push({ t, yaw: f, d: .4 });
    last = Math.max(last, t + .4);
    c._photo = { row: ri, t };
  }));
  const tf = Math.max(t0 + dur, last + .8);
  mem.forEach(c => { const p = c._photo; if (p.row === 0 && rows.length > 1) c.layers.push({ t0: p.t + .2, t1: tf + 1.4, kind: 'kneel', biz: true }); c.layers.push({ t0: p.t + .3, t1: tf - .05, kind: 'fidget', pri: -1, biz: true }); if (c.rig.B && ((s3hash(c.name) % 3) === 0)) c.layers.push({ t0: tf - .6, t1: tf + 1.4, kind: 'cheer' }); c.expr.push({ t: tf - .8, name: 'happy', d: 2.4 }); c.looks.push({ t0: p.t + .3, t1: tf + 1.4, camera: true }); });
  if (!a.row) { Wd.warps.push({ a: tf, b: tf + 1.3, k: 0 }); Wd.vfx.push({ kind: 'flash', a: tf, b: tf + 1.3 }, { kind: 'freeze', a: tf, b: tf + 1.3 }); }
  (Wd.photos = Wd.photos || []).push({ a: t0, b: tf + 1.3, mem, f, ctr });
  if (a.banner || a.text) { const txt = String(a.banner || a.text).slice(0, 40); try { if (typeof s3Banner === 'function') s3Banner(Wd, { text: txt, p: [ctr[0] - fw[0] * (rows.length * .75 + .6), ctr[1] - fw[1] * (rows.length * .75 + .6)], face: f }); else { const bx = Wd.K.grp(Wd.scene, ctr[0] - fw[0] * (rows.length * .75 + .5), 0, ctr[1] - fw[1] * (rows.length * .75 + .5), f); Wd.K.sign(bx, txt, 3.4, .6, 0, 2.5, 0, { bg: '#e8574e', fg: '#ffffff' }); [-1.6, 1.6].forEach(x => Wd.K.box(bx, '#5a4636', .07, 2.7, .07, x, 1.35, 0)); Wd.anims.push(t => { bx.visible = t >= t0 - .05; bx.scale.y = t >= t0 ? Math.max(.01, E.outBack(clamp((t - t0) / .4))) : .01; }); } } catch (e) { s3warn('banner: ' + e.message); } }
  return tf + 1.3;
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
    case 'palms': { const b = Math.max(0, osc(1.3, c.ph * 4)); armP(q, 1, 40 + 8 * b, 26, 72 - 8 * b, 24); armP(q, -1, 40 + 8 * b, 26, 72 - 8 * b, 24); q[Q.nkx] += 3 * b; q[Q.spx] += 2; break; }
    case 'count_fingers': armP(q, -1, 52, 18, 118, -6); armP(q, 1, 34, 14, 84, -18); q[Q.nkx] += 4; q[Q.nky] -= 6; break;
    case 'flinch': q[Q.spx] -= 8; q[Q.nkx] -= 8; armP(q, 1, 25, 30, 60); armP(q, -1, 25, 30, 60); q[Q.by] += .03; break;
    case 'gesture': default: { if (s3dGest(q, c, l, u, osc, t, Wd)) break; const p = Math.sin(Math.PI * clamp(u / 1.2)); armP(q, -1, 30 + 25 * p, 12, 75, -12); q[Q.nkx] += 6 * p; break; }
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
  if (c.activity && !ps.mv) { let k = c.activity === 'talk2' ? 'talk' : c.activity; if (k === 'talk') { const sp = Math.floor(t / Wd.per(2.6)) % 2 === (c.activity === 'talk2' ? 1 : 0); if (!sp) k = 'nod'; } if (k !== 'idle' && k !== 'look') { S3_TMP.set(q); s3GestPose(S3_TMP, c, { kind: k }, t + ph * 10, t, Wd); const ka = 1 - s3dStillW(c, t); for (let i = 0; i < NQ; i++) q[i] = lerp(q[i], S3_TMP[i], ka); } }
  // locomotion
  const w = (c.walker && !(c.walkEnd != null && t >= c.walkEnd)) ? 1 : (ps.gait === 'drive' ? 0 : sst(ps.mv * 1.4));
  if (w > 0.001 && (ps.m || c.walker)) { const g = ps.gait || 'walk', G = S3_GAIT[g] || S3_GAIT.walk; s3Gait(q, c, g, frac(ps.d / Math.max(.1, !ps.m ? G.C * (B.legT + B.legS) / .58 * R.sc : ps.m.C) + ph), w, B); }
  // posture
  const pst = s3PostAt(c, t);
  let post = null;
  if (pst) {
    const prev = c.post[c.post.indexOf(pst) - 1], k = pst.d > 0 ? sst((t - pst.t) / pst.d) : 1;
    post = { cur: pst, prev, k };
    const apply = (kind, wgt, seat) => {
      if (wgt <= 0) return;
      S3_TMP.set(q);
      if (kind === 'sit') { const sh = (seat ? seat.h : .46) - (R.hipY - .02) * R.sc; S3_TMP[Q.by] = sh; S3_TMP[Q.bz] = -.12; legP(S3_TMP, 1, 88, 5, 92, 4); legP(S3_TMP, -1, 88, 5, 92, 4); S3_TMP[Q.hy] = 0; armP(S3_TMP, 1, 30, 10, 50, -10); armP(S3_TMP, -1, 30, 10, 50, -10); S3_TMP[Q.spx] -= 2;
        if (seat && seat.desk) { armP(S3_TMP, 1, 44, 12, 52, -22); armP(S3_TMP, -1, 44, 12, 52, -22); S3_TMP[Q.spx] += 5; } }   // duo desk: forearms on the desk top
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
    const ew = (l.pri < 0 && (ps.mv > .1) ? e * .0 : e) * (l.kind === 'talk' || !c.stills ? 1 : 1 - s3dStillW(c, t));
    for (let i = 0; i < NQ; i++) q[i] = lerp(q[i], S3_TMP[i], ew);
  }
  // look-at (head first, then a little body)
  let look = null;
  for (const lk of c.looks) if (t >= lk.t0 - .3 && t <= lk.t1 + .4) look = lk;
  c._look = look ? { lk: look, e: S3_ENV(t, look.t0, look.t1, .35, .4) } : null;
  if (look && look.tg) {
    const tp = look.tg.c ? s3PosAt(look.tg.c, t) : { x: look.tg.p[0], z: look.tg.p[1] };
    const ty = look.tg.c ? (look.tg.c.kind === 'sidekick' ? s3PosAt(look.tg.c, t).y + look.tg.c.rig.height * .55 : look.tg.c.rig.height * .9) : (look.tg.y ?? 1.2);
    const yaw = Math.atan2(tp.x - ps.x, tp.z - ps.z), dy = wrapA(yaw - ps.yaw) * 180 / Math.PI, dist = Math.hypot(tp.x - ps.x, tp.z - ps.z) + .01;
    const pitch = -Math.atan2(ty - (R.fac ? s3dSubjPt(c, t).head[1] : R.height * .9), dist) * 180 / Math.PI, e = c._look.e;
    q[Q.nky] = lerp(q[Q.nky], clamp(dy * .75, -65, 65), e); q[Q.spy] += clamp(dy * .25, -20, 20) * e; q[Q.nkx] = lerp(q[Q.nkx], clamp(pitch, -30, 35), e);
  }
  return ps;
}
function s3Held(c, t) {
  const h = { R: null, both: null, head: null };
  for (const p of c.props) { if (p.t > t) break; if (p.tmp != null && t > p.tmp) continue;   // an expired temporary item: whatever was held before is back
 h[p.slot] = p.item; if (p.slot === 'both' && p.item) h.R = null; if (p.slot === 'R' && p.item) h.both = null; }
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
  if (R.fing) s3DuoHandPose(Wd, c, t);
  // held props (built once per item, shown when held)
  const held = s3Held(c, t);
  const show = (slot, parent, item, setup) => {
    const key = slot + ':' + (item || ''); let cur = R.held[slot];
    if (cur && cur.key !== key) { cur.g.visible = false; cur = null; }
    if (!item) { R.held[slot] = null; return; }
    if (!cur && slot === 'head' && s3HatStyle(item) && typeof s3Hat === 'function') {   // a real hat on the head (party hat rule, wear verb)
      const cache = R.propG[key] || (R.propG[key] = (() => { const g = new Wd.T3.Group(), [hw, hh, hd] = R.B.head, pal = Wd.pal || {}; g.userData.hat = s3HatStyle(item);
        s3Hat(Wd.K, g, s3HatStyle(item), pick2(pal.awn || ['#c9567a', '#f6d55c', '#3a8a5a', '#3a6ab0'], s3hash(c.name)), hw, hh, hd, m => m, { mc: x => x, ps2: R.style === 'ps2' || R.style === 'faceted' }); parent.add(g); return { key, g }; })());
      cache.g.visible = true; R.held[slot] = cache; return;
    }
    if (!cur) { const cache = R.propG[key] || (R.propG[key] = (() => { const g = s3Prop(Wd.K, item, { seed: slot === 'head' ? 0 : s3hash(c.name), alt: s3hash(c.name) % 2, scale: (item === 'fish' ? (slot === 'head' ? 1.7 : c.extra ? .85 : 1) : 1) * (slot === 'head' || c.extra ? 1 : s3dHeldBoost(item)) }); parent.add(g); setup(g); return { key, g }; })()); cache.g.visible = true; R.held[slot] = cache; }
  };
  show('R', R.hand[1], held.R, g => { g.rotation.set(-Math.PI / 2 + .25, 0, 0); g.position.set(0, -.04, .02); if (/umbrella|balloon|sign|briefcase|lantern/.test(held.R)) { g.rotation.set(0, 0, 0); } if (held.R === 'briefcase' || held.R === 'lantern') g.position.set(0, -.02, 0); if (held.R === 'phone') { g.rotation.set(-1.2, Math.PI, 0); } if (held.R === 'fish') { g.rotation.set(0, Math.PI / 2, 0); g.position.set(-.06, -.05, .02); } });
  c._bagG = held.R === 'bag' && R.held.R ? R.held.R.g : null;   // posed after every limb is set (Wd.anims), so a seek never sees last frame's arm
  if (R.face && R.face.powder) R.face.powder.visible = s3dPowder(c, t);
  if (R.face && R.face.dust) R.face.dust.visible = (c.dusts || []).some(w => t >= w.a && t < w.b);
  show('both', R.spine, held.both, g => { g.position.set(0, R.B.torH * .45, R.B.torD / 2 + .1); g.rotation.set(0, 0, 0); });
  show('head', R.head, held.head, g => { g.position.set(0, R.B.head[1] / 2 + .02, 0); if (s3PropKind(held.head) === 'fish') { g.rotation.set(0, Math.PI / 2, 0); g.position.z = 0; g.position.x = -.3; } });
  // face
  let en = c.expr0;
  for (const e of c.expr) { if (e.t > t) break; if (t <= e.t + e.d) en = e.name; }
  if (ps.mv > .3 && ps.gait === 'run' && en === 'neutral') en = 'determined';
  for (const l of c.layers) if (t >= l.t0 && t <= l.t1) { const m = { wave: 'happy', cheer: 'happy', laugh: 'laugh', cry: 'sad', facepalm: 'bored', panic: 'panic', stomp: 'angry', shake_head: 'deadpan', think: 'confused', dance: 'happy', stretch: 'sleepy' }[l.kind]; if (m && !c.expr.some(e => e.t >= l.t0 - .1 && e.t <= l.t1)) en = m; }
  s3FaceSet.cam = cam;   // [F-FACE hook]
  s3FaceSet(Wd, c, S3_EXPR[en] || S3_EXPR.neutral, t, c.layers.some(l => l.kind === 'talk' && t >= l.t0 && t <= l.t1) || (c.layers.some(l => l.kind === 'chat' && t >= l.t0 && t <= l.t1 && Math.floor((t - l.t0 + c.ph * 3) / 2.2) % 2 === 0) ? 'chat' : false));
  s3dPop(c, t);
}
function s3FaceSet(Wd, c, E_, t, talking) {
  if (typeof s3FaceUpdate === 'function' && c.rig.face && c.rig.face.fs) return s3FaceUpdate(Wd, c, E_, t, talking, s3FaceSet.cam);   // [F-FACE hook] 46g: speech-driven face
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
    const w = ws[k]; if (talking !== 'chat' && w && t <= w.e + .02) { const u = (t - w.s) / Math.max(.06, w.e - w.s); open = Math.sin(Math.PI * clamp(u)) * (.55 + .45 * ((s3hash(w.w) % 100) / 100)) * (.75 + .25 * Math.sin(TAU * 7 * t)); }
    else if (!ws.length || talking === 'chat') open = Math.max(0, Math.sin(TAU * 3.1 * t + c.ph * 9) * Math.sin(TAU * .9 * t + c.ph * 3));
    if (open > .15) mk = 'open';
  }
  for (const n in F.mouths) F.mouths[n].visible = n === mk;
  const ms = E_.ms || 1;
  if (mk === 'open') F.mouths.open.scale.set(.11 * (talking ? .9 : ms), .09 * (talking ? Math.max(.25, open * 1.3) : ms), 1);
  else F.mouths[mk].scale.x = (mk === 'flat' ? .12 : mk === 'o' ? .075 : mk === 'grin' ? .17 : mk === 'smile' ? .16 : F.mouths[mk].scale.x) * (mk === 'flat' || mk === 'o' ? ms : 1);
  F.blush.forEach(b => { b.visible = !!E_.blush; });
}
function s3dPop(c, t) {   // spawn / despawn: a quick scale pop (overshoot in, squash out)
  const R = c.rig; if (!c.pops.length && R._s0 == null) return; if (R._s0 == null) R._s0 = R.root.scale.x;
  let s = 1; for (const p of c.pops) { const u = (t - p.t) / (p.dir > 0 ? .35 : .3); if (u >= 0 && u < 1) s = p.dir > 0 ? Math.max(.01, E.outBack(u)) : Math.max(.01, (1 - u) * (1 - u) * (1 + 1.4 * u)); }
  R.root.scale.setScalar(R._s0 * s);
}
function s3ApplyCreature(Wd, c, t) {
  if (c.kind === 'sidekick') return s3DuoApplyBot(Wd, c, t);
  const R = c.rig, ps = s3PosAt(c, t), per = Wd.per, ph = c.ph;
  const gy = Wd.groundY(ps.x, ps.z);
  R.root.position.set(ps.x, gy + ps.y, ps.z); R.root.rotation.y = ps.yaw; s3dPop(c, t);
  { const pst = c.post.length ? s3PostAt(c, t) : null; R.root.visible = !(pst && pst.kind === 'gone'); }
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
  // to-camera address (early-2000s console cutscene): medium, eye level, subject off-centre, looking into the lens
  address: { fh: 2.05, fov: 38, el: 3, ty: .76, mw: 2.7, off: .2 },
  // aftermath: a wide that holds the named pile / prop and the speaker together
  aftermath: { fh: 4.2, fov: 44, el: 16, ty: .5, mw: 3.8 }, reveal: 'aftermath', result: 'aftermath', tocamera: 'address', direct: 'address', confessional: 'address', talkinghead: 'address', piece: 'address',
  // game: third-person follow camera behind a character
  third_person: { fh: 2.6, fov: 50, el: 13, ty: .9, mw: 2.8 }, thirdperson: 'third_person', behind: 'third_person', gameplay: 'third_person', game: 'third_person', tps: 'third_person',
};
const s3ShotType = s => { let k = s3n(s); if (S3_SHOT[k] && typeof S3_SHOT[k] === 'string') k = S3_SHOT[k]; return S3_SHOT[k] ? k : null; };
const S3_MOVES = ['glide', 'push', 'pull', 'orbit', 'static', 'handheld', 'drone', 'rise', 'crane', 'snap', 'follow', 'pan', 'drift', 'whip', 'lead', 'flyin', 'follow3p', 'auto'];
const s3Move_ = s => { const k = s3n(s); const m = { dolly: 'push', dollyin: 'push', pushin: 'push', zoomin: 'push', zoom: 'push', dollyout: 'pull', pullback: 'pull', zoomout: 'pull', reveal: 'pull', truck: 'drift', slide: 'glide', track: 'glide', tracking: 'glide', lift: 'crane', jib: 'crane', still: 'static', locked: 'static', lockedoff: 'static', shaky: 'handheld', snapzoom: 'snap', punchin: 'snap', whippan: 'whip', whipto: 'whip', aerial: 'drone', circle: 'orbit', arc: 'orbit', float: 'drift', sway: 'handheld', dollyfollow: 'follow', walkandtalk: 'lead', backtrack: 'lead', mission: 'flyin', missionstart: 'flyin', thirdperson: 'follow3p', default: 'auto' }[k] || k; return S3_MOVES.includes(m) ? (m === 'auto' ? null : m) : null; };
function s3ShotList(v) {
  let shots = asArr(v.shots).filter(x => x && (typeof x === 'object' || typeof x === 'string')).map(x => typeof x === 'string' ? { shot: x } : x);
  if (!shots.length && (v.shot || v.subject || v.camera)) shots = [{ shot: v.shot, subject: v.subject, camera: v.camera, angle: v.angle }];
  // montage: a rapid run of short shots from a list ("Milo lifts", {"who":"Milo","do":"laptop","shot":"insert"}, …)
  const mt = Array.isArray(v.montage) ? { items: v.montage } : (v.montage && typeof v.montage === 'object' ? v.montage : null);
  if (mt) {
    const items = asArr(mt.items || mt.shots).slice(0, 16), each = clamp(s3num(mt.each, .55), .25, 2);
    const sizes = ['close', 'medium', 'insert', 'close', 'low', 'medium'];
    items.forEach((it, k) => { if (it == null) return; const o = typeof it === 'string' ? { actions: [it] } : { ...it };
      if (!o.actions && !o.action && (o.do || o.verb)) o.actions = [{ who: o.who, do: o.do || o.verb, item: o.item, to: o.to }];
      if (!shots.length && k === 0 && !(mt.cue != null || mt.at != null)) { /* montage is the whole scene */ }
      const sz = o.shot || sizes[k % sizes.length];
      shots.push({ ...o, shot: sz === 'low' ? 'medium' : sz, angle: o.angle || (sz === 'low' ? 'low' : undefined), subject: o.subject ?? o.who, camera: o.camera || (k % 2 ? 'snap' : 'push'), _mont: { k, each, at: mt.at, cue: mt.cue } }); });
  }
  return shots;
}
function s3ShotTimes(s, shots) {
  if (!shots.length) return [];
  const beats = (s.sc.phrases || []).map(p => p.start);
  const plain = shots.filter(x => !x._mont);
  const n = plain.length, dur = s.b - s.a;
  return shots.map((sh, i0) => {
    if (sh._mont) { const m = sh._mont, st = typeof m.at === 'number' ? m.at : (s3Cue(s, m.cue) ?? (n ? dur * .5 : 0)); return clamp(st + m.k * m.each, 0, Math.max(0, dur - .2)); }
    const i = plain.indexOf(sh);
    if (i === 0) return 0;
    const at = typeof sh.at === 'number' ? sh.at : typeof sh.time === 'number' ? sh.time : s3Cue(s, sh.cue);
    if (at != null) return clamp(at, 0, dur);
    if (beats.length === n) return beats[i];
    return dur * i / n;
  });
}
// pace: how often the planner cuts. calm ≈ 3.4 s shots, lively ≈ 2.1 s (vertical default), frantic ≈ 1.25 s
const S3_PACE = { calm: { min: 2.4, max: 4.6, tgt: 3.4 }, lively: { min: 1.4, max: 3.0, tgt: 2.1 }, frantic: { min: .8, max: 1.8, tgt: 1.25 } };
function s3dPace(Wd, s) {
  const k = s3n(s.spec.visual.pace ?? SPEC.pace ?? (Wd.loopP ? 'calm' : VERT ? 'lively' : 'calm'));
  return S3_PACE[{ slow: 'calm', chill: 'calm', relaxed: 'calm', normal: 'lively', medium: 'lively', fast: 'frantic', hype: 'frantic', chaotic: 'frantic' }[k] || k] || S3_PACE.lively;
}
// a cut point near `want` (global seconds) on a word start, preferring stressed words (long, capitalised, after a comma, numbers)
function s3dCutAt(want, lo, hi, span = .7) {
  const ws = s3Words(); let best = null, bs = -1e9;
  for (let i = 0; i < ws.length; i++) {
    const w = ws[i]; if (w.s <= lo + .45 || w.s >= hi - .45 || Math.abs(w.s - want) > span) continue;
    let sc = -Math.abs(w.s - want) * 1.6; const prev = ws[i - 1];
    if (w.k.length >= 5) sc += .5; if (/^[A-Z]/.test(w.w)) sc += .4; if (prev && /[,;:.!?—-]$/.test(prev.w)) sc += 1; if (/\d/.test(w.w)) sc += .4;
    if (sc > bs) { bs = sc; best = w.s; }
  }
  return best;
}
// the stressed word of a window (global seconds): the punch-in point of a snap zoom
function s3dStress(a, b) {
  const ws = s3Words().filter(w => w.s >= a + .15 && w.s < b - .2); if (!ws.length) return null;
  let best = null, bs = -1e9; ws.forEach((w, i) => { let sc = w.k.length + (/[!?]$/.test(w.w) ? 4 : 0) + (/^[A-Z]/.test(w.w) && i ? 2 : 0) + (/\d/.test(w.w) ? 2 : 0) + i * .15; if (sc > bs) { bs = sc; best = w; } });
  return best ? best.s : null;
}
const s3dGone = (c, t) => { const p = s3PostAt(c, t); return !!(p && p.kind === 'gone'); };
// conversation partner of c around [t0, t1]: whoever c addresses / is addressed by, else the nearest named person
function s3dPartner(Wd, c, t0, t1) {
  if (!c) return null;
  const hit = new Map(), add = (o, w) => { if (o && o !== c && !o.extra && o.kind === 'person' && !s3dGone(o, (t0 + t1) / 2)) hit.set(o, (hit.get(o) || 0) + w); };
  c.layers.forEach(l => { if (l.tg && l.tg.c && l.t0 < t1 + 3 && l.t1 > t0 - 3) add(l.tg.c, 3); });
  Wd.chars.forEach(o => { if (o.extra) return; o.layers.forEach(l => { if (l.tg && l.tg.c === c && l.t0 < t1 + 3 && l.t1 > t0 - 3) add(o, 3); }); });
  const q = s3PosAt(c, t0);
  Wd.chars.forEach(o => { if (o === c || o.extra || o.kind !== 'person') return; const p = s3PosAt(o, t0), d = Math.hypot(p.x - q.x, p.z - q.z); if (d < 6) add(o, 1.5 - d / 6); });
  let best = null, bw = 0; hit.forEach((w, o) => { if (w > bw) { bw = w; best = o; } });
  return best;
}
const s3dProps = new Set(['fish', 'phone', 'cup', 'book', 'card', 'umbrella', 'balloon', 'baguette', 'box', 'briefcase', 'ball', 'flower', 'sign', 'laptop', 'trophy', 'key', 'pizza', 'cash', 'money', 'dumbbell', 'mic', 'watch']);
// who is holding a prop mentioned in this text? → an insert shot of it
function s3dInsertOf(Wd, text, t) {
  const words = String(text || '').toLowerCase().split(/[^a-z]+/).filter(w => w.length > 2);
  for (const w of words) {
    const k = s3PropKind(w); if (!s3dProps.has(k) && !s3dProps.has(w)) continue;
    for (const c of Wd.chars) { if (c.extra || c.kind !== 'person' || s3dGone(c, t)) continue; const h = s3Held(c, t); if (h.R === k || h.both === k) return c; }
  }
  return null;
}
// default camera move per shot type and beat: the camera never sits still unless the author says "static"
function s3dDefaultMove(Wd, o) {
  const { type, text, prev, subs, rr, isLoop, t0, t1 } = o;
  if (isLoop) return 'orbit';
  const main = subs.find(x => x.c);
  if (main && subs.length === 1 && Wd.walkTalk.some(w => w.c === main.c && Math.min(t1, w.t1) - Math.max(t0, w.t0) > Math.max(.6, .5 * (t1 - t0)))) return 'lead';
  if (type === 'tracking') return 'follow';
  if (type === 'third_person') return 'follow3p';
  if (type === 'top_down') return 'rise';
  if (type === 'iso') return 'orbit';
  if (type === 'insert') return 'push';
  if (type === 'address') { if (main && main.c.moves.some(m => Math.min(t1, m.t0 + m.T) - Math.max(t0, m.t0) > .5 * (t1 - t0) && m.cv.len > 1.5)) return 'lead'; return rr() < .6 ? 'drift' : 'handheld'; }
  if (type === 'over_shoulder') return 'drift';
  const punch = /[!]$/.test(text.trim()) || (text.trim().split(/\s+/).length <= 4 && text.trim().length > 0);
  const speakerChange = prev && main && prev.subs.some(x => x.c) && !prev.subs.some(x => x.c === main.c) && (prev.type === 'close' || prev.type === 'medium' || prev.type === 'address');
  const pickNot = arr => { const c2 = arr.filter(m => !prev || m !== prev.move); const a2 = c2.length ? c2 : arr; return a2[Math.floor(rr() * a2.length) % a2.length]; };
  if (type === 'close') return punch ? 'snap' : speakerChange ? 'whip' : pickNot(['push', 'drift', 'push']);
  if (type === 'wide' || type === 'aftermath') return pickNot(['drone', 'crane', 'glide', 'orbit']);
  if (speakerChange && rr() < .5) return 'whip';
  return pickNot(type === 'full' ? ['glide', 'orbit', 'push', 'crane'] : ['push', 'glide', 'orbit', 'drift', 'crane']);
}
// planner: one shot per sentence, split by `pace` at stressed words; coverage rotates sizes, reaction cutaways and inserts
function s3PlanShots(Wd, s) {
  const v = s.spec.visual, base = s.a, dur = s.b - s.a, out = [];
  let shots = s3ShotList(v);
  const scIdx = Wd.chain.scenes.indexOf(s), first = scIdx === 0;
  const prevShots = scIdx > 0 ? (Wd.chain.scenes[scIdx - 1].s3shots || []) : [];
  const isLoop = !!Wd.loopP, pace = s3dPace(Wd, s);
  if (!shots.length && !isLoop) { const dp = s3DuoPlan(Wd, s, prevShots); if (dp) { s3dGuardPlan(Wd, s, dp); dp.forEach((sh, k) => s3dShotExtras(Wd, s, sh, k, dp)); return dp; } }
  if (!shots.length) {
    const ph = (s.sc.phrases || []).filter(p => p.end > p.start);
    const segs = [];
    if (!ph.length) segs.push({ a: 0, b: dur, text: s.spec.say || '' });
    ph.forEach((p, i) => {
      const a = i === 0 ? 0 : p.start - .05, b = i + 1 < ph.length ? ph[i + 1].start - .05 : dur;
      const n = isLoop ? 1 : (b - a > pace.max ? Math.max(2, Math.round((b - a) / pace.tgt)) : 1);
      let cur = a; const cuts = [];
      for (let k = 1; k < n; k++) { const want = a + (b - a) * k / n, c = s3dCutAt(base + want, base + cur, base + b); const lt = c != null ? c - base - .04 : want; if (lt - cur >= pace.min * .6 && b - lt >= pace.min * .6) { cuts.push(lt); cur = lt; } }
      const bounds = [a, ...cuts, b];
      for (let k = 0; k + 1 < bounds.length; k++) segs.push({ a: bounds[k], b: bounds[k + 1], text: p.text, part: k, parts: bounds.length - 1 });
    });
    shots = segs.map(g => ({ _auto: true, at: g.a, text: g.text, second: g.part > 0, part: g.part || 0, parts: g.parts || 1 }));
  }
  let times = shots.some(x => x._auto) ? shots.map(x => x.at) : s3ShotTimes(s, shots);
  // montage shots carry their own times: order everything by time
  if (shots.some(x => x._mont)) { const ord = shots.map((sh, i) => [sh, times[i], i]).sort((a, b) => a[1] - b[1] || a[2] - b[2]); shots = ord.map(x => x[0]); times = ord.map(x => x[1]); }
  shots.forEach((sh, i) => {
    const t0 = base + times[i], t1 = base + (i + 1 < shots.length ? times[i + 1] : dur + T);
    const rr = rng(s3hash(`${s.i}:${i}:${Wd.seed}`));
    let type = s3ShotType(sh.shot || sh.type || sh.size || sh.framing);
    let move = s3Move_(sh.camera || sh.move || sh.motion);
    let subj = sh.subject ?? sh.on ?? sh.target ?? sh.who ?? sh.focus;
    const text = String(sh.text || (!sh._auto && i === 0 ? s.spec.say || '' : ''));
    const prev = out.length ? out[out.length - 1] : prevShots[prevShots.length - 1];
    let subs = [], react = null, low = false;
    if (subj != null) subs = asArr(subj).map(x => s3SubjOf(Wd, x, t0)).filter(Boolean);
    if (!subs.length) {
      const acts = asArr(sh.actions || sh.action).map(a => s3Act(a, Wd)).filter(Boolean);
      acts.forEach(a => s3WhoList(Wd, a.who, null).forEach(c => { if (!c.extra && !subs.some(x => x.c === c)) subs.push({ c }); }));
      if (!subs.length && text) {
        const words = text.toLowerCase().split(/[^a-z0-9']+/).map(s3n);
        Wd.chars.forEach(c => { if (!c.extra && c.key && words.includes(c.key)) subs.push({ c }); });
        if (!subs.length) { const pl = Wd.placeList.find(p => words.includes(s3n(p.name)) || p.aliases.some(a => a.length > 3 && words.includes(a))); if (pl && pl.kind !== 'street') subs.push({ place: pl, mentioned: true }); }
      }
      // coverage for the later parts of a split sentence: insert of the prop talked about, a reaction cutaway, or another size
      if (!subs.length && sh._auto && sh.second && out.length) {
        const last = out[out.length - 1], lc = (last.subs.find(x => x.c) || {}).c;
        const ins = s3dInsertOf(Wd, text, t0), partner = lc ? s3dPartner(Wd, lc, t0, t1) : null;
        if (ins && !out.some(o => o.type === 'insert' && o.t0 > t0 - 6)) { subs = [{ c: ins }]; type = type || 'insert'; }
        else if (partner && sh.part % 2 === 1 && !s3dGone(partner, t0)) { subs = [{ c: partner }]; type = type || (rr() < .6 ? 'close' : 'medium'); react = lc; }
        else { subs = last.subs; if (!type) { const rot = ['close', 'medium', 'low', 'wide', 'full'].filter(x => x !== last.type && !(x === 'low' && last.low)); type = rot[(s.i + sh.part) % rot.length]; if (type === 'low') { type = 'medium'; low = true; } } }
      }
      if (!subs.length) { const act = (Wd.chars.filter(c => !c.extra && !s3dGone(c, t0 + .2) && (c.moves.some(m => m.t0 < t1 && m.t0 + m.T > t0) || c.layers.some(l => !l.biz && l.t0 < t1 && l.t1 > t0)))); subs = act.length ? act.slice(0, 2).map(c => ({ c })) : (Wd.hero && !s3dGone(Wd.hero, t0 + .2) ? [{ c: Wd.hero }] : [{ place: Wd.placeList[0] }]); }
    }
    // never cut to an empty frame: drop subjects that are gone, fall back to the hero or a place
    subs = subs.filter(x => !x.c || !s3dGone(x.c, t0 + .15) || !s3dGone(x.c, t1 - .15));
    if (!subs.length) subs = Wd.hero && !s3dGone(Wd.hero, t0 + .2) ? [{ c: Wd.hero }] : [{ place: Wd.placeList[0] }];
    if (!type) {
      const words = text.trim().split(/\s+/).filter(Boolean);
      const punch = /[!]$/.test(text.trim()) || (words.length && words.length <= 5 && !sh.second) || /\bexcept\b|\bbut\b.*\bme\b/i.test(text);
      const moving = subs.some(x => x.c && x.c.moves.some(m => m.t0 < t1 - .3 && m.t0 + m.T > t0 + .3 && m.cv.len > 2));
      if (isLoop) type = 'iso';
      else if (first && i === 0) type = Wd.kind === 'town' && !subs.some(x => x.c) ? 'wide' : 'medium';
      else if (subs.some(x => x.place)) type = 'wide';
      else if (punch && !(prev && prev.type === 'close') && !sh.second) type = 'close';
      else if (moving) type = 'tracking';
      else if (subs.length >= 2) type = prev && prev.type === 'medium' ? 'full' : 'medium';
      else { const mix = ['full', 'medium', 'wide', 'medium', 'full']; type = mix[(s.i + i) % mix.length]; if (prev && prev.type === type) type = type === 'medium' ? 'full' : 'medium'; }
    }
    if (type === 'aftermath' && !subs.some(x => x.place && x.place.kind === 'pile')) { const pl = (Wd.piles || []).filter(p => p.place && p.t0 < t1).map(p => p.place).pop() || (Wd.piles || []).map(p => p.place).filter(Boolean).pop(); if (pl) subs.push({ place: pl }); if (!subs.some(x => x.c) && Wd.hero) subs.push({ c: Wd.hero }); }
    if (!move) move = s3dDefaultMove(Wd, { type, text, prev, subs, rr, isLoop, t0, t1 });
    const side = sh.side != null ? (s3n(sh.side) === 'left' || +sh.side < 0 ? -1 : 1) : ((s.i + i) % 2 ? 1 : -1);
    let ang = null; const an = s3n(sh.angle);
    if (an) ang = { front: 0, frontal: 0, side: 75, profile: 80, left: 70, right: -70, back: 180, behind: 180, threequarter: 35, low: 0, high: 0 }[an] ?? (Number.isFinite(+sh.angle) ? +sh.angle : null);
    const o = { t0, t1, type, move, subs, explicitSubj: subj != null, side, ang, low: an === 'low' || low, high: an === 'high', zoom: s3num(sh.zoom, 1), fov: sh.fov != null ? s3num(sh.fov, null) : null, glide: sh.transition === 'glide' || sh.glide === true || s3n(sh.camera) === 'glideto', height: sh.height, lookAt: sh.look_at ?? sh.lookAt,
      author: !sh._auto, mont: !!sh._mont, hold: sh.hold === true || sh.exact === true || move === 'static', exact: sh.exact === true, still: sh.still === true, text, react, crossers: sh.crossers ?? sh.background ?? null, talk: sh.talk, slowmo: sh.slowmo, letterbox: sh.letterbox, lock: sh.lock === true };
    if (react) o.react = react;
    out.push(o);
  });
  // montage: after the run, return to the shot it interrupted
  for (let i = 0; i < out.length; i++) {
    const sh = out[i]; if (!sh.mont || (out[i + 1] && out[i + 1].mont)) continue;
    const end = sh.t0 + (shots.find(x => x._mont) || { _mont: { each: .55 } })._mont.each, before = out.slice(0, i).reverse().find(x => !x.mont);
    if (before && end < sh.t1 - .5) { out.splice(i + 1, 0, { ...before, t0: end, t1: sh.t1, move: before.move === 'static' ? 'static' : 'push', mont: false }); sh.t1 = end; }
  }
  // author shots that hold too long for the pace get camera-only coverage (the actions keep their timing)
  if (!isLoop) for (let i = 0; i < out.length; i++) {
    const sh = out[i]; if (!sh.author || sh.hold || sh.mont || sh.type === 'iso' || sh.type === 'tracking' || sh.type === 'third_person' || sh.move === 'lead') continue;
    const L = sh.t1 - sh.t0; if (L <= (sh.type === 'address' ? Math.max(7, pace.max * 1.35) : pace.max * 1.35)) continue;   // interviews hold 4-7 s
    const c = s3dCutAt((sh.t0 + sh.t1) / 2, sh.t0 + pace.min * .7, sh.t1 - pace.min * .7, L / 3) ?? (sh.t0 + sh.t1) / 2;
    const main = (sh.subs.find(x => x.c) || {}).c, acting = main && (main.layers.some(l => !l.biz && l.t0 < sh.t1 && l.t1 > c - .3) || main.moves.some(m => m.t0 < sh.t1 && m.t0 + m.T > c));
    const partner = main && !acting ? s3dPartner(Wd, main, c, sh.t1) : null;
    let nx;
    if (sh.type === 'address') { const ins = s3dInsertOf(Wd, sh.text, c); nx = ins && !acting ? { ...sh, type: 'insert', subs: [{ c: ins }], move: 'push' } : { ...sh, side: -sh.side, ang: (sh.ang || 0) + 28 * -sh.side, move: 'drift', _alt: true }; }
    else if (partner) nx = { ...sh, subs: [{ c: partner }], type: 'close', move: 'push', react: main, explicitSubj: true };
    else nx = { ...sh, type: { wide: 'medium', full: 'close', medium: 'close', close: 'medium', over_shoulder: 'close', insert: 'medium' }[sh.type] || 'medium', move: sh.type === 'close' ? 'drift' : 'push', side: -sh.side };
    nx.t0 = c - .04; nx.t1 = sh.t1; nx.split = true; sh.t1 = nx.t0; out.splice(i + 1, 0, nx); if (sh.t1 - sh.t0 > pace.min * 1.4) i--;   // (both halves are checked again: long takes split more than once)
  }
  // slow-motion / freeze windows end on a cut (world time jumps back to real time there)
  (Wd.warps || []).forEach(w => { if (w.b <= base || w.b >= base + dur) return; const i = out.findIndex(sh => sh.t0 < w.b - .4 && sh.t1 > w.b + .4); if (i < 0) return; const sh = out[i]; const nx = { ...sh, t0: w.b, type: sh.type === 'close' ? 'medium' : 'close', move: 'push', side: -sh.side }; sh.t1 = w.b; out.splice(i + 1, 0, nx); });
  s3dGuardPlan(Wd, s, out);
  out.forEach((sh, k) => s3dShotExtras(Wd, s, sh, k, out));
  return out;
}
// framing guard (plan level): an over-the-shoulder needs someone to look at; a shot with nobody in it (establishing /
// aftermath / overhead of a place) holds at most ~1.5 s, then cuts to a medium on the nearest named character
function s3dGuardPlan(Wd, s, out) {
  const named = t => Wd.chars.filter(c => !c.extra && !c.crosser && !s3dGone(c, t));
  // a subject who goes down mid-shot (trip, faint, lie down): cut to a full shot from above when they land
  for (let i = 0; i < out.length; i++) {
    const sh = out[i], ppl = sh.subs.filter(x => x.c); if (sh.exact || ppl.length !== 1 || ppl[0].c.kind !== 'person' || /^(iso|top_down|wide|full|aftermath|insert)$/.test(sh.type)) continue;   // (an exact shot script is never re-cut)
    const c = ppl[0].c, h0 = s3dSubjPt(c, sh.t0 + .05).h; if (h0 < 1) continue;
    let tc = null, dn = false; for (let u = 1; u <= 24; u++) { const t = sh.t0 + (sh.t1 - sh.t0) * u / 24, h = s3dSubjPt(c, t).h; if (h < .8) dn = true; if (tc == null && h < h0 * .88) tc = t; if (dn) break; }
    if (!dn || tc == null) continue; tc = Math.max(sh.t0 + .6, tc - .1); if (sh.t1 - tc < .6) continue;
    const nx = { ...sh, t0: tc, type: 'full', move: sh.move === 'static' ? 'static' : 'push', high: true, line: null, ang: null, explicitSubj: true, author: false, split: true, _down: true };
    sh.t1 = tc; out.splice(i + 1, 0, nx); i++;
  }
  for (let i = 0; i < out.length; i++) {
    const sh = out[i], ppl = sh.subs.filter(x => x.c);
    if (sh.type === 'over_shoulder' && ppl.length === 1 && sh.lookAt == null) {
      const pa = s3dPartner(Wd, ppl[0].c, sh.t0, sh.t1);
      if (pa) sh.subs = [ppl[0], { c: pa }]; else { sh.type = 'medium'; sh._fbPlan = true; }
    }
    // "everyone" with nobody else around: the named cast is everyone
    if (!ppl.length && sh.subs.some(x => x.crowd) && !(Wd.extras || []).length) { const cs = named((sh.t0 + sh.t1) / 2).slice(0, 4); if (cs.length) { sh.subs = cs.map(c => ({ c })); continue; } }
    if (ppl.length || sh.mont || sh.exact || (Wd.loopP && (sh.type === 'iso' || i === 0))) continue;
    const L = sh.t1 - sh.t0, cap = 1.5;
    if (L <= cap + .35) continue;
    const at = sh.subs[0] && (sh.subs[0].place ? sh.subs[0].place.p : sh.subs[0].pt) || Wd.home;
    const cs = named(sh.t0 + cap).sort((a, b) => { const pa = s3PosAt(a, sh.t0 + cap), pb = s3PosAt(b, sh.t0 + cap); return Math.hypot(pa.x - at[0], pa.z - at[1]) - Math.hypot(pb.x - at[0], pb.z - at[1]); });
    if (!cs.length) continue;
    const c = Wd.hero && cs.includes(Wd.hero) && cs.indexOf(Wd.hero) < 2 ? Wd.hero : cs[0];
    const nx = { ...sh, t0: sh.t0 + cap, subs: [{ c }], type: 'medium', move: sh.move === 'static' ? 'static' : 'push', explicitSubj: true, author: false, line: null, ang: null, side: -sh.side, split: true, _capped: true };
    sh.t1 = nx.t0; out.splice(i + 1, 0, nx); i++;
  }
}
// per-shot direction that changes the world: address looks + talk, reaction looks, background crossers, snap points, warps, letterbox, 180° line
function s3dShotExtras(Wd, s, sh, k, out) {
  const main = (sh.subs.find(x => x.c) || {}).c, L = sh.t1 - sh.t0;
  if (sh.slowmo && !Wd.loopP) Wd.warps.push({ a: sh.t0, b: sh.t1, k: clamp(typeof sh.slowmo === 'number' ? sh.slowmo : .35, .1, .9) });
  if (sh.letterbox === true) Wd.boxes.push({ a: sh.t0, b: sh.t1 });
  const fi = Wd.flyins.find(t => t >= sh.t0 - .05 && t < sh.t1 - .3); if (fi != null && !sh.author) { sh.move = 'flyin'; sh.fly0 = fi; } else if (fi != null && sh.move !== 'static') { sh.move = 'flyin'; sh.fly0 = fi; }
  if (sh.move === 'flyin' && sh.fly0 == null) sh.fly0 = sh.t0;
  // punch-in on the stressed word of a punchy line
  if ((sh.type === 'close' || sh.type === 'medium' || sh.type === 'address') && sh.move !== 'snap' && sh.move !== 'static' && !Wd.loopP && /[!?]\s*$/.test(sh.text || '') && L > 1.1) sh.snapAt = s3dStress(sh.t0, sh.t1);
  // reaction cutaway: the listener looks at the speaker and nods
  if (sh.react && main && main.kind === 'person') { main.looks.push({ t0: sh.t0 - .25, t1: sh.t1 + .2, tg: { c: sh.react, p: [0, 0] } }); if (!main.layers.some(l => !l.biz && l.t0 < sh.t1 && l.t1 > sh.t0)) main.layers.push({ t0: sh.t0 + .15, t1: Math.min(sh.t1, sh.t0 + 1.2), kind: 'nod', pri: -1, biz: true }); }
  // 180° line: shots of a pair (or of one of them, with the other as partner) keep the camera on one side
  if (main && main.kind === 'person' && sh.type !== 'wide' && sh.type !== 'iso' && sh.type !== 'top_down' && sh.type !== 'third_person' && sh.type !== 'address' && sh.move !== 'lead') {
    const persons = sh.subs.filter(x => x.c && x.c.kind === 'person').map(x => x.c);
    const other = persons[1] || (sh.type === 'close' || sh.type === 'medium' || sh.type === 'over_shoulder' ? s3dPartner(Wd, main, sh.t0, sh.t1) : null);
    if (other && !other.extra) {
      const [A, B] = [main, other].sort((a, b) => (a.name < b.name ? -1 : 1)), key = A.name + '|' + B.name;
      Wd.lines = Wd.lines || {}; if (Wd.lines[key] == null) Wd.lines[key] = sh.side;
      sh.line = { A, B, s: Wd.lines[key] };
    }
  }
  // group photo: unscripted shots during the photo frame the rows from the front
  const ph_ = (Wd.photos || []).find(p => p.a < sh.t1 - .2 && p.b > sh.t0 + .2);
  if (ph_ && (!sh.author || sh.subs.some(x => x.place && /plaza|room/.test(x.place.kind || '')))) { sh.subs = ph_.mem.slice(0, 12).map(c => ({ c })); sh.type = 'full'; sh.photoAz = ph_.f; sh.line = null; if (sh.move === 'snap' || sh.move === 'whip') sh.move = 'push'; }
  // a scripted shot of people in the photo looks at it from the front too (a wide holds the whole group)
  else if (ph_ && sh.subs.length && sh.subs.every(x => x.c && ph_.mem.includes(x.c))) { sh.photoAz = ph_.f; sh.line = null; if (/^(wide|full|iso)$/.test(sh.type)) sh.subs = ph_.mem.slice(0, 12).map(c => ({ c })); }
  // the to-camera address: eyes in the lens, lips on the narration, people crossing behind
  if (sh.type === 'address' && main && main.kind === 'person') {
    // long takes: a point-at-the-lens beat on the stressed word keeps the performance moving
    if (L > 3.5 && !main.layers.some(l => !l.biz && l.kind !== 'talk' && l.t0 < sh.t1 && l.t1 > sh.t0)) { const w = s3dStress(sh.t0 + L * .3, sh.t1 - .6); if (w != null) { const q = s3PosAt(main, w); main.layers.push({ t0: w - .1, t1: w + 1.1, kind: 'point', tg: { camera: true, p: [q.x + Math.sin(q.yaw) * 4, q.z + Math.cos(q.yaw) * 4], y: main.rig.height * .9 } }); } }
    if (!main.looks.some(l => l.t0 < sh.t1 && l.t1 > sh.t0 && !l.camera)) main.looks.push({ t0: sh.t0 - .1, t1: sh.t1 + .1, camera: true });
    if (sh.talk !== false && !main.layers.some(l => l.kind === 'talk' && l.t0 < sh.t1 && l.t1 > sh.t0) && s3Words().some(w => w.s >= sh.t0 && w.s < sh.t1)) main.layers.push({ t0: sh.t0 + .05, t1: sh.t1 - .05, kind: 'talk', addr: true });
    if (sh.crossers !== false && sh.crossers !== 0 && !sh._alt) s3dCrossers(Wd, sh, main, k + s.i * 7, typeof sh.crossers === 'number' ? sh.crossers : 2);
  } else if (sh.crossers && main) s3dCrossers(Wd, sh, main, k + s.i * 7, typeof sh.crossers === 'number' ? sh.crossers : 2);
}
// background walkers that cross behind the subject during a shot (off-frame at both ends; gone outside their walk)
function s3dCrossers(Wd, sh, c, k, n) {
  const q = s3PosAt(c, sh.t0 + .2), f = [Math.sin(q.yaw), Math.cos(q.yaw)], r = [Math.cos(q.yaw), -Math.sin(q.yaw)], L = sh.t1 - sh.t0;
  const rr = rng(s3hash('cross' + k + c.name + Wd.seed));
  const inside = (x, z) => { if (Wd.room) { const w = Wd.room.w / 2 - .6, d = Wd.room.d / 2 - .6; if (Math.abs(x) > w || Math.abs(z) > d) return false; } return !Wd.solids.some(b => x > b.min.x - .4 && x < b.max.x + .4 && z > b.min.z - .4 && z < b.max.z + .4); };
  for (let j = 0; j < Math.min(3, n); j++) {
    let made = false;
    for (const depth of [2.6 + j * 1.3, 2.0 + j * 1.0, 3.6 + j * 1.2]) {
      const cx = q.x - f[0] * depth, cz = q.z - f[1] * depth, dir = (j + k) % 2 ? 1 : -1, v = 1.15 + rr() * .3;
      const tc = sh.t0 + L * (.35 + .3 * j) + (rr() - .5) * .3, half = Math.max(3.2, Math.min(7, v * L * .9));
      let a = [cx - r[0] * dir * half, cz - r[1] * dir * half], b = [cx + r[0] * dir * half, cz + r[1] * dir * half];
      // shorten until both ends and the middle are walkable (rooms clamp to their walls)
      let ok = false; for (let sh2 = 1; sh2 >= .45; sh2 -= .15) { const a2 = [cx + (a[0] - cx) * sh2, cz + (a[1] - cz) * sh2], b2 = [cx + (b[0] - cx) * sh2, cz + (b[1] - cz) * sh2]; if ([a2, b2, [cx, cz], [(a2[0] + cx) / 2, (a2[1] + cz) / 2], [(b2[0] + cx) / 2, (b2[1] + cz) / 2]].every(p => inside(p[0], p[1]))) { a = a2; b = b2; ok = true; break; } }
      if (!ok) continue;
      const ts = tc - Math.hypot(cx - a[0], cz - a[1]) / v;
      const x = s3AddChar(Wd, { name: `cross${k}_${j}`, look_seed: `c${Wd.seed}-${k}-${j}`, kind: 'person', hat: rr() < .2 ? 'cap' : null, accessory: rr() < .3 ? ['glasses'] : [] }, true, 100 + k * 3 + j);
      x.crosser = true; x.x0 = a[0]; x.z0 = a[1]; x.yaw0 = Math.atan2(b[0] - a[0], b[1] - a[1]);
      if (Wd.rule && Wd.rule.carry) x.props.push({ t: -1e9, slot: S3_TWO_HANDED.has(Wd.rule.carry) ? 'both' : 'R', item: Wd.rule.carry });
      else { const it = ['phone', 'cup', 'briefcase', null, null][Math.floor(rr() * 5)]; if (it) x.props.push({ t: -1e9, slot: 'R', item: it }); }
      x.post.push({ t: -1e9, kind: 'gone', d: 0 }, { t: ts, kind: 'stand', d: 0 });
      const end = s3Move(Wd, x, { speed: v / 1.25 }, ts, 'walk', { p: b });
      x.post.push({ t: end + .05, kind: 'gone', d: 0 });
      if (Wd.rule && Wd.rule.gait) x.gait = Wd.rule.gait;
      made = true; break;
    }
    if (!made) continue;
  }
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
// framing guard: where a subject's body really is at t (seated people are shorter, fallen ones lie along their facing)
// → {x, z, y (base), h (visible height), head:[x,y,z] (head centre, relative to ground), hh (head height)}
function s3dSubjPt(c, t, sm) {
  const q = sm ? s3SmPos(c, t) : s3PosAt(c, t), R = c.rig; let h = R.height || .6, x = q.x, z = q.z;
  const hh = c.kind === 'person' && R.B ? R.B.head[1] * (R.sc || 1) : (R.headH || h * .45);
  let hx = x, hz = z, hy = q.y + h - hh * .5;
  if (c.kind === 'person') {
    const p = s3PostAt(c, t), k = p ? (p.d > 0 ? sst((t - p.t) / p.d) : 1) : 0, kind = p ? p.kind : 'stand';
    if (kind === 'sit') { h = lerp(h, h * .74, k); hy = q.y + h - hh * .5; }
    else if (kind === 'lie' || kind === 'fall' || kind === 'fallback') {
      const yaw = s3PosAt(c, t).yaw, s = kind === 'fallback' ? -1 : kind === 'fall' ? 1 : 0, L = R.height * .78 * k;
      hx = x + Math.sin(yaw) * s * L; hz = z + Math.cos(yaw) * s * L; hy = lerp(hy, q.y + (p.seat ? p.seat.h : 0) + .28, k);
      x = lerp(x, (x + hx) / 2, k); z = lerp(z, (z + hz) / 2, k); h = lerp(h, .6, k);
    }
  }
  return { x, z, y: q.y, h, head: [hx, hy, hz], hh, yaw: q.yaw ?? s3PosAt(c, t).yaw };
}
// head-size range (fraction of the picture height) per shot type: smaller = nobody readable, larger = a face pressed on the lens
const S3D_HEADFRAC = { close: [.06, .5], insert: [0, 9], medium: [.03, .3], address: [.03, .3], over_shoulder: [.025, .32], full: [.014, .2], tracking: [.014, .2], third_person: [.012, .2], aftermath: [.006, .14], wide: [.004, .14], iso: [0, 9], top_down: [0, 9] };
function s3CamPose(Wd, sh, t, aspect) {
  let squeeze = null; const T3 = Wd.T3, P_ = S3_SHOT[sh.type] || S3_SHOT.medium;
  const tw = Wd.warp ? Wd.warp(t) : t;   // subjects live on world time (slow motion / freeze), the lens on real time
  const dur = Math.max(.5, sh.t1 - sh.t0), p = clamp((t - sh.t0) / dur), e = lerp(p, E.inOutSine(p), sh.duo ? .2 : .55);   // duo: near-linear so the lens never settles mid-line
  let fh = P_.fh, fov = sh.fov || P_.fov, el = P_.el, az = 0;
  const pts = [];
  let tgt = new T3.Vector3(), anchorYaw = null;
  sh.subs.forEach(sb => {
    if (sb.c) { const q = s3dSubjPt(sb.c, tw, true), gy = Wd.groundY(q.x, q.z); pts.push({ x: q.x, z: q.z, y: gy + q.y, h: q.h, c: sb.c }); }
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
  // narrow frames: chunky characters need a minimum frame WIDTH, not just height (address shots also leave room for the off-centre framing)
  if (P_.mw && aspect < 1) fh = Math.max(fh, P_.mw * (persons.length ? clamp(hh / 1.87, .6, 1.3) : 1) / aspect);
  if (Wd.inset && persons.length === 1 && !/^(wide|aftermath|iso|top_down|third_person)$/.test(sh.type) && sh.photoAz == null) fh *= .8;
  fh = fh / (sh.zoom || 1) * (sh._wideK || 1);   // _wideK: composition re-solve (wider)
  // people: eyes sit ~38% from the top of the frame (above the caption band); wide: look a little high so the ground does not fill the frame
  let ty = hh * P_.ty;
  if (persons.length && P_.mw && aspect < 1) ty = Math.min(hh * .9 - .12 * fh, hh * P_.ty + (fh - P_.fh) * .25);
  if (P_.up && aspect < 1) ty += P_.up * fh;
  if (persons.length && P_.mw && aspect >= 1 && sh.type !== 'aftermath') ty = Math.max(hh * P_.ty, hh * .9 - .16 * fh);
  if (sh.type === 'iso' && Wd.room && !sh.explicitSubj) { cx = 0; cz = 0; cy = aspect < 1 ? .9 : 0; }
  tgt.set(cx, cy + (sh.type === 'iso' ? .6 : sh.type === 'insert' ? (persons.length ? hh * .5 : .9) : ty), cz);
  if (sh.type === 'insert' && persons.length) { const qi = s3PosAt(persons[0].c, tw); tgt.x += Math.sin(qi.yaw) * .3; tgt.z += Math.cos(qi.yaw) * .3; }
  // facing used for the azimuth: the main person's yaw at the start of the shot (stable through the shot)
  const main = persons[0] ? persons[0].c : null;
  if (main) { const q0 = s3PosAt(main, sh.t0 + .3), qm = s3PosAt(main, (sh.t0 + sh.t1) / 2); anchorYaw = q0.yaw; if (qm.mv > .2 || q0.mv > .2) { const q1 = s3PosAt(main, Math.max(sh.t0, sh.t1 - .3)); const dx = q1.x - q0.x, dz = q1.z - q0.z; if (Math.hypot(dx, dz) > .5) anchorYaw = Math.atan2(dx, dz) + sh.side * 12 * D2R; } if (persons.length > 1) { const pa = s3SmPos(persons[0].c, sh.t0 + .3), pb = s3SmPos(persons[1].c, sh.t0 + .3); anchorYaw = Math.atan2(pb.x - pa.x, pb.z - pa.z) + Math.PI / 2 * (sh.side > 0 ? 1 : -1);   // (frozen at the shot start: a pair walking past each other must not flip the lens)
    let fx = 0, fz = 0; persons.forEach(pp => { const y = s3PosAt(pp.c, sh.t0 + .3).yaw; fx += Math.sin(y); fz += Math.cos(y); }); if (Math.hypot(fx, fz) > .3 && fx * Math.sin(anchorYaw) + fz * Math.cos(anchorYaw) < 0) anchorYaw += Math.PI; } }
  const pl = pts.find(q => q.place);
  let lineAz = null;
  if (sh.line && main) {   // 180° rule: the lens stays on one side of the A→B line for every shot of this pair
    const qa = s3SmPos(sh.line.A, sh.t0 + .3), qb = s3SmPos(sh.line.B, sh.t0 + .3), dAB = Math.atan2(qb.x - qa.x, qb.z - qa.z), s_ = sh.line.s;
    if (persons.length > 1) lineAz = dAB + s_ * Math.PI / 2;
    else { const la = (sh.line.deg ?? 55) * D2R; lineAz = main === sh.line.A ? dAB + s_ * la : dAB + Math.PI - s_ * la; }
  }
  if (sh.photoAz != null) az = sh.photoAz;
  else if (sh.ang != null && main) az = anchorYaw + sh.ang * D2R;
  else if (lineAz != null) az = lineAz;
  // an establishing wide of people sits on the side the leads face (their faces, not their backs); a wide of a place alone
  // looks from the place's own view
  else if (pl && !main) az = (pl.place.view ?? 0) + sh.side * 18 * D2R;
  else if (main && sh.type === 'address') az = anchorYaw + sh.side * 12 * D2R;
  else if (main) az = anchorYaw + sh.side * (persons.length > 1 ? 18 : 32) * D2R;
  else az = (Wd.homeYaw || 0) + sh.side * .4;
  if (sh.type === 'tracking' && main) { const q = s3PosAt(main, tw); if (q.mv > .2) az = lerpA(az, q.yaw + sh.side * 62 * D2R, .8); }
  // walk-and-talk: the lens backs up in front of the walker; third person: the lens rides behind
  const heading = () => { const a = s3SmPos(main, tw - .4), b = s3SmPos(main, tw + .4); return Math.hypot(b.x - a.x, b.z - a.z) > .15 ? Math.atan2(b.x - a.x, b.z - a.z) : s3PosAt(main, tw).yaw; };
  if (main && sh.move === 'lead') az = heading() + sh.side * 10 * D2R;
  if (main && sh.type === 'third_person') { const hd = heading(); az = hd + Math.PI + sh.side * 6 * D2R; tgt.x += Math.sin(hd) * 1.4; tgt.z += Math.cos(hd) * 1.4; tgt.y = cy + hh * .85; }
  if (sh.type === 'iso') az = (Wd.room ? .62 : az);
  az += sh._azOff || 0; el += sh._elAdd || 0;
  if (sh.type === 'aftermath' && Wd.room && !Wd.room.dio) el = Math.max(el, 36);   // indoors: look down over the desks onto the mess
  if (persons.length === 1 && persons[0].c.kind === 'person' && persons[0].h < .8 && sh.type !== 'wide') { el = Math.max(el, 52); fh = Math.max(fh, 2.2); }   // someone lying down: look down on them
  if (sh.low) el = 1; if (sh.high) el += 22; if (sh.height != null && Number.isFinite(+sh.height)) el = +sh.height;
  // camera move over the shot (eased, smooth; nothing jitters against the low-res look)
  const mv = sh.move, ph = (s3hash(sh.t0.toFixed(2) + sh.type) % 628) / 100;
  let dk = 1, truck = 0, craneY = 0;
  if (mv === 'glide' || mv === 'pan') az += sh.side * (-12 + 24 * e) * D2R;
  else if (mv === 'follow') { az += sh.side * (-7 + 14 * e) * D2R; dk = lerp(1.05, .95, e); }
  else if (mv === 'push') dk = sh.duo ? lerp(1.26, .82, e) : lerp(1.2, .86, e);
  else if (mv === 'pull') dk = lerp(.86, 1.2, e);
  else if (mv === 'orbit') { if (Wd.loopP) { const u = TAU * t / Wd.loopP; az += (18 * Math.sin(u) + 6 * Math.sin(2 * u + 1)) * D2R; el += 3 * Math.sin(2 * u + 2); dk = 1 + .06 * Math.sin(3 * u); } else az += sh.side * (-20 + 40 * e) * D2R; }
  else if (mv === 'drone') { el += 10; az += sh.side * (-14 + 28 * e) * D2R; dk = lerp(1.12, .94, e); }
  else if (mv === 'rise') { el += lerp(-5, 10, e); dk = lerp(1.04, .97, e); }
  else if (mv === 'crane') { el += lerp(-6, 12, e); craneY = lerp(-.22, .28, e) * fh; dk = lerp(1.06, .96, e); }
  else if (mv === 'drift') { const tk = sh.duo ? .22 : .16; truck = sh.side * lerp(-tk, tk, e) * fh * Math.max(.6, aspect); dk = sh.duo ? lerp(1.1, .92, e) : lerp(1.06, .97, e); }
  else if (mv === 'lead') dk = lerp(1.05, .95, e);
  else if (mv === 'follow3p') dk = 1 + .03 * Math.sin(TAU * t / 5 + ph);
  else if (mv === 'static') az += 1.2 * Math.sin(TAU * t / 7) * D2R;
  else if (mv === 'snap') { const k = E.outExpo(clamp((t - sh.t0) / .2)); dk = lerp(1.55, 1, k) * lerp(1, .85, e); az += sh.side * 4 * e * D2R; }
  else if (mv === 'whip') { const k = E.outCubic(clamp((t - sh.t0) / .3)); az += sh.side * 38 * D2R * (1 - k); dk = lerp(1.02, .92, e); }
  else if (mv === 'flyin') { const k = E.inOutCubic(clamp((t - (sh.fly0 ?? sh.t0)) / 1.5)); el += lerp(42, 0, k); dk *= lerp(3.4, 1, k); az += sh.side * lerp(75, 0, k) * D2R; }
  else if (mv === 'handheld') dk = lerp(1.03, .98, e);
  // a slow float under every non-static move (loops: periods divide the loop)
  if (mv !== 'static') { const P1 = Wd.per(6.1), P2 = Wd.per(4.7); az += 2.0 * D2R * Math.sin(TAU * t / P1 + ph); el += 1.0 * Math.sin(TAU * t / P2 + ph * 2); }
  // punch-in on the stressed word
  if (sh.snapAt != null && t >= sh.snapAt) dk *= lerp(1, .8, E.outExpo(clamp((t - sh.snapAt) / .16)));
  const dist = (fh / 2) / Math.tan(fov * D2R / 2) * dk;
  const ce = Math.cos(el * D2R);
  const pos = new T3.Vector3(tgt.x + Math.sin(az) * ce * dist, tgt.y + Math.sin(el * D2R) * dist, tgt.z + Math.cos(az) * ce * dist);
  const rx = Math.cos(az), rz = -Math.sin(az);   // the lens's right, on the ground
  // address: the subject sits off-centre (left by default, right on the alternate angle) — a sideways truck of lens and aim
  if (sh.type === 'address' && P_.off) { const o = P_.off * fh * aspect * (sh.side < 0 && sh._alt ? -1 : 1); pos.x += rx * o; pos.z += rz * o; tgt.x += rx * o; tgt.z += rz * o; }
  if (truck) { pos.x += rx * truck; pos.z += rz * truck; tgt.x += rx * truck * .4; tgt.z += rz * truck * .4; }
  if (craneY) { pos.y += craneY; tgt.y += craneY * .35; }
  if (mv === 'handheld') { const n = (a, b) => Math.sin(TAU * t * a + b) * .6 + Math.sin(TAU * t * a * 2.3 + b * 2) * .4, A = .045 * Math.max(.6, fh / 2); pos.x += A * n(.31, 1); pos.y += A * .8 * n(.27, 2); tgt.x += A * .6 * n(.23, 3); tgt.y += A * .6 * n(.37, 4); }
  // impacts (slams, falls, mic drops) shake the lens briefly when they are in the shot
  for (const s_ of (Wd.shakes || [])) { const u = tw - s_.t; if (u < 0 || u > .6) continue; if (s_.c && !sh.subs.some(x => x.c === s_.c) && sh.type !== 'wide') continue; const a = s_.amp * .06 * Math.max(.6, fh / 2) * Math.exp(-6 * u); pos.y += a * Math.sin(TAU * 11 * u); pos.x += a * .7 * Math.sin(TAU * 13 * u + 1); }
  if (sh.type === 'over_shoulder' && persons.length) {
    const A = persons[0], Bp = persons[1] || (sh.lookAt ? (() => { const tg2 = s3Target(Wd, sh.lookAt, A.c, tw); return tg2 ? { x: tg2.p[0], z: tg2.p[1], y: 0, h: 1.8 } : null; })() : null);
    const fy = Bp ? Math.atan2(Bp.x - A.x, Bp.z - A.z) : s3PosAt(A.c, tw).yaw, rgt = [Math.cos(fy), -Math.sin(fy)];
    const sd = sh.line ? -(sh.line.s) * (A.c === sh.line.A ? 1 : -1) : sh.side;
    const drift = mv === 'static' ? 0 : lerp(-.12, .12, e);
    // sideways offset: far enough that the near head (seen from behind) never covers the far face — angular separation of
    // the two heads > both half-widths + 3° (big chunky heads need more; capped where the separation peaks)
    const hwA = (A.c.rig.B ? A.c.rig.B.head[0] * A.c.rig.sc : .4) * .6, hwB = Bp && Bp.c && Bp.c.rig.B ? Bp.c.rig.B.head[0] * Bp.c.rig.sc * .6 : .3;
    const Dp = 1.6 + drift, dAB = Bp ? Math.max(.8, Math.hypot(Bp.x - A.x, Bp.z - A.z)) : 3, latMax = Math.sqrt(Dp * (Dp + dAB));
    let lat = Math.max(.78, (A.c.rig.B ? A.c.rig.B.head[0] * A.c.rig.sc : .4) * 1.5);
    for (let i = 0; i < 40 && lat < latMax; i++) { const sep = Math.atan(lat / Dp) - Math.atan(lat / (Dp + dAB)), aA = Math.atan(hwA / Math.hypot(Dp, lat)), aB = Math.atan(hwB / Math.hypot(Dp + dAB, lat)); if (sep >= aA + aB + 3 * D2R) break; lat = Math.min(latMax, lat + .06); }
    pos.set(A.x - Math.sin(fy) * Dp + rgt[0] * lat * sd * -1, A.y + A.h * 1.0, A.z - Math.cos(fy) * Dp + rgt[1] * lat * sd * -1);
    tgt.set(Bp ? Bp.x : A.x + Math.sin(fy) * 3, (Bp ? Bp.y + Bp.h * .82 : A.h * .8), Bp ? Bp.z : A.z + Math.cos(fy) * 3);
  }
  // framing fit (solved once per shot by the scene's pickAz): distance scale + a sideways/vertical shift in picture units, so
  // every named subject's head sits in the safe box at a readable size for the whole shot
  if (sh._fit) {
    const f = sh._fit, d = pos.clone().sub(tgt); if (f.k !== 1) { d.multiplyScalar(f.k); pos.copy(tgt).add(d); }
    if (f.x || f.y) {
      const D = d.length() || 1, th = Math.tan(fov * D2R / 2), fw = d.clone().multiplyScalar(-1 / D), rt = new T3.Vector3(fw.z, 0, -fw.x); if (rt.lengthSq() < 1e-8) rt.set(1, 0, 0); rt.normalize().multiplyScalar(-1);
      const upv = new T3.Vector3().crossVectors(rt, fw).normalize(), sx = -f.x * D * th * aspect, sy = -f.y * D * th;
      pos.addScaledVector(rt, sx).addScaledVector(upv, sy); tgt.addScaledVector(rt, sx).addScaledVector(upv, sy);
    }
  }
  // closed interiors: the lens stays inside the walls (pull in along the view line, widen the lens to keep the framing)
  if (Wd.room && !Wd.room.dio && sh.type !== 'iso' && sh.type !== 'top_down') {
    const hw = Wd.room.w / 2 - .3, hd = Wd.room.d / 2 - .3, dx = pos.x - tgt.x, dz = pos.z - tgt.z; let k = 1;
    if (Math.abs(pos.x) > hw && Math.abs(dx) > 1e-6) k = Math.min(k, ((dx > 0 ? hw : -hw) - tgt.x) / dx);
    if (Math.abs(pos.z) > hd && Math.abs(dz) > 1e-6) k = Math.min(k, ((dz > 0 ? hd : -hd) - tgt.z) / dz);
    k = clamp(k, .25, 1); squeeze = k;
    if (k < 1) { pos.set(tgt.x + dx * k, tgt.y + (pos.y - tgt.y) * k, tgt.z + dz * k); fov = Math.min(84, 2 * Math.atan(Math.tan(fov * D2R / 2) / k) / D2R); }
    pos.y = Math.min(pos.y, (Wd.room.h || 3.2) - .25);
  }
  return { pos, tgt, fov, fh, squeeze };
}
// a solid whose footprint holds the aim point below its top (a room slab, a ceiling, a floor block) is not a wall to dodge
// the lens inside a solid (a wall, a desk, a parked van) or within a hand's width of one; an enclosing slab (the aim point
// itself inside its footprint below its top: a floor, a room shell) is not "geometry in front of the lens"
function s3dCamInside(Wd, pos, tgt) {
  const m = .1;
  // (a lens behind a room's open fourth wall is fine: that wall hides as an occluder; inside the wall itself is not)
  const b = (Wd.solids || []).find(b => !s3dEncl(b, tgt) && b.max.y > .5 && pos.x > b.min.x - m && pos.x < b.max.x + m && pos.z > b.min.z - m && pos.z < b.max.z + m && pos.y < b.max.y + m && pos.y > b.min.y - m);
  return b ? `a solid ${[b.min.x, b.min.y, b.min.z].map(v => v.toFixed(1))}..${[b.max.x, b.max.y, b.max.z].map(v => v.toFixed(1))} (lens ${[pos.x, pos.y, pos.z].map(v => v.toFixed(1))})` : null;
}
function s3dEncl(b, p) { return p && p.x > b.min.x && p.x < b.max.x && p.z > b.min.z && p.z < b.max.z && p.y < b.max.y; }   // (also a ceiling slab overhead)
function s3Collide(Wd, pos, tgt) {
  // never inside a building: slide the camera toward the subject until it is outside every box (+margin)
  for (let it = 0; it < 4; it++) {
    let hit = false;
    for (const b of Wd.solids) {
      const m = .35; if (s3dEncl(b, tgt)) continue;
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
    (Wd.vfx || []).forEach(x => { if (!inChain(x.a)) return; if (x.kind === 'freeze' && !(Wd.vfx || []).some(y => y.kind === 'flash' && y.a === x.a)) push(x.a, 'record_scratch', .6, 'freeze'); if (x.kind === 'flash') push(x.a, 'camera_shutter', .6, 'flash'); });
    (Wd.warps || []).forEach(w => { if (w.k > 0 && inChain(w.a)) push(w.a, 'whoosh', .3, 'slowmo', { dur: 1.2 }); });
    Wd.chars.forEach(c => {
      if (c.extra) return;
      const isSubj = t => { const sh = shotAt(t); return !!(sh && sh.subs.some(x => x.c === c)); };
      c.moves.forEach(m => {
        if (m.tp) return;
        if (m.gait === 'drive') { if (inChain(m.t0)) push(m.t0, 'car_pass', .4, 'vehicle', { who: c.name, dur: +Math.min(3, m.T).toFixed(2) }); return; }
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
      c.layers.forEach(l => { if (l.kind === 'jump' && inChain(l.t0)) push(l.t0, 'jump', .45, 'impact', { who: c.name });
        if (l.biz || !inChain(l.t0)) return;
        const fx = { slam: ['thud', .75, .42], mic_drop: ['thud', .55, .78], high_five: ['slap', .5, .42], throw_money: ['tada', .35, .1], spray: ['whoosh', .35, 0], selfie: ['camera_shutter', .35, 1.2], alarm: ['buzzer_wrong', .35, 0], flex: ['boing', .25, .3], count_money: ['counter_tick', .3, .2] }[l.kind];
        const dd = +(l.t1 - l.t0).toFixed(2);   // every verb is an action event {t, kind:'action', do, dur}; known impacts carry their sound name
        if (fx) push(l.t0 + fx[2], fx[0], fx[1], 'action', { who: c.name, what: l.kind, do: l.kind, dur: dd }); else if (l.kind !== 'talk') push(l.t0, l.kind, .3, 'action', { who: c.name, do: l.kind, dur: dd }); });
      c.pops.forEach(p => { if (inChain(p.t)) push(p.t, 'pop', .45, 'spawn', { who: c.name }); });
      c.props.forEach(p => { if (p.item === null && p.slot === 'R' && p.t > A && inChain(p.t)) push(p.t + .25, 'thud', .3, 'impact', { who: c.name, what: 'drop' }); });
    });
  });
  return out.sort((a, b) => a.t - b.t);
}

// ---------- composition check (per shot): subject inside the safe area, facing the lens, nothing covering the face ----------
// framing guard v2: the smallest readable head (fraction of the visible picture's height) per shot type; a vertical
// full-frame canvas reads heads smaller than an inset picture, so its floor is scaled down
const S3D_HMIN = { close: .18, medium: .18, address: .18, over_shoulder: .12, full: .07, tracking: .07, third_person: .06, wide: .06, aftermath: .04 };
function s3dHMin(Wd, sh, aspect) { const m = S3D_HMIN[sh.type]; if (m == null || sh.subs.filter(x => x.c).length > 2) return m == null ? 0 : Math.min(m, .06); return m * (!Wd.inset && aspect < 1 ? .62 : 1); }
// set meshes that really block a view (static, opaque, not hidden at render when in the way); built once, deterministically
function s3dOccl(Wd) {
  if (Wd._occl) return Wd._occl;
  const T3 = Wd.T3, skip = new Set(), objs = [];
  Wd.chars.forEach(c => c.rig.root.traverse(o => skip.add(o)));
  (Wd.occ || []).forEach(o => o.obj.traverse(x => skip.add(x)));
  (Wd.movers || []).forEach(m => m.traverse && m.traverse(x => skip.add(x)));
  Wd.scene.traverse(o => { if (!o.isMesh || o.isInstancedMesh || skip.has(o) || o.userData.live) return; const m = o.material; if (!m || Array.isArray(m) || m.side === T3.BackSide || m.isShadowMaterial || (m.transparent && (m.opacity ?? 1) < .6)) return; objs.push(o); });
  // anything an ambient animation moves is not a wall: compare world matrices at two times, then restore every transform
  const all = []; Wd.scene.traverse(o => all.push([o, o.position.clone(), o.quaternion.clone(), o.scale.clone(), o.visible]));
  const snap = () => { Wd.scene.updateMatrixWorld(true); return objs.map(o => o.matrixWorld.elements.slice()); };
  let a = null, b = null; try { Wd.anims.forEach(f => f(0)); a = snap(); Wd.anims.forEach(f => f(1.7)); b = snap(); } catch (e) { a = b = null; }
  all.forEach(([o, p, q, k, v]) => { o.position.copy(p); o.quaternion.copy(q); o.scale.copy(k); o.visible = v; }); Wd.scene.updateMatrixWorld(true);
  const vis = o => { for (let x = o; x; x = x.parent) if (!x.visible) return false; return true; };
  Wd._occl = objs.filter((o, i) => vis(o) && (!a || a[i].every((e, j) => Math.abs(e - b[i][j]) < 1e-4)) && (o.geometry.boundingSphere || o.geometry.computeBoundingSphere() || o.geometry.boundingSphere).radius < 40);
  Wd._occl.forEach(o => o.updateMatrixWorld(true));
  Wd._ray = new T3.Raycaster(); return Wd._occl;
}
function s3dRayHit(Wd, a, b, far) {
  const occ = s3dOccl(Wd), rc = Wd._ray, d = b.clone().sub(a), L = d.length(); if (L < 1e-4) return false;
  rc.set(a, d.divideScalar(L)); rc.near = .05; rc.far = far != null ? far : Math.max(.05, L - .22);
  return rc.intersectObjects(occ, false).length > 0;
}
function s3Comp(Wd, sh, tt, aspect, tcam, rays) {
  const V = Wd.T3.Vector3, v = new V(), cp = s3CamPose(Wd, sh, tt, aspect); s3Collide(Wd, cp.pos, cp.tgt);
  tcam.fov = cp.fov; tcam.aspect = aspect; tcam.near = .1; tcam.far = 400; tcam.position.copy(cp.pos); tcam.up.set(0, 1, 0); tcam.lookAt(cp.tgt); tcam.updateProjectionMatrix(); tcam.updateMatrixWorld();
  const xr = aspect < 1 ? .7 : .85, right = new V().setFromMatrixColumn(tcam.matrixWorld, 0);
  const persons = sh.subs.filter(x => x.c).map(x => x.c);
  const noFace = sh.type === 'over_shoulder' || sh.type === 'third_person' || sh.type === 'aftermath' || sh.type === 'top_down' || sh.type === 'wide' || sh.type === 'iso' || sh.type === 'insert' || (sh.ang != null && Math.abs(sh.ang) > 100);
  let frame = 0, face = 0, occ = 0, vis = 0, size = 0, los = 0, faceA = 0, n = 0, soft = 0, small = 0, ctr = 0, ray = 0, wall = 0, hf = 9;
  const hmin = s3dHMin(Wd, sh, aspect), noRay = sh.type === 'iso' || sh.type === 'top_down' || sh.type === 'insert';
  // framing guard: the head must sit inside the picture's safe area — clear of the caption band (vertical full frame) and the top HUD
  const yLo = Wd.inset ? -.8 : aspect < 1 ? -.34 : -.55, yHi = Wd.inset ? .86 : .8, xg = aspect < 1 ? .8 : .88, HF = S3D_HEADFRAC[sh.type] || S3D_HEADFRAC.medium;
  // over-the-shoulder: the near shoulder is meant to be cut; only the far subject must sit in the safe area
  for (const c of (sh.type === 'over_shoulder' ? persons.slice(1) : persons)) {
    if (s3dGone(c, tt)) continue;
    const sp = s3dSubjPt(c, tt), q = s3PosAt(c, tt), gy = Wd.groundY(sp.x, sp.z) + sp.y, h = sp.h, hw = c.kind === 'person' ? .42 : .22;
    for (const [l, y] of [[0, h], [0, h * .82], [0, h * .5], [hw, h * .82], [-hw, h * .82], [hw, h * .5], [-hw, h * .5]]) { v.set(sp.x + right.x * l, gy + y, sp.z + right.z * l).project(tcam); if (v.z > 1 || Math.abs(v.x) > xr || v.y > .94 || v.y < -.92) frame++; }
    // head: inside the safe area, readable size, a clear line of sight (walls, vehicles, tall props)
    const hp = new V(sp.head[0], Wd.groundY(sp.head[0], sp.head[2]) + sp.head[1], sp.head[2]); n++;
    v.copy(hp).project(tcam); const inV = v.z < 1 && Math.abs(v.x) < xg && v.y > yLo && v.y < yHi; if (!inV) vis++;
    if (sh.type !== 'iso' && sh.type !== 'top_down' && v.z < 1 && (Math.abs(v.x) > .8 || v.y < Math.max(yLo, -.8) || v.y > Math.min(yHi, .8))) ctr++;   // head centre in the central 80%
    if (rays && !noRay && (s3dRayHit(Wd, cp.pos, hp) || s3dRayHit(Wd, cp.pos, new V(hp.x, hp.y - sp.hh * .25, hp.z)))) ray++;   // real set geometry between lens and face
    if (sh.type !== 'insert') { const a = v.y; v.set(hp.x, hp.y + sp.hh * .5, hp.z).project(tcam); const fr_ = Math.abs(v.y - a); hf = Math.min(hf, fr_); if (hmin && fr_ < hmin) small++; if (fr_ < HF[0] || fr_ > HF[1]) size += fr_ < HF[0] ? Math.min(2, (HF[0] - fr_) / HF[0] * 2) : Math.min(2, (fr_ - HF[1]) / HF[1] * 2); }
    for (const b of Wd.solids) { if (b.max.y < Math.min(.9, hp.y + .05) || s3dEncl(b, hp) || b.containsPoint(hp)) continue; const tq = s3SegBox(cp.pos, hp, b); if (tq != null && tq < .94) { los++; break; } }
    // over-the-shoulder: the near shoulder must not cover the far subject's face
    if (sh.type === 'over_shoulder' && persons[0] && persons[0] !== c) { const a = s3dSubjPt(persons[0], tt), d = hp.clone().sub(cp.pos); for (let u = .1; u < .9; u += .05) { const px = cp.pos.x + d.x * u, py = cp.pos.y + d.y * u, pz = cp.pos.z + d.z * u; if (Math.hypot(px - a.head[0], pz - a.head[2]) < Math.max(.2, (persons[0].rig.B ? persons[0].rig.B.head[0] * persons[0].rig.sc : .4) * .55) && py < a.y + a.h + .05) { los++; break; } } }
    if (c.kind === 'person' || c.kind === 'sidekick') { const dy = Math.abs(wrapA(Math.atan2(cp.pos.x - q.x, cp.pos.z - q.z) - (c.kind === 'sidekick' ? s3DuoBotYaw(Wd, c, tt) : q.yaw))) * 180 / Math.PI; faceA = Math.max(faceA, dy); if (!noFace && dy > 100) face += 1 + (dy - 100) / 30; if (!noFace && dy > 55) soft += (dy - 55) / 60;
      // a speaking character faces the lens within ~60° (after the face module's head turn) in every shot but an over-the-shoulder / third-person / authored back angle
      if (!(sh.type === 'over_shoulder' || sh.type === 'third_person' || (sh.ang != null && Math.abs(sh.ang) > 100))) { const sy = s3dSpeakFace(Wd, c, tt, cp.pos); if (sy != null && sy > 60) face += 1 + (sy - 60) / 30; } }
    const fp = new V(q.x, gy + h * .82, q.z), d = fp.clone().sub(cp.pos), L2 = d.lengthSq() || 1;
    for (const o of Wd.chars) {
      if (o === c || persons.includes(o) || o.walker) continue;   // walkers in the way are hidden at render
      const p = s3PosAt(o, tt), oy = Wd.groundY(p.x, p.z) + p.y, u = ((p.x - cp.pos.x) * d.x + (oy + o.rig.height * .6 - cp.pos.y) * d.y + (p.z - cp.pos.z) * d.z) / L2;
      if (u > .02 && u < .95) { const px = cp.pos.x + d.x * u, py = cp.pos.y + d.y * u, pz = cp.pos.z + d.z * u; if (Math.hypot(px - p.x, pz - p.z) < .45 && py < oy + o.rig.height + .05) occ += o.extra ? .5 : 2; }
    }
  }
  // a named non-subject whose head is cut by the picture edge (half a face at the border reads as a framing mistake)
  let clip = 0; const V2 = new V();
  if (!/^(iso|top_down|insert|wide|aftermath)$/.test(sh.type)) for (const o of Wd.chars) { if (o.extra || o.crosser || persons.includes(o) || (o.kind !== 'person' && o.kind !== 'sidekick') || s3dGone(o, tt)) continue; const hb = s3dHeadBox(Wd, o, tt, tcam, V2); if (hb.behind) continue; const inF = hb.x1 > -1 && hb.x0 < 1 && hb.y1 > -1 && hb.y0 < 1; if (inF && (hb.x0 < -1 || hb.x1 > 1 || hb.y1 > 1 || hb.y0 < -1)) clip++;
    // a speaking non-subject in the picture shows its face, not the back of its head (a reaction shot is not an over-the-shoulder)
    if (inF && !/^(over_shoulder|third_person)$/.test(sh.type) && !(sh.ang != null && Math.abs(sh.ang) > 100)) { const sy = s3dSpeakFace(Wd, o, tt, cp.pos); if (sy != null && sy > 100) face += 1 + (sy - 100) / 30; }
    // a named neighbour nearer the lens covering a subject's face (head or torso over the head box), as the frame report measures it
    if (inF) { const qo = s3PosAt(o, tt), dO = Math.hypot(qo.x - cp.pos.x, qo.z - cp.pos.z);
      for (const c of (sh.type === 'over_shoulder' ? persons.slice(1) : persons)) { if (s3dGone(c, tt) || (c.kind !== 'person' && c.kind !== 'sidekick')) continue; const qc = s3PosAt(c, tt); if (dO > Math.hypot(qc.x - cp.pos.x, qc.z - cp.pos.z) - .05) continue;
        const h = s3dHeadBox(Wd, c, tt, tcam, new V()); if (h.behind) continue; const A = Math.max(1e-6, (h.x1 - h.x0) * (h.y1 - h.y0)); let cv = 0;
        for (const bx of [[hb.x0, hb.x1, hb.y0, hb.y1], [hb.sx0, hb.sx1, hb.feet, hb.y0]]) { const w = Math.min(h.x1, bx[1]) - Math.max(h.x0, bx[0]), h2 = Math.min(h.y1, bx[3]) - Math.max(h.y0, bx[2]); if (w > 0 && h2 > 0) cv += w * h2 / A; }
        if (cv > .25) occ += 2 * Math.min(1, cv); } } }
  // a named character right in front of the lens fills the frame (extras that close are hidden at render)
  for (const o of Wd.chars) { if (o.extra || persons.includes(o)) continue; const p = s3PosAt(o, tt); if (Math.hypot(p.x - cp.pos.x, p.z - cp.pos.z) < 1.8) { v.set(p.x, p.y + o.rig.height * .6, p.z).project(tcam); if (v.z < 1 && Math.abs(v.x) < 1.1 && Math.abs(v.y) < 1.1) occ += 2; } }
  // the lens itself inside a wall / van / tall prop
  for (const b of Wd.solids) { const m = .15; if (b.max.y < .9 || s3dEncl(b, cp.tgt)) continue; if (cp.pos.x > b.min.x - m && cp.pos.x < b.max.x + m && cp.pos.z > b.min.z - m && cp.pos.z < b.max.z + m && cp.pos.y < b.max.y && cp.pos.y > b.min.y - m) { los++; break; } }
  // a wall / panel right in front of the lens covering most of the picture
  if (rays && sh.type !== 'over_shoulder') { let hit = 0; for (const gx of [-.6, 0, .6]) for (const gy of [-.6, 0, .6]) { v.set(gx, gy, .5).unproject(tcam); if (s3dRayHit(Wd, cp.pos, v.clone(), .6)) hit++; } if (hit >= 5) wall++; }
  return { frame, face, occ, vis, size, los, faceA, n, soft, small, ctr, ray, wall, clip, hf: hf === 9 ? null : hf };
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
// a character's face angle to the lens (degrees, after the face module's speaker head turn) while it speaks; null when silent
function s3dSpeakFace(Wd, c, t, camPos) {
  if (typeof s3FaceSpeech !== 'function' || (c.kind !== 'person' && c.kind !== 'sidekick')) return null;
  const tk = c.layers.some(l => l.kind === 'talk' && t >= l.t0 && t <= l.t1), sp = s3FaceSpeech(Wd, c, t, tk); if (!sp.spk || sp.narr) return null;   // narrator lines are nobody's speech
  const y = typeof s3FaceSpeakerYaw === 'function' ? s3FaceSpeakerYaw(c.name, t, camPos) : null; return y == null ? null : y;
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
    if (x.style === 'sticker') return s3DuoStickerEl(ov, x);
    const el = x.style === 'card' ? h('div', 's3-card', ov, `<span>${esc(x.text)}</span>`) : x.style === 'bubble' ? h('div', 's3-bub', ov, esc(x.text)) : h('div', 's3-stk' + (x.color === 'yellow' || /\?|!/.test(x.text) ? ' y' : ''), ov, esc(x.text));
    return { x, el, rot: ((s3hash(x.text + x.t0) % 13) - 6) };
  });
  // composition aspect: the visible picture (a 4:3 inset when S-LOOK's "frame" is set), not the page
  const fr = s.__frame || (() => { try { return typeof s3FrameRect === 'function' ? s3FrameRect(v, W, H) : typeof s3LookFrameOf === 'function' ? s3LookFrameOf(v) : null; } catch (e) { return null; } })();
  const aspect = fr && fr.w > 0 && fr.h > 0 ? fr.w / fr.h : (s3dAspect(v.frame ?? SPEC.frame) || W / H), vtmp = new T3.Vector3();
  if (Math.abs(aspect - W / H) > .05) Wd.inset = true;   // a small inset picture: people are framed tighter
  S3.frameInfo = S3.frameInfo || {}; S3.frameInfo[s.i] = { aspect, fr: fr || null, bars: false };
  const rAspect = typeof S3.renderAspect === 'function' ? (S3.renderAspect(v, W, H) || aspect) : aspect;
  // per shot (once, so the camera never jumps mid-shot): swing the azimuth until the lens is outside buildings with a clear view
  // per shot (once, so the camera never jumps mid-shot): solve azimuth / height / width so the lens is outside buildings with
  // a clear view AND the composition passes (subject in the safe area, facing the lens, face uncovered). Deterministic search order.
  const tcam = new T3.PerspectiveCamera(45, aspect, .1, 400);
  function pickAz(sh, k) {
    if (sh._azOff != null) return;
    sh._fit = null; sh._reaim = false;
    const person = sh.subs.some(x => x.c) && sh.type !== 'wide' && sh.type !== 'top_down';
    const tight = sh.line || sh.type === 'address' || sh.type === 'third_person' || sh.move === 'lead' || sh.photoAz != null;
    const cands = (sh._fb && !sh._noFb ? [0, 30, -30, 60, -60, 90, -90, 120, -120, 150, -150, 180] : tight ? [0, 15, -15, 30, -30] : person ? [0, 30, -30, 55, -55, 85, -85, 115, -115] : [0, 30, -30, 60, -60, 95, -95, 135, -135, 180]).map(d => d * D2R * (sh.side || 1));
    // (the last two variants move the lens closer: they are reached only when heads read too small)
    const vars = sh.type === 'iso' ? [[0, 1]] : [[0, 1], [12, 1], [0, 1.25], [14, 1.35], [-4, .85], [24, 1.15], [4, .72], [10, .6], [40, 1.05]];
    const evalC = (off, vi, rays) => {
      sh._azOff = off; sh._elAdd = vars[vi][0]; sh._wideK = vars[vi][1];
      let sc = Math.abs(off) * .02 + vi * .35, F = 0, Fa = 0, O = 0, Sq = 0, Vi = 0, Sz = 0, Lo = 0, FA = 0, Nn = 0, Sm = 0, Ct = 0, Ray = 0, Wall = 0, Cl = 0, HF = 9, In = 0;
      for (const u of [.04, .27, .5, .73, .96]) {   // start to end: lens and subject both move
        const tt = sh.t0 + (sh.t1 - sh.t0) * u, cp = s3CamPose(Wd, sh, tt, aspect);
        if (cp.squeeze != null && cp.squeeze < .6) { sc += (.6 - cp.squeeze) * 12; Sq++; }   // an interior wall right behind the lens: turn instead
        for (const b of Wd.solids) {
          const m = .3; if (s3dEncl(b, cp.tgt)) continue;
          if (cp.pos.x > b.min.x - m && cp.pos.x < b.max.x + m && cp.pos.z > b.min.z - m && cp.pos.z < b.max.z + m && cp.pos.y < b.max.y + m && cp.pos.y > b.min.y - m) { sc += 40; In++; }   // inside / against geometry: rejected
          else { const tq = s3SegBox(cp.pos, cp.tgt, b); if (tq != null && tq < .9) sc += b.max.y > 2.6 ? 3 : 1; }
        }
        const cm = s3Comp(Wd, sh, tt, aspect, tcam, rays); F += cm.frame; Fa += cm.face; O += cm.occ; Vi += cm.vis; Sz += cm.size; Lo += cm.los; FA = Math.max(FA, cm.faceA); Nn += cm.n; sc += cm.soft * .8;
        Sm += cm.small; Ct += cm.ctr; Ray += cm.ray; Wall += cm.wall; Cl += cm.clip; if (cm.hf != null) HF = Math.min(HF, cm.hf);
      }
      sc += F * 1.2 + Fa * 3 + O * 2 + Vi * 4 + Sz * 1.5 + Lo * 4 + Sm * 2.5 + Ct * 2 + Ray * 5 + Wall * 6 + Cl * 1.5;
      return { off, vi, F, Fa, O, Sq, sc, Vi, Sz, Lo, FA, Nn, Sm, Ct, Ray, Wall, Cl, HF: HF === 9 ? null : HF, rays, In };
    };
    const search = early => { const L = []; for (let vi = 0; vi < vars.length; vi++) for (const off of cands) { const c = evalC(off, vi, false); L.push(c); if (early && c.sc < .7 + vi * .35 && !(c.Sm || c.Ct || c.O >= 2)) return L; } return L; };
    // cheap pass (projections only), then real-geometry rays on the best few; widen to the full search if none is clear
    const clear = r => !r.Ray && !r.Wall && !r.Sm && !r.Ct && r.O < 2 && r.Vi === 0 && !r.In;
    const verify = L => { let bb = null; for (const c of L.slice().sort((x, y) => x.sc - y.sc).slice(0, 8)) { const r = evalC(c.off, c.vi, true); if (!bb || r.sc < bb.sc - 1e-9) bb = r; if (clear(r)) break; } return bb; };
    let best = verify(search(true));
    if ((best.Nn > 0 || best.In) && !clear(best)) { const b2 = verify(search(false)); if (b2.sc < best.sc - 1e-9) best = b2; }
    // heads too small to read: tighten the lens to the floor (once) before anything else
    if (best.Nn > 0 && best.Sm > 0 && best.HF > 0 && !sh._tight && sh.type !== 'iso' && sh.type !== 'top_down') { const hm = s3dHMin(Wd, sh, aspect); if (hm > 0) { sh._tight = true; sh.zoom = (sh.zoom || 1) * clamp(hm / best.HF * 1.08, 1, 2.2); sh._azOff = null; return pickAz(sh, k); } }
    // the 180° line (or a tight move) must not cost a face: fall back to the free search
    if (tight && sh.line && sh.photoAz == null && (best.Fa > 0 || best.F > 2 || best.Sq > 1 || best.Vi > 0 || best.Lo > 0 || best.Ray > 0 || best.Wall > 0)) { sh.line = null; sh._azOff = null; return pickAz(sh, k); }
    // framing guard failed (head off-picture / too small / off-centre, blocked line of sight, a wall on the lens, back to the lens):
    // a safe medium on the subject, once; kept only if it is not worse
    const faceReq = !/^(over_shoulder|third_person|wide|iso|top_down|aftermath|insert)$/.test(sh.type) && !(sh.ang != null && Math.abs(sh.ang) > 100);
    const badN = b => b.Vi + b.Lo + 2 * b.Ray + 2 * b.Wall + b.Sm + b.Ct + Math.floor(b.O / 2) + (faceReq && b.Fa > 1.5 ? 2 : 0);
    const bad = b => b.Nn > 0 && (b.Vi > 0 || b.Lo > 1 || b.Ray > 0 || b.Wall > 0 || b.Sm > 0 || b.Ct > 0 || b.O >= 2 || (faceReq && b.Fa > 1.5));
    if (bad(best) && !sh._fb && sh.photoAz == null && sh.subs.some(x => x.c)) {
      const keep = { ...sh, subs: sh.subs.slice() }, prevBest = best;
      const lying = sh.subs.some(x => x.c && x.c.kind === 'person' && s3dSubjPt(x.c, (sh.t0 + sh.t1) / 2).h < .8);
      sh._fb = true; sh._tight = false; sh.type = lying ? 'full' : 'medium'; sh.line = null; sh.ang = null; sh.low = false; sh.high = false; sh.height = null; sh.zoom = 1;
      sh.subs = keep.type === 'over_shoulder' && sh.subs.filter(x => x.c).length > 1 ? [sh.subs.filter(x => x.c)[1]] : sh.subs.filter(x => x.c).slice(0, 2); if (sh.move !== 'static') sh.move = 'push'; sh._azOff = null;
      pickAz(sh, k);
      const g = sh._guard; if (g && g._bad > badN(prevBest)) { Object.assign(sh, keep, { _fb: true, _azOff: null }); sh._noFb = true; pickAz(sh, k); }
      return;
    }
    sh._azOff = best.off; sh._elAdd = vars[best.vi][0]; sh._wideK = vars[best.vi][1];
    try { fitShot(sh); } catch (e) { (window.__errors || []).push("fit: " + e.message + " " + (e.stack || "").slice(0, 300)); }
    sh._guard = { subjectVisible: best.Nn === 0 ? null : best.Vi === 0 && !best.Ray && !best.Wall && !best.Sm && !best.Ct && best.O < 2, faceAngle: Math.round(best.FA), occluded: best.Lo > 0 || best.Ray > 0 || best.Wall > 0 || best.O >= 2, fallback: !!sh._fb && !sh._noFb, headSize: +(best.Sz).toFixed(2), headFrac: best.HF == null ? null : +best.HF.toFixed(3), tooSmall: best.Sm > 0, offCentre: best.Ct > 0, wallOnLens: best.Wall > 0, _vi: best.Vi, _bad: badN(best) };
    const rep = { scene: s.i, shot: k, type: sh.type, subject: sh.subs.map(x => x.c ? x.c.name : x.place ? x.place.name : 'point').join('+'), t0: +sh.t0.toFixed(2),
      score: +best.sc.toFixed(2), outOfSafeArea: best.F, facingAway: +best.Fa.toFixed(2), occluded: +best.O.toFixed(2), az: Math.round(best.off / D2R), higher: vars[best.vi][0], wider: vars[best.vi][1],
      subjectVisible: sh._guard.subjectVisible, faceAngle: sh._guard.faceAngle, blocked: sh._guard.occluded, fallback: sh._guard.fallback,
      ok: best.F === 0 && best.Fa === 0 && best.O < 2 };
    S3.comp.push(rep); if (typeof window !== 'undefined') window.__s3comp = S3.comp;   // read-only view for QA harnesses
    if (S3_DEBUG) { console.log('[scene3d] composition', JSON.stringify(rep)); if (!rep.ok) (window.__errors || []).push(`scene3d composition: scene ${s.i + 1} shot ${k + 1} (${rep.type} ${rep.subject}) safe-area misses ${rep.outOfSafeArea}, facing ${rep.facingAway}, occluded ${rep.occluded}`); }
  }
  // framing fit (after the azimuth / height solve): scale the lens distance and shift the picture so every named subject's
  // head box stays inside the safe box (vertical: x 90..972, y 260..1536 of 1080x1920) for the whole shot, at a readable size
  // for the shot type; a named neighbour cut by the picture edge is pushed out of frame or taken into the shot. Once per shot.
  // sizes (vertical): close by the head box (fraction of the picture height); the rest by the whole body (head top to feet),
  // so chunky big-headed casts and slim ps2 casts get the same cut (full: feet in, medium: cut near the hips)
  const S3D_FIT = { close: ['h', .22, .3, .3], medium: ['b', .95, 1.25, .2], address: ['b', .95, 1.25, .2], full: ['b', .5, .64, .13], tracking: ['b', .45, .6, .12] };   // [by, lo, hi, head cap]
  function fitShot(sh) {
    sh._fit = null;
    if (/^(iso|top_down|insert)$/.test(sh.type) || (sh.photoAz != null && !sh.duo) || sh.mont) return;
    let subj = sh.subs.filter(x => x.c).map(x => x.c); if (sh.type === 'over_shoulder' && subj.length > 1) subj = subj.slice(1);
    subj = subj.filter(c => c.kind === 'person' || c.kind === 'sidekick'); if (!subj.length) return;
    const V2 = new T3.Vector3(), sn = s3dSafeNdc(aspect), m = .02, vert = aspect < 1, wideT = /^(wide|aftermath|third_person)$/.test(sh.type);
    const botOnly = subj.every(c => c.kind === 'sidekick'), dlg0 = /^(close|medium|address)$/.test(sh.type);
    // (a lone floating bot is all head: size it by that box, a little larger than a person's close-up head)
    const rng0 = vert && subj.length <= 2 ? (botOnly && dlg0 ? ['h', .36, .44, .5] : S3D_FIT[sh.type]) : null, dlg = /^(close|medium|address)$/.test(sh.type), ots = sh.type === 'over_shoulder', feetT = /^(full|tracking)$/.test(sh.type) && vert;
    const named = Wd.chars.filter(c => !c.extra && !c.crosser && !subj.includes(c) && (c.kind === 'person' || c.kind === 'sidekick') && !(sh.type === 'over_shoulder' && sh.subs[0] && sh.subs[0].c === c));
    const us = [.06, .35, .65, .94];
    // a speaking non-subject showing the back of its head to the lens (a reaction shot must not read as the speaker's back)
    const s3dBackSpk = (c, tt, cpos) => { const y = s3dSpeakFace(Wd, c, tt, cpos); return y != null && y > 100; };
    const measure = (f, inc) => {
      sh._fit = f; let U = null, hf = 0, bf = 0, F = 9, cover = 0; const others = [];
      for (const u of us) {
        const tt = sh.t0 + (sh.t1 - sh.t0) * u, tw = Wd.warp ? Wd.warp(tt) : tt, cp = s3CamPose(Wd, sh, tt, aspect); s3Collide(Wd, cp.pos, cp.tgt);
        tcam.fov = cp.fov; tcam.aspect = aspect; tcam.position.copy(cp.pos); tcam.up.set(0, 1, 0); tcam.lookAt(cp.tgt); tcam.updateProjectionMatrix(); tcam.updateMatrixWorld();
        for (const c of subj.concat(inc)) { if (s3dGone(c, tw)) continue; const b = s3dHeadBox(Wd, c, tw, tcam, V2); if (b.behind) continue; U = U ? { x0: Math.min(U.x0, b.x0), x1: Math.max(U.x1, b.x1), y0: Math.min(U.y0, b.y0), y1: Math.max(U.y1, b.y1) } : { x0: b.x0, x1: b.x1, y0: b.y0, y1: b.y1 }; if (subj.includes(c)) { hf = Math.max(hf, (b.y1 - b.y0) / 2); bf = Math.max(bf, (b.top - b.feet) / 2); F = Math.min(F, b.feet); } }
        const sb = subj.filter(c => !s3dGone(c, tw)).map(c => { const b = s3dHeadBox(Wd, c, tw, tcam, V2), q = s3PosAt(c, tw); b.d = Math.hypot(q.x - tcam.position.x, q.z - tcam.position.z); return b; });
        for (const c of named) {
          if (s3dGone(c, tw)) continue; const b = s3dHeadBox(Wd, c, tw, tcam, V2); if (b.behind || !(b.x1 > -1.02 && b.x0 < 1.02 && b.y1 > -1.02 && b.y0 < 1.02)) continue;
          if (!inc.includes(c)) others.push({ c, b, back: dlg && s3dBackSpk(c, tt, tcam.position) });
          // a subject's face covered by this neighbour's head or torso (when it stands nearer the lens), as the frame report measures it
          const q = s3PosAt(c, tw), d = Math.hypot(q.x - tcam.position.x, q.z - tcam.position.z);
          sb.forEach(h => { if (d > h.d - .05) return; const A = Math.max(1e-6, (h.x1 - h.x0) * (h.y1 - h.y0)); let cv = 0;
            for (const bx of [[b.x0, b.x1, b.y0, b.y1], [b.sx0, b.sx1, b.feet, b.y0]]) { const w = Math.min(h.x1, bx[1]) - Math.max(h.x0, bx[0]), hh = Math.min(h.y1, bx[3]) - Math.max(h.y0, bx[2]); if (w > 0 && hh > 0) cv += w * hh / A; }
            cover = Math.max(cover, Math.min(1, cv)); });
        }
      }
      return { U, hf, bf, F, others, cover };
    };
    const solve = (inc, forceH) => {
      let f = { k: 1, x: 0, y: 0 }; const rng = forceH ? ['h', forceH, forceH * 1.04, .42] : rng0;
      for (let it = 0; it < 5; it++) {
        const M = measure(f, inc); if (!M.U) { sh._fit = null; return null; }
        const U = M.U, Uw = U.x1 - U.x0, Uh = U.y1 - U.y0, Sw = sn.x1 - sn.x0 - 2 * m, Sh = sn.y1 - sn.y0 - 2 * m;
        let s = Math.min(1, Sw / Uw, Sh / Uh);
        const sz = rng ? (rng[0] === 'h' ? M.hf : M.bf) : 0;
        if (rng && sz > 0) { if (sz * s > rng[2]) s = rng[2] / sz; else if (sz < rng[1] && s >= 1) s = Math.min(rng[1] / sz, Sw / Uw, Sh / Uh); if (M.hf * s > rng[3]) s = rng[3] / M.hf; }
        if (wideT || !vert) s = Math.min(s, 1);
        if (ots) s = 1;   // over-the-shoulder: the lens rides the near shoulder; its distance is the shot
        const k2 = clamp(f.k / s, .4, 2.4);
        // where the union lands after the scale (about the picture centre, roughly): then shift into the safe box
        const sc_ = f.k / k2, X0 = U.x0 * sc_, X1 = U.x1 * sc_, Y0 = U.y0 * sc_, Y1 = U.y1 * sc_;
        let dx = 0, dy = 0;
        if (dlg && vert) { dy = .34 - (Y0 + Y1) / 2; if (Y1 + dy > sn.y1 - .06) dy = sn.y1 - .06 - Y1; if (subj.length + inc.length > 1 || sh.type !== 'address') { const cx = (X0 + X1) / 2, sc0 = (sn.x0 + sn.x1) / 2; if (Math.abs(cx - sc0) > .12 || X0 < sn.x0 + m || X1 > sn.x1 - m) dx = sc0 - cx; } }
        if (!dx) { if (X0 + dx < sn.x0 + m) dx = sn.x0 + m - X0; else if (X1 + dx > sn.x1 - m) dx = sn.x1 - m - X1; }
        if (feetT && M.F < 9) { dy = -.56 - M.F * sc_; if (Y1 + dy > sn.y1 - m) dy = sn.y1 - m - Y1; }   // full: feet near the bottom of the safe box, not floating mid-frame
        if (!(dlg && vert) && !feetT) { if (Y1 > sn.y1 - m) dy = sn.y1 - m - Y1; else if (Y0 < sn.y0 + m) dy = sn.y0 + m - Y0; }
        const nf = { k: k2, x: clamp(f.x + dx, -1.2, 1.2), y: clamp(f.y + dy, -1.2, 1.2) };
        const done = Math.abs(nf.k - f.k) < .01 && Math.abs(nf.x - f.x) < .01 && Math.abs(nf.y - f.y) < .01; f = nf; if (done) break;
      }
      sh._fit = f; return f;
    };
    let inc = [], f = solve(inc); if (!f) return;
    // a named neighbour cut by the edge: slide it out of the picture if the subjects still fit, else take it into the shot
    const cutOf = M => M.others.filter(o => o.back || o.b.x0 < -1 || o.b.x1 > 1 || o.b.y0 < -1 || o.b.y1 > 1);
    for (let pass = 0; pass < 3; pass++) {
      // (also: a subject's face mostly covered by a named neighbour nearer the lens → try the re-aim below)
      const M = measure(f, inc), cut = cutOf(M), cov = M.cover > .4; if ((!cut.length && !cov) || !M.U) break;
      const c0 = cut.length ? cut[0].c : null; let need = 0, dir = 0;
      if (c0) cut.filter(o => o.c === c0).forEach(o => { if (o.b.x1 > 1 && o.b.x0 > -1 && dir >= 0) { dir = 1; need = Math.max(need, 1.03 - o.b.x0); } else if (o.b.x0 < -1 && o.b.x1 < 1 && dir <= 0) { dir = -1; need = Math.min(need, -1.03 - o.b.x1); } });
      if (c0 && need && (dir > 0 ? M.U.x1 + need <= sn.x1 : M.U.x0 + need >= sn.x0)) {
        const f2 = { ...f, x: clamp(f.x + need, -1.4, 1.4) }, M2 = measure(f2, inc);
        if (M2.U && !cutOf(M2).some(o => o.c === c0) && M2.U.x0 >= sn.x0 - .02 && M2.U.x1 <= sn.x1 + .02) { f = f2; continue; }
      }
      // a single: tighten on the subject until the neighbour leaves the picture (a head no bigger than a close-up's)
      if (c0 && !inc.length && subj.length === 1 && dlg && M.hf > 0) {
        // (after the zoom the subject is re-centred: half its width plus the gap must reach past the picture edge)
        const w = (M.U.x1 - M.U.x0) / 2; let z = 1;
        cut.filter(o => o.c === c0).forEach(o => { const g = o.b.x0 >= M.U.x1 ? o.b.x0 - M.U.x1 : o.b.x1 <= M.U.x0 ? M.U.x0 - o.b.x1 : -1; z = g > 0 ? Math.max(z, 1.05 / (w + g)) : 9; });
        // (the duo's bot floats at the host's shoulder: its singles go tighter)
        if (z > 1 && M.hf * z <= (sh.duo ? .4 : .34)) { const f4 = solve(inc, Math.max(M.hf * z * 1.06, rng0 && rng0[0] === 'h' ? rng0[1] : 0)); if (f4) { const M4 = measure(f4, inc); if (!cutOf(M4).some(o => o.c === c0)) { f = f4; continue; } } }
      }
      // a single: swing the lens (up to 45°) until the neighbour leaves the picture, keeping the subject's face to the lens
      if ((!inc.length || cov) && subj.length === 1 && dlg && sh._azOff != null && !sh._reaim) {
        const az0 = sh._azOff, c = subj[0], tm = (sh.t0 + sh.t1) / 2; let hit = null;
        for (const d of [15, -15, 25, -25, 45, -45]) {
          sh._azOff = az0 + d * D2R; const f5 = solve(inc); if (!f5) continue; const M5 = measure(f5, inc); if (!M5.U || cutOf(M5).length || M5.cover > .25) continue;
          const cp = s3CamPose(Wd, sh, tm, aspect), q = s3PosAt(c, tm), body = c.kind === 'sidekick' ? s3DuoBotYaw(Wd, c, tm) : q.yaw, fa = Math.abs(wrapA(Math.atan2(cp.pos.x - q.x, cp.pos.z - q.z) - body)) / D2R;
          if (fa > (c.kind === 'sidekick' ? 70 : 55)) continue;
          hit = f5; break;
        }
        if (hit) { sh._reaim = true; f = hit; continue; }
        sh._azOff = az0; f = solve(inc) || f;
      }
      if (c0 && inc.length < 2) { const inc2 = inc.concat([c0]), f3 = solve(inc2); if (f3) { const M3 = measure(f3, inc2); if (!cutOf(M3).some(o => o.c === c0)) { inc = inc2; f = f3; continue; } } }
      break;
    }
    // the subjects themselves come first: if the neighbour handling left a subject's head cut by the edge, frame the subjects alone
    { const Ms = measure(f, []); if (Ms.U && (Ms.U.x0 < -1 || Ms.U.x1 > 1 || Ms.U.y1 > 1)) { const f0 = solve([]); if (f0) { f = f0; inc = []; } } }
    sh._fit = f; sh._fitInc = inc.map(c => c.name);
  }
  function camAt(t) {
    let k = 0; for (let i = 0; i < shots.length; i++) if (t >= shots[i].t0 - 1e-6) k = i;
    const sh = shots[k]; if (!sh) return { pos: new T3.Vector3(0, 6, 12), tgt: new T3.Vector3(0, 1, 0), fov: 45 };
    pickAz(sh, k); if (k > 0) pickAz(shots[k - 1], k - 1);   // (the previous shot's pose is needed for glides)
    let cp = s3CamPose(Wd, sh, t, aspect);
    const prev = k > 0 ? shots[k - 1] : null;
    if (sh.glide && prev) { const g = Math.min(1.1, (sh.t1 - sh.t0) * .6), u = (t - sh.t0) / g; if (u < 1) { const pp = s3CamPose(Wd, prev, sh.t0, aspect), w = E.inOutCubic(clamp(u)); cp = { pos: pp.pos.lerp(cp.pos, w), tgt: pp.tgt.lerp(cp.tgt, w), fov: lerp(pp.fov, cp.fov, w), fh: lerp(pp.fh, cp.fh, w) }; } }
    s3Collide(Wd, cp.pos, cp.tgt);
    cp.sh = sh;
    return cp;
  }
  S3.camAtScene = S3.camAtScene || {}; S3.camAtScene[s.i] = camAt;
  S3.camAt = S3.camAt || new Map(); if (!S3.camAt.has(chain)) S3.camAt.set(chain, t => { const sc = chain.scenes.find(x => t >= x.a - 1e-6 && t < x.b) || chain.scenes[chain.scenes.length - 1], f = S3.camAtScene[sc.i]; return f ? f(t) : null; });
  const lbT = h('div', 's3-lb', ov), lbB = h('div', 's3-lb s3-lb-b', ov), flash = h('div', 's3-flash', ov);
  [lbT, lbB].forEach((el, i) => { el.style.cssText = `position:absolute;left:0;width:100%;height:0;background:#000;opacity:0;${i ? 'bottom:0' : 'top:0'}`; });
  flash.style.cssText = 'position:absolute;inset:0;background:#fff;opacity:0';
  function render(t) {
    const cp = ((S3.camAtScene && S3.camAtScene[s.i]) || camAt)(t), tw = Wd.warp ? Wd.warp(t) : t;   // (the registered lens path: what the QA reports read)
    cam.fov = cp.fov; cam.aspect = rAspect; cam.position.copy(cp.pos); cam.up.set(0, 1, 0); cam.lookAt(cp.tgt); cam.near = .1; cam.far = 400; cam.updateProjectionMatrix(); cam.updateMatrixWorld();
    S3.curCam = cam;   // (the lens of the scene being rendered now: per-frame set dressing reads it, never a stale global)
    Wd.chars.forEach(c => { if (c.kind === 'person') s3ApplyPerson(Wd, c, tw, cam); else s3ApplyCreature(Wd, c, tw); });
    Wd.anims.forEach(f => f(tw));
    // moving vehicles never pass right in front of the lens or between it and the subject
    (Wd.movers || []).forEach(m => { const ab = cp.tgt.clone().sub(cam.position), L = ab.length() || 1, u = clamp(vtmp.copy(m.position).sub(cam.position).dot(ab) / (L * L)), px = cam.position.x + ab.x * u - m.position.x, pz = cam.position.z + ab.z * u - m.position.z; m.visible = cam.position.distanceTo(m.position) > 5 && !(u > 0 && u < .97 && Math.hypot(px, pz) < 2.2); });
    if (Wd.weather) Wd.weather(tw, cp.tgt);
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
        if (sub.some(q => d < q.d - .3 && (Math.hypot(ex - q.x, (ey - q.y) * .8) < er + q.rr || (d < 4.5 && Math.abs(vtmp.x) > .62) || (cp.sh.type !== 'full' && Math.abs(vtmp.x) < 1.25 && vtmp.y > -1.4 && vtmp.y < 1.3 && vtmp.z < 1)))) c.rig.root.visible = false; });   // B-BAG: no extra in front of a subject in a non-wide shot   // also: half-in-frame foreground clutter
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
  const stkMemo = new Map();
  function overlays(t, lt) {
    if (top) { const p = E.outCubic(P(lt, .15, .45)); setOp(top, p); }
    // cutscene letterbox (bars slide in/out; never in vertical: bars waste the phone screen), camera flash, freeze-frame grade
    let lb = 0; if (!VERT) for (const w of Wd.boxes) lb = Math.max(lb, Math.min(E.outCubic(clamp((t - w.a) / .35)), 1 - Math.pow(clamp((t - w.b + .35) / .35), 3)));
    const bh = (fr ? fr.h : H) * .11 * lb; lbT.style.height = bh.toFixed(1) + 'px'; lbB.style.height = bh.toFixed(1) + 'px'; setOp(lbT, lb > 0 ? 1 : 0); setOp(lbB, lb > 0 ? 1 : 0);
    if (fr) { lbT.style.top = fr.y + 'px'; lbB.style.top = (fr.y + fr.h - bh).toFixed(1) + 'px'; lbT.style.left = lbB.style.left = fr.x + 'px'; lbT.style.width = lbB.style.width = fr.w + 'px'; }
    let fl = 0, frz = 0; for (const x of Wd.vfx) { if (x.kind === 'flash') fl = Math.max(fl, t >= x.a ? Math.max(0, 1 - (t - x.a) / .35) : 0); if (x.kind === 'freeze' && t >= x.a && t < x.b) frz = 1; }
    setOp(flash, fl * .9); cv.style.filter = frz ? 'saturate(.45) contrast(1.12) brightness(1.04)' : '';
    stk.forEach(({ x, el, rot }) => {
      const a = x.t0, b = x.t0 + x.dur;
      const pin = P(t - s.a, a - s.a, .22), pout = P(t - s.a, b - s.a, .2);
      const vis = pin * (1 - pout);
      if (vis <= 0) { setOp(el, 0); return; }
      if (x.style === 'card') { setOp(el, vis); setTf(el, `scale(${lerp(.85, 1, E.outBack(pin)).toFixed(3)})`); return; }
      if (x.style === 'sticker') { s3DuoStickerAt(Wd, x, el, rot, t, pin, vis, camAt, rAspect, stkMemo); return; }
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

// ---------- duo (S-DUO): a host and a floating sidekick talk a topic through, one scene per line ----------
// scene "lines": [{who, say, emote, gesture, sticker, icon, react, look, shot}] — voices come from the top-level "cast";
// the timeline gives each line its start/end (scene-local) and words.
const S3_DUO_GEST = { palms: 'palms', open: 'palms', openpalms: 'palms', explain: 'palms', point: 'point', pointat: 'point', count: 'count_fingers', countfingers: 'count_fingers',
  facepalm: 'facepalm', shrug: 'shrug', think: 'think', thinking: 'think', chin: 'think', nod: 'nod', yes: 'nod', shake: 'shake_head', shakehead: 'shake_head', no: 'shake_head',
  laugh: 'laugh', wave: 'wave', cheer: 'cheer', clap: 'clap', spin: 'spin', bounce: 'jump', jump: 'jump', hop: 'jump' };
const S3_DUO_TONES = { yes: ['#3ddc84', '#0f2418'], no: ['#ff5a5f', '#ffffff'], fact: ['#4da3ff', '#ffffff'], money: ['#ffd23f', '#1b1820'], warning: ['#ff9f1c', '#1b1820'] };
function s3DuoTone(x, text) {
  const k = s3n(x); if (S3_DUO_TONES[k]) return k;
  const m = { true: 'yes', correct: 'yes', right: 'yes', green: 'yes', good: 'yes', false: 'no', myth: 'no', wrong: 'no', red: 'no', bad: 'no', cash: 'money', dollar: 'money', pay: 'money', gold: 'money', yellow: 'money', warn: 'warning', caution: 'warning', alert: 'warning', orange: 'warning', info: 'fact', blue: 'fact', note: 'fact', tip: 'fact' }[k];
  if (m) return m;
  const t = String(text || '').toLowerCase();
  if (/^(yes|yep|yup|true|correct|facts?|real|legit|right)\b/.test(t)) return 'yes';
  if (/^(no|nope|nah|false|myth|wrong|fake|cap)\b/.test(t)) return 'no';
  if (/[$€£¥]|\b(money|cash|paid|pay|cpm|rpm|revenue|income|salary|earn)/.test(t)) return 'money';
  if (/\b(warning|careful|scam|risk|danger|watch out|beware)\b|!$/.test(t)) return 'warning';
  return 'fact';
}
const s3DuoTxt = x => (x == null || typeof x === 'object' ? '' : String(x)).replace(/[\u0000-\u001f\u007f]/g, ' ').replace(/\s+/g, ' ').trim().slice(0, 24);
function s3DuoCount(txt) { const m = String(txt || '').toLowerCase().match(/\b(two|three|four|five|2|3|4|5)\b/); return m ? ({ two: 2, three: 3, four: 4, five: 5 }[m[1]] || +m[1]) : 0; }
// the scene's spoken lines → [{c, to, ln, t0, t1 (global), words (scene-local)}]
function s3DuoLines(Wd, s) {
  if (s._duo !== undefined) return s._duo;
  const sl = asArr(s.spec.lines).filter(l => l && typeof l === 'object' && String(l.say ?? '').trim());
  if (!sl.length) return (s._duo = null);
  const tl = asArr(s.sc && s.sc.lines), dur = s.b - s.a, out = [];
  sl.forEach((ln, i) => {
    const tli = tl.find(x => x && x.line === i) || null;
    const a = tli ? +tli.start : dur * i / sl.length + .05, b = tli ? +tli.end : dur * (i + 1) / sl.length - .05;
    const c = s3WhoList(Wd, ln.who, null)[0]; if (!c) return;
    out.push({ c, ln, i, t0: s.a + a, t1: s.a + Math.max(a + .4, b), words: tli && Array.isArray(tli.words) ? tli.words : null });
  });
  out.forEach(L => { L.to = (L.ln.to != null ? s3WhoList(Wd, L.ln.to, null)[0] : null) || Wd.chars.find(o => o !== L.c && !o.extra) || null; });
  return (s._duo = out.length ? out : null);
}
function s3DuoCompile(Wd, s, push) {
  const Ls = s3DuoLines(Wd, s); if (!Ls) return;
  Ls.forEach(L => {
    const c = L.c, ln = L.ln, a = L.t0 - s.a, d = Math.max(.4, L.t1 - L.t0), lis = L.to, key = 'duo' + s.i;
    if (c.kind === 'sidekick' && lis) c.duoTo = lis; if (lis && lis.kind === 'sidekick') lis.duoTo = c;
    const em = ln.emote ?? ln.emotion ?? ln.expression ?? ln.face;
    push({ who: c.name, do: 'talk', time: a, dur: d, ...(em ? { expression: em } : {}) }, s.a + a, s.b, key);
    // eyes: the listener watches the speaker; a human speaker turns to the partner, then gives the rest to the lens
    if (lis && lis.kind === 'person') push({ who: lis.name, do: 'look', to: c.name, time: Math.max(0, a - .15), dur: d + .3 }, s.a + a, s.b, key);
    if (c.kind === 'person') {
      const lk = s3n(ln.look ?? '');
      if (/^(camera|viewer|us|lens)$/.test(lk)) push({ who: c.name, do: 'look', to: 'camera', time: a, dur: d }, s.a + a, s.b, key);
      else if (lis && lk !== 'away') { const all = lk && lk !== 'camera', d1 = all ? d : Math.min(.9, d * .25); push({ who: c.name, do: 'look', to: lis.name, time: a, dur: d1 }, s.a + a, s.b, key); if (!all) push({ who: c.name, do: 'look', to: 'camera', time: a + d1 + .1, dur: d - d1 - .1 }, s.a + a, s.b, key); }
    }
    // gesture ("palms", "point", "count:3", "facepalm", "shrug", "think", "nod", …)
    const gs = ln.gesture ?? ln.gest;
    if (gs != null && gs !== '') {
      const [g0, g1] = String(gs).split(':'), k = S3_DUO_GEST[s3n(g0)] || s3Verb(g0);
      if (k && k !== 'talk' && k !== 'walk' && k !== 'run') {
        const at = ln.gesture_at != null ? s3Cue(s, ln.gesture_at) : null, gt = at ?? a + Math.min(.35, d * .15);
        const left = Math.max(.6, a + d - gt), gd = k === 'count_fingers' ? clamp(left - .2, 1.4, 3.4) : Math.min(left + .2, S3_DUR[k] ?? 1.8);
        const n = clamp(Math.round(+g1 || +ln.count || s3DuoCount(ln.say) || 3), 1, 5);
        if (c.kind === 'sidekick') c.layers.push({ t0: s.a + gt, t1: s.a + gt + gd, kind: k, item: String(n) });
        else push({ who: c.name, do: k, time: gt, dur: gd, item: String(n) }, s.a + gt, s.b, key);
      } else s3warn(`unknown duo gesture "${String(gs).slice(0, 20)}" (${Object.keys(S3_DUO_GEST).join(' ')})`);
    }
    // the listener's reaction (face), from mid-line
    const re = ln.react ?? ln.reaction;
    if (re && lis) { const e = s3Expr(re); if (e) lis.expr.push({ t: s.a + a + d * .35, name: e, d: d * .65 + .4 }); }
    // sidekick screen icon (on the bot whether it speaks or listens)
    const ic = s3DuoIcon(ln.icon ?? '');
    if (ic) { const bot = c.kind === 'sidekick' ? c : lis && lis.kind === 'sidekick' ? lis : null; if (bot) { const it = (ln.icon_at != null ? s3Cue(s, ln.icon_at) : null) ?? a + .1; bot.layers.push({ t0: s.a + it, t1: s.a + it + clamp(s3num(ln.icon_dur, 1.3), .4, 4), kind: 'icon', item: ic }); } }
    // sticker cued to a word
    const st = ln.sticker;
    if (st != null && st !== '' && st !== false) {
      const o = typeof st === 'object' ? st : { text: st }, text = s3DuoTxt(o.text ?? o.label ?? o.say);
      if (text) {
        let lt = o.cue != null ? s3Cue(s, o.cue) : null;
        if (lt == null && L.words) { const w0 = s3n(String(o.cue ?? text).split(/\s+/)[0]); const w = w0 && L.words.find(x => s3n(x.w) === w0 || (w0.length > 3 && s3n(x.w).startsWith(w0))); if (w) lt = +w.s; }
        if (lt == null) lt = a + d * .3;
        Wd.stickers.push({ t0: s.a + lt, dur: clamp(s3num(o.dur, 1.6), .6, 4), text, style: 'sticker', tone: s3DuoTone(o.tone ?? o.kind ?? o.color, text), who: null });
      }
    }
  });
}
// the sidekick faces its partner, turned partly toward the front (its authored facing) so its screen reads; smooth over ±0.3 s
function s3DuoBotYaw(Wd, c, t) {
  const R = c.rig, P = c.duoTo; let base = s3YawK(c, t);
  if (P) {
    let sx = 0, sz = 0;
    for (let k = -2; k <= 2; k++) {
      const tt = t + k * .15, q = s3PosAt(c, tt), p = s3PosAt(P, tt), toP = Math.atan2(p.x - q.x, p.z - q.z);
      let me = false; for (const l of c.layers) if (l.kind === 'talk' && tt >= l.t0 && tt <= l.t1) { me = true; break; }
      const y = lerpA(toP, s3YawK(c, tt), me ? .6 : .5); sx += Math.sin(y); sz += Math.cos(y);
    }
    base = Math.atan2(sx, sz);
  }
  return base + 7 * D2R * Math.sin(TAU * t / Wd.per(5.3) + c.ph * 4);
}
function s3DuoApplyBot(Wd, c, t) {
  const R = c.rig, ps = s3PosAt(c, t), per = Wd.per, ph = c.ph, gy = Wd.groundY(ps.x, ps.z);
  R.root.position.set(ps.x, gy + ps.y, ps.z); s3dPop(c, t);
  { const pst = c.post.length ? s3PostAt(c, t) : null; R.root.visible = !(pst && pst.kind === 'gone'); }
  let yaw = s3DuoBotYaw(Wd, c, t);
  // lip-sync on the screen: mouth level from the current word while one of its lines plays
  let talking = false, lvl = 0, wE = 0;
  for (const l of c.layers) if (l.kind === 'talk' && t >= l.t0 && t <= l.t1) talking = true;
  if (talking) { const k = s3CastWordAt(t), ws = s3Words(), w = k >= 0 ? ws[k] : null;
    if (w && t <= w.e + .02) { const u = (t - w.s) / Math.max(.06, w.e - w.s); wE = Math.sin(Math.PI * clamp(u)) * (.6 + .4 * ((s3hash(w.w) % 100) / 100)); lvl = wE > .62 ? 3 : wE > .3 ? 2 : wE > .06 ? 1 : 0; }
    else if (!ws.length) { wE = Math.max(0, Math.sin(TAU * 3.1 * t + ph * 9)); lvl = Math.round(wE * 2); } }
  let bob = .035 * Math.sin(TAU * t / per(1.9) + ph * 6) + .012 * Math.sin(TAU * t / per(.77) + ph * 3), pitch = .07 * wE, roll = .03 * Math.sin(TAU * t / per(3.7) + ph), spin = 0, lift = 0, back = 0, icon = null;
  for (const l of c.layers) {
    if (t < l.t0 || t > l.t1) continue; const u = t - l.t0, D = Math.max(.2, l.t1 - l.t0), e = S3_ENV(t, l.t0, l.t1, .15, .2);
    switch (l.kind) {
      case 'icon': icon = l.item; break;
      case 'nod': pitch += .32 * Math.max(0, Math.sin(TAU * 2.2 * u)) * e; break;
      case 'shake_head': yaw += .38 * Math.sin(TAU * 2.6 * u) * e; break;
      case 'spin': case 'cheer': spin += TAU * E.inOutCubic(clamp(u / Math.min(D, 1.1))); if (l.kind === 'cheer') lift += .09 * Math.abs(Math.sin(TAU * 1.6 * u)) * e; break;
      case 'jump': lift += .15 * Math.sin(Math.PI * clamp(u / .6)); break;
      case 'shrug': roll += .2 * Math.sin(TAU * 1.2 * u) * e; lift += .03 * e; break;
      case 'think': roll += .17 * e; pitch -= .1 * e; break;
      case 'laugh': lift += .04 * Math.abs(Math.sin(TAU * 4 * u)) * e; pitch -= .1 * e; break;
      case 'point': case 'palms': pitch += .12 * e; back -= .05 * e; break;
      case 'facepalm': pitch += .32 * e; break;
      case 'count_fingers': lift += .025 * Math.max(0, Math.sin(TAU * 1.3 * u)) * e; break;
      case 'wave': roll += .18 * Math.sin(TAU * 2 * u) * e; break;
    }
  }
  let en = c.expr0; for (const x of c.expr) { if (x.t > t) break; if (t <= x.t + x.d) en = x.name; }
  en = s3Expr(en) || 'neutral';
  if (en === 'skeptical' || en === 'sus') roll -= .13; else if (en === 'thinking' || en === 'confused') { roll += .12; pitch -= .08; } else if (en === 'shock' || en === 'surprised' || en === 'panic') { back += .06; lift += .04; pitch -= .1; }
  else if (en === 'happy' || en === 'laugh') lift += .02 * Math.abs(Math.sin(TAU * t / per(.5))); else if (en === 'sad') pitch += .14; else if (en === 'smug') roll += .07;
  if (typeof s3FaceBot === 'function') { ({ talking, wE } = s3FaceBot(Wd, c, t, talking)); yaw = s3FaceBotYaw(Wd, c, t, yaw); }   // [F-FACE hook] 46g: viseme screen mouth, screen to the lens while speaking
  R.root.rotation.y = yaw; R.faceYaw = yaw;
  R.body.position.set(0, bob + lift, back); R.shell.rotation.set(pitch, spin, roll);
  if (R.ring) { R.ring.userData.spin.rotation.y = TAU * t / per(7.5); R.ring.rotation.x = .38 + .05 * Math.sin(TAU * t / per(4.1) + ph); }
  R.ant.rotation.z = .14 * Math.sin(TAU * t / per(2.3) + ph * 5) - roll * .6; R.ant.rotation.x = -pitch * .5 + .08 * Math.sin(TAU * t / per(1.7) + ph);
  { const k = talking ? .75 + .5 * wE : .8 + .2 * Math.sin(TAU * t / per(1.6)); R.tipM.color.set(R.pal.tip).multiplyScalar(k); }
  R.glow.scale.set(.14 * (1 + .12 * Math.sin(TAU * t / per(.9))), .05, .14 * (1 + .12 * Math.sin(TAU * t / per(.9)))); R.glowM.opacity = .7 + .2 * Math.sin(TAU * t / per(.9) + 1);
  const bp = per(3.7 + ph), bu = frac(t / bp + ph * 3), blink = bu * bp < .13 && !icon ? 1 : 0;
  s3DuoScreen(R, { e: en, talk: lvl, blink, icon, fr: Math.floor(t / per(.28)) % 3 });
}
// faceted hands: shape per active gesture (deterministic: every frame starts from the relaxed hand)
function s3DuoHandPose(Wd, c, t) {
  const R = c.rig, pst = s3PostAt(c, t), desk = pst && pst.kind === 'sit' && pst.seat && pst.seat.desk;
  s3DuoFingers(R, 0, desk ? 'rest' : 'relax', 1, 0); s3DuoFingers(R, 1, desk ? 'rest' : 'relax', 1, 0);
  for (const l of c.layers) {
    if (t < l.t0 - .3 || t > l.t1 + .4) continue; const e = S3_ENV(t, l.t0, l.t1, .22, .3); if (e <= 0) continue; const u = t - l.t0;
    switch (l.kind) {
      case 'talk': s3DuoFingers(R, 0, 'open', e * .45, .25); s3DuoFingers(R, 1, 'open', e * .45, .25); break;
      case 'palms': case 'shrug': s3DuoFingers(R, 0, 'open', e, 1); s3DuoFingers(R, 1, 'open', e, 1); break;
      case 'point': case 'point_at_camera': s3DuoFingers(R, 1, 'point', e, 0); break;
      case 'count_fingers': { const n = clamp(Math.round(+l.item || 3), 1, 5), D = l.t1 - l.t0, k = clamp(1 + Math.floor(u / Math.max(.35, (D - .4) / n)), 1, n); s3DuoFingers(R, 1, 'c' + k, e, .1); s3DuoFingers(R, 0, 'point', e * .8, 0); break; }
      case 'facepalm': case 'wave': s3DuoFingers(R, 1, 'open', e, 0); break;
      case 'think': s3DuoFingers(R, 1, 'fist', e * .7, 0); break;
      case 'clap': case 'cheer': s3DuoFingers(R, 0, 'open', e, 0); s3DuoFingers(R, 1, 'open', e, 0); break;
    }
  }
  s3DuoFingersApply(R);
}
// a pair's 180° line, the side picked once so both faces read (the human's shot and the reverse)
function s3DuoLine(Wd, a, b) {
  const [A, B] = [a, b].sort((x, y) => (x.name < y.name ? -1 : 1)), key = A.name + '|' + B.name;
  Wd.lines = Wd.lines || {};
  if (Wd.lines[key] == null) {
    const t0 = Wd.chain.scenes[0].a + .3, qa = s3PosAt(A, t0), qb = s3PosAt(B, t0), dAB = Math.atan2(qb.x - qa.x, qb.z - qa.z);
    const fy = c => c.kind === 'sidekick' ? s3DuoBotYaw(Wd, c, t0) : s3PosAt(c, t0).yaw;
    const cost = sd => Math.abs(wrapA(dAB + sd * 75 * D2R - fy(A))) + Math.abs(wrapA(dAB + Math.PI - sd * 75 * D2R - fy(B)));
    Wd.lines[key] = cost(1) <= cost(-1) ? 1 : -1;
  }
  return { A, B, s: Wd.lines[key], deg: 75 };
}
// shot / reverse-shot on the speaker, reaction cutaways on the listener, slow push-ins; the chain opens on a two-shot
function s3DuoPlan(Wd, s, prevShots) {
  const Ls = s3DuoLines(Wd, s); if (!Ls) return null;
  const out = [], end = s.b + T, si = Wd.chain.scenes.indexOf(s);
  const mk = (t0, t1, type, cs, move, o = {}) => ({ t0, t1, type, move, subs: cs.map(c => ({ c })), explicitSubj: true, side: out.length % 2 ? 1 : -1, ang: null, low: false, high: false, zoom: o.zoom || 1, fov: null,
    glide: false, height: null, lookAt: null, author: false, mont: false, hold: false, text: o.text || '', react: o.react || null, crossers: null, line: o.line || null, duo: true });
  // two-shot: the lens on the side both faces point to (mean of the two facings)
  const fyOf = (c, t) => c.kind === 'sidekick' ? s3DuoBotYaw(Wd, c, t) : s3PosAt(c, t).yaw;
  // singles: the lens sits in front of the subject's face/screen, turned a little toward the partner (a reverse shot from the
  // listener's side), so a speaking robot is never side-on; people get a larger head (medium-close, eyes in the upper third)
  let want = '';
  const single = sh => { const x = sh.subs[0].c, o = (sh.react || (Ls.find(L => L.c === x) || {}).to), tm = (sh.t0 + sh.t1) / 2, f = fyOf(x, tm);
    let az = f; if (o && o !== x) { const q = s3PosAt(x, tm), r = s3PosAt(o, tm), d = wrapA(Math.atan2(r.x - q.x, r.z - q.z) - f); az = f + Math.sign(d) * Math.min(Math.abs(d), 20 * D2R); }
    sh.photoAz = az; sh.line = null; if (x.kind === 'person') { if (sh.type === 'medium' && !want) sh.type = 'close'; sh.zoom = (sh.zoom || 1) * 1.3; } return sh; };
  const twoShot = sh => { const [x, y] = sh.subs.map(o => o.c), tm = sh.t0 + .3, fa = fyOf(x, tm), fb = fyOf(y, tm); sh.photoAz = Math.atan2(Math.sin(fa) + Math.sin(fb), Math.cos(fa) + Math.cos(fb)); return sh; };
  Ls.forEach((L, i) => {
    const a = i === 0 ? s.a : Math.max(out.length ? out[out.length - 1].t0 + .6 : s.a, L.t0 - .1), b = i + 1 < Ls.length ? Math.max(a + .6, Ls[i + 1].t0 - .1) : end;
    if (out.length) out[out.length - 1].t1 = a;
    const c = L.c, p = L.to && !L.to.extra ? L.to : null, ln = L.ln, line = p ? s3DuoLine(Wd, c, p) : null, n = Wd._duoN = (Wd._duoN || 0) + 1;
    const say = String(ln.say || '').trim(), words = say.split(/\s+/).length, punch = /!\s*$/.test(say) || words <= 5;
    let t = a;
    if (si === 0 && i === 0 && p && b - a > 2.2) { const t2 = a + Math.min(1.8, (b - a) * .4); out.push(twoShot(mk(t, t2, 'medium', [c, p], 'drift', { zoom: 1.45, text: say }))); t = t2; }
    want = ln.shot != null ? s3n(ln.shot) : '';
    let type = /two|both|pair|wide/.test(want) ? 'two' : s3ShotType(want) || (punch ? 'close' : n % 2 ? 'medium' : 'close');
    if (type === 'two' && !p) type = 'medium';
    const speak = (t0, t1, ty, mv) => out.push(ty === 'two' ? twoShot(mk(t0, t1, 'medium', [c, p], mv, { zoom: 1.45, text: say })) : single(mk(t0, t1, ty, [c], mv, { line, text: say })));
    const bv = Math.min(b, s.b), len = bv - t, react = p && ln.cutaway !== false && (ln.react || len > 3.6) && len > 2.3;
    const mv0 = n % 3 === 2 ? 'drift' : 'push';
    if (!react) { speak(t, b, type, mv0); return; }
    const cut = s3dCutAt(t + len * .56, t + 1.1, bv - 1.0) ?? t + len * .56, rEnd = Math.min(bv, cut + 1.3);
    speak(t, cut, type, mv0);
    out.push(single(mk(cut, bv - rEnd < .9 ? b : rEnd, 'close', [p], 'push', { line, react: c, text: say })));
    if (bv - rEnd >= .9) speak(rEnd, b, type === 'close' ? 'medium' : 'close', 'push');
  });
  return out.length ? out : null;
}
function s3DuoStickerEl(ov, x) {
  const el = h('div', 's3-duo-stk', ov, ''); el.textContent = x.text;   // spec text only ever reaches the page as text
  const [bg, fg] = S3_DUO_TONES[x.tone] || S3_DUO_TONES.fact, u = UNIT, px = v => (v * u).toFixed(1) + 'px';
  el.style.cssText = `position:absolute;left:0;top:0;opacity:0;white-space:nowrap;background:${bg};color:${fg};font:900 ${px(x.text.length > 13 ? Math.max(50, 78 * 13 / x.text.length) : 78)}/1 var(--font-ui,'Avenir Next','Helvetica Neue',sans-serif);letter-spacing:.02em;text-transform:uppercase;` +
    `padding:${px(18)} ${px(34)} ${px(20)};border:${px(7)} solid #1b1820;border-radius:${px(26)};box-shadow:0 ${px(10)} 0 #1b1820;transform-origin:50% 60%;will-change:transform`;
  return { x, el, rot: (s3hash(x.text + x.t0) % 2 ? 1 : -1) * (5 + s3hash(x.text) % 4) };
}
// sticker position: top band by default, moved off any face; solved once per (sticker, shot) from that shot's lens
function s3DuoStickerAt(Wd, x, el, rot, t, pin, vis, camAt, aspect, memo) {
  const cp = camAt(t), sh = cp && cp.sh, key = x.t0.toFixed(3) + '|' + (sh ? sh.t0.toFixed(3) : '');
  const w = el.offsetWidth, hh = el.offsetHeight;
  let pos = memo.get(key);
  if (!pos) {
    const tr = Math.max(x.t0, sh ? sh.t0 : x.t0) + .05, cr = camAt(tr), T3 = Wd.T3, cam = new T3.PerspectiveCamera(cr.fov, aspect, .1, 400);
    cam.position.copy(cr.pos); cam.up.set(0, 1, 0); cam.lookAt(cr.tgt); cam.updateProjectionMatrix(); cam.updateMatrixWorld();
    const heads = [], v = new T3.Vector3(), th = Math.tan(cr.fov * D2R / 2);
    Wd.chars.forEach(c => { if (c.extra || s3dGone(c, tr)) return; const sp = s3dSubjPt(c, tr); v.set(sp.head[0], Wd.groundY(sp.head[0], sp.head[2]) + sp.head[1], sp.head[2]); const d = v.distanceTo(cr.pos); v.project(cam); if (v.z > 1) return; heads.push({ x: (v.x + 1) / 2 * W, y: (1 - v.y) / 2 * H, r: (sp.hh * .8) / (d * th) * H / 2 }); });
    const top = (VERT ? 170 : 70) * UNIT + hh / 2, mg = 50 * UNIT + w * .55, cl = X => clamp(X, mg, W - mg);
    const cands = [[W / 2, top], [W * .3, top], [W * .7, top], [W / 2, top + hh * 1.5], [W * .3, top + hh * 1.5], [W * .7, top + hh * 1.5], [W * .3, H * .5], [W * .7, H * .5]];
    let best = null, bs = 1e9;
    cands.forEach(([cx, cy], i) => { const X = cl(cx); let o = 0; heads.forEach(hd => { const dx = Math.max(Math.abs(hd.x - X) - w * .55, 0), dy = Math.max(Math.abs(hd.y - cy) - hh * .6, 0), dd = Math.hypot(dx, dy); if (dd < hd.r * 1.15) o += hd.r * 1.15 - dd; }); const sc = o * 10 + i * 4; if (sc < bs) { bs = sc; best = [X, cy]; } });
    memo.set(key, pos = best);
  }
  const u = Math.max(0, t - x.t0), wig = 7 * Math.exp(-5 * u) * Math.sin(16 * u);
  setOp(el, vis);
  setTf(el, `translate(${(pos[0] - w / 2).toFixed(1)}px, ${(pos[1] - hh / 2).toFixed(1)}px) rotate(${(rot + wig).toFixed(2)}deg) scale(${lerp(.15, 1, E.outBack(pin)).toFixed(3)})`);
}
window.__s3 = S3;
// read-only debug handles for tests and QA tools (no state changes)
window.__s3d = { subjPt: (c, t) => s3dSubjPt(c, t), posAt: (c, t) => s3PosAt(c, t), postAt: (c, t) => s3PostAt(c, t) };


// ---------- B-BAG: hand-overs, the DJ beat clock, paper bags (upright, open state) and soft round puffs ----------
// beat clock: a pure function of time (loop-safe); "hush" windows (still verb) stop the music-driven motion
function s3dBeat(Wd, t) {
  const bp = 60 / clamp(s3num(Wd.bpm, 120), 60, 180), P = Wd.per ? Wd.per(bp) : bp, x = t / P, n = Math.floor(x);
  let on = 1; for (const w of (Wd.hush || [])) if (t >= w.a && t < w.b) { on = 0; break; }
  return { u: x - n, n, on, P };
}
function s3dStillW(c, t) { let w = 0; for (const s of (c.stills || [])) w = Math.max(w, sst((t - s.a) / .12) * (1 - sst((t - s.b) / .3))); return w; }
// give: walk over if far, face each other, the item travels from the giver's hand to the taker's at the midpoint
function s3dGive(Wd, c, a, t0, tg, dur) {
  const item = s3PropKind(a.item || (c.props.length ? c.props[c.props.length - 1].item : null) || 'bag') || 'bag', slot = S3_TWO_HANDED.has(item) ? 'both' : 'R';
  const h = s3Held(c, t0); if (h[slot] !== item) c.props.push({ t: t0 - .01, slot, item });
  if (!tg || !tg.c) { s3Face(c, t0, tg); c.layers.push({ t0, t1: t0 + dur, kind: 'give', tg }); return t0 + dur; }
  let t = t0; const q = s3PosAt(c, t), p = s3PosAt(tg.c, t);
  if (Math.hypot(p.x - q.x, p.z - q.z) > 1.35) t = s3Move(Wd, c, {}, t, 'walk', { p: [p.x, p.z], c: tg.c });
  const q2 = s3PosAt(c, t), p2 = s3PosAt(tg.c, t);
  c.yawK.push({ t, yaw: Math.atan2(p2.x - q2.x, p2.z - q2.z), d: .3 }); tg.c.yawK.push({ t, yaw: Math.atan2(q2.x - p2.x, q2.z - p2.z), d: .3 });
  const mid = t + Math.min(dur * .55, 1.2);
  c.layers.push({ t0: t, t1: mid + .35, kind: 'give', tg }); tg.c.layers.push({ t0: t + .25, t1: mid + .5, kind: 'take', tg: { c, p: [q2.x, q2.z] }, partner: true });
  c.props.push({ t: mid, slot, item: null }); tg.c.props.push({ t: mid, slot, item });
  s3dEvent(Wd, c, 'handshake', t);
  return t + dur;
}
// a held paper bag hangs upright from the grip whatever the arm does; its top unrolls while "open_bag" runs
const S3D_BAGV = {};
function s3dBagPose(Wd, c, g, t) {
  const T3 = Wd.T3, V = S3D_BAGV.q || (S3D_BAGV.q = { a: new T3.Quaternion(), b: new T3.Quaternion(), e: new T3.Euler() });
  const par = g.parent; if (!par) return;
  par.updateWorldMatrix(true, false); par.getWorldQuaternion(V.a);
  const ry = c.rig.root.rotation.y + .25; V.e.set(0, ry, 0); V.b.setFromEuler(V.e);
  g.quaternion.copy(V.a.invert()).multiply(V.b); g.position.set(0, -.02, .02);
  const bd = g.userData.bag; if (!bd) return;
  let open = false; for (const w of (c.bagOpen || [])) if (t >= w.a && t < w.b) { open = true; break; }
  bd.shut.visible = !open; bd.op.visible = open;
}
// soft round puffs (sprites with a radial falloff): bursts from open bags, and small periodic ones from extras holding a bag
function s3dPuffTex(T3) {
  if (S3.puffTex) return S3.puffTex;
  const cv = document.createElement('canvas'); cv.width = cv.height = 64; const g = cv.getContext('2d');
  const gr = g.createRadialGradient(32, 32, 2, 32, 32, 31); gr.addColorStop(0, 'rgba(255,255,255,1)'); gr.addColorStop(.45, 'rgba(255,255,255,.75)'); gr.addColorStop(.8, 'rgba(255,255,255,.18)'); gr.addColorStop(1, 'rgba(255,255,255,0)');
  g.fillStyle = gr; g.fillRect(0, 0, 64, 64);
  const tx = new T3.CanvasTexture(cv); if (T3.SRGBColorSpace) tx.colorSpace = T3.SRGBColorSpace; S3.puffTex = tx; return tx;
}
// a camera-facing soft quad (the vendored three has no Sprite): the world matrix is rebuilt facing the lens just before drawing
function s3dSoftQuad(T3, tex, op) {
  const geo = S3.puffGeo || (S3.puffGeo = new T3.PlaneGeometry(1, 1));
  const m = new T3.Mesh(geo, new T3.MeshBasicMaterial({ map: tex, transparent: true, depthWrite: false, opacity: op, color: new T3.Color('#ffffff'), fog: false }));
  m.castShadow = false; m.receiveShadow = false; m.userData.live = 1; m.userData.soft = 1;
  m.onBeforeRender = (r, sc, cam) => { m.matrixWorld.compose(m.position, cam.quaternion, m.scale); if (m.userData.nearFade) { const d = m.position.distanceTo(cam.position); m.material.opacity = (m.userData.op || 0) * clamp((d - m.scale.x * .6 - .25) / .9, 0, 1); } };
  return m;
}
function s3dPuffInstall(Wd) {
  const T3 = Wd.T3, holders = Wd.chars.filter(c => c.kind === 'person' && c.puffs && c.puffs.length); if (!holders.length) return;
  const tex = s3dPuffTex(T3), v = new T3.Vector3(), N = 12, LIFE = 1.5;
  holders.forEach(c => {
    c.puffs.sort((a, b) => a.t0 - b.t0);
    const sp = []; for (let i = 0; i < N; i++) { const m = s3dSoftQuad(T3, tex, 0); m.visible = false; m.renderOrder = 5; Wd.scene.add(m); sp.push(m); }
    Wd.anims.push(t => {
      const g = c.rig.held && c.rig.held.R && c.rig.held.R.key === 'R:bag' ? c.rig.held.R.g : null;
      let t0 = null, n = 0, big = 0, head = 0, life = null;
      for (const b of c.puffs) if (t >= b.t0 && t < b.t0 + (b.life || LIFE * (1 + (b.big || 0) * .5)) + (b.head ? .01 : .1) * b.n) { t0 = b.t0; n = b.n; big = b.big || 0; head = b.head || 0; life = b.life || null; }
      if (t0 == null || !c.rig.root.visible || (!head && !(g && g.visible))) { sp.forEach(m => { m.visible = false; }); return; }
      const yaw = c.rig.root.rotation.y, fx = Math.sin(yaw), fz = Math.cos(yaw), sc = (c.extra ? .8 : 1) * (1 + big * .5), LF = life || LIFE * (1 + big * .5);
      if (head) { c.rig.head.getWorldPosition(v); v.x += fx * .35; v.z += fz * .35; v.y -= .05; } else g.getWorldPosition(v);
      sp.forEach((m, i) => {
        const te = t0 + i * (head ? .01 : .1), u = t - te; if (i >= n || u < 0 || u > LF) { m.visible = false; return; }
        const hsh = s3hash(c.name + ':' + i + ':' + t0.toFixed(2)), jx = ((hsh % 101) / 100 - .5), jz = (((hsh >> 7) % 101) / 100 - .5), k = u / LF;
        m.visible = true;
        if (head) {   // a sneeze: a short burst in front of the face (whole burst <= 0.4 s), soft and see-through; fades as it nears the lens
          const out = (.25 + .55 * E.outCubic(Math.min(1, k * 1.8))) * (.7 + .4 * ((hsh >> 9) % 10) / 10), sp2 = jx * .9, ek = E.outCubic(Math.min(1, k * 2));
          m.position.set(v.x + fx * out - fz * sp2 * ek, v.y + (((hsh >> 3) % 100) / 100 - .4) * .35 * ek + .1 * k, v.z + fz * out + fx * sp2 * ek);
          const s2 = (.14 + .42 * E.outCubic(Math.min(1, k * 2))) * (.8 + .4 * ((hsh >> 5) % 10) / 10); m.scale.set(s2, s2, s2);
          m.userData.op = .5 * sst(u / .04) * Math.pow(1 - k, 1.2); m.material.opacity = m.userData.op; m.userData.nearFade = 1; return; }   // (the lens fade runs at draw time; a culled quad keeps this value, so a seek is order-free)
        m.position.set(v.x + fx * (.05 + .16 * k) + jx * .22 * k - fz * jx * .05, v.y + .02 + .34 * E.outCubic(k) * sc, v.z + fz * (.05 + .16 * k) + jz * .22 * k + fx * jx * .05);
        const s2 = (.07 + .26 * E.outCubic(Math.min(1, k * 1.6))) * sc * (.85 + .3 * ((hsh >> 3) % 10) / 10); m.scale.set(s2, s2, s2);
        m.userData.nearFade = 0; m.material.opacity = .82 * sst(u / .07) * Math.pow(1 - k, 1.4);
      });
    });
  });
}
// powder nose: cast "powder": true | {"from": seconds into the world} ; every extra carrying a bag by the crowd rule
function s3dPowder(c, t) { const p = c.powder; if (!p) return false; if (p === true) return true; return t >= (p.from ?? -1e9) && t < (p.to ?? 1e9); }
// one sniff: a quick head tilt to the bag (or a knuckle swipe when the hands are busy), a small puff, wide eyes, a tiny shiver
function s3dSniff(c, t0, big, withBag) {
  if (withBag && s3Held(c, t0).R !== 'bag') { c.props.push({ t: t0 - .05, slot: 'R', item: 'bag', tmp: t0 + 1.0 }); c.props.sort((a, b) => a.t - b.t); }
  const h = s3Held(c, t0), bag = h.R === 'bag';
  c.layers.push({ t0, t1: t0 + .9, kind: 'sniff', bag });
  if (bag) (c.puffs = c.puffs || []).push({ t0: t0 + .28, n: big ? 5 : 3, big: big ? .3 : 0 });
  c.expr.push({ t: t0 + .4, name: 'wired', d: .8 });
}
// background sniffing: bag carriers sniff on their own rhythm (on the beat at a party); cast with "fidget": [sniff, check_watch, sip]
// cycle through them; never over a scripted gesture or a still window
function s3dSniffPlan(Wd) {
  const sc = Wd.chain.scenes, A = sc[0].a, B = sc[sc.length - 1].b;
  Wd.chars.forEach(c => {
    if (c.kind !== 'person') return;
    const d = c.def || {};
    if (d.powder != null && d.powder !== false) c.powder = d.powder === true || typeof d.powder !== 'object' ? true : { from: A + s3num(d.powder.from, -1e9) };
    if (c.extra && c.rule && Wd.rule && Wd.rule.carry === 'bag') c.powder = true;
    const fid = asArr(d.fidget ?? (d.sniffs ? 'sniff' : null)).map(x => s3Verb(x) || s3n(x)).filter(Boolean);
    const auto = c.extra && c.powder && c.props.some(p => p.item === 'bag');
    if (!fid.length && !auto) return;
    let P = auto ? 4.6 + (s3hash('sn' + c.name) % 30) / 10 : clamp(s3num(d.every, 3.2), 1.5, 12);
    if (Wd.bpm) { const bp = 60 / Wd.bpm; P = Math.max(4, Math.round(P / bp)) * bp; }
    const off = (s3hash('so' + c.name) % 1000) / 1000 * P, busy = (t0, t1) => c.expr.some(e => e.d < 1e5 && e.name !== 'wired' && e.t < t1 + .2 && e.t + e.d > t0 - .2) || c.layers.some(l => !l.biz && (l.kind !== 'talk' || !c.extra) && l.kind !== 'dance' && l.kind !== 'dj' && l.t1 > t0 - .3 && l.t0 < t1 + .3) || (c.stills || []).some(w => w.b > t0 && w.a < t1);
    let k = 0;
    for (let t = A + off + .4; t < B - .9; t += P, k++) {
      if (busy(t, t + 1)) continue;
      const v = auto ? 'sniff' : fid[k % fid.length];
      if (v === 'sniff') s3dSniff(c, t, 0, !!d.sniff_bag);
      else if (v === 'check_watch') c.layers.push({ t0: t, t1: t + 1.2, kind: 'check_watch' });
      else if (v === 'sip') { if (!s3Held(c, t).R) c.props.push({ t, slot: 'R', item: 'coffee', tmp: t + 1.3 }); c.layers.push({ t0: t, t1: t + 1.3, kind: 'sip' }); }
      else c.layers.push({ t0: t, t1: t + 1.2, kind: v });
    }
    c.layers.sort((a, b) => (b.biz ? 1 : 0) - (a.biz ? 1 : 0) || a.t0 - b.t0); c.expr.sort((a, b) => a.t - b.t); c.props.sort((a, b) => a.t - b.t);
  });
}
