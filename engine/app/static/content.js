/* Content Studio: releases board, release detail (variants per platform), calendar/queue, connections, stats.
   Everything that comes from projects or the engine is rendered as text (h() builds text nodes), never as HTML. */
"use strict";

const REL_TABS = [["board", "Releases"], ["calendar", "Calendar"], ["connections", "Connections"], ["stats", "Stats"]];
const REL_STATE = {
  "not-prepared": { t: "not prepared", c: "" }, prepared: { t: "prepared", c: "prep" }, "checks-failing": { t: "checks failing", c: "bad" },
  queued: { t: "queued", c: "run" }, uploading: { t: "uploading", c: "run" }, uploaded: { t: "uploaded", c: "ok" },
  "needs-you": { t: "needs you", c: "warn" }, failed: { t: "failed", c: "bad" },
};
const PSHORT = { youtube: "YT", tiktok: "TT", instagram: "IG", facebook: "FB", x: "X", pinterest: "PIN", linkedin: "IN", snapchat: "SC" };
let REL = null;  // /api/release/state

async function relState(force) { if (!REL || force) REL = await api("/api/release/state" + (force ? "?refresh=1" : "")); return REL; }
const relHas = (sub) => REL && REL.release.installed && REL.release.subcommands.includes(sub);
const fmtWhen = (iso) => { if (!iso) return "next run"; const d = new Date(iso); if (isNaN(d)) return iso; return d.toLocaleString(undefined, { weekday: "short", month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" }); };
const shortWhen = (iso) => { const d = new Date(iso); return isNaN(d) ? "" : d.toLocaleString(undefined, { weekday: "short", hour: "2-digit", minute: "2-digit" }); };
const ymd = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;

async function copyText(text, what) {
  try { await navigator.clipboard.writeText(text || ""); toast((what || "Text") + " copied"); } catch (e) { toast("Couldn't copy — the clipboard needs focus", true); }
}
function copyBtn(get, what, cls = "btn ghost sm") { return h("button", { class: cls, type: "button", title: "Copy " + (what || "").toLowerCase(), onclick: () => copyText(get(), what) }, "Copy"); }
function cmdBox(cmd, note) {
  return h("div", { class: "cmdbox" }, h("pre", { class: "cmdline" }, cmd), h("div", { class: "cmdbox-acts" }, note ? h("span", { class: "tiny muted" }, note) : h("span"), copyBtn(() => cmd, "Command", "btn sm")));
}
function stateChip(pid, st, { full = false, href = null } = {}) {
  const s = REL_STATE[st.state] || { t: st.state, c: "" };
  let txt = s.t;
  if (st.state === "queued") txt = st.when ? "queued " + shortWhen(st.when) : "queued · next run";
  const attrs = { class: "pchip " + s.c, title: `${(REL && REL.platforms.find((p) => p.id === pid) || {}).label || pid}: ${txt}${st.detail ? " — " + st.detail : ""}` };
  const kids = [h("b", null, PSHORT[pid] || pid), full ? txt : h("span", null, txt)];
  return href ? h("a", { ...attrs, href }, kids) : h("span", attrs, kids);
}
function relNote() {
  if (REL.release.installed) return null;
  return h("div", { class: "note warn-note" }, h("b", null, "studio release isn't available. "),
    "Prepare, Check and Stats need it. Until then the variants below come from ",
    h("code", null, "studio publish meta"), ", and queueing, packs and the calendar work as usual.");
}

/* ------------------------------------------------------------------ operations (prepare / check / queue add) */
function opPanel(op, onDone) {
  const box = h("div", { class: "oppanel panel" });
  let gone = false, timer;
  function draw(o) {
    const badge = { queued: "", running: "run", done: "ok", failed: "bad" }[o.status];
    put(box, h("div", { class: "row" }, h("b", null, o.title), h("span", { class: "badge " + badge }, o.status),
      h("button", { class: "btn ghost sm", type: "button", style: { marginLeft: "auto" }, onclick: () => { gone = true; box.remove(); } }, "Dismiss")),
    h("ol", { class: "opsteps" }, o.steps.map((s) => h("li", { class: "st-" + s.status },
      h("span", { class: "mono small" }, s.status === "running" ? "running…" : s.status === "done" ? "done" : s.status === "failed" ? `failed (${s.code})` : "waiting"),
      h("span", null, s.label),
      s.output ? h("details", null, h("summary", { class: "tiny muted" }, "output"), h("pre", { class: "oplog" }, s.output)) : null))));
  }
  async function tick() {
    if (gone) return;
    try { const o = await api("/api/release/ops/" + op.id); draw(o); if (["done", "failed"].includes(o.status)) { onDone && onDone(o); return; } } catch (e) { /* */ }
    timer = setTimeout(tick, 1200);
  }
  draw(op); timer = setTimeout(tick, 800);
  onLeave(() => { gone = true; clearTimeout(timer); });
  return box;
}
async function startOp(kind, body, holder, onDone) {
  try {
    const op = await api("/api/release/" + kind, { body });
    holder.prepend(opPanel(op, onDone));
    toast(op.title + " — started");
  } catch (e) { fail(e); }
}
function platformPicker(selected, { mainOnly = false } = {}) {
  const sel = new Set(selected);
  const opts = REL.platforms.filter((p) => !mainOnly || p.main).map((p) => [p.id, p.label]);
  const el = chips(opts, [...sel], (v) => { sel.clear(); v.forEach((x) => sel.add(x)); });
  el.get = () => [...sel];
  return el;
}
function queueDialog(slugs, { when = "next-slot", platforms = ["youtube"] } = {}) {
  return new Promise((resolve) => {
    const d = $("#dlg");
    const pick = platformPicker(platforms);
    const exact = when && when !== "next-slot";
    put(d, h("h2", null, `Add ${slugs.length > 1 ? slugs.length + " videos" : "this video"} to the posting queue`),
      h("p", { class: "small" }, exact ? `Requested slot: ${fmtWhen(when)}.` : "Each platform gets its next free slot under its daily cap."),
      h("div", { class: "field" }, h("label", { class: "f" }, "Platforms"), pick),
      h("div", { class: "note info small" }, "Uploads stay ", h("b", null, "private"), " and nothing is posted from here. ",
        exact ? "An exact time chosen in the app is treated as the next free slot (publish only takes exact times and public posts from a person at a terminal). The command for the exact time is shown afterwards." :
          "Due items are posted when you run studio publish run yourself in Terminal; other platforms get a ready-to-post pack."),
      h("div", { class: "acts" }, h("button", { class: "btn", type: "button", onclick: () => { d.close(); resolve(null); } }, "Cancel"),
        h("button", { class: "btn primary", type: "button", onclick: () => { const p = pick.get(); if (!p.length) return toast("Pick at least one platform", true); d.close(); resolve(p); } }, "Add to queue")));
    d.onclose = () => resolve(null);
    d.showModal();
  });
}
function terminalCmd(slug, plats, when) {
  const q = /^[A-Za-z0-9._\-]+$/.test(slug) ? slug : `'${slug.replace(/'/g, "'\\''")}'`;
  return `~/VideoStudio/bin/studio publish queue add ${q} --platforms ${plats.join(",")}` + (when && when !== "next-slot" ? ` --when ${when}` : "");
}

/* ================================================================== page */
async function pageRelease(tab, a, b) {
  await relState();
  tab = ["board", "calendar", "connections", "stats", "p"].includes(tab) ? tab : "board";
  const page = h("div", { class: "page wide", "data-title": "Content Studio" });
  const nav = h("nav", { class: "reltabs", "aria-label": "Content Studio" }, REL_TABS.map(([id, label]) =>
    h("a", { href: "#/release/" + id, "aria-current": (tab === id || (tab === "p" && id === "board")) ? "page" : null }, label)));
  const lede = { board: "Every finished video and where it stands on each platform. Pick some, then prepare, check or queue them.",
    calendar: "The posting queue by week and slot. Nothing posts from here: due items go out when you run the publisher in Terminal.",
    connections: "What each platform can do today and the steps only you can take.",
    stats: "Your own numbers, grouped by style, hook, length and platform — and the lessons they suggest." }[tab];
  if (tab === "p") {
    const det = await releaseDetail(a, b);
    page.dataset.title = det.dataset.title;
    page.append(nav, det);
    return page;
  }
  page.append(pageHead("05 — Release", "Content Studio", lede), nav);
  const conns = Object.values((REL.status && REL.status.connections) || {});
  if (!conns.some((c) => c && c.state === "connected")) page.append(h("div", { class: "note", style: { marginBottom: "18px" } },
    h("b", null, "Publishing is not connected. "), "No platform account is linked, so nothing uploads from here: Prepare and Check make files on this Mac, and the queue hands you ready-to-post packs. Linking an account is a Terminal step — see ",
    h("a", { href: "#/release/connections" }, "Connections"), "."));
  const body = h("div");
  page.append(body);
  const fn = { board: relBoard, calendar: relCalendar, connections: relConnections, stats: relStats }[tab];
  put(body, await fn(body, a));
  return page;
}

/* ------------------------------------------------------------------ 1. releases board */
async function relBoard() {
  const data = await api("/api/release/board");
  const wrap = h("div");
  const ops = h("div", { class: "ops" });
  const KEY = "studio.relfilters";
  let saved = {}; try { saved = JSON.parse(sessionStorage.getItem(KEY)) || {}; } catch (e) { /* */ }
  const f = { type: "all", series: "all", status: "all", q: "", ...saved };
  const save = () => sessionStorage.setItem(KEY, JSON.stringify({ ...f, q: "" }));
  f.q = "";
  const sel = new Set();
  const main = REL.platforms.filter((p) => p.main);
  const seriesNames = [...new Set(data.projects.map((p) => p.series).filter(Boolean))].sort();
  const set = (k) => (v) => { f[k] = v; save(); draw(); };
  const statusOpts = [["all", "Any status"], ...Object.entries(REL_STATE).map(([k, v]) => [k, cap(v.t)])];
  const tbody = h("tbody");
  const count = h("span", { class: "small muted" });
  const bar = h("div", { class: "selbar", hidden: true });
  const allBox = h("input", { type: "checkbox", "aria-label": "Select all shown" });
  wrap.append(relNote() || "",
    data.queue_error ? h("div", { class: "note" }, "Couldn't read the posting queue: ", data.queue_error) : "",
    h("div", { class: "lib-filters" },
      h("div", { style: { flex: "1 1 220px" } }, h("label", { class: "f" }, "Title"), h("input", { type: "search", placeholder: "Search titles…", "aria-label": "Search releases", oninput: (e) => { f.q = e.target.value.toLowerCase(); draw(); } })),
      h("div", null, h("label", { class: "f" }, "Type"), seg([["all", "All"], ["long", "Long-form"], ["short", "Shorts"]], f.type, set("type"), "Type")),
      seriesNames.length ? h("div", null, h("label", { class: "f" }, "Series"), selectEl([["all", "Any series"], ["none", "Not in a series"], ...seriesNames.map((n) => [n, n])], f.series, set("series"), { "aria-label": "Series", style: { width: "auto" } })) : null,
      h("div", null, h("label", { class: "f" }, "Status (any platform)"), selectEl(statusOpts, f.status, set("status"), { "aria-label": "Status", style: { width: "auto" } }))),
    bar, ops,
    h("div", { style: { margin: "-6px 0 10px" } }, count),
    h("table", { class: "t reltable" },
      h("thead", null, h("tr", null, h("th", { class: "ck" }, allBox), h("th", null, "Video"), ...main.map((p) => h("th", null, p.label)), h("th", null, ""))),
      tbody));
  const isShort = (p) => p.mode === "short" || p.format === "vertical";
  function keep(p) {
    return (f.type === "all" || (f.type === "short") === isShort(p))
      && (f.series === "all" || (f.series === "none" ? !p.series : p.series === f.series))
      && (f.status === "all" || Object.values(p.platforms).some((s) => s.state === f.status))
      && (!f.q || (p.title + " " + p.slug).toLowerCase().includes(f.q));
  }
  function drawBar() {
    bar.hidden = !sel.size;
    if (!sel.size) return;
    const slugs = [...sel];
    const prepOk = relHas("prepare"), checkOk = relHas("check");
    put(bar, h("b", null, `${sel.size} selected`),
      h("button", { class: "btn", type: "button", disabled: !prepOk, title: prepOk ? "studio release prepare: variants, cover, carousel, thread" : "studio release is not installed yet",
        onclick: () => startOp("prepare", { projects: slugs }, ops, refresh) }, "Prepare"),
      h("button", { class: "btn", type: "button", disabled: !checkOk, title: checkOk ? "studio release check: pre-flight checks" : "studio release is not installed yet",
        onclick: () => startOp("check", { projects: slugs }, ops, refresh) }, "Check"),
      h("button", { class: "btn primary", type: "button", onclick: async () => { const pl = await queueDialog(slugs); if (pl) startOp("queue", { projects: slugs, platforms: pl, when: "next-slot" }, ops, refresh); } }, "Add to queue…"),
      h("button", { class: "btn ghost", type: "button", onclick: () => { sel.clear(); draw(); } }, "Clear"),
      !prepOk ? h("span", { class: "tiny muted" }, "Prepare and Check need studio release (not installed yet).") : null);
  }
  async function refresh() { try { const d = await api("/api/release/board"); data.projects = d.projects; draw(); } catch (e) { /* */ } }
  function draw() {
    const list = data.projects.filter(keep);
    count.textContent = list.length === data.projects.length ? `${list.length} finished videos` : `${list.length} of ${data.projects.length} finished videos`;
    allBox.checked = list.length > 0 && list.every((p) => sel.has(p.slug));
    allBox.onchange = () => { list.forEach((p) => (allBox.checked ? sel.add(p.slug) : sel.delete(p.slug))); draw(); };
    put(tbody, list.length ? list.map((p) => {
      const href = "#/release/p/" + encodeURIComponent(p.slug);
      const ck = h("input", { type: "checkbox", "aria-label": "Select " + p.title, checked: sel.has(p.slug), onchange: (e) => { e.target.checked ? sel.add(p.slug) : sel.delete(p.slug); allBox.checked = list.every((x) => sel.has(x.slug)); drawBar(); } });
      return h("tr", { class: sel.has(p.slug) ? "sel" : null },
        h("td", { class: "ck" }, ck),
        h("td", null, h("a", { class: "relvid", href },
          h("span", { class: "relthumb" + (isShort(p) ? " vert" : "") }, p.thumb ? h("img", { src: p.thumb, alt: "", loading: "lazy" }) : null),
          h("span", { class: "relmeta" }, h("span", { class: "rt" }, p.title),
            h("span", { class: "tiny muted mono" }, [isShort(p) ? "Short" : (MODE_LABEL[p.mode] || p.mode), p.duration ? fmtT(p.duration) : null, p.series ? "series " + p.series : null, p.checked ? "checked" : null].filter(Boolean).join(" · "))))),
        ...main.map((pl) => h("td", null, stateChip(pl.id, p.platforms[pl.id] || { state: "not-prepared" }, { href: href + "/" + pl.id }))),
        h("td", { class: "num" }, h("a", { class: "btn ghost sm", href }, "Open")));
    }) : h("tr", null, h("td", { colspan: String(main.length + 3) }, h("div", { class: "empty" }, data.projects.length ? "Nothing matches." : "No finished videos yet."))));
    drawBar();
  }
  draw();
  return wrap;
}

/* ------------------------------------------------------------------ 2. release detail */
async function releaseDetail(slug, plat) {
  const d = await api("/api/release/p/" + encodeURIComponent(slug));
  const wrap = h("div", { "data-title": d.title });
  const vertical = d.format === "vertical";
  let cur = REL.platforms.some((p) => p.id === plat) ? plat : (vertical ? "tiktok" : "youtube");
  const ops = h("div", { class: "ops" });
  const prepOk = relHas("prepare"), checkOk = relHas("check");
  const manual = (pid) => (REL.status.connections[pid] || {}).state !== "connected";
  async function reload() { const nd = await api("/api/release/p/" + encodeURIComponent(slug)); Object.assign(d, nd); drawTabs(); drawPanel(); drawChecks(); }
  async function revealPack() {
    toast(d.pack_exists ? "Opening the pack in Finder" : "Making the ready-to-post pack…");
    try { await api(`/api/release/p/${encodeURIComponent(slug)}/reveal-pack`, { body: {} }); d.pack_exists = true; } catch (e) { fail(e); }
  }
  wrap.append(pageHead(`Release · ${vertical ? "Short" : (MODE_LABEL[d.mode] || d.mode)}${d.duration ? " · " + fmtT(d.duration) : ""}`, d.title, null,
    h("a", { class: "btn ghost", href: "#/p/" + encodeURIComponent(slug) }, "Project"),
    h("button", { class: "btn", type: "button", disabled: !prepOk, title: prepOk ? "Make per-platform variants, cover, carousel and thread" : "studio release is not installed yet", onclick: () => startOp("prepare", { projects: [slug] }, ops, reload) }, "Prepare"),
    h("button", { class: "btn", type: "button", disabled: !checkOk, title: checkOk ? "Run the pre-flight checks" : "studio release is not installed yet", onclick: () => startOp("check", { projects: [slug] }, ops, reload) }, "Check"),
    h("button", { class: "btn", type: "button", onclick: revealPack }, "Reveal pack in Finder"),
    h("button", { class: "btn primary", type: "button", onclick: async () => { const pl = await queueDialog([slug], { platforms: [cur] }); if (pl) startOp("queue", { projects: [slug], platforms: pl, when: "next-slot" }, ops, reload); } }, "Add to queue…")));
  wrap.append(relNote() || "", ops);
  const left = h("div", { class: "rel-left" }), right = h("div", { class: "rel-right" });
  wrap.append(h("div", { class: "rel-detail" + (vertical ? " vertical" : "") }, left, right));
  // player + cover + carousel
  const video = d.video ? h("video", { src: d.video, controls: true, preload: "metadata", playsinline: true, poster: d.thumb || null }) : null;
  left.append(h("div", { class: "player" + (vertical ? " vertical" : "") }, video || h("div", { class: "empty" }, "No video")));
  const coverEl = h("section", { class: "relsect" }), carEl = h("section", { class: "relsect" }), checksEl = h("section", { class: "relsect" });
  left.append(coverEl, carEl);
  // tabs
  const tabs = h("div", { class: "ptabs", role: "tablist", "aria-label": "Platforms" });
  const panel = h("div", { class: "ppanel", role: "tabpanel" });
  right.append(tabs, panel, checksEl);
  function drawTabs() {
    put(tabs, REL.platforms.map((p) => {
      const st = d.states[p.id] || { state: "not-prepared" };
      return h("button", { type: "button", role: "tab", "aria-selected": String(p.id === cur), class: "ptab", onclick: () => { cur = p.id; history.replaceState(null, "", "#/release/p/" + encodeURIComponent(slug) + "/" + p.id); drawTabs(); drawPanel(); drawCover(); drawChecks(); } },
        h("span", { class: "pdot " + ((REL_STATE[st.state] || {}).c || "") }), p.label);
    }));
  }
  const saving = {};
  async function saveField(field, value, statusEl) {
    const pid = cur;
    clearTimeout(saving[pid + field]);
    statusEl && (statusEl.textContent = "…");
    saving[pid + field] = setTimeout(async () => {
      try {
        const r = await api(`/api/release/p/${encodeURIComponent(slug)}/edit`, { body: { platform: pid, field, value } });
        const pv = d.platforms[pid];
        pv.variant[field] = r.value; if (!pv.edited.includes(field)) pv.edited.push(field);
        if (statusEl) statusEl.textContent = r.capped ? "saved — cut to the limit" : "saved";
        if (r.capped) { toast(`${cap(field.replace("_", " "))} was cut to the platform limit`, true); if (pid === cur) drawPanel(); }
      } catch (e) { if (statusEl) statusEl.textContent = "not saved"; fail(e); }
    }, 650);
  }
  function counter(n, limit) { return h("span", { class: "cnt mono" + (n > limit ? " over" : n > limit * 0.9 ? " near" : "") }, `${n} / ${limit}`); }
  function textField({ label, field, value, limit, rows = 1, countFn, hint }) {
    const st = h("span", { class: "tiny muted savest" });
    const cnt = h("span");
    const inp = rows > 1 ? h("textarea", { rows, "aria-label": label }) : h("input", { type: "text", "aria-label": label });
    inp.value = value || "";
    const upd = () => put(cnt, counter(countFn ? countFn(inp.value) : [...inp.value].length, limit));
    inp.addEventListener("input", () => { upd(); saveField(field, inp.value, st); });
    upd();
    return h("div", { class: "field relfield" }, h("div", { class: "rf-head" }, h("label", { class: "f" }, label, hint ? h("span", { class: "muted" }, " — " + hint) : null), st, cnt, copyBtn(() => inp.value, label)), inp);
  }
  function drawPanel() {
    const p = REL.platforms.find((x) => x.id === cur), pv = d.platforms[cur], v = pv.variant, lim = p.limits;
    const st = d.states[cur] || { state: "not-prepared" };
    const conn = REL.status.connections[cur] || {};
    const tagStr = () => (v.hashtags || []).map((t) => "#" + t).join(" ");
    const kids = [];
    kids.push(h("div", { class: "pstatus" }, stateChip(cur, st, { full: true }),
      h("span", { class: "small muted" }, pv.source === "release" ? "variant from studio release" : pv.source === "publish meta" ? "variant from studio publish meta" : "not prepared yet — fields start empty"),
      !pv.source && prepOk ? h("button", { class: "btn sm", type: "button", onclick: () => startOp("prepare", { projects: [slug] }, ops, reload) }, "Prepare this video") : null,
      pv.edited.length ? h("span", { class: "small muted" }, "· edited here: " + pv.edited.join(", ").replace(/_/g, " ")) : null,
      st.url ? h("a", { class: "small", href: st.url, target: "_blank", rel: "noopener noreferrer" }, st.state === "uploaded" ? "view post ↗" : "upload page ↗") : null));
    if (st.state === "needs-you" && st.detail) kids.push(h("div", { class: "note small" }, st.detail));
    if (manual(cur)) kids.push(h("div", { class: "manualrow" },
      h("span", { class: "small" }, cur === "youtube" ? "YouTube isn't connected: it gets a pack like the rest until you connect it in Terminal (see Connections)." : "Posted by you: the queue makes a ready-to-post pack and hands it over."),
      h("a", { class: "btn sm", href: p.upload_page, target: "_blank", rel: "noopener noreferrer" }, "Upload page ↗"),
      h("button", { class: "btn sm", type: "button", onclick: revealPack }, "Reveal pack in Finder")));
    if (lim.title) kids.push(textField({ label: "Title", field: "title", value: v.title, limit: lim.title }));
    const rinfo = pv.release || null;
    const len = (x) => (lim.utf16 ? x.length : [...x].length);  // TikTok counts UTF-16 units
    const addTags = p.tags_in_caption && !v.tags_embedded && (v.hashtags || []).length;
    const capCount = (x) => len(x) + (addTags ? 2 + tagStr().length : 0);
    if (rinfo && rinfo.video) kids.push(variantInfo(rinfo));
    kids.push(textField({ label: p.caption_label, field: "caption", value: v.caption, limit: (rinfo && rinfo.caption) || lim.caption, rows: cur === "x" ? 3 : 7, countFn: capCount,
      hint: addTags ? "count includes the hashtags" : v.tags_embedded ? "hashtags are part of this text" : null }));
    // hashtags
    const tagSt = h("span", { class: "tiny muted savest" }), tagCnt = h("span");
    const tagInp = h("input", { type: "text", "aria-label": "Hashtags", placeholder: "#one #two" });
    tagInp.value = tagStr();
    const parseTags = () => (tagInp.value.match(/[^\s,]+/g) || []).map((t) => t.replace(/^#+/, "")).filter(Boolean);
    const updTags = () => {
      const t = parseTags();
      put(tagCnt, cur === "youtube" ? counter(t.join(",").length, lim.tags_total) : counter(t.length, lim.hashtags));
    };
    tagInp.addEventListener("input", () => { updTags(); v.hashtags = parseTags(); saveField("hashtags", v.hashtags, tagSt); });
    updTags();
    kids.push(h("div", { class: "field relfield" }, h("div", { class: "rf-head" }, h("label", { class: "f" }, cur === "youtube" ? "Tags" : "Hashtags", h("span", { class: "muted" }, cur === "youtube" ? " — characters, all tags" : rinfo && rinfo.hashtags_hint ? ` — count (release suggests ${rinfo.hashtags_hint})` : " — count")), tagSt, tagCnt, copyBtn(() => tagInp.value, "Hashtags")), tagInp));
    if (lim.first_comment) kids.push(textField({ label: cur === "youtube" ? "Pinned comment" : "First comment", field: "first_comment", value: v.first_comment, limit: lim.first_comment, rows: 2 }));
    if (cur === "x") kids.push(threadEditor(v.thread || [], lim));
    if (rinfo && rinfo.search_phrases && rinfo.search_phrases.length) kids.push(h("div", { class: "field" }, h("div", { class: "rf-head" }, h("label", { class: "f" }, "Search phrases", h("span", { class: "muted" }, " — say or show these early")), copyBtn(() => rinfo.search_phrases.join(", "), "Search phrases")),
      h("div", { class: "chips" }, rinfo.search_phrases.map((x) => h("span", { class: "chip static" }, x)))));
    kids.push(h("p", { class: "tiny muted" }, "AI label: ", ((rinfo && rinfo.disclosure_how) || p.ai_label).replace(/\.$/, ""), ". Edits are saved to ", h("code", null, d.edits_file),
      pv.source === "release" ? " and carried into release.json, the platform's text.json and publish_meta.json." : "."));
    put(panel, kids);
  }
  function threadEditor(posts, lim) {
    const box = h("div", { class: "field relfield" });
    const st = h("span", { class: "tiny muted savest" });
    let list = posts.length ? posts.slice() : [""];
    const save = () => saveField("thread", list.filter((x) => x.trim()), st);
    function draw() {
      put(box, h("div", { class: "rf-head" }, h("label", { class: "f" }, "Thread", h("span", { class: "muted" }, ` — ${list.length} post${list.length > 1 ? "s" : ""}`)), st,
        copyBtn(() => list.filter((x) => x.trim()).join("\n\n"), "Thread")),
      h("ol", { class: "thread" }, list.map((t, i) => {
        const cnt = h("span");
        const ta = h("textarea", { rows: 2, "aria-label": `Thread post ${i + 1}` });
        ta.value = t;
        const upd = () => put(cnt, counter([...ta.value].length, lim.thread_post));
        ta.addEventListener("input", () => { list[i] = ta.value; upd(); save(); });
        upd();
        return h("li", null, ta, h("div", { class: "rf-head" }, cnt, copyBtn(() => ta.value, `Post ${i + 1}`),
          list.length > 1 ? h("button", { class: "btn ghost sm", type: "button", onclick: () => { list.splice(i, 1); save(); draw(); } }, "Remove") : null));
      })),
      list.length < lim.thread_posts ? h("button", { class: "btn sm", type: "button", onclick: () => { list.push(""); draw(); } }, "Add post") : null);
    }
    draw();
    return box;
  }
  function drawCover() {
    const v = d.platforms[cur].variant;
    const chosen = v.cover || (d.covers[0] || {}).path;
    put(coverEl, h("h3", null, `Cover · ${REL.platforms.find((p) => p.id === cur).label}`),
      d.covers.length ? h("div", { class: "covers" + (vertical ? " vertical" : "") }, d.covers.map((c) => h("button", {
        type: "button", class: "cover", "aria-pressed": String(c.path === chosen), title: c.label,
        onclick: async () => { try { const r = await api(`/api/release/p/${encodeURIComponent(slug)}/edit`, { body: { platform: cur, field: "cover", value: c.path } }); d.platforms[cur].variant.cover = r.value; drawCover(); toast("Cover set for " + cur); } catch (e) { fail(e); } },
      }, h("img", { src: c.url, alt: c.label, loading: "lazy" }), h("span", { class: "tiny" }, c.label)))) : h("p", { class: "small muted" }, "No frames to pick from yet."),
      d.covers.length > 1 ? h("button", { class: "btn ghost sm", type: "button", onclick: async () => {
        try { for (const p of REL.platforms) { await api(`/api/release/p/${encodeURIComponent(slug)}/edit`, { body: { platform: p.id, field: "cover", value: chosen } }); d.platforms[p.id].variant.cover = chosen; } toast("Same cover for every platform"); } catch (e) { fail(e); }
      } }, "Use this cover everywhere") : null);
  }
  function drawCarousel() {
    put(carEl, h("h3", null, "Carousel (Instagram)"),
      d.carousel.length ? h("div", { class: "carousel" }, d.carousel.map((c, i) => h("figure", { class: "slide" },
        c.image ? h("img", { src: c.image, alt: `Slide ${i + 1}`, loading: "lazy" }) : h("div", { class: "slide-ph" }, String(i + 1)),
        c.text ? h("figcaption", { class: "small" }, c.text) : null)))
        : h("p", { class: "small muted" }, prepOk ? "No carousel yet — Prepare makes 6–8 stills with text for Instagram saves." : "No carousel yet. studio release prepare makes one once it is installed."),
      d.carousel.some((c) => c.text) ? copyBtn(() => d.carousel.map((c, i) => `${i + 1}. ${c.text || ""}`).join("\n"), "Carousel text", "btn sm") : null);
  }
  function drawChecks() {
    const rows = d.platforms[cur].checks;
    const label = REL.platforms.find((p) => p.id === cur).label;
    const hasLim = rows.some((r) => r.limit);
    put(checksEl, h("h2", null, "Pre-flight checks ", h("span", { class: "muted small", style: { fontFamily: "var(--mono)", fontWeight: 400 } },
      rows.length ? `${rows.filter((r) => r.status === "pass").length} pass · ${rows.filter((r) => r.status === "warn").length} warn · ${rows.filter((r) => r.status === "fail").length} fail` : "")),
    rows.length ? h("table", { class: "t checks" }, h("thead", null, h("tr", null, h("th", null, ""), h("th", null, "Check"), h("th", null, "Measured"), hasLim ? h("th", null, "Target") : null, h("th", null, "Detail"))),
      h("tbody", null, rows.map((r) => h("tr", null, h("td", null, h("span", { class: "badge " + ({ pass: "ok", warn: "warn", fail: "bad" }[r.status] || "") }, r.status)),
        h("td", null, r.name), h("td", { class: "mono small" }, r.value != null ? r.value + (r.unit ? " " + r.unit : "") : "—"),
        hasLim ? h("td", { class: "mono" }, r.limit || "—") : null, h("td", { class: "small" }, r.detail || "")))))
      : h("p", { class: "small muted" }, checkOk ? `Not checked yet for ${label}. Check measures the hook, safe zones, loudness, loop seam, dead time and originality.` : "Checks run with studio release check, which is not installed yet."),
    d.checks.checked_at ? h("p", { class: "tiny muted" }, "Checked " + d.checks.checked_at.replace("T", " ")) : null);
  }
  // queue entries for this video
  const qEl = h("section", { class: "relsect" });
  left.append(qEl);
  function drawQueue() {
    put(qEl, h("h3", null, "In the queue"), d.queue.length ? h("ul", { class: "qlist" }, d.queue.map((i) => queueRow(i, reload))) : h("p", { class: "small muted" }, "Not queued anywhere yet."));
  }
  drawTabs(); drawPanel(); drawCover(); drawCarousel(); drawChecks(); drawQueue();
  return wrap;
}

function variantInfo(r) {
  const v = r.video;
  const badge = { ok: "ok", warn: "warn", fail: "bad", skipped: "" }[v.status] || "";
  return h("div", { class: "vinfo" },
    h("div", { class: "row" }, h("span", { class: "small" }, h("b", null, "Video variant ")), h("span", { class: "badge " + badge }, v.status || "—"),
      h("span", { class: "mono small muted" }, [v.duration != null ? fmtT(v.duration) + ` (${v.duration}s)` : null, v.file ? v.file.split("/").slice(-2).join("/") : "no file"].filter(Boolean).join(" · ")),
      v.payable === true ? h("span", { class: "badge ok" }, "61 s rule met") : v.payable === false ? h("span", { class: "badge" }, "under 61 s") : null),
    v.notes && v.notes.length ? h("ul", { class: "tiny muted vnotes" }, v.notes.map((n) => h("li", null, n))) : null);
}

function queueRow(i, after) {
  const st = { queued: "run", uploading: "run", uploaded: "ok", "needs-user": "warn", failed: "bad" }[i.state] || "";
  async function act(action, body = {}) {
    try { await api(`/api/release/queue/${i.id}/${action}`, { body }); toast({ remove: "Removed from the queue", retry: "Queued again", done: "Marked as posted" }[action]); after && after(); } catch (e) { fail(e); }
  }
  async function markDone() {
    const d = $("#dlg");
    const inp = h("input", { type: "text", placeholder: "https://… (optional)", "aria-label": "Post URL" });
    put(d, h("h2", null, "Mark as posted"), h("p", { class: "small" }, `You posted ${i.title || i.project} on ${i.platform}. Paste the post's URL to keep it with the release.`), inp,
      h("div", { class: "acts" }, h("button", { class: "btn", type: "button", onclick: () => d.close() }, "Cancel"),
        h("button", { class: "btn primary", type: "button", onclick: () => { d.close(); act("done", inp.value.trim() ? { url: inp.value.trim() } : {}); } }, "Mark posted")));
    d.showModal(); inp.focus();
  }
  return h("li", { class: "qitem" },
    h("span", { class: "pchip " + ((REL_STATE[{ "needs-user": "needs-you" }[i.state] || i.state] || {}).c || "") }, h("b", null, PSHORT[i.platform] || i.platform), i.state === "needs-user" ? "needs you" : i.state),
    h("span", { class: "qi-t" }, h("a", { href: "#/release/p/" + encodeURIComponent(i.project) + "/" + i.platform }, i.title || i.project),
      h("span", { class: "tiny muted mono" }, ` ${i.when ? fmtWhen(i.when) : i.state === "queued" ? "next run" : ""}${i.privacy ? " · " + i.privacy : ""}${i.attempts ? ` · ${i.attempts} attempt${i.attempts > 1 ? "s" : ""}` : ""}`),
      i.last_error ? h("span", { class: "tiny qi-err" }, i.last_error) : null),
    h("span", { class: "qi-a" },
      i.state === "needs-user" && i.open_url ? h("a", { class: "btn ghost sm", href: i.open_url, target: "_blank", rel: "noopener noreferrer" }, "Upload page ↗") : null,
      i.state === "needs-user" ? h("button", { class: "btn ghost sm", type: "button", onclick: markDone }, "Mark posted") : null,
      i.state === "uploaded" && i.remote_url ? h("a", { class: "btn ghost sm", href: i.remote_url, target: "_blank", rel: "noopener noreferrer" }, "View ↗") : null,
      i.state === "failed" ? h("button", { class: "btn ghost sm", type: "button", onclick: () => act("retry") }, "Retry") : null,
      ["queued", "failed", "needs-user"].includes(i.state) ? h("button", { class: "btn ghost sm danger", type: "button", onclick: async () => { if (await confirmDlg({ title: "Remove from the queue?", body: `${i.platform} · ${i.title || i.project}. The video and its release folder stay.`, ok: "Remove", danger: true })) act("remove"); } }, "Remove") : null));
}

/* ------------------------------------------------------------------ 3. calendar / queue */
async function relCalendar(body, start) {
  const wk = await api("/api/release/week" + (start && /^\d{4}-\d{2}-\d{2}$/.test(start) ? "?start=" + start : ""));
  const wrap = h("div");
  const ops = h("div", { class: "ops" });
  const KEY = "studio.relcalplat";
  let pf = sessionStorage.getItem(KEY) || "all";
  const d0 = new Date(wk.days[0] + "T00:00:00");
  const shift = (n) => { const x = new Date(d0); x.setDate(x.getDate() + n); return ymd(x); };
  const grid = h("div", { class: "cal" });
  const lists = h("div", { class: "cal-lists" });
  const dry = h("div");
  wrap.append(
    h("div", { class: "calbar" },
      h("a", { class: "btn sm", href: "#/release/calendar/" + shift(-7) }, "← Previous week"),
      h("a", { class: "btn sm", href: "#/release/calendar" }, "This week"),
      h("a", { class: "btn sm", href: "#/release/calendar/" + shift(7) }, "Next week →"),
      h("b", { class: "calrange" }, `${new Date(wk.days[0] + "T00:00").toLocaleDateString(undefined, { month: "short", day: "numeric" })} – ${new Date(wk.days[6] + "T00:00").toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" })}`),
      h("span", { class: "tiny muted mono" }, wk.tz),
      h("span", { style: { marginLeft: "auto" } }, seg([["all", "All"], ...REL.platforms.filter((p) => p.main).map((p) => [p.id, p.label])], pf, (v) => { pf = v; sessionStorage.setItem(KEY, v); draw(); }, "Platform"))),
    wk.error ? h("div", { class: "note" }, "Couldn't read the queue: ", wk.error) : "",
    ops, grid,
    h("p", { class: "tiny muted" }, `Slots ${wk.slots.join(", ")} and daily caps come from prefs.json (publish.slots, publish.daily_cap), which only you edit. Drag a queued card to another slot, or press + on an empty slot to queue a video there.`),
    lists, dry);
  const plat = (it) => pf === "all" || it.platform === pf;
  function chipFor(it) {
    const c = h("div", { class: "calitem " + ((REL_STATE[{ "needs-user": "needs-you" }[it.state] || it.state] || {}).c || ""), draggable: it.state === "queued" ? "true" : null, title: `${it.platform} · ${it.state} · ${it.title || it.project}` },
      h("b", null, PSHORT[it.platform] || it.platform), h("a", { href: "#/release/p/" + encodeURIComponent(it.project) + "/" + it.platform }, it.title || it.project));
    if (it.state === "queued") c.addEventListener("dragstart", (e) => { e.dataTransfer.setData("text/plain", it.id); e.dataTransfer.effectAllowed = "move"; });
    return c;
  }
  function slotOf(it) {
    if (!it.slot) return null;
    return wk.slots.includes(it.slot) ? it.slot : "other";
  }
  function isoFor(day, slot) { const [hh, mm] = slot.split(":").map(Number); const t = new Date(day + "T00:00:00"); t.setHours(hh, mm, 0, 0); return t.toISOString().replace(/\.\d{3}Z$/, "Z"); }
  async function addAt(day, slot) {
    const board = await api("/api/release/board");
    const dl = $("#dlg");
    const when = isoFor(day, slot);
    const pick = platformPicker(pf === "all" ? ["youtube"] : [pf]);
    const s = selectEl(board.projects.map((p) => [p.slug, p.title + (p.mode === "short" || p.format === "vertical" ? " (short)" : "")]), board.projects[0] && board.projects[0].slug, () => {}, { "aria-label": "Video" });
    put(dl, h("h2", null, `Queue for ${fmtWhen(when)}`),
      h("div", { class: "field" }, h("label", { class: "f" }, "Video"), s),
      h("div", { class: "field" }, h("label", { class: "f" }, "Platforms"), pick),
      h("div", { class: "note info small" }, "Stays private. From the app, publish places it in the next free slot under the daily cap; to pin this exact time, run the command shown afterwards in Terminal."),
      h("div", { class: "acts" }, h("button", { class: "btn", type: "button", onclick: () => dl.close() }, "Cancel"),
        h("button", { class: "btn primary", type: "button", onclick: () => {
          const pl = pick.get(); if (!pl.length) return toast("Pick a platform", true);
          dl.close();
          startOp("queue", { projects: [s.value], platforms: pl, when }, ops, () => location.reload());
          ops.append(h("div", { class: "panel small" }, h("b", null, "For this exact time, run in Terminal:"), cmdBox(terminalCmd(s.value, pl, when))));
        } }, "Add to queue")));
    dl.showModal();
  }
  function moveTo(id, day, slot) {
    const it = wk.items.find((x) => x.id === id);
    if (!it) return;
    const when = isoFor(day, slot);
    const dl = $("#dlg");
    const cmd = `~/VideoStudio/bin/studio publish queue remove ${it.id}\n` + terminalCmd(it.project, [it.platform], when);
    put(dl, h("h2", null, `Move to ${fmtWhen(when)}?`),
      h("p", { class: "small" }, `${it.platform} · ${it.title || it.project}. Publish only takes an exact time from a person at a terminal, so the app doesn't reschedule by itself. Run these two lines in Terminal:`),
      cmdBox(cmd),
      h("div", { class: "acts" }, h("button", { class: "btn primary", type: "button", onclick: () => dl.close() }, "Done")));
    dl.showModal();
  }
  function draw() {
    const items = wk.items.filter(plat);
    const head = [h("div", { class: "calh corner" })];
    wk.days.forEach((ds) => {
      const dt = new Date(ds + "T00:00:00"), c = wk.counts[ds] || {};
      const caps = REL.platforms.filter((p) => p.main && (pf === "all" || p.id === pf)).map((p) => h("span", { class: "capc" + ((c[p.id] || 0) >= wk.caps[p.id] ? " full" : ""), title: `${p.label}: ${c[p.id] || 0} of ${wk.caps[p.id]} today` }, `${PSHORT[p.id]} ${c[p.id] || 0}/${wk.caps[p.id]}`));
      head.push(h("div", { class: "calh" + (ds === wk.today ? " today" : "") }, h("b", null, dt.toLocaleDateString(undefined, { weekday: "short", day: "numeric" })), h("div", { class: "caps" }, caps)));
    });
    const rows = [];
    for (const slot of [...wk.slots, "other"]) {
      rows.push(h("div", { class: "calslot mono" }, slot === "other" ? "other" : slot));
      for (const ds of wk.days) {
        const here = items.filter((it) => it.day === ds && slotOf(it) === slot);
        const past = slot !== "other" && new Date(isoFor(ds, slot)) < new Date();
        const cell = h("div", { class: "calcell" + (past ? " past" : "") }, here.map(chipFor),
          slot !== "other" && !past ? h("button", { class: "calplus", type: "button", "aria-label": `Queue something for ${ds} ${slot}`, onclick: () => addAt(ds, slot) }, "+") : null);
        if (slot !== "other" && !past) {
          cell.addEventListener("dragover", (e) => { e.preventDefault(); cell.classList.add("over"); });
          cell.addEventListener("dragleave", () => cell.classList.remove("over"));
          cell.addEventListener("drop", (e) => { e.preventDefault(); cell.classList.remove("over"); moveTo(e.dataTransfer.getData("text/plain"), ds, slot); });
        }
        rows.push(cell);
      }
    }
    put(grid, head, rows);
    const nextRun = wk.items.filter((i) => plat(i) && i.state === "queued" && !i.when);
    const needs = wk.items.filter((i) => plat(i) && i.state === "needs-user");
    const failed = wk.items.filter((i) => plat(i) && i.state === "failed");
    const reload = () => route();
    put(lists,
      h("section", null, h("h3", null, `Needs you (${needs.length})`), needs.length ? h("ul", { class: "qlist" }, needs.map((i) => queueRow(i, reload))) : h("p", { class: "small muted" }, "Nothing waiting on you.")),
      h("section", null, h("h3", null, `Failed (${failed.length})`), failed.length ? h("ul", { class: "qlist" }, failed.map((i) => queueRow(i, reload))) : h("p", { class: "small muted" }, "No failures.")),
      h("section", null, h("h3", null, `Next run, no time set (${nextRun.length})`), nextRun.length ? h("ul", { class: "qlist" }, nextRun.map((i) => queueRow(i, reload))) : h("p", { class: "small muted" }, "—")));
  }
  draw();
  put(dry, h("section", { class: "panel", style: { marginTop: "22px" } }, h("h2", null, "What would be posted"),
    h("p", { class: "small muted" }, "A dry run of the publisher: it shows what the next run would do and changes nothing. The real run is started by you in Terminal."),
    h("div", { class: "row" }, h("button", { class: "btn", type: "button", onclick: async (e) => {
      e.target.disabled = true;
      try { const r = await api("/api/release/dry-run", { body: {} }); put(out, h("pre", { class: "log", style: { height: "auto", maxHeight: "300px" } }, r.output || "(nothing due)")); } catch (err) { fail(err); } finally { e.target.disabled = false; }
    } }, "Preview next run (dry run)")),
    h("div", { style: { marginTop: "10px" } }, h("label", { class: "f" }, "Post due items (you, in Terminal)"), cmdBox(REL.terminal.run))));
  const out = h("div", { style: { marginTop: "10px" } });
  dry.firstChild.append(out);
  return wrap;
}

/* ------------------------------------------------------------------ 4. connections */
async function relConnections() {
  await relState(true);
  const st = REL.status;
  const wrap = h("div");
  wrap.append(...[h("div", { class: "note info" }, h("b", null, "The app never connects accounts and never posts. "),
    "Signing in, switching on scheduled (unattended) posting and every real upload are started by you in Terminal. The app shows the exact commands; copy them from here. It does not read the secrets folder."),
    !REL.publish ? h("div", { class: "note" }, "studio publish is not installed.") : null,
    st.error ? h("div", { class: "note" }, "studio publish status failed: ", st.error) : null].filter(Boolean));
  const grid = h("div", { class: "conngrid" });
  for (const p of REL.platforms) {
    const c = st.connections[p.id] || { state: "unknown", note: "" };
    const steps = REL.steps[p.id] || { today: "", steps: [] };
    const badge = { connected: ["ok", "connected"], "not-connected": ["warn", "not connected"], manual: ["", "pack + manual post"], problem: ["bad", "problem"] }[c.state] || ["", c.state];
    grid.append(h("section", { class: "panel conn" },
      h("div", { class: "row" }, h("h2", { style: { margin: 0 } }, p.label), h("span", { class: "badge " + badge[0] }, badge[1]),
        h("span", { class: "tiny muted mono", style: { marginLeft: "auto" } }, `cap ${REL.caps[p.id]}/day`)),
      h("p", { class: "small" }, h("b", null, "Today: "), c.state === "connected" ? "uploads by API (private by default)." : steps.today),
      c.state === "manual" && c.note ? h("p", { class: "small muted" }, "Why not automatic: ", c.note) : null,
      c.state === "problem" ? h("div", { class: "note small" }, c.note) : null,
      steps.steps.length ? h("details", { open: p.id === "youtube" && c.state !== "connected" }, h("summary", { class: "small" }, p.id === "youtube" ? "Steps only you can do" : "To automate later"),
        h("ol", { class: "small steps" }, steps.steps.map((s) => h("li", null, s)))) : null,
      steps.command && c.state !== "connected" ? cmdBox(steps.command, "Run in Terminal, not through the app or an agent.") : null,
      h("p", { class: "tiny muted" }, "AI label: ", p.ai_label)));
  }
  wrap.append(grid,
    h("section", { class: "panel", style: { marginTop: "18px" } }, h("h2", null, "Posting"),
      h("dl", { class: "sum-list wide" },
        h("dt", null, "Default privacy"), h("dd", null, st.default_privacy || "private"),
        h("dt", null, "Slots"), h("dd", { class: "mono" }, REL.slots.join(", ")),
        h("dt", null, "Scheduled posting"), h("dd", null, st.unattended ? "on" : "off")),
      h("label", { class: "f" }, "Post what is due (you, in Terminal)"), cmdBox(REL.terminal.run),
      h("label", { class: "f", style: { marginTop: "12px" } }, "Check connections and the queue"), cmdBox(REL.terminal.status),
      h("details", { style: { marginTop: "12px" } }, h("summary", { class: "small" }, "Scheduled posting without a terminal (off by default)"),
        h("p", { class: "small" }, "Needs both: ", h("code", null, '"publish": {"unattended": true}'), " in ~/VideoStudio/prefs.json (edit it yourself — the app never writes publish settings), and this command run by you in Terminal. Agents are always refused."),
        cmdBox(REL.terminal.unattended))));
  return wrap;
}

/* ------------------------------------------------------------------ 5. stats */
async function relStats() {
  const wrap = h("div");
  if (!REL.release.installed || !REL.release.subcommands.includes("stats")) {
    wrap.append(h("div", { class: "empty" }, h("b", null, "Not installed yet. "),
      "Stats come from studio release stats, which another part of the studio is still building. When it lands, paste or import your numbers here and see what holds viewers by style, hook, length and platform."));
    return wrap;
  }
  const res = h("div");
  const ta = h("textarea", { rows: 6, placeholder: "Paste a CSV export (a header row with project, platform, views, average percentage viewed, likes, shares, saves, follows…) or key=value lines, one video per line: project=my-short platform=tiktok views=1200 shares=40", "aria-label": "Stats to import" });
  let fmt = "csv";
  const file = h("input", { type: "file", accept: ".csv,.tsv,.txt", "aria-label": "CSV file", class: "vh" });
  const fileName = h("span", { class: "small muted" });
  const fileBtn = h("label", { class: "btn" }, "Choose a CSV…", file);
  file.addEventListener("change", () => { const f = file.files[0]; if (!f) return; if (f.size > 1024 * 1024) return toast("That file is over 1 MB", true); const r = new FileReader(); r.onload = () => { ta.value = r.result; fmt = "csv"; fileName.textContent = f.name; }; r.readAsText(f); });
  const impOut = h("div");
  const imp = h("button", { class: "btn primary", type: "button", disabled: !REL.release.stats_import, onclick: async () => {
    imp.disabled = true;
    try { const r = await api("/api/release/stats/import", { body: { text: ta.value, format: fmt } }); put(impOut, h("p", { class: "small" }, r.imported != null ? `Imported ${r.imported} row${r.imported === 1 ? "" : "s"}.` : "Imported."), h("details", null, h("summary", { class: "tiny muted" }, "output"), h("pre", { class: "cmdline" }, r.output || ""))); toast("Imported"); await drawReport(); } catch (e) { fail(e); } finally { imp.disabled = false; }
  } }, "Import");
  wrap.append(h("section", { class: "panel" }, h("h2", null, "Import numbers"),
    h("div", { class: "row", style: { marginBottom: "8px" } }, seg([["csv", "CSV"], ["paste", "key=value lines"]], fmt, (v) => (fmt = v), "Format"), fileBtn, fileName),
    ta, h("div", { class: "row", style: { marginTop: "8px" } }, imp, !REL.release.stats_import ? h("span", { class: "tiny muted" }, "studio release stats import is not available in this version.") : null), impOut),
  res);
  async function drawReport() {
    put(res, h("p", { class: "small muted" }, "Loading the report…"));
    const r = await api("/api/release/stats");
    if (r.error) return put(res, h("div", { class: "note" }, r.error));
    put(res, statsReport(r));
  }
  await drawReport();
  return wrap;
}
function statsReport(r) {
  const out = [];
  const LABEL = { style: "Style", hook_type: "Hook", length_bucket: "Length", platform: "Platform" };
  const fmtCell = (v) => v == null ? "—" : typeof v === "boolean" ? (v ? "yes" : "") : typeof v === "number" ? (Number.isInteger(v) ? String(v) : Math.abs(v) < 1 ? v.toFixed(3) : v.toFixed(1)) : String(v);
  out.push(h("p", { class: "small muted" }, r.total != null ? `${r.total} imported data point${r.total === 1 ? "" : "s"}.` : ""));
  const grid = h("div", { class: "statgrid" });
  for (const g of r.groups || []) {
    const cols = [...new Set(g.rows.flatMap((x) => Object.keys(x)))].filter((c) => c !== "value" && c !== "low_n").slice(0, 7);
    grid.append(h("section", { class: "relsect" }, h("h2", null, "By " + (LABEL[g.dimension] || g.dimension.replace(/_/g, " ").toLowerCase())),
      g.rows.length ? h("table", { class: "t" }, h("thead", null, h("tr", null, h("th", null, LABEL[g.dimension] || g.dimension), cols.map((c) => h("th", { class: "num" }, c === "n" ? "n" : c.replace(/_/g, " "))))),
        h("tbody", null, g.rows.map((x) => h("tr", { class: x.low_n ? "thin" : null }, h("td", null, x.value, x.low_n ? h("span", { class: "tiny muted" }, " · small sample") : null), cols.map((c) => h("td", { class: "num" }, fmtCell(x[c])))))))
        : h("p", { class: "small muted" }, "No numbers yet.")));
  }
  out.push(grid);
  out.push(h("section", { class: "relsect" }, h("h2", null, "Suggested lessons"),
    (r.lessons || []).length ? h("ul", { class: "lessons-s" }, r.lessons.map((l) => {
      const btn = h("button", { class: "btn sm", type: "button", onclick: async () => {
        btn.disabled = true;
        try { await api("/api/lessons", { body: { text: l.text, niche: "global" } }); toast("Added to Learned"); put(btn, "Added ✓"); } catch (e) { fail(e); btn.disabled = false; }
      } }, "Add to Learned");
      return h("li", null, h("span", null, l.text, l.tentative ? h("span", { class: "badge warn", style: { marginLeft: "8px" } }, "tentative") : null,
        l.dimension ? h("span", { class: "tiny muted" }, ` · ${LABEL[l.dimension] || l.dimension}${l.n != null ? `, n=${l.n}` : ""}`) : null), btn);
    })) : h("p", { class: "small muted" }, "No suggestions yet — they appear once there are enough numbers to compare.")));
  return h("div", null, out);
}
