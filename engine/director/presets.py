"""Structural backbones from RESEARCH: docs/research/longform-presets.json and shorts-presets.json.

Long-form: pick the variant for (mode, minutes) and turn its segments/cadence/rules/don'ts into prompt text.
Shorts: offer the presets not used by the last three shorts (anti-template rule) and expand the chosen one
into timed beats.
"""
import json
import os
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent.parent
RES = REPO / "docs" / "research"
HOME = Path(os.environ.get("STUDIO_HOME", Path.home() / "VideoStudio")).expanduser()


def _load(name):
    try:
        return json.loads((RES / name).read_text())
    except Exception:
        return None


def longform(mode, minutes):
    d = _load("longform-presets.json")
    if not d:
        return None
    family = {"lecture": "lecture_review", "paper": "paper_explainer"}.get(mode)
    pid = None
    for lo, hi, vid in (d.get("variant_by_minutes", {}).get(family) or []):
        if lo <= minutes < hi:
            pid = vid
    pid = pid or (d.get("aliases") or {}).get(mode)
    return next((p for p in d.get("presets", []) if p.get("id") == pid), None)


def longform_text(p, minutes):
    if not p:
        return ""
    segs = "\n".join(f"- {s['segment']} (~{round(s.get('share', 0) * minutes, 1)} min): {s.get('purpose', '')}" for s in p.get("structure", []))
    cad = p.get("cadence") or {}
    lines = [f"STRUCTURE BACKBONE ({p.get('name')}, scaled to {minutes:g} min):", segs]
    if cad:
        lines.append("Cadence: " + ", ".join(f"{k.replace('_', ' ')} {v}" for k, v in cad.items()))
    if p.get("rules"):
        lines.append("Rules:\n" + "\n".join(f"- {r}" for r in p["rules"]))
    if p.get("dont"):
        lines.append("Don't:\n" + "\n".join(f"- {r}" for r in p["dont"]))
    if p.get("visual_mix"):
        top = sorted(p["visual_mix"].items(), key=lambda x: -x[1])[:8]
        lines.append("Visual mix to aim for: " + ", ".join(f"{k} {int(v * 100)}%" for k, v in top))
    return "\n".join(lines)


RETIRED_ENGINES = ("rig2d",)   # the 2D stick-figure skit type is retired: no director offers or selects it


def retired(p):
    """A preset that can only be drawn by a retired engine (rig2d / stick figures) is never offered."""
    eng = str(((p or {}).get("visual_style") or {}).get("engine") or "").lower()
    if eng and any(r in eng for r in RETIRED_ENGINES) and "scene3d" not in eng:
        return True
    return "stick-figure" in str((p or {}).get("name") or "").lower() or "stick figure" in str((p or {}).get("name") or "").lower()


def _strip_retired(p):
    vs = p.get("visual_style")
    if isinstance(vs, dict) and "rig2d" in str(vs.get("engine") or ""):
        p = dict(p, visual_style=dict(vs, engine="scene3d"))
    if isinstance(p.get("needs"), list):
        p = dict(p, needs=[("scene3d" if "scene3d" in n else None) if "rig2d" in n else n for n in p["needs"]])
        p["needs"] = list(dict.fromkeys(n for n in p["needs"] if n))
    return p


def shorts():
    """Educational + entertainment short presets in one list (entertainment ones carry family="entertainment")."""
    d = _load("shorts-presets.json") or {"presets": [], "global_rules": {}}
    e = _load("shorts-entertainment-presets.json") or {}
    d = dict(d, presets=[_strip_retired(dict(p, family=p.get("family") or "educational")) for p in d.get("presets", []) if not retired(p)] +
             [_strip_retired(dict(p, family="entertainment")) for p in e.get("presets", []) if not retired(p)])
    d["entertainment_rules"] = e.get("global_rules") or {}
    return d


def lowpoly():
    """docs/research/lowpoly-presets.json: the fast low-poly short presets (director/lowpoly.py)."""
    return _load("lowpoly-presets.json") or {"presets": [], "global_rules": {}}


def lowpoly_ids():
    d = lowpoly()
    return [p["id"] for p in d.get("presets", [])] + list((d.get("aliases") or {}).keys())


def get_lowpoly(pid):
    d = lowpoly()
    pid = (d.get("aliases") or {}).get(pid, pid)
    p = next((p for p in d.get("presets", []) if p["id"] == pid), None)
    return json.loads(json.dumps(p)) if p else None


def lowpoly_rules():
    return lowpoly().get("global_rules") or {}


def get_short(pid):
    return next((p for p in (shorts() or {}).get("presets", []) if p["id"] == pid), None)


def short_ids():
    return [p["id"] for p in (shorts() or {}).get("presets", [])] + lowpoly_ids() + director_style_ids()


def recent_short_choices(n=3):
    """Preset ids / hook patterns / themes of the last n short specs (newest first)."""
    out = []
    projs = HOME / "projects"
    if not projs.exists():
        return out
    specs = sorted(projs.glob("*/video.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    for f in specs[:60]:
        try:
            s = json.loads(f.read_text())
        except Exception:
            continue
        d = s.get("director") or {}
        if (s.get("mode") or d.get("mode")) == "short":
            out.append({"preset": d.get("short_preset"), "hook": d.get("hook_pattern"), "theme": s.get("theme") if isinstance(s.get("theme"), str) else (s.get("theme") or {}).get("name"),
                        "project": f.parent.name})
        if len(out) >= n:
            break
    return out


def short_candidates(exclude_project=None, style=None):
    """--style forces one preset; otherwise educational presets not used by the last three shorts (anti-template)."""
    d = shorts()
    if not d:
        return [], []
    recent = [r for r in recent_short_choices() if r["project"] != exclude_project]
    if style:
        p = get_short(style)
        if p:
            return [p], recent
    edu = [p for p in d["presets"] if p.get("family") != "entertainment"]
    used = {r["preset"] for r in recent if r.get("preset")}
    cands = [p for p in edu if p["id"] not in used] or edu
    return cands, recent


def short_beats(p, seconds):
    """Preset structure → outline beats scaled to the target length."""
    st = [b for b in (p.get("structure") or []) if isinstance(b, dict)]
    total = max((b.get("end", 0) for b in st), default=45) or 45
    k = seconds / total
    kinds = {"hook": "hook", "payoff_loop": "outro", "payoff": "outro", "twist": "mistake", "reveal": "answer", "guess": "quiz",
             "setup": "explain", "build": "explain"}
    out = []
    for b in st:
        kind = next((v for key, v in kinds.items() if key in b.get("beat", "")), "explain")
        out.append({"kind": kind, "idea": f"{b.get('beat')}: {b.get('purpose', '')} (visual: {b.get('visual', '')})", "point_ids": [],
                    "seconds": round(max(2.0, (b.get("end", 0) - b.get("start", 0)) * k), 1)})
    return out


def short_text(p, rules):
    if not p:
        return ""
    lines = [f"SHORT FORMAT: {p['name']} — {p.get('description', '')}",
             "Beats: " + " | ".join(f"{b['beat']} {b.get('start')}-{b.get('end')}s: {b.get('purpose', '')}" for b in p.get("structure", []) if isinstance(b, dict))]
    if p.get("humor"):
        lines.append(f"Humor: {p['humor']}")
    if p.get("do"):
        lines.append("Do: " + "; ".join(p["do"]))
    if p.get("dont"):
        lines.append("Don't: " + "; ".join(p["dont"]))
    for k in ("hook", "ending", "one_idea_per_short"):
        if rules.get(k) and isinstance(rules[k], str):
            lines.append(f"{k}: {rules[k]}")
    return "\n".join(lines)


# ----------------------------------------------------------------------------- director styles (pipeline.StyleShort)
# Styles with their own spec builder (director/duo.py, inkstory.py, mathshort.py). The local model writes only an outline.
DIRECTOR_STYLES = [
    {"id": "duo", "name": "Host + robot sidekick", "family": "studio", "scene3d": True, "default_seconds": 35, "length_s": [25, 75],
     "pitch": "A human host and a floating robot sidekick talk one topic through: myth vs fact, is it true, explain like I'm five, three reasons, "
              "quiz the bot, hot take. One line per shot in a faceted 3D studio; two voices.",
     "look": "faceted 3D studio, night", "voice": "af_bella", "options": ["topic", "format", "host", "sidekick"],
     "seeds": ["why ice floats on water", "how noise-cancelling headphones work", "why the sky is blue but sunsets are red",
               "what a hash table actually does", "why your phone battery hates the cold"]},
    {"id": "inkstory", "name": "Ink true story", "family": "studio", "scene3d": True, "default_seconds": 40, "length_s": [30, 75],
     "pitch": "A true, sourced cause-and-effect story as a hand-drawn ink cartoon: hook, escalating beats, the snap, a deadpan, an analogy, the "
              "consequence. Sources are looked up first; with no sources the topic is refused, never invented.",
     "look": "hand-drawn ink, painted sky", "voice": "am_michael", "options": ["topic"], "needs_sources": True,
     "seeds": ["the London skyscraper that melted a car", "the Boston molasses flood's physics", "the Tacoma Narrows bridge twisting apart",
               "the Mentos and diet soda reaction"]},
    {"id": "mathshort", "name": "Math / CS in 40 s", "family": "studio", "scene3d": False, "default_seconds": 40, "length_s": [30, 90],
     "pitch": "3Blue1Brown-style animated math and computer science: binary search, hash tables, eigenvectors, gradient descent and more, "
              "from a ready catalogue (no model call) or a free topic the local model outlines.",
     "look": "chalk, animated", "theme": "chalk", "voice": None, "options": ["topic_picker"], "seeds": []},
    # met-me (director/metme.py): realistic game-cutscene monologue; 46h-cutscene.js rig + look, 46i sets, library music bed (music_library.py)
    {"id": "met-me", "name": "You met me at a very X time", "family": "studio", "scene3d": True, "default_seconds": 25, "length_s": [18, 28],
     "pitch": "A deadpan cutscene monologue: one protagonist talks to camera about a phase of life (a school, a job, a hobby); each "
              "line cuts away to one oddly specific thing from it; the last line, 'You met me at a very X time in my life', gets a "
              "push-in, all over a slowed + reverb music bed.",
     "look": "realistic game cutscene, letterboxed", "voice": "cutscene-monologue", "options": ["topic"],
     "seeds": ["Wharton", "pre-med", "marathon training", "first-year consultant", "sourdough"]},
    # ps2-cutscene, alias maxim (director/ps2cutscene.py): seated PS2-cutscene monologue, 46m capture look + car / lodge sets
    {"id": "ps2-cutscene", "aliases": ["maxim"], "name": "PS2 cutscene monologue (maxim style)", "family": "studio", "scene3d": True,
     "default_seconds": 24, "length_s": [20, 28],
     "pitch": "A seated PS2-era cutscene: a deadpan hero in the back seat of a car (or on a lodge couch) next to a silent friend "
              "explains a type of person to camera in four long shots: the hook, oddly specific second-person details, a wistful "
              "twist, 'Haha.', and 'You met me at a very X time in my life'.",
     "look": "PS2 capture: 4:3 band, soft composite video, bloom, phrase captions", "voice": "cutscene-monologue", "options": ["topic"],
     "seeds": ["crypto", "marathon", "golf", "law school", "startup"]},
]


def director_style_ids():
    return [s["id"] for s in DIRECTOR_STYLES]


def director_style(sid):
    s = next((x for x in DIRECTOR_STYLES if x["id"] == sid), None)
    return json.loads(json.dumps(s)) if s else None


def director_styles(with_samples=False):
    """Metadata for the app: plus duo formats / host and sidekick names, and whether each builder is importable right now."""
    out = []
    for s in DIRECTOR_STYLES:
        s = json.loads(json.dumps(s))
        try:
            if s["id"] == "duo":
                from . import duo
                s["formats"] = [{"id": k, "title": F["title"]} for k, F in duo.FORMATS.items()]
                s["hosts"], s["sidekicks"] = sorted(duo.HOSTS), sorted(duo.SIDEKICKS)
            elif s["id"] == "inkstory":
                from . import inkstory  # noqa: F401
            elif s["id"] == "met-me":
                from . import metme  # noqa: F401
            elif s["id"] == "ps2-cutscene":
                from . import ps2cutscene  # noqa: F401
            else:
                from .pipeline import math_api
                if not math_api():
                    raise ImportError("mathshort API not ready")
            s["available"] = True
        except Exception as e:
            s["available"], s["why"] = False, f"{type(e).__name__}: {e}"[:200]
        if with_samples and s["available"]:
            try:
                s["sample"] = director_sample(s["id"])
            except Exception as e:
                s["sample_error"] = str(e)[:200]
        out.append(s)
    return out


def director_sample(sid):
    """A short real spec (2-3 scenes from the style's own demo / catalogue) for the app's preview still."""
    from . import validate as V
    if sid == "duo":
        from . import duo
        spec = duo.make_spec(duo.DEMOS["cs"], 3)
        spec["scenes"] = spec["scenes"][:3]
    elif sid == "inkstory":
        from . import inkstory
        spec = inkstory.make_spec(None, 1)
        spec["scenes"] = spec["scenes"][:3]
    elif sid == "met-me":
        from . import metme
        spec = metme.make_spec(metme.DEMOS["wharton"], 7)
        spec["scenes"] = spec["scenes"][:3]
    elif sid == "ps2-cutscene":
        from . import ps2cutscene
        spec = ps2cutscene.make_spec(ps2cutscene.DEMOS["crypto"], 7)
        spec["scenes"] = spec["scenes"][:3]
    else:
        from .pipeline import math_api
        M = math_api()
        spec = M.make_spec("binary_search" if any(t["id"] == "binary_search" for t in M.topics()) else M.topics()[0]["id"], 1, 30)
        n = len(spec["scenes"])
        spec["scenes"] = [spec["scenes"][0], spec["scenes"][n // 2]]
    spec["music"] = {"mood": "none"}
    spec.pop("director", None)
    return V.secure_spec(spec)
