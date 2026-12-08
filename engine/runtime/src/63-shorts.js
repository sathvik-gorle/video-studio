// ---------- shorts chrome: speaker-tinted and word-pop captions, captionY, safe-zone overlay, loop tail, SFX export ----------
// Called from the engine: capDecorate() after each caption update, loopTail() after the scenes are placed.
function r2castColors(v) {
  const castIn = v.cast || v.characters || v.actors || [];
  const arr = Array.isArray(castIn) ? castIn : Object.entries(castIn).map(([id, c]) => ({ id, ...c }));
  const out = {};
  arr.forEach((c0, i) => { const c = typeof c0 === 'string' ? { id: c0 } : c0; const id = String(c.id || c.name || 'a' + i); out[id] = { color: c.captionColor || c.color || R2_PAL[(i + (r2hash(id) % 3)) % R2_PAL.length], name: c.name || id }; });
  return out;
}
let SPK = null;
function speakerWindows() {
  if (SPK) return SPK;
  SPK = [];
  SCN.forEach(s => {
    const v = s.spec.visual || {};
    if (v.type === 'rig2d') {
      const cols = r2castColors(v);
      r2lines(v, s.sc).forEach(l => { if (!l.m) return; const c = cols[l.who] || Object.values(cols).find(x => x.name === l.who); if (c) SPK.push({ s: s.a + l.m.words[0].s - .05, e: s.a + l.m.words[l.m.words.length - 1].e + .05, color: c.color, name: c.name }); });
    } else if (v.type === 'chat') {
      const words = r2sceneWords(s.sc); let from = 0;
      (v.messages || v.thread || []).forEach((m0, i) => {
        const m = typeof m0 === 'string' ? { from: i % 2 ? 'me' : 'them', text: m0 } : m0;
        const q = r2matchLine(String(m.text ?? ''), words, from); if (!q) return; from = q.i1;
        const me = /^(me|you|self|i|right)$/i.test(String(m.from ?? 'them'));
        SPK.push({ s: s.a + q.words[0].s - .05, e: s.a + q.words[q.words.length - 1].e + .05, color: me ? cssCol(v.accent, '#ff6b4a') : '#ffffff', name: me ? 'me' : (v.contact || 'them') });
      });
    }
    if (s.spec.speaker) { const c = s.spec.speakerColor || '#ffd23f'; SPK.push({ s: s.a, e: s.b, color: c, name: s.spec.speaker }); }
  });
  return SPK;
}
function capDecorate(el, c, t) {
  if (!el.__init) {
    el.__init = true;
    const cy = SPEC.captionY;
    if (cy != null) { const y = cy <= 1 ? cy * H : cy * H / (VERT ? 1920 : 1080); el.style.bottom = 'auto'; el.style.top = y + 'px'; el.style.transform = 'translateY(-50%)'; }
  }
  // scenes can opt out of captions; chat scenes are off by default (the bubbles already show the words): "captions": true turns them on
  const sc0 = SCN[sceneAt(t)];
  const v0 = sc0 ? sc0.spec.visual || {} : {};
  if (sc0 && (v0.captions === false || sc0.spec.captions === false || (v0.type === 'chat' && v0.captions !== true && sc0.spec.captions !== true))) { setOp(el, 0); return; }
  const spk = SPEC.speakerCaptions === false ? null : speakerWindows().find(w => c.start >= w.s && c.start <= w.e);
  const col = spk ? spk.color : '';
  if (el.__spk !== col) { el.__spk = col; if (col) el.style.setProperty('--spk', col); else el.style.removeProperty('--spk'); el.classList.toggle('has-spk', !!col); }
  if (capStyle === 'pop' || capStyle === 'speaker' || capStyle === 'word') {
    const sp = el.__spans;
    let cur = -1;
    c.words.forEach((w, i) => {
      const on = step(t, w.s - .03), now = on && !step(t, w.e);
      if (on) cur = i;
      const s = sp[i]; if (!s) return;
      s.classList.toggle('on', on); s.classList.toggle('now', now);
      if (capStyle === 'word') return;
      const p = P(t, w.s - .03, .16);
      setOp(s, capStyle === 'speaker' ? (on ? 1 : .35) : (on ? 1 : 0));
      setTf(s, on && p < 1 ? `scale(${lerp(.55, 1, E.outBack(p)).toFixed(4)}) translateY(${((1 - p) * 10).toFixed(2)}px)` : 'none');
    });
    if (capStyle === 'word') sp.forEach((s, i) => { s.style.display = i === Math.max(0, cur) ? '' : 'none'; if (i === cur) { const p = P(t, c.words[i].s - .03, .14); setTf(s, p < 1 ? `scale(${lerp(.6, 1, E.outBack(p)).toFixed(4)})` : 'none'); } });
    setTf(el.firstChild, 'none');
  }
}

// ---------- safe-zone overlay (preview aid: "safeZone": true | "reels" | "shorts" | "tiktok") ----------
(function safeZoneOverlay() {
  const z = SPEC.safeZone ?? SPEC.safeZones;
  if (!z || !VERT) return;
  const k = H / 1920, kx = W / 1080;
  const Z = { all: { top: 220, bottom: 420, right: 160, rightFrom: 900 }, reels: { top: 210, bottom: 310, right: 140, rightFrom: 1000 }, shorts: { top: 200, bottom: 360, right: 130, rightFrom: 950 }, tiktok: { top: 160, bottom: 480, right: 150, rightFrom: 850 } }[z === true ? 'all' : z] || null;
  if (!Z) return;
  const box = h('div', 'safe-zone', stage);
  const blk = (css, lab) => { const d = h('div', 'sz-blk', box, lab ? `<span>${esc(lab)}</span>` : ''); Object.assign(d.style, css); };
  blk({ left: 0, right: 0, top: 0, height: Z.top * k + 'px' }, 'top UI');
  blk({ left: 0, right: 0, bottom: 0, height: Z.bottom * k + 'px' }, 'caption / account UI');
  blk({ right: 0, width: Z.right * kx + 'px', top: Z.rightFrom * k + 'px', bottom: Z.bottom * k + 'px' }, '');
  const band = h('div', 'sz-band', box, '<span>caption band</span>'); band.style.top = 1280 * k + 'px'; band.style.height = 200 * k + 'px';
})();

// rig2d/chat shorts end on a cut (no fade-out): research 6c rule 3
const END_CUT = SPEC.end === 'cut' || (SPEC.end !== 'fade' && ['rig2d', 'chat', 'scene3d'].includes(((SPEC.scenes || [])[(SPEC.scenes || []).length - 1]?.visual || {}).type));

// ---------- loop: the last 0.4 s cross-dissolves into frame 0 (multi-scene videos; one-scene rig2d loops blend poses) ----------
function loopTail(t) {
  if (!SPEC.loop || SCN.length < 2 || !VIDEO_END) return;
  const d = SPEC.loopFade ?? .4, a = LOCAL_TOTAL - d, s = SCN[0];
  if (!step(t, a)) return;
  if (!s.built) build(s);
  const B = s.built;
  if (!B.shown) { B.el.style.display = 'block'; B.shown = true; SHOWN.add(s); }
  setOp(B.el, E.inOutSine(P(t, a, d))); B.el.style.zIndex = 3; setTf(B.el, 'none');
  REC_OFF = s.a; try { B.upd(0); } catch (e) { } REC_OFF = 0;
}

// ---------- SFX export: every auto sound event of rig2d/chat scenes, on the video clock (read by engine/sfx.py) ----------
window.__sfxEvents = () => {
  const out = [];
  SCN.forEach(s => {
    const v = s.spec.visual || {};
    if (v.type !== 'rig2d' && v.type !== 'chat') return;
    if (!s.built) build(s);
    const D = (v.type === 'rig2d' ? R2_SCENES : CHAT_SCENES)[s.i];
    if (D) D.sfx.forEach(e => { if (e.t <= s.sc.dur + .05) out.push({ ...e, t: +(s.a + OFFSET + e.t).toFixed(4), scene: s.i }); });
    if (D && D.flashes) D.flashes.forEach(f => out.push({ t: +(s.a + OFFSET + f.t).toFixed(4), name: '_impact', scene: s.i }));
  });
  return out;
};
