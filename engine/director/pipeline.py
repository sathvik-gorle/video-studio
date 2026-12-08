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
        self.types = self.cat.allowed(self.mode, has_pages=self.has_pages, local=self.llm.name not in ("claude", "api"))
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


# =============================================================================================================================
# Style shorts: duo (host + robot sidekick), inkstory (sourced true story, ink cartoon), mathshort (animated math / CS).
# The local model writes only an OUTLINE (schema-constrained, fenced data in, JSON out); everything here validates and repairs
# it deterministically, then the style's own make_spec builds video.json, which goes through validate.secure_spec like every
# other style. Same [[progress]] / [[item]] / [[done]] protocol, director.series and director/caption.json as the low-poly
# director (lowpoly.py), whose history / series / music helpers are reused.
# =============================================================================================================================
STYLE_SHORTS = ("duo", "inkstory", "mathshort")
DUO_WPS = 2.65        # measured words per second of finished video (length.RATES; 4 duo shorts @1.08)
INK_WPS = 2.52        # measured (inkstory @1.10-1.12); the old 3.5 was a speech-only rate and made targets ~35 % too long
_CTRL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f​-‏ -‮⁦-⁩﻿]")
_URL = re.compile(r"\b(?:https?|ftp|file|javascript|vbscript|data)\s*:\S*|\bwww\.\S+", re.I)
_PATH = re.compile(r"(?:^|(?<=\s))(?:\.{1,2}/|~/|/)(?:[\w.\-]+/)*[\w.\-]*|\b[A-Za-z]:\\\S*|\b[\w\-]+\.(?:json|js|mjs|py|sh|bash|zsh|html?|exe|bat|mp4|png|jpe?g|txt|env|plist)\b", re.I)
_TAG = re.compile(r"<\s*/?\s*[A-Za-z!?][^>]{0,300}>|&(?:[a-z]+|#\d+);", re.I)
_STAGEDIR = re.compile(r"\*[^*]{0,80}\*|\([^)]{0,120}\)|\[[^\]]{0,120}\]|\{[^}]{0,200}\}")
_EMOJI = re.compile(r"[\U0001F000-\U0001FAFF☀-➿️‍]")
_JUNK = re.compile(r"[<>{}\[\]`\\|$^~=#@*_]")
VOICE_ID = re.compile(r"^[a-z]{2}_[a-z]+$", re.I)
NAME_RE = re.compile(r"^[A-Z][a-z]{1,11}(?: Bot)?$")
BRANDS = {w.lower() for w in """iPhone iPad MacBook Google Android YouTube Gmail Microsoft Xbox Amazon Facebook Instagram WhatsApp TikTok ByteDance Snapchat
Twitter Tesla SpaceX Netflix Disney Pixar Nintendo Pokemon Pokémon PlayStation Samsung Huawei Xiaomi OpenAI ChatGPT Anthropic Copilot Nvidia AMD Uber
Lyft Airbnb Spotify Walmart Costco IKEA Starbucks McDonald's McDonalds KFC Coca-Cola Pepsi Nike Adidas Gucci Rolex Ferrari Lamborghini Porsche BMW
Toyota Boeing Airbus Roblox LEGO Minecraft Fortnite Reddit Twitch LinkedIn PayPal Venmo Mastercard Bitcoin Dogecoin Robinhood Shein Temu Duolingo""".split()}
BRANDS_CAP = set("""Apple Mac Windows Alexa Kindle Meta Threads Claude Gemini Intel Mario Marvel Target Burger Coke Ford Discord Zoom Slack Visa Ethereum
Alphabet Sony Oreo Lexus Jeep Dove Shell""".split())  # ordinary words too: a brand only when capitalised
PEOPLE = {w.lower() for w in """Musk Bezos Zuckerberg Gates Jobs Cook Pichai Altman Nadella Buffett Trump Biden Obama Putin Xi Modi Sunak Starmer Macron Merkel
Swift Beyonce Beyoncé Kardashian Drake Rihanna Bieber Ronaldo Messi LeBron Jordan Oprah MrBeast Rogan Tate Kanye Ye Einstein Newton Tesla Edison Hawking
Feynman Curie Darwin Shakespeare Napoleon Hitler Stalin""".split()} - {"tesla", "jordan", "cook", "jobs", "gates", "swift", "ye", "xi"}
PEOPLE_FULL = re.compile(r"\b(?:Elon Musk|Jeff Bezos|Mark Zuckerberg|Bill Gates|Steve Jobs|Tim Cook|Taylor Swift|Michael Jordan|Nikola Tesla|Albert Einstein|"
                         r"Isaac Newton|Donald Trump|Joe Biden|Barack Obama|Xi Jinping|Kim Kardashian|Kanye West)\b", re.I)
TITLED = re.compile(r"\b(?:Mr|Mrs|Ms|Dr|Prof|Professor|President|Senator|Governor|King|Queen|Prince|Princess|Sir|Lady|CEO|Pope)\.?\s+[A-Z][a-z]+")
PROTECTED = re.compile(
    r"\b(?:muslims?|islam\w*|christians?|christianity|jews?|jewish|judaism|hindus?|hinduism|buddhists?|sikhs?|catholics?|mormons?|atheists?|"
    r"black people|white people|brown people|asians?|africans?|mexicans?|latinos?|latinas?|hispanics?|arabs?|gypsy|gypsies|immigrants?|refugees?|"
    r"gays?|lesbians?|trans(?:gender)?|queers?|disabled|autistic|retard\w*|cripple\w*|midgets?|"
    r"(?:women|men|girls|boys|old people|boomers|millennials)\s+(?:are|always|never|can't|cannot|just)|"
    r"(?:chinese|indian|french|german|american|british|russian|japanese|korean|italian|irish|polish|nigerian)\s+(?:people|guys|folks|are|always|never))\b", re.I)
GREETING = re.compile(r"^\s*(?:hey\b|hi\b|hello\b|welcome\b|what'?s up\b|today\b|in this (?:video|short|clip)\b|so,|okay\b|ok\b|alright\b|let'?s (?:talk|dive|look|see|watch)\b|"
                      r"watch\b|look at\b|here'?s\b|here is\b|this is\b|meet\b|imagine\b|"
                      r"let me\b|did you know\b|have you ever wondered\b|ever wondered\b|quick question\b)", re.I)
CLAIM = re.compile(r"\d|%|\b(?:never|nobody|no one|nothing|every|everyone|everything|always|actually|wrong|myth|secret|most|only|least|fastest|slowest|"
                   r"bet|think|thinks|guess|believe|expect|can't|cannot|won't|isn't|doesn't|zero|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|"
                   r"thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|dozen|dozens|"
                   r"hundreds|thousands|millions|billions|trillion|"
                   r"biggest|smallest|first|last|impossible|lie|lies|lying|truth|really|billion|million|thousand|hundred|half|twice|times|zero|"
                   r"faster|slower|hotter|colder|heavier|lighter|more|less|melted|exploded|broke|backwards|instantly)\b", re.I)


def _w(s):
    return re.findall(r"[A-Za-z0-9'’%$.-]+", str(s or ""))


def spoken(s, max_words=None):
    """Model-written text -> a safe spoken line: no markup, links, paths, stage directions, control chars or emoji."""
    if isinstance(s, (dict, list, tuple)) or s is None:
        return ""
    s = _CTRL.sub(" ", str(s)[:2000])
    s = _TAG.sub(" ", s)
    s = _URL.sub(" ", s)
    s = _PATH.sub(" ", s)
    s = _STAGEDIR.sub(" ", s)
    s = _EMOJI.sub("", s)
    s = re.sub(r"^\s*(?:host|sidekick|narrator|[A-Z][a-z]{1,11})\s*:\s+", "", s)  # "Maya: ..." speaker prefixes
    s = _JUNK.sub(" ", s)
    s = re.sub(r"\s+", " ", s).strip(" -–—,;:")
    if not re.search(r"[A-Za-z]", s):
        return ""
    s = V.clean_say(s)
    if max_words:
        s = clip_sentence(s, max_words)
    return s


def clip_sentence(s, n):
    """At most n words, cut at the last sentence end that fits, else at n words (then a full stop)."""
    w = s.split()
    if len(w) <= n:
        return s
    head = " ".join(w[:n])
    m = list(re.finditer(r"[.!?](?=\s|$)", head))
    if m and len(head[:m[-1].end()].split()) >= max(3, n // 2):
        return head[:m[-1].end()]
    return V.clip_words(head, n).rstrip(",;:—- ") + "."


def text_flags(s, allow=(), people_in_source=()):
    """What a model-written line may not carry (each item is fed back to the model in a repair round)."""
    s = str(s or "") if not isinstance(s, (dict, list)) else ""
    out = []
    if len(s) > 400:
        out.append("is far too long")
    if _TAG.search(s) or re.search(r"[<>{}`\\]", s):
        out.append("contains markup or code characters")
    if _URL.search(s):
        out.append("contains a link")
    if _PATH.search(s):
        out.append("contains a file name or path")
    if any(VOICE_ID.match(t) for t in re.findall(r"[A-Za-z]{2}_[A-Za-z]+", s)):
        out.append("contains an internal id")
    low = {t.lower().strip("'’.") for t in re.findall(r"[A-Za-z][A-Za-z'’.\-]+", s)}
    allow_l = {a.lower() for a in allow}
    caps = {t.strip("'’.") for t in re.findall(r"(?<![.!?]\s)(?<!^)\b[A-Z][a-z]+", s)}
    b = sorted(((low & BRANDS) | {c.lower() for c in caps & BRANDS_CAP}) - allow_l)
    if b:
        out.append("names a brand/company/product (" + ", ".join(b[:3]) + "): use a generic description")
    p = sorted((low & PEOPLE) - allow_l)
    m = PEOPLE_FULL.search(s) or TITLED.search(s)
    if p or m:
        out.append("names a real person (" + (", ".join(p[:2]) or m.group(0)) + "): use a role instead")
    for nm in people_in_source:
        if nm and re.search(r"\b" + re.escape(nm) + r"\b", s) and nm.lower() not in allow_l:
            out.append(f"names a real person from the source ({nm}): use their role instead")
            break
    if PROTECTED.search(s):
        out.append("mentions a group of people (religion, ethnicity, nationality, gender, sexuality or disability): leave groups out")
    return out


def scrub(s, people_in_source=()):
    """Last-resort deterministic repair after the model's repair rounds: brands and real names become generic words."""
    s = PEOPLE_FULL.sub("someone", s)
    s = TITLED.sub("someone", s)
    for nm in sorted(people_in_source, key=len, reverse=True):
        if nm:
            s = re.sub(r"\b" + re.escape(nm) + r"\b", "someone", s)
    toks = re.split(r"(\s+)", s)
    out = []
    for t in toks:
        k = t.lower().strip("'’.,!?;:")
        if k in BRANDS:
            t = re.sub(re.escape(t.strip(".,!?;:")), "a big company", t)
        elif k in PEOPLE:
            t = re.sub(re.escape(t.strip(".,!?;:")), "someone", t)
        out.append(t)
    return "".join(out)


def hook_problems(say):
    w = say.split()
    p = []
    if len(w) > 12:
        p.append(f"line 1 is the hook: at most 12 words (it has {len(w)})")
    if GREETING.match(say):
        p.append("the hook must start the topic immediately: no greeting, no 'watch…', 'here's', 'today', 'in this video' or 'did you know'")
    if "?" not in say and not CLAIM.search(say):
        p.append("the hook must ask a sharp question or state a specific, surprising claim")
    return p


def fix_hook(say):
    """Deterministic last resort: drop a greeting, keep the first sentence/question, at most 12 words."""
    s = GREETING.sub("", say).strip(" ,.!-")
    s = s[:1].upper() + s[1:] if s else say
    first = re.split(r"(?<=[.!?])\s+", s)[0]
    s = clip_sentence(first, 12)
    if "?" not in s and not CLAIM.search(s):
        s = s.rstrip(".!") + "? Really?"
        s = clip_sentence(s, 12)
    return s


def name_ok(n):
    """A character name: one capitalised word (letters), not a voice id, a brand or a real person."""
    return isinstance(n, str) and bool(NAME_RE.match(n)) and n.lower() not in BRANDS and n.lower() not in PEOPLE and not VOICE_ID.match(n)


def _sim(a, b):
    from .feedback import similar
    return similar(a or "", b or "")


def near_dup(x, others, thr=0.5):
    return any(_sim(x, o) >= thr for o in others if o)


# ---------------------------------------------------------------------------------------------------- duo outline
DUO_EXTRA = [
    {"who": "sidekick", "beat": "asks the sharp follow-up question a viewer would ask next", "emote": "thinking", "icon": "question"},
    {"who": "host", "beat": "answers with one concrete example or number", "emote": "neutral", "gesture": "palms"},
    {"who": "sidekick", "beat": "tries to apply it and gets it slightly wrong", "emote": "smug", "icon": "idea"},
    {"who": "host", "beat": "corrects it: the common mistake people make", "emote": "skeptical", "gesture": "point", "sticker": {"text": "MISTAKE", "tone": "warning"}},
    {"who": "sidekick", "beat": "asks where this shows up in real life", "emote": "confused", "icon": "question"},
    {"who": "host", "beat": "one specific real-world use", "emote": "happy", "gesture": "palms", "sticker": {"text": "REAL LIFE", "tone": "fact"}},
]
DUO_ROTATE = ["myth_vs_fact", "is_it_true", "eli5", "three_reasons", "quiz_bot", "hot_take"]  # news_30s needs current sources: only on request


def duo_beats(fmt, seconds):
    """The format's beats, plus real extra beats (follow-up, example, mistake, real use) inserted before the takeaway when
    the target length needs them; >= 61 s always gets at least four."""
    from . import duo
    base = [dict(b) for b in duo.FORMATS[fmt]["beats"]]
    want = round(float(seconds) * DUO_WPS / 11.5)
    k = max(0, min(len(DUO_EXTRA), want - len(base)))
    if seconds >= 61:
        k = max(k, 4)
    return base[:-1] + [dict(b) for b in DUO_EXTRA[:k]] + base[-1:]


def duo_schema(n):
    from . import duo
    gest = duo.GESTURES + ["count:1", "count:2", "count:3"]
    line = {"type": "object", "properties": {
        "who": {"type": "string", "enum": ["host", "sidekick"]}, "say": {"type": "string"},
        "stance": {"type": "string", "enum": ["assert", "myth", "guess", "question", "reaction"]},
        "facts": {"type": "array", "maxItems": 4, "items": {"type": "string"}},
        "emote": {"type": "string", "enum": duo.EMOTES}, "gesture": {"type": "string", "enum": gest}, "icon": {"type": "string", "enum": duo.ICONS},
        "sticker": {"type": "object", "properties": {"text": {"type": "string"}, "tone": {"type": "string", "enum": duo.TONES}}, "required": ["text"]}},
        "required": ["who", "say", "stance", "facts"]}
    return {"type": "object", "properties": {"title": {"type": "string"},
                                             "lines": {"type": "array", "minItems": n, "maxItems": n + 1, "items": line},
                                             "caption": {"type": "string"}, "hashtags": {"type": "array", "items": {"type": "string"}, "maxItems": 6}},
            "required": ["title", "lines"]}


def repair_duo(raw, beats, host, bot, avoid_hooks=(), final=False, words=None):
    """Model outline -> (clean lines, problems). Speaker, emote, gesture, icon and sticker are allowlisted (falling back to the
    beat's own); spoken text is cleaned and capped at 16 words; hook, brands, people, groups and repeats are checked.
    final=True applies the deterministic last-resort repairs instead of only reporting."""
    from . import duo
    raw = raw if isinstance(raw, dict) else {}
    lines_in = [x for x in (raw.get("lines") or []) if isinstance(x, dict)] if isinstance(raw.get("lines"), list) else []
    probs = []
    if len(lines_in) < len(beats) - 1:
        probs.append(f"write exactly {len(beats)} lines, one per beat (got {len(lines_in)})")
    lines_in = lines_in[:len(beats) + 1]
    allow = {host, bot}
    out = []
    for i, ln in enumerate(lines_in):
        b = beats[min(i, len(beats) - 1)]
        rs = ln.get("say")
        fl = text_flags(rs, allow)
        say = spoken(rs)
        nw = len(say.split())
        if fl:
            probs += [f"line {i + 1} {f}" for f in fl]
        if nw > 16:
            probs.append(f"line {i + 1} has {nw} words (max 16)")
        if nw < 2:
            probs.append(f"line {i + 1} is empty")
        if final:
            say = scrub(clip_sentence(say, 16))
            if PROTECTED.search(say) or len(say.split()) < 2:
                continue  # a line about a group of people is dropped, never shipped
        who = str(ln.get("who") or "").strip().lower()
        if who in ("bot", "robot", bot.lower()):
            who = "sidekick"
        elif who == host.lower():
            who = "host"
        if who not in ("host", "sidekick"):
            who = b["who"]
        L = {"who": who, "say": say}
        if isinstance(ln.get("facts"), list):
            L["facts"] = [str(x).strip().upper()[:4] for x in ln["facts"][:4] if re.fullmatch(r"\s*[Ff]\d{1,2}\s*", str(x))]
        st0 = str(ln.get("stance") or "").lower()
        if st0 in ("assert", "myth", "guess", "question", "reaction"):
            L["stance"] = st0
        em = str(ln.get("emote") or "").lower()
        L["emote"] = em if em in duo.EMOTES else b.get("emote", "neutral")
        g = str(ln.get("gesture") or "").lower()
        if re.fullmatch(r"count:[1-5]", g) or g in duo.GESTURES:
            L["gesture"] = g
        elif b.get("gesture") and who == "host":
            L["gesture"] = b["gesture"]
        ic = str(ln.get("icon") or "").lower()
        if ic in duo.ICONS and who == "sidekick":
            L["icon"] = ic
        elif b.get("icon") and who == "sidekick":
            L["icon"] = b["icon"]
        st = ln.get("sticker")
        stx = st.get("text") if isinstance(st, dict) else (st if isinstance(st, str) else None)
        stx = re.sub(r"[^A-Z0-9%$!?.,' +\-x]", "", str(stx or "").upper()).strip()
        if stx and len(stx) <= 14 and len(stx.split()) <= 2:
            L["sticker"] = {"text": stx, **({"tone": st["tone"]} if isinstance(st, dict) and st.get("tone") in duo.TONES else {})}
        elif b.get("sticker"):
            L["sticker"] = dict(b["sticker"])
        out.append(L)
    if out:
        hp = hook_problems(out[0]["say"])
        probs += hp
        if near_dup(out[0]["say"], avoid_hooks, 0.45):
            probs.append("the hook repeats an earlier short's hook: find a different angle")
        if final and hp:
            out[0]["say"] = fix_hook(out[0]["say"])
        whos = [l["who"] for l in out]
        if "sidekick" not in whos or "host" not in whos:
            probs.append("both the host and the sidekick must speak")
    seen = []
    for i, l in enumerate(out):
        k = re.sub(r"\W+", " ", l["say"].lower()).strip()
        if k in seen or (len(k.split()) > 4 and near_dup(k, seen, 0.8)):
            probs.append(f"line {i + 1} repeats an earlier line")
        seen.append(k)
    tot = sum(len(l["say"].split()) for l in out)
    if words and out and tot < 0.72 * words:
        probs.append(f"far too short: {tot} spoken words; write about {words} (host lines 10-16 words with a concrete fact, sidekick lines 4-10)")
    return out, probs


# ---------------------------------------------------------------------------------------------------- ink outline
INK_SETS = ["town", "downtown", "suburb", "rooftop", "parking_lot", "beach", "airport", "cafe", "office", "classroom", "library", "campus",
            "bank", "garage", "lecture_hall", "server_room"]
INK_DO = ["react", "look", "point", "show", "shrug", "nod", "panic", "cheer", "walk", "run", "think", "facepalm", "laugh", "wave", "talk",
          "phone", "read", "type", "jump", "fall", "spin", "clap", "carry", "drop", "eat", "drink", "slam", "trip", "check_watch"]
INK_EXPR = ["neutral", "happy", "smug", "bored", "deadpan", "confused", "shock", "surprised", "panic", "angry", "sad", "determined", "proud", "disgusted"]


def ink_shape(seconds):
    s = float(seconds or 40)
    n_beats = 3 if s < 50 else (4 if s < 61 else 6)
    max_words = 20 if s < 61 else 22
    return n_beats, max_words


def ink_schema(n_beats, verbs, exprs):
    from . import inkstory
    beat = {"type": "object", "properties": {
        "beat": {"type": "string", "enum": inkstory.BEATS}, "say": {"type": "string"}, "evidence": {"type": "string"},
        "who": {"type": "string"}, "do": {"type": "string", "enum": verbs}, "expr": {"type": "string", "enum": exprs}, "cue": {"type": "string"},
        "subject": {"type": "string"}, "sticker": {"type": "string"}, "sticker_cue": {"type": "string"}}, "required": ["beat", "say", "who", "do"]}
    cast = {"type": "object", "properties": {"name": {"type": "string"}, "look": {"type": "string"}}, "required": ["name"]}
    n = 7 + n_beats
    return {"type": "object", "properties": {
        "title": {"type": "string"}, "set": {"type": "string", "enum": INK_SETS}, "time": {"type": "string", "enum": ["day", "morning", "golden", "dusk", "night"]},
        "cast": {"type": "array", "minItems": 2, "maxItems": 3, "items": cast}, "hero": {"type": "string"},
        "beats": {"type": "array", "minItems": n - 1, "maxItems": n + 1, "items": beat},
        "caption": {"type": "string"}, "hashtags": {"type": "array", "items": {"type": "string"}, "maxItems": 6}},
        "required": ["title", "set", "cast", "hero", "beats"]}


def _norm_txt(s):
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]+", " ", str(s or "").lower())).strip()


NUM_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
             "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "hundred": 100}


NOT_SURNAME = set("""Bridge Street Tower Building House Hall River Lake Bay Park Company Corporation University College Station Island Road Avenue
Square Fire Department Smog Flood Museum Institute Centre Center Council Times News Post Journal Herald Express Society Railway Airport Harbour Harbor
Canal Dam Mine Works Hotel Theatre Theater Church Cathedral Palace Castle Gardens Valley Mountain County City State Kingdom Republic Ocean Sea Gate
Narrows Plaza Office Agency Service Board Commission Committee Authority Group Limited Ltd Inc Brothers Market Exchange Bank School Hospital""".split())


ROLE_WORDS = {"engineer", "reporter", "journalist", "architect", "designer", "owner", "driver", "manager", "professor", "scientist", "inventor",
              "chemist", "physicist", "witness", "shopkeeper", "worker", "officer", "doctor", "pilot", "captain", "the", "a", "an", "in", "on", "when"}


def source_people(text):
    """Surnames (and full names) the source uses for PEOPLE, so the script can avoid real names: a capitalised pair near a
    role / speech word whose second word is not a place or organisation noun and also appears on its own."""
    text = text or ""
    out = set()
    role = r"(?:said|says|told|according to|reporter|journalist|engineer|architect|designer|owner|driver|manager|professor|scientist|inventor|chemist|physicist|Mr|Mrs|Ms|Dr|Sir)"
    for m in re.finditer(r"(?=\b([A-Z][a-z]{2,})\s+([A-Z][a-z]{2,})\b)", text):
        first, last = m.group(1), m.group(2)
        if last in NOT_SURNAME or first in NOT_SURNAME or first.lower() in ROLE_WORDS or last.lower() in ROLE_WORDS:
            continue
        end = m.start() + len(first) + 1 + len(last)
        ctx = text[max(0, m.start() - 50): end + 50]
        if not re.search(role, ctx):
            continue
        rest = text[:m.start()] + " " + text[end:]
        if re.search(r"\b" + re.escape(last) + r"\b(?!\s+[A-Z])", rest) or re.search(r"\bsaid\b", ctx):
            out.add(last)
            out.add(f"{first} {last}")
    return sorted(out)


def mass_casualty(text):
    """True when the source is about an event in which people died (ink comedy shorts skip tragedies)."""
    t = (text or "")[:12000]
    return bool(re.search(r"\b(?:\d[\d,]*|several|many|hundreds|thousands|dozens|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)\s+"
                          r"(?:people|persons|workers|passengers|residents|men|women|children|lives)?\s*(?:were\s+|had\s+)?(?:killed|died|dead|lost their lives)\b|"
                          r"\b(?:killed|killing|claimed)\s+(?:at least\s+|about\s+|some\s+|over\s+|more than\s+|an estimated\s+)?\d[\d,]*|"
                          r"\b(?:death toll|fatalities|deaths of (?:around |about |some |over |more than |at least |an estimated )?\d|\d[\d,]* deaths)\b|"
                          r"\b(?:perished|drowned|were killed|was killed|lost their lives|loss of life|died within|survivors? of the|"
                          r"massacre|crash(?:ed)? killing)\b", t, re.I))


def _grams(words, n=3):
    return {" ".join(words[i:i + n]) for i in range(len(words) - n + 1)}


def evidence_ok(ev, src_n, src_grams):
    """An 'evidence' phrase is copied from the source: exact (normalised) or at least 60% of its word triples are."""
    ev = _norm_txt(ev)
    w = ev.split()
    if len(w) < 3:
        return False
    if ev in src_n:
        return True
    g = _grams(w)
    return bool(g) and len(g & src_grams) / len(g) >= 0.6


def repair_ink(raw, source, n_beats, max_words, people=(), avoid_hooks=(), final=False, words=None):
    """Ink outline -> (clean outline for inkstory.make_spec, problems). Facts are tied to the source: each factual beat's
    evidence must be a phrase of the source and every number spoken must appear in it."""
    from . import inkstory
    raw = raw if isinstance(raw, dict) else {}
    probs = []
    src_n = _norm_txt(source)
    src_grams = _grams(src_n.split())
    src_nums = set(re.findall(r"\d+(?:\.\d+)?", (source or "").replace(",", "")))
    cast, names = [], []
    for c in (raw.get("cast") or [])[:3] if isinstance(raw.get("cast"), list) else []:
        raw_nm = c.get("name") if isinstance(c, dict) else c
        raw_nm = str(raw_nm or "").strip() if isinstance(raw_nm, (str, int)) else ""
        nm = raw_nm[:1].upper() + raw_nm[1:].lower() if re.fullmatch(r"[A-Za-z]{2,12}", raw_nm) else ""
        if not name_ok(nm) or nm in people or any(nm == p.split()[-1] for p in people):
            probs.append(f"cast name {str(c)[:30]!r} must be an invented one-word role (Driver, Engineer), not a real name or id")
            nm = ["Witness", "Engineer", "Reporter"][len(cast) % 3]
        if nm in names:
            continue
        names.append(nm)
        look = [{"hair": "short", "top": "#2f7fc1"}, {"body": "round", "hair": "bald", "accessory": ["apron"]},
                {"hair": "bob", "top": "#f2b33a", "accessory": ["glasses"]}][len(cast) % 3]
        cast.append(dict({"name": nm, "at": ["street", "lobby", "food cart"][len(cast) % 3]}, **look))
    if len(cast) < 2:
        probs.append("give 2-3 cast members named by role")
        for nm in ("Witness", "Engineer"):
            if nm not in names and len(cast) < 2:
                names.append(nm)
                cast.append({"name": nm, "hair": "short", "at": "street"})
    hero = raw.get("hero") if raw.get("hero") in names else names[0]
    cast[names.index(hero)]["role"] = "hero"
    beats_in = [b for b in (raw.get("beats") or []) if isinstance(b, dict)] if isinstance(raw.get("beats"), list) else []
    ordered, missing = inkstory.order_beats(beats_in)
    if missing:
        probs.append("missing beats: " + ", ".join(missing))
    nb = sum(1 for b in ordered if b["beat"] == "beat")
    if nb < n_beats - 1:
        probs.append(f"write {n_beats} escalating 'beat' beats (got {nb})")
    beats, grounded, factual = [], 0, 0
    for i, b in enumerate(ordered[:7 + n_beats + 1]):
        kind = b["beat"]
        rs = b.get("say")
        fl = text_flags(rs, set(names), people)
        say = spoken(rs)
        nw = len(say.split())
        lim = 12 if kind == "hook" else max_words
        if fl:
            probs += [f"{kind} beat {f}" for f in fl]
        if nw > lim:
            probs.append(f"{kind} beat has {nw} words (max {lim})")
        if nw < 2:
            probs.append(f"{kind} beat is empty")
            continue
        if kind in ("setting", "beat", "consequence"):
            factual += 1
            if evidence_ok(b.get("evidence"), src_n, src_grams):
                grounded += 1
            else:
                probs.append(f"{kind} beat: 'evidence' must be an exact 3-8 word phrase copied from the SOURCE")
        bad_nums = [n for n in re.findall(r"\d+(?:\.\d+)?", say.replace(",", "")) if n not in src_nums]
        for num in bad_nums:
            probs.append(f"{kind} beat says {num}, which is not in the SOURCE")
        if final:
            if bad_nums:  # an unsourced number in a true story: drop the sentences that carry it
                keep = [x for x in re.split(r"(?<=[.!?])\s+", say) if not any(n in x.replace(",", "") for n in bad_nums)]
                say = " ".join(keep).strip()
                if len(say.split()) < 2:
                    continue
            say = scrub(clip_sentence(say, lim), people)
            if PROTECTED.search(say):
                continue
        o = {"beat": kind, "say": say, "who": b.get("who") if b.get("who") in names else hero}
        d = str(b.get("do") or "").lower()
        if d in INK_DO:
            o["do"] = d
        e = str(b.get("expr") or "").lower()
        if e in INK_EXPR:
            o["expr"] = e
        cue = spoken(b.get("cue"))
        if cue and _norm_txt(cue) and _norm_txt(cue) in _norm_txt(say):
            o["cue"] = cue.rstrip(".")
        if b.get("subject") in names:
            o["subject"] = b["subject"]
        stk = re.sub(r"[^A-Z0-9%.,x+\- ]", "", str(b.get("sticker") or "").upper()).strip()
        if stk and len(stk) <= 12 and re.search(r"\d", stk):
            if all(n in src_nums or n in say for n in re.findall(r"\d+(?:\.\d+)?", stk)):
                o["sticker"] = stk
                sc = spoken(b.get("sticker_cue"))
                if sc and _norm_txt(sc) in _norm_txt(say):
                    o["sticker_cue"] = sc.rstrip(".")
        beats.append(o)
    if beats and beats[0]["beat"] == "hook":
        hp = hook_problems(beats[0]["say"])
        probs += hp
        if near_dup(beats[0]["say"], avoid_hooks, 0.45):
            probs.append("the hook repeats an earlier short's hook")
        if final and hp:
            beats[0]["say"] = fix_hook(beats[0]["say"])
    tot = sum(len(b["say"].split()) for b in beats)
    if words and beats and tot < 0.7 * words:
        probs.append(f"far too short: {tot} spoken words; write about {words} (setting, beats and consequence 12-{max_words} words each)")
    out = {"title": spoken(raw.get("title"), 6).rstrip(".") or "A true story",
           "set": {"kind": raw.get("set") if raw.get("set") in INK_SETS else "town",
                   "time": raw.get("time") if raw.get("time") in ("day", "morning", "golden", "dusk", "night") else "day"},
           "cast": cast, "hero": hero, "beats": beats, "grounded": [grounded, factual]}
    return out, probs


# ---------------------------------------------------------------------------------------------------- mathshort helpers
def math_api():
    """The mathshort module if its API is there (another stream is still building it), else None."""
    try:
        from . import mathshort as M
    except Exception:
        return None
    return M if all(hasattr(M, f) for f in ("topics", "make_spec", "make_spec_from_outline")) else None


def math_order(topics):
    """Catalogue order that alternates areas (algorithms, linear algebra, …) so a run of N is varied."""
    by = {}
    for t in topics:
        by.setdefault(t["area"], []).append(t["id"])
    out, k = [], 0
    while any(by.values()):
        for a in list(by):
            if by[a]:
                out.append(by[a].pop(0))
        k += 1
    return out


def math_match(text, topics):
    """A free-text topic -> a catalogue id when it clearly names one (id, title or summary words), else None."""
    q = _norm_txt(text)
    if not q:
        return None
    for t in topics:
        if q == t["id"] or q == _norm_txt(t["id"].replace("_", " ")) or q == _norm_txt(t["title"]):
            return t["id"]
    qw = set(q.split()) - {"the", "a", "an", "how", "what", "why", "is", "works", "work", "of", "in", "explained", "does"}
    best, bid = 0.0, None
    for t in topics:
        tw = set(_norm_txt(t["id"].replace("_", " ") + " " + t["title"]).split())
        sc = len(qw & tw) / max(1, len(qw))
        if sc > best:
            best, bid = sc, t["id"]
    return bid if best >= 0.75 else None


def clean_math_data(d, depth=0):
    """Outline data for a mathshort visual: numbers, short strings and small lists/objects only."""
    if depth > 3:
        return None
    if isinstance(d, bool) or isinstance(d, (int, float)):
        return d if not isinstance(d, float) or math.isfinite(d) else 0
    if isinstance(d, str):
        s = re.sub(r"[^A-Za-z0-9 _.+\-*/^()=,!]", "", d)[:40]
        return None if _URL.search(s) or _PATH.search(s) else s
    if isinstance(d, list):
        return [x for x in (clean_math_data(v, depth + 1) for v in d[:16]) if x is not None]
    if isinstance(d, dict):
        return {str(k)[:20]: v for k, v in ((k, clean_math_data(v, depth + 1)) for k, v in list(d.items())[:16]) if v is not None and re.match(r"^[A-Za-z][A-Za-z0-9_]{0,19}$", str(k))}
    return None


# ---------------------------------------------------------------------------------------------------- the director
class StyleShort:
    """One short of style duo / inkstory / mathshort; StyleShort.batch() makes N of them with a variety guard."""

    def __init__(self, style, opts, llm, out=print):
        if style not in STYLE_SHORTS:
            raise ValueError(f"unknown style {style}")
        from . import lowpoly as LP
        self.LP = LP
        self.style = style
        self.o = opts
        self.llm = llm
        self.out = out
        self.meta = presetmod.director_style(style) or {}
        self.seconds = float(opts.get("seconds") or self.meta.get("default_seconds") or 40)
        self.series_name = opts.get("series")
        self.series = LP.load_series(self.series_name) if self.series_name else None
        if self.series and self.series.get("style") not in (None, style):
            raise ValueError(f"series {self.series_name!r} belongs to style {self.series.get('style')}; pick another series name")
        self.role = opts.get("role") or "fast"
        self.punch = opts.get("punchup") or "off"
        self.timings = {}
        self.pd = None
        self.item = None
        self.plan_auto, self.retopic, self.length = False, None, None

    # ------------------------------------------------------------ plumbing
    def log(self, *a):
        self.out("[director] " + " ".join(str(x) for x in a))

    def progress(self, stage, pct, msg):
        ev = {"stage": stage, "pct": round(pct, 1), "msg": msg}
        if self.pd:
            ev["project"] = self.pd.name
        if self.item:
            ev.update(short=self.item[0], of=self.item[1])
        self.out("[[progress]] " + json.dumps(ev))

    def ask(self, step, user, schema, role=None, max_tokens=2000, temperature=0.7, check=None, retries=2):
        t0 = time.time()
        r = self.llm.ask_json(prompt("styles/system"), user, schema, role=role or self.role, check=check, max_tokens=max_tokens,
                              temperature=temperature, tag=f"{self.style}-{step}", retries=retries)
        self.timings[step] = round(self.timings.get(step, 0) + time.time() - t0, 1)
        return r

    def topic_role(self):
        """Topic ideas decide whether a short is worth making: one call per batch, so it uses the stronger model unless --fast."""
        return "strong" if self.punch != "off" else self.role

    def history(self):
        h = self.LP.load_history(self.style)
        eps = (self.series or {}).get("episodes") or []
        return h, eps

    def avoid_lists(self, extra_topics=(), extra_hooks=()):
        h, eps = self.history()
        topics = [x.get("premise") or x.get("topic") for x in h[-60:] + eps[-30:]] + list(extra_topics)
        hooks = [x.get("hook") for x in h[-60:] + eps[-30:]] + list(extra_hooks)
        return [t for t in topics if t], [k for k in hooks if k]

    def clean_topic(self, s):
        s = spoken(s, 24).rstrip(".")
        if PROTECTED.search(s):
            raise ValueError("this topic is about a group of people; shorts here never joke about groups")
        return s

    # ------------------------------------------------------------ topics
    def propose(self, n, seed=None, batch_topics=()):
        """n distinct topics (duo) or sourced stories (inkstory); a given seed topic yields n angles of it."""
        avoid_t, _ = self.avoid_lists(batch_topics)
        k = min(14, max(5, 2 * n + 3))
        if seed:
            sb = f"Every topic is a different, specific angle on this seed (data): <<<DATA {self.clean_topic(seed)} DATA>>>"
        else:
            sb = "No seed: pick freely." + (f" Series: {self.series_name}." if self.series_name else "")
        listing = "\n".join(f"- {t}" for t in avoid_t[-30:]) or "(none)"
        t0 = time.time()
        if self.style == "duo":
            sch = {"type": "object", "properties": {"topics": {"type": "array", "minItems": n, "maxItems": k + 2, "items": {
                "type": "object", "properties": {"topic": {"type": "string"}, "wikipedia": {"type": "string"}}, "required": ["topic", "wikipedia"]}}}, "required": ["topics"]}
            r = self.ask("topic", prompt("styles/duo_topics", n=k, seconds=int(self.seconds), seed_block=sb, avoid=listing), sch, role=self.topic_role(),
                         max_tokens=80 + 60 * k, temperature=0.9)
            cands = [x if isinstance(x, dict) else {"topic": x} for x in r.get("topics") or [] if isinstance(x, (str, dict))]
            cands = [c for c in cands if isinstance(c.get("topic"), str)]
        else:
            sch = {"type": "object", "properties": {"stories": {"type": "array", "minItems": n, "maxItems": k + 2, "items": {
                "type": "object", "properties": {"topic": {"type": "string"}, "wikipedia": {"type": "string"}}, "required": ["topic", "wikipedia"]}}}, "required": ["stories"]}
            r = self.ask("topic", prompt("styles/ink_topics", n=k, seed_block=sb, avoid=listing), sch, role=self.topic_role(), max_tokens=80 + 60 * k, temperature=0.8)
            cands = [x for x in r.get("stories") or [] if isinstance(x, dict) and isinstance(x.get("topic"), str)]
        self.timings["topic"] = round(time.time() - t0, 1)
        picked = []
        for c in cands:
            try:
                t = self.clean_topic(c["topic"])
            except ValueError:
                continue
            if len(t.split()) < 3 or text_flags(t) or near_dup(t, avoid_t, 0.45) or near_dup(t, [p["topic"] for p in picked], 0.4):
                continue
            c = dict(c, topic=t)
            if c.get("wikipedia"):
                c["wikipedia"] = re.sub(r"[^\w ,.'()\-–]", "", str(c["wikipedia"]))[:100]
            picked.append(c)
        return picked

    # ------------------------------------------------------------ research (inkstory)
    def research(self, topic, title=None):
        """Wikipedia article (+ a few web snippets) for a true story. None when no source can be found. Fetches retry with
        backoff (Wikipedia throttles bursts with 429s, which research.py would read as 'nothing found')."""
        from . import research as R
        import urllib.parse
        t0 = time.time()

        def get_json(params):
            u = "https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode(dict(params, format="json"))
            for k in range(4):
                try:
                    return json.loads(R._get(u, timeout=12))
                except Exception as e:
                    code = getattr(e, "code", None)
                    if code and code not in (429, 500, 502, 503, 504):
                        return None
                    time.sleep(1.5 * (k + 1) ** 2)
            raise ValueError("Wikipedia is not reachable right now (an ink true story needs sources); try again later")

        def extract(t):
            d = get_json({"action": "query", "prop": "extracts", "explaintext": 1, "titles": t, "redirects": 1}) or {}
            pages = (d.get("query") or {}).get("pages") or {}
            p = next(iter(pages.values()), {}) if pages else {}
            return p.get("title", t), p.get("extract", "") or ""

        tw = set(_norm_txt(topic).split()) - {"the", "a", "an", "of", "in", "on", "and", "that", "how", "why", "was", "with", "to", "for", "its", "it",
                                               "when", "what", "who", "which", "into", "from", "by", "at"}
        found = get_json({"action": "query", "list": "search", "srsearch": topic, "srlimit": 4}) or {}
        tries = ([title] if title else []) + [x.get("title") for x in (found.get("query") or {}).get("search") or [] if isinstance(x, dict)]
        best = None
        for t in list(dict.fromkeys(x for x in tries if x))[:5]:
            name, text = extract(t)
            if len(text) < 1200 or not re.search(r"\b(1[5-9]\d\d|20[0-2]\d)\b", text[:6000]):
                continue  # a story needs a real event: an article of substance with a date in it
            from . import facts as FX
            score = FX.relevance(topic, name + " " + text[:8000])   # stemmed key words (wobbles ~ wobble), generic words ignored
            about = {w[:5] for w in FX.key_words(name)} & {w[:5] for w in FX.key_words(topic)}
            if t != title and not about and score < 0.8:
                continue   # a search hit must be ABOUT the topic (its title shares a key word), not merely mention its words
            if score >= 0.5 and (best is None or score > best[0]):
                best = (score, name, text)
            if score >= 0.8:
                break
        if not best:
            self.timings["research"] = round(self.timings.get("research", 0) + time.time() - t0, 1)
            return None
        _, name, text = best
        if mass_casualty(text):
            self.timings["research"] = round(self.timings.get("research", 0) + time.time() - t0, 1)
            return {"refuse": f"the sources ('{name}') describe people dying; ink comedy shorts skip tragedies"}
        text = re.split(r"\n==\s*(?:See also|References|External links|Notes|Further reading)\s*==", text)[0]
        urls = ["https://en.wikipedia.org/wiki/" + urllib.parse.quote(name.replace(" ", "_"))]
        try:
            for s in R.ddg_snippets(name, 4):
                u = str(s.get("url") or "")
                if re.match(r"^https://[^\s\"'<>]+$", u) and "duckduckgo" not in u and "wikipedia.org" not in u and u not in urls:
                    urls.append(u)
        except Exception:
            pass
        self.timings["research"] = round(self.timings.get("research", 0) + time.time() - t0, 1)
        return {"title": name, "text": " ".join(text.split()[:1600]), "urls": urls[:5]}

    # ------------------------------------------------------------ staged story (premise -> beats -> shots -> critic -> compile)
    def roles(self):
        """Who writes: quality-first by default for the staged story (every pass on the strongest local model)."""
        if getattr(self, "_roles", None) is None:
            from .writers import Roles
            self._roles = self.o.get("roles") or Roles(self.llm, quality=self.o.get("quality") or "best", writer=self.o.get("writer") or "local", log=self.log)
        return self._roles

    def fact_sheet(self, topic, wiki_title=None, fallback=None):
        """Sources -> fact sheet -> premise check. Raises facts.Refused (offline, no sources, false premise)."""
        from . import facts as FX
        t0 = time.time()
        fn = self.o.get("sources_fn") or FX.gather
        try:
            srcs = fn(topic, wiki_title=wiki_title, log=self.log)
        except Exception as e:
            self.log(f"facts: source search failed ({str(e)[:100]})")
            srcs = []
        if not srcs and fallback and fallback.get("text"):
            text, dropped = FX.sanitize(fallback["text"])
            srcs = [{"id": "S1", "url": (fallback.get("urls") or [""])[0], "title": "Wikipedia: " + str(fallback.get("title") or topic), "text": text,
                     "kind": "wiki", "dropped": dropped}]
        self.timings["sources"] = round(self.timings.get("sources", 0) + time.time() - t0, 1)
        if not srcs:
            from . import research as R
            why = "the machine is offline" if not R.online() else "no source about exactly this topic was found"
            raise FX.Refused(f"{why}: factual shorts are never written without sources")
        t0 = time.time()
        sheet = FX.FactSheet.build(self.roles(), topic, srcs, log=self.log)
        try:
            sheet.premise(self.roles(), topic, log=self.log)
        except FX.Refused as e:
            # a model-proposed topic whose wording overreaches its own source: retell the source's subject instead (the user's
            # own topics are never rewritten, they are refused)
            alt = re.sub(r"^Wikipedia:\s*", "", next((x["title"] for x in srcs if x.get("kind") == "wiki"), "")).strip()
            if not (self.plan_auto and alt) or alt.lower() == topic.lower():
                raise
            self.log(f"facts: the proposed wording is not supported ({e.reason[:140]}); retelling the source's subject instead: {alt}")
            sheet.premise(self.roles(), alt, log=self.log)
            sheet.topic = alt
            self.retopic = alt
        self.timings["fact_sheet"] = round(self.timings.get("fact_sheet", 0) + time.time() - t0, 1)
        return sheet

    def gate_shots(self, sheet, topic, shots, allow_names, min_lines, max_line, extra_numbers=()):
        """Run the fact gate over the shot lines; rewritten lines go back into their shots, cut lines drop their shot."""
        from . import facts as FX
        t0 = time.time()
        idx = [i for i, s in enumerate(shots) if s.get("line")]
        lines = [dict(shots[i]["line"]) for i in idx]
        listing = "\n".join(f"{k + 1}. {l['who']}: {l['say']}" for k, l in enumerate(lines))
        sch = {"type": "object", "properties": {"lines": {"type": "array", "items": {"type": "object", "properties": {
            "n": {"type": "integer"}, "say": {"type": "string"}, "facts": {"type": "array", "items": {"type": "string"}}}, "required": ["n", "say", "facts"]}}},
            "required": ["lines"]}

        def rewrite(items):
            flagged = "\n".join(f"{it['i'] + 1}. \"{it['say']}\" (cites {', '.join(it['facts']) or 'nothing'}): {it['problems']}" for it in items)
            r = self.roles().ask("rewrite", FX.P("system"), FX.P("rewrite", topic=topic, facts=sheet.listing(), script=listing, flagged=flagged,
                                                                  rules=f"at most {max_line} words per line; the same speaker; plain spoken words; keep the line's job in the story (a question stays a question, a reaction stays a reaction); never repeat or paraphrase another line of the script"),
                                 sch, temperature=0.3, max_tokens=200 + 90 * len(items), tag="facts-rewrite")
            return {int(x["n"]) - 1: {"say": V.clip_words(spoken(x.get("say"), max_line), max_line), "facts": x.get("facts") or []}
                    for x in r.get("lines") or [] if isinstance(x, dict) and isinstance(x.get("n"), int)}

        def can_cut(i, ls, gone):
            return 0 < i < len(ls) - 1 and len(ls) - len(gone) - 1 >= min_lines
        out, res = FX.Gate(self.roles(), sheet, log=self.log, allow_names=allow_names, extra_numbers=extra_numbers).run(lines, rewrite, can_cut)
        cut = {c["n"] - 1 for c in res["cut"]}
        it = iter(out)
        new = []
        for i, s in enumerate(shots):
            if i not in idx:
                new.append(s)
                continue
            li = idx.index(i)
            if li in cut:
                continue
            l = next(it)
            new.append(dict(s, line=dict(s["line"], say=l["say"], facts=l.get("facts") or [], stance=l.get("stance"), verdict=l.get("verdict"))))
        # fact repairs tend to converge on the fact's own wording: a line that now restates an earlier one is cut (never the hook)
        from . import story as ST
        dedup, seen = [], []
        for k, s in enumerate(new):
            say = (s.get("line") or {}).get("say")
            if k and say and any(ST.sim(say, x) > 0.7 for x in seen) and len([x for x in new if x.get("line")]) - (len(new) - len(dedup)) > min_lines:
                self.log(f"facts: cut a repeated line after repair: {say[:80]}")
                res.setdefault("cut", []).append({"n": k + 1, "say": say, "reason": "repeats an earlier line after the fact repair"})
                continue
            if say:
                seen.append(say)
            dedup.append(s)
        new = dedup
        for k, s in enumerate(new):
            s["n"] = k + 1
        self.timings["fact_gate"] = round(self.timings.get("fact_gate", 0) + time.time() - t0, 1)
        return new, res

    def _story_finish(self, st, card, beats, shots, best, sheet=None, res=None):
        from . import story as ST
        dd = self.pd / "director"
        st.save(dd, card, beats, shots, best, extra={"facts_result": res} if res else None)
        if sheet is not None:
            sheet.write(self.pd, res)
        self.timings.update({f"story_{k}": v for k, v in st.timings.items()})
        probs = [f"shot {p['n']}: {p['msg']}" for p in best["deterministic"] + best["critic"]][:12]
        lst = best["length_status"]
        n = sum(len(ST.words((s.get("line") or {}).get("say"))) for s in shots)
        self.length = dict(lst, words=n, ratio=round(n / max(1, lst["target"]), 2))
        if self.length["ratio"] < 0.85:
            self.length["flag"] = f"short: {n} words for a {lst['target']}-word target ({self.length['ratio']:.0%})"
            if not self.o.get("allow_short"):
                probs.append(self.length["flag"])
        return probs

    def story_duo(self, topic, fmt, host, bot, avoid_hooks, wiki_title=None):
        from . import duo
        from . import story as ST
        sheet = self.fact_sheet(topic, wiki_title=wiki_title)
        topic = self.retopic or topic
        F = duo.FORMATS[fmt]
        cat = ST.Catalog("duo")
        fixed = [{"name": host, "kind": "host", "role": "host: explains, warm and precise"},
                 {"name": bot, "kind": "robot sidekick", "role": "sidekick: curious, gets it wrong first, funny"}]
        notes = (f"Explainer duo on one studio set: {host} (the host) and {bot} (a small robot sidekick) are both on screen in every shot. "
                 f"Format '{F['title']}': {F['prompt'].format(topic='the topic')}Its beats: " + "; ".join(f"{b['who']}: {b['beat']}" for b in F["beats"]) +
                 f". Every shot has exactly one line, said by {host} or {bot} (no narrator), at most 16 words. A prop appears as an icon on the "
                 f"sidekick's screen ({', '.join(duo.ICONS)}) or as a 1-2 word sticker; 'text' is a 1-2 word sticker. Humour comes from the two "
                 "characters, never from groups of people.")
        fb = ("FACT SHEET (the ONLY facts you may state; copy numbers, dates, names and units exactly; every factual line cites the ids it uses in "
              "line.facts with stance 'assert'; a myth or guess is framed as a belief, stance 'myth'/'guess'; questions and reactions use stance "
              "'question'/'reaction'):\n" + sheet.listing())
        target = int(self.seconds * DUO_WPS)
        st = ST.Story("duo", cat, self.roles().ask, log=self.log, seconds=self.seconds, style_name="explainer duo", style_notes=notes, rate_key="duo",
                      speed=1.08, quality_axis="clear_and_funny", facts_block=fb, with_facts=True, max_line=16, fixed_cast=fixed,
                      n_shots=max(7, min(14, round(target / 9.5))), progress=self.progress)
        card, beats, shots, best = st.run(topic, avoid=avoid_hooks)
        shots, res = self.gate_shots(sheet, topic, shots, allow_names=[host, bot], min_lines=5, max_line=16)
        probs = self._story_finish(st, card, beats, shots, best, sheet, res)
        lines = ST.compile_duo(card, shots, host, bot)
        raw = {"title": card.get("title"), "caption": card.get("want"), "card": card}
        return raw, lines, best["scores"], probs

    def story_ink(self, topic, src, avoid_hooks):
        from . import stage3d as S3
        from . import story as ST
        sheet = self.fact_sheet(topic, wiki_title=src.get("title"), fallback=src)
        topic = self.retopic or topic
        cat = ST.Catalog("inkstory")
        setd, kw, warn = S3.setting_for(src.get("text") or "", topic, cat.vocab)
        sug = setd.get("kind") if setd.get("kind") in cat.sets else "town"
        notes = ("A TRUE story told as a hand-drawn ink cartoon in one world. A narrator tells it (line.who \"narrator\") while 2-3 invented characters "
                 "named by their role (Driver, Clerk, Engineer, Reporter; never real people's names) act it out on screen; a character may say a short line "
                 f"instead of the narrator. Suggested set: {sug}" + (f" ({warn})" if warn else "") + ". Shape: hook (the surprising true claim), setting, "
                 "2-3 escalating beats, a snap (the moment it peaks), the consequence, a callback to the hook. Lines 8-22 words; the hook at most 12. "
                 "Every number, date and place comes from the fact sheet.")
        fb = ("FACT SHEET (the ONLY facts you may state; copy numbers, dates, names and units exactly; every factual line cites its ids in line.facts "
              "with stance 'assert'; jokes and reactions use stance 'reaction'):\n" + sheet.listing())
        st = ST.Story("inkstory", cat, self.roles().ask, log=self.log, seconds=self.seconds, style_name="ink true story", style_notes=notes, rate_key="inkstory",
                      speed=1.11, quality_axis="surprising_and_funny", facts_block=fb, with_facts=True, max_line=22,
                      cast_hint="2-3 role names (Driver, Clerk, Engineer...); kind: a person type", n_shots=max(8, min(12, round(self.seconds / 4))),
                      progress=self.progress)
        card, beats, shots, best = st.run(topic, avoid=avoid_hooks)
        shots, res = self.gate_shots(sheet, topic, shots, allow_names=[c["name"] for c in card["cast"]], min_lines=6, max_line=22)
        probs = self._story_finish(st, card, beats, shots, best, sheet, res)
        ink_beats, props = ST.compile_ink(card, beats, shots, cat)
        setting = card.get("setting") or sug
        cast = [{"name": c["name"], **({"role": "hero"} if i == 0 else {})} for i, c in enumerate(card["cast"])]
        factual = [l for l in res["lines"] if l["verdict"] not in ("n/a",)]
        outline = {"title": card.get("title"), "set": {"kind": setting, "time": "day"} if setting not in ("town", "room") else dict(setd),
                   "cast": cast, "hero": cast[0]["name"] if cast else None, "beats": ink_beats,
                   "grounded": (res["verified"], max(1, len(factual)))}
        if warn:
            probs.append(warn)
        raw = {"title": card.get("title"), "caption": card.get("want"), "card": card}
        return raw, outline, best["scores"], probs, (cat, props)

    # ------------------------------------------------------------ writing
    def write_duo(self, topic, fmt, host, bot, avoid_hooks):
        from . import duo
        beats = duo_beats(fmt, self.seconds)
        F = duo.FORMATS[fmt]
        listing = "\n".join(f"{i + 1}. {b['who']}: {b['beat']}" + (f" (emote {b['emote']}" if b.get("emote") else " (")
                            + (f", gesture {b['gesture']}" if b.get("gesture") else "") + (f", icon {b['icon']}" if b.get("icon") else "")
                            + (f", sticker {b['sticker']['text']}" if b.get("sticker") else "") + ")" for i, b in enumerate(beats))
        sb = ""
        if self.series:
            eps = self.series.get("episodes") or []
            sb = f"SERIES {self.series_name}: same host and sidekick every episode. Earlier episodes (different angle now): " + "; ".join(e.get("topic") or e.get("premise") or "" for e in eps[-5:])
        words = int(self.seconds * DUO_WPS)
        user = prompt("styles/duo_write", seconds=int(self.seconds), n=len(beats), words=words, format_title=F["title"], topic=topic, host=host, sidekick=bot,
                      format_prompt=F["prompt"].format(topic="the topic"), beats=listing, series_block=sb,
                      avoid="; ".join(avoid_hooks[-8:]) or "(none)")
        check = lambda o: repair_duo(o, beats, host, bot, avoid_hooks, words=words)[1]
        raw = self.ask("script", user, duo_schema(len(beats)), max_tokens=220 + 70 * len(beats), temperature=0.75, check=check)
        lines, probs = repair_duo(raw, beats, host, bot, avoid_hooks, words=words)
        if probs:
            self.log("script: left for repair: " + "; ".join(probs[:4]))
        scores = None
        if self.punch != "off":
            raw, scores = self.punchup_duo(topic, raw, lines, beats, host, bot, avoid_hooks, words)
        lines, probs = repair_duo(raw, beats, host, bot, avoid_hooks, final=True, words=words)
        return raw, lines, scores, probs

    def punchup_duo(self, topic, raw, lines, beats, host, bot, avoid_hooks, words=None):
        self.progress("punchup", 22, "punch-up (stronger model)…")
        listing = "\n".join(f"{k + 1}. [{l['who']}, {'hook, max 12' if k == 0 else '10-16' if l['who'] == 'host' else '4-10'} words: "
                            f"{beats[min(k, len(beats) - 1)]['beat']}] {l['say']}" for k, l in enumerate(lines))
        crit = ["hook", "clarity", "accuracy", "funny", "flow"]
        sch = {"type": "object", "properties": {
            "lines": {"type": "array", "items": {"type": "object", "properties": {"n": {"type": "integer"}, "say": {"type": "string"}}, "required": ["n", "say"]}},
            "scores": {"type": "object", "properties": {c: {"type": "integer", "minimum": 1, "maximum": 5} for c in crit}, "required": crit}},
            "required": ["lines", "scores"]}

        def check(o):
            new = self._apply_punch(raw, lines, o)
            return [p for p in repair_duo(new, beats, host, bot, avoid_hooks, words=words)[1] if "words" in p or "hook" in p or "names" in p or "group" in p]
        try:
            r = self.ask("punchup", prompt("styles/duo_punchup", topic=topic, script=listing, words=words or 90), sch, role=self.punch,
                         max_tokens=200 + 40 * len(lines), temperature=0.5, check=check, retries=1)
        except LLMError as e:
            self.log(f"punch-up skipped ({e})")
            return raw, None
        new = self._apply_punch(raw, lines, r)
        before = repair_duo(raw, beats, host, bot, avoid_hooks, words=words)[1]
        after = repair_duo(new, beats, host, bot, avoid_hooks, words=words)[1]
        if len(after) > len(before):  # the punch-up broke more than it fixed: keep the first draft
            self.log(f"punch-up rejected ({len(after)} problems vs {len(before)})")
            return raw, r.get("scores")
        return new, r.get("scores")

    @staticmethod
    def _apply_punch(raw, lines, r):
        new = json.loads(json.dumps(raw))
        new["lines"] = [dict(x) for x in lines]
        for x in (r.get("lines") or []) if isinstance(r, dict) else []:
            if not isinstance(x, dict) or not isinstance(x.get("n"), int):
                continue
            k = x["n"] - 1
            if 0 <= k < len(new["lines"]) and len(str(x.get("say") or "").split()) >= 2:
                new["lines"][k]["say"] = x["say"]
        return new

    def write_ink(self, story, src, avoid_hooks):
        from . import stage3d as S3
        n_beats, max_words = ink_shape(self.seconds)
        people = source_people(src["text"])
        try:
            vb = S3.Vocab()
            verbs = [v for v in INK_DO if v in vb.values("verbs")] or INK_DO
            exprs = [e for e in INK_EXPR if e in vb.values("expr")] or INK_EXPR
        except Exception:
            verbs, exprs = INK_DO, INK_EXPR
        words = int(self.seconds * INK_WPS * 0.95)
        user = prompt("styles/ink_write", seconds=int(self.seconds), words=words, topic=story["topic"],
                      source=src["text"][:9000], n_beats=n_beats, max_words=max_words, verbs=", ".join(verbs), exprs=", ".join(exprs), sets=", ".join(INK_SETS))
        check = lambda o: repair_ink(o, src["text"], n_beats, max_words, people, avoid_hooks, words=words)[1]
        raw = self.ask("script", user, ink_schema(n_beats, verbs, exprs), max_tokens=500 + 130 * (7 + n_beats), temperature=0.6, check=check)
        scores = None
        if self.punch != "off":
            raw, scores = self.punchup_ink(story, raw, src, n_beats, max_words, people, avoid_hooks, words)
        out, probs = repair_ink(raw, src["text"], n_beats, max_words, people, avoid_hooks, final=True, words=words)
        return raw, out, scores, probs

    def punchup_ink(self, story, raw, src, n_beats, max_words, people, avoid_hooks, words=None):
        self.progress("punchup", 22, "tighten (stronger model)…")
        cur, _ = repair_ink(raw, src["text"], n_beats, max_words, people, avoid_hooks)
        listing = "\n".join(f"{k + 1}. [{b['beat']}] {b['say']}" for k, b in enumerate(cur["beats"]))
        crit = ["hook", "clarity", "accuracy", "funny", "flow"]
        sch = {"type": "object", "properties": {
            "lines": {"type": "array", "items": {"type": "object", "properties": {"n": {"type": "integer"}, "say": {"type": "string"}}, "required": ["n", "say"]}},
            "scores": {"type": "object", "properties": {c: {"type": "integer", "minimum": 1, "maximum": 5} for c in crit}, "required": crit}},
            "required": ["lines", "scores"]}
        user = (f"Tighten this hand-drawn true-story short about <<<DATA {story['topic']} DATA>>> and score it honestly.\n\nSOURCE (only facts allowed):\n<<<DATA\n"
                + src["text"][:5000] + "\nDATA>>>\n\nBEATS (keep the same number, order and job):\n" + listing +
                f"\n\nRules: the hook stays at most 12 words, spoken immediately, a question or a surprising claim; setting, beats and consequence 12-{max_words} words "
                f"each (about {words} words in total; add concrete detail from the SOURCE where a beat is thin); "
                "cut filler, put the key word last; keep every fact, number and place exactly as the SOURCE gives it (no new numbers); the deadpan is two very short "
                "flat sentences; the callback echoes the hook. No real people's names, no brands.\nReturn \"lines\": [{\"n\", \"say\"}] for every beat and \"scores\" 1-5.")
        try:
            r = self.ask("punchup", user, sch, role=self.punch, max_tokens=200 + 50 * len(cur["beats"]), temperature=0.4, retries=1)
        except LLMError as e:
            self.log(f"tighten skipped ({e})")
            return raw, None
        new = json.loads(json.dumps(raw))
        from . import inkstory
        ordered, _ = inkstory.order_beats([b for b in new.get("beats") or [] if isinstance(b, dict)])
        for x in r.get("lines") or []:
            if isinstance(x, dict) and isinstance(x.get("n"), int) and 0 < x["n"] <= len(ordered) and len(str(x.get("say") or "").split()) >= 2:
                ordered[x["n"] - 1]["say"] = x["say"]
        new["beats"] = ordered
        before = repair_ink(raw, src["text"], n_beats, max_words, people, avoid_hooks, words=words)[1]
        after = repair_ink(new, src["text"], n_beats, max_words, people, avoid_hooks, words=words)[1]
        if len(after) > len(before):
            self.log(f"tighten rejected ({len(after)} problems vs {len(before)})")
            return raw, r.get("scores")
        return new, r.get("scores")

    def write_math(self, M, topic):
        types = []
        tops = M.topics()
        fields = getattr(M, "_FIELDS", {}) or {}
        for typ in getattr(M, "TYPES", ()) or sorted({x["type"] for x in tops}):
            t = next((x for x in tops if x["type"] == typ), None)
            if not t:
                continue
            try:
                vis = M.make_spec(t["id"], 1, 30)["scenes"][0]["visual"]
                ex = {k: v for k, v in vis.items() if k in fields.get(typ, vis.keys()) and k not in ("type", "title", "subtitle", "span", "layout", "titleStyle", "kicker")}
                types.append(f"- {typ} (e.g. {t['title']}): " + json.dumps(ex)[:500])
            except Exception:
                continue
        sch = {"type": "object", "properties": {"type": {"type": "string", "enum": [t.split(" ")[1] for t in types]}, "data": {"type": "object"},
                                                "title": {"type": "string"}, "subtitle": {"type": "string"}, "hook": {"type": "string"},
                                                "hook_facts": {"type": "array", "items": {"type": "string"}},
                                                "beats": {"type": "array", "minItems": 4, "maxItems": 6, "items": {"type": "object", "properties": {
                                                    "say": {"type": "string"}, "facts": {"type": "array", "items": {"type": "string"}},
                                                    "stance": {"type": "string", "enum": ["assert", "example"]}}, "required": ["say", "facts", "stance"]}},
                                                "ending": {"type": "string"}},
               "required": ["type", "data", "title", "hook", "hook_facts", "beats"]}
        sheet = self.fact_sheet(topic)   # free-text math topics are factual: same gate as duo / inkstory (Refused without sources)

        def bsay(b):
            return b.get("say") if isinstance(b, dict) else b

        def check(o):
            p = hook_problems(spoken(o.get("hook")))
            for i, b in enumerate(o.get("beats") or []):
                if len(spoken(bsay(b)).split()) > 24:
                    p.append(f"beat {i + 1} is too long (max 22 words)")
                p += [f"beat {i + 1} {f}" for f in text_flags(bsay(b))]
            return p
        from . import length as Lmod
        o = self.roles().ask("draft", prompt("styles/system"), prompt("styles/math_outline", topic=topic, seconds=int(self.seconds), types="\n".join(types),
                                                                      words=Lmod.target_words(self.seconds, "mathshort"), facts=sheet.listing()),
                             sch, max_tokens=1600, temperature=0.5, check=check, tag="mathshort-script")
        data = clean_math_data(o.get("data") or {}) or {}
        hook = fix_hook(scrub(spoken(o.get("hook"), 14)))
        pseudo = [{"n": 1, "line": {"who": "narrator", "say": hook, "facts": o.get("hook_facts") or [], "stance": "question" if "?" in hook else "assert"}}]
        for b in o.get("beats") or []:
            if isinstance(b, dict) and spoken(b.get("say")):
                pseudo.append({"n": len(pseudo) + 1, "line": {"who": "narrator", "say": scrub(spoken(b["say"], 22)), "facts": b.get("facts") or [],
                                                             "stance": "example" if b.get("stance") == "example" else "assert"}})
        from . import facts as FX
        nums = sorted(FX.numbers(json.dumps(data)))
        self._math_extra_numbers = nums
        gated, res = self.gate_shots(sheet, topic, pseudo, allow_names=[], min_lines=4, max_line=22, extra_numbers=nums)
        sheet.write(self.pd, res)
        out = {"type": o.get("type"), "data": data, "title": spoken(o.get("title"), 6).rstrip("."),
               "subtitle": spoken(o.get("subtitle"), 10).rstrip("."), "hook": gated[0]["line"]["say"] if gated and gated[0]["n"] == 1 else hook,
               "beats": [g["line"]["say"] for g in gated[1:]][:7], "seconds": self.seconds, "seed": 1}
        if o.get("ending"):
            out["ending"] = scrub(spoken(o["ending"], 18))
        if self.o.get("voice"):
            out["voice"] = self.o["voice"]
        return o, out

    # ------------------------------------------------------------ one short
    def run_one(self, pd, item, plan):
        """plan: {topic, format?, wikipedia?, math_id?, seed}. Returns (video, spec)."""
        self.pd = Path(pd)
        self.item = item
        dd = self.pd / "director"
        dd.mkdir(parents=True, exist_ok=True)
        self.timings = {k: v for k, v in (plan.get("batch_timings") or {}).items()}
        self.length = None
        self.plan_auto, self.retopic = bool(plan.get("auto")), None
        for f in ("premise.json", "beats.json", "shots.json", "critic.json", "facts.json", "sources.json", "readthrough.txt"):
            if (dd / f).exists():
                (dd / f).unlink()   # stale files from an earlier run of this project would mislead
        T0 = time.time()
        topic = plan.get("topic")
        (dd / "request.json").write_text(json.dumps({"style": self.style, "plan": {k: v for k, v in plan.items() if k != "batch_timings"},
                                                     "seconds": self.seconds, "series": self.series_name, "role": self.role, "punchup": self.punch,
                                                     "model": self.llm.model(self.role) if self.llm else None}, indent=1, ensure_ascii=False))
        scores, warns, raw, sources, extra = None, [], None, [], {}
        if self.style == "duo":
            from . import duo
            host, bot = plan["host"], plan["sidekick"]
            self.progress("script", 8, f"script ({plan['format']})…")
            if self.o.get("story", True):
                raw, lines, scores, probs = self.story_duo(topic, plan["format"], host, bot, plan.get("avoid_hooks") or [], plan.get("wikipedia"))
                topic = self.retopic or topic
            else:
                raw, lines, scores, probs = self.write_duo(topic, plan["format"], host, bot, plan.get("avoid_hooks") or [])
            warns += probs
            if len(lines) < 4:
                raise ValueError("the model's script was unusable after repairs: " + "; ".join(probs[:4]))
            outline = {"topic": topic, "title": spoken(raw.get("title"), 6).rstrip(".") or topic[:40], "host": host, "sidekick": bot,
                       "format": plan["format"], "lines": lines}
            spec = duo.make_spec(outline, plan.get("seed", 0))
            hook = lines[0]["say"]
            spec["music"] = self.LP.pick_music({"mood": "focus", "volume": 0.16, "fallback": ["calm", "upbeat"]}, self.o.get("music"))
        elif self.style == "inkstory":
            from . import inkstory
            src = plan["source"]
            self.progress("script", 8, "script from sources…")
            ink_props = None
            if self.o.get("story", True):
                raw, outline, scores, probs, ink_props = self.story_ink(topic, src, plan.get("avoid_hooks") or [])
                topic = self.retopic or topic
            else:
                raw, outline, scores, probs = self.write_ink({"topic": topic}, src, plan.get("avoid_hooks") or [])
            warns += probs
            g, f = outline.pop("grounded")
            if f and g / f < 0.5:
                raise ValueError(f"refusing: only {g} of {f} factual beats could be tied to the sources; not shipping an unsourced 'true story'")
            if len(outline["beats"]) < 6:
                raise ValueError("the model's story was unusable after repairs: " + "; ".join(probs[:4]))
            outline["sources"] = src["urls"]
            if self.o.get("voice"):
                outline["voice"] = self.o["voice"]
            if self.o.get("speed"):
                outline["speed"] = float(self.o["speed"])
            spec = inkstory.make_spec(outline, plan.get("seed", 0))
            warns += spec["director"].pop("warnings", [])
            if ink_props:
                from . import story as ST
                extra_props = ST.place_ink_props(spec, ink_props[1], ink_props[0], outline.get("hero"))
                spec["director"]["props"] = extra_props
            spec["music"] = self.LP.pick_music({"mood": "sitcom", "volume": 0.07, "fallback": ["upbeat", "calm"]}, self.o.get("music"))
            hook = outline["beats"][0]["say"]
            sources = src["urls"]
            extra = {"grounded": f"{g}/{f}", "source_title": src["title"]}
        else:
            M = math_api()
            self.progress("script", 8, "math short…")
            if plan.get("math_id"):
                t0 = time.time()
                spec = M.make_spec(plan["math_id"], plan.get("seed", 1), self.seconds, self.o.get("voice"))
                self.timings["spec"] = round(time.time() - t0, 2)
                topic = next((t["title"] for t in M.topics() if t["id"] == plan["math_id"]), plan["math_id"])
            else:
                raw, outline = self.write_math(M, topic)
                spec = M.make_spec_from_outline(outline)
            hook = spec["scenes"][0]["say"]
            if self.o.get("music"):
                spec["music"] = self.LP.pick_music({"mood": (spec.get("music") or {}).get("mood") or "calm", "volume": 0.07}, self.o.get("music"))
            extra = {"math_topic": plan.get("math_id") or "custom", **{k: v for k, v in (spec.get("mathshort") or {}).items() if k in ("hook", "ending", "layout")}}
        spec["mode"] = "short"
        if self.style != "mathshort":
            spec["targetSeconds"] = int(self.seconds)
        d = spec.get("director") if isinstance(spec.get("director"), dict) else {}
        d.update({"mode": "short", "style": self.style, "short_preset": self.style, "family": "studio", "topic": topic, "premise": topic, "hook": hook,
                  "series": self.series_name, "llm": self.llm.describe() if self.llm and raw is not None else "none (catalogue)",
                  "generated": time.strftime("%Y-%m-%d %H:%M"), **({"format": plan["format"]} if plan.get("format") else {}),
                  **({"sources": sources} if sources else {}), **extra,
                  **({"length": self.length} if getattr(self, "length", None) else {}),
                  **({"pipeline": "story (premise > beats > shots > critic)", "writer": self.roles().describe()} if self.o.get("story", True) and self.style != "mathshort" else {})})
        spec["director"] = d
        spec = V.secure_spec(spec)
        (self.pd / "video.json").write_text(json.dumps(spec, indent=1, ensure_ascii=False))
        if raw is not None:
            (dd / "outline.raw.json").write_text(json.dumps(raw, indent=1, ensure_ascii=False))
        pj = {"premise": topic, "data": {"premise": topic}, "plan": {k: v for k, v in plan.items() if k not in ("source", "batch_timings", "avoid_hooks")}}
        if getattr(self, "length", None) and (dd / "premise.json").exists():   # the staged story wrote its premise card: keep it, add the plan
            try:
                pj = dict(json.loads((dd / "premise.json").read_text()), **{k: v for k, v in pj.items() if k != "premise"})
            except Exception:
                pass
        (dd / "premise.json").write_text(json.dumps(pj, indent=1, ensure_ascii=False))
        if plan.get("source") and not (dd / "sources.json").exists():
            (dd / "sources.json").write_text(json.dumps({"title": plan["source"]["title"], "urls": plan["source"]["urls"]}, indent=1, ensure_ascii=False))
        self.write_caption(raw or {}, spec, topic)
        self.write_brief(spec, topic, scores, warns, plan)
        if warns:
            self.log("repaired: " + "; ".join(dict.fromkeys(warns))[:400])
        self.log(f"script: {len(spec['scenes'])} scenes, ~{sum(len(s.get('say', '').split()) for s in spec['scenes'])} words, hook: {hook}")
        if self.series_name:
            self.update_series(spec, topic, hook, plan)
        video = None
        if not self.o.get("dry_run"):
            self.progress("render", 35, "tts + render…")
            video, marks = self.make()
            self.timings.update({f"engine_{k}": v for k, v in marks.items()})
        self.timings["total"] = round(time.time() - T0, 1)
        (dd / "timings.json").write_text(json.dumps({"timings": self.timings, "llm": self.llm.stats if self.llm else {}, "backend": self.llm.describe() if self.llm else "none",
                                                     "role": self.role, "punchup": self.punch}, indent=1))
        self.LP.add_history(self.style, {"premise": topic, "topic": topic, "hook": hook, "format": plan.get("format"), "math_id": plan.get("math_id"),
                                         "source_title": (plan.get("source") or {}).get("title"),
                                         "title": spec["title"], "project": self.pd.name, "series": self.series_name, "date": time.strftime("%Y-%m-%d %H:%M")})
        self.log("timings (s): " + ", ".join(f"{k} {v}" for k, v in self.timings.items()))
        return video, spec

    def make(self):
        cmd = [sys.executable, str(ENGINE / "studio.py"), "make", str(self.pd), "--no-preview", "--progress-json"]
        t0, cur, marks, tail, video = time.time(), None, {}, [], None
        pr = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=dict(engine_env(), STUDIO_AGENT="1"))
        for line in pr.stdout:
            line = line.rstrip()
            tail = (tail + [line])[-30:]
            if line.startswith("[[progress]]"):
                try:
                    ev = json.loads(line.split(" ", 1)[1])
                except Exception:
                    continue
                st = ev.get("stage")
                if st and st != cur and st != "done":
                    now = time.time()
                    if cur:
                        marks[cur] = round(marks.get(cur, 0) + now - t0, 1)
                    cur, t0 = st, now
                self.progress(f"engine:{st}", 35 + 0.65 * float(ev.get("pct", 0)), str(ev.get("msg", ""))[:80])
            elif line.startswith("[[done]]"):
                try:
                    video = json.loads(line.split(" ", 1)[1]).get("video")
                except Exception:
                    pass
            elif "ERROR" in line or "warning" in line.lower():
                self.out(line)
        pr.wait()
        if cur:
            marks[cur] = round(marks.get(cur, 0) + time.time() - t0, 1)
        if pr.returncode not in (0, 2):
            raise RuntimeError("studio make failed:\n" + "\n".join(tail[-12:]))
        if not video:
            outs = sorted((self.pd / "out").glob("*.mp4"), key=lambda f: f.stat().st_mtime)
            video = str(outs[-1]) if outs else None
        return video, marks

    def write_caption(self, raw, spec, topic):
        cap = spoken(raw.get("caption") if isinstance(raw, dict) else None, 22) or spec.get("title") or topic
        cap = re.sub(r"#\S+", "", cap).strip()
        tags = []
        base = {"duo": ["explained", "learnontiktok", "science", "shorts"], "inkstory": ["truestory", "history", "animation", "shorts"],
                "mathshort": ["math", "computerscience", "animation", "shorts"]}[self.style]
        for t in ((raw.get("hashtags") if isinstance(raw, dict) and isinstance(raw.get("hashtags"), list) else []) or []) + base:
            t = re.sub(r"[^A-Za-z0-9_]", "", str(t))[:30].lower()
            if t and t not in tags and t not in BRANDS:
                tags.append(t)
        (self.pd / "director" / "caption.json").write_text(json.dumps({"caption": cap, "hashtags": tags[:8]}, indent=1, ensure_ascii=False))

    def write_brief(self, spec, topic, scores, warns, plan):
        L = [f"# {spec['title']}", "", f"- style: {self.style}" + (f" · format {plan['format']}" if plan.get("format") else ""), f"- topic: {topic}",
             f"- llm: {self.llm.describe() if self.llm else 'none'} · write {self.role} · punch-up {self.punch}",
             f"- scores: {scores}" if scores else "- scores: (no punch-up pass)"]
        if (spec.get("director") or {}).get("sources"):
            L.append("- sources: " + " ".join(spec["director"]["sources"]))
        if warns:
            L.append("- repaired: " + "; ".join(dict.fromkeys(warns))[:600])
        L += ["", "## Script", ""]
        for s in spec["scenes"]:
            who = ((s.get("lines") or [{}])[0].get("who")) or s.get("beat") or "narrator"
            L.append(f"- **{who}**: {s.get('say', '')}")
        (self.pd / "brief.md").write_text("\n".join(L) + "\n")

    def update_series(self, spec, topic, hook, plan):
        b = self.series or {"name": self.series_name, "style": self.style, "title": self.series_name.replace("-", " ").title(), "cast": [], "episodes": []}
        if self.style == "duo" and not b.get("host"):
            b["host"], b["sidekick"] = plan["host"], plan["sidekick"]
            b["cast"] = [{"name": plan["host"], "role": "host"}, {"name": plan["sidekick"], "role": "robot sidekick"}]
        b["episodes"] = (b.get("episodes", []) + [{"premise": topic, "topic": topic, "hook": hook, "format": plan.get("format"), "math_id": plan.get("math_id"),
                                                   "title": spec["title"], "project": self.pd.name}])[-80:]
        self.series = b
        self.LP.save_series(self.series_name, b)

    # ------------------------------------------------------------ batch planning (variety guard)
    def plan_batch(self, count, topics=(), fmt=None, host=None, sidekick=None):
        """-> list of per-short plans. Topics: [] / ["auto"] -> the model proposes distinct ones; one topic + count>1 ->
        distinct angles; several topics -> one short each. Duo formats rotate (least used in the series/history first)."""
        topics = [t for t in (topics or []) if t and str(t).strip()]
        auto = not topics or [str(t).lower() for t in topics] == ["auto"]
        plans = []
        if self.style == "mathshort":
            return self.plan_math(count, topics if not auto else [])
        h, eps = self.history()
        if auto or (len(topics) == 1 and count > 1):
            t0 = time.time()
            seed = None if auto else topics[0]
            self.progress("topic", 2, "picking distinct topics…" if auto else "finding distinct angles…")
            cands = self.propose(count + (3 if self.style == "inkstory" else 0), seed)
            if seed and self.style == "duo":
                cands = [{"topic": self.clean_topic(seed)}] + [c for c in cands if not near_dup(c["topic"], [seed], 0.6)]
            elif seed:
                cands = [{"topic": self.clean_topic(seed)}] + cands
            pool = cands
            self.timings["topic"] = round(time.time() - t0, 1)
        else:
            pool = [{"topic": self.clean_topic(t)} for t in topics]
            count = len(pool)
        if self.style == "duo":
            S = self.series or {}
            host = host or S.get("host")
            sidekick = sidekick or S.get("sidekick")
            from . import duo
            rnd = __import__("random").Random(len(h) * 31 + count)
            host = host or rnd.choice(sorted(duo.HOSTS))
            sidekick = sidekick or rnd.choice(sorted(duo.SIDEKICKS))
            used = {}
            for x in (h[-40:] + eps[-20:]):
                if x.get("format"):
                    used[x["format"]] = used.get(x["format"], 0) + 1
            last = [x.get("format") for x in (eps or h)[-2:]]
            for k, c in enumerate(pool[:count]):
                if fmt:
                    f = fmt
                else:
                    f = min(DUO_ROTATE, key=lambda x: (x in last[-1:], used.get(x, 0), DUO_ROTATE.index(x)))
                    used[f] = used.get(f, 0) + 1
                    last.append(f)
                plans.append({"topic": c["topic"], "format": f, "host": host, "sidekick": sidekick, "seed": len(h) + k + 1, "auto": auto,
                              **({"wikipedia": c["wikipedia"]} if c.get("wikipedia") else {})})
            return plans
        # inkstory: each story needs sources before it is planned
        for c in pool:
            if len(plans) >= count:
                break
            self.progress("research", 4, f"looking up sources: {c['topic'][:60]}")
            src = self.research(c["topic"], c.get("wikipedia"))
            if src and src.get("refuse"):
                self.out("[[refused]] " + json.dumps({"topic": c["topic"], "reason": src["refuse"]}))
                self.log(f"refused: {c['topic']}: {src['refuse']}")
                continue
            if not src:
                self.out("[[refused]] " + json.dumps({"topic": c["topic"], "reason": "no sources found; an ink story must be true and sourced, so this topic is skipped"}))
                self.log(f"refused (no sources found): {c['topic']}")
                continue
            if any(p["source"]["title"] == src["title"] for p in plans) or any(_norm_txt(src["title"]) == _norm_txt(x.get("source_title") or "") for x in h[-60:] + eps):
                self.log(f"skipped (same story as an earlier one): {src['title']}")
                continue
            plans.append({"topic": c["topic"], "source": src, "seed": len(h) + len(plans) + 1, "auto": auto})
            self.log(f"sources for '{c['topic']}': Wikipedia '{src['title']}' (+{len(src['urls']) - 1} web)")
        return plans

    def plan_math(self, count, topics):
        M = math_api()
        if not M:
            raise ValueError("mathshort is not available yet (engine/director/mathshort.py has no topics()/make_spec()); try again when it lands")
        cat = M.topics()
        ids = {t["id"] for t in cat}
        h, eps = self.history()
        used_series = [e.get("math_id") for e in eps if e.get("math_id")]
        used_hist = [x.get("math_id") for x in h if x.get("math_id")]
        plans = []
        if topics:
            for t in topics:
                t = str(t).strip()
                tid = t if t in ids else math_match(t, cat)
                if tid:
                    plans.append({"topic": tid, "math_id": tid, "seed": used_hist.count(tid) + 1})
                else:
                    plans.append({"topic": self.clean_topic(t), "seed": 1})
            if len(plans) == 1 and count > 1 and plans[0].get("math_id"):
                plans = [dict(plans[0], seed=plans[0]["seed"] + k) for k in range(count)]
            return plans
        order = math_order(cat)
        used = set(used_series) if self.series_name else set(used_hist)
        fresh = [i for i in order if i not in used]
        if len(fresh) < count:  # catalogue walked through: start a new lap (new seeds give new data, wording and hooks)
            self.log(f"catalogue: only {len(fresh)} unused topic(s) left; starting another lap with new seeds")
            fresh += [i for i in order if i not in fresh]
        for tid in fresh[:count]:
            plans.append({"topic": tid, "math_id": tid, "seed": used_hist.count(tid) + 1})
        return plans


