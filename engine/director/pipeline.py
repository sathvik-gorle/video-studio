"""The deterministic director pipeline behind `studio auto`.

The LLM only does small, schema-checked jobs; Python does the bookkeeping:

  pack → brief → digest (map) → plan (reduce) → outline (per chapter) → script (per chapter segment)
  → verify (fact check per chapter) → visuals (per scene) → spec (validate + write video.json)
  → tts → balance (length check / rewrite) → preview (layout repair) → make

Every stage writes `<project>/director/<stage>.json` with a hash of its inputs and is skipped when the hash
still matches; `--from <stage>` forces a stage and everything after it. All LLM answers are also cached under
`director/cache/`, so an interrupted run resumes almost for free.
"""
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import catalog as catmod
from . import pack as packmod
from . import prefs as prefmod
from . import presets as presetmod
from . import validate as V
from .llm import LLMError

ENGINE = Path(__file__).resolve().parent.parent
PROMPTS = Path(__file__).resolve().parent / "prompts"
STAGES = ["pack", "brief", "digest", "plan", "outline", "script", "verify", "visuals", "spec", "tts", "balance", "preview", "make"]
WEIGHT = {"pack": 3, "brief": 2, "digest": 10, "plan": 4, "outline": 6, "script": 20, "verify": 7, "visuals": 14, "spec": 1,
          "tts": 8, "balance": 4, "preview": 6, "make": 15}
WPM = 140  # planning rate; Kokoro at 1.0 speaks ~150 wpm, pauses and scene tails bring it to ~140
BEAT_KINDS = ["hook", "question", "intuition", "definition", "explain", "example", "trace", "mistake", "quiz", "answer",
              "show_source", "connect", "recap", "outro"]
SOURCE_MODES = ("lecture", "paper", "slides")


def prompt(name, **kw):
    t = (PROMPTS / f"{name}.txt").read_text()
    for k, v in kw.items():
        t = t.replace(f"<<{k}>>", str(v))
    return re.sub(r"<<[a-z_]+>>", "", t)


def H(*parts):
    return hashlib.sha1(json.dumps(parts, sort_keys=True, default=str).encode()).hexdigest()[:16]


def core_supports_chapters():
    try:
        src = (ENGINE / "studio.py").read_text()
        return bool(re.search(r"""["']chapters["']""", src))
    except Exception:
        return False


class Director:
    def __init__(self, pd, opts, llm, out=print):
        self.pd = Path(pd)
        self.dd = self.pd / "director"
        self.dd.mkdir(parents=True, exist_ok=True)
        self.o = opts  # dict: prompt, mode, minutes, theme, voice, sources, research, from_stage, dry_run, no_render
        self.llm = llm
        self.out = out
        self.mode = opts.get("mode") or "explainer"
        self.cat = catmod.get()
        self.timings = {}
        self.forced = set(STAGES[STAGES.index(opts["from_stage"]):]) if opts.get("from_stage") else set()
        self.prompt_hash = H(*[(p.name, p.read_text()) for p in sorted(PROMPTS.glob("*.txt"))])
        self.preset = prefmod.preset(self.mode)
        self.style = {k: v for k, v in (opts.get("style") or {}).items() if v not in (None, "")}
        self.preset.update({k: v for k, v in self.style.items() if k in ("pacing", "density", "speed", "music", "captions", "visual_bias")})
        if opts.get("instructions"):
            self.preset["extra_instructions"] = ((self.preset.get("extra_instructions") or "") + "\n" + opts["instructions"]).strip()
        self.notes = prefmod.notes_block(self.mode, include_engine=True, preset=self.preset)
        if self.style.get("depth"):
            self.notes += f"\n\nDepth requested: {self.style['depth']} (overview = big picture and intuition; standard; deep = full rigour, every case, more worked examples)."
        self.stats = {}
        self.short_preset = None
        # MLX Ollama serves 2 requests at once by default ("MLX automatic parallelism=2")
        par = int(llm.s.get("parallel") or 0) or (2 if llm.name == "ollama" else 4)
        self.pool = ThreadPoolExecutor(max_workers=max(1, par))
        self._done_w = 0

    # ------------------------------------------------------------------ plumbing
    def log(self, *a):
        self.out("[director] " + " ".join(str(x) for x in a))

    def progress(self, stage, frac, msg):
        pct = (self._done_w + WEIGHT.get(stage, 0) * max(0.0, min(1.0, frac))) / sum(WEIGHT.values()) * 100
        self.out("[[progress]] " + json.dumps({"stage": stage, "pct": round(pct, 1), "msg": msg}))

    def stage(self, name, inputs, fn, post=None):
        """Run a stage unless its artifact is up to date. `post()` recomputes the inputs after the stage ran
        (for engine stages that edit video.json themselves), so a re-run sees them as current."""
        f = self.dd / f"{name}.json"
        hx = lambda inp: H(name, inp, self.prompt_hash, self.llm.name, self.llm.model("strong"), self.llm.model("fast"))
        h = hx(inputs)
        t0 = time.time()
        if f.exists() and name not in self.forced:
            try:
                d = json.loads(f.read_text())
                if h in (d.get("_hash"), d.get("_hash_after")):
                    self.progress(name, 1, f"{name}: up to date")
                    self._done_w += WEIGHT.get(name, 0)
                    return d["data"]
            except Exception:
                pass
        self.progress(name, 0, f"{name}…")
        data = fn()
        rec = {"_hash": h, "data": data}
        if post:
            rec["_hash_after"] = hx(post())
        f.write_text(json.dumps(rec, indent=1, ensure_ascii=False))
        dt = time.time() - t0
        self.timings[name] = round(dt, 1)
        self._done_w += WEIGHT.get(name, 0)
        self.progress(name, 0, f"{name} done in {dt:.0f}s")
        return data

    def ask(self, step, user, schema, role="strong", check=None, max_tokens=4096, temperature=0.4, retries=2):
        # one byte-identical system message for every call of the run (Ollama reuses the cached prefix):
        # role + grounding + viewer preferences + the visual guide; only the user part varies
        if getattr(self, "_sys", None) is None or self._sys[0] != (self.grounding(), tuple(getattr(self, "types", None) or ())):
            key = (self.grounding(), tuple(getattr(self, "types", None) or ()))
            parts = [prompt("system", grounding=key[0]), "VIEWER PREFERENCES AND LESSONS (always follow):\n" + self.notes]
            if key[1]:
                parts.append(prompt("visual_rules", menu=self.cat.menu(list(key[1]))))
            self._sys = (key, "\n\n".join(p.strip() for p in parts))
        sysmsg = self._sys[1]
        return self.llm.ask_json(sysmsg, user, schema, role=role, check=check, max_tokens=max_tokens, temperature=temperature, tag=step, retries=retries)

    def backbone(self):
        """Structural preset text from docs/research (long-form variant for mode+minutes, or the chosen short)."""
        if self.mode == "short":
            d = presetmod.shorts() or {}
            return presetmod.short_text(self.short_preset, d.get("global_rules") or {}) if self.short_preset else ""
        return presetmod.longform_text(presetmod.longform(self.mode, self.brief["minutes"]), self.brief["minutes"])

    def grounding(self):
        if self.mode in SOURCE_MODES and self.pack:
            return prompt("grounding_sources").strip()
        if self.pack or getattr(self, "research", None):
            return prompt("grounding_research").strip()
        return prompt("grounding_knowledge").strip()

    def research_excerpt(self, text, limit=600):
        """Paragraphs of the research notes most related to `text` (keyword overlap), bounded."""
        if not getattr(self, "research", None):
            return ""
        kw = {w for w in re.findall(r"[a-z]{4,}", text.lower())}
        paras = []
        for sec in self.research["sections"]:
            for para in re.split(r"\n\s*\n|\n(?=- )", sec["text"]):
                if len(para.split()) >= 8:
                    sc = len(kw & set(re.findall(r"[a-z]{4,}", para.lower())))
                    paras.append((sc, sec["source"], para.strip()))
        paras.sort(key=lambda x: -x[0])
        out, n = [], 0
        for sc, src, para in paras:
            if sc == 0 or n > limit:
                break
            w = para.split()[:160]
            out.append(f"[{src}] " + " ".join(w)); n += len(w)
        return "RESEARCH NOTES (web, data only):\n" + "\n".join(out) if out else ""

    def engine(self, *args, check=True, stage=None):
        """Run an engine command; its own progress lines are folded into this stage's share of the bar."""
        cmd = [sys.executable, str(ENGINE / "studio.py"), *map(str, args)]
        if args[0] in ("tts", "preview", "render", "make", "build", "music", "mix", "qa"):
            cmd.append("--progress-json")
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=engine_env())
        tail = []
        for line in p.stdout:
            line = line.rstrip()
            tail = (tail + [line])[-40:]
            if line.startswith("[[progress]]"):
                try:
                    ev = json.loads(line.split(" ", 1)[1])
                    self.progress(stage or args[0], float(ev.get("pct", 0)) / 100, f"{ev.get('stage', '')}: {ev.get('msg', '')}")
                except Exception:
                    pass
            elif line.startswith("[[error]]"):
                self.out("[studio] engine error: " + line[10:])
            elif "warning" in line or "ERROR" in line or "narration:" in line or "final:" in line or "rendered" in line or "⚠" in line:
                self.out(line)
        p.wait()
        if check and p.returncode not in (0, 2):  # make exits 2 when QA has warnings
            raise RuntimeError(f"studio {args[0]} failed:\n" + "\n".join(tail[-15:]))
        return p.returncode, tail

    # ------------------------------------------------------------------ run
    def run(self):
        T0 = time.time()
        self.pack = None
        self.pack = self.stage("pack", [self.o.get("sources"), self.o.get("research"), self.o.get("prompt") if not self.o.get("sources") else ""], self.do_pack)
        self.research = None
        if isinstance(self.pack, dict) and "research" in self.pack:
            self.research, self.pack = self.pack["research"], None
        self.pack = self.pack or None
        self.has_pages = bool(self.pack and any(packmod.page_image(self.pd, s["id"], 1) for s in self.pack.get("sources", [])))
        self.types = self.cat.allowed(self.mode, has_pages=self.has_pages, local=self.llm.name != "claude")
        self.brief = self.stage("brief", [self.o.get("prompt"), self.mode, self.o.get("minutes"), self.notes, self._pack_sig()], self.do_brief)
        if self.mode == "short":
            self.short_preset = presetmod.get_short(self.brief.get("short_preset"))
            if self.comedy():
                self.brief = self.stage("premise", [self.brief, self.o.get("prompt")], self.do_premise)
        if self.pack:
            self.points = self.stage("digest", [self._pack_sig(), self.brief["title"]], self.do_digest)
        else:
            self.points = []
        self.plan = self.stage("plan", [self.points, self.brief, self.notes], self.do_plan)
        self.outlines = self.stage("outline", [self.plan, self.points], self.do_outline)
        self.script = self.stage("script", [self.outlines, self.notes, self.types], self.do_script)
        self.script = self.stage("verify", [self.script], self.do_verify)
        self.scenes = self.stage("visuals", [self.script, self.types, self.cat.source], self.do_visuals)
        spec = self.stage("spec", [self.scenes, self.brief, self.o.get("theme"), self.o.get("voice"), self.preset, self.style], self.do_spec)
        if self.o.get("dry_run"):
            self.finish(T0, video=None)
            return None
        sp = lambda: [H(self._read_spec()), (self.pd / "timeline.json").exists()]
        self.stage("tts", sp(), self.do_tts, post=sp)
        self.stage("balance", sp(), self.do_balance, post=sp)
        self.stage("preview", sp(), self.do_preview, post=sp)
        if self.o.get("no_render"):
            self.finish(T0, video=None)
            return None
        mk = lambda: [H(self._read_spec()), bool(list((self.pd / "out").glob("*.mp4")))]
        video = self.stage("make", mk(), self.do_make, post=mk)
        self.finish(T0, video=video)
        return video

    def finish(self, T0, video):
        self.timings["total"] = round(time.time() - T0, 1)
        st = dict(self.llm.stats, **self.stats)
        (self.dd / "timings.json").write_text(json.dumps({"timings": self.timings, "llm": st, "backend": self.llm.describe()}, indent=1))
        self.log("stage times (s): " + ", ".join(f"{k} {v}" for k, v in self.timings.items()))
        self.log(f"llm: {st}")

    def _pack_sig(self):
        if not self.pack:
            return None
        return H([(s["id"], len(s.get("text", ""))) for s in self.pack.get("sections", [])])

    def _read_spec(self):
        return json.loads((self.pd / "video.json").read_text())

    # ------------------------------------------------------------------ stages
    def do_pack(self):
        srcs = self.o.get("sources") or []
        if srcs or (self.pd / "sources" / "pack.json").exists():
            p = packmod.ensure(self.pd, srcs, self.log, as_slides=self.mode == "slides")
            if p:
                self.log(f"pack: {len(p.get('sections', []))} sections, {p.get('stats', {}).get('words', '?')} words")
            return p
        if self.mode in SOURCE_MODES:
            self.log(f"{self.mode} mode without sources: falling back to knowledge-based explainer rules")
        want = self.o.get("research", "auto")
        if want == "off" or (want == "auto" and self.mode == "short"):
            return None  # shorts: one well-known idea; research costs more than it adds (use --research on)
        try:
            notes = self.do_research()
        except Exception as e:  # research is optional: never let it block or fail the run
            self.log(f"research skipped ({type(e).__name__}: {str(e)[:120]})")
            notes = None
        if notes:
            (self.dd / "research_pack.json").write_text(json.dumps(notes, indent=1))
        return {"research": notes} if notes else None

    def do_research(self):
        from . import research
        t0 = time.time()
        if not research.online():
            self.log("no network: skipping web research (sticking to well-established knowledge)")
            return None
        try:
            qs = self.ask("research_queries", prompt("research_queries", prompt=self.o["prompt"]),
                          {"type": "object", "properties": {"queries": {"type": "array", "items": {"type": "string"}, "minItems": 1, "maxItems": 5}}, "required": ["queries"]},
                          role="fast", max_tokens=300, retries=1)["queries"]
        except Exception as e:
            self.log(f"research queries fell back to the prompt ({str(e)[:80]})")
            qs = [re.sub(r"\s+", " ", self.o["prompt"])[:120]]
        mins = float(self.o.get("minutes") or self.preset.get("minutes") or 3)
        n_art = 2 if mins <= 4 else 3
        p = research.build_pack(qs[:4], self.log, max_articles=n_art, max_words_per_article=int(min(3000, max(600, mins * 500 / n_art))),
                                deadline=t0 + 90)
        return p if p["sections"] else None

    def target_minutes(self):
        if self.o.get("minutes"):
            return float(self.o["minutes"])
        if self.pack and self.mode in SOURCE_MODES:
            w = self.pack.get("stats", {}).get("words") or sum(packmod.words(s.get("text")) for s in self.pack["sections"])
            if self.mode == "slides":
                n = sum(s.get("pages", 0) for s in self.pack["sources"]) or len(self.pack["sections"])
                return float(min(60, max(3, round(n * 0.7))))
            return float(min(90, max(4, round(w * 1.4 / WPM))))
        return float(self.preset.get("minutes") or 3)

    def do_brief(self):
        minutes = self.target_minutes()
        if self.pack:
            ov = "\n".join(f"- {s['title']} (p.{s.get('page_start', '?')}, {packmod.words(s.get('text'))} words)" for s in self.pack["sections"][:80])
            ov = f"{len(self.pack['sources'])} source(s): " + ", ".join(s["title"] for s in self.pack["sources"]) + "\n" + ov
        elif self.research:
            ov = "Web research notes: " + ", ".join(s["title"] for s in self.research["sources"])
        else:
            ov = "(none — topic prompt only)"
        props = {"title": {"type": "string"}, "audience": {"type": "string"}, "level": {"type": "string", "enum": ["beginner", "intermediate", "advanced"]},
                 "takeaway": {"type": "string"}, "motivating_question": {"type": "string"}, "tone": {"type": "string"},
                 "assumptions": {"type": "array", "items": {"type": "string"}}}
        req = ["title", "audience", "level", "takeaway", "motivating_question", "tone"]
        extra = ""
        if self.mode == "short":
            # one call does brief + plan for shorts: pick a format the last three shorts did not use
            cands, recent = presetmod.short_candidates(exclude_project=self.pd.name, style=self.o.get("short_style"))
            if cands:
                props["short_preset"] = {"type": "string", "enum": [c["id"] for c in cands]}
                hooks = sorted({h for c in cands for h in c.get("hook_patterns", [])} - {r.get("hook") for r in recent})
                if hooks:
                    props["hook_pattern"] = {"type": "string", "enum": hooks}
                req += ["short_preset"]
                extra = ("\nSHORT FORMATS you may use (pick the one that fits the topic best):\n" +
                         "\n".join(f"- {c['id']}: {c['name']} — {c.get('description', '')[:160]} (hooks: {', '.join(c.get('hook_patterns', []))})" for c in cands) +
                         ("\nRecent shorts used: " + ", ".join(f"{r.get('preset')}/{r.get('hook')}" for r in recent) + " — vary from them." if recent else ""))
            props["hook_line"] = {"type": "string", "description": "the first spoken sentence, 8 words or fewer"}
            props["key_points"] = {"type": "array", "minItems": 3, "maxItems": 5, "items": {"type": "string"},
                                   "description": "the 3-5 build steps of the one idea, each a precise sentence with concrete values"}
            req += ["hook_line", "key_points"]
        b = self.ask("brief", prompt("brief", prompt=self.o["prompt"], mode=self.mode, minutes=round(minutes, 2), overview=ov, prefs="(in the system message)") + extra,
                     {"type": "object", "properties": props, "required": req}, max_tokens=1200)
        b["title"] = V.clip_words(re.sub(r"[*_#\"]", "", b["title"]), 10)
        b["minutes"] = minutes
        b["mode"] = self.mode
        (self.pd / "brief.md").write_text("\n".join([f"# {b['title']}", "", f"- mode: {self.mode}" + (f" ({b.get('short_preset')}, hook {b.get('hook_pattern')})" if self.mode == "short" else ""),
                                                     f"- audience: {b['audience']} ({b['level']})",
                                                     f"- target: {minutes:g} min", f"- takeaway: {b['takeaway']}", f"- opening question: {b['motivating_question']}",
                                                     f"- tone: {b['tone']}", f"- llm: {self.llm.describe()}", "", "## Assumptions"] +
                                                    [f"- {a}" for a in b.get("assumptions", [])]))
        self.log(f"brief: \"{b['title']}\" · {minutes:g} min · {b['audience']}" + (f" · format {b.get('short_preset')}" if self.mode == "short" else ""))
        return b

    # --- digest (map over the pack)
    def do_digest(self):
        chs = packmod.chunks(self.pack, max_words=1600)
        sec_pages = {s["id"]: (s.get("page_start") or 1, s.get("page_end") or s.get("page_start") or 1) for s in self.pack["sections"]}
        # a video of M minutes can teach ~12·M points: ask each part for its share (output tokens dominate the time)
        maxp = int(max(6, min(25, math.ceil(self.brief["minutes"] * 14 / max(1, len(chs))))))
        schema = {"type": "object", "properties": {
            "points": {"type": "array", "minItems": 1, "maxItems": maxp, "items": {"type": "object", "properties": {
                "text": {"type": "string"}, "importance": {"type": "integer", "enum": [1, 2, 3]},
                "kind": {"type": "string", "enum": ["concept", "definition", "rule", "example", "code", "formula", "warning", "tip", "fact"]},
                "page": {"type": "integer"}, "section": {"type": "string"}}, "required": ["text", "importance", "kind", "page", "section"]}},
            "figures": {"type": "array", "items": {"type": "object", "properties": {"page": {"type": "integer"}, "why": {"type": "string"}}, "required": ["page", "why"]}}},
            "required": ["points"]}

        def job(k):
            secs = chs[k]
            txt = "\n\n".join(f"{{sec: {s['id']}}} {s['title']}\n" + (s["text"] if "[page" in s["text"] else f"[page {s.get('page_start', 1)}]\n{s['text']}") for s in secs)
            r = self.ask("digest", prompt("digest", title=self.brief["title"], audience=self.brief["audience"], part=k + 1, parts=len(chs), text=txt, maxp=maxp),
                         schema, role="strong", max_tokens=min(3500, 140 * maxp + 400), temperature=0.2)
            ids = {s["id"] for s in secs}
            out = []
            for p in r["points"]:
                sec = p["section"] if p["section"] in ids else secs[0]["id"]
                p0, p1 = sec_pages.get(sec, (1, 1))
                pg = p["page"] if p0 <= p["page"] <= p1 else p0
                src = next(s["source"] for s in secs if s["id"] == sec)
                out.append({"text": p["text"].strip(), "importance": p["importance"], "kind": p["kind"], "page": pg, "section": sec, "source": src})
            figs = [{"page": f["page"], "why": f["why"], "source": secs[0]["source"]} for f in r.get("figures", [])]
            return out, figs

        pts, figs, done = [], [], 0
        for res in self.pool.map(job, range(len(chs))):
            done += 1
            self.progress("digest", done / len(chs), f"read part {done}/{len(chs)}")
            pts += res[0]; figs += res[1]
        for i, p in enumerate(pts, 1):
            p["id"] = f"P{i}"
        self.log(f"digest: {len(pts)} points ({sum(1 for p in pts if p['importance'] == 3)} core) from {len(chs)} parts")
        (self.dd / "figures.json").write_text(json.dumps(figs, indent=1))
        return pts

    # --- plan (reduce)
    def n_chapters(self, minutes):
        if self.mode == "short":
            return 1
        if minutes <= 2.5:
            return 2
        per = 2.5 if self.mode in ("lecture", "slides") else 3.5  # review sessions: one chapter per topic block
        return int(min(16, max(2, round(minutes / per))))

    def do_plan(self):
        m = self.brief["minutes"]
        nch = self.n_chapters(m)
        words = int(m * WPM)
        mode_rules = prompt(f"mode_{self.mode}") if (PROMPTS / f"mode_{self.mode}.txt").exists() else ""
        bb = self.backbone()
        if bb:
            mode_rules += "\n\n" + bb
        if self.mode == "short":  # brief already chose the points; no planning call
            pts = [{"id": f"K1.{j+1}", "text": t, "importance": 3, "kind": "concept"} for j, t in enumerate(self.brief.get("key_points") or [self.brief["takeaway"]])]
            return [{"title": self.brief["title"], "goal": self.brief["takeaway"], "minutes": m, "points": pts}]
        if not self.points:
            sch = {"type": "object", "properties": {"chapters": {"type": "array", "minItems": nch, "maxItems": nch, "items": {"type": "object", "properties": {
                "title": {"type": "string"}, "goal": {"type": "string"}, "minutes": {"type": "number"},
                "points": {"type": "array", "minItems": 2, "maxItems": 6, "items": {"type": "string"}}}, "required": ["title", "goal", "minutes", "points"]}}}, "required": ["chapters"]}
            r = self.ask("plan", prompt("plan_knowledge", title=self.brief["title"], audience=self.brief["audience"], takeaway=self.brief["takeaway"],
                                        question=self.brief["motivating_question"], minutes=m, words=words, nch=nch, mode_rules=mode_rules,
                                        notes=self.notes + ("\n\n" + self.research_excerpt(self.o["prompt"] + " " + self.brief["takeaway"], 900) if self.research else "")),
                         sch, max_tokens=2500)
            chapters = []
            for ci, c in enumerate(r["chapters"]):
                pts = [{"id": f"K{ci+1}.{j+1}", "text": t, "importance": 3, "kind": "concept"} for j, t in enumerate(c["points"])]
                chapters.append({"title": c["title"], "goal": c["goal"], "minutes": c["minutes"], "points": pts})
        else:
            pts = self.points
            if sum(V.nwords(p["text"]) for p in pts) > 9000:  # keep the reduce prompt inside the context window
                pts = [p for p in pts if p["importance"] >= 2]
            ids = {p["id"] for p in pts}
            core = [p["id"] for p in pts if p["importance"] == 3]
            listing = "\n".join(f"{p['id']} [{p['importance']}] {p['kind']} (p.{p['page']}): {p['text']}" for p in pts)

            capacity = max(4, int(m * 60 / 22))  # a core point needs ~20-25 s to be taught with an example
            syllabus = self.mode in SOURCE_MODES  # research notes are background, not a syllabus
            strict = syllabus and len(core) <= capacity
            if not syllabus:
                budget_rule = (f"These are research notes, not a syllabus: pick only the points needed to teach the topic well in {m:g} minutes "
                               f"(about {capacity}-{int(capacity * 1.3)} points), favouring mechanism and worked examples over trivia.")
            elif strict:
                budget_rule = "Every point with importance 3 must appear in exactly one chapter's point_ids."
            else:
                budget_rule = (f"The material has {len(core)} core points but only about {capacity} fit in {m:g} minutes. Choose the {capacity}-{int(capacity * 1.3)} "
                               "most important, exam-relevant points; every major topic of the material must still be represented by its central idea. "
                               "Prefer points the material marks as high priority or as common exam traps.")

            def check(o):
                used = [i for c in o["chapters"] for i in c["point_ids"]]
                bad = sorted(set(used) - ids)
                probs = []
                if bad:
                    probs.append(f"unknown point ids: {', '.join(bad[:20])}")
                if strict:
                    miss = [i for i in core if i not in used]
                    if miss:
                        probs.append(f"these core points are not in any chapter: {', '.join(miss[:40])}")
                elif len(set(used)) < min(len(ids), capacity) * 0.5:  # too many is trimmed deterministically afterwards
                    probs.append(f"{len(set(used))} points chosen; choose about {capacity}-{int(capacity * 1.3)} so the video fits {m:g} minutes.")
                return probs

            sch = {"type": "object", "properties": {"chapters": {"type": "array", "minItems": 1, "maxItems": 20, "items": {"type": "object", "properties": {
                "title": {"type": "string"}, "goal": {"type": "string"}, "minutes": {"type": "number"},
                "point_ids": {"type": "array", "minItems": 1, "items": {"type": "string"}}}, "required": ["title", "goal", "minutes", "point_ids"]}}}, "required": ["chapters"]}
            r = self.ask("plan", prompt("plan", title=self.brief["title"], audience=self.brief["audience"], takeaway=self.brief["takeaway"], minutes=m,
                                        words=words, nch=nch, points=listing, mode_rules=mode_rules, budget_rule=budget_rule), sch, check=check, max_tokens=4000, temperature=0.2)
            # deterministic coverage repair: unknown ids dropped, missing core points go to the chapter holding their neighbour
            byid = {p["id"]: p for p in self.points}
            order = {p["id"]: k for k, p in enumerate(self.points)}
            chapters, seen = [], set()
            for c in r["chapters"]:
                keep = [i for i in c["point_ids"] if i in byid and i not in seen]
                seen.update(keep)
                if keep:
                    chapters.append({"title": c["title"], "goal": c["goal"], "minutes": c["minutes"], "ids": keep})
            if strict:
                missing = [p["id"] for p in self.points if p["importance"] == 3 and p["id"] not in seen]
            elif not syllabus:
                missing = []
            else:
                missing = []
                dropped = [p for p in self.points if p["importance"] == 3 and p["id"] not in seen]
                (self.dd / "coverage.json").write_text(json.dumps({"target_minutes": m, "core_points": len(core), "covered": len(core) - len(dropped),
                                                                   "left_out": [f"{p['id']} (p.{p['page']}): {p['text']}" for p in dropped]}, indent=1, ensure_ascii=False))
                full = int(math.ceil(len(core) * 22 / 60))
                self.log(f"coverage: {m:g} min fits ~{capacity} of {len(core)} core points; {len(dropped)} left out "
                         f"(see director/coverage.json; about {full} min would cover everything: --minutes {full})")
            tot_ids = sum(len(c["ids"]) for c in chapters)
            if not strict and tot_ids > capacity * 1.3:  # the model over-chose: trim each chapter to its share, core points first
                for c in chapters:
                    share = max(2, round(len(c["ids"]) * capacity * 1.15 / tot_ids))
                    c["ids"] = sorted(c["ids"], key=lambda i: (-byid[i]["importance"], order[i]))[:share]
                self.log(f"plan: trimmed {tot_ids} → {sum(len(c['ids']) for c in chapters)} points to fit {m:g} min")
            for i in missing:
                best = min(chapters, key=lambda c: min(abs(order[j] - order[i]) for j in c["ids"]))
                best["ids"].append(i)
            if missing:
                self.log(f"plan: re-attached {len(missing)} uncovered points")
            for c in chapters:
                c["ids"].sort(key=lambda i: order[i])
                c["points"] = [byid[i] for i in c.pop("ids")]
            covered = {p["id"] for c in chapters for p in c["points"]}
            self.stats["coverage_core"] = f"{sum(1 for i in core if i in covered)}/{len(core)}"
        # normalise minutes to the target, with a floor per chapter
        tot = sum(max(0.3, float(c.get("minutes") or 1)) for c in chapters) or 1
        for c in chapters:
            c["minutes"] = round(max(0.3, float(c.get("minutes") or 1)) * m / tot, 2)
            c["title"] = V.clip_words(re.sub(r"^(chapter|part)\s*\d+\s*[:.\-–]\s*", "", c["title"], flags=re.I), 7)
        self.log("plan: " + " | ".join(f"{c['title']} ({c['minutes']:.1f}m, {len(c['points'])} pts)" for c in chapters))
        return chapters

    # --- outline per chapter
    def do_outline(self):
        nch = len(self.plan)
        if self.mode == "short" and self.short_preset:  # the format's own timed beats, points spread over the build
            beats = presetmod.short_beats(self.short_preset, self.plan[0]["minutes"] * 60)
            pids = [p["id"] for p in self.plan[0]["points"]]
            build = [b for b in beats if b["kind"] not in ("hook", "outro")] or beats
            for k, pid in enumerate(pids):
                build[min(len(build) - 1, k * len(build) // max(1, len(pids)))]["point_ids"].append(pid)
            beats[0]["idea"] += f" Hook line: {self.brief.get('hook_line', '')}"
            return [beats]
        bb = self.backbone()
        ped = prompt("pedagogy") if self.mode != "short" else "Short-form: one idea, hook first, no recap section, end on the takeaway."
        if bb:
            ped += "\n\n" + bb

        def job(ci):
            c = self.plan[ci]
            secs = c["minutes"] * 60
            pts = {p["id"]: p for p in c["points"]}
            listing = "\n".join(f"{p['id']}: {p['text']}" for p in c["points"])
            quiz = "include one quiz beat (a recall question) followed by an answer beat" if secs >= 90 and self.mode != "short" else "a quiz is optional"
            outro = " and then an outro beat with the one takeaway of the whole video" if ci == nch - 1 else ""

            max_beats = max(3, int(secs / 9))

            def check(o):
                used = {i for b in o["beats"] for i in b.get("point_ids", [])}
                miss = [i for i in pts if i not in used]
                p = [f"point ids not used by any beat: {', '.join(miss)}"] if miss and len(miss) > len(pts) // 4 else []
                if len(o["beats"]) > max_beats * 1.25:
                    p.append(f"{len(o['beats'])} beats is too many for {int(secs)} seconds; merge them into at most {max_beats} beats")
                return p

            sch = {"type": "object", "properties": {"beats": {"type": "array", "minItems": 2, "maxItems": 40, "items": {"type": "object", "properties": {
                "kind": {"type": "string", "enum": BEAT_KINDS}, "idea": {"type": "string"},
                "point_ids": {"type": "array", "items": {"type": "string"}}, "seconds": {"type": "number"}}, "required": ["kind", "idea", "point_ids", "seconds"]}}},
                "required": ["beats"]}
            r = self.ask("outline", prompt("outline", title=self.brief["title"], audience=self.brief["audience"], n=ci + 1, nch=nch, chapter=c["title"],
                                           seconds=int(secs), words=int(secs / 60 * WPM), goal=c["goal"], prev=self.plan[ci - 1]["title"] if ci else "(this is the first chapter: open the whole video with the hook)",
                                           next=self.plan[ci + 1]["title"] if ci + 1 < nch else "(last chapter)", points=listing, pedagogy=ped,
                                           quiz_rule=quiz, outro_rule=outro, max_beats=max_beats), sch, check=check, max_tokens=3500)
            beats = r["beats"]
            tot = sum(max(3, float(b.get("seconds") or 8)) for b in beats) or 1
            for b in beats:
                b["seconds"] = round(max(3, float(b.get("seconds") or 8)) * secs / tot, 1)
                b["point_ids"] = [i for i in b.get("point_ids", []) if i in pts]
            return beats

        outs, done = [], 0
        for beats in self.pool.map(job, range(nch)):
            done += 1
            self.progress("outline", done / nch, f"outlined chapter {done}/{nch}")
            outs.append(beats)
        return outs

    # --- script per chapter segment
    def source_for(self, point_ids, limit=1400):
        """Point texts + the raw source text of the sections they come from (bounded)."""
        if not self.pack:
            pts = [p for c in self.plan for p in c["points"] if p["id"] in point_ids]
            base = "\n".join(f"- {p['text']}" for p in pts) or "(general knowledge)"
            ex = self.research_excerpt(base, limit=min(limit, 700))
            return base + ("\n\n" + ex if ex else "")
        byid = {p["id"]: p for p in self.points}
        pts = [byid[i] for i in point_ids if i in byid]
        out = ["KEY POINTS:"] + [f"- ({p['source']} p.{p['page']}) {p['text']}" for p in pts]
        secs = []
        for p in pts:
            if p["section"] not in secs:
                secs.append(p["section"])
        sec_by = {s["id"]: s for s in self.pack["sections"]}
        budget = limit
        for sid in secs:
            s = sec_by.get(sid)
            if not s or budget <= 100:
                continue
            t = packmod.section_text(s, limit_words=min(budget, 900))
            budget -= packmod.words(t)
            out.append(f"\nSOURCE TEXT — {s['title']} ({s['source']} p.{s.get('page_start')}):\n{t}")
        return "\n".join(out)

    def do_script(self):
        nch = len(self.plan)
        types = self.types
        vr = "(the visual guide is in the system message)"
        opener = "chapter" if "chapter" in types else "title"
        recap = "recap" if "recap" in types else "checklist"
        jobs = []
        for ci, beats in enumerate(self.outlines):
            segs, cur, cs = [], [], 0
            for bi, b in enumerate(beats):
                cur.append(bi); cs += b["seconds"]
                if len(cur) >= 10 or cs >= 150:
                    segs.append(cur); cur, cs = [], 0
            if cur:
                segs.append(cur)
            for si, seg in enumerate(segs):
                jobs.append((ci, si, len(segs), seg))

        def job(j):
            ci, si, ns, seg = j
            beats = self.outlines[ci]
            c = self.plan[ci]
            secs = sum(beats[b]["seconds"] for b in seg)
            words = int(secs / 60 * WPM)
            nsc = max(1, round(words / (11 if self.mode == "short" else 20)))
            pos = []
            if ci == 0 and si == 0:
                pos.append(f"This is the very start of the video. Scene 1 is the hook: visual_type title (kicker = the topic, title = the video title \"{self.brief['title']}\") and narration that opens with the motivating question: {self.brief['motivating_question']}")
            elif si == 0:
                pos.append(f"This starts chapter {ci+1}. Its first scene uses visual_type {opener} with the chapter title \"{c['title']}\" and narration that links from the previous chapter ({self.plan[ci-1]['title']}) and asks this chapter's question.")
            else:
                pos.append("This continues the chapter; do not re-introduce it.")
            if self.brief.get("premise"):
                pos.append(f"COMEDY SHORT. Premise (picked by a pairwise tournament): {self.brief['premise']}. Follow the format's skeleton beat by beat; "
                           "every line must be showable; plant 2 details early and pay them off; the tag references something earlier. "
                           "Never mean-spirited about real groups; no cloned memes, catchphrases or characters.")
            if si == ns - 1 and ci == nch - 1:
                pos.append("The final scene of the video uses visual_type outro with the one takeaway.")
            elif si == ns - 1 and self.mode != "short":
                pos.append(f"This part ends the chapter: finish with a recap scene ({recap}).")
            listing = "\n".join(f"{b+1}. [{beats[b]['kind']}] {beats[b]['idea']} (~{beats[b]['seconds']:.0f}s; points {', '.join(beats[b]['point_ids']) or '-'})" for b in seg)
            pids = [i for b in seg for i in beats[b]["point_ids"]]
            src = self.source_for(pids)
            allowed = [t for t in types if t != "outro" or (ci == nch - 1 and si == ns - 1)]
            sch = {"type": "object", "properties": {"scenes": {"type": "array", "minItems": max(1, nsc // 2), "maxItems": nsc * 2 + 2, "items": {"type": "object", "properties": {
                "beat": {"type": "integer"}, "say": {"type": "string"}, "visual_type": {"type": "string", "enum": allowed},
                "visual_brief": {"type": "string"}, "points": {"type": "array", "items": {"type": "string"}}, "pause": {"type": "number"}},
                "required": ["beat", "say", "visual_type", "visual_brief", "points"]}}}, "required": ["scenes"]}

            def check(o):  # structural problems only: length is fixed afterwards in one rewrite, not in repair loops
                p = []
                w = sum(V.nwords(s["say"]) for s in o["scenes"])
                if w < words * 0.45:
                    p.append(f"narration is only {w} words; write about {words} words (add worked-example detail, not filler)")
                if sum(1 for s in o["scenes"] if V.nwords(s["say"]) < 3) > 1:
                    p.append("some scenes have no real narration")
                return p

            r = self.ask("script", prompt("script", title=self.brief["title"], audience=self.brief["audience"], tone=self.brief["tone"], n=ci + 1, nch=nch,
                                          chapter=c["title"], position="\n".join(pos), beats=listing, source=src, visual_rules=vr, types=", ".join(allowed),
                                          prefs="(in the system message)", words=words, nscenes=nsc), sch, check=check, max_tokens=4500, temperature=0.5, retries=1)
            scenes = []
            for s in r["scenes"]:
                say = V.clean_say(s["say"])
                if not say:
                    continue
                b = s.get("beat") or (seg[0] + 1)
                kind = beats[b - 1]["kind"] if 1 <= b <= len(beats) else "explain"
                pts = [i for i in s.get("points", []) if i in pids] or [i for i in (beats[b - 1]["point_ids"] if 1 <= b <= len(beats) else [])]
                scenes.append({"say": say, "type": s["visual_type"] if s["visual_type"] in allowed else "statement", "brief": s["visual_brief"].strip(),
                               "points": pts, "kind": kind, "pause": float(s.get("pause") or (2.5 if kind == "quiz" else 0))})
            return ci, self._split_long(scenes)

        chapters = [{"title": c["title"], "scenes": []} for c in self.plan]
        done = 0
        for ci, scenes in self.pool.map(job, jobs):
            chapters[ci]["scenes"] += scenes
            done += 1
            self.progress("script", done / len(jobs), f"scripted part {done}/{len(jobs)}")
        self._fix_quiz_pauses(chapters)
        if self.comedy():
            self._punch_up(chapters)
        # one length correction per chapter (instead of repair loops): rewrite chapters far off their word budget
        todo = []
        for ci, c in enumerate(chapters):
            want = int(self.plan[ci]["minutes"] * WPM)
            have = V.wc(c["scenes"])
            if have > want * 1.35 or have < want * 0.7:
                todo.append((ci, want))
        for ci, before, after in self.pool.map(lambda x: self._resize(chapters[x[0]], x[0], x[1]), todo):
            self.log(f"script: chapter {ci+1} resized {before} → {after} words")
            chapters[ci]["scenes"] = self._split_long(chapters[ci]["scenes"])
        tot = sum(V.wc(c["scenes"]) for c in chapters)
        self.log(f"script: {sum(len(c['scenes']) for c in chapters)} scenes, {tot} words (~{tot / WPM:.1f} min)")
        return chapters

    # --- comedy pipeline for entertainment presets (docs/research/shorts-entertainment.md 6d)
    def comedy(self):
        return self.mode == "short" and (self.short_preset or {}).get("family") == "entertainment"

    def do_premise(self):
        b = dict(self.brief)
        p = self.short_preset
        seed = self.o["prompt"]
        sch = {"type": "object", "properties": {"variants": {"type": "array", "minItems": 8, "maxItems": 12, "items": {"type": "object", "properties": {
            "angle": {"type": "string", "enum": ["exaggerate", "reverse", "literalise", "object_feelings", "logical_extreme", "wrong_person_in_charge"]},
            "premise": {"type": "string"}}, "required": ["angle", "premise"]}}}, "required": ["variants"]}
        r = self.ask("premise", prompt("premise", seed=seed, preset=f"{p['name']}: {p.get('description', '')}", humor=json.dumps(p.get("humor", ""))[:900]),
                     sch, max_tokens=1500, temperature=0.9, retries=1)
        pool = [v["premise"].strip() for v in r["variants"] if v.get("premise", "").strip()][:12]
        if len(pool) < 2:
            b["premise"] = pool[0] if pool else seed
            return b
        wins = {x: 0 for x in pool}

        def round_(players):
            pairs = [(players[i], players[i + 1]) for i in range(0, len(players) - 1, 2)]
            sch2 = {"type": "object", "properties": {"verdicts": {"type": "array", "items": {"type": "object", "properties": {
                "pair": {"type": "integer"}, "winner": {"type": "string", "enum": ["A", "B"]}, "why": {"type": "string"}}, "required": ["pair", "winner"]}}},
                "required": ["verdicts"]}
            listing = "\n".join(f"PAIR {k+1}\n  A: {a}\n  B: {bb}" for k, (a, bb) in enumerate(pairs))
            rr = self.ask("tournament", prompt("tournament", pairs=listing, preset=p["name"]), sch2, max_tokens=200 + 90 * len(pairs), temperature=0.2, retries=1)
            got = {v["pair"]: v["winner"] for v in rr["verdicts"]}
            out = []
            for k, (a, bb) in enumerate(pairs):
                w = bb if got.get(k + 1) == "B" else a
                wins[w] += 1
                out.append(w)
            if len(players) % 2:
                out.append(players[-1])
            return out
        players = pool
        while len(players) > 1:  # single-elimination bracket, each round one call; wins rank the field
            players = round_(players)
        ranked = sorted(pool, key=lambda x: -wins[x])
        b["premise"] = ranked[0]
        b["premise_runner_up"] = ranked[1] if len(ranked) > 1 else None
        b["premise_pool"] = pool
        self.log(f"premise: {b['premise']}")
        return b

    def _punch_up(self, chapters):
        """Punch-up pass + self-critique rubric (revise once when any score < 4)."""
        scs = [s for c in chapters for s in c["scenes"]]
        listing = "\n".join(f"{k+1}. {s['say']}" for k, s in enumerate(scs))
        crit = ["hook_by_1_5s", "every_line_showable", "escalation_escalates", "turn_surprising_but_fair", "length_within_preset", "no_cloned_meme", "not_mean_spirited"]
        sch = {"type": "object", "properties": {
            "lines": {"type": "array", "items": {"type": "object", "properties": {"n": {"type": "integer"}, "say": {"type": "string"}}, "required": ["n", "say"]}},
            "scores": {"type": "object", "properties": {c: {"type": "integer", "minimum": 1, "maximum": 5} for c in crit}, "required": crit}},
            "required": ["lines", "scores"]}
        for rnd in range(2):
            try:
                r = self.ask("punchup", prompt("punchup", premise=self.brief.get("premise", ""), script=listing,
                                               words=int(self.brief["minutes"] * 60 * 3.0)), sch, max_tokens=1800, temperature=0.6, retries=1)
            except LLMError as e:
                self.log(f"punch-up skipped ({e})"); return
            for x in r["lines"]:
                if 1 <= x["n"] <= len(scs) and V.nwords(x["say"]) >= 2:
                    scs[x["n"] - 1]["say"] = V.clean_say(x["say"])
            low = {k: v for k, v in r["scores"].items() if v < 4}
            self.stats["comedy_scores"] = r["scores"]
            self.log(f"punch-up round {rnd+1}: scores {r['scores']}")
            if not low:
                return
            listing = "\n".join(f"{k+1}. {s['say']}" for k, s in enumerate(scs)) + "\n\nREVISE: these rubric items scored under 4: " + ", ".join(low)

    def _split_long(self, scenes, limit=42):
        out = []
        for s in scenes:
            sents = re.split(r"(?<=[.!?])\s+", s["say"])
            if V.nwords(s["say"]) <= limit or len(sents) < 2:
                out.append(s); continue
            half, acc = [], 0
            for x in sents:
                if acc + V.nwords(x) > V.nwords(s["say"]) / 2 and half:
                    break
                half.append(x); acc += V.nwords(x)
            rest = sents[len(half):]
            out.append(dict(s, say=" ".join(half)))
            out.append(dict(s, say=" ".join(rest), type="statement", brief=V.clip_words(rest[0], 14), kind="explain", pause=0))
        return out

    def _resize(self, c, ci, target):
        """One rewrite of a chapter's narration toward `target` words, keeping cue phrases."""
        cur = V.wc(c["scenes"])
        direction = ("Shorten: cut repetition, filler and side remarks; keep every worked example and fact." if target < cur else
                     "Lengthen: add worked-example detail or a clearer explanation, never filler.")
        listing = "\n".join(f"{k+1}. say: {s['say']}" + (f"  [keep phrases: {', '.join(sorted(V_find_cues(s.get('visual', {}))))}]" if V_find_cues(s.get("visual", {})) else "")
                            for k, s in enumerate(c["scenes"]))
        sch = {"type": "object", "properties": {"scenes": {"type": "array", "items": {"type": "object", "properties": {"n": {"type": "integer"}, "say": {"type": "string"}},
                                                                                     "required": ["n", "say"]}}}, "required": ["scenes"]}
        try:
            r = self.ask("resize", prompt("resize", target=target, current=cur, direction=direction, chapter=c["title"], scenes=listing), sch,
                         max_tokens=min(6000, int(cur * 2.2) + 400), retries=1)
        except LLMError as e:
            self.log(f"resize chapter {ci+1} skipped ({e})")
            return ci, cur, cur
        for x in r["scenes"]:
            k = x["n"] - 1
            if 0 <= k < len(c["scenes"]) and V.nwords(x["say"]) >= 3:
                s = c["scenes"][k]
                s["say"] = V.clean_say(x["say"])
                if s.get("visual"):
                    V.fix_cues(s["visual"], s["say"])
        return ci, cur, V.wc(c["scenes"])

    def _fix_quiz_pauses(self, chapters):
        for c in chapters:
            for s in c["scenes"]:
                if s["kind"] == "quiz" or re.search(r"\b(pause|predict|think about it|try it)\b", s["say"], re.I) and s["say"].rstrip().endswith("?"):
                    s["pause"] = max(s.get("pause", 0), 2.5)
                s["pause"] = min(4.0, max(0.0, s.get("pause", 0)))

    # --- verify (fact check)
    def do_verify(self):
        if self.comedy():  # fiction by design: the comedy pipeline's self-critique replaces the fact check
            return self.script
        chapters = json.loads(json.dumps(self.script))
        sch = {"type": "object", "properties": {"scenes": {"type": "array", "items": {"type": "object", "properties": {
            "n": {"type": "integer"}, "verdict": {"type": "string", "enum": ["ok", "wrong", "unsupported"]}, "problem": {"type": "string"},
            "fixed_say": {"type": "string"}}, "required": ["n", "verdict"]}}}, "required": ["scenes"]}

        def job(ci):
            c = chapters[ci]
            pids = sorted({i for s in c["scenes"] for i in s["points"]})
            src = self.source_for(pids, limit=2600) if (self.pack or self.research) else "(no sources: judge against well-established knowledge)"
            script = "\n".join(f"{k+1}. {s['say']}" for k, s in enumerate(c["scenes"]))
            n = len(c["scenes"])
            chk = lambda o: [] if len({x["n"] for x in o["scenes"]}) >= n * 0.8 else [f"give a verdict for every scene 1-{n}"]
            r = self.ask("verify", prompt("verify", source=src, script=script, grounding=self.grounding()), sch, check=chk, max_tokens=4000, temperature=0.1)
            return ci, [x for x in r["scenes"] if x.get("verdict") in ("wrong", "unsupported") and x.get("fixed_say")]

        fixes, done = [], 0
        for ci, issues in self.pool.map(job, range(len(chapters))):
            done += 1
            self.progress("verify", done / len(chapters), f"checked chapter {done}/{len(chapters)}")
            for it in issues:
                k = it["n"] - 1
                if 0 <= k < len(chapters[ci]["scenes"]) and V.nwords(it["fixed_say"]) >= 3:
                    sc = chapters[ci]["scenes"][k]
                    new = V.clean_say(it["fixed_say"])
                    if new != sc["say"] and V.nwords(new) <= max(50, V.nwords(sc["say"]) * 2):
                        fixes.append({"chapter": ci + 1, "scene": k + 1, "verdict": it["verdict"], "problem": it.get("problem", ""), "before": sc["say"], "after": new})
                        sc["say"] = new
                        sc["fixed"] = True
        (self.dd / "verify_report.json").write_text(json.dumps(fixes, indent=1, ensure_ascii=False))
        self.stats["fact_fixes"] = len(fixes)
        self.log(f"verify: {len(fixes)} narration fixes")
        return chapters

    # --- visuals: batched per chapter (one call fills up to 6 scenes), per-scene retry only for failures
    def _type_notes(self, t):
        if t == "manim":
            return "manim: pick the template whose args fit the content exactly; args use real values from the narration. Templates:\n" + \
                "\n".join(f"  {n}: {d}" for n, d in sorted(self.cat.manim_docs.items()))
        return TYPE_NOTES.get(t, "")

    def _finish_visual(self, t, v, s, ci, vstats):
        if t == "manim":
            v = {k: x for k, x in (v or {}).items() if x not in (None, "")}
            v["type"] = "manim"
            v = V.secure(v)
            if v.get("template") not in self.cat.manim_docs or not isinstance(v.get("args"), dict) or not v["args"]:
                return None
            a = v["args"]
            known = manim_arg_names(self.cat.manim_docs.get(v["template"], ""))
            if known:
                for k in list(a):
                    if k not in known:
                        alias = {"array": "values", "data": "values", "list": "values", "function": "fn", "f": "fn", "equations": "steps"}.get(k)
                        if alias in known and alias not in a:
                            a[alias] = a.pop(k)
                        else:
                            a.pop(k)
                if known[0] not in a:
                    return None
            if v["template"] == "sorting" and re.search(r"\b(search|find|look(ing)? up)\b", s["say"], re.I) and not re.search(r"\bsort(ing|s)?\b.*\b(algorithm|step|swap)", s["say"], re.I):
                return None
            if v["template"] == "number_line":
                r = a.get("range")
                if isinstance(r, list) and len(r) == 2 and all(isinstance(x, (int, float)) for x in r) and r[1] - r[0] > 24:
                    return None
            v["fallback"] = V.fallback(s["say"], s["brief"], self.script[ci]["title"])
            v["args"].setdefault("title", v.pop("heading", None) or V.clip_words(s["brief"], 6))
            v["args"] = {k: x for k, x in v["args"].items() if x is not None}
            return v
        v = V.secure(V.sanitize(t, v or {}, s["say"], vstats), say=s["say"])
        return v if V.usable(t, v, s["say"]) else None

    def _visual_single(self, t, s, ci, vstats):
        src = self.source_for(s["points"], limit=500) if s["points"] else "(see narration)"
        ex = self.cat.example(t)
        schema = json.loads(json.dumps(self.cat.schema(t)))
        schema.get("properties", {}).pop("type", None)
        try:
            v = self.ask("visual", prompt("visual", title=self.brief["title"], chapter=self.script[ci]["title"], say=s["say"], brief=s["brief"], type=t,
                                          use_for=self.cat.types[t]["use_for"], type_notes=self._type_notes(t),
                                          example=("EXAMPLE: " + json.dumps(ex, ensure_ascii=False)[:800]) if ex else "", source=src),
                         schema, role="fast", check=None if t == "manim" else (lambda o: V.problems(t, o, s["say"])), max_tokens=1500, temperature=0.3, retries=1)
        except LLMError as e:
            self.log(f"visual ({t}) failed ({e}); fallback")
            return None
        return self._finish_visual(t, v, s, ci, vstats)

    def do_visuals(self):
        vstats = {}
        res = {}
        batches = []
        for ci, c in enumerate(self.script):
            cur = []
            for k, s in enumerate(c["scenes"]):
                t = s["type"] if s["type"] in self.cat.types or s["type"] in ("page", "figure") else "statement"
                s = dict(s, type=t)
                if t in ("page", "figure"):
                    res[(ci, k)] = self.page_visual(s, ci)
                    continue
                cur.append((k, s))
                if len(cur) >= 6:
                    batches.append((ci, cur)); cur = []
            if cur:
                batches.append((ci, cur))

        def schema_for(t, n):
            sc = json.loads(json.dumps(self.cat.schema(t)))
            props = dict(sc.get("properties") or {})
            props["type"] = {"type": "string", "enum": [t]}
            props["n"] = {"type": "integer", "enum": [n]}
            return {"type": "object", "properties": props, "required": sorted(set(sc.get("required") or []) | {"type", "n"})}

        def batch(job):
            ci, items = job
            alts = [schema_for(s["type"], j + 1) for j, (k, s) in enumerate(items)]
            sch = {"type": "object", "properties": {"visuals": {"type": "array", "items": {"anyOf": alts}}}, "required": ["visuals"]}
            listing = "\n\n".join(f"SCENE n={j+1}  TYPE: {s['type']} ({self.cat.types[s['type']]['use_for']})\n  narration: \"{s['say']}\"\n  show: {s['brief']}"
                                  for j, (k, s) in enumerate(items))
            tnotes = "\n".join(f"- {t}: {self._type_notes(t)}" for t in sorted({s["type"] for _, s in items}) if self._type_notes(t))
            pts = sorted({p for _, s in items for p in s["points"]})
            src = self.source_for(pts, limit=1400) if pts else "(see narration)"

            def check(o):
                p = []
                got = {x.get("n"): x for x in o.get("visuals", []) if isinstance(x, dict)}
                miss = [j + 1 for j in range(len(items)) if j + 1 not in got]
                if len(miss) > len(items) // 3:
                    p.append(f"missing visuals for scenes {miss}")
                for j, (k, s) in enumerate(items):
                    x = got.get(j + 1)
                    if x and x.get("type") == s["type"] and s["type"] != "manim":
                        p += [f"scene {j+1}: {e}" for e in V.problems(s["type"], x, s["say"])[:3]]
                return p
            try:
                r = self.ask("visual_batch", prompt("visual_batch", title=self.brief["title"], chapter=self.script[ci]["title"], scenes=listing,
                                                    type_notes=tnotes or "(none)", source=src), sch, role="fast", check=check,
                             max_tokens=700 * len(items) + 300, temperature=0.3, retries=1)
                got = {x.get("n"): x for x in r.get("visuals", []) if isinstance(x, dict)}
            except LLMError as e:
                self.log(f"visual batch (chapter {ci+1}) failed ({e}); per-scene")
                got = {}
            out = {}
            for j, (k, s) in enumerate(items):
                x = got.get(j + 1)
                v = None
                if x and x.get("type") == s["type"]:
                    v = self._finish_visual(s["type"], {a: b for a, b in x.items() if a != "n"}, s, ci, vstats)
                if v is None:
                    vstats["retried"] = vstats.get("retried", 0) + 1
                    v = self._visual_single(s["type"], s, ci, vstats)
                if v is None:
                    vstats["fallbacks"] = vstats.get("fallbacks", 0) + 1
                    v = V.fallback(s["say"], s["brief"], self.script[ci]["title"])
                out[(ci, k)] = v
            return out

        done = 0
        for o in self.pool.map(batch, batches):
            res.update(o)
            done += 1
            self.progress("visuals", done / max(1, len(batches)), f"visual batch {done}/{len(batches)}")
        out = [{"title": c["title"], "scenes": [{**s, "visual": res[(ci, k)]} for k, s in enumerate(c["scenes"])]} for ci, c in enumerate(self.script)]
        for c in out:
            V.enforce_variety(c["scenes"])
        n = sum(len(c["scenes"]) for c in out)
        self.stats.update(vstats)
        self.log(f"visuals: {n} scenes in {len(batches)} batches, {vstats}")
        return out

    def page_visual(self, s, ci):
        """Show the real source page cited by the scene (native `page` visual, else an image of it)."""
        byid = {p["id"]: p for p in self.points}
        refs = [byid[i] for i in s["points"] if i in byid]
        if not refs and self.pack:
            m = re.search(r"page\s*(\d+)", s["brief"], re.I)
            src0 = self.pack["sources"][0]["id"]
            refs = [{"source": src0, "page": int(m.group(1))}] if m else []
        if not refs:
            return V.fallback(s["say"], s["brief"], self.script[ci]["title"])
        src, pg = refs[0]["source"], refs[0]["page"]
        # prefer a pack figure whose labels match what the scene talks about (INGEST gives kind/labels/rect)
        if self.pack and ("figure" in self.types or self.cat.native_page):
            want = set(re.findall(r"[a-z]{3,}", (s["brief"] + " " + s["say"]).lower())) - STOP
            best, score = None, 0
            for sec in self.pack.get("sections", []):
                for f in sec.get("figures", []):
                    have = set(re.findall(r"[a-z]{3,}", str(f.get("labels", "")).lower() + " " + str(f.get("caption", "")).lower())) - STOP
                    sc = len(want & have)
                    if sc > score:
                        best, score = f, sc
            if best and score >= 3:
                fs = next((x["source"] for x in self.pack["sections"] if best in x.get("figures", [])), src)
                if "figure" in self.types:
                    return {"type": "figure", "id": best["id"], "title": V.clip_words(s["brief"], 6), "caption": f"{fs} · page {best.get('page')}",
                            "fallback": {"type": "page", "source": fs, "page": best.get("page"), "heading": V.clip_words(s["brief"], 6)}}
                src, pg = fs, best.get("page") or pg
        heading = V.clip_words(re.sub(r"(?i)\b(show|the|page|slide)\b\s*\d*[:,]?", "", s["brief"]).strip(" .:-") or self.script[ci]["title"], 6)
        if "figure" in self.types and self.pack:
            figs = [f for sec in self.pack.get("sections", []) for f in sec.get("figures", []) if f.get("page") == pg and f.get("id")]
            if figs and (s["type"] == "figure" or re.search(r"\b(figure|diagram|table|chart)\b", s["brief"], re.I)):
                f = max(figs, key=lambda f: (f.get("rect") or [0, 0, 0, 0])[2] * (f.get("rect") or [0, 0, 0, 0])[3])
                return {"type": "figure", "id": f["id"], "title": heading, "caption": f"{src} · page {pg}",
                        "fallback": {"type": "page", "source": src, "page": pg, "heading": heading} if self.cat.native_page else V.fallback(s["say"], s["brief"], heading)}
        if self.cat.native_page:
            return {"type": "page", "source": src, "page": pg, "heading": heading}
        rel = packmod.copy_page_asset(self.pd, src, pg)
        if not rel:
            return V.fallback(s["say"], s["brief"], self.script[ci]["title"])
        return {"type": "image", "src": rel, "title": heading, "caption": f"{src} · page {pg}", "shade": "none", "from": [1.0, 50, 30], "to": [1.08, 50, 40]}

    # --- spec
    def do_spec(self):
        b, pr, st = self.brief, self.preset, self.style
        sp = self.short_preset or {}
        fmt = "vertical" if self.mode == "short" else pr.get("format", "landscape")
        theme = self.o.get("theme") or self.cat.theme_name((sp.get("visual_style") or {}).get("theme")) or pr.get("theme") or "chalk"
        if not self.o.get("theme"):
            theme = self.cat.theme_name(theme, "slate")
        voice = self.o.get("voice") or (sp.get("voice") or {}).get("kokoro_voice") or pr.get("voice") or "af_heart"
        speed = float(st.get("speed") or (sp.get("voice") or {}).get("speed") or pr.get("speed", 1.0))
        music = st.get("music") or (sp.get("music") or {}).get("mood") or pr.get("music") or "calm"
        cap_style = st.get("caption_style") or sp.get("caption_style") or ("bold" if fmt == "vertical" else None)
        chapters = []
        byid = {p["id"]: p for p in self.points}
        n = 0
        for ci, c in enumerate(self.scenes):
            scs = []
            for k, s in enumerate(c["scenes"]):
                n += 1
                v = s["visual"]
                sc = {"id": f"c{ci+1}s{k+1}", "say": s["say"], "visual": v}
                refs = sorted({(byid[i]["source"], byid[i]["page"]) for i in s["points"] if i in byid})
                if refs:
                    sc["refs"] = [{"source": a, "page": p} for a, p in refs]
                if s.get("pause"):
                    sc["pause"] = s["pause"]
                if k == 0:
                    sc["transition"] = "zoom" if ci else "fade"
                    if v.get("type") == "title":
                        sc["min"] = 3.5
                scs.append(sc)
            chapters.append({"title": c["title"], "scenes": scs})
        th = theme
        extra = {k2: st[k] for k, k2 in (("accent", "accent"), ("bg", "bg"), ("font", "font")) if st.get(k) and not (k == "bg" and st[k] in ("mesh", "glow"))}
        if extra:
            th = dict(extra, name=theme)
        mood = music if isinstance(music, str) else "calm"
        spec = {"title": b["title"], "mode": self.mode, "format": fmt, "theme": th, "fps": 30, "targetSeconds": int(b["minutes"] * 60),
                "voice": {"voice": voice, "speed": max(0.8, min(1.3, speed))},
                "music": {"mood": "none" if mood in ("none", "off") else mood, "volume": (sp.get("music") or {}).get("volume") or (0.12 if self.mode in SOURCE_MODES else 0.15)},
                "captions": bool(st.get("captions", pr.get("captions", True))), "progress": True, "transition": st.get("transition") or "fade"}
        if mood in ("none", "off"):
            spec["music"] = {"mood": "none", "volume": 0}
        if cap_style:
            spec["captionStyle"] = cap_style
        if fmt == "vertical":
            spec["captionWords"] = 4
        spec["director"] = {"mode": self.mode, "llm": self.llm.describe(), "prompt": self.o.get("prompt"), "generated": time.strftime("%Y-%m-%d %H:%M"),
                            "style": st or None}
        if self.mode == "short":
            spec["director"].update(short_preset=b.get("short_preset"), hook_pattern=b.get("hook_pattern"))
        self.write_spec(spec, chapters)
        self.write_sources(chapters)
        self.log(f"video.json: {n} scenes in {len(chapters)} chapters → {self.pd / 'video.json'}")
        return {"scenes": n}

    def write_spec(self, spec, chapters):
        full = V.secure_spec(dict(spec, chapters=chapters))
        (self.dd / "video.chapters.json").write_text(json.dumps(full, indent=1, ensure_ascii=False))
        if core_supports_chapters():
            out = full
        else:  # legacy engine: flat scenes with a chapter label on each
            flat = []
            for c in chapters:
                for k, s in enumerate(c["scenes"]):
                    flat.append(dict(s, chapter=c["title"]) if k == 0 else dict(s))
            out = dict(spec, scenes=flat)
        (self.pd / "video.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))

    def write_sources(self, chapters):
        od = self.pd / "out"; od.mkdir(exist_ok=True)
        lines = [f"# Sources — {self.brief['title']}", ""]
        if self.pack:
            lines += ["## Documents", ""] + [f"- **{s['id']}**: {s['title']} — {s.get('path', '')}" for s in self.pack["sources"]] + [""]
            lines += ["## Where each chapter comes from", ""]
            for ci, c in enumerate(chapters):
                refs = sorted({(r["source"], r["page"]) for s in c["scenes"] for r in s.get("refs", [])})
                lines.append(f"{ci+1}. **{c['title']}** — " + (", ".join(f"{a} p.{p}" for a, p in refs) or "(connective narration)"))
            lines += ["", "## Scene-level references", ""]
            for ci, c in enumerate(chapters):
                for s in c["scenes"]:
                    if s.get("refs"):
                        lines.append(f"- {s['id']}: " + ", ".join(f"{r['source']} p.{r['page']}" for r in s["refs"]) + f" — \"{V.clip_words(s['say'], 14)}\"")
        else:
            lines += ["No source documents and no web research were used. The script sticks to well-established knowledge;",
                      "verify anything you plan to rely on."]
        (od / "sources.md").write_text("\n".join(lines) + "\n")

    # --- engine stages
    def do_tts(self):
        if hasattr(self.llm, "unload"):  # free the model's RAM for kokoro + Chrome; balance/layout fixes reload it if needed
            self.llm.unload()
        self.engine("tts", self.pd, stage="tts")
        tl = json.loads((self.pd / "timeline.json").read_text())
        self.log(f"narration: {tl['total']:.0f}s (target {self.brief['minutes'] * 60:.0f}s)")
        return {"total": tl["total"]}

    def _chapter_durations(self, spec, tl):
        out, i = [], 0
        chs = json.loads((self.dd / "video.chapters.json").read_text())["chapters"]
        for c in chs:
            n = len(c["scenes"])
            out.append(sum(s["dur"] for s in tl["scenes"][i:i + n]))
            i += n
        return chs, out

    def do_balance(self):
        """Length check: rewrite chapters that run long/short (one or two rounds), keeping cue phrases."""
        target = self.brief["minutes"] * 60
        rounds = []
        for rnd in range(2):
            tl = json.loads((self.pd / "timeline.json").read_text())
            total = tl["total"]
            dev = (total - target) / target
            if abs(dev) <= 0.12 or abs(total - target) < 12:
                break
            full = json.loads((self.dd / "video.chapters.json").read_text())
            chs, durs = self._chapter_durations(full, tl)
            planned = [c["minutes"] * 60 for c in self.plan]
            scale = target / total
            todo = [ci for ci in range(len(chs)) if abs(durs[ci] / max(1, planned[ci] if ci < len(planned) else durs[ci]) - 1) > 0.1] or list(range(len(chs)))
            self.log(f"balance round {rnd+1}: {total:.0f}s vs target {target:.0f}s → rewriting {len(todo)} chapter(s)")

            def job(ci):
                c = chs[ci]
                cur = V.wc(c["scenes"])
                want = planned[ci] / max(1, durs[ci]) if ci < len(planned) else scale
                want = max(0.6, min(1.6, want))
                tgt = int(cur * want)
                direction = "Shorten: cut repetition and side remarks, never the worked examples." if tgt < cur else "Lengthen: add worked-example detail, a concrete check-your-understanding line, or a clearer explanation, never filler."
                listing = "\n".join(f"{k+1}. say: {s['say']}" + (f"  [keep phrases: {', '.join(sorted(catmod_cues(s['visual'])))}]" if catmod_cues(s["visual"]) else "") for k, s in enumerate(c["scenes"]))
                sch = {"type": "object", "properties": {"scenes": {"type": "array", "items": {"type": "object", "properties": {"n": {"type": "integer"}, "say": {"type": "string"}}, "required": ["n", "say"]}}}, "required": ["scenes"]}
                r = self.ask("resize", prompt("resize", target=tgt, current=cur, direction=direction, chapter=c["title"], scenes=listing), sch, max_tokens=6000)
                for x in r["scenes"]:
                    k = x["n"] - 1
                    if 0 <= k < len(c["scenes"]) and V.nwords(x["say"]) >= 3:
                        s = c["scenes"][k]
                        s["say"] = V.clean_say(x["say"])
                        V.fix_cues(s["visual"], s["say"])
                return ci, cur, V.wc(c["scenes"])

            for ci, a, b in self.pool.map(job, todo):
                rounds.append({"round": rnd + 1, "chapter": ci + 1, "words": [a, b]})
            spec = {k: v for k, v in full.items() if k != "chapters"}
            self.write_spec(spec, chs)
            self.write_sources(chs)
            self.engine("tts", self.pd, stage="balance")
        tl = json.loads((self.pd / "timeline.json").read_text())
        self.log(f"length: {tl['total']:.0f}s vs target {target:.0f}s")
        return {"total": tl["total"], "rounds": rounds}

    def do_preview(self):
        """Preview stills + automatic repair of scenes listed in qa/layout_issues.txt (two rounds max)."""
        history = []
        for rnd in range(3):
            self.engine("preview", self.pd, stage="preview")
            f = self.pd / "qa" / "layout_issues.txt"
            txt = f.read_text() if f.exists() else ""
            issues = {}
            for line in txt.splitlines():
                m = re.match(r"scene (\d+): (.*)", line)
                if m:
                    issues.setdefault(int(m.group(1)), []).append(m.group(2))
            history.append({"round": rnd + 1, "issues": sum(len(v) for v in issues.values())})
            if not issues or rnd == 2:
                break
            full = json.loads((self.dd / "video.chapters.json").read_text())
            flat = [s for c in full["chapters"] for s in c["scenes"]]
            self.log(f"preview round {rnd+1}: fixing {len(issues)} scene(s) with layout issues")

            def job(item):
                n, probs = item
                s = flat[n - 1]
                v = s["visual"]
                t = v.get("type")
                if rnd == 1 or t not in self.cat.types or t in ("page", "image"):
                    s["visual"] = self._shrink(v, s["say"])
                    return
                schema = json.loads(json.dumps(self.cat.schema(t)))
                try:
                    nv = self.ask("layout_fix", prompt("layout_fix", say=s["say"], problems="; ".join(probs), visual=json.dumps(v, ensure_ascii=False)),
                                  schema, role="fast", max_tokens=1500, temperature=0.2)
                    nv = V.secure(V.sanitize(t, nv, s["say"]), say=s["say"])
                    s["visual"] = nv if V.usable(t, nv, s["say"]) else self._shrink(v, s["say"])
                except LLMError:
                    s["visual"] = self._shrink(v, s["say"])

            list(self.pool.map(job, sorted(issues.items())))
            spec = {k: v for k, v in full.items() if k != "chapters"}
            self.write_spec(spec, full["chapters"])
        return {"rounds": history}

    def _shrink(self, v, say):
        """Deterministic tightening: fewer items, fewer words."""
        v = json.loads(json.dumps(v))
        for k, n in (("heading", 5), ("title", 6), ("subtitle", 8), ("text", 14), ("caption", 8), ("sub", 6)):
            if isinstance(v.get(k), str):
                v[k] = V.clip_words(v[k], n)
        for key in ("items", "steps", "events", "nodes", "data", "notes", "stats"):
            if isinstance(v.get(key), list):
                v[key] = v[key][:4]
                for it in v[key]:
                    if isinstance(it, dict):
                        for f in ("text", "title", "label"):
                            if isinstance(it.get(f), str):
                                it[f] = V.clip_words(it[f], 7)
                        it.pop("sub", None)
        if isinstance(v.get("items"), list):
            v["items"] = [V.clip_words(x, 7) if isinstance(x, str) else x for x in v["items"]]
        if v.get("type") == "code":
            v["code"] = "\n".join(v.get("code", "").split("\n")[:12])
        if v.get("type") == "diagram":
            ids = {n["id"] for n in v.get("nodes", [])}
            v["edges"] = [e for e in v.get("edges", []) if e["from"] in ids and e["to"] in ids]
        for side in ("left", "right"):
            if isinstance(v.get(side), dict):
                v[side]["items"] = [V.clip_words(x, 6) for x in v[side].get("items", [])[:3]]
        return v

    def do_make(self):
        if hasattr(self.llm, "unload"):  # give Chrome/ffmpeg/manim the model's RAM
            self.llm.unload()
        self.engine("make", self.pd, stage="make")
        outs = sorted((self.pd / "out").glob("*.mp4"), key=lambda p: p.stat().st_mtime)
        return str(outs[-1]) if outs else None


STOP = {"the", "and", "for", "with", "this", "that", "from", "into", "show", "shows", "page", "slide", "diagram", "figure", "what", "when",
        "then", "your", "you", "are", "was", "how", "its", "their", "one", "two", "all", "each", "not", "but", "can", "has", "have"}


def manim_arg_names(doc):
    """Arg names from a template docstring like "args: values [5,2,8,…], algorithm bubble|…, title"."""
    m = re.search(r"args:\s*(.*)", doc)
    if not m:
        return []
    text, depth, buf, parts = m.group(1), 0, "", []
    for ch in text:
        depth += ch in "[{(" and 1 or 0
        depth -= ch in "]})" and 1 or 0
        if ch == "," and depth == 0:
            parts.append(buf); buf = ""
        else:
            buf += ch
    parts.append(buf)
    names = []
    for x in parts:
        for n in re.findall(r"^\s*([a-z_]+)(?:/([a-z_]+))?", x):
            names += [y for y in n if y]
    return names


def engine_env():
    """Environment for engine subprocesses: TinyTeX/venv/homebrew on PATH (as ~/VideoStudio/bin/env.sh sets) for manim LaTeX."""
    env = dict(os.environ)
    home = Path(env.get("STUDIO_HOME", Path.home() / "VideoStudio")).expanduser()
    extra = [str(Path.home() / "Library/TinyTeX/bin/universal-darwin"), str(home / ".venv/bin"), "/opt/homebrew/bin"]
    f = home / "bin" / "env.sh"
    if f.exists():
        m = re.search(r'export PATH="([^"]+)"', f.read_text())
        if m:
            extra = [x.replace("$HOME", str(Path.home())) for x in m.group(1).split(":") if x and x != "$PATH"] + extra
    have = env.get("PATH", "").split(":")
    env["PATH"] = ":".join(dict.fromkeys([x for x in extra if Path(x).exists() and x not in have] + have))
    return env


def catmod_cues(v):
    return {c for c in V_find_cues(v)}


def V_find_cues(o, acc=None):
    acc = set() if acc is None else acc
    if isinstance(o, dict):
        for k, x in o.items():
            if k == "cue" and isinstance(x, str):
                acc.add(x)
            else:
                V_find_cues(x, acc)
    elif isinstance(o, list):
        for x in o:
            V_find_cues(x, acc)
    return acc


TYPE_NOTES = {
    "diagram": "Nodes: short labels (1-3 words), x and y in percent of the frame (inputs left, outputs right; trees top to bottom). Edges reference node ids.",
    "flow": "Steps: title 1-4 words, text up to 10 words. One step per stage of the process, in order.",
    "code": "Code: real, syntactically valid, at most 12 lines, copied from the source when it has code. highlight: line numbers (1-based) to emphasise, cued to when the narration talks about them.",
    "equation": "latex: valid LaTeX for the formula only (no $ signs). notes: what each part means, cued to the narration.",
    "chart": "Only real numbers from the source or narration. bar/hbar/donut use data; line uses labels and series.",
    "stat": "value is a number (no units inside it); put units in prefix/suffix; label says what it counts.",
    "compare": "left = the wrong / old / A side, right = the right / new / B side; tone bad for wrong, good for right.",
    "statement": "text: one short sentence or question; wrap the payoff phrase in ==double equals==. sub: optional small line.",
    "title": "kicker: 1-3 word topic label; title: the title with one **accented** word; subtitle optional.",
    "checklist": "items: 3-5 short recap lines, each a complete takeaway.",
    "outro": "title: the takeaway in under 8 words; subtitle: one supporting line; cta optional.",
    "bullets": "items: 2-5 parallel items; cue each to the word that introduces it.",
    "cards": "items: 2-5 cards, each with an emoji icon, a 1-3 word title and a short text.",
    "timeline": "events: 2-6 with date, title, short text, in order.",
}
