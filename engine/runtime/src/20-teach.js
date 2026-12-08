// ---------- teaching visuals ----------

// Step-by-step math. Lines appear on cue; \term{id}{...} parts fly from the previous line into the next.
S.derivation = (root, v, sc, ctx) => {
  const hd = header(root, v);
  const lines = (v.lines || v.steps || []).map(l => typeof l === 'string' ? { tex: l } : l);
  const mode = v.mode === 'replace' ? 'replace' : 'stack';
  // the alignment point is the first top-level '&': not escaped (\&), not inside {…} or \begin{…}…\end{…} (matrices, cases)
  const ampAt = src => {
    let depth = 0, env = 0;
    for (let i = 0; i < src.length; i++) {
      const c = src[i];
      if (c === '\\') { const m = /^\\(begin|end)\b/.exec(src.slice(i)); if (m) env += m[1] === 'begin' ? 1 : -1; i++; continue; }
      if (c === '{') depth++; else if (c === '}') depth--;
      else if (c === '&' && depth === 0 && env <= 0) return i;
    }
    return -1;
  };
  const aligned = mode === 'stack' && lines.some(l => ampAt(String(l.tex || '')) >= 0);
  const hasNotes = lines.some(l => l.note || l.why);
  const box = h('div', `deriv ${mode}${aligned ? ' aligned' : ''}${hasNotes ? ' notes' : ''}${lines.length > 5 ? ' dense' : ''}`, root);
  const grid = h('div', 'dv-grid', box);
  const times = revealTimes(lines, sc, { lead: .5 });
  const D = s => tex('\\displaystyle ' + s, false);
  const rows = lines.map((l, k) => {
    const src = String(l.tex || '');
    const parts = [];
    if (aligned) {
      const i = ampAt(src);
      parts.push(h('div', 'dv-l dv-m', grid, i >= 0 ? D(src.slice(0, i)) : ''));
      parts.push(h('div', 'dv-r dv-m', grid, D(i >= 0 ? src.slice(i + 1) : src)));
    } else parts.push(h('div', 'dv-c dv-m', grid, D(src)));
    const note = hasNotes ? h('div', 'dv-note', grid, rich(l.note || l.why || '')) : null;
    if (mode === 'replace') parts.forEach(p => p.style.gridArea = '1 / 1');
    if (mode === 'replace' && note) note.style.gridArea = '2 / 1';
    const terms = {};
    parts.forEach(p => p.querySelectorAll('.tm').forEach(e => { const id = [...e.classList].find(c => c.startsWith('tm-')); if (id && !terms[id]) terms[id] = e; }));
    return { l, k, parts, note, terms, flyers: [], t: times[k] };
  });
  const over = h('div', 'dv-over', box);   // flyers + highlight overlays
  rows.forEach(r => { if (r.l.box) r.boxEl = h('div', 'dv-boxo', over); });
  // highlights
  const hls = (v.highlights || []).map(x => {
    const th = cueAt(sc, x.cue ?? x.at, times[times.length - 1] + .8);
    let line = x.line != null ? x.line - 1 : -1;
    if (line < 0) { for (let k = 0; k < rows.length; k++) if (rows[k].t <= th + .01 && (!x.term || rows[k].terms['tm-' + x.term])) line = k; }
    if (line < 0) line = Math.max(0, rows.findIndex(r => !x.term || r.terms['tm-' + x.term]));
    const nextLine = rows.find(r => r.t > th + .05);
    const until = x.until != null ? cueAt(sc, x.until, Infinity) : (x.hold ? th + x.hold : (mode === 'replace' || (nextLine && x.persist !== true)) && nextLine ? nextLine.t : Infinity);
    const style = x.style || 'box';
    const el = h('div', 'dv-hl ' + style, over);
    el.style.setProperty('--hc', `var(--m-${x.color || 'yellow'})`);
    const lab = x.label ? h('div', 'dv-hl-lab', el, rich(x.label)) : null;
    if (style === 'brace') svgEl('svg', { class: 'brace', preserveAspectRatio: 'none', viewBox: '0 0 100 10' }, el).innerHTML = '<path d="M1,1 Q1,5 12,5 L44,5 Q50,5 50,9.5 Q50,5 56,5 L88,5 Q99,5 99,1"/>';
    return { x, th, until, line, el, lab, style, terms: [] };
  });
  // a brace/underline (and its label) hangs below its line: in a stack, reserve that room so the next line never sits under it
  if (mode === 'stack') hls.forEach(o => {
    const r = rows[o.line]; if (!r || (o.style !== 'brace' && !(o.style === 'underline' && o.lab))) return;
    const pad = o.style === 'brace' ? (o.lab ? 62 : 30) : 44;
    r.parts.concat(r.note ? [r.note] : []).forEach(p => { p.style.paddingBottom = `calc(var(--u) * ${pad})`; });
  });
  ctx.layout(() => {
    const B = box;
    rows.forEach((r, k) => {
      if (k === 0 || v.morph === false) return;
      const prev = rows[k - 1];
      Object.keys(r.terms).forEach(id => {
        const a = prev.terms[id], b = r.terms[id]; if (!a) return;
        const mk = src => { const f = h('div', 'dv-fly', over); h('span', 'katex-html', h('span', 'katex', f)).appendChild(src.cloneNode(true)); return f; };
        const flA = mk(a), flB = mk(b);
        const ra = flA.getBoundingClientRect(), rb = flB.getBoundingClientRect();
        const sa = inkRect(a, B), sb = inkRect(b, B), ia = inkRect(flA, flA), ib = inkRect(flB, flB);
        if (!ra.width || !rb.width || !sa.w || !sb.w) { flA.remove(); flB.remove(); return; }
        // each clone is placed so its own ink box maps onto the interpolated ink box
        r.flyers.push({ A: { fl: flA, ink: ia }, B: { fl: flB, ink: ib }, from: sa, to: sb, a, b, same: a.textContent === b.textContent });
      });
    });
    rows.forEach(r => {
      if (!r.boxEl) return;
      const ps = r.parts.filter(p => p.querySelector('.katex')); if (!ps.length) return;
      // box the whole line (both sides of an aligned line: boxing only "= …" clipped the left-hand side)
      const qs = ps.map(p => inkRect(p, B)), x0 = Math.min(...qs.map(r => r.x)), y0 = Math.min(...qs.map(r => r.y));
      const q = { x: x0, y: y0, w: Math.max(...qs.map(r => r.x + r.w)) - x0, h: Math.max(...qs.map(r => r.y + r.h)) - y0 }, pad = UNIT * 16;
      Object.assign(r.boxEl.style, { left: (q.x - pad) + 'px', top: (q.y - pad * .8) + 'px', width: (q.w + 2 * pad) + 'px', height: (q.h + 1.6 * pad) + 'px' });
    });
    hls.forEach(o => {
      const r = rows[o.line]; if (!r) return;
      const targets = o.x.term ? [...r.parts.flatMap(p => [...p.querySelectorAll('.tm-' + o.x.term)])] : r.parts;
      o.terms = o.x.term ? targets : [];
      if (!targets.length) { o.el.style.display = 'none'; return; }
      let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
      targets.forEach(e => { if (!o.x.term && !e.querySelector('.katex')) return; const q = inkRect(e, B); x0 = Math.min(x0, q.x); y0 = Math.min(y0, q.y); x1 = Math.max(x1, q.x + q.w); y1 = Math.max(y1, q.y + q.h); });
      if (x1 < x0) { o.el.style.display = 'none'; return; }
      const pad = o.style === 'box' ? UNIT * 10 : 0;
      Object.assign(o.el.style, { left: (x0 - pad) + 'px', top: (y0 - pad) + 'px', width: (x1 - x0 + 2 * pad) + 'px', height: (y1 - y0 + 2 * pad) + 'px' });
      if (o.lab) {   // a label wider than its term may not leave the frame: slide it back inside the stage's safe area
        const r = o.lab.getBoundingClientRect(), st = stage.getBoundingClientRect(), m = 60 * UNIT;
        let sh = 0; if (r.right > st.right - m) sh = st.right - m - r.right; if (r.left + sh < st.left + m) sh = st.left + m - r.left;
        if (sh) o.lab.style.marginLeft = sh + 'px';
      }
    });
  });
  const dimTo = v.dim ?? .42;
  return lt => {
    hd(lt);
    rows.forEach((r, k) => {
      const t0 = r.t;
      const hasFly = r.flyers.length > 0;
      const pin = E.outCubic(P(lt, t0 + (hasFly ? .25 : 0), .55));
      let op = pin;
      const nxt = rows[k + 1];
      if (mode === 'replace' && nxt) op *= 1 - E.outCubic(P(lt, nxt.t, .35));
      else if (mode === 'stack' && nxt && v.focus !== false) op *= lerp(1, dimTo, E.outCubic(P(lt, nxt.t, .5)));
      const lift = (1 - pin) * 14;
      r.parts.forEach(p => { setOp(p, op); setTf(p, lift ? `translateY(calc(var(--u) * ${lift.toFixed(2)}))` : 'none'); });
      if (r.note) inUp(r.note, E.outCubic(P(lt, t0 + .45, .5)) * (mode === 'replace' && nxt ? 1 - P(lt, nxt.t, .3) : 1), 8);
      // flyers: travel from previous line's term to this line's term
      const fp = E.inOutCubic(P(lt, t0, .8));
      r.flyers.forEach(f => {
        const on = fp > 0 && fp < 1;
        const s = { x: lerp(f.from.x, f.to.x, fp), y: lerp(f.from.y, f.to.y, fp), w: lerp(f.from.w, f.to.w, fp), h: lerp(f.from.h, f.to.h, fp) };
        [[f.A, f.same ? 1 : 1 - E.inOutSine(clamp((fp - .15) / .5))], [f.B, f.same ? 0 : E.inOutSine(clamp((fp - .35) / .5))]].forEach(([c, o]) => {
          setOp(c.fl, on ? o : 0);
          if (on && o > 0) { const k = Math.min(s.w / c.ink.w, s.h / c.ink.h), x = s.x + (s.w - c.ink.w * k) / 2, y = s.y + (s.h - c.ink.h * k) / 2; setTf(c.fl, `translate(${(x - c.ink.x * k).toFixed(2)}px, ${(y - c.ink.y * k).toFixed(2)}px) scale(${k.toFixed(4)})`); }
        });
        f.b.style.opacity = fp >= 1 ? '' : '0';
        if (mode === 'replace') f.a.style.opacity = fp > 0 ? '0' : '';
      });
      if (r.boxEl) { const bp = E.outCubic(P(lt, t0 + .7, .4)); setOp(r.boxEl, bp * (mode === 'replace' && nxt ? 1 - P(lt, nxt.t, .3) : 1)); setTf(r.boxEl, `scale(${lerp(1.06, 1, bp).toFixed(4)})`); }
    });
    hls.forEach(o => {
      const p = E.outCubic(P(lt, o.th, .45)), q = o.until === Infinity ? 0 : P(lt, o.until, .3);
      const vis = p * (1 - q);
      setOp(o.el, o.style === 'color' ? 0 : vis);
      if (o.style === 'box') setTf(o.el, `scale(${lerp(1.08, 1, p).toFixed(4)})`);
      if (o.style === 'brace' || o.style === 'underline') setTf(o.el, `scaleX(${p.toFixed(4)})`);
      o.terms.forEach(e => { e.classList.toggle('tm-on', vis > .5); e.style.setProperty('--hc', `var(--m-${o.x.color || 'yellow'})`); });
    });
  };
};

// Proof: claim, numbered steps with justifications, QED.
S.proof = (root, v, sc) => {
  const hd = header(root, v);
  const claim = v.claim ? h('div', 'pf-claim', root, `<div class="pf-label">${esc(v.label || 'Claim')}</div><div class="pf-ctext">${rich(v.claim)}</div>`) : null;
  const method = v.method ? h('div', 'pf-method', root, `<span class="pf-proof">Proof.</span> ${rich(v.method)}`) : null;
  const steps = v.steps || [];
  const list = h('div', 'pf-steps' + (steps.length > 5 ? ' dense' : ''), root);
  const els = steps.map((s, i) => {
    const r = h('div', 'pf-step', list);
    h('div', 'pf-num', r, String(i + 1));
    const body = h('div', 'pf-body', r);
    if (s.tag) h('span', 'pf-tag', body, rich(s.tag));
    h('span', 'pf-text', body, rich(txt(s)));
    h('div', 'pf-why', r, s.why ? rich(s.why) : '');
    return r;
  });
  const qedRow = h('div', 'pf-end', root);
  const concl = v.conclude ? h('div', 'pf-concl', qedRow, rich(v.conclude)) : h('div', 'pf-concl', qedRow, '');
  const qed = v.qed === false ? null : h('div', 'pf-qed', qedRow, esc(typeof v.qed === 'string' ? v.qed : '∎'));
  const times = revealTimes(steps, sc, { lead: claim ? 1.0 : .5 });
  const tq = cueAt(sc, v.qed_cue ?? v.qed_at, Math.max((times[times.length - 1] ?? .5) + 1.0, sc.dur - 1.2));
  return lt => {
    hd(lt);
    if (claim) inUp(claim, E.outCubic(P(lt, .1, .5)), 14);
    if (method) inUp(method, E.outCubic(P(lt, .5, .5)), 10);
    const cur = curIndex(times, lt);
    els.forEach((e, i) => { inLeft(e, E.outCubic(P(lt, times[i], .5)), 22); e.classList.toggle('cur', i === cur && !step(lt, tq)); });
    inUp(concl, E.outCubic(P(lt, tq - .3, .5)), 8);
    if (qed) inScale(qed, E.outBack(P(lt, tq, .45)), .4);
  };
};

// Definition / theorem cards.
function defCard(kind) {
  return (root, v, sc) => {
    root.classList.add('center');
    const card = h('div', 'dfn ' + kind, root);
    const top = h('div', 'dfn-top', card);
    h('span', 'dfn-label', top, esc(v.label || (kind === 'theorem' ? 'Theorem' : 'Definition')));
    if (v.name && kind === 'theorem') h('span', 'dfn-name', top, rich(v.name));
    const term = (v.term || (kind !== 'theorem' && v.name)) ? h('div', 'dfn-term', card, rich(v.term || v.name)) : null;
    const body = h('div', 'dfn-text', card, rich(v.text || v.statement || ''));
    const sym = v.symbol ? h('div', 'dfn-sym', card, rich(v.symbol)) : null;
    const notes = (v.notes || []).map(n => h('div', 'dfn-note', card, rich(txt(n))));
    const ex = v.example ? h('div', 'dfn-ex', card, `<span class="dfn-exl">e.g.</span> ${rich(v.example)}`) : null;
    const times = revealTimes(v.notes || [], sc, { lead: 1.6 });
    const tex_ = cueAt(sc, v.example_cue, (times[times.length - 1] ?? 1.4) + .8);
    return lt => {
      inUp(card, E.outCubic(P(lt, 0, .5)), 16);
      setTf(top, 'none');
      if (term) inUp(term, E.outCubic(P(lt, .2, .5)), 12);
      inUp(body, E.outCubic(P(lt, .45, .55)), 10);
      if (sym) inUp(sym, E.outCubic(P(lt, .8, .5)), 10);
      notes.forEach((n, i) => inUp(n, E.outCubic(P(lt, times[i], .45)), 8));
      if (ex) inUp(ex, E.outCubic(P(lt, tex_, .5)), 8);
    };
  };
}
S.definition = defCard('definition');
S.theorem = defCard('theorem');
S.lemma = (r, v, sc, c) => S.theorem(r, { label: 'Lemma', ...v }, sc, c);

// Worked example: problem -> steps -> answer.
S.example = (root, v, sc) => {
  const hd = header(root, { kicker: v.kicker, heading: v.heading });
  const prob = h('div', 'ex-prob', root, `<div class="ex-label">${esc(v.label || 'Example')}</div><div class="ex-ptext">${rich(v.problem || '')}</div>`);
  const steps = v.steps || [];
  const list = h('div', 'ex-steps' + (steps.length > 4 ? ' dense' : ''), root);
  const els = steps.map((s, i) => {
    const r = h('div', 'ex-step', list);
    h('div', 'ex-num', r, String(i + 1));
    const content = s.tex ? tex('\\displaystyle ' + s.tex, false) : rich(txt(s));
    h('div', 'ex-body' + (s.tex ? ' m' : ''), r, content);
    h('div', 'ex-why', r, s.why ? rich(s.why) : '');
    return r;
  });
  const a = v.answer;
  const ans = a != null ? h('div', 'ex-ans', root, `<span class="ex-alabel">Answer</span><span class="ex-atext">${typeof a === 'object' ? (a.tex ? tex('\\displaystyle ' + a.tex) : rich(a.text)) : rich(a)}</span>`) : null;
  const times = revealTimes(steps, sc, { lead: 1.2, endFrac: .65 });
  const ta = cueAt(sc, a && a.cue, cueAt(sc, a && a.at, (times[times.length - 1] ?? 1) + 1.0));
  return lt => {
    hd(lt);
    inUp(prob, E.outCubic(P(lt, .1, .5)), 14);
    const cur = curIndex(times, lt);
    els.forEach((e, i) => { inUp(e, E.outCubic(P(lt, times[i], .5)), 12); e.classList.toggle('cur', i === cur && !(ans && step(lt, ta))); });
    if (ans) inUp(ans, E.outCubic(P(lt, ta, .5)), 12);
  };
};

// Quiz: question, choices, countdown, reveal.
S.quiz = (root, v, sc) => {
  const hd = header(root, { kicker: v.kicker ?? 'Check yourself', heading: null });
  const q = h('div', 'qz-q', root, rich(v.question || ''));
  const choices = v.choices || [];
  const grid = h('div', 'qz-choices n' + choices.length, root);
  const L = 'ABCDEFGH';
  const answer = typeof v.answer === 'number' ? v.answer : choices.findIndex(c => txt(c) === v.answer);
  const els = choices.map((c, i) => {
    const e = h('div', 'qz-c', grid);
    h('span', 'qz-letter', e, L[i]);
    h('span', 'qz-text', e, rich(txt(c)));
    h('span', 'qz-mark', e, i === answer ? '✓' : '');
    return e;
  });
  // choices are on screen from the start (a quick stagger; an explicit at/cue on a choice still wins): only the
  // answer is timed. In a continuing scene (same question as the scene before) question and choices are settled.
  const cont = contIn();
  const ctimes = choices.map((c, i) => cont ? -1 : cueAt(sc, c && typeof c === 'object' ? (c.at ?? c.cue) : undefined, .55 + i * .12));
  const N = v.countdown ?? 5;
  const tAsk = cueAt(sc, v.ask, (ctimes[ctimes.length - 1] ?? .8) + .7);
  const tRev = cueAt(sc, v.reveal, cueAt(sc, v.reveal_at, tAsk + N));
  const cd = N > 0 ? h('div', 'qz-cd', root) : null;
  let cdNum = null, cdBar = null;
  if (cd) { h('span', 'qz-cdl', cd, 'Pause and think'); const tr = h('div', 'qz-track', cd); cdBar = h('div', 'qz-fill', tr); cdNum = h('span', 'qz-num', cd, String(N)); }   // measured with its digit: the layout never moves when the count starts
  const open = !choices.length && v.answer != null;
  const ansEl = open ? h('div', 'qz-open', root, `<span class="ex-alabel">Answer</span> ${rich(txt(v.answer))}`) : null;
  const exp = v.explain ? h('div', 'qz-exp', root, rich(v.explain)) : null;
  return lt => {
    hd(lt);
    inUp(q, cont ? 1 : E.outCubic(P(lt, .1, .5)), 14);
    els.forEach((e, i) => inUp(e, ctimes[i] < 0 ? 1 : E.outCubic(P(lt, ctimes[i], .45)), 12));
    const rp = E.outCubic(P(lt, tRev, .5));
    const revealed = step(lt, tRev);
    els.forEach((e, i) => { e.classList.toggle('right', revealed && i === answer); e.classList.toggle('wrong', revealed && i !== answer); });
    if (cd) {
      const cp = P(lt, tAsk, N);
      setOp(cd, E.outCubic(P(lt, tAsk - .3, .4)) * (1 - rp));
      cdBar.style.transform = `scaleX(${(1 - cp).toFixed(4)})`;
      const s = String(Math.max(0, Math.ceil(N - (lt - tAsk) - 1e-9)));
      for (let k = 0; k <= N; k++) step(lt, tAsk + k); // record second ticks
      const show = step(lt, tAsk) ? Math.min(N, Number(s)) : N;
      if (cdNum.textContent !== String(show)) cdNum.textContent = String(show);
    }
    if (ansEl) inUp(ansEl, rp, 12);
    if (exp) inUp(exp, E.outCubic(P(lt, tRev + .5, .5)), 10);
  };
};

// Recap: chapter summary.
S.recap = (root, v, sc) => {
  const hd = header(root, { kicker: v.kicker ?? (v.chapter ? v.chapter : null), heading: v.heading ?? 'Recap' });
  const items = v.items || [];
  const grid = h('div', 'rc-grid' + (items.length > 4 && !VERT ? ' two' : '') + (items.length > 6 ? ' dense' : ''), root);
  const els = items.map((it, i) => {
    const e = h('div', 'rc-item', grid);
    h('div', 'rc-num', e, String(i + 1).padStart(2, '0'));
    const b = h('div', 'rc-body', e);
    h('div', 'rc-title', b, rich(typeof it === 'object' ? (it.title ?? it.text) : it));
    if (typeof it === 'object' && it.title && it.text) h('div', 'rc-text', b, rich(it.text));
    return e;
  });
  const times = revealTimes(items, sc, { lead: .5 }), g = ghostOf(v);
  return lt => { hd(lt); els.forEach((e, i) => ghostUp(e, lt, times[i], i, g, 12)); };
};

// Chapter title card with number and progress through the video.
S.chapter = (root, v, sc, ctx) => {
  root.classList.add('chap-card');
  const chs = CHAPTERS.length ? CHAPTERS : [{ title: v.title, start: 0, end: TOTAL }];
  let idx = chs.findIndex(c => c.title === v.title);
  if (idx < 0) idx = Math.max(0, chs.findIndex(c => ctx.t0 + .01 >= c.start && ctx.t0 + .01 < c.end));
  const num = v.number ?? (idx + 1);
  const box = h('div', 'ch-box', root);
  const n = h('div', 'ch-num', box, esc(typeof num === 'number' ? String(num).padStart(2, '0') : num));
  const right = h('div', 'ch-right', box);
  const k = h('div', 'kicker', right, esc(v.kicker ?? `Chapter ${typeof num === 'number' ? num : ''}${chs.length > 1 ? ' of ' + chs.length : ''}`));
  const t = h('h1', 'ch-title fit', right, rich(v.title || chs[idx]?.title || ''));
  const sub = v.subtitle ? h('div', 'subtitle', right, rich(v.subtitle)) : null;
  const strip = v.progress === false || chs.length < 2 ? null : h('div', 'ch-strip', root);
  const segs = strip ? chs.map((c, i) => {
    const s = h('div', 'ch-seg' + (i < idx ? ' done' : i === idx ? ' cur' : ''), strip);
    s.style.flexGrow = Math.max(.02, (c.end - c.start) / Math.max(1, TOTAL));
    h('div', 'ch-bar', s);
    if (i === idx) h('div', 'ch-segl', s, rich(c.title));
    return s;
  }) : [];
  return lt => {
    inUp(n, E.outCubic(P(lt, .05, .55)), 20);
    inUp(k, E.outCubic(P(lt, .2, .5)), 12);
    inUp(t, E.outCubic(P(lt, .3, .55)), 18);
    if (sub) inUp(sub, E.outCubic(P(lt, .55, .55)), 12);
    if (strip) setOp(strip, E.outCubic(P(lt, .5, .6)));
    segs.forEach((s, i) => { if (i === idx) s.style.setProperty('--p', E.inOutCubic(P(lt, .7, .9)).toFixed(4)); });
  };
};

// Agenda / outline with the current item highlighted.
S.agenda = (root, v, sc, ctx) => {
  const hd = header(root, { kicker: v.kicker, heading: v.heading ?? 'Outline' });
  const known = CHAPTERS.length && CHAPTERS.every(c => c.title);   // paged renders may not know other chapters' titles
  const fromCh = !v.items && known;
  const items = v.items || (known ? CHAPTERS.map(c => c.title) : [chapterLabelAt(ctx.t0) || 'Overview']);
  let cur = v.current;
  if (cur == null || cur === 'auto') {
    const i = CHAPTERS.findIndex(c => ctx.t0 + .01 >= c.start && ctx.t0 + .01 < c.end);
    cur = fromCh ? i + 1 : 0;
    if (fromCh && CHAPTERS[i] && sc.dur && ctx.t0 + sc.dur >= CHAPTERS[i].end - .05 && i + 1 < CHAPTERS.length) cur = i + 2; // agenda at the end of a chapter points at the next
  }
  const list = h('div', 'ag-list' + (items.length > 6 ? ' dense' : '') + (items.length > 8 && !VERT ? ' two' : ''), root);
  const els = items.map((it, i) => {
    const e = h('div', 'ag-item' + (i + 1 < cur ? ' done' : i + 1 === cur ? ' cur' : ''), list);
    h('div', 'ag-num', e, i + 1 < cur ? '✓' : String(i + 1).padStart(2, '0'));
    h('div', 'ag-text', e, rich(txt(it)));
    return e;
  });
  const times = revealTimes(items, sc, { lead: .3, endFrac: .3, even: true });
  return lt => {
    hd(lt);
    els.forEach((e, i) => inLeft(e, E.outCubic(P(lt, Math.min(times[i], .3 + i * .08), .4)), 16));
    const p = E.outCubic(P(lt, .3 + items.length * .08 + .2, .5));
    els.forEach((e, i) => { if (i + 1 === cur) e.style.setProperty('--p', p.toFixed(4)); });
  };
};

// Table with row / column / cell highlights.
S.table = (root, v, sc, ctx) => {
  const hd = header(root, v);
  const wrap = h('div', 'tb-wrap fitbox', root);
  const ncol = Math.max((v.columns || []).length, ...(v.rows || []).map(r => (Array.isArray(r) ? r : r.cells || []).length), 0);
  const tbl = h('table', 'tb' + ((v.rows || []).length > 7 ? ' dense' : '') + (ncol >= 4 ? ' wide' : ''), wrap);
  const cols = v.columns || [];
  const isNum = s => /^[\s$€£+\-−]*[\d.,]+\s*[%kKmMbB]?$/.test(String(s));
  if (cols.length) { const tr = h('tr', 'tb-head', h('thead', null, tbl)); cols.forEach((c, j) => h('th', isNum(c) ? 'num' : '', tr, rich(c))); }
  const body = h('tbody', null, tbl);
  const rows = (v.rows || []).map(r => Array.isArray(r) ? { cells: r } : r);
  const rowEls = rows.map(r => {
    const tr = h('tr', null, body);
    r.cells.forEach((c, j) => {
      const al = (v.align || [])[j];
      h('td', (al ? 'al-' + al : isNum(c) ? 'num' : '') + (j === 0 && v.rowHeaders !== false ? ' rh' : ''), tr, rich(c));
    });
    return tr;
  });
  const reveal = v.reveal || 'all', tg = ghostOf(v);
  const rtimes = reveal === 'rows' ? revealTimes(rows, sc, { lead: .6 }) : rows.map(r => cueAt(sc, r.cue ?? r.at, .45));
  const hls = (v.highlights || []).map(x => {
    const el = h('div', 'tb-hl ' + (x.cell ? 'cell' : x.col != null && x.row == null ? 'col' : 'row') + (x.style ? ' ' + x.style : '') + ((x.color || '') === 'muted' || (x.color || '') === 'gray' ? ' muted' : ''), wrap);
    el.style.setProperty('--hc', `var(--m-${x.color || 'yellow'})`);
    return { x, el, t: cueAt(sc, x.cue ?? x.at, 1), until: x.until != null ? cueAt(sc, x.until, Infinity) : Infinity };
  });
  // small tables are set larger (readable from across the room); big ones keep the base size or shrink to fit
  if (v.grow !== false) ctx.layout(() => growFit(root, [wrap], v.grow ?? 1.3));
  hls.forEach((o, i) => { if (o.until === Infinity && o.x.keep !== true) { const nx = hls.slice(i + 1).find(q => q.t > o.t); if (nx) o.until = nx.t; } });
  ctx.layout(() => {
    hls.forEach(o => {
      const x = o.x; let r;
      if (x.cell) { const td = rowEls[x.cell[0] - 1]?.children[x.cell[1] - 1]; if (td) r = relRect(td, wrap); }
      else if (x.row != null && x.col == null) { const tr = rowEls[x.row - 1]; if (tr) r = relRect(tr, wrap); }
      else if (x.col != null) {
        const cells = [tbl.querySelector('thead tr')?.children[x.col - 1], ...rowEls.map(tr => tr.children[x.col - 1])].filter(Boolean);
        if (cells.length) { const a = relRect(cells[0], wrap), b = relRect(cells[cells.length - 1], wrap); r = { x: a.x, y: a.y, w: a.w, h: b.y + b.h - a.y }; }
      }
      if (!r) { o.el.style.display = 'none'; return; }
      Object.assign(o.el.style, { left: r.x + 'px', top: r.y + 'px', width: r.w + 'px', height: r.h + 'px' });
    });
  });
  return lt => {
    hd(lt);
    setOp(wrap, E.outCubic(P(lt, .15, .45)));
    rowEls.forEach((tr, i) => ghostUp(tr, lt, rtimes[i], i, reveal === 'rows' || rows.some(r => r.cue != null || r.at != null) ? tg : 0, 8));
    hls.forEach(o => { const p = E.outCubic(P(lt, o.t, .35)) * (1 - (o.until === Infinity ? 0 : P(lt, o.until, .3))); setOp(o.el, p); });
  };
};
