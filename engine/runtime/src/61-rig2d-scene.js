// ---------- rig2d (2/2): sets, props, director verbs → tracks, camera, bubbles/stickers, the `rig2d` visual ----------
// Pure function of scene-local time. The scene is always moving (breathing, blinks, boil), so it is never static.
const R2_FONT = "'Chalkboard SE', 'Comic Sans MS', 'Avenir Next', sans-serif";
const R2_LOUD = "'Marker Felt', 'Chalkboard SE', 'Avenir Next', sans-serif";
const R2_PAL = ['#e4572e', '#2e86ab', '#f3a712', '#5c9e4f', '#a23b72', '#3d5a80', '#ef8354', '#7d5ba6'];
const R2_SKIN = ['#f2c9a0', '#d9a066', '#a86b3c', '#7a4a2a', '#f5d6bd'];

// ---------- sets: flat shapes, wobbly ink, parallax layers ----------
const R2_SETS = {
  void: { bg: '#f7f3ea', floor: null, seam: 0, pieces: [] },
  room: { bg: '#efe2cc', floor: '#c49c76', seam: 70, pieces: [{ kind: 'window', x: -200 }, { kind: 'frame', x: 170 }, { kind: 'couch', x: 230 }, { kind: 'lamp', x: -360 }, { kind: 'rug', x: 0 }] },
  bedroom: { bg: '#d8d2ea', floor: '#b5947a', seam: 70, night: true, pieces: [{ kind: 'window', x: 210, night: true }, { kind: 'poster', x: -60 }, { kind: 'bed', x: -250 }, { kind: 'nightstand', x: -60 }] },
  classroom: { bg: '#e4e8d4', floor: '#b39b7d', seam: 70, pieces: [{ kind: 'chalkboard', x: 0 }, { kind: 'clock', x: 300 }, { kind: 'desk', x: -250 }, { kind: 'chair', x: -250 }, { kind: 'desk', x: 280, fg: true }] },
  office: { bg: '#e0e5e8', floor: '#98a2ab', seam: 70, pieces: [{ kind: 'blinds', x: -210 }, { kind: 'plant', x: 330 }, { kind: 'desk', x: 200 }, { kind: 'monitor', x: 200 }, { kind: 'chair', x: 150 }, { kind: 'cooler', x: -380 }] },
  street: { sky: '#bfdcef', bg: '#bfdcef', floor: '#cbc6bd', seam: 30, outdoor: true, pieces: [{ kind: 'buildings' }, { kind: 'lamppost', x: 260 }, { kind: 'hydrant', x: -300 }, { kind: 'bench', x: -150 }] },
  park: { sky: '#cfe8f3', bg: '#cfe8f3', floor: '#8fc06b', seam: 30, outdoor: true, pieces: [{ kind: 'sun', x: 260 }, { kind: 'hills' }, { kind: 'tree', x: -330 }, { kind: 'tree', x: 380, s: .8 }, { kind: 'bench', x: 120 }] },
  kitchen: { bg: '#f1e6d3', floor: '#d8d0c4', seam: 70, checker: true, pieces: [{ kind: 'cabinets', x: -120 }, { kind: 'counter', x: -120 }, { kind: 'fridge', x: 280 }] },
  stage: { bg: '#2b2440', floor: '#7a4b35', seam: 40, pieces: [{ kind: 'curtains' }, { kind: 'spot' }] },
};
const R2_SEATS = { chair: 58, bench: 52, couch: 56, bed: 70, stool: 66, desk: 0 };

function r2drawSet(g, D, cam, t) {
  const st = D.set, ink = D.ink;
  const toScreen = (k) => r2camTf(g, cam, k);
  // background colour (fills the whole frame)
  g.setTransform(1, 0, 0, 1, 0, 0); g.fillStyle = st.bg; g.fillRect(0, 0, W, H);
  if (st.night && st.outdoor) { g.fillStyle = '#28324f'; g.fillRect(0, 0, W, H); }
  // far layer (parallax .35): sky bits, hills, buildings, sun
  toScreen(.4);
  st.pieces.filter(p => R2_FAR[p.kind]).forEach(p => R2_FAR[p.kind](g, p, D, t));
  // wall layer (.85)
  toScreen(.85);
  st.pieces.filter(p => R2_WALL[p.kind]).forEach(p => R2_WALL[p.kind](g, p, D, t));
  // floor + seam (1.0)
  toScreen(1);
  if (st.floor) {
    g.fillStyle = st.floor; g.fillRect(-6000, -3000, 12000, 3000 + st.seam);
    if (st.checker) { g.fillStyle = 'rgba(0,0,0,.06)'; for (let x = -3000; x < 3000; x += 80) for (let y = -1200; y < st.seam; y += 80) if (((x + y) / 80 & 1) === 0) g.fillRect(x, y, 80, Math.min(80, st.seam - y)); }
    g.strokeStyle = ink; g.lineWidth = 3.5; r2wobblePath(g, [[-3000, st.seam], [3000, st.seam]], 77, 1.2, false); g.stroke();
    if (!st.outdoor) { g.fillStyle = shade(st.bg, -.18); g.fillRect(-6000, st.seam, 12000, 14); }
  } else { g.strokeStyle = ink; g.lineWidth = 4; r2wobblePath(g, [[-3000, 0], [3000, 0]], 78, 1.6, false); g.stroke(); }
  st.pieces.filter(p => R2_GROUND[p.kind] && !p.fg).forEach(p => R2_GROUND[p.kind](g, p, D, t));
}
function r2drawFg(g, D, cam, t) {
  r2camTf(g, D.camNow, 1.12);
  D.set.pieces.filter(p => R2_GROUND[p.kind] && p.fg).forEach(p => R2_GROUND[p.kind](g, p, D, t));
}
const r2ink = (g, D, w = 4) => { g.strokeStyle = D.ink; g.lineWidth = w; g.lineJoin = 'round'; g.lineCap = 'round'; };
function r2box(g, D, x, y, w, h, fill, seed, wob = 1.4) { g.fillStyle = fill; r2wobblePath(g, [[x, y], [x + w, y], [x + w, y + h], [x, y + h]], seed, wob, true); g.fill(); r2ink(g, D); g.stroke(); }
const R2_FAR = {
  sun(g, p, D) { if (D.set.night) { r2circle(g, p.x || 260, 980, 46, '#f4f1de'); return; } r2circle(g, p.x || 260, 1000, 62, '#ffd166', D.ink, 4); },
  hills(g, p, D) { g.fillStyle = '#b5d99c'; g.beginPath(); g.moveTo(-3000, 0); for (let x = -3000; x <= 3000; x += 100) g.lineTo(x, 180 + 70 * Math.sin(x / 260) + 40 * Math.sin(x / 97)); g.lineTo(3000, 0); g.fill(); r2ink(g, D, 3); g.beginPath(); for (let x = -3000; x <= 3000; x += 100) { const y = 180 + 70 * Math.sin(x / 260) + 40 * Math.sin(x / 97); x === -3000 ? g.moveTo(x, y) : g.lineTo(x, y); } g.stroke(); },
  buildings(g, p, D) {
    const r = rng(D.seed + 5), cols = ['#e7b38d', '#9fb8c9', '#d9c27a', '#c98f8f', '#a6b98c', '#b3a4c9'];
    for (let x = -2400; x < 2400;) {
      const w = 160 + r() * 140, hh = 300 + r() * 420, c = cols[Math.floor(r() * cols.length)];
      r2box(g, D, x, 0, w, hh, D.set.night ? shade(c, -.55) : c, Math.floor(x));
      for (let wy = 60; wy < hh - 60; wy += 90) for (let wx = x + 28; wx < x + w - 50; wx += 62) { const lit = D.set.night ? r() > .45 : false; g.fillStyle = lit ? '#ffd98a' : (D.set.night ? '#1d2338' : 'rgba(255,255,255,.55)'); g.fillRect(wx, wy, 30, 44); }
      x += w + 20 + r() * 50;
    }
  },
  curtains(g, p, D) { g.fillStyle = '#8c2f39'; for (const s of [-1, 1]) { g.beginPath(); g.moveTo(s * 3000, 2000); g.lineTo(s * 520, 2000); for (let y = 2000; y >= 0; y -= 100) g.lineTo(s * (520 + 40 * Math.sin(y / 60)), y); g.lineTo(s * 3000, 0); g.fill(); } },
};
const R2_WALL = {
  window(g, p, D) { const x = p.x ?? 0, n = p.night || D.set.night; r2box(g, D, x - 110, 260, 220, 250, n ? '#25305a' : '#bfe3f5', 11 + x); if (n) { r2circle(g, x + 50, 440, 22, '#f4f1de'); g.fillStyle = '#fff'; [[-60, 470], [-20, 350], [70, 320]].forEach(([a, b]) => g.fillRect(x + a, b, 4, 4)); } else { g.fillStyle = '#fff'; g.beginPath(); g.ellipse(x - 40, 420, 40, 14, 0, 0, 6.3); g.ellipse(x - 10, 430, 30, 16, 0, 0, 6.3); g.fill(); } r2ink(g, D, 6); g.beginPath(); g.moveTo(x, 260); g.lineTo(x, 510); g.moveTo(x - 110, 385); g.lineTo(x + 110, 385); g.stroke(); g.fillStyle = shade(D.set.bg, -.25); g.fillRect(x - 128, 250, 256, 12); },
  frame(g, p, D) { const x = p.x ?? 0; r2box(g, D, x - 60, 330, 120, 90, '#fff8ea', 21 + x); g.fillStyle = '#7fb069'; g.beginPath(); g.moveTo(x - 45, 345); g.lineTo(x - 5, 395); g.lineTo(x + 20, 365); g.lineTo(x + 45, 345); g.closePath(); g.fill(); r2circle(g, x + 25, 395, 9, '#f6bd60'); },
  poster(g, p, D) { const x = p.x ?? 0; r2box(g, D, x - 70, 300, 140, 190, p.color || '#f28482', 31 + x); g.fillStyle = '#fff'; r2circle(g, x, 420, 34, '#fff'); g.fillStyle = D.ink; g.font = "700 26px " + R2_LOUD; g.save(); g.scale(1, -1); g.textAlign = 'center'; g.fillText(String(p.text || 'ROCK'), x, -330); g.restore(); },
  chalkboard(g, p, D) { const x = p.x ?? 0; r2box(g, D, x - 260, 220, 520, 290, '#2f4f43', 41 + x); g.fillStyle = '#a9865b'; g.fillRect(x - 270, 205, 540, 16); g.strokeStyle = 'rgba(240,240,230,.85)'; g.lineWidth = 4; g.save(); g.scale(1, -1); g.font = "500 40px " + R2_FONT; g.fillStyle = 'rgba(240,240,230,.9)'; g.textAlign = 'center'; g.fillText(String(p.text || 'x² + y² = ?'), x, -400); g.restore(); g.beginPath(); g.moveTo(x - 180, 290); g.bezierCurveTo(x - 100, 340, x - 40, 250, x + 60, 300); g.stroke(); },
  clock(g, p, D, t) { const x = p.x ?? 0; r2circle(g, x, 470, 44, '#fff', D.ink, 5); r2ink(g, D, 4); g.beginPath(); g.moveTo(x, 470); g.lineTo(x, 500); g.moveTo(x, 470); const a = (p.time ?? 2) * Math.PI / 6 + t * .4; g.lineTo(x + 30 * Math.sin(a), 470 + 30 * Math.cos(a)); g.stroke(); },
  blinds(g, p, D) { const x = p.x ?? 0; r2box(g, D, x - 120, 230, 240, 270, '#d8eef7', 51 + x); g.fillStyle = 'rgba(255,255,255,.85)'; for (let y = 240; y < 500; y += 22) g.fillRect(x - 118, y, 236, 11); },
  cabinets(g, p, D) { const x = p.x ?? 0; for (let i = 0; i < 3; i++) { r2box(g, D, x - 220 + i * 150, 360, 140, 150, '#c9d6c3', 61 + i); r2circle(g, x - 220 + i * 150 + 120, 400, 5, D.ink); } },
  spot(g, p, D) { g.fillStyle = 'rgba(255,240,200,.16)'; g.beginPath(); g.moveTo(-120, 2000); g.lineTo(120, 2000); g.lineTo(380, 0); g.lineTo(-380, 0); g.fill(); },
};
const R2_GROUND = {
  rug(g, p, D) { g.fillStyle = p.color || '#c26a5a'; g.beginPath(); g.ellipse(p.x ?? 0, 20, 300, 26, 0, 0, 6.3); g.fill(); g.fillStyle = 'rgba(255,255,255,.25)'; g.beginPath(); g.ellipse(p.x ?? 0, 20, 230, 16, 0, 0, 6.3); g.fill(); },
  couch(g, p, D) { const x = p.x ?? 0, c = p.color || '#5a7fa8'; r2box(g, D, x - 150, 10, 300, 120, c, 71 + x); r2box(g, D, x - 165, 10, 40, 90, shade(c, -.12), 72 + x); r2box(g, D, x + 125, 10, 40, 90, shade(c, -.12), 73 + x); r2box(g, D, x - 125, 46, 250, 22, shade(c, .15), 74 + x); },
  lamp(g, p, D) { const x = p.x ?? 0; r2ink(g, D, 6); g.beginPath(); g.moveTo(x, 0); g.lineTo(x, 300); g.stroke(); r2box(g, D, x - 45, 300, 90, 70, '#f6d36b', 81 + x); g.fillStyle = D.ink; g.fillRect(x - 40, 0, 80, 10); },
  bed(g, p, D) { const x = p.x ?? 0; r2box(g, D, x - 170, 20, 340, 50, '#f2efe8', 91 + x); r2box(g, D, x - 185, 0, 22, 150, '#8a5a3b', 92 + x); r2box(g, D, x + 163, 0, 22, 100, '#8a5a3b', 93 + x); r2box(g, D, x - 40, 40, 200, 34, p.color || '#7a9cc6', 94 + x); r2box(g, D, x - 150, 68, 90, 30, '#fff', 95 + x); },
  nightstand(g, p, D) { const x = p.x ?? 0; r2box(g, D, x - 40, 0, 80, 90, '#a47148', 101 + x); r2ink(g, D, 4); g.beginPath(); g.moveTo(x, 90); g.lineTo(x, 130); g.stroke(); r2box(g, D, x - 28, 130, 56, 40, '#f6d36b', 102 + x); },
  desk(g, p, D) { const x = p.x ?? 0; r2box(g, D, x - 120, 104, 240, 18, p.color || '#b07d52', 111 + x); r2box(g, D, x - 110, 0, 16, 104, shade(p.color || '#b07d52', -.2), 112 + x); r2box(g, D, x + 94, 0, 16, 104, shade(p.color || '#b07d52', -.2), 113 + x); },
  chair(g, p, D) { const x = p.x ?? 0, c = p.color || '#d17b49'; r2box(g, D, x - 34, 52, 68, 12, c, 121 + x); r2ink(g, D, 6); g.beginPath(); g.moveTo(x - 28, 0); g.lineTo(x - 28, 52); g.moveTo(x + 28, 0); g.lineTo(x + 28, 52); g.moveTo(x - 32, 64); g.lineTo(x - 36, 150); g.stroke(); },
  stool(g, p, D) { const x = p.x ?? 0; r2box(g, D, x - 30, 60, 60, 12, p.color || '#d17b49', 125 + x); r2ink(g, D, 6); g.beginPath(); g.moveTo(x - 22, 0); g.lineTo(x - 18, 60); g.moveTo(x + 22, 0); g.lineTo(x + 18, 60); g.stroke(); },
  monitor(g, p, D) { const x = p.x ?? 0; r2box(g, D, x - 70, 150, 140, 90, '#2b2d33', 131 + x); g.fillStyle = '#7fb3e0'; g.fillRect(x - 60, 160, 120, 70); r2ink(g, D, 6); g.beginPath(); g.moveTo(x, 122); g.lineTo(x, 150); g.stroke(); },
  plant(g, p, D) { const x = p.x ?? 0; r2box(g, D, x - 32, 0, 64, 70, '#c96f4a', 141 + x); g.fillStyle = '#5fa35a'; [[-25, 120, -.4], [0, 140, 0], [25, 120, .4]].forEach(([a, b, r]) => { g.save(); g.translate(x + a, b); g.rotate(r); g.beginPath(); g.ellipse(0, 0, 16, 46, 0, 0, 6.3); g.fill(); r2ink(g, D, 3); g.stroke(); g.restore(); }); },
  cooler(g, p, D) { const x = p.x ?? 0; r2box(g, D, x - 40, 0, 80, 150, '#e6e6e6', 151 + x); r2box(g, D, x - 30, 150, 60, 80, '#9cd3f2', 152 + x); },
  lamppost(g, p, D) { const x = p.x ?? 0; r2ink(g, D, 9); g.beginPath(); g.moveTo(x, 0); g.lineTo(x, 520); g.quadraticCurveTo(x, 560, x - 50, 560); g.stroke(); r2box(g, D, x - 80, 520, 50, 34, D.set.night ? '#ffe08a' : '#f4f1de', 161 + x); },
  hydrant(g, p, D) { const x = p.x ?? 0; r2box(g, D, x - 22, 0, 44, 70, '#d64545', 171 + x); r2circle(g, x, 76, 20, '#d64545', D.ink, 4); r2box(g, D, x - 34, 40, 68, 14, '#b83a3a', 172 + x); },
  bench(g, p, D) { const x = p.x ?? 0; r2box(g, D, x - 110, 46, 220, 14, '#a06a42', 181 + x); r2box(g, D, x - 110, 92, 220, 14, '#a06a42', 182 + x); r2ink(g, D, 7); g.beginPath(); g.moveTo(x - 90, 0); g.lineTo(x - 90, 46); g.moveTo(x + 90, 0); g.lineTo(x + 90, 46); g.moveTo(x - 90, 60); g.lineTo(x - 90, 92); g.moveTo(x + 90, 60); g.lineTo(x + 90, 92); g.stroke(); },
  tree(g, p, D) { const x = p.x ?? 0, s = p.s || 1; r2box(g, D, x - 18 * s, 0, 36 * s, 220 * s, '#8a5a3b', 191 + x); g.fillStyle = '#5f9e4a'; [[0, 300, 110], [-70, 240, 80], [70, 250, 80]].forEach(([a, b, r]) => { g.beginPath(); g.arc(x + a * s, b * s, r * s, 0, 6.3); g.fill(); r2ink(g, D, 4); g.stroke(); }); },
  counter(g, p, D) { const x = p.x ?? 0; r2box(g, D, x - 240, 0, 480, 120, '#e9dcc6', 201 + x); r2box(g, D, x - 250, 120, 500, 18, '#8d99ae', 202 + x); r2circle(g, x + 150, 160, 22, '#c0c0c0', D.ink, 3); },
  fridge(g, p, D) { const x = p.x ?? 0; r2box(g, D, x - 70, 0, 140, 330, '#eef2f3', 211 + x); r2ink(g, D, 4); g.beginPath(); g.moveTo(x - 70, 200); g.lineTo(x + 70, 200); g.moveTo(x + 50, 230); g.lineTo(x + 50, 280); g.moveTo(x + 50, 90); g.lineTo(x + 50, 160); g.stroke(); },
  door(g, p, D) { const x = p.x ?? 0; r2box(g, D, x - 70, 0, 140, 300, p.color || '#9c6644', 221 + x); r2circle(g, x + 45, 140, 8, '#f2c14e', D.ink, 3); if (p.label) { g.save(); g.scale(1, -1); g.fillStyle = D.ink; g.font = "700 30px " + R2_LOUD; g.textAlign = 'center'; g.fillText(String(p.label).slice(0, 12), x, -330); g.restore(); } },
  sign(g, p, D) { const x = p.x ?? 0; r2ink(g, D, 6); g.beginPath(); g.moveTo(x, 0); g.lineTo(x, 200); g.stroke(); r2box(g, D, x - 90, 190, 180, 70, '#fff8e1', 231 + x); g.save(); g.scale(1, -1); g.fillStyle = D.ink; g.font = "700 30px " + R2_LOUD; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText(String(p.text || p.label || '').slice(0, 12), x, -225); g.restore(); },
  table(g, p, D) { const x = p.x ?? 0; r2box(g, D, x - 110, 100, 220, 16, p.color || '#b07d52', 241 + x); r2ink(g, D, 7); g.beginPath(); g.moveTo(x - 80, 0); g.lineTo(x - 80, 100); g.moveTo(x + 80, 0); g.lineTo(x + 80, 100); g.stroke(); },
  tv(g, p, D) { const x = p.x ?? 0; r2box(g, D, x - 100, 120, 200, 120, '#2b2d33', 251 + x); g.fillStyle = p.color || '#6fb1d8'; g.fillRect(x - 88, 132, 176, 96); r2box(g, D, x - 60, 0, 120, 120, '#a47148', 252 + x); },
};

// ---------- camera ----------
// world units → pixels: 720 units across a vertical frame, 640 units down a landscape frame
const R2_BASE = VERT ? W / 610 : H / 620;
const R2_GROUNDY = VERT ? .69 : .82;
const R2_CY0 = (R2_GROUNDY * H - H / 2) / R2_BASE;
const R2_HALFW = W / 2 / R2_BASE;
function r2camTf(g, c, k = 1) {
  const s = R2_BASE * Math.pow(c.zoom, k === 1 ? 1 : k);
  g.setTransform(1, 0, 0, 1, 0, 0);
  g.translate(W / 2 + c.sx, H / 2 + c.sy); g.rotate(c.rot * R2D); g.scale(s, -s);
  g.translate(-c.x * k, -c.y);
}
function r2w2s(c, x, y) {
  const s = R2_BASE * c.zoom, dx = (x - c.x) * s, dy = -(y - c.y) * s, a = c.rot * R2D;
  return [W / 2 + c.sx + dx * Math.cos(a) - dy * Math.sin(a), H / 2 + c.sy + dx * Math.sin(a) + dy * Math.cos(a)];
}

// ---------- verbs ----------
const R2_SYN = {
  thumbs: 'thumbs_up', thumbsup: 'thumbs_up', approve: 'thumbs_up', applaud: 'clap', clapping: 'clap',
  walk: 'walk_to', move: 'walk_to', move_to: 'walk_to', go: 'walk_to', go_to: 'walk_to', approach: 'walk_to', step: 'walk_to',
  run: 'run_to', dash: 'run_to', rush: 'run_to', chase: 'run_to', sneak: 'sneak_to', tiptoe: 'sneak_to',
  arrive: 'enter', come_in: 'enter', leave: 'exit', go_out: 'exit', walk_off: 'exit', storm_off: 'exit',
  face: 'turn', turn_to: 'turn', turn_around: 'turn', look: 'look_at', glance: 'look_at', stare: 'look_at', watch: 'look_at',
  speak: 'say', talk: 'say', line: 'say', tell: 'say', ask: 'say', reply: 'say', yell: 'say', shout: 'say', scream: 'say', whisper: 'say', mutter: 'say',
  expression: 'emote', face_expression: 'emote', feel: 'emote', mood: 'emote', smile: 'emote', frown: 'emote',
  laugh: 'react', gasp: 'react', panic: 'react', freak_out: 'react', reaction: 'react', surprise: 'react', blush: 'react', sigh: 'react',
  punch: 'hit', kick: 'hit', slap: 'hit', bonk: 'hit', smack: 'hit', attack: 'hit', strike: 'hit', poke: 'hit', headbutt: 'hit',
  trip: 'fall', slip: 'fall', faint: 'fall', collapse: 'fall', fall_down: 'fall', fall_over: 'fall', knocked_out: 'fall',
  grab: 'pick_up', take: 'pick_up', pickup: 'pick_up', lift: 'pick_up', toss: 'throw', yeet: 'throw', fling: 'throw', drop_it: 'drop', put_down: 'drop',
  sit_down: 'sit', stand_up: 'stand', get_up_from: 'get_up', rise: 'get_up', lie: 'lie_down', lay_down: 'lie_down', nap: 'sleep',
  celebrate: 'cheer', yay: 'cheer', arms_up: 'cheer', sob: 'cry', weep: 'cry', ponder: 'think', hmm: 'think', scratch_head: 'think',
  phone: 'use_phone', scroll: 'use_phone', text: 'text', texting: 'use_phone', typing: 'type', hop: 'jump', leap: 'jump',
  hide: 'vanish', disappear: 'vanish', poof: 'vanish', show: 'appear', pop_in: 'appear', tremble: 'shake', shiver: 'shake', vibrate: 'shake',
  wait: 'hold', pause: 'hold', beat: 'hold', idle: 'hold', stay: 'hold',
  nod_yes: 'nod', no: 'shake_head', headshake: 'shake_head', fold_arms: 'cross_arms', arms_crossed: 'cross_arms', groove: 'dance', bop: 'dance',
  stomp_foot: 'stomp', angry_stomp: 'stomp', give_up: 'shrug', idk: 'shrug', palm: 'facepalm', duck: 'dodge', evade: 'dodge', shove: 'push',
  label: 'sticker', emoji: 'sticker', icon: 'sticker', caption: 'text', title: 'text', card: 'text', pov: 'text', later: 'sticker',
  camera: 'cut', shot: 'cut', wide: 'cut', closeup: 'close', close_up: 'close', medium: 'cut', two_shot: 'cut', zoom_in: 'push_in', dolly_in: 'push_in',
  zoom_out: 'pull_out', pan: 'pan_to', whip: 'whip_to', whip_pan: 'whip_to', snap: 'snap_zoom', punch_in: 'snap_zoom', kick_cam: 'kick', screen_shake: 'shake',
  dutch: 'tilt', impact: 'flash',
};
const R2_POS = {
  walk_to: ['x'], run_to: ['x'], sneak_to: ['x'], jump_to: ['x'], enter: ['from', 'x'], exit: ['to'], turn: ['to'], look_at: ['target'], point: ['target'],
  say: ['text'], react: ['emotion', 'strength'], emote: ['emotion'], hit: ['target', 'kind'], throw: ['prop', 'target'], pick_up: ['prop'], drop: ['prop'],
  sticker: ['kind', 'text'], jump: ['height'], fall: ['dir'], sit: ['on'], cut: ['shot', 'on'], close: ['on'], follow: ['on'], push_in: ['on'], pan_to: ['x'],
  whip_to: ['on'], snap_zoom: ['on'], zoom: ['amount'], shake: ['strength'], kick: ['strength'], text: ['text'], tilt: ['deg'], push: ['target'], hold: ['dur'], get_hit: ['strength'],
  vanish: [], appear: ['x'], wave: [], dance: ['bpm'],
};
const R2_CAMV = new Set(['cut', 'close', 'push_in', 'pull_out', 'pan_to', 'follow', 'whip_to', 'snap_zoom', 'zoom', 'kick', 'tilt', 'flash']);
const R2_GEST = new Set(['point', 'wave', 'shrug', 'facepalm', 'cross_arms', 'cheer', 'cry', 'think', 'use_phone', 'type', 'stomp', 'nod', 'shake_head', 'dance', 'hold_up', 'carry', 'arms_out', 'thumbs_up', 'salute', 'clap']);
const R2_LYING_OK = new Set(['wave', 'point', 'thumbs_up', 'shrug', 'facepalm', 'cheer', 'nod', 'shake_head', 'cry', 'salute', 'clap', 'arms_out', 'think', 'use_phone']);
const R2_GDUR = { thumbs_up: 1.2, salute: 1.2, clap: 1.0, point: 1.4, wave: 1.4, shrug: 1.1, facepalm: 1.5, cross_arms: 1.8, cheer: 1.3, cry: 1.9, think: 1.7, use_phone: 2.2, type: 2.0, stomp: 1.0, nod: .7, shake_head: .9, dance: 2.4, arms_out: 1.2 };
const R2_REACT = {
  shock: { pose: 'shock', hop: 14, sticker: '!', sfx: 'boing' }, panic: { pose: 'shock', hop: 10, sticker: 'sweat', shake: 1 }, angry: { pose: 'angry', sticker: 'anger', stomp: 1, sfx: 'thud' },
  happy: { pose: 'cheer', hop: 8 }, laugh: { pose: 'stand', bounce: 1, sticker: 'haha' }, sad: { pose: 'sad', sticker: 'rain' }, confused: { pose: 'shrug', sticker: '?', tilt: 14 },
  in_love: { pose: 'stand', hop: 6, sticker: 'heart' }, disgusted: { pose: 'dodge', sticker: 'squiggle' }, smug: { pose: 'cross_arms' }, deadpan: { pose: 'stand' }, sus: { pose: 'think', sticker: '?' },
  sleepy: { pose: 'sad', sticker: 'zzz' }, dizzy: { pose: 'stand', sticker: 'stars' }, pain: { pose: 'shock', sticker: 'impact' }, bored: { pose: 'sad' }, determined: { pose: 'angry' }, neutral: { pose: 'stand' },
};

function r2parseStr(s) {
  // "bo.walk_to(120)", "camera.close(bo)", "bo: wave", "bo wave"
  const m = /^\s*([\w-]+)\s*(?:[.:]\s*|\s+)([\w-]+)\s*(?:\((.*)\))?\s*$/.exec(String(s));
  if (!m) return { do: String(s).trim() };
  const o = { who: m[1], do: m[2] };
  if (m[3] != null && m[3].trim()) o._args = m[3].split(',').map(x => x.trim().replace(/^['"]|['"]$/g, '')).map(x => x === '' || isNaN(+x) ? x : +x);
  return o;
}
function r2normAction(a0, i) {
  let a = typeof a0 === 'string' ? r2parseStr(a0) : { ...(a0 || {}) };
  a.who = a.who ?? a.actor ?? a.char ?? a.character ?? a.by ?? a.from ?? null;
  let verb = a.do ?? a.action ?? a.verb ?? a.act ?? a.move ?? '';
  if (!verb && a.say != null) { verb = 'say'; a.text = a.text ?? a.say; }
  if (!verb && a.camera) { verb = typeof a.camera === 'string' ? a.camera : 'cut'; a.who = 'camera'; }
  if (typeof verb === 'string' && verb.includes('.') && !a.who) { const [w, v] = verb.split('.'); a.who = w; verb = v; }
  verb = String(verb).trim().toLowerCase().replace(/[\s-]+/g, '_').replace(/^camera_/, '');
  a._raw = verb;
  if (verb === 'kick' && a.who && a.who !== 'camera' && a.who !== 'cam') { a.kind = a.kind || 'kick'; verb = 'hit'; }
  if (['punch', 'slap', 'bonk', 'poke', 'headbutt'].includes(verb)) a.kind = a.kind || verb;
  if (['yell', 'shout', 'scream'].includes(verb)) a.loud = true;
  if (verb === 'whisper' || verb === 'mutter') a.quiet = true;
  if (['laugh', 'gasp', 'panic', 'blush', 'sigh', 'smile', 'frown'].includes(verb)) a.emotion = a.emotion || { laugh: 'laugh', gasp: 'shock', panic: 'panic', blush: 'in_love', sigh: 'bored', smile: 'happy', frown: 'sad' }[verb];
  if (['wide', 'medium', 'two_shot'].includes(verb)) a.shot = a.shot || (verb === 'two_shot' ? 'two' : verb);
  if (verb === 'later') { a.kind = 'later'; }
  if (verb === 'pov') a.text = a.text && !/^pov/i.test(a.text) ? 'POV: ' + a.text : a.text;
  verb = R2_SYN[verb] || verb;
  if (R2_EXPR[r2expr(verb)] && r2expr(verb) === verb && !R2_GEST.has(verb) && verb !== 'neutral') { a.emotion = a.emotion || verb; verb = 'react'; }
  if (a._args) (R2_POS[verb] || []).forEach((k, j) => { if (a[k] == null && a._args[j] != null) a[k] = a._args[j]; });
  if (a.who === 'cam') a.who = 'camera';
  if (R2_CAMV.has(verb) || (a.who === 'camera' && verb !== 'shake')) a.who = 'camera';
  if (verb === 'shake' && (a.who === 'camera' || a.who == null || a.screen)) { verb = 'kick'; a.who = 'camera'; a.dur = a.dur ?? .5; }
  a.do = verb; a._i = i;
  a.emotion = a.emotion ?? a.feeling ?? a.expression ?? a.name;
  a.target = a.target ?? a.to_actor ?? a.at_actor ?? a.on ?? a.whom ?? a.toward;
  return a;
}

// ---------- spoken lines: match `say` actions to the scene's narration words ----------
function r2sceneWords(sc) {
  const a = sc.start, b = sc.start + sc.dur, out = [];
  (TL.captions || []).forEach(c => (c.words || []).forEach(w => { if (w.s >= a - .01 && w.s < b) out.push({ w: w.w, s: w.s - a, e: w.e - a, n: r2tok(w.w) }); }));
  return out;
}
const r2tok = s => String(s).toLowerCase().replace(/[*_=`]/g, '').replace(/[^a-z0-9%$']/g, '').replace(/'/g, '');
function r2matchLine(text, words, from) {
  const toks = String(text || '').split(/\s+/).map(r2tok).filter(Boolean);
  if (!toks.length || !words.length) return null;
  const k = Math.min(3, toks.length);
  const tryAt = j => { let ok = 0; for (let q = 0; q < k; q++) if (words[j + q] && words[j + q].n === toks[q]) ok++; return ok >= Math.min(k, 2) || (k === 1 && ok === 1); };
  for (const start of [from, 0]) for (let j = start; j < words.length; j++) if (tryAt(j)) {
    const end = Math.min(words.length, j + toks.length);
    const raw = String(text).split(/\s+/).filter(Boolean);
    return { i0: j, i1: end, words: words.slice(j, end).map((w, q) => ({ ...w, stress: /\*\*|[A-Z]{3,}|!$/.test(raw[q] || '') })) };
  }
  return null;
}
// lines of every rig2d/chat scene (also used by speaker-coloured captions)
function r2lines(v, sc, cast) {
  const words = r2sceneWords(sc), out = [];
  let from = 0;
  (v.actions || v.script || v.timeline || []).forEach((a0, i) => {
    const a = r2normAction(a0, i);
    if (a.do !== 'say' && a.do !== 'think') return;
    const m = r2matchLine(a.text, words, from);
    if (m) from = m.i1;
    out.push({ who: a.who, text: String(a.text ?? ''), m, a });
  });
  return out;
}

// ---------- compile: actions → per-actor tracks ----------
function r2compile(v, sc, ctx, prevD) {
  if (prevD) { v = { ...v, cast: v.cast || prevD.v.cast, characters: undefined, set: v.set || prevD.v.set, props: [...(prevD.v.props || []).filter(p => !(v.props || []).some(q => (q.id || q.kind || q) === (p.id || p.kind || p))), ...(v.props || [])], style: v.style || prevD.v.style }; }
  const D = { v, sc, dur: sc.dur, ink: v.ink || '#1f1c1a', seed: r2hash(JSON.stringify(v.cast || v.characters || '').slice(0, 400) + (sc.id || '')), warn: [], sfx: [], impacts: [], stops: [], kicks: [], stickers: [], texts: [], dust: [], cams: [], flashes: [] };
  // set
  let set = v.set ?? v.scene ?? v.background ?? 'void';
  if (typeof set === 'string') set = { kind: set };
  const base = R2_SETS[String(set.kind || set.name || 'void').toLowerCase()] || R2_SETS.void;
  D.set = { ...base, ...set, pieces: [...(set.pieces === false ? [] : base.pieces), ...(set.add || set.pieces_add || v.pieces || [])].map(p => typeof p === 'string' ? { kind: p } : p) };
  if (set.time === 'night' || set.night) D.set.night = true;
  if (set.color || v.bgColor) D.set.bg = set.color || v.bgColor;
  if (D.set.night && D.set.outdoor) D.set.bg = '#28324f';
  // cast
  const castIn = v.cast || v.characters || v.actors || [];
  const castArr = Array.isArray(castIn) ? castIn : Object.entries(castIn).map(([id, c]) => ({ id, ...c }));
  D.actors = {}; D.order = [];
  const n = castArr.length;
  castArr.forEach((c0, i) => {
    const c = typeof c0 === 'string' ? { id: c0 } : c0;
    const id = String(c.id || c.name || 'a' + i);
    const style = String(c.style || v.style || 'stick').toLowerCase();
    const sty = R2_BODY[style] ? style : (R2_OBJECTS[style] || R2_OBJ_ALIAS[style] ? 'object' : 'stick');
    const color = c.color || R2_PAL[(i + (r2hash(id) % 3)) % R2_PAL.length];
    const A = {
      id, name: c.name || id, style: sty, color, ink: c.ink || D.ink, paper: c.paper || '#fffdf7', skin: c.skin || R2_SKIN[r2hash(id) % 3],
      shirt: c.shirt || color, pants: c.pants, shoes: c.shoes, shape: c.shape, object: (k => R2_OBJ_ALIAS[k] || (R2_OBJECTS[k] ? k : 'box'))(String(c.object || (sty === 'object' && style !== 'object' ? style : 'box')).toLowerCase()),
      acc: { ...(c.accessories || {}), hat: c.hat ?? c.accessories?.hat, glasses: c.glasses ?? c.accessories?.glasses, hair: c.hair ?? c.accessories?.hair, hairColor: c.hairColor, hatColor: c.hatColor, tie: c.tie, scarf: c.scarf, mustache: c.mustache },
      legs: c.legs, weight: c.weight, scale: c.scale || (sty === 'object' ? 1 : 1), bodyW: c.width,
      walk: c.walk || 'normal', expr0: r2expr(c.expression || c.face || c.mood || 'neutral'), seed: r2hash(id),
      body: r2body(sty), z: c.z ?? i,
    };
    if (sty === 'object' && !c.legs) A.legs = c.legs ?? true;
    const x0 = r2xNamed(c.x ?? c.at ?? c.pos ?? (n === 1 ? 0 : (VERT ? -110 : -150) + (VERT ? 220 : 300) * i / Math.max(1, n - 1)));
    A.x0 = typeof x0 === 'number' ? x0 : 0;
    A.hidden0 = c.hidden === true || c.offstage === true;
    A.posture0 = c.posture || (c.sitting ? 'sit' : c.lying ? 'lie' : 'stand'); A.seat0 = 0; A.dir0 = 1;
    const pf = prevD && prevD.final[id];
    if (pf) { A.x0 = pf.x; A.posture0 = pf.posture; A.seat0 = pf.seatY; A.dir0 = pf.dir; A.hidden0 = pf.hidden; A.expr0c = pf.expr; }
    A.f0 = c.facing === 'left' ? -1 : c.facing === 'right' ? 1 : (typeof c.facing === 'number' ? Math.sign(c.facing) || 1 : null);
    if (pf) A.f0 = pf.f;
    A.loco = []; A.faceT = []; A.clips = []; A.gest = []; A.exprT = []; A.talk = []; A.lookT = []; A.post = []; A.vis = []; A.held = [];
    D.actors[id] = A; D.order.push(A);
  });
  // default facing: toward the nearest other actor, else toward centre
  D.order.forEach(A => { if (A.f0 == null) { const o = D.order.filter(B => B !== A).sort((p, q) => Math.abs(p.x0 - A.x0) - Math.abs(q.x0 - A.x0))[0]; A.f0 = o ? (o.x0 >= A.x0 ? 1 : -1) : (A.x0 > 0 ? -1 : 1); } });
  // props
  D.props = {};
  (v.props || []).forEach((p0, i) => {
    const p = typeof p0 === 'string' ? { id: p0, kind: p0 } : p0;
    const id = String(p.id || p.kind || 'p' + i);
    D.props[id] = { id, kind: r2propKind(p.kind || id), color: p.color, text: p.text, segs: [] };
    const pr = D.props[id];
    const pp = prevD && prevD.finalProps[id];
    if (pp) { pr.segs.push({ t: -1, ...pp }); return; }
    if (p.held_by || p.holder || p.in_hand) { pr.segs.push({ t: -1, mode: 'held', who: p.held_by || p.holder || p.in_hand }); }
    else pr.segs.push({ t: -1, mode: 'ground', x: r2xNamed(p.x ?? 0), y: p.y ?? 0 });
  });
  // actor state during compile
  const cur = {};
  D.order.forEach(A => { cur[A.id] = { x: A.x0, f: A.f0, posture: A.posture0, free: 0, talkFree: 0, hidden: A.hidden0, holding: null, seatY: A.seat0, lieDir: A.dir0 }; if (A.expr0c) A.exprT.push({ t: -1, e: A.expr0c }); });
  Object.values(D.props).forEach(p => { const s = p.segs[0]; if (s.mode === 'held' && cur[s.who]) cur[s.who].holding = p.id; });
  const words = r2sceneWords(sc);
  let wordFrom = 0;
  const acts = (v.actions || v.script || v.timeline || []).map(r2normAction);
  if (!prevD) { const seen = new Set(); acts.forEach(x => { const A = x.who && D.actors[x.who]; if (!A || seen.has(A.id)) return; seen.add(A.id); if (x.do === 'enter' || x.do === 'appear') { A.hidden0 = true; cur[A.id].hidden = true; } }); }
  let prev = null;
  const resolveT = (a) => {
    if (typeof a.at === 'number') return a.at;
    if (typeof a.at === 'string' && sc.cues && sc.cues[a.at] != null) return sc.cues[a.at];
    if (typeof a.at === 'string' && isNaN(+a.at)) { const m = r2matchLine(a.at, words, 0); if (m) return m.words[0].s; }
    if (typeof a.at === 'string' && !isNaN(+a.at)) return +a.at;
    if (a.cue && sc.cues && sc.cues[a.cue] != null) return sc.cues[a.cue] + (a.delay || 0);
    if (a.cue) { const m = r2matchLine(a.cue, words, 0); if (m) return m.words[0].s + (a.delay || 0); }
    return null;
  };
  const firstUsable = .15;
  const actorIds = Object.keys(D.actors);
  const pickActor = (who) => {
    if (who && D.actors[who]) return D.actors[who];
    if (who) { const k = actorIds.find(id => id.toLowerCase() === String(who).toLowerCase() || D.actors[id].name.toLowerCase() === String(who).toLowerCase()); if (k) return D.actors[k]; }
    return null;
  };
  const xOf = (target, me, gap = 120) => {
    if (target == null) return null;
    const A = pickActor(target);
    if (A && A !== me) { const tx = cur[A.id].x, mx = cur[me.id].x; return tx + (mx <= tx ? -gap : gap); }
    const nx = r2xNamed(target);
    return typeof nx === 'number' ? nx : null;
  };
  const addSfx = (t, name, gain = 1, extra) => D.sfx.push({ t, name, gain, ...(extra || {}) });
  const setFacing = (A, f, t) => { const c = cur[A.id]; if (f && f !== c.f) { A.faceT.push({ t, f }); c.f = f; } };
  const ensureStanding = (A, t) => {
    const c = cur[A.id];
    if (c.posture === 'stand') return t;
    const kind = c.posture === 'sit' ? 'stand' : 'get_up';
    const d = kind === 'stand' ? .5 : .75;
    A.clips.push({ kind, t0: t, t1: t + d, from: c.posture, seatY: c.seatY, dir: c.lieDir || 1 });
    A.post.push({ t: t + d, p: 'stand' }); c.posture = 'stand';
    return t + d;
  };
  const loco = (A, t, x1, gait, dur) => {
    const c = cur[A.id]; t = ensureStanding(A, t);
    const x0 = c.x, dist = Math.abs(x1 - x0);
    if (dist < 4) return t;
    setFacing(A, x1 > x0 ? 1 : -1, t - .1);
    const G = R2_GAITS[gait] || R2_GAITS.walk;
    const spd = dur ? dist / dur : G.speed;
    const d = dur || dist / spd;
    const Lpref = clamp(spd / Math.max(.8, G.cad) * (gait === 'run' ? .9 : 1), 40, A.body.legL * (gait === 'run' ? 1.2 : .85));
    const nsteps = Math.max(1, Math.round(dist / Lpref));
    A.loco.push({ t0: t, t1: t + d, x0, x1, gait, L: dist / nsteps, n: nsteps });
    c.x = x1;
    // footstep sfx at each contact (thinned: at most 8 per walk)
    if (gait !== 'slide') { const k = Math.min(nsteps, 8); for (let j = 0; j < k; j++) addSfx(t + d * (j + .5) / nsteps * (nsteps / k), gait === 'run' ? 'footstep_hard' : gait === 'sneak' ? 'footstep_soft' : 'footstep_soft', gait === 'run' ? .5 : .32, { who: A.id }); }
    if (gait === 'run') D.dust.push({ t: t + .05, x: x0, who: A.id, dir: -Math.sign(x1 - x0) });
    return t + d;
  };
  const gesture = (A, name, t, d, extra = {}) => {
    const pose = r2pose(name === 'hold_up' ? 'wave' : name);
    A.gest.push({ name, t0: t, t1: extra.stay ? null : t + d, pose, ...extra });
    return t + d;
  };
  const expr = (A, name, t, until) => { A.exprT.push({ t, e: r2expr(name) }); if (until != null) A.exprT.push({ t: until, e: null }); };
  const sticker = (t, kind, o = {}) => { D.stickers.push({ t, kind, d: o.dur ?? 1.3, who: o.who, x: o.x, y: o.y, text: o.text, size: o.size, color: o.color }); addSfx(t, kind === 'later' ? 'whoosh' : 'pop', .45); };
  const getHit = (B, t, dirSign, strength, kind) => {
    const c = cur[B.id];
    if (c.posture !== 'stand') { B.clips.push({ kind: 'shake', t0: t, t1: t + .35, s: 1.5 }); expr(B, 'pain', t + .02, t + .6); return t + .4; }
    const knock = strength >= 2 || kind === 'knockout';
    setFacing(B, -dirSign, t);  // face the attacker
    if (knock) return fall(B, t, 'back', { strength, fromHit: true });
    B.clips.push({ kind: 'get_hit', t0: t, t1: t + .7, strength });
    expr(B, 'pain', t + .02, t + .75);
    const slide = 34 * strength;
    B.loco.push({ t0: t, t1: t + .22, x0: c.x, x1: c.x + dirSign * slide, gait: 'slide', L: 1, n: 1 });
    c.x += dirSign * slide; c.free = Math.max(c.free, t + .7);
    return t + .7;
  };
  const fall = (A, t, dir, o = {}) => {
    const c = cur[A.id]; t = c.posture === 'stand' ? t : ensureStanding(A, t);
    const fd = (dir === 'forward' || dir === 'face' || dir === 'front') ? -1 : 1;  // +1 = backwards (rot +90)
    const tl = t + (o.fromHit ? .32 : .5);
    A.clips.push({ kind: 'fall', t0: t, t1: tl + .45, land: tl, dir: fd, slip: !o.fromHit && dir !== 'forward' });
    A.post.push({ t: tl + .45, p: 'down', dir: fd }); c.posture = 'down'; c.lieDir = fd;
    expr(A, o.fromHit ? 'pain' : 'shock', t + .05); expr(A, 'dizzy', tl + .05);
    D.impacts.push({ t: tl, who: A.id, x: c.x - fd * c.f * 120, y: 30, k: 1 });
    D.stops.push({ t: tl, d: 3 / 30 }); D.kicks.push({ t: tl, k: 1.6 });
    if (o.impactFrame !== false && !o.fromHit) D.flashes.push({ t: tl });
    addSfx(t, o.fromHit ? 'whoosh' : 'slide_whistle_down', o.fromHit ? .6 : .55); addSfx(tl, 'thud', 1);
    if (o.drop !== false && c.holding) dropProp(A, t + .15);
    D.stickers.push({ t: tl + .25, kind: 'stars', d: 1.6, who: A.id, onGround: true, until: 'up' });
    c.free = tl + .45;
    return tl + .45;
  };
  const handPos = (who) => ({ who });
  const dropProp = (A, t) => { const c = cur[A.id]; const p = D.props[c.holding]; if (!p) return; p.segs.push({ t, mode: 'fall', who: A.id, x: c.x + c.f * 40 }); c.holding = null; addSfx(t + .35, /^(peel|paper|pillow|sandwich|pizza|cake|crust|banana|flower|bag)$/.test(p.kind) ? 'splat' : 'bonk', .35); };
  const camAdd = (t, a) => D.cams.push({ t, ...a });

  acts.forEach((a, i) => {
    let verb = a.do;
    let t = resolveT(a);
    const A = a.who === 'camera' ? null : (pickActor(a.who) || (a.who == null && !R2_CAMV.has(verb) && verb !== 'sticker' && verb !== 'text' && verb !== 'hold' ? D.order[0] : null));
    const c = A ? cur[A.id] : null;
    // anchor: after the previous action's "next" moment (a line by someone else → after it ends)
    let anchor = prev ? prev.next : firstUsable;
    if (prev && prev.who && A && prev.who !== A.id && prev.do === 'say') anchor = prev.end + .18;  // reaction delay (6 f)
    const explicit = t != null;
    if (!explicit) t = Math.max(anchor, c ? c.free : 0);
    if (!a.cue && (a.delay || a.wait)) t += +(a.delay || a.wait) || 0;
    let end = t, next = t, dur = a.dur;
    const rec = { who: A ? A.id : a.who, do: verb, start: t };
    if (A && c.hidden && !['enter', 'appear', 'say', 'emote', 'hold'].includes(verb)) {
      // acting while off stage: walk in first (graceful)
      t = loco(A, t, xOf(a.x ?? 'center', A) ?? 0, 'walk'); c.hidden = false; A.vis.push({ t: rec.start, on: true });
    }
    switch (verb) {
      case 'enter': {
        const side = String(a.from || a.side || (A.x0 > 0 ? 'right' : 'left')).toLowerCase();
        const sx = side.startsWith('r') ? R2_HALFW + 170 : -(R2_HALFW + 170);
        const tx = xOf(a.x ?? a.to ?? a.target, A) ?? (c.x !== A.x0 || !c.hidden ? c.x : A.x0);
        const gait = a.run || a.how === 'run' ? 'run' : a.how === 'sneak' ? 'sneak' : 'walk';
        A.vis.push({ t, on: true }); c.hidden = false; c.x = sx;
        A.loco.push({ t0: t - .03, t1: t - .02, x0: sx, x1: sx, gait: 'slide', L: 1, n: 1 });  // teleport off stage before entering
        end = loco(A, t, tx, gait, dur); next = t + .1;
        if (a.say) { /* handled by a following say */ }
        break;
      }
      case 'exit': {
        const side = String(a.to || a.side || (c.x >= 0 ? 'right' : 'left')).toLowerCase();
        const tx = side.startsWith('r') ? R2_HALFW + 220 : -(R2_HALFW + 220);
        const gait = a.run || a.how === 'run' ? 'run' : 'walk';
        end = loco(A, t, tx, gait, dur); A.vis.push({ t: end, on: false }); c.hidden = true; next = t + .1;
        break;
      }
      case 'walk_to': case 'run_to': case 'sneak_to': {
        const gait = verb === 'run_to' ? 'run' : verb === 'sneak_to' ? 'sneak' : (a.tired ? 'tired' : 'walk');
        let tx = xOf(a.x ?? a.target ?? a.to, A, a.gap ?? 120);
        if (tx == null) { tx = c.x + (c.f || 1) * 150; D.warn.push(`rig2d: ${verb} without a target — walked a step`); }
        end = loco(A, t, tx, gait, dur); next = t + .1;
        break;
      }
      case 'turn': {
        const to = a.to ?? a.target ?? a.facing;
        let f = to === 'left' ? -1 : to === 'right' ? 1 : to === 'around' || to == null ? -c.f : null;
        if (f == null) { const tx = xOf(to, A, 0); f = tx == null ? -c.f : (tx >= c.x ? 1 : -1); }
        setFacing(A, f, t); end = t + .25; next = end; addSfx(t, 'swish_small', .25);
        break;
      }
      case 'look_at': {
        const to = a.target ?? a.to;
        A.lookT.push({ t, target: to === 'camera' || to === 'viewer' || to === 'us' ? 'camera' : to, up: a.up, down: a.down });
        const B = pickActor(to);
        if (B) { const f = cur[B.id].x >= c.x ? 1 : -1; if (f !== c.f) setFacing(A, f, t); }
        if (to === 'left' || to === 'right') setFacing(A, to === 'left' ? -1 : 1, t);
        end = t + (dur || .3); next = t + .3;
        if (dur) A.lookT.push({ t: t + dur, target: null });
        break;
      }
      case 'say': case 'think': {
        const m = r2matchLine(a.text, words, wordFrom);
        let t0, t1, ws;
        if (m) { wordFrom = m.i1; ws = m.words; t0 = ws[0].s; t1 = ws[ws.length - 1].e; }
        else {
          const raw = String(a.text || '').split(/\s+/).filter(Boolean);
          t0 = explicit ? t : Math.max(anchor, c.talkFree);
          const wd = 60 / (a.wpm || 170);
          ws = raw.map((w, q) => ({ w, s: t0 + q * wd, e: t0 + q * wd + wd * .85, stress: /\*\*|[A-Z]{3,}|!$/.test(w) }));
          t1 = t0 + Math.max(.6, raw.length * wd);
        }
        const silent = !m || verb === 'think';
        A.talk.push({ t0, t1, words: verb === 'think' ? [] : ws.map(w => ({ ...w, loud: a.loud })), text: String(a.text ?? ''), loud: !!a.loud, think: verb === 'think', bubble: a.bubble ?? (v.bubbles === 'always' || v.bubbles === true ? true : v.bubbles === 'never' || v.bubbles === false ? false : silent), silent: !m });
        if (a.emotion && a.emotion !== a.text) expr(A, a.emotion, t0);
        if (a.loud) { A.gest.push({ name: 'shout', t0, t1: t1, pose: { ...r2pose('angry'), fa: 40, fb: 20, ba: -40, bb: 20, lean: 12 }, keys: R2_ARMS }); D.kicks.push({ t: t0, k: .6 }); }
        c.talkFree = t1 + .1; rec.start = t0; end = t1; next = t1 + .05;
        if (m && !explicit && !silent) { /* timing came from the voice */ }
        if (!m && words.length && verb === 'say') D.warn.push(`rig2d: line "${String(a.text).slice(0, 30)}" is not in this scene's narration — shown as a silent bubble`);
        break;
      }
      case 'emote': { expr(A, a.emotion || 'neutral', t); end = t; next = t + .1; break; }
      case 'blink': { A.exprT.push({ t, blink: true }); end = t + .15; next = end; break; }
      case 'react': {
        const e = r2expr(a.emotion || 'shock'), R = R2_REACT[e] || R2_REACT.shock, s = clamp(+a.strength || 1, .5, 3);
        const d = dur || 1.4, td = t + .2;  // head first, body 3–6 f later
        expr(A, e, td, a.stay === false ? td + d + .6 : null);
        A.lookT.push({ t: td, target: a.target ?? null });
        A.clips.push({ kind: 'react', t0: td + .1, t1: td + .1 + d, pose: r2pose(R.pose), hop: (R.hop || 0) * s, bounce: R.bounce, shake: R.shake, stomp: R.stomp, tilt: R.tilt || 0, s });
        if (R.sticker && (s >= 1 || a.sticker)) sticker(td + .05, a.sticker || R.sticker, { who: A.id });
        if (R.sfx && s >= 1) addSfx(td, R.sfx, .5);
        if (s >= 2) { D.cams.push({ t: td, do: 'snap_zoom', on: A.id, amount: 1.45, auto: true, d: d + .3 }); }
        end = td + d; next = td + .2; c.free = Math.max(c.free, td + .4);
        break;
      }
      case 'jump': case 'jump_to': {
        t = ensureStanding(A, t);
        const hgt = +a.height || 110, d = dur || (verb === 'jump_to' ? 1 : .85);
        const tx = verb === 'jump_to' ? (xOf(a.x ?? a.target, A) ?? c.x + c.f * 160) : c.x;
        if (tx !== c.x) setFacing(A, tx > c.x ? 1 : -1, t);
        A.clips.push({ kind: 'jump', t0: t, t1: t + d, h: hgt, x0: c.x, x1: tx });
        if (tx !== c.x) A.loco.push({ t0: t + d * .22, t1: t + d * .8, x0: c.x, x1: tx, gait: 'slide', L: 1, n: 1 });
        c.x = tx; addSfx(t + d * .2, 'jump', .5); addSfx(t + d * .8, 'land', .7); D.dust.push({ t: t + d * .8, x: tx, who: A.id });
        end = t + d; next = t + d * .8;
        break;
      }
      case 'fall': { end = fall(A, t, String(a.dir || a.direction || 'back').toLowerCase(), {}); next = end - .45; break; }
      case 'get_up': case 'stand': {
        if (c.posture === 'stand') { end = t; next = t; break; }
        end = ensureStanding(A, t); next = end; expr(A, A.expr0, end - .2);
        break;
      }
      case 'sit': case 'lie_down': case 'sleep': {
        t = c.posture === 'stand' ? t : ensureStanding(A, t);
        let seatY = 0, seat = null;
        const on = a.on ?? a.target;
        const seats = D.set.pieces.filter(p => R2_SEATS[p.kind] != null && R2_SEATS[p.kind] > 0);
        if (on && on !== 'floor' && on !== 'ground') seat = seats.find(p => p.id === on || p.kind === on) || null;
        if (!seat && !on && seats.length) { const near = seats.slice().sort((p, q) => Math.abs(p.x - c.x) - Math.abs(q.x - c.x))[0]; if (Math.abs(near.x - c.x) < 160) seat = near; }
        if (seat) { const sx = seat.x + (verb === 'sit' ? 0 : 0); if (Math.abs(sx - c.x) > 6) t = loco(A, t, sx, 'walk'); seatY = R2_SEATS[seat.kind] + (seat.kind === 'bed' ? 10 : 0); }
        if (verb === 'sit') {
          setFacing(A, a.facing === 'left' ? -1 : a.facing === 'right' ? 1 : c.f, t);
          A.clips.push({ kind: 'sit', t0: t, t1: t + .5, seatY }); A.post.push({ t: t + .5, p: 'sit', seatY });
          c.posture = 'sit'; c.seatY = seatY; end = t + .5; addSfx(t + .32, 'thud', .3);
        } else {
          A.clips.push({ kind: 'lie', t0: t, t1: t + .9, seatY, dir: 1 }); A.post.push({ t: t + .9, p: 'lie', seatY, dir: 1 });
          c.posture = 'lie'; c.seatY = seatY; c.lieDir = 1; end = t + .9;
          if (verb === 'sleep') { expr(A, 'sleepy', t + .6); D.stickers.push({ t: t + 1, kind: 'zzz', d: (dur || 3), who: A.id, onGround: true }); addSfx(t + 1.2, 'snore', .35); }
        }
        next = end;
        break;
      }
      case 'pick_up': {
        const pid = a.prop ?? a.target ?? a.what;
        const p = D.props[pid] || Object.values(D.props).find(q => q.kind === r2propKind(pid) && q.segs[q.segs.length - 1].mode !== 'held');
        if (!p) { D.warn.push(`rig2d: pick_up of unknown prop "${pid}"`); break; }
        const last = p.segs[p.segs.length - 1];
        const px = last.mode === 'ground' ? last.x : last.mode === 'fall' ? last.x : c.x;
        if (Math.abs(px - c.x) > 60) t = loco(A, t, px - c.f * 0 - (px > c.x ? 55 : -55), 'walk');
        t = ensureStanding(A, t);
        A.clips.push({ kind: 'pick', t0: t, t1: t + .8, px: px - c.x, py: last.y || 0 });
        p.segs.push({ t: t + .38, mode: 'held', who: A.id }); c.holding = p.id; addSfx(t + .38, 'pop', .35);
        end = t + .8; next = end;
        break;
      }
      case 'drop': { if (c.holding) dropProp(A, t + .1); A.gest.push({ name: 'drop', t0: t, t1: t + .4, pose: r2pose('arms_out'), keys: R2_ARMS }); end = t + .4; next = end; break; }
      case 'throw': {
        let pid = a.prop ?? a.what ?? c.holding;
        if (pid && D.props[pid] && c.holding !== pid) { const last = D.props[pid].segs[D.props[pid].segs.length - 1]; if (last.mode !== 'held') { A.clips.push({ kind: 'pick', t0: t, t1: t + .6, px: (last.x ?? c.x) - c.x, py: 0 }); D.props[pid].segs.push({ t: t + .3, mode: 'held', who: A.id }); c.holding = pid; t += .6; } }
        if (c.holding && c.holding !== pid && D.props[c.holding] && (!pid || !D.props[pid] || D.props[pid].segs[D.props[pid].segs.length - 1].mode !== 'held')) { D.props[c.holding].segs.push({ t, mode: 'held', who: A.id, hand: 'back' }); c.holding = null; }
        if (!pid || !D.props[pid]) { pid = '__thrown' + i; D.props[pid] = { id: pid, kind: r2propKind(a.prop || 'ball'), segs: [{ t: -1, mode: 'held', who: A.id }] }; c.holding = pid; }
        const B = pickActor(a.target ?? a.at_actor);
        if (B) setFacing(A, cur[B.id].x >= c.x ? 1 : -1, t);
        const tr = t + .34, fl = clamp(Math.abs((B ? cur[B.id].x : c.x + c.f * 400) - c.x) / 900, .35, .8), ta = tr + fl;
        A.clips.push({ kind: 'throw', t0: t, t1: t + .75, rel: tr });
        D.props[pid].segs.push({ t: tr, mode: 'fly', who: A.id, to: B ? B.id : null, tx: B ? null : c.x + c.f * 400, t1: ta, spin: a.spin ?? 2 });
        c.holding = null; addSfx(tr - .05, 'whoosh', .6);
        if (B) { getHit(B, ta, c.f, +a.strength || 1, 'bonk'); { const cb = cur[B.id], bx = cb.posture === 'down' ? cb.x - (cb.lieDir || 1) * cb.f * 150 : cb.x - c.f * 30; D.props[pid].segs.push({ t: ta, mode: 'bounce', x: bx, dir: -c.f, hitWho: B.id }); } addSfx(ta, 'bonk', 1); D.impacts.push({ t: ta, who: B.id, k: .8, head: true }); D.stops.push({ t: ta, d: 2 / 30 }); D.kicks.push({ t: ta, k: 1 }); }
        else { D.props[pid].segs.push({ t: ta, mode: 'bounce', x: c.x + c.f * 400, dir: c.f }); addSfx(ta, 'thud', .5); }
        end = t + .75; next = ta + .05;
        break;
      }
      case 'hit': case 'push': {
        const B = pickActor(a.target ?? a.whom ?? a.at_actor) || D.order.find(o => o !== A);
        if (!B) { D.warn.push('rig2d: hit without a target'); break; }
        const kind = verb === 'push' ? 'push' : String(a.kind || a.how || 'punch').toLowerCase();
        const reach = kind === 'kick' ? 118 : kind === 'push' ? 92 : 100;
        const bx = cur[B.id].x;
        if (Math.abs(bx - c.x) > reach + 30) t = loco(A, t, bx + (c.x < bx ? -reach : reach), Math.abs(bx - c.x) > 300 ? 'run' : 'walk');
        else t = ensureStanding(A, t);
        setFacing(A, bx >= c.x ? 1 : -1, t);
        const tc = t + (kind === 'push' ? .3 : .26);
        A.clips.push({ kind: kind === 'push' ? 'push' : 'hit', how: kind, t0: t, t1: tc + .5, tc });
        const s = +a.strength || (kind === 'kick' ? 1.5 : 1);
        getHit(B, tc, c.f, verb === 'push' ? Math.max(1.2, s) : s, kind);
        D.impacts.push({ t: tc, who: B.id, k: s, head: kind !== 'kick' && kind !== 'push' });
        if (verb !== 'push') { D.stops.push({ t: tc, d: 3 / 30 }); D.kicks.push({ t: tc, k: 1 + s * .5 }); D.flashes.push({ t: tc }); }
        addSfx(tc - .12, 'swish_small', .5); addSfx(tc, kind === 'slap' ? 'slap' : kind === 'bonk' ? 'bonk' : kind === 'push' ? 'thud' : 'punch', 1);
        if (a.sticker !== false && verb !== 'push') D.stickers.push({ t: tc, kind: 'impact', d: .45, who: B.id, text: a.sfx_text || (kind === 'slap' ? 'SLAP' : kind === 'bonk' ? 'BONK' : kind === 'kick' ? 'WHAM' : 'POW') });
        end = tc + .5; next = tc + .1;
        break;
      }
      case 'get_hit': { end = getHit(A, t, -c.f, +a.strength || 1, a.kind); next = t + .2; D.impacts.push({ t, who: A.id, k: 1 }); addSfx(t, 'punch', .9); break; }
      case 'dodge': { A.clips.push({ kind: 'react', t0: t, t1: t + (dur || .6), pose: r2pose('dodge'), hop: 0, s: 1 }); addSfx(t, 'whoosh', .5); end = t + (dur || .6); next = t + .1; break; }
      case 'shake': { A.clips.push({ kind: 'shake', t0: t, t1: t + (dur || .8), s: +a.strength || 1 }); end = t + (dur || .8); next = t + .2; break; }
      case 'vanish': { A.vis.push({ t: t + .12, on: false }); c.hidden = true; sticker(t, 'poof', { who: A.id, dur: .6 }); addSfx(t, 'whoosh', .4); end = t + .4; next = end; break; }
      case 'appear': { if (a.x != null) { const nx = xOf(a.x, A, 0); if (nx != null) { A.loco.push({ t0: t - .01, t1: t, x0: c.x, x1: nx, gait: 'slide', L: 1, n: 1 }); c.x = nx; } } A.vis.push({ t: t + .1, on: true }); c.hidden = false; sticker(t, 'poof', { who: A.id, dur: .6 }); end = t + .4; next = end; break; }
      case 'sticker': {
        const kind = String(a.kind || a.name || a.emoji || (a._raw === 'later' ? 'later' : 'text')).toLowerCase();
        sticker(t, kind, { who: pickActor(a.who || a.target)?.id, x: a.x, y: a.y, text: a.text, dur: dur, size: a.size, color: a.color });
        end = t + (dur || 1.3); next = t + .2;
        break;
      }
      case 'text': { D.texts.push({ t, text: String(a.text ?? ''), d: dur || 2.2, pos: a.pos || a.where || (/^pov/i.test(String(a.text || '')) ? 'top' : 'center'), size: a.size, color: a.color, until: a.until }); addSfx(t, 'pop', .35); end = t + (dur || 2.2); next = t + .3; break; }
      case 'hold': { end = t + (+(a.dur ?? a._args?.[0]) || .6); next = end; break; }
      case 'cut': case 'close': case 'push_in': case 'pull_out': case 'pan_to': case 'follow': case 'whip_to': case 'snap_zoom': case 'zoom': case 'kick': case 'tilt': case 'flash': {
        const on = a.on ?? a.target ?? a.actor_target;
        const ids = (Array.isArray(on) ? on : on != null ? [on] : []).map(x => pickActor(x)?.id).filter(Boolean);
        const d = verb === 'cut' || verb === 'close' ? 0 : (dur ?? { push_in: 1.2, pull_out: 1, pan_to: 1.2, whip_to: .24, snap_zoom: .2, zoom: .8, kick: .25, tilt: .4, follow: .6, flash: 0 }[verb]);
        camAdd(t, { do: verb, ids, shot: a.shot || (verb === 'close' ? 'close' : verb === 'pull_out' ? 'wide' : null), x: typeof a.x === 'number' ? a.x : r2xNamed(a.x), amount: a.amount ?? a.zoom, d, k: a.strength ?? a.k ?? 1, deg: a.deg ?? a.angle ?? 6 });
        if (verb === 'whip_to') addSfx(t, 'whoosh', .7);
        if (verb === 'snap_zoom') addSfx(t, 'zip', .5);
        if (verb === 'flash') D.flashes.push({ t });
        if (verb === 'kick') D.kicks.push({ t, k: a.strength ?? 1.4, d: dur });
        end = t + d; next = t;
        break;
      }
      default: {
        const lying = A && (c.posture === 'down' || c.posture === 'lie');
        if (lying && R2_GEST.has(verb) && !R2_LYING_OK.has(verb)) {
          // lying down: legs and torso stay put; whole-body gestures become a small wriggle
          if (verb === 'cross_arms' || verb === 'hold_up' || verb === 'carry') verb = 'arms_out';
          else { A.clips.push({ kind: 'shake', t0: t, t1: t + .4, s: .7 }); end = t + .45; next = t + .25; break; }
        }
        if (R2_GEST.has(verb) && A) {
          const d = dur || R2_GDUR[verb] || 1.2;
          let extra = { stay: a.stay };
          if (lying) extra.keys = ['fa', 'fb', 'ba', 'bb', 'tilt'];
          if (verb === 'point') {
            const tg = a.target ?? a.at ?? a.to;
            const B = pickActor(tg);
            let tx = B ? cur[B.id].x : r2xNamed(tg);
            if (tg === 'camera' || tg === 'viewer' || tg === 'us') extra.atCam = true;
            else if (typeof tx === 'number') { if ((tx - c.x) * c.f < 0) setFacing(A, tx > c.x ? 1 : -1, t); extra.ty = B ? 260 : (a.y ?? 150); extra.tx = tx; }
            else if (tg === 'up') extra.up = true;
          }
          if (verb === 'stomp') { addSfx(t + .32, 'thud', .6); addSfx(t + .62, 'thud', .5); D.kicks.push({ t: t + .32, k: .5 }); }
          if (verb === 'thumbs_up' || verb === 'clap') expr(A, 'smug', t + .05, a.stay ? null : t + d + .3);
          if (verb === 'clap') { for (let k = 0; k < 3; k++) addSfx(t + .2 + k * .22, 'slap', .25); }
          if (verb === 'cheer') expr(A, 'happy', t + .05, a.stay ? null : t + d + .3);
          if (verb === 'cry') { expr(A, 'sad', t, t + d + .4); }
          if (verb === 'facepalm') addSfx(t + .3, 'slap', .35);
          if (verb === 'dance') extra.bpm = +a.bpm || 110;
          end = gesture(A, verb, t, d, extra); next = t + d * .5;
        } else {
          // unknown verb: play a small beat (hop + glance) so the scene keeps moving, and say so in the preview log
          D.warn.push(`rig2d: unknown verb "${a._raw || verb}" — played as a small beat`);
          if (A && c.posture !== 'stand') { A.clips.push({ kind: 'shake', t0: t, t1: t + .35, s: .8 }); end = t + .4; next = t + .2; }
          else if (A) { A.clips.push({ kind: 'react', t0: t, t1: t + .6, pose: r2pose('stand'), hop: 6, s: .6 }); end = t + .6; next = t + .3; }
        }
      }
    }
    if (A && !['say', 'think', 'emote', 'look_at', 'blink'].includes(verb)) c.free = Math.max(c.free, end);
    rec.end = end; rec.next = Math.max(rec.start, next);
    prev = rec;
  });
  // walking talkers: auto look at the speaker, everyone else idles
  D.order.forEach(A => {
    ['loco', 'faceT', 'clips', 'gest', 'exprT', 'lookT', 'post', 'vis'].forEach(k => A[k].sort((p, q) => (p.t0 ?? p.t) - (q.t0 ?? q.t)));
    A.blinks = []; const r = rng(A.seed + 1); let bt = .4 + r() * 1.2; while (bt < sc.dur + 2) { A.blinks.push(bt); bt += .5 + r() * 1.8; }
    A.exprT.forEach(e => { if (e.e) A.blinks.push(e.t); });
    A.blinks.sort((p, q) => p - q);
    A.darts = []; let dt = 1 + r() * 1.5; while (dt < sc.dur + 2) { A.darts.push({ t: dt, x: (r() - .5) * 1.6, y: (r() - .5) * .8 }); dt += 1.8 + r() * 1.6; }
  });
  D.final = {}; D.order.forEach(A => { const c = cur[A.id]; const ex = A.exprT.filter(e => !e.blink); const le = ex.length ? ex[ex.length - 1].e : null; D.final[A.id] = { x: c.x, f: c.f, posture: c.posture, seatY: c.seatY, dir: c.lieDir || 1, hidden: c.hidden, expr: le }; });
  D.finalProps = {}; Object.values(D.props).forEach(p => { const q = p.segs[p.segs.length - 1]; if (!q) return; if (q.mode === 'held') D.finalProps[p.id] = { mode: 'held', who: q.who }; else if (q.mode === 'fall' || q.mode === 'bounce') D.finalProps[p.id] = { mode: 'ground', x: (q.x ?? 0) + (q.dir || 1) * 60, y: 0 }; else if (q.mode === 'ground') D.finalProps[p.id] = { mode: 'ground', x: q.x, y: q.y || 0 }; });
  D.allTalk = D.order.flatMap(A => A.talk.map(l => ({ ...l, who: A.id })));
  D.stickers.forEach(st => { if (st.until === 'up' && D.actors[st.who]) { const up = D.actors[st.who].clips.find(C => (C.kind === 'get_up' || C.kind === 'stand') && C.t0 > st.t); st.d = up ? Math.max(.4, up.t0 + .2 - st.t) : Math.max(st.d, D.dur - st.t); } });
  // camera: always starts with a wide on the cast
  D.cams.sort((p, q) => p.t - q.t);
  D.stops.sort((p, q) => p.t - q.t);
  // SFX for stickers that pop, de-duplicated within 60 ms
  D.sfx.sort((p, q) => p.t - q.t);
  D.sfx = D.sfx.filter((s, i, arr) => !(i && arr[i - 1].name === s.name && s.t - arr[i - 1].t < .06));
  if (D.warn.length) (window.__errors || []).push(...[...new Set(D.warn)].slice(0, 6).map(w => `scene ${ctx.id + 1}: ${w}`));
  return D;
}
function r2xNamed(x) {
  if (typeof x === 'number') return x;
  if (x == null) return null;
  const s = String(x).toLowerCase().replace(/[\s-]+/g, '_');
  const L = VERT ? 115 : 170, FL = VERT ? 200 : 270;
  const M = { left: -L, center: 0, centre: 0, middle: 0, right: L, far_left: -FL, far_right: FL, off_left: -(R2_HALFW + 200), off_right: R2_HALFW + 200, offstage_left: -(R2_HALFW + 200), offstage_right: R2_HALFW + 200, stage_left: -L, stage_right: L, center_left: -L / 2, center_right: L / 2, left_center: -L / 2, right_center: L / 2 };
  if (M[s] != null) return M[s];
  if (!isNaN(+s)) return +s;
  return s;  // an actor id; resolved by the caller
}

// ---------- evaluation ----------
// hit-stop: character time freezes for a few frames on contact
// (freeze for d, then run fast for .25 s to catch up, so lines stay in sync with the voice)
function r2warp(D, t) { for (const s of D.stops) { const a = s.t, b = a + s.d, c = b + .25; if (t < a) break; if (t <= b) return a; if (t < c) return a + (t - b) * (c - a) / (c - b); } return t; }
function r2locoAt(A, t) {
  let x = A.x0, seg = null;
  for (const L of A.loco) { if (t >= L.t1) x = L.x1; else if (t >= L.t0) { const u = clamp((t - L.t0) / (L.t1 - L.t0)); const e = L.gait === 'slide' ? E.outCubic(u) : (L.n <= 1 ? E.inOutSine(u) : u); x = lerp(L.x0, L.x1, e); seg = L; break; } else break; }
  return { x, seg };
}
function r2postureAt(A, t) { let p = { p: A.posture0, seatY: A.seat0 || 0, dir: A.dir0 || 1 }; for (const e of A.post) { if (e.t <= t) p = e; else break; } return p; }
function r2facingAt(A, t) {
  let f = A.f0, prevF = A.f0, tt = -1;
  for (const e of A.faceT) { if (e.t <= t) { prevF = f; f = e.f; tt = e.t; } else break; }
  const u = tt < 0 ? 1 : clamp((t - tt) / .22);
  if (u >= 1) return { f, s: f };
  const s = u < .5 ? prevF * Math.max(.16, Math.cos(Math.PI * u)) : f * Math.max(.16, -Math.cos(Math.PI * u));
  return { f: u < .5 ? prevF : f, s };
}
function r2visAt(A, t) { let on = !A.hidden0; for (const e of A.vis) { if (e.t <= t) on = e.on; else break; } return on; }
function r2basePose(A, post, t) {
  const B = A.body; let P;
  if (post.p === 'sit') { P = r2pose('sit'); P.y = (post.seatY || 0) + 10 - B.hipH; if (!post.seatY) { P.ffx = 62; P.fbx = 52; P.y = 16 - B.hipH; P.lean = 10; } }
  else if (post.p === 'down' || post.p === 'lie') { P = r2pose('stand'); const d = post.dir || 1; P.rot = 90 * d; P.piv = -12 * d; P.ry = (post.seatY || 0) + (A.style === 'stick' || A.style === 'flat' ? 36 : 50); P.fa = 150; P.fb = 20; P.ba = 120; P.bb = 30; P.ffx = 20; P.fbx = -6; P.tilt = 0; P.lean = 0; }
  else P = r2pose('stand');
  // breathing + weight shift: a moving hold, never frozen
  const br = Math.sin(2 * Math.PI * (t / 3.1 + (A.seed % 97) / 97));
  P.sy *= 1 + .009 * br; P.sx *= 1 - .006 * br; P.sh += 1.2 * br; P.fa += 1.5 * br; P.ba -= 1.2 * br;
  P.tilt += 1.6 * Math.sin(2 * Math.PI * (t / 5.3 + (A.seed % 31) / 31));
  return P;
}
function r2clipPose(A, C, t, P, D) {
  const u = (t - C.t0) / Math.max(.01, C.t1 - C.t0), B = A.body;
  switch (C.kind) {
    case 'jump': {
      const k = u, cr = r2pose('crouch'), up = { ...r2pose('cheer'), lean: 4 };
      if (k < .2) { const w = E.inOutSine(k / .2); P = r2mix(P, cr, w); P.sy = lerp(1, .88, w); P.sx = 1 / P.sy; }
      else if (k < .8) { const a = (k - .2) / .6; const hgt = C.h * 4 * a * (1 - a); const hang = Math.pow(Math.sin(Math.PI * a), .6); P = r2mix(r2mix(P, cr, 1 - clamp(a * 5)), up, clamp(a * 4) * (1 - a * .5)); P.ry += hgt; P.sy = a < .15 ? lerp(1.16, 1.04, a / .15) : 1 + .04 * (1 - hang); P.sx = 1 / P.sy; P.ffy = 18 * hang; P.fby = 26 * hang; P.ffx += 10; P.fbx -= 14; }
      else { const b = (k - .8) / .2; const sq = b < .35 ? lerp(.8, .82, b / .35) : lerp(.82, 1, E.outBack((b - .35) / .65)); P = r2mix(P, cr, (1 - b) * .9); P.sy = sq; P.sx = 1 / sq; }
      return P;
    }
    case 'fall': {
      const d = C.dir, tl = C.land, rotEnd = 90 * d;
      const lieY = A.style === 'stick' || A.style === 'flat' ? 36 : 50;
      if (t < C.t0 + .1) { const w = (t - C.t0) / .1; return r2mix(P, { ...r2pose('shock') }, w); }
      if (t < tl) {
        const a = (t - C.t0 - .1) / (tl - C.t0 - .1), e = a * a;  // gravity: accelerating topple
        const Q = r2pose('shock'); Q.fa = 150 + 30 * Math.sin(a * 9); Q.ba = 200 - 30 * Math.sin(a * 9 + 1); Q.fb = 20; Q.bb = -10;
        Q.rot = rotEnd * e; Q.piv = -12 * d; Q.ry = lieY * e;
        if (C.slip) { Q.ffx = 15 + 70 * a; Q.ffy = 60 * Math.sin(Math.PI * a * .9); Q.fbx = -13 + 40 * a; Q.fby = 30 * Math.sin(Math.PI * a); }
        return Q;
      }
      // landed: bounce + limbs flop, then settle into the "down" pose
      const b = clamp((t - tl) / (C.t1 - tl)), bounce = Math.sin(Math.PI * clamp(b * 2.2)) * (1 - b) * 9;
      const Q = r2basePose(A, { p: 'down', dir: d }, t);
      Q.rot = rotEnd - bounce * d; Q.ry = lieY + bounce * 1.6;
      Q.fa = lerp(170, 150, b); Q.ba = lerp(210, 120, b); Q.ffy = 40 * (1 - b) * Math.max(0, Math.cos(b * 6)); Q.fby = 28 * (1 - b);
      Q.sy = 1 - .1 * (1 - clamp(b * 4)); Q.sx = 1 / Q.sy;
      return Q;
    }
    case 'get_up': case 'stand': {
      const from = C.kind === 'stand' ? r2basePose(A, { p: 'sit', seatY: C.seatY }, t) : r2basePose(A, { p: 'down', dir: C.dir, seatY: C.seatY }, t);
      const to = r2pose('stand');
      if (C.kind === 'get_up') { const w = E.inOutCubic(u); const P2 = r2mix(from, r2pose('crouch'), clamp(u * 2.2)); const Q = r2mix(P2, to, clamp((u - .45) / .55)); Q.rot = lerp(from.rot, 0, E.outCubic(clamp(u * 1.4))); Q.ry = from.ry * (1 - E.outCubic(clamp(u * 1.4))) + 10 * Math.sin(Math.PI * clamp((u - .5) * 2)); Q.piv = from.piv; return Q; }
      return r2mix(from, to, E.outBack(clamp(u)) );
    }
    case 'sit': { const to = r2basePose(A, { p: 'sit', seatY: C.seatY }, t); const w = u < .7 ? E.inOutSine(u / .7) : 1; const Q = r2mix(P, to, w); const bounce = u > .6 ? Math.sin(Math.PI * (u - .6) / .4) * 6 : 0; Q.y -= bounce; return Q; }
    case 'lie': { const to = r2basePose(A, { p: 'lie', seatY: C.seatY, dir: 1 }, t); const w = E.inOutCubic(u); const Q = r2mix(P, to, w); Q.rot = to.rot * w; Q.piv = to.piv; return Q; }
    case 'get_hit': {
      const s = C.s ?? C.strength ?? 1, a = clamp(u / .25), b = clamp((u - .25) / .75);
      const Q = r2pose('shock'); Q.lean = -24 * s; Q.tilt = -18; Q.rx = -10; Q.fa = 70; Q.fb = -20; Q.ba = 160; Q.bb = 20; Q.ffx = 30; Q.ffy = 14;
      const w = a < 1 ? E.outCubic(a) : 1 - E.inOutCubic(b);
      const R = r2mix(P, Q, w); R.sy = 1 - .1 * (1 - a) * (a > 0 ? 1 : 0); R.sx = 1 / R.sy; return R;
    }
    case 'react': {
      const s = C.s || 1, w = r2win(t, C.t0, C.t1, { ant: .08, move: .14, settle: .3 });
      let Q = r2mix(P, C.pose, clamp(w, -.2, 1.2));
      if (C.hop) { const k = clamp((t - C.t0) / .45); Q.ry += C.hop * Math.sin(Math.PI * k) * (k < 1 ? 1 : 0); Q.sy *= 1 + .06 * Math.sin(Math.PI * k) * (k < 1 ? 1 : 0); }
      if (C.bounce) { Q.ry += 5 * Math.abs(Math.sin((t - C.t0) * 14)) * w; Q.tilt -= 6 * w; }
      if (C.shake) Q.rx += 3 * Math.sin((t - C.t0) * 80) * w;
      if (C.stomp) { const k = ((t - C.t0) * 2.4) % 1; Q.ffy = 30 * Math.max(0, Math.sin(Math.PI * k)) * w; }
      if (C.tilt) Q.tilt += C.tilt * w;
      return Q;
    }
    case 'shake': { const Q = { ...P }; const w = r2win(t, C.t0, C.t1, { ant: 0, move: .05, settle: .1, out: .15 }); Q.rx += 4 * C.s * Math.sin((t - C.t0) * 90) * w; Q.tilt += 3 * Math.sin((t - C.t0) * 70) * w; return Q; }
    case 'pick': {
      const down = u < .45 ? E.inOutSine(u / .45) : 1 - E.inOutSine((u - .45) / .55), deep = clamp(1 - (C.py || 0) / 110);
      const Q = r2mix(P, r2pose('crouch'), down * deep); Q.lean = lerp(P.lean, 48 * deep + 12, down);
      const [aa, bb] = r2armTo(Math.abs(C.px) * .9 - 10, (C.py || 0) + 14 - (B.hipH + Q.y + B.torso * .8), B.ua, B.fa);
      Q.fa = lerp(Q.fa, aa, down); Q.fb = lerp(Q.fb, bb, down);
      if (u > .45) { const h = r2pose('hold'); const w = (u - .45) / .55; Q.fa = lerp(Q.fa, h.fa, w); Q.fb = lerp(Q.fb, h.fb, w); }
      return Q;
    }
    case 'throw': {
      const tr = C.rel, Q = { ...P };
      if (t < tr) { const w = E.inOutSine(clamp((t - C.t0) / (tr - C.t0 - .06))); Q.fa = lerp(P.fa, -125, w); Q.fb = lerp(P.fb, -25, w); Q.lean = lerp(P.lean, -12, w); Q.ffx = lerp(P.ffx, 34, w); Q.ba = lerp(P.ba, 60, w); }
      else { const k = clamp((t - tr) / .1), back = clamp((t - tr - .25) / (C.t1 - tr - .25)); Q.fa = lerp(lerp(-125, 140, E.outCubic(k)), P.fa, E.inOutSine(back)); Q.fb = lerp(5, P.fb, back); Q.lean = lerp(16, P.lean, E.inOutSine(back)); Q.ba = lerp(-50, P.ba, back); Q.fbx = lerp(-40, P.fbx, back); Q.ffx = lerp(34, P.ffx, back); }
      return Q;
    }
    case 'hit': case 'push': {
      const tc = C.tc, how = C.how, Q = { ...P };
      if (how === 'push') { const w = r2win(t, C.t0, C.t1, { ant: .12, move: .16, settle: .2, out: .25 }); return r2mix(P, r2pose('push'), w); }
      if (t < tc - .07) { const w = E.inOutSine(clamp((t - C.t0) / (tc - .07 - C.t0))); // wind-up (anticipation)
        if (how === 'kick') { Q.ffx = lerp(P.ffx, -20, w); Q.ffy = lerp(0, 40, w); Q.lean = lerp(P.lean, -8, w); Q.fa = lerp(P.fa, 60, w); Q.ba = lerp(P.ba, -40, w); }
        else if (how === 'slap') { Q.fa = lerp(P.fa, 150, w); Q.fb = lerp(P.fb, 30, w); Q.lean = lerp(P.lean, -6, w); }
        else if (how === 'bonk') { Q.fa = lerp(P.fa, 190, w); Q.fb = lerp(P.fb, 20, w); Q.lean = lerp(P.lean, -10, w); }
        else { Q.fa = lerp(P.fa, 5, w); Q.fb = lerp(P.fb, 135, w); Q.lean = lerp(P.lean, -9, w); Q.rx = lerp(0, -10, w); Q.ba = lerp(P.ba, 40, w); Q.bb = lerp(P.bb, 100, w); }
        return Q;
      }
      const k = clamp((t - (tc - .07)) / .07), back = clamp((t - tc - .2) / (C.t1 - tc - .2)), e = E.outCubic(k), r = E.inOutSine(back);
      if (how === 'kick') { Q.ffx = lerp(lerp(-20, 95, e), P.ffx, r); Q.ffy = lerp(lerp(40, 105, e), 0, r); Q.lean = lerp(-18, P.lean, r); Q.fa = lerp(80, P.fa, r); Q.ba = lerp(-60, P.ba, r); }
      else if (how === 'slap' || how === 'bonk') { Q.fa = lerp(lerp(how === 'bonk' ? 190 : 150, 70, e), P.fa, r); Q.fb = lerp(10, P.fb, r); Q.lean = lerp(14, P.lean, r); }
      else { Q.fa = lerp(lerp(5, 90, e), P.fa, r); Q.fb = lerp(lerp(135, 0, e), P.fb, r); Q.lean = lerp(16, P.lean, r); Q.rx = lerp(22, 0, r); Q.ffx = lerp(36, P.ffx, r); Q.fbx = lerp(-30, P.fbx, r); Q.ba = lerp(-30, P.ba, r); }
      return Q;
    }
  }
  return P;
}
function r2gestPose(A, G, t, P) {
  const d = t - G.t0;
  let Q = { ...G.pose };
  switch (G.name) {
    case 'wave': Q.fb = 24 + 28 * Math.sin(d * 2 * Math.PI * 2.6); Q.fa = 148 + 6 * Math.sin(d * 2 * Math.PI * 2.6 + 1); break;
    case 'point':
      if (G.atCam) { Q.fa = 70; Q.fb = 10; Q.tilt = -4; }
      else if (G.up) { Q.fa = 170; Q.fb = -5; Q.tilt = -12; }
      else if (G.tx != null) { const dx = Math.abs(G.tx - G._x) + 60, dy = G.ty - 250; Q.fa = clamp(90 + Math.atan2(dy, dx) / R2D, 40, 160); Q.fb = 0; }
      break;
    case 'cry': Q.lean += 3 * Math.sin(d * 18); Q.sh += 3 * Math.abs(Math.sin(d * 9)); break;
    case 'type': Q.fb += 10 * Math.sin(d * 40); Q.bb += 10 * Math.sin(d * 40 + 2); break;
    case 'stomp': { const k = (d * 1.6) % 1; Q.ffy = 46 * Math.max(0, Math.sin(Math.PI * k * 1.4)); Q.y = -6 * Math.max(0, Math.sin(Math.PI * k * 1.4)); break; }
    case 'nod': Q = { ...P }; Q.tilt = P.tilt + 14 * Math.max(0, Math.sin(d * 2 * Math.PI * 2.2)); return Q;
    case 'shake_head': Q = { ...P }; Q.tilt = P.tilt + 4; Q._look = Math.sin(d * 2 * Math.PI * 2.4) * .9; return Q;
    case 'dance': { const bt = 60 / (G.bpm || 110), k = Math.floor(d / bt), fr = (d / bt) % 1; Q = r2pose(k % 2 ? 'dance_a' : 'dance_b'); Q.ry = 10 * Math.abs(Math.sin(Math.PI * fr)); Q.y = -10 * (1 - Math.abs(Math.sin(Math.PI * fr))); Q.ffy = k % 2 ? 22 * Math.sin(Math.PI * fr) : 0; Q.fby = k % 2 ? 0 : 22 * Math.sin(Math.PI * fr); break; }
    case 'shrug': Q.sh = 10 * Math.min(1, d / .25); break;
  }
  return Q;
}
// full state of one actor at time t (character time: hit-stop already applied)
function r2actorAt(D, A, t, opts = {}) {
  const lo = r2locoAt(A, t), post = r2postureAt(A, t), fc = r2facingAt(A, t);
  let P = r2basePose(A, post, t);
  // locomotion
  if (lo.seg && lo.seg.gait !== 'slide') {
    const L = lo.seg, G = R2_GAITS[L.gait] || R2_GAITS.walk;
    const dist = Math.abs(lo.x - L.x0);
    const gp = r2gaitPose(G, dist, L.L, A.body, A.walk, Math.sign(L.x1 - L.x0));
    const w = r2sm(Math.min((t - L.t0) / .16, (L.t1 - t) / .2, 1));
    P = r2mix(P, gp, w);
  }
  // full-body clips
  let inClip = false;
  for (const C of A.clips) { if (t >= C.t0 && t < C.t1 + (C.kind === 'react' ? .35 : 0)) { P = r2clipPose(A, C, t, P, D); inClip = true; } }
  // gestures (arms + upper body), with anticipation/overshoot/settle
  let gesturing = false;
  for (const G of A.gest) {
    if (t < G.t0 || (G.t1 != null && t > G.t1 + .4)) continue;
    G._x = lo.x;
    const w = r2win(t, G.t0, G.t1, {});
    const Q = r2gestPose(A, G, t, P);
    P = r2mixK(P, Q, w, G.keys || (G.name === 'stomp' || G.name === 'dance' ? [...R2_ARMS, 'ffy', 'fby', 'ry'] : R2_ARMS));
    if (Q._look != null) P._look = Q._look * clamp(w);
    gesturing = gesturing || w > .2;
  }
  // talking: head nods on stressed words, a small beat gesture on longer lines
  let talk = null;
  for (const l of A.talk) if (t >= l.t0 - .05 && t <= l.t1 + .1) talk = l;
  let mouth = null;
  if (talk) {
    mouth = r2mouth(talk.words, opts.tq ?? t);
    const nod = mouth && mouth.stress ? 1 : 0;
    P.tilt -= 3 * (mouth ? mouth.open : 0) + 5 * nod;
    if (!gesturing && !inClip && talk.t1 - talk.t0 > 1.1 && post.p === 'stand') {
      const w = r2win(t, talk.t0 + .05, talk.t1 - .15, { ant: .08, move: .2, settle: .3, out: .35 });
      P = r2mixK(P, { fa: 38 + 6 * Math.sin(t * 5), fb: 62, lean: P.lean + 3 }, w * .8, ['fa', 'fb', 'lean']);
    }
    if (talk.loud) P.ry += 2 * Math.abs(Math.sin(t * 30));
  }
  // face
  let e = A.expr0, et = -1, prevE = A.expr0;
  for (const x of A.exprT) { if (x.t > t) break; if (x.blink) continue; prevE = e; e = x.e || A.expr0; et = x.t; }
  const ek = et < 0 ? 1 : clamp((t - et) / .12);
  const ex = ek >= 1 ? R2_EXPR[e] : r2exprMix(R2_EXPR[prevE], R2_EXPR[e], ek);
  let blink = 0;
  for (const b of A.blinks) { if (b > t) break; const k = (t - b) / (4 / 30); if (k < 1) blink = Math.sin(Math.PI * k); }
  if (post.p === 'lie' && e === 'sleepy') blink = 1;
  // look: listeners face the speaker; eye darts
  let look = .32, pdx = .35, pdy = 0;
  let lookT = null; for (const l of A.lookT) { if (l.t <= t) lookT = l.target; else break; }
  const speaker = !talk ? D.allTalk.find(l => l.who !== A.id && t >= l.t0 && t <= l.t1 + .3) : null;
  const tgt = lookT ?? (speaker ? speaker.who : null);
  if (tgt === 'camera') { look = 0; pdx = 0; }
  else if (tgt && D.actors[tgt]) { const ox = r2locoAt(D.actors[tgt], t).x; pdx = (ox - lo.x) * fc.f >= 0 ? .6 : -.5; look = pdx > 0 ? .34 : .1; }
  let dart = null; for (const dd of A.darts) { if (dd.t <= t) dart = dd; else break; }
  if (dart && t - dart.t < 1.1 && !tgt) { pdx += dart.x; pdy += dart.y; }
  if (P._look != null) look = P._look;
  if (ex.look) pdx = ex.look;
  const F = { ex, look, pdx, pdy, blink, mouth, t };
  if (A.style === 'object' || A.style === 'bean' || A.style === 'shape') { if (mouth && mouth.stress) { P.sy *= 1.05; P.sx /= 1.05; } }
  const vis = r2visAt(A, t);
  return { A, x: lo.x, f: fc.f, fs: fc.s, pose: P, face: F, vis, post, talk, seg: lo.seg };
}
function r2exprMix(a, b, k) { const o = { ...(k < .5 ? a : b) }; for (const key of ['open', 'bA', 'bY', 'mC', 'mO', 'mW']) o[key] = lerp(a[key] ?? 0, b[key] ?? 0, k); return o; }

// local → world for a point of an actor's skeleton
function r2toWorld(st, p) {
  const P = st.pose, sc = st.A.scale || 1;
  let x = (p[0] - P.rx) * P.sx + P.rx, y = p[1] * P.sy;
  if (P.rot) { const a = P.rot * R2D, px = P.piv || 0; const dx = x - px, dy = y; x = px + dx * Math.cos(a) - dy * Math.sin(a); y = dx * Math.sin(a) + dy * Math.cos(a); }
  return [st.x + x * st.fs * sc, y * sc];
}
function r2actorTf(g, st) {
  const P = st.pose, sc = st.A.scale || 1;
  g.translate(st.x, 0); g.scale(st.fs * sc, sc);
  if (P.rot) { g.translate(P.piv || 0, 0); g.rotate(P.rot * R2D); g.translate(-(P.piv || 0), 0); }
  g.translate(P.rx, 0); g.scale(P.sx, P.sy); g.translate(-P.rx, 0);
}

// ---------- camera evaluation ----------
// framing: vertical frames get tall characters (feet on the R2_GROUNDY line, captions just below, headroom for the top UI);
// the wide shot fits every visible body (lying ones by feet and head) so nobody gets tiny
const R2_ZK = VERT ? 1.55 : 1;                       // close/medium/extreme zoom multiplier per format
const R2_TOPF = VERT ? .15 : .09;                      // headroom fraction above the tallest head
const R2_ZMAX = VERT ? 2.1 : 1.45;
function r2fit(D, sts, on, margin) {
  let lo = Infinity, hi = -Infinity, top = 60;
  on.forEach(id => {
    const s = sts[id]; if (!s) return;
    const k = s.A.scale || 1, hw = (s.A.style === 'object' || s.A.style === 'bean' || s.A.style === 'shape' ? 85 : 48) * k;
    if (Math.abs(s.pose.rot || 0) > 40) { const hd = r2toWorld(s, r2skeleton(s.A, s.pose).head); lo = Math.min(lo, s.x - 30, hd[0] - 60); hi = Math.max(hi, s.x + 30, hd[0] + 60); top = Math.max(top, hd[1] + 70); }
    else { lo = Math.min(lo, s.x - hw); hi = Math.max(hi, s.x + hw); top = Math.max(top, r2headTop(s) + (s.pose.y || 0) * .5 + 10); }
  });
  if (lo > hi) { lo = -150; hi = 150; top = 330; }
  const span = hi - lo + 2 * margin;
  const zw = (W / R2_BASE) / span, zh = ((R2_GROUNDY - R2_TOPF) * H / R2_BASE) / top;
  return { mid: (lo + hi) / 2, z: Math.min(zw, zh), top, lo, hi };
}
function r2shot(D, sts, kind, ids, t, a) {
  const on = (ids && ids.length ? ids : D.order.filter(A => sts[A.id] && sts[A.id].vis).map(A => A.id));
  const one = on.length === 1 && sts[on[0]] ? on[0] : null;
  const hd1 = one && Math.abs(sts[one].pose.rot || 0) > 40 ? r2toWorld(sts[one], r2skeleton(sts[one].A, sts[one].pose).head) : null;
  const top = one ? r2headTop(sts[one]) : 330;
  const F = r2fit(D, sts, on, kind === "wide" || !kind ? 40 : 22), mid = F.mid;
  if (hd1 && (kind === 'close' || kind === 'extreme' || kind === 'medium')) {
    const z = { close: 2.05, extreme: 3.1, medium: 1.45 }[kind] * Math.min(R2_ZK, 1.2), w = kind === 'medium' ? .55 : .9;
    return { x: lerp(sts[one].x, hd1[0], w), y: hd1[1] + (kind === 'medium' ? 70 : 20), zoom: z };
  }
  switch (kind) {
    case 'close': return { x: mid, y: Math.max(140, top - 95), zoom: 2.05 * R2_ZK };
    case 'extreme': return { x: mid, y: Math.max(120, top - 60), zoom: 3.1 * R2_ZK };
    case 'medium': return { x: mid, y: Math.max(150, top - 150), zoom: 1.45 * R2_ZK };
    case 'two': { const z = clamp(F.z * 1.12, .5, R2_ZMAX * 1.15); return { x: mid, y: R2_CY0 / z, zoom: z }; }
    default: { const z = clamp(F.z, .45, R2_ZMAX) * (a && a.amount ? a.amount : 1); return { x: clamp(mid, -600, 600), y: R2_CY0 / z, zoom: z }; }
  }
}
function r2headTop(st) { const B = st.A.body; return st.A.style === 'stick' || st.A.style === 'flat' ? (B.hipH + B.torso + B.neck + 2 * B.headR) * (st.A.scale || 1) : (B.hipH + B.torso + 30) * (st.A.scale || 1); }
function r2camAt(D, t, stAt) {
  // default: wide on the cast with a slow creep-in; smoothed centroid (pure: averages past samples)
  const smoothWide = (tt) => { let x = 0, z = 0, k = 0; for (let j = 0; j < 5; j++) { const s = stAt(Math.max(0, tt - j * .2)); const c = r2shot(D, s, 'wide', null, tt); x += c.x; z += c.zoom; k++; } const c = r2shot(D, stAt(tt), 'wide', null, tt); c.x = x / k; c.zoom = Math.min(c.zoom, z / k); c.y = R2_CY0 / c.zoom; const s0 = stAt(tt), F = r2fit(D, s0, D.order.filter(A => s0[A.id] && s0[A.id].vis).map(A => A.id), 10), hw = R2_HALFW / c.zoom; if (F.hi - F.lo < 2 * hw) c.x = clamp(c.x, F.hi - hw, F.lo + hw); return c; };
  let cam = smoothWide(t); cam.zoom *= 1 + .035 * clamp(t / Math.max(4, D.dur)); cam.rot = 0;
  // vertical: when the whole group only fits small (spread out, someone lying down), cut to the speaker (shot / reverse shot)
  if (VERT && cam.zoom < 1.3 && D.v.autoCut !== false) {
    const L = D.allTalk.filter(l => l.t0 - .05 <= t && t <= l.t1 + .7).sort((p, q) => q.t0 - p.t0)[0];
    if (L) {
      const sts = stAt(L.t0), S = sts[L.who];
      if (S && S.vis) {
        if (Math.abs(S.pose.rot || 0) > 40) { const hd = r2toWorld(S, r2skeleton(S.A, S.pose).head), z = 1.75; cam = { x: lerp(S.x, hd[0], .62), y: R2_CY0 / z, zoom: z, rot: 0 }; }  // lying: head and chest
        else { const F = r2fit(D, sts, [L.who], 70), z = clamp(Math.min(F.z, 1.75), cam.zoom, R2_ZMAX); cam = { x: F.mid, y: R2_CY0 / z, zoom: z, rot: 0 }; }
      }
    }
  }
  let prevC = { ...cam };
  for (const c of D.cams) {
    if (c.t > t) break;
    if (c.auto && D.cams.some(o => !o.auto && o.t <= c.t + c.d && o.t >= c.t - .1)) continue;
    const sts = stAt(t);
    let target;
    switch (c.do) {
      case 'cut': target = r2shot(D, sts, c.shot || 'wide', c.ids, t, c); if (c.x != null && typeof c.x === 'number') target.x = c.x; break;
      case 'close': case 'push_in': target = r2shot(D, sts, c.shot || 'close', c.ids, t, c); break;
      case 'pull_out': target = r2shot(D, sts, 'wide', null, t); break;
      case 'pan_to': target = { ...cam, x: c.ids.length ? r2shot(D, sts, 'medium', c.ids, t).x : (c.x ?? cam.x) }; break;
      case 'follow': target = { ...r2shot(D, sts, 'medium', c.ids, t), zoom: c.amount || 1.3 }; { const s0 = stAt(Math.max(0, t - .3)); const back = r2shot(D, s0, 'medium', c.ids, t); target.x = (target.x * 2 + back.x) / 3; } break;
      case 'whip_to': target = r2shot(D, sts, c.shot || (c.ids.length ? 'medium' : 'wide'), c.ids, t); break;
      case 'snap_zoom': { const b = c.ids.length ? r2shot(D, sts, 'medium', c.ids, t) : cam; target = { ...b, zoom: cam.zoom * (c.amount || 1.5) }; if (c.ids.length) target.y = Math.max(140, r2headTop(sts[c.ids[0]]) - 120); if (c.auto && t > c.t + c.d) target = null; break; }
      case 'zoom': target = { ...cam, zoom: cam.zoom * (c.amount || 1.3) }; break;
      case 'tilt': target = { ...cam, rot: c.deg }; break;
      default: target = null;
    }
    if (!target) continue;
    target.rot = target.rot ?? (c.do === 'tilt' ? c.deg : cam.rot);
    const p = c.d <= 0 ? 1 : (c.do === 'whip_to' || c.do === 'snap_zoom' ? E.outExpo(clamp((t - c.t) / c.d)) : E.inOutCubic(clamp((t - c.t) / c.d)));
    prevC = cam;
    cam = { x: lerp(cam.x, target.x, p), y: lerp(cam.y, target.y, p), zoom: lerp(cam.zoom, target.zoom, p), rot: lerp(cam.rot || 0, target.rot || 0, p), whip: c.do === 'whip_to' && p < 1 ? (target.x - prevC.x) * (1 - p) : 0 };
    if ((c.do === 'push_in' || c.do === 'close' || c.do === 'cut') && (c.shot || (c.do === 'cut' ? 'wide' : 'close')) !== 'wide') cam.zoom *= 1 + .02 * clamp((t - c.t - c.d) / 4);
  }
  // kicks: 7 frames, sign flips every frame
  let sx = 0, sy = 0;
  for (const k of D.kicks) { const f = Math.floor((t - k.t) * 30); const n = k.d ? Math.round(k.d * 30) : 7; if (f >= 0 && f < n) { const amp = 9 * k.k * (1 - f / n); sx += (f % 2 ? -1 : 1) * amp; sy += (f % 2 ? 1 : -1) * amp * .6; } }
  cam.sx = sx; cam.sy = sy; cam.rot = cam.rot || 0;
  return cam;
}

// ---------- overlays ----------
function r2wrap(g, text, maxW) {
  const words = String(text).split(/\s+/).filter(Boolean), lines = []; let cur = '';
  words.forEach(w => { const tst = cur ? cur + ' ' + w : w; if (g.measureText(tst).width > maxW && cur) { lines.push(cur); cur = w; } else cur = tst; });
  if (cur) lines.push(cur);
  return lines;
}
function r2bubble(g, D, l, st, cam, t, slot) {
  const fs = (VERT ? 50 : 40) * (l.loud ? 1.12 : 1);
  g.setTransform(1, 0, 0, 1, 0, 0);
  g.font = `700 ${fs}px ${l.loud ? R2_LOUD : R2_FONT}`;
  const shown = l.think ? l.text.split(/\s+/) : l.words.filter(w => t >= w.s - .05).map(w => w.w);
  const all = l.text.replace(/\*\*/g, '').split(/\s+/).filter(Boolean);
  if (!shown.length && !l.think) return;
  const maxW = W * (VERT ? .68 : .38);
  const linesAll = r2wrap(g, all.join(' '), maxW);
  const lw = Math.max(...linesAll.map(s => g.measureText(s).width)), lh = fs * 1.18;
  const bw = lw + fs * 1.1, bh = linesAll.length * lh + fs * .7;
  const head = r2toWorld(st, [0, r2headTop(st) / (st.A.scale || 1)]);
  const [hx, hy] = r2w2s(cam, head[0], head[1] + 20);
  const topSafe = VERT ? 250 : 90, side = W * (VERT ? .06 : .04);
  let bx = clamp(hx - bw / 2 + (slot % 2 ? 1 : -1) * 0, side, W - side - bw), by = clamp(hy - bh - fs * 1.1 - slot * (bh + 20), topSafe, H * .6);
  const pin = E.outBack(clamp((t - l.t0 + .08) / .22)), pout = 1 - clamp((t - l.t1 - .45) / .2);
  const sc = pin * pout; if (sc <= .01) return;
  const tailX = clamp(hx, bx + fs * .6, bx + bw - fs * .6), tailY = by + bh;
  g.save(); g.translate(tailX, tailY + fs * .6); g.scale(sc, sc); g.rotate((1 - pin) * .15 + Math.sin(t * 2.1 + slot) * .006); g.translate(-tailX, -(tailY + fs * .6));
  g.fillStyle = '#fffdf8'; g.strokeStyle = D.ink; g.lineWidth = VERT ? 6 : 5; g.lineJoin = 'round';
  g.beginPath();
  if (l.loud) { const n = 22, cx = bx + bw / 2, cy = by + bh / 2; for (let i = 0; i <= n; i++) { const a = i / n * 2 * Math.PI, r = i % 2 ? 1 : 1.12; const px = cx + Math.cos(a) * bw * .56 * r, py = cy + Math.sin(a) * bh * .62 * r; i ? g.lineTo(px, py) : g.moveTo(px, py); } }
  else if (l.think) { g.ellipse(bx + bw / 2, by + bh / 2, bw * .56, bh * .62, 0, 0, 2 * Math.PI); }
  else r2rrect(g, bx, by, bw, bh, fs * .7);
  g.fill(); g.stroke();
  if (l.think) { [[.3, .5], [.16, .95]].forEach(([r, k]) => { g.beginPath(); g.arc(lerp(tailX, hx, k), lerp(tailY + 18, hy - 10, k), fs * r, 0, 6.3); g.fill(); g.stroke(); }); }
  else { g.beginPath(); g.moveTo(tailX - fs * .45, tailY - 3); g.quadraticCurveTo(tailX - fs * .1, tailY + fs * .5, hx + (hx < tailX ? -6 : 6) * 0, Math.min(hy - 6, tailY + fs * 1.1)); g.lineTo(tailX + fs * .3, tailY - 3); g.closePath(); g.fill(); g.stroke(); g.fillRect(tailX - fs * .42, tailY - 8, fs * .7, 9); }
  g.fillStyle = D.ink; g.textBaseline = 'top'; g.textAlign = 'left';
  let k = 0;
  linesAll.forEach((line, li) => {
    let x = bx + (bw - g.measureText(line).width) / 2;
    line.split(' ').forEach(w => { const on = k < shown.length; g.globalAlpha = on ? 1 : 0; g.fillText(w, x, by + fs * .36 + li * lh); x += g.measureText(w + ' ').width; k++; });
  });
  g.globalAlpha = 1; g.restore();
}
function r2stickerDraw(g, D, s, t, cam, sts) {
  const u = t - s.t; if (u < 0 || u > s.d + .25) return;
  const pin = E.outBack(clamp(u / .2)), pout = 1 - clamp((u - s.d) / .25), sc = pin * pout;
  let x = s.x, y = s.y;
  const st = s.who && sts[s.who];
  if (st && s.kind === 'impact') { const hd = r2toWorld(st, r2skeleton(st.A, st.pose).head); [x, y] = r2w2s(cam, hd[0] + st.f * 30, hd[1] + 150); }
  else if (st) { const sk = r2skeleton(st.A, st.pose); const hd = st.pose.rot ? r2toWorld(st, sk.head) : r2toWorld(st, [0, r2headTop(st) / (st.A.scale || 1)]); [x, y] = r2w2s(cam, hd[0] + (st.pose.rot ? 0 : 70 * st.f), hd[1] + (st.pose.rot ? 70 : 50)); }
  else if (s.kind === 'later') { x = W / 2; y = H * .3; }
  else { x = typeof x === 'number' ? (x <= 1 ? x * W : x) : W * .5; y = typeof y === 'number' ? (y <= 1 ? y * H : y) : H * .3; }
  const k = (VERT ? 1.25 : 1) * (s.size || 1);
  g.setTransform(1, 0, 0, 1, 0, 0); g.translate(x, y); g.rotate(Math.sin(u * 7 + (s.t * 3)) * .08 * pout); g.scale(sc * k, sc * k);
  g.lineJoin = 'round'; g.lineCap = 'round';
  const ink = D.ink, txt = (str, size, col = '#fff', stroke = ink) => { g.font = `900 ${size}px ${R2_LOUD}`; g.textAlign = 'center'; g.textBaseline = 'middle'; g.lineWidth = size * .2; g.strokeStyle = stroke; g.strokeText(str, 0, 0); g.fillStyle = col; g.fillText(str, 0, 0); };
  switch (s.kind) {
    case '!': case '!!': txt(s.kind, 90, '#ffd23f'); break;
    case '?': case '???': txt(s.kind === '?' ? '?' : '???', 84, '#7cc6fe'); break;
    case 'zzz': { for (let i = 0; i < 3; i++) { const p = ((u * .6 + i / 3) % 1); g.save(); g.translate(p * 50, -p * 90); g.globalAlpha = Math.sin(Math.PI * p); txt('z', 40 + 20 * p, '#fff'); g.restore(); } break; }
    case 'heart': { g.fillStyle = '#e0474c'; g.strokeStyle = ink; g.lineWidth = 5; const r = 26; g.beginPath(); g.moveTo(0, r * .9); g.bezierCurveTo(-r * 2.2, -r * .4, -r * .9, -r * 1.9, 0, -r * .7); g.bezierCurveTo(r * .9, -r * 1.9, r * 2.2, -r * .4, 0, r * .9); g.fill(); g.stroke(); break; }
    case 'anger': { g.strokeStyle = '#d6403a'; g.lineWidth = 9; [[-1, -1], [1, -1], [1, 1], [-1, 1]].forEach(([a, b]) => { g.beginPath(); g.moveTo(a * 8, b * 26); g.quadraticCurveTo(a * 10, b * 10, a * 26, b * 8); g.stroke(); }); break; }
    case 'sweat': { g.fillStyle = '#7cc4f0'; g.strokeStyle = ink; g.lineWidth = 4; for (let i = 0; i < 2; i++) { g.save(); g.translate(i * 30, i * 20 + (u * 40 % 20)); g.beginPath(); g.moveTo(0, -18); g.quadraticCurveTo(13, 6, 0, 12); g.quadraticCurveTo(-13, 6, 0, -18); g.fill(); g.stroke(); g.restore(); } break; }
    case 'stars': { for (let i = 0; i < 4; i++) { const a = u * 4 + i * Math.PI / 2; g.save(); g.translate(Math.cos(a) * 60, Math.sin(a) * 16 - 10); r2star(g, 0, 0, 15, 7, 5, '#ffd23f', ink); g.restore(); } break; }
    case 'impact': { r2star(g, 0, 0, 105, 52, 12, '#ffd23f', ink, u); if (s.text) txt(s.text, 44, '#fff', ink); break; }
    case 'poof': { g.fillStyle = '#f2f2ee'; g.strokeStyle = ink; g.lineWidth = 4; for (let i = 0; i < 7; i++) { const a = i / 7 * 6.28, r = 30 + 40 * clamp(u / .4); g.beginPath(); g.arc(Math.cos(a) * r, Math.sin(a) * r * .7, 26 * (1 - clamp(u / .7)) + 6, 0, 6.3); g.fill(); g.stroke(); } break; }
    case 'haha': txt('HA HA', 48, '#ffd23f'); break;
    case 'rain': { g.fillStyle = '#9aa7b8'; g.strokeStyle = ink; g.lineWidth = 4; g.beginPath(); g.ellipse(0, -60, 70, 30, 0, 0, 6.3); g.fill(); g.stroke(); g.strokeStyle = '#7cc4f0'; for (let i = 0; i < 5; i++) { const yy = ((u * 160 + i * 37) % 70); g.beginPath(); g.moveTo(-40 + i * 20, -30 + yy); g.lineTo(-44 + i * 20, -18 + yy); g.stroke(); } break; }
    case 'squiggle': { g.strokeStyle = '#7fb069'; g.lineWidth = 7; g.beginPath(); for (let i = 0; i <= 20; i++) { const xx = -40 + i * 4, yy = Math.sin(i * 1.3 + u * 10) * 10; i ? g.lineTo(xx, yy) : g.moveTo(xx, yy); } g.stroke(); break; }
    case 'later': { g.rotate(-.04); g.fillStyle = '#ffd23f'; g.strokeStyle = ink; g.lineWidth = 7; r2rrect(g, -330, -70, 660, 140, 16); g.fill(); g.stroke(); g.font = `900 64px ${R2_LOUD}`; g.fillStyle = ink; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText(String(s.text || '1 HOUR LATER').toUpperCase().slice(0, 18), 0, 4); break; }
    case 'arrow': { g.strokeStyle = s.color || '#e4572e'; g.lineWidth = 10; g.beginPath(); g.moveTo(-90, -60); g.quadraticCurveTo(-20, -80, 0, -10); g.stroke(); g.beginPath(); g.moveTo(-20, -24); g.lineTo(0, -6); g.lineTo(14, -30); g.stroke(); if (s.text) { g.translate(-110, -90); txt(String(s.text).slice(0, 18), 40, '#fff'); } break; }
    case 'speed': { g.strokeStyle = ink; g.lineWidth = 5; for (let i = 0; i < 5; i++) { g.beginPath(); g.moveTo(-80, -40 + i * 20); g.lineTo(-20 - (i % 2) * 30, -40 + i * 20); g.stroke(); } break; }
    default: txt(String(s.text || s.kind).slice(0, 24), 56, s.color || '#fff');
  }
  g.setTransform(1, 0, 0, 1, 0, 0);
}
function r2star(g, x, y, R, r, n, fill, ink, u = 0) {
  g.beginPath(); for (let i = 0; i <= 2 * n; i++) { const a = i * Math.PI / n + u * .4, rr = i % 2 ? r : R * (1 + .08 * Math.sin(i * 3.7)); const px = x + Math.cos(a) * rr, py = y + Math.sin(a) * rr; i ? g.lineTo(px, py) : g.moveTo(px, py); }
  g.closePath(); g.fillStyle = fill; g.fill(); g.strokeStyle = ink; g.lineWidth = Math.max(3, R * .06); g.stroke();
}
function r2textCard(g, D, x, t) {
  const u = t - x.t; if (u < 0 || u > x.d + .25) return;
  const pin = E.outBack(clamp(u / .25)), pout = 1 - clamp((u - x.d) / .25);
  const fs = (VERT ? 64 : 52) * (x.size || 1);
  g.setTransform(1, 0, 0, 1, 0, 0);
  g.font = `900 ${fs}px ${R2_LOUD}`;
  const lines = r2wrap(g, x.text, W * (VERT ? .8 : .6));
  const y0 = x.pos === 'top' ? (VERT ? 330 : 120) : x.pos === 'bottom' ? H * .78 : H * .38;
  g.translate(W / 2, y0); g.scale(pin, pin); g.rotate(Math.sin(u * 3) * .012 * pout); g.globalAlpha = pout;
  g.textAlign = 'center'; g.textBaseline = 'middle'; g.lineJoin = 'round';
  lines.forEach((l, i) => { const yy = (i - (lines.length - 1) / 2) * fs * 1.12; g.lineWidth = fs * .22; g.strokeStyle = D.ink; g.strokeText(l, 0, yy); g.fillStyle = x.color || '#fff'; g.fillText(l, 0, yy); });
  g.globalAlpha = 1; g.setTransform(1, 0, 0, 1, 0, 0);
}

// ---------- render one frame ----------
function r2render(g, D, lt, opts = {}) {
  const tc = r2warp(D, lt);
  const fpsA = D.v.fps ?? D.v.frameRate ?? 15;                                  // characters animate "on twos" by default
  const tq = fpsA && fpsA < 30 ? Math.floor(tc * fpsA + 1e-6) / fpsA : tc;
  const cache = new Map();
  const loopK = D.loopTail ? r2sm((lt - (D.dur - D.loopTail)) / D.loopTail) : 0;
  const stAt = (tt) => {
    const key = Math.round(tt * 1000); if (cache.has(key)) return cache.get(key);
    const out = {};
    D.order.forEach(A => { out[A.id] = r2actorAt(D, A, tt, { tq: tt }); });
    if (loopK > 0 && tt === tq) D.order.forEach(A => { const s0 = r2actorAt(D, A, 0); const s = out[A.id]; s.x = lerp(s.x, s0.x, loopK); s.pose = r2mix(s.pose, s0.pose, loopK); if (loopK > .5) { s.f = s0.f; s.fs = s0.fs; s.vis = s0.vis; s.face = s0.face; } });
    cache.set(key, out); return out;
  };
  const sts = stAt(tq);
  let cam = r2camAt(D, lt, (tt) => stAt(Math.abs(tt - lt) < 1e-6 ? tq : (fpsA < 30 ? Math.floor(r2warp(D, tt) * fpsA + 1e-6) / fpsA : r2warp(D, tt))));
  if (loopK > 0) { const c0 = r2camAt(D, 0, tt => stAt(0)); cam = { ...cam, x: lerp(cam.x, c0.x, loopK), y: lerp(cam.y, c0.y, loopK), zoom: lerp(cam.zoom, c0.zoom, loopK), rot: lerp(cam.rot, c0.rot, loopK) }; }
  D.camNow = cam;
  r2drawSet(g, D, cam, lt);
  // dust puffs
  r2camTf(g, cam, 1);
  D.dust.forEach(d => { const u = (tc - d.t) / .45; if (u < 0 || u > 1) return; g.fillStyle = 'rgba(235,228,214,' + (.9 * (1 - u)) + ')'; g.strokeStyle = 'rgba(31,28,26,' + (.6 * (1 - u)) + ')'; g.lineWidth = 3; for (let i = 0; i < 4; i++) { const sx = (d.dir || (i % 2 ? 1 : -1)) * (14 + 50 * u) * (i + 1) / 3; g.beginPath(); g.arc(d.x + sx, 10 + 12 * u * (i % 2), 10 + 14 * u, 0, 6.3); g.fill(); g.stroke(); } });
  // props on the ground / flying
  const held = {};
  Object.values(D.props).forEach(p => {
    let s = null, i0 = -1; p.segs.forEach((q, i) => { if (q.t <= tc) { s = q; i0 = i; } });
    if (!s) return;
    if (s.mode === 'held') { (held[s.who] = held[s.who] || []).push({ kind: p.kind, color: p.color, text: p.text, hand: s.hand }); return; }
    let x = s.x ?? 0, y = s.y ?? 0, rot = 0;
    if (s.mode === 'fly') {
      const src = sts[s.who] ? stAt(r2warp(D, s.t))[s.who] : null;
      const from = src ? r2toWorld(src, r2skeleton(src.A, src.pose).hF) : [0, 200];
      const dstSt = s.to ? stAt(Math.min(tc, s.t1))[s.to] : null;
      const to = dstSt ? r2toWorld(dstSt, [0, r2headTop(dstSt) / (dstSt.A.scale || 1) - 40]) : [s.tx ?? from[0] + 300, 10];
      const u = clamp((tc - s.t) / (s.t1 - s.t));
      x = lerp(from[0], to[0], u); y = lerp(from[1], to[1], u) + 140 * 4 * u * (1 - u); rot = u * 360 * (s.spin || 2);
      if (u > .02 && u < .98) { r2camTf(g, cam, 1); g.strokeStyle = 'rgba(31,28,26,.35)'; g.lineWidth = 4; g.setLineDash([10, 14]); g.beginPath(); for (let k = 0; k <= 8; k++) { const uu = Math.max(0, u - .25) + (u - Math.max(0, u - .25)) * k / 8; const xx = lerp(from[0], to[0], uu), yy = lerp(from[1], to[1], uu) + 140 * 4 * uu * (1 - uu); k ? g.lineTo(xx, yy) : g.moveTo(xx, yy); } g.stroke(); g.setLineDash([]); }
    } else if (s.mode === 'fall' || s.mode === 'bounce') {
      const u = clamp((tc - s.t) / .7), b = Math.abs(Math.sin(Math.PI * 2.2 * u)) * (1 - u);
      let x0 = s.x ?? 0, y0 = s.mode === 'fall' ? 120 : 0;
      if (s.hitWho) { const hs = stAt(s.t)[s.hitWho]; if (hs) { const hp = r2toWorld(hs, [0, r2headTop(hs) / (hs.A.scale || 1) - 40]); x0 = hp[0]; y0 = hp[1]; } }  // rebound from where it hit
      x = x0 + (s.dir || 1) * 70 * E.outCubic(u); y = y0 * (1 - u) * (1 - u) + 60 * b * (s.hitWho ? .6 : 1); rot = (s.dir || 1) * -200 * E.outCubic(u);
    } else if (s.mode === 'gone') return;
    r2camTf(g, cam, 1); g.translate(x, y); g.rotate(-rot * R2D); (R2_PROPS[p.kind] || R2_PROPS.ball)(g, { ink: D.ink, acc: p.color, text: p.text });
  });
  // characters (back to front by z)
  const boilF = Math.floor(lt * 12);
  D.order.slice().sort((a, b) => a.z - b.z).forEach(A => {
    const st = sts[A.id]; if (!st.vis) return;
    st.boilF = boilF; st.held = held[A.id];
    // smears: ghost the front arm/leg when it moves more than ~45 units in a frame
    st.smear = null;
    const busy = A.clips.some(C => tc >= C.t0 && tc <= C.t1) || A.gest.some(G2 => tc >= G2.t0 && tc <= G2.t0 + .5);
    if (busy && !opts.noSmear) {
      const prev = [1, 2].map(k => stAt(Math.max(0, tq - k / (fpsA || 30)))[A.id]);
      const sk = r2skeleton(A, st.pose);
      const pts = prev.map(ps => { const s2 = r2skeleton(A, ps.pose); return { s2, dh: Math.hypot(s2.hF[0] - sk.hF[0], s2.hF[1] - sk.hF[1]), df: Math.hypot(s2.fF[0] - sk.fF[0], s2.fF[1] - sk.fF[1]) }; });
      if (pts[0].dh > 45 || pts[0].df > 45) st.smear = pts.map((q, k) => ({ a: .22 - k * .08, pts: q.dh >= q.df ? [q.s2.shF[0], q.s2.shF[1], q.s2.eF[0], q.s2.eF[1], q.s2.hF[0], q.s2.hF[1]] : [q.s2.hip[0], q.s2.hip[1], q.s2.kF[0], q.s2.kF[1], q.s2.fF[0], q.s2.fF[1]] }));
    }
    r2camTf(g, cam, 1);
    // contact shadow
    g.fillStyle = 'rgba(0,0,0,.10)'; g.beginPath(); g.ellipse(st.x, 2, 46 * (A.scale || 1) * (1 - clamp(st.pose.ry / 300)), 8, 0, 0, 6.3); g.fill();
    // run speed lines
    if (st.seg && st.seg.gait === 'run') { const d = Math.sign(st.seg.x1 - st.seg.x0); g.strokeStyle = 'rgba(31,28,26,.45)'; g.lineWidth = 4; for (let i = 0; i < 4; i++) { const y = 80 + i * 55 + (boilF % 2) * 6, x0 = st.x - d * (70 + (i % 2) * 20); g.beginPath(); g.moveTo(x0, y); g.lineTo(x0 - d * (90 + 30 * ((i + boilF) % 3)), y); g.stroke(); } }
    g.save(); r2actorTf(g, st); r2drawActor(g, A, st, { boil: D.v.boil ?? .9 }); g.restore();
  });
  r2drawFg(g, D, cam, lt);
  // whip-pan smear: repeat the frame shifted along the pan
  if (Math.abs(cam.whip || 0) > 5) {
    const off = clamp(cam.whip * R2_BASE * cam.zoom * .08, -140, 140);
    if (!D.tmp) { D.tmp = document.createElement('canvas'); D.tmp.width = W; D.tmp.height = H; }
    const tg = D.tmp.getContext('2d'); tg.setTransform(1, 0, 0, 1, 0, 0); tg.clearRect(0, 0, W, H); tg.drawImage(g.canvas, 0, 0);
    g.setTransform(1, 0, 0, 1, 0, 0); for (let k = 1; k <= 4; k++) { g.globalAlpha = .22; g.drawImage(D.tmp, -off * k / 4, 0); } g.globalAlpha = 1;
  }
  // overlays: bubbles, stickers, text cards
  const active = D.allTalk.filter(l => l.bubble && lt >= l.t0 - .1 && lt <= l.t1 + .7);
  active.forEach((l, i) => { const st = sts[l.who]; if (st && st.vis) r2bubble(g, D, l, st, cam, lt, i); });
  D.stickers.forEach(s => r2stickerDraw(g, D, s, lt, cam, sts));
  D.texts.forEach(x => r2textCard(g, D, x, lt));
  // impact frames: 1 inverted frame, then 1 white flash with burst lines
  for (const f of D.flashes) {
    const k = Math.floor((lt - f.t) * 30 + 1e-6);
    if (k === 0) { g.setTransform(1, 0, 0, 1, 0, 0); g.globalCompositeOperation = 'difference'; g.fillStyle = '#fff'; g.fillRect(0, 0, W, H); g.globalCompositeOperation = 'source-over'; }
    else if (k === 1) { g.setTransform(1, 0, 0, 1, 0, 0); g.fillStyle = 'rgba(255,255,255,.55)'; g.fillRect(0, 0, W, H); const im = D.impacts.find(m => Math.abs(m.t - f.t) < .05); if (im && sts[im.who]) { const si = sts[im.who], hw = Math.abs(si.pose.rot || 0) > 40 ? r2toWorld(si, r2skeleton(si.A, si.pose).head) : [si.x, 230]; const [x, y] = r2w2s(cam, hw[0], hw[1]); g.strokeStyle = D.ink; g.lineWidth = 6; for (let i = 0; i < 16; i++) { const a = i / 16 * 6.283, r0 = 140, r1 = 140 + 90 + (i % 3) * 50; g.beginPath(); g.moveTo(x + Math.cos(a) * r0, y + Math.sin(a) * r0); g.lineTo(x + Math.cos(a) * r1, y + Math.sin(a) * r1); g.stroke(); } } }
  }
}

// ---------- the visual ----------
const R2_SCENES = [];  // compiled scenes (for SFX export)
S.rig2d = (root, v, sc, ctx) => {
  root.classList.add('full');
  const cv = h('canvas', 'rig2d-cv', root); cv.width = W; cv.height = H;
  const g = cv.getContext('2d', { willReadFrequently: false });
  let prevD = null;
  if (v.continue || v.carry) { const j = ctx.id - 1, ps = SCN[j]; if (ps && (ps.spec.visual || {}).type === 'rig2d') { if (!R2_SCENES[j]) { if (!ps.built) build(ps); } prevD = R2_SCENES[j] || null; } }
  const D = r2compile(v, sc, ctx, prevD);
  const isLast = ctx.id === SCN.length - 1, isFirst = ctx.id === 0;
  if (SPEC.loop && isLast && isFirst) D.loopTail = Math.min(.8, sc.dur * .2);
  R2_SCENES[ctx.id] = D;
  return lt => { live(0, sc.dur + 2); r2render(g, D, lt); };
};
