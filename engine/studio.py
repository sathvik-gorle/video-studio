#!/usr/bin/env python3
"""Video Studio engine (long-form: chaptered, cached, resumable).

  studio doctor                         check dependencies
  studio new <slug> [--format vertical] create a project folder with a starter video.json
  studio transcribe <audio>             voice prompt -> text
  studio images <project> "<query>"     find + download openly licensed photos (with credits)
  studio tts <project>                  narration -> voice.wav + timeline.json (cached per phrase, parallel)
  studio build <project>                write render pages (one per chapter) + render plan
  studio preview <project> [--scenes 1,4] [--chapters 2]   stills + layout checks + contact sheets
  studio render <project> [--workers N] [--chapters 3,4]    frames -> video.mp4 (cached per segment, resumable)
  studio music <project>                synthesize an original music bed (varies per chapter) or none
  studio music list [--mood M] [--json] | preview <track id> | set <project> --track <id|auto|none> | --mood M | --none
  studio mix <project>                  voice + music + video (+chapters metadata) -> out/<title>.mp4
  studio qa <project>                   verify the final file, sampled contact sheets, report
  studio make <project> [--chapters 3,4] tts -> build -> preview -> render -> music -> mix -> qa
  studio status <project> [--json]      what is cached / stale per chapter
  studio learn show [--json] | add "note" [--niche x]
Long commands accept --progress-json (prints `[[progress]] {"stage","pct","msg"}` lines).
A <project> is a folder name under ~/VideoStudio/projects or a path.
Extensions: every engine/ext/*.py with a `register(subparsers)` adds its own subcommands.
"""
import argparse, hashlib, json, math, os, re, shutil, subprocess, sys, time, wave
from pathlib import Path

# Apps started from Finder get a bare PATH (/usr/bin:/bin:…): add the usual per-user and Homebrew tool folders so the
# `claude` CLI, ffmpeg, node, ollama and uv are found the same way as from a terminal. Existing entries keep priority.
def _widen_path():
    have = os.environ.get("PATH", "").split(os.pathsep)
    extra = [str(Path.home() / ".local" / "bin"), str(Path.home() / ".claude" / "local"), "/opt/homebrew/bin", "/usr/local/bin"]
    more = [d for d in extra if d not in have and os.path.isdir(d)]
    if more:
        os.environ["PATH"] = os.pathsep.join([x for x in have if x] + more)


_widen_path()

HOME = Path(os.environ.get("STUDIO_HOME", Path.home() / "VideoStudio")).expanduser()
PROJECTS = HOME / "projects"
MODELS = HOME / "models"
ENGINE = Path(__file__).resolve().parent
RUNTIME = Path(os.environ.get("STUDIO_RUNTIME") or ENGINE / "runtime")
FORMATS = {"landscape": (1920, 1080), "vertical": (1080, 1920), "square": (1080, 1080)}
THEMES = {  # fallback only when engine/runtime/catalog.json is missing (the catalog is the source of truth)
    "midnight": {"bg": "mesh"}, "finance": {"bg": "grid"}, "paper": {"bg": "paper"},
    "chalk": {"bg": "paper"}, "neon": {"bg": "mesh"}, "clean": {"bg": "grid"},
    "sport": {"bg": "stripes"}, "space": {"bg": "stars"},
}
SR = 24000
MSR = 44100
RENDER_SALT = "core-render-5"   # bump to invalidate every cached render unit
UNIT_SECONDS = 10               # render cache/resume granularity (seconds of video per unit)
# top-level spec keys that never change a rendered frame (excluded from render cache keys)
NONVISUAL = {"chapters", "scenes", "voice", "music", "pronounce", "targetSeconds", "thumbnailAt", "gapComma", "gapSentence",
             "sceneTail", "chapterPause", "preset", "mode", "notes", "description", "tags", "sources", "encoder", "_resolved",
             "_chapters", "_paged", "minutes", "pacing", "density", "visual_bias", "extra_instructions",
             "audio", "audioProfile", "_audio", "leadIn", "sceneHead"}
_PROG = {"on": False, "base": 0.0, "span": 100.0}


# ----------------------------------------------------------------------------- basics
def log(*a):
    print("[studio]", *a, flush=True)


def die(msg):
    print("[studio] ERROR:", msg, file=sys.stderr, flush=True)
    if _PROG["on"]:
        print("[[error]] " + json.dumps({"msg": str(msg)[:2000]}), flush=True)
    sys.exit(1)


def progress(stage, frac, msg=""):
    """Emit a `[[progress]]` line (only with --progress-json). frac is 0..1 within the current stage window."""
    if not _PROG["on"]:
        return
    pct = _PROG["base"] + _PROG["span"] * max(0.0, min(1.0, frac))
    print("[[progress]] " + json.dumps({"stage": stage, "pct": round(pct, 1), "msg": msg}), flush=True)


def _window(base, span):
    _PROG["base"], _PROG["span"] = base, span


def proj_dir(p):
    q = Path(p).expanduser()
    if q.exists():
        return q.resolve()
    q2 = PROJECTS / p
    if q2.exists():
        return q2
    die(f"project not found: {p}")


def load_spec(pd):
    """The raw video.json (no prefs applied, chapters not flattened). Use resolve_spec() for the engine view."""
    f = Path(pd) / "video.json"
    if not f.exists():
        die(f"{f} missing")
    try:
        return json.loads(f.read_text())
    except json.JSONDecodeError as e:
        die(f"video.json is not valid JSON: {e}")


def run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if r.returncode != 0:
        line = re.sub(r"Bearer \S+", "Bearer ***", " ".join(map(str, cmd)))
        die(f"command failed: {line[:300]}\n{r.stderr[-2000:]}")
    return r


def have(x):
    return shutil.which(x) is not None


def H(*parts):
    return hashlib.sha1(json.dumps(parts, sort_keys=True, default=str, separators=(",", ":")).encode()).hexdigest()[:20]


def read_json(p, default=None):
    try:
        return json.loads(Path(p).read_text())
    except Exception:
        return default


def write_json(p, obj, indent=None):
    p = Path(p)
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps(obj, indent=indent))
    os.replace(tmp, p)


def fmt_ts(x):
    x = int(round(x))
    return f"{x // 3600}:{x % 3600 // 60:02d}:{x % 60:02d}" if x >= 3600 else f"{x // 60:02d}:{x % 60:02d}"


# ----------------------------------------------------------------------------- prefs + spec resolution
def load_prefs():
    p = read_json(HOME / "prefs.json", {})
    return p if isinstance(p, dict) else {}


def _pref_defaults(spec):
    p = load_prefs()
    d = {k: v for k, v in (p.get("defaults") or {}).items() if v not in (None, "")}
    mode = spec.get("preset") or spec.get("mode")
    if mode:
        d.update({k: v for k, v in ((p.get("presets") or {}).get(mode) or {}).items() if v not in (None, "")})
    return d


def _load_chapter_file(pd, c, k):
    f = Path(c["file"]).expanduser()
    f = f if f.is_absolute() else pd / f
    if not f.exists():
        die(f"chapter {k + 1} file not found: {f}")
    try:
        d = json.loads(f.read_text())
    except json.JSONDecodeError as e:
        die(f"chapter file {f} is not valid JSON: {e}")
    if isinstance(d, list):
        return c.get("title"), d
    return c.get("title") or d.get("title"), d.get("scenes") or []


# ----------------------------------------------------------------------------- script trust
# Whether a spec may run code (html `js` in the runtime, raw Manim `code` in prebuild) is NEVER read from the spec.
# It comes only from the CLI (`--allow-scripts`) or a `.studio-trust` marker written by `studio trust`, which holds
# the sha256 of video.json + its chapter files and is void as soon as any of them changes.
TRUST_FILE = ".studio-trust"  # legacy in-project marker: forgeable, so always ignored (warned about)
_TRUST = {"flag": False, "unsandboxed": False}  # set only by main() from CLI flags


def _trust_dir():
    return Path(os.path.abspath(HOME / ".trust")).resolve()


def _trust_store_ok(pd):
    """The store must not live inside the project (e.g. via a STUDIO_HOME pointing into it)."""
    d, pdr = _trust_dir(), Path(pd).resolve()
    return not (d == pdr or pdr in d.parents)


def _private_ok(f):
    st = os.lstat(f)
    import stat as _st
    return _st.S_ISREG(st.st_mode) and st.st_uid == os.getuid() and not (st.st_mode & 0o077)


def _trust_key(create=False):
    d = _trust_dir()
    kf = d / "key"
    if not kf.exists() and not kf.is_symlink():
        if not create:
            return None
        d.mkdir(parents=True, exist_ok=True, mode=0o700); os.chmod(d, 0o700)
        fd = os.open(kf, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600)
        with os.fdopen(fd, "w") as fh:
            fh.write(os.urandom(32).hex())
    if not _private_ok(kf):
        log(f"warning: {kf} is not a private regular file owned by you — trust disabled")
        return None
    return bytes.fromhex(kf.read_text().strip())


def _trust_db():
    f = _trust_dir() / "trust.json"
    if not f.exists() or not _private_ok(f):
        return {}
    return read_json(f, {}) or {}


def _trust_db_write(db):
    d = _trust_dir(); d.mkdir(parents=True, exist_ok=True, mode=0o700); os.chmod(d, 0o700)
    tmp = d / f"trust.{os.getpid()}.tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(fd, "w") as fh:
        json.dump(db, fh, indent=1)
    os.replace(tmp, d / "trust.json")


def _trust_mac(key, pd, digest=None):
    import hmac
    digest = digest or spec_digest(pd)
    return hmac.new(key, f"{Path(pd).resolve()}\0{digest}".encode(), hashlib.sha256).hexdigest()


def spec_digest(pd):
    pd = Path(pd)
    h = hashlib.sha256()
    vf = pd / "video.json"
    data = vf.read_bytes() if vf.exists() else b""
    h.update(b"video.json\0" + data + b"\0")
    try:
        raw = json.loads(data or b"{}")
    except json.JSONDecodeError:
        raw = {}
    for k, c in enumerate(raw.get("chapters") or []):
        if isinstance(c, dict) and c.get("file"):
            f = Path(c["file"]).expanduser()
            f = f if f.is_absolute() else pd / f
            h.update(f"chapter{k}:{c['file']}\0".encode() + (f.read_bytes() if f.exists() else b"<missing>") + b"\0")
    return h.hexdigest()


def spec_scripts(spec):
    """{'js': n html scenes with js, 'code': n manim scenes with raw code} in a resolved spec."""
    n = {"js": 0, "code": 0}
    for sc in spec.get("scenes") or []:
        v = sc.get("visual") or {}
        if not isinstance(v, dict):
            continue
        if v.get("js"):
            n["js"] += 1
        if v.get("code") and v.get("type") == "manim":  # a `code` visual's code is text shown on screen, not run
            n["code"] += 1
    return n


def trust_state(pd):
    """Trust lives outside every project: ~/VideoStudio/.trust/trust.json maps the resolved project path to an
    HMAC (per-user secret in .trust/key) of the spec digest. Files inside the project can't forge it."""
    import hmac
    pd = Path(pd)
    if (pd / TRUST_FILE).exists() or (pd / TRUST_FILE).is_symlink():
        log(f"warning: ignoring {pd / TRUST_FILE} — trust is never read from inside a project (use `studio trust`)")
    if not _trust_store_ok(pd):
        log("warning: trust store would be inside the project (STUDIO_HOME?) — treating project as untrusted")
        return {"trusted": False, "marker": False, "stale": False}
    ent = _trust_db().get(str(pd.resolve()))
    if not ent:
        return {"trusted": False, "marker": False, "stale": False}
    key = _trust_key()
    ok = bool(key) and hmac.compare_digest(str(ent), _trust_mac(key, pd))
    return {"trusted": ok, "marker": True, "stale": not ok}


def scripts_allowed(pd):
    return bool(_TRUST["flag"]) or trust_state(pd)["trusted"]


def sandbox_available():
    """Same condition manim_clip uses to wrap raw code in an OS sandbox."""
    try:
        if str(ENGINE) not in sys.path:
            sys.path.insert(0, str(ENGINE))
        from ext import manim_clip
        return manim_clip._sandbox_argv(["true"], str(Path.cwd())) != ["true"]
    except Exception:
        return sys.platform == "darwin" and Path("/usr/bin/sandbox-exec").exists()


def _has_tty():
    """A person at a terminal: stdin and stderr are TTYs and no agent marker is set."""
    try:
        return not os.environ.get("STUDIO_AGENT") and sys.stdin.isatty() and sys.stderr.isatty()
    except (AttributeError, ValueError):
        return False


def cmd_trust(pd, on=True, yes=False):
    """Never call this from automation (`studio auto`, the app): it is the user's decision."""
    if not _trust_store_ok(pd):
        die("refusing: the trust store would be inside the project (check STUDIO_HOME)")
    if on and not _has_tty():
        die("refusing: trusting a project is done by a person at a terminal — run `studio trust` yourself (--yes only skips the question)")
    db, k = _trust_db(), str(Path(pd).resolve())
    if not on:
        if db.pop(k, None) is not None:
            _trust_db_write(db)
        log("untrusted:", pd.name, "(scripts will not run)"); return
    d0 = spec_digest(pd)          # the content the user is shown; trust is bound to exactly this digest
    n = spec_scripts(resolve_spec(pd))
    if spec_digest(pd) != d0:
        die("the spec changed while it was being read; run `studio trust` again")
    print(f"{pd.name}: {n['js']} html scene(s) with custom js, {n['code']} manim scene(s) with raw Python code")
    if n["code"] and not sandbox_available():
        print("  note: no OS sandbox here — raw manim code still needs --allow-scripts-unsandboxed at build time")
    if not yes:
        if input("Let this spec run its scripts? [y/N] ").strip().lower() not in ("y", "yes"):
            log("not trusted"); return
    if spec_digest(pd) != d0:
        die("the spec changed while you were deciding; nothing was trusted. Run `studio trust` again")
    db[k] = _trust_mac(_trust_key(create=True), pd, d0)
    _trust_db_write(db)
    log(f"trusted {pd.name}: scripts run until video.json or a chapter file changes")


def grant_trust(pd, digest):
    """The app's review-and-confirm path (Review and allow scripts): trust exactly the spec digest the user was shown.
    Refused under STUDIO_AGENT (agents/automation never trust) and when the spec changed since the review."""
    if os.environ.get("STUDIO_AGENT"):
        raise PermissionError("refused: an agent or automation can't allow scripts")
    if not _trust_store_ok(pd):
        raise PermissionError("the trust store would be inside the project")
    if spec_digest(pd) != digest:
        raise ValueError("the spec changed after it was reviewed")
    key = _trust_key(create=True)
    if not key:
        raise PermissionError("the trust store isn't private to you")
    db = _trust_db()
    db[str(Path(pd).resolve())] = _trust_mac(key, pd, digest)
    _trust_db_write(db)
    return trust_state(pd)["trusted"]


def resolve_spec(pd, spec=None):
    """Engine view of a spec: prefs.json defaults applied where the spec is silent, chapters flattened into
    `scenes` (each scene gets `chapter` and `_ch`), `_chapters` = [{title, first, count}], `_paged` = rendered per chapter."""
    raw = spec if spec is not None else load_spec(pd)
    if raw.get("_resolved"):
        return raw
    s = json.loads(json.dumps(raw))
    import audio_profiles
    audio_profiles.apply(s)  # "audio": "ps2cutscene" etc.: the profile's voice/pacing/music/sfx where the spec is silent
    d = _pref_defaults(s)
    if "theme" not in s and d.get("theme"):
        s["theme"] = d["theme"]
    v = s.get("voice")
    v = {} if v is None else ({"voice": v} if isinstance(v, str) else dict(v))
    if "voice" not in v and d.get("voice"):
        v["voice"] = d["voice"]
    if "speed" not in v and d.get("speed"):
        v["speed"] = d["speed"]
    s["voice"] = v
    if "music" not in s and "music" in d:
        s["music"] = d["music"]
    if isinstance(s.get("music"), str) and d.get("music_volume") is not None:
        s["music"] = {"mood": s["music"], "volume": d["music_volume"]}
    for k in ("captions", "captionStyle", "format", "fps", "transition", "progress", "brand", "captionWords"):
        if k not in s and k in d:
            s[k] = d[k]
    if "targetSeconds" not in s and d.get("minutes") and (s.get("preset") or s.get("mode")):
        s["targetSeconds"] = int(float(d["minutes"]) * 60)
    groups = []
    if s.get("chapters"):
        if s.get("scenes"):
            groups.append((s.get("introTitle", "Intro"), s["scenes"]))
        for k, c in enumerate(s["chapters"]):
            if isinstance(c, dict) and c.get("file"):
                title, scenes = _load_chapter_file(pd, c, k)
            else:
                title, scenes = c.get("title"), c.get("scenes") or []
            groups.append((title or f"Chapter {k + 1}", scenes))
        s["_paged"] = True
        del s["chapters"]
    else:  # flat spec: chapters for metadata come from scene `chapter` labels (carry forward)
        cur, buf = None, []
        for sc in s.get("scenes") or []:
            lab = sc.get("chapter") or cur
            if buf and lab != cur:
                groups.append((cur or "Intro", buf)); buf = []
            cur = lab
            buf.append(sc)
        if buf:
            groups.append((cur or s.get("title") or "Video", buf))
        s["_paged"] = False
    out, meta = [], []
    for title, scenes in groups:
        if not scenes:
            log(f"  warning: chapter '{title}' has no scenes; skipped")
            continue
        first = len(out)
        for sc in scenes:
            sc = dict(sc)
            if s["_paged"]:
                sc.setdefault("chapter", title)
            sc["_ch"] = len(meta)
            out.append(sc)
        meta.append({"title": str(title), "first": first, "count": len(scenes)})
    if not out:
        die("video.json has no scenes")
    s["scenes"], s["_chapters"], s["_resolved"] = out, meta, True
    return s


def voice_cfg(spec):
    v = spec.get("voice", {})
    d = dict(v) if isinstance(v, dict) else {"voice": v}
    if d.get("preset") or d.get("voice") in _vglue().presets.PRESETS:  # named preset -> its voice settings
        d = _vglue().over({}, d)
    return d


def _vglue():
    """engine/voice (v2: whole-line Kokoro synthesis with model timings, normaliser, lexicon, presets, mastering)."""
    from voice import glue
    return glue


# ----------------------------------------------------------------------------- text utils
def split_phrases(text):
    """Sentences, then long sentences split at , ; : — so captions/reveals have fine beats."""
    text = re.sub(r"\s+", " ", (text or "").strip())
    if not text:
        return []
    sents = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"'“(])", text)
    out = []
    for s in sents:
        words = s.split()
        if len(words) <= 16:
            out.append((s, True))
            continue
        parts = re.split(r"(?<=[,;:—–])\s+", s)
        buf = ""
        for i, p in enumerate(parts):
            cand = (buf + " " + p).strip()
            if buf and len(buf.split()) >= 5 and len(cand.split()) > 14:
                out.append((buf, False))
                buf = p
            else:
                buf = cand
        if buf:
            out.append((buf, True))
    return out  # (text, ends_sentence)


def norm(s):
    return re.sub(r"[^a-z0-9%$ ]+", "", s.lower().replace("-", " "))


def find_cues(obj, acc):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == "cue" and isinstance(v, str):
                acc.add(v)
            elif k == "cues" and isinstance(v, list) and all(isinstance(x, str) for x in v):  # e.g. manim template args.cues
                acc.update(v)
            else:
                find_cues(v, acc)
    elif isinstance(obj, list):
        for v in obj:
            find_cues(v, acc)
    return acc


# ----------------------------------------------------------------------------- TTS backends
class TTS:
    def __init__(self, cfg, quiet=False, threads=None):
        self.cfg = cfg or {}
        self.threads = threads
        self.engine = os.environ.get("STUDIO_TTS") or self.cfg.get("engine") or "auto"
        if self.engine == "auto":
            if os.environ.get("ELEVENLABS_API_KEY") and self.cfg.get("premium", True):
                self.engine = "elevenlabs"
            elif (MODELS / "kokoro-v1.0.onnx").exists() or (Path(os.environ.get("KOKORO_DIR", "")) / "kokoro-v1.0.onnx").exists():
                self.engine = "kokoro"
            elif os.environ.get("OPENAI_API_KEY"):
                self.engine = "openai"
            elif have("say"):
                self.engine = "say"
            elif have("espeak-ng") or have("espeak"):
                self.engine = "espeak"
            else:
                die("no TTS available: run the installer (Kokoro), or set ELEVENLABS_API_KEY / OPENAI_API_KEY")
        self._k = None
        if not quiet:
            log("voice engine:", self.engine)

    def key(self):
        return json.dumps([self.engine, self.cfg.get("voice"), self.cfg.get("speed", 1.0), self.cfg.get("style")], sort_keys=True)

    def _kokoro(self):
        if self._k is None:
            from kokoro_onnx import Kokoro
            d = Path(os.environ.get("KOKORO_DIR", MODELS))
            if self.threads:
                import onnxruntime as rt
                so = rt.SessionOptions(); so.intra_op_num_threads = int(self.threads); so.inter_op_num_threads = 1
                sess = rt.InferenceSession(str(d / "kokoro-v1.0.onnx"), so, providers=["CPUExecutionProvider"])
                self._k = Kokoro.from_session(sess, str(d / "voices-v1.0.bin"))
            else:
                self._k = Kokoro(str(d / "kokoro-v1.0.onnx"), str(d / "voices-v1.0.bin"))
        return self._k

    def synth(self, text, prev="", nxt=""):
        import numpy as np
        e = self.engine
        if e == "kokoro":
            k = self._kokoro()
            voice = self.cfg.get("voice") or "am_michael"
            if "+" in voice:  # blend e.g. "am_michael+am_fenrir"
                a, b = voice.split("+", 1)
                voice = k.get_voice_style(a) * 0.5 + k.get_voice_style(b) * 0.5
            lang = "en-gb" if str(self.cfg.get("voice", "")).startswith("b") else "en-us"
            s, sr = k.create(text, voice=voice, speed=float(self.cfg.get("speed", 1.0)), lang=lang)
            return resample(np.asarray(s, dtype=np.float32), sr)
        if e == "elevenlabs":
            import urllib.request
            vid = self.cfg.get("voice_id") or os.environ.get("ELEVENLABS_VOICE_ID") or "JBFqnCBsd6RMkjVDRZzb"
            body = {"text": text, "model_id": self.cfg.get("model", "eleven_multilingual_v2"), "previous_text": prev, "next_text": nxt,
                    "voice_settings": {"stability": 0.45, "similarity_boost": 0.8, "style": 0.25, "use_speaker_boost": True}}
            req = urllib.request.Request(f"https://api.elevenlabs.io/v1/text-to-speech/{vid}?output_format=pcm_24000",
                                         data=json.dumps(body).encode(), headers={"xi-api-key": os.environ["ELEVENLABS_API_KEY"], "Content-Type": "application/json"})
            raw = urllib.request.urlopen(req, timeout=120).read()
            return np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768
        if e == "openai":
            import urllib.request
            body = {"model": self.cfg.get("model", "gpt-4o-mini-tts"), "voice": self.cfg.get("voice", "ash"), "input": text, "response_format": "pcm",
                    "instructions": self.cfg.get("style", "Clear, warm, confident explainer narrator. Natural pace, light energy.")}
            req = urllib.request.Request("https://api.openai.com/v1/audio/speech", data=json.dumps(body).encode(),
                                         headers={"Authorization": "Bearer " + os.environ["OPENAI_API_KEY"], "Content-Type": "application/json"})
            raw = urllib.request.urlopen(req, timeout=120).read()
            return np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768
        if e in ("say", "espeak"):
            import tempfile
            with tempfile.TemporaryDirectory() as td:
                out = Path(td) / "o.wav"
                if e == "say":
                    v = self.cfg.get("voice") if self.cfg.get("voice") and "_" not in self.cfg.get("voice") else "Samantha"
                    run(["say", "-v", v, "-r", str(int(185 * float(self.cfg.get("speed", 1.0)))), "-o", str(Path(td) / "o.aiff"), text])
                    run(["ffmpeg", "-y", "-i", str(Path(td) / "o.aiff"), "-ar", str(SR), "-ac", "1", str(out)])
                else:
                    exe = "espeak-ng" if have("espeak-ng") else "espeak"
                    run([exe, "-s", "165", "-w", str(Path(td) / "e.wav"), text])
                    run(["ffmpeg", "-y", "-i", str(Path(td) / "e.wav"), "-ar", str(SR), "-ac", "1", str(out)])
                return read_wav(out)
        die(f"unknown TTS engine {e}")


def resample(x, sr):
    if sr == SR:
        return x
    from voice.dsp import resample as poly  # polyphase sinc (was linear interpolation: aliasing, dull highs)
    return poly(x, sr, SR)


def read_wav(p, sr_out=SR, mono=True):
    import numpy as np
    with wave.open(str(p)) as w:
        sr, ch, n = w.getframerate(), w.getnchannels(), w.getnframes()
        a = np.frombuffer(w.readframes(n), dtype="<i2").astype(np.float32) / 32768
    if ch > 1:
        a = a.reshape(-1, ch)
        if mono:
            a = a.mean(1)
    return resample(a, sr) if (mono and sr_out == SR) else a


def write_wav(p, x, sr=SR):
    import numpy as np
    x = np.clip(x, -1, 1)
    with wave.open(str(p), "wb") as w:
        w.setnchannels(1 if x.ndim == 1 else x.shape[1]); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((x * 32767).astype("<i2").tobytes())


def trim(x, thr=0.012, keep=0.03):
    import numpy as np
    idx = np.where(np.abs(x) > thr)[0]
    if len(idx) == 0:
        return x[:int(0.1 * SR)]
    k = int(keep * SR)
    return x[max(0, idx[0] - k): min(len(x), idx[-1] + k)]


# ----------------------------------------------------------------------------- tts
def _voice_over(cfg, v):
    """cfg updated by a voice override: "am_puck" or {"voice":…, "speed":…, "style":…, "engine":…}."""
    return _vglue().over(cfg, v)  # also accepts preset names ("duo-host") and pitch/pause/energy/fx/emote keys


def scene_lines(spec, sc, base):
    """[(who, text, cfg)] spoken in a scene: `lines` (multi-voice, cast lookup) or `say` (scene `voice` override)."""
    if sc.get("lines"):
        cast = spec.get("cast") or {}
        out = []
        for ln in sc["lines"]:
            if not isinstance(ln, dict) or not str(ln.get("say", "")).strip():
                continue
            who = ln.get("who")
            cfg = _voice_over(_voice_over(base, sc.get("voice")), cast.get(who) if who is not None else None)
            cfg = _voice_over(cfg, {k: ln[k] for k in ("voice", "speed", "style", "emote", "pitch", "lead") if k in ln})
            out.append((who, str(ln["say"]), cfg))
        return out
    return [(None, sc.get("say", ""), _voice_over(base, sc.get("voice")))] if sc.get("say") else []


def tts_plan(spec, quiet=True):
    """Phrases per scene with their cache keys (cheap: no synthesis). Cache keys are per phrase and include the
    voice settings, so default-voice phrases keep their keys and each cast voice caches separately."""
    base = voice_cfg(spec)
    tts = TTS(base, quiet=True) if _vglue().is_silent(base) else TTS(base, quiet=quiet)
    if _vglue().is_silent(base):  # "voice": "none": no narration; scenes use their own timing / reading time
        tts.engine = "none"
        if not quiet:
            log("voice: none (silent; scene timing from the spec or reading time)")
    keys = {}

    def vkey(cfg):
        j = json.dumps(cfg, sort_keys=True)
        if j not in keys:
            keys[j] = tts.key() if cfg == base else TTS(cfg, quiet=True).key()
        return keys[j]
    pron = spec.get("pronounce", {})
    vg = _vglue()
    per, silent = [], []
    for sc in spec["scenes"]:
        ph = []
        for li, (who, text, cfg) in enumerate(scene_lines(spec, sc, base)):
            if vg.is_silent(cfg):  # silent voice: nothing to synthesise (cmd_tts gives the scene reading time)
                silent.append([len(per), vg.reading_secs(text)])
                continue
            if vg.use_v2(cfg):  # v2: the whole line is one synthesis job; its caption phrases are cut from it
                from voice.normalize import markup
                phr = split_phrases(markup(text)[0])
                if phr:
                    job = vg.plan(spec, text, cfg, [t for t, _ in phr])
                    ph += [(t, e, who, li if sc.get("lines") else None, cfg, job, i) for i, (t, e) in enumerate(phr)]
                continue
            ph += [(t, e, who, li if sc.get("lines") else None, cfg, None, 0) for t, e in split_phrases(text)]
        per.append(ph)
    if silent:  # reading times decide silent scenes' durations, so they belong in the timeline key
        k0 = tts.key
        tts.key = lambda: json.dumps([k0(), silent])
    flat = [p for ph in per for p in ph]
    plan, k = [], 0
    for ph in per:
        row = []
        for ptext, endsent, who, li, cfg, job, pi in ph:
            say = ptext
            for a, b in pron.items():
                say = re.sub(r"\b" + re.escape(a) + r"\b", b, say)
            prev = flat[k - 1][0] if k > 0 else ""
            nxt = flat[k + 1][0] if k + 1 < len(flat) else ""
            k += 1
            item = {"text": ptext, "end": endsent, "say": say, "prev": prev, "next": nxt,
                    "h": job["phrases"][pi] if job else hashlib.sha1((vkey(cfg) + "|" + say).encode()).hexdigest()[:16]}
            if job:
                item["job"] = job
            if cfg != base:
                item["cfg"] = cfg
            if li is not None:
                item["who"], item["line"] = who, li
            row.append(item)
        plan.append(row)
    return tts, plan


_TW = {}


def _tts_init(cfg, threads):
    if os.environ.get("STUDIO_LOW_POWER") == "1":
        be_gentle()
    _TW["t"] = TTS(cfg, quiet=True, threads=threads)
    _TW["threads"] = threads


def _tts_for(cfg):
    """A TTS for this phrase's voice; Kokoro voices share one loaded model per process."""
    base = _TW["t"]
    if not cfg:
        return base
    j = json.dumps(cfg, sort_keys=True)
    if j not in _TW:
        t = TTS(cfg, quiet=True, threads=_TW.get("threads"))
        if t.engine == "kokoro" and base.engine == "kokoro":
            t._k = base._kokoro()
        _TW[j] = t
    return _TW[j]


def _tts_job(job):
    h, say, prev, nxt, cfg = job
    return h, trim(_tts_for(cfg).synth(say, prev, nxt))


def synth_missing(pd, tts, plan, jobs=None):
    """Synthesize every phrase not yet in audio/cache (parallel processes for Kokoro, threads for APIs)."""
    cache = pd / "audio" / "cache"; cache.mkdir(parents=True, exist_ok=True)
    v2 = [p["job"] for row in plan for p in row if p.get("job")]
    n2 = _vglue().synth_jobs(cache, v2, write_wav, progress=lambda f, m: progress("tts", f * 0.95, m), log=log,
                             workers=jobs, low_power=low_power()) if v2 else 0
    seen, missing = set(), []
    for row in plan:
        for p in row:
            if not p.get("job") and p["h"] not in seen and not (cache / f"{p['h']}.wav").exists():
                seen.add(p["h"]); missing.append((p["h"], p["say"], p["prev"], p["next"], p.get("cfg")))
    if not missing:
        return n2
    total, done, t0 = len(missing), 0, time.time()
    log(f"synthesizing {total} new phrases…")

    def save(h, a):
        tmp = cache / f"{h}.part.wav"
        write_wav(tmp, a); os.replace(tmp, cache / f"{h}.wav")

    def tick():
        if done % 5 == 0 or done == total:
            progress("tts", done / total, f"voice {done}/{total} phrases")
    if tts.engine == "kokoro" and total >= 6:
        import multiprocessing as mp
        P = jobs or max(1, min(default_workers("tts"), total))
        with mp.get_context("spawn").Pool(P, initializer=_tts_init, initargs=(tts.cfg, 2)) as pool:
            for h, a in pool.imap_unordered(_tts_job, missing, chunksize=1):
                save(h, a); done += 1; tick()
    elif tts.engine in ("elevenlabs", "openai") and total > 1:
        from concurrent.futures import ThreadPoolExecutor
        _TW.setdefault("t", tts)
        for j in {json.dumps(m[4], sort_keys=True) for m in missing if m[4]}:
            _tts_for(json.loads(j))  # build per-voice clients before threading
        with ThreadPoolExecutor(jobs or 4) as ex:
            for h, a in ex.map(lambda j: (j[0], trim(_tts_for(j[4]).synth(j[1], j[2], j[3]))), missing):
                save(h, a); done += 1; tick()
    else:
        _TW["t"], _TW["threads"] = tts, None
        for j in missing:
            save(j[0], trim(_tts_for(j[4]).synth(j[1], j[2], j[3]))); done += 1; tick()
    log(f"  {total} phrases in {time.time() - t0:.0f}s")
    return total + n2


def _cache_index(cache, keys):
    """{hash: [n_samples, peak(, lead, tail, joined)]} for cached phrase wavs, persisted so long scripts don't re-read
    every file. v2 clips add lead/tail (silence around the words, s) and joined (cut from the same line as the next)."""
    import numpy as np
    idxf = cache / "index.json"
    idx = read_json(idxf, {}) or {}
    dirty = False
    for h in keys:
        if h not in idx:
            a = read_wav(cache / f"{h}.wav")
            idx[h] = [int(len(a)), float(np.abs(a).max()) if len(a) else 0.0]
            m = _vglue().meta(cache, h)
            if m:
                idx[h] += [m["lead"], m["tail"], bool(m["joined"])]
            dirty = True
    if dirty:
        write_json(idxf, idx)
    return idx


def word_timing_mode(spec):
    """'whisper' = per-word times from mlx-whisper alignment of each cached phrase (cached per phrase);
    'estimate' = spread by word length. Default: whisper for vertical shorts when mlx_whisper is installed."""
    m = spec.get("wordTiming")
    if m in ("whisper", "estimate"):
        return m
    if spec.get("format") == "vertical":
        try:
            import importlib.util
            return "whisper" if importlib.util.find_spec("mlx_whisper") else "estimate"
        except Exception:
            return "estimate"
    return "estimate"


def _toks(text):
    return [re.sub(r"[^a-z0-9%$]+", "", w.lower()) for w in text.split()]


def align_words(cache, plan, dry=False):
    """{phrase hash: [[s, e], …] per word of the phrase's display text} via whisper word timestamps on each cached
    phrase clip. Results are cached as audio/cache/<hash>.words.json. Unmatched words are interpolated."""
    import difflib
    out, todo = {}, []
    for row in plan:
        for p in row:
            f = cache / f"{p['h']}.words.json"
            if f.exists():
                out[p["h"]] = (read_json(f, []), p["text"])
            elif p["h"] not in {t[0]["h"] for t in todo}:
                todo.append((p, f))
    if todo and not dry:
        import mlx_whisper
        t0 = time.time()
        for k, (p, f) in enumerate(todo):
            r = mlx_whisper.transcribe(str(cache / f"{p['h']}.wav"), path_or_hf_repo=os.environ.get("STUDIO_WHISPER", "mlx-community/whisper-large-v3-turbo"),
                                       word_timestamps=True, language="en", initial_prompt=p["say"], condition_on_previous_text=False)
            ws = [[re.sub(r"[^a-z0-9%$]+", "", w["word"].lower()), float(w["start"]), float(w["end"])] for sg in r.get("segments", []) for w in sg.get("words", [])]
            write_json(f, ws)
            out[p["h"]] = (ws, p["text"])
            if k % 5 == 4:
                progress("tts", 0.9, f"word timing {k + 1}/{len(todo)}")
        log(f"  word timing: aligned {len(todo)} phrases in {time.time() - t0:.0f}s")
    res = {}
    for h, (ws, text) in out.items():
        toks = _toks(text)
        times = [None] * len(toks)
        sm = difflib.SequenceMatcher(a=toks, b=[w[0] for w in ws], autojunk=False)
        for a, b, n in sm.get_matching_blocks():
            for k in range(n):
                times[a + k] = [ws[b + k][1], ws[b + k][2]]
        if not any(times):
            continue
        res[h] = times
    return res


def _tl_key(spec, tts, plan):
    fmt = spec.get("format", "landscape")
    return H(tts.key(), [[p["h"] for p in row] for row in plan],
             [[sc.get("min"), sc.get("dur"), sc.get("pause") if sc.get("hold") is None else [sc.get("pause"), sc.get("hold")], sorted(find_cues(sc.get("visual", {}), set())), sc.get("id"), sc.get("_ch")] for sc in spec["scenes"]],
             float(spec.get("gapComma", 0.10)), float(spec.get("gapSentence", 0.24)), float(spec.get("sceneTail", 0.45)),
             float(spec.get("chapterPause", 0.6)) if spec.get("_paged") else 0.0, int(spec.get("fps", 30)),
             int(spec.get("captionWords", 4 if fmt == "vertical" else 7)), spec["_chapters"], spec.get("_paged"), spec.get("endTail"), word_timing_mode(spec), "tl-4",
             *([spec.get("leadIn"), spec.get("sceneHead")] if spec.get("leadIn") is not None or spec.get("sceneHead") is not None else []),
             *([[[[p.get("who"), p.get("line")] for p in row] for row in plan], float(spec.get("turnGap", 0.12))] if any("line" in p for row in plan for p in row) else []))


def cmd_tts(pd, spec=None, jobs=None, dry=False):
    """Narration -> audio/voice.wav + timeline.json. Phrases are cached by (voice settings, text); only new ones are
    synthesized (in parallel). dry=True computes the timeline from the cache without writing (None if phrases are missing)."""
    spec = resolve_spec(pd, spec)
    tts, plan = tts_plan(spec, quiet=dry)
    if dry:
        if any(not (pd / "audio" / "cache" / f"{p['h']}.wav").exists() for row in plan for p in row):
            return None
    else:
        progress("tts", 0, "planning narration")
        synth_missing(pd, tts, plan, jobs)
    cache = pd / "audio" / "cache"
    idx = _cache_index(cache, {p["h"] for row in plan for p in row})
    fmt = spec.get("format", "landscape")
    fps = int(spec.get("fps", 30))
    gap_comma, gap_sent = float(spec.get("gapComma", 0.10)), float(spec.get("gapSentence", 0.24))
    turn_gap = float(spec.get("turnGap", 0.12))
    head, tail = float(spec.get("sceneHead", 0.18)), float(spec.get("sceneTail", 0.45))
    lead_in = float(spec.get("leadIn", 0.35))
    ch_pause = float(spec.get("chapterPause", 0.6)) if spec.get("_paged") else 0.0
    chapters = spec["_chapters"]
    last_of_ch = {c["first"] + c["count"] - 1 for c in chapters[:-1]}
    maxw = int(spec.get("captionWords", 4 if fmt == "vertical" else 7))
    wmode = word_timing_mode(spec)
    aligned = {}
    v2 = bool(plan) and any(plan) and all(p.get("job") for row in plan for p in row)
    want_ph = fmt == "vertical" or bool(spec.get("phonemes")) or any("line" in p for row in plan for p in row)
    if v2:  # exact word times from the model's durations (written at synthesis): no whisper pass
        wmode, aligned = "model", align_words(cache, plan, dry=True)
    elif wmode == "whisper":
        try:
            aligned = align_words(cache, plan, dry=dry)
        except Exception as e:
            log(f"  warning: word alignment unavailable ({type(e).__name__}: {str(e)[:120]}); using estimated word times"); wmode = "estimate"
    chunks, scenes_tl, caps = [], [], []
    tf = 0  # running start in frames (every scene starts and ends on a frame boundary)
    for si, sc in enumerate(spec["scenes"]):
        start = tf / fps
        cur = head if si else lead_in
        ptl = []
        gap = 0.0
        for pi, p in enumerate(plan[si]):
            ix = idx[p["h"]]
            d = ix[0] / SR
            lead, ptail, joined = (ix[2], ix[3], ix[4]) if len(ix) > 4 else (0.0, 0.0, False)
            if pi and "line" in p and p["line"] != plan[si][pi - 1].get("line"):
                cur += turn_gap  # a breath between speakers
            # v2 clips carry their own pauses (lead/tail silence); start/end are the first/last word
            ent = {"text": p["text"], "start": round(cur + lead, 3), "end": round(cur + d - ptail, 3), "_h": p["h"],
                   "_d": max(0.0, d - lead - ptail)}
            if "line" in p:
                ent["who"], ent["line"] = p["who"], p["line"]
                ent["voice"] = (p.get("cfg") or tts.cfg).get("voice")
            if want_ph and len(ix) > 4:
                ent["phonemes"] = (_vglue().meta(cache, p["h"]) or {}).get("phonemes", [])
            ptl.append(ent)
            chunks.append((start + cur, p["h"]))
            gap = 0.0 if joined else max(0.0, (gap_sent if p["end"] else gap_comma) - ptail)
            cur += d + gap
        if plan[si]:
            last_tail = 0.3 if fmt == "vertical" and si == len(spec["scenes"]) - 1 else tail
            cur = cur - gap + last_tail - (idx[plan[si][-1]["h"]][3] if len(idx[plan[si][-1]["h"]]) > 4 else 0.0)
        dur = max(cur, float(sc.get("min", 0)), float(sc.get("dur", 0)) if not plan[si] else 0) + float(sc.get("pause", 0)) + float(sc.get("hold", 0))
        if not plan[si] and not sc.get("dur"):
            rd = sum(_vglue().reading_secs(t) for _, t, c in scene_lines(spec, sc, tts.cfg) if _vglue().is_silent(c))
            dur = max(rd, float(sc.get("min", 0))) + float(sc.get("pause", 0)) + float(sc.get("hold", 0)) if rd else 3.0
        # per-word local times: whisper-aligned where available, else spread by word length
        for p in ptl:
            words = p["text"].split()
            weights = [len(w) + 2 for w in words]
            tot = sum(weights) or 1
            pt, acc, est = p["end"] - p["start"], 0, []
            for wg in weights:
                est.append([pt * acc / tot, pt * (acc + wg) / tot]); acc += wg
            al = aligned.get(p.pop("_h"))
            d = p.pop("_d")
            if al and len(al) == len(words):
                tm = [[min(max(0.0, a[0]), d), min(max(0.0, a[1]), d)] if a else None for a in al]
                for k in range(len(tm)):  # interpolate unmatched words between matched neighbours
                    if tm[k] is None:
                        lo = next((tm[j][1] for j in range(k - 1, -1, -1) if tm[j]), 0.0)
                        hi = next((tm[j][0] for j in range(k + 1, len(tm)) if tm[j]), d)
                        tm[k] = [lo, max(lo, hi)]
                for k in range(1, len(tm)):  # monotonic
                    tm[k][0] = max(tm[k][0], tm[k - 1][0])
                    tm[k][1] = max(tm[k][1], tm[k][0])
                est = tm
            p["_w"] = [[p["start"] + a, p["start"] + b] for a, b in est]
        cues = {}
        for cue in find_cues(sc.get("visual", {}), set()):
            nc = norm(cue)
            ct = [t for t in _toks(cue) if t]
            hit = None
            if wmode in ("whisper", "model") and ct:
                for p in ptl:
                    tk = _toks(p["text"])
                    for j in range(len(tk) - len(ct) + 1):
                        if tk[j:j + len(ct)] == ct:
                            hit = round(p["_w"][j][0], 3); break
                    if hit is not None:
                        break
            if hit is not None:
                cues[cue] = hit
                continue
            for p in ptl:
                npt = norm(p["text"])
                j = npt.find(nc)
                if j >= 0:
                    cues[cue] = round(p["start"] + (p["end"] - p["start"]) * j / max(1, len(npt)), 3)
                    break
            else:
                if not dry:
                    log(f"  warning: scene {si+1} cue '{cue}' not found in narration")
        if cues:  # give the last cued reveal room to land (shorts end tight after the last word)
            dur = max(dur, max(cues.values()) + (0.5 if fmt == "vertical" and si == len(spec["scenes"]) - 1 else 1.3))
        if si in last_of_ch:
            dur += ch_pause
        nf = max(1, math.ceil(dur * fps - 1e-6))
        ent = {"id": sc.get("id", f"s{si+1}"), "start": round(start, 6), "dur": round(nf / fps, 6), "phrases": ptl, "cues": cues,
               "chapter": sc.get("_ch", 0)}
        if any("line" in p for p in ptl):  # multi-voice: per-line speaker + scene-local timing (captions, lip-flap)
            lines = {}
            for p in ptl:
                L = lines.setdefault(p["line"], {"line": p["line"], "who": p["who"], "voice": p["voice"], "start": p["start"], "end": p["end"], "words": []})
                L["end"] = p["end"]
                L["words"] += [{"w": w, "s": round(a, 3), "e": round(b, 3)} for w, (a, b) in zip(p["text"].split(), p["_w"])]
                if "phonemes" in p:  # scene-local phoneme times for lip sync (phrase entries keep phrase-relative ones)
                    L.setdefault("phonemes", []).extend({**q, "t0": round(p["start"] + q["t0"], 3), "t1": round(p["start"] + q["t1"], 3)} for q in p["phonemes"])
            ent["lines"] = [lines[k] for k in sorted(lines)]
        scenes_tl.append(ent)
        for p in ptl:
            words = p["text"].split()
            wt = [{"w": w, "s": round(start + a, 3), "e": round(start + b, 3)} for w, (a, b) in zip(words, p.pop("_w"))]
            if not wt:
                continue
            n = max(1, math.ceil(len(wt) / maxw))
            size = math.ceil(len(wt) / n)
            for k in range(0, len(wt), size):
                g = wt[k:k + size]
                caps.append({"start": g[0]["s"], "end": g[-1]["e"], "words": g, **({"who": p["who"]} if "who" in p else {})})
        tf += nf
    end_tail = float(spec.get("endTail", 0.15 if fmt == "vertical" else 0.6))  # shorts end ~0.6 s after the last word
    total_f = tf + math.ceil(end_tail * fps - 1e-6)
    total = round(total_f / fps, 6)
    chs = []
    for c in chapters:
        a = scenes_tl[c["first"]]; b = scenes_tl[c["first"] + c["count"] - 1]
        chs.append({"title": c["title"], "start": a["start"], "dur": round(b["start"] + b["dur"] - a["start"], 6),
                    "scenes": [c["first"], c["first"] + c["count"]]})
    key = _tl_key(spec, tts, plan)
    tl = {"total": total, "fps": fps, "paged": bool(spec.get("_paged")), "key": key, "tts": tts.engine, "wordTiming": wmode,
          "chapters": chs, "scenes": scenes_tl, "captions": caps}
    if dry:
        return tl
    vf = pd / "audio" / "voice.wav"
    old = read_json(pd / "timeline.json", {}) or {}
    if not (old.get("key") == key and vf.exists()):
        peak = max([idx[h][1] for _, h in chunks] or [1.0]) or 1.0
        _stream_voice(vf, chunks, cache, 0.89 / peak, int(round(total * SR)))
    write_json(pd / "timeline.json", tl, indent=1)
    progress("tts", 1, "narration ready")
    log(f"narration: {len(chunks)} phrases, {total:.1f}s total ({tts.engine}), {len(chs)} chapter(s)")
    return tl


def _stream_voice(dst, chunks, cache, gain, nsamp):
    """Write voice.wav sequentially (constant memory) — phrases never overlap, so it's silence + phrase + …"""
    import numpy as np
    tmp = dst.with_name(dst.name + ".part")
    zero = np.zeros(SR * 10, dtype="<i2").tobytes()

    def silence(w, n):
        while n > 0:
            k = min(n, SR * 10); w.writeframes(zero[:k * 2]); n -= k
    with wave.open(str(tmp), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        pos = 0
        for st, h in sorted(chunks):
            i = int(round(st * SR))
            a = read_wav(cache / f"{h}.wav")
            if i < pos:
                a = a[pos - i:]; i = pos
            silence(w, i - pos)
            a = a[: max(0, nsamp - i)]
            w.writeframes((np.clip(a * gain, -1, 1) * 32767).astype("<i2").tobytes())
            pos = i + len(a)
        silence(w, nsamp - pos)
    os.replace(tmp, dst)


def load_timeline(pd, spec, check=True):
    tlf = pd / "timeline.json"
    if not tlf.exists():
        die("run `studio tts` first")
    tl = json.loads(tlf.read_text())
    if check:
        tts, plan = tts_plan(spec)
        if len(tl.get("scenes", [])) != len(spec["scenes"]) or "chapters" not in tl or tl.get("key") != _tl_key(spec, tts, plan):
            if all((pd / "audio" / "cache" / f"{p['h']}.wav").exists() for row in plan for p in row):
                log("timeline refreshed (every phrase was already voiced)")  # e.g. engine/timing change; no synthesis needed
                return cmd_tts(pd, spec)
            if tl.get("wordTiming") != "model" and all(p.get("job") for row in plan for p in row):
                log("re-voicing with the v2 voice pipeline (project was voiced by the previous engine)")
                return cmd_tts(pd, spec)
            if os.environ.get("STUDIO_NO_AUTO_TTS") == "1":
                die("timeline is stale (narration changed) — run `studio tts` again")
            # narration text changed after the last voicing (a preview/balance repair, an edit in the app): re-voice the
            # changed phrases now so nothing downstream is built on stale audio
            log("narration changed since the last voicing — re-running tts (only changed phrases are synthesized)")
            return cmd_tts(pd, spec)
    return tl


def narration_stale(pd, spec, tl=None):
    """Why the voiced timeline / rendered video no longer match the spec's narration (None when they do)."""
    tl = tl if tl is not None else read_json(pd / "timeline.json")
    if not tl:
        return "no narration yet"
    tts, plan = tts_plan(spec)
    if len(tl.get("scenes", [])) != len(spec["scenes"]) or tl.get("key") != _tl_key(spec, tts, plan):
        return "the narration text or voice changed after the voice was made"
    rp = read_json(pd / "render" / "plan.json") or {}
    if rp.get("tl_key") and rp.get("tl_key") != tl.get("key"):
        return "the rendered video was made for an older narration"
    return None


# ----------------------------------------------------------------------------- build
def theme_table():
    """(themes {name: {bg}}, aliases {old: new}) from engine/runtime/catalog.json (contract 5); legacy fallback if absent."""
    cat = read_json(RUNTIME / "catalog.json", {}) or {}
    t = {th["name"]: {"bg": th.get("bg") or "flat"} for th in (cat.get("themes") or []) if isinstance(th, dict) and th.get("name")}
    aliases = dict(cat.get("theme_aliases") or {})
    if not t:
        t = {k: dict(v) for k, v in THEMES.items()}
    try:
        for n in re.findall(r"\.theme-([a-zA-Z0-9_-]+)\s*[{,]", (RUNTIME / "themes.css").read_text()):
            t.setdefault(n, {"bg": "flat"})
    except Exception:
        pass
    return t, aliases


def default_theme(spec):
    return "poster" if spec.get("format") == "vertical" else "lecture"


_DIG = {}


def file_digest(p):
    p = Path(p)
    try:
        st = p.stat()
    except OSError:
        return None
    k = (str(p), st.st_size, st.st_mtime_ns)
    if k not in _DIG:
        if p.is_dir():
            _DIG[k] = H(sorted((c.name, c.stat().st_size) for c in p.iterdir()))
        else:
            h = hashlib.sha1()
            with open(p, "rb") as f:
                for b in iter(lambda: f.read(1 << 20), b""):
                    h.update(b)
            _DIG[k] = h.hexdigest()[:20]
    return _DIG[k]


def asset_digests(obj, base):
    """Digest every local file a visual references (string fields that resolve to files under `base`)."""
    out = {}

    def walk(o):
        if isinstance(o, dict):
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
        elif isinstance(o, str) and 2 < len(o) < 400 and ("/" in o or "." in o) and not o.startswith(("http:", "https:", "data:")) and "\n" not in o:
            p = Path(o.split("%")[0]).parent if "%" in o else Path(o)
            p = p.expanduser()
            p = p if p.is_absolute() else base / p
            try:
                if p.exists() and (p.is_file() or "%" in o):
                    out[o] = file_digest(p)
            except OSError:
                pass
    walk(obj)
    return out


# Chrome's JPEG screenshots are full-range BT.601 YCbCr (JFIF). YouTube and most players expect limited-range BT.709,
# so convert explicitly (via planar RGB, so the matrix change is exact) and tag the stream.
COLOR_VF = "scale=in_range=pc:in_color_matrix=bt601:out_range=tv:out_color_matrix=bt709:flags=accurate_rnd+full_chroma_int,format=yuv420p"
COLOR_VF_RGB = "scale=out_range=tv:out_color_matrix=bt709:flags=accurate_rnd+full_chroma_int,format=yuv420p"


def capture_fmt(spec=None):
    """png (default: lossless, and measured ~1.6x faster end-to-end than jpeg q92) or jpeg."""
    c = os.environ.get("STUDIO_CAPTURE") or (spec or {}).get("capture") or "png"
    return c if c in ("jpeg", "png") else "png"
COLOR_TAGS = ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv"]


def encoder_cfg(spec=None):
    name = os.environ.get("STUDIO_ENCODER") or (spec or {}).get("encoder") or "x264"
    cap = capture_fmt(spec)
    vf = os.environ.get("STUDIO_VF") or (COLOR_VF_RGB if cap == "png" else COLOR_VF)
    if name == "videotoolbox" and sys.platform == "darwin":  # drafts only: 3-4x larger files at equal quality
        return {"name": name, "capture": cap, "args": ["-vf", vf, "-c:v", "h264_videotoolbox", "-q:v", "72", "-allow_sw", "1", *COLOR_TAGS]}
    # aq-mode=3 spends bits on flat dark areas (no banding on slate/lecture backgrounds); threads pinned → deterministic output
    return {"name": "x264", "capture": cap, "args": ["-vf", vf, "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                                     "-x264-params", os.environ.get("STUDIO_X264", "aq-mode=3:aq-strength=0.8") + ":colorprim=bt709:transfer=bt709:colormatrix=bt709:range=tv",
                                     "-threads", "4", *COLOR_TAGS]}


def _page_html(css, js, overrides, name, s, tl, base=""):
    def safe(o):
        return json.dumps(o).replace("</", "<\\/")
    bh = f'<base href="{base}">' if base else ""
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8">{bh}<style>{css}
#stage{{{overrides}}}</style></head><body><div id="stage" class="theme-{name}"></div>
<script>window.__SPEC={safe(s)};window.__TL={safe(tl)};window.__errors=[];window.addEventListener('error',e=>window.__errors.push(String(e.message)));</script>
<script>{js}</script></body></html>"""


def render_pages(spec, tl):
    """Render pages: one per chapter for chaptered specs (each with its own clock starting at 0), else one page."""
    fps = int(tl.get("fps", spec.get("fps", 30)))
    if spec.get("_paged") and len(tl["chapters"]) > 1:
        chs = tl["chapters"]
    else:
        chs = [{"title": "", "start": 0.0, "dur": tl["total"], "scenes": [0, len(tl["scenes"])]}]
    pages = []
    for k, c in enumerate(chs):
        last = k == len(chs) - 1
        tot = (tl["total"] - c["start"]) if last else c["dur"]
        pages.append({"i": k, "title": c["title"], "start": c["start"], "total": round(tot, 6), "frames": int(round(tot * fps)),
                      "f_start": int(round(c["start"] * fps)), "scenes": c["scenes"]})
    return pages


def local_tl(tl, pg):
    A, end = pg["start"], pg["start"] + pg["total"]
    i0, i1 = pg["scenes"]
    sc = [dict(s, start=round(s["start"] - A, 6)) for s in tl["scenes"][i0:i1]]
    caps = [{"start": round(c["start"] - A, 4), "end": round(c["end"] - A, 4),
             "words": [{"w": w["w"], "s": round(w["s"] - A, 4), "e": round(w["e"] - A, 4)} for w in c["words"]], **({"who": c["who"]} if "who" in c else {})}
            for c in tl["captions"] if A - 1e-6 <= c["start"] < end - 1e-6]
    return {"total": pg["total"], "fps": tl.get("fps", 30), "scenes": sc, "captions": caps, "tts": tl.get("tts")}


def _labels(scenes):
    out, cur = [], ""
    for sc in scenes:
        cur = sc.get("chapter") or cur
        out.append(cur)
    return out


UNITS_SHORT = 40  # short videos are cut into ~this many units: ≥4 per worker on a 10-worker machine, so the queue's tail is short


def unit_frames(spec, tl, fps):
    """Frames per render unit: 10 s for long videos; short videos use smaller units so every worker gets work and
    all finish together. Depends only on the timeline (not on this machine's free memory or power state), so the
    unit boundaries — and with them the render cache — stay stable between runs."""
    if spec.get("renderUnit"):
        return max(fps // 2, int(float(spec["renderUnit"]) * fps))
    return int(max(0.75, min(UNIT_SECONDS, tl["total"] / UNITS_SHORT)) * fps)


MIN_UNIT_SECONDS = 3.0  # scenes shorter than this share a unit with the next one (x264 + concat stay efficient)


def page_units(ltl, frames, fps, U):
    """Scene-aligned render units for one page: [(f0, f1, anchor_scene)], never straddling a scene start.
    Long scenes split evenly into pieces of <= U frames; very short scenes merge into the following one."""
    sc = ltl["scenes"]
    starts = [min(frames, max(0, int(round(x["start"] * fps)))) for x in sc] + [frames]
    segs = []  # (f0, f1, anchor)
    for j in range(len(sc)):
        a, b = starts[j], starts[j + 1]
        if b <= a:
            continue
        if segs and (segs[-1][1] - segs[-1][0]) < MIN_UNIT_SECONDS * fps and segs[-1][1] == a:
            f0, _, anc = segs.pop()
            segs.append((f0, b, anc))
        else:
            segs.append((a, b, j))
    if len(segs) > 1 and segs[-1][1] - segs[-1][0] < MIN_UNIT_SECONDS * fps:  # short tail joins the previous segment
        f1 = segs.pop()[1]
        f0, _, anc = segs.pop()
        segs.append((f0, f1, anc))
    if not segs:
        segs = [(0, frames, 0)]
    out = []
    for f0, f1, anc in segs:
        n = max(1, math.ceil((f1 - f0) / U))
        cuts = [f0 + round((f1 - f0) * k / n) for k in range(n + 1)]
        out += [(cuts[k], cuts[k + 1], anc) for k in range(n)]
    return out


def _unit_keys(s_scenes, base, ltl, pg, f0, f1, fps, common, adig, anchor=0):
    """Key for frames [f0,f1) of a page: everything that can change those pixels, expressed relative to the
    anchor scene's start — so a timing change elsewhere in the chapter does not invalidate this unit
    (unless the progress bar is on: its fill depends on absolute page time, which `common` then carries)."""
    T = float(base.get("transitionDur", 0.5) if isinstance(base.get("transitionDur", 0.5), (int, float)) else 0.5)
    t0, t1 = f0 / fps, f1 / fps
    n = len(ltl["scenes"])
    A = ltl["scenes"][anchor]["start"] if n else 0.0
    FA = int(round(A * fps))
    labels = _labels(s_scenes)
    vis = []
    for j, sc in enumerate(ltl["scenes"]):
        a, b = sc["start"], sc["start"] + sc["dur"]
        if a < t1 and (b + T + 0.05 > t0 or j == n - 1):
            vis.append([j, j == 0, j == n - 1, labels[j], s_scenes[j], dict(sc, start=round(a - A, 6)), adig[j]])
    caps = [{"start": round(c["start"] - A, 4), "end": round(c["end"] - A, 4),
             "words": [{"w": w["w"], "s": round(w["s"] - A, 4), "e": round(w["e"] - A, 4)} for w in c["words"]], **({"who": c["who"]} if "who" in c else {})}
            for c in ltl["captions"] if c["start"] < t1 + 0.1 and c["end"] + 0.1 > t0]
    prog_abs = [FA, round(A * fps - FA, 6)] if base.get("progress", True) is not False else [round(A * fps - FA, 6)]
    return H(common, f0 - FA, f1 - FA, prog_abs, vis, caps)


def cmd_build(pd, spec=None, quiet=False):
    spec = resolve_spec(pd, spec)
    tl = load_timeline(pd, spec)
    rd = pd / "render"; (rd / "assets").mkdir(parents=True, exist_ok=True); (rd / "pages").mkdir(exist_ok=True)
    fmt = spec.get("format", "landscape")
    w, h = FORMATS.get(fmt, FORMATS["landscape"])
    fps = int(spec.get("fps", 30))
    themes, aliases = theme_table()
    th = spec.get("theme") or default_theme(spec)
    th = th if isinstance(th, dict) else {"name": th}
    name = th.get("name") or default_theme(spec)
    name = aliases.get(name, name)
    if name not in themes:
        fb = default_theme(spec) if default_theme(spec) in themes else next(iter(themes))
        log(f"unknown theme {name}; using {fb}"); name = fb
    trusted = scripts_allowed(pd)
    if spec.get("allowScripts") and not trusted:
        log('warning: video.json sets "allowScripts" but the project is not trusted — ignored (run `studio trust` or pass --allow-scripts)')
    raw = json.loads(json.dumps(spec))  # pre-prebuild copy, for source keys (status)
    raw.pop("allowScripts", None)
    s = json.loads(json.dumps(spec))
    s.pop("allowScripts", None)  # the file's value is never used
    manim_ok = trusted and (_TRUST["unsandboxed"] or sandbox_available())
    if trusted and not manim_ok and spec_scripts(s)["code"]:
        log("warning: no OS sandbox available — raw manim code refused (pass --allow-scripts-unsandboxed to run it anyway)")
    s["_w"], s["_h"], s["_fps"] = w, h, fps
    s["_theme"] = {"name": name, "bg": th.get("bg") or themes[name]["bg"]}
    for sc in s["scenes"]:
        v = sc.get("visual") or {}
        if v.get("type") == "image" and v.get("src") and not str(v["src"]).startswith(("http", "data:")):
            src = Path(v["src"]).expanduser()
            src = src if src.is_absolute() else pd / src
            if src.exists():
                dst = rd / "assets" / src.name
                if not dst.exists() or file_digest(dst) != file_digest(src):
                    shutil.copy(src, dst)
                v["src"] = "assets/" + src.name
            else:
                log(f"  warning: image not found {src}")
    if (ENGINE / "prebuild.py").exists():  # contract 2: INGEST turns manim/page/… visuals into runtime-ready ones
        try:
            if str(ENGINE) not in sys.path:
                sys.path.insert(0, str(ENGINE))
            import prebuild
            s["allowScripts"] = manim_ok  # prebuild: raw manim code only if trusted and sandboxed (or explicitly unsandboxed)
            prebuild.prebuild(s, pd, rd)
        except SystemExit:
            raise
        except Exception as e:
            die(f"prebuild failed: {type(e).__name__}: {e}")
    s["allowScripts"] = trusted  # runtime: html js (runs inside Chrome's sandbox) only if trusted
    overrides = ""
    for k, var in (("accent", "--acc"), ("accent2", "--acc2"), ("bgColor", "--bg"), ("fg", "--fg")):
        if th.get(k):
            overrides += f"{var}:{th[k]};"
    if th.get("font"):
        overrides += f"--font-display:{th['font']};"
    css = (RUNTIME / "themes.css").read_text()
    js = (RUNTIME / "runtime.js").read_text()
    bad = unknown_visuals(s["scenes"], known_visual_types(js))
    if bad:  # the runtime would silently draw a plain statement card for these: stop before anything renders
        die("unknown visual type: " + "; ".join(f"scene {i}: {t!r}" for i, t in bad[:6])
            + f" — the runtime knows: {', '.join(sorted(known_visual_types(js)))}")
    full = {k: v for k, v in s.items() if not k.startswith("_") or k in ("_w", "_h", "_fps", "_theme")}
    (rd / "index.html").write_text(_page_html(css, js, overrides, name, full, tl))  # whole video, absolute clock (players)
    enc = encoder_cfg(spec)
    base = {k: v for k, v in s.items() if k not in NONVISUAL}
    rbase = {k: v for k, v in raw.items() if k not in NONVISUAL}
    common = H(RENDER_SALT, H(css, js), overrides, name, base, enc, w, h, fps)
    pages, units = render_pages(s, tl), []
    for pg in pages:
        i0, i1 = pg["scenes"]
        ltl = local_tl(tl, pg)
        chap = {"index": pg["i"], "count": len(pages), "title": pg["title"], "titles": [q["title"] for q in pages]} if len(pages) > 1 else None
        pspec = dict(full, scenes=s["scenes"][i0:i1])
        if chap:  # paged render: runtime shows chapter-segment progress with a local clock (no global times → cacheable)
            pspec["_chapter"] = chap
        hp = rd / "pages" / f"p{pg['i'] + 1:02d}.html"
        html = _page_html(css, js, overrides, name, pspec, ltl, base="../")  # assets/… resolve to render/assets
        if not hp.exists() or hp.read_text() != html:
            hp.write_text(html)
        prog = ltl["total"] if s.get("progress", True) is not False else None
        pc = H(common, len(ltl["scenes"]), prog, chap)
        rc = H(RENDER_SALT, H(css, js), rbase, enc, w, h, fps, len(ltl["scenes"]), prog, chap)
        adig = [asset_digests(sc.get("visual"), rd) for sc in s["scenes"][i0:i1]]
        rdig = [asset_digests(sc.get("visual"), pd) for sc in raw["scenes"][i0:i1]]
        for f0, f1, anc in page_units(ltl, pg["frames"], fps, unit_frames(spec, tl, fps)):
            units.append({"page": pg["i"], "html": str(hp), "f0": f0, "f1": f1, "g0": pg["f_start"] + f0, "g1": pg["f_start"] + f1,
                          "key": _unit_keys(s["scenes"][i0:i1], base, ltl, pg, f0, f1, fps, pc, adig, anc),
                          "src": _unit_keys(raw["scenes"][i0:i1], rbase, ltl, pg, f0, f1, fps, rc, rdig, anc)})
    plan = {"w": w, "h": h, "fps": fps, "encoder": enc, "runtime": H(css, js), "total": tl["total"], "frames": sum(p["frames"] for p in pages),
            "tl_key": tl.get("key"), "pages": [{k: p[k] for k in ("i", "title", "start", "total", "frames", "scenes")} for p in pages],
            "units": units, "video_key": H([u["key"] for u in units])}
    old = read_json(rd / "plan.json", {}) or {}
    srcmap = dict(old.get("srcmap", {}))
    srcmap.update({u["src"]: u["key"] for u in units})
    live = {u["key"] for u in units}
    plan["srcmap"] = {k: v for k, v in srcmap.items() if v in live or (rd / "units" / f"{v}.mp4").exists()}
    write_json(rd / "plan.json", plan)
    if not quiet:
        log("built", rd / "index.html", f"{w}x{h}", f"theme={name}", f"{len(pages)} page(s), {len(units)} render units")
    return rd / "index.html"


# ----------------------------------------------------------------------------- browser
def use_gpu():
    v = os.environ.get("STUDIO_GPU")
    if v is not None:
        return v not in ("0", "false", "no", "")
    return sys.platform == "darwin"


def launch_browser(pw, gpu=None):
    gpu = use_gpu() if gpu is None else gpu
    # no frame-rate limit / vsync: screenshots are taken as fast as the compositor can produce them (≈3x on macOS)
    args = ["--font-render-hinting=none", "--hide-scrollbars", "--disable-lcd-text", "--disable-frame-rate-limit", "--disable-gpu-vsync",
            "--disable-renderer-backgrounding", "--disable-background-timer-throttling", "--disable-backgrounding-occluded-windows"]
    if not gpu:
        args.append("--disable-gpu")
    args += [a for a in os.environ.get("STUDIO_CHROME_ARGS", "").split() if a.startswith("--")]  # experiments only
    err = None
    for kw in ({}, {"channel": "chrome"}, {"executable_path": os.environ.get("STUDIO_CHROME", "")}):
        if "executable_path" in kw and not kw["executable_path"]:
            continue
        try:
            return pw.chromium.launch(args=args, **kw)
        except Exception as ex:
            err = ex
    die(f"could not start a browser renderer: {str(err)[:200]}\nfix: python -m playwright install chromium")


class PageError(RuntimeError):
    """A render/preview page failed (uncaught JS error, a scene's build/update threw, init failed): stop, don't render blanks."""


# window.__errors entries that mean frames would be blank or broken (everything else there is an authoring warning):
# init/preload failures, a scene whose build threw ("scene N (type): …", the runtime then draws an error card) and a
# scene whose per-frame update threw ("scene N update: …"); uncaught page exceptions ("Uncaught …" from the page's
# error listener, "page error: …" from the browser)
FATAL_PAGE_ERR = re.compile(r"^(?:init|preload): |^scene \d+ \([^)]*\): (?!js ignored)|^scene \d+ update: |^page error: |^Uncaught ")


def fatal_page_errors(errs, scene0=0):
    """The fatal entries of a page's error list, with page-local scene numbers mapped to the video's (scene0 = first
    scene index of the page)."""
    out = []
    for e in errs or []:
        e = str(e)
        if FATAL_PAGE_ERR.match(e):
            out.append(re.sub(r"^scene (\d+)", lambda m: f"scene {int(m.group(1)) + scene0}", e) if scene0 else e)
    return list(dict.fromkeys(out))


def page_errors(pg):
    """window.__errors plus uncaught exceptions seen on this page."""
    try:
        errs = list(pg.evaluate("window.__errors || []") or [])
    except Exception as e:  # the page itself crashed
        errs = [f"page error: {str(e)[:300]}"]
    return errs + list(getattr(pg, "_studio_errs", []))


def check_page(pg, scene0=0, where=""):
    """Raise PageError if the page has a fatal error (STUDIO_ALLOW_PAGE_ERRORS=1 only warns)."""
    bad = fatal_page_errors(page_errors(pg), scene0)
    if bad:
        msg = (f"{where}: " if where else "") + "; ".join(bad[:4])
        if os.environ.get("STUDIO_ALLOW_PAGE_ERRORS") == "1":
            log("warning (page error ignored):", msg[:600]); return
        raise PageError(msg[:1500])


_KNOWN = {}


def known_visual_types(js=None):
    """Visual types the bundled runtime implements (`S.<type> = …` in runtime.js); empty set if it can't be read."""
    if js is None:
        try:
            js = (RUNTIME / "runtime.js").read_text()
        except OSError:
            return set()
    k = hashlib.sha1(js.encode()).hexdigest()
    if k not in _KNOWN:
        _KNOWN.clear()
        _KNOWN[k] = set(re.findall(r"\bS\.([A-Za-z_]\w*)\s*=(?!=)", js)) | set(re.findall(r"\bS\[['\"]([\w-]+)['\"]\]\s*=(?!=)", js))
    return _KNOWN[k]


def unknown_visuals(scenes, known):
    """[(scene number, type)] for visuals whose type the runtime doesn't implement (it would silently draw a statement)."""
    if not known:
        return []
    out = []
    for i, sc in enumerate(scenes or []):
        v = sc.get("visual") if isinstance(sc, dict) else None
        t = v.get("type") if isinstance(v, dict) else None
        if t is not None and t not in known:
            out.append((i + 1, t))
    return out


def open_page(index, w, h, pw, browser=None):
    b = browser or launch_browser(pw)
    pg = b.new_page(viewport={"width": w, "height": h}, device_scale_factor=1)
    errs = []
    try:
        pg._studio_errs = errs
    except Exception:
        pass
    pg.on("pageerror", lambda e: errs.append(f"page error: {str(e)[:300]}"))
    pg.goto(Path(index).resolve().as_uri())
    # wait for the runtime, but stop at once on an uncaught error (a syntax error in runtime.js never becomes ready)
    t_end = time.time() + 120
    while True:
        try:
            pg.wait_for_function("window.__ready === true", timeout=500)
            break
        except Exception as e:
            if type(e).__name__ != "TimeoutError":
                raise
        if errs:
            raise PageError(f"{Path(index).name} failed to load: " + "; ".join(errs[:3]))
        if time.time() > t_end:
            raise PageError(f"{Path(index).name}: the runtime did not become ready in 120 s")
    pg.evaluate("document.fonts.ready.then(() => true)")
    return b, pg


def seek(pg, t):
    """Contract 4: seek(t) may return a Promise (images decoding); Playwright awaits it."""
    pg.evaluate("async t => { await window.seek(t); }", t)


def _chapter_list(arg, tl):
    if not arg:
        return None
    try:
        sel = sorted({int(x) for x in str(arg).split(",") if x.strip()})
    except ValueError:
        die(f"--chapters takes numbers like 3,4 (got {arg})")
    n = len(tl["chapters"])
    bad = [c for c in sel if not 1 <= c <= n]
    if bad:
        die(f"no chapter {bad[0]} — this video has {n} chapter(s): " + "; ".join(f"{i+1}. {c['title']}" for i, c in enumerate(tl["chapters"])))
    return sel


def cmd_preview(pd, scenes=None, quiet=False, chapters=None):
    from playwright.sync_api import sync_playwright
    spec = resolve_spec(pd)
    tl = load_timeline(pd, spec)
    plan = read_json(pd / "render" / "plan.json")
    if not plan or plan.get("tl_key") != tl.get("key"):
        cmd_build(pd, spec, quiet=True); plan = read_json(pd / "render" / "plan.json")
    w, h = plan["w"], plan["h"]
    qd = pd / "qa"; safe_rm(pd, qd); qd.mkdir(parents=True, exist_ok=True)
    if scenes:
        picks = [int(x) - 1 for x in str(scenes).split(",") if x.strip()]
    else:
        sel = _chapter_list(chapters, tl)
        picks = [i for i, s in enumerate(tl["scenes"]) if not sel or s.get("chapter", 0) + 1 in sel]
    picks = [i for i in picks if 0 <= i < len(tl["scenes"])]
    shots, issues = {}, []
    check_js = """() => {
      const st = document.getElementById('stage').getBoundingClientRect(); const out = [];
      const capTop = st.bottom - (st.height > st.width ? st.height*0.28 : st.height*0.13);
      document.querySelectorAll('.scene').forEach((sc, i) => {
        if (sc.style.display === 'none' || +sc.style.opacity < 0.5) return;
        sc.querySelectorAll('.scene-inner *').forEach(el => {
          if (!el.children.length && el.textContent.trim()) {
            const r = el.getBoundingClientRect(); if (!r.width) return;
            if (r.right > st.right + 2 || r.left < st.left - 2 || r.top < st.top - 2) out.push('overflow: "' + el.textContent.trim().slice(0,40) + '"');
            else if (!sc.querySelector('.scene-inner.full') && r.bottom > capTop && r.bottom < st.bottom) out.push('near captions: "' + el.textContent.trim().slice(0,40) + '"');
          }
        });
      });
      return [...new Set(out)].slice(0, 6);
    }"""
    pages = plan["pages"]
    errs = []
    with sync_playwright() as pw:
        b = launch_browser(pw)
        done = 0
        for pg_ in pages:
            mine = [i for i in picks if pg_["scenes"][0] <= i < pg_["scenes"][1]]
            if not mine:
                continue
            where = f"preview of {pd.name}, chapter page {pg_['i'] + 1}"
            try:
                _, pg = open_page(pd / "render" / "pages" / f"p{pg_['i'] + 1:02d}.html", w, h, pw, browser=b)
                check_page(pg, pg_["scenes"][0], where)
            except PageError as e:
                b.close(); die(f"page error, stopping: {e}")
            for i in mine:
                sc = tl["scenes"][i]
                t = sc["start"] - pg_["start"] + max(0.3, sc["dur"] * 0.82 - 0.2)
                try:
                    seek(pg, t)
                except Exception as e:
                    b.close(); die(f"page error, stopping: {where}: scene {i + 1}: seek failed: {str(e)[:400]}")
                try:
                    check_page(pg, pg_["scenes"][0], where)
                except PageError as e:
                    b.close(); die(f"page error, stopping at scene {i + 1}: {e}")
                f = qd / f"scene{i+1:02d}.png"
                pg.screenshot(path=str(f))
                shots[i] = (f, f"{i+1}. {spec['scenes'][i].get('visual', {}).get('type', '?')}  {sc['dur']:.1f}s")
                for msg in pg.evaluate(check_js):
                    issues.append(f"scene {i+1}: {msg}")
                done += 1
                progress("preview", done / max(1, len(picks)), f"still {done}/{len(picks)}")
            errs += pg.evaluate("window.__errors")
            pg.close()
        if report_scenes(spec) and not scenes and not chapters:  # whole-video preview: lip sync / motion / framing reports
            progress("preview", 1, "scene3d quality reports")
            srep = scene_reports(pd, spec, tl, plan, force=True, browser=b, pw=pw)
            for k, val, ok in scene_gates(srep, spec):
                if not ok:
                    issues.append(f"{k}: {val}")
        b.close()
    issues += [f"js error: {e}" for e in dict.fromkeys(errs)]
    sheet = _sheets(shots, tl, qd, "contact", w, h)
    rep = qd / "layout_issues.txt"
    rep.write_text("\n".join(issues) or "no layout issues found")
    if not quiet:
        log(f"preview: {len(shots)} stills -> {sheet}")
        for x in issues:
            log("  ⚠", x)
    return sheet, issues


# ----------------------------------------------------------------------------- scene quality reports (scene3d)
REPORT_TYPES = ("scene3d",)   # visual types whose page exposes __s3FaceReport / __s3MotionReport / __s3FrameReport
REPORT_FPS = 10               # seek rate through those scenes before reading the reports (the face log fills per drawn frame)
# Gates, measured on 16 good scene3d shorts (duo, inkstory, ps2, town-rule, bake, leaf-blower, wire, mockumentary …)
# sampled at REPORT_FPS — numbers in engine/tests/test_qa_gates.py. Judged speaking stretches there: corr 0.54–0.80
# (a stretch with corr exactly 0 has a flat speech envelope: nothing to compare, not judged), mouthVar ≥ 0.019,
# median face-to-lens yaw ≤ 88°; frame report: speakers ≤ 87° from the lens, subject head centres at most 158 px
# (of 1080) outside the safe box mid-shot; frozen time per shot ≤ 44 % (ink looks excepted: still cards by design).
# The thresholds sit well outside those ranges so good videos pass and only clearly broken ones fail.
GATE = {
    "corr_min": 0.25,        # envelope↔mouth correlation of a visible speaking stretch (lip sync)
    "mouthvar_min": 0.002,   # mouth-opening variance while speaking (a frozen mouth)
    "min_frames": 8,         # stretches shorter than this (sampled frames) are too short to judge
    "onscreen_min": 0.3,     # stretches mostly off screen are not judged
    "back_yaw": 110.0,       # speaker's face-to-lens angle (deg) above this = talking with the back to the camera
    "safe_off": 0.2,         # a subject's head centre more than this share of the frame width outside the safe box
    "static_frac": 0.6,      # a shot frozen (no camera or body motion) for more than this share of its length …
    "static_min": 1.5,       # … and at least this many seconds
    "jerk_max": None,        # if the runtime reports a per-shot jerk value (not yet): flag above this
}


def report_scenes(spec):
    return [i for i, sc in enumerate(spec.get("scenes") or []) if isinstance(sc.get("visual"), dict) and sc["visual"].get("type") in REPORT_TYPES]


_REPORT_JS = """() => ({
  face: typeof window.__s3FaceReport === 'function' ? (() => { try { return window.__s3FaceReport(); } catch (e) { return {error: String(e && e.message || e)}; } })() : null,
  motion: typeof window.__s3MotionReport === 'function' ? (() => { try { return window.__s3MotionReport(); } catch (e) { return {error: String(e && e.message || e)}; } })() : null,
  frame: typeof window.__s3FrameReport === 'function' ? (() => { try { return window.__s3FrameReport(); } catch (e) { return {error: String(e && e.message || e)}; } })() : null,
})"""


def _num(v, d=None):
    try:
        v = float(v)
        return v if math.isfinite(v) else d
    except (TypeError, ValueError):
        return d


def _globalize(items, scene0, t0):
    """Page-local scene indices / times in report items -> the video's (scene numbers stay 0-based here)."""
    out = []
    for x in items or []:
        if not isinstance(x, dict):
            continue
        y = dict(x)
        if isinstance(y.get("scene"), (int, float)) and y["scene"] >= 0:
            y["scene"] = int(y["scene"]) + scene0
        for k in ("t0", "t1", "t"):
            if _num(y.get(k)) is not None:
                y[k] = round(float(y[k]) + t0, 3)
        out.append(y)
    return out


def collect_scene_reports(pd, spec, tl, plan, browser=None, pw=None):
    """Open each render page that has scene3d scenes, seek through them, read the face / motion / frame reports.
    Returns {"key", "scenes", "face": [...stretches], "motion": [...shots], "frame": [...], "notes": [...]} with the
    video's scene indices (0-based) and times; reports a page lacks are noted, never fatal."""
    scenes = report_scenes(spec)
    rep = {"key": plan.get("video_key"), "fps": REPORT_FPS, "scenes": scenes, "face": None, "motion": None, "frame": None, "notes": []}
    if not scenes:
        rep["notes"].append("no scene3d scenes: face/motion/frame reports not applicable")
        return rep
    own = None
    try:
        if browser is None:
            from playwright.sync_api import sync_playwright
            own = sync_playwright().start(); pw = own
            browser = launch_browser(pw)
        have = {"face": False, "motion": False, "frame": False}
        face, motion, frame = [], [], []
        for pg_ in plan["pages"]:
            mine = [i for i in scenes if pg_["scenes"][0] <= i < pg_["scenes"][1]]
            if not mine:
                continue
            _, pg = open_page(pd / "render" / "pages" / f"p{pg_['i'] + 1:02d}.html", plan["w"], plan["h"], pw, browser=browser)
            try:
                for i in mine:
                    sc = tl["scenes"][i]
                    a = sc["start"] - pg_["start"]
                    n = max(2, int(sc["dur"] * REPORT_FPS))
                    pg.evaluate("async ts => { for (const t of ts) await window.seek(t); }", [round(a + k / REPORT_FPS, 4) for k in range(n)])
                r = pg.evaluate(_REPORT_JS) or {}
            finally:
                pg.close()
            s0, t0 = pg_["scenes"][0], pg_["start"]
            for k, acc, field in (("face", face, "stretches"), ("motion", motion, "shots"), ("frame", frame, None)):
                v = r.get(k)
                if v is None:
                    continue
                if isinstance(v, dict) and v.get("error"):
                    rep["notes"].append(f"{k} report failed on page {pg_['i'] + 1}: {str(v['error'])[:200]}"); continue
                have[k] = True
                if field:
                    acc += _globalize(v.get(field) if isinstance(v, dict) else None, s0, t0)
                else:  # frame report: shape not fixed yet — accept a list or {shots|items|scenes|frames: [...]}
                    lst = v if isinstance(v, list) else next((v[q] for q in ("shots", "items", "scenes", "checks", "frames") if isinstance(v, dict) and isinstance(v.get(q), list)), None)
                    if isinstance(v, dict) and "frame_meta" not in rep:
                        rep["frame_meta"] = {q: v[q] for q in ("canvas", "ref", "safe", "vertical", "letterbox") if q in v}
                    if lst is None:
                        rep["notes"].append(f"frame report on page {pg_['i'] + 1} has an unknown shape (keys: {', '.join(list(v)[:8]) if isinstance(v, dict) else type(v).__name__}); skipped")
                    else:
                        acc += _globalize(lst, s0, t0)
        for k, acc in (("face", face), ("motion", motion), ("frame", frame)):
            if have[k]:
                rep[k] = acc
            else:
                rep["notes"].append(f"{k} report not available in this runtime (window.__s3{k.title()}Report missing): skipped")
    except SystemExit:
        raise
    except PageError as e:  # the page itself is broken: that is a QA failure, not a missing report
        rep["error"] = str(e)[:500]
    except Exception as e:  # QA reports must never break a build
        rep["notes"].append(f"scene reports failed: {type(e).__name__}: {str(e)[:300]}")
    finally:
        if own:
            try:
                browser.close()
            except Exception:
                pass
            own.stop()
    return rep


def _who(x):
    for k in ("who", "name", "character", "speaker", "subject"):
        if x.get(k):
            return str(x[k])
    return "?"


def _scenes_txt(ns):
    ns = sorted({n + 1 for n in ns})
    return ("scene " if len(ns) == 1 else "scenes ") + ", ".join(map(str, ns))


def _ink_scenes(spec):
    """Scene indices drawn as ink cards (look/castStyle "ink"): still panels by design, so no motion gate."""
    out = set()
    spec = spec or {}
    look = [str(spec.get("look") or "").lower(), str(spec.get("castStyle") or "").lower()]  # video level
    cur = list(look)
    for i, sc in enumerate(spec.get("scenes") or []):
        v = sc.get("visual") if isinstance(sc, dict) else None
        if not isinstance(v, dict) or v.get("type") not in REPORT_TYPES:
            cur = list(look); continue
        for k, key in ((0, "look"), (1, "castStyle")):  # a scene3d chain keeps its look until a visual sets another
            if v.get(key) is not None:
                cur[k] = str(v[key]).lower()
        if "ink" in cur:
            out.add(i)
    return out


FRAME_WIDE = ("wide", "iso", "top_down", "aftermath", "insert")              # shots where a head may sit anywhere
FRAME_BACK_OK = ("over_shoulder", "third_person", "top_down", "iso", "insert")  # shots allowed to see a back


def _safe_px(meta):
    """The frame report's safe box in its reference pixels (vertical: runtime S3_SAFE; landscape: 8 % margins)."""
    ref = meta.get("ref") or {}
    w, h = _num(ref.get("w"), 1080), _num(ref.get("h"), 1920)
    sf = meta.get("safe") or {}
    if h > w and all(k in sf for k in ("x0", "x1", "y0", "y1")):
        return {"w": w, "h": h, "x0": sf["x0"], "x1": sf["x1"], "y0": sf["y0"], "y1": min(sf["y1"], h * 0.8)}
    return {"w": w, "h": h, "x0": w * 0.08, "x1": w * 0.92, "y0": h * 0.08, "y1": h * 0.81}


def _head_off(hd, sb):
    """How far (px) a head box's centre lies outside the safe box (0 inside); None without a box."""
    if not isinstance(hd, dict) or any(_num(hd.get(k)) is None for k in ("x0", "x1", "y0", "y1")):
        return None
    cx, cy = (hd["x0"] + hd["x1"]) / 2, (hd["y0"] + hd["y1"]) / 2
    return math.hypot(max(sb["x0"] - cx, cx - sb["x1"], 0), max(sb["y0"] - cy, cy - sb["y1"], 0))


def _at(x):
    t = _num(x.get("t0", x.get("t")))
    return f" @{fmt_ts(t)}" if t is not None else ""


def _shot_still(spec, si, k):
    """True when the spec marks scene si's shot k (or the whole scene) "still": true (a deliberate frozen beat)."""
    try:
        v = ((spec or {}).get("scenes") or [])[si].get("visual") or {}
    except (IndexError, AttributeError, TypeError):
        return False
    shots = v.get("shots") if isinstance(v.get("shots"), list) else []
    sh = shots[k] if 0 <= k < len(shots) and isinstance(shots[k], dict) else {}
    return sh.get("still") is True or v.get("still") is True


def scene_gates(rep, spec=None, g=None):
    """Checklist lines [(name, value, ok)] from collect_scene_reports output. A missing report gives a passing line that
    says so (not every runtime has every report); a page that failed to load fails."""
    g = dict(GATE, **(g or {}))
    out = []
    if not rep or not rep.get("scenes"):
        return out
    if rep.get("error"):
        return [("scene3d reports", f"page failed: {rep['error']}", False)]
    # lip sync
    face = rep.get("face")
    if face is None:
        out.append(("lip sync", "not measured (no __s3FaceReport)", True))
    else:
        judged, flat, bad = [], 0, []
        for s in face:
            if (_num(s.get("frames"), 0) or 0) < g["min_frames"] or (_num(s.get("onScreen"), 1) or 0) <= g["onscreen_min"]:
                continue
            c, mv = _num(s.get("corr")), _num(s.get("mouthVar"))
            if c == 0 and (mv is None or mv >= g["mouthvar_min"]):
                flat += 1; continue  # flat speech envelope: no signal to correlate with
            judged.append(s)
            why = []
            if c is not None and c < g["corr_min"]:
                why.append(f"mouth doesn't follow the voice (corr {c:.2f} < {g['corr_min']})")
            if mv is not None and mv < g["mouthvar_min"]:
                why.append(f"mouth barely moves while talking (variance {mv:.4f})")
            if why:
                bad.append((s, why))
        if bad:
            val = "; ".join(f"scene {(s.get('scene') or 0) + 1} {_who(s)}{_at(s)}: {', '.join(w)}" for s, w in bad[:5])
            out.append(("lip sync", f"badly off in {_scenes_txt([s.get('scene') or 0 for s, _ in bad])} — {val}", False))
        else:
            cs = [_num(s.get("corr")) for s in judged if _num(s.get("corr")) is not None]
            out.append(("lip sync", f"{len(judged)} speaking stretch(es) checked" + (f", worst corr {min(cs):.2f}" if cs else "")
                        + (" (none long enough to judge)" if not judged else "") + (f"; {flat} with a flat voice envelope not judged" if flat else ""), True))
    # motion
    mot = rep.get("motion")
    ink = _ink_scenes(spec)
    if mot is None:
        out.append(("motion", "not measured (no __s3MotionReport)", True))
    else:
        bad, skipped = [], 0
        for x in mot:
            if (x.get("scene") or 0) in ink:
                skipped += 1; continue
            ln, dead = _num(x.get("len"), 0), _num(x.get("dead"), 0)
            why = []
            still = x.get("still") is True or _shot_still(spec, x.get("scene") or 0, x.get("shot") or 0)   # stillness is the joke
            if not still and dead > max(g["static_min"], ln * g["static_frac"]):
                why.append(f"frozen for {dead:.1f}s of a {ln:.1f}s shot (no camera or body motion)")
            j = next((_num(x.get(k)) for k in ("jerk", "maxJerk", "jerkiness") if _num(x.get(k)) is not None), None)
            if x.get("jerky") is True or (j is not None and g["jerk_max"] is not None and j > g["jerk_max"]):
                why.append("jerky camera/body motion" + (f" (jerk {j:.2f})" if j is not None else ""))
            if why:
                bad.append((x, why))
        if bad:
            val = "; ".join(f"scene {(x.get('scene') or 0) + 1} shot {(x.get('shot') or 0) + 1} ({x.get('type', '?')} {x.get('subject', '')}): {', '.join(w)}" for x, w in bad[:5])
            out.append(("motion", f"jerky or frozen in {_scenes_txt([x.get('scene') or 0 for x, _ in bad])} — {val}", False))
        else:
            out.append(("motion", f"{len(mot) - skipped} shot(s) checked, none frozen or jerky" + (f" ({skipped} ink-card shot(s) not judged)" if skipped else ""), True))
    # framing: a named character's head outside the safe box, or speaking with the back to the camera
    fr, bad, src = rep.get("frame"), [], []
    if fr is not None:
        src.append("frame report")
        sb = _safe_px(rep.get("frame_meta") or {})
        for x in fr:
            if isinstance(x.get("chars"), list):  # runtime shape: one item per shot, per-character records inside
                why = []
                for c in x["chars"]:
                    if not isinstance(c, dict) or c.get("nearShoulder") or not c.get("subject"):
                        continue
                    who = str(c.get("name") or "?")
                    off = _head_off(c.get("head"), sb)
                    if c.get("inSafe") is False and x.get("type") not in FRAME_WIDE and off is not None and off > g["safe_off"] * sb["w"]:
                        why.append(f"{who}'s head is outside the safe area ({off:.0f}px off at mid-shot)")
                    sf = _num(c.get("speakFacing"))
                    if c.get("speaking") and sf is not None and sf > g["back_yaw"] and x.get("type") not in FRAME_BACK_OK:
                        why.append(f"{who} speaks with the back to camera ({sf:.0f}° from the lens)")
                if x.get("cameraInside"):
                    why.append("camera inside geometry")
                if x.get("noSubject"):
                    why.append("no subject visible")
                if why:
                    bad.append((x, why))
                continue
            who = _who(x)  # flat shape (one item per character): be lenient about key names
            named = who != "?" and not x.get("extra")
            safe = next((x[k] for k in ("inSafe", "insideSafe", "inSafeArea", "safe", "headInSafe") if isinstance(x.get(k), bool)), None)
            yaw = next((_num(x.get(k)) for k in ("speakFacing", "yaw", "facing", "faceAngle", "speakerYaw") if _num(x.get(k)) is not None), None)
            why = []
            if named and safe is False:
                why.append(f"{who}'s head outside the safe area")
            if named and x.get("speaking") and yaw is not None and yaw > g["back_yaw"]:
                why.append(f"{who} speaks with the back to camera ({yaw:.0f}°)")
            if why:
                bad.append((x, why))
    if face is not None:  # the face report's median face-to-lens angle per speaking stretch
        src.append("face report")
        for s in face:
            y = _num(s.get("yaw"))
            if s.get("narrator") is True or str(s.get("speaker") or "").lower() in ("narrator", "narration"):
                continue   # a narrator line mouthed on screen is nobody's speech: never "speaks with the back to camera"
            if (_num(s.get("frames"), 0) or 0) >= g["min_frames"] and (_num(s.get("onScreen"), 1) or 0) > g["onscreen_min"] and y is not None and y > g["back_yaw"]:
                bad.append((s, [f"{_who(s)} speaks with the back to camera (face {y:.0f}° from the lens)"]))
    if not src:
        out.append(("framing", "not measured (no __s3FrameReport / __s3FaceReport)", True))
    elif bad:
        val = "; ".join(f"scene {(x.get('scene') or 0) + 1}{_at(x)}: {', '.join(w)}" for x, w in bad[:5])
        out.append(("framing", f"problems in {_scenes_txt([x.get('scene') or 0 for x, _ in bad])} — {val}", False))
    else:
        out.append(("framing", "speakers face the camera" + (", heads in the safe area" if fr is not None else " (head safe-area check needs __s3FrameReport: not in this runtime yet)"), True))
    return out


def scene_report_md(rep):
    """A short markdown section for qa/report.md."""
    if not rep or not rep.get("scenes"):
        return []
    lines = ["", "## scene3d quality reports", f"scenes checked: {', '.join(str(i + 1) for i in rep['scenes'])} (sampled at {rep.get('fps', REPORT_FPS)} fps)"]
    for s in (rep.get("face") or [])[:40]:
        lines.append(f"- face: scene {(s.get('scene') or 0) + 1} {_who(s)} {fmt_ts(_num(s.get('t0'), 0))}–{fmt_ts(_num(s.get('t1'), 0))}: corr {s.get('corr')}, "
                     f"mouthVar {s.get('mouthVar')}, yaw {s.get('yaw')}, on screen {s.get('onScreen')}")
    for x in (rep.get("motion") or [])[:60]:
        lines.append(f"- motion: scene {(x.get('scene') or 0) + 1} shot {(x.get('shot') or 0) + 1} {x.get('type')} {x.get('subject', '')}: {x.get('len')}s, "
                     f"dead {x.get('dead')}s" + (f", speaker {x.get('speaker')} yaw {x.get('speakerYaw')}" if x.get("speaker") else ""))
    if rep.get("frame") is not None:
        lines.append(f"- frame report: {len(rep['frame'])} item(s)")
    lines += [f"- note: {n}" for n in rep.get("notes") or []]
    return lines


def scene_reports(pd, spec, tl, plan, force=False, **kw):
    """Cached collect_scene_reports (qa/scene_reports.json, keyed by the render plan's video key)."""
    f = pd / "qa" / "scene_reports.json"
    old = read_json(f)
    if not force and old and old.get("key") == plan.get("video_key") and old.get("scenes") == report_scenes(spec):
        return old
    rep = collect_scene_reports(pd, spec, tl, plan, **kw)
    f.parent.mkdir(parents=True, exist_ok=True)
    write_json(f, rep, indent=1)
    return rep


def _sheets(shots, tl, qd, prefix, w, h):
    """Per-chapter contact sheets (≤24 frames each) + one overview sheet (≤24 frames sampled evenly)."""
    if not shots:
        return None
    keys = sorted(shots)
    multi = len(tl["chapters"]) > 1
    if multi:
        for ci, c in enumerate(tl["chapters"]):
            mine = [k for k in keys if c["scenes"][0] <= k < c["scenes"][1]]
            if mine:
                contact_sheet([shots[k] for k in _sample(mine, 24)], qd / f"{prefix}_ch{ci + 1:02d}.jpg", w, h)
    name = "contact_sheet.jpg" if prefix == "contact" else f"{prefix}_contact_sheet.jpg"
    return contact_sheet([shots[k] for k in _sample(keys, 24)], qd / name, w, h)


def _sample(xs, n):
    if len(xs) <= n:
        return list(xs)
    return [xs[round(i * (len(xs) - 1) / (n - 1))] for i in range(n)]


def contact_sheet(shots, out, w, h):
    from PIL import Image, ImageDraw, ImageFont
    cols = 4 if w >= h else 6
    tw = 480 if w >= h else 270
    th = int(tw * h / w)
    rows = math.ceil(len(shots) / cols)
    sheet = Image.new("RGB", (cols * tw + (cols + 1) * 10, rows * (th + 34) + 10), (20, 20, 24))
    try:
        font = ImageFont.truetype("Arial.ttf", 18)
    except Exception:
        try:
            font = ImageFont.truetype("DejaVuSans.ttf", 18)
        except Exception:
            font = ImageFont.load_default()
    d = ImageDraw.Draw(sheet)
    for k, (f, label) in enumerate(shots):
        im = Image.open(f).convert("RGB").resize((tw, th))
        x, y = 10 + (k % cols) * (tw + 10), 10 + (k // cols) * (th + 34)
        sheet.paste(im, (x, y))
        d.text((x + 2, y + th + 6), label, fill=(220, 220, 230), font=font)
    sheet.save(out, quality=88)
    return out


# ----------------------------------------------------------------------------- render (parallel, cached, resumable)
def _static_runs(mask, f0, fps):
    """Static stretches (page-local frames, >= 2 s) for QA's "nothing moves for 20 s" check."""
    if not mask:
        return None
    runs, k = [], 0
    while k < len(mask):
        j = k + 1
        while j < len(mask) and mask[j]:
            j += 1
        if j - k >= 2 * fps:
            runs.append([f0 + k, f0 + j])
        k = j
    return runs


def _ff_finish(job, results):
    """Wait for a unit's encoder, verify it, publish the segment and report the unit. Runs one unit behind the
    capture loop, so x264's end-of-unit flush overlaps the next unit's capture instead of stalling the worker."""
    ff, tmp, out, task, st, runs = job
    a = time.perf_counter()
    err = ff.stderr.read().decode(errors="replace")
    if ff.wait() != 0:
        raise RuntimeError("ffmpeg failed: " + err[-800:])
    if not tmp.exists() or tmp.stat().st_size == 0:
        raise RuntimeError(f"ffmpeg wrote no output for frames {task['f0']}–{task['f1']}")
    st["prof"]["ffwait"] += time.perf_counter() - a
    st["t"][1] = time.time()
    write_json(out.with_suffix(".json"), {"f0": task["f0"], "f1": task["f1"], "runs": runs})
    os.replace(tmp, out)
    results.put(("ok", task["i"], st))


def _rworker(tasks, results, counter, gpu, w, h):
    """Long-lived render worker: one browser, pages reused per chapter; renders units pulled from `tasks`.
    Every task gets exactly one result ("ok" only after its encoder exited 0 and the segment was published)."""
    import base64
    from playwright.sync_api import sync_playwright
    ppid = os.getppid()
    if os.environ.get("STUDIO_LOW_POWER") == "1":
        be_gentle()
    t_boot0, boot_epoch = time.perf_counter(), time.time()
    pw = sync_playwright().start()
    browser, cur, pending = None, None, None

    def flush():
        nonlocal pending
        job, pending = pending, None
        if job:
            try:
                _ff_finish(job, results)
            except Exception as e:
                if job[0].poll() is None:
                    job[0].kill()
                results.put(("err", job[3]["i"], f"{type(e).__name__}: {e}"[:2000]))
    try:
        browser = launch_browser(pw, gpu=gpu)
        while True:
            task = tasks.get()
            if task is None:
                break
            ff = None
            tp = time.perf_counter()
            try:
                if cur is None or cur["html"] != task["html"]:
                    if cur:
                        cur["pg"].close()
                    _, pg = open_page(task["html"], w, h, pw, browser=browser)
                    cur = {"html": task["html"], "pg": pg, "cdp": pg.context.new_cdp_session(pg), "nerr": 0,
                           "static": pg.evaluate("typeof window.__staticUntil === 'function' ? 'until' : (typeof window.__isStatic === 'function' ? 'pair' : '')")}
                    check_page(pg, task.get("scene0", 0), f"chapter page {task['page'] + 1}")
                pg, cdp, fps = cur["pg"], cur["cdp"], task["fps"]
                t_open = time.perf_counter() - tp
                f0, f1 = task["f0"], task["f1"]
                out = Path(task["out"]); tmp = out.with_name(out.stem + ".part.mp4")
                ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(fps), "-c:v", "png" if task["cap"] == "png" else "mjpeg", "-i", "-",
                                       *task["enc"], "-r", str(fps), "-video_track_timescale", str(fps * 1000), str(tmp)],
                                      stdin=subprocess.PIPE, stderr=subprocess.PIPE)
                mask = None  # mask[k] = 1: frame f0+k is pixel-identical to the previous one → reuse the capture
                if os.environ.get("STUDIO_STATIC") == "0":
                    pass
                elif cur["static"] == "until":
                    mask = pg.evaluate("""([a, b, fps]) => { const r = new Array(b - a).fill(0); let f = a;
                        while (f < b) { const u = window.__staticUntil(f / fps); let g = f + 1;
                          while (g < b && g / fps < u - 1e-6) { r[g - a] = 1; g++; } f = g; } return r; }""", [f0, f1, fps])
                elif cur["static"] == "pair":
                    mask = pg.evaluate("([a, b, fps]) => { const r = [0]; for (let f = a + 1; f < b; f++) r.push(window.__isStatic((f - 1) / fps, f / fps) ? 1 : 0); return r; }",
                                       [f0, f1, fps])
                shot_args = {"format": "png", "optimizeForSpeed": True} if task["cap"] == "png" else {"format": "jpeg", "quality": 92, "optimizeForSpeed": True}
                if task.get("scale", 1) != 1:  # draft: same CSS layout, captured at scale x device pixels
                    shot_args["clip"] = {"x": 0, "y": 0, "width": w, "height": h, "scale": task["scale"]}
                prev, lasth, st = None, None, {"captured": 0, "reused": 0, "identical": 0}
                pf = {"open": t_open, "seek": 0.0, "shot": 0.0, "pipe": 0.0, "ffwait": 0.0}
                pc = time.perf_counter
                for f in range(f0, f1):
                    if prev is not None and mask and mask[f - f0]:
                        data = prev; st["reused"] += 1
                    else:
                        a = pc()
                        r = cdp.send("Runtime.evaluate", {"expression": f"window.seek({f / fps!r})", "awaitPromise": True})
                        if r.get("exceptionDetails"):
                            raise RuntimeError("seek failed: " + json.dumps(r["exceptionDetails"])[:500])
                        b_ = pc()
                        data = base64.b64decode(cdp.send("Page.captureScreenshot", shot_args)["data"])
                        pf["seek"] += b_ - a; pf["shot"] += pc() - b_
                        if not data:
                            raise RuntimeError(f"empty screenshot at frame {f}")
                        st["captured"] += 1
                        st["identical"] += data == lasth  # memcmp: ~free, unlike hashing every frame
                        lasth = data
                    a = pc()
                    try:
                        ff.stdin.write(data)
                    except BrokenPipeError:
                        ff.wait(timeout=10)
                        raise RuntimeError("ffmpeg exited early: " + ff.stderr.read().decode(errors="replace")[-800:])
                    pf["pipe"] += pc() - a
                    prev = data
                    if (f - f0) % 10 == 9:
                        # fail fast: a new error on the page (a scene's update threw, an uncaught exception) stops the
                        # render here instead of encoding error cards / blank frames for the rest of the video
                        ne = cdp.send("Runtime.evaluate", {"expression": "(window.__errors || []).length", "returnByValue": True})
                        n_now = ((ne.get("result") or {}).get("value") or 0) + len(getattr(pg, "_studio_errs", []))
                        if n_now != cur["nerr"]:
                            cur["nerr"] = n_now
                            check_page(pg, task.get("scene0", 0), f"chapter page {task['page'] + 1}, frame {f}")
                        with counter.get_lock():
                            counter.value += 10
                        if os.getppid() != ppid:  # parent died: stop instead of rendering orphaned work
                            raise SystemExit(1)
                ff.stdin.close()
                with counter.get_lock():
                    counter.value += (f1 - f0) % 10
                st["prof"] = pf
                st["t"] = [tp - t_boot0 + boot_epoch, 0.0, os.getpid()]  # wall-clock span of this unit (profiling)
                job = (ff, tmp, out, task, st, _static_runs(mask, f0, fps))
                ff = None
                flush()  # previous unit's encoder has had a whole unit of capture time to finish
                pending = job
            except BaseException as e:
                if ff and ff.poll() is None:
                    ff.kill()
                flush()
                if isinstance(e, (SystemExit, KeyboardInterrupt)):
                    raise
                results.put(("err", task["i"], f"{type(e).__name__}: {e}"[:2000]))
                try:
                    cur["pg"].close()
                except Exception:
                    pass
                cur = None
        flush()
    finally:
        if pending and pending[0].poll() is None:
            pending[0].kill()
        try:
            browser and browser.close()
        except Exception:
            pass
        try:
            pw.stop()
        except Exception:
            pass


def _sysctl(name):
    try:
        return int(subprocess.run(["sysctl", "-n", name], capture_output=True, text=True, timeout=3).stdout.strip())
    except (ValueError, OSError, subprocess.SubprocessError):
        return 0


_MACHINE = {}


def machine():
    """Core topology, available memory (GB) and power state, probed once per process."""
    if _MACHINE:
        return _MACHINE
    ncpu = os.cpu_count() or 4
    pc = ec = 0
    total = avail = 0.0
    battery = lowpower = False
    if sys.platform == "darwin":
        pc, ec = _sysctl("hw.perflevel0.physicalcpu"), _sysctl("hw.perflevel1.physicalcpu")
        total = _sysctl("hw.memsize") / 1e9
        try:
            vm = subprocess.run(["vm_stat"], capture_output=True, text=True, timeout=3).stdout
            page = int(re.search(r"page size of (\d+)", vm).group(1))
            pages = {k: int(v) for k, v in re.findall(r"Pages (free|inactive|speculative|purgeable):\s+(\d+)", vm)}
            avail = sum(pages.values()) * page / 1e9
            pm = subprocess.run(["pmset", "-g", "batt"], capture_output=True, text=True, timeout=3).stdout
            battery = "Battery Power" in pm
            lowpower = bool(re.search(r"lowpowermode\s+1", subprocess.run(["pmset", "-g"], capture_output=True, text=True, timeout=3).stdout))
        except (AttributeError, OSError, subprocess.SubprocessError):
            pass
    else:
        try:
            mi = dict(re.findall(r"(\w+):\s+(\d+) kB", Path("/proc/meminfo").read_text()))
            total, avail = int(mi["MemTotal"]) / 1e6, int(mi.get("MemAvailable", mi["MemFree"])) / 1e6
        except (OSError, KeyError):
            pass
        try:
            battery = any(Path(d, "online").read_text().strip() == "0" for d in Path("/sys/class/power_supply").glob("A*") if Path(d, "online").exists())
        except OSError:
            pass
    if not total:
        try:
            total = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 1e9
        except (ValueError, OSError, AttributeError):
            total = 8.0
    _MACHINE.update(ncpu=ncpu, pcores=pc, ecores=ec, mem_total=round(total, 1), mem_avail=round(avail or total * 0.5, 1),
                    battery=battery, lowpower_os=lowpower)
    return _MACHINE


def low_power():
    """STUDIO_LOW_POWER=1/0 forces; otherwise auto: on battery or macOS Low Power Mode."""
    v = os.environ.get("STUDIO_LOW_POWER", "auto").lower()
    if v in ("1", "on", "true", "yes"):
        return True
    if v in ("0", "off", "false", "no"):
        return False
    m = machine()
    return m["battery"] or m["lowpower_os"]


def be_gentle():
    """Low-power mode for this process and everything it spawns: lower CPU priority (nice 10, inherited by Chrome/ffmpeg).
    Fewer workers (default_workers) is what saves the battery; PRIO_DARWIN_BG was measured to starve renders
    (>10x slower on a busy machine), so it is not used."""
    try:
        os.setpriority(os.PRIO_PROCESS, 0, max(10, os.getpriority(os.PRIO_PROCESS, 0)))
    except (OSError, AttributeError):
        pass


RENDER_GB, TTS_GB = 0.75, 0.7  # measured resident cost per render worker (Chrome tab + ffmpeg) / Kokoro process


def default_workers(kind="render"):
    """Workers sized by performance cores and *available* memory (not physical).
    Measured on 6P+12E (M5 Pro): ~9 render workers is the knee; more contend for CPU (x264 + PNG decode)."""
    m = machine()
    if m["pcores"]:
        n = m["pcores"] + m["ecores"] // 4
    else:
        n = m["ncpu"] // 2 + (0 if use_gpu() or kind == "tts" else 2)
    n = min(n, 10 if kind == "render" else 9)
    per = RENDER_GB if kind == "render" else TTS_GB
    n = min(n, max(1, int((m["mem_avail"] - 1.5) / per)))
    if low_power():
        n = min(n, max(2, (m["pcores"] or m["ncpu"] // 2) // 2))
    return max(1, n)


def _count_frames(path):
    """Video packet count from the container index (fast: no decoding); None if ffprobe is unavailable."""
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries", "stream=nb_read_packets",
                            "-of", "csv=p=0", str(path)], capture_output=True, text=True, timeout=120)
        return int(r.stdout.strip().split(",")[0]) if r.returncode == 0 else None
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


# Draft profile (`--draft`): same layout, rasterized at 2/3 scale (1080x1920 -> 720x1280) with a lighter encode.
# Its units live in render/units-draft under their own keys, so drafts never evict or mix with final units.
DRAFT = {"scale": 2 / 3, "preset": "veryfast", "crf": "21", "v": 1}


def _draft_plan(plan):
    """The render plan for the draft profile: same units and frame ranges, smaller frames, separate cache keys."""
    sc = float(os.environ.get("STUDIO_DRAFT_SCALE") or DRAFT["scale"])
    prof = dict(DRAFT, scale=sc)
    w, h = (int(round(plan["w"] * sc / 2)) * 2, int(round(plan["h"] * sc / 2)) * 2)
    args = list(plan["encoder"]["args"])
    for flag, val in (("-preset", prof["preset"]), ("-crf", prof["crf"])):
        if flag in args:
            args[args.index(flag) + 1] = val
    enc = dict(plan["encoder"], args=args, draft=prof)
    # the stage keeps its CSS size (identical layout); screenshots are taken at `scale`
    return dict(plan, encoder=enc, scale=sc, out_w=w, out_h=h, units=[dict(u, key=H(u["key"], "draft", prof)) for u in plan["units"]],
                video_key=H(plan["video_key"], "draft", prof))


def cmd_render(pd, workers=None, chapters=None, force=False, draft=False):
    import multiprocessing as mp
    spec = resolve_spec(pd)
    tl = load_timeline(pd, spec)
    rd = pd / "render"
    plan = read_json(rd / "plan.json")
    if not plan or plan.get("tl_key") != tl.get("key"):
        die("render plan missing or stale — run `studio build` (or `studio make`)")
    ud = rd / "units"
    if draft:
        plan, ud = _draft_plan(plan), rd / "units-draft"
        log(f"draft profile: {plan['out_w']}x{plan['out_h']} (not a final render; run without --draft for {plan['w']}x{plan['h']})")
    ud.mkdir(parents=True, exist_ok=True)
    for p in _safe_listdir(pd, ud):  # leftovers from a killed run
        if p.name.endswith(".part.mp4"):
            safe_rm(pd, p)
    fps, units = plan["fps"], plan["units"]
    sel = _chapter_list(chapters, tl)
    if sel or force:
        for u in units:
            hit = force or any(int(round(tl["chapters"][c - 1]["start"] * fps)) < u["g1"] and
                               int(round((tl["chapters"][c - 1]["start"] + tl["chapters"][c - 1]["dur"]) * fps)) > u["g0"] for c in sel)
            if hit and (ud / f"{u['key']}.mp4").exists():
                safe_rm(pd, ud / f"{u['key']}.mp4")
    todo = [dict(u, i=k, out=str(ud / f"{u['key']}.mp4"), fps=fps, scene0=(plan["pages"][u["page"]].get("scenes") or [0])[0], enc=plan["encoder"]["args"], cap=plan["encoder"].get("capture", "jpeg"), scale=plan.get("scale", 1)) for k, u in enumerate(units)
            if not (ud / f"{u['key']}.mp4").exists()]
    nframes = plan["frames"]
    tframes = sum(u["f1"] - u["f0"] for u in todo)
    t0 = time.time()
    stats = {"captured": 0, "reused": 0, "identical": 0}
    prof, spans = {}, []
    if todo:
        workers = max(1, min(workers or default_workers(), len(todo)))
        pages_todo = sorted({u["page"] + 1 for u in todo})
        log(f"rendering {tframes} frames @ {plan.get('out_w', plan['w'])}x{plan.get('out_h', plan['h'])} {fps}fps with {workers} workers… "
            f"({len(todo)}/{len(units)} units stale; chapters {','.join(map(str, pages_todo)) if plan['pages'][0]['title'] else 'all'}; "
            f"{len(units) - len(todo)} cached)")
        # page by page (a worker switching pages pays a page load), longest units first within a page: the queue's
        # tail is then made of short units, so workers finish together instead of a few stragglers (LPT scheduling)
        todo.sort(key=lambda u: (u["page"], -(u["f1"] - u["f0"]), u["f0"]))
        ctx = mp.get_context("spawn")
        tasks, results, counter = ctx.Queue(), ctx.Queue(), ctx.Value("l", 0)
        for u in todo:
            tasks.put(u)
        for _ in range(workers):
            tasks.put(None)
        procs = [ctx.Process(target=_rworker, args=(tasks, results, counter, use_gpu(), plan["w"], plan["h"]), daemon=True) for _ in range(workers)]
        for p in procs:
            p.start()
        done, last, errors = 0, 0, []
        import queue
        try:
            while done < len(todo):
                try:
                    kind, i, payload = results.get(timeout=1.0)
                except queue.Empty:
                    if not any(p.is_alive() for p in procs) and results.empty():
                        errors.append("render workers exited unexpectedly"); break
                else:
                    done += 1
                    if kind == "err":
                        errors.append(f"unit {i} (frames {units[i]['g0']}–{units[i]['g1']}): {payload}")
                        break
                    for k in ("captured", "reused", "identical"):
                        stats[k] += payload[k]
                    for k, v in payload.get("prof", {}).items():
                        prof[k] = prof.get(k, 0.0) + v
                    if "t" in payload:
                        spans.append(payload["t"])
                if time.time() - last > 2:
                    last = time.time()
                    fr = counter.value
                    el = time.time() - t0
                    rate = fr / el if el > 0 else 0
                    eta = (tframes - fr) / rate if rate > 0 else 0
                    msg = f"{fr}/{tframes} frames, {rate:.0f} fps, ~{eta:.0f}s left"
                    progress("render", fr / max(1, tframes), msg)
                    if not _PROG["on"]:
                        print(f"\r[studio]   {msg}   ", end="", flush=True)
        except KeyboardInterrupt:
            for p in procs:
                p.terminate()
            die("render interrupted — finished units are kept; run the same command to resume")
        if not _PROG["on"]:
            print()
        if errors:
            for p in procs:
                p.terminate()
            die("render failed (finished units are kept; fix and re-run to resume):\n" + "\n".join(errors))
        for p in procs:
            p.join(timeout=30)
        el = time.time() - t0
        log(f"  {tframes} frames in {el:.0f}s = {tframes / max(el, 1e-6):.0f} fps "
            f"(captured {stats['captured']}, reused-static {stats['reused']}, byte-identical consecutive {stats['identical']})")
        if os.environ.get("STUDIO_PROFILE") and prof:  # worker-seconds per stage, summed over workers
            cap = max(1, stats["captured"])
            log("  profile (ms per captured frame, per worker): " + "  ".join(f"{k} {v / cap * 1000:.1f}" for k, v in prof.items()))
            if spans:
                log(f"  profile: first unit starts {min(x[0] for x in spans) - t0:.2f}s, last unit ends {max(x[1] for x in spans) - t0:.2f}s, "
                    f"first worker idle at {min(max(b for _, b, q in spans if q == p) for p in {q for *_, q in spans}) - t0:.2f}s")
    else:
        log(f"rendering 0 frames — all {len(units)} units cached")
    # assemble without re-encoding
    vk = rd / "video.key"
    video = rd / "video.mp4"
    if not (video.exists() and vk.exists() and vk.read_text() == plan["video_key"]):
        lst = ud / "list.txt"
        # exact per-unit durations: the demuxer would otherwise use the mp4 header's millisecond-rounded duration,
        # which drifts by up to 0.7 ms per join for units that aren't whole milliseconds long
        lst.write_text("".join(f"file '{u['key']}.mp4'\nduration {(u['f1'] - u['f0']) / plan['fps']:.9f}\n" for u in units))
        tmp = rd / "video.part.mp4"
        run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(tmp)])  # intermediate: mix remuxes with faststart
        got = _count_frames(tmp)
        if got is not None and got != nframes:  # a unit lost frames: never hand a short video to mix
            safe_rm(pd, tmp)
            die(f"render produced {got} frames, expected {nframes} — re-run with --force")
        os.replace(tmp, video)
        vk.write_text(plan["video_key"])
    live = {f"{u['key']}{x}" for u in units for x in (".mp4", ".json")}
    for p in _safe_listdir(pd, ud):  # keep the cache bounded to the current plan
        if p.suffix in (".mp4", ".json") and p.name not in live:
            safe_rm(pd, p)
    progress("render", 1, "video assembled")
    log(f"video rendered in {time.time() - t0:.0f}s -> {video} ({nframes} frames, {nframes / fps:.1f}s)")
    return video


# ----------------------------------------------------------------------------- music
MOODS = {
    # (bpm, chords as semitone stacks from A3=0, pulse, brightness)
    "calm": (72, [[3, 7, 10, 14], [0, 3, 7, 10], [-4, 0, 3, 7], [-2, 2, 5, 9]], "none", 0.5),
    "focus": (90, [[0, 3, 7, 12], [-4, 0, 3, 8], [3, 7, 10, 15], [-2, 2, 5, 10]], "arp", 0.55),
    "upbeat": (112, [[3, 7, 10, 15], [-2, 2, 5, 10], [0, 3, 7, 12], [-4, 0, 3, 8]], "drive", 0.75),
    "tense": (84, [[0, 3, 7, 12], [1, 4, 8, 13], [0, 3, 7, 12], [-2, 1, 5, 10]], "pulse", 0.4),
    "epic": (80, [[0, 3, 7, 12], [-4, 0, 3, 8], [-7, -3, 0, 5], [-2, 2, 5, 10]], "swell", 0.6),
    "wonder": (76, [[5, 9, 12, 16], [3, 7, 10, 14], [0, 4, 7, 11], [-2, 2, 5, 9]], "arp", 0.65),
}
# per-mood texture families: long videos rotate through these so the bed never sounds like one loop
TEXTURES = {"calm": ["none", "arp", "none", "pulse"], "focus": ["arp", "none", "pulse", "arp"], "upbeat": ["drive", "arp", "drive", "none"],
            "tense": ["pulse", "none", "pulse", "arp"], "epic": ["swell", "none", "swell", "arp"], "wonder": ["arp", "none", "swell", "arp"]}
PROGRESSIONS = [[0, 1, 2, 3], [0, 2, 1, 3], [2, 3, 0, 1], [0, 3, 2, 1], [1, 2, 3, 0]]
TRANSPOSE = [0, 2, -3, 5, -2, 3, -5, 1]


def synth_section(dur, mood="focus", seed=1, transpose=0, order=(0, 1, 2, 3), pulse=None, bright=None, fade_in=2.5, fade_out=2.5):
    """One stretch of the bed (bounded memory: a few minutes at most). Returns float32 (n, 2) at 44.1 kHz."""
    import numpy as np
    bpm, chords, pulse0, bright0 = MOODS.get(mood, MOODS["focus"])
    pulse = pulse or pulse0
    bright = bright0 if bright is None else bright
    chords = [[x + transpose for x in chords[i % len(chords)]] for i in order]
    beat = 60 / bpm
    bar = beat * 4
    n = int(dur * MSR)
    out = np.zeros((n, 2), dtype=np.float32)
    f = lambda semi: 220.0 * 2 ** (semi / 12)
    rng = np.random.default_rng(seed)
    nbars = int(math.ceil(dur / bar))
    for b in range(nbars):
        ch = chords[b % len(chords)]
        a0, a1 = int(b * bar * MSR), min(n, int((b + 1) * bar * MSR + 0.6 * MSR))
        if a0 >= n:
            break
        tt = (np.arange(a0, a1) / MSR - b * bar).astype(np.float32)
        env = np.minimum(1, tt / 0.6) * np.minimum(1, np.maximum(0, (bar + 0.6 - tt) / 0.9))
        pad = np.zeros_like(tt)
        for semi in ch:
            fr = f(semi - 12)
            for det in (-0.12, 0.0, 0.11):
                ph = rng.random() * 6.28
                pad += np.sin(2 * np.pi * fr * (1 + det / 100) * tt + ph) * 0.6 + 0.18 * np.sin(4 * np.pi * fr * (1 + det / 100) * tt + ph) * bright
        pad *= env * 0.035
        bass = np.sin(2 * np.pi * f(ch[0] - 24) * tt) * env * 0.09
        seg = pad + bass
        if pulse in ("arp", "drive"):
            step = beat / 2
            for k in range(int(bar / step)):
                s0 = int(k * step * MSR)
                L = min(len(tt) - s0, int(0.5 * MSR))
                if L <= 0:
                    continue
                note = ch[k % len(ch)] + (12 if k % 4 == 3 else 0)
                tl_ = np.arange(L) / MSR
                seg[s0:s0 + L] += (np.sin(2 * np.pi * f(note) * tl_) + 0.3 * np.sin(4 * np.pi * f(note) * tl_)) * np.exp(-tl_ * 9) * (0.05 if pulse == "arp" else 0.04)
        if pulse == "drive":
            for k in range(4):
                s0 = int(k * beat * MSR)
                L = min(len(tt) - s0, int(0.25 * MSR))
                if L <= 0:
                    continue
                tl_ = np.arange(L) / MSR
                seg[s0:s0 + L] += np.sin(2 * np.pi * (55 + 90 * np.exp(-tl_ * 30)) * tl_) * np.exp(-tl_ * 14) * 0.22
                if k % 2:
                    hs = int(0.5 * beat * MSR)
                    L2 = min(len(tt) - s0 - hs, int(0.06 * MSR))
                    if L2 > 0:
                        seg[s0 + hs:s0 + hs + L2] += rng.standard_normal(L2) * np.exp(-np.arange(L2) / MSR * 60) * 0.02
        if pulse == "pulse":
            for k in range(8):
                s0 = int(k * beat / 2 * MSR)
                L = min(len(tt) - s0, int(0.18 * MSR))
                if L > 0:
                    tl_ = np.arange(L) / MSR
                    seg[s0:s0 + L] += np.sin(2 * np.pi * f(ch[0] - 12) * tl_) * np.exp(-tl_ * 18) * 0.06
        if pulse == "swell":
            seg *= 0.7 + 0.5 * np.sin(np.pi * np.clip(tt / bar, 0, 1))
        out[a0:a1, 0] += seg
        out[a0:a1, 1] += seg
    d = int(0.011 * MSR)
    out[d:, 1] = 0.85 * out[d:, 1] + 0.15 * out[:-d, 0]
    k = 0.18
    try:
        from scipy.signal import lfilter
        for c in range(2):
            out[:, c] = lfilter([k], [1, k - 1], out[:, c]).astype(np.float32)
    except Exception:
        for c in range(2):
            acc, x = 0.0, out[:, c]
            for i in range(len(x)):
                acc += k * (x[i] - acc); x[i] = acc
    rms = float(np.sqrt(np.mean(out ** 2))) or 1e-6
    out *= 0.12 / rms  # equal loudness across sections
    out = np.tanh(out * 1.4) / 1.4
    fi, fo = int(fade_in * MSR), int(fade_out * MSR)
    if fi:
        out[:fi] *= np.sin(np.linspace(0, np.pi / 2, fi))[:, None] ** 2
    if fo:
        out[-fo:] *= np.cos(np.linspace(0, np.pi / 2, fo))[:, None] ** 2
    return out


def _music_job(a):
    if os.environ.get("STUDIO_LOW_POWER") == "1":
        be_gentle()
    dur, mood, seed, tr, order, pulse, bright, fi, fo = a
    import numpy as np
    x = synth_section(dur, mood, seed, tr, order, pulse, bright, fade_in=fi, fade_out=fo)
    return np.asarray(x, dtype=np.float32)


def synth_music(total, mood="focus", seed=1):
    """Single-section bed (kept for short videos and for callers of the old API)."""
    x = synth_section(total + 1, mood, seed, fade_in=2.5, fade_out=3.5)
    return x, MSR


def music_sections(tl, mood, seed):
    """Plan of bed sections: per chapter, split into ~75 s parts, each a different key/progression/texture."""
    total = tl["total"]
    chs = tl.get("chapters") or [{"start": 0, "dur": total}]
    tex = TEXTURES.get(mood, TEXTURES["focus"])
    secs = []
    for ci, c in enumerate(chs):
        a = c["start"]
        b = chs[ci + 1]["start"] if ci + 1 < len(chs) else total
        L = b - a
        n = max(1, round(L / 75))
        for pi in range(n):
            secs.append({"a": a + L * pi / n, "b": a + L * (pi + 1) / n, "ci": ci, "pi": pi,
                         "transpose": TRANSPOSE[ci % len(TRANSPOSE)] if len(chs) > 1 else 0,
                         "order": PROGRESSIONS[(ci + 2 * pi) % len(PROGRESSIONS)] if (len(chs) > 1 or n > 1) else [0, 1, 2, 3],
                         "pulse": tex[(ci + pi) % len(tex)] if (len(chs) > 1 or n > 1) else None,
                         "bright": None if pi % 2 == 0 else max(0.3, MOODS.get(mood, MOODS["focus"])[3] - 0.12),
                         "seed": seed + 7919 * ci + 31 * pi})
    return secs


def _tune_moods():
    try:
        import music_tunes
        return set(music_tunes.TUNE_MOODS)
    except Exception:
        return set()


def _music_off(m):
    return m in (False, None, "none", "off", "") or (isinstance(m, dict) and str(m.get("mood", "")).lower() in ("none", "off"))


def cmd_music(pd, spec=None):
    import numpy as np
    spec = resolve_spec(pd, spec)
    ad = pd / "audio"; ad.mkdir(exist_ok=True)
    dst, key_f = ad / "music.flac", ad / "music.key"
    m = spec.get("music", {"mood": "focus"})
    if _music_off(m):
        for p in (dst, key_f, ad / "music.wav"):
            safe_rm(pd, p)
        log("music: none"); progress("music", 1, "no music"); return None
    m = m if isinstance(m, dict) else {"mood": m}
    tl = load_timeline(pd, spec, check=False)
    total = tl["total"]
    if m.get("file"):
        src = Path(m["file"]).expanduser()
        src = src if src.is_absolute() else pd / src
        if not src.exists():
            die(f"music file not found: {src}")
        key = H("file", file_digest(src), total)
        if not (dst.exists() and key_f.exists() and key_f.read_text() == key):
            run(["ffmpeg", "-y", "-loglevel", "error", "-stream_loop", "-1", "-i", str(src), "-t", str(total), "-ar", str(MSR), "-ac", "2",
                 "-af", f"afade=t=in:d=2,afade=t=out:st={max(0, total - 3)}:d=3", str(dst)])
            key_f.write_text(key)
        log("music: using", src); return dst
    mood = m.get("mood", "focus")
    seed = int(hashlib.sha1(spec.get("title", "x").encode()).hexdigest()[:6], 16)
    if mood == "sting":  # music_sting.py: room tone, then the jazzy guitar sting entering on the closing line (met-me shorts)
        import music_sting
        st = float((tl.get("scenes") or [{"start": 0.0}])[-1]["start"])
        key = H("sting-1", seed, total, st, file_digest(Path(music_sting.__file__)))
        if dst.exists() and key_f.exists() and key_f.read_text() == key:
            log("music: cached sting"); progress("music", 1, "music cached"); return dst
        x = np.asarray(music_sting.synth_sting(total, st, seed=7 + seed % 97), dtype=np.float32)
        x = np.stack([x, x], 1) if x.ndim == 1 else x
        tmp = ad / "music.part.flac"
        ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "s16le", "-ar", str(MSR), "-ac", "2", "-i", "-", "-c:a", "flac", str(tmp)],
                              stdin=subprocess.PIPE)
        ff.stdin.write((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes()); ff.stdin.close()
        if ff.wait() != 0:
            die("music encode failed")
        os.replace(tmp, dst); key_f.write_text(key); safe_rm(pd, ad / "music.wav")
        log(f"music: sting at {st:.1f}s of {total:.0f}s"); progress("music", 1, "music ready"); return dst
    if mood in ("cutscene-bed", "ps2cutscene"):  # audio profile ps2cutscene: continuous original bed + set ambience + ride
        import music_sting, audio_profiles
        ride = float(m.get("ride", 1.5))
        loop = bool(m.get("loop") or spec.get("loop"))
        if str(m.get("bed", "")).lower() not in ("synth", "off"):  # the produced-music library (engine/music_library.py)
            try:
                import music_library
                lib_key = H("libbed-1", music_library.library_digest(), music_library.mood_for(spec, m), m.get("track"), m.get("generate"),
                            music_library.H_key(spec), ride, loop,
                            [[s["start"], s["dur"], [[p["start"], p["end"]] for p in s.get("phrases") or []]] for s in tl["scenes"]],
                            total, file_digest(Path(music_library.__file__)), file_digest(Path(music_sting.__file__)))
                if dst.exists() and key_f.exists() and key_f.read_text() == lib_key:
                    log("music: cached library bed"); progress("music", 1, "music cached"); return dst
                x, info = music_library.bed_for_timeline(tl, spec, m, ride_db=ride, loop=loop)
            except Exception as e:  # the library must never break a render
                x, info = None, f"{type(e).__name__}: {str(e)[:120]}"
            if x is not None:
                tmp = ad / "music.part.flac"
                ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "s16le", "-ar", str(MSR), "-ac", "2", "-i", "-", "-c:a", "flac", str(tmp)],
                                      stdin=subprocess.PIPE)
                ff.stdin.write((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes()); ff.stdin.close()
                if ff.wait() != 0:
                    die("music encode failed")
                os.replace(tmp, dst); key_f.write_text(lib_key); safe_rm(pd, ad / "music.wav")
                write_json(ad / "music.json", info)
                log(f"music: library bed '{info['track']}' ({info['mood']}, {info['source']}; {info['licence']}), {total:.0f}s, ride {ride:g} dB")
                progress("music", 1, "music ready"); return dst
            print(f"music: library bed unavailable ({info}); using the synth bed", flush=True)
        safe_rm(pd, ad / "music.json")
        sets = audio_profiles.scene_sets(spec) if m.get("ambience", True) else None
        key = H("bed-1", seed, ride, loop, sets, [[s["start"], s["dur"], [[p["start"], p["end"]] for p in s.get("phrases") or []]] for s in tl["scenes"]],
                total, file_digest(Path(music_sting.__file__)))
        if dst.exists() and key_f.exists() and key_f.read_text() == key:
            log("music: cached cutscene bed"); progress("music", 1, "music cached"); return dst
        x = np.asarray(music_sting.bed_from_timeline(tl, seed=11 + seed % 89, ride_db=ride, loop=loop, sets=sets), dtype=np.float32)
        tmp = ad / "music.part.flac"
        ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "s16le", "-ar", str(MSR), "-ac", "2", "-i", "-", "-c:a", "flac", str(tmp)],
                              stdin=subprocess.PIPE)
        ff.stdin.write((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes()); ff.stdin.close()
        if ff.wait() != 0:
            die("music encode failed")
        os.replace(tmp, dst); key_f.write_text(key); safe_rm(pd, ad / "music.wav")
        log(f"music: cutscene bed, {total:.0f}s (ride {ride:g} dB, ambience {sorted(set(k for k in sets or [] if k)) or 'none'})")
        progress("music", 1, "music ready"); return dst
    if mood in _tune_moods():  # an actual tune (melody, bass, light percussion) for comedy shorts: one piece, no sections
        import music_tunes
        loop = bool(m.get("loop") or spec.get("loop"))
        try:
            seed = int(m.get("seed", seed))
        except (TypeError, ValueError):
            pass
        key = H("tune-1", mood, seed, total, loop, file_digest(Path(music_tunes.__file__)))
        if dst.exists() and key_f.exists() and key_f.read_text() == key:
            log(f"music: cached '{mood}' tune"); progress("music", 1, "music cached"); return dst
        x = music_tunes.synth_tune(total, mood, seed, fade_in=0 if loop else 1.5, loop=loop)
        tmp = ad / "music.part.flac"
        ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "s16le", "-ar", str(MSR), "-ac", "2", "-i", "-", "-c:a", "flac", str(tmp)],
                              stdin=subprocess.PIPE)
        ff.stdin.write((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes()); ff.stdin.close()
        if ff.wait() != 0:
            die("music encode failed")
        os.replace(tmp, dst); key_f.write_text(key); safe_rm(pd, ad / "music.wav")
        log(f"music: '{mood}' tune, {total:.0f}s"); progress("music", 1, "music ready"); return dst
    if mood not in MOODS:
        log(f"  warning: unknown mood '{mood}', using focus"); mood = "focus"
    secs = music_sections(tl, mood, seed)
    key = H("synth-2", mood, seed, total, secs)
    if dst.exists() and key_f.exists() and key_f.read_text() == key:
        log(f"music: cached '{mood}' bed ({len(secs)} sections)"); progress("music", 1, "music cached"); return dst
    safe_rm(pd, ad / "music_cache")  # old raw-sample cache: regenerating in parallel is cheaper than 140 MB of .npy
    xf = 3.0  # crossfade between sections
    tmp = ad / "music.part.flac"
    end_s = int(round(total * MSR))
    jobs = []
    for k, sc in enumerate(secs):
        first, last = k == 0, k == len(secs) - 1
        s0 = 0 if first else int(round((sc["a"] - xf / 2) * MSR))
        s1 = end_s if last else int(round((sc["b"] + xf / 2) * MSR))
        jobs.append((s0, s1, ((s1 - s0) / MSR + 0.01, mood, sc["seed"], sc["transpose"], sc["order"], sc["pulse"], sc["bright"],
                              2.5 if first else xf, 3.5 if last else xf)))
    progress("music", 0.1, f"synthesizing {len(secs)} sections")
    P = min(len(jobs), default_workers("tts"))
    if P > 1:
        from concurrent.futures import ProcessPoolExecutor
        import multiprocessing as mp
        with ProcessPoolExecutor(P, mp_context=mp.get_context("spawn")) as ex:
            parts = list(ex.map(_music_job, [j[2] for j in jobs]))
    else:
        parts = [_music_job(j[2]) for j in jobs]
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "s16le", "-ar", str(MSR), "-ac", "2", "-i", "-", "-c:a", "flac", str(tmp)],
                          stdin=subprocess.PIPE)
    buf, buf_start = None, 0
    for (s0, s1, _), x in zip(jobs, parts):
        x = x[: s1 - s0]
        if buf is not None:
            cut = max(0, min(len(buf), s0 - buf_start))
            ff.stdin.write((np.clip(buf[:cut], -1, 1) * 32767).astype("<i2").tobytes())
            ov = buf[cut:]
            n = min(len(ov), len(x))
            x[:n] += ov[:n]
        buf, buf_start = x, s0
    ff.stdin.write((np.clip(buf, -1, 1) * 32767).astype("<i2").tobytes())
    ff.stdin.close()
    if ff.wait() != 0:
        die("music encode failed")
    os.replace(tmp, dst)
    key_f.write_text(key)
    safe_rm(pd, ad / "music.wav")
    log(f"music: synthesized '{mood}' bed, {len(secs)} varied sections")
    return dst


# ----------------------------------------------------------------------------- mix + chapters
def write_chapters(pd, spec, tl, out):
    """YouTube chapter lines (first at 00:00) + ffmetadata for the MP4. Returns (txt path or None, ffmeta path)."""
    chs = tl.get("chapters") or []
    lines = []
    for i, c in enumerate(chs):
        lines.append(f"{fmt_ts(0 if i == 0 else c['start'])} {c['title']}")
    txt = out / "chapters.txt"
    if len(chs) >= 2:
        txt.write_text("\n".join(lines) + "\n")
        short = [c["title"] for c in chs if c["dur"] < 10]
        if len(chs) < 3 or short:
            log("  note: YouTube needs ≥3 chapters of ≥10 s each to show chapters" + (f" (short: {', '.join(short)})" if short else ""))
    else:
        safe_rm(pd, txt); txt = None
    meta = pd / "render" / "chapters.ffmeta"
    esc = lambda s: re.sub(r"([=;#\\\n])", r"\\\1", str(s))
    m = [";FFMETADATA1", f"title={esc(spec.get('title', pd.name))}"]
    for i, c in enumerate(chs):
        endt = chs[i + 1]["start"] if i + 1 < len(chs) else tl["total"]
        m += ["[CHAPTER]", "TIMEBASE=1/1000", f"START={int(round((0 if i == 0 else c['start']) * 1000))}", f"END={int(round(endt * 1000))}", f"title={esc(c['title'])}"]
    meta.write_text("\n".join(m) + "\n")
    return txt, meta


def _slug(spec, pd):
    return re.sub(r"[^a-zA-Z0-9]+", "-", spec.get("title", pd.name)).strip("-")[:60] or "video"


LOUD_TARGET = -14.0  # LUFS integrated (narrated videos: speech on platforms that normalize to -14)
LOUD_MUSIC_ONLY = -16.0  # no narration, music bed only: a bed mastered as loud as speech is fatiguing
LOUD_TOL = 2.5       # QA tolerance (LU) around the target
LOUD_CEIL = -1.2     # limiter ceiling (dBFS at 4x oversampling) -> measures <= -1.0 dBTP after AAC


_SOXR = {}


def ffmpeg_has_soxr():
    """True if this ffmpeg can resample with libsoxr (probed once by actually running it; STUDIO_SOXR=0/1 forces)."""
    v = os.environ.get("STUDIO_SOXR")
    if v in ("0", "1"):
        return v == "1"
    if "ok" not in _SOXR:
        try:
            r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono", "-t", "0.05",
                                "-af", "aresample=48000:resampler=soxr", "-f", "null", "-"], capture_output=True, timeout=20)
            _SOXR["ok"] = r.returncode == 0
        except (OSError, subprocess.SubprocessError):
            _SOXR["ok"] = False
    return _SOXR["ok"]


def resample_48k(soxr=None):
    """The 48 kHz resampler filter: soxr (higher quality upsampling of the 24 kHz voice) when available, else swr."""
    return "aresample=48000:resampler=soxr" if (ffmpeg_has_soxr() if soxr is None else soxr) else "aresample=48000"


def has_narration(spec):
    """True if any scene has text the voice actually speaks ("voice": "none" / silent lines don't count)."""
    try:
        return any(row for row in tts_plan(spec)[1])
    except SystemExit:
        raise
    except Exception:
        return any((sc.get("say") or "").strip() or sc.get("lines") for sc in spec.get("scenes") or []) and not _vglue().is_silent(voice_cfg(spec))


def audio_mode(pd, spec):
    """"narration" | "music" (music bed, no narration) | "effects" (sound effects only) | "silent" (no audio by design)."""
    if has_narration(spec):
        return "narration"
    if not _music_off(spec.get("music", {"mood": "focus"})) and (pd / "audio" / "music.flac").exists():
        return "music"
    if _has_sfx(spec) and (pd / "audio" / "sfx.wav").exists():
        return "effects"
    return "silent"


def loudness_check(mode, lufs, target=None, tol=None):
    """The QA loudness line (name, value, ok) for an audio mode and a measured integrated loudness (None = not measured).
    target/tol: an audio profile's own loudness target and tolerance (narration only)."""
    if mode == "silent":
        return ("loudness", "no audio by design (no narration, music or effects)", True)
    if lufs is None:
        return ("loudness", "not measured", mode != "narration")
    if mode == "effects":  # ambience/effects-only loops are kept quiet on purpose (mix targets about -24 LUFS)
        return ("loudness", f"{lufs:.1f} LUFS (effects only; no loudness target, must stay under -10)", lufs <= -10)
    tgt = LOUD_TARGET if mode == "narration" else LOUD_MUSIC_ONLY
    if mode == "narration" and target is not None:
        tgt = float(target)
    tol = LOUD_TOL if tol is None else float(tol)
    return ("loudness", f"{lufs:.1f} LUFS (target {tgt:g}{'' if mode == 'narration' else ', music only'}, ±{tol:g})", abs(lufs - tgt) < tol)


VOICE_CHAIN = "highpass=f=70,acompressor=threshold=-20dB:ratio=3:attack=5:release=120"  # the mix's voice bus
DUCK_TUNE = "threshold=0.05:ratio=3:attack=30:release=300"   # sidechain ducking under tunes / stings
DUCK_BED = "threshold=0.03:ratio=6:attack=20:release=800"    # sidechain ducking under plain beds


def duck_info(pd, spec):
    """How cmd_mix moves the music under the voice, for the QA pumping gate: {"mode": "ride", "ride_db"} (a profile bed
    with its own word-timed ride), {"mode": "sidechain", "filter", "mvol", "voice_chain"}, or None (no music)."""
    m = spec.get("music", {"mood": "focus"})
    if _music_off(m) or not (pd / "audio" / "music.flac").exists():
        return None
    import audio_profiles
    prof = audio_profiles.profile(spec)
    if prof and prof.get("duck") == "ride" and isinstance(m, dict) and m.get("mood") in ("cutscene-bed", "ps2cutscene"):
        return {"mode": "ride", "ride_db": float(m.get("ride", 1.5))}
    tune = isinstance(m, dict) and (m.get("mood") in _tune_moods() or m.get("mood") == "sting")
    mvol = float(m.get("volume", 0.36 if tune else 0.16)) if isinstance(m, dict) else 0.16
    return {"mode": "sidechain", "filter": DUCK_TUNE if tune else DUCK_BED, "mvol": mvol, "voice_chain": VOICE_CHAIN}


def stem_lufs(path, until=None):
    """Integrated loudness (LUFS, BS.1770 gated) of an audio file, optionally only its first `until` seconds; -70 if silent."""
    r = subprocess.run(["ffmpeg", "-nostats", "-hide_banner", "-i", str(path), *(["-t", f"{until:.3f}"] if until else []),
                        "-af", "ebur128=framelog=quiet", "-f", "null", "-"], capture_output=True, text=True)
    mI = re.findall(r"I:\s+(-?[\d.]+|-inf) LUFS", r.stderr)
    return float(mI[-1]) if mI and mI[-1] != "-inf" else -70.0


def _shift_inputs(fc, n):
    return re.sub(r"\[(\d+):a\]", lambda m: f"[{int(m.group(1)) + n}:a]", fc)


SFX_VISUALS = ("rig2d", "chat", "scene3d")  # emit automatic SFX events from the built page


def _has_character_visuals(spec):
    return any(isinstance(sc.get("visual"), dict) and sc["visual"].get("type") in SFX_VISUALS for sc in spec.get("scenes", []))


def _has_sfx(spec):
    cfg = spec.get("sfx")
    if isinstance(cfg, dict) and cfg.get("auto") is False and not cfg.get("bed") and not any(sc.get("sfx") for sc in spec.get("scenes", [])):
        return False
    return bool(cfg) or any(sc.get("sfx") for sc in spec.get("scenes", [])) or _has_character_visuals(spec)


def sfx_track(pd, spec, tl):
    """Optional SFX bed: engine/sfx.py render_track(spec, timeline, out_wav), cached by content hash. None when absent/unused."""
    mod_f = ENGINE / "sfx.py"
    if not mod_f.exists() or not _has_sfx(spec):
        return None
    out = pd / "audio" / "sfx.wav"
    kf = pd / "audio" / "sfx.key"
    sf = pd / "audio" / "sfx.json"
    sfx_spec = {"sfx": spec.get("sfx"), "scenes": [sc.get("sfx") for sc in spec.get("scenes", [])]}
    vis = [[sc.get("id"), sc.get("visual"), sc.get("lines"), sc.get("voice")] for sc in spec.get("scenes", [])]  # auto events derive from these
    page = pd / "render" / "index.html"
    key = H("sfx-2", file_digest(mod_f), sfx_spec, vis, spec.get("cast"), tl.get("key"), tl.get("total"),
            file_digest(page) if page.exists() else None)
    if out.exists() and kf.exists() and kf.read_text() == key:
        return out
    try:
        import importlib
        if str(ENGINE) not in sys.path:
            sys.path.insert(0, str(ENGINE))
        mod = importlib.import_module("sfx")
        if not hasattr(mod, "render_track"):
            return None
        progress("mix", 0.02, "rendering sound effects")
        tmp = out.with_suffix(".part.wav")
        res = mod.render_track(spec, tl, str(tmp))
        if res is False or not tmp.exists():
            safe_rm(pd, sf)
            return None
        os.replace(tmp, out)
        write_json(sf, {k: v for k, v in (res if isinstance(res, dict) else {}).items() if k != "list"})
        kf.write_text(key)
        return out
    except Exception as e:  # SFX must never break a mix
        if os.environ.get("STUDIO_DEBUG"):
            raise
        log(f"warning: sfx skipped ({type(e).__name__}: {str(e)[:160]})")
        return None


def cmd_mix(pd, spec=None):
    spec = resolve_spec(pd, spec)
    tl = load_timeline(pd, spec, check=False)
    why = narration_stale(pd, spec, tl)
    if why:  # never put stale audio under new text (or new audio under a video timed for the old one)
        die(f"not mixing: {why} — run `studio make` (re-voices, re-renders what changed, then mixes)")
    out = pd / "out"; out.mkdir(exist_ok=True)
    video = pd / "render" / "video.mp4"
    if not video.exists():
        die("run `studio render` first")
    voice = pd / "audio" / "voice.wav"
    music = pd / "audio" / "music.flac"
    m = spec.get("music", {"mood": "focus"})
    use_music = music.exists() and not _music_off(m)
    tune = isinstance(m, dict) and (m.get("mood") in _tune_moods() or m.get("mood") == "sting")  # tunes sit closer to the voice and duck gently
    mvol = float(m.get("volume", 0.36 if tune else 0.16)) if isinstance(m, dict) else 0.16
    total = tl["total"]
    slug = _slug(spec, pd)
    final = out / f"{slug}.mp4"
    txt, meta = write_chapters(pd, spec, tl, out)
    vkey = (pd / "render" / "video.key").read_text() if (pd / "render" / "video.key").exists() else str(video.stat().st_mtime_ns)
    mkey = (pd / "audio" / "music.key").read_text() if use_music and (pd / "audio" / "music.key").exists() else None
    sfx = sfx_track(pd, spec, tl)
    # music gain spans: music.duck = [[t0, t1, gain], ...] (seconds on the final timeline) or
    # [{"scene": id|index, "at": s, "to": s, "gain": g}] (seconds into that scene), plus a scene-level "musicVolume"
    duck = []
    if use_music:
        scs, ssp = tl.get("scenes") or [], spec.get("scenes") or []
        def _sc(ref):
            for i, x in enumerate(ssp):
                if i < len(scs) and (ref == x.get("id") or (isinstance(ref, int) and not isinstance(ref, bool) and ref == i + 1)):
                    return scs[i]
            return None
        def _num(v, d=None):
            try:
                v = float(v)
                return v if math.isfinite(v) else d
            except (TypeError, ValueError):
                return d
        for i, x in enumerate(ssp):
            g = _num(x.get("musicVolume")) if isinstance(x, dict) and i < len(scs) else None
            if g is not None:
                duck.append([scs[i]["start"], scs[i]["start"] + scs[i]["dur"], g])
        for d in (m.get("duck") or [])[:64] if isinstance(m, dict) and isinstance(m.get("duck"), list) else []:
            if isinstance(d, (list, tuple)) and len(d) >= 2:
                t0, t1, g = _num(d[0]), _num(d[1]), _num(d[2] if len(d) > 2 else 0.2)
            elif isinstance(d, dict):
                sc = _sc(d.get("scene")) if d.get("scene") is not None else {"start": 0.0, "dur": total}
                if not sc:
                    log(f"music.duck: unknown scene {d.get('scene')!r}"); continue
                a0 = _num(d.get("at", d.get("from")), 0.0)
                t0, t1, g = sc["start"] + a0, sc["start"] + _num(d.get("to"), sc["dur"]), _num(d.get("gain"), 0.2)
            else:
                continue
            if t0 is not None and t1 is not None and g is not None and t1 > t0:
                duck.append([t0, t1, g])
        duck = [[round(max(0.0, a0), 3), round(min(total, b0), 3), round(max(0.0, min(2.0, g)), 4)] for a0, b0, g in duck if b0 > a0]
    key = H("mix-7", tune, vkey, tl.get("key"), file_digest(voice), mkey, mvol, file_digest(sfx) if sfx else None,
            (read_json(pd / "audio" / "sfx.json") or {}).get("punchline") if sfx else None, meta.read_text(), total)
    key = H(key, "duck", duck) if duck else key
    narr = has_narration(spec)
    tgt = LOUD_TARGET if narr or not use_music else LOUD_MUSIC_ONLY
    import audio_profiles
    prof = audio_profiles.profile(spec)
    # profile mix: the bed carries its own word-timed ride (cmd_music), so no sidechain compressor (it pumped); its level
    # is set from measured loudness (voice minus musicUnderVoice dB, K-weighted) instead of a fixed volume factor
    ride = bool(prof and prof.get("duck") == "ride" and use_music and isinstance(m, dict) and m.get("mood") in ("cutscene-bed", "ps2cutscene"))
    if prof:
        tgt = float((prof.get("loudness") or {}).get("I", tgt))
        key = H(key, "profile", spec.get("_audio"), prof.get("loudness"), prof.get("speechOverPauses") if ride else None, ride, "pmix-4")
    rs48 = resample_48k()
    if tgt != LOUD_TARGET:
        key = H(key, "target", tgt)
    if rs48 != "aresample=48000":
        key = H(key, "resampler", rs48)
    kf = out / f".{slug}.mixkey"
    if final.exists() and kf.exists() and kf.read_text() == key:
        log("final: (cached)", final); progress("mix", 1, "mix cached"); return final
    progress("mix", 0.05, "measuring loudness")
    inputs = ["-i", str(voice)]
    fc = f"[0:a]{rs48},aformat=channel_layouts=stereo,{VOICE_CHAIN}"
    beds = []
    pt = (read_json(pd / "audio" / "sfx.json") or {}).get("punchline") if sfx else None
    if use_music:  # music ducks under the voice (sidechain), plus a short dip into a skit's punchline
        inputs += ["-i", str(music)]
        dip = ""
        if isinstance(pt, (int, float)) and pt > 0:
            a, b, c, d = pt - 0.6, pt - 0.25, pt + 0.5, pt + 1.2  # ramp down, hold at 0.35x, ramp back
            g = f"if(lt(t,{a:.3f}),1,if(lt(t,{b:.3f}),1-0.65*(t-{a:.3f})/{b - a:.3f},if(lt(t,{c:.3f}),0.35,if(lt(t,{d:.3f}),0.35+0.65*(t-{c:.3f})/{d - c:.3f},1))))"
            dip = f",volume='{g}':eval=frame"
        if duck:  # per-scene / per-span music gain: each span is a trapezoid (0.25 s ramps) multiplied into the bed
            g = "*".join(f"(1-{1 - gg:.4f}*clip(min((t-{t0 - .25:.3f})/0.25,({t1 + .25:.3f}-t)/0.25),0,1))" for t0, t1, gg in duck)
            dip += f",volume='{g}':eval=frame"
        if ride:
            import audio_qa
            mdb = audio_qa.bed_gain_db(voice, music, tl, float(prof.get("speechOverPauses", 4.0)), voice_af=VOICE_CHAIN)
            mdb = 20 * math.log10(max(1e-4, mvol)) if mdb is None else max(-40.0, min(12.0, mdb))
            fc += f"[v];[1:a]{rs48},aformat=channel_layouts=stereo,volume={mdb:.2f}dB{dip}[md]"
        else:
            fc += (f",asplit=2[v][sc];[1:a]{rs48},aformat=channel_layouts=stereo,volume={mvol}{dip}[m];"
                   f"[m][sc]sidechaincompress={DUCK_TUNE if tune else DUCK_BED}[md]")
        beds.append("[md]")
    else:
        fc += "[v]"
    # programme = voice + music only: loudness is measured on this, so an effects/ambience bed can never set the
    # master gain (a quiet noise bed lifted by +10..30 dB is what was audible as hiss)
    prog_beds = list(beds)
    prog_fc = fc + (f";[v]{''.join(prog_beds)}amix=inputs={1 + len(prog_beds)}:duration=first:normalize=0,apad,atrim=0:{total}" if prog_beds else f";[v]apad,atrim=0:{total}")
    prog_inputs = list(inputs)
    if sfx:  # effects sit under the voice with no ducking
        inputs += ["-i", str(sfx)]
        fc += f";[{len(inputs) // 2 - 1}:a]{rs48},aformat=channel_layouts=stereo[fx]"
        beds.append("[fx]")
    fc += f";[v]{''.join(beds)}amix=inputs={1 + len(beds)}:duration=first:normalize=0,apad,atrim=0:{total}" if beds else f";[v]apad,atrim=0:{total}"
    # pass 1: integrated loudness of the pre-master (fast: ~10x cheaper than single-pass dynamic loudnorm)
    def _lufs(ins, graph):
        r = subprocess.run(["ffmpeg", "-nostats", "-hide_banner", "-loglevel", "info", *ins, "-filter_complex", graph + ",ebur128=framelog=quiet[a]",
                            "-map", "[a]", "-f", "null", "-"], capture_output=True, text=True)
        mI = re.findall(r"I:\s+(-?[\d.]+|-inf) LUFS", r.stderr)
        if r.returncode != 0 or not mI:
            die(f"loudness measure failed:\n{r.stderr[-1500:]}")
        return float(mI[-1]) if mI[-1] != "-inf" else -70.0
    I = _lufs(prog_inputs, prog_fc)
    if I > -50:
        gain = max(-20.0, min(30.0, tgt - I))
    else:  # no voice or music (ambience-only loops): keep the bed quiet instead of normalizing noise to full level
        gain = max(-20.0, min(12.0, -24.0 - _lufs(inputs, fc))) if sfx else 0.0
    # pass 2: linear gain, then a 4x-oversampled (true-peak) brickwall limiter; latency-compensated so A/V sync holds
    edge = f",afade=t=in:d=0.01,afade=t=out:st={max(0.0, total - 0.03):.3f}:d=0.03" if prof else ""  # no step at either end
    fc += (f",volume={gain:.2f}dB,aresample=192000,alimiter=limit={10 ** (LOUD_CEIL / 20):.4f}:attack=5:release=50:level=0:latency=1,"
           f"{rs48}{edge}[a]")
    mi = len(inputs) // 2 + 1
    tmp = out / f".{slug}.part.mp4"
    progress("mix", 0.4, f"mastering (gain {gain:+.1f} dB)")
    run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(video), *inputs, "-f", "ffmetadata", "-i", str(meta), "-filter_complex", _shift_inputs(fc, 1),
         "-map", "0:v", "-map", "[a]", "-map_metadata", str(mi), "-map_chapters", str(mi), "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
         "-movflags", "+faststart", "-t", str(total), str(tmp)])
    os.replace(tmp, final)
    kf.write_text(key)
    srt = []
    for i, c in enumerate(tl["captions"], 1):
        ts = lambda x: f"{int(x // 3600):02d}:{int(x % 3600 // 60):02d}:{int(x % 60):02d},{int(round((x % 1) * 1000)) % 1000:03d}"
        srt.append(f"{i}\n{ts(c['start'])} --> {ts(c['end'])}\n{' '.join(w['w'] for w in c['words'])}\n")
    (out / f"{slug}.srt").write_text("\n".join(srt))
    tt = spec.get("thumbnailAt")
    if tt is None:
        s0 = tl["scenes"][0]; tt = s0["start"] + s0["dur"] * 0.85
    run(["ffmpeg", "-y", "-loglevel", "error", "-ss", str(tt), "-i", str(video), "-frames:v", "1", str(out / f"{slug}-thumbnail.png")])
    progress("mix", 1, "final file written")
    if txt:
        log("chapters:", txt)
    log("final:", final)
    return final


# ----------------------------------------------------------------------------- qa
def _grab(final, t, f):
    run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{max(0, t):.3f}", "-i", str(final), "-frames:v", "1", "-q:v", "3", str(f)])


def cmd_qa(pd):
    from PIL import Image, ImageStat
    spec = resolve_spec(pd)
    tl = load_timeline(pd, spec, check=False)
    final = (pd / "out" / f"{_slug(spec, pd)}.mp4")
    if not final.exists():
        outs = sorted((pd / "out").glob("*.mp4"), key=lambda p: p.stat().st_mtime) if (pd / "out").exists() else []
        if not outs:
            die("no final video yet")
        final = outs[-1]
    progress("qa", 0, "probing")
    pr = json.loads(run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-show_chapters", "-of", "json", str(final)]).stdout)
    v = next(s for s in pr["streams"] if s["codec_type"] == "video")
    a = [s for s in pr["streams"] if s["codec_type"] == "audio"]
    dur = float(pr["format"]["duration"])
    w, h = FORMATS.get(spec.get("format", "landscape"))
    vdur = float(v.get("duration", dur))
    adur = float(a[0].get("duration", dur)) if a else 0
    checks = [
        ("resolution", f"{v['width']}x{v['height']}", (v["width"], v["height"]) == (w, h)),
        ("duration", f"{dur:.1f}s = {fmt_ts(dur)} (timeline {tl['total']:.1f}s)", abs(dur - tl["total"]) < 0.5),
        ("audio track", "yes" if a else "missing", bool(a)),
        ("a/v length match", f"video {vdur:.2f}s, audio {adur:.2f}s", bool(a) and abs(vdur - adur) < 0.25),
        ("size", f"{final.stat().st_size / 1e6:.1f} MB", True),
    ]
    nch = len(tl.get("chapters") or [])
    if nch >= 2:
        checks.append(("chapters", f"{len(pr.get('chapters', []))} in file, {nch} planned; out/chapters.txt "
                       + ("present" if (pd / "out" / "chapters.txt").exists() else "MISSING"),
                       len(pr.get("chapters", [])) == nch and (pd / "out" / "chapters.txt").exists()))
    tgt = spec.get("targetSeconds")
    if tgt:
        checks.append(("target length", f"{dur:.0f}s vs target {tgt}s ({(dur - tgt) / tgt * 100:+.0f}%)", abs(dur - tgt) <= max(15, 0.25 * tgt)))
    progress("qa", 0.2, "loudness + silence")
    r = subprocess.run(["ffmpeg", "-nostats", "-i", str(final), "-vn", "-af", "ebur128=framelog=quiet,silencedetect=noise=-45dB:d=6", "-f", "null", "-"],
                       capture_output=True, text=True)
    m = re.findall(r"I:\s+(-?[\d.]+|-inf) LUFS", r.stderr)
    amode = audio_mode(pd, spec) if a else "silent"
    lufs = (float(m[-1]) if m[-1] != "-inf" else -70.0) if m else None
    import audio_profiles
    aprof = audio_profiles.profile(spec)
    ld = (aprof or {}).get("loudness") or {}
    checks.append(loudness_check(amode, lufs, ld.get("I"), ld.get("tol")))
    if amode == "narration":  # objective audio gates (audio_qa.py): joins, peaks, floor, balance, pumping, last word, a/v offset
        progress("qa", 0.22, "audio gates")
        try:
            import audio_qa
            checks += audio_qa.checks(pd, spec, tl, final, aprof, duck=duck_info(pd, spec))
        except Exception as e:  # a measurement failure is reported, never a crash
            checks.append(("audio gates", f"not measured ({type(e).__name__}: {str(e)[:120]})", True))
    sil = [(float(s), float(e)) for s, e in zip(re.findall(r"silence_start: (-?[\d.]+)", r.stderr), re.findall(r"silence_end: ([\d.]+)", r.stderr))]
    planned = [(s["start"], s["start"] + s["dur"]) for s, sc in zip(tl["scenes"], spec["scenes"]) if not (sc.get("say") or "").strip() and not sc.get("lines")]
    # a scene with a deliberate `pause`/`hold` (quiz think-time, a beat after a reveal) is planned quiet too
    planned += [(s["start"], s["start"] + s["dur"]) for s, sc in zip(tl["scenes"], spec["scenes"])
                if float(sc.get("pause") or 0) + float(sc.get("hold") or 0) >= 2]
    odd = [(s, e) for s, e in sil if not any(ps - 1 <= s and e <= pe + 1.5 for ps, pe in planned) and s > 1 and e < dur - 3]
    if spec.get("format") == "vertical":
        checks.append(("short length", f"{dur:.1f}s (hard max 180 s; ≤60 s is safest for Shorts/Reels/TikTok)", dur <= 180))
    if tl.get("captions"):
        gap = tl["total"] - tl["captions"][-1]["end"]
        lim = 0.9 if spec.get("format") == "vertical" else 2.5
        last = spec["scenes"][-1] if spec.get("scenes") else {}
        hold = float(spec.get("endHold") or 0) or float(last.get("hold") or 0) + float(last.get("pause") or 0)
        if hold or _has_character_visuals(spec):  # deliberate beat after a punchline: allow the hold, capped
            lim = max(lim, (min(12.0, hold) + 0.9) if hold else 1.9)  # an explicit hold/pause is the author's call
        checks.append(("ends after last word", f"{gap:.2f}s after the last word (≤{lim}s)", gap <= lim))
    # static stretches from the renderer (runtime __staticUntil); merged across render units
    plan = read_json(pd / "render" / "plan.json") or {}
    runs, measured = [], False
    for u in plan.get("units", []):
        sj = read_json(pd / "render" / "units" / f"{u['key']}.json")
        if sj and sj.get("runs") is not None:
            measured = True
            off = u["g0"] - sj.get("f0", u["f0"])  # a reused (time-shifted) unit keeps the frame numbers it was rendered at
            for a_, b_ in sj["runs"]:
                if runs and runs[-1][1] >= off + a_ - 1:
                    runs[-1][1] = max(runs[-1][1], off + b_)
                else:
                    runs.append([off + a_, off + b_])
    fpsq = plan.get("fps", 30)
    long_static = [(a_ / fpsq, b_ / fpsq) for a_, b_ in runs if (b_ - a_) / fpsq > float(spec.get("maxStatic", 20))]
    checks.append(("static stretches >20s", ("not measured (runtime has no __staticUntil)" if not measured else
                   (", ".join(f"{fmt_ts(a_)}–{fmt_ts(b_)} ({b_ - a_:.0f}s)" for a_, b_ in long_static[:6]) or "none")), not long_static))
    if amode == "narration":
        checks.append(("unexpected silences ≥6s", ", ".join(f"{fmt_ts(s)}–{fmt_ts(e)}" for s, e in odd[:6]) or "none", not odd))
    else:
        checks.append(("unexpected silences ≥6s", f"not checked (no narration: {amode})", True))
    srep = None
    if report_scenes(spec) and plan.get("pages"):  # lip sync / motion / framing gates for scene3d videos
        progress("qa", 0.25, "scene3d quality reports")
        srep = scene_reports(pd, spec, tl, plan)
        checks += scene_gates(srep, spec)
    qd = pd / "qa"; qd.mkdir(exist_ok=True)
    for p in _safe_listdir(pd, qd):
        if p.name.startswith("final_") and p.suffix == ".jpg":
            safe_rm(pd, p)
    # sampled frames from the FINAL file: ≤12 scenes per chapter (always first + last of each chapter)
    picks = []
    for c in tl.get("chapters") or [{"scenes": [0, len(tl["scenes"])]}]:
        picks += _sample(list(range(*c["scenes"])), 12)
    shots, blank = {}, []
    for n, i in enumerate(picks):
        sc = tl["scenes"][i]
        t = sc["start"] + sc["dur"] * 0.8
        f = qd / f"final_{i+1:02d}.jpg"
        _grab(final, t, f)
        st = ImageStat.Stat(Image.open(f).convert("L").resize((192, 108)))
        if st.stddev[0] < 3:
            blank.append(f"scene {i+1} @{fmt_ts(t)}")
        shots[i] = (f, f"{i+1}. {spec['scenes'][i].get('visual', {}).get('type', '?')} @{fmt_ts(t)}")
        progress("qa", 0.3 + 0.65 * (n + 1) / len(picks), f"frame {n + 1}/{len(picks)}")
    f0p = qd / "final_frame0.jpg"
    _grab(final, 0, f0p)
    s0 = ImageStat.Stat(Image.open(f0p).convert("L").resize((192, 108))).stddev[0]
    vert = spec.get("format") == "vertical"  # a short's first frame is its thumbnail in the feed; long-form may fade in
    checks.append(("first frame not blank", f"luma σ {s0:.1f}" + ("" if vert or s0 >= 3 else " (fades in from background; only enforced for shorts)"), s0 >= 3 or not vert))
    checks.append(("blank frames (sampled)", ", ".join(blank[:6]) or f"none in {len(picks)} samples", not blank))
    sheet = _sheets(shots, tl, qd, "final", w, h)
    issues = (qd / "layout_issues.txt").read_text() if (qd / "layout_issues.txt").exists() else "(preview not run)"
    chap = (pd / "out" / "chapters.txt").read_text().strip() if (pd / "out" / "chapters.txt").exists() else "(none)"
    rep = (["# QA report", f"file: {final}", ""] + [f"- [{'x' if ok else ' '}] {k}: {val}" for k, val, ok in checks]
           + ["", "## chapters", chap, "", "## layout check", issues] + scene_report_md(srep) + ["", f"contact sheet: {sheet}"]
           + ([f"per-chapter sheets: {qd}/final_ch*.jpg"] if nch > 1 else []))
    (qd / "report.md").write_text("\n".join(rep))
    print("\n".join(rep), flush=True)
    progress("qa", 1, "qa done")
    return all(ok for _, _, ok in checks)


# ----------------------------------------------------------------------------- status
def project_status(pd):
    spec = resolve_spec(pd)
    _, plan_ph = tts_plan(spec)
    cache = pd / "audio" / "cache"
    hs = {p["h"] for row in plan_ph for p in row}
    missing = [h for h in hs if not (cache / f"{h}.wav").exists()]
    tl = read_json(pd / "timeline.json")
    st = {"project": str(pd), "title": spec.get("title"), "scenes": len(spec["scenes"]), "chapters": [],
          "tts": {"phrases": len(hs), "cached": len(hs) - len(missing)}}
    ts, n = trust_state(pd), spec_scripts(spec)
    st["scripts"] = {"html_js": n["js"], "manim_code": n["code"], "trusted": ts["trusted"],
                     "state": "trusted" if ts["trusted"] else ("untrusted (spec changed since `studio trust`)" if ts["stale"] else "untrusted"),
                     "spec_sets_allowScripts": bool(spec.get("allowScripts"))}
    plan = read_json(pd / "render" / "plan.json") or {}
    if missing or not tl:
        st["timeline"] = "stale (narration not synthesized yet)" if missing else "missing"
        for c in spec["_chapters"]:
            st["chapters"].append({"title": c["title"], "scenes": c["count"], "render": "unknown until `studio tts`"})
        return st
    tl_now = cmd_tts(pd, spec, dry=True)
    st["timeline"] = "fresh" if tl.get("key") == tl_now["key"] else "stale (run tts)"
    try:
        if plan and plan.get("runtime") != H((RUNTIME / "themes.css").read_text(), (RUNTIME / "runtime.js").read_text()):
            st["note"] = "the scene runtime (engine/runtime) changed since the last build: every chapter re-renders"
    except OSError:
        pass
    st["duration"] = round(tl_now["total"], 1)
    ud = pd / "render" / "units"
    srcmap = plan.get("srcmap", {})
    units = _status_units(pd, spec, tl_now)
    for ci, c in enumerate(tl_now["chapters"]):
        g0, g1 = int(round(c["start"] * tl_now["fps"])), int(round((c["start"] + c["dur"]) * tl_now["fps"]))
        mine = [u for u in units if u["g0"] < g1 and u["g1"] > g0]
        ok = [u for u in mine if srcmap.get(u["src"]) and (ud / f"{srcmap[u['src']]}.mp4").exists()]
        state = "cached" if len(ok) == len(mine) else ("stale" if not ok else "partial")
        st["chapters"].append({"n": ci + 1, "title": c["title"], "start": fmt_ts(c["start"]), "dur": round(c["dur"], 1),
                               "scenes": c["scenes"][1] - c["scenes"][0], "units": f"{len(ok)}/{len(mine)}", "render": state})
    slug = _slug(spec, pd)
    st["video"] = "assembled" if (pd / "render" / "video.mp4").exists() else "missing"
    st["music"] = "none" if _music_off(spec.get("music", {"mood": "focus"})) else ("present" if (pd / "audio" / "music.flac").exists() else "missing")
    st["final"] = str(pd / "out" / f"{slug}.mp4") if (pd / "out" / f"{slug}.mp4").exists() else "missing"
    st["up_to_date"] = all(c["render"] == "cached" for c in st["chapters"]) and st["timeline"] == "fresh" and st["final"] != "missing"
    return st


def _status_units(pd, spec, tl):
    """Source keys of every render unit for the current spec (mirror of cmd_build without prebuild/writes)."""
    fps = int(spec.get("fps", 30))
    fmt = spec.get("format", "landscape")
    w, h = FORMATS.get(fmt, FORMATS["landscape"])
    css = (RUNTIME / "themes.css").read_text(); js = (RUNTIME / "runtime.js").read_text()
    raw = json.loads(json.dumps(spec))
    raw.pop("allowScripts", None)
    rbase = {k: v for k, v in raw.items() if k not in NONVISUAL}
    enc = encoder_cfg(spec)
    pages, out = render_pages(raw, tl), []
    for pg in pages:
        i0, i1 = pg["scenes"]
        ltl = local_tl(tl, pg)
        prog = ltl["total"] if raw.get("progress", True) is not False else None
        chap = {"index": pg["i"], "count": len(pages), "title": pg["title"], "titles": [q["title"] for q in pages]} if len(pages) > 1 else None
        rc = H(RENDER_SALT, H(css, js), rbase, enc, w, h, fps, len(ltl["scenes"]), prog, chap)
        rdig = [asset_digests(sc.get("visual"), pd) for sc in raw["scenes"][i0:i1]]
        for f0, f1, anc in page_units(ltl, pg["frames"], fps, unit_frames(spec, tl, fps)):
            out.append({"g0": pg["f_start"] + f0, "g1": pg["f_start"] + f1,
                        "src": _unit_keys(raw["scenes"][i0:i1], rbase, ltl, pg, f0, f1, fps, rc, rdig, anc)})
    return out


def cmd_status(pd, as_json=False):
    st = project_status(pd)
    if as_json:
        print(json.dumps(st, indent=1)); return st
    print(f"{st['title']}  ({st['project']})")
    print(f"  narration: {st['tts']['cached']}/{st['tts']['phrases']} phrases cached; timeline {st['timeline']}"
          + (f"; {fmt_ts(st['duration'])} long" if st.get("duration") else ""))
    for c in st["chapters"]:
        print(f"  {c.get('n', '-'):>2}. {c.get('start', ''):>8}  {c['title'][:40]:40s} {c['scenes']:>3} scenes  units {c.get('units', '?'):>7}  {c['render']}")
    if st.get("note"):
        print("  note:", st["note"])
    sc = st["scripts"]
    print(f"  scripts: {sc['state']}; spec has {sc['html_js']} html js / {sc['manim_code']} manim code scene(s)"
          + (" — not run unless trusted" if (sc["html_js"] or sc["manim_code"]) and not sc["trusted"] else ""))
    for k in ("video", "music", "final"):
        if k in st:
            print(f"  {k}: {st[k]}")
    if "up_to_date" in st:
        print("  up to date" if st["up_to_date"] else "  needs `studio make` (only stale chapters re-render)")
    return st


# ----------------------------------------------------------------------------- safe deletion
def _contained(pd, p):
    """p (as written, under pd) -> its real path if it is inside the resolved project and no directory between
    the project and p is a symlink; else None. p itself may be a symlink (only the link is ever removed)."""
    pd_abs, p_abs = os.path.abspath(pd), os.path.abspath(p)
    rel = os.path.relpath(p_abs, pd_abs)
    if rel == "." or rel.startswith(".." + os.sep) or rel == ".." or os.path.isabs(rel):
        return None
    pdr = Path(pd_abs).resolve()
    cur = pdr
    parts = Path(rel).parts
    for part in parts[:-1]:
        cur = cur / part
        if cur.is_symlink():
            return None
    q = cur / parts[-1]
    if not q.is_symlink():
        try:
            q.resolve().relative_to(pdr)
        except ValueError:
            return None
    return q


def safe_rm(pd, p):
    """Delete p (file, symlink or directory tree) only if contained in project pd; never follows symlinks.
    Returns True if something was removed."""
    q = _contained(pd, p)
    if q is None:
        if os.path.lexists(p):
            log(f"warning: not deleting {p}: outside the project or behind a symlink")
        return False
    if q.is_symlink() or q.is_file():
        q.unlink(missing_ok=True); return True
    if not q.is_dir():
        return False
    for root, dirs, files in os.walk(q, topdown=False, followlinks=False):
        for f in files:
            os.unlink(os.path.join(root, f))
        for d in dirs:
            dp = os.path.join(root, d)
            os.unlink(dp) if os.path.islink(dp) else os.rmdir(dp)
    os.rmdir(q)
    return True


def _walk_files(pd):
    """All files under pd without following symlinked directories."""
    for root, dirs, files in os.walk(pd, followlinks=False):
        dirs[:] = [d for d in dirs if not os.path.islink(os.path.join(root, d))]
        for f in files:
            yield Path(root) / f


def _safe_listdir(pd, d):
    """Entries of directory d (under project pd) — empty if d is missing, a symlink, or behind one."""
    q = _contained(pd, d)
    if q is None or q.is_symlink() or not q.is_dir():
        return []
    return list(q.iterdir())


# ----------------------------------------------------------------------------- clean
def _size(p):
    p = Path(p)
    if p.is_symlink() or p.is_file():
        return p.lstat().st_size
    return sum(f.lstat().st_size for f in p.rglob("*") if f.is_file() or f.is_symlink()) if p.exists() else 0


def _human(n):
    for u in ("B", "KB", "MB", "GB"):
        if n < 1024 or u == "GB":
            return f"{n:.0f} {u}" if u == "B" else f"{n:.1f} {u}"
        n /= 1024


def _last_activity(pd):
    cands = [pd / "video.json", pd / "timeline.json", *(pd / "chapters").glob("*.json"), *(pd / "out").glob("*")]
    return max([c.stat().st_mtime for c in cands if c.exists()] or [pd.stat().st_mtime])


def clean_plan(pd, idle_days=None, full=False):
    """[(path, reason)] of regenerable files. Never: out/ (finals), video.json, chapters/, assets/, sources, notes,
    timeline.json, .studio-trust. Always-safe garbage (temp files, draft/preview render units, units and phrases no
    longer in the plan), plus — for projects idle >= idle_days, or with full=True — every regenerable cache except the
    TTS phrase cache (the expensive part; `make` rebuilds the rest from it); full=True drops the phrase cache too."""
    pd = Path(pd)
    out = []
    add = lambda p, why: out.append((p, why)) if p.exists() or p.is_symlink() else None
    for f in _walk_files(pd):
        if ".part." in f.name and "out" not in f.relative_to(pd).parts[:1]:
            add(f, "interrupted temp file")
    add(pd / "audio" / "music_cache", "legacy raw music cache")
    add(pd / "render" / "units-draft", "draft render units (`render --draft`)")
    rd, ud = pd / "render", pd / "render" / "units"
    plan = read_json(rd / "plan.json") or {}
    live = {u["key"] for u in plan.get("units", [])}
    idle = full or (idle_days is not None and (time.time() - _last_activity(pd)) >= idle_days * 86400)
    if ud.exists():
        for f in _safe_listdir(pd, ud):
            if f.suffix in (".mp4", ".json") and (idle or not plan or f.stem not in live):
                add(f, "render unit" + ("" if idle else " not in the current plan"))
        add(ud / "list.txt", "concat list")
    if plan and live and all((ud / f"{k}.mp4").exists() for k in live):
        add(rd / "video.mp4", "assembled video (re-joined from units in <1 s)")
        add(rd / "video.key", "assembled video key")
    cache = pd / "audio" / "cache"
    try:
        spec = resolve_spec(pd)
        _, ph = tts_plan(spec)
        want = {p["h"] for row in ph for p in row}
        for f in _safe_listdir(pd, cache):
            if f.suffix == ".wav" and f.stem not in want:
                add(f, "narration phrase no longer in the script")
    except SystemExit:
        pass
    except Exception:
        pass
    if idle:
        add(rd / "video.mp4", "assembled video"); add(rd / "video.key", "assembled video key")
        add(pd / "audio" / "voice.wav", "narration track (rebuilt from phrase cache)")
        for n in ("music.flac", "music.key", "sfx.wav", "sfx.key"):
            add(pd / "audio" / n, "music/sfx bed (regenerated)")
        add(pd / "qa", "QA frames/contact sheets")
        add(pd / "cache", "prebuild caches (manim/3d clips)")
        add(rd / "pages", "render pages"); add(rd / "assets", "render asset copies")
    if full:
        add(rd / "index.html", "render page (whole video)"); add(rd / "plan.json", "render plan")
        add(cache, "narration phrase cache (re-synthesized by `studio tts`)")
    seen, res = set(), []
    dirs = {p for p, _ in out if p.is_dir() and not p.is_symlink()}
    for p, why in out:
        if any(d in p.parents for d in dirs):  # inside a directory that goes as a whole: don't count it twice
            continue
        if p not in seen and _contained(pd, p) is not None:
            seen.add(p); res.append((p, why))
    return res


def empty_projects(root=None, min_age_h=1.0):
    """Project folders that are empty/aborted: no video.json AND no files under out/. Returns (removable, recent) —
    folders touched within min_age_h hours are reported but never removed (a job may be creating them right now)."""
    root = Path(root or PROJECTS)
    rem, recent = [], []
    if not root.is_dir():
        return rem, recent
    now = time.time()
    for d in sorted(root.iterdir()):
        if d.is_symlink() or not d.is_dir() or d.name.startswith("."):
            continue
        if (d / "video.json").exists() or (d / "video.json").is_symlink():
            continue
        o = d / "out"
        if o.is_symlink() or (o.is_dir() and any(f.is_file() or f.is_symlink() for f in o.rglob("*"))):
            continue
        try:
            newest = max([d.lstat().st_mtime] + [f.lstat().st_mtime for f in _walk_files(d)])
        except OSError:
            continue
        (recent if now - newest < min_age_h * 3600 else rem).append(d)
    return rem, recent


def cmd_clean_empty(dry=False, root=None, min_age_h=1.0):
    """`studio clean --empty`: list, then delete, empty/aborted project folders under the projects folder."""
    root = Path(root or PROJECTS)
    rem, recent = empty_projects(root, min_age_h)
    if not rem and not recent:
        print(f"no empty project folders under {root}"); return []
    print(f"empty or aborted project folders under {root} (no video.json and nothing in out/):")
    for d in rem:
        print(f"    {_human(_size(d)):>9}  {d.name}")
    for d in recent:
        print(f"    {_human(_size(d)):>9}  {d.name}   (kept: changed in the last {min_age_h:g} h, may be in progress)")
    if dry:
        print(f"dry run: {len(rem)} folder(s) would be removed"); return []
    gone = []
    for d in rem:
        if safe_rm(root, d):
            gone.append(d); print(f"removed {d}")
    print(f"removed {len(gone)} empty project folder(s)" + (f"; kept {len(recent)} recent one(s)" if recent else ""))
    return gone


def cmd_clean(project=None, older_than=None, dry=False, full=False):
    idle_days = None
    if older_than:
        m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*([dhw]?)", str(older_than).strip())
        if not m:
            die("--older-than wants e.g. 30d, 12h or 2w")
        idle_days = float(m.group(1)) * {"d": 1, "": 1, "h": 1 / 24, "w": 7}[m.group(2)]
    projects = [Path(project).expanduser().resolve()] if project else sorted(p for p in PROJECTS.iterdir() if (p / "video.json").exists())
    grand = 0
    for pd in projects:
        if not (pd / "video.json").exists():
            log(f"skip {pd}: not a project"); continue
        items = clean_plan(pd, idle_days, full=full)
        if not items:
            continue
        size = sum(_size(p) for p, _ in items)
        grand += size
        by = {}
        for p, why in items:
            by.setdefault(why, [0, 0]); by[why][0] += 1; by[why][1] += _size(p)
        print(f"{pd.name}: {_human(size)}" + (" (dry run)" if dry else ""))
        for why, (n, sz) in sorted(by.items(), key=lambda kv: -kv[1][1]):
            print(f"    {_human(sz):>9}  {n:>4} × {why}")
        if not dry:
            for p, _ in items:
                safe_rm(pd, p)
    print(f"total: {_human(grand)} {'would be freed' if dry else 'freed'} across {len(projects)} project(s); finals, specs and sources untouched"
          + ("" if full else "; narration cache kept (--all drops it)"))
    return grand


# ----------------------------------------------------------------------------- misc commands
def cmd_new(slug, fmt="landscape", theme=None):
    d = PROJECTS / (time.strftime("%Y-%m-%d-") + re.sub(r"[^a-z0-9]+", "-", slug.lower()).strip("-"))
    (d / "assets").mkdir(parents=True, exist_ok=True)
    if not (d / "video.json").exists():
        pref = (load_prefs().get("defaults") or {})
        spec = {"title": slug, "format": fmt, "theme": theme or pref.get("theme") or ("poster" if fmt == "vertical" else "lecture"), "fps": 30,
                "voice": {"voice": pref.get("voice") or "am_michael", "speed": pref.get("speed") or 1.0},
                "music": pref.get("music") if pref.get("music") is not None else {"mood": "focus", "volume": 0.16},
                "scenes": [
                    {"say": "Hook sentence goes here.", "visual": {"type": "title", "kicker": "Topic", "title": "Big **promise** title"}},
                    {"say": "Three things matter. First one. Second one. Third one.", "visual": {"type": "bullets", "heading": "Three things", "items": ["First", "Second", "Third"]}},
                    {"say": "Here is the takeaway.", "visual": {"type": "outro", "title": "The takeaway", "cta": "Follow for more"}}]}
        (d / "video.json").write_text(json.dumps(spec, indent=2))
    (d / "brief.md").touch()
    print(d)
    return d


def cmd_transcribe(audio):
    audio = str(Path(audio).expanduser())
    txt = None
    try:
        import mlx_whisper  # Apple Silicon
        txt = mlx_whisper.transcribe(audio, path_or_hf_repo=os.environ.get("STUDIO_WHISPER", "mlx-community/whisper-large-v3-turbo"))["text"]
    except Exception:
        try:
            from faster_whisper import WhisperModel
            m = WhisperModel(os.environ.get("STUDIO_WHISPER_FW", "small.en"), compute_type="int8")
            segs, _ = m.transcribe(audio, vad_filter=True)
            txt = " ".join(s.text.strip() for s in segs)
        except Exception as e:
            if os.environ.get("OPENAI_API_KEY"):
                # key goes to curl on stdin (-H @-), never in argv or error output
                r = run(["curl", "-s", "https://api.openai.com/v1/audio/transcriptions", "-H", "@-",
                         "-F", "model=gpt-4o-mini-transcribe", "-F", f"file=@{audio}"],
                        input="Authorization: Bearer " + os.environ["OPENAI_API_KEY"])
                txt = json.loads(r.stdout).get("text")
            else:
                die(f"no transcription backend (install mlx-whisper or faster-whisper): {e}")
    txt = (txt or "").strip()
    print(txt)
    return txt


def cmd_images(pd, query, n=4):
    import urllib.parse, urllib.request
    ad = pd / "assets"; ad.mkdir(exist_ok=True)
    got, credits = [], []
    ua = {"User-Agent": "VideoStudio/1.0 (personal educational video tool)"}
    try:
        q = urllib.parse.urlencode({"q": query, "page_size": n * 2, "license_type": "commercial,modification", "mature": "false"})
        data = json.loads(urllib.request.urlopen(urllib.request.Request(f"https://api.openverse.org/v1/images/?{q}", headers=ua), timeout=30).read())
        for r in data.get("results", []):
            if len(got) >= n:
                break
            if (r.get("width") or 0) < 1200:
                continue
            ext = (r.get("filetype") or "jpg").split("/")[-1]
            fn = ad / f"{re.sub(r'[^a-z0-9]+', '-', query.lower())[:30]}-{len(got)+1}.{ext}"
            try:
                fn.write_bytes(urllib.request.urlopen(urllib.request.Request(r["url"], headers=ua), timeout=60).read())
                got.append(fn)
                credits.append({"file": fn.name, "title": r.get("title"), "creator": r.get("creator"), "license": f"{r.get('license')} {r.get('license_version', '')}".strip(), "source": r.get("foreign_landing_url")})
            except Exception:
                continue
    except Exception as e:
        log("openverse unavailable:", e)
    if len(got) < n:
        try:
            q = urllib.parse.urlencode({"action": "query", "generator": "search", "gsrsearch": f"filetype:bitmap {query}", "gsrnamespace": 6, "gsrlimit": n * 3,
                                        "prop": "imageinfo", "iiprop": "url|size|extmetadata", "iiurlwidth": 2400, "format": "json"})
            data = json.loads(urllib.request.urlopen(urllib.request.Request(f"https://commons.wikimedia.org/w/api.php?{q}", headers=ua), timeout=30).read())
            for p in (data.get("query", {}).get("pages", {}) or {}).values():
                if len(got) >= n:
                    break
                ii = (p.get("imageinfo") or [{}])[0]
                if (ii.get("width") or 0) < 1200:
                    continue
                url = ii.get("thumburl") or ii.get("url")
                fn = ad / f"{re.sub(r'[^a-z0-9]+', '-', query.lower())[:30]}-{len(got)+1}.jpg"
                fn.write_bytes(urllib.request.urlopen(urllib.request.Request(url, headers=ua), timeout=60).read())
                md = ii.get("extmetadata", {})
                strip = lambda s: re.sub("<[^>]+>", "", s or "")
                got.append(fn)
                credits.append({"file": fn.name, "title": p.get("title"), "creator": strip(md.get("Artist", {}).get("value")), "license": strip(md.get("LicenseShortName", {}).get("value")), "source": ii.get("descriptionurl")})
        except Exception as e:
            log("wikimedia unavailable:", e)
    cf = ad / "credits.json"
    old = json.loads(cf.read_text()) if cf.exists() else []
    cf.write_text(json.dumps(old + credits, indent=1))
    for c in credits:
        print(f"assets/{c['file']}  —  {c['title']} · {c['creator']} · {c['license']}")
    if not got:
        log("no images found; use code-drawn visuals instead")
    return got


def _note_id(sec, date, note):
    return hashlib.sha1(f"{sec}|{date}|{note}".encode()).hexdigest()[:8]


def learn_notes(with_lines=False):
    """{section header: [{"id","date","note"}]} parsed from ~/VideoStudio/learnings.md. Ids are a hash of
    (section, date, text): stable until the note is edited (edit returns the new id)."""
    f = HOME / "learnings.md"
    out, sec = {}, None
    if not f.exists():
        return out
    for ln, line in enumerate(f.read_text().splitlines()):
        mm = re.match(r"##\s+(.*\S)", line)
        if mm:
            sec = mm.group(1); out.setdefault(sec, []); continue
        mm = re.match(r"-\s+(\d{4}-\d{2}-\d{2}):\s*(.*)", line)
        d, n = (mm.group(1), mm.group(2)) if mm else (None, line[2:])
        if sec and (mm or line.startswith("- ")):
            e = {"id": _note_id(sec, d, n), "date": d, "note": n}
            if with_lines:
                e["_line"] = ln
            out[sec].append(e)
    return out


def cmd_learn(action, note=None, niche=None, as_json=False, text=None):
    f = HOME / "learnings.md"
    if not f.exists():
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("# Video Studio learnings\n\nRead before planning every video. Newest notes at the bottom of each section.\n\n## Global taste\n\n## Niche: engine\n\n")
    if action in ("edit", "rm"):
        if not note:
            die(f"usage: studio learn {action} <id>" + (' "new text"' if action == "edit" else ""))
        nid = note
        hits = [(sec, e) for sec, es in learn_notes(True).items() for e in es if e["id"].startswith(nid)]
        if len(hits) != 1:
            die(f"no note with id {nid}" if not hits else f"id {nid} is ambiguous")
        sec, e = hits[0]
        lines = f.read_text().splitlines()
        if action == "rm":
            del lines[e["_line"]]
            f.write_text("\n".join(lines) + "\n")
            log("removed note", e["id"]); return {"removed": e["id"]}
        if not text:
            die('usage: studio learn edit <id> "new text"')
        lines[e["_line"]] = f"- {e['date']}: {text}" if e["date"] else f"- {text}"
        f.write_text("\n".join(lines) + "\n")
        new = _note_id(sec, e["date"], text)
        print(json.dumps({"id": new, "old_id": e["id"]})) if as_json else log("edited note", e["id"], "->", new)
        return {"id": new}
    if action == "show":
        if as_json:
            d = learn_notes()
            if niche:
                d = {k: v for k, v in d.items() if k in ("Global taste", f"Niche: {niche}")}
            d["_file"] = str(f)
            print(json.dumps(d, indent=1)); return d
        print(f.read_text()); return
    if not note:
        die('usage: studio learn add "note" [--niche x]')
    sec = f"## Niche: {niche}" if niche else "## Global taste"
    txt = f.read_text()
    line = f"- {time.strftime('%Y-%m-%d')}: {note}\n"
    if sec not in txt:
        txt += f"\n{sec}\n"
    i = txt.index(sec) + len(sec) + 1
    j = txt.find("\n## ", i)
    j = len(txt) if j < 0 else j + 1
    txt = txt[:j].rstrip("\n") + "\n" + line + ("\n" + txt[j:] if j < len(txt) else "")
    f.write_text(txt)
    log("noted in", f)


def cmd_doctor():
    ok = True
    def chk(name, cond, fix=""):
        nonlocal ok
        print(f"  {'✓' if cond else '✗'} {name}" + ("" if cond else f"   → {fix}"))
        ok &= bool(cond)
    print("Video Studio doctor")
    chk("ffmpeg", have("ffmpeg") and have("ffprobe"), "brew install ffmpeg  (Linux: apt-get install -y ffmpeg)")
    try:
        import playwright  # noqa
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            b = launch_browser(pw); b.close()
        chk(f"browser renderer (gpu={'on' if use_gpu() else 'off'})", True)
    except BaseException as e:
        chk("browser renderer", False, f"python -m playwright install chromium ({str(e)[:80]})")
    k = (MODELS / "kokoro-v1.0.onnx").exists()
    chk("kokoro voice model", k or os.environ.get("ELEVENLABS_API_KEY") or os.environ.get("OPENAI_API_KEY"), "re-run installer (downloads ~350MB to ~/VideoStudio/models)")
    for mod, fix in (("numpy", "pip install numpy"), ("PIL", "pip install pillow"), ("kokoro_onnx", "pip install kokoro-onnx"), ("scipy", "pip install scipy")):
        try:
            __import__(mod); chk(mod, True)
        except Exception:
            chk(mod, False, fix)
    tx = False
    for mod in ("mlx_whisper", "faster_whisper"):
        try:
            __import__(mod); tx = True
        except Exception:
            pass
    chk("voice-prompt transcription", tx or os.environ.get("OPENAI_API_KEY"), "pip install mlx-whisper (Apple Silicon)")
    print("  · premium voice:", "ElevenLabs" if os.environ.get("ELEVENLABS_API_KEY") else ("OpenAI" if os.environ.get("OPENAI_API_KEY") else "not set (free Kokoro voice in use)"))
    m = machine()
    print("  · render workers:", default_workers(), "· tts workers:", default_workers("tts"),
          f"({m['pcores']}P+{m['ecores']}E cores, {m['mem_avail']:.0f}/{m['mem_total']:.0f} GB free, encoder {encoder_cfg()['name']}, capture {capture_fmt()}"
          f"{', low-power' if low_power() else ''})")
    print("  · prefs:", HOME / "prefs.json", "(found)" if (HOME / "prefs.json").exists() else "(none; built-in defaults)")
    print("  · projects:", PROJECTS)
    return ok


# ----------------------------------------------------------------------------- make
STAGE_WIN = {"tts": (0, 14), "build": (14, 2), "preview": (16, 4), "render": (20, 64), "music": (84, 3), "mix": (87, 8), "qa": (95, 5)}


def cmd_make(pd, workers=None, chapters=None, preview=True, open_=False):
    """Full pipeline; every stage is cached, so re-running after an edit redoes only what changed. Returns (final, qa_ok)."""
    t0 = time.time()
    spec = resolve_spec(pd)

    def stage(name):
        _window(*STAGE_WIN[name]); progress(name, 0, name)
    stage("tts"); cmd_tts(pd, spec)
    stage("build"); cmd_build(pd, spec)
    issues = []
    if preview:
        stage("preview"); _, issues = cmd_preview(pd, chapters=chapters)
    stage("render"); cmd_render(pd, workers, chapters=chapters)
    stage("music"); cmd_music(pd, spec)
    stage("mix"); final = cmd_mix(pd, spec)
    stage("qa"); ok = cmd_qa(pd)
    _window(0, 100)
    log(f"done in {time.time() - t0:.0f}s -> {final}")
    if issues:
        log(f"{len(issues)} layout warnings — see qa/layout_issues.txt and qa/contact_sheet.jpg")
    progress("done", 1, "done")
    if _PROG["on"]:
        print("[[done]] " + json.dumps({"project": str(pd), "video": str(final), "qa_ok": ok}), flush=True)
    if open_ and have("open"):
        subprocess.run(["open", str(final)])
    return final, ok


# ----------------------------------------------------------------------------- CLI
def load_extensions(sp):
    """Contract 1: every engine/ext/*.py with register(subparsers) adds subcommands. Broken extensions are skipped."""
    import importlib
    if str(ENGINE) not in sys.path:
        sys.path.insert(0, str(ENGINE))
    loaded = []
    for f in sorted((ENGINE / "ext").glob("*.py")):
        if f.name.startswith("_"):
            continue
        try:
            mod = importlib.import_module(f"ext.{f.stem}")
            if hasattr(mod, "register"):
                mod.register(sp)
                loaded.append(f.stem)
        except BaseException as e:  # an extension must never take the core CLI down
            if os.environ.get("STUDIO_DEBUG"):
                raise
            print(f"[studio] warning: extension {f.name} not loaded: {type(e).__name__}: {str(e)[:200]}", file=sys.stderr)
    return loaded


def main(argv=None):
    sys.modules.setdefault("studio", sys.modules[__name__])  # extensions' `import studio` gets this module, not a copy
    ap = argparse.ArgumentParser(prog="studio", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    pj = argparse.ArgumentParser(add_help=False)
    pj.add_argument("--progress-json", action="store_true", help="print [[progress]] JSON lines")
    pj.add_argument("--low-power", action="store_true", help="fewer workers at lower priority (auto when on battery; STUDIO_LOW_POWER=0 disables)")
    ps = argparse.ArgumentParser(add_help=False)
    ps.add_argument("--allow-scripts", action="store_true", help="run this spec's html js / raw manim code (only for specs you wrote or reviewed)")
    ps.add_argument("--allow-scripts-unsandboxed", action="store_true", help="also run raw manim code when no OS sandbox is available (implies --allow-scripts)")
    sp.add_parser("doctor")
    a = sp.add_parser("new"); a.add_argument("slug"); a.add_argument("--format", default="landscape", choices=list(FORMATS)); a.add_argument("--theme")
    a = sp.add_parser("transcribe"); a.add_argument("audio")
    a = sp.add_parser("images"); a.add_argument("project"); a.add_argument("query"); a.add_argument("-n", type=int, default=4)
    a = sp.add_parser("tts", parents=[pj]); a.add_argument("project"); a.add_argument("--jobs", type=int, help="parallel synthesis processes")
    import music_cli
    music_cli.add_parser(sp, [pj])
    for c in ("mix", "qa"):
        a = sp.add_parser(c, parents=[pj]); a.add_argument("project")
    a = sp.add_parser("build", parents=[pj, ps]); a.add_argument("project")
    a = sp.add_parser("trust", help="let this project's current spec run its scripts (void once video.json/chapters change)"); a.add_argument("project")
    a.add_argument("--yes", action="store_true", help="skip the confirmation (required when stdin is not a terminal)")
    a = sp.add_parser("untrust", help="remove the trust marker"); a.add_argument("project")
    a = sp.add_parser("preview", parents=[pj, ps]); a.add_argument("project"); a.add_argument("--scenes"); a.add_argument("--chapters")
    a = sp.add_parser("render", parents=[pj, ps]); a.add_argument("project"); a.add_argument("--workers", type=int); a.add_argument("--chapters", help="force re-render of these chapters, e.g. 3,4"); a.add_argument("--force", action="store_true", help="ignore the render cache")
    a.add_argument("--draft", action="store_true", help="fast draft profile: 720x1280 for vertical (2/3 scale), lighter encode; separate cache, never final quality")
    a = sp.add_parser("make", parents=[pj, ps]); a.add_argument("project"); a.add_argument("--workers", type=int); a.add_argument("--open", action="store_true")
    a.add_argument("--chapters", help="force re-render (and preview) of these chapters, e.g. 3,4; everything else comes from cache"); a.add_argument("--no-preview", action="store_true")
    a = sp.add_parser("status"); a.add_argument("project"); a.add_argument("--json", action="store_true")
    a = sp.add_parser("clean", help="delete regenerable caches (never finals, specs or sources); --empty: remove empty project folders",
                      formatter_class=argparse.RawDescriptionHelpFormatter,
                      description="Delete what `studio make` can regenerate. Never touched: out/ (final videos, captions, thumbnails),\n"
                                  "video.json, chapters/, assets/, sources/, notes, timeline.json.\n\n"
                                  "  studio clean <project>             draft/preview render units, temp files, units and narration\n"
                                  "                                     phrases no longer in the plan (keeps the narration cache)\n"
                                  "  studio clean <project> --all       also every other regenerable cache: assembled video, render\n"
                                  "                                     units/pages, music/sfx beds, QA frames, prebuild clips and the\n"
                                  "                                     narration phrase cache (next make re-synthesizes the voice)\n"
                                  "  studio clean                       the always-safe garbage of every project\n"
                                  "  studio clean --older-than 30d      plus every cache (but narration) of projects idle that long\n"
                                  "  studio clean --empty [--dry-run]   list, then delete, project folders with no video.json and\n"
                                  "                                     nothing in out/ (folders changed in the last hour are kept)\n"
                                  "Add --dry-run to any form to only list what would go.")
    a.add_argument("project_pos", nargs="?", metavar="project", help="project folder name or path (default: every project)")
    a.add_argument("--project", help=argparse.SUPPRESS)
    a.add_argument("--all", action="store_true", help="drop every regenerable cache of the project, the narration cache too")
    a.add_argument("--older-than", help="also drop every cache of projects idle this long, e.g. 30d")
    a.add_argument("--empty", action="store_true", help="delete empty/aborted project folders (no video.json, nothing in out/)")
    a.add_argument("--dry-run", action="store_true", help="only list what would be removed")
    a = sp.add_parser("learn", help='show [--json] | add "note" [--niche x] | edit <id> "text" | rm <id>')
    a.add_argument("action", choices=["show", "add", "edit", "rm"]); a.add_argument("note", nargs="?", help="note text (add) or note id (edit/rm)")
    a.add_argument("text", nargs="?", help="new text (edit)"); a.add_argument("--niche"); a.add_argument("--json", action="store_true")
    core = set(sp.choices)
    load_extensions(sp)
    x = ap.parse_args(argv)
    _PROG["on"] = bool(getattr(x, "progress_json", False))
    _TRUST["unsandboxed"] = bool(getattr(x, "allow_scripts_unsandboxed", False))
    _TRUST["flag"] = bool(getattr(x, "allow_scripts", False)) or _TRUST["unsandboxed"]
    if _TRUST["flag"] and not _has_tty():
        # fail closed: agents, the app and other automation have no terminal, so they cannot grant themselves
        # script execution; only a `studio trust` a person ran earlier counts there
        log("warning: --allow-scripts ignored (no terminal, or an agent session) — run `studio trust <project>` yourself first")
        _TRUST["flag"] = _TRUST["unsandboxed"] = False
    if getattr(x, "low_power", False):
        os.environ["STUDIO_LOW_POWER"] = "1"
    if x.cmd in ("tts", "render", "make", "preview", "music", "mix") and low_power() and not (x.cmd == "music" and x.project in ("list", "preview")):
        os.environ["STUDIO_LOW_POWER"] = "1"  # pin the decision for spawned workers
        be_gentle()
        m = machine()
        log(f"low-power mode ({'forced' if getattr(x, 'low_power', False) else 'on battery' if m['battery'] else 'auto'}): "
            f"{default_workers()} render workers at lower priority")
    if x.cmd not in core and hasattr(x, "func"):
        return x.func(x)
    if x.cmd == "doctor":
        sys.exit(0 if cmd_doctor() else 1)
    if x.cmd == "new":
        return cmd_new(x.slug, x.format, x.theme)
    if x.cmd == "transcribe":
        return cmd_transcribe(x.audio)
    if x.cmd == "learn":
        return cmd_learn(x.action, x.note, x.niche, x.json, x.text)
    if x.cmd == "clean":
        if x.empty:
            if x.project_pos or x.project or x.all:
                die("--empty works on the whole projects folder; don't combine it with a project or --all")
            return cmd_clean_empty(x.dry_run)
        pj_ = x.project_pos or x.project
        if x.all and not pj_:
            die("--all needs a project: studio clean <project> --all")
        return cmd_clean(proj_dir(pj_) if pj_ else None, x.older_than, x.dry_run, full=x.all)
    if x.cmd == "music":  # music <project> | list | preview <id> | set <project> … (engine/music_cli.py)
        import music_cli
        return music_cli.run(x, sys.modules[__name__])
    pd = proj_dir(x.project)
    if x.cmd == "status":
        return cmd_status(pd, x.json)
    if x.cmd in ("trust", "untrust"):
        return cmd_trust(pd, x.cmd == "trust", getattr(x, "yes", False))
    if x.cmd == "images":
        return cmd_images(pd, x.query, x.n)
    if x.cmd == "tts":
        return cmd_tts(pd, jobs=x.jobs)
    if x.cmd == "build":
        return cmd_build(pd)
    if x.cmd == "preview":
        cmd_build(pd); return cmd_preview(pd, x.scenes, chapters=x.chapters)
    if x.cmd == "render":
        cmd_build(pd); return cmd_render(pd, x.workers, chapters=x.chapters, force=x.force, draft=x.draft)
    if x.cmd == "mix":
        return cmd_mix(pd)
    if x.cmd == "qa":
        sys.exit(0 if cmd_qa(pd) else 1)
    if x.cmd == "make":
        _, ok = cmd_make(pd, x.workers, x.chapters, preview=not x.no_preview, open_=x.open)
        sys.exit(0 if ok else 2)


if __name__ == "__main__":
    main()
