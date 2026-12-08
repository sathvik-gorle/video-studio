/* Home ("Make"): long-form and Shorts side by side, one shared queue, recent work. Loaded before app.js. */
"use strict";

const LONG_INFO = {
  lecture: { takes: "Notes, slides, PDFs, past exams or a whole course folder", len: "20–60 min, sized to the material" },
  paper: { takes: "An arXiv id, a PDF or a URL", len: "10–20 min" },
  slides: { takes: "A PPTX or PDF deck", len: "About a minute per slide" },
  explainer: { takes: "A topic, plus any files or URLs", len: "5–15 min" },
};
const isShortP = (p) => p.mode === "short" || p.format === "vertical";
const isTestP = (p) => /(^|-)test-/.test(p.slug);
const realFirst = (a, b) => (isTestP(a) - isTestP(b)) || (b.mtime - a.mtime);

/* 16:9 tile: poster, plays muted on hover, opens the project */
function longTile(p, { compact = false } = {}) {
  const vid = p.video ? h("video", { src: p.video, poster: p.thumb || null, muted: true, loop: true, playsinline: true, preload: "none" }) : null;
  if (vid) vid.muted = true;
  const frame = h("div", { class: "lframe" },
    vid || (p.thumb ? h("img", { src: p.thumb, alt: "" }) : h("div", { class: "ph-t" }, p.status === "rendering" ? "Rendering…" : p.title)),
    p.duration ? h("span", { class: "dur" }, fmtT(p.duration)) : null);
  const a = h("a", { class: "ltile" + (compact ? " compact" : ""), href: "#/p/" + encodeURIComponent(p.slug) }, frame,
    compact ? null : h("div", { class: "lt-meta" }, h("span", { class: "lt-title" }, p.title),
      h("span", { class: "tiny muted" }, [MODE_LABEL[p.mode] || p.mode, p.rating ? "★ " + p.rating : null, p.status !== "ready" ? p.status : null].filter(Boolean).join(" · "))));
  if (vid) {
    a.addEventListener("mouseenter", () => vid.play().catch(() => {}));
    a.addEventListener("mouseleave", () => vid.pause());
  }
  return a;
}

async function pageHome() {
  const page = h("div", { class: "page wide", "data-title": "Home" });
  const [ss, { projects }] = await Promise.all([shortsState(true).catch(() => ({ styles: [], looks: [], caps: {} })), api("/api/projects")]);
  page.append(pageHead("01 — Home", "Make something", "Long-form lessons and Shorts in one studio. Everything runs on this Mac; jobs from both share one queue."));

  // ---- long-form column
  const ready = projects.filter((p) => p.status === "ready" && p.video);
  const latest = (mode) => ready.filter((p) => p.mode === mode && !isShortP(p)).sort(realFirst)[0];
  function startLong(mode) {
    const F = loadDraft();
    if (F.mode !== mode) Object.assign(F, presetFields(mode), { mode, analysis: null });
    saveDraft(F);
    location.hash = "#/new";
  }
  const longCol = h("section", { class: "hcol" },
    h("div", { class: "hcol-head" }, h("h2", null, "Long-form"), h("a", { class: "small", href: "#/new" }, "Open the composer →")),
    h("div", { class: "lcards" }, MODES.filter((m) => m.id !== "short").map((m) => {
      const ex = latest(m.id), info = LONG_INFO[m.id] || {};
      const prev = ex ? longTile(ex, { compact: true }) : h("div", { class: "lframe empty" }, h("div", { class: "ph-t" }, "No finished " + m.label.toLowerCase() + " yet"));
      const card = h("div", { class: "lcard" }, prev,
        h("div", { class: "lc-body" },
          h("div", { class: "lc-name" }, m.label),
          h("div", { class: "small" }, m.desc),
          h("dl", { class: "lc-dl" }, h("dt", null, "Takes"), h("dd", null, info.takes), h("dt", null, "Length"), h("dd", null, info.len),
            ex ? h("dt", null, "Latest") : null, ex ? h("dd", null, h("a", { href: "#/p/" + encodeURIComponent(ex.slug) }, ex.title)) : null),
          h("button", { class: "btn", type: "button", onclick: () => startLong(m.id) }, (/^[aeiou]/i.test(m.label) ? "Make an " : "Make a ") + m.label.toLowerCase())));
      return card;
    })));

  // ---- shorts column (low-poly first)
  const styles = [...ss.styles].sort((a, b) => (studioStyle(b) - studioStyle(a)) || (lowpolyGroup(b) - lowpolyGroup(a)) || (b.accepted - a.accepted));
  const pickShort = (st) => { const F = loadFactory(); if (F.style !== st.id) { F.premises = ""; F.voice = ""; F.series = ""; } F.style = st.id; if (st.default_seconds) F.seconds = st.default_seconds; saveFactory(F); location.hash = "#/shorts"; };
  const shortCol = h("section", { class: "hcol" },
    h("div", { class: "hcol-head" }, h("h2", null, "Shorts"), h("a", { class: "small", href: "#/shorts" }, `All ${ss.styles.length} styles →`)),
    styles.length ? h("div", { class: "hshorts" }, styles.slice(0, 8).map((st) => h("button", { type: "button", class: "scard mini" + (st.accepted ? "" : " off"), onclick: () => pickShort(st), title: st.pitch || "" },
      previewTile(st, { size: "sm", render: true }),
      h("span", { class: "sbody" }, h("span", { class: "sn" }, st.name),
        h("span", { class: "sm" }, [studioStyle(st) ? "studio original" : lowpolyGroup(st) ? "low-poly" : st.family === "entertainment" ? "chat story" : "educational", st.length_s ? `${st.length_s[0]}–${st.length_s[1]} s` : null].filter(Boolean).join(" · "),
          st.accepted ? null : h("span", { class: "badge", style: { marginLeft: "6px" } }, "pending"))))))
      : h("p", { class: "muted small" }, "No short styles found — the factory reads them from the engine presets."),
    h("p", { class: "small muted", style: { margin: "12px 0 0" } }, "Pick a style to open it in the factory, or ", h("a", { href: "#/series" }, "start a series"), "."));

  page.append(h("div", { class: "home2" }, longCol, shortCol));

  // ---- shared queue
  const qBox = h("div", { class: "hqueue" });
  page.append(h("section", { class: "hsect" }, h("div", { class: "hcol-head" }, h("h2", null, "Queue"), h("span", { class: "small muted" }, "Long-form and Shorts run one after another, in this order.")), qBox));
  let timer = null, gone = false;
  async function refresh() {
    clearTimeout(timer);
    try {
      const { jobs } = await api("/api/jobs");
      // run order: the running job, then the queue oldest-first, then what finished in the last hour
      const active = jobs.filter((j) => ["running", "queued"].includes(j.status)).sort((a, b) => (b.status === "running") - (a.status === "running") || String(a.id).localeCompare(String(b.id)));
      const recent = jobs.filter((j) => ["done", "failed", "interrupted"].includes(j.status) && j.ended && Date.now() / 1000 - j.ended < 3600).slice(0, 3);
      put(qBox, active.length || recent.length ? [...active, ...recent].map((j) => h("div", { class: "qrow" },
        h("span", { class: "qkind" }, j.kind === "batch" ? "Shorts" : j.mode === "short" ? "Short" : MODE_LABEL[j.mode] || cap(j.kind)), batchCard(j, refresh)))
        : h("div", { class: "empty-q muted small" }, "Nothing running. Make a long-form video or a batch of shorts above."));
      if (!gone) timer = setTimeout(refresh, active.length ? 2500 : 8000);
    } catch (e) { if (!gone) timer = setTimeout(refresh, 8000); }
  }
  onLeave(() => { gone = true; clearTimeout(timer); });
  refresh();

  // ---- recent work (16:9 and 9:16 together)
  const recent = projects.filter((p) => p.status === "ready" && p.video && !/(^|-)test-/.test(p.slug)).sort((a, b) => b.mtime - a.mtime).slice(0, 12);
  page.append(h("section", { class: "hsect" }, h("div", { class: "hcol-head" }, h("h2", null, "Recent"), h("a", { class: "small", href: "#/library" }, "Library →")),
    recent.length ? h("div", { class: "rgrid" }, recent.map((p) => isShortP(p) ? h("div", { class: "rshort" }, shortTile(p, ss, null)) : h("div", { class: "rlong" }, longTile(p))))
      : h("p", { class: "muted small" }, "Finished videos show up here.")));
  return page;
}
