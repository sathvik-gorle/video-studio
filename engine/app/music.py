"""Music page / music choice back end: the library tracks by mood, per-style defaults in prefs.json, safe preview files,
and the argv for changing a finished project's music (`studio music set`). Rules live in engine/music_choice.py."""
import re

import music_choice as MC

from . import core

STYLE_LABEL = MC.PREF_STYLES          # prefs key -> label ("met-me", "maxim")
STYLE_MOOD = {"met-me": "cutscene", "maxim": "maxim"}


def state():
    """Tracks grouped by library mood, the per-style defaults and where the library lives."""
    prefs = core.load_prefs()
    rows = MC.tracks()
    moods = [{"id": m, "about": about, "tracks": [r for r in rows if r["mood"] == m]} for m, about in MC.LIB_MOODS.items()]
    return {"library": str(MC.lib_dir()), "available": any(r["accepted"] and r["present"] for r in rows), "moods": moods,
            "defaults": {k: MC.pref_default(k, prefs) or "auto" for k in STYLE_LABEL},
            "styles": [{"id": k, "name": v, "mood": STYLE_MOOD[k]} for k, v in STYLE_LABEL.items()],
            "engine_moods": sorted(MC.engine_moods())}


def preview_file(tid):
    """Path of a track's preview, guaranteed to be a file inside the music library (never anything else)."""
    if not isinstance(tid, str) or not MC.TRACK_RE.match(tid):
        raise core.PathError("bad track id")
    try:
        p = MC.preview(tid)
    except MC.Bad as e:
        raise core.PathError(f"no such track: {e}") from None
    f = core.inside(MC.lib_dir(), p)          # resolve() + containment: no symlink / traversal escapes
    if f.suffix != ".m4a" or not f.is_file():
        raise core.PathError("no such track")
    return f


def set_default(style, track):
    """prefs.json music.default[style] = 'auto' | 'none' | accepted track id; None / '' clears it."""
    if style not in STYLE_LABEL:
        raise ValueError(f"unknown style '{str(style)[:30]}'; one of {', '.join(STYLE_LABEL)}")
    if track in (None, ""):
        val = None
    else:
        val = MC.check_track(str(track))     # MC.Bad (a ValueError) on unknown / rejected ids
    core.save_prefs({"music": {"default": {style: val}}})
    return state()["defaults"]


def project_info(pd, spec):
    """What a finished project plays now, and whether `studio music set` can change it."""
    import json
    m = spec.get("music")
    info = {}
    try:
        info = json.loads((pd / "audio" / "music.json").read_text())
    except Exception:
        info = {}
    style = str(((spec.get("director") or {}) if isinstance(spec.get("director"), dict) else {}).get("style") or "")
    key = MC.style_key(style)
    off = isinstance(m, dict) and str(m.get("mood", "")).lower() in ("none", "off") or m in ("none", "off", False)
    return {"describe": MC.describe(m) if m is not None else ("the style's default bed" if key else "default music"),
            "track": None if off else (info.get("track") if isinstance(info, dict) else None),
            "credit": info.get("credit") if isinstance(info, dict) else None,
            "style_key": key, "can_change": (pd / "render" / "video.mp4").exists() and (pd / "video.json").exists(), "off": bool(off)}


def set_args(slug, d):
    """argv for `studio music set <slug> …` from {track} | {mood} | {none: true}; one-line ValueError otherwise."""
    track, mood, none = d.get("track"), d.get("mood"), d.get("none") is True
    given = [x for x in (track not in (None, ""), mood not in (None, ""), none) if x]
    if len(given) != 1:
        raise ValueError("choose one: a track, a mood, or no music")
    args = ["music", "set", slug]
    if none:
        return args + ["--none"]
    if track not in (None, ""):
        return args + ["--track", MC.check_track(str(track))]
    if not isinstance(mood, str) or not re.match(r"^[a-z0-9_\-]{1,24}$", mood):
        raise ValueError("bad mood")
    MC.check_mood(mood)
    return args + ["--mood", mood]
