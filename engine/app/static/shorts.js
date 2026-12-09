/* Shorts Factory, Series and batch pages. Loaded before app.js; uses its helpers (h, put, api, seg, …) at call time. */
"use strict";

const FACTORY_KEY = "studio.factory";
const SHORT_FB_TAGS = ["funnier", "faster cuts", "more motion", "different ending", "too long", "voice"];
const LOOK_LABEL = { ps2: "PS2", "ps2-cutscene": "PS2 cutscene", ps1: "PS1", toy: "Toy", toon: "Toon", flat: "Flat" };

async function shortsState(force) {
  if (!S.shorts || force) S.shorts = await api("/api/shorts/state");
  return S.shorts;
}
function loadFactory() {
  let f = {};
  try { f = JSON.parse(localStorage.getItem(FACTORY_KEY)) || {}; } catch (e) { /* */ }
  return { style: "", premises: "", surprise: false, count: 3, look: "", series: "", newSeries: "", voice: "", cast: [], seconds: null, director: "local",
    format: "", host: "", sidekick: "", mathTopics: [], musicTrack: "", aiLook: false, ...f };
}
function saveFactory(F) { localStorage.setItem(FACTORY_KEY, JSON.stringify(F)); }
const CUTSCENE_STYLES = { "met-me": "met-me", "ps2-cutscene": "maxim" };   // styles that play a music-library bed -> prefs key
const cutsceneStyle = (s) => !!(s && CUTSCENE_STYLES[s.id]);
const lowpolyGroup = (s) => s.family !== "studio" && !cutsceneStyle(s) && (s.family === "lowpoly" || s.scene3d);
const studioStyle = (s) => !!(s && s.family === "studio");
const fmtEta = (s) => s == null ? "" : s < 60 ? `~${Math.max(5, Math.round(s / 5) * 5)} s` : `~${Math.round(s / 60)} min`;

/* ------------------------------------------------------------------ style preview tile (lazy) */
const previewCache = {};
function previewTile(st, { render = false, size = "" } = {}) {
  const box = h("div", { class: "vtile-prev " + size, "aria-hidden": "true" }, h("span", { class: "pv-ph" }, ""));
  let timer = null, tries = 0;
  async function load() {
    clearTimeout(timer);
    if (!document.contains(box) && tries > 0) return;
    tries++;
    const again = () => { timer = setTimeout(load, Math.min(15000, 3000 + tries * 500)); };
    try {
      const q = new URLSearchParams({ style: st.id, render: render ? "1" : "0" });
      const d = previewCache[st.id] && previewCache[st.id].status === "ready" ? previewCache[st.id] : await api("/api/shorts/preview?" + q);
      previewCache[st.id] = d;
      if (d.example && d.example.video) {
        const v = h("video", { src: d.example.video, poster: d.example.thumb || null, muted: true, loop: true, playsinline: true, preload: "none" });
        v.muted = true;
        box.closest(".scard") && box.closest(".scard").addEventListener("mouseenter", () => v.play().catch(() => {}));
        box.closest(".scard") && box.closest(".scard").addEventListener("mouseleave", () => v.pause());
        put(box, v, h("span", { class: "pv-tag" }, "made"));
      } else if (d.frames && d.frames.length) {
        put(box, h("img", { src: d.frames[0], alt: "" }), d.frames[1] ? h("img", { class: "alt", src: d.frames[1], alt: "" }) : null);
      } else {
        put(box, h("span", { class: "pv-ph" }, ["queued", "rendering"].includes(d.status) ? "rendering sample…" : d.status === "error" ? "no sample" : ""));
        if (["queued", "rendering"].includes(d.status)) again();
      }
    } catch (e) { /* preview is optional */ }
  }
  const io = new IntersectionObserver((ents) => { if (ents.some((e) => e.isIntersecting)) { io.disconnect(); load(); } }, { rootMargin: "200px" });
  io.observe(box);
  onLeave(() => { io.disconnect(); clearTimeout(timer); });
  return box;
}

/* ================================================================== 01 SHORTS FACTORY */
async function pageShorts() {
  const [ss] = await Promise.all([shortsState(true), ensureVoices().catch(() => {})]);
  const C = ss.caps;
  const F = loadFactory();
  if (F.style && !ss.styles.some((s) => s.id === F.style)) F.style = "";
  if (F.look && !ss.looks.includes(F.look)) F.look = "";
  if (F.director === "claude" && !ss.directors.claude.ok) F.director = "local";
  if (F.director === "api" && !(ss.directors.api && ss.directors.api.ok)) F.director = "local";
  const page = h("div", { class: "page wide", "data-title": "Shorts" });
  page.append(pageHead("03 — Shorts", "Shorts factory", "Pick a style, give it a premise or let it surprise you, and make a batch. Runs on this Mac: local director, Kokoro voices.",
    h("a", { class: "btn", href: "#/series" }, "Series →")));
  if (!C.installed) page.append(h("div", { class: "note", style: { marginBottom: "18px" } }, h("b", null, "Making shorts isn't set up on this Mac yet. "), h("a", { href: "#/system" }, "Open System"), " and click Run check to see why."));
  const capBadge = (ok, label, wait) => h("span", { class: "badge " + (ok ? "ok" : ""), title: ok ? "available" : wait }, h("span", { class: "dot " + (ok ? "ok" : "") }), label);
  const hasLowpoly = ss.styles.some((s) => s.family === "lowpoly");
  page.append(h("div", { class: "capstrip" }, h("span", { class: "small muted" }, "Engine:"),
    capBadge(hasLowpoly && ss.styles.some((s) => s.family === "lowpoly" && s.accepted), "low-poly presets", "not in this engine version yet"),
    capBadge(C.count, "batch in one run", "not in this engine version — the app makes the shorts one after another"),
    capBadge(C.premise_auto, "premise auto", "not in this engine version — Surprise me uses the style's seed premises"),
    capBadge(C.series, "series", "not in this engine version yet"),
    capBadge(ss.looks.length > 0, "looks" + (ss.looks.length ? ` (${ss.looks.join(", ")})` : ""), "not in this engine version yet"),
    capBadge(!!C.fast, "fast path", "not in this engine version yet")));

  const left = h("div", { class: "fleft" }), right = h("aside", { class: "fright" });
  page.append(h("div", { class: "factory" }, left, right));
  const queueEl = h("section", { class: "queue" }), wallEl = h("section"), resultsEl = h("section", { class: "results" });
  left.append(queueEl, wallEl, resultsEl);

  // ---- style wall
  const styleOf = () => ss.styles.find((s) => s.id === F.style);
  function pick(st) {
    if (!st.accepted) return toast(studioStyle(st) ? `${st.name} isn't available in the engine yet` : "The engine doesn't read the low-poly presets yet", true);
    if (F.style !== st.id && (studioStyle(st) || studioStyle(styleOf()))) { F.premises = ""; F.voice = ""; F.series = ""; }
    F.style = st.id;
    if (st.default_seconds) F.seconds = Math.round(st.default_seconds / 5) * 5;
    else if (st.length_s) F.seconds = Math.round((st.length_s[0] + st.length_s[1]) / 10) * 5;
    if (st.voice) F.voice = st.voice;
    if (st.cast_voices && st.cast_voices.length > 1) F.cast = [...st.cast_voices];
    else F.cast = [];
    if (st.look_id && ss.looks.includes(st.look_id)) F.look = st.look_id;
    saveFactory(F);
    $$(".scard", wallEl).forEach((c) => c.setAttribute("aria-pressed", String(c.dataset.id === st.id)));
    renderComposer();
  }
  function card(st, big) {
    const meta = [st.length_s ? `${st.length_s[0]}–${st.length_s[1]} s` : null, st.scene3d ? "3D" : null, st.seeds.length ? `${st.seeds.length} seeds` : null].filter(Boolean).join(" · ");
    return h("button", { type: "button", class: "scard" + (big ? " big" : "") + (st.accepted ? "" : " off"), "data-id": st.id, "aria-pressed": String(F.style === st.id), onclick: () => pick(st) },
      previewTile(st, { render: st.scene3d, size: big ? "" : "sm" }),
      h("span", { class: "sbody" },
        h("span", { class: "sn" }, st.name),
        h("span", { class: "sd" }, st.pitch),
        st.look ? h("span", { class: "slook", title: st.look }, st.look.length < 12 ? "look: " + (LOOK_LABEL[st.look] || st.look) : st.look) : null,
        h("span", { class: "sm" }, meta, st.accepted ? null : h("span", { class: "badge", style: { marginLeft: "6px" } }, "engine update pending"))));
  }
  function renderWall() {
    const groups = [
      ["Studio originals", "host + robot sidekick explainers, sourced ink true stories, animated math", ss.styles.filter(studioStyle), true],
      ["Cutscene monologues", "'You met me at a very X time in my life' — game-cutscene monologues over a slowed + reverb bed", ss.styles.filter(cutsceneStyle), true],
      ["Low-poly", "PS2-style parodies, mission HUDs, blocky rule-town stories — the 3D styles", ss.styles.filter(lowpolyGroup).sort((a, b) => b.accepted - a.accepted), true],
      // anything else the research files still list (retired presets are filtered out by the server); empty groups are not shown
      ["More styles", "", ss.styles.filter((s) => !studioStyle(s) && !cutsceneStyle(s) && !lowpolyGroup(s)), false],
    ];
    put(wallEl, groups.filter((g) => g[2].length).map(([t, sub, list, big]) => h("div", { class: "sfam" + (big ? " lowpoly" : "") },
      h("h2", null, t, h("span", { class: "muted small sub" }, sub)),
      big && hasLowpoly && list.some((s) => !s.accepted) ? h("p", { class: "small muted", style: { margin: "-4px 0 10px" } }, "Dimmed styles aren't in this engine version yet; they unlock on their own when it is updated.") : null,
      big && !hasLowpoly ? h("p", { class: "small muted", style: { margin: "-4px 0 10px" } }, "The dedicated low-poly presets (ps2-hustle-parody, ps2-mission, town-rule-story…) appear here as soon as the director ships them.") : null,
      h("div", { class: "swall" + (big ? " big" : "") }, list.map((s) => card(s, big))))));
  }

  // ---- composer
  let planTimer = null, planSeq = 0;
  const cmdEl = h("div", { class: "cmdline" }), notesEl = h("div");
  function body() {
    const series = F.series === "__new" ? (F.newSeries || "").trim() : F.series;
    const st = styleOf();
    if (studioStyle(st)) {
      const b = { style: F.style, premises: F.premises.split("\n").map((x) => x.trim()).filter(Boolean), surprise: F.surprise, count: F.count,
        series: series || null, seconds: F.seconds, director: F.director, fast: !!ss.fast };
      if (st.id === "duo") Object.assign(b, { format: F.format || null, host: F.host || null, sidekick: F.sidekick || null });
      else b.voice = F.voice || null;
      if (st.id === "mathshort") { b.math_topics = F.surprise ? [] : F.mathTopics.slice(0, ss.max_count); b.premises = F.surprise ? [] : b.premises; }
      return b;
    }
    return { style: F.style, premises: F.premises.split("\n").map((x) => x.trim()).filter(Boolean), surprise: F.surprise, count: F.count, look: F.look || null,
      series: series || null, voice: F.voice || null, cast: F.cast.length > 1 ? F.cast : [], seconds: F.seconds, director: F.director, fast: !!ss.fast,
      ...(cutsceneStyle(st) ? { voice: null, cast: [], look: null, series: null, seconds: null, fast: false, ...(C.music_track ? { music_track: F.musicTrack || null } : {}),
        ...(F.aiLook && aiLookOk(st) ? { ai_look: true } : {}) } : {}) };
  }
  function refreshPlan() {
    clearTimeout(planTimer);
    planTimer = setTimeout(async () => {
      const seq = ++planSeq;
      if (!F.style) { put(cmdEl, "Pick a style first."); put(notesEl); return; }
      try {
        const r = await api("/api/shorts/plan", { body: body() });
        if (seq !== planSeq) return;
        if (r.error) { put(cmdEl, h("span", { class: "muted" }, "—")); put(notesEl, h("p", { class: "small bad-t", style: { margin: "8px 0 0" } }, r.error)); go.disabled = true; return; }
        put(cmdEl, r.commands.map((c, i) => h("div", { class: "cmd" }, r.commands.length > 1 ? h("span", { class: "muted" }, `${i + 1}. `) : null, c)));
        put(notesEl, r.notes.map((n) => h("p", { class: "tiny muted", style: { margin: "6px 0 0" } }, n)),
          r.mode === "app" && r.count > 1 ? h("p", { class: "tiny muted", style: { margin: "6px 0 0" } }, `Runs as one batch: ${r.count} shorts back to back.`) : null);
        go.disabled = !C.installed;
      } catch (e) { if (seq === planSeq) { put(cmdEl, h("span", { class: "muted" }, "—")); put(notesEl, h("p", { class: "small bad-t", style: { margin: "8px 0 0" } }, e.message)); go.disabled = true; } }
    }, 250);
  }
  const aiLookOk = (st) => !!(ss.ai_look && !ss.ai_look.reason && ss.ai_look.styles.includes(st.id));
  const go = h("button", { class: "btn accent big", type: "button", style: { width: "100%", justifyContent: "center" }, onclick: make });
  function renderComposer() {
    const st = styleOf();
    saveFactory(F);
    if (!st) {
      put(right, h("div", { class: "panel" }, h("h3", null, "Make on command"), h("p", { class: "muted", style: { margin: 0 } }, "Pick a style from the wall to start.")));
      return;
    }
    if (studioStyle(st)) return renderStudioComposer(st);
    const prem = h("textarea", { rows: 3, maxlength: (ss.max_premise + 1) * 10, "aria-label": "Premises, one per line", disabled: F.surprise && C.premise_auto && !F.premises,
      placeholder: st.premise_needed ? "One premise per line — e.g. In this town, rent is paid in compliments" : "Topic, one per line (optional)",
      oninput: (e) => { F.premises = e.target.value; saveFactory(F); refreshPlan(); } });
    prem.value = F.premises;
    const seedChips = h("div", { class: "chips seeds" }, st.seeds.map((s) => h("button", { type: "button", class: "chip", title: "Add this premise",
      "aria-pressed": String(F.premises.split("\n").map((x) => x.trim()).includes(s)),
      onclick: (e) => { const lines = F.premises.split("\n").map((x) => x.trim()).filter(Boolean); const k = lines.indexOf(s); if (k >= 0) lines.splice(k, 1); else lines.push(s);
        F.premises = lines.join("\n"); prem.value = F.premises; prem.disabled = false; e.currentTarget.setAttribute("aria-pressed", String(k < 0)); saveFactory(F); refreshPlan(); } }, s)));
    const countVal = h("b", { class: "mono cnum" }, String(F.count));
    const setCount = (n) => { F.count = Math.max(1, Math.min(ss.max_count, n)); countVal.textContent = F.count; put(go, `Make ${F.count} short${F.count > 1 ? "s" : ""}`); refreshPlan(); saveFactory(F); };
    const kv = (S.voices && S.voices.kokoro) || [];
    const vopts = voiceOptions().filter(([id]) => !kv.length || kv.some((v) => v.id === id && v.english !== false));
    if (!F.voice) F.voice = st.voice || "am_puck";
    const castBox = h("div", { class: "cast" });
    const drawCast = () => put(castBox, F.cast.map((v, i) => h("span", { class: "slot" }, h("b", null, String.fromCharCode(65 + i)),
      playBtn(() => [F.cast[i], 1.1, ["Okay. Nobody panic.", "I am extremely calm.", "Why is everyone looking at me?"][i]], "Play cast voice"),
      h("div", { style: { width: "132px" } }, selectEl(vopts.map(([id]) => [id, id]), v, (x) => { F.cast[i] = x; saveFactory(F); refreshPlan(); }, { "aria-label": `Cast voice ${String.fromCharCode(65 + i)}` })),
      h("button", { class: "btn ghost icon-btn", type: "button", "aria-label": "Remove cast voice", onclick: () => { F.cast.splice(i, 1); drawCast(); refreshPlan(); } }, "×"))),
      F.cast.length < 3 ? h("button", { class: "btn ghost", type: "button", onclick: () => { F.cast.push(F.cast.length ? "af_bella" : F.voice); if (F.cast.length === 1) F.cast.push("af_bella"); drawCast(); refreshPlan(); } }, F.cast.length ? "+ voice" : "+ cast voices") : null);
    drawCast();
    // music (cutscene styles): Default (the style's saved default, else auto) / Auto / No music / a library track, with inline play
    const musicField = h("div", { class: "field" }, h("label", { class: "f" }, "Music ", h("a", { href: "#/music", class: "muted small" }, "all tracks →")), h("div", { class: "muted small" }, "loading…"));
    if (cutsceneStyle(st) && C.music_track) ensureMusic().then((M) => {
      const opts = musicOptions(M, CUTSCENE_STYLES[st.id]);
      if (!opts.some(([v]) => v === F.musicTrack)) F.musicTrack = "";
      put(musicField, h("label", { class: "f" }, "Music ", h("a", { href: "#/music", class: "muted small" }, "all tracks →")),
        h("div", { class: "voice-line" }, musicPlayBtn(() => F.musicTrack || (M.defaults || {})[CUTSCENE_STYLES[st.id]], "Play the selected music"),
          selectEl(opts, F.musicTrack, (v) => { F.musicTrack = v; saveFactory(F); refreshPlan(); }, { "aria-label": "Music" })));
    }).catch(() => put(musicField, h("label", { class: "f" }, "Music"), h("div", { class: "muted small" }, "The music library couldn't be read; the style's default bed is used.")));
    const lenVal = h("b", { class: "mono" }, (F.seconds || 45) + " s");
    const lr = st.length_s || [15, 90];
    const seriesSel = C.series ? selectEl([["", "No series"], ...ss.series.map((x) => [x.name, `${x.title} (${x.episodes} ep)`]), ["__new", "+ New series…"]], F.series, (v) => { F.series = v; renderComposer(); }, { "aria-label": "Series" }) : null;
    const dirs = [["local", "Local model"]].concat(ss.directors.claude.ok ? [["claude", "Claude"]] : [], ss.directors.api && ss.directors.api.ok ? [["api", "Claude (API key)"]] : []);
    put(go, `Make ${F.count} short${F.count > 1 ? "s" : ""}`);
    put(right, h("div", { class: "panel composer" },
      h("div", { class: "kick" }, st.family_label), h("h2", { style: { margin: "2px 0 4px" } }, st.name), h("p", { class: "small muted", style: { margin: "0 0 14px" } }, st.pitch.slice(0, 180) + (st.pitch.length > 180 ? "…" : "")),
      h("div", { class: "field" }, h("div", { class: "row", style: { justifyContent: "space-between", marginBottom: "6px" } }, h("label", { class: "f", style: { margin: 0 } }, "Premise"),
        h("label", { class: "toggle small" }, h("input", { type: "checkbox", checked: F.surprise, onchange: (e) => { F.surprise = e.target.checked; renderComposer(); } }), "Surprise me",
          h("span", { class: "muted" }, C.premise_auto ? " (director picks)" : " (from seeds)"))),
        prem, st.seeds.length ? h("div", { class: "tiny muted", style: { margin: "8px 0 4px" } }, "Seed premises — click to add") : null, seedChips),
      h("div", { class: "grid2", style: { gap: "14px" } },
        h("div", { class: "field" }, h("label", { class: "f" }, "How many"), h("div", { class: "stepper" },
          h("button", { type: "button", class: "btn icon-btn", "aria-label": "Fewer", onclick: () => setCount(F.count - 1) }, "−"), countVal,
          h("button", { type: "button", class: "btn icon-btn", "aria-label": "More", onclick: () => setCount(F.count + 1) }, "+"))),
        cutsceneStyle(st) ? h("div", { class: "field" }, h("label", { class: "f" }, "Length"), h("div", { class: "small muted" }, st.length_s ? `${st.length_s[0]}–${st.length_s[1]} s, set by the script` : "set by the script")) :
        h("div", { class: "field" }, h("label", { class: "f" }, "Length ", lenVal), h("input", { type: "range", min: Math.max(10, Math.min(lr[0], 15)), max: Math.min(180, Math.max(lr[1], 60)), step: 5, value: F.seconds || 45, "aria-label": "Length in seconds",
          oninput: (e) => { F.seconds = +e.target.value; lenVal.textContent = F.seconds + " s"; saveFactory(F); refreshPlan(); } }))),
      ss.looks.length && st.scene3d && !cutsceneStyle(st) ? h("div", { class: "field" }, h("label", { class: "f" }, "Look"), seg([["", "Style default"], ...ss.looks.map((l) => [l, LOOK_LABEL[l] || cap(l)])], F.look, (v) => { F.look = v; saveFactory(F); refreshPlan(); }, "Look")) : null,
      C.series && !cutsceneStyle(st) ? h("div", { class: "field" }, h("label", { class: "f" }, "Series"), seriesSel,
        F.series === "__new" ? h("input", { type: "text", maxlength: 48, placeholder: "new-series-name", "aria-label": "New series name", value: F.newSeries, style: { marginTop: "6px" },
          oninput: (e) => { F.newSeries = e.target.value.toLowerCase().replace(/[^a-z0-9_-]/g, "-").replace(/^-+/, ""); e.target.value = F.newSeries; saveFactory(F); refreshPlan(); } }) : null) : null,
      cutsceneStyle(st) ? h("p", { class: "tiny muted", style: { margin: "0 0 12px" } }, "Voice, look, pacing and sound come from the style (the PS2 cutscene audio profile); pick the music below.") :
        h("div", { class: "field" }, h("label", { class: "f" }, "Narrator"), h("div", { class: "voice-line" }, playBtn(() => [F.voice, 1.1], "Play narrator"), selectEl(vopts, F.voice, (v) => { F.voice = v; saveFactory(F); refreshPlan(); }, { "aria-label": "Narrator voice" }))),
      cutsceneStyle(st) ? null : h("div", { class: "field" }, h("label", { class: "f" }, "Cast ", h("span", { class: "muted" }, "— Kokoro voices, one per character")), castBox),
      cutsceneStyle(st) && C.music_track ? musicField : null,
      cutsceneStyle(st) && (ss.ai_look || {}).styles && ss.ai_look.styles.includes(st.id) ? h("div", { class: "field" },
        h("label", { class: "toggle small", style: { display: "flex" }, title: aiLookOk(st) ? "" : ss.ai_look.reason },
          h("input", { type: "checkbox", checked: !!F.aiLook && aiLookOk(st), disabled: !aiLookOk(st), onchange: (e) => { F.aiLook = e.target.checked; saveFactory(F); refreshPlan(); } }),
          "AI look (experimental, ~10 min, uses a local image model)"),
        !aiLookOk(st) ? h("div", { class: "tiny muted", style: { marginTop: "4px" } }, ss.ai_look.reason, " ", h("a", { href: "#/system" }, "Open System →")) : null) : null,
      h("div", { class: "field" }, h("label", { class: "f" }, "Director"), seg(dirs, F.director, (v) => { F.director = v; saveFactory(F); refreshPlan(); }, "Director"),
        h("div", { class: "tiny muted", style: { marginTop: "4px" } }, ss.directors.local.note + (ss.directors.claude.ok ? "" : " · Claude not available"))),
      C.fast && !cutsceneStyle(st) ? h("label", { class: "toggle small", style: { display: "flex", marginBottom: "12px" } }, h("input", { type: "checkbox", checked: ss.fast, onchange: async (e) => { try { await api("/api/shorts/prefs", { body: { fast: e.target.checked } }); ss.fast = e.target.checked; refreshPlan(); } catch (er) { fail(er); } } }), "Fast model path") : null,
      go, notesEl, advancedCmd(cmdEl)));
    refreshPlan();
  }
  /* ---- composer for the studio styles (duo / inkstory / mathshort) */
  let mathCat = null;
  function renderStudioComposer(st) {
    const kv = (S.voices && S.voices.kokoro) || [];
    const vopts = voiceOptions().filter(([id]) => !kv.length || kv.some((v) => v.id === id && v.english !== false));
    const countVal = h("b", { class: "mono cnum" }, String(F.count));
    const setCount = (n) => { F.count = Math.max(1, Math.min(ss.max_count, n)); countVal.textContent = F.count; put(go, `Make ${F.count} short${F.count > 1 ? "s" : ""}`); refreshPlan(); saveFactory(F); };
    const lr = st.length_s || [25, 75];
    const lenVal = h("b", { class: "mono" }, (F.seconds || st.default_seconds || 40) + " s");
    const lenField = h("div", { class: "field" }, h("label", { class: "f" }, "Length ", lenVal, h("span", { class: "muted tiny" }, " · 61 s+ adds real extra beats")),
      h("input", { type: "range", min: Math.max(15, lr[0]), max: Math.min(180, Math.max(lr[1], 65)), step: 5, value: F.seconds || st.default_seconds || 40, "aria-label": "Length in seconds",
        oninput: (e) => { F.seconds = +e.target.value; lenVal.textContent = F.seconds + " s"; saveFactory(F); refreshPlan(); } }));
    const countField = h("div", { class: "field" }, h("label", { class: "f" }, "How many"), h("div", { class: "stepper" },
      h("button", { type: "button", class: "btn icon-btn", "aria-label": "Fewer", onclick: () => setCount(F.count - 1) }, "−"), countVal,
      h("button", { type: "button", class: "btn icon-btn", "aria-label": "More", onclick: () => setCount(F.count + 1) }, "+")));
    const topicBox = (ph) => {
      const t = h("textarea", { rows: 3, maxlength: (ss.max_premise + 1) * 10, "aria-label": "Topics, one per line", disabled: F.surprise && !F.premises, placeholder: ph,
        oninput: (e) => { F.premises = e.target.value; saveFactory(F); refreshPlan(); } });
      t.value = F.premises;
      return t;
    };
    const surprise = (label) => h("label", { class: "toggle small" }, h("input", { type: "checkbox", checked: F.surprise, onchange: (e) => { F.surprise = e.target.checked; renderComposer(); } }), label);
    const seedChips = st.seeds.length ? h("div", { class: "chips seeds" }, st.seeds.map((x) => h("button", { type: "button", class: "chip", "aria-pressed": String(F.premises.split("\n").map((y) => y.trim()).includes(x)),
      onclick: () => { const lines = F.premises.split("\n").map((y) => y.trim()).filter(Boolean); const k = lines.indexOf(x); if (k >= 0) lines.splice(k, 1); else lines.push(x); F.premises = lines.join("\n"); F.surprise = false; renderComposer(); } }, x))) : null;
    const seriesSel = C.series ? h("div", { class: "field" }, h("label", { class: "f" }, "Series ", h("span", { class: "muted tiny" }, st.id === "duo" ? "— keeps host + sidekick, rotates formats, never repeats a hook" : st.id === "mathshort" ? "— walks the catalogue without repeats" : "— never repeats a story")),
      selectEl([["", "No series"], ...ss.series.filter((x) => !x.style || x.style === st.id).map((x) => [x.name, `${x.title} (${x.episodes} ep)`]), ["__new", "+ New series…"]], F.series, (v) => { F.series = v; renderComposer(); }, { "aria-label": "Series" }),
      F.series === "__new" ? h("input", { type: "text", maxlength: 48, placeholder: "new-series-name", "aria-label": "New series name", value: F.newSeries, style: { marginTop: "6px" },
        oninput: (e) => { F.newSeries = e.target.value.toLowerCase().replace(/[^a-z0-9_-]/g, "-").replace(/^-+/, ""); e.target.value = F.newSeries; saveFactory(F); refreshPlan(); } }) : null) : null;
    const dirs = [["local", "Local model"]].concat(ss.directors.claude.ok ? [["claude", "Claude"]] : [], ss.directors.api && ss.directors.api.ok ? [["api", "Claude (API key)"]] : []);
    const opts = [];
    if (st.id === "duo") {
      const nameIn = (key, list, label) => {
        const id = "dl-" + key;
        return h("div", { class: "field" }, h("label", { class: "f", for: "in-" + key }, label),
          h("input", { id: "in-" + key, type: "text", list: id, maxlength: 12, placeholder: "Any (" + list.join(", ") + ")", value: F[key], "aria-label": label,
            oninput: (e) => { F[key] = e.target.value.replace(/[^A-Za-z]/g, "").slice(0, 12); if (F[key]) F[key] = F[key][0].toUpperCase() + F[key].slice(1).toLowerCase(); e.target.value = F[key]; saveFactory(F); refreshPlan(); } }),
          h("datalist", { id }, list.map((n) => h("option", { value: n }))));
      };
      opts.push(h("div", { class: "field" }, h("div", { class: "row", style: { justifyContent: "space-between", marginBottom: "6px" } }, h("label", { class: "f", style: { margin: 0 } }, "Topic"), surprise("Model proposes distinct topics")),
        topicBox("One topic per line — e.g. why ice floats on water"), seedChips),
        h("div", { class: "field" }, h("label", { class: "f" }, "Format"), selectEl([["", "Rotate (least used first)"], ...st.formats.map((f) => [f.id, f.title])], F.format, (v) => { F.format = v; saveFactory(F); refreshPlan(); }, { "aria-label": "Dialogue format" })),
        h("div", { class: "grid2", style: { gap: "14px" } }, nameIn("host", st.hosts, "Host"), nameIn("sidekick", st.sidekicks, "Robot sidekick")));
    } else if (st.id === "inkstory") {
      opts.push(h("div", { class: "field" }, h("div", { class: "row", style: { justifyContent: "space-between", marginBottom: "6px" } }, h("label", { class: "f", style: { margin: 0 } }, "True story"), surprise("Model proposes stories")),
        topicBox("One per line — e.g. the London skyscraper that melted a car"), seedChips,
        h("div", { class: "note small", style: { marginTop: "8px" } }, h("b", null, "Finds sources first. "), "Each topic is looked up on Wikipedia and the web before writing; every fact must come from those sources. A topic with no sources is refused, never invented. Sources are listed in the project's brief.")));
    } else {
      const picker = h("div", { class: "mtopics", role: "group", "aria-label": "Math topics" });
      const search = h("input", { type: "search", placeholder: "Search topics (binary search, eigen…)", "aria-label": "Search math topics", oninput: () => drawPicker() });
      const nextBtn = h("button", { type: "button", class: "btn", onclick: () => { if (!mathCat) return; F.mathTopics = mathCat.next.slice(0, F.count); F.surprise = false; saveFactory(F); drawPicker(); refreshPlan(); } }, `Next ${F.count} unused`);
      const clearBtn = h("button", { type: "button", class: "btn ghost", onclick: () => { F.mathTopics = []; saveFactory(F); drawPicker(); refreshPlan(); } }, "Clear");
      const info = h("div", { class: "tiny muted", style: { margin: "6px 0" } });
      function drawPicker() {
        if (!mathCat) { put(picker, h("p", { class: "small muted" }, "Loading the catalogue…")); return; }
        if (!mathCat.available) { put(picker, h("p", { class: "small muted" }, "The math catalogue isn't available in the engine yet.")); return; }
        const q = search.value.trim().toLowerCase();
        const list = mathCat.topics.filter((t) => !q || (t.title + " " + t.id + " " + t.area + " " + t.summary).toLowerCase().includes(q));
        put(info, `${F.mathTopics.length} picked · ${mathCat.next.length} of ${mathCat.topics.length} unused` + (F.series ? " in this series" : ""));
        put(picker, list.map((t) => h("label", { class: "mt" + (t.used ? " used" : ""), title: t.summary },
          h("input", { type: "checkbox", checked: F.mathTopics.includes(t.id), onchange: (e) => {
            F.mathTopics = e.target.checked ? [...F.mathTopics, t.id].slice(0, ss.max_count) : F.mathTopics.filter((x) => x !== t.id); F.surprise = false; saveFactory(F); drawPicker(); refreshPlan(); } }),
          h("span", { class: "mtt" }, t.title), h("span", { class: "tiny muted" }, t.area + (t.used ? " · made" + (t.times > 1 ? ` ×${t.times}` : "") : "")))));
      }
      const series = F.series === "__new" ? "" : F.series;
      api("/api/shorts/topics?" + new URLSearchParams({ style: "mathshort", ...(series ? { series } : {}) })).then((d) => { mathCat = d; drawPicker(); }).catch(() => { mathCat = { available: false, topics: [], next: [] }; drawPicker(); });
      opts.push(h("div", { class: "field" }, h("div", { class: "row", style: { justifyContent: "space-between", marginBottom: "6px" } }, h("label", { class: "f", style: { margin: 0 } }, "Topics"),
        surprise("Walk the catalogue (next unused)")),
        h("div", { class: "row", style: { gap: "6px", marginBottom: "6px" } }, search, nextBtn, clearBtn), info, picker,
        h("details", { style: { marginTop: "8px" } }, h("summary", { class: "small" }, "Or a new topic (the local model outlines it)"), topicBox("e.g. why the harmonic series diverges"))));
      drawPicker();
    }
    put(go, `Make ${F.count} short${F.count > 1 ? "s" : ""}`);
    put(right, h("div", { class: "panel composer" },
      h("div", { class: "kick" }, st.family_label), h("h2", { style: { margin: "2px 0 4px" } }, st.name), h("p", { class: "small muted", style: { margin: "0 0 14px" } }, st.pitch.slice(0, 220) + (st.pitch.length > 220 ? "…" : "")),
      ...opts,
      h("div", { class: "grid2", style: { gap: "14px" } }, countField, lenField),
      seriesSel,
      st.id !== "duo" ? h("div", { class: "field" }, h("label", { class: "f" }, "Narrator"), h("div", { class: "voice-line" }, playBtn(() => [F.voice || st.voice || "am_michael", 1.1], "Play narrator"),
        selectEl([["", st.id === "mathshort" ? "Varies per short" : "Style default"], ...vopts], F.voice, (v) => { F.voice = v; saveFactory(F); refreshPlan(); }, { "aria-label": "Narrator voice" }))) : null,
      st.id !== "mathshort" ? h("div", { class: "field" }, h("label", { class: "f" }, "Director"), seg(dirs, F.director, (v) => { F.director = v; saveFactory(F); refreshPlan(); }, "Director"),
        h("div", { class: "tiny muted", style: { marginTop: "4px" } }, "The local model writes only the outline; " + (ss.fast ? "fast path on: no punch-up pass." : "a stronger local model then punches it up."))) : null,
      C.fast && st.id !== "mathshort" ? h("label", { class: "toggle small", style: { display: "flex", marginBottom: "12px" } }, h("input", { type: "checkbox", checked: ss.fast, onchange: async (e) => { try { await api("/api/shorts/prefs", { body: { fast: e.target.checked } }); ss.fast = e.target.checked; renderComposer(); } catch (er) { fail(er); } } }), "Fast model path (skip the punch-up)") : null,
      go, notesEl, advancedCmd(cmdEl)));
    refreshPlan();
  }
  async function make() {
    go.disabled = true;
    try {
      const j = await api("/api/shorts/batch", { body: body() });
      toast(`Queued — ${j.title}`);
      pollQueue(true);
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (e) { fail(e); } finally { go.disabled = false; }
  }

  // ---- queue
  let qTimer = null, lastDone = "";
  async function pollQueue(force) {
    clearTimeout(qTimer);
    try {
      const { jobs } = await api("/api/jobs");
      const batches = jobs.filter((j) => (j.kind === "batch" || (j.kind === "auto" && j.mode === "short")) && (["running", "queued"].includes(j.status) || Date.now() / 1000 - (j.ended || j.created) < 1800)).slice(0, 4);
      put(queueEl, batches.length ? [h("h2", null, "Queue"), ...batches.map((j) => batchCard(j, pollQueue))] : null);
      const doneKey = jobs.filter((j) => j.kind === "batch" || j.mode === "short").map((j) => j.id + ":" + (j.items || []).filter((i) => i.status === "done").length + j.status).join(",");
      if (doneKey !== lastDone) { if (lastDone || force) drawResults(); lastDone = doneKey; }
      if (document.contains(queueEl)) qTimer = setTimeout(pollQueue, batches.some((j) => ["running", "queued"].includes(j.status)) ? 1500 : 6000);
    } catch (e) { if (document.contains(queueEl)) qTimer = setTimeout(pollQueue, 4000); }
  }
  async function drawResults() {
    try {
      const { results } = await api("/api/shorts/results?limit=24");
      put(resultsEl, h("h2", null, "Recent shorts", h("span", { class: "muted small sub" }, "hover to preview · click for sound")),
        results.length ? shortGrid(results, ss, drawResults) : h("div", { class: "empty" }, "No shorts yet — pick a style and make a few."));
    } catch (e) { /* */ }
  }
  onLeave(() => { clearTimeout(qTimer); clearTimeout(planTimer); });
  renderWall(); renderComposer(); pollQueue(true); drawResults();
  return page;
}

/* ------------------------------------------------------------------ batch card (queue + batch page) */
function batchCard(j, refresh, full) {
  const running = j.status === "running", queued = j.status === "queued";
  const badge = { running: "run", queued: "", done: "ok", failed: "bad", interrupted: "warn", cancelled: "" }[j.status];
  const items = j.items || [{ i: 0, status: j.status === "done" ? "done" : j.status, stage: j.stage, pct: j.pct, premise: j.title, project: j.project, eta: null }];
  const runIt = items.find((x) => x.status === "running");
  const eta = runIt && runIt.batch_eta != null ? fmtEta(runIt.batch_eta) + " left" : "";
  const done = items.filter((x) => x.status === "done").length;
  const nskip = items.filter((x) => x.status === "skipped").length;
  // engine batch summary ([[summary]]) and refused items ([[skipped]]) — a skipped short is not a failure
  const summ = j.summary ? h("p", { class: "small bsum" }, `Summary: ${j.summary.made} made` + (j.summary.skipped ? `, ${j.summary.skipped} skipped` : "") + (j.summary.failed ? `, ${j.summary.failed} failed` : "")) : null;
  const skipList = single && (j.skipped || []).length ? h("ul", { class: "bskip small" }, j.skipped.map((s) => h("li", null, h("b", null, "Skipped" + (s.topic ? ` — ${s.topic}` : "") + ": "), s.reason || "no reason given"))) : null;
  async function cancel() { if (await confirmDlg({ title: "Cancel this batch?", body: "The short being made stops; the rest don't start. Finished shorts are kept.", ok: "Cancel batch", danger: true })) { await api(`/api/jobs/${j.id}/cancel`, { body: {} }).catch(fail); refresh && refresh(); } }
  async function retry(i) { try { const r = await api(`/api/jobs/${j.id}/items/${i}/retry`, { body: {} }); toast("Retrying — " + r.title); refresh && refresh(); } catch (e) { fail(e); } }
  async function resume() { try { await api(`/api/jobs/${j.id}/resume`, { body: {} }); toast("Queued again — finished shorts are skipped"); refresh && refresh(); } catch (e) { fail(e); } }
  const retries = (j.meta && j.meta.retries) || {};
  const single = !j.items;  // a plain (non-batch) job: one line, no item list
  const stageTxt = running ? (STAGE_NAMES[j.stage] || cap(j.stage || "starting")) + ` · ${Math.round(j.pct || 0)}%` : "";
  return h("div", { class: "bcard" + (single ? " single" : "") },
    h("div", { class: "bhead" },
      h("a", { class: "bt", href: (j.kind === "batch" ? "#/batch/" : "#/job/") + j.id }, j.title),
      h("span", { class: "badge " + badge }, j.status), single ? (stageTxt ? h("span", { class: "mono small" }, stageTxt) : null) : h("span", { class: "mono small muted" }, `${done}/${items.length} done` + (nskip ? ` · ${nskip} skipped` : "")), eta ? h("span", { class: "mono small" }, eta) : null,
        single && j.status === "done" && j.project ? h("a", { class: "btn ghost", href: "#/p/" + encodeURIComponent(j.project) }, "Open") : null,
        single && j.status === "done" && j.project ? h("a", { class: "btn ghost", href: "#/release/p/" + encodeURIComponent(j.project) }, "Release…") : null,
      h("span", { class: "acts" },
        running || queued ? h("button", { class: "btn danger", type: "button", onclick: cancel }, "Cancel") : null,
        j.kind === "batch" && ["failed", "interrupted", "cancelled"].includes(j.status) ? h("button", { class: "btn", type: "button", onclick: resume }, "Resume rest") : null,
        full ? null : h("a", { class: "btn ghost", href: (j.kind === "batch" ? "#/batch/" : "#/job/") + j.id }, "Details"))),
    h("div", { class: "bar " + (j.status === "done" ? "ok" : j.status === "failed" ? "bad" : ""), style: { margin: "8px 0 10px" } }, h("i", { style: { width: (j.status === "done" ? 100 : j.pct || 0) + "%" } })),
    single ? null : h("ol", { class: "bitems" }, items.map((it) => h("li", { class: "st-" + it.status.replace(/\s/g, "-") },
      h("span", { class: "bi" }, String(it.i + 1).padStart(2, "0")),
      h("span", { class: "bp", title: it.premise || "" }, it.premise || (it.project ? it.project : h("span", { class: "muted" }, "premise picked by the director"))),
      h("span", { class: "bs" }, it.status === "running" ? (STAGE_NAMES[it.stage] || cap(it.stage || "starting")) : it.status),
      h("span", { class: "bb" }, it.status === "running" ? h("span", { class: "bar" }, h("i", { style: { width: (it.pct || 0) + "%" } })) : null),
      h("span", { class: "be mono" }, it.status === "running" ? (it.eta != null ? fmtEta(it.eta) : Math.round(it.pct || 0) + "%") : ""),
      h("span", { class: "ba" },
        it.status === "done" && it.project ? h("a", { class: "btn ghost", href: "#/p/" + encodeURIComponent(it.project) }, "Open") : null,
        it.status === "done" && it.project ? h("a", { class: "btn ghost", href: "#/release/p/" + encodeURIComponent(it.project) }, "Release") : null,
        retries[it.i] ? h("a", { class: "btn ghost", href: "#/job/" + retries[it.i] }, "Retry job") : null,
        j.kind === "batch" && ["failed", "interrupted", "cancelled", "not run"].includes(it.status) ? h("button", { class: "btn ghost", type: "button", onclick: () => retry(it.i) }, "Retry") : null),
      it.status === "skipped" && it.reason ? h("div", { class: "bskipr small muted" }, "Skipped: " + it.reason) : null,
      it.error && full ? h("pre", { class: "berr" }, it.error.slice(-600)) : null))), summ, skipList);
}

/* ------------------------------------------------------------------ results grid (9:16 tiles) */
let soundOn = null;
function shortGrid(results, ss, refresh) {
  return h("div", { class: "vgrid" }, results.map((p) => shortTile(p, ss, refresh)));
}
function shortTile(p, ss, refresh) {
  const st = ss && ss.styles.find((s) => s.id === p.style);
  const fb = { rating: p.rating || null, tags: [] };
  const vid = p.video ? h("video", { src: p.video, poster: p.thumb || null, muted: true, loop: true, playsinline: true, preload: "metadata" }) : null;
  if (vid) vid.muted = true;
  const snd = h("span", { class: "snd" }, "sound on");
  const frame = h("div", { class: "vframe", tabindex: vid ? "0" : null, role: vid ? "button" : null, "aria-label": vid ? "Play " + p.title + " with sound" : null },
    vid || (p.thumb ? h("img", { src: p.thumb, alt: "" }) : h("div", { class: "ph-t" }, p.status === "rendering" ? "Rendering…" : p.title)),
    p.duration ? h("span", { class: "dur" }, fmtT(p.duration)) : null, snd);
  if (vid) {
    frame.addEventListener("mouseenter", () => { if (soundOn !== vid) vid.play().catch(() => {}); });
    frame.addEventListener("mouseleave", () => { if (soundOn !== vid) { vid.pause(); } });
    const toggle = () => {
      if (soundOn === vid) { vid.muted = true; vid.pause(); soundOn = null; frame.classList.remove("live"); return; }
      if (soundOn) { soundOn.muted = true; soundOn.pause(); soundOn.closest(".vframe") && soundOn.closest(".vframe").classList.remove("live"); }
      soundOn = vid; vid.muted = false; vid.currentTime = 0; vid.play().catch(() => {}); frame.classList.add("live");
    };
    frame.addEventListener("click", toggle);
    frame.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); toggle(); } });
  }
  const panel = h("div", { class: "vfb", hidden: true });
  const stars = h("div", { class: "stars sm", role: "group", "aria-label": "Rating" }, [1, 2, 3, 4, 5].map((n) => h("button", { type: "button", "aria-pressed": String(fb.rating === n), "aria-label": `${n} of 5`,
    onclick: () => { fb.rating = fb.rating === n ? null : n; $$("button", stars).forEach((b, i) => b.setAttribute("aria-pressed", String(i + 1 === fb.rating))); panel.hidden = false; } }, n)));
  const txt = h("input", { type: "text", maxlength: 500, placeholder: "Anything else? (optional)", "aria-label": "Feedback note" });
  async function send(apply) {
    if (!fb.rating && !fb.tags.length && !txt.value.trim()) return toast("Rate it or pick a tag first", true);
    try {
      const r = await api(`/api/projects/${encodeURIComponent(p.slug)}/feedback`, { body: { rating: fb.rating, tags: fb.tags, text: txt.value, apply_now: apply } });
      toast(apply ? "Remaking with your feedback" : "Feedback saved");
      panel.hidden = true;
      if (apply && (r.job || r.revise_job)) location.hash = "#/job/" + (r.job || r.revise_job).id;
    } catch (e) { fail(e); }
  }
  put(panel, h("div", { class: "tiny muted", style: { marginBottom: "4px" } }, "Quick tags"), chips((ss && ss.fb_tags) || SHORT_FB_TAGS, [], (v) => (fb.tags = v)), txt,
    h("div", { class: "row", style: { marginTop: "6px", gap: "6px" } },
      h("button", { class: "btn", type: "button", onclick: () => send(false) }, "Save"),
      has("revise") || has("feedback") ? h("button", { class: "btn primary", type: "button", onclick: () => send(true) }, "Remake with this feedback") : null));
  async function more() {
    if (!st) return toast("This short's style isn't known, so the factory can't repeat it", true);
    try {
      const j = await api("/api/shorts/batch", { body: { style: st.id, count: 3, surprise: true, premises: [], series: p.series || null, look: p.look && ss.looks.includes(p.look) ? p.look : null, director: "local", voice: null, cast: [], seconds: null, fast: !!ss.fast } });
      toast("Queued — " + j.title);
      if (!location.hash.startsWith("#/shorts") && location.hash !== "" && location.hash !== "#/") location.hash = "#/batch/" + j.id;
    } catch (e) { fail(e); }
  }
  const copy = async () => {
    const c = p.caption;
    try { await navigator.clipboard.writeText([c.text, (c.hashtags || []).join(" ")].filter(Boolean).join("\n\n")); toast("Caption copied"); } catch (e) { fail(e); }
  };
  return h("div", { class: "vt" }, frame,
    h("a", { class: "vtt", href: "#/p/" + encodeURIComponent(p.slug), title: p.premise || p.title }, p.title),
    h("div", { class: "vtm" }, [st ? st.name : p.style, p.series ? "series " + p.series : null].filter(Boolean).join(" · ") || "short"),
    h("div", { class: "vta" }, stars,
      h("button", { class: "btn ghost sm", type: "button", "aria-expanded": "false", onclick: (e) => { panel.hidden = !panel.hidden; e.currentTarget.setAttribute("aria-expanded", String(!panel.hidden)); } }, "Tags…")),
    h("div", { class: "vta" },
      h("button", { class: "btn ghost sm", type: "button", disabled: !st, title: st ? "Same style and series, new premises" : "Unknown style", onclick: more }, "3 more like this"),
      h("button", { class: "btn ghost sm", type: "button", title: "Show in Finder", onclick: () => api(`/api/projects/${encodeURIComponent(p.slug)}/reveal`, { body: {} }).catch(fail) }, "Finder"),
      p.caption ? h("button", { class: "btn ghost sm", type: "button", title: "Copy the director's caption and hashtags", onclick: copy }, "Copy caption") : null),
    panel);
}

/* ================================================================== BATCH */
async function pageBatch(id) {
  const ss = await shortsState().catch(() => null);
  let j = await api("/api/jobs/" + id);
  const page = h("div", { class: "page", "data-title": j.title });
  const head = h("div"), cardEl = h("div"), resEl = h("div"), log = h("pre", { class: "log", tabindex: "0", "aria-label": "Log" });
  page.append(head, cardEl, resEl, h("details", { class: "qa", style: { marginTop: "22px" } }, h("summary", null, "Engine log"), log));
  let offset = 0, timer, lastDone = -1;
  function render() {
    put(head, pageHead(`Shorts · batch${j.meta && j.meta.style ? " · " + j.meta.style : ""}${j.meta && j.meta.series ? " · series " + j.meta.series : ""}`, j.title, null,
      h("a", { class: "btn", href: "#/shorts" }, "← Factory")));
    put(cardEl, batchCard(j, tick, true));
    const nd = (j.items || []).filter((x) => x.status === "done").length;
    if (nd !== lastDone) { lastDone = nd; drawRes(); }
  }
  async function drawRes() {
    try {
      const { results } = await api("/api/shorts/results?batch=" + encodeURIComponent(id));
      put(resEl, results.length ? [h("h2", { style: { marginTop: "26px" } }, "Made in this batch"), shortGrid(results, ss, drawRes)] : null);
    } catch (e) { /* */ }
  }
  async function tick() {
    clearTimeout(timer);
    try {
      const d = await api(`/api/jobs/${id}?since=${offset}`);
      if (d.log) { log.append(d.log); if (log.textContent.length > 300000) log.textContent = log.textContent.slice(-200000); }
      offset = d.log_offset; delete d.log; j = d; render();
    } catch (e) { /* */ }
    if (!gone) timer = setTimeout(tick, ["running", "queued"].includes(j.status) ? 1500 : 6000);
  }
  let gone = false;
  onLeave(() => { gone = true; clearTimeout(timer); });
  log.append(j.log || ""); offset = j.log_offset; delete j.log;
  render();
  timer = setTimeout(tick, 1500);
  return page;
}

/* ================================================================== 02 SERIES */
async function pageSeries() {
  const [ss, d] = await Promise.all([shortsState(true), api("/api/series")]);
  const page = h("div", { class: "page", "data-title": "Series" });
  page.append(pageHead("04 — Series", "Series", "Recurring casts and worlds. Each series bible keeps the cast, set, look and running gags so every episode feels like the same show.",
    h("a", { class: "btn", href: "#/shorts" }, "← Factory")));
  if (!d.supported) page.append(h("div", { class: "note", style: { marginBottom: "18px" } }, h("b", null, "Series aren't in this engine version yet. "),
    "Once they are, the factory can start and continue series from here."));
  if (!d.series.length) { page.append(h("div", { class: "empty" }, "No series yet. Pick a series name in the factory when making shorts — the director writes the bible on the first episode.")); return page; }
  const list = (label, xs) => xs.length ? h("div", { class: "sbl" }, h("h3", null, label), h("ul", null, xs.map((x) => h("li", null, x)))) : null;
  async function nextEp(s) {
    const st = ss.styles.find((x) => x.id === s.style);
    if (d.supported && ss.caps.premise_auto && st) {
      try { const j = await api("/api/shorts/batch", { body: { style: st.id, series: s.name, count: 1, surprise: true, premises: [], look: s.look && ss.looks.includes(s.look) ? s.look : null, director: "local", cast: [], fast: !!ss.fast } });
        toast("Next episode queued"); location.hash = "#/batch/" + j.id; } catch (e) { fail(e); }
      return;
    }
    const F = loadFactory();
    Object.assign(F, { style: st ? st.id : F.style, series: d.supported ? s.name : "", count: 1 });
    saveFactory(F);
    location.hash = "#/shorts";
  }
  page.append(h("div", { class: "series-list" }, d.series.map((s) => h("section", { class: "panel series" },
    h("div", { class: "row", style: { alignItems: "baseline" } }, h("h2", { style: { margin: 0 } }, s.title), h("span", { class: "mono small muted" }, s.name),
      s.style ? h("span", { class: "badge" }, s.style) : null, s.look ? h("span", { class: "badge" }, "look " + s.look) : null,
      h("span", { style: { marginLeft: "auto" } }, h("button", { class: "btn accent", type: "button", onclick: () => nextEp(s) }, "Next episode"))),
    s.logline ? h("p", { class: "lede", style: { margin: "6px 0 12px" } }, s.logline) : null,
    h("div", { class: "sgrid" }, list("Cast", s.cast), list("Set", s.set), list("Running gags", s.gags), list("Rules", s.rules)),
    h("h3", { style: { marginTop: "14px" } }, `Episodes — ${s.episodes.length}`),
    s.episodes.length ? h("div", { class: "epstrip" }, s.episodes.map((e, i) => h("a", { class: "ep", href: "#/p/" + encodeURIComponent(e.slug), title: e.title },
      h("div", { class: "ept" }, e.thumb ? h("img", { src: e.thumb, alt: "", loading: "lazy" }) : h("span", { class: "ph-t" }, "—"), h("span", { class: "dur" }, "E" + (i + 1))),
      h("span", { class: "epn" }, e.title)))) : h("p", { class: "small muted" }, "No episodes yet.")))));
  return page;
}

/* ------------------------------------------------------------------ System → speed panel */
async function speedPanel() {
  const el = h("section", { class: "panel" }, h("h2", null, "Speed — last 10 shorts"), h("p", { class: "small muted" }, "Loading…"));
  try {
    const d = await api("/api/shorts/speed");
    const order = ((S.shorts && S.shorts.caps.stages) || []).filter((s) => d.recent.some((r) => r.timings[s] > 0.5));
    const extra = [...new Set(d.recent.flatMap((r) => Object.keys(r.timings)))].filter((k) => k !== "total" && !order.includes(k) && d.recent.some((r) => r.timings[k] > 0.5));
    const cols = [...order, ...extra];
    const pw = d.power || {};
    put(el, h("div", { class: "row", style: { marginBottom: "10px" } }, h("h2", { style: { margin: 0 } }, "Speed — last 10 shorts"),
        h("span", { class: "badge " + (pw.low_power ? "warn" : pw.low_power === false ? "ok" : "") }, pw.low_power == null ? "power mode unknown" : pw.low_power ? "Low Power Mode on — renders run slower" : "Low Power Mode off"),
        pw.on_battery != null ? h("span", { class: "badge" + (pw.on_battery ? " warn" : "") }, pw.on_battery ? "on battery" : "on power adapter") : null,
        d.fast_flag ? h("label", { class: "toggle small", style: { marginLeft: "auto" } }, h("input", { type: "checkbox", checked: d.fast, onchange: async (e) => {
          try { await api("/api/shorts/prefs", { body: { fast: e.target.checked } }); if (S.shorts) S.shorts.fast = e.target.checked; toast(e.target.checked ? "Fast model path on for shorts" : "Fast model path off"); } catch (er) { fail(er); } } }), "Fast model path") :
          h("span", { class: "small muted", style: { marginLeft: "auto" } }, "No fast-model switch in this engine version")),
      d.recent.length ? h("div", { style: { overflowX: "auto" } }, h("table", { class: "t speed" }, h("thead", null, h("tr", null, h("th", null, "Short"), h("th", null, "Model"), cols.map((c) => h("th", { class: "num" }, STAGE_NAMES[c] || c.replace(/^story_story_/, "story ").replace(/_/g, " "))), h("th", { class: "num" }, "Total"))),
        h("tbody", null, d.recent.map((r) => h("tr", null, h("td", null, h("a", { href: "#/p/" + encodeURIComponent(r.slug) }, r.title || r.slug), h("div", { class: "tiny muted" }, ago(r.mtime))),
          h("td", { class: "tiny mono" }, r.backend.replace(/^(\w+) \(strong=([^,]+), fast=([^)]+)\)$/, (m, a, b, c) => b === c ? `${a} · ${b}` : `${a} · ${b} / ${c}`)),
          cols.map((c) => h("td", { class: "num" }, r.timings[c] > 0.5 ? fmtDur(r.timings[c]) : "·")), h("td", { class: "num" }, h("b", null, fmtDur(r.timings.total)))))),
        h("tfoot", null, h("tr", null, h("td", null, "Median"), h("td"), cols.map((c) => h("td", { class: "num" }, d.medians[c] > 0.5 ? fmtDur(d.medians[c]) : "·")), h("td", { class: "num" }, fmtDur(d.medians.total))))))
        : h("p", { class: "small muted" }, "No timed shorts yet — times appear after the first short the director makes."),
      h("p", { class: "tiny muted", style: { marginBottom: 0 } }, "From director/timings.json in each project. “·” = cached or skipped. Batch ETAs use these medians."));
  } catch (e) { put(el, h("h2", null, "Speed"), h("p", { class: "small muted" }, e.message)); }
  return el;
}
