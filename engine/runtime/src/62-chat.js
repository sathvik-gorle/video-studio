// ---------- chat: a phone text-message story (original UI: no real app's branding) ----------
// Messages type in on cue (typing dots for "them", the input bar types for "me"), reactions pop on, read receipts,
// notification banners slide down, and the thread scrolls as it grows. Static between events (fast to render).
const CHAT_SCENES = [];
const CHAT_PAL = { light: { bg: '#f3efe8', them: '#ffffff', themFg: '#1d1b19', me: '#ff6b4a', meFg: '#ffffff', head: '#fbf9f5', line: '#e2dcd2', sub: '#8a8378', bar: '#ffffff' },
  dark: { bg: '#16171b', them: '#2a2c33', themFg: '#f2f1ee', me: '#ff6b4a', meFg: '#ffffff', head: '#1d1e23', line: '#2e3037', sub: '#8d8f98', bar: '#22242a' } };
const CHAT_GROUPC = ['#2e86ab', '#a23b72', '#5c9e4f', '#ef8354', '#7d5ba6'];
const cssCol = (c, d) => /^(#[0-9a-f]{3,8}|[a-z]{3,20})$/i.test(String(c || '').trim()) ? String(c).trim() : d;
S.chat = (root, v, sc, ctx) => {
  root.classList.add('full');
  const mode = v.mode === 'dark' || v.dark ? 'dark' : 'light', C = { ...CHAT_PAL[mode] };
  Object.entries(v.colors || {}).forEach(([k, c]) => { if (C[k]) C[k] = cssCol(c, C[k]); });
  if (v.accent) C.me = cssCol(v.accent, C.me);
  const wrap = h('div', 'chat-wrap' + (v.frame === false ? ' bare' : ''), root);
  const phone = h('div', 'chat-phone', wrap);
  phone.style.setProperty('--c-bg', C.bg); phone.style.setProperty('--c-them', C.them); phone.style.setProperty('--c-them-fg', C.themFg);
  phone.style.setProperty('--c-me', C.me); phone.style.setProperty('--c-me-fg', C.meFg); phone.style.setProperty('--c-head', C.head);
  phone.style.setProperty('--c-line', C.line); phone.style.setProperty('--c-sub', C.sub); phone.style.setProperty('--c-bar', C.bar);
  const screen = h('div', 'chat-screen', phone);
  const status = h('div', 'chat-status', screen, `<span>${esc(v.time || '9:41')}</span><span class="cs-r"><i class="cs-sig"></i><i class="cs-bat"></i></span>`);
  const name = v.contact || v.name || v.title || 'Unknown';
  const head = h('div', 'chat-head', screen);
  const avc = cssCol(v.avatarColor, CHAT_GROUPC[r2hash(name) % CHAT_GROUPC.length]);
  head.innerHTML = `<span class="ch-back">‹</span><span class="ch-av" style="background:${esc(avc)}">${esc(String(v.avatar || name).trim().slice(0, 2).toUpperCase().replace(/^(.).*$/, '$1'))}</span><span class="ch-who"><b>${esc(name)}</b><small class="ch-st">${esc(v.status || 'online')}</small></span><span class="ch-ic"><i></i><i></i></span>`;
  const stEl = head.querySelector('.ch-st');
  const view = h('div', 'chat-view', screen);
  const list = h('div', 'chat-list', view);
  if (v.day !== false) h('div', 'chat-day', list, esc(v.day || 'Today'));
  const bar = h('div', 'chat-bar', screen);
  const input = h('div', 'chat-input', bar); const inTxt = h('span', 'ci-t', input); const caret = h('i', 'ci-caret', input); const ph = h('span', 'ci-ph', input, esc(v.placeholder || 'Message'));
  const send = h('div', 'chat-send', bar, '<span>➤</span>');
  // messages + timing
  const words = r2sceneWords(sc);
  let from = 0, tcur = v.start ?? .35;
  const msgs = (v.messages || v.thread || []).map((m0, i) => {
    const m = typeof m0 === 'string' ? { from: i % 2 ? 'me' : 'them', text: m0 } : { ...m0 };
    m.who = String(m.from ?? m.who ?? m.sender ?? 'them');
    m.me = /^(me|you|self|i|right)$/i.test(m.who) || m.who === v.me;
    m.text = String(m.text ?? m.msg ?? m.message ?? '');
    const voiced = r2matchLine(m.text, words, from);
    let t = null;
    if (typeof m.at === 'number') t = m.at;
    else if (m.cue && sc.cues && sc.cues[m.cue] != null) t = sc.cues[m.cue];
    else if (m.cue) { const q = r2matchLine(m.cue, words, 0); if (q) t = q.words[0].s; }
    else if (voiced) { t = voiced.words[0].s; from = voiced.i1; }
    const typing = m.typing ?? (m.me ? clamp(m.text.length / 17, .5, 2.4) : clamp(.55 + m.text.length * .022, .6, 2.2));
    if (t == null) t = tcur + typing + (m.pause ?? m.delay ?? 0);
    m.t = t; m.tt = Math.max(0, t - typing); m.typing = typing;
    tcur = t + (m.gap ?? .45);
    return m;
  });
  const els = msgs.map((m, i) => {
    const row = h('div', 'chat-row ' + (m.me ? 'me' : 'them'), list);
    const group = v.group && !m.me && (i === 0 || msgs[i - 1].who !== m.who);
    if (group) h('div', 'chat-name', row, esc(m.who)).style.color = CHAT_GROUPC[r2hash(m.who) % CHAT_GROUPC.length];
    const big = /^\p{Extended_Pictographic}{1,3}$/u.test(m.text.replace(/\s/g, ''));
    const b = h('div', 'chat-b' + (big ? ' big' : ''), row);
    const tx = h('span', 'cb-t', b, rich(m.text));
    let un = null;
    if (m.unsend != null) { un = h('span', 'cb-un', b, esc(m.unsendText || 'message unsent')); }
    let rx = null; if (m.reaction || m.react) rx = h('span', 'cb-rx', b, esc(m.reaction || m.react));
    const rd = m.read ? h('div', 'chat-read', row, esc(m.read === true ? 'Read' : m.read)) : null;
    return { row, b, tx, un, rx, rd, m };
  });
  const typ = h('div', 'chat-row them typing', list); const typB = h('div', 'chat-b dots', typ, '<i></i><i></i><i></i>');
  const notes = (v.notifications || v.banners || []).map((n0, i) => {
    const n = typeof n0 === 'string' ? { text: n0 } : n0;
    const el = h('div', 'chat-note', phone, `<span class="cn-ic" style="background:${esc(cssCol(n.color, '#5c9e4f'))}">${esc(String(n.icon || n.app || '•').slice(0, 2))}</span><span class="cn-b"><b>${esc(n.title || n.app || 'New message')}</b><span>${rich(n.text || '')}</span></span><small>${esc(n.when || 'now')}</small>`);
    const t = typeof n.at === 'number' ? n.at : (n.cue && sc.cues && sc.cues[n.cue] != null ? sc.cues[n.cue] : (n.after != null && msgs[n.after] ? msgs[n.after].t + .5 : .4 + i * 2));
    return { el, t, d: n.dur ?? 2.6 };
  });
  // geometry after layout
  let rows = [], viewH = 1, typH = 0;
  ctx.layout(() => {
    viewH = view.clientHeight;
    const base = list.getBoundingClientRect().top;
    rows = els.map(e => { const r = e.row.getBoundingClientRect(); return { top: r.top - base, bot: r.bottom - base }; });
    typH = typ.getBoundingClientRect().height;
  });
  const sfx = [];
  msgs.forEach((m, i) => {
    sfx.push({ t: m.t, name: m.me ? 'blip_send' : 'blip_receive', gain: .7 });
    if (m.me && m.typing > .3) sfx.push({ t: m.tt, name: 'typing', gain: .35, dur: m.typing });
    if (m.reaction || m.react) sfx.push({ t: m.reactAt ?? m.t + 1.1, name: 'pop', gain: .5 });
    if (m.sfx) sfx.push({ t: m.t, name: m.sfx, gain: 1 });
  });
  notes.forEach(n => sfx.push({ t: n.t, name: 'notification_ding', gain: .7 }));
  CHAT_SCENES[ctx.id] = { sfx, msgs };
  const zoomI = msgs.findIndex(m => m.zoom || m.twist);
  return lt => {
    // which message is showing, and the scroll position (eased between targets)
    let k = -1; msgs.forEach((m, i) => { if (step(lt, m.t)) k = i; });
    const nx = msgs[k + 1];
    const typingThem = nx && !nx.me && step(lt, nx.tt) && !step(lt, nx.t);
    const typingMe = nx && nx.me && step(lt, nx.tt) && !step(lt, nx.t);
    if (typingThem || (nx && step(lt, nx.tt) && !step(lt, nx.t))) live(nx.tt, nx.t);
    els.forEach((e, i) => {
      const m = e.m, p = E.outBack(P(lt, m.t, .26));
      e.row.style.visibility = i <= k ? 'visible' : 'hidden';
      setOp(e.row, i <= k ? clamp(p * 1.6) : 0);
      setTf(e.b, i <= k && p < 1 ? `scale(${lerp(.55, 1, p).toFixed(4)})` : 'none');
      if (e.rx) { const q = E.outBack(P(lt, m.reactAt ?? m.t + 1.1, .3)); setOp(e.rx, q > 0 ? 1 : 0); setTf(e.rx, `scale(${q.toFixed(3)})`); }
      if (e.rd) setOp(e.rd, P(lt, m.readAt ?? m.t + .9, .2));
      if (e.un) { const u = step(lt, m.unsend); e.tx.style.display = u ? 'none' : ''; e.un.style.display = u ? '' : 'none'; e.b.classList.toggle('gone', u); }
    });
    // typing dots
    setOp(typ, typingThem ? 1 : 0);
    if (typingThem) { typ.style.top = (rows[k + 1] ? rows[k + 1].top : 0) + 'px'; [...typB.children].forEach((d, j) => setTf(d, `translateY(${(-7 * Math.max(0, Math.sin((lt - nx.tt) * 9 - j * .9))).toFixed(2)}px)`)); }
    stEl.textContent = typingThem ? 'typing…' : (v.status || 'online');
    // input bar typing for "me"
    if (typingMe) { const n = Math.floor(nx.text.length * clamp((lt - nx.tt) / Math.max(.1, nx.typing - .15))); mono('chatin' + ctx.id, n, nx.tt + (n + 1) / nx.text.length * Math.max(.1, nx.typing - .15)); inTxt.textContent = nx.text.slice(0, n); ph.style.display = n ? 'none' : ''; setOp(caret, 1); send.classList.toggle('on', n > 0); }
    else { inTxt.textContent = ''; ph.style.display = ''; setOp(caret, 0); send.classList.remove('on'); }
    // scroll
    let y = 0;
    const tgt = j => { if (j < 0 || !rows[j]) return 0; return Math.max(0, rows[j].bot - viewH + 24); };
    if (rows.length) {
      const yPrev = tgt(k - 1), yNow = tgt(k);
      y = k < 0 ? 0 : lerp(yPrev, yNow, E.outCubic(P(lt, msgs[k].t, .3)));
      if (typingThem && rows[k + 1]) y = Math.max(y, lerp(y, Math.max(0, rows[k + 1].top + typH - viewH + 24), E.outCubic(P(lt, nx.tt, .25))));
    }
    setTf(list, `translateY(${(-y).toFixed(1)}px)`);
    // banners
    notes.forEach(n => { const a = E.outBack(P(lt, n.t, .35)), b = E.inOutCubic(P(lt, n.t + n.d, .3)); const p = a * (1 - b); setOp(n.el, p > 0 ? 1 : 0); setTf(n.el, `translateY(${((p - 1) * 140).toFixed(1)}%)`); });
    // push in on the twist
    if (zoomI >= 0) { const m = msgs[zoomI], p = E.inOutCubic(P(lt, m.t + .15, .6)); setTf(phone, p > 0 ? `scale(${lerp(1, 1.16, p).toFixed(4)})` : 'none'); }
  };
};
