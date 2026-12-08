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


def shorts():
    """Educational + entertainment short presets in one list (entertainment ones carry family="entertainment")."""
    d = _load("shorts-presets.json") or {"presets": [], "global_rules": {}}
    e = _load("shorts-entertainment-presets.json") or {}
    d = dict(d, presets=[dict(p, family=p.get("family") or "educational") for p in d.get("presets", [])] +
             [dict(p, family="entertainment") for p in e.get("presets", [])])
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
    return [p["id"] for p in (shorts() or {}).get("presets", [])] + lowpoly_ids()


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
