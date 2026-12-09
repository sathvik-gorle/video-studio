/* Studio front end — plain JS, no build step, no network beyond this server. */
"use strict";

const TOKEN = document.querySelector('meta[name="studio-token"]').content;
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];

/* ------------------------------------------------------------------ tiny DOM builder */
function h(tag, attrs, ...kids) {
  const el = document.createElement(tag);
  if (attrs) for (const [k, v] of Object.entries(attrs)) {
    if (v === null || v === undefined || v === false) continue;
    if (k === "class") el.className = v;
    else if (k === "style" && typeof v === "object") Object.assign(el.style, v);
    else if (k.startsWith("on") && typeof v === "function") el.addEventListener(k.slice(2), v);
    else if (k in el && typeof v !== "string" && k !== "list") el[k] = v;
    else el.setAttribute(k, v === true ? "" : v);
  }
  const add = (c) => {
    if (c === null || c === undefined || c === false) return;
    if (Array.isArray(c)) return c.forEach(add);
    el.append(c instanceof Node ? c : document.createTextNode(String(c)));
  };
  kids.forEach(add);
  return el;
}
/** replaceChildren that skips null/false and flattens arrays (like h()). */
function put(el, ...kids) { el.replaceChildren(); const add = (c) => { if (c === null || c === undefined || c === false) return; if (Array.isArray(c)) return c.forEach(add); el.append(c instanceof Node ? c : document.createTextNode(String(c))); }; kids.forEach(add); return el; }
const svgPlay = () => { const s = document.createElementNS("http://www.w3.org/2000/svg", "svg"); s.setAttribute("viewBox", "0 0 12 12"); s.innerHTML = '<path d="M2 1l9 5-9 5z"/>'; return s; };
const svgStop = () => { const s = document.createElementNS("http://www.w3.org/2000/svg", "svg"); s.setAttribute("viewBox", "0 0 12 12"); s.innerHTML = '<rect x="2" y="2" width="8" height="8"/>'; return s; };

/* ------------------------------------------------------------------ api */
async function api(path, opts = {}) {
  const init = { method: opts.method || (opts.body !== undefined ? "POST" : "GET"), headers: {} };
  if (init.method !== "GET") init.headers["X-Studio-Token"] = TOKEN;
  if (opts.body !== undefined) { init.headers["Content-Type"] = "application/json"; init.body = JSON.stringify(opts.body); }
  const r = await fetch(path, init);
  let data = null;
  try { data = await r.json(); } catch (e) { /* empty */ }
  if (!r.ok) { const err = new Error((data && data.error) || `${r.status} ${r.statusText}`); err.status = r.status; throw err; }
  return data;
}
function toast(msg, bad = false) {
  const t = h("div", { class: "toast" + (bad ? " bad" : "") }, msg);
  $("#toasts").append(t);
  setTimeout(() => t.remove(), bad ? 7000 : 3500);
}
const fail = (e) => toast(e.message || String(e), true);
/** The exact engine command, for people who want it: collapsed and closed by default. */
function advancedCmd(el) { return h("details", { class: "advcmd" }, h("summary", { class: "tiny muted" }, "Advanced: show command"), el); }
const SETUP_JOBS = ["models", "ps2assets", "ailook", "musiclib"];
async function copyPath(path, what) {
  try { await navigator.clipboard.writeText(path); toast((what || "Path") + " copied"); } catch (e) { toast("Couldn't copy — click the window first, then Copy path again", true); }
}

/* ------------------------------------------------------------------ formatting */
const fmtT = (s) => { s = Math.max(0, Math.floor(s || 0)); const hh = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60), ss = s % 60; return hh ? `${hh}:${String(m).padStart(2, "0")}:${String(ss).padStart(2, "0")}` : `${m}:${String(ss).padStart(2, "0")}`; };
const fmtDur = (s) => s == null ? "—" : (s >= 3600 ? `${Math.floor(s / 3600)} h ${Math.round(s % 3600 / 60)} min` : s >= 90 ? `${Math.round(s / 60)} min` : `${Math.round(s)} s`);
const fmtBytes = (n) => { if (n == null) return ""; const u = ["B", "KB", "MB", "GB", "TB"]; let i = 0; while (n >= 1024 && i < 4) { n /= 1024; i++; } return (i < 2 ? Math.round(n) : n.toFixed(1)) + " " + u[i]; };
const ago = (t) => { if (!t) return ""; const d = Date.now() / 1000 - t; if (d < 60) return "just now"; if (d < 3600) return Math.round(d / 60) + " min ago"; if (d < 86400) return Math.round(d / 3600) + " h ago"; return new Date(t * 1000).toLocaleDateString(undefined, { month: "short", day: "numeric" }); };
const cap = (s) => s ? s[0].toUpperCase() + s.slice(1) : s;

/* ------------------------------------------------------------------ global state */
const S = { state: null, catalog: null, prefs: null, voices: null, jobs: [] };
const MODES = [
  { id: "lecture", label: "Class review", desc: "A pile of notes, slides and PDFs into a review session.", len: "Auto · up to 90 min" },
  { id: "paper", label: "Paper explainer", desc: "A research paper into an animated, intuitive walkthrough.", len: "10–20 min" },
  { id: "slides", label: "Slides → video", desc: "A deck narrated slide by slide, with motion.", len: "Auto · fits the deck" },
  { id: "explainer", label: "Explainer", desc: "Any topic, researched and explained clearly.", len: "5–15 min" },
  { id: "short", label: "Short", desc: "Vertical: ink stories, duo explainers, animated math, low-poly comedy, cutscene monologues.", len: "10–120 s" },
];
const MODE_LABEL = Object.fromEntries(MODES.map((m) => [m.id, m.label]));
const MOODS = ["calm", "focus", "upbeat", "tense", "epic", "wonder", "none"];
const BIAS = [["diagram", "diagrams"], ["flow", "flows"], ["chart", "charts"], ["page", "source pages"], ["figure", "figures"], ["equation", "equations"], ["derivation", "derivations"],
  ["code", "code"], ["trace", "code traces"], ["table", "tables"], ["compare", "comparisons"], ["timeline", "timelines"], ["example", "worked examples"], ["quiz", "quizzes"], ["scene3d", "3D scenes"]];
const PACES = [["calm", "Calm"], ["steady", "Steady"], ["lively", "Lively"], ["fast", "Fast"]];
const DENSITIES = [["low", "Low"], ["medium", "Medium"], ["high", "High"]];
const LEGACY = { relaxed: "calm", normal: "steady", brisk: "lively", light: "low", balanced: "medium", dense: "high" };
const legacy = (v, d) => LEGACY[v] || v || d;
const captionOptions = () => (S.catalog.caption_styles || []).filter((c) => c !== "none").map((c) => [c, cap(c)]);
const STAGE_NAMES = { ingest: "Read sources", pack: "Read sources", brief: "Brief", digest: "Digest", plan: "Plan", outline: "Outline", script: "Script", verify: "Fact-check", visuals: "Visuals", spec: "Spec",
  tts: "Voice", balance: "Balance", build: "Build", preview: "Preview", make: "Render & mix", render: "Render", music: "Music", mix: "Mix", qa: "QA", lessons: "Lessons", revise: "Revise", done: "Done" };
const LESSON_FB_TAGS = ["too fast", "too slow", "too dense", "more examples", "more worked problems", "more quizzes", "wrong content"];
const FB_TAGS = ["too fast", "too slow", "too dense", "too shallow", "more examples", "visuals too plain", "too much text", "voice", "music too loud", "wrong content", "missing content", "too long", "too short", "great"];

async function loadBasics(force) {
  const jobs = [];
  if (!S.state || force) jobs.push(api("/api/state").then((d) => (S.state = d)));
  if (!S.catalog || force) jobs.push(api("/api/catalog").then((d) => (S.catalog = d)));
  if (!S.prefs || force) jobs.push(api("/api/prefs").then((d) => (S.prefs = d)));
  await Promise.all(jobs);
}
const has = (cmd) => S.state && S.state.commands.includes(cmd);

/* ------------------------------------------------------------------ theme (light/dark) */
const THEME_KEY = "studio.theme";
function applyTheme() {
  const t = localStorage.getItem(THEME_KEY) || "system";
  if (t === "system") document.documentElement.removeAttribute("data-theme"); else document.documentElement.dataset.theme = t;
  $("#theme-name").textContent = t;
}
function cycleTheme() {
  const order = ["system", "light", "dark"];
  const cur = localStorage.getItem(THEME_KEY) || "system";
  localStorage.setItem(THEME_KEY, order[(order.indexOf(cur) + 1) % 3]);
  applyTheme();
}

/* ------------------------------------------------------------------ dialogs */
function confirmDlg({ title, body, ok = "Confirm", danger = false, typeToConfirm = null }) {
  return new Promise((resolve) => {
    const d = $("#dlg");
    d.replaceChildren();
    const inp = typeToConfirm ? h("input", { type: "text", "aria-label": "Type to confirm", placeholder: typeToConfirm, autocomplete: "off" }) : null;
    const okb = h("button", { class: "btn " + (danger ? "accent" : "primary"), type: "button", disabled: !!typeToConfirm }, ok);
    if (inp) inp.addEventListener("input", () => (okb.disabled = inp.value.trim() !== typeToConfirm));
    const done = (v) => { d.close(); resolve(v); };
    okb.onclick = () => done(true);
    put(d, h("h2", null, title), h("div", { class: "small" }, body),
      inp ? h("div", { style: { marginTop: "12px" } }, h("label", { class: "f" }, "Type ", h("code", null, typeToConfirm), " to confirm"), inp) : null,
      h("div", { class: "acts" }, h("button", { class: "btn", type: "button", onclick: () => done(false) }, "Cancel"), okb));
    d.onclose = () => resolve(false);
    d.showModal();
    (inp || okb).focus();
  });
}
function showHelp() {
  const d = $("#dlg");
  const keys = [["H N F E R", "Make: Home, Long-form, Shorts, Series, Release"], ["L K", "Library, Learned"], ["D V U P S", "Setup: Designs, Voices, Music, Presets, System"], ["/", "Search the library"], ["⌘ Enter", "Make the video (Long-form)"],
    ["J / K", "Move through the library"], ["Enter", "Open the focused item"], ["M", "Add a feedback note at the current time (player)"], ["← / →", "Seek 5 s (player)"],
    ["Space", "Play / pause (player)"], ["T", "Switch light / dark"], ["?", "This help"], ["Esc", "Close dialogs, leave a field"]];
  put(d, h("h2", null, "Keyboard"), h("dl", { class: "keys" }, keys.map(([k, v]) => [h("dt", null, h("kbd", null, k)), h("dd", null, v)])),
    h("div", { class: "acts" }, h("button", { class: "btn primary", type: "button", onclick: () => d.close() }, "Close")));
  d.showModal();
}

/* ------------------------------------------------------------------ router */
let cleanups = [];
function onLeave(fn) { cleanups.push(fn); }
const ROUTES = { home: pageHome, shorts: pageShorts, series: pageSeries, release: pageRelease, batch: pageBatch, new: pageNew, job: pageJob, library: pageLibrary, p: pageProject, designs: pageDesigns, voices: pageVoices, music: pageMusic, presets: pagePresets, learned: pageLearned, system: pageSystem };
async function route() {
  cleanups.forEach((f) => { try { f(); } catch (e) { /* */ } });
  cleanups = [];
  const parts = (location.hash.replace(/^#\/?/, "") || "home").split("/").map(decodeURIComponent);
  const name = ROUTES[parts[0]] ? parts[0] : "home";
  $$("#nav a").forEach((a) => a.toggleAttribute("aria-current", a.dataset.route === name || (name === "p" && a.dataset.route === "library") || (name === "job" && a.dataset.route === "library") || (name === "batch" && a.dataset.route === "shorts")));
  $$("#nav a").forEach((a) => { if (a.hasAttribute("aria-current")) a.setAttribute("aria-current", "page"); });
  const main = $("#main");
  try {
    await loadBasics();
    const el = await ROUTES[name](...parts.slice(1));
    put(main, el);
    document.title = (el.dataset.title ? el.dataset.title + " — " : "") + "Studio";
  } catch (e) {
    put(main, h("div", { class: "page" }, h("div", { class: "note" }, "Couldn't load this page: " + e.message)));
  }
  main.focus({ preventScroll: true });
  window.scrollTo(0, 0);
}
function pageHead(kick, title, lede, ...acts) {
  return h("header", { class: "ph" }, h("div", null, h("div", { class: "kick" }, kick), h("h1", null, title), lede ? h("p", { class: "lede" }, lede) : null),
    acts.length ? h("div", { class: "acts" }, acts) : null);
}
function seg(options, value, onchange, label) {
  const wrap = h("div", { class: "seg", role: "group", "aria-label": label || "" });
  const set = (v) => $$("button", wrap).forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.v === String(v))));
  for (const o of options) {
    const [v, l] = Array.isArray(o) ? o : [o, cap(o)];
    wrap.append(h("button", { type: "button", "data-v": String(v), onclick: () => { set(v); onchange(v); } }, l));
  }
  set(value);
  wrap.setValue = set;
  return wrap;
}
function chips(options, selected, onchange) {
  const sel = new Set(selected || []);
  return h("div", { class: "chips" }, options.map((x) => { const [o, l] = Array.isArray(x) ? x : [x, x]; return h("button", {
    class: "chip", type: "button", "aria-pressed": String(sel.has(o)),
    onclick: (e) => { sel.has(o) ? sel.delete(o) : sel.add(o); e.currentTarget.setAttribute("aria-pressed", String(sel.has(o))); onchange([...sel]); },
  }, l); }));
}
function selectEl(options, value, onchange, attrs = {}) {
  const s = h("select", attrs, options.map((o) => { const [v, l] = Array.isArray(o) ? o : [o, o]; return h("option", { value: v, selected: String(v) === String(value) }, l); }));
  s.addEventListener("change", () => onchange(s.value));
  return s;
}

/* ------------------------------------------------------------------ voice playback (shared) */
let curAudio = null, curBtn = null;
function playVoice(btn, voice, speed, text) {
  if (curAudio) { curAudio.pause(); curBtn && (curBtn.classList.remove("playing", "loading"), put(curBtn, svgPlay())); if (curBtn === btn) { curAudio = curBtn = null; return; } }
  const q = new URLSearchParams({ voice, speed: String(speed || 1) });
  if (text) q.set("text", text);
  const a = new Audio("/api/voices/sample?" + q);
  curAudio = a; curBtn = btn;
  btn.classList.add("loading");
  a.addEventListener("playing", () => { btn.classList.remove("loading"); btn.classList.add("playing"); put(btn, svgStop()); });
  const end = () => { btn.classList.remove("playing", "loading"); put(btn, svgPlay()); if (curAudio === a) curAudio = curBtn = null; };
  a.addEventListener("ended", end);
  a.addEventListener("error", () => { end(); toast("Couldn't synthesize that voice sample", true); });
  a.play().catch(() => {});
}
function playBtn(getArgs, label) {
  const b = h("button", { class: "play", type: "button", "aria-label": label || "Play sample" }, svgPlay());
  b.onclick = () => { const [v, s, t] = getArgs(); playVoice(b, v, s, t); };
  return b;
}
function voiceOptions() {
  const list = (S.voices && S.voices.kokoro) || (S.catalog.voices || []).map((v) => ({ id: v.id, english: true }));
  const eng = list.filter((v) => v.english !== false), other = list.filter((v) => v.english === false);
  const label = (v) => `${v.id}${v.character ? " — " + v.character : ""}`;
  // named voice presets (engine/voice/presets.py describe(), listed by the server: never hard-coded here)
  const pres = ((S.voices && S.voices.presets) || []).map((p) => [p.id, `${p.id} — preset${p.about ? ": " + p.about : ""}`]);
  return [...pres, ...eng.map((v) => [v.id, label(v)]), ...other.map((v) => [v.id, `${v.id} (${v.lang})`])];
}
async function ensureVoices() { if (!S.voices) S.voices = await api("/api/voices"); }

/* ------------------------------------------------------------------ music previews (shared: Music page, shorts form, project) */
async function ensureMusic(force) { if (!S.music || force) S.music = await api("/api/music"); return S.music; }
function playMusic(btn, id) {
  if (curAudio) { curAudio.pause(); curBtn && (curBtn.classList.remove("playing", "loading"), put(curBtn, svgPlay())); if (curBtn === btn) { curAudio = curBtn = null; return; } }
  if (!id) return;
  const a = new Audio("/api/music/preview/" + encodeURIComponent(id));
  curAudio = a; curBtn = btn;
  btn.classList.add("loading");
  a.addEventListener("playing", () => { btn.classList.remove("loading"); btn.classList.add("playing"); put(btn, svgStop()); });
  const end = () => { btn.classList.remove("playing", "loading"); put(btn, svgPlay()); if (curAudio === a) curAudio = curBtn = null; };
  a.addEventListener("ended", end);
  a.addEventListener("error", () => { end(); toast("Couldn't load that music preview", true); });
  a.play().catch(() => {});
}
function musicPlayBtn(getId, label) {
  const b = h("button", { class: "play", type: "button", "aria-label": label || "Play preview" }, svgPlay());
  b.onclick = () => { const id = getId(); if (!id || id === "auto" || id === "none") return toast("Pick a track to hear it"); playMusic(b, id); };
  return b;
}
const fmtLen = (s) => s ? fmtT(s) : "—";
/** [[value, label]] for a music select: default (prefs or auto), auto, none, then every accepted track by mood. */
function musicOptions(M, styleKey, withDefault = true) {
  const name = (id) => { for (const m of M.moods) { const t = m.tracks.find((x) => x.id === id); if (t) return `${t.title} (${t.kind})`; } return id; };
  const def = (M.defaults || {})[styleKey] || "auto";
  const opts = withDefault ? [["", `Default — ${def === "auto" ? "auto pick" : def === "none" ? "no music" : name(def)}`]] : [];
  opts.push(["auto", "Auto pick (deterministic per video)"], ["none", "No music"]);
  for (const m of M.moods) for (const t of m.tracks.filter((x) => x.accepted && x.present)) opts.push([t.id, `${m.id} · ${t.title} · ${t.kind} · ${fmtLen(t.duration)}`]);
  return opts;
}

/* ------------------------------------------------------------------ rail: running jobs */
async function pollJobs() {
  try {
    const d = await api("/api/jobs");
    S.jobs = d.jobs;
    const live = d.jobs.filter((j) => ["running", "queued"].includes(j.status) || (["failed", "interrupted"].includes(j.status) && Date.now() / 1000 - (j.ended || 0) < 3600));
    put($("#rail-jobs"), ...live.slice(0, 4).map((j) => h("a", { class: "rail-job", href: "#/job/" + j.id },
      h("div", { class: "t" }, j.title),
      h("div", { class: "s" }, h("span", null, j.status === "running" ? (STAGE_NAMES[j.stage] || j.stage) : j.status), h("span", null, j.status === "running" ? Math.round(j.pct) + "%" : "")),
      j.status === "running" ? h("div", { class: "bar", style: { marginTop: "6px" } }, h("i", { style: { width: j.pct + "%" } })) : null)));
  } catch (e) { /* server may be restarting */ }
}

/* ================================================================== 01 NEW VIDEO */
const DRAFT_KEY = "studio.draft";
function newDraft() {
  return { draft: "d" + Math.random().toString(36).slice(2, 12), mode: "lecture", prompt: "", sources: [], director: (S.prefs && S.prefs.defaults && S.prefs.defaults.director) || "local", project: null, analysis: null, ...presetFields("lecture") };
}
function presetFields(mode) {
  const p = (S.prefs && S.prefs.presets && S.prefs.presets[mode]) || {};
  return {
    theme: themeName(p.theme) || (mode === "short" ? "poster" : "lecture"), accent: p.accent || "", bg: p.bg || "", font: p.font || "", voice: p.voice || "am_michael", speed: p.speed || 1.0,
    music: p.music || "focus", pacing: legacy(p.pacing, "steady"), density: legacy(p.density, "medium"), depth: p.depth || "standard",
    minutes: p.minutes ?? "auto", seconds: p.seconds || 45, visual_bias: (p.visual_bias || []).filter((v) => BIAS.some((b) => b[0] === v)), captions: p.captions !== false,
    caption_style: p.caption_style || "", extra_instructions: p.extra_instructions || "", structure: p.structure || "", style: p.style || "", cast: p.cast || [],
  };
}
function themeName(t) {  // old gradient theme names are aliases in catalog.json
  if (!t || !S.catalog) return t;
  if (S.catalog.themes.some((x) => x.name === t)) return t;
  return (S.catalog.theme_aliases || {})[t] || "";
}
function loadDraft() { try { const d = JSON.parse(sessionStorage.getItem(DRAFT_KEY)); if (d && d.draft) return d; } catch (e) { /* */ } return newDraft(); }
function saveDraft(F) { sessionStorage.setItem(DRAFT_KEY, JSON.stringify(F)); }

function srcKind(s) {
  if (/^https?:\/\/(www\.)?arxiv\.org\//i.test(s) || /^(arxiv:)?\d{4}\.\d{4,5}(v\d+)?$/i.test(s)) return "arxiv";
  if (/^https?:\/\//i.test(s)) return "url";
  return "file";
}

async function ensureStyles() { if (!S.styles) S.styles = await api("/api/styles"); }
async function pageNew() {
  await Promise.all([ensureVoices().catch(() => {}), ensureStyles().catch(() => { S.styles = { short: [], longform: {} }; })]);
  const F = loadDraft();
  if (F.mode === "short") Object.assign(F, presetFields("lecture"), { mode: "lecture", analysis: null });
  if (!F.director && S.prefs && S.prefs.defaults && S.prefs.defaults.director) F.director = S.prefs.defaults.director;
  if (F.director === "api" && !((S.state && S.state.directors && S.state.directors.api) || {}).ok) F.director = "local";  // no key / budget used up
  const page = h("div", { class: "page", "data-title": "Long-form" });
  const auto = has("auto");
  page.append(pageHead("02 — Long-form", "Long-form video", "Class reviews, paper explainers, slide walkthroughs and explainers. Hand over the material; the length comes from what is in it."));
  if (!auto) page.append(h("div", { class: "note", style: { marginBottom: "22px" } },
    h("b", null, "Making videos isn't set up on this Mac yet. "), h("a", { href: "#/system" }, "Open System"), " and click Run check to see why. You can still set everything up here and save it as a preset; ",
    h("a", { href: "#/library" }, "existing projects"), " can already be re-rendered from the Library."));

  const left = h("div"), right = h("aside", { class: "summary" });
  page.append(h("div", { class: "compose" }, left, right));
  const rerender = () => { saveDraft(F); renderLeft(); renderSummary(); };

  // ---- type
  function typesRow() {
    return h("div", { class: "types", role: "group", "aria-label": "Video type" }, MODES.filter((m) => m.id !== "short").map((m) => h("button", {
      class: "type", type: "button", "aria-pressed": String(F.mode === m.id),
      onclick: () => { if (F.mode === m.id) return; Object.assign(F, presetFields(m.id), { mode: m.id, analysis: null }); rerender(); },
    }, h("span", { class: "tn" }, m.label), h("span", { class: "td" }, m.desc), h("span", { class: "tl" }, m.len))),
      h("a", { class: "type to-shorts", href: "#/shorts" }, h("span", { class: "tn" }, "Shorts →"), h("span", { class: "td" }, "Vertical shorts have their own factory: styles, batches, series."), h("span", { class: "tl" }, "15–60 s")));
  }

  // ---- sources
  const uploads = {}; // name -> {pct, error}
  function addSource(value, kind, label) {
    value = value.trim();
    if (!value || F.sources.some((s) => s.value === value)) return;
    F.sources.push({ value, kind: kind || srcKind(value), label: label || value });
    F.analysis = null;
    autoAnalyze();
  }
  async function uploadFiles(entries) {
    // entries: [{file, path}]; folders keep their relative structure; a folder is added once as a source
    const roots = new Set();
    let n = 0;
    for (const { file, path } of entries) {
      uploads[path] = { pct: 0 };
      renderSources();
      try {
        const res = await xhrUpload(file, path, (p) => { uploads[path].pct = p; updateUploadRow(path); });
        delete uploads[path];
        const isFolder = path.includes("/");
        if (isFolder) { if (!roots.has(res.root)) { roots.add(res.root); addSource(res.root, "folder", path.split("/")[0] + "/ (uploaded)"); } }
        else addSource(res.path, "upload", res.name);
        n++;
      } catch (e) { uploads[path] = { error: e.message }; }
      rerender();
    }
    if (n) toast(`Added ${n} file${n > 1 ? "s" : ""}`);
  }
  function xhrUpload(file, path, onp) {
    return new Promise((resolve, reject) => {
      const x = new XMLHttpRequest();
      x.open("POST", `/api/uploads?draft=${encodeURIComponent(F.draft)}&path=${encodeURIComponent(path)}`);
      x.setRequestHeader("X-Studio-Token", TOKEN);
      x.setRequestHeader("Content-Type", "application/octet-stream");
      x.upload.onprogress = (e) => e.lengthComputable && onp(Math.round(e.loaded / e.total * 100));
      x.onload = () => { let d = {}; try { d = JSON.parse(x.responseText); } catch (e) { /* */ } x.status === 200 ? resolve(d) : reject(new Error(d.error || "upload failed")); };
      x.onerror = () => reject(new Error("upload failed"));
      x.send(file);
    });
  }
  async function entriesFromDrop(dt) {
    const out = [];
    const walk = async (entry, prefix) => {
      if (entry.isFile) { const f = await new Promise((r, j) => entry.file(r, j)); out.push({ file: f, path: prefix + f.name }); }
      else if (entry.isDirectory) {
        const reader = entry.createReader();
        let batch;
        do { batch = await new Promise((r, j) => reader.readEntries(r, j)); for (const e of batch) if (!e.name.startsWith(".")) await walk(e, prefix + entry.name + "/"); } while (batch.length);
      }
    };
    const items = [...(dt.items || [])].map((i) => i.webkitGetAsEntry && i.webkitGetAsEntry()).filter(Boolean);
    if (items.length) { for (const e of items) await walk(e, ""); }
    else for (const f of dt.files) out.push({ file: f, path: f.name });
    return out;
  }
  const srcBox = h("div");
  function updateUploadRow(path) { const row = srcBox.querySelector(`[data-up="${CSS.escape(path)}"] .k`); if (row) row.textContent = uploads[path].pct + "%"; }
  function renderSources() {
    const fileIn = h("input", { type: "file", multiple: true, hidden: true, onchange: (e) => uploadFiles([...e.target.files].map((f) => ({ file: f, path: f.name }))) });
    const dirIn = h("input", { type: "file", hidden: true, webkitdirectory: true, onchange: (e) => uploadFiles([...e.target.files].map((f) => ({ file: f, path: f.webkitRelativePath || f.name }))) });
    const drop = h("div", { class: "drop" },
      h("div", null, "Drop files or folders here — PDFs, slides, notes, code"),
      h("div", { class: "row" }, h("button", { class: "btn", type: "button", onclick: () => fileIn.click() }, "Choose files…"), h("button", { class: "btn", type: "button", onclick: () => dirIn.click() }, "Choose a folder…")),
      fileIn, dirIn);
    drop.addEventListener("dragover", (e) => { e.preventDefault(); drop.classList.add("over"); });
    drop.addEventListener("dragleave", () => drop.classList.remove("over"));
    drop.addEventListener("drop", async (e) => { e.preventDefault(); drop.classList.remove("over"); uploadFiles(await entriesFromDrop(e.dataTransfer)); });
    const paste = h("textarea", { rows: 2, placeholder: "Or paste paths, URLs or arXiv IDs — one per line. e.g. ~/Documents/CIS1200/Lectures  ·  2405.12345  ·  https://…", "aria-label": "Paths, URLs or arXiv IDs" });
    const addBtn = h("button", { class: "btn", type: "button", onclick: () => { paste.value.split(/\n+/).forEach((l) => addSource(l)); paste.value = ""; rerender(); } }, "Add");
    paste.addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); addBtn.click(); } });
    const list = h("ul", { class: "srclist" },
      F.sources.map((s, i) => h("li", null, h("span", { class: "k" }, s.kind), h("span", { class: "p", title: s.value }, s.label),
        /\.(m4a|mp3|wav|aiff?|caf|flac|ogg)$/i.test(s.value) ? h("button", { class: "btn ghost sm", type: "button", title: "Turn this voice memo into text in the prompt box", onclick: (e) => transcribe(s, e.currentTarget) }, "Transcribe into prompt") : null,
        h("button", { class: "btn ghost icon-btn", type: "button", "aria-label": "Remove " + s.label, onclick: () => { F.sources.splice(i, 1); F.analysis = null; autoAnalyze(); rerender(); } }, "×"))),
      Object.entries(uploads).map(([p, u]) => h("li", { "data-up": p }, h("span", { class: "k" }, u.error ? "error" : (u.pct || 0) + "%"), h("span", { class: "p" }, p), u.error ? h("span", { class: "small", style: { color: "var(--bad)" } }, u.error) : null)));
    const a = F.analysis;
    const sugg = !F.sources.length || !a ? null : a.status === "running" ? h("div", { class: "src-sugg" }, h("span", { class: "dot run" }), h("span", { class: "muted" }, "Reading the sources to size the video…"))
      : a.status === "done" && a.estimate ? h("div", { class: "src-sugg" }, h("span", null, "Suggested length"), h("b", null, `≈ ${a.estimate} min`),
        h("span", { class: "muted small" }, [a.plan && a.plan.suggested ? `${a.plan.suggested[0]}–${a.plan.suggested[1]} min` : null, a.stats ? `${a.stats.pages || 0} pages` : null].filter(Boolean).join(" · ")),
        String(F.minutes) === "auto" ? h("span", { class: "muted small" }, "— used automatically") : h("button", { class: "btn ghost sm", type: "button", onclick: () => { F.minutes = "auto"; rerender(); } }, "Use it")) : null;
    put(srcBox, drop, h("div", { class: "row", style: { marginTop: "8px", alignItems: "stretch", flexWrap: "nowrap" } }, paste, addBtn), F.sources.length || Object.keys(uploads).length ? list : null, sugg);
  }

  async function transcribe(s, btn) {
    btn.disabled = true; put(btn, "Transcribing…");
    try {
      let t = await api("/api/transcribe", { body: { path: s.value } });
      while (t.status === "running") { await new Promise((r) => setTimeout(r, 1500)); t = await api("/api/transcribe/" + t.id); }
      if (t.status === "error") throw new Error(t.error);
      if (!t.text) throw new Error("No speech was found in that memo.");
      F.prompt = (F.prompt.trim() ? F.prompt.trim() + "\n\n" : "") + t.text;
      toast("Voice memo added to the prompt — read it over before making the video");
      rerender();
    } catch (e) { fail(e); if (document.contains(btn)) { btn.disabled = false; put(btn, "Transcribe into prompt"); } }
  }

  // ---- length
  function lengthControl() {
    const box = h("div");
    if (F.mode === "short") {
      const val = h("b", { class: "mono" }, F.seconds + " s");
      box.append(h("div", { class: "row" }, h("input", { type: "range", min: 10, max: 120, step: 5, value: F.seconds, "aria-label": "Length in seconds", style: { maxWidth: "340px" },
        oninput: (e) => { F.seconds = +e.target.value; val.textContent = F.seconds + " s"; saveDraft(F); renderSummary(); } }), val));
      return box;
    }
    const isAuto = String(F.minutes) === "auto";
    const mins = isAuto ? (F.analysis && F.analysis.estimate) || 20 : +F.minutes;
    const val = h("b", { class: "mono" }, mins + " min");
    const range = h("input", { type: "range", min: 2, max: 90, step: 1, value: mins, "aria-label": "Length in minutes", style: { maxWidth: "340px" },
      oninput: (e) => { F.minutes = +e.target.value; val.textContent = F.minutes + " min"; saveDraft(F); renderSummary(); } });
    box.append(h("div", { class: "row" }, seg([["auto", "Auto — fit the content"], ["set", "Set a length"]], isAuto ? "auto" : "set", (v) => {
      F.minutes = v === "auto" ? "auto" : ((F.analysis && F.analysis.estimate) || 20); rerender();
    }, "Length mode"), isAuto ? null : range, isAuto ? null : val));
    const est = h("div", { class: "estimate" });
    const a = F.analysis;
    if (a && a.status === "running") est.append(h("span", { class: "dot run" }), h("span", { class: "muted" }, "Reading the sources…"));
    else if (a && a.status === "done") est.append(h("span", null, "Suggested length"), h("b", null, a.estimate ? `≈ ${a.estimate} min` : "—"),
      h("span", { class: "muted small" }, [a.plan && a.plan.suggested ? `suggested ${a.plan.suggested[0]}–${a.plan.suggested[1]} min` : null, a.plan && a.plan.chapters ? `${a.plan.chapters} chapter${a.plan.chapters > 1 ? "s" : ""}` : null,
        `${(a.stats.words || 0).toLocaleString()} words`, `${a.stats.pages || 0} pages`, a.stats.figures ? a.stats.figures + " figures" : null].filter(Boolean).join(" · ") + ` — ${a.via}`),
      h("button", { class: "btn ghost", type: "button", onclick: () => { F.analysis = null; rerender(); } }, "Re-analyze"));
    else if (a && a.status === "error") est.append(h("span", { style: { color: "var(--bad)" } }, a.error || "Couldn't read the sources"));
    else est.append(h("button", { class: "btn", type: "button", disabled: !F.sources.length, onclick: analyze }, "Analyze sources"),
      h("span", { class: "muted small" }, F.sources.length ? (has("ingest") ? "Reads the material and estimates a fitting length." : "Gives a rough count of the material.") : "Add sources to see a length estimate."));
    box.append(est);
    if (a && a.status === "done" && a.plan_md) box.append(h("details", { class: "planmd" }, h("summary", null, "The sizing plan (sources/plan.md)"), h("pre", null, a.plan_md)));
    return box;
  }
  let aaTimer = null;
  function autoAnalyze() {  // the sizing plan (ingest --plan) runs in the background as soon as sources change
    clearTimeout(aaTimer);
    if (!has("ingest")) return;
    aaTimer = setTimeout(() => { if (F.sources.length && (!F.analysis || F.analysis.status !== "running") && document.contains(left)) analyze(); }, 1200);
  }
  onLeave(() => clearTimeout(aaTimer));
  async function analyze() {
    try {
      F.analysis = { status: "running" };
      rerender();
      const st = await api("/api/drafts/analyze", { body: { draft: F.draft, mode: F.mode, depth: F.depth, prompt: F.prompt, sources: F.sources.map((s) => s.value) } });
      const tick = async () => {
        const d = await api("/api/drafts/" + F.draft);
        if (d.status === "running") return setTimeout(tick, 1000);
        F.analysis = { ...d, sources: F.sources.map((x) => x.value).join("\n"), mode: F.mode };
        rerender();
      };
      setTimeout(tick, 600);
    } catch (e) { F.analysis = { status: "error", error: e.message }; rerender(); }
  }

  // ---- short styles / long-form structures (docs/research presets)
  const styleOf = () => (S.styles.short || []).find((x) => x.id === F.style);
  const premiseNeeded = () => F.mode === "short" && !!(styleOf() || {}).premise_required;
  function stylePicker() {
    const fam = (f, title, sub) => h("div", { class: "style-fam" }, h("div", { class: "kick" }, title, h("span", { class: "muted" }, " — " + sub)),
      h("div", { class: "style-grid" }, S.styles.short.filter((x) => x.family === f).map((x) => h("button", {
        type: "button", class: "style-card", "aria-pressed": String(F.style === x.id),
        onclick: () => { F.style = F.style === x.id ? "" : x.id; if (x.length_s) F.seconds = Math.round((x.length_s[0] + x.length_s[1]) / 2); if (x.voice && F.style) F.voice = x.voice; if (x.caption_style && F.style) F.caption_style = x.caption_style; rerender(); },
      }, h("span", { class: "sn" }, x.name), h("span", { class: "sd" }, x.description),
        h("span", { class: "sm" }, [x.length_s ? `${x.length_s[0]}–${x.length_s[1]} s` : null, x.premise_required ? "needs your premise" : null, x.cast && x.cast.count ? `${x.cast.count[0]}–${x.cast.count[1]} characters` : null].filter(Boolean).join(" · ")),
        x.needs && x.needs.length ? h("span", { class: "sneeds", title: "Engine features this style uses" }, "uses " + x.needs.join(", ")) : null))));
    const cur = F.style_family || (styleOf() || {}).family || "educational";
    return h("div", null,
      h("div", { class: "row", style: { marginBottom: "10px" } }, seg([["educational", "Educational"], ["entertainment", "For fun"]], cur, (v) => { F.style_family = v; rerender(); }, "Style family"),
        h("span", { class: "small muted" }, cur === "educational" ? "Optional — unselected, the director rotates styles it hasn't used in your last three Shorts." : "Skits, stories and loops. Each one starts from your one-line premise.")),
      cur === "educational" ? fam("educational", "Educational", "teach one idea fast") : fam("entertainment", "For fun", "the comedy pipeline: premise → variants → tournament → punch-up"));
  }
  function structurePicker() {
    const list = (S.styles.longform || {})[F.mode] || [];
    if (!list.length) return null;
    return h("section", { class: "sect" }, h("h3", null, "Structure"), h("div", null,
      h("div", { class: "style-grid" },
        h("button", { type: "button", class: "style-card", "aria-pressed": String(!F.structure), onclick: () => { F.structure = ""; rerender(); } },
          h("span", { class: "sn" }, "Automatic"), h("span", { class: "sd" }, "The director picks the backbone that fits the length.")),
        list.map((x) => h("button", { type: "button", class: "style-card", "aria-pressed": String(F.structure === x.id),
          onclick: () => { F.structure = x.id; if (x.minutes_range && String(F.minutes) !== "auto") F.minutes = Math.round((x.minutes_range[0] + x.minutes_range[1]) / 2); rerender(); } },
          h("span", { class: "sn" }, x.name), h("span", { class: "sd" }, x.structure.slice(0, 6).join(" → ") + (x.structure.length > 6 ? " …" : "")),
          x.minutes_range ? h("span", { class: "sm" }, `${x.minutes_range[0]}–${x.minutes_range[1]} min`) : null)))));
  }

  // ---- look + voice
  const themeFrames = h("div", { class: "mini-frames" });
  async function loadThemeFrames() {
    try {
      const q = new URLSearchParams({ theme: F.theme, format: F.mode === "short" ? "vertical" : "landscape", render: "1" });
      const d = await api("/api/themes/frames?" + q);
      put(themeFrames, ...(d.frames.length ? d.frames.slice(0, 4).map((f) => h("img", { src: f, alt: "" })) : [h("div", { class: "ph-frame" }), h("div", { class: "small muted", style: { gridColumn: "span 3", alignSelf: "center" } }, d.status === "error" ? "Couldn't render a sample" : "Rendering a real sample…")]));
      themeFrames.style.gridTemplateColumns = F.mode === "short" ? "repeat(6, 1fr)" : "";
      if (!d.frames.length && d.status !== "error") setTimeout(() => document.contains(themeFrames) && loadThemeFrames(), 2500);
    } catch (e) { /* */ }
  }

  function renderLeft() {
    const themes = S.catalog.themes.map((t) => [t.name, `${t.name} — ${t.look || ""}`]);
    const prompt = premiseNeeded() ? h("input", { type: "text", class: "premise", maxlength: 300, placeholder: "e.g. In this town, a library book that is 40 years overdue is a local hero", "aria-label": "Premise", value: F.prompt,
      oninput: (e) => { F.prompt = e.target.value; saveDraft(F); renderSummary(); } }) : h("textarea", { rows: 4, placeholder: F.mode === "lecture" ? "e.g. Midterm 2 review for CIS 1200: recursion, trees, OCaml higher-order functions. Emphasise what's likely on the exam." : F.mode === "paper" ? "e.g. Explain the core idea and why it works; assume I know transformers." : "What should this video do? Who is it for?", "aria-label": "Prompt",
      oninput: (e) => { F.prompt = e.target.value; saveDraft(F); renderSummary(); } }, F.prompt);
    prompt.value = F.prompt;
    const accent = h("input", { type: "color", value: F.accent || "#b93d1c", "aria-label": "Accent colour", oninput: (e) => { F.accent = e.target.value; saveDraft(F); renderSummary(); } });
    put(left, 
      typesRow(),
      h("section", { class: "sect" }, h("h3", null, "Sources"), srcBox),
      F.mode === "short" ? h("section", { class: "sect" }, h("h3", null, "Style"), stylePicker()) : structurePicker(),
      premiseNeeded() ? h("section", { class: "sect premise-sect" }, h("h3", null, "Premise"), h("div", null,
        h("p", { class: "small", style: { margin: "0 0 8px" } }, h("b", null, "Required for this style. "), "One line: the situation or joke the skit starts from. The director writes variants of it, runs a tournament and keeps the winner — it never invents the premise from nothing."),
        prompt)) : h("section", { class: "sect" }, h("h3", null, "Prompt"), h("div", null, prompt)),
      h("section", { class: "sect" }, h("h3", null, "Length"), lengthControl()),
      h("section", { class: "sect" }, h("h3", null, "Treatment"), h("div", { class: "row", style: { gap: "18px 26px", alignItems: "flex-start" } },
        h("div", null, h("label", { class: "f" }, "Depth"), seg(["overview", "standard", "deep"], F.depth, (v) => { F.depth = v; F.analysis && F.analysis.status === "done" && (F.analysis = null); rerender(); }, "Depth")),
        h("div", null, h("label", { class: "f" }, "Pace"), seg(PACES, F.pacing, (v) => { F.pacing = v; rerender(); }, "Pace")),
        h("div", null, h("label", { class: "f" }, "On-screen text"), seg(DENSITIES, F.density, (v) => { F.density = v; rerender(); }, "Density"))),
        h("div", { style: { gridColumn: "2" } }, h("label", { class: "f" }, "Favour these visuals"), chips(F.mode === "short" ? BIAS.concat([["chat", "chat screens"]]) : BIAS, F.visual_bias, (v) => { F.visual_bias = v; saveDraft(F); renderSummary(); }))),
      h("section", { class: "sect" }, h("h3", null, "Look"), h("div", null,
        h("div", { class: "grid2" },
          h("div", null, h("label", { class: "f" }, "Theme ", h("a", { href: "#/designs", class: "muted small" }, "open design picker →")), selectEl(themes, F.theme, (v) => { F.theme = v; rerender(); }, { "aria-label": "Theme" })),
          h("div", null, h("label", { class: "f" }, "Accent ", h("span", { class: "muted" }, "(optional)")), h("div", { class: "row" }, accent,
            h("button", { class: "btn ghost", type: "button", onclick: () => { F.accent = ""; rerender(); } }, F.accent ? "Use theme accent" : "Theme accent in use")))),
        themeFrames)),
      h("section", { class: "sect" }, h("h3", null, "Voice & sound"), h("div", null,
        h("div", { class: "grid2" },
          h("div", null, h("label", { class: "f" }, "Voice ", h("a", { href: "#/voices", class: "muted small" }, "all voices →")),
            h("div", { class: "voice-line" }, playBtn(() => [F.voice, F.speed], "Play voice sample"), selectEl(voiceOptions(), F.voice, (v) => { F.voice = v; saveDraft(F); renderSummary(); }, { "aria-label": "Voice" }))),
          h("div", null, h("label", { class: "f" }, "Speed ", h("span", { class: "mono muted", id: "spd" }, (+F.speed).toFixed(2) + "×")),
            h("input", { type: "range", min: 0.8, max: 1.3, step: 0.01, value: F.speed, "aria-label": "Voice speed", oninput: (e) => { F.speed = +e.target.value; $("#spd").textContent = F.speed.toFixed(2) + "×"; saveDraft(F); renderSummary(); } }))),
        h("div", { class: "grid2", style: { marginTop: "14px" } },
          h("div", null, h("label", { class: "f" }, "Music"), selectEl(MOODS.map((m) => [m, cap(m)]), F.music, (v) => { F.music = v; saveDraft(F); renderSummary(); }, { "aria-label": "Music mood" })),
          h("div", null, h("label", { class: "f" }, "Captions"), h("div", { class: "row" },
            h("label", { class: "toggle" }, h("input", { type: "checkbox", checked: F.captions, onchange: (e) => { F.captions = e.target.checked; rerender(); } }), "Burn in captions"),
            F.captions ? selectEl([["", "Theme default"], ...captionOptions()], F.caption_style, (v) => { F.caption_style = v; saveDraft(F); renderSummary(); }, { "aria-label": "Caption style", style: { width: "auto" } }) : null))))),
      h("section", { class: "sect" }, h("h3", null, "Extra instructions"), h("div", null,
        h("textarea", { rows: 3, placeholder: "Anything the director should always do for this video.", "aria-label": "Extra instructions", oninput: (e) => { F.extra_instructions = e.target.value; saveDraft(F); } }, F.extra_instructions),
        h("div", { class: "row", style: { marginTop: "8px" } },
          h("button", { class: "btn", type: "button", onclick: savePreset }, `Save as ${MODE_LABEL[F.mode]} preset`),
          h("button", { class: "btn ghost", type: "button", onclick: () => { Object.assign(F, presetFields(F.mode)); rerender(); toast("Preset loaded"); } }, "Reset to preset"),
          h("button", { class: "btn ghost", type: "button", onclick: () => { const d = newDraft(); Object.keys(F).forEach((k) => delete F[k]); Object.assign(F, d); rerender(); } }, "Clear form")))),
    );
    $$("textarea", left).forEach((t) => { if (t.getAttribute("aria-label") === "Extra instructions") t.value = F.extra_instructions; });
    renderSources();
    loadThemeFrames();
  }
  async function savePreset() {
    const keys = ["theme", "accent", "bg", "font", "voice", "speed", "music", "pacing", "density", "depth", "minutes", "seconds", "visual_bias", "captions", "caption_style", "extra_instructions", "structure", "style", "cast"];
    const preset = Object.fromEntries(keys.map((k) => [k, F[k]]));
    try { S.prefs = await api("/api/prefs", { body: { presets: { [F.mode]: preset } } }); toast(`Saved the ${MODE_LABEL[F.mode]} preset`); } catch (e) { fail(e); }
  }

  // ---- summary + start
  function renderSummary() {
    const d = S.state.directors;
    const len = F.mode === "short" ? `${F.seconds} s` : String(F.minutes) === "auto" ? `Auto${F.analysis && F.analysis.estimate ? ` (≈ ${F.analysis.estimate} min)` : ""}` : `${F.minutes} min`;
    const dirCard = (id, name, info, off) => h("label", { class: "dir", style: off ? { opacity: 0.55, cursor: "not-allowed" } : null },
      h("input", { type: "radio", name: "director", value: id, checked: F.director === id, disabled: !!off, onchange: () => { F.director = id; saveDraft(F); renderSummary(); } }),
      h("div", null, h("div", { class: "dn" }, name), h("div", { class: "ds" }, h("span", { class: "dot " + (info.ok ? "ok" : "warn") }), info.note)));
    const start = h("button", { class: "btn accent big", type: "button", style: { width: "100%", justifyContent: "center" }, disabled: !auto || (!F.prompt.trim() && !F.sources.length) || (premiseNeeded() && F.prompt.trim().length < 8), onclick: startJob },
      F.per_source && F.sources.length > 1 ? `Make ${F.sources.length} videos` : "Make video", h("kbd", null, "⌘↵"));
    put(right, h("div", { class: "panel" },
      h("h3", null, "This video"),
      h("dl", { class: "sum-list" },
        h("dt", null, "Type"), h("dd", null, MODE_LABEL[F.mode] + (F.mode === "short" && styleOf() ? ` · ${styleOf().name}` : F.structure ? ` · ${((S.styles.longform[F.mode] || []).find((x) => x.id === F.structure) || {}).name || F.structure}` : "")),
        h("dt", null, "Sources"), h("dd", null, F.sources.length ? `${F.sources.length} item${F.sources.length > 1 ? "s" : ""}` : "none"),
        h("dt", null, "Length"), h("dd", null, len),
        h("dt", null, "Treatment"), h("dd", null, `${F.depth}, ${F.pacing}, ${F.density}`),
        h("dt", null, "Theme"), h("dd", null, F.theme + (F.accent ? ` · ${F.accent}` : "")),
        h("dt", null, "Voice"), h("dd", null, `${F.voice} · ${(+F.speed).toFixed(2)}×`),
        h("dt", null, "Sound"), h("dd", null, `${F.music} music · captions ${F.captions ? (F.caption_style || "theme default") : "off"}`),
        F.mode === "short" && F.cast && F.cast.length > 1 ? h("dt", null, "Cast") : null, F.mode === "short" && F.cast && F.cast.length > 1 ? h("dd", null, F.cast.join(", ")) : null),
      h("h3", null, "Who directs"),
      h("div", { class: "director" }, dirCard("local", "Local model", d.local), dirCard("claude", "Claude", d.claude),
        d.api ? dirCard("api", "Claude (API key)", d.api, !d.api.ok) : null),
      h("div", { class: "lf-batch" },
        h("label", { class: "toggle small" }, h("input", { type: "checkbox", checked: !!F.per_source && F.sources.length > 1, disabled: F.sources.length < 2, onchange: (e) => { F.per_source = e.target.checked; saveDraft(F); renderSummary(); } }),
          "One video per file / folder", F.sources.length > 1 ? h("span", { class: "muted" }, ` (${F.sources.length})`) : null),
        h("label", { class: "toggle small" }, h("input", { type: "checkbox", checked: !!F.also_short, onchange: (e) => { F.also_short = e.target.checked; saveDraft(F); renderSummary(); } }), "Also make a 45 s short from it")),
      start,
      !auto ? h("p", { class: "small muted", style: { margin: "10px 0 0" } }, "Start unlocks once video making is set up — ", h("a", { href: "#/system" }, "open System"), " and click Run check.") : null,
      auto && premiseNeeded() && F.prompt.trim().length < 8 ? h("p", { class: "small", style: { margin: "10px 0 0" } }, "Write a one-line premise to start this style.") : null,
      planErr,
      advancedCmd(cmdBox)));
    serverCmd();
  }
  const cmdBox = h("div", { class: "cmdline", title: "The exact command(s) the studio will run" });
  const planErr = h("div");
  let cmdTimer = null, cmdSeq = 0;
  function jobBody() {
    const body = { ...F, sources: F.sources.map((s) => s.value) };
    delete body.project; delete body.analysis;
    if (!(F.per_source && F.sources.length > 1)) delete body.per_source;
    // reuse the ingested project only if it was analyzed from exactly these sources for this type
    const a = F.analysis;
    if (a && a.project && a.mode === F.mode && a.sources === body.sources.join("\n") && !body.per_source) body.project = a.project;
    return body;
  }
  function serverCmd() {
    clearTimeout(cmdTimer);
    if (!cmdBox.firstChild) put(cmdBox, cmdPreview());
    cmdTimer = setTimeout(async () => {
      const seq = ++cmdSeq;
      try {
        const r = await api("/api/jobs/plan", { body: jobBody() });
        if (seq !== cmdSeq) return;
        put(cmdBox, r.error ? h("span", { class: "muted" }, r.error) : r.commands.map((c) => h("div", { class: "cmd" }, c)));
        put(planErr, r.error ? h("p", { class: "small", style: { margin: "10px 0 0", color: "var(--bad)" } }, r.error) : null);
      } catch (e) { put(cmdBox, cmdPreview()); }
    }, 350);
  }
  onLeave(() => clearTimeout(cmdTimer));
  function cmdPreview() {
    const a = ["studio auto", JSON.stringify((F.prompt || "").slice(0, 60) + (F.prompt.length > 60 ? "…" : "")), "--mode", F.mode];
    if (F.mode === "short") { a.push("--seconds", F.seconds); if (F.style) a.push("--style", F.style); } else if (String(F.minutes) !== "auto") a.push("--minutes", F.minutes);
    a.push("--theme", F.theme, "--voice", F.voice, "--speed", (+F.speed).toFixed(2), "--depth", F.depth, "--pace", F.pacing, "--density", F.density, "--music", F.music, "--captions", F.captions ? "on" : "off");
    if (F.caption_style && F.captions) a.push("--caption-style", F.caption_style);
    if (F.accent) a.push("--accent", F.accent);
    if (F.visual_bias.length) a.push("--visual-bias", F.visual_bias.join(","));
    if (F.structure || F.extra_instructions || (F.cast || []).length > 1) a.push("--instructions", "…");
    a.push("--llm", F.director, "--project", "<date>-<slug>");
    if (F.sources.length) a.push("--sources", ...F.sources.map((s) => s.label.length > 30 ? "…" + s.label.slice(-28) : s.label));
    return a.join(" ");
  }
  async function startJob() {
    const body = jobBody();
    try {
      const j = await api("/api/jobs", { body });
      sessionStorage.removeItem(DRAFT_KEY);
      toast(j.also && j.also.length ? `Queued ${j.also.length + 1} jobs — they run one after another.` : "Started — you can leave this page; the job keeps running.");
      location.hash = "#/job/" + j.id;
    } catch (e) { fail(e); }
  }
  const key = (e) => { if ((e.metaKey || e.ctrlKey) && e.key === "Enter") { e.preventDefault(); if (auto) startJob(); } };
  document.addEventListener("keydown", key);
  onLeave(() => document.removeEventListener("keydown", key));
  renderLeft(); renderSummary();
  return page;
}

/* ================================================================== JOB */
async function pageJob(id) {
  let j = await api("/api/jobs/" + id);
  const page = h("div", { class: "page", "data-title": j.title });
  const head = h("div"), stagesEl = h("div"), body = h("div"), log = h("pre", { class: "log", tabindex: "0", "aria-label": "Log" });
  let offset = 0, follow = true;
  log.addEventListener("scroll", () => { follow = log.scrollTop + log.clientHeight >= log.scrollHeight - 30; });
  page.append(head, stagesEl, body, h("h3", { style: { marginTop: "22px" } }, "Log"), log);
  function render() {
    const running = j.status === "running", queued = j.status === "queued";
    const badge = { running: "run", queued: "", done: "ok", failed: "bad", interrupted: "warn", cancelled: "" }[j.status];
    put(head, pageHead(`${MODE_LABEL[j.mode] || cap(j.kind)} · ${j.kind}${j.attempt > 1 ? ` · attempt ${j.attempt}` : ""}`, j.title, null,
      h("span", { class: "badge " + badge }, j.status),
      running || queued ? h("button", { class: "btn danger", type: "button", onclick: cancel }, "Cancel") : null,
      ["failed", "interrupted", "cancelled"].includes(j.status) ? h("button", { class: "btn primary", type: "button", onclick: resume }, "Resume") : null,
      j.project && j.status === "done" ? h("a", { class: "btn", href: "#/release/p/" + encodeURIComponent(j.project) }, "Release…") : null,
      j.project && j.status === "done" ? h("a", { class: "btn accent", href: "#/p/" + encodeURIComponent(j.project) }, "Watch & give feedback →") : j.project ? h("a", { class: "btn", href: "#/p/" + encodeURIComponent(j.project) }, "Project") : null));
    const seen = j.stages || [];
    const list = j.stage_list && j.stage_list.length ? j.stage_list : SETUP_JOBS.includes(j.kind) ? [] : ["tts", "build", "preview", "render", "music", "mix", "qa"];
    const curIdx = list.indexOf(j.stage);
    put(stagesEl, h("div", { class: "stages" }, list.map((s, i) => h("div", {
      class: "stage" + (j.status === "done" || (seen.includes(s) && i < curIdx) || (curIdx >= 0 && i < curIdx) ? " done" : "") + (s === j.stage && j.status === "running" ? " cur" : ""),
    }, h("span", { class: "si" }, String(i + 1).padStart(2, "0")), STAGE_NAMES[s] || cap(s)))));
    const elapsed = j.started ? ((j.ended || Date.now() / 1000) - j.started) : 0;
    put(body, h("div", { class: "row", style: { alignItems: "flex-end", gap: "22px" } },
      h("div", { class: "bigpct" }, Math.round(j.pct || 0) + "%"),
      h("div", { style: { flex: 1 } }, h("div", { class: "small", style: { marginBottom: "8px" } }, j.msg || (queued ? "Waiting for the current job to finish" : running ? "Working…" : cap(j.status))),
        h("div", { class: "bar " + (j.status === "done" ? "ok" : j.status === "failed" ? "bad" : "") }, h("i", { style: { width: (j.status === "done" ? 100 : j.pct || 0) + "%" } }))),
      h("div", { class: "mono small muted" }, elapsed ? "elapsed " + fmtT(elapsed) : "")),
      j.error ? h("div", { class: "note", style: { marginTop: "16px", whiteSpace: "pre-wrap", fontFamily: "var(--mono)", fontSize: "12px" } }, j.error) : null,
      j.summary ? h("p", { class: "small", style: { marginTop: "14px" } }, h("b", null, "Summary: "), `${j.summary.made} made` + (j.summary.skipped ? `, ${j.summary.skipped} skipped` : "") + (j.summary.failed ? `, ${j.summary.failed} failed` : "")) : null,
      (j.skipped || []).length ? h("div", { class: "note", style: { marginTop: "10px" } }, h("b", null, `Skipped (${j.skipped.length})`),
        h("ul", { style: { margin: "6px 0 0", paddingLeft: "18px" } }, j.skipped.map((s) => h("li", null, (s.topic ? s.topic + " — " : "") + (s.reason || "no reason given"))))) : null,
      j.status === "interrupted" ? h("p", { class: "small muted" }, "The job stopped without finishing (the Mac slept, the app was force-quit, or the process was killed). Resume re-runs it; finished stages are cached by the engine.") : null);
  }
  function appendLog(txt, newOffset) {
    if (txt) { log.append(txt); if (log.textContent.length > 400000) log.textContent = log.textContent.slice(-300000); if (follow) log.scrollTop = log.scrollHeight; }
    offset = newOffset;
  }
  async function cancel() { if (await confirmDlg({ title: "Cancel this job?", body: "The engine process is stopped. You can resume it later.", ok: "Cancel job", danger: true })) { await api(`/api/jobs/${id}/cancel`, { body: {} }).catch(fail); tick(); } }
  async function resume() { try { await api(`/api/jobs/${id}/resume`, { body: {} }); toast("Queued again"); tick(); } catch (e) { fail(e); } }
  let timer, gone = false;
  async function tick() {
    clearTimeout(timer);
    if (gone) return;
    try { const d = await api(`/api/jobs/${id}?since=${offset}`); const logTxt = d.log; delete d.log; j = d; render(); appendLog(logTxt, d.log_offset); } catch (e) { /* */ }
    if (!gone) timer = setTimeout(tick, ["running", "queued"].includes(j.status) ? 1000 : 4000);
  }
  onLeave(() => { gone = true; clearTimeout(timer); });
  render(); appendLog(j.log, j.log_offset);
  timer = setTimeout(tick, 1000);
  return page;
}

/* ================================================================== 02 LIBRARY */
async function pageLibrary() {
  const [{ projects }, { jobs }] = await Promise.all([api("/api/projects"), api("/api/jobs")]);
  const page = h("div", { class: "page", "data-title": "Library" });
  page.append(pageHead("06 — Library", "Library", `${projects.length} project${projects.length === 1 ? "" : "s"} in ~/VideoStudio/projects`));
  const live = jobs.filter((j) => ["running", "queued", "interrupted", "failed"].includes(j.status)).slice(0, 6);
  if (live.length) page.append(h("section", { class: "inprog" }, h("h3", null, "Jobs"), live.map((j) => h("a", { class: "jobrow", href: "#/job/" + j.id },
    h("span", { class: "t" }, j.title), h("span", { class: "small muted" }, j.status === "running" ? STAGE_NAMES[j.stage] || j.stage : j.status),
    h("span", { class: "mono small" }, j.status === "running" ? Math.round(j.pct) + "%" : ""), h("span", { class: "small muted" }, ago(j.started || j.created))))));
  const LIB_KEY = "studio.libfilters";
  let saved = {};
  try { saved = JSON.parse(sessionStorage.getItem(LIB_KEY)) || {}; } catch (e) { /* */ }
  const state = { q: "", mode: "all", status: "all", series: "all", date: "all", rating: "all", ...saved };
  const save = () => sessionStorage.setItem(LIB_KEY, JSON.stringify({ ...state, q: "" }));
  state.q = "";
  const grid = h("div", { class: "cards" });
  const count = h("span", { class: "small muted" });
  const search = h("input", { type: "search", placeholder: "Search titles…  ( / )", "aria-label": "Search projects", id: "lib-search", oninput: (e) => { state.q = e.target.value.toLowerCase(); draw(); } });
  const seriesNames = [...new Set(projects.map((p) => p.series).filter(Boolean))].sort();
  if (state.series !== "all" && !seriesNames.includes(state.series)) state.series = "all";
  const TYPE_LABEL = { lecture: "Review", paper: "Paper", slides: "Slides", explainer: "Explainer", short: "Short" };
  const set = (k) => (v) => { state[k] = v; save(); draw(); };
  page.append(h("div", { class: "lib-filters" },
    h("div", { style: { flex: "1 1 240px" } }, h("label", { class: "f" }, "Title"), search),
    h("div", null, h("label", { class: "f" }, "Type"), seg([["all", "All"], ...Object.entries(TYPE_LABEL)], state.mode, set("mode"), "Type")),
    seriesNames.length ? h("div", null, h("label", { class: "f" }, "Series"), selectEl([["all", "Any series"], ["none", "Not in a series"], ...seriesNames.map((n) => [n, n])], state.series, set("series"), { "aria-label": "Series", style: { width: "auto" } })) : null,
    h("div", null, h("label", { class: "f" }, "Made"), seg([["all", "Any time"], ["1", "Today"], ["7", "7 days"], ["30", "30 days"]], state.date, set("date"), "Date")),
    h("div", null, h("label", { class: "f" }, "Rating"), seg([["all", "Any"], ["4", "★ 4+"], ["3", "★ 3+"], ["low", "★ 1–2"], ["none", "Unrated"]], state.rating, set("rating"), "Rating")),
    h("div", null, h("label", { class: "f" }, "Status"), seg([["all", "Any"], ["ready", "Ready"], ["draft", "Draft"], ["rendering", "Rendering"]], state.status, set("status"), "Status"))),
    h("div", { style: { margin: "-6px 0 12px" } }, count), grid);
  let focusIdx = -1;
  function keep(p) {
    const now = Date.now() / 1000, r = p.rating || 0;
    return (state.mode === "all" || p.mode === state.mode) && (state.status === "all" || p.status === state.status)
      && (state.series === "all" || (state.series === "none" ? !p.series : p.series === state.series))
      && (state.date === "all" || now - (p.mtime || 0) < +state.date * 86400)
      && (state.rating === "all" || (state.rating === "none" ? !r : state.rating === "low" ? r && r <= 2 : r >= +state.rating))
      && (!state.q || (p.title + " " + p.slug).toLowerCase().includes(state.q));
  }
  function draw() {
    const list = projects.filter(keep);
    count.textContent = list.length === projects.length ? `${list.length} videos` : `${list.length} of ${projects.length} videos`;
    put(grid, ...(list.length ? list.map((p) => h("a", { class: "card" + (p.format === "vertical" ? " vert" : ""), href: "#/p/" + encodeURIComponent(p.slug) },
      h("div", { class: "thumb" }, p.thumb ? h("img", { src: p.thumb, alt: "", loading: "lazy" }) : h("div", { class: "ph-t" }, p.title), p.duration ? h("span", { class: "dur" }, fmtT(p.duration)) : null),
      h("div", { class: "ct" }, p.title),
      h("div", { class: "cm" }, h("span", null, TYPE_LABEL[p.mode] || p.mode), p.series ? h("span", null, "· " + p.series) : null, p.rating ? h("span", { class: "mono" }, "★" + p.rating) : null, h("span", null, "·"), h("span", { class: "badge " + ({ ready: "ok", rendering: "run", draft: "", error: "bad" }[p.status] || "") }, p.status), h("span", null, ago(p.mtime)))))
      : [h("div", { class: "empty", style: { gridColumn: "1/-1" } }, projects.length ? "Nothing matches." : h("span", null, "No videos yet. ", h("a", { href: "#/home" }, "Make the first one →")))]));
    focusIdx = -1;
  }
  draw();
  const key = (e) => {
    if (isTyping(e)) return;
    const cards = $$(".card", grid);
    if (!cards.length) return;
    if (e.key === "j" || e.key === "k" || e.key === "ArrowRight" || e.key === "ArrowLeft") {
      e.preventDefault();
      focusIdx = Math.max(0, Math.min(cards.length - 1, focusIdx + ((e.key === "j" || e.key === "ArrowRight") ? 1 : -1)));
      cards[focusIdx].focus();
    }
  };
  document.addEventListener("keydown", key);
  onLeave(() => document.removeEventListener("keydown", key));
  return page;
}

/* ================================================================== PROJECT */
async function pageProject(slug) {
  const p = await api("/api/projects/" + encodeURIComponent(slug));
  const page = h("div", { class: "page", "data-title": p.title });
  const acts = [
    p.status === "ready" && p.video ? h("a", { class: "btn accent", href: "#/release/p/" + encodeURIComponent(slug), title: "Prepare, check and queue this video for each platform" }, "Release…") : null,
    p.video ? h("button", { class: "btn", type: "button", title: "Play the finished video in the Mac's video player", onclick: () => api(`/api/projects/${encodeURIComponent(slug)}/open`, { body: {} }).catch(fail) }, "Open video") : null,
    h("button", { class: "btn", type: "button", onclick: () => api(`/api/projects/${encodeURIComponent(slug)}/reveal`, { body: {} }).catch(fail) }, "Show in Finder"),
    h("button", { class: "btn", type: "button", disabled: p.status === "rendering", onclick: rerender }, "Re-render"),
    h("button", { class: "btn danger", type: "button", onclick: trash }, "Move to Trash"),
  ];
  page.append(pageHead(`${MODE_LABEL[p.mode] || p.mode} · ${p.format}${p.theme ? " · " + (themeName(p.theme) || p.theme) : ""}`, p.title, null, ...acts));
  const left = h("div"), right = h("div");
  page.append(h("div", { class: "proj" }, left, right));
  let video = null;
  if (p.video) {
    video = h("video", { src: p.video, controls: true, preload: "metadata", playsinline: true, poster: p.thumb || null });
    left.append(h("div", { class: "player" + (p.format === "vertical" ? " vertical" : "") }, video));
  } else left.append(h("div", { class: "empty" }, p.status === "rendering" ? "Rendering — the video appears here when it's done." : "No final video yet.",
    p.jobs && p.jobs[0] ? h("div", { style: { marginTop: "10px" } }, h("a", { href: "#/job/" + p.jobs[0].id }, "Latest job →")) : null));
  left.append(h("div", { class: "meta-line" }, h("span", null, p.duration ? fmtDur(p.duration) : "—"), h("span", null, `${p.scenes || 0} scenes`), p.voice ? h("span", null, "voice " + p.voice) : null, h("span", null, p.slug)));
  left.append(h("div", { class: "copyrow" },
    h("button", { class: "btn ghost sm", type: "button", title: "Open the folder that holds the finished video", onclick: () => api(`/api/projects/${encodeURIComponent(slug)}/open-folder`, { body: {} }).catch(fail) }, "Open output folder"),
    p.final_path ? h("button", { class: "btn ghost sm", type: "button", title: p.final_path, onclick: () => copyPath(p.final_path, "Video path") }, "Copy video path") : null,
    h("button", { class: "btn ghost sm", type: "button", title: p.path, onclick: () => copyPath(p.path, "Project folder path") }, "Copy folder path")));
  // chapters
  const isLong = p.format !== "vertical" && p.mode !== "short";
  const chN = new Map((p.chapter_n || []).map((c) => [c.n, c]));
  function chapterRow(c, i) {
    const n = i + 1, info = chN.get(n);
    const li = h("li", { "data-t": c.t, tabindex: "0", onclick: (e) => { if (!e.target.closest(".chacts, .chrev")) seek(c.t); }, onkeydown: (e) => e.target === li && e.key === "Enter" && seek(c.t) });
    const revBox = h("div");
    function openRevise() {
      if (revBox.firstChild) return put(revBox);
      const inp = h("input", { type: "text", maxlength: 600, placeholder: `What should change in “${c.title}”? e.g. add a worked example`, "aria-label": `Revise chapter ${n}` });
      const go = async () => {
        try { const j = await api(`/api/projects/${encodeURIComponent(slug)}/revise-chapter`, { body: { chapter: n, text: inp.value } }); toast(`Revising chapter ${n} — only it re-renders`); location.hash = "#/job/" + j.id; } catch (e) { fail(e); }
      };
      inp.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); go(); } if (e.key === "Escape") put(revBox); });
      put(revBox, h("div", { class: "chrev" }, inp, h("button", { class: "btn primary sm", type: "button", onclick: go }, "Revise"), h("button", { class: "btn ghost sm", type: "button", onclick: () => put(revBox) }, "Cancel")));
      inp.focus();
    }
    async function toShort() {
      try { const j = await api(`/api/projects/${encodeURIComponent(slug)}/chapter-short`, { body: { chapter: n, director: "local" } }); toast(`Queued a 45 s short from chapter ${n}`); location.hash = "#/job/" + j.id; } catch (e) { fail(e); }
    }
    const acts = isLong && info ? h("span", { class: "chacts" },
      has("revise") ? h("button", { class: "btn ghost sm", type: "button", title: `Re-render only chapter ${n} with a change`, onclick: openRevise }, "Revise") : null,
      has("auto") && info.words >= 20 ? h("button", { class: "btn ghost sm", type: "button", title: "Make a 45-second vertical short from this chapter", onclick: toShort }, "Short") : null) : null;
    put(li, h("span", { class: "ts" }, fmtT(c.t)), h("div", { class: "chrow" }, h("span", null, c.title), acts || h("span")), h("span"), revBox);
    return li;
  }
  const chapList = h("ol", { class: "chap" }, (p.chapters || []).map(chapterRow));
  const ytText = () => p.youtube_chapters || (p.chapters || []).map((c, i) => `${i === 0 ? "0:00" : fmtT(c.t)} ${c.title}`).join("\n");
  const copy = async (text, what) => { try { await navigator.clipboard.writeText(text); toast(what + " copied"); } catch (e) { toast("Couldn't copy — the clipboard needs focus", true); } };
  if ((p.chapters || []).length) left.append(h("h2", { style: { marginTop: "22px" } }, "Chapters"), chapList);
  if (isLong && ((p.chapters || []).length || p.description)) left.append(h("div", { class: "copyrow" },
    (p.chapters || []).length ? h("button", { class: "btn", type: "button", onclick: () => copy(ytText(), "YouTube chapters") }, "Copy YouTube chapters") : null,
    p.description ? h("button", { class: "btn", type: "button", onclick: () => copy(p.description, "Description and sources") }, "Copy description + sources") : null));
  // premise tournament (entertainment shorts): shown after the run — `studio auto` has no approval gate yet
  if (p.premise) left.append(h("section", { class: "panel premise-panel", style: { marginTop: "22px" } }, h("h2", null, "Premise"),
    h("p", { class: "premise-win" }, p.premise.premise),
    p.premise.premise_runner_up ? h("p", { class: "small muted" }, "Runner-up: ", p.premise.premise_runner_up) : null,
    (p.premise.premise_pool || []).length > 2 ? h("details", { class: "qa" }, h("summary", null, `All ${p.premise.premise_pool.length} variants from the tournament`),
      h("ol", { class: "small" }, p.premise.premise_pool.map((x) => h("li", null, x)))) : null,
    h("p", { class: "tiny muted", style: { marginBottom: 0 } }, "Not the one? Give feedback below naming the premise you prefer, then apply it.")));
  // render state from `studio status --json`
  const statusEl = h("div");
  left.append(statusEl);
  api(`/api/projects/${encodeURIComponent(slug)}/status`).then((st) => {
    if (!st.available || st.error || !st.chapters) return;
    const stale = st.chapters.filter((c) => c.render !== "cached");
    const sc = st.scripts || {};
    put(statusEl, h("section", { style: { marginTop: "22px" } },
      h("h2", null, "Render state", h("span", { class: "muted small", style: { fontFamily: "var(--mono)", fontWeight: 400, marginLeft: "10px" } }, st.up_to_date ? "up to date" : stale.length ? `${stale.length} of ${st.chapters.length} chapters will re-render` : "assembly only")),
      st.needs_trust ? h("div", { class: "note warn-note" }, h("b", null, "Contains scripts — not allowed yet. "),
        `${[sc.html_js ? `${sc.html_js} HTML/JS scene${sc.html_js > 1 ? "s" : ""}` : null, sc.manim_code ? `${sc.manim_code} Manim scene${sc.manim_code > 1 ? "s" : ""}` : null].filter(Boolean).join(" and ")} won't run until you allow them. Look at exactly what they do first; nothing runs unless you confirm.`,
        h("div", { style: { marginTop: "10px" } }, h("button", { class: "btn", type: "button", onclick: () => reviewScripts(slug, () => route()) }, "Review and allow scripts…"))) :
        sc.trusted ? h("p", { class: "small muted" }, "Scripts in this project are allowed (until the video's spec changes). ",
          h("button", { class: "linkish", style: { display: "inline" }, type: "button", onclick: async () => { try { await api(`/api/projects/${encodeURIComponent(slug)}/untrust`, { body: {} }); toast("Scripts are no longer allowed"); route(); } catch (e) { fail(e); } } }, "Stop allowing them")) : null,
      h("table", { class: "t" }, h("thead", null, h("tr", null, h("th", null, "#"), h("th", null, "Chapter"), h("th", null, "Start"), h("th", { class: "num" }, "Units"), h("th", null, "Render"))),
        h("tbody", null, st.chapters.map((c) => h("tr", null, h("td", { class: "mono" }, c.n), h("td", null, c.title || "—"), h("td", { class: "mono" }, c.start), h("td", { class: "num mono" }, c.units || ""),
          h("td", null, h("span", { class: "badge " + (c.render === "cached" ? "ok" : "warn") }, c.render === "cached" ? "cached" : "will re-render")))))),
      h("p", { class: "tiny muted" }, [`narration ${st.tts ? `${st.tts.cached}/${st.tts.phrases} phrases cached` : "—"}`, `timeline ${st.timeline}`, `music ${st.music}`, `video ${st.video}`].join(" · "))));
  }).catch(() => {});
  // QA stills and per-chapter contact sheets
  if ((p.stills || []).length) {
    const sheets = p.stills.filter((x) => x.sheet), singles = p.stills.filter((x) => !x.sheet);
    left.append(h("details", { class: "qa", style: { marginTop: "22px" } }, h("summary", null, `QA frames — ${sheets.length ? sheets.length + " contact sheet" + (sheets.length > 1 ? "s" : "") + ", " : ""}${singles.length} sampled stills`),
      h("div", { class: "stills" + (p.format === "vertical" ? " vertical" : "") }, [...sheets, ...singles].map((x) => h("a", { href: x.url, target: "_blank", rel: "noopener", title: x.label }, h("img", { src: x.url, alt: x.label, loading: "lazy" }))))));
  }
  if (p.qa) left.append(h("details", { class: "qa", style: { marginTop: "22px" } }, h("summary", null, "QA report"), h("pre", null, p.qa)));
  // the staged story pipeline's script read-through and critic verdict (readthrough.txt / critic.json)
  const story = p.story || {};
  if (story.readthrough) left.append(h("details", { class: "qa", style: { marginTop: "22px" } }, h("summary", null, "Script read-through"), h("pre", null, story.readthrough)));
  if (story.critic) {
    const c = story.critic;
    left.append(h("details", { class: "qa", style: { marginTop: "22px" } },
      h("summary", null, `Story critic — picked draft ${c.picked_round != null ? c.picked_round : "?"} of ${c.rounds || 0}` + (c.score != null ? ` · score ${c.score}` : "") + (c.remaining && c.remaining.length ? ` · ${c.remaining.length} open note${c.remaining.length > 1 ? "s" : ""}` : "")),
      c.scores ? h("p", { class: "small" }, Object.entries(c.scores).map(([k, v]) => `${k.replace(/_/g, " ")} ${v}`).join(" · ")) : null,
      (c.notes || []).length ? h("ul", { class: "small" }, c.notes.map((n) => h("li", null, n))) : null,
      (c.remaining || []).length ? h("ul", { class: "small" }, c.remaining.map((r) => h("li", null, (r.n != null ? `shot ${r.n}` : "") + (r.code ? ` [${r.code}] ` : " ") + r.msg))) : h("p", { class: "small muted" }, "No open notes."),
      story.critic_url ? h("p", { class: "tiny" }, h("a", { href: story.critic_url, target: "_blank", rel: "noopener" }, "critic.json")) : null));
  }
  function seek(t) { if (video) { video.currentTime = t; video.play().catch(() => {}); } }
  function currentChapter(t) { let c = null; for (const x of p.chapters || []) if (x.t <= t) c = x; return c; }
  if (video) video.addEventListener("timeupdate", () => {
    const c = currentChapter(video.currentTime);
    $$("li", chapList).forEach((li) => li.classList.toggle("cur", c && +li.dataset.t === c.t));
    noteBtnLabel();
  });

  // feedback
  const fb = { rating: null, tags: [], text: "", notes: [], apply_now: false };
  const notesEl = h("ul", { class: "tnotes" });
  const noteBtn = h("button", { class: "btn", type: "button", disabled: !video, onclick: () => addNote() });
  function noteBtnLabel() { put(noteBtn, `Note at ${fmtT(video ? video.currentTime : 0)}`, h("kbd", null, "M")); }
  noteBtnLabel();
  function addNote() {
    if (!video) return;
    const t = video.currentTime, c = currentChapter(t);
    video.pause();
    fb.notes.push({ t, chapter: c ? c.title : "", text: "" });
    drawNotes();
    const inputs = $$("input", notesEl); inputs[inputs.length - 1].focus();
  }
  function drawNotes() {
    put(notesEl, ...fb.notes.map((n, i) => h("li", null,
      h("span", { class: "ts", title: n.chapter, onclick: () => seek(n.t) }, fmtT(n.t)),
      h("input", { type: "text", value: n.text, placeholder: n.chapter ? `About “${n.chapter}”…` : "What should change here?", "aria-label": "Note at " + fmtT(n.t), oninput: (e) => (n.text = e.target.value),
        onkeydown: (e) => { if (e.key === "Enter") { e.preventDefault(); e.target.blur(); video && video.play().catch(() => {}); } } }),
      h("button", { class: "btn ghost icon-btn", type: "button", "aria-label": "Remove note", onclick: () => { fb.notes.splice(i, 1); drawNotes(); } }, "×"))));
  }
  const stars = h("div", { class: "stars", role: "group", "aria-label": "Rating" }, [1, 2, 3, 4, 5].map((n) => h("button", { type: "button", "aria-pressed": "false", "aria-label": `${n} of 5`, onclick: (e) => {
    fb.rating = fb.rating === n ? null : n; $$("button", stars).forEach((b, i) => b.setAttribute("aria-pressed", String(i + 1 === fb.rating)));
  } }, n)));
  const revInstalled = has("revise");
  const fbResult = h("div");
  const submit = h("button", { class: "btn primary", type: "button", onclick: sendFeedback }, "Submit feedback");
  right.append(h("section", { class: "panel" },
    h("h2", null, "Feedback"),
    h("p", { class: "small muted", style: { marginTop: "-6px" } }, "Stored as lessons the local model and Claude read before every future video. ", h("a", { href: "#/learned" }, "See what it has learned →")),
    h("div", { class: "field" }, h("label", { class: "f" }, "Rating"), stars),
    h("div", { class: "field" }, h("label", { class: "f" }, "Quick tags"), chips(p.mode === "short" || p.format === "vertical" ? SHORT_FB_TAGS : LESSON_FB_TAGS, [], (v) => (fb.tags = v))),
    h("div", { class: "field" }, h("label", { class: "f" }, "In your words"), h("textarea", { rows: 3, placeholder: "What worked, what didn't, what to do differently next time.", oninput: (e) => (fb.text = e.target.value) })),
    h("div", { class: "field" }, h("label", { class: "f" }, "Timestamped notes ", h("span", { class: "muted" }, "— pause anywhere and press M")), noteBtn, notesEl),
    h("label", { class: "toggle small", style: { marginBottom: "12px", display: "flex" } }, h("input", { type: "checkbox", disabled: !revInstalled, onchange: (e) => (fb.apply_now = e.target.checked) }),
      revInstalled ? "Also revise this video now with this feedback" : h("span", { class: "muted" }, "Apply to this video now — revising isn't set up yet (System → Run check)")),
    submit, fbResult));
  async function sendFeedback() {
    submit.disabled = true;
    try {
      const r = await api(`/api/projects/${encodeURIComponent(slug)}/feedback`, { body: fb });
      put(fbResult, h("div", { class: "note info", style: { marginTop: "12px" } },
        h("b", null, "Saved. "), r.via === "studio feedback" ? (r.job ? h("span", null, fb.apply_now ? "The studio is turning it into lessons and revising this video — " : "The studio is turning it into lessons for future videos — ", h("a", { href: "#/job/" + r.job.id }, "follow the job →")) : "The studio processed it.") :
          r.lessons_added && r.lessons_added.length ? `${r.lessons_added.length} lesson${r.lessons_added.length > 1 ? "s" : ""} stored for future ${MODE_LABEL[p.mode]} videos.` : "Kept with the project.",
        r.revise_job ? h("div", null, h("a", { href: "#/job/" + r.revise_job.id }, "Revision started →")) : null,
        r.revise_error ? h("div", { style: { color: "var(--bad)" } }, r.revise_error) : null,
        r.output ? h("pre", { class: "mono tiny", style: { whiteSpace: "pre-wrap" } }, r.output.slice(-800)) : null));
      toast("Feedback saved");
    } catch (e) { fail(e); } finally { submit.disabled = false; }
  }
  if (revInstalled) {
    const rv = h("textarea", { rows: 2, placeholder: "e.g. Slow down chapter 3 and add a worked example of tree recursion." });
    right.append(h("section", { class: "panel" }, h("h2", null, "Revise this video"), rv, h("div", { class: "row", style: { marginTop: "8px" } },
      h("button", { class: "btn", type: "button", onclick: async () => { try { const j = await api(`/api/projects/${encodeURIComponent(slug)}/revise`, { body: { text: rv.value } }); location.hash = "#/job/" + j.id; } catch (e) { fail(e); } } }, "Start revision"))));
  }
  if (p.music) right.append(musicPanel(slug, p));
  right.append(h("section", { class: "panel" }, h("h2", null, "Files"), p.files.length ? h("ul", { class: "files" }, p.files.map((f) => h("li", null,
    h("a", { href: f.url + (f.url.startsWith("/files/") ? "?dl=1" : ""), download: "" }, f.label), h("span", { class: "sz" }, f.size != null ? fmtBytes(f.size) : "zip")))) : h("p", { class: "muted small" }, "Nothing rendered yet.")));
  if ((p.feedback || []).length) right.append(h("section", { class: "panel" }, h("h2", null, "Earlier feedback"), p.feedback.slice().reverse().map((f) => h("div", { class: "small", style: { borderBottom: "1px solid var(--line)", padding: "6px 0" } },
    h("span", { class: "mono muted" }, (f.created || "").replace("T", " ").slice(0, 16)), " ", f.rating ? `${f.rating}/5 · ` : "", (f.tags || []).join(", "), f.text ? h("div", null, f.text) : null,
    (f.notes || []).length ? h("div", { class: "muted" }, `${f.notes.length} timestamped note${f.notes.length > 1 ? "s" : ""}`) : null))));
  if ((p.jobs || []).length) right.append(h("section", { class: "panel" }, h("h2", null, "Jobs"), p.jobs.map((j) => h("a", { href: "#/job/" + j.id, class: "small", style: { display: "flex", gap: "8px", padding: "4px 0", textDecoration: "none" } },
    h("span", { class: "badge " + ({ done: "ok", running: "run", failed: "bad", interrupted: "warn" }[j.status] || "") }, j.status), h("span", null, j.title), h("span", { class: "muted", style: { marginLeft: "auto" } }, ago(j.created))))));

  async function rerender() { try { const j = await api(`/api/projects/${encodeURIComponent(slug)}/rerender`, { body: {} }); location.hash = "#/job/" + j.id; } catch (e) { fail(e); } }
  async function trash() {
    const ok = await confirmDlg({ title: "Move this project to the Trash?", body: h("span", null, "The whole folder ", h("code", null, p.slug), " — video, sources, narration — goes to the macOS Trash. You can restore it from there."), ok: "Move to Trash", danger: true, typeToConfirm: p.slug });
    if (!ok) return;
    try { await api(`/api/projects/${encodeURIComponent(slug)}/trash`, { body: { confirm: p.slug } }); toast("Moved to Trash"); location.hash = "#/library"; } catch (e) { fail(e); }
  }
  const key = (e) => {
    if (isTyping(e) || !video) return;
    if (e.key === "m" || e.key === "M") { e.preventDefault(); addNote(); }
    else if (e.key === " " && document.activeElement !== video) { e.preventDefault(); video.paused ? video.play() : video.pause(); }
    else if (e.key === "ArrowRight" && document.activeElement !== video) video.currentTime += 5;
    else if (e.key === "ArrowLeft" && document.activeElement !== video) video.currentTime -= 5;
  };
  document.addEventListener("keydown", key);
  onLeave(() => { document.removeEventListener("keydown", key); video && video.pause(); });
  return page;
}

/** Project page: what the video plays now, and "Change music" (`studio music set`: music -> mix -> QA, no re-render). */
function musicPanel(slug, p) {
  const m = p.music;
  const box = h("section", { class: "panel" }, h("h2", null, "Music"));
  box.append(h("p", { class: "small", style: { marginTop: "-6px" } }, m.off ? "No music." : m.track ? `Plays ${m.track}.` : `Plays ${m.describe}.`,
    m.credit ? h("span", { class: "muted" }, " " + m.credit) : null));
  if (!m.can_change) { box.append(h("p", { class: "small muted", style: { marginBottom: 0 } }, "Render the video first; then the music can be swapped here without re-rendering the picture.")); return box; }
  const ctl = h("div");
  box.append(ctl);
  ensureMusic().then((M) => {
    const opts = [["none", "No music"]];
    if (M.moods.some((x) => x.tracks.length)) opts.push(...musicOptions(M, m.style_key, false).filter(([v]) => v !== "none").map(([v, l]) => [v === "auto" ? "mood:auto" : "track:" + v, v === "auto" ? "Library — auto pick" : "Library — " + l]));
    if (!m.style_key) opts.push(...(M.engine_moods || []).filter((x) => x !== "sting").map((x) => ["mood:" + x, "Synth bed — " + x]));
    let val = m.off ? "none" : m.track ? "track:" + m.track : opts[1] ? opts[1][0] : "none";
    const sel = selectEl(opts, val, (v) => (val = v), { "aria-label": "New music" });
    const go = h("button", { class: "btn", type: "button", disabled: p.status === "rendering", onclick: async () => {
      const body = val === "none" ? { none: true } : val.startsWith("track:") ? { track: val.slice(6) } : val === "mood:auto" ? { track: "auto" } : { mood: val.slice(5) };
      go.disabled = true;
      try { const j = await api(`/api/projects/${encodeURIComponent(slug)}/music`, { body }); toast("Changing the music — the picture is reused"); location.hash = "#/job/" + j.id; } catch (e) { fail(e); go.disabled = false; }
    } }, "Change music");
    put(ctl, h("div", { class: "voice-line" }, musicPlayBtn(() => (val.startsWith("track:") ? val.slice(6) : null), "Play the selected track"), sel),
      h("div", { class: "row", style: { marginTop: "8px" } }, go, h("span", { class: "tiny muted" }, "Re-mixes only: about 10–20 s. ", h("a", { href: "#/music" }, "All tracks →"))));
  }).catch(() => put(ctl, h("p", { class: "small muted" }, "The music library couldn't be read.")));
  return box;
}

/* ================================================================== 03 DESIGNS */
async function pageDesigns() {
  const page = h("div", { class: "page", "data-title": "Designs" });
  const themes = S.catalog.themes;
  const st = { format: "landscape", sel: null, opts: { accent: "", bg: "", font: "", captionStyle: "" } };
  page.append(pageHead("08 — Designs", "Designs", "Every frame here was rendered by the engine from a sample lesson — what you see is what renders.",
    seg([["landscape", "Landscape"], ["vertical", "Vertical"]], st.format, (v) => { st.format = v; refreshAll(); }, "Format")));
  if (S.catalog.source !== "catalog.json") page.append(h("p", { class: "small muted", style: { marginTop: "-14px" } }, "Theme list from spec.md — the engine catalog will replace it when it's installed."));
  const detail = h("div"), grid = h("div", { class: "tgrid" });
  page.append(detail, grid);
  const cards = {};
  let timer;
  async function fetchFrames(name, opts = {}, render = true) {
    const q = new URLSearchParams({ theme: name, format: st.format, render: render ? "1" : "0" });
    for (const [k, v] of Object.entries(opts)) if (v) q.set(k, v);
    return api("/api/themes/frames?" + q);
  }
  function card(t) {
    const el = h("div", { class: "tcard", tabindex: "0", role: "button", "aria-label": `Theme ${t.name}`, onclick: () => select(t.name), onkeydown: (e) => (e.key === "Enter" || e.key === " ") && (e.preventDefault(), select(t.name)) });
    cards[t.name] = el;
    return el;
  }
  function paintCard(t, d) {
    const el = cards[t.name];
    const fr = d.frames || [];
    const status = ["queued", "rendering"].includes(d.status) ? (d.status === "queued" ? "Queued — rendering a real sample" : "Rendering through the engine…") : d.status === "error" ? "Couldn't render: " + (d.error || "").slice(-140) : null;
    put(el, 
      h("div", { class: "hero", style: st.format === "vertical" ? { aspectRatio: "9/16", maxHeight: "420px", margin: "0 auto" } : null },
        fr[0] ? h("img", { src: fr[0] + (d.stale ? "" : ""), alt: `${t.name} title frame` }) : null,
        status ? h("div", { class: "rendering" + (fr[0] ? " over" : "") }, status) : null),
      st.format === "landscape" ? h("div", { class: "strip" }, [1, 2, 3].map((i) => fr[i] ? h("img", { src: fr[i], alt: "", loading: "lazy" }) : h("span"))) : null,
      h("div", { class: "tt" }, h("b", null, t.name), h("span", null, t.look || ""), d.stale ? h("span", { class: "badge warn" }, "updating") : null));
    el.setAttribute("aria-selected", String(st.sel === t.name));
  }
  async function refreshAll() {
    clearTimeout(timer);
    grid.style.gridTemplateColumns = st.format === "vertical" ? "repeat(auto-fill, minmax(220px, 1fr))" : "";
    let pending = false;
    for (const t of themes) {
      if (!cards[t.name]) grid.append(card(t));
      try { const d = await fetchFrames(t.name); paintCard(t, d); if (["queued", "rendering"].includes(d.status)) pending = true; } catch (e) { /* */ }
    }
    if (st.sel) drawDetail();
    if (pending && document.contains(grid)) timer = setTimeout(refreshAll, 3000);
  }
  function select(name) { st.sel = name; st.opts = { accent: "", bg: "", font: "", captionStyle: "" }; themes.forEach((t) => cards[t.name] && cards[t.name].setAttribute("aria-selected", String(t.name === name))); drawDetail(); detail.scrollIntoView({ behavior: "smooth", block: "start" }); }
  let dtimer;
  async function drawDetail(render = false) {
    clearTimeout(dtimer);
    if (!st.sel) return detail.replaceChildren();
    const t = themes.find((x) => x.name === st.sel);
    const d = await fetchFrames(st.sel, st.opts, render || !Object.values(st.opts).some(Boolean));
    const custom = Object.values(st.opts).some(Boolean);
    const frames = h("div", { class: "tframes" + (st.format === "vertical" ? " vertical" : "") }, d.frames.length ? d.frames.map((f) => h("img", { src: f, alt: "" })) :
      h("div", { class: "empty", style: { gridColumn: "1/-1" } }, ["queued", "rendering"].includes(d.status) ? "Rendering these options through the engine…" : d.status === "error" ? d.error : custom ? "Press “Render preview” to see these options." : "…"));
    const accent = h("input", { type: "color", value: st.opts.accent || "#b93d1c", "aria-label": "Accent colour", oninput: (e) => (st.opts.accent = e.target.value) });
    const typeSel = selectEl(MODES.map((m) => [m.id, m.label]), st.format === "vertical" ? "short" : "explainer", () => {}, { "aria-label": "Preset to update" });
    put(detail, h("section", { class: "panel", style: { marginBottom: "30px" } },
      h("div", { class: "tdetail" },
        h("div", null, h("h2", null, `${t.name}`, h("span", { class: "muted small", style: { fontFamily: "var(--sans)", fontWeight: 400, marginLeft: "10px" } }, t.look || "")), frames),
        h("div", null,
          h("div", { class: "field" }, h("label", { class: "f" }, "Accent colour"), h("div", { class: "row" }, accent, h("button", { class: "btn ghost", type: "button", onclick: () => { st.opts.accent = ""; drawDetail(); } }, "Theme default"))),
          h("div", { class: "field" }, h("label", { class: "f" }, "Background"), selectEl(S.catalog.backgrounds.map((b) => [b, b ? cap(b) : "Theme default"]), st.opts.bg, (v) => (st.opts.bg = v), { "aria-label": "Background" })),
          h("div", { class: "field" }, h("label", { class: "f" }, "Display type"), selectEl(S.catalog.fonts.map((f) => [f.id, f.label]), st.opts.font, (v) => (st.opts.font = v), { "aria-label": "Display font" })),
          h("div", { class: "field" }, h("label", { class: "f" }, "Captions"), selectEl([["", "Theme default"], ...captionOptions()], st.opts.captionStyle, (v) => (st.opts.captionStyle = v), { "aria-label": "Caption style" })),
          h("button", { class: "btn primary", type: "button", onclick: () => drawDetail(true) }, "Render preview"),
          h("hr", { class: "rule" }),
          h("label", { class: "f" }, "Use this look as the preset for"), h("div", { class: "row" }, typeSel, h("button", { class: "btn accent", type: "button", onclick: async () => {
            const pr = { theme: st.sel, accent: st.opts.accent, bg: st.opts.bg, font: st.opts.font, caption_style: st.opts.captionStyle };
            try { S.prefs = await api("/api/prefs", { body: { presets: { [typeSel.value]: pr } } }); toast(`${MODE_LABEL[typeSel.value]} preset now uses ${st.sel}`); } catch (e) { fail(e); }
          } }, "Save"))))));
    if (["queued", "rendering"].includes(d.status) && document.contains(detail)) dtimer = setTimeout(() => drawDetail(true), 2500);
  }
  onLeave(() => { clearTimeout(timer); clearTimeout(dtimer); });
  refreshAll();
  return page;
}

/* ================================================================== 04 VOICES */
async function pageVoices() {
  await ensureVoices();
  const V = S.voices;
  const page = h("div", { class: "page", "data-title": "Voices" });
  page.append(pageHead("09 — Voices", "Voices", "Every Kokoro voice, running locally. Press play to hear it say your sentence — samples are synthesized once by the engine and cached."));
  if (!V.kokoro_installed) page.append(h("div", { class: "note", style: { marginBottom: "18px" } }, "The Kokoro voice model isn't on this Mac, so samples can't play. It comes with the Video Studio installer; open System and click Run check for details."));
  const st = { text: "", speed: 1.0 };
  const defaults = new Set(Object.values((S.prefs && S.prefs.presets) || {}).map((p) => p.voice));
  const spd = h("span", { class: "mono muted" }, "1.00×");
  page.append(h("div", { class: "vtools" },
    h("div", null, h("label", { class: "f" }, "Sample sentence ", h("span", { class: "muted" }, "(optional — up to 400 characters)")),
      h("input", { type: "text", maxlength: 400, placeholder: "Here is the idea in one sentence: small, steady steps downhill will find the bottom of the valley.", oninput: (e) => (st.text = e.target.value) })),
    h("div", null, h("label", { class: "f" }, "Speed ", spd), h("input", { type: "range", min: 0.8, max: 1.3, step: 0.01, value: 1, "aria-label": "Speed", oninput: (e) => { st.speed = +e.target.value; spd.textContent = st.speed.toFixed(2) + "×"; } }))));
  const row = (v) => h("div", { class: "vrow" + (defaults.has(v.id) ? " def" : "") },
    playBtn(() => [v.id, st.speed, st.text], "Play " + v.id),
    h("div", null, h("div", null, h("span", { class: "vn" }, v.name || v.id), " ", h("span", { class: "vi" }, v.id)), v.character || v.good_for ? h("div", { class: "vc" }, [v.character, v.good_for].filter(Boolean).join(" — ")) : null),
    h("button", { class: "btn ghost", type: "button", onclick: () => useVoice(v.id, st.speed) }, "Use…"));
  const presets = V.presets || [];
  // natural local engine (Qwen3-TTS): read-only install status, and the "prefer natural" style default
  const nat = V.natural || { installed: false, reason: "unknown" };
  const ENG = { kokoro: "Local · Kokoro", qwen: "Local · Qwen3-TTS", phonon: "Local · Phonon" };
  if (presets.some((p) => p.engine === "qwen")) page.append(h("section", { class: "vgroup" }, h("h3", null, "Natural voices (Qwen3-TTS, local)"),
    h("div", { class: "panel" },
      h("p", { class: "small", style: { marginTop: 0 } }, nat.installed ? "Installed — runs on this Mac, free, no network. About 6× slower than Kokoro."
        : `Not available on this Mac yet (${String(nat.reason || "not installed").replace(/\s*\((?:run|see|install)[^)]*\)/gi, "").replace(/`[^`]*`/g, "").trim()}). The natural-… presets use their Kokoro fallback meanwhile.`),
      h("label", { class: "toggle" }, h("input", { type: "checkbox", checked: !!nat.prefer, disabled: !nat.installed, onchange: async (e) => {
        try { S.prefs = await api("/api/prefs", { body: { defaults: { voice_natural: e.target.checked } } }); nat.prefer = e.target.checked; toast(e.target.checked ? "Shorts styles will use natural voices" : "Shorts styles will use Kokoro voices"); } catch (err) { fail(err); } } }),
        " Use natural voices as the shorts-style defaults ", h("span", { class: "muted small" }, "(off = Kokoro presets)")))));
  if (presets.length) page.append(h("section", { class: "vgroup" }, h("h3", null, "Voice presets"),
    h("p", { class: "small muted", style: { marginTop: 0 } }, "Named roles from the engine (voice, pace, pitch and pauses together), played exactly as a video renders them — the speed slider doesn't apply. A spec can say \"voice\": \"<preset>\"."),
    h("div", { class: "vlist" }, presets.map((p) => h("div", { class: "vrow" + (defaults.has(p.id) ? " def" : "") },
      p.engine === "kokoro" || p.engine === "qwen" ? playBtn(() => [p.id, 1.0, st.text], "Play " + p.id) : h("span", { class: "muted small", title: `${p.engine} engine — no sample here` }, "—"),
      h("div", null, h("div", null, h("span", { class: "vn" }, p.id), " ", h("span", { class: "badge" }, ENG[p.engine] || p.engine), " ",
        h("span", { class: "vi" }, [p.engine === "kokoro" ? p.voice : null, p.grade ? "grade " + p.grade : null,
          p.engine === "qwen" && !nat.installed && p.fallback ? "plays its Kokoro fallback " + p.fallback : null].filter(Boolean).join(" · "))),
        p.about ? h("div", { class: "vc" }, p.about) : null),
      h("button", { class: "btn ghost", type: "button", onclick: () => useVoice(p.id, p.speed || 1.0) }, "Use…"))))));
  const featured = V.kokoro.filter((v) => v.featured);
  if (featured.length) page.append(h("section", { class: "vgroup" }, h("h3", null, "Recommended for narration"), h("div", { class: "vlist" }, featured.map(row))));
  // blend
  const opts = V.kokoro.filter((v) => v.english !== false).map((v) => [v.id, v.id]);
  const bl = { a: "am_michael", b: "bm_george" };
  page.append(h("section", { class: "vgroup" }, h("h3", null, "Blend two voices"), h("div", { class: "panel" }, h("div", { class: "row" },
    playBtn(() => [`${bl.a}+${bl.b}`, st.speed, st.text], "Play blend"),
    h("div", { style: { width: "200px" } }, selectEl(opts, bl.a, (v) => (bl.a = v), { "aria-label": "First voice" })), h("span", { class: "mono" }, "+"),
    h("div", { style: { width: "200px" } }, selectEl(opts, bl.b, (v) => (bl.b = v), { "aria-label": "Second voice" })),
    h("span", { class: "small muted" }, "an even 50 / 50 mix"),
    h("button", { class: "btn", type: "button", style: { marginLeft: "auto" }, onclick: () => useVoice(`${bl.a}+${bl.b}`, st.speed) }, "Use…")))));
  // cast helper: two or three voices for skits, saved to the Short preset
  const saved = ((S.prefs.presets || {}).short || {}).cast || [];
  const cast = saved.length > 1 ? [...saved] : ["am_puck", "af_bella"];
  const LINES = ["Okay. Nobody panic.", "I am extremely calm. This is my calm voice.", "Why is everyone looking at me?"];
  const castBox = h("div", { class: "cast" });
  const drawCast = () => put(castBox, cast.map((v, i) => h("span", { class: "slot" }, h("b", null, String.fromCharCode(65 + i)),
      playBtn(() => [v, st.speed, st.text || LINES[i]], `Play character ${String.fromCharCode(65 + i)}`),
      h("div", { style: { width: "150px" } }, selectEl(opts, v, (x) => (cast[i] = x), { "aria-label": `Voice for character ${String.fromCharCode(65 + i)}` })),
      cast.length > 2 ? h("button", { class: "btn ghost icon-btn", type: "button", "aria-label": "Remove character", onclick: () => { cast.splice(i, 1); drawCast(); } }, "×") : null)),
    cast.length < 3 ? h("button", { class: "btn ghost", type: "button", onclick: () => { cast.push("bm_lewis"); drawCast(); } }, "+ Third character") : null);
  drawCast();
  page.append(h("section", { class: "vgroup" }, h("h3", null, "Cast for skits"), h("div", { class: "panel" },
    h("p", { class: "small muted", style: { marginTop: 0 } }, "Pick contrasting voices for two- and three-character Shorts (low-poly skits, duo explainers). Character A narrates when there's a narrator."),
    castBox,
    h("div", { class: "row", style: { marginTop: "12px" } },
      h("button", { class: "btn primary", type: "button", onclick: async () => {
        try { S.prefs = await api("/api/prefs", { body: { presets: { short: { cast: [...cast] } } } }); toast("Cast saved to the Short preset"); } catch (e) { fail(e); }
      } }, "Save cast to Short preset"),
      saved.length > 1 ? h("button", { class: "btn ghost", type: "button", onclick: async () => {
        try { S.prefs = await api("/api/prefs", { body: { presets: { short: { cast: [] } } } }); toast("Cast cleared"); route(); } catch (e) { fail(e); }
      } }, "Clear cast") : null,
      h("span", { class: "small muted" }, saved.length > 1 ? "Saved: " + saved.join(", ") : "Not saved yet")))));
  const groups = {};
  for (const v of V.kokoro) (groups[v.lang] = groups[v.lang] || []).push(v);
  const order = Object.keys(groups).sort((a, b) => (b.includes("English") - a.includes("English")) || a.localeCompare(b));
  for (const g of order) page.append(h("section", { class: "vgroup" }, h("h3", null, g, g.includes("English") ? null : h("span", { style: { textTransform: "none", letterSpacing: 0, fontWeight: 400 } }, " — reads English text with an accent")), h("div", { class: "vlist" }, groups[g].map(row))));
  page.append(h("section", { class: "vgroup" }, h("h3", null, "Premium voices (optional)"), V.premium.length ? h("div", { class: "vlist" }, V.premium.map((p) => h("div", { class: "vrow" }, h("span"), h("div", null, h("div", { class: "vn" }, p.label), h("div", { class: "vc" }, p.note + " — picked up automatically, never stored by the app")), h("span")))) :
    h("p", { class: "small muted" }, "None configured. Kokoro is free, local and needs nothing else. Premium voices (ElevenLabs, OpenAI) aren't set up from the app.")));
  function useVoice(id, speed) {
    const d = $("#dlg");
    const checks = MODES.map((m) => h("label", { class: "toggle", style: { display: "flex", padding: "3px 0" } }, h("input", { type: "checkbox", value: m.id }), m.label, h("span", { class: "muted small" }, " — now " + ((S.prefs.presets[m.id] || {}).voice || "—"))));
    put(d, h("h2", null, `Use ${id}`), h("p", { class: "small muted" }, `At ${speed.toFixed(2)}× speed. Pick the video types whose preset should use it.`), checks,
      h("div", { class: "acts" }, h("button", { class: "btn", type: "button", onclick: () => d.close() }, "Cancel"), h("button", { class: "btn primary", type: "button", onclick: async () => {
        const sel = checks.map((c) => $("input", c)).filter((i) => i.checked).map((i) => i.value);
        if (!sel.length) return d.close();
        try { S.prefs = await api("/api/prefs", { body: { presets: Object.fromEntries(sel.map((m) => [m, { voice: id, speed }])) } }); toast(`Saved to ${sel.length} preset${sel.length > 1 ? "s" : ""}`); } catch (e) { fail(e); }
        d.close();
      } }, "Save")));
    d.showModal();
  }
  return page;
}

/* ================================================================== MUSIC */
async function pageMusic() {
  const M = await ensureMusic(true);
  const page = h("div", { class: "page", "data-title": "Music" });
  page.append(pageHead("10 — Music", "Music", "The music library behind the cutscene shorts (met-me and the PS2 cutscene monologue): original synth beds and CC0 tracks, slowed + reverb. Press play for a 25 s preview."));
  const total = M.moods.reduce((n, m) => n + m.tracks.length, 0);
  if (!total) {
    page.append(h("div", { class: "empty" }, h("p", { style: { marginTop: 0 } }, "The music library is empty, so cutscene shorts use the built-in synth bed."),
      h("div", { class: "row", style: { marginTop: "10px" } }, h("button", { class: "btn primary", type: "button", onclick: async () => {
        try { const j = await api("/api/music/build", { body: {} }); toast("Building original beds — a few minutes"); location.hash = "#/job/" + j.id; } catch (e) { fail(e); } } }, "Build original beds"),
        h("span", { class: "small muted" }, "Made on this Mac from scratch (no download), about 2–5 minutes."))));
    return page;
  }
  // per-style defaults (prefs.json music.default)
  const defBox = h("div", { class: "row", style: { gap: "18px", flexWrap: "wrap" } });
  const drawDefaults = () => put(defBox, M.styles.map((st) => {
    const cur = (M.defaults || {})[st.id] || "auto";
    return h("div", { class: "field", style: { minWidth: "280px", flex: "1", margin: 0 } }, h("label", { class: "f" }, st.name),
      h("div", { class: "voice-line" }, musicPlayBtn(() => (M.defaults || {})[st.id], "Play the default for " + st.name),
        selectEl(musicOptions(M, st.id, false), cur, (v) => setDefault(st.id, v), { "aria-label": "Default music for " + st.name })));
  }));
  async function setDefault(style, track) {
    try { const r = await api("/api/music/default", { body: { style, track } }); M.defaults = r.defaults; S.music = M; toast(`Default for ${style}: ${track === "auto" ? "auto pick" : track === "none" ? "no music" : track}`); drawDefaults(); drawLists(); } catch (e) { fail(e); }
  }
  drawDefaults();
  page.append(h("section", { class: "vgroup" }, h("h3", null, "Defaults per style"), h("div", { class: "panel" },
    h("p", { class: "small muted", style: { marginTop: 0 } }, "Used when a new short doesn't pick its own music. Order: the choice on the Shorts form, then this default, then the automatic pick (stable per video). Change a finished video's music from its project page."),
    defBox)));
  const lists = h("div");
  page.append(lists);
  function drawLists() {
    const usedBy = (id) => M.styles.filter((st) => (M.defaults || {})[st.id] === id).map((st) => st.id);
    put(lists, M.moods.map((m) => h("section", { class: "vgroup" },
      h("h3", null, m.id, h("span", { style: { textTransform: "none", letterSpacing: 0, fontWeight: 400 } }, " — " + m.about)),
      m.tracks.length ? h("div", { class: "vlist wide" }, m.tracks.map((t) => h("div", { class: "vrow" + (usedBy(t.id).length ? " def" : "") },
        t.present ? musicPlayBtn(() => t.id, "Play " + t.title) : h("span", { class: "muted small", title: "file missing from the library" }, "—"),
        h("div", null, h("div", null, h("span", { class: "vn" }, t.title), " ", h("span", { class: "badge" }, t.kind), " ", h("span", { class: "vi" }, `${fmtLen(t.duration)} · ${t.id}`)),
          h("div", { class: "vc" }, t.accepted ? t.credit : "Not used: " + ((t.rejected_because || []).join("; ") || "failed the library checks"))),
        t.accepted && t.present ? h("button", { class: "btn ghost", type: "button", title: "Use as the default for a style", onclick: () => useTrack(t) }, "Set as default…") : h("span")))) :
        h("p", { class: "small muted" }, "No tracks in this mood yet."))));
  }
  function useTrack(t) {
    const d = $("#dlg");
    const checks = M.styles.map((st) => h("label", { class: "toggle", style: { display: "flex", padding: "3px 0" } }, h("input", { type: "checkbox", value: st.id, checked: st.mood === t.mood }), st.name,
      h("span", { class: "muted small" }, " — now " + (((M.defaults || {})[st.id]) || "auto"))));
    put(d, h("h2", null, `Use “${t.title}”`), h("p", { class: "small muted" }, `As the default music for these styles (a ${t.mood} track).`), checks,
      h("div", { class: "acts" }, h("button", { class: "btn", type: "button", onclick: () => d.close() }, "Cancel"), h("button", { class: "btn primary", type: "button", onclick: async () => {
        const sel = checks.map((c) => $("input", c)).filter((i) => i.checked).map((i) => i.value);
        d.close();
        for (const st of sel) await setDefault(st, t.id);
      } }, "Save")));
    d.showModal();
  }
  drawLists();
  page.append(h("p", { class: "tiny muted" }, `Library: ${M.library} · credits for published videos: CREDITS.txt there · `,
    h("button", { class: "linkish", style: { display: "inline" }, type: "button", onclick: () => copyPath(M.library, "Library folder path") }, "copy folder path")));
  onLeave(() => { if (curAudio) curAudio.pause(); });
  return page;
}

/* ================================================================== 05 PRESETS */
async function pagePresets(mode) {
  await Promise.all([ensureVoices().catch(() => {}), ensureStyles().catch(() => { S.styles = { short: [], longform: {} }; })]);
  mode = MODE_LABEL[mode] ? mode : "lecture";
  const page = h("div", { class: "page", "data-title": "Presets" });
  page.append(pageHead("11 — Presets", "Presets", "Starting points for every kind of video — the four long-form types and Shorts — saved to ~/VideoStudio/prefs.json. Both the local model and Claude read them before every video."));
  page.append(h("div", { style: { marginBottom: "22px" } }, seg(MODES.map((m) => [m.id, m.label]), mode, (v) => (location.hash = "#/presets/" + v), "Video type")));
  const P = JSON.parse(JSON.stringify(S.prefs.presets[mode] || {}));
  P.theme = themeName(P.theme) || (mode === "short" ? "poster" : "lecture"); P.pacing = legacy(P.pacing, "steady"); P.density = legacy(P.density, "medium");
  const styleField = mode === "short"
    ? h("div", { class: "field" }, h("label", { class: "f" }, "Default style"), selectEl([["", "None — pick it in the Shorts factory"], ...S.styles.short.map((x) => [x.id, (x.family === "entertainment" ? "Cutscene · " : "Educational · ") + x.name])], S.styles.short.some((x) => x.id === P.style) ? P.style : "", (v) => (P.style = v)),
      (P.cast || []).length > 1 ? h("p", { class: "small muted" }, "Cast: " + P.cast.join(", ") + " — ", h("a", { href: "#/voices" }, "edit on Voices")) : h("p", { class: "small muted" }, "Skits with two or three characters: ", h("a", { href: "#/voices" }, "pick a cast on Voices →")))
    : ((S.styles.longform || {})[mode] || []).length ? h("div", { class: "field" }, h("label", { class: "f" }, "Structure"), selectEl([["", "Automatic (fits the length)"], ...S.styles.longform[mode].map((x) => [x.id, x.name + (x.minutes_range ? ` (${x.minutes_range[0]}–${x.minutes_range[1]} min)` : "")])], P.structure || "", (v) => (P.structure = v))) : null;
  const themes = S.catalog.themes.map((t) => [t.name, `${t.name} — ${t.look || ""}`]);
  const spd = h("span", { class: "mono muted" }, (+P.speed || 1).toFixed(2) + "×");
  const lenField = mode === "short"
    ? h("div", null, h("label", { class: "f" }, "Length (seconds)"), h("input", { type: "number", min: 10, max: 180, step: 5, value: P.seconds || 45, oninput: (e) => (P.seconds = +e.target.value) }))
    : h("div", null, h("label", { class: "f" }, "Length"), h("div", { class: "row" }, seg([["auto", "Auto"], ["set", "Minutes"]], String(P.minutes) === "auto" ? "auto" : "set", (v) => { P.minutes = v === "auto" ? "auto" : 10; mins.disabled = v === "auto"; mins.value = v === "auto" ? "" : 10; }, "Length"),
      h("span", null, mins = h("input", { type: "number", min: 5, max: 90, value: String(P.minutes) === "auto" ? "" : P.minutes, disabled: String(P.minutes) === "auto", style: { width: "90px" }, oninput: (e) => (P.minutes = +e.target.value) }))));
  var mins;
  const extra = h("textarea", { rows: 4, placeholder: `Always-on instructions for ${MODE_LABEL[mode]} videos, e.g. “End every chapter with a two-question self-check.”`, oninput: (e) => (P.extra_instructions = e.target.value) });
  extra.value = P.extra_instructions || "";
  page.append(h("div", { class: "panel" },
    h("div", { class: "grid3" },
      h("div", { class: "field" }, h("label", { class: "f" }, "Theme"), selectEl(themes, P.theme, (v) => (P.theme = v))),
      h("div", { class: "field" }, h("label", { class: "f" }, "Voice"), h("div", { class: "voice-line" }, playBtn(() => [P.voice, P.speed]), selectEl(voiceOptions(), P.voice, (v) => (P.voice = v)))),
      h("div", { class: "field" }, h("label", { class: "f" }, "Speed ", spd), h("input", { type: "range", min: 0.8, max: 1.3, step: 0.01, value: P.speed || 1, oninput: (e) => { P.speed = +e.target.value; spd.textContent = P.speed.toFixed(2) + "×"; } })),
      h("div", { class: "field" }, h("label", { class: "f" }, "Music"), selectEl(MOODS.map((m) => [m, cap(m)]), P.music, (v) => (P.music = v))),
      h("div", { class: "field" }, lenField),
      h("div", { class: "field" }, h("label", { class: "f" }, "Captions"), h("div", { class: "row" }, h("label", { class: "toggle" }, h("input", { type: "checkbox", checked: P.captions !== false, onchange: (e) => (P.captions = e.target.checked) }), "On"),
        selectEl([["", "Theme default"], ...captionOptions()], P.caption_style || "", (v) => (P.caption_style = v), { "aria-label": "Caption style", style: { width: "auto" } }))),
      h("div", { class: "field" }, h("label", { class: "f" }, "Depth"), seg(["overview", "standard", "deep"], P.depth || "standard", (v) => (P.depth = v))),
      h("div", { class: "field" }, h("label", { class: "f" }, "Pace"), seg(PACES, P.pacing, (v) => (P.pacing = v))),
      h("div", { class: "field" }, h("label", { class: "f" }, "On-screen text"), seg(DENSITIES, P.density, (v) => (P.density = v))),
      styleField),
    h("div", { class: "field" }, h("label", { class: "f" }, "Favour these visuals"), chips(BIAS, (P.visual_bias || []).filter((v) => BIAS.some((b) => b[0] === v)), (v) => (P.visual_bias = v))),
    h("div", { class: "field" }, h("label", { class: "f" }, "Extra instructions"), extra),
    P.accent || P.bg || P.font ? h("p", { class: "small muted" }, "Design overrides: ", [P.accent && `accent ${P.accent}`, P.bg && `background ${P.bg}`, P.font && "custom display type"].filter(Boolean).join(", "), " — ",
      h("button", { class: "linkish", style: { display: "inline" }, type: "button", onclick: () => { P.accent = P.bg = P.font = ""; toast("Overrides cleared — save to keep"); } }, "clear")) : null,
    h("div", { class: "row" }, h("button", { class: "btn primary", type: "button", onclick: async () => {
      try { S.prefs = await api("/api/prefs", { body: { presets: { [mode]: P } } }); toast(`${MODE_LABEL[mode]} preset saved`); } catch (e) { fail(e); }
    } }, "Save preset"), mode === "short" ? h("a", { class: "btn ghost", href: "#/shorts" }, "Open the Shorts factory →") : h("a", { class: "btn ghost", href: "#/new", onclick: () => { const d = newDraft(); Object.assign(d, { mode }, presetFields(mode)); saveDraft(d); } }, `New ${MODE_LABEL[mode]} with this preset →`))));
  return page;
}

/* ================================================================== 06 LEARNED */
async function pageLearned() {
  const page = h("div", { class: "page", "data-title": "What the studio has learned" });
  page.append(pageHead("07 — Learned", "What the studio has learned", "Every lesson here is read by the local model and by Claude before each video. Edit anything that's wrong; delete what no longer applies."));
  const body = h("div");
  page.append(body);
  async function draw(data) {
    data = data || await api("/api/lessons");
    const groups = {};
    for (const l of data.items) (groups[l.niche] = groups[l.niche] || []).push(l);
    const order = ["global", ...MODES.map((m) => m.id), "engine"];
    const names = Object.keys(groups).sort((a, b) => ((order.indexOf(a) + 1 || 99) - (order.indexOf(b) + 1 || 99)) || a.localeCompare(b));
    const label = (n) => n === "global" ? "Global taste — every video" : n === "engine" ? "Engine — production notes" : (MODE_LABEL[n] || cap(n));
    const add = { niche: "global", text: "" };
    const addTxt = h("input", { type: "text", placeholder: "A concrete, reusable lesson — e.g. “class reviews: end each chapter with a 2-question self-check”", oninput: (e) => (add.text = e.target.value),
      onkeydown: (e) => e.key === "Enter" && addBtn.click() });
    const addBtn = h("button", { class: "btn primary", type: "button", onclick: async () => {
      if (!add.text.trim()) return;
      try { await draw(await api("/api/lessons", { body: add })); toast("Lesson added"); } catch (e) { fail(e); }
    } }, "Add");
    put(body, 
      h("div", { class: "panel", style: { marginBottom: "28px" } }, h("label", { class: "f" }, "Add a lesson"), h("div", { class: "row", style: { flexWrap: "nowrap" } },
        h("div", { style: { width: "200px", flex: "none" } }, selectEl([["global", "Global"], ...MODES.map((m) => [m.id, m.label]), ["engine", "Engine"]], "global", (v) => (add.niche = v), { "aria-label": "Applies to" })), addTxt, addBtn)),
      names.length ? names.map((n) => h("section", { class: "lgroup" }, h("h2", null, label(n), h("span", { class: "muted small", style: { fontFamily: "var(--mono)", fontWeight: 400, marginLeft: "10px" } }, groups[n].length)),
        groups[n].map((l) => lessonRow(l, data.editable)))) : h("div", { class: "empty" }, "No lessons yet. Give feedback on a video and they'll appear here."),
      h("p", { class: "tiny muted" }, "Store: " + data.source));
  }
  function lessonRow(l, editable) {
    const row = h("div", { class: "lesson" });
    const view = () => put(row, h("div", { class: "ld" }, l.date || "—"), h("div", { class: "lt" }, l.text),
      editable ? h("div", { class: "la" },
        h("button", { class: "btn ghost", type: "button", onclick: edit }, "Edit"),
        h("button", { class: "btn ghost danger", type: "button", onclick: del }, "Delete")) : h("span"));
    const edit = () => {
      const ta = h("textarea", { rows: 2 }); ta.value = l.text;
      const save = async () => { try { await draw(await api(`/api/lessons/${l.id}/edit`, { body: { text: ta.value } })); toast("Lesson updated"); } catch (e) { fail(e); } };
      ta.addEventListener("keydown", (e) => { if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) save(); if (e.key === "Escape") { e.stopPropagation(); view(); } });
      put(row, h("div", { class: "ld" }, l.date || "—"), ta, h("div", { class: "la" }, h("button", { class: "btn primary", type: "button", onclick: save }, "Save"), h("button", { class: "btn ghost", type: "button", onclick: view }, "Cancel")));
      ta.focus();
    };
    const del = async () => {
      if (!(await confirmDlg({ title: "Delete this lesson?", body: h("span", null, "“", l.text, "” will no longer be applied to future videos."), ok: "Delete", danger: true }))) return;
      try { await draw(await api(`/api/lessons/${l.id}/delete`, { body: {} })); toast("Lesson deleted"); } catch (e) { fail(e); }
    };
    view();
    return row;
  }
  await draw();
  return page;
}

/* ================================================================== 07 SYSTEM */
// Claude API key: typed once into a password field, sent once by POST to /api/system/key and stored by the engine's
// claude_writer.save_key (mode 600). No endpoint ever returns it; the page only ever shows "…last 4".
function keyPanel(k, w) {
  const f = (w && w.fields) || {};
  const sdk = (f.sdk || "").includes("NOT INSTALLED") ? "not installed in the studio's Python" : f.sdk;
  const msg = h("div");
  const say = (text, bad) => put(msg, h("p", { class: "small", style: { margin: "10px 0 0", color: bad ? "var(--bad)" : null } }, text));
  const inp = h("input", { type: "password", autocomplete: "off", spellcheck: false, placeholder: k.present ? "Paste a new key to replace the saved one" : "sk-ant-…",
    "aria-label": "Claude API key", name: "studio-claude-key", style: { flex: "1 1 260px" } });
  const save = h("button", { class: "btn primary", type: "button", onclick: async () => {
    const v = inp.value.trim();
    if (!v) return say("Paste the key into the field first.", true);
    save.disabled = true;
    try { const r = await api("/api/system/key", { body: { key: v } }); inp.value = ""; toast(`Key saved (…${r.last4})`); route(); }
    catch (e) { inp.value = ""; say(e.message, true); } finally { save.disabled = false; }
  } }, "Save");
  inp.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); save.click(); } });
  const test = h("button", { class: "btn", type: "button", disabled: !k.present, onclick: async () => {
    test.disabled = true; say("Testing…");
    try { const r = await api("/api/system/key/test", { body: {} }); say(r.message, !r.ok); } catch (e) { say(e.message, true); } finally { test.disabled = false; }
  } }, "Test (uses a few tokens)");
  const remove = h("button", { class: "btn danger", type: "button", disabled: !k.present || k.source === "env", onclick: async () => {
    if (!(await confirmDlg({ title: "Remove the saved Claude API key?", body: "The key file is deleted from this Mac. Shorts go back to the local models until you save a key again.", ok: "Remove key", danger: true }))) return;
    try { await api("/api/system/key/remove", { body: {} }); toast("Key removed"); route(); } catch (e) { fail(e); }
  } }, "Remove");
  const budget = h("input", { type: "number", min: 0, max: 10000, step: 1, value: k.budget != null ? k.budget : 40, "aria-label": "Monthly budget in US dollars", style: { width: "110px" } });
  const saveBudget = h("button", { class: "btn", type: "button", onclick: async () => {
    try { const r = await api("/api/system/budget", { body: { usd: budget.value } }); toast(`Monthly budget: $${r.budget.toFixed(2)}`); } catch (e) { fail(e); }
  } }, "Save budget");
  return h("section", { class: "panel", id: "claude-key" },
    h("div", { class: "row", style: { marginBottom: "10px" } }, h("h2", { style: { margin: 0 } }, "Claude API key"),
      h("span", { class: "badge " + (k.present ? "ok" : "warn") }, h("span", { class: "dot " + (k.present ? "ok" : "warn") }),
        k.present ? `key saved (…${k.last4})` + (k.source === "env" ? " · from the environment" : "") : "no key — local models write the stories")),
    h("p", { class: "small muted", style: { marginTop: 0 } }, "With a key, Claude writes the comedy and cartoon shorts and the “Claude (API key)” director works; without one the local models do it. The key is stored only on this Mac (readable by you alone) and is never shown again."),
    k.problem ? h("div", { class: "note", style: { marginBottom: "10px" } }, k.problem,
      k.perm_fixable ? h("div", { style: { marginTop: "8px" } }, h("button", { class: "btn", type: "button", onclick: async () => { try { await api("/api/system/key/fix-permissions", { body: {} }); toast("Permissions fixed"); route(); } catch (e) { fail(e); } } }, "Fix permissions")) : null) : null,
    h("div", { class: "row", style: { flexWrap: "wrap" } }, inp, save, test, remove),
    msg,
    h("div", { class: "row", style: { marginTop: "16px", flexWrap: "wrap" } }, h("label", { class: "f", style: { margin: 0 } }, "Monthly budget (US$)"), budget, saveBudget,
      h("span", { class: "small muted" }, `$${(k.spent || 0).toFixed(2)} used this month · Claude stops and the local models take over when it's reached`)),
    f.model || sdk ? h("table", { class: "t", style: { marginTop: "14px" } }, h("tbody", null,
      f.mode ? h("tr", null, h("th", null, "Writer"), h("td", null, f.mode)) : null,
      f.model ? h("tr", null, h("th", null, "Model"), h("td", null, f.model)) : null,
      f["run cap"] ? h("tr", null, h("th", null, "Per-short cap"), h("td", null, f["run cap"])) : null,
      sdk ? h("tr", null, h("th", null, "Claude library"), h("td", null, sdk)) : null)) : null);
}

/** Review the exact scripts a project would run; allow them only on an explicit click (single-use token from the review). */
async function reviewScripts(slug, after) {
  let r;
  try { r = await api(`/api/projects/${encodeURIComponent(slug)}/trust/review`, { body: {} }); } catch (e) { return fail(e); }
  const d = $("#dlg");
  const ack = h("input", { type: "checkbox", disabled: !r.token });
  const ok = h("button", { class: "btn accent", type: "button", disabled: true }, "Allow these scripts");
  ack.addEventListener("change", () => (ok.disabled = !ack.checked || !r.token));
  ok.onclick = async () => {
    ok.disabled = true;
    try { await api(`/api/projects/${encodeURIComponent(slug)}/trust`, { body: { token: r.token } }); d.close(); toast("Scripts allowed for this version of the video"); after && after(); }
    catch (e) { fail(e); }
  };
  put(d, h("h2", null, "Review the scripts in this project"),
    h("p", { class: "small" }, `${r.scenes.length} scene${r.scenes.length === 1 ? "" : "s"} run code when the video is rendered${r.js ? ` — ${r.js} HTML/JavaScript` : ""}${r.manim ? ` — ${r.manim} Manim (Python)${r.sandbox ? ", run inside the Mac's sandbox" : ", and this Mac has no sandbox for it"}` : ""}. Only allow it if you wrote this or trust where it came from. Allowing covers exactly this version; any change to the video's spec needs a new review.`),
    h("div", { class: "trustlist" }, r.scenes.map((s) => h("details", { class: "qa", open: r.scenes.length <= 2 },
      h("summary", null, `Scene ${s.scene}${s.chapter ? " · " + s.chapter : ""} — ${s.kind}${s.type ? " (" + s.type + ")" : ""}`),
      s.say ? h("p", { class: "tiny muted" }, "Says: “" + s.say + "”") : null,
      s.html ? h("pre", null, s.html) : null,
      h("pre", null, s.code), s.truncated ? h("p", { class: "tiny muted" }, "Shortened here; the full code is in the project's video.json.") : null))),
    r.agent ? h("div", { class: "note" }, "This copy of the app was started by an agent or automation, so allowing scripts is switched off here. Open the app yourself to allow them.") : null,
    h("label", { class: "toggle small", style: { display: "flex", marginTop: "12px" } }, ack, "I have looked at this code and want it to run when this video renders"),
    h("div", { class: "acts" }, h("button", { class: "btn", type: "button", onclick: () => d.close() }, "Cancel"), ok));
  d.showModal();
}

/** Review a large or slow add-on (sizes, what is downloaded or built), then start it as a job only on the confirm click. */
async function addonDialog(which) {
  let r;
  try { r = await api(`/api/system/addons/${which}/review`, { body: {} }); } catch (e) { return fail(e); }
  const yes = await confirmDlg({ title: which === "ailook" ? "Install the AI look?" : "Build the PS2 asset packs?",
    body: h("div", null,
      h("table", { class: "t" }, h("thead", null, h("tr", null, h("th", null, "What"), h("th", null, "Size"), r.what.some((x) => x.where) ? h("th", null, "Goes to") : null)),
        h("tbody", null, r.what.map((x) => h("tr", null, h("td", null, x.what), h("td", null, x.size), x.where ? h("td", { class: "mono tiny" }, x.where) : null)))),
      h("p", { class: "small" }, r.downloads ? `${r.total}. Free space now: ${r.free_gb} GB. ${r.time}. No account, token or payment.` : `Nothing is downloaded. ${r.time}.`),
      h("p", { class: "small muted" }, "It runs as a job you can follow and cancel from the Library.")),
    ok: which === "ailook" ? "Download and install" : "Build now" });
  if (!yes) return;
  try { const j = await api(`/api/system/addons/${which}/start`, { body: { token: r.token } }); toast("Started"); location.hash = "#/job/" + j.id; } catch (e) { fail(e); }
}

async function installModel(name) {
  let r;
  try { r = await api("/api/system/models/review", { body: { name } }); } catch (e) { return fail(e); }
  const yes = await confirmDlg({ title: `Install ${r.name}?`, body: h("div", null,
    h("p", { class: "small" }, `About ${r.gb} GB download through Ollama (role: ${r.role} — ${r.why}). Free space now: ${r.free_gb} GB.`),
    !r.fits ? h("div", { class: "note" }, "There may not be enough free space for this model.") : null,
    h("p", { class: "small muted" }, "It runs as a job you can follow and cancel from the Library.")), ok: `Download ${r.gb} GB` });
  if (!yes) return;
  try { const j = await api("/api/system/models/install", { body: { token: r.token } }); location.hash = "#/job/" + j.id; } catch (e) { fail(e); }
}

const FEATURE = { auto: "Make videos", ingest: "Read sources", feedback: "Feedback", revise: "Revise", learn: "Lessons", make: "Render", app: "App" };

async function pageSystem() {
  const page = h("div", { class: "page", "data-title": "System" });
  page.append(pageHead("12 — System", "System", "Health of the studio, the Claude key, the models on this Mac, add-ons and the space videos take up.",
    h("button", { class: "btn", type: "button", onclick: async () => { await api("/api/refresh", { body: {} }).then((d) => (S.state = d)).catch(fail); route(); } }, "Re-check")));
  const body = h("div");
  page.append(body);
  let timer;
  const speedSlot = h("div");
  shortsState().catch(() => null).then(() => speedPanel()).then((el) => put(speedSlot, el));
  const addonSlot = h("div");
  async function drawAddons() {
    try {
      const a = await api("/api/system/addons");
      const P = a.ps2assets, L = a.ailook;
      put(addonSlot, h("section", { class: "panel" }, h("h2", null, "Add-ons"),
        h("div", { class: "addon" }, h("div", null, h("b", null, "PS2 asset packs"), " ",
          h("span", { class: "badge " + (P.built ? "ok" : "warn") }, P.built ? `${P.built} assets built · ${fmtBytes(P.built_bytes)}` : "not built"),
          h("p", { class: "small muted", style: { margin: "4px 0 0" } }, "Realistic characters, props and skies for the PS2-style shorts, converted from the Rocketbox and Poly Haven packs already on this Mac.",
            P.reason ? h("span", { style: { display: "block", marginTop: "4px" } }, P.reason) : null)),
          h("button", { class: "btn", type: "button", disabled: !P.can_build, onclick: () => addonDialog("ps2assets") }, P.built ? "Rebuild…" : "Build…")),
        h("div", { class: "addon" }, h("div", null, h("b", null, "AI look (experimental)"), " ",
          h("span", { class: "badge " + (L.installed ? "ok" : "warn") }, L.installed ? "installed" : "not installed"),
          h("p", { class: "small muted", style: { margin: "4px 0 0" } }, "Restyles the met-me and PS2 cutscene shorts with a local image model (about 10 extra minutes per short). Turn it on per short on the Shorts page.",
            !L.installed && L.reason ? h("span", { style: { display: "block", marginTop: "4px" } }, L.reason) : null, L.install_blocked ? h("span", { style: { display: "block", marginTop: "4px" } }, L.install_blocked) : null)),
          L.installed ? h("span", { class: "small muted" }, "ready") : h("button", { class: "btn", type: "button", disabled: !L.can_install, onclick: () => addonDialog("ailook") }, `Install… (~${L.size_gb} GB)`))));
    } catch (e) { put(addonSlot, h("section", { class: "panel" }, h("h2", null, "Add-ons"), h("p", { class: "small muted" }, e.message))); }
  }
  drawAddons();
  async function draw() {
    const d = await api("/api/system");
    const key = ["auto", "ingest", "feedback", "revise", "learn", "make", "app"];
    const cmdBadges = key.map((c) => h("span", { class: "badge " + (d.commands.includes(c) ? "ok" : "warn") }, h("span", { class: "dot " + (d.commands.includes(c) ? "ok" : "warn") }), FEATURE[c] + (d.commands.includes(c) ? "" : " — missing")));
    const doc = d.doctor;
    const docBtn = h("button", { class: "btn primary", type: "button", disabled: doc.status === "running", onclick: async () => { await api("/api/system/doctor", { body: {} }).catch(fail); draw(); } }, doc.status === "running" ? "Checking…" : doc.t ? "Run check again" : "Run check");
    const checks = doc.checks || [];
    const O = d.ollama || { recommended: [] };
    const startOllama = h("button", { class: "btn", type: "button", disabled: !O.installed || O.running, onclick: async () => {
      startOllama.disabled = true; put(startOllama, "Starting…");
      try { const r = await api("/api/system/ollama/start", { body: {} }); toast(r.message); draw(); } catch (e) { fail(e); startOllama.disabled = false; put(startOllama, "Start Ollama"); }
    } }, O.running ? "Ollama is running" : "Start Ollama");
    const T = d.disk.totals;
    const totalAll = T.final + T.intermediate + T.audio_cache + T.sources + T.other || 1;
    const colors = { final: "var(--ink)", intermediate: "var(--acc)", audio_cache: "var(--warn)", sources: "var(--ok)", other: "var(--line2)" };
    const labels = { final: "Final videos", intermediate: "Render intermediates", audio_cache: "Narration cache", sources: "Sources", other: "Other" };
    // storage: preview (dry run) issues a single-use token; Remove sends exactly that token
    const scope = { older_than: "" };
    const cleanOut = h("div");
    const previewClean = async () => {
      put(cleanOut, h("p", { class: "small muted" }, "Working out what can go…"));
      let r;
      try { r = await api("/api/system/clean/preview", { body: scope.older_than ? { older_than: scope.older_than } : {} }); } catch (e) { return put(cleanOut, h("p", { class: "small", style: { color: "var(--bad)" } }, e.message)); }
      const rm = h("button", { class: "btn danger", type: "button", disabled: !r.would_free || /^0(\.0)?\s*B/.test(r.would_free), onclick: async () => {
        if (!(await confirmDlg({ title: `Remove ${r.would_free || "these files"}?`, body: "Only the files in the preview are removed: render pieces and caches the studio can rebuild. Finished videos, specs and sources are never deleted.", ok: "Remove", danger: true }))) return;
        rm.disabled = true;
        try { const x = await api("/api/system/cleanup", { body: { kind: "engine", token: r.token } }); toast((x.report || "").split("\n").pop() || "Removed"); draw(); } catch (e) { fail(e); rm.disabled = false; }
      } }, `Remove ${r.would_free || ""}`.trim());
      put(cleanOut, h("div", { class: "row", style: { marginTop: "10px" } }, h("b", null, r.would_free ? `${r.would_free} can be freed` : "Nothing to remove"), rm),
        h("details", { class: "qa", style: { marginTop: "8px" } }, h("summary", null, "What would be removed, per project"), h("pre", { style: { maxHeight: "40vh", overflow: "auto" } }, r.report || "Nothing.")));
    };
    const cleanBtn = (kind, label, desc) => h("button", { class: "btn", type: "button", onclick: async () => {
      if (!(await confirmDlg({ title: label + "?", body: desc, ok: "Clean up", danger: true }))) return;
      try { const r = await api("/api/system/cleanup", { body: { kind } }); toast(`Freed ${fmtBytes(r.freed)}`); draw(); } catch (e) { fail(e); }
    } }, label);
    put(body,
      h("section", { class: "panel" }, h("div", { class: "row", style: { marginBottom: "10px" } }, h("h2", { style: { margin: 0 } }, "Check the studio"), h("span", { class: "muted small" }, doc.t ? "last run " + ago(doc.t) : ""), h("span", { style: { marginLeft: "auto" } }, docBtn)),
        checks.length ? h("ul", { class: "checklist" }, checks.map((c) => h("li", { class: c.ok === true ? "ok" : c.ok === false ? "bad" : "info" },
          h("span", { class: "ck", "aria-label": c.ok === true ? "ok" : c.ok === false ? "problem" : "info" }, c.ok === true ? "✓" : c.ok === false ? "✗" : "·"),
          h("div", null, h("span", null, cap(c.name)), c.info ? h("span", { class: "muted small" }, " — " + c.info) : null, c.plain ? h("div", { class: "small muted" }, c.plain) : null))))
          : h("p", { class: "small muted", style: { margin: 0 } }, doc.status === "running" ? "Checking the video tools, the browser renderer and the voice models…" : "Click Run check to test the video tools, the browser renderer and the voice models."),
        doc.output ? h("details", { class: "qa", style: { marginTop: "10px" } }, h("summary", null, "Details"), h("pre", null, doc.output)) : null,
        h("div", { class: "cmds", style: { marginTop: "12px" } }, cmdBadges),
        key.some((c) => !d.commands.includes(c)) ? h("p", { class: "small muted", style: { marginBottom: 0 } }, "A missing part hides the screens that need it; Run check shows why it is missing.") : null),
      keyPanel(d.key || {}, d.writer),
      h("section", { class: "panel" }, h("h2", null, "Directors and local models"),
        h("div", { class: "row", style: { marginBottom: "12px" } },
          h("span", { class: "badge " + (d.directors.local.ok ? "ok" : "warn") }, "Local model — " + d.directors.local.note),
          h("span", { class: "badge " + (d.directors.claude.ok ? "ok" : "warn") }, "Claude (Claude Code login) — " + d.directors.claude.note),
          d.directors.api ? h("span", { class: "badge " + (d.directors.api.ok ? "ok" : "warn") }, "Claude (API key) — " + d.directors.api.note) : null),
        h("div", { class: "row", style: { marginBottom: "12px" } }, h("label", { class: "f", style: { margin: 0 } }, "Default director for new videos"),
          selectEl([["local", "Local model"], ["claude", "Claude (Claude Code login)"], ["api", "Claude (API key)" + (d.directors.api && d.directors.api.ok ? "" : " — not available now")]],
            ((S.prefs && S.prefs.defaults) || {}).director || "local",
            async (v) => { try { S.prefs = await api("/api/prefs", { body: { defaults: { director: v } } }); toast("Default director saved"); } catch (e) { fail(e); } },
            { "aria-label": "Default director" })),
        h("div", { class: "row", style: { marginBottom: "12px" } },
          h("span", { class: "badge " + (O.running ? "ok" : "warn") }, h("span", { class: "dot " + (O.running ? "ok" : "warn") }), O.running ? "Ollama running" : O.installed ? "Ollama not running" : "Ollama not installed"),
          startOllama, h("button", { class: "btn ghost", type: "button", onclick: () => { toast("Checking…"); draw(); } }, "Check status"),
          !O.installed ? h("span", { class: "small muted" }, "Without Ollama the local model can't write; the Claude directors still work.") : null),
        O.recommended.length ? h("table", { class: "t" }, h("thead", null, h("tr", null, h("th", null, "Recommended model"), h("th", null, "Role"), h("th", { class: "num" }, "Download"), h("th", null, ""))),
          h("tbody", null, O.recommended.map((m) => h("tr", null, h("td", { class: "mono" }, m.name, h("div", { class: "tiny muted", style: { fontFamily: "var(--sans)" } }, m.why)), h("td", null, m.role), h("td", { class: "num" }, `${m.gb} GB`),
            h("td", { class: "num" }, m.installed ? h("span", { class: "badge ok" }, "installed") : O.can_pull ? h("button", { class: "btn sm", type: "button", disabled: !O.running, title: O.running ? "" : "Start Ollama first", onclick: () => installModel(m.name) }, "Install…") : h("span", { class: "small muted" }, "—")))))) : null,
        h("details", { class: "qa", style: { marginTop: "16px" } }, h("summary", null, "Everything found on this Mac"),
          h("table", { class: "t" }, h("thead", null, h("tr", null, h("th", null, "Runtime"), h("th", null, "Installed"), h("th", null, "Running"))),
            h("tbody", null, d.models.runtimes.map((r) => h("tr", null, h("td", null, r.name), h("td", null, r.installed ? "yes" : "no"), h("td", null, r.running == null ? "—" : r.running ? "yes" : "no"))))),
          h("table", { class: "t", style: { marginTop: "16px" } }, h("thead", null, h("tr", null, h("th", null, "Model"), h("th", null, "Where"), h("th", { class: "num" }, "Size"))),
            h("tbody", null, d.models.models.length ? d.models.models.map((m) => h("tr", null, h("td", { class: "mono" }, m.name), h("td", null, m.runtime), h("td", { class: "num" }, m.size ? fmtBytes(m.size) : "—"))) : h("tr", null, h("td", { colspan: 3, class: "muted" }, "No models found.")))))),
      addonSlot,
      speedSlot,
      h("section", { class: "panel" }, h("h2", null, "Storage"),
        h("div", { class: "diskbar" }, Object.keys(labels).map((k) => h("i", { style: { width: (T[k] / totalAll * 100) + "%", background: colors[k] }, title: labels[k] }))),
        h("div", { class: "legend" }, Object.keys(labels).map((k) => h("span", { style: { "--c": colors[k] } }, `${labels[k]} ${fmtBytes(T[k])}`))),
        h("p", { class: "small muted" }, `Models ${fmtBytes(d.disk.models)} · Python environment ${fmtBytes(d.disk.venv)} · free on disk ${fmtBytes(d.disk.free)}`),
        h("div", { class: "panel sunk", style: { margin: "12px 0" } },
          h("b", null, "Clean up old projects"),
          h("p", { class: "small muted", style: { margin: "4px 0 10px" } }, "Removes render pieces and caches the studio can rebuild. Finished videos, specs and sources are never deleted."),
          h("div", { class: "row" }, seg([["", "Safe leftovers only"], ["30d", "+ caches of projects idle 30 days"], ["90d", "+ idle 90 days"]], scope.older_than, (v) => { scope.older_than = v; put(cleanOut); }, "How much"),
            h("button", { class: "btn", type: "button", onclick: previewClean }, "Preview what would be removed")),
          cleanOut),
        h("div", { class: "row", style: { margin: "12px 0 18px" } },
          cleanBtn("app-cache", "Clear app previews", "Deletes cached theme frames and voice samples. They're re-rendered when you open Designs or Voices."),
          cleanBtn("uploads", "Clear uploaded copies", "Deletes copies of files uploaded through the app (not your originals, and not the copies inside projects)."),
          cleanBtn("jobs", "Clear finished job logs", "Deletes logs of finished, failed and cancelled jobs.")),
        h("details", { class: "qa" }, h("summary", null, `Space per project (${d.disk.projects.length})`), h("table", { class: "t" }, h("thead", null, h("tr", null, h("th", null, "Project"), h("th", { class: "num" }, "Final"), h("th", { class: "num" }, "Intermediates"), h("th", { class: "num" }, "Narration"), h("th", { class: "num" }, "Sources"), h("th", { class: "num" }, "Total"))),
          h("tbody", null, d.disk.projects.length ? d.disk.projects.sort((a, b) => b.total - a.total).map((p) => h("tr", null, h("td", null, h("a", { href: "#/p/" + encodeURIComponent(p.slug) }, p.slug)),
            h("td", { class: "num" }, fmtBytes(p.final)), h("td", { class: "num" }, fmtBytes(p.intermediate)), h("td", { class: "num" }, fmtBytes(p.audio_cache)), h("td", { class: "num" }, fmtBytes(p.sources)), h("td", { class: "num" }, fmtBytes(p.total)))) :
            h("tr", null, h("td", { colspan: 6, class: "muted" }, "No projects."))))),
        h("table", { class: "t", style: { marginTop: "16px" } }, h("thead", null, h("tr", null, h("th", null, "Cache"), h("th", null, "Path"), h("th", { class: "num" }, "Size"))),
          h("tbody", null, d.disk.caches.map((c) => h("tr", null, h("td", null, c.label), h("td", { class: "mono tiny" }, c.path), h("td", { class: "num" }, fmtBytes(c.size))))))),
    );
    clearTimeout(timer);
    if (doc.status === "running" && document.contains(body)) timer = setTimeout(draw, 1500);
  }
  onLeave(() => clearTimeout(timer));
  await draw();
  return page;
}

/* ------------------------------------------------------------------ keyboard */
function isTyping(e) {
  const t = e.target;
  return t && (t.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(t.tagName)) || $("#dlg").open;
}
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && document.activeElement && ["INPUT", "TEXTAREA"].includes(document.activeElement.tagName)) { document.activeElement.blur(); return; }
  if (isTyping(e) || e.metaKey || e.ctrlKey || e.altKey) return;
  const nav = { h: "home", f: "shorts", e: "series", r: "release", n: "new", l: "library", d: "designs", v: "voices", u: "music", p: "presets", k: "learned", s: "system" };
  if (location.hash.startsWith("#/library") && (e.key === "j" || e.key === "k")) return; // library navigation
  if (nav[e.key]) { e.preventDefault(); location.hash = "#/" + nav[e.key]; }
  else if (e.key === "?") { e.preventDefault(); showHelp(); }
  else if (e.key === "t") cycleTheme();
  else if (e.key === "/") { const s = $("#lib-search"); if (s) { e.preventDefault(); s.focus(); } else { e.preventDefault(); location.hash = "#/library"; setTimeout(() => { const x = $("#lib-search"); x && x.focus(); }, 300); } }
});
document.addEventListener("keydown", (e) => { if (e.key === "Alt") document.body.classList.add("show-keys"); });
document.addEventListener("keyup", (e) => { if (e.key === "Alt") document.body.classList.remove("show-keys"); });

/* ------------------------------------------------------------------ boot */
applyTheme();
$("#theme-toggle").addEventListener("click", cycleTheme);
$("#help-open").addEventListener("click", showHelp);
window.addEventListener("hashchange", route);
route();
pollJobs();
setInterval(pollJobs, 2500);
setInterval(() => api("/api/state").then((d) => (S.state = d)).catch(() => {}), 30000);
