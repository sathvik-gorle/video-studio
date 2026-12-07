"""Shared paths and engine access for the Studio app.

Everything that talks to the engine goes through `studio_argv()` (argv lists, never a shell). Commands that other
streams are still building are detected at runtime with `available()` so the UI can show "not installed yet".
"""
import json, os, re, shutil, subprocess, sys, threading, time
from pathlib import Path

HOME = Path(os.environ.get("STUDIO_HOME", Path.home() / "VideoStudio")).expanduser()
PROJECTS = HOME / "projects"
MODELS = HOME / "models"
ENGINE = Path(__file__).resolve().parent.parent
RUNTIME = ENGINE / "runtime"
REPO = ENGINE.parent
SPEC_MD = REPO / "skills" / "video-studio" / "references" / "spec.md"
APPDATA = HOME / "app"
JOBS = APPDATA / "jobs"
CACHE = APPDATA / "cache"
UPLOADS = APPDATA / "uploads"
PREFS = HOME / "prefs.json"
LEARN_MD = HOME / "learnings.md"

MODES = ["lecture", "paper", "slides", "explainer", "short"]
MODE_LABEL = {"lecture": "Class review", "paper": "Paper explainer", "slides": "Slides → video",
              "explainer": "Explainer", "short": "Short"}

for d in (APPDATA, JOBS, CACHE, UPLOADS, PROJECTS):
    d.mkdir(parents=True, exist_ok=True)


def python_exe():
    v = HOME / ".venv" / "bin" / "python"
    return str(v) if v.exists() else sys.executable


def studio_argv(*args):
    """argv for an engine command. Every element is a separate argument; nothing is ever shell-parsed."""
    return [python_exe(), str(ENGINE / "studio.py"), *[str(a) for a in args]]


def child_env():
    env = dict(os.environ)
    env["PYTHONUNBUFFERED"] = "1"
    env["STUDIO_HOME"] = str(HOME)
    return env


def run_studio(*args, timeout=60, input=None):
    try:
        r = subprocess.run(studio_argv(*args), capture_output=True, text=True, timeout=timeout,
                           env=child_env(), cwd=str(HOME), stdin=None if input is not None else subprocess.DEVNULL,
                           input=input)
        return r.returncode, r.stdout, r.stderr
    except subprocess.TimeoutExpired:
        return 124, "", "timed out"
    except Exception as e:  # noqa
        return 1, "", str(e)


# ----------------------------------------------------------------------------- command detection
_cmd_cache = {"t": 0, "cmds": set(), "flags": {}}
_cmd_lock = threading.Lock()


def commands(refresh=False):
    """Subcommands the engine currently offers (parsed from `studio -h`)."""
    with _cmd_lock:
        if refresh or time.time() - _cmd_cache["t"] > 20:
            code, out, err = run_studio("-h", timeout=30)
            m = re.search(r"\{([a-z0-9_,\-]+)\}", out + err)
            _cmd_cache["cmds"] = set(m.group(1).split(",")) if m else set()
            _cmd_cache["flags"] = {}
            _cmd_cache["t"] = time.time()
        return set(_cmd_cache["cmds"])


def available(cmd):
    return cmd in commands()


def flags(cmd):
    """Option strings a subcommand accepts (parsed from `studio <cmd> -h`)."""
    commands()
    with _cmd_lock:
        if cmd in _cmd_cache["flags"]:
            return _cmd_cache["flags"][cmd]
    code, out, err = run_studio(cmd, "-h", timeout=30)
    txt = out + err
    fl = set(re.findall(r"(?<![\w-])(--[a-z][a-z0-9\-]*)", txt))
    pos = re.search(r"usage:.*", txt)
    res = {"flags": sorted(fl), "help": txt[:4000], "ok": code == 0}
    with _cmd_lock:
        _cmd_cache["flags"][cmd] = res
    return res


# ----------------------------------------------------------------------------- json helpers
def read_json(p, default=None):
    try:
        return json.loads(Path(p).read_text())
    except Exception:
        return default


def write_json(p, obj):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + f".tmp{os.getpid()}{threading.get_ident()}")
    tmp.write_text(json.dumps(obj, indent=1, ensure_ascii=False))
    os.replace(tmp, p)


# ----------------------------------------------------------------------------- path safety
class PathError(Exception):
    pass


def inside(base, target):
    """Resolve `target` (absolute or relative to base) and require it to stay inside `base`."""
    base = Path(base).resolve()
    t = Path(target)
    t = (base / t) if not t.is_absolute() else t
    t = t.resolve()
    if t != base and base not in t.parents:
        raise PathError("path escapes its root")
    return t


SLUG_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._\- ]{0,150}$")


def project_path(slug):
    if not isinstance(slug, str) or not SLUG_RE.match(slug) or ".." in slug or "/" in slug:
        raise PathError("bad project name")
    p = inside(PROJECTS, slug)
    if p.parent != PROJECTS.resolve() or not p.is_dir():
        raise PathError("no such project")
    return p


def slugify(s, n=48):
    return re.sub(r"[^a-z0-9]+", "-", (s or "").lower()).strip("-")[:n] or "video"


# ----------------------------------------------------------------------------- catalog (contract 5)
_FALLBACK_THEMES = [
    {"name": "midnight", "look": "navy, violet and cyan", "bg": "mesh", "mode": "dark"},
    {"name": "finance", "look": "black-green, emerald and gold, mono numbers", "bg": "grid", "mode": "dark"},
    {"name": "paper", "look": "warm paper, serif, rust ink", "bg": "grain", "mode": "light"},
    {"name": "chalk", "look": "chalkboard, yellow chalk", "bg": "grain", "mode": "dark"},
    {"name": "neon", "look": "black, pink and cyan, uppercase", "bg": "mesh", "mode": "dark"},
    {"name": "clean", "look": "white, blue", "bg": "grid", "mode": "light"},
    {"name": "sport", "look": "charcoal, orange and yellow, condensed caps", "bg": "stripes", "mode": "dark"},
    {"name": "space", "look": "starfield, teal", "bg": "stars", "mode": "dark"},
]


def _md_table(text, header):
    i = text.find(header)
    if i < 0:
        return []
    rows = []
    for line in text[i:].splitlines()[1:]:
        if line.startswith("## "):
            break
        if line.startswith("|") and not re.match(r"^\|\s*-", line):
            rows.append([c.strip().strip("`") for c in line.strip().strip("|").split("|")])
    return rows[1:] if rows else []


def _from_spec_md():
    try:
        t = SPEC_MD.read_text()
    except Exception:
        return None, None
    themes = []
    for r in _md_table(t, "## Themes"):
        if len(r) >= 2 and re.match(r"^[a-z0-9_\-]+$", r[0]):
            themes.append({"name": r[0], "look": r[1], "bg": r[2] if len(r) > 2 else ""})
    voices = []
    for r in _md_table(t, "## Voices"):
        if len(r) >= 2 and re.match(r"^[a-z]{2}_[a-z]+$", r[0]):
            voices.append({"id": r[0], "character": r[1], "good_for": r[2] if len(r) > 2 else ""})
    return themes or None, voices or None


def catalog():
    """Themes, visual types and voices from engine/runtime/catalog.json, falling back to spec.md."""
    f = RUNTIME / "catalog.json"
    cat = read_json(f, None) if f.exists() else None
    src = "catalog.json" if cat else "spec.md"
    themes, voices, types = [], [], []
    if isinstance(cat, dict):
        for t in cat.get("themes") or []:
            if isinstance(t, str):
                t = {"name": t}
            if isinstance(t, dict) and t.get("name"):
                t = dict(t)
                if "mode" not in t:
                    t["mode"] = "light" if t.get("light") or t.get("scheme") == "light" else "dark"
                themes.append(t)
        for v in cat.get("voices") or []:
            if isinstance(v, str):
                v = {"id": v}
            if isinstance(v, dict):
                v = dict(v)
                v["id"] = v.get("id") or v.get("name") or v.get("voice")
                if v["id"]:
                    voices.append(v)
        for v in cat.get("visual_types") or cat.get("types") or cat.get("visuals") or []:
            if isinstance(v, dict) and v.get("type"):
                types.append({"type": v["type"], "use_for": v.get("use_for", ""), "robust_for_local": v.get("robust_for_local")})
    st, sv = _from_spec_md()
    if not themes:
        themes = st or _FALLBACK_THEMES
        fb = {t["name"]: t for t in _FALLBACK_THEMES}
        for t in themes:
            t.setdefault("mode", fb.get(t["name"], {}).get("mode", "dark"))
    if not voices:
        voices = sv or []
    bgs = (cat or {}).get("backgrounds") if isinstance(cat, dict) else None
    fonts = (cat or {}).get("fonts") if isinstance(cat, dict) else None
    return {"source": src, "mtime": f.stat().st_mtime if f.exists() else 0, "themes": themes, "voices": voices,
            "visual_types": types,
            "backgrounds": bgs or ["", "solid", "grid", "paper", "stripes", "stars", "mesh"],
            "fonts": fonts or [{"id": "", "label": "Theme default"},
                               {"id": "'New York', 'Iowan Old Style', Georgia, serif", "label": "Serif (New York)"},
                               {"id": "'SF Pro Display', 'Helvetica Neue', sans-serif", "label": "Grotesk (SF Pro)"},
                               {"id": "'Avenir Next', Avenir, sans-serif", "label": "Geometric (Avenir Next)"},
                               {"id": "'JetBrains Mono', 'SF Mono', Menlo, monospace", "label": "Mono"}],
            "transitions": ["fade", "slide", "zoom", "cut"], "caption_styles": ["", "bold"]}


def runtime_hash():
    import hashlib
    h = hashlib.sha1()
    for n in ("runtime.js", "themes.css"):
        f = RUNTIME / n
        if f.exists():
            h.update(f.read_bytes())
    return h.hexdigest()[:12]


# ----------------------------------------------------------------------------- prefs (contract 8)
DEFAULT_PRESETS = {
    "lecture": {"theme": "paper", "voice": "af_heart", "speed": 1.0, "music": "calm", "pacing": "normal", "density": "balanced",
                "depth": "standard", "minutes": "auto", "visual_bias": ["diagrams", "source pages"], "captions": True,
                "extra_instructions": ""},
    "paper": {"theme": "clean", "voice": "bm_george", "speed": 1.0, "music": "focus", "pacing": "normal", "density": "balanced",
              "depth": "deep", "minutes": 12, "visual_bias": ["diagrams", "equations", "source pages"], "captions": True,
              "extra_instructions": ""},
    "slides": {"theme": "clean", "voice": "am_michael", "speed": 1.0, "music": "calm", "pacing": "normal", "density": "balanced",
               "depth": "standard", "minutes": "auto", "visual_bias": ["source pages"], "captions": True, "extra_instructions": ""},
    "explainer": {"theme": "midnight", "voice": "am_michael", "speed": 1.0, "music": "focus", "pacing": "normal",
                  "density": "balanced", "depth": "standard", "minutes": 8, "visual_bias": ["diagrams", "charts"],
                  "captions": True, "extra_instructions": ""},
    "short": {"theme": "neon", "voice": "am_puck", "speed": 1.1, "music": "upbeat", "pacing": "brisk", "density": "light",
              "depth": "overview", "minutes": 1.0, "seconds": 60, "visual_bias": ["charts"], "captions": True,
              "caption_style": "bold", "extra_instructions": ""},
}


def load_prefs():
    p = read_json(PREFS, {}) or {}
    p.setdefault("defaults", {})
    p.setdefault("presets", {})
    for m, d in DEFAULT_PRESETS.items():
        cur = p["presets"].get(m) or {}
        p["presets"][m] = {**d, **cur}
    return p


def save_prefs(new):
    cur = read_json(PREFS, {}) or {}
    if isinstance(new.get("defaults"), dict):
        cur["defaults"] = {**cur.get("defaults", {}), **new["defaults"]}
    if isinstance(new.get("presets"), dict):
        cur.setdefault("presets", {})
        for m, v in new["presets"].items():
            if m in MODES and isinstance(v, dict):
                cur["presets"][m] = {**cur["presets"].get(m, {}), **v}
    write_json(PREFS, cur)
    return load_prefs()


# ----------------------------------------------------------------------------- learnings (contract 8)
def lessons():
    """Every stored lesson as [{id, niche, date, text}]. Prefers `studio learn show --json`."""
    code, out, err = run_studio("learn", "show", "--json", timeout=30)
    if code == 0:
        try:
            data = json.loads(out)
            items = _norm_lessons(data)
            if items is not None:
                return {"source": "studio learn show --json", "items": items, "editable": LEARN_MD.exists()}
        except Exception:
            pass
    return {"source": str(LEARN_MD), "items": _parse_learn_md(), "editable": True}


def _norm_lessons(data):
    out = []
    if isinstance(data, dict) and isinstance(data.get("notes") or data.get("lessons") or data.get("items"), list):
        data = data.get("notes") or data.get("lessons") or data.get("items")
    if isinstance(data, dict):
        secs = data.get("sections", data)
        for niche, notes in secs.items():
            if isinstance(notes, list):
                for n in notes:
                    if isinstance(n, str):
                        out.append({"niche": niche, "date": "", "text": n})
                    elif isinstance(n, dict):
                        out.append({"niche": n.get("niche", niche), "date": n.get("date", ""), "text": n.get("text") or n.get("note", "")})
    elif isinstance(data, list):
        for n in data:
            if isinstance(n, dict):
                out.append({"niche": n.get("niche") or n.get("section") or "global", "date": n.get("date", ""),
                            "text": n.get("text") or n.get("note", ""), **({"id": n["id"]} if "id" in n else {})})
    else:
        return None
    for i, n in enumerate(out):
        n["niche"] = _niche_name(n["niche"])
        n["id"] = _lesson_id(n)  # same scheme as the learnings.md parser, so edit/delete always match
    return out


def _niche_name(s):
    s = (s or "global").strip()
    s = re.sub(r"^## ?", "", s)
    if s.lower().startswith("niche:"):
        s = s.split(":", 1)[1].strip()
    if s.lower() in ("global taste", "global", ""):
        return "global"
    return s


def _lesson_id(n):
    import hashlib
    return hashlib.sha1(f"{n['niche']}|{n.get('date','')}|{n['text']}".encode()).hexdigest()[:12]


LINE_RE = re.compile(r"^- (\d{4}-\d{2}-\d{2}): (.*)$")


def _parse_learn_md():
    if not LEARN_MD.exists():
        return []
    sec, out = "global", []
    for line in LEARN_MD.read_text().splitlines():
        if line.startswith("## "):
            sec = _niche_name(line[3:])
            continue
        m = LINE_RE.match(line)
        if m:
            n = {"niche": sec, "date": m.group(1), "text": m.group(2)}
            n["id"] = _lesson_id(n)
            out.append(n)
        elif line.startswith("- "):
            n = {"niche": sec, "date": "", "text": line[2:]}
            n["id"] = _lesson_id(n)
            out.append(n)
    return out


_learn_lock = threading.Lock()


def edit_lesson(lid, text=None, delete=False):
    """Edit or delete one lesson line in learnings.md (the store behind `studio learn`)."""
    with _learn_lock:
        if not LEARN_MD.exists():
            raise KeyError(lid)
        lines = LEARN_MD.read_text().splitlines(keepends=True)
        sec = "global"
        for i, line in enumerate(lines):
            raw = line.rstrip("\n")
            if raw.startswith("## "):
                sec = _niche_name(raw[3:])
                continue
            m = LINE_RE.match(raw)
            n = {"niche": sec, "date": m.group(1), "text": m.group(2)} if m else (
                {"niche": sec, "date": "", "text": raw[2:]} if raw.startswith("- ") else None)
            if n and _lesson_id(n) == lid:
                if delete:
                    lines[i] = ""
                else:
                    clean = re.sub(r"\s+", " ", text or "").strip()
                    if not clean:
                        raise ValueError("empty lesson")
                    lines[i] = (f"- {n['date']}: {clean}\n" if n["date"] else f"- {clean}\n")
                tmp = LEARN_MD.with_name(LEARN_MD.name + ".tmp")
                tmp.write_text("".join(lines))
                os.replace(tmp, LEARN_MD)
                return True
        raise KeyError(lid)


def add_lesson(text, niche=None):
    args = ["learn", "add", text]
    if niche and niche != "global":
        args += ["--niche", niche]
    return run_studio(*args, timeout=30)


# ----------------------------------------------------------------------------- local models / directors
def _http_json(url, timeout=0.6):
    import urllib.request
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return json.loads(r.read())
    except Exception:
        return None


def local_models():
    """What local LLM runtimes and models exist on this Mac (best effort, read-only)."""
    out = {"runtimes": [], "models": []}
    ol = shutil.which("ollama") or (Path("/opt/homebrew/bin/ollama") if Path("/opt/homebrew/bin/ollama").exists() else None)
    tags = _http_json("http://127.0.0.1:11434/api/tags")
    if ol or tags:
        out["runtimes"].append({"name": "Ollama", "installed": bool(ol), "running": tags is not None})
        for m in (tags or {}).get("models", []):
            out["models"].append({"runtime": "Ollama", "name": m.get("name"), "size": m.get("size", 0)})
    lms = _http_json("http://127.0.0.1:1234/v1/models")
    if lms:
        out["runtimes"].append({"name": "LM Studio", "installed": True, "running": True})
        for m in lms.get("data", []):
            out["models"].append({"runtime": "LM Studio", "name": m.get("id"), "size": 0})
    try:
        import importlib.util
        has_mlx_lm = importlib.util.find_spec("mlx_lm") is not None
    except Exception:
        has_mlx_lm = False
    if not has_mlx_lm:
        has_mlx_lm = (HOME / ".venv" / "lib").exists() and any((HOME / ".venv" / "lib").glob("python3*/site-packages/mlx_lm"))
    out["runtimes"].append({"name": "MLX-LM", "installed": has_mlx_lm, "running": None})
    hub = Path(os.environ.get("HF_HOME", Path.home() / ".cache" / "huggingface")) / "hub"
    if hub.exists():
        for d in sorted(hub.glob("models--*")):
            name = d.name[len("models--"):].replace("--", "/")
            if re.search(r"(?i)(llm|qwen|llama|mistral|gemma|phi|deepseek|instruct|chat|gpt-oss|granite)", name):
                out["models"].append({"runtime": "Hugging Face cache", "name": name, "size": dir_size(d), "path": str(d)})
    if MODELS.exists():
        for f in sorted(MODELS.rglob("*")):
            if f.is_file() and f.suffix in (".gguf", ".onnx", ".bin", ".safetensors"):
                out["models"].append({"runtime": "~/VideoStudio/models", "name": str(f.relative_to(MODELS)), "size": f.stat().st_size})
    return out


def directors():
    lm = local_models()
    llm_models = [m for m in lm["models"] if m["runtime"] != "~/VideoStudio/models"]
    running = [r for r in lm["runtimes"] if r.get("running")]
    auto = available("auto")
    claude = shutil.which("claude") or (Path.home() / ".local" / "bin" / "claude" if (Path.home() / ".local" / "bin" / "claude").exists() else None)
    local_ok = bool(running and llm_models) or any(r["name"] == "MLX-LM" and r["installed"] for r in lm["runtimes"]) and bool(llm_models)
    local_note = ("ready — " + ", ".join(sorted({m["name"] for m in llm_models})[:3])) if local_ok else (
        "no local model found yet" if not llm_models else "model found; runtime not running")
    return {
        "auto_installed": auto,
        "local": {"ok": local_ok and auto, "note": local_note if auto else "studio auto not installed yet"},
        "claude": {"ok": bool(claude) and auto, "note": ("claude CLI found" if claude else "claude CLI not found") if auto else "studio auto not installed yet"},
    }


def premium_voices():
    # presence only; never read, show or store the values
    out = []
    if os.environ.get("ELEVENLABS_API_KEY"):
        out.append({"engine": "elevenlabs", "label": "ElevenLabs", "note": "key present in environment"})
    if os.environ.get("OPENAI_API_KEY"):
        out.append({"engine": "openai", "label": "OpenAI TTS", "note": "key present in environment",
                    "voices": ["alloy", "ash", "ballad", "coral", "echo", "fable", "nova", "onyx", "sage", "shimmer"]})
    return out


# ----------------------------------------------------------------------------- disk
def dir_size(p):
    tot = 0
    try:
        for root, dirs, files in os.walk(p, followlinks=False):
            for f in files:
                try:
                    tot += os.lstat(os.path.join(root, f)).st_size
                except OSError:
                    pass
    except OSError:
        pass
    return tot


def human_bytes(n):
    for u in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or u == "TB":
            return f"{n:.0f} {u}" if u in ("B", "KB") else f"{n:.1f} {u}"
        n /= 1024
