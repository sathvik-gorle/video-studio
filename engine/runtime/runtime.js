/* Video Studio runtime: deterministic, frame-seekable scene engine.
 * window.__SPEC  = video.json (+ _w, _h, _fps)
 * window.__TL    = timeline.json (scene starts/durations, phrases, cues, captions)
 * window.seek(t) renders the frame at time t (seconds). No CSS transitions; everything is a pure function of t.
 */
(function () {
  const SPEC = window.__SPEC, TL = window.__TL;
  const W = SPEC._w, H = SPEC._h, VERT = H > W;
  const stage = document.getElementById('stage');
  stage.style.width = W + 'px'; stage.style.height = H + 'px';
  document.documentElement.style.setProperty('--u', (Math.min(W, H) / 1080 * (VERT ? (SPEC.verticalScale ?? 1.22) : 1)) + 'px');
  stage.classList.add(VERT ? 'vertical' : (W === H ? 'square' : 'landscape'));

  // ---------- helpers ----------
  const clamp = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x));
  const lerp = (a, b, t) => a + (b - a) * t;
  const E = {
    lin: t => t,
    outCubic: t => 1 - Math.pow(1 - t, 3),
    inOutCubic: t => t < .5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2,
    outBack: t => { const c1 = 1.70158, c3 = c1 + 1; return 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2); },
    outExpo: t => t >= 1 ? 1 : 1 - Math.pow(2, -10 * t),
    outQuint: t => 1 - Math.pow(1 - t, 5),
  };
  const P = (t, a, d) => d <= 0 ? (t >= a ? 1 : 0) : clamp((t - a) / d);
  function h(tag, cls, parent, html) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (html != null) e.innerHTML = html;
    if (parent) parent.appendChild(e);
    return e;
  }
  const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  // **accent**  ==marker==  __underline__
  function rich(s) {
    return esc(s).replace(/\*\*(.+?)\*\*/g, '<span class="acc">$1</span>')
      .replace(/==(.+?)==/g, '<span class="mark"><span class="mark-bg"></span><span class="mark-tx">$1</span></span>')
      .replace(/__(.+?)__/g, '<span class="ul">$1</span>');
  }
  // split rich text into word spans (keeps accent classes)
  function wordSpans(parent, s) {
    const out = [];
    const re = /(\*\*.+?\*\*|==.+?==|[^\s*=]+(?:[*=](?![*=])[^\s*=]*)*)/g;
    const toks = String(s ?? '').match(re) || [];
    toks.forEach((tok, i) => {
      let cls = 'w', txt = tok;
      if (/^\*\*.+\*\*$/.test(tok)) { cls += ' acc'; txt = tok.slice(2, -2); }
      else if (/^==.+==$/.test(tok)) { cls += ' acc hl'; txt = tok.slice(2, -2); }
      // multi-word accent groups become one span (keeps them together)
      const sp = h('span', cls, parent, esc(txt));
      out.push(sp);
      if (i < toks.length - 1) parent.appendChild(document.createTextNode(' '));
    });
    return out;
  }
  function inUp(el, p, dist = 40, blur = true) {
    el.style.opacity = p;
    el.style.transform = `translateY(calc(var(--u) * ${(1 - p) * dist}))`;
    el.style.filter = blur && p < 1 ? `blur(${(1 - p) * 8}px)` : 'none';
  }
  function inScale(el, p, from = .85) {
    el.style.opacity = clamp(p * 1.4);
    el.style.transform = `scale(${lerp(from, 1, p)})`;
  }
  function fmtNum(v, dec = 0, sep = true) {
    const s = Number(v).toFixed(dec);
    if (!sep) return s;
    const [a, b] = s.split('.');
    return a.replace(/\B(?=(\d{3})+(?!\d))/g, ',') + (b ? '.' + b : '');
  }
  // seeded RNG (deterministic backgrounds)
  function rng(seed) { let s = seed >>> 0; return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296); }

  // ---------- timing for reveals ----------
  // Returns local reveal times for n items. Priority: item.at (secs) > item.cue (word in narration) > phrase beats > even spread.
  function revealTimes(items, sc, opts = {}) {
    const n = items.length, dur = sc.dur;
    const lead = opts.lead ?? 0.35, endFrac = opts.endFrac ?? 0.72;
    const beats = (sc.phrases || []).map(p => p.start);
    let base;
    if (beats.length >= n + 1 && beats.length <= n + 2) base = beats.slice(beats.length - n);
    else if (beats.length === n) base = beats.slice();
    else {
      const a = lead + (opts.headingDelay ?? 0.25), b = Math.max(a + 0.2, dur * endFrac);
      base = items.map((_, i) => n === 1 ? a : a + (b - a) * i / (n - 1));
    }
    return items.map((it, i) => {
      if (it && typeof it === 'object') {
        if (typeof it.at === 'number') return it.at;
        if (it.cue && sc.cues && sc.cues[it.cue] != null) return sc.cues[it.cue];
      }
      return Math.max(lead, base[i] ?? base[base.length - 1]);
    });
  }
  const txt = it => (it && typeof it === 'object') ? (it.text ?? it.title ?? '') : it;

  // ---------- scene builders ----------
  // each: (root, v, sc) => update(lt)
  const S = {};

  S.title = (root, v, sc) => {
    root.classList.add('center');
    const box = h('div', 'title-box', root);
    const k = v.kicker ? h('div', 'kicker', box, rich(v.kicker)) : null;
    const t = h('h1', 'title fit', box);
    const ws = wordSpans(t, v.title);
    const bar = h('div', 'bar', box);
    const sub = v.subtitle ? h('div', 'subtitle', box, rich(v.subtitle)) : null;
    return lt => {
      if (k) inUp(k, E.outCubic(P(lt, .05, .5)), 20, false);
      ws.forEach((w, i) => inUp(w, E.outCubic(P(lt, .15 + i * .07, .6)), 60));
      bar.style.transform = `scaleX(${E.inOutCubic(P(lt, .35 + ws.length * .07, .7))})`;
      if (sub) inUp(sub, E.outCubic(P(lt, .6 + ws.length * .07, .6)), 24);
    };
  };

  S.statement = (root, v, sc) => {
    root.classList.add('center');
    const t = h('div', 'statement fit', root);
    const ws = wordSpans(t, v.text);
    const sub = v.sub ? h('div', 'subtitle', root, rich(v.sub)) : null;
    const span = Math.min(1.6, Math.max(.6, sc.dur * .35));
    return lt => {
      ws.forEach((w, i) => {
        const p = E.outCubic(P(lt, .1 + span * i / Math.max(1, ws.length), .45));
        inUp(w, p, 30);
        if (w.classList.contains('hl')) w.style.backgroundSize = `${E.inOutCubic(P(lt, .3 + span + .2, .5)) * 100}% 100%`;
      });
      if (sub) inUp(sub, E.outCubic(P(lt, .4 + span, .6)), 20);
    };
  };

  S.bullets = (root, v, sc) => {
    const head = v.heading ? h('h2', 'heading', root, rich(v.heading)) : null;
    const list = h('div', 'bullets', root);
    const items = v.items || [];
    const els = items.map((it, i) => {
      const row = h('div', 'bullet', list);
      h('div', 'b-mark', row, v.numbered === false ? '' : (v.numbered ? String(i + 1) : ''));
      const body = h('div', 'b-body', row);
      h('div', 'b-text', body, rich(txt(it)));
      if (it && typeof it === 'object' && it.sub) h('div', 'b-sub', body, rich(it.sub));
      return row;
    });
    const times = revealTimes(items, sc);
    return lt => {
      if (head) inUp(head, E.outCubic(P(lt, .05, .5)), 30);
      els.forEach((e, i) => {
        const p = E.outCubic(P(lt, times[i], .5));
        e.style.opacity = p;
        e.style.transform = `translateX(calc(var(--u) * ${(1 - p) * -60}))`;
        const later = times[i + 1] != null && lt > times[i + 1] + .2 && v.focus !== false;
        e.classList.toggle('dim', !!later);
      });
    };
  };

  S.stat = (root, v, sc) => {
    root.classList.add('center');
    const stats = v.stats || [{ value: v.value, prefix: v.prefix, suffix: v.suffix, decimals: v.decimals, label: v.label, sub: v.sub, ring: v.ring, from: v.from }];
    const head = v.heading ? h('h2', 'heading center-text', root, rich(v.heading)) : null;
    const row = h('div', 'stats n' + stats.length, root);
    const parts = stats.map(s => {
      const c = h('div', 'stat', row);
      let ring = null;
      if (s.ring != null) {
        const NS = 'http://www.w3.org/2000/svg';
        const svg = document.createElementNS(NS, 'svg'); svg.setAttribute('viewBox', '0 0 100 100'); svg.classList.add('ring');
        const bg = document.createElementNS(NS, 'circle'); bg.setAttribute('cx', 50); bg.setAttribute('cy', 50); bg.setAttribute('r', 44); bg.setAttribute('class', 'ring-bg');
        const fg = document.createElementNS(NS, 'circle'); fg.setAttribute('cx', 50); fg.setAttribute('cy', 50); fg.setAttribute('r', 44); fg.setAttribute('class', 'ring-fg');
        fg.style.strokeDasharray = 276.46; fg.style.strokeDashoffset = 276.46;
        svg.append(bg, fg); c.appendChild(svg); ring = fg;
      }
      const numWrap = h('div', 'stat-numwrap', c);
      if (ring) numWrap.appendChild(ring.ownerSVGElement);
      const num = h('div', 'stat-num', numWrap);
      const lab = s.label ? h('div', 'stat-label', c, rich(s.label)) : null;
      const sub = s.sub ? h('div', 'stat-sub', c, rich(s.sub)) : null;
      return { s, c, num, lab, sub, ring };
    });
    const times = revealTimes(stats, sc, { lead: .3, endFrac: .45 });
    let sized = false;
    return lt => {
      if (!sized) { sized = true; parts.forEach(o => { if (!o.ring) return; o.num.innerHTML = `<span class="pre">${esc(o.s.prefix || '')}</span>${fmtNum(o.s.value, o.s.decimals || 0)}<span class="suf">${esc(o.s.suffix || '')}</span>`; const r = o.num.getBoundingClientRect(); const d = Math.max(r.width * 1.18, r.height * 2.3); const svg = o.ring.ownerSVGElement; svg.style.width = svg.style.height = d + 'px'; }); }
      if (head) inUp(head, E.outCubic(P(lt, .05, .5)), 24);
      parts.forEach((o, i) => {
        const t0 = times[i];
        inScale(o.c, E.outBack(P(lt, t0, .55)), .8);
        const cp = E.outExpo(P(lt, t0 + .1, Math.min(1.8, Math.max(.9, sc.dur * .3))));
        const val = lerp(o.s.from ?? 0, Number(o.s.value), cp);
        o.num.innerHTML = `<span class="pre">${esc(o.s.prefix || '')}</span>${fmtNum(val, o.s.decimals || 0, o.s.sep !== false)}<span class="suf">${esc(o.s.suffix || '')}</span>`;
        if (o.ring) o.ring.style.strokeDashoffset = 276.46 * (1 - clamp(o.s.ring / 100) * cp);
        if (o.lab) inUp(o.lab, E.outCubic(P(lt, t0 + .35, .5)), 16);
        if (o.sub) inUp(o.sub, E.outCubic(P(lt, t0 + .6, .5)), 12);
      });
    };
  };

  S.chart = (root, v, sc) => {
    const head = v.heading ? h('h2', 'heading', root, rich(v.heading)) : null;
    const wrap = h('div', 'chart-wrap', root);
    const kind = v.chart || 'bar';
    const NS = 'http://www.w3.org/2000/svg';
    const ups = [];
    const unit = (x, d = v.decimals || 0) => `${v.prefix || ''}${fmtNum(x, d)}${v.suffix || ''}`;
    if (kind === 'bar' || kind === 'hbar') {
      const horiz = kind === 'hbar' || (VERT && (v.data || []).length > 3);
      const box = h('div', horiz ? 'hbars' : 'vbars', wrap);
      const data = v.data || [];
      const max = v.max ?? Math.max(...data.map(d => Math.abs(d.value))) * 1.08;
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
          const f = clamp(d.value / max) * p;
          if (horiz) fill.style.width = (f * 100) + '%'; else fill.style.height = (f * 100) + '%';
          val.textContent = unit(d.value * p);
          col.style.opacity = clamp(P(lt, times[i] - .15, .3));
        });
      });
    } else if (kind === 'line') {
      const series = v.series || [{ name: v.name, values: v.values }];
      const labels = v.labels || [];
      const svg = document.createElementNS(NS, 'svg');
      const VW = 1000, VH = VERT ? 900 : 520, pad = { l: 20, r: 120, t: 30, b: 60 };
      svg.setAttribute('viewBox', `0 0 ${VW} ${VH}`); svg.classList.add('line-svg'); wrap.appendChild(svg);
      const all = series.flatMap(s => s.values);
      const lo = v.min ?? Math.min(0, ...all), hi = v.max ?? Math.max(...all) * 1.05;
      const X = i => pad.l + (VW - pad.l - pad.r) * (i / Math.max(1, series[0].values.length - 1));
      const Y = y => VH - pad.b - (VH - pad.t - pad.b) * ((y - lo) / (hi - lo || 1));
      for (let g = 0; g <= 4; g++) {
        const ln = document.createElementNS(NS, 'line');
        const yy = pad.t + (VH - pad.t - pad.b) * g / 4;
        ln.setAttribute('x1', pad.l); ln.setAttribute('x2', VW - pad.r); ln.setAttribute('y1', yy); ln.setAttribute('y2', yy); ln.setAttribute('class', 'grid-ln');
        svg.appendChild(ln);
      }
      const lab = (x, y, s, cls) => { const t = document.createElementNS(NS, 'text'); t.setAttribute('x', x); t.setAttribute('y', y); t.setAttribute('class', cls); t.textContent = s; svg.appendChild(t); return t; };
      if (labels.length) {
        const nv = series[0].values.length;
        const LX = k => labels.length === nv ? X(k) : pad.l + (VW - pad.l - pad.r) * (k / Math.max(1, labels.length - 1));
        const idx = labels.length <= 6 ? labels.map((_, k) => k) : [0, Math.floor((labels.length - 1) / 2), labels.length - 1];
        [...new Set(idx)].forEach(i => lab(LX(i), VH - 14, labels[i], 'ax-lab' + (i === 0 ? ' start' : i === labels.length - 1 ? ' end' : '')));
      }
      const drawDur = Math.max(1.2, sc.dur * .6);
      series.forEach((s, si) => {
        const pts = s.values.map((y, i) => [X(i), Y(y)]);
        const d = pts.map((p, i) => (i ? 'L' : 'M') + p[0].toFixed(1) + ' ' + p[1].toFixed(1)).join(' ');
        const area = document.createElementNS(NS, 'path');
        area.setAttribute('d', d + ` L ${pts[pts.length - 1][0]} ${VH - pad.b} L ${pts[0][0]} ${VH - pad.b} Z`);
        area.setAttribute('class', 'area s' + si); svg.appendChild(area);
        const path = document.createElementNS(NS, 'path'); path.setAttribute('d', d); path.setAttribute('class', 'ln s' + si);
        if (s.color) path.style.stroke = s.color;
        svg.appendChild(path);
        const L = path.getTotalLength(); path.style.strokeDasharray = L;
        const dot = document.createElementNS(NS, 'circle'); dot.setAttribute('r', 9); dot.setAttribute('class', 'dot s' + si); svg.appendChild(dot);
        const vl = lab(0, 0, '', 'val-lab s' + si);
        const t0 = .4 + si * .3;
        ups.push(lt => {
          const p = E.inOutCubic(P(lt, t0, drawDur));
          path.style.strokeDashoffset = L * (1 - p);
          area.style.opacity = .9 * E.outCubic(P(lt, t0 + drawDur * .6, .8));
          const pt = path.getPointAtLength(L * p);
          dot.setAttribute('cx', pt.x); dot.setAttribute('cy', pt.y);
          vl.setAttribute('x', pt.x + 16); vl.setAttribute('y', pt.y + 8);
          const k = Math.min(s.values.length - 1, Math.round(p * (s.values.length - 1)));
          vl.textContent = (s.name ? s.name + ' ' : '') + unit(s.values[k]);
          dot.style.opacity = vl.style.opacity = p > 0 ? 1 : 0;
        });
      });
    } else if (kind === 'donut') {
      const data = v.data || [];
      const total = data.reduce((a, d) => a + d.value, 0) || 1;
      const row = h('div', 'donut-row', wrap);
      const dbox = h('div', 'donut-box', row);
      const svg = document.createElementNS(NS, 'svg'); svg.setAttribute('viewBox', '0 0 200 200'); svg.classList.add('donut'); dbox.appendChild(svg);
      const legend = h('div', 'legend', row);
      const C = 2 * Math.PI * 80; let acc = 0;
      const times = revealTimes(data, sc, { lead: .4, endFrac: .6 });
      data.forEach((d, i) => {
        const c = document.createElementNS(NS, 'circle');
        c.setAttribute('cx', 100); c.setAttribute('cy', 100); c.setAttribute('r', 80); c.setAttribute('class', 'seg c' + (i % 6));
        if (d.color) c.style.stroke = d.color;
        c.setAttribute('transform', `rotate(${-90 + acc / total * 360} 100 100)`);
        svg.appendChild(c);
        const frac = d.value / total; acc += d.value;
        const li = h('div', 'lg-item', legend, `<span class="sw c${i % 6}"${d.color ? ` style="background:${esc(d.color)}"` : ''}></span><span class="lg-t">${rich(d.label)}</span><span class="lg-v">${Math.round(frac * 100)}%</span>`);
        ups.push(lt => {
          const p = E.inOutCubic(P(lt, times[i], .8));
          c.style.strokeDasharray = `${C * frac * p} ${C}`;
          inUp(li, E.outCubic(P(lt, times[i], .5)), 16, false);
        });
      });
      if (v.center) { const ct = h('div', 'donut-center', row.querySelector('.donut-box'), rich(v.center)); ups.push(lt => { ct.style.opacity = E.outCubic(P(lt, .6, .6)); }); }
    }
    if (v.note) { const n = h('div', 'chart-note', root, rich(v.note)); ups.push(lt => inUp(n, E.outCubic(P(lt, sc.dur * .55, .6)), 12)); }
    if (v.source) h('div', 'source', root, 'Source: ' + esc(v.source));
    return lt => { if (head) inUp(head, E.outCubic(P(lt, .05, .5)), 24); ups.forEach(u => u(lt)); };
  };

  S.compare = (root, v, sc) => {
    const head = v.heading ? h('h2', 'heading center-text', root, rich(v.heading)) : null;
    const row = h('div', 'compare', root);
    const sides = [v.left || {}, v.right || {}];
    const cols = sides.map((s, k) => {
      const c = h('div', 'cmp-col ' + (k ? 'right' : 'left') + (s.tone ? ' ' + s.tone : ''), row);
      h('div', 'cmp-title', c, rich(s.title));
      const items = (s.items || []).map(it => h('div', 'cmp-item', c, rich(txt(it))));
      return { c, items, raw: s.items || [] };
    });
    const vs = h('div', 'vs', row, esc(v.vs ?? 'vs'));
    const n = Math.max(cols[0].items.length, cols[1].items.length);
    const seq = []; for (let i = 0; i < n; i++) { if (cols[0].items[i]) seq.push([0, i]); if (cols[1].items[i]) seq.push([1, i]); }
    const times = revealTimes(seq.map(([k, i]) => cols[k].raw[i]), sc, { lead: 1.0 });
    return lt => {
      if (head) inUp(head, E.outCubic(P(lt, .05, .5)), 24);
      cols.forEach((o, k) => { const p = E.outCubic(P(lt, .15 + k * .15, .6)); o.c.style.opacity = p; o.c.style.transform = `translateX(calc(var(--u) * ${(1 - p) * (k ? 80 : -80)}))`; });
      inScale(vs, E.outBack(P(lt, .55, .5)), .3);
      seq.forEach(([k, i], j) => inUp(cols[k].items[i], E.outCubic(P(lt, times[j], .45)), 18, false));
    };
  };

  S.timeline = (root, v, sc) => {
    const head = v.heading ? h('h2', 'heading', root, rich(v.heading)) : null;
    const tl = h('div', 'tl' + (VERT ? ' tl-v' : ''), root);
    const line = h('div', 'tl-line', tl);
    const fill = h('div', 'tl-fill', line);
    const evs = v.events || [];
    const els = evs.map((e, i) => {
      const it = h('div', 'tl-ev ' + (i % 2 ? 'b' : 'a'), tl);
      const pos = evs.length === 1 ? 50 : 4 + 92 * i / (evs.length - 1);
      it.style[VERT ? 'top' : 'left'] = pos + '%';
      h('div', 'tl-dot', it);
      const card = h('div', 'tl-card', it);
      h('div', 'tl-date', card, rich(e.date));
      h('div', 'tl-title', card, rich(e.title));
      if (e.text) h('div', 'tl-text', card, rich(e.text));
      return { it, card, pos };
    });
    const times = revealTimes(evs, sc, { lead: .5 });
    return lt => {
      if (head) inUp(head, E.outCubic(P(lt, .05, .5)), 24);
      let cur = 0;
      els.forEach((o, i) => {
        const p = E.outBack(P(lt, times[i], .55));
        o.it.style.opacity = clamp(p * 1.5);
        o.card.style.transform = `scale(${lerp(.7, 1, clamp(p))})`;
        if (lt >= times[i]) cur = o.pos;
        o.it.classList.toggle('active', lt >= times[i] && (times[i + 1] == null || lt < times[i + 1]));
      });
      const target = E.outCubic(P(lt, 0, .8)) * cur;
      fill.style[VERT ? 'height' : 'width'] = target + '%';
    };
  };

  S.flow = (root, v, sc) => {
    const head = v.heading ? h('h2', 'heading', root, rich(v.heading)) : null;
    const box = h('div', 'flow' + (VERT || (v.steps || []).length > 4 && v.wrap ? ' flow-v' : ''), root);
    const steps = v.steps || [];
    const els = [];
    steps.forEach((s, i) => {
      if (i) { const a = h('div', 'flow-arrow', box); h('div', 'fa-line', a); h('div', 'fa-head', a); els.push({ arrow: a }); }
      const n = h('div', 'flow-node', box);
      h('div', 'fn-idx', n, s.icon ? esc(s.icon) : String(i + 1));
      h('div', 'fn-title', n, rich(typeof s === 'object' ? (s.title ?? s.text ?? '') : s));
      if (typeof s === 'object' && s.title == null) s = { ...s, text: null };
      if (s.text) h('div', 'fn-text', n, rich(s.text));
      els.push({ node: n });
    });
    const times = revealTimes(steps, sc, { lead: .4 });
    return lt => {
      if (head) inUp(head, E.outCubic(P(lt, .05, .5)), 24);
      let k = 0;
      els.forEach(o => {
        if (o.node) { inScale(o.node, E.outBack(P(lt, times[k], .5)), .7); o.node.classList.toggle('active', lt >= times[k] && (times[k + 1] == null || lt < times[k + 1])); k++; }
        else { const p = E.inOutCubic(P(lt, times[k] - .35, .35)); o.arrow.style.setProperty('--p', p); o.arrow.style.opacity = p > 0 ? 1 : 0; }
      });
    };
  };

  S.diagram = (root, v, sc) => {
    const head = v.heading ? h('h2', 'heading', root, rich(v.heading)) : null;
    const area = h('div', 'diagram', root);
    const NS = 'http://www.w3.org/2000/svg';
    const svg = document.createElementNS(NS, 'svg'); svg.classList.add('dg-svg'); area.appendChild(svg);
    const defs = document.createElementNS(NS, 'defs');
    defs.innerHTML = '<marker id="ah" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" class="ah"/></marker>';
    svg.appendChild(defs);
    const nodes = v.nodes || [], edges = v.edges || [];
    const map = {};
    const ntimes = revealTimes(nodes, sc, { lead: .3, endFrac: .6 });
    nodes.forEach((n, i) => {
      const el = h('div', 'dg-node' + (n.style ? ' ' + n.style : ''), area, (n.icon ? `<div class="dg-icon">${esc(n.icon)}</div>` : '') + `<div class="dg-label">${rich(n.label)}</div>` + (n.sub ? `<div class="dg-sub">${rich(n.sub)}</div>` : ''));
      el.style.left = n.x + '%'; el.style.top = n.y + '%';
      map[n.id] = { el, n, t: ntimes[i] };
    });
    const eparts = edges.map(e => {
      const p = document.createElementNS(NS, 'path'); p.setAttribute('class', 'dg-edge' + (e.dashed ? ' dashed' : '')); p.setAttribute('marker-end', 'url(#ah)'); svg.appendChild(p);
      let lb = null; if (e.label) { lb = document.createElementNS(NS, 'text'); lb.setAttribute('class', 'dg-elab'); lb.textContent = e.label; svg.appendChild(lb); }
      return { e, p, lb, L: 0, ready: false };
    });
    function layout() {
      const R = area.getBoundingClientRect(); svg.setAttribute('viewBox', `0 0 ${R.width} ${R.height}`);
      eparts.forEach(o => {
        const A = map[o.e.from], B = map[o.e.to]; if (!A || !B) return;
        const ra = A.el.getBoundingClientRect(), rb = B.el.getBoundingClientRect();
        const ax = ra.left + ra.width / 2 - R.left, ay = ra.top + ra.height / 2 - R.top, bx = rb.left + rb.width / 2 - R.left, by = rb.top + rb.height / 2 - R.top;
        const clip = (cx, cy, w, hh, dx, dy) => { const s = Math.min(Math.abs((w / 2 + 10) / (dx || 1e-6)), Math.abs((hh / 2 + 10) / (dy || 1e-6))); return [cx + dx * s, cy + dy * s]; };
        const dx = bx - ax, dy = by - ay;
        const [sx, sy] = clip(ax, ay, ra.width, ra.height, dx, dy), [ex, ey] = clip(bx, by, rb.width, rb.height, -dx, -dy);
        const bend = o.e.curve ?? 0; const mx = (sx + ex) / 2 - dy * bend, my = (sy + ey) / 2 + dx * bend;
        o.p.setAttribute('d', `M${sx},${sy} Q${mx},${my} ${ex},${ey}`);
        o.L = o.p.getTotalLength(); o.p.style.strokeDasharray = o.L;
        if (o.lb) { const m = o.p.getPointAtLength(o.L / 2); o.lb.setAttribute('x', m.x); o.lb.setAttribute('y', m.y - 12); }
        o.t = Math.max(A.t, B.t) + .25; if (o.e.cue && sc.cues && sc.cues[o.e.cue] != null) o.t = sc.cues[o.e.cue];
        o.ready = true;
      });
    }
    let laid = false;
    return lt => {
      if (head) inUp(head, E.outCubic(P(lt, .05, .5)), 24);
      Object.values(map).forEach(o => { const p = E.outBack(P(lt, o.t, .5)); o.el.style.opacity = clamp(p * 1.5); o.el.style.transform = `translate(-50%,-50%) scale(${lerp(.6, 1, clamp(p))})`; });
      if (!laid) { // measure at full scale once
        const saved = Object.values(map).map(o => o.el.style.transform);
        Object.values(map).forEach(o => o.el.style.transform = 'translate(-50%,-50%)');
        layout(); laid = true;
        Object.values(map).forEach((o, i) => o.el.style.transform = saved[i]);
      }
      eparts.forEach(o => { if (!o.ready) return; const p = E.inOutCubic(P(lt, o.t, .6)); o.p.style.strokeDashoffset = o.L * (1 - p); o.p.style.opacity = p > 0 ? 1 : 0; if (o.lb) o.lb.style.opacity = P(lt, o.t + .4, .3); });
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
      inScale(q, E.outBack(P(lt, 0, .5)), .5);
      ws.forEach((w, i) => { w.style.opacity = E.outCubic(P(lt, .25 + span * i / ws.length, .35)); });
      if (by) inUp(by, E.outCubic(P(lt, .4 + span, .5)), 16);
    };
  };

  S.equation = (root, v, sc) => {
    root.classList.add('center');
    const head = v.heading ? h('h2', 'heading center-text', root, rich(v.heading)) : null;
    const eq = h('div', 'equation', root, v.mathml || esc(v.text || v.latex || ''));
    const notes = (v.notes || []).map(n => h('div', 'eq-note', root, rich(txt(n))));
    const times = revealTimes(v.notes || [], sc, { lead: 1.2 });
    const cap = v.caption ? h('div', 'subtitle', root, rich(v.caption)) : null;
    return lt => {
      if (head) inUp(head, E.outCubic(P(lt, .05, .5)), 24);
      const p = E.outCubic(P(lt, .2, .8));
      eq.style.opacity = p; eq.style.transform = `scale(${lerp(.92, 1, p)})`; eq.style.filter = p < 1 ? `blur(${(1 - p) * 10}px)` : 'none';
      notes.forEach((n, i) => inUp(n, E.outCubic(P(lt, times[i], .5)), 16));
      if (cap) inUp(cap, E.outCubic(P(lt, .9, .5)), 16);
    };
  };

  S.code = (root, v, sc) => {
    const head = v.heading ? h('h2', 'heading', root, rich(v.heading)) : null;
    const win = h('div', 'code-win', root);
    h('div', 'code-bar', win, `<i></i><i></i><i></i><span>${esc(v.file || v.lang || '')}</span>`);
    const pre = h('pre', 'code', win);
    const lines = String(v.code || '').replace(/\t/g, '  ').split('\n');
    const lineEls = lines.map((ln, i) => h('div', 'cl', pre, `<span class="ln-no">${i + 1}</span><span class="ln-tx"></span>`));
    const total = lines.join('\n').length;
    const typeDur = Math.min(sc.dur * .55, Math.max(1, total / 45));
    const hls = (v.highlight || []).map(x => typeof x === 'number' ? { line: x } : x);
    const htimes = revealTimes(hls, sc, { lead: .4 + typeDur });
    return lt => {
      if (head) inUp(head, E.outCubic(P(lt, .05, .5)), 24);
      win.style.opacity = E.outCubic(P(lt, .1, .4));
      let n = Math.floor(total * P(lt, .4, typeDur));
      lineEls.forEach((el, i) => {
        const s = lines[i]; const take = Math.max(0, Math.min(s.length, n)); n -= s.length + 1;
        el.lastChild.textContent = s.slice(0, take);
        el.classList.toggle('typing', take > 0 && take < s.length);
        el.classList.remove('hl');
      });
      hls.forEach((x, k) => { if (lt >= htimes[k] && (htimes[k + 1] == null || lt < htimes[k + 1] || x.keep)) lineEls[x.line - 1]?.classList.add('hl'); });
    };
  };

  S.image = (root, v, sc) => {
    root.classList.add('full');
    const img = h('div', 'kb-img', root);
    img.style.backgroundImage = `url("${v.src}")`;
    const shade = h('div', 'kb-shade ' + (v.shade || 'bottom'), root);
    const box = h('div', 'kb-text', root);
    const t = v.title ? h('h2', 'kb-title', box, rich(v.title)) : null;
    const c = v.caption ? h('div', 'kb-cap', box, rich(v.caption)) : null;
    const pts = (v.points || []).map(p => h('div', 'kb-pt', box, rich(txt(p))));
    const ptimes = revealTimes(v.points || [], sc, { lead: .8 });
    if (v.credit) h('div', 'credit', root, esc(v.credit));
    const from = v.from || [1.08, 0, 0], to = v.to || [1.2, -2, -1.5];
    return lt => {
      const p = E.inOutCubic(clamp(lt / (sc.dur + .5)));
      img.style.transform = `scale(${lerp(from[0], to[0], p)}) translate(${lerp(from[1], to[1], p)}%, ${lerp(from[2], to[2], p)}%)`;
      if (t) inUp(t, E.outCubic(P(lt, .3, .6)), 30);
      if (c) inUp(c, E.outCubic(P(lt, .6, .6)), 20);
      pts.forEach((e, i) => inUp(e, E.outCubic(P(lt, ptimes[i], .5)), 16));
    };
  };

  S.cards = (root, v, sc) => {
    const head = v.heading ? h('h2', 'heading', root, rich(v.heading)) : null;
    const items = v.items || [];
    const grid = h('div', 'cards n' + items.length, root);
    const els = items.map(it => {
      const c = h('div', 'card', grid);
      if (it.icon) h('div', 'card-icon', c, esc(it.icon));
      h('div', 'card-title', c, rich(it.title ?? txt(it)));
      if (it.text) h('div', 'card-text', c, rich(it.text));
      return c;
    });
    const times = revealTimes(items, sc, { lead: .4 });
    return lt => {
      if (head) inUp(head, E.outCubic(P(lt, .05, .5)), 24);
      els.forEach((e, i) => { inScale(e, E.outBack(P(lt, times[i], .55)), .8); e.classList.toggle('active', lt >= times[i] && (times[i + 1] == null || lt < times[i + 1])); });
    };
  };

  S.checklist = (root, v, sc) => {
    const head = v.heading ? h('h2', 'heading', root, rich(v.heading)) : null;
    const list = h('div', 'checklist', root);
    const items = v.items || [];
    const els = items.map(it => { const r = h('div', 'ck', list); const b = h('div', 'ck-box', r, '<svg viewBox="0 0 24 24"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>'); h('div', 'ck-text', r, rich(txt(it))); return { r, path: b.querySelector('path') }; });
    const times = revealTimes(items, sc);
    return lt => {
      if (head) inUp(head, E.outCubic(P(lt, .05, .5)), 24);
      els.forEach((o, i) => { inUp(o.r, E.outCubic(P(lt, times[i], .4)), 16, false); o.path.style.strokeDashoffset = 30 * (1 - E.outCubic(P(lt, times[i] + .25, .35))); });
    };
  };

  S.rank = (root, v, sc) => {
    root.classList.add('center');
    const n = h('div', 'rank-num', root, '#' + esc(v.rank));
    const t = h('h2', 'rank-title fit', root, rich(v.title));
    const tx = v.text ? h('div', 'subtitle', root, rich(v.text)) : null;
    return lt => {
      inScale(n, E.outBack(P(lt, 0, .5)), .3);
      inUp(t, E.outCubic(P(lt, .3, .5)), 30);
      if (tx) inUp(tx, E.outCubic(P(lt, .6, .5)), 16);
    };
  };

  S.outro = (root, v, sc) => {
    root.classList.add('center');
    const t = h('h1', 'title fit', root);
    const ws = wordSpans(t, v.title || 'Thanks for watching');
    const sub = v.subtitle ? h('div', 'subtitle', root, rich(v.subtitle)) : null;
    const cta = v.cta ? h('div', 'cta', root, rich(v.cta)) : null;
    return lt => {
      ws.forEach((w, i) => inUp(w, E.outCubic(P(lt, .1 + i * .06, .5)), 40));
      if (sub) inUp(sub, E.outCubic(P(lt, .5, .5)), 16);
      if (cta) inScale(cta, E.outBack(P(lt, .9, .5)), .7);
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
  let htmlN = 0;
  S.html = (root, v, sc) => {
    const scope = 'hx' + (++htmlN); root.classList.add(scope);
    if (v.css) h('style', null, document.head, scopeCss(v.css, '.' + scope));
    root.innerHTML = v.html || '';
    const fn = v.js ? new Function('el', 't', 'd', 'ctx', v.js) : null;
    const ctx = { E, P, clamp, lerp, rich, h, sc, W, H, VERT, rng };
    return lt => { if (fn) fn(root, lt, sc.dur, ctx); };
  };

  // ---------- background ----------
  const theme = SPEC._theme || {};
  const bgCanvas = h('canvas', 'bg', stage); bgCanvas.width = W; bgCanvas.height = H;
  const g = bgCanvas.getContext('2d');
  const BGS = {};
  const cs = getComputedStyle(stage);
  const col = n => cs.getPropertyValue(n).trim() || '#000';
  BGS.mesh = t => {
    g.fillStyle = col('--bg'); g.fillRect(0, 0, W, H);
    const blobs = [['--glow1', .2, .3, .55, .07, 0], ['--glow2', .8, .7, .6, .05, 2], ['--glow3', .6, .15, .45, .06, 4]];
    g.globalCompositeOperation = 'lighter';
    blobs.forEach(([c, x, y, r, sp, ph]) => {
      const cx = W * (x + .12 * Math.sin(t * sp * 6.28 + ph)), cy = H * (y + .1 * Math.cos(t * sp * 5 + ph));
      const R = Math.max(W, H) * r;
      const gr = g.createRadialGradient(cx, cy, 0, cx, cy, R); gr.addColorStop(0, col(c)); gr.addColorStop(1, 'rgba(0,0,0,0)');
      g.fillStyle = gr; g.fillRect(0, 0, W, H);
    });
    g.globalCompositeOperation = 'source-over';
  };
  BGS.grid = t => {
    BGS.mesh(t * .6);
    g.strokeStyle = col('--gridline'); g.lineWidth = 1;
    const s = Math.min(W, H) / 14, off = (t * 8) % s;
    g.beginPath();
    for (let x = -s + off; x < W + s; x += s) { g.moveTo(x, 0); g.lineTo(x, H); }
    for (let y = -s + off * .5; y < H + s; y += s) { g.moveTo(0, y); g.lineTo(W, y); }
    g.stroke();
  };
  const R0 = rng(7); const stars = Array.from({ length: 220 }, () => [R0(), R0(), R0() * 1.6 + .3, R0()]);
  BGS.stars = t => {
    BGS.mesh(t * .5);
    stars.forEach(([x, y, r, ph]) => {
      const a = .35 + .45 * Math.sin(t * 1.3 + ph * 30);
      g.fillStyle = `rgba(255,255,255,${a})`;
      g.beginPath(); g.arc(((x + t * .004 * r) % 1) * W, y * H, r * Math.min(W, H) / 1080, 0, 6.29); g.fill();
    });
  };
  let grain = null;
  BGS.paper = t => {
    g.fillStyle = col('--bg'); g.fillRect(0, 0, W, H);
    if (!grain) {
      grain = document.createElement('canvas'); grain.width = 512; grain.height = 512; const gg = grain.getContext('2d'); const id = gg.createImageData(512, 512); const r = rng(3);
      for (let i = 0; i < id.data.length; i += 4) { const v = r() * 255; id.data[i] = id.data[i + 1] = id.data[i + 2] = v; id.data[i + 3] = 14; }
      gg.putImageData(id, 0, 0);
    }
    g.fillStyle = g.createPattern(grain, 'repeat'); g.fillRect(0, 0, W, H);
    const vg = g.createRadialGradient(W / 2, H / 2, Math.min(W, H) * .3, W / 2, H / 2, Math.max(W, H) * .75); vg.addColorStop(0, 'rgba(0,0,0,0)'); vg.addColorStop(1, col('--vignette')); g.fillStyle = vg; g.fillRect(0, 0, W, H);
  };
  BGS.stripes = t => {
    BGS.mesh(t);
    g.save(); g.globalAlpha = .06; g.fillStyle = col('--fg');
    const s = Math.min(W, H) / 9, off = (t * 30) % (s * 2);
    g.translate(W / 2, H / 2); g.rotate(-.5);
    for (let x = -W * 1.5 + off; x < W * 1.5; x += s * 2) g.fillRect(x, -H * 1.5, s * .5, H * 3);
    g.restore();
  };
  BGS.solid = t => { g.fillStyle = col('--bg'); g.fillRect(0, 0, W, H); };
  const bgFn = BGS[theme.bg] || BGS.mesh;

  // ---------- chrome: captions, progress, chapter ----------
  const layer = h('div', 'scenes', stage);
  const capEl = SPEC.captions === false ? null : h('div', 'captions ' + (SPEC.captionStyle || ''), stage);
  const prog = SPEC.progress === false ? null : h('div', 'progress', stage);
  const progFill = prog ? h('div', 'progress-fill', prog) : null;
  const chap = h('div', 'chapter', stage);
  const brand = SPEC.brand ? h('div', 'brand', stage, rich(SPEC.brand)) : null;

  // ---------- build scenes ----------
  const scenes = TL.scenes.map((sc, i) => {
    const v = SPEC.scenes[i].visual || { type: 'statement', text: SPEC.scenes[i].say };
    const el = h('div', 'scene type-' + v.type + (v.align ? ' align-' + v.align : ''), layer);
    const inner = h('div', 'scene-inner', el);
    let upd;
    try { upd = (S[v.type] || S.statement)(inner, v, sc); }
    catch (e) { inner.innerHTML = `<div class="err">Scene ${i + 1} (${esc(v.type)}) failed: ${esc(e.message)}</div>`; upd = () => { }; console.error(e); }
    return { sc, v, el, inner, upd, chapter: SPEC.scenes[i].chapter, transition: SPEC.scenes[i].transition || SPEC.transition || 'fade' };
  });
  // chapters carry forward
  let lastCh = ''; scenes.forEach(s => { if (s.chapter) lastCh = s.chapter; s.chapterLabel = lastCh; });

  // auto-fit oversize text (once, deterministic)
  function fitAll() {
    scenes.forEach(s => {
      s.el.style.display = 'block';
      s.inner.querySelectorAll('.fit').forEach(el => {
        let fs = parseFloat(getComputedStyle(el).fontSize); let guard = 40;
        const maxH = s.inner.clientHeight * (el.classList.contains('statement') ? .8 : .55);
        while (guard-- > 0 && (el.scrollWidth > s.inner.clientWidth * 1.001 || el.scrollHeight > maxH)) { fs *= .93; el.style.fontSize = fs + 'px'; }
      });
      s.el.style.display = 'none';
    });
  }
  fitAll();

  const T = SPEC.transitionDur ?? .5;
  const total = TL.total;
  function seek(t) {
    bgFn(t);
    let active = 0;
    scenes.forEach((s, i) => {
      const a = s.sc.start, b = a + s.sc.dur;
      const vis = t >= a && t < b + T && !(i === scenes.length - 1 && t > total);
      if (!vis) { s.el.style.display = 'none'; return; }
      s.el.style.display = 'block';
      const lt = t - a;
      if (t < b) active = i;
      // transition in / out
      const pin = i === 0 ? E.outCubic(P(t, 0, .35)) : E.outCubic(P(t, a, T));
      const pout = i === scenes.length - 1 ? 1 - P(t, total - .6, .6) : 1 - E.inOutCubic(P(t, b, T));
      let op = Math.min(pin, pout), tf = '';
      const tr = s.transition;
      if (tr === 'slide') tf = `translateX(${(1 - pin) * 8}%) translateX(${-(1 - pout) * 8}%)`;
      else if (tr === 'zoom') tf = `scale(${lerp(1.12, 1, pin) * lerp(.94, 1, pout)})`;
      else if (tr === 'cut') op = (t >= a && t < b) || i === scenes.length - 1 ? pout : 0;
      else tf = `scale(${lerp(.97, 1, pin)})`;
      const drift = SPEC.drift === false ? 1 : 1 + .025 * clamp(lt / Math.max(1, s.sc.dur));
      s.el.style.opacity = op;
      s.el.style.zIndex = t < b ? 2 : 1;
      s.el.style.transform = `${tf} scale(${drift})`;
      s.upd(lt);
    });
    // chrome
    if (prog) progFill.style.width = (clamp(t / total) * 100) + '%';
    const ch = scenes[active].chapterLabel || '';
    chap.textContent = ch; chap.style.opacity = ch ? .85 : 0;
    if (brand) brand.style.opacity = .8;
    if (capEl) {
      const c = TL.captions.find(c => t >= c.start && t < c.end + .05);
      if (!c) { capEl.style.opacity = 0; }
      else {
        if (capEl.dataset.k !== String(c.start)) {
          capEl.dataset.k = String(c.start);
          capEl.innerHTML = '<span class="cap-in">' + c.words.map(w => `<span class="cw">${esc(w.w)}</span>`).join(' ') + '</span>';
        }
        capEl.style.opacity = 1;
        const spans = capEl.querySelectorAll('.cw');
        c.words.forEach((w, i) => { spans[i].classList.toggle('on', t >= w.s); spans[i].classList.toggle('now', t >= w.s && t < w.e); });
        const pp = E.outBack(P(t, c.start, .18));
        capEl.firstChild.style.transform = `scale(${lerp(.92, 1, pp)})`;
      }
    }
  }
  window.seek = seek;
  window.__ready = true;
  seek(0);
})();
