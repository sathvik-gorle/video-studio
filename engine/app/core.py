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


class Refused(Exception):
    """An engine command the app must never start (publish connect / unattended / a real publish run …)."""


# Subcommand allowlist for the publish and release groups. Everything else in those groups is refused here (and again
# in runner.py for detached jobs): connecting accounts, unattended posting and real uploads are for a person in Terminal.
PUBLISH_OK = {("queue", "add"), ("queue", "list"), ("queue", "remove"), ("queue", "retry"), ("queue", "done"),
              ("meta",), ("pack",), ("run",), ("status",)}
RELEASE_OK = {"prepare", "check", "stats"}


def check_engine_args(args):
    a = [str(x) for x in args]
    if not a:
        return
    if a[0] == "publish":
        rest = a[1:]
        if rest in (["-h"], ["--help"]):
            return
        sub = rest[0] if rest else ""
        if sub in ("connect", "unattended"):
            raise Refused(f"`studio publish {sub}` is never run by the app; run it yourself in Terminal")
        if sub == "run":
            # only exactly `run --dry-run [--limit N]`
            tail = rest[1:]
            ok = tail[:1] == ["--dry-run"] and (len(tail) == 1 or (len(tail) == 3 and tail[1] == "--limit" and tail[2].isdigit()))
            if not ok:
                raise Refused("the app only runs `studio publish run --dry-run`; real posting is started by you in Terminal")
            return
        key = tuple(rest[:2]) if sub == "queue" else (sub,)
        if key not in PUBLISH_OK:
            raise Refused(f"`studio publish {' '.join(rest[:2])}` is not allowed from the app")
        if "--privacy" in rest:
            raise Refused("the app never sets publish privacy; it stays private unless you choose otherwise in Terminal")
    elif a[0] == "release":
        rest = a[1:]
        if rest in (["-h"], ["--help"]):
            return
        if not rest or rest[0] not in RELEASE_OK:
            raise Refused(f"`studio release {rest[0] if rest else ''}` is not allowed from the app")
        if rest[0] == "stats" and len(rest) > 1 and not rest[1].startswith("-") and rest[1] not in ("import", "report"):
            raise Refused(f"`studio release stats {rest[1]}` is not allowed from the app")


def studio_argv(*args):
    """argv for an engine command. Every element is a separate argument; nothing is ever shell-parsed."""
    check_engine_args(args)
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
    """Themes, visual types and voices from engine/runtime/catalog.json (contract 5); spec.md only as a fallback."""
    f = RUNTIME / "catalog.json"
    cat = read_json(f, None) if f.exists() else None
    src = "catalog.json" if isinstance(cat, dict) and cat.get("themes") else "spec.md"
    themes, voices, types = [], [], []
    if src == "catalog.json":
        for t in cat.get("themes") or []:
            t = {"name": t} if isinstance(t, str) else dict(t)
            if t.get("name"):
                t.setdefault("mode", "dark")
                themes.append(t)
        for v in cat.get("voices") or []:
            v = {"id": v} if isinstance(v, str) else dict(v)
            v["id"] = v.get("id") or v.get("name") or v.get("voice")
            if v["id"]:
                voices.append(v)
        for v in cat.get("types") or cat.get("visual_types") or []:
            if isinstance(v, dict) and v.get("type") and not v.get("retired") and not v.get("hidden") and v["type"] not in RETIRED_TYPES:
                types.append({"type": v["type"], "use_for": v.get("use_for", ""), "robust_for_local": v.get("robust_for_local")})
    else:
        st, sv = _from_spec_md()
        themes = st or _FALLBACK_THEMES
        voices = sv or []
    cat = cat if isinstance(cat, dict) else {}
    return {"source": src, "mtime": f.stat().st_mtime if f.exists() else 0, "themes": themes, "voices": voices,
            "visual_types": types, "theme_aliases": cat.get("theme_aliases") or {},
            "voice_notes": cat.get("voice_notes") or "",
            "backgrounds": [""] + [b for b in (cat.get("backgrounds") or ["flat", "grid", "grain", "dots"]) if b],
            "fonts": cat.get("fonts") or [{"id": "", "label": "Theme default"},
                                          {"id": "'New York', 'Iowan Old Style', Georgia, serif", "label": "Serif (New York)"},
                                          {"id": "'SF Pro Display', 'Helvetica Neue', sans-serif", "label": "Grotesk (SF Pro)"},
                                          {"id": "'Avenir Next', Avenir, sans-serif", "label": "Geometric (Avenir Next)"},
                                          {"id": "'JetBrains Mono', 'SF Mono', Menlo, monospace", "label": "Mono"}],
            "transitions": ["fade", "slide", "zoom", "cut"],
            "caption_styles": cat.get("caption_styles") or ["", "bold"]}


def theme_names():
    c = catalog()
    return {t["name"] for t in c["themes"]} | set(c["theme_aliases"])


# ----------------------------------------------------------------------------- research presets (docs/research)
RESEARCH = REPO / "docs" / "research"
LONGFORM_FOR_MODE = {"lecture": ["lecture_review_10", "lecture_review_30", "lecture_review_60", "exam_cram"],
                     "paper": ["paper_explainer_short", "paper_explainer_long"],
                     "slides": ["slides_walkthrough"], "explainer": ["concept_deep_dive"]}


RETIRED_TYPES = {"rig2d"}  # 2D stick-figure skits: cut for quality (2026-12-07); old specs still render, nothing offers it


def retired_styles():
    """{preset id: {"replaced_by", "reason"}} for short presets retired from the research files ("retired_presets"); never offered."""
    out = {}
    for fn in ("shorts-presets.json", "shorts-entertainment-presets.json"):
        d = read_json(RESEARCH / fn, {}) or {}
        for p in d.get("retired_presets") or []:
            if isinstance(p, dict) and isinstance(p.get("id"), str):
                out[p["id"]] = {"replaced_by": p.get("replaced_by") if isinstance(p.get("replaced_by"), str) else "inkstory",
                                "reason": str(p.get("retired_reason") or "cut for quality")[:200]}
    return out


def retired_style_message(sid):
    """A user-facing note for a retired short style id, or None."""
    r = retired_styles().get(sid)
    if r is None:
        return None
    return f"'{sid}' is a retired style ({r['reason']}). Try the {r['replaced_by']} style instead."


def styles():
    """Short styles (educational + entertainment) and long-form structures, summarised for pickers."""
    out = {"short": [], "longform": {}, "longform_by_minutes": {}}
    for fam, fn in (("educational", "shorts-presets.json"), ("entertainment", "shorts-entertainment-presets.json")):
        d = read_json(RESEARCH / fn, {}) or {}
        for p in d.get("presets") or []:
            if not isinstance(p, dict) or not p.get("id"):
                continue
            v = p.get("voice") or {}
            vs = p.get("visual_style") or {}
            out["short"].append({"id": p["id"], "family": fam, "name": p.get("name", p["id"]), "description": p.get("description", ""),
                                 "length_s": p.get("length_s"), "needs": p.get("needs") or [], "cast": p.get("cast"),
                                 "examples": (p.get("example_topics") or [])[:4], "voice": v.get("kokoro_voice"),
                                 "speed": v.get("speed"), "theme": vs.get("theme"), "caption_style": p.get("caption_style"),
                                 "music": (p.get("music") or {}).get("mood") if isinstance(p.get("music"), dict) else None,
                                 "premise_required": fam == "entertainment"})
    d = read_json(RESEARCH / "longform-presets.json", {}) or {}
    byid = {p["id"]: p for p in d.get("presets") or [] if isinstance(p, dict) and p.get("id")}
    for mode, ids in LONGFORM_FOR_MODE.items():
        out["longform"][mode] = [{"id": i, "name": byid[i].get("name", i), "minutes_range": byid[i].get("minutes_range"),
                                  "structure": [x.get("segment") for x in byid[i].get("structure") or []],
                                  "rules": (byid[i].get("rules") or [])[:3]} for i in ids if i in byid]
    out["longform_by_minutes"] = d.get("variant_by_minutes") or {}
    return out


def runtime_hash():
    import hashlib
    h = hashlib.sha1()
    for n in ("runtime.js", "themes.css"):
        f = RUNTIME / n
        if f.exists():
            h.update(f.read_bytes())
    return h.hexdigest()[:12]


# ----------------------------------------------------------------------------- prefs (contract 8)
DEFAULT_PRESETS = {  # themes are catalog names; pace calm|steady|lively|fast; density low|medium|high
    "lecture": {"theme": "lecture", "voice": "af_heart", "speed": 1.0, "music": "calm", "pacing": "steady", "density": "medium",
                "depth": "standard", "minutes": "auto", "structure": "", "visual_bias": ["diagram", "page"], "captions": True,
                "caption_style": "", "extra_instructions": ""},
    "paper": {"theme": "slate", "voice": "bm_george", "speed": 1.0, "music": "focus", "pacing": "steady", "density": "medium",
              "depth": "deep", "minutes": 12, "structure": "paper_explainer_short", "visual_bias": ["diagram", "equation", "page"],
              "captions": True, "caption_style": "", "extra_instructions": ""},
    "slides": {"theme": "swiss", "voice": "am_michael", "speed": 1.0, "music": "calm", "pacing": "steady", "density": "medium",
               "depth": "standard", "minutes": "auto", "structure": "slides_walkthrough", "visual_bias": ["page"], "captions": True,
               "caption_style": "", "extra_instructions": ""},
    "explainer": {"theme": "lecture", "voice": "am_michael", "speed": 1.0, "music": "focus", "pacing": "steady",
                  "density": "medium", "depth": "standard", "minutes": 8, "structure": "concept_deep_dive",
                  "visual_bias": ["diagram", "chart"], "captions": True, "caption_style": "", "extra_instructions": ""},
    "short": {"theme": "poster", "voice": "am_puck", "speed": 1.1, "music": "upbeat", "pacing": "lively", "density": "low",
              "depth": "overview", "minutes": 1.0, "seconds": 45, "style": "", "cast": [], "visual_bias": [],
              "captions": True, "caption_style": "karaoke", "extra_instructions": ""},
}
LEGACY = {"pacing": {"relaxed": "calm", "normal": "steady", "brisk": "lively"},
          "density": {"light": "low", "balanced": "medium", "dense": "high"}}


def load_prefs():
    p = read_json(PREFS, {}) or {}
    p.setdefault("defaults", {})
    p.setdefault("presets", {})
    for m, d in DEFAULT_PRESETS.items():
        cur = dict(p["presets"].get(m) or {})
        for k, mp in LEGACY.items():  # values saved by earlier app versions
            if cur.get(k) in mp:
                cur[k] = mp[cur[k]]
        if cur.get("theme"):
            cat = catalog()
            if cur["theme"] not in {t["name"] for t in cat["themes"]}:
                cur["theme"] = cat["theme_aliases"].get(cur["theme"]) or d["theme"]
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
    if isinstance(new.get("music"), dict) and isinstance(new["music"].get("default"), dict):  # per-style music defaults
        mu = cur.get("music") if isinstance(cur.get("music"), dict) else {}
        dd = dict(mu.get("default") or {}) if isinstance(mu.get("default"), dict) else {}
        for k, v in new["music"]["default"].items():
            if v is None:
                dd.pop(k, None)
            elif isinstance(v, str):
                dd[k] = v
        cur["music"] = {**mu, "default": dd}
    write_json(PREFS, cur)
    return load_prefs()


# ----------------------------------------------------------------------------- learnings (contract 8)
def lessons():
    """Every stored lesson as [{id, niche, date, text}] from `studio learn show --json` (stable engine ids)."""
    code, out, err = run_studio("learn", "show", "--json", timeout=30)
    items = []
    if code == 0:
        try:
            data = json.loads(out)
        except Exception:
            data = {}
        for sec, notes in (data.items() if isinstance(data, dict) else []):
            if sec.startswith("_") or not isinstance(notes, list):
                continue
            for n in notes:
                if isinstance(n, dict) and n.get("id"):
                    items.append({"id": str(n["id"]), "niche": _niche_name(sec), "date": n.get("date", ""),
                                  "text": n.get("note") or n.get("text") or ""})
    edit = "edit" in flags("learn")["help"]
    return {"source": "the studio's lesson store (~/VideoStudio/learnings.md)", "items": items, "editable": edit, "ok": code == 0}


def _niche_name(s):
    s = (s or "global").strip()
    if s.lower().startswith("niche:"):
        s = s.split(":", 1)[1].strip()
    return "global" if s.lower() in ("global taste", "global", "") else s


LESSON_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_\-]{3,39}$")


def edit_lesson(lid, text=None, delete=False):
    """`studio learn edit <id> <text>` / `studio learn rm <id>` — the engine owns the store."""
    if not LESSON_ID.match(lid or ""):
        raise ValueError("bad lesson id")
    if delete:
        code, out, err = run_studio("learn", "rm", lid, timeout=30)
    else:
        clean = re.sub(r"\s+", " ", text or "").strip()
        if not clean:
            raise ValueError("empty lesson")
        code, out, err = run_studio("learn", "edit", lid, clean if not clean.startswith("-") else " " + clean, timeout=30)
    if code != 0:
        raise KeyError((err or out).strip()[-200:] or lid)
    return True


def add_lesson(text, niche=None):
    text = text if not text.startswith("-") else " " + text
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
            if re.search(r"(?i)(llm|qwen|llama|mistral|gemma|phi|deepseek|instruct|chat|gpt-oss|granite)", name) and \
                    not re.search(r"(?i)(tts|whisper|asr|embed|voice|kokoro|vae|diffusion|flux|clip)", name):  # writer models only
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
    names = [m["name"] for m in llm_models if m["runtime"] in ("Ollama", "LM Studio")] or [m["name"] for m in llm_models]
    local_note = ("ready — " + ", ".join(sorted(set(names))[:3]) + (f" +{len(set(names)) - 3} more" if len(set(names)) > 3 else "")) if local_ok else (
        "no local model found yet" if not llm_models else "model found; runtime not running")
    return {
        "auto_installed": auto,
        "local": {"ok": local_ok and auto, "note": local_note if auto else "video making isn't set up yet (System → Run check)"},
        "claude": {"ok": bool(claude) and auto, "note": ("uses your Claude Code login (claude CLI found)" if claude else "needs the claude CLI with a Claude Code login (not found)") if auto else "video making isn't set up yet (System → Run check)"},
        "api": api_director(auto),
    }


def _writer_module():
    """director/claude_writer.py loaded by path (stdlib only at import; the SDK is never imported here)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("_studio_claude_writer", ENGINE / "director" / "claude_writer.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def api_director(auto=True):
    """The "Claude (API key)" director (`--llm api`): ok only when a key is found and the monthly budget is not used up.
    The note says "key found · $X of $Y used this month" or why it is off; the key itself is never read into the result."""
    if not auto:
        return {"ok": False, "note": "video making isn't set up yet (System → Run check)"}
    try:
        cw = _writer_module()
        key, _src, problem = cw.find_key()
        found = bool(key)
        del key
        s = cw.settings()
        spent, budget = cw.Ledger().spent(), float(s["monthly_budget_usd"])
    except Exception as e:
        return {"ok": False, "note": f"key check failed ({type(e).__name__})"}
    usage = f"${spent:.2f} of ${budget:.2f} used this month"
    if not found:
        ok, note = False, ("the saved key file can be read by other users — click Fix permissions on the System page"
                           if problem and "readable by other users" in str(problem) else
                           problem if problem and not str(problem).lower().startswith("no api key") else
                           "no API key saved — add one on the System page (Claude API key panel); local models write meanwhile")
    elif spent >= budget:
        ok, note = False, f"monthly budget reached · {usage}"
    else:
        ok, note = True, f"key found · {usage}"
    return {"ok": ok, "note": KEY_LIKE_RE.sub("sk-ant-…", note)[:200], "spent": round(spent, 2), "budget": round(budget, 2)}


_presets_cache = {"key": None, "list": []}
PRESET_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,47}$")
VOICE_PRESETS_CODE = """import json,sys; sys.path.insert(0, sys.argv[1]); from voice import presets as p
print(json.dumps(p.describe()))"""


def _sample_voice(v):
    """A Kokoro id (or a+b blend) the sample endpoint can play for a preset's voice, or None (another engine)."""
    # "timbre/prosody" split voices: sample the timbre voice
    parts = [x.split(":")[0].split("/")[0].strip() for x in str(v or "").split("+") if x.strip()]
    if not parts or len(parts) > 2 or not all(re.match(r"^[a-z]{2}_[a-z]+$", x) for x in parts):
        return None
    return "+".join(parts)


def voice_presets():
    """Named voice presets from engine/voice/presets.py describe(), read through the engine venv (never hard-coded:
    presets can be added at any time) and cached by the voice package's file mtimes.
    -> [{"id", "voice", "engine", "speed", "pitch", "about", "grade", "sample_voice"}]"""
    d = ENGINE / "voice"
    try:
        key = tuple((f.name, f.stat().st_mtime) for f in sorted(d.glob("*.py")))
    except OSError:
        return []
    with _cmd_lock:
        if _presets_cache["key"] == key:
            return list(_presets_cache["list"])
    out = []
    try:
        r = subprocess.run([python_exe(), "-c", VOICE_PRESETS_CODE, str(ENGINE)], capture_output=True, text=True, timeout=60,
                           env=child_env(), cwd=str(HOME), stdin=subprocess.DEVNULL)
        raw = json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 and r.stdout.strip() else {}
    except Exception:
        raw = {}
    for name, v in (raw.items() if isinstance(raw, dict) else []):
        if not isinstance(v, dict) or not PRESET_NAME_RE.match(str(name)):
            continue
        num = lambda x: x if isinstance(x, (int, float)) and not isinstance(x, bool) else None
        out.append({"id": name, "voice": str(v.get("voice") or "")[:80], "engine": str(v.get("engine") or "kokoro")[:20],
                    "engine_label": str(v.get("engine_label") or "")[:40], "fallback": str(v.get("fallback") or "")[:48] or None,
                    "speed": num(v.get("speed")), "pitch": num(v.get("pitch")), "about": str(v.get("about") or "")[:200],
                    "grade": str(v.get("grade") or "")[:4] or None,
                    "sample_voice": _sample_voice(v.get("voice")) if str(v.get("engine") or "kokoro") == "kokoro" else None})
    out.sort(key=lambda x: x["id"])
    with _cmd_lock:
        _presets_cache.update(key=key, list=out)
    return list(out)


_natural_cache = {"t": 0.0, "v": None}


def natural_voice_status(max_age=30.0):
    """`python -m voice.qwen_engine --status` (local Qwen3-TTS installed or not; starts nothing, no network), plus
    the voice_natural preference. -> {"installed", "reason", "engine", "model", "prefer"}"""
    now = time.time()
    if _natural_cache["v"] is None or now - _natural_cache["t"] >= max_age:
        try:
            r = subprocess.run([python_exe(), "-m", "voice.qwen_engine", "--status"], cwd=str(ENGINE), capture_output=True,
                               text=True, timeout=30, env=child_env(), stdin=subprocess.DEVNULL)
            v = json.loads(r.stdout.strip().splitlines()[-1])
        except Exception as e:
            v = {"installed": False, "reason": f"status unavailable ({type(e).__name__})"}
        v = {"installed": bool(v.get("installed")), "reason": str(v.get("reason") or "")[:160],
             "engine": "Qwen3-TTS", "model": str(v.get("model") or "")[:80]}
        _natural_cache.update(t=now, v=v)
    prefer = bool(((read_json(PREFS, {}) or {}).get("defaults") or {}).get("voice_natural"))
    return dict(_natural_cache["v"], prefer=prefer)


KEY_LIKE_RE = re.compile(r"sk-ant-[A-Za-z0-9_\-]+")
_writer_cache = {"t": 0.0, "v": None}


def writer_check(max_age=30.0):
    """`python -m director.claude_writer --check` (key found or not, model, month spend; it never prints the key), parsed
    for the System page. The key itself is saved from the System page's Claude API key panel (app/actions.py).
    -> {"ok", "key_found", "fields": {label: value}, "output", "rc"}"""
    now = time.time()
    if _writer_cache["v"] is not None and now - _writer_cache["t"] < max_age:
        return dict(_writer_cache["v"])
    try:
        r = subprocess.run([python_exe(), "-m", "director.claude_writer", "--check"], cwd=str(ENGINE), capture_output=True, text=True, timeout=60)
        out, rc = (r.stdout or "") + (("\n" + r.stderr) if r.returncode and r.stderr else ""), r.returncode
    except Exception as e:
        out, rc = f"could not run the check: {e}", -1
    out = KEY_LIKE_RE.sub("sk-ant-…", out).strip()[:4000]  # belt and braces: never show anything key-shaped
    fields, last = {}, None
    for ln in out.splitlines():
        m = re.match(r"^([a-z][a-z ]{1,20}):\s+(.*)$", ln)
        if m:
            last = m.group(1).strip()
            fields[last] = m.group(2).strip()
        elif last and ln.strip():
            fields[last] += " — " + ln.strip()
    key = fields.get("key", "")
    v = {"ok": rc == 0, "key_found": key.startswith("found"), "fields": fields, "output": out, "rc": rc}
    _writer_cache.update(t=now, v=v)
    return dict(v)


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
