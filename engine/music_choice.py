"""Choosing the music: the user-facing side of the music library (engine/music_library.py).

Shared by the CLI (`studio music list|preview|set`, `studio auto --music / --music-track`) and the Studio app, so both
apply the same rules:

  * a choice is a library track id, "auto" (deterministic pick from the style's mood, music_library.pick) or "none";
  * precedence: an explicit choice (flag / form) > the per-style default in prefs.json (music.default[<style>]) > auto;
  * the choice is stored in the project's video.json "music" keys, so a re-render keeps it and `studio music set`
    can change it later (music -> mix -> qa only; the picture and voice caches are reused).

Reads the manifest as plain JSON (no numpy), so the app can list tracks cheaply. Previews are short excerpts cut with
ffmpeg from the track's loop start, cached under <library>/previews/.
"""
import json
import os
import re
import subprocess
from pathlib import Path

HOME = Path(os.environ.get("STUDIO_HOME", Path.home() / "VideoStudio")).expanduser()
TRACK_RE = re.compile(r"^[a-z0-9][a-z0-9\-]{1,63}$")
PREVIEW_SECONDS = 25.0

# library moods (music_library.MOODS) and their aliases; kept in step by test_music_choice
LIB_MOODS = {
    "cutscene": "met-me bed: slowed + reverb, dreamy, melancholic synth-pluck pulse over sub bass, no drums",
    "maxim": "PS2-cutscene bed: darker, glassier slowed + reverb arpeggio over sub bass, no drums",
    "hustle-slowed": "hustle-parody bed: playlist-style slowed + reverb electronic with a soft muffled breakbeat",
}
LIB_ALIASES = {"kosher": "cutscene", "met-me": "cutscene", "metme": "cutscene", "ps2-cutscene": "maxim", "hustle": "hustle-slowed",
               "slowed-reverb": "hustle-slowed", "penn": "hustle-slowed"}
# short styles whose audio profile plays a library bed, and the prefs key each one's default lives under
STYLE_KEY = {"met-me": "met-me", "metme": "met-me", "ps2-cutscene": "maxim", "maxim": "maxim", "ps2cutscene": "maxim",
             "ps2-maxim": "maxim", "maxim-style": "maxim"}
PREF_STYLES = {"met-me": "You met me at a very X time", "maxim": "PS2 cutscene monologue (maxim)"}
ENGINE_MOODS_FALLBACK = ("calm", "focus", "upbeat", "tense", "epic", "wonder")


class Bad(ValueError):
    """A one-line validation error."""


def lib_dir():
    return Path(os.environ.get("STUDIO_MUSIC_LIB") or (HOME / "assets" / "music")).expanduser()


def previews_dir():
    return lib_dir() / "previews"


def _manifest(lib=None):
    try:
        d = json.loads((Path(lib or lib_dir()) / "manifest.json").read_text())
        return d if isinstance(d, dict) and isinstance(d.get("tracks"), list) else {"tracks": []}
    except (OSError, ValueError):
        return {"tracks": []}


def canon_lib_mood(name):
    n = str(name or "").strip().lower()
    n = LIB_ALIASES.get(n, n)
    return n if n in LIB_MOODS else None


def engine_moods():
    """Synth / tune moods the engine's music stage plays (studio.MOODS, music_tunes.TUNE_MOODS, the met-me sting)."""
    import sys
    st = sys.modules.get("studio")
    out = set(getattr(st, "MOODS", None) or ENGINE_MOODS_FALLBACK)
    try:
        import music_tunes
        out |= set(music_tunes.TUNE_MOODS)
    except Exception:
        pass
    return out | {"sting"}


def kind_of(t):
    s = str(t.get("source") or "")
    return {"synth": "synth", "acestep": "generated", "cc0": "CC0", "pd": "public domain", "cc-by": "CC-BY"}.get(s, s or "?")


def credit_of(t):
    if t.get("credit"):
        return str(t["credit"])
    if t.get("source") in ("cc0", "pd"):
        return f"\"{t.get('title')}\" by {t.get('author')} (CC0), slowed + reverb edit; credit optional"
    if t.get("source") == "synth":
        return "original, made by this studio; no credit needed"
    if t.get("source") == "acestep":
        return "generated locally with ACE-Step 1.5 (MIT); no credit needed"
    return ""


def row(t, lib=None):
    lib = Path(lib or lib_dir())
    title = t.get("title") or (f"Studio dreamwave #{t.get('seed')}" if t.get("source") == "synth" and t.get("seed") is not None else t["id"])
    return {"id": t["id"], "mood": t.get("mood"), "title": str(title), "kind": kind_of(t), "duration": t.get("duration"),
            "credit": credit_of(t), "accepted": bool(t.get("accepted")), "licence": t.get("licence"), "author": t.get("author"),
            "url": t.get("url"), "rejected_because": t.get("rejected_because"), "present": (lib / str(t.get("file") or "")).is_file()}


def tracks(mood=None, lib=None):
    """Every manifest track as a row, by mood (library order), accepted first, then closest to the reference."""
    m = canon_lib_mood(mood) if mood else None
    if mood and not m:
        raise Bad(f"unknown mood '{mood}'; one of {', '.join(LIB_MOODS)}")
    order = list(LIB_MOODS)
    ts = [t for t in _manifest(lib)["tracks"] if isinstance(t, dict) and t.get("id") and (m is None or t.get("mood") == m)]
    ts.sort(key=lambda t: (order.index(t["mood"]) if t.get("mood") in order else 99, not t.get("accepted"), t.get("closeness", 9), t["id"]))
    return [row(t, lib) for t in ts]


def get_track(tid, lib=None):
    """The manifest entry for a track id (or None)."""
    if not isinstance(tid, str) or not TRACK_RE.match(tid):
        return None
    return next((t for t in _manifest(lib)["tracks"] if isinstance(t, dict) and t.get("id") == tid), None)


def check_track(value, lib=None):
    """'auto' | 'none' | an accepted, present track id; Bad otherwise."""
    v = str(value or "").strip()
    if v.lower() in ("auto", "none"):
        return v.lower()
    t = get_track(v, lib)
    if t is None:
        raise Bad(f"unknown track '{v[:64]}'; see `studio music list`")
    if not t.get("accepted"):
        why = "; ".join(t.get("rejected_because") or []) or "failed the library gates"
        raise Bad(f"track '{v}' is not accepted ({why}); pick an accepted one from `studio music list`")
    if not (Path(lib or lib_dir()) / str(t.get("file") or "")).is_file():
        raise Bad(f"track '{v}' is in the manifest but its file is missing from {lib or lib_dir()}")
    return v


def check_mood(value):
    """('library', mood) | ('engine', mood) | ('none', None); Bad otherwise."""
    v = re.sub(r"[^a-z0-9_\-]", "", str(value or "").lower())
    if v in ("none", "off"):
        return "none", None
    lm = canon_lib_mood(v)
    if lm:
        return "library", lm
    if v in engine_moods():
        return "engine", v
    raise Bad(f"unknown music mood '{str(value)[:40]}'; library moods: {', '.join(LIB_MOODS)}; "
              f"engine moods: {', '.join(sorted(engine_moods()))}; or none")


def bed(mood="auto", track=None):
    """Spec "music" for a library bed (the ps2cutscene profile's default when mood is auto and there is no track)."""
    m = {"mood": "cutscene-bed", "ride": 1.5, "bed": mood or "auto"}
    if track:
        m["track"] = track
    return m


def music_for(track=None, mood=None, lib=None):
    """Spec "music" for an explicit choice, or None for 'leave the style's default' (nothing given).
    track: 'auto' | 'none' | id; mood: a library or engine mood or 'none'."""
    if track is None and mood is None:
        return None
    tr = check_track(track, lib) if track is not None else None
    kind, mv = check_mood(mood) if mood is not None else (None, None)
    if tr == "none" or kind == "none":
        if tr not in (None, "none") or (kind not in (None, "none")):
            raise Bad("'none' means no music; don't combine it with a track or a mood")
        return {"mood": "none"}
    if tr not in (None, "auto"):
        t = get_track(tr, lib)
        if kind == "engine" or (kind == "library" and mv != t.get("mood")):
            raise Bad(f"track '{tr}' is a '{t.get('mood')}' track; drop --music or give --music {t.get('mood')}")
        return bed(t.get("mood"), tr)
    if kind == "engine":
        return {"mood": mv}
    return bed(mv or "auto")


def style_key(style):
    return STYLE_KEY.get(str(style or "").lower())


def load_prefs():
    try:
        p = json.loads((HOME / "prefs.json").read_text())
        return p if isinstance(p, dict) else {}
    except (OSError, ValueError):
        return {}


def pref_default(style, prefs=None):
    """prefs.json music.default[<style key>] ('auto' | 'none' | track id) or None."""
    k = style_key(style)
    p = prefs if prefs is not None else load_prefs()
    d = ((p.get("music") or {}).get("default") or {}) if isinstance(p.get("music"), dict) else {}
    v = d.get(k) if k and isinstance(d, dict) else None
    return v if isinstance(v, str) and v else None


def resolve(style, track=None, mood=None, prefs=None, lib=None):
    """(spec music dict or None, where it came from) with explicit > prefs default > auto.
    A stale prefs default (a track that is gone or no longer accepted) falls back to auto with a note."""
    if track is not None or mood is not None:
        return music_for(track, mood, lib), "your choice"
    d = pref_default(style, prefs)
    if d and style_key(style):
        try:
            return music_for(d, None, lib), f"default for {style_key(style)} in prefs.json"
        except Bad as e:
            return None, f"auto (the saved default is unusable: {e})"
    return None, "auto"


def describe(music):
    """One line for logs / the app: what a spec music dict will play."""
    if music is None:
        return "auto (the style's default bed)"
    if not isinstance(music, dict):
        return str(music)
    if str(music.get("mood")).lower() in ("none", "off"):
        return "no music"
    if music.get("mood") in ("cutscene-bed", "ps2cutscene"):
        if music.get("track"):
            return f"library track {music['track']}"
        return f"library bed, auto pick ({music.get('bed') or 'auto'})"
    return f"'{music.get('mood')}' synth bed"


# ----------------------------------------------------------------------------- previews
def preview(tid, seconds=PREVIEW_SECONDS, lib=None):
    """Path of a short m4a preview of a library track (cached; rebuilt when the track file is newer). Bad if unknown."""
    lib = Path(lib or lib_dir())
    t = get_track(tid, lib)
    if t is None:
        raise Bad(f"unknown track '{str(tid)[:64]}'; see `studio music list`")
    src = (lib / str(t.get("file") or "")).resolve()
    if lib.resolve() not in src.parents or not src.is_file():
        raise Bad(f"track '{tid}' has no audio file in the library")
    out = previews_dir() if lib == lib_dir() else lib / "previews"
    out.mkdir(parents=True, exist_ok=True)
    dst = out / f"{t['id']}.m4a"
    if dst.is_file() and dst.stat().st_mtime >= src.stat().st_mtime and dst.stat().st_size > 0:
        return dst
    dur = float(t.get("duration") or 0) or None
    start = float(t.get("start") or (t.get("loop") or [0])[0] or 0)
    if dur and start + seconds > dur:
        start = max(0.0, dur - seconds)
    tmp = out / f"{t['id']}.part.m4a"
    r = subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{start:.3f}", "-t", f"{seconds:.3f}", "-i", str(src),
                        "-af", f"afade=t=in:d=0.4,afade=t=out:st={max(0.0, seconds - 1.5):.3f}:d=1.5",
                        "-ac", "2", "-c:a", "aac", "-b:a", "160k", str(tmp)], capture_output=True, text=True)
    if r.returncode != 0 or not tmp.is_file():
        tmp.unlink(missing_ok=True)
        raise Bad(f"preview of '{tid}' failed: {(r.stderr or 'ffmpeg error').strip().splitlines()[-1][:160]}")
    os.replace(tmp, dst)
    return dst
