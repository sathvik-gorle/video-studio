// ---------- media: image, clip, page, figure ----------
const IMGSIZE = new Map(); // src -> {w, h}, filled before __ready
// Paged renders live in render/pages/; assets are relative to render/. Without a <base> element, rebase relative URLs.
const ASSET_BASE = SPEC._assetBase ?? (document.baseURI === location.href && /\/pages\/[^/]+\.html$/.test(location.pathname) ? '../' : '');
const assetUrl = src => !src || !ASSET_BASE || /^([a-z]+:|\/|#)/i.test(src) ? src : ASSET_BASE + src;
// Media sources are DATA from the spec (possibly written from untrusted sources): only files the engine copied into
// render/assets/ load — no absolute paths, schemes (http:, file:, data:), //host, backslashes or '..'.
const SAFE_SRC = /^assets\/[A-Za-z0-9_][A-Za-z0-9_./-]*$/;
const refusedSrc = new Set();
function safeSrc(src, what = 'media') {
  if (src == null || src === '') return null;
  const s = String(src);
  if (SAFE_SRC.test(s) && !s.includes('..')) return s;
  if (!refusedSrc.has(s)) { refusedSrc.add(s); (window.__errors || []).push(`${what}: refused src "${s.slice(0, 80)}" (must be a file under assets/)`); }
  return null;
}
function setSrc(img, src) { if (img.__src !== src) { img.__src = src; img.__ok = false; if (src) img.src = assetUrl(src); else img.removeAttribute('src'); } }
function imgDims(src, v) { if (v && v.w && v.h) return { w: v.w, h: v.h }; return IMGSIZE.get(src) || { w: 1600, h: 1000 }; }
function pageSrc(v) { return safeSrc(v.src, 'page') || safeSrc(v.image, 'page') || (v.source != null ? safeSrc(`assets/pages/${v.source}-${v.page}.jpg`, 'page') : null); }
function clipSrc(v, i) { const n = (v.start ?? 1) + i; return safeSrc(String(v.frames).replace(/%0?(\d*)d/, (m, w) => String(n).padStart(+w || 0, '0')), 'clip'); }

// camera: zoom regions given in % of the content box
function cameraTrack(sc, v, firstAt = .9) {
  const zs = [];
  if (Array.isArray(v.zoom) && typeof v.zoom[0] === 'number') zs.push({ rect: v.zoom, t: cueAt(sc, v.zoom_cue ?? v.zoom_at, firstAt) });
  (v.zooms || (Array.isArray(v.zoom) && typeof v.zoom[0] === 'object' ? v.zoom : [])).forEach((z, i) => zs.push({ rect: z.rect ?? null, t: cueAt(sc, z.cue ?? z.at, firstAt + i * 2.5), d: z.dur, label: z.label }));
  zs.sort((a, b) => a.t - b.t);
  return zs;
}
function camAt(zs, lt, geom) {
  const st = r => {
    if (!r) return { s: 1, x: 0, y: 0 };
    const { VW, VH, cx, cy, cw, ch } = geom;
    const rx = cx + r[0] / 100 * cw, ry = cy + r[1] / 100 * ch, rw = r[2] / 100 * cw, rh = r[3] / 100 * ch;
    const s = clamp(Math.min(VW / rw, VH / rh) * .9, 1, 6);
    return { s, x: VW / 2 - s * (rx + rw / 2), y: VH / 2 - s * (ry + rh / 2) };
  };
  let cur = { s: 1, x: 0, y: 0 };
  zs.forEach(z => { const p = E.inOutCubic(P(lt, z.t, z.d ?? 1.1)); if (p > 0) { const n = st(z.rect); cur = { s: lerp(cur.s, n.s, p), x: lerp(cur.x, n.x, p), y: lerp(cur.y, n.y, p) }; } });
  return cur;
}
// content fitted (contain) into a viewport; returns geometry
function fitBox(VW, VH, iw, ih, mode = 'contain', pad = 0) {
  const s = mode === 'cover' ? Math.max(VW / iw, VH / ih) : Math.min((VW - 2 * pad) / iw, (VH - 2 * pad) / ih);
  const cw = iw * s, ch = ih * s;
  return { VW, VH, cw, ch, cx: (VW - cw) / 2, cy: (VH - ch) / 2 };
}

S.image = (root, v, sc, ctx) => {
  root.classList.add('full');
  const frame = h('div', 'kb-img', root);
  const img = h('img', 'kb-el', frame); img.alt = ''; setSrc(img, safeSrc(v.src, 'image')); ctx.img(img);
  const shade = h('div', 'kb-shade ' + (v.shade || 'bottom'), root);
  const box = h('div', 'kb-text', root);
  const t = v.title ? h('h2', 'kb-title', box, rich(v.title)) : null;
  const c = v.caption ? h('div', 'kb-cap', box, rich(v.caption)) : null;
  const pts = (v.points || []).map(p => h('div', 'kb-pt', box, rich(txt(p))));
  const ptimes = revealTimes(v.points || [], sc, { lead: .8 });
  if (v.credit) h('div', 'credit', root, esc(v.credit));
  const from = v.from || [1.04, 0, 0], to = v.to || [1.12, -1.5, -1];
  return lt => {
    live(0, sc.dur + .5 + 1);
    const p = E.inOutSine(clamp(lt / (sc.dur + .5)));
    setTf(frame, `scale(${lerp(from[0], to[0], p).toFixed(5)}) translate(${lerp(from[1], to[1], p).toFixed(4)}%, ${lerp(from[2], to[2], p).toFixed(4)}%)`);
    if (t) inUp(t, E.outCubic(P(lt, .3, .6)), 24);
    if (c) inUp(c, E.outCubic(P(lt, .6, .6)), 14);
    pts.forEach((e, i) => inUp(e, E.outCubic(P(lt, ptimes[i], .5)), 12));
  };
};

S.clip = (root, v, sc, ctx) => {
  const framed = !!(v.heading || v.caption || v.kicker) || v.fit === 'contain';
  if (!framed) root.classList.add('full');
  const hd = framed ? header(root, v) : () => { };
  const vp = h('div', 'clip-vp' + (framed ? ' framed' : ' bleed'), root);
  const img = h('img', 'clip-el', vp); img.alt = ''; ctx.img(img);
  img.style.objectFit = v.fit || (framed ? 'contain' : 'cover');
  const cap = v.caption ? h('div', 'clip-cap', root, rich(v.caption)) : null;
  const count = Math.max(1, v.count || 1), fps = v.fps || 30, delay = cueAt(sc, v.cue ?? v.at, 0), rate = v.rate ?? 1;
  setSrc(img, clipSrc(v, 0));
  return lt => {
    hd(lt);
    const local = Math.max(0, lt - delay) * rate;
    const f = Math.floor(local * fps + 1e-6), k = v.loop ? f % count : Math.min(count - 1, f);
    // quantised: the next change is at the next source-frame boundary (none once a non-looping clip has ended)
    mono('clip' + ctx.id, f, v.loop || f < count - 1 ? delay + (f + 1) / fps / rate : null);
    setSrc(img, clipSrc(v, k));
    const kn = v.loop ? (k + 1) % count : k + 1;
    if (kn < count && !img.__pre) { img.__pre = new Image(); }
    if (img.__pre && kn < count) { const nx = clipSrc(v, kn); if (nx && img.__pre.__s !== nx) { img.__pre.__s = nx; img.__pre.src = assetUrl(nx); } }
    if (framed) setOp(vp, E.outCubic(P(lt, .05, .35)));
    if (cap) inUp(cap, E.outCubic(P(lt, .5, .5)), 10);
  };
};

// shared by page + figure: a zoomable world (image + overlays), with labels projected outside the zoom
function zoomStage(root, v, sc, ctx, src, opts = {}) {
  const vp = h('div', 'zm-vp ' + (opts.cls || ''), root);
  const world = h('div', 'zm-world', vp);
  const sheet = h('div', 'zm-sheet', world);
  const img = h('img', 'zm-img', sheet); img.alt = ''; setSrc(img, src); ctx.img(img);
  const over = h('div', 'zm-over', vp);
  const zs = cameraTrack(sc, v, opts.firstAt ?? 1.0);
  const st = { vp, world, sheet, img, over, zs, geom: null };
  ctx.layout(() => {
    const R = vp.getBoundingClientRect(), d = imgDims(src, v);
    st.geom = fitBox(R.width, R.height, d.w, d.h, 'contain', opts.pad ?? 0); st.W = R.width; st.H = R.height;
    Object.assign(sheet.style, { left: st.geom.cx + 'px', top: st.geom.cy + 'px', width: st.geom.cw + 'px', height: st.geom.ch + 'px' });
  });
  st.cam = lt => { if (!st.geom) return { s: 1, x: 0, y: 0 }; const c = camAt(zs, lt, st.geom); setTf(world, `translate(${c.x.toFixed(2)}px, ${c.y.toFixed(2)}px) scale(${c.s.toFixed(5)})`); return c; };
  st.inside = (x, y, m = 0) => x >= m && y >= m && x <= st.W - m && y <= st.H - m;
  st.project = (c, px, py) => { const g = st.geom; const x = g.cx + px / 100 * g.cw, y = g.cy + py / 100 * g.ch; return [c.x + c.s * x, c.y + c.s * y]; };
  return st;
}

S.page = (root, v, sc, ctx) => {
  const hd = header(root, v);
  const z = zoomStage(root, v, sc, ctx, pageSrc(v), { cls: 'page', firstAt: 1.0 });
  const tag = h('div', 'zm-tag', root, esc(v.label ?? [v.title || v.source, v.page != null ? 'p. ' + v.page : ''].filter(Boolean).join(' · ')));
  const hls = (v.highlights || []).map((x, i) => {
    const r = x.rect || [0, 0, 0, 0];
    const el = h('div', 'zm-hl ' + (x.style || 'marker'), z.sheet);
    Object.assign(el.style, { left: r[0] + '%', top: r[1] + '%', width: r[2] + '%', height: r[3] + '%' });
    el.style.setProperty('--hc', colVar(x.color || 'yellow'));
    const lab = x.label ? h('div', 'zm-lab', z.over, rich(x.label)) : null;
    return { x, r, el, lab, t: cueAt(sc, x.cue ?? x.at, 1.6 + i * 1.5) };
  });
  return lt => {
    hd(lt);
    setOp(z.vp, E.outCubic(P(lt, .05, .5)));
    setOp(tag, E.outCubic(P(lt, .4, .5)));
    const c = z.cam(lt);
    hls.forEach(o => {
      const p = E.inOutCubic(P(lt, o.t, .55));
      o.el.style.setProperty('--p', p.toFixed(4)); setOp(o.el, p > 0 ? 1 : 0);
      if (o.lab && z.geom) { const [x, y] = z.project(c, o.r[0], o.r[1] + o.r[3]); o.lab.style.left = x.toFixed(1) + 'px'; o.lab.style.top = (y + 10 * UNIT).toFixed(1) + 'px'; setOp(o.lab, E.outCubic(P(lt, o.t + .4, .4))); }
    });
  };
};

S.figure = (root, v, sc, ctx) => {
  const hd = header(root, v);
  const calls = v.callouts || [];
  const legend = calls.some(c => c.text);
  const row = h('div', 'fg-row' + (legend ? ' has-legend' : ''), root);
  const z = zoomStage(row, v, sc, ctx, safeSrc(v.src, 'figure'), { cls: 'figure', firstAt: 1.5 });
  const lg = legend ? h('div', 'fg-legend' + (calls.filter(c => c.text).length > 5 ? ' dense' : ''), row) : null;
  const times = revealTimes(calls, sc, { lead: 1.0 });
  const cs = calls.map((c, i) => {
    const mk = h('div', 'fg-mark', z.over, esc(c.n ?? String(i + 1)));
    const ring = c.r ? h('div', 'fg-ring', z.sheet) : null;
    if (ring) Object.assign(ring.style, { left: (c.x - c.r) + '%', top: (c.y - c.r * (z.geom ? 1 : 1)) + '%', width: 2 * c.r + '%', aspectRatio: '1' });
    const li = lg && c.text ? h('div', 'fg-li', lg, `<span class="fg-n">${esc(c.n ?? String(i + 1))}</span><span class="fg-t">${rich(c.text)}</span>`) : null;
    return { c, mk, li, ring, t: times[i] };
  });
  const cap = v.caption || v.credit ? h('div', 'fg-cap', root, (v.caption ? rich(v.caption) : '') + (v.credit ? `<span class="fg-credit">${esc(v.credit)}</span>` : '')) : null;
  return lt => {
    hd(lt);
    setOp(z.vp, E.outCubic(P(lt, .05, .5)));
    const c = z.cam(lt);
    const k = curIndex(times, lt);
    cs.forEach((o, i) => {
      const p = E.outBack(P(lt, o.t, .45));
      let vis = 1;
      if (z.geom) { const [x, y] = z.project(c, o.c.x, o.c.y); vis = z.inside(x, y, 28 * UNIT) ? 1 : 0; o.mk.style.left = x.toFixed(1) + 'px'; o.mk.style.top = y.toFixed(1) + 'px'; o.mk.style.display = vis ? '' : 'none'; }
      setOp(o.mk, clamp(p * 1.5) * vis); setTf(o.mk, `translate(-50%,-50%) scale(${lerp(.4, 1, clamp(p)).toFixed(4)})`);
      o.mk.classList.toggle('cur', i === k);
      if (o.ring) setOp(o.ring, E.outCubic(P(lt, o.t, .4)));
      if (o.li) { inLeft(o.li, E.outCubic(P(lt, o.t, .45)), 14); o.li.classList.toggle('cur', i === k); }
    });
    if (cap) setOp(cap, E.outCubic(P(lt, .5, .5)));
  };
};
