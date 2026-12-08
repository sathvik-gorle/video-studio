// ---------- scene builders ----------
// each: (root, v, sc, ctx) => update(lt).  ctx.layout(fn) registers a measurement pass run after auto-fit.
const S = {};

S.title = (root, v, sc) => {
  root.classList.add('center');
  const box = h('div', 'title-box', root);
  const k = v.kicker ? h('div', 'kicker', box, rich(v.kicker)) : null;
  const t = h('h1', 'title fit', box);
  const ws = wordSpans(t, v.title);
  const bar = h('div', 'rule', box);
  const sub = v.subtitle ? h('div', 'subtitle', box, rich(v.subtitle)) : null;
  const n = ws.length;
  return lt => {
    if (k) inUp(k, E.outCubic(P(lt, .05, .5)), 14);
    ws.forEach((w, i) => inUp(w, E.outCubic(P(lt, .15 + i * .06, .55)), 34));
    setTf(bar, `scaleX(${E.inOutCubic(P(lt, .3 + n * .06, .6)).toFixed(4)})`);
    if (sub) inUp(sub, E.outCubic(P(lt, .5 + n * .06, .6)), 18);
  };
};

S.statement = (root, v, sc) => {
  root.classList.add('center');
  const k = v.kicker ? h('div', 'kicker', root, rich(v.kicker)) : null;
  const t = h('div', 'statement fit', root);
  const ws = wordSpans(t, v.text);
  const sub = v.sub ? h('div', 'subtitle', root, rich(v.sub)) : null;
  const span = Math.min(1.4, Math.max(.5, sc.dur * .3));
  return lt => {
    if (k) inUp(k, E.outCubic(P(lt, 0, .4)), 12);
    ws.forEach((w, i) => {
      inUp(w, E.outCubic(P(lt, .1 + span * i / Math.max(1, ws.length), .45)), 22);
      if (w.classList.contains('hl')) w.style.backgroundSize = `${(E.inOutCubic(P(lt, .35 + span, .5)) * 100).toFixed(2)}% 100%`;
    });
    if (sub) inUp(sub, E.outCubic(P(lt, .4 + span, .6)), 14);
  };
};

S.bullets = (root, v, sc) => {
  const hd = header(root, v);
  const items = v.items || [];
  const list = h('div', 'bullets' + (items.length > 5 ? ' dense' : ''), root);
  const els = items.map((it, i) => {
    const row = h('div', 'bullet', list);
    h('div', 'b-mark' + (v.numbered ? ' num' : ''), row, v.numbered ? String(i + 1) : '');
    const body = h('div', 'b-body', row);
    h('div', 'b-text', body, rich(txt(it)));
    if (it && typeof it === 'object' && it.sub) h('div', 'b-sub', body, rich(it.sub));
    return row;
  });
  const times = revealTimes(items, sc), g = ghostOf(v);
  return lt => {
    hd(lt);
    els.forEach((e, i) => {
      ghostUp(e, lt, times[i], i, g, 30, 'x');
      const later = v.focus !== false && times[i + 1] != null && step(lt, times[i + 1] + .2);
      e.classList.toggle('dim', later);
    });
  };
};

S.stat = (root, v, sc, ctx) => {
  root.classList.add('center');
  const stats = v.stats || [{ value: v.value, prefix: v.prefix, suffix: v.suffix, decimals: v.decimals, label: v.label, sub: v.sub, ring: v.ring, from: v.from, cue: v.cue, at: v.at }];
  const hd = header(root, v, 'center-text');
  const row = h('div', 'stats n' + stats.length, root);
  const parts = stats.map(s => {
    const c = h('div', 'stat', row);
    const numWrap = h('div', 'stat-numwrap', c);
    let ring = null;
    if (s.ring != null) {
      const svg = svgEl('svg', { viewBox: '0 0 100 100', class: 'ring' }, numWrap);
      svgEl('circle', { cx: 50, cy: 50, r: 46, class: 'ring-bg' }, svg);
      ring = svgEl('circle', { cx: 50, cy: 50, r: 46, class: 'ring-fg' }, svg);
      ring.style.strokeDasharray = 289.03;
    }
    const num = h('div', 'stat-num', numWrap);
    // reserve the widest text so the layout never jumps while counting
    num.innerHTML = `<span class="pre">${esc(s.prefix || '')}</span><span class="nv">${fmtNum(s.value, s.decimals || 0, s.sep !== false)}</span><span class="suf">${esc(s.suffix || '')}</span>`;
    const nv = num.querySelector('.nv');
    const lab = s.label ? h('div', 'stat-label', c, rich(s.label)) : null;
    const sub = s.sub ? h('div', 'stat-sub', c, rich(s.sub)) : null;
    return { s, c, num, nv, lab, sub, ring, numWrap };
  });
  const times = revealTimes(stats, sc, { lead: .3, endFrac: .45 });
  ctx.layout(() => parts.forEach(o => {
    o.nv.style.minWidth = o.nv.getBoundingClientRect().width + 'px';
    if (o.ring) { const r = o.num.getBoundingClientRect(); const d = Math.max(r.width * 1.25, r.height * 2.2); const svg = o.ring.ownerSVGElement; svg.style.width = svg.style.height = d + 'px'; o.numWrap.style.minHeight = d + 'px'; }
  }));
  return lt => {
    hd(lt);
    parts.forEach((o, i) => {
      const t0 = times[i];
      inScale(o.c, E.outCubic(P(lt, t0, .5)), .92);
      const cp = E.outExpo(P(lt, t0 + .1, Math.min(1.8, Math.max(.9, sc.dur * .3))));
      const val = lerp(o.s.from ?? 0, Number(o.s.value), cp);
      const s = fmtNum(val, o.s.decimals || 0, o.s.sep !== false);
      if (o.nv.textContent !== s) o.nv.textContent = s;
      if (o.ring) o.ring.style.strokeDashoffset = (289.03 * (1 - clamp(o.s.ring / 100) * cp)).toFixed(2);
      if (o.lab) inUp(o.lab, E.outCubic(P(lt, t0 + .3, .5)), 12);
      if (o.sub) inUp(o.sub, E.outCubic(P(lt, t0 + .55, .5)), 10);
    });
  };
};

S.chart = (root, v, sc, ctx) => {
  const hd = header(root, v);
  const wrap = h('div', 'chart-wrap', root);
  const kind = v.chart || 'bar';
  const ups = [];
  const unit = (x, d = v.decimals || 0) => `${v.prefix || ''}${fmtNum(x, d)}${v.suffix || ''}`;
  if (kind === 'bar' || kind === 'hbar') {
    const horiz = kind === 'hbar' || (VERT && (v.data || []).length > 3);
    const box = h('div', horiz ? 'hbars' : 'vbars', wrap);
    const data = v.data || [];
    const max = v.max ?? Math.max(...data.map(d => Math.abs(d.value))) * 1.08;
    // scale: 'log' compresses (log1p) so "log n" and "n log n" can share an axis; any non-zero value stays visible
    const logS = v.scale === 'log', frac = x => logS ? Math.log1p(Math.max(0, x)) / (Math.log1p(Math.max(1e-9, v.max ?? max / 1.08)) * 1.08) : x / max;
    const MIN_F = .018;
    const times = revealTimes(data, sc, { lead: .4, endFrac: .55 });
    data.forEach((d, i) => {
      const col = h('div', 'bcol' + (d.highlight ? ' hi' : ''), box);
      const val = h('div', 'bval', col);
      const track = h('div', 'btrack', col);
      const fill = h('div', 'bfill', track);
      if (d.color) fill.style.background = d.color;
      h('div', 'blab', col, rich(d.label));
      ups.push(lt => {
        const p = E.outCubic(P(lt, times[i], .9));
        const f = (d.value ? Math.max(MIN_F, clamp(frac(d.value))) : 0) * p;
        if (horiz) fill.style.width = (f * 100).toFixed(3) + '%'; else fill.style.height = (f * 100).toFixed(3) + '%';
        val.textContent = unit(d.value * p);
        setOp(col, clamp(P(lt, times[i] - .15, .3)));
      });
    });
  } else if (kind === 'line') {
    // a line chart is a plot with category labels
    const dat = Array.isArray(v.data) ? v.data : [];
    const series = (v.series || [{ name: v.name, values: v.values || dat.map(d => typeof d === 'object' ? d.value : d) }]).map(s => ({ ...s, values: s.values || s.data || [] }));
    const labels = v.labels || dat.map(d => typeof d === 'object' ? d.label : '');
    const n = series[0].values.length;
    const all = series.flatMap(s => s.values);
    const lo = v.min ?? Math.min(0, ...all), hi = v.max ?? Math.max(...all) * 1.05;
    return S.plot(root, {
      _noHeader: true, x: [0, n - 1], y: [lo, hi], xticks: labels.length ? labels.map((l, i) => [labels.length === n ? i : i * (n - 1) / Math.max(1, labels.length - 1), l]) : false,
      yfmt: { prefix: v.prefix, suffix: v.suffix, decimals: v.decimals }, grid: 'y', axes: 'box', note: v.note, source: v.source,
      curves: series.map((s, si) => ({ points: s.values.map((y, i) => [i, y]), color: s.color || ['acc', 'acc2', 'muted'][si % 3], label: s.name, endLabel: true, valueFmt: { prefix: v.prefix, suffix: v.suffix, decimals: v.decimals }, at: .4 + si * .3, draw: Math.max(1.2, sc.dur * .55), area: si === 0 && v.area !== false })),
    }, sc, ctx, hd, wrap);
  } else if (kind === 'donut') {
    const data = v.data || [];
    const total = data.reduce((a, d) => a + d.value, 0) || 1;
    const row = h('div', 'donut-row', wrap);
    const dbox = h('div', 'donut-box', row);
    const svg = svgEl('svg', { viewBox: '0 0 200 200', class: 'donut' }, dbox);
    const legend = h('div', 'legend', row);
    const C = 2 * Math.PI * 80; let acc = 0;
    const times = revealTimes(data, sc, { lead: .4, endFrac: .6 });
    data.forEach((d, i) => {
      const c = svgEl('circle', { cx: 100, cy: 100, r: 80, class: 'seg c' + (i % 6) }, svg);
      if (d.color) c.style.stroke = d.color;
      c.setAttribute('transform', `rotate(${-90 + acc / total * 360} 100 100)`);
      const frac = d.value / total; acc += d.value;
      const li = h('div', 'lg-item', legend, `<span class="sw c${i % 6}"${d.color ? ` style="background:${esc(d.color)}"` : ''}></span><span class="lg-t">${rich(d.label)}</span><span class="lg-v">${Math.round(frac * 100)}%</span>`);
      ups.push(lt => {
        const p = E.inOutCubic(P(lt, times[i], .8));
        c.style.strokeDasharray = `${(C * frac * p - (p > 0 ? 1.2 : 0)).toFixed(2)} ${C}`;
        inUp(li, E.outCubic(P(lt, times[i], .5)), 12);
      });
    });
    if (v.center) { const ct = h('div', 'donut-center', dbox, rich(v.center)); ups.push(lt => setOp(ct, E.outCubic(P(lt, .6, .6)))); }
  }
  const note = v.note ?? (kind !== 'line' && kind !== 'donut' && v.scale === 'log' ? 'Bar lengths on a log scale' : null);
  if (note) { const n = h('div', 'chart-note', root, rich(note)); ups.push(lt => inUp(n, E.outCubic(P(lt, sc.dur * .55, .6)), 10)); }
  footnote(root, v);
  return lt => { hd(lt); ups.forEach(u => u(lt)); };
};

S.compare = (root, v, sc) => {
  const hd = header(root, v, 'center-text');
  const row = h('div', 'compare', root);
  const sides = [v.left || {}, v.right || {}];
  const cols = sides.map((s, k) => {
    const c = h('div', 'cmp-col ' + (k ? 'right' : 'left') + (s.tone ? ' ' + s.tone : ''), row);
    h('div', 'cmp-title', c, rich(s.title));
    const items = (s.items || []).map(it => h('div', 'cmp-item', c, rich(txt(it))));
    return { c, items, raw: s.items || [] };
  });
  const vs = v.vs === false ? null : h('div', 'vs', row, esc(v.vs ?? 'vs'));
  const n = Math.max(cols[0].items.length, cols[1].items.length);
  const seq = []; for (let i = 0; i < n; i++) { if (cols[0].items[i]) seq.push([0, i]); if (cols[1].items[i]) seq.push([1, i]); }
  const times = revealTimes(seq.map(([k, i]) => cols[k].raw[i]), sc, { lead: 1.0 }), g = ghostOf(v);
  return lt => {
    hd(lt);
    cols.forEach((o, k) => { const p = E.outCubic(P(lt, .15 + k * .15, .6)); setOp(o.c, p); setTf(o.c, p >= 1 ? 'none' : `translateX(calc(var(--u) * ${((1 - p) * (k ? 50 : -50)).toFixed(2)}))`); });
    if (vs) inScale(vs, E.outBack(P(lt, .55, .5)), .4);
    seq.forEach(([k, i], j) => ghostUp(cols[k].items[i], lt, times[j], j, g, 14));
  };
};

S.timeline = (root, v, sc) => {
  const hd = header(root, v);
  const tl = h('div', 'tl' + (VERT ? ' tl-v' : ''), root);
  const line = h('div', 'tl-line', tl);
  const fill = h('div', 'tl-fill', line);
  const evs = v.events || [];
  const els = evs.map((e, i) => {
    const it = h('div', 'tl-ev ' + (i % 2 ? 'b' : 'a'), tl);
    const f = evs.length === 1 ? .5 : i / (evs.length - 1);
    // keep the first/last cards (360u wide, centred on their dot) inside the line's box
    it.style[VERT ? 'top' : 'left'] = VERT ? (6 + 88 * f) + '%' : `calc(var(--u) * 180 + (100% - var(--u) * 360) * ${f.toFixed(4)})`;
    h('div', 'tl-dot', it);
    const card = h('div', 'tl-card', it);
    h('div', 'tl-date', card, rich(e.date));
    h('div', 'tl-title', card, rich(e.title));
    if (e.text) h('div', 'tl-text', card, rich(e.text));
    return { it, card, pos: f };
  });
  const times = revealTimes(evs, sc, { lead: .5 });
  return lt => {
    hd(lt);
    let cur = 0, prev = 0, tcur = 0, any = false;
    els.forEach((o, i) => {
      const p = E.outCubic(P(lt, times[i], .5));
      inUp(o.card, p, i % 2 ? -14 : 14);
      setOp(o.it, clamp(p * 2));
      if (step(lt, times[i])) { prev = any ? cur : 0; cur = o.pos; tcur = times[i]; any = true; }
      o.it.classList.toggle('active', step(lt, times[i]) && !(times[i + 1] != null && step(lt, times[i + 1])));
    });
    const f = any ? lerp(prev, cur, E.inOutCubic(P(lt, tcur, .6))) : 0;
    fill.style[VERT ? 'height' : 'width'] = VERT ? (any ? 6 + 88 * f : 0).toFixed(3) + '%' : (any ? `calc(var(--u) * 180 + (100% - var(--u) * 360) * ${f.toFixed(4)})` : '0px');
  };
};

S.flow = (root, v, sc) => {
  const hd = header(root, v);
  const steps = v.steps || [];
  const box = h('div', 'flow' + (VERT || (steps.length > 4 && v.wrap) ? ' flow-v' : '') + (steps.length > 4 ? ' many' : ''), root);
  const els = [];
  steps.forEach((s, i) => {
    if (i) { const a = h('div', 'flow-arrow', box); h('div', 'fa-line', a); h('div', 'fa-head', a); els.push({ arrow: a }); }
    const n = h('div', 'flow-node', box);
    h('div', 'fn-idx', n, s.icon ? esc(s.icon) : String(i + 1));
    const body = h('div', 'fn-body', n);
    h('div', 'fn-title', body, rich(typeof s === 'object' ? (s.title ?? s.text ?? '') : s));
    if (typeof s === 'object' && s.title != null && s.text) h('div', 'fn-text', body, rich(s.text));
    els.push({ node: n });
  });
  const times = revealTimes(steps, sc, { lead: .4 });
  return lt => {
    hd(lt);
    let k = 0;
    els.forEach(o => {
      if (o.node) {
        inUp(o.node, E.outCubic(P(lt, times[k], .5)), 18);
        o.node.classList.toggle('active', step(lt, times[k]) && !(times[k + 1] != null && step(lt, times[k + 1])));
        k++;
      } else { const p = E.inOutCubic(P(lt, times[k] - .35, .35)); o.arrow.style.setProperty('--p', p.toFixed(3)); setOp(o.arrow, p > 0 ? 1 : 0); }
    });
  };
};

S.diagram = (root, v, sc, ctx) => {
  const hd = header(root, v);
  const area = h('div', 'diagram', root);
  const svg = svgEl('svg', { class: 'dg-svg' }, area);
  svg.innerHTML = '<defs><marker id="ah' + ctx.id + '" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" class="ah"/></marker></defs>';
  const nodes = v.nodes || [], edges = v.edges || [];
  const map = {};
  const ntimes = revealTimes(nodes, sc, { lead: .3, endFrac: .6 }), dg = ghostOf(v);   // later nodes wait as placeholders
  nodes.forEach((n, i) => {
    const el = h('div', 'dg-node' + (n.style ? ' ' + n.style : ''), area, (n.icon ? `<div class="dg-icon">${esc(n.icon)}</div>` : '') + `<div class="dg-label">${rich(n.label)}</div>` + (n.sub ? `<div class="dg-sub">${rich(n.sub)}</div>` : ''));
    el.style.left = n.x + '%'; el.style.top = n.y + '%';
    map[n.id] = { el, n, t: ntimes[i] };
  });
  const eparts = edges.map(e => {
    const p = svgEl('path', { class: 'dg-edge' + (e.dashed ? ' dashed' : ''), 'marker-end': `url(#ah${ctx.id})` }, svg);
    const lb = e.label ? h('div', 'dg-elab', area, rich(e.label)) : null;
    const A = map[e.from], B = map[e.to];
    const t = cueAt(sc, e.cue ?? e.at, A && B ? Math.max(A.t, B.t) + .25 : 1);
    return { e, p, lb, L: 0, ready: false, t };
  });
  ctx.layout(() => {
    const R = area.getBoundingClientRect(); svg.setAttribute('viewBox', `0 0 ${R.width} ${R.height}`);
    eparts.forEach(o => {
      const A = map[o.e.from], B = map[o.e.to]; if (!A || !B) return;
      const ra = relRect(A.el, area), rb = relRect(B.el, area);
      const clipTo = (r, dx, dy) => { const s = Math.min(Math.abs((r.w / 2 + 8) / (dx || 1e-6)), Math.abs((r.h / 2 + 8) / (dy || 1e-6))); return [r.cx + dx * s, r.cy + dy * s]; };
      const dx = rb.cx - ra.cx, dy = rb.cy - ra.cy;
      const [sx, sy] = clipTo(ra, dx, dy), [ex, ey] = clipTo(rb, -dx, -dy);
      const bend = o.e.curve ?? 0; const mx = (sx + ex) / 2 - dy * bend, my = (sy + ey) / 2 + dx * bend;
      o.p.setAttribute('d', `M${sx},${sy} Q${mx},${my} ${ex},${ey}`);
      o.L = o.p.getTotalLength(); o.p.style.strokeDasharray = o.e.dashed ? '' : o.L;
      if (o.lb) { const m = o.p.getPointAtLength(o.L / 2); o.lb.style.left = m.x + 'px'; o.lb.style.top = m.y + 'px'; }
      o.ready = true;
    });
  });
  return lt => {
    hd(lt);
    Object.values(map).forEach((o, i) => { const p = E.outCubic(P(lt, o.t, .45)); setOp(o.el, Math.max(p, dg * E.outCubic(P(lt, Math.min(o.t, .2 + i * .05), .5)))); setTf(o.el, `translate(-50%,-50%) scale(${lerp(.9, 1, p).toFixed(4)})`); });
    eparts.forEach(o => {
      if (!o.ready) return;
      const p = E.inOutCubic(P(lt, o.t, .6));
      if (o.e.dashed) setOp(o.p, p); else { o.p.style.strokeDashoffset = (o.L * (1 - p)).toFixed(2); setOp(o.p, p > 0 ? 1 : 0); }
      headOn(o.p, o.e.dashed || p > .97, `url(#ah${ctx.id})`);   // the arrowhead arrives with the line's end, never before it
      if (o.lb) setOp(o.lb, P(lt, o.t + .4, .3));
    });
  };
};

S.quote = (root, v, sc) => {
  root.classList.add('center');
  const q = h('div', 'quote-mark', root, '&ldquo;');
  const t = h('blockquote', 'quote fit', root);
  const ws = wordSpans(t, v.text);
  const by = v.by ? h('div', 'quote-by', root, '— ' + rich(v.by) + (v.role ? `<span class="role">${rich(v.role)}</span>` : '')) : null;
  const span = Math.min(2.2, sc.dur * .45);
  return lt => {
    inUp(q, E.outCubic(P(lt, 0, .5)), 10);
    ws.forEach((w, i) => setOp(w, E.outCubic(P(lt, .25 + span * i / ws.length, .35))));
    if (by) inUp(by, E.outCubic(P(lt, .4 + span, .5)), 12);
  };
};

S.equation = (root, v, sc) => {
  root.classList.add('center');
  const hd = header(root, v, 'center-text');
  const eq = h('div', 'equation', root, v.latex ? tex(v.latex, true) : (v.mathml || esc(v.text || '')));
  const notes = (v.notes || []).map(n => h('div', 'eq-note', root, rich(txt(n))));
  const times = revealTimes(v.notes || [], sc, { lead: 1.2 });
  const cap = v.caption ? h('div', 'subtitle', root, rich(v.caption)) : null;
  // highlight terms tagged with \term{id}{...}
  const hls = (v.highlights || []).map(x => ({ x, els: [...eq.querySelectorAll('.tm-' + x.term)], t: cueAt(sc, x.cue ?? x.at, 1) }));
  hls.forEach(o => o.els.forEach(e => e.style.setProperty('--hc', `var(--m-${o.x.color || 'yellow'})`)));
  return lt => {
    hd(lt);
    const p = E.outCubic(P(lt, .2, .7));
    setOp(eq, p); setTf(eq, p >= 1 ? 'none' : `translateY(calc(var(--u) * ${((1 - p) * 16).toFixed(2)}))`);
    notes.forEach((n, i) => inUp(n, E.outCubic(P(lt, times[i], .5)), 12));
    if (cap) inUp(cap, E.outCubic(P(lt, .9, .5)), 12);
    hls.forEach(o => o.els.forEach(e => e.classList.toggle('tm-on', step(lt, o.t))));
  };
};

S.code = (root, v, sc, ctx) => {
  const hd = header(root, v);
  const win = h('div', 'code-win fitbox', root);
  const bar = h('div', 'code-bar', win, `<span class="cb-file">${esc(v.file || v.lang || '')}</span>`);
  const pre = h('div', 'code', win);
  const lines = String(v.code || '').replace(/\t/g, '  ').replace(/\n+$/, '').split('\n');
  const lineEls = lines.map((ln, i) => {
    const row = h('div', 'cl', pre, `<span class="ln-no">${i + 1}</span>`);
    const tx = h('span', 'ln-tx', row, hiCode(ln, v.lang) || ' ');
    return { row, tx, len: ln.length };
  });
  const total = lines.reduce((a, s) => a + s.length + 1, 0);
  const typing = v.typing !== false;
  const typeDur = typing ? Math.min(sc.dur * .5, Math.max(.8, total / 55)) : 0;
  const hls = (v.highlight || []).map(x => typeof x === 'number' ? { line: x } : x);
  const htimes = revealTimes(hls, sc, { lead: .5 + typeDur });
  if (lines.length > 14) win.classList.add('small');
  // a short block is set large (it is the whole frame's subject); long blocks keep the base size or shrink to fit
  if (v.grow !== false) ctx.layout(() => growFit(root, [win], v.grow ?? (lines.length <= 6 ? 1.55 : lines.length <= 10 ? 1.35 : lines.length <= 14 ? 1.15 : 1)));
  const cont = contIn();
  return lt => {
    hd(lt);
    setOp(win, cont ? 1 : E.outCubic(P(lt, .1, .4)));
    let n = typing ? Math.floor(total * P(lt, .4, typeDur)) : total;
    lineEls.forEach(o => {
      const take = Math.max(0, Math.min(o.len, n)); n -= o.len + 1;
      const f = o.len ? take / o.len : (n >= -1 ? 1 : 0);
      o.tx.style.clipPath = f >= 1 ? '' : `inset(0 ${((1 - f) * 100).toFixed(2)}% 0 0)`;
      o.row.classList.toggle('typing', take > 0 && take < o.len);
      o.row.classList.remove('hl');
    });
    const anyOn = hls.some((x, k) => step(lt, htimes[k]));
    hls.forEach((x, k) => {
      const on = step(lt, htimes[k]) && (htimes[k + 1] == null || !step(lt, htimes[k + 1]) || x.keep);
      const lns = Array.isArray(x.line) ? x.line : [x.line];
      if (on) lns.forEach(l => lineEls[l - 1]?.row.classList.add('hl'));
    });
    win.classList.toggle('focus', anyOn && v.dim !== false);
  };
};

S.cards = (root, v, sc) => {
  const hd = header(root, v);
  const items = v.items || [];
  const grid = h('div', 'cards n' + items.length, root);
  const els = items.map((it, i) => {
    const c = h('div', 'card', grid);
    h('div', 'card-icon', c, it.icon ? esc(it.icon) : String(i + 1).padStart(2, '0'));
    h('div', 'card-title', c, rich(it.title ?? txt(it)));
    if (it.text) h('div', 'card-text', c, rich(it.text));
    return c;
  });
  const times = revealTimes(items, sc, { lead: .4 }), g = ghostOf(v);
  return lt => {
    hd(lt);
    els.forEach((e, i) => { ghostUp(e, lt, times[i], i, g, 20); e.classList.toggle('active', step(lt, times[i]) && !(times[i + 1] != null && step(lt, times[i + 1]))); });
  };
};

S.checklist = (root, v, sc) => {
  const hd = header(root, v);
  const list = h('div', 'checklist', root);
  const items = v.items || [];
  const els = items.map(it => { const r = h('div', 'ck', list); const b = h('div', 'ck-box', r, '<svg viewBox="0 0 24 24"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>'); h('div', 'ck-text', r, rich(txt(it))); return { r, path: b.querySelector('path') }; });
  const times = revealTimes(items, sc), g = ghostOf(v);
  return lt => {
    hd(lt);
    els.forEach((o, i) => { ghostUp(o.r, lt, times[i], i, g, 12); o.path.style.strokeDashoffset = (30 * (1 - E.outCubic(P(lt, times[i] + .25, .35)))).toFixed(2); });
  };
};

S.rank = (root, v, sc) => {
  root.classList.add('center');
  const n = h('div', 'rank-num', root, '#' + esc(v.rank));
  const t = h('h2', 'rank-title fit', root, rich(v.title));
  const tx = v.text ? h('div', 'subtitle', root, rich(v.text)) : null;
  return lt => {
    inScale(n, E.outBack(P(lt, 0, .5)), .6);
    inUp(t, E.outCubic(P(lt, .3, .5)), 24);
    if (tx) inUp(tx, E.outCubic(P(lt, .6, .5)), 12);
  };
};

S.outro = (root, v, sc) => {
  root.classList.add('center');
  const t = h('h1', 'title fit', root);
  const ws = wordSpans(t, v.title || 'Thanks for watching');
  const bar = h('div', 'rule', root);
  const sub = v.subtitle ? h('div', 'subtitle', root, rich(v.subtitle)) : null;
  const cta = v.cta ? h('div', 'cta', root, rich(v.cta)) : null;
  return lt => {
    ws.forEach((w, i) => inUp(w, E.outCubic(P(lt, .1 + i * .06, .5)), 30));
    setTf(bar, `scaleX(${E.inOutCubic(P(lt, .3 + ws.length * .06, .6)).toFixed(4)})`);
    if (sub) inUp(sub, E.outCubic(P(lt, .5, .5)), 12);
    if (cta) inScale(cta, E.outBack(P(lt, .9, .5)), .85);
  };
};

// scope custom CSS to its scene so recipe class names can't leak into the engine or other scenes
function scopeCss(css, sel) {
  let out = '', depth = 0, buf = '';
  for (const ch of css) {
    if (ch === '{') {
      if (depth === 0) { const s = buf.trim(); out += s.startsWith('@') ? s + '{' : s.split(',').map(x => `${sel} ${x.trim()}`).join(',') + '{'; buf = ''; }
      else { buf += ch; }
      depth++;
      if (depth > 1) { out += buf; buf = ''; }
    } else if (ch === '}') { depth--; out += buf + '}'; buf = ''; }
    else buf += ch;
  }
  return out + buf;
}
const htmlCss = new Set();
function safeFragment(html) {
  const tpl = document.createElement('template'); tpl.innerHTML = String(html);   // template content is inert: nothing loads or runs
  tpl.content.querySelectorAll('script,iframe,object,embed,frame,frameset,link,meta,base,form,foreignObject').forEach(e => e.remove());
  tpl.content.querySelectorAll('*').forEach(e => [...e.attributes].forEach(a => {
    const n = a.name.toLowerCase(), val = a.value.replace(/[\s\u0000-\u001f]/g, '').toLowerCase();
    if (n.startsWith('on') || n === 'srcdoc' || ((n === 'href' || n === 'src' || n === 'xlink:href' || n === 'action' || n === 'formaction') && /^(javascript|vbscript|data:text\/html)/.test(val))) e.removeAttribute(a.name);
  }));
  return document.importNode(tpl.content, true);
}
S.html = (root, v, sc, ctx) => {
  const scope = 'hx' + ctx.id; root.classList.add(scope);
  if (v.css && !htmlCss.has(scope)) { htmlCss.add(scope); h('style', null, document.head, scopeCss(v.css, '.' + scope)); }
  // Markup is parsed inert and scrubbed (no <script>/<iframe>/handlers/javascript: URLs). Author JS runs only when the
  // spec opts in with "allowScripts": true at the top level — never for specs drafted from untrusted sources.
  root.appendChild(safeFragment(v.html || ''));
  let fn = null;
  if (v.js && SPEC.allowScripts === true) fn = new Function('el', 't', 'd', 'ctx', v.js);
  else if (v.js) (window.__errors || []).push(`scene ${ctx.id + 1} (html): js ignored — set "allowScripts": true on the video to run custom scripts`);
  const c = { E, P, clamp, lerp, rich, tex, h, sc, W, H, VERT, rng, step, live };
  return lt => {
    // custom code is opaque: assume it animates for the whole scene unless it declares "static_after"
    live(0, v.static_after ?? Infinity);
    if (fn) fn(root, lt, sc.dur, c);
  };
};
