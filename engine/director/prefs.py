"""Preferences (contract 8): prefs.json presets + `studio learn` notes, read before every run."""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

HOME = Path(os.environ.get("STUDIO_HOME", Path.home() / "VideoStudio")).expanduser()
ENGINE = Path(__file__).resolve().parent.parent

MODES = ["lecture", "paper", "slides", "explainer", "short"]
NICHE_ALIASES = {"lecture": ["lecture", "study", "class"], "paper": ["paper", "research", "tech"],
                 "slides": ["slides", "study"], "explainer": ["explainer"], "short": ["short", "shorts"]}

MODE_DEFAULTS = {  # used when prefs.json has no preset; flat looks only (no mesh/glow backgrounds)
    "lecture": {"theme": "chalk", "voice": "af_heart", "speed": 1.0, "music": "calm", "pacing": "steady", "density": "medium", "format": "landscape"},
    "paper": {"theme": "clean", "voice": "am_michael", "speed": 1.0, "music": "focus", "pacing": "steady", "density": "medium", "format": "landscape"},
    "slides": {"theme": "clean", "voice": "af_heart", "speed": 1.0, "music": "calm", "pacing": "steady", "density": "medium", "format": "landscape"},
    "explainer": {"theme": "chalk", "voice": "am_michael", "speed": 1.0, "music": "focus", "pacing": "lively", "density": "medium", "format": "landscape", "minutes": 3},
    "short": {"theme": "sport", "voice": "am_puck", "speed": 1.1, "music": "upbeat", "pacing": "fast", "density": "low", "format": "vertical", "minutes": 0.85},
}


def load_prefs():
    f = HOME / "prefs.json"
    try:
        return json.loads(f.read_text()) if f.exists() else {}
    except Exception:
        return {}


def preset(mode):
    p = load_prefs()
    out = dict(MODE_DEFAULTS.get(mode, {}))
    out.update({k: v for k, v in (p.get("defaults") or {}).items() if v not in (None, "")})
    out.update({k: v for k, v in ((p.get("presets") or {}).get(mode) or {}).items() if v not in (None, "")})
    return out


def _learn_json():
    try:
        r = subprocess.run([sys.executable, str(ENGINE / "studio.py"), "learn", "show", "--json"], capture_output=True, text=True, timeout=30)
        if r.returncode == 0 and r.stdout.strip().startswith("{"):
            return json.loads(r.stdout)
    except Exception:
        pass
    return None


def notes():
    """{section_name: [note,…]} — section names 'global' or a niche."""
    j = _learn_json()
    if isinstance(j, dict):
        out = {}
        for k, v in j.items():
            if isinstance(v, list):
                out[k.lower().replace("niche: ", "")] = [x if isinstance(x, str) else x.get("note") or x.get("text") or "" for x in v]
        if out:
            if "global taste" in out:
                out["global"] = out.pop("global taste")
            return out
    f = HOME / "learnings.md"
    out = {}
    if not f.exists():
        return out
    sec = None
    for line in f.read_text().splitlines():
        m = re.match(r"##\s+(.*)", line)
        if m:
            name = m.group(1).strip()
            sec = "global" if name.lower().startswith("global") else name.split(":", 1)[-1].strip().lower()
            out.setdefault(sec, [])
            continue
        m = re.match(r"-\s+(?:\d{4}-\d\d-\d\d:\s*)?(.*)", line)
        if sec and m and m.group(1).strip():
            out[sec].append(m.group(1).strip())
    return out


def notes_for(mode, include_engine=False):
    n = notes()
    g = n.get("global", [])
    m = [x for a in NICHE_ALIASES.get(mode, [mode]) for x in n.get(a, [])]
    e = n.get("engine", []) if include_engine else []
    return g, m, e


def notes_block(mode, include_engine=False, preset=None):
    g, m, e = notes_for(mode, include_engine)
    pr = preset or globals()["preset"](mode)
    lines = []
    if pr.get("extra_instructions"):
        lines.append(f"Standing instructions for {mode} videos: {pr['extra_instructions']}")
    if pr.get("visual_bias"):
        lines.append(f"Visual preference: {pr['visual_bias']}")
    if pr.get("pacing"):
        lines.append(f"Pacing: {pr['pacing']}; on-screen density: {pr.get('density', 'medium')}")
    if g:
        lines.append("Viewer's global taste (always follow):\n" + "\n".join(f"- {x}" for x in g[-25:]))
    if m:
        lines.append(f"Lessons for {mode} videos (always follow):\n" + "\n".join(f"- {x}" for x in m[-25:]))
    if e:
        lines.append("Production lessons (what renders well):\n" + "\n".join(f"- {x}" for x in e[-15:]))
    return "\n\n".join(lines) or "(no stored preferences yet)"


def learn_add(note, niche=None):
    cmd = [sys.executable, str(ENGINE / "studio.py"), "learn", "add", note] + (["--niche", niche] if niche else [])
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    return r.returncode == 0
