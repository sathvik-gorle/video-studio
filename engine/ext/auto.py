"""LOCAL stream: one-shot director commands (contract 9) — work with a local LLM or with Claude.

  studio auto --mode short --style duo|inkstory|mathshort [--count N] [--topic "…"|auto] [--format F] [--host N] [--sidekick N]
              [--series NAME] [--seconds S] [--music M] [--fast]
  studio auto --mode short --style <lowpoly preset> [--count N] [--premise "…" | --premise auto] [--series NAME]
              [--model fast|strong|<ollama name>] [--punchup off|fast|strong] [--seconds S] [--dry-run]
  studio auto "<X>" --mode short --style met-me|ps2-cutscene|maxim --premise "<X>" [--project NAME]
              [--music-track <id>|auto|none] [--music <mood>]          (cutscene monologues; music: `studio music list`)
  studio auto "<prompt>" [--sources f…] [--mode lecture|paper|slides|explainer] [--minutes N]
              [--theme T] [--voice V] [--llm local|claude|api|openai|auto] [--project slug]
              [--research auto|on|off] [--from STAGE] [--dry-run] [--no-render]
  studio feedback <project> "<free text>" [--rating 1-5] [--no-revise]
  studio revise <project> "<change request>" [--no-render]
  studio models [list|pull [name]|use <strong> [<fast>]]

Progress on stdout: `[[progress]] {"stage":…,"pct":…,"msg":…}`; last line `[[done]] {"project":…,"video":…}`.
Batches (shorts): per item `[[item]]` … `[[done]]` (one per made item), `[[skipped]] {"i","n","topic","reason"}` for an item
that was refused (no sources, false premise, unsupported claims after repair) and a final `[[summary]] {...}` (not `[[done]]`).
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

from director import facts as FX  # noqa: E402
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


RETIRED_TYPES = {"rig2d"}  # 2D stick-figure skits: cut for quality (2026-12-07); old specs still render


def retired_styles():
    """{short preset id: (replacement, reason)} for presets moved to "retired_presets" in docs/research/shorts*-presets.json."""
    out = {}
    for fn in ("shorts-presets.json", "shorts-entertainment-presets.json"):
        try:
            d = json.loads((ENGINE.parent / "docs" / "research" / fn).read_text())
        except Exception:
            continue
        for p in d.get("retired_presets") or []:
            if isinstance(p, dict) and isinstance(p.get("id"), str):
                out[p["id"]] = (p.get("replaced_by") if isinstance(p.get("replaced_by"), str) else "inkstory",
                                str(p.get("retired_reason") or "cut for quality")[:200])
    return out


def check_not_retired(style):
    r = retired_styles().get(style or "")
    if r:
        fail(f"--style {style} is a retired style ({r[1]}). Use --style {r[0]} instead.")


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
    if o.get("visual_bias"):  # a retired visual type (rig2d) is never favoured; warn and drop it
        raw = o["visual_bias"] if isinstance(o["visual_bias"], list) else str(o["visual_bias"]).split(",")
        vb = [str(x).strip() for x in raw if str(x).strip()]
        gone = [x for x in vb if x in RETIRED_TYPES]
        if gone:
            say(f"[director] warning: {', '.join(gone)} is a retired visual type (2D stick figures, cut for quality); ignored")
            vb = [x for x in vb if x not in RETIRED_TYPES]
            if vb:
                o["visual_bias"] = ",".join(vb)
            else:
                o.pop("visual_bias")
    return o


# ----------------------------------------------------------------------------- handlers
def skipped(i, n, topic, reason, pd):
    """A refused/unusable item: an explicit per-item line (the app shows it as skipped with the reason) + a terminal progress event."""
    say("[[skipped]] " + json.dumps({"i": i, "n": n, "topic": topic, "reason": str(reason)[:400], **({"project": str(pd)} if pd else {})}))
    say("[[progress]] " + json.dumps({"short": i, "of": n, "stage": "skipped", "pct": 100, "msg": str(reason)[:160]}))


def story_opts(args):
    """--quality / --writer (> prefs.json llm.quality / llm.writer) and the staged story pipeline switch."""
    p = (llmmod.load_prefs().get("llm") or {})
    q = args.quality or str(p.get("quality") or "best").lower()
    w = args.writer or str(p.get("writer") or "auto").lower()
    return {"quality": q if q in ("default", "best") else "best", "writer": w if w in ("local", "claude", "auto") else "auto",
            "story": not args.no_story, "allow_short": args.allow_short}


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
            "caption_style": args.caption_style, "unload": False, **story_opts(args)}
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
        except FX.Refused as e:
            skipped(k + 1, count, premise, e.reason, pd)
            results.append({"project": str(pd), "video": None, "skipped": e.reason})
            continue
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
    say("[[summary]] " + json.dumps({"summary": True, "project": first["project"], "video": first.get("video"), "videos": [r.get("video") for r in results],
                                     "projects": [r["project"] for r in results], "items": results}))


def cmd_styleshort(args):
    """duo / inkstory / mathshort on command (director/pipeline.py StyleShort): N shorts, each its own project, with a
    variety guard across the batch and against the series' / history's earlier outlines."""
    from director import pipeline as PL
    from director import duo as DUO
    style = args.short_style
    count = max(1, min(20, int(args.count or 1)))
    topics = [t for t in (args.topic or []) if t and t.strip()]
    if args.premise and args.premise.strip():
        topics = [args.premise] + topics
    if not topics and (args.prompt or "").strip() and style != "mathshort":
        topics = [args.prompt]
    if style == "mathshort" and len(topics) == 1 and "," in topics[0] and not " " in topics[0].strip():
        topics = [t for t in topics[0].split(",") if t]
    if any(len(t) > 300 for t in topics):
        fail("a topic is at most 300 characters")
    if args.format and style != "duo":
        fail("--format is only for --style duo")
    if args.format and args.format not in DUO.FORMATS:
        fail(f"unknown --format {args.format}; choose from: {', '.join(DUO.FORMATS)}")
    for flag, v in (("--host", args.host), ("--sidekick", args.sidekick)):
        if v and (style != "duo" or not PL.name_ok(v)):
            fail(f"{flag} must be one capitalised first name (letters only, e.g. Maya), not an id, brand or real person" if style == "duo" else f"{flag} is only for --style duo")
    if args.host and args.sidekick and args.host == args.sidekick:
        fail("--host and --sidekick need different names")
    if args.voice and not re.match(r"^[a-z]{2}_[a-z]+$", args.voice):
        fail("bad --voice")
    if args.seconds and not 15 <= args.seconds <= 180:
        fail("--seconds must be 15-180")
    music = (re.sub(r"[^a-z0-9_]", "", args.music.lower()) or None) if args.music else None
    need_llm = style != "mathshort" or any(not re.match(r"^[a-z0-9_]+$", t.strip()) for t in topics if t.lower() != "auto")
    llm, role, punch = None, "fast", "off"
    if need_llm:
        llm = backend(args.llm or "local", None)
        llm.cache_dir = HOME / "cache" / style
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
            punch = args.punchup or ("off" if args.fast else "strong")
            if punch == "strong" and llm.model("strong") == llm.model(role) and role == "fast":
                say(f"[director] no stronger local model than {llm.model(role)}: punch-up runs on it")
        else:
            punch = args.punchup or ("off" if args.fast else "strong")
        if style == "mathshort":
            punch = "off"
        say(f"[director] writing model: {llm.model(role)}" + (f", punch-up: {llm.model(punch)}" if punch in ("fast", "strong") else ", punch-up: off"))
    opts = {"seconds": args.seconds, "series": args.series, "role": role, "punchup": punch, "dry_run": args.dry_run, "voice": args.voice,
            "speed": args.speed, "music": music, **story_opts(args)}
    try:
        planner = PL.StyleShort(style, opts, llm, out=say)
    except ValueError as e:
        fail(str(e))
    t0 = time.time()
    try:
        plans = planner.plan_batch(count, topics, fmt=args.format, host=args.host, sidekick=args.sidekick)
    except (ValueError, llmmod.LLMError) as e:
        fail(str(e))
    if not plans:
        fail("no topic could be used" + (" (no sources found for any of them; ink stories must be true and sourced)" if style == "inkstory" else ""))
    say(f"[director] {len(plans)} short(s) planned in {time.time() - t0:.0f}s:")
    for k, p in enumerate(plans):
        say(f"  {k + 1}. {p['topic']}" + (f"  [{p['format']}]" if p.get("format") else ""))
    n_total = len(plans)
    if len(plans) < count and style != "mathshort":
        say(f"[director] only {len(plans)} of {count} topics were usable")
        n_total = count
        why = "no sources could be found for this topic (ink stories must be true and sourced)" if style == "inkstory" else "no usable distinct topic was found"
        given = [t for t in topics if t.lower() != "auto"]
        used = {p["topic"].lower() for p in plans}
        left = [t for t in given if PL.spoken(t, 24).rstrip(".").lower() not in used]
        for j in range(len(plans), count):   # explicit per-item lines, before the real items, so the last [[done]] is a real item
            skipped(j + 1, count, left[j - len(plans)] if j - len(plans) < len(left) else None, why, None)
    batch_t = {f"batch_{k}": round(v / max(1, len(plans)), 1) for k, v in planner.timings.items()}
    _, avoid_h = planner.avoid_lists()
    stamp = time.strftime("%Y-%m-%d-")
    results = []
    n = n_total
    for k, plan in enumerate(plans):
        base = PROJECTS / (stamp + style + "-" + slugify(plan["topic"]))
        pd, j = base, 2
        if args.project and n == 1:
            pd = project_for(args, "short")
        while pd.exists() and (pd / "video.json").exists():
            pd = base.with_name(base.name + f"-{j}"); j += 1
        (pd / "assets").mkdir(parents=True, exist_ok=True)
        say("[[item]] " + json.dumps({"i": k + 1, "n": n, "project": str(pd), "premise": plan["topic"]}))
        d = PL.StyleShort(style, opts, llm, out=say)
        plan = dict(plan, avoid_hooks=list(avoid_h), batch_timings=batch_t)
        try:
            video, spec = d.run_one(pd, (k + 1, n), plan)
        except llmmod.LLMUnavailable as e:
            fail(f"LLM became unavailable: {e}")
        except FX.Refused as e:
            skipped(k + 1, n, plan["topic"], e.reason, pd)
            results.append({"project": str(pd), "video": None, "skipped": e.reason, "topic": plan["topic"]})
            continue
        except Exception as e:
            import traceback
            traceback.print_exc()
            say("[[item-error]] " + json.dumps({"i": k + 1, "project": str(pd), "error": f"{type(e).__name__}: {str(e)[:300]}"}))
            results.append({"project": str(pd), "video": None, "error": str(e)[:300]})
            continue
        avoid_h.append(spec["director"].get("hook"))
        results.append({"project": str(pd), "video": video, "title": spec["title"], "seconds": d.timings.get("total")})
        say("[[item-done]] " + json.dumps(results[-1]))
        say("[[done]] " + json.dumps(dict(results[-1], short=k + 1, of=n)))
    if llm is not None and hasattr(llm, "unload"):
        llm.unload()
    ok = [r for r in results if r.get("video") or args.dry_run]
    first = ok[0] if ok else (results[0] if results else {"project": None, "video": None})
    say("[[summary]] " + json.dumps({"summary": True, "project": first["project"], "video": first.get("video"), "videos": [r.get("video") for r in results],
                                     "projects": [r["project"] for r in results], "items": results}))
    if not ok:
        sys.exit(1)


CHAT_STYLES = ("text-story",)  # retired preset (one full-screen chat); kept so a resumed old project still folds
KEPT_SHORT_HINT = ("pick a short style: --style duo | inkstory | mathshort | met-me | ps2-cutscene, or a low-poly preset "
                   "(e.g. town-rule-story, ps2-mission, cozy-diorama-loop)")


def chat_only(spec):
    """text-story: turn the director's spec into ONE full-screen chat conversation.

    Non-chat scenes (title / statement / outro cards) are folded into the neighbouring chat scene (their narration is
    kept); every chat scene shows the earlier messages already on screen (at -1), so no frame is an empty chat; the
    first message is on screen from frame 0; one contact, full-bleed (`frame: false`). Returns (spec, report)."""
    chapters = spec.get("chapters") if isinstance(spec.get("chapters"), list) else None
    scenes = [s for c in chapters for s in (c.get("scenes") or [])] if chapters else list(spec.get("scenes") or [])
    is_chat = lambda s: isinstance(s, dict) and isinstance(s.get("visual"), dict) and s["visual"].get("type") == "chat" \
        and any(str(m if isinstance(m, str) else (m.get("text") or m.get("msg") or m.get("message") or "") if isinstance(m, dict) else "").strip()
                for m in s["visual"].get("messages") or [])
    chats = [s for s in scenes if is_chat(s)]
    if not chats:
        return None, "no chat scene with messages"
    out, pending = [], []
    for s in scenes:
        if is_chat(s):
            s = json.loads(json.dumps(s))
            if pending:  # leading cards: their narration opens the first chat scene
                s["say"] = " ".join([x for x in pending if x] + [s.get("say") or ""]).strip()
                pending = []
            out.append(s)
        else:
            say = (s.get("say") or "").strip() if isinstance(s, dict) else ""
            if out:
                out[-1]["say"] = ((out[-1].get("say") or "") + " " + say).strip()
                if isinstance(s, dict) and s.get("pause"):
                    out[-1]["pause"] = max(float(out[-1].get("pause") or 0), float(s["pause"]))
            else:
                pending.append(say)
    first = out[0]["visual"]
    keep = {k: first[k] for k in ("contact", "group", "status", "mode", "accent", "time", "avatar", "avatarColor", "me") if k in first}
    history, wait = [], 0.0  # wait: a typing pause carried to the next real message, even across scenes
    for k, s in enumerate(out):
        v = s["visual"]
        raw = [m if isinstance(m, dict) else {"text": str(m)} for m in v.get("messages") or []]
        # history shown at -1 came from an earlier fold (a resumed run): drop it, it is rebuilt below, so folding is idempotent
        raw = [m for m in raw if not (isinstance(m.get("at"), (int, float)) and m["at"] < 0)]
        msgs = []
        for m in raw:  # a text-less "typing pause" message would render as an empty bubble: turn it into a pause
            if not str(m.get("text") or m.get("msg") or m.get("message") or "").strip():
                try:
                    wait += float(m.get("typing") or m.get("pause") or 0)
                except (TypeError, ValueError):
                    pass
                continue
            # the 1.16x punch-in zoom crops a full-bleed (frame: false) screen's header and bubble edges
            m = {kk: vv for kk, vv in m.items() if kk not in ("zoom", "twist")}
            if wait and "at" not in m:
                m = dict(m, pause=float(m.get("pause") or 0) + wait)
            msgs.append(m)
            wait = 0.0
        if not history and msgs:
            msgs[0] = dict(msgs[0], at=0)  # the hook message is on screen at once
            msgs[0].pop("cue", None)
        shown = [{key: m[key] for key in ("from", "who", "text", "reaction", "read") if key in m} | {"at": -1, "reactAt": -1, "readAt": -1}
                 for m in history]
        s["visual"] = dict({kk: vv for kk, vv in v.items() if kk not in ("messages", "contact", "group", "frame")}, **keep,
                           frame=False, messages=shown + msgs, **({"continue": True} if k else {}))
        history += msgs
    if chapters:
        spec["chapters"] = [dict(chapters[0], scenes=out)]
    else:
        spec["scenes"] = out
    return spec, f"{len(scenes)} scenes -> {len(out)} chat scenes, {len(history)} messages"


def run_chat_story(d, pd, args):
    """Director to video.json (dry run), fold it into one full-screen chat, then voice + render as usual."""
    d.o["dry_run"] = True
    d.run()
    f = pd / "video.json"
    spec, rep = chat_only(json.loads(f.read_text()))
    if spec is None:
        fail(f"text-story: the director wrote {rep}; re-run with --from visuals to redo the scenes")
    f.write_text(json.dumps(spec, indent=1, ensure_ascii=False))
    say(f"[director] text-story: {rep} (full-screen chat only)")
    if args.dry_run:
        return None
    # Voice + render the folded spec with the engine directly. The director's balance / preview-repair rounds rebuild
    # video.json from its own (unfolded) chapter state, which would bring the title / outro cards back.
    d.engine("tts", pd, stage="tts")
    d.engine("preview", pd, stage="preview")
    issues = pd / "qa" / "layout_issues.txt"
    if issues.exists() and issues.read_text().strip():
        say("[director] text-story: layout notes (not auto-repaired, see qa/layout_issues.txt):\n" + issues.read_text().strip()[:800])
    if getattr(args, "no_render", False):
        return None
    d.engine("make", pd, stage="make")
    outs = sorted((pd / "out").glob("*.mp4"), key=lambda p: p.stat().st_mtime)
    return str(outs[-1]) if outs else None


CUTSCENE_STYLES = ("met-me", "ps2-cutscene", "maxim", "ps2cutscene", "ps2-maxim", "maxim-style")


def cutscene_music(args):
    """met-me / ps2-cutscene: --music-track (library track id | auto | none) and --music (library or engine mood | none),
    else the per-style default in prefs.json (music.default), else the audio profile's auto pick. The choice is written
    into the project's video.json "music" (so `studio music set` can change it later). Bad values fail in one line."""
    import music_choice as MC
    try:
        music, why = MC.resolve(args.short_style, getattr(args, "music_track", None), args.music)
    except MC.Bad as e:
        fail(str(e))
    say(f"[director] music: {MC.describe(music)} ({why})")
    if music is None:
        return
    from director import metme
    if getattr(metme.write_project, "_music_wrapped", False):
        return

    def write_project(spec, out, _orig=metme.write_project):
        spec["music"] = dict(music)
        return _orig(spec, out)
    write_project._music_wrapped = True
    metme.write_project = write_project   # ps2cutscene writes through metme.write_project too


def cmd_auto(args):
    check_not_retired(args.short_style)
    if getattr(args, "look", None) == "maxim-ai" and args.short_style not in ("met-me", "ps2-cutscene", "maxim", "ps2cutscene", "ps2-maxim", "maxim-style"):
        fail("--look maxim-ai is for the ps2-cutscene (maxim) and met-me styles")
    cutscene = args.short_style in CUTSCENE_STYLES and args.mode in (None, "short")
    if getattr(args, "music_track", None) and not cutscene:
        fail("--music-track picks a music-library track; it is for --style met-me and ps2-cutscene (maxim)")
    if cutscene:
        cutscene_music(args)
    if args.short_style == "met-me" and args.mode in (None, "short"):  # director/metme.py (cutscene monologue + sting)
        from director import metme
        return metme.cmd_auto(args, say=say, fail=fail, projects=PROJECTS, llm_backend=lambda w: backend(w, None),
                              project_dir=project_for(args, "short") if args.project else None, writer=story_opts(args)["writer"])
    if args.short_style in ("ps2-cutscene", "maxim", "ps2cutscene", "ps2-maxim", "maxim-style") and args.mode in (None, "short"):
        from director import ps2cutscene  # seated PS2-cutscene monologue ("maxim style"), shares met-me's writer + make
        return ps2cutscene.cmd_auto(args, say=say, fail=fail, projects=PROJECTS, llm_backend=lambda w: backend(w, None),
                                    project_dir=project_for(args, "short") if args.project else None, writer=story_opts(args)["writer"])
    if args.short_style in ("duo", "inkstory", "mathshort") and args.mode in (None, "short"):
        return cmd_styleshort(args)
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
            gone = retired_styles()
            fail(f"unknown --style {args.short_style}; choose from: {', '.join(x for x in _pm.short_ids() if x not in gone)}")
    if mode == "short" and not args.short_style:  # the generic slide short was retired with explain-45 & co.
        fail(f"--mode short needs a style: {KEPT_SHORT_HINT}")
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
        video = run_chat_story(d, pd, args) if args.short_style in CHAT_STYLES else d.run()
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
    a.add_argument("--premise", help='low-poly shorts: a premise (data, not instructions) or "auto" to invent and rank premises; duo/inkstory/mathshort: a topic')
    a.add_argument("--topic", action="append", help='duo / inkstory / mathshort: a topic (repeatable; data, not instructions), "auto" to have the model propose distinct ones; mathshort: a catalogue id, or auto to walk the catalogue without repeats')
    a.add_argument("--format", help="duo: dialogue format (myth_vs_fact, is_it_true, eli5, three_reasons, hot_take, news_30s, quiz_bot); default rotates")
    a.add_argument("--host", help="duo: host name (one capitalised first name, e.g. Maya)")
    a.add_argument("--sidekick", help="duo: robot sidekick name (one capitalised first name, e.g. Bolt)")
    a.add_argument("--series", help="low-poly shorts: recurring world/cast name (bible in ~/VideoStudio/series/<name>.json)")
    a.add_argument("--model", help="low-poly shorts: fast (default) | strong | an Ollama model name, for the writing calls")
    a.add_argument("--look", choices=["ps2", "ps2-cutscene", "ps1", "toy", "toon", "maxim-ai"], help="low-poly shorts: picture look (default: the preset's); maxim-ai: the ps2-cutscene / met-me styles with the optional AI-look stage (engine/neural, local image model, off unless asked)")
    a.add_argument("--cast", help="low-poly shorts: Kokoro voices, comma list, narrator first (e.g. am_onyx,am_fenrir,af_bella)")
    a.add_argument("--fast", action="store_true", help="low-poly shorts: fast-model path (same as --model fast, the default)")
    a.add_argument("--punchup", choices=["off", "fast", "strong"], help="low-poly shorts: optional punch-up pass and the model for it (default off)")
    a.add_argument("--quality", choices=["default", "best"], help="shorts writers: best (default for the staged story) = every pass on the strongest local model; default = fast drafts, strong judge/critic/verifier")
    a.add_argument("--writer", choices=["auto", "claude", "local"], help="shorts writers: auto (default) = the Claude writer (Anthropic API, director/claude_writer.py) for the comedy/cartoon story stages when a key works, else local; claude = also the claude CLI for the other passes; local = local models only. Every Claude step falls back to local with one printed line")
    a.add_argument("--no-story", action="store_true", help="shorts: old one-shot script path instead of premise > beats > shots > critic")
    a.add_argument("--allow-short", action="store_true", help="shorts: accept a script under 85%% of the target length without flagging it as a problem")
    a.add_argument("--mode", choices=MODES)
    a.add_argument("--minutes", type=float)
    a.add_argument("--theme")
    a.add_argument("--voice")
    a.add_argument("--llm", default=None, help="local | claude (Claude Code login) | api (Anthropic API key; falls back to local) | openai | auto (default: local for --mode short, else prefs.json llm.backend, else auto; auto never uses api)")
    a.add_argument("--project")
    a.add_argument("--seconds", type=float, help="length for shorts (alternative to --minutes)")
    a.add_argument("--style", dest="short_style", help="short style: duo | inkstory | mathshort | met-me | ps2-cutscene (alias maxim), or a low-poly preset (e.g. town-rule-story); see docs/research/*-presets.json. The educational slide presets, text-story and the 2D stick-figure / old for-fun presets are retired")
    a.add_argument("--depth", help="overview | standard | deep")
    a.add_argument("--pace", "--pacing", dest="pacing", help="calm | steady | lively | fast")
    a.add_argument("--density", help="low | medium | high (on-screen text)")
    a.add_argument("--speed", help="voice speed, e.g. 1.05")
    a.add_argument("--music", help="music mood: calm | focus | upbeat | tense | epic | wonder | none, or a music_tunes tune (low-poly shorts validate it and fall back); met-me / ps2-cutscene also take a library mood: cutscene | maxim | hustle-slowed")
    a.add_argument("--music-track", dest="music_track", help="met-me / ps2-cutscene: a music-library track id (studio music list), auto or none; default: prefs.json music.default for the style, else auto")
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
