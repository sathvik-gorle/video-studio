"""What engine/studio.py calls for voice v2: preset-aware voice overrides, per-line job planning, parallel line
rendering into the phrase cache. Kept here so studio.py's TTS functions only gain a few calls."""
import json, os, re, time
from pathlib import Path

import numpy as np

from . import kokoro_engine, lexicon, presets, render

# keys that describe *a voice* (replaced as a whole when a preset is chosen) vs. per-line direction
VOICE_KEYS = ("engine", "voice", "speed", "pitch", "pause", "energy", "fx", "gain_db", "lang", "flat", "gate_db", "pause_var", "_preset", "legacy")
LINE_KEYS = ("emote", "style", "lead")


def over(cfg, v):
    """cfg overridden by a scene/cast/line voice: a voice id, a preset name, or a dict (may hold "preset")."""
    if not v:
        return cfg
    if isinstance(v, str):
        v = {"preset": v} if v in presets.PRESETS else {"voice": v}
    if not isinstance(v, dict):
        return cfg
    v = dict(v)
    if v.get("preset") or v.get("voice") in presets.PRESETS:
        base = {k: x for k, x in cfg.items() if k not in VOICE_KEYS}
        base.update(presets.resolve(v))
        return base
    keep = VOICE_KEYS + LINE_KEYS + ("voice_id", "model")
    return dict(cfg, **{k: v[k] for k in keep if k in v})


SILENT = ("none", "off", "silent", "mute", "no", "")


def is_silent(cfg):
    """A voice config that means "no narration": voice none/off/silent/"" or engine none/silent. Such lines are
    not synthesised; their scenes take the spec's own timing or a reading-time estimate (reading_secs)."""
    cfg = cfg or {}
    if str(cfg.get("engine") or "").lower() in ("none", "silent", "off"):
        return True
    return "voice" in cfg and (cfg["voice"] is None or cfg["voice"] is False or str(cfg["voice"]).strip().lower() in SILENT)


def reading_secs(text):
    """How long on-screen text needs without narration: ~3.5 words/s (210 wpm skim) plus 1 s to notice it."""
    from .normalize import markup
    n = len(markup(text or "")[0].split())
    return round(1.0 + n / 3.5, 2) if n else 0.0


def base_cfg(spec):
    v = spec.get("voice", {})
    return over({}, v) if v else {}


def use_v2(cfg):
    e = os.environ.get("STUDIO_TTS") or (cfg or {}).get("engine") or "auto"
    if (cfg or {}).get("legacy") or os.environ.get("STUDIO_VOICE_LEGACY") == "1":
        return False
    if e == "phonon":
        from . import phonon_engine
        return phonon_engine.available()
    return e in ("auto", "kokoro") and kokoro_engine.available() and not (e == "auto" and os.environ.get("ELEVENLABS_API_KEY"))


def line_cfg(cfg):
    """Resolved synthesis settings for one line: preset expanded, emote/style folded in."""
    c = presets.resolve({k: v for k, v in cfg.items() if k not in ("emote", "style")})
    c = presets.apply_emote(c, cfg.get("emote"), cfg.get("style"))
    c["engine"] = "phonon" if c.get("engine") == "phonon" else "kokoro"
    if c["engine"] == "phonon" and re.match(r"^[abefhijpz][fm]_[a-z]+", str(c.get("voice") or "")):
        c["engine"] = "kokoro"  # a Kokoro voice id (e.g. a cast entry) under a phonon default: that voice wins
    c.setdefault("voice", "Easton" if c["engine"] == "phonon" else "am_michael")
    c.setdefault("speed", 1.0)
    return c


_LEX = {}


def plan(spec, text, cfg, phrase_texts):
    key = json.dumps(spec.get("pronounce") or {}, sort_keys=True)
    if key not in _LEX:
        _LEX[key] = lexicon.load(spec.get("pronounce"))
    ov = {}
    if spec.get("gapComma") is not None:
        ov["comma"] = spec["gapComma"]
    if spec.get("gapSentence") is not None:
        ov["sentence"] = spec["gapSentence"]
    c = line_cfg(cfg)
    if c["engine"] == "phonon":
        from . import phonon_engine
        mid = phonon_engine.model_id()
    else:
        mid = kokoro_engine.model_id()
    return render.plan_line(text, c, _LEX[key], ov, mid, phrase_texts)


# ----------------------------------------------------------------------------- rendering
def _save(cache, job, res, write_wav):
    for h, (clip, meta, words) in zip(job["phrases"], res):
        (cache / f"{h}.meta.json").write_text(json.dumps(meta, separators=(",", ":")))
        (cache / f"{h}.words.json").write_text(json.dumps(words, separators=(",", ":")))
        tmp = cache / f"{h}.part.wav"
        write_wav(tmp, clip)
        os.replace(tmp, cache / f"{h}.wav")  # wav last: its presence marks the phrase complete


def split_workers(n_jobs, cpu=None, low_power=False):
    """(sessions, threads each) for in-process concurrent synthesis. Measured on M5 Pro (6P+12E), 90 s of lecture
    in 11 lines: 1 session x 8-16 threads 10.7-11.5 s; 2x6 7.6 s; 3x4 6.4 s; 4x3 6.5 s; 6x2 6.1 s;
    CoreML EP 11.6 s (+2.5 s load), so CPU sessions it is."""
    cpu = cpu or os.cpu_count() or 8
    if low_power:
        return 1, max(2, min(4, cpu // 4))
    k = max(1, min(n_jobs, 6 if cpu >= 16 else max(1, cpu // 3)))
    return k, max(2, min(8, (cpu - 2) // k))


def synth_jobs(cache, jobs, write_wav, progress=None, log=None, workers=None, low_power=False):
    """Render every job (line) whose phrase clips are not all cached, on k concurrent in-process sessions (one
    model load per session, shared across all lines and voices). Returns the number of lines rendered."""
    from concurrent.futures import ThreadPoolExecutor
    import threading
    todo, seen = [], set()
    for j in jobs:
        if j["key"] in seen:
            continue
        seen.add(j["key"])
        if not all((cache / f"{h}.wav").exists() and (cache / f"{h}.meta.json").exists() for h in j["phrases"]):
            todo.append(j)
    if not todo:
        return 0
    t0 = time.time()
    k, threads = split_workers(len(todo), low_power=low_power)
    if workers:
        k = max(1, min(len(todo), int(workers)))
    todo.sort(key=lambda j: -len(j["say"]))  # longest first: better packing across sessions
    from . import phonon_engine

    def eng(kind, i):
        return phonon_engine.get(threads, slot=i) if kind == "phonon" else kokoro_engine.get(threads, slot=i)
    raw_dir = Path(cache) / "raw"
    cold = [j for j in todo if not (raw_dir / f"{render.raw_key(j)}.npy").exists()]
    kinds = {j["cfg"].get("engine", "kokoro") for j in cold}  # DSP-only changes (pauses, energy...) load no model
    with ThreadPoolExecutor(k) as ex:  # load the k sessions (per engine in use) in parallel
        list(ex.map(lambda a: eng(*a), [(kd, i) for kd in kinds for i in range(min(k, len(cold)))]))
    slots, lock = list(range(k)), threading.Lock()
    done = [0]

    def one(j):
        with lock:
            s = slots.pop()
        try:
            res = render.render_line(j, engine=lambda: eng(j["cfg"].get("engine", "kokoro"), s), raw_dir=raw_dir)
        finally:
            with lock:
                slots.append(s)
        _save(cache, j, res, write_wav)
        with lock:
            done[0] += 1
            if progress:
                progress(done[0] / len(todo), f"voice {done[0]}/{len(todo)} lines")
    with ThreadPoolExecutor(k) as ex:
        for f in [ex.submit(one, j) for j in todo]:
            f.result()
    if log:
        log(f"  voiced {len(todo)} lines ({sum(len(j['say']) for j in todo)} chars) in {time.time() - t0:.1f}s "
            f"[{k} sessions x {threads} threads]")
    return len(todo)


def meta(cache, h):
    try:
        return json.loads((Path(cache) / f"{h}.meta.json").read_text())
    except (OSError, ValueError):
        return None
