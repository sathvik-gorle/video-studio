"""LOCAL stream: one-shot director commands (contract 9) — work with a local LLM or with Claude.

  studio auto --mode short --style <lowpoly preset> [--count N] [--premise "…" | --premise auto] [--series NAME]
              [--model fast|strong|<ollama name>] [--punchup off|fast|strong] [--seconds S] [--dry-run]
  studio auto "<prompt>" [--sources f…] [--mode lecture|paper|slides|explainer|short] [--minutes N]
              [--theme T] [--voice V] [--llm local|claude|openai|auto] [--project slug]
              [--research auto|on|off] [--from STAGE] [--dry-run] [--no-render]
  studio feedback <project> "<free text>" [--rating 1-5] [--no-revise]
  studio revise <project> "<change request>" [--no-render]
  studio models [list|pull [name]|use <strong> [<fast>]]

Progress on stdout: `[[progress]] {"stage":…,"pct":…,"msg":…}`; last line `[[done]] {"project":…,"video":…}`.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

ENGINE = Path(__file__).resolve().parent.parent
if str(ENGINE) not in sys.path:
    sys.path.insert(0, str(ENGINE))

from director import llm as llmmod  # noqa: E402
from director.pipeline import STAGES, Director  # noqa: E402

HOME = Path(os.environ.get("STUDIO_HOME", Path.home() / "VideoStudio")).expanduser()
PROJECTS = HOME / "projects"
MODES = ["lecture", "paper", "slides", "explainer", "short"]


def say(*a):
    print(*a, flush=True)


def fail(msg, code=1):
    say("[[error]] " + json.dumps({"msg": msg}))
    print("[studio] ERROR:", msg, file=sys.stderr, flush=True)
    sys.exit(code)


def guess_mode(prompt, sources):
    p = (prompt or "").lower()
    if re.search(r"\b(short|reel|tiktok|vertical)\b", p):
        return "short"
    if sources:
        exts = {Path(s).suffix.lower() for s in sources}
        if exts & {".pptx", ".key", ".ppt"} or re.search(r"\b(slides?|deck)\b", p):
            return "slides"
        if re.search(r"\b(paper|arxiv|preprint)\b", p) or any("arxiv" in s for s in sources):
            return "paper"
        return "lecture"
    if re.search(r"\b(paper|arxiv)\b", p):
        return "paper"
    return "explainer"


def slugify(s):
    s = re.sub(r"[^a-z0-9]+", "-", (s or "video").lower()).strip("-")
    return "-".join(s.split("-")[:7])[:48] or "video"


def project_for(args, mode):
    """--project X uses exactly X (a path, or a folder name under projects/). Without it a dated slug is made
    from the prompt (re-runs on the same day reuse it)."""
    if args.project:
        q = Path(args.project).expanduser()
        if q.is_absolute() or args.project.startswith(("./", "../", "~")):
            d = q.resolve()
        else:
            if not re.match(r"^[A-Za-z0-9][A-Za-z0-9._\-]{0,80}$", args.project):
                fail(f"bad project name: {args.project!r}")
            d = PROJECTS / args.project
    else:
        d = PROJECTS / (time.strftime("%Y-%m-%d-") + slugify(args.prompt))
    (d / "assets").mkdir(parents=True, exist_ok=True)
    return d


def backend(which, pd):
    try:
        b = llmmod.get_backend(which, cache_dir=pd / "director" / "cache" if pd else None, log=lambda m: say("[director] " + m))
    except llmmod.LLMUnavailable as e:
        fail(str(e))
    say("[director] llm: " + b.describe())
    return b


LABEL_KEYS = {"depth": "depth", "pace": "pacing", "pacing": "pacing", "density": "density", "voice speed": "speed", "speed": "speed",
              "music mood": "music", "music": "music", "captions": "captions", "caption style": "caption_style",
              "accent colour": "accent", "accent color": "accent", "accent": "accent", "background": "bg", "display font": "font",
              "favour these visuals": "visual_bias", "favor these visuals": "visual_bias", "transition": "transition",
              "theme": "theme", "voice": "voice"}


def split_settings(prompt):
    """Accept the Studio app's 'Studio settings' / 'Extra instructions' blocks inside the prompt (older app builds)."""
    settings, instr = {}, ""
    m = re.search(r"\n\s*Extra instructions:\s*(.+)$", prompt, re.S)
    if m:
        instr = m.group(1).strip()
        prompt = prompt[:m.start()]
    m = re.search(r"\n\s*Studio settings[^\n]*:\s*\n((?:\s*-\s*[^\n]+\n?)+)", prompt)
    if m:
        for line in m.group(1).splitlines():
            mm = re.match(r"\s*-\s*([^:]+):\s*(.+)", line)
            if mm and mm.group(1).strip().lower() in LABEL_KEYS:
                settings[LABEL_KEYS[mm.group(1).strip().lower()]] = mm.group(2).strip()
        prompt = prompt[:m.start()] + prompt[m.end():]
    return prompt.strip(), settings, instr


def style_options(args, block):
    """Flags win over the prompt block. Returned keys feed the director preset (contract 8 names)."""
    o = dict(block)
    for k in ("depth", "pacing", "density", "speed", "music", "accent", "caption_style", "bg", "font", "visual_bias", "transition"):
        v = getattr(args, k, None)
        if v not in (None, ""):
            o[k] = v
    if args.captions is not None:
        o["captions"] = args.captions
    if args.no_captions:
        o["captions"] = "off"
    if "captions" in o:
        o["captions"] = str(o["captions"]).lower() not in ("off", "false", "no", "0", "none")
    if "speed" in o:
        try:
            o["speed"] = max(0.8, min(1.3, float(o["speed"])))
        except ValueError:
            o.pop("speed")
    if o.get("accent") and not re.match(r"^#[0-9a-fA-F]{6}$", str(o["accent"])):
        o.pop("accent")
    return o


# ----------------------------------------------------------------------------- handlers
def cmd_lowpoly(args, prompt):
    """Low-poly shorts on command: N distinct shorts, each its own project, sequentially (director/lowpoly.py)."""
    from director import lowpoly as LP
    from director import stage3d as S3
    from director import presets as _pm
    style = _pm.get_lowpoly(args.short_style)["id"]
    seed = args.premise if args.premise is not None else (prompt or "auto")
    count = max(1, min(20, int(args.count or 1)))
    which = args.llm or "local"
    cache = HOME / "cache" / "lowpoly"
    llm = backend(which, None)
    llm.cache_dir = cache
    role = "fast"
    if llm.name == "ollama":
        m = (args.model or "fast").strip()
        if m == "strong":
            role = "strong"
        elif m == "fast":
            fast = llm.s.get("fast") or llm.pick(llmmod.FAST_PREF)
            if fast:
                llm.s["fast"] = fast
        else:
            llm.s["fast"] = m
        say(f"[director] model for writing: {llm.model(role)}" + (f", punch-up: {llm.model(args.punchup)}" if args.punchup in ("fast", "strong") else ""))
    vocab = S3.Vocab()
    say(f"[director] scene3d vocabulary from {vocab.source}: {len(vocab.values('verbs'))} verbs, shots {', '.join(vocab.values('shot'))}"
        + (f", new: {', '.join(sorted(vocab.extra))}" if vocab.extra else ""))
    if args.fast and not args.model:
        args.model = "fast"
    cast_voices = [x.strip() for x in (args.cast or "").split(",") if x.strip()]
    opts = {"music": (re.sub(r"[^a-z0-9_]", "", args.music.lower()) or None) if args.music else None, "look": args.look, "cast_voices": cast_voices, "short_style": style, "premise": seed, "seconds": args.seconds, "series": args.series, "role": role,
            "punchup": args.punchup or "off", "dry_run": args.dry_run, "voice": args.voice, "speed": args.speed,
            "caption_style": args.caption_style, "unload": False}
    stamp = time.strftime("%Y-%m-%d-")
    plan_dir = HOME / "batches" / (stamp + style + time.strftime("-%H%M%S"))
    planner = LP.LowPoly(plan_dir, opts, llm, out=say, vocab=vocab)
    t0 = time.time()
    picked, info = planner.premises(count, seed=None if seed in ("", "auto") else seed)
    say(f"[director] {len(picked)} premise(s) in {time.time() - t0:.0f}s:")
    for k, x in enumerate(picked):
        say(f"  {k + 1}. {x}")
    results = []
    for k, premise in enumerate(picked[:count]):
        base = PROJECTS / (stamp + style + "-" + slugify(premise))
        pd, n = base, 2
        if args.project and count == 1:
            pd = project_for(args, "short")
        while pd.exists() and (pd / "video.json").exists():
            pd = base.with_name(base.name + f"-{n}"); n += 1
        (pd / "assets").mkdir(parents=True, exist_ok=True)
        say("[[item]] " + json.dumps({"i": k + 1, "n": count, "project": str(pd), "premise": premise}))
        d = LP.LowPoly(pd, dict(opts, item=(k + 1, count)), llm, out=say, vocab=vocab)
        d.timings.update({f"batch_{x}": round(v / max(1, count), 1) for x, v in planner.timings.items()})
        try:
            video, spec = d.run(premise=premise, premise_info=info)
        except llmmod.LLMUnavailable as e:
            fail(f"LLM became unavailable: {e}")
        except Exception as e:
            import traceback
            traceback.print_exc()
            say("[[item-error]] " + json.dumps({"i": k + 1, "project": str(pd), "error": f"{type(e).__name__}: {str(e)[:300]}"}))
            results.append({"project": str(pd), "video": None, "error": str(e)[:300]})
            continue
        results.append({"project": str(pd), "video": video, "title": spec["title"], "seconds": d.timings.get("total")})
        say("[[item-done]] " + json.dumps(results[-1]))
        say("[[done]] " + json.dumps(dict(results[-1], short=k + 1, of=count)))
    if hasattr(llm, "unload"):
        llm.unload()
    ok = [r for r in results if r.get("video") or args.dry_run]
    first = ok[0] if ok else (results[0] if results else {"project": None, "video": None})
    say("[[done]] " + json.dumps({"summary": True, "project": first["project"], "video": first.get("video"), "videos": [r.get("video") for r in results],
                                  "projects": [r["project"] for r in results], "items": results}))


def cmd_auto(args):
    if args.short_style:
        from director import presets as _pm
        if args.short_style in _pm.lowpoly_ids() and (args.mode in (None, "short")):
            return cmd_lowpoly(args, args.prompt)
    if not (args.prompt or "").strip():
        fail("a prompt is required (or use --mode short --style <lowpoly preset> with --premise)")
    sources = [str(Path(s).expanduser()) for s in (args.sources or [])]
    for s in sources:
        if not s.startswith("http") and not Path(s).exists():
            fail(f"source not found: {s}")
    prompt, block, instr = split_settings(args.prompt)
    if args.instructions:
        instr = (instr + "\n" + args.instructions).strip()
    theme = args.theme or block.pop("theme", None)
    voice = args.voice or block.pop("voice", None)
    block.pop("theme", None); block.pop("voice", None)
    mode = args.mode or ("short" if args.short_style else guess_mode(prompt, sources))
    if args.short_style:
        from director import presets as _pm
        if args.short_style not in _pm.short_ids():
            fail(f"unknown --style {args.short_style}; choose from: {', '.join(_pm.short_ids())}")
    minutes = args.minutes if args.minutes else (args.seconds / 60 if args.seconds else None)
    pd = project_for(args, mode)
    llm = backend(args.llm or ("local" if mode == "short" else None), pd)
    opts = {"prompt": prompt, "mode": mode, "minutes": minutes, "theme": theme, "voice": voice, "sources": sources,
            "research": args.research, "from_stage": args.from_stage, "dry_run": args.dry_run, "no_render": args.no_render,
            "style": style_options(args, block), "instructions": instr, "short_style": args.short_style}
    (pd / "director").mkdir(parents=True, exist_ok=True)
    (pd / "director" / "request.json").write_text(json.dumps(opts, indent=1))
    say(f"[director] project: {pd}  mode: {mode}")
    d = Director(pd, opts, llm, out=say)
    try:
        video = d.run()
    except llmmod.LLMUnavailable as e:
        fail(f"LLM became unavailable: {e}. Re-run the same command to resume (finished stages are kept).")
    except Exception as e:
        import traceback
        traceback.print_exc()
        fail(f"{type(e).__name__}: {e}. Re-run to resume; use --from <stage> to redo a stage.")
    say("[[done]] " + json.dumps({"project": str(pd), "video": video, "spec": str(pd / "video.json")}))


def _proj(p):
    q = Path(p).expanduser()
    if q.exists():
        return q.resolve()
    if (PROJECTS / p).exists():
        return PROJECTS / p
    m = sorted(PROJECTS.glob(f"*{p}*"))
    if len(m) == 1:
        return m[0]
    fail(f"project not found: {p}")


def cmd_feedback(args):
    from director.feedback import cmd_feedback as fb
    pd = _proj(args.project)
    llm = backend(args.llm, pd)
    video = fb(pd, args.text, args.rating, llm, out=say, revise=not args.no_revise, render=not args.no_render)
    say("[[done]] " + json.dumps({"project": str(pd), "video": video}))


def cmd_revise(args):
    from director.feedback import cmd_revise as rv
    pd = _proj(args.project)
    llm = backend(args.llm, pd)
    video = rv(pd, args.request, llm, out=say, render=not args.no_render)
    say("[[done]] " + json.dumps({"project": str(pd), "video": video}))


def cmd_models(args):
    s = llmmod.llm_settings()
    o = llmmod.OllamaBackend(s)
    up = o.available()
    inst = o.installed() if up else []
    act = args.action or "list"
    if act == "list":
        say(f"Ollama: {'running at ' + o.host if up else 'not running (install: brew install ollama; start: ollama serve)'}")
        if up:
            say(f"  strong role → {o.model('strong')}   fast role → {o.model('fast')}" + ("   (from prefs/env)" if s.get('strong') else "   (autodetected)"))
            say("Installed:")
            for m in inst:
                say(f"  · {m}")
        say("Recommended for this Mac (48 GB):")
        for name, gb, role, why in llmmod.RECOMMENDED:
            mark = "✓" if any(m == name or m == name + ":latest" for m in inst) else " "
            say(f"  [{mark}] {name:<16} ≈{gb:>5.1f} GB  {role:<6}  {why}")
        say("Install one: studio models pull <name>    Choose roles: studio models use <strong> [<fast>]")
        say(f"Claude CLI: {'found' if shutil.which('claude') else 'not found'} (used by --llm claude / auto when logged in)")
        return
    if act == "pull":
        if not shutil.which("ollama"):
            fail("ollama is not installed (brew install ollama)")
        names = args.names or [llmmod.RECOMMENDED[0][0], llmmod.RECOMMENDED[2][0]]
        for n in names:
            gb = next((g for m, g, _, _ in llmmod.RECOMMENDED if m == n), None)
            say(f"[director] pulling {n}" + (f" (≈{gb:.1f} GB download)" if gb else " (size: see ollama.com/library)"))
            r = subprocess.run(["ollama", "pull", n])
            if r.returncode != 0:
                fail(f"ollama pull {n} failed")
        return
    if act == "use":
        if not args.names:
            fail("usage: studio models use <strong> [<fast>]")
        f = HOME / "prefs.json"
        p = json.loads(f.read_text()) if f.exists() else {}
        p.setdefault("llm", {})["strong"] = args.names[0]
        p["llm"]["fast"] = args.names[1] if len(args.names) > 1 else args.names[0]
        f.write_text(json.dumps(p, indent=2))
        say(f"[director] strong={p['llm']['strong']} fast={p['llm']['fast']} saved to {f}")
        return
    fail(f"unknown action {act}")


# ----------------------------------------------------------------------------- registration (contract 1)
def register(sp):
    a = sp.add_parser("auto", help="prompt (+ sources) → finished video, directed by a local LLM or Claude")
    a.add_argument("prompt", nargs="?", default="")
    a.add_argument("--sources", nargs="+", default=[])
    a.add_argument("--count", type=int, default=1, help="low-poly shorts: make N distinct shorts in one go")
    a.add_argument("--premise", help='low-poly shorts: a premise (data, not instructions) or "auto" to invent and rank premises')
    a.add_argument("--series", help="low-poly shorts: recurring world/cast name (bible in ~/VideoStudio/series/<name>.json)")
    a.add_argument("--model", help="low-poly shorts: fast (default) | strong | an Ollama model name, for the writing calls")
    a.add_argument("--look", choices=["ps2", "ps2-cutscene", "ps1", "toy", "toon"], help="low-poly shorts: picture look (default: the preset's)")
    a.add_argument("--cast", help="low-poly shorts: Kokoro voices, comma list, narrator first (e.g. am_onyx,am_fenrir,af_bella)")
    a.add_argument("--fast", action="store_true", help="low-poly shorts: fast-model path (same as --model fast, the default)")
    a.add_argument("--punchup", choices=["off", "fast", "strong"], help="low-poly shorts: optional punch-up pass and the model for it (default off)")
    a.add_argument("--mode", choices=MODES)
    a.add_argument("--minutes", type=float)
    a.add_argument("--theme")
    a.add_argument("--voice")
    a.add_argument("--llm", default=None, help="local | claude | openai | auto (default: local for --mode short, else prefs.json llm.backend, else auto)")
    a.add_argument("--project")
    a.add_argument("--seconds", type=float, help="length for shorts (alternative to --minutes)")
    a.add_argument("--style", dest="short_style", help="short preset id (educational or entertainment), e.g. explain-45, stick-skit; see docs/research/shorts*-presets.json")
    a.add_argument("--depth", help="overview | standard | deep")
    a.add_argument("--pace", "--pacing", dest="pacing", help="calm | steady | lively | fast")
    a.add_argument("--density", help="low | medium | high (on-screen text)")
    a.add_argument("--speed", help="voice speed, e.g. 1.05")
    a.add_argument("--music", help="music mood: calm | focus | upbeat | tense | epic | wonder | none, or a music_tunes tune (low-poly shorts validate it and fall back)")
    a.add_argument("--accent", help="#rrggbb theme accent")
    a.add_argument("--captions", choices=["on", "off"])
    a.add_argument("--no-captions", action="store_true")
    a.add_argument("--caption-style", dest="caption_style")
    a.add_argument("--bg", help="background painter override (solid|grid|paper|…)")
    a.add_argument("--font", help="display font override")
    a.add_argument("--transition")
    a.add_argument("--visual-bias", dest="visual_bias", help="visual types to favour, comma separated")
    a.add_argument("--instructions", help="extra free-text instructions for this video")
    a.add_argument("--research", choices=["auto", "on", "off"], default="auto", help="web research for no-source modes (auto = explainer/paper only, when online)")
    a.add_argument("--from", dest="from_stage", choices=STAGES)
    a.add_argument("--dry-run", action="store_true", help="stop after writing video.json")
    a.add_argument("--no-render", action="store_true", help="stop after preview (no final render)")
    a.set_defaults(func=cmd_auto)

    a = sp.add_parser("feedback", help="turn a reaction into stored lessons (+ revise this video if asked)")
    a.add_argument("project")
    a.add_argument("text")
    a.add_argument("--rating", type=int, choices=[1, 2, 3, 4, 5])
    a.add_argument("--llm", default=None)
    a.add_argument("--no-revise", action="store_true")
    a.add_argument("--no-render", action="store_true")
    a.set_defaults(func=cmd_feedback)

    a = sp.add_parser("revise", help="change only the affected scenes of a video and re-render")
    a.add_argument("project")
    a.add_argument("request")
    a.add_argument("--llm", default=None)
    a.add_argument("--no-render", action="store_true")
    a.set_defaults(func=cmd_revise)

    a = sp.add_parser("models", help="list / pull / choose local LLMs for the director")
    a.add_argument("action", nargs="?", choices=["list", "pull", "use"])
    a.add_argument("names", nargs="*")
    a.set_defaults(func=cmd_models)


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(prog="studio", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    register(sp)
    x = ap.parse_args(argv)
    x.func(x)


if __name__ == "__main__":
    main()
