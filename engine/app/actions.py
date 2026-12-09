"""In-app actions that used to be terminal commands: the Claude API key, local model runtime, the doctor checklist,
project trust (review + confirm), storage cleanup, the PS2 asset build, the AI-look install, voice-memo transcription.

Rules every action here follows:
  * state changes are POST-only (server.py), behind the per-launch token and the Host/Origin checks;
  * destructive or large actions take a two-step confirmation: a review call issues a single-use, short-lived token bound
    to exactly what was shown, and only the follow-up POST carrying that token acts (Confirms);
  * the API key is written only through director/claude_writer.save_key (mode 600), is never returned, logged or put
    in a URL or a job log; only "…last 4" is ever shown;
  * trusting a project is refused whenever STUDIO_AGENT is set in the server's environment (automation never trusts);
  * long work (builds, installs, model pulls) runs as a normal app job; model/Blender work goes through memguard.
"""
import ast, hmac, json, os, re, secrets, shutil, subprocess, sys, threading, time
from pathlib import Path

from . import core

MEMGUARD = core.HOME / "bin" / "memguard"
CONFIRM_TTL = 600            # seconds a review token stays valid
AUDIO_EXT = {".m4a", ".mp3", ".wav", ".aiff", ".aif", ".caf", ".flac", ".ogg", ".mp4", ".mov"}


class Refused(Exception):
    """A request the app refuses (shown to the user as is: plain words, what to click)."""

    def __init__(self, msg, code=409):
        super().__init__(msg)
        self.code, self.msg = code, msg


def agent_env():
    return bool(os.environ.get("STUDIO_AGENT"))


# ----------------------------------------------------------------------------- confirmation tokens
class Confirms:
    """Single-use confirmation tokens: issue(kind, data) after a review, take(kind, token) on the acting POST."""

    def __init__(self, ttl=CONFIRM_TTL):
        self.ttl = ttl
        self._t = {}
        self._lock = threading.Lock()

    def issue(self, kind, data=None):
        tok = secrets.token_urlsafe(24)
        with self._lock:
            now = time.time()
            self._t = {k: v for k, v in self._t.items() if v["exp"] > now}
            self._t[tok] = {"kind": kind, "data": data or {}, "exp": now + self.ttl}
        return tok

    def take(self, kind, tok):
        if not isinstance(tok, str) or not tok:
            raise Refused("this needs your confirmation first: open the review and click the confirm button", 403)
        with self._lock:
            ent = None
            for k in list(self._t):
                if hmac.compare_digest(k, tok):
                    ent = self._t.pop(k)
                    break
        if not ent or ent["kind"] != kind or ent["exp"] < time.time():
            raise Refused("that confirmation expired or doesn't match: open the review again and confirm", 403)
        return ent["data"]


# ----------------------------------------------------------------------------- Claude API key
KEY_RE = re.compile(r"^sk-ant-[A-Za-z0-9_\-]{6,300}$")


def key_status():
    """{present, source, last4, problem} — never the key."""
    cw = core._writer_module()
    try:
        key, src, prob = cw.find_key()
    except Exception as e:
        return {"present": False, "source": None, "last4": None, "problem": f"couldn't read the key ({type(e).__name__})"}
    last4 = key[-4:] if key and len(key) > 12 else None
    del key
    plain = None
    if prob and "readable by other users" in prob:
        plain = "The saved key file can be read by other users on this Mac, so it isn't used. Click Fix permissions."
    elif prob and not str(prob).lower().startswith("no api key"):
        plain = core.KEY_LIKE_RE.sub("sk-ant-…", str(prob))[:200]
    s = cw.settings()
    return {"present": bool(last4), "source": src, "last4": last4, "problem": plain,
            "perm_fixable": bool(prob and "readable by other users" in prob),
            "budget": float(s["monthly_budget_usd"]), "spent": round(cw.Ledger().spent(), 2)}


def save_key(key):
    if not isinstance(key, str):
        raise Refused("paste the key into the field", 400)
    key = key.strip()
    if not KEY_RE.match(key):
        raise Refused("that doesn't look like an Anthropic API key (it starts with sk-ant-)", 400)
    cw = core._writer_module()
    try:
        cw.save_key(key)
    except Exception as e:  # never echo anything that could hold the key
        raise Refused(f"couldn't save the key ({type(e).__name__})", 500)
    last4 = key[-4:]
    del key
    core._writer_cache.update(t=0.0, v=None)
    return {"saved": True, "last4": last4}


def remove_key():
    cw = core._writer_module()
    f = Path(cw.SECRET_FILE)
    existed = f.exists() or f.is_symlink()
    if existed:
        f.unlink()
    core._writer_cache.update(t=0.0, v=None)
    env = bool(os.environ.get("ANTHROPIC_API_KEY"))
    return {"removed": existed, "env_key": env}


def fix_key_permissions():
    cw = core._writer_module()
    f = Path(cw.SECRET_FILE)
    if not f.is_file() or f.is_symlink():
        raise Refused("there is no saved key file to fix", 404)
    os.chmod(f.parent, 0o700)
    os.chmod(f, 0o600)
    core._writer_cache.update(t=0.0, v=None)
    return {"fixed": True}


def test_key():
    """`claude_writer --check --ping` (asks the API whether the key and model work). Output is redacted."""
    try:
        r = subprocess.run([core.python_exe(), "-m", "director.claude_writer", "--check", "--ping"], cwd=str(core.ENGINE),
                           capture_output=True, text=True, timeout=60, env=core.child_env(), stdin=subprocess.DEVNULL)
        out, rc = (r.stdout or "") + ("\n" + r.stderr if r.returncode and r.stderr else ""), r.returncode
    except subprocess.TimeoutExpired:
        return {"ok": False, "message": "The test timed out — check the internet connection and try again."}
    out = core.KEY_LIKE_RE.sub("sk-ant-…", out)
    ping = [ln.split(":", 1)[1].strip() for ln in out.splitlines() if ln.startswith("ping:")]
    if rc == 0 and ping:
        msg = "The key works: " + "; ".join(ping)
    elif "NOT INSTALLED" in out:
        msg = "The Claude library isn't installed in the studio's Python, so the key can't be used yet."
    elif any("failed" in p for p in ping):
        msg = "The key didn't work: " + "; ".join(p.replace("failed: ", "") for p in ping)
    elif "not found" in out.split("\n", 1)[0]:
        msg = "No key is saved yet: paste one above and click Save."
    else:
        msg = "The test didn't finish (exit " + str(rc) + ")."
    return {"ok": rc == 0 and bool(ping), "message": msg[:400]}


def set_budget(v):
    try:
        x = float(v)
    except (TypeError, ValueError):
        raise Refused("the budget is a number of US dollars", 400)
    if not (0 <= x <= 10000):
        raise Refused("the budget must be between $0 and $10,000", 400)
    cur = core.read_json(core.PREFS, {}) or {}
    w = cur.get("writer") if isinstance(cur.get("writer"), dict) else {}
    w["monthly_budget_usd"] = round(x, 2)
    cur["writer"] = w
    core.write_json(core.PREFS, cur)
    core._writer_cache.update(t=0.0, v=None)
    return {"budget": round(x, 2)}


# ----------------------------------------------------------------------------- local models (Ollama)
def ollama_bin():
    for p in (shutil.which("ollama"), "/opt/homebrew/bin/ollama", "/usr/local/bin/ollama"):
        if p and Path(p).exists():
            return p
    return None


def ollama_app():
    for p in (Path("/Applications/Ollama.app"), Path.home() / "Applications" / "Ollama.app"):
        if p.exists():
            return p
    return None


def recommended_models():
    """director/llm.py RECOMMENDED, read with ast (nothing imported): [(name, gb, role, why)]."""
    try:
        tree = ast.parse((core.ENGINE / "director" / "llm.py").read_text())
        for n in tree.body:
            if isinstance(n, ast.Assign) and any(getattr(t, "id", None) == "RECOMMENDED" for t in n.targets):
                return [tuple(x) for x in ast.literal_eval(n.value)]
    except Exception:
        pass
    return []


def ollama_status():
    tags = core._http_json("http://127.0.0.1:11434/api/tags", timeout=1.0)
    installed = [m.get("name") for m in (tags or {}).get("models", []) if m.get("name")]
    rec = []
    for name, gb, role, why in recommended_models():
        have = any(m == name or m == name + ":latest" for m in installed)
        rec.append({"name": name, "gb": gb, "role": role, "why": why, "installed": have})
    return {"installed": bool(ollama_bin() or ollama_app()), "running": tags is not None, "models": installed,
            "recommended": rec, "can_pull": "models" in core.commands() and bool(ollama_bin())}


_ollama_proc = {"p": None}


def start_ollama():
    """Start the Ollama server (it loads no model until one is asked for). The app's Ollama.app if there is one,
    else `ollama serve` in its own session, output to the app folder."""
    if ollama_status()["running"]:
        return {"started": False, "running": True, "message": "Ollama is already running."}
    app = ollama_app()
    if app:
        subprocess.run(["open", "-a", str(app)], timeout=15, check=False)
    else:
        b = ollama_bin()
        if not b:
            raise Refused("Ollama isn't installed on this Mac, so the local model can't start. The Claude directors still work.", 409)
        logf = open(core.APPDATA / "ollama.log", "ab")
        _ollama_proc["p"] = subprocess.Popen([b, "serve"], stdout=logf, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                             start_new_session=True, close_fds=True)
    for _ in range(40):
        time.sleep(0.25)
        if core._http_json("http://127.0.0.1:11434/api/tags", timeout=0.5) is not None:
            return {"started": True, "running": True, "message": "Ollama is running."}
    return {"started": True, "running": False, "message": "Ollama was started but isn't answering yet — click Check status in a few seconds."}


def pull_review(name):
    rec = {r["name"]: r for r in ollama_status()["recommended"]}
    if name not in rec:
        raise Refused("only the recommended models can be installed from here", 400)
    if rec[name]["installed"]:
        raise Refused(f"{name} is already installed", 409)
    st = ollama_status()
    if not st["can_pull"]:
        raise Refused("Ollama isn't installed, so models can't be added from here", 409)
    if not st["running"]:
        raise Refused("start Ollama first (click Start Ollama), then install the model", 409)
    free = shutil.disk_usage(str(core.HOME)).free
    return {"name": name, "gb": rec[name]["gb"], "role": rec[name]["role"], "why": rec[name]["why"], "free_gb": round(free / 1e9, 1),
            "fits": free > rec[name]["gb"] * 1e9 * 1.2}


# ----------------------------------------------------------------------------- doctor checklist
PLAIN_FIX = {
    "ffmpeg": "The video tool (ffmpeg) is missing. It is installed by the Video Studio installer.",
    "browser renderer": "The built-in browser used to draw videos couldn't start. It is installed by the Video Studio installer.",
    "kokoro voice model": "The Kokoro voice model is missing. It is downloaded by the Video Studio installer (about 350 MB).",
    "voice-prompt transcription": "Voice memos can't be turned into text yet: the speech-to-text part isn't installed.",
}


def doctor_checks(output):
    """`studio doctor` output -> [{name, ok, info, plain}] (✓/✗ lines; · lines are info)."""
    items = []
    for ln in (output or "").splitlines():
        m = re.match(r"^\s*([✓✗])\s+(.*?)(?:\s{2,}→\s*(.*))?$", ln)
        if m:
            ok = m.group(1) == "✓"
            name = m.group(2).strip()
            key = re.sub(r"\s*\(.*$", "", name)
            plain = None if ok else PLAIN_FIX.get(key) or (f"The Python part “{key}” is missing. It is installed by the Video Studio installer.")
            items.append({"name": name, "ok": ok, "plain": plain})
            continue
        m = re.match(r"^\s*·\s*(.*?):\s*(.*)$", ln)
        if m:
            items.append({"name": m.group(1).strip(), "ok": None, "info": m.group(2).strip()})
    return items


# ----------------------------------------------------------------------------- project trust
MAX_CODE = 40_000


def _studio():
    from .samples import _studio_module
    return _studio_module()


def trust_review(slug):
    """What exactly would be allowed to run: each scene with HTML/JS or raw Manim code, with its code. Returns the data
    for the review view plus the spec digest the confirmation is bound to."""
    pd = core.project_path(slug)
    st = _studio()
    if not st._trust_store_ok(pd):
        raise Refused("this project can't be trusted from here (its trust store would sit inside the project)", 409)
    d0 = st.spec_digest(pd)
    spec = st.resolve_spec(pd)
    scenes, total = [], 0
    for i, sc in enumerate(spec.get("scenes") or []):
        v = sc.get("visual") or {}
        if not isinstance(v, dict):
            continue
        kinds = []
        if v.get("js"):
            kinds.append(("HTML/JavaScript", "js", v.get("js")))
        if v.get("code") and v.get("type") == "manim":
            kinds.append(("Manim (Python)", "python", v.get("code")))
        for label, lang, code in kinds:
            code = code if isinstance(code, str) else json.dumps(code, indent=1)
            cut = code[:MAX_CODE]
            total += len(cut)
            scenes.append({"scene": i + 1, "chapter": sc.get("chapter") or None, "type": v.get("type") or "", "kind": label,
                           "lang": lang, "code": cut, "truncated": len(code) > MAX_CODE, "html": (v.get("html") or "")[:MAX_CODE] if lang == "js" else None,
                           "say": str(sc.get("say") or "")[:200]})
    if st.spec_digest(pd) != d0:
        raise Refused("the project changed while it was being read: open the review again", 409)
    state = st.trust_state(pd)
    return {"project": slug, "digest": d0, "scenes": scenes, "trusted": state["trusted"], "stale": state["stale"],
            "sandbox": bool(st.sandbox_available()), "manim": sum(1 for s in scenes if s["lang"] == "python"),
            "js": sum(1 for s in scenes if s["lang"] == "js")}


def trust_grant(slug, digest):
    """Allow this project's scripts, bound to the digest the user reviewed. Refused under STUDIO_AGENT."""
    if agent_env():
        raise Refused("refused: scripts can only be allowed by you clicking in the app, not by an agent or automation", 403)
    pd = core.project_path(slug)
    st = _studio()
    if not st._trust_store_ok(pd):
        raise Refused("this project can't be trusted from here", 409)
    try:
        ok = st.grant_trust(pd, digest)
    except ValueError:
        raise Refused("the project changed after you reviewed it, so nothing was allowed: open the review again", 409)
    except PermissionError as e:
        raise Refused(str(e), 403)
    return {"trusted": bool(ok)}


def trust_revoke(slug):
    pd = core.project_path(slug)
    st = _studio()
    db = st._trust_db()
    if db.pop(str(Path(pd).resolve()), None) is not None:
        st._trust_db_write(db)
    return {"trusted": False}


# ----------------------------------------------------------------------------- optional add-ons: PS2 assets, AI look
PS2 = core.HOME / "assets" / "ps2"
PS2_MANIFEST = core.ENGINE / "runtime" / "ps2_assets.json"
BLENDER = [shutil.which("blender"), "/Applications/Blender.app/Contents/MacOS/Blender",
           str(Path.home() / "Applications" / "Blender.app" / "Contents" / "MacOS" / "Blender")]


def ps2_status():
    man = core.read_json(PS2_MANIFEST, {}) or {}
    assets = man.get("assets") or {}
    built = sum(int(v.get("bytes") or 0) for v in assets.values() if isinstance(v, dict))
    srcs = {p: core.dir_size(PS2 / p / "src") for p in ("rocketbox", "polyhaven") if (PS2 / p / "src").is_dir()}
    blender = next((b for b in BLENDER if b and Path(b).exists()), None)
    reason = None
    if not srcs:
        reason = "The raw asset packs (Microsoft Rocketbox, Poly Haven) aren't on this Mac, so there is nothing to build."
    elif not blender:
        reason = "Blender isn't installed, and the build needs it to convert the characters."
    elif not MEMGUARD.exists():
        reason = "The memory guard is missing, so the build won't start."
    return {"built": len(assets), "built_bytes": built, "sources": srcs, "source_bytes": sum(srcs.values()), "blender": bool(blender),
            "can_build": reason is None, "reason": reason}


def ps2_argv():
    return [str(MEMGUARD), "--", core.python_exe(), str(core.ENGINE / "ps2assets" / "build.py")]


def ailook_status():
    try:
        if str(core.ENGINE) not in sys.path:
            sys.path.insert(0, str(core.ENGINE))
        import importlib
        neural = importlib.import_module("neural")
        why = neural.status()
    except Exception as e:
        why = f"status unavailable ({type(e).__name__})"
    installed = why == ""
    plain = None
    if not installed:
        plain = "Not installed" + (": " + re.sub(r"\s*\(run [^)]*\)", "", why) if why else "") + "."
    have_uv = bool(shutil.which("uv") or Path("/opt/homebrew/bin/uv").exists() or (Path.home() / ".local" / "bin" / "uv").exists())
    return {"installed": installed, "reason": plain, "size_gb": 16, "can_install": not installed and have_uv,
            "install_blocked": None if have_uv or installed else "The installer needs the uv tool, which isn't on this Mac."}


def ailook_argv():
    return ["/bin/bash", str(core.ENGINE / "neural" / "install.sh"), "--yes"]


AILOOK_WHAT = [
    {"what": "mflux + MLX + OpenCV (image-model runtime, PyPI)", "size": "about 1.1 GB", "where": "~/VideoStudio/tools/mflux"},
    {"what": "FLUX.2 [klein] 4B image model (Apache-2.0, Hugging Face)", "size": "about 15 GB", "where": "~/VideoStudio/models/ai-look"},
    {"what": "YuNet face detector + SFace face embedder (OpenCV zoo)", "size": "about 37 MB", "where": "~/VideoStudio/models/ai-look"},
]


# ----------------------------------------------------------------------------- storage cleanup (studio clean)
def clean_args(d):
    """argv tail for `studio clean` from the Storage panel's choices (validated)."""
    args = ["clean"]
    older = d.get("older_than") or None
    if older is not None:
        if not re.match(r"^[0-9]{1,4}d$", str(older)):
            raise Refused("pick how old a project must be, e.g. 30 days", 400)
        args += ["--older-than", str(older)]
    proj = d.get("project") or None
    if proj:
        core.project_path(proj)
        args += [proj]
    return args


# ----------------------------------------------------------------------------- voice memo -> text
def audio_path(raw):
    """A voice memo the user added: an existing audio file under their home folder (uploads included)."""
    if not isinstance(raw, str) or not raw or "\x00" in raw or len(raw) > 2000:
        raise Refused("pick a voice memo first", 400)
    p = Path(raw).expanduser()
    if not p.is_absolute():
        raise Refused("pick a voice memo first", 400)
    p = p.resolve()
    home = Path.home().resolve()
    if home not in p.parents or not p.is_file():
        raise Refused("that voice memo can't be found", 404)
    if p.suffix.lower() not in AUDIO_EXT:
        raise Refused("that isn't an audio file the studio can read", 415)
    return p


class Tasks:
    """Small in-app background tasks whose result is text the page needs back (transcripts)."""

    def __init__(self):
        self.t = {}
        self.lock = threading.Lock()

    def start(self, fn):
        tid = secrets.token_hex(6)
        with self.lock:
            if any(v["status"] == "running" for v in self.t.values()):
                raise Refused("a transcription is already running — wait for it to finish", 409)
            self.t[tid] = {"id": tid, "status": "running", "text": "", "error": None, "t": time.time()}

        def go():
            try:
                self.t[tid].update(fn(), status="done")
            except Exception as e:
                self.t[tid].update(status="error", error=str(e)[:300])
        threading.Thread(target=go, daemon=True).start()
        return dict(self.t[tid])

    def view(self, tid):
        v = self.t.get(tid)
        return dict(v) if v else None


def transcribe(path):
    """`studio transcribe <audio>` through memguard (it loads a speech-to-text model)."""
    if not MEMGUARD.exists():
        raise Refused("the memory guard is missing, so transcription won't start")
    argv = [str(MEMGUARD), "--", *core.studio_argv("transcribe", str(path))]
    try:
        r = subprocess.run(argv, capture_output=True, text=True, timeout=900, env=core.child_env(), cwd=str(core.HOME),
                           stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        raise RuntimeError("transcription took too long and was stopped")
    if r.returncode != 0:
        tail = (r.stderr or r.stdout or "").strip().splitlines()
        last = tail[-1] if tail else ""
        if "memguard" in last:
            raise RuntimeError("the Mac is short on memory right now, so transcription didn't start — close some apps and try again")
        if "no transcription backend" in last:
            raise RuntimeError("speech-to-text isn't installed on this Mac, so voice memos can't be turned into text yet")
        raise RuntimeError("transcription failed")
    lines = [ln for ln in (r.stdout or "").splitlines() if ln.strip() and not ln.startswith("[studio]")]
    return {"text": "\n".join(lines).strip()[:20000]}
