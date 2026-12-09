"""Shorts Factory back end: styles, engine capabilities, batch argv building, series bibles, results, speed.

Everything here reads the engine defensively: flags come from `studio auto -h`, styles from the research preset
files (docs/research/*-presets.json, including lowpoly-presets.json when it exists), scene3d looks from
engine/runtime/catalog.json. A feature is offered only when the engine supports it.

Every value that reaches argv is checked against those lists (or a strict regex) first; premise text is one argv
element, never shell-parsed, and never starts with "-".
"""
import json, random, re, shlex, subprocess, threading, time
from pathlib import Path

import music_choice as MC

from . import core, library

SERIES = core.HOME / "series"
SERIES_RE = re.compile(r"^[a-z0-9][a-z0-9_\-]{0,47}$")
STYLE_RE = re.compile(r"^[a-z0-9][a-z0-9_\-]{0,47}$")
VOICE_RE = re.compile(r"^[a-z]{2}_[a-z]+$")
MAX_COUNT = 10
MAX_PREMISE = 300
MAX_PREMISES = 10
FB_TAGS = ["funnier", "faster cuts", "more motion", "different ending", "too long", "voice"]
FB_TAG_LESSONS = {
    "funnier": "shorts: the jokes landed soft; sharpen the premise twist and cut any line that isn't a setup or a payoff",
    "faster cuts": "shorts: cut faster; shots about 1.5 s, no shot over 3 s",
    "more motion": "shorts: too static; keep the camera and characters moving in every shot",
    "different ending": "shorts: the ending was weak; end on a twist that flips the first line",
    "too long": "shorts: ran too long; aim for the low end of the style's length",
    "voice": "shorts: the voice didn't fit; try a different Kokoro voice for this style",
}
FAMILY_ORDER = {"studio": -1, "lowpoly": 0, "entertainment": 1, "educational": 2}
FAMILY_LABEL = {"studio": "Studio originals", "lowpoly": "Low-poly", "entertainment": "Cutscene monologues", "educational": "Educational"}
DIRECTOR_STYLES = ("duo", "inkstory", "mathshort")
NAME_RE = re.compile(r"^[A-Z][a-z]{1,11}$")
TOPIC_ID_RE = re.compile(r"^[a-z0-9_]{1,40}$")
FORMAT_RE = re.compile(r"^[a-z0-9_]{1,24}$")
MUSIC_RE = re.compile(r"^[a-z0-9_]{1,24}$")
MAX_TOPICS = 10


# ----------------------------------------------------------------------------- engine capabilities
def caps():
    """What `studio auto` accepts right now (parsed from its -h). Absent flags hide the matching UI."""
    installed = "auto" in core.commands()
    fl = core.flags("auto") if installed else {"flags": [], "help": ""}
    f, hlp = set(fl["flags"]), fl.get("help", "")

    def help_for(flag):
        m = re.search(re.escape(flag) + r"\b[^\n]*(?:\n {10,}[^\n]*)*", hlp)
        return m.group(0) if m else ""
    fast = next((x for x in ("--fast", "--fast-model", "--quick") if x in f), None)
    prem = "--premise" in f
    return {"installed": installed, "count": "--count" in f, "premise": prem, "topic": "--topic" in f, "format": "--format" in f,
            "host": "--host" in f and "--sidekick" in f, "music": "--music" in f, "music_track": "--music-track" in f,
            "premise_auto": prem and bool(re.search(r"\bauto\b", help_for("--premise"))),
            "series": "--series" in f, "style": "--style" in f, "look": "--look" in f, "cast": "--cast" in f,
            "seconds": "--seconds" in f, "fast": fast, "llm": "--llm" in f, "instructions": "--instructions" in f,
            "project": "--project" in f, "voice": "--voice" in f, "speed": "--speed" in f,
            "stages": _stage_order(hlp)}


def _stage_order(hlp):
    m = re.search(r"--from \{([a-z,_\-]+)\}", hlp or "")
    return m.group(1).split(",") if m else []


# ----------------------------------------------------------------------------- styles
def _seeds(p):
    for k in ("seed_premises", "premises", "example_premises", "example_topics", "examples"):
        v = p.get(k)
        if isinstance(v, list) and v:
            return [str(x)[:MAX_PREMISE] for x in v if isinstance(x, (str, int, float))][:12]
    return []


def looks():
    """scene3d `look` values from the catalog (e.g. ps2|ps1|toy|toon) — empty until the runtime offers them."""
    cat = core.read_json(core.RUNTIME / "catalog.json", {}) or {}
    for t in cat.get("types") or cat.get("visual_types") or []:
        if isinstance(t, dict) and t.get("type") == "scene3d":
            fld = (t.get("fields") or {}).get("look")
            if not isinstance(fld, dict):
                return []
            vals = fld.get("values") or fld.get("enum") or fld.get("choices")
            if not vals:
                desc = str(fld.get("desc", ""))
                for _ in range(3):  # drop "(explanations)" and "{object form}" so only the plain values remain
                    desc = re.sub(r"\([^()]*\)|\{[^{}]*\}", "", desc)
                m = re.search(r"[a-z0-9][a-z0-9_\-]*(?:\s*\|\s*[a-z0-9][a-z0-9_\-]*)+", desc)
                vals = [x.strip() for x in m.group(0).split("|")] if m else []
            return [v for v in vals if isinstance(v, str) and STYLE_RE.match(v)][:12]
    return []


_ids = {"key": None, "ids": None, "director": [], "topics": None}
_ids_lock = threading.Lock()
ENGINE_INFO_CODE = """import json,sys; sys.path.insert(0, sys.argv[1]); from director import presets as p
out = {"ids": sorted(p.short_ids())}
try: out["director"] = p.director_styles(with_samples=True)
except Exception as e: out["director"] = []; out["director_error"] = str(e)[:200]
try:
    from director.pipeline import math_api
    M = math_api(); out["topics"] = M.topics() if M else None
except Exception: out["topics"] = None
print(json.dumps(out))"""


def _engine_info():
    """Ask the director (in the engine venv) which styles it accepts, the metadata of its own styles (duo / inkstory /
    mathshort, with a real sample spec each) and the mathshort catalogue. Cached by the source files' mtimes."""
    d = core.ENGINE / "director"
    files = [d / "presets.py", d / "duo.py", d / "inkstory.py", d / "mathshort.py", d / "pipeline.py"] + sorted(core.RESEARCH.glob("*-presets.json"))
    key = tuple((str(f), f.stat().st_mtime) for f in files if f.exists())
    with _ids_lock:
        if _ids["key"] == key:
            return _ids
        ids, director, topics = None, [], None
        try:
            r = subprocess.run([core.python_exe(), "-c", ENGINE_INFO_CODE, str(core.ENGINE)], capture_output=True, text=True, timeout=60,
                               env=core.child_env(), cwd=str(core.HOME), stdin=subprocess.DEVNULL)
            v = json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 and r.stdout.strip() else {}
            ids = set(x for x in v.get("ids") or [] if isinstance(x, str)) if isinstance(v.get("ids"), list) else None
            director = [x for x in v.get("director") or [] if isinstance(x, dict) and x.get("id") in DIRECTOR_STYLES]
            topics = [t for t in v.get("topics") or [] if isinstance(t, dict) and TOPIC_ID_RE.match(str(t.get("id") or ""))] if isinstance(v.get("topics"), list) else None
        except Exception:
            ids = None
        _ids.update(key=key, ids=ids, director=director, topics=topics)
        return _ids


def math_topics(series=None):
    """The mathshort catalogue with `used` flags (history, or the series' episodes when a series is given) and the
    next unused ids in the order the director walks them (areas alternating)."""
    cat = _engine_info()["topics"]
    if cat is None:
        return {"available": False, "topics": [], "next": []}
    hist = core.read_json(core.HOME / "history" / "mathshort.json", []) or []
    used_h = {}
    for x in hist if isinstance(hist, list) else []:
        if isinstance(x, dict) and isinstance(x.get("math_id"), str):
            used_h[x["math_id"]] = used_h.get(x["math_id"], 0) + 1
    used = set(used_h)
    if series:
        try:
            b = core.read_json(_series_file(series), {}) or {}
            used = {e.get("math_id") for e in b.get("episodes") or [] if isinstance(e, dict) and e.get("math_id")}
        except core.PathError:
            used = set()
    by, order = {}, []
    for t in cat:
        by.setdefault(t.get("area"), []).append(t["id"])
    while any(by.values()):
        for a in list(by):
            if by[a]:
                order.append(by[a].pop(0))
    out = [{"id": t["id"], "title": str(t.get("title") or t["id"])[:80], "area": str(t.get("area") or "")[:40], "type": str(t.get("type") or "")[:20],
            "summary": str(t.get("summary") or "")[:160], "used": t["id"] in used, "times": used_h.get(t["id"], 0)} for t in cat]
    return {"available": True, "topics": out, "next": [i for i in order if i not in used]}


def _director_style(m, accepted):
    sid = m["id"]
    out = {"id": sid, "family": "studio", "family_label": FAMILY_LABEL["studio"], "name": str(m.get("name") or sid)[:80],
           "pitch": str(m.get("pitch") or "")[:400], "length_s": m.get("length_s") if isinstance(m.get("length_s"), list) else None,
           "look": str(m.get("look") or "")[:160], "look_id": None, "seeds": [str(x)[:MAX_PREMISE] for x in m.get("seeds") or [] if isinstance(x, str)][:12],
           "voice": m.get("voice") if VOICE_RE.match(str(m.get("voice") or "")) else None, "speed": None, "cast_voices": [],
           "default_seconds": m.get("default_seconds") if isinstance(m.get("default_seconds"), (int, float)) else None,
           "sample_set": None, "hud": "", "cast_count": None, "theme": m.get("theme") if isinstance(m.get("theme"), str) else None,
           "scene3d": bool(m.get("scene3d")), "premise_needed": False, "director_style": True,
           "accepted": bool(m.get("available", True)) and (accepted is None or sid in accepted), "why": str(m.get("why") or "")[:200],
           "options": [x for x in m.get("options") or [] if isinstance(x, str)], "needs_sources": bool(m.get("needs_sources")),
           "formats": [{"id": f["id"], "title": str(f.get("title") or f["id"])[:40]} for f in m.get("formats") or [] if isinstance(f, dict) and FORMAT_RE.match(str(f.get("id") or ""))],
           "hosts": [x for x in m.get("hosts") or [] if isinstance(x, str) and NAME_RE.match(x)],
           "sidekicks": [x for x in m.get("sidekicks") or [] if isinstance(x, str) and NAME_RE.match(x)]}
    if isinstance(m.get("sample"), dict):
        out["sample"] = m["sample"]
    return out


def styles():
    out = []
    info = _engine_info()
    accepted = info["ids"]
    for m in info["director"]:
        out.append(_director_style(m, accepted))
    lk = set(looks())
    retired = core.retired_styles()
    for fam, fn in (("lowpoly", "lowpoly-presets.json"), ("entertainment", "shorts-entertainment-presets.json"),
                    ("educational", "shorts-presets.json")):
        d = core.read_json(core.RESEARCH / fn, {}) or {}
        for p in d.get("presets") or []:
            if not isinstance(p, dict) or not STYLE_RE.match(str(p.get("id") or "")):
                continue
            if any(x["id"] == p["id"] for x in out) or p.get("retired") or p["id"] in retired:
                continue
            v = p.get("voice") if isinstance(p.get("voice"), dict) else {}
            vv = p.get("voices") if isinstance(p.get("voices"), dict) else {}
            nar = vv.get("narrator") if isinstance(vv.get("narrator"), dict) else {}
            if not v and nar:
                v = {"kokoro_voice": nar.get("voice"), "speed": nar.get("speed")}
            vs = p.get("visual_style") if isinstance(p.get("visual_style"), dict) else {}
            look_txt = str(p.get("look") or vs.get("look") or vs.get("theme") or "")
            look_id = next((x for x in (p.get("look"), vs.get("look_id"), vs.get("look")) if isinstance(x, str) and x in lk), None)
            ln = p.get("length_s") if isinstance(p.get("length_s"), list) and len(p.get("length_s")) == 2 else None
            cast = p.get("cast") if isinstance(p.get("cast"), dict) else {}
            alt = [a.split()[0] for a in (v.get("alternates") or []) if isinstance(a, str) and a.split() and VOICE_RE.match(a.split()[0])]
            cv = [x for x in (cast.get("voices") or []) if isinstance(x, str)]
            if not cv and isinstance(cast.get("hero"), dict):  # lowpoly schema: cast.hero.voice + cast.others[].voice
                cv = [cast["hero"].get("voice")] + [o.get("voice") for o in cast.get("others") or [] if isinstance(o, dict)][:2]
            cv = [x for x in cv if isinstance(x, str) and VOICE_RE.match(x)][:3]
            fb = p.get("set_fallbacks") if isinstance(p.get("set_fallbacks"), dict) else {}
            sets = [x for x in (p.get("sets") or []) if isinstance(x, str)]
            sample_set = fb.get(sets[0]) if sets and isinstance(fb.get(sets[0]), dict) else None
            ds = p.get("default_seconds") if isinstance(p.get("default_seconds"), (int, float)) else None
            engine3d = vs.get("engine") == "scene3d" or "scene3d" in (p.get("needs") or []) or fam == "lowpoly"
            out.append({"id": p["id"], "family": fam, "family_label": FAMILY_LABEL[fam],
                        "name": str(p.get("name") or p["id"])[:80], "pitch": str(p.get("pitch") or p.get("description") or "")[:400],
                        "length_s": ln, "look": look_txt[:160], "look_id": look_id, "seeds": _seeds(p),
                        "voice": v.get("kokoro_voice") if VOICE_RE.match(str(v.get("kokoro_voice") or "")) else None,
                        "speed": v.get("speed") if isinstance(v.get("speed"), (int, float)) else None,
                        "cast_voices": cv or alt[:2], "default_seconds": ds, "sample_set": sample_set,
                        "hud": str(p.get("hud_beats") or "")[:300],
                        "cast_count": cast.get("count") if isinstance(cast.get("count"), list) else None,
                        "theme": vs.get("theme") if isinstance(vs.get("theme"), str) else None,
                        "scene3d": bool(engine3d), "premise_needed": fam != "educational",
                        "accepted": accepted is None or p["id"] in accepted})
    out.sort(key=lambda x: FAMILY_ORDER[x["family"]])
    return out


def style_by_id(sid):
    return next((s for s in styles() if s["id"] == sid), None)


# ----------------------------------------------------------------------------- series bibles
def _series_file(name):
    if not isinstance(name, str) or not SERIES_RE.match(name):
        raise core.PathError("bad series name")
    if not SERIES.is_dir():
        raise core.PathError("no such series")
    f = core.inside(SERIES, name + ".json")  # resolve() follows symlinks: an escaping link fails containment
    if f.parent != SERIES.resolve() or not f.is_file():
        raise core.PathError("no such series")
    return f


def _strs(v, n=12, m=200):
    if isinstance(v, str):
        return [v[:m]]
    if isinstance(v, list):
        out = []
        for x in v[:n]:
            if isinstance(x, str):
                out.append(x[:m])
            elif isinstance(x, dict):
                nm = x.get("name") or x.get("id") or ""
                desc = x.get("desc") or x.get("description") or x.get("role") or x.get("look") or ""
                out.append((f"{nm} — {desc}" if nm and desc else str(nm or desc))[:m])
        return [x for x in out if x]
    if isinstance(v, dict):
        return [f"{k}: {v[k]}"[:m] for k in list(v)[:n] if isinstance(v[k], (str, int, float))]
    return []


def series_summary(f, projects=None):
    b = core.read_json(f, {}) or {}
    if not isinstance(b, dict):
        b = {}
    name = f.stem
    eps = episodes(name, b, projects)
    st = b.get("style") if isinstance(b.get("style"), str) and STYLE_RE.match(b.get("style")) else None
    if not st and eps:
        st = eps[0].get("style")
    return {"name": name, "title": str(b.get("title") or b.get("name") or name)[:120],
            "logline": str(b.get("logline") or b.get("premise") or b.get("description") or "")[:400],
            "style": st, "look": str(b.get("look") or "")[:60] if isinstance(b.get("look"), str) else "",
            "cast": _strs(b.get("cast") or b.get("characters")), "set": _strs(b.get("set") or b.get("world") or b.get("sets"), 6),
            "gags": _strs(b.get("running_gags") or b.get("gags") or b.get("callbacks"), 10),
            "rules": _strs(b.get("rules") or b.get("town_rules"), 8),
            "episodes": eps, "mtime": f.stat().st_mtime}


def _project_series(pd, spec):
    d = (spec or {}).get("director") if isinstance((spec or {}).get("director"), dict) else {}
    s = d.get("series") or (spec or {}).get("series") or library.get_meta(pd.name).get("series")
    if isinstance(s, dict):
        s = s.get("name")
    return s if isinstance(s, str) else None


def episodes(name, bible=None, projects=None):
    projects = projects if projects is not None else short_projects()
    eps = [p for p in projects if p.get("series") == name]
    listed = [str(e.get("project") if isinstance(e, dict) else e) for e in ((bible or {}).get("episodes") or []) if isinstance(e, (str, dict))]
    have = {p["slug"] for p in eps}
    for slug in listed:
        if slug not in have:
            try:
                pd = core.project_path(slug)
            except core.PathError:
                continue
            eps.append(project_card(pd))
    eps.sort(key=lambda x: x.get("mtime") or 0)
    return eps


def list_series():
    projects = short_projects()
    out = []
    if SERIES.is_dir():
        for f in sorted(SERIES.glob("*.json")):
            if not SERIES_RE.match(f.stem):
                continue
            try:
                _series_file(f.stem)
                out.append(series_summary(f, projects))
            except core.PathError:
                continue
    return out


# ----------------------------------------------------------------------------- results (short projects)
CAPTION_FILES = ["out/caption.txt", "out/post.txt", "out/social.txt", "director/caption.json", "director/post.json",
                 "director/social.json", "caption.json", "post.json"]


def caption(pd, spec):
    """Caption text + hashtags only if the director wrote them (never invented here)."""
    text, tags = "", []

    def take(d):
        nonlocal text, tags
        if isinstance(d, dict) and isinstance(d.get("data"), dict):
            d = d["data"]
        if isinstance(d, str):
            text = text or d
        elif isinstance(d, dict):
            for k in ("caption", "text", "post", "description"):
                if isinstance(d.get(k), str) and not text:
                    text = d[k]
            ht = d.get("hashtags") or d.get("tags")
            if isinstance(ht, str):
                ht = ht.split()
            if isinstance(ht, list) and not tags:
                tags = [str(x) for x in ht if isinstance(x, (str, int))]
    for rel in CAPTION_FILES:
        f = pd / rel
        if f.is_file() and not f.is_symlink() and f.stat().st_size < 64000:
            take(f.read_text(errors="replace") if f.suffix == ".txt" else core.read_json(f))
    for k in ("social", "post", "caption"):
        if isinstance((spec or {}).get(k), (dict, str)) and not (k == "caption" and isinstance(spec.get(k), bool)):
            take(spec[k])
    d = (spec or {}).get("director")
    if isinstance(d, dict):
        take({k: d[k] for k in ("caption", "hashtags") if k in d})
    tags = [("#" + re.sub(r"^#+", "", t.strip()))[:40] for t in tags if t.strip()][:30]
    text = text.strip()[:2200]
    return {"text": text, "hashtags": tags} if (text or tags) else None


def _rating(pd):
    fb = sorted((pd / "feedback").glob("*.json")) if (pd / "feedback").is_dir() else []
    for f in reversed(fb):
        r = (core.read_json(f, {}) or {}).get("rating")
        if isinstance(r, int):
            return r
    return None


def project_card(pd, running=()):
    spec = core.read_json(pd / "video.json", {}) or {}
    s = library.summary(pd, running)
    d = spec.get("director") if isinstance(spec.get("director"), dict) else {}
    meta = library.get_meta(pd.name)
    prem = (core.read_json(pd / "director" / "premise.json", {}) or {}).get("data") or {}
    style = d.get("short_preset") or d.get("style") or meta.get("style")
    s.update({"style": style if isinstance(style, str) else None, "series": _project_series(pd, spec),
              "premise": (prem.get("premise") if isinstance(prem, dict) else None) or d.get("prompt") or meta.get("premise"),
              "rating": _rating(pd), "caption": caption(pd, spec), "look": d.get("look") or meta.get("look")})
    return s


def short_projects(limit=200, running=()):
    out = []
    try:
        dirs = [p for p in core.PROJECTS.iterdir() if p.is_dir() and not p.name.startswith(".") and not p.is_symlink()]
    except OSError:
        return []
    dirs.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    for pd in dirs:
        if len(out) >= limit:
            break
        spec = core.read_json(pd / "video.json", None)
        meta = library.get_meta(pd.name)
        if not isinstance(spec, dict):
            if meta.get("mode") == "short" and meta.get("batch") and pd.name in running:  # empty folders aren't listed
                out.append({"slug": pd.name, "title": meta.get("premise") or pd.name, "status": "rendering" if pd.name in running else "empty",
                            "mtime": pd.stat().st_mtime, "format": "vertical", "style": meta.get("style"), "series": meta.get("series")})
            continue
        if library.mode_of(pd, spec, meta) != "short":
            continue
        try:
            out.append(project_card(pd, running))
        except Exception:
            continue
    return out


# ----------------------------------------------------------------------------- speed
_lp = {"t": 0, "v": None}


def power_state():
    if time.time() - _lp["t"] < 30:
        return _lp["v"]
    v = {"low_power": None, "on_battery": None}
    try:
        out = subprocess.run(["pmset", "-g"], capture_output=True, text=True, timeout=5).stdout
        m = re.search(r"^\s*lowpowermode\s+(\d)", out, re.M) or re.search(r"^\s*powermode\s+(\d)", out, re.M)
        if m:
            v["low_power"] = m.group(1) == "1"
        b = subprocess.run(["pmset", "-g", "batt"], capture_output=True, text=True, timeout=5).stdout
        v["on_battery"] = "Battery Power" in b if b else None
    except Exception:
        pass
    _lp.update(t=time.time(), v=v)
    return v


def speed(limit=10):
    rows = []
    for p in short_projects(limit=60):
        pd = core.PROJECTS / p["slug"]
        t = core.read_json(pd / "director" / "timings.json", None)
        if not isinstance(t, dict) or not isinstance(t.get("timings"), dict):
            continue
        tm = {k: float(v) for k, v in t["timings"].items() if isinstance(v, (int, float))}
        rows.append({"slug": p["slug"], "title": p.get("title"), "style": p.get("style"), "timings": tm,
                     "backend": str(t.get("backend") or "")[:160], "llm_seconds": (t.get("llm") or {}).get("seconds"),
                     "llm_calls": (t.get("llm") or {}).get("calls"), "mtime": (pd / "director" / "timings.json").stat().st_mtime})
        if len(rows) >= limit:
            break
    rows.sort(key=lambda r: r["mtime"], reverse=True)
    return {"recent": rows, "medians": medians(rows), "power": power_state()}


def medians(rows):
    """Median seconds per stage over recent shorts that actually ran the stage (cached stages are ~0)."""
    acc = {}
    for r in rows:
        for k, v in r["timings"].items():
            acc.setdefault(k, []).append(v)
    out = {}
    for k, vs in acc.items():
        vs = sorted(vs)
        out[k] = vs[len(vs) // 2]
    return out


# ----------------------------------------------------------------------------- batch building
class Bad(Exception):
    pass


def _clean_line(s, n):
    s = re.sub(r"\s+", " ", str(s or "").replace("\x00", "")).strip()
    return s[:n]


def _argsafe(s):
    return s if not s.startswith("-") else " " + s


def plan(d, voices_known=None, directors=None, dry=False):
    """Validate the factory form and return the exact argv lists (one per job item) plus display strings."""
    c = caps()
    if not c["installed"]:
        raise Bad("studio auto is not installed yet")
    sid = str(d.get("style") or "")
    st = style_by_id(sid) if STYLE_RE.match(sid) else None
    if not st and core.retired_style_message(sid):
        raise Bad(core.retired_style_message(sid))
    if not st:
        raise Bad("pick a style")
    if not st["accepted"]:
        if st.get("director_style"):
            raise Bad(f"{st['name']} isn't available in the engine yet" + (f" ({st['why']})" if st.get("why") else ""))
        raise Bad("the engine doesn't know the low-poly presets yet (waiting on the director update)")
    if d.get("music_track") not in (None, "") and not MC.style_key(st["id"]):
        raise Bad("music tracks are for the met-me and PS2 cutscene styles")
    if st.get("director_style"):
        return plan_director(d, st, c, voices_known, directors)
    try:
        count = int(d.get("count") or 1)
    except (TypeError, ValueError):
        raise Bad("bad count")
    if not 1 <= count <= MAX_COUNT:
        raise Bad(f"count must be 1–{MAX_COUNT}")
    raw = d.get("premises")
    if isinstance(raw, str):
        raw = raw.split("\n")
    if not isinstance(raw, list):
        raw = []
    premises = [_clean_line(p, MAX_PREMISE + 1) for p in raw[:MAX_PREMISES + 1] if isinstance(p, str)]
    premises = [p for p in premises if p]
    if len(premises) > MAX_PREMISES or any(len(p) > MAX_PREMISE for p in premises):
        raise Bad(f"up to {MAX_PREMISES} premises of {MAX_PREMISE} characters each")
    surprise = bool(d.get("surprise"))
    seconds = d.get("seconds")
    try:
        seconds = int(seconds) if seconds not in (None, "") else None
    except (TypeError, ValueError):
        raise Bad("bad length")
    if seconds is not None and not 10 <= seconds <= 180:
        raise Bad("length must be 10–180 s")
    look = d.get("look") or None
    if look is not None:
        if look not in looks():
            raise Bad("unknown look")
    if d.get("ai_look"):  # the optional AI-look stage (engine/neural): `--look maxim-ai`, met-me and the PS2 cutscene only
        if st["id"] not in AI_LOOK_STYLES:
            raise Bad("the AI look is for the met-me and PS2 cutscene styles")
        why = ai_look_reason()
        if why:
            raise Bad(why)
        if not c["look"]:
            raise Bad("this engine version can't apply the AI look")
        look = "maxim-ai"
    series = d.get("series") or None
    if series is not None:
        if not c["series"]:
            raise Bad("this engine has no --series yet")
        if not isinstance(series, str) or not SERIES_RE.match(series):
            raise Bad("series names are lowercase letters, digits, - and _ (max 48), not starting with -")
    voice = d.get("voice") or None
    cast = [v for v in (d.get("cast") or []) if v][:3]
    known = set(voices_known or [])
    for v in [voice, *cast]:
        if v is None:
            continue
        if not isinstance(v, str) or not VOICE_RE.match(v) or (known and v not in known):
            raise Bad("unknown Kokoro voice")
    llm = d.get("director") or "local"
    if llm not in ("local", "claude", "api"):
        raise Bad("bad director")
    if llm == "claude" and directors is not None and not directors.get("claude", {}).get("ok"):
        raise Bad("Claude isn't available on this Mac")
    if llm == "api" and directors is not None and not directors.get("api", {}).get("ok"):
        raise Bad("Claude (API key) isn't available: " + str(directors.get("api", {}).get("note") or "no API key"))
    fast = bool(d.get("fast")) and bool(c["fast"])

    common = ["--mode", "short"]
    if c["style"]:
        common += ["--style", st["id"]]
    if seconds and c["seconds"]:
        common += ["--seconds", str(seconds)]
    if voice and c["voice"]:
        common += ["--voice", voice]
    if c["llm"]:
        common += ["--llm", llm]
    if look and c["look"]:
        common += ["--look", look]
    if series:
        common += ["--series", series]
    if fast:
        common += [c["fast"]]
    # music (met-me / ps2-cutscene): the form's choice > the style's default in prefs.json > the engine's auto pick
    mt = d.get("music_track")
    if MC.style_key(st["id"]) and c.get("music_track"):
        if mt not in (None, ""):
            try:
                mt = MC.check_track(mt if isinstance(mt, str) else "")
            except MC.Bad as e:
                raise Bad(str(e))
        else:
            mt = MC.pref_default(st["id"], core.load_prefs())
            try:
                mt = MC.check_track(mt) if mt else None
            except MC.Bad:
                mt = None  # a stale saved default: the engine's auto pick
        if mt:
            common += ["--music-track", mt]
    elif mt not in (None, ""):
        raise Bad("music tracks are for the met-me and PS2 cutscene styles")
    extra = []
    if look and not c["look"]:
        extra.append(f"Every scene3d scene uses look \"{look}\".")
    if len(cast) >= 2:
        if c["cast"]:
            common += ["--cast", ",".join(cast)]
        else:
            extra.append("Cast voices (one per character, in order): " + ", ".join(cast) + ".")
    if extra and c["instructions"]:
        common += ["--instructions", _argsafe(" ".join(extra))]

    items, notes = [], []
    engine_batch = c["count"] and count > 1 and len(premises) <= 1 and (surprise and c["premise_auto"] or len(premises) == 1)
    if engine_batch:
        # one engine run makes N shorts: it diversifies premises itself (and reads the series bible)
        prem = premises[0] if premises and not surprise else "auto"
        argv = ["auto", _argsafe(prem if prem != "auto" else f"{st['name']} short"), *common, "--count", str(count)]
        if c["premise"]:
            argv += ["--premise", _argsafe(prem)]
        items = [{"i": i, "premise": None if prem == "auto" else prem} for i in range(count)]
        template = [a for k, a in enumerate(argv) if a != "--count" and (k == 0 or argv[k - 1] != "--count")]
        return {"mode": "engine", "argvs": [argv], "template": template, "items": items, "count": count, "style": st, "series": series,
                "look": look, "notes": notes, "display": [_display(argv)]}
    # app-level batch: one `studio auto` per short, run back to back as one job
    pool = list(premises)
    if surprise and not c["premise_auto"]:
        seeds = [s for s in st["seeds"] if s not in pool]
        random.shuffle(seeds)
        if not seeds and not pool:
            raise Bad("this style has no seed premises — write one")
        notes.append("“Surprise me” picks from the style's seed premises until the engine's --premise auto lands.")
        while len(pool) < count and seeds:
            pool.append(seeds.pop())
    if not pool and not (surprise and c["premise_auto"]):
        if st["premise_needed"]:
            raise Bad("write a premise, pick a seed, or turn on Surprise me")
        pool = [f"{st['name']}"]
    used = set()
    for i in range(count):
        if surprise and c["premise_auto"] and i >= len(premises):
            prem = "auto"
        else:
            prem = pool[i % len(pool)]
        if prem != "auto" and prem in used and len(pool) < count:
            if not any("same premise" in n for n in notes):
                notes.append("Some shorts share a premise; the director writes different variants of it.")
        used.add(prem)
        slug = _unique_project(st["id"], prem if prem != "auto" else "surprise", reserve=not dry)
        argv = ["auto", _argsafe(prem if prem != "auto" else f"{st['name']} short"), *common]
        if c["premise"]:
            argv += ["--premise", _argsafe(prem)]
        if c["project"]:
            argv += ["--project", slug]
        items.append({"i": i, "premise": None if prem == "auto" else prem, "project": slug, "argv": argv})
    return {"mode": "app", "argvs": [it["argv"] for it in items], "items": items, "count": count, "style": st,
            "series": series, "look": look, "notes": notes, "display": [_display(a) for a in (it["argv"] for it in items)]}


def plan_director(d, st, c, voices_known=None, directors=None):
    """duo / inkstory / mathshort: always one engine run (`--count N`), so the director's variety guard sees the whole batch.
    Every value is checked against an allowlist or a strict regex; topics are single argv elements that never start with -."""
    if not c.get("topic"):
        raise Bad("this engine has no --topic yet (waiting on the director update)")
    sid = st["id"]
    try:
        count = int(d.get("count") or 1)
    except (TypeError, ValueError):
        raise Bad("bad count")
    if not 1 <= count <= MAX_COUNT:
        raise Bad(f"count must be 1–{MAX_COUNT}")
    surprise = bool(d.get("surprise"))
    topics = []
    if sid == "mathshort":
        ids = d.get("math_topics") or []
        if not isinstance(ids, list) or len(ids) > MAX_COUNT:
            raise Bad(f"pick up to {MAX_COUNT} topics")
        known = {t["id"] for t in math_topics()["topics"]}
        for t in ids:
            if not isinstance(t, str) or not TOPIC_ID_RE.match(t) or (known and t not in known):
                raise Bad("unknown math topic")
        topics = list(dict.fromkeys(ids))
    raw = d.get("premises")
    if isinstance(raw, str):
        raw = raw.split("\n")
    if not isinstance(raw, list):
        raw = []
    free = [_clean_line(p, MAX_PREMISE + 1) for p in raw[:MAX_TOPICS + 1] if isinstance(p, str)]
    free = [p for p in free if p]
    if len(free) > MAX_TOPICS or any(len(p) > MAX_PREMISE for p in free):
        raise Bad(f"up to {MAX_TOPICS} topics of {MAX_PREMISE} characters each")
    topics += free
    if len(topics) > MAX_COUNT:
        raise Bad(f"up to {MAX_COUNT} topics per batch")
    if surprise or not topics:
        topics = ["auto"] if not topics else topics
    if topics != ["auto"] and (len(topics) > 1 or sid == "mathshort" and len(topics) == 1 and count == 1):
        count = len(topics)  # one short per topic
    seconds = d.get("seconds")
    try:
        seconds = int(seconds) if seconds not in (None, "") else None
    except (TypeError, ValueError):
        raise Bad("bad length")
    if seconds is not None and not 15 <= seconds <= 180:
        raise Bad("length must be 15–180 s")
    series = d.get("series") or None
    if series is not None and (not isinstance(series, str) or not SERIES_RE.match(series)):
        raise Bad("series names are lowercase letters, digits, - and _ (max 48), not starting with -")
    fmt = d.get("format") or None
    host = d.get("host") or None
    side = d.get("sidekick") or None
    if sid != "duo" and (fmt or host or side):
        raise Bad("format, host and sidekick are duo options")
    if fmt is not None and (not isinstance(fmt, str) or fmt not in {f["id"] for f in st.get("formats") or []}):
        raise Bad("unknown format")
    for nm in (host, side):
        if nm is not None and (not isinstance(nm, str) or not NAME_RE.match(nm)):
            raise Bad("names are one capitalised word of letters (e.g. Maya), 2–12 characters")
    if host and side and host == side:
        raise Bad("the host and the sidekick need different names")
    voice = d.get("voice") or None
    if voice is not None and sid != "duo":
        known = set(voices_known or [])
        if not isinstance(voice, str) or not VOICE_RE.match(voice) or (known and voice not in known):
            raise Bad("unknown Kokoro voice")
    music = d.get("music") or None
    if music is not None and (not isinstance(music, str) or not MUSIC_RE.match(music)):
        raise Bad("bad music mood")
    llm = d.get("director") or "local"
    if llm not in ("local", "claude", "api"):
        raise Bad("bad director")
    if llm == "claude" and directors is not None and not directors.get("claude", {}).get("ok"):
        raise Bad("Claude isn't available on this Mac")
    if llm == "api" and directors is not None and not directors.get("api", {}).get("ok"):
        raise Bad("Claude (API key) isn't available: " + str(directors.get("api", {}).get("note") or "no API key"))
    label = topics[0] if topics != ["auto"] else f"{st['name']} short"
    argv = ["auto", _argsafe(label), "--mode", "short", "--style", sid, "--count", str(count)]
    for t in topics:
        argv += ["--topic", _argsafe(t)]
    if seconds and c["seconds"]:
        argv += ["--seconds", str(seconds)]
    if fmt and c.get("format"):
        argv += ["--format", fmt]
    if host and c.get("host"):
        argv += ["--host", host]
    if side and c.get("host"):
        argv += ["--sidekick", side]
    if voice and c["voice"] and sid != "duo":
        argv += ["--voice", voice]
    if music and c.get("music"):
        argv += ["--music", music]
    if series and c["series"]:
        argv += ["--series", series]
    if c["llm"] and sid != "mathshort":
        argv += ["--llm", llm]
    if bool(d.get("fast")) and c["fast"] and sid != "mathshort":
        argv += [c["fast"]]
    notes = []
    if sid == "inkstory":
        notes.append("Sources are looked up first (Wikipedia + web); a topic with no sources is refused, never invented.")
    if sid == "mathshort" and topics == ["auto"]:
        notes.append("Walks the catalogue in order, skipping topics already made" + (" in this series." if series else "."))
    if sid == "duo" and not fmt:
        notes.append("Formats rotate across the batch (least used first).")
    items = [{"i": i, "premise": None if topics == ["auto"] else topics[min(i, len(topics) - 1)]} for i in range(count)]
    # a retry of one item can only be "one more like this" when the topics were picked by the director
    template = [a for k, a in enumerate(argv) if a != "--count" and (k == 0 or argv[k - 1] != "--count")] if topics == ["auto"] else None
    return {"mode": "engine", "argvs": [argv], "template": template, "items": items, "count": count, "style": st, "series": series,
            "look": None, "notes": notes, "display": [_display(argv)]}


_reserved = set()
_rlock = threading.Lock()


def _unique_project(style, premise, reserve=True):
    base = f"{time.strftime('%Y-%m-%d')}-{style[:20]}-{core.slugify(premise, 30)}".rstrip("-")
    with _rlock:
        name, k = base, 2
        while (core.PROJECTS / name).exists() or name in _reserved:
            name, k = f"{base}-{k}", k + 1
        if reserve:
            _reserved.add(name)
    if not core.SLUG_RE.match(name) or name.startswith("-"):
        raise Bad("bad project name")
    return name


AI_LOOK_STYLES = ("met-me", "ps2-cutscene")


def ai_look_reason():
    """'' when the AI-look stage is installed, else a plain reason (System → Add-ons installs it)."""
    from . import actions
    st = actions.ailook_status()
    return "" if st["installed"] else "The AI look isn't installed yet — install it from System → Add-ons."


def _display(argv):
    return "studio " + " ".join(shlex.quote(a) for a in argv)
