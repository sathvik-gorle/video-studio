"""Real samples from the engine: theme frames rendered through `studio tts` + `studio preview`, and voice clips
synthesized with the engine's own TTS class. Both are cached under ~/VideoStudio/app/cache."""
import hashlib, json, queue, re, shutil, sys, threading, time
from pathlib import Path

from . import core

THEME_DIR = core.CACHE / "themes"
VOICE_DIR = core.CACHE / "voices"

SAMPLE_SCENES = [
    {"say": "Gradient descent finds the bottom of a loss surface, one small step at a time.",
     "visual": {"type": "title", "kicker": "Lecture 7", "title": "How **gradient descent** finds the bottom",
                "subtitle": "Optimization, from the ground up"}, "chapter": "Foundations"},
    {"say": "Three ideas carry the whole method. The gradient. The step size. And convergence.",
     "visual": {"type": "bullets", "heading": "Three ideas", "numbered": True,
                "items": [{"text": "The gradient", "sub": "Direction of steepest ascent"},
                          {"text": "The step size", "sub": "How far we move each time"},
                          {"text": "Convergence", "sub": "When to stop"}]}},
    {"say": "Smaller learning rates converge slower, but far more reliably.",
     "visual": {"type": "chart", "chart": "bar", "heading": "Steps to converge", "data": [
         {"label": "0.5", "value": 12}, {"label": "0.1", "value": 41, "highlight": True},
         {"label": "0.05", "value": 77}, {"label": "0.01", "value": 240}]}},
    {"say": "Each update moves the weights against the gradient.",
     "visual": {"type": "diagram", "heading": "One update step", "nodes": [
         {"id": "w", "label": "Weights", "x": 15, "y": 50}, {"id": "l", "label": "Loss", "x": 50, "y": 25, "style": "accent"},
         {"id": "g", "label": "Gradient", "x": 50, "y": 75}, {"id": "u", "label": "Update", "x": 85, "y": 50, "style": "solid"}],
      "edges": [{"from": "w", "to": "l"}, {"from": "l", "to": "g", "label": "∂L/∂w"}, {"from": "g", "to": "u"},
                {"from": "w", "to": "u", "dashed": True, "curve": 0.3}]}},
]


def theme_key(opts):
    o = {k: opts.get(k) for k in ("theme", "accent", "bg", "font", "captionStyle", "format") if opts.get(k)}
    o.setdefault("format", "landscape")
    return o, hashlib.sha1(json.dumps(o, sort_keys=True).encode()).hexdigest()[:10]


class ThemeFrames:
    def __init__(self):
        self.q = queue.Queue()
        self.state = {}  # key -> {"status","error","t"}
        self.lock = threading.Lock()
        threading.Thread(target=self._loop, daemon=True, name="theme-frames").start()

    def get(self, opts, enqueue=True):
        o, key = theme_key(opts)
        d = THEME_DIR / key
        meta = core.read_json(d / "meta.json") or {}
        frames = sorted(p.name for p in d.glob("frame*.jpg")) if d.exists() else []
        rh = core.runtime_hash()
        stale = bool(frames) and meta.get("runtime") != rh
        with self.lock:
            st = self.state.get(key, {})
            pending = st.get("status") in ("queued", "rendering")
            if enqueue and (not frames or stale) and not pending and not st.get("error_at_runtime") == rh:
                self.state[key] = {"status": "queued"}
                self.q.put((key, o))
                pending = True
            st = self.state.get(key, {})
        return {"key": key, "opts": o, "frames": [f"/cache/themes/{key}/{f}" for f in frames],
                "status": st.get("status") if pending else ("ready" if frames else st.get("status", "missing")),
                "stale": stale, "error": st.get("error"), "seconds": meta.get("seconds")}

    def _loop(self):
        while True:
            key, o = self.q.get()
            with self.lock:
                self.state[key] = {"status": "rendering"}
            t0 = time.time()
            try:
                self._render(key, o)
                with self.lock:
                    self.state[key] = {"status": "ready"}
            except Exception as e:
                with self.lock:
                    self.state[key] = {"status": "error", "error": str(e)[-600:], "error_at_runtime": core.runtime_hash()}

    def _render(self, key, o):
        from PIL import Image
        d = THEME_DIR / key
        work = d / "project"
        work.mkdir(parents=True, exist_ok=True)
        theme = {"name": o["theme"]}
        for k in ("accent", "bg", "font"):
            if o.get(k):
                theme[k] = o[k]
        vertical = o.get("format") == "vertical"
        spec = {"title": "Theme sample", "format": o.get("format", "landscape"), "theme": theme, "fps": 30,
                "voice": {"voice": "af_heart", "speed": 1.0}, "music": {"mood": "none"},
                "captionStyle": o.get("captionStyle", ""), "captions": True, "progress": True,
                "scenes": json.loads(json.dumps(SAMPLE_SCENES[:3] if vertical else SAMPLE_SCENES))}
        (work / "video.json").write_text(json.dumps(spec, indent=1))
        rh = core.runtime_hash()
        t0 = time.time()
        for args, to in ((("tts", str(work)), 180), (("preview", str(work)), 240)):
            code, out, err = core.run_studio(*args, timeout=to)
            if code != 0:
                raise RuntimeError(f"studio {args[0]} failed: {(err or out)[-500:]}")
        shots = sorted((work / "qa").glob("scene*.png"))
        if not shots:
            raise RuntimeError("preview produced no stills")
        for old in d.glob("frame*.jpg"):
            old.unlink()
        for i, s in enumerate(shots, 1):
            im = Image.open(s).convert("RGB")
            w = 960 if not vertical else 540
            im = im.resize((w, int(im.height * w / im.width)), Image.LANCZOS)
            im.save(d / f"frame{i:02d}.jpg", quality=86)
        issues = (work / "qa" / "layout_issues.txt")
        core.write_json(d / "meta.json", {"runtime": rh, "opts": o, "seconds": round(time.time() - t0, 1),
                                          "issues": issues.read_text()[:2000] if issues.exists() else ""})
        # keep the cache small: drop the audio and render output, keep only the jpg frames + spec
        for sub in ("audio", "render", "qa"):
            shutil.rmtree(work / sub, ignore_errors=True)


DEFAULT_SENTENCE = "Here is the idea in one sentence: small, steady steps downhill will find the bottom of the valley."


class Voices:
    def __init__(self):
        self.lock = threading.Lock()
        self._tts = {}

    def kokoro_voices(self):
        """Every voice in the installed Kokoro voices file."""
        f = core.MODELS / "voices-v1.0.bin"
        if not f.exists():
            return []
        try:
            import numpy as np
            with np.load(str(f)) as z:
                names = sorted(z.files)
        except Exception:
            return []
        lang = {"a": "American English", "b": "British English", "e": "Spanish", "f": "French", "h": "Hindi",
                "i": "Italian", "j": "Japanese", "p": "Portuguese (BR)", "z": "Mandarin"}
        out = []
        for n in names:
            out.append({"id": n, "lang": lang.get(n[0], "Other"), "gender": "female" if n[1:2] == "f" else "male",
                        "english": n[0] in "ab", "name": n.split("_", 1)[-1].capitalize()})
        return out

    def sample(self, voice, speed=1.0, text=None):
        text = (text or DEFAULT_SENTENCE).strip()[:400]
        speed = max(0.5, min(2.0, float(speed)))
        key = hashlib.sha1(json.dumps([voice, round(speed, 2), text]).encode()).hexdigest()[:16]
        f = VOICE_DIR / f"{key}.wav"
        if f.exists():
            return f
        VOICE_DIR.mkdir(parents=True, exist_ok=True)
        studio = _studio_module()
        with self.lock:
            if f.exists():
                return f
            cfg = {"voice": voice, "speed": speed, "engine": "kokoro"}
            tts = self._tts.get("kokoro")
            if tts is None:
                tts = self._tts["kokoro"] = studio.TTS(cfg)  # keeps the loaded Kokoro model in tts._k
            tts.cfg = cfg
            try:
                x = studio.trim(tts.synth(text))
            except SystemExit as e:  # studio.die()
                raise RuntimeError("voice synthesis failed") from e
            tmp = f.with_suffix(".tmp.wav")
            studio.write_wav(tmp, x)
            tmp.replace(f)
        return f

    def preset_sample(self, name, text=None):
        """A named preset rendered the way a video renders it (engine, blend, pauses, fx, mastering), cached. A
        Qwen3-TTS preset falls back to its Kokoro voice when that engine is not installed (the cache key says which)."""
        _studio_module()  # puts the engine on sys.path
        from voice import glue, normalize, qwen_engine, render
        import numpy as np
        text = (text or DEFAULT_SENTENCE).strip()[:400]
        cfg = glue.line_cfg(glue.over({}, name))
        key = hashlib.sha1(json.dumps(["preset-v3", name, cfg, text], sort_keys=True, default=str).encode()).hexdigest()[:16]
        f = VOICE_DIR / f"{key}.wav"
        if f.exists():
            return f
        VOICE_DIR.mkdir(parents=True, exist_ok=True)
        with self.lock:
            if f.exists():
                return f
            clean = normalize.markup(text)[0]
            job = glue.plan({}, text, cfg, [clean])
            try:
                res = render.render_line(job)
            except qwen_engine.QwenUnavailable:
                res = render.render_line(job["fb"])
            x = np.concatenate([c for c, _, _ in res])
            tmp = f.with_suffix(".tmp.wav")
            _studio_module().write_wav(tmp, x)
            tmp.replace(f)
        return f


_studio = None


def _studio_module():
    """The engine module (for TTS). Imported in-process so the Kokoro model stays loaded between samples."""
    global _studio
    if _studio is None:
        if "studio" in sys.modules:
            _studio = sys.modules["studio"]
        elif "__main__" in sys.modules and hasattr(sys.modules["__main__"], "TTS"):
            _studio = sys.modules["__main__"]
        else:
            if str(core.ENGINE) not in sys.path:
                sys.path.insert(0, str(core.ENGINE))
            import importlib
            _studio = importlib.import_module("studio")
    return _studio


# ----------------------------------------------------------------------------- short-style samples (Shorts Factory)
STYLE_DIR = core.CACHE / "styles"


def _style_set(style):
    if isinstance(style.get("sample_set"), dict):
        ok = {k: v for k, v in style["sample_set"].items() if k in ("kind", "room", "time", "world", "shops", "diorama", "weather")}
        if ok.get("kind") in ("town", "room"):
            return ok
    k = (style["id"] + " " + style["name"]).lower()
    if any(w in k for w in ("hustle", "mission", "office", "grind", "ceo")):
        return {"kind": "room", "room": "office", "time": "night"}
    if any(w in k for w in ("diorama", "cozy", "loop")):
        return {"kind": "room", "room": "bedroom", "diorama": True, "time": "dusk"}
    if "toy" in k or "story" in k:
        return {"kind": "town", "time": "morning", "world": "meadow"}
    return {"kind": "town", "time": "golden", "world": "seaside"}


def style_spec(style, look=None):
    """A two-scene vertical sample in the style's own world: real engine output, not a mock. Director styles (duo,
    inkstory, mathshort) bring their own sample spec, built by their own spec builder from its demo / catalogue."""
    if isinstance(style.get("sample"), dict) and style["sample"].get("scenes"):
        return json.loads(json.dumps(style["sample"]))
    line = (style.get("seeds") or [style["name"]])[0]
    words = re.sub(r"\s+", " ", line).split()[:14]
    say = " ".join(words).rstrip(".!?") + "."
    if style.get("scene3d"):
        v1 = {"type": "scene3d", "set": _style_set(style),
              "cast": [{"name": "Rook", "role": "hero", "hair": "spiky", "top": "#d4572a", "accessory": ["sunglasses"]},
                       {"name": "Moss", "body": "round", "hat": "cap", "top": "#3c8db3"}],
              "crowd": {"count": 10} if _style_set(style)["kind"] == "town" else None,
              "shots": [{"shot": "full", "subject": "Rook", "camera": "push", "actions": [{"who": "Rook", "do": "point", "to": "Moss"}]}],
              "stickers": [{"text": style["name"].split("(")[0].strip().upper()[:22], "style": "pop"}]}
        v2 = {"type": "scene3d", "shots": [{"shot": "close", "subject": "Moss", "camera": "snap", "actions": [{"who": "Moss", "do": "react"}]}],
              "stickers": ["!"]}
        for v in (v1, v2):
            if look:
                v["look"] = look
            if v.get("crowd") is None:
                v.pop("crowd", None)
        scenes = [{"say": say, "visual": v1}, {"say": "Nobody else thought that was strange.", "visual": v2}]
        theme = style.get("theme") or "poster"
    else:
        scenes = [{"say": say, "visual": {"type": "title", "kicker": style["family_label"], "title": style["name"], "subtitle": say}}]
        theme = style.get("theme") or "poster"
    return {"title": "Style sample", "format": "vertical", "theme": {"name": theme}, "fps": 30,
            "voice": {"voice": style.get("voice") or "am_puck", "speed": 1.1}, "music": {"mood": "none"},
            "captions": True, "captionStyle": "pop", "progress": False, "scenes": scenes}


class StyleFrames:
    """Lazily renders a vertical still pair per short style through `studio tts` + `studio preview`.

    Why cards used to sit on "rendering sample…": samples are keyed by their spec and stamped with the runtime hash, and
    the runtime is rebuilt all the time (every bundle changes runtime.js), the looks list changes the spec, the worker
    waited for *every* running job before rendering anything, Home never asked for a render, and the page stopped polling
    after a few minutes. Now: a style with no still at all is rendered first and even while a job runs (one ~15 s preview);
    refreshing a stale still waits for an idle moment; the last good still of a style is shown while a new one renders;
    and `prewarm()` queues every style at start-up."""

    def __init__(self, busy=lambda: False):
        self.q = queue.PriorityQueue()
        self.n = 0
        self.state = {}
        self.lock = threading.Lock()
        self.busy = busy
        threading.Thread(target=self._loop, daemon=True, name="style-frames").start()

    @staticmethod
    def key(spec):
        return hashlib.sha1(json.dumps(spec, sort_keys=True).encode()).hexdigest()[:10]

    @staticmethod
    def _index():
        return core.read_json(STYLE_DIR / "index.json", {}) or {}

    def get(self, spec, enqueue=True, style_id=None):
        key = self.key(spec)
        d = STYLE_DIR / key
        meta = core.read_json(d / "meta.json") or {}
        frames = sorted(p.name for p in d.glob("frame*.jpg")) if d.exists() else []
        rh = core.runtime_hash()
        stale = bool(frames) and meta.get("runtime") != rh
        shown_key = key
        if not frames and style_id:  # last good still of this style (its spec or the runtime changed since)
            old = self._index().get(style_id)
            if isinstance(old, str) and re.match(r"^[0-9a-f]{10}$", old) and (STYLE_DIR / old).is_dir():
                of = sorted(p.name for p in (STYLE_DIR / old).glob("frame*.jpg"))
                if of:
                    frames, shown_key, stale = of, old, True
        with self.lock:
            st = self.state.get(key, {})
            pending = st.get("status") in ("queued", "rendering")
            have_own = shown_key == key and bool(frames)
            if enqueue and (not have_own or stale) and not pending and st.get("error_at_runtime") != rh:
                self.state[key] = {"status": "queued"}
                self.n += 1
                self.q.put((1 if frames else 0, self.n, key, spec, style_id, bool(frames)))
                pending = True
            st = self.state.get(key, {})
        return {"key": shown_key, "frames": [f"/cache/styles/{shown_key}/{f}" for f in frames],
                "status": "ready" if frames else (st.get("status") if pending else st.get("status", "missing")),
                "refreshing": bool(frames) and pending, "stale": stale, "error": st.get("error")}

    def prewarm(self, specs):
        """[(style_id, spec)] -> queue every style that has no still of its current spec."""
        for sid, spec in specs:
            try:
                self.get(spec, enqueue=True, style_id=sid)
            except Exception:
                continue

    def _loop(self):
        while True:
            _, _, key, spec, sid, has_old = self.q.get()
            while has_old and self.busy():  # refreshing an existing still never competes with a real job
                time.sleep(3)
            with self.lock:
                self.state[key] = {"status": "rendering"}
            try:
                self._render(key, spec, sid)
                with self.lock:
                    self.state[key] = {"status": "ready"}
            except Exception as e:
                with self.lock:
                    self.state[key] = {"status": "error", "error": str(e)[-600:], "error_at_runtime": core.runtime_hash()}

    def _render(self, key, spec, sid=None):
        from PIL import Image
        d = STYLE_DIR / key
        work = d / "project"
        work.mkdir(parents=True, exist_ok=True)
        (work / "video.json").write_text(json.dumps(spec, indent=1))
        rh = core.runtime_hash()
        t0 = time.time()
        for args, to in ((("tts", str(work)), 180), (("preview", str(work)), 300)):
            code, out, err = core.run_studio(*args, timeout=to)
            if code != 0:
                raise RuntimeError(f"studio {args[0]} failed: {(err or out)[-500:]}")
        shots = sorted((work / "qa").glob("scene*.png"))
        if not shots:
            raise RuntimeError("preview produced no stills")
        for old in d.glob("frame*.jpg"):
            old.unlink()
        for i, s in enumerate(shots[:3], 1):
            im = Image.open(s).convert("RGB")
            im = im.resize((360, int(im.height * 360 / im.width)), Image.LANCZOS)
            im.save(d / f"frame{i:02d}.jpg", quality=84)
        core.write_json(d / "meta.json", {"runtime": rh, "seconds": round(time.time() - t0, 1), "style": sid})
        if sid:
            with self.lock:
                idx = self._index()
                idx[sid] = key
                core.write_json(STYLE_DIR / "index.json", idx)
        for sub in ("audio", "render", "qa"):
            shutil.rmtree(work / sub, ignore_errors=True)
