"""Studio app HTTP server (Python standard library only).

Why the standard library: the app is a single-user tool on loopback with a handful of JSON routes, file
streaming and polling. `http.server.ThreadingHTTPServer` covers that with zero installs, nothing to pin and no
framework surface to audit; the few things it lacks (routing, range requests, guards) are ~100 lines here.

Security model (this server can start engine commands):
  * binds 127.0.0.1 only; refuses any Host header other than 127.0.0.1:<port> / localhost:<port>
    (blocks DNS rebinding) and any cross-site Origin / Sec-Fetch-Site;
  * every state-changing request needs the per-launch token in the X-Studio-Token header (the token is only
    readable by same-origin pages; it is embedded in index.html as a <meta>, never in a URL);
  * GET routes have no side effects beyond filling caches;
  * file routes are confined to ~/VideoStudio/projects/<slug>/ and the app cache via resolve()+containment checks,
    and served with a sandboxing CSP; active content (html/svg/pdf…) is only ever served as a download;
  * uploads: size-limited, extension-allowlisted, names sanitized, written under ~/VideoStudio/app/uploads/<draft>/;
  * engine commands are argv lists (no shell); user text is passed as single arguments, never interpolated.
"""
import hmac, http.server, json, mimetypes, os, re, secrets, shutil, socket, subprocess, sys, threading, time
import urllib.parse
from pathlib import Path

from . import actions, content, core, library, longform, music, shorts
from .jobs import Jobs
from .samples import StyleFrames, ThemeFrames, Voices, style_spec

STATIC = Path(__file__).resolve().parent / "static"
MAX_JSON = 2 * 1024 * 1024
MAX_UPLOAD = 2 * 1024 ** 3          # per file
MAX_DRAFT = 12 * 1024 ** 3          # per draft (all files)
UPLOAD_EXT = {".pdf", ".pptx", ".ppt", ".key", ".docx", ".doc", ".odt", ".odp", ".md", ".markdown", ".txt", ".rst",
              ".tex", ".bib", ".html", ".htm", ".ipynb", ".py", ".java", ".ml", ".mli", ".c", ".h", ".cpp", ".hpp",
              ".js", ".ts", ".go", ".rs", ".scala", ".kt", ".swift", ".sql", ".csv", ".tsv", ".json", ".yaml", ".yml",
              ".png", ".jpg", ".jpeg", ".gif", ".webp", ".heic", ".svg", ".epub", ".rtf", ".m4a", ".mp3", ".wav",
              ".mp4", ".mov", ".srt", ".vtt", ".zip"}
INLINE_OK = {".mp4", ".m4v", ".webm", ".mov", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".wav", ".mp3", ".m4a",
             ".srt", ".vtt", ".txt", ".md", ".json"}
MIME = {".mp4": "video/mp4", ".m4v": "video/mp4", ".mov": "video/quicktime", ".webm": "video/webm", ".srt": "text/plain; charset=utf-8",
        ".vtt": "text/vtt", ".md": "text/plain; charset=utf-8", ".txt": "text/plain; charset=utf-8",
        ".json": "application/json", ".wav": "audio/wav", ".mp3": "audio/mpeg", ".m4a": "audio/mp4",
        ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8", ".html": "text/html; charset=utf-8",
        ".svg": "image/svg+xml", ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".zip": "application/zip"}
CSP_APP = ("default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data: blob:; media-src 'self' blob:; "
           "connect-src 'self'; font-src 'self'; object-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
CSP_FILES = "sandbox; default-src 'none'; img-src 'self'; media-src 'self'; style-src 'unsafe-inline'; frame-ancestors 'self'"
DRAFT_RE = re.compile(r"^[a-z0-9][a-z0-9\-]{5,40}$")
ARXIV_RE = re.compile(r"^(?:arxiv:)?(\d{4}\.\d{4,5}(?:v\d+)?|[a-z\-]+(?:\.[A-Z]{2})?/\d{7}(?:v\d+)?)$", re.I)


class HTTPError(Exception):
    def __init__(self, code, msg):
        super().__init__(msg)
        self.code, self.msg = code, msg


class App:
    def __init__(self, port):
        self.port = port
        self.token = secrets.token_urlsafe(32)
        self.hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
        self.origins = {f"http://{h}" for h in self.hosts}
        self.jobs = Jobs(on_project=lambda j: library.set_meta(j["project"], mode=j.get("mode"), created_by_app=True))
        self.frames = ThemeFrames()
        self.voices = Voices()
        self.styleframes = StyleFrames(busy=lambda: any(j["status"] == "running" for j in self.jobs.jobs.values()))
        self.ops = content.Ops()  # Content Studio operations (release prepare/check, publish queue add)
        self.drafts = {}         # draft id -> ingest state
        self.doctor = {"status": "idle", "output": "", "t": 0}
        self.confirms = actions.Confirms()   # single-use review -> confirm tokens (trust, clean, installs, model pulls)
        self.tasks = actions.Tasks()         # voice-memo transcriptions
        self.lock = threading.Lock()

    # ------------------------------------------------------------------ helpers
    def running_projects(self):
        out = set()
        for j in self.jobs.list():
            if j["status"] in ("running", "queued"):
                if j.get("project"):
                    out.add(j["project"])
                out |= {it["project"] for it in j.get("items") or [] if it.get("project") and it["status"] in ("running", "queued")}
        return out

    def state(self):
        cmds = core.commands()
        return {"token_ok": True, "home": str(core.HOME), "modes": [{"id": m, "label": core.MODE_LABEL[m]} for m in core.MODES],
                "commands": sorted(cmds), "directors": core.directors(), "premium": core.premium_voices(),
                "catalog_source": core.catalog()["source"], "platform": sys.platform}


# ====================================================================== request handler
class Handler(http.server.BaseHTTPRequestHandler):
    server_version = "VideoStudio"
    sys_version = ""
    protocol_version = "HTTP/1.1"
    app: App = None

    def log_message(self, fmt, *args):
        if os.environ.get("STUDIO_APP_DEBUG"):
            sys.stderr.write("[app] " + (fmt % args) + "\n")

    # ------------------------------------------------------------------ guards
    def _guard(self, mutating):
        a = self.app
        host = self.headers.get("Host", "")
        if host not in a.hosts:
            raise HTTPError(403, "bad host")
        origin = self.headers.get("Origin")
        if origin is not None and origin not in a.origins:
            raise HTTPError(403, "cross-origin request refused")
        sfs = self.headers.get("Sec-Fetch-Site")
        path = urllib.parse.urlsplit(self.path).path
        nav_ok = path in ("/", "/index.html") and self.headers.get("Sec-Fetch-Mode") == "navigate"
        if sfs and sfs not in ("same-origin", "none") and not nav_ok:
            raise HTTPError(403, "cross-site request refused")
        if mutating:
            tok = self.headers.get("X-Studio-Token", "")
            if not tok or not hmac.compare_digest(tok, a.token):
                raise HTTPError(403, "missing or bad token")

    def _headers_common(self, csp=CSP_APP):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Cross-Origin-Opener-Policy", "same-origin")
        self.send_header("X-Frame-Options", "DENY" if csp == CSP_APP else "SAMEORIGIN")
        self.send_header("Content-Security-Policy", csp)

    def _send(self, code, body=b"", ctype="application/json", extra=None, csp=CSP_APP):
        if isinstance(body, (dict, list)):
            body = json.dumps(body, default=str).encode()
        elif isinstance(body, str):
            body = body.encode()
        self.send_response(code)
        if code >= 400:  # the request body may be unread: never reuse this connection
            self.close_connection = True
            self.send_header("Connection", "close")
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self._headers_common(csp)
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _read_body(self):
        """Read the whole (small) request body up front so keep-alive connections never desync."""
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            raise HTTPError(400, "bad length")
        if n > MAX_JSON or n < 0:
            raise HTTPError(413, "request too large")
        self._raw = self.rfile.read(n) if n else b""

    def _json_body(self):
        raw = getattr(self, "_raw", b"")
        ct = self.headers.get("Content-Type", "")
        if raw and "application/json" not in ct:
            raise HTTPError(415, "expected application/json")
        try:
            d = json.loads(raw or b"{}")
        except Exception:
            raise HTTPError(400, "bad json")
        if not isinstance(d, dict):
            raise HTTPError(400, "expected an object")
        return d

    # ------------------------------------------------------------------ verbs
    def do_GET(self):
        self._dispatch(False)

    def do_HEAD(self):
        self._dispatch(False)

    def do_POST(self):
        self._dispatch(True)

    def do_PUT(self):
        self._dispatch(True)

    def do_DELETE(self):
        self._dispatch(True)

    def do_OPTIONS(self):  # no CORS, ever
        self._send(403, {"error": "no cross-origin access"})

    def _dispatch(self, mutating):
        try:
            self._guard(mutating)
            u = urllib.parse.urlsplit(self.path)
            q = {k: v[-1] for k, v in urllib.parse.parse_qs(u.query).items()}
            path = urllib.parse.unquote(u.path)
            if "\x00" in path:
                raise HTTPError(400, "bad path")
            self._raw = b""
            if mutating and path != "/api/uploads":
                self._read_body()
            routes = POST_ROUTES if mutating else GET_ROUTES
            for rx, fn in routes:
                m = rx.match(path)
                if m:
                    res = fn(self, q, *m.groups())
                    if res is not None:
                        self._send(200, res)
                    return
            raise HTTPError(404, "not found")
        except HTTPError as e:
            try:
                self._send(e.code, {"error": e.msg})
            except Exception:
                pass
        except core.PathError as e:
            self._send(400 if "bad" in str(e) else 404, {"error": str(e)})
        except content.Bad as e:
            self._send(e.code, {"error": e.msg})
        except core.Refused as e:
            self._send(403, {"error": str(e)})
        except actions.Refused as e:
            self._send(e.code, {"error": e.msg})
        except (BrokenPipeError, ConnectionResetError):
            pass
        except BaseException as e:  # includes SystemExit from studio.die()
            import traceback
            traceback.print_exc()
            try:
                self._send(500, {"error": f"{type(e).__name__}: {str(e)[:300]}"})
            except Exception:
                pass

    # ------------------------------------------------------------------ file streaming with ranges
    def send_file(self, f, download=False, name=None, cache=False, app_asset=False):
        f = Path(f)
        if not f.is_file():
            raise HTTPError(404, "not found")
        ext = f.suffix.lower()
        inline = (ext in INLINE_OK or app_asset) and not download
        ctype = MIME.get(ext) or mimetypes.guess_type(f.name)[0] or "application/octet-stream"
        if ext not in INLINE_OK and not app_asset:
            ctype = "application/octet-stream"  # user/project content: never active, never sniffed
        size = f.stat().st_size
        start, end = 0, size - 1
        rng = self.headers.get("Range")
        status = 200
        if rng:
            m = re.match(r"bytes=(\d*)-(\d*)$", rng.strip())
            if not m or (not m.group(1) and not m.group(2)):
                return self._send(416, b"", "text/plain", {"Content-Range": f"bytes */{size}"})
            if m.group(1):
                start = int(m.group(1)); end = int(m.group(2)) if m.group(2) else size - 1
            else:
                start = max(0, size - int(m.group(2)))
            end = min(end, size - 1)
            if start > end or start >= size:
                return self._send(416, b"", "text/plain", {"Content-Range": f"bytes */{size}"})
            status = 206
        length = end - start + 1
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(length))
        self.send_header("Accept-Ranges", "bytes")
        if status == 206:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Cache-Control", "private, max-age=3600" if cache else "no-cache")
        self.send_header("Last-Modified", self.date_time_string(int(f.stat().st_mtime)))
        safe_name = re.sub(r'[^A-Za-z0-9._\- ]+', "_", name or f.name)[:150]
        disp = "inline" if inline else "attachment"
        self.send_header("Content-Disposition", f'{disp}; filename="{safe_name}"')
        self._headers_common(CSP_APP if app_asset else CSP_FILES)
        self.end_headers()
        if self.command == "HEAD":
            return
        with open(f, "rb") as fh:
            fh.seek(start)
            left = length
            while left > 0:
                chunk = fh.read(min(1 << 20, left))
                if not chunk:
                    break
                self.wfile.write(chunk)
                left -= len(chunk)


# ====================================================================== GET routes
def r_index(h, q):
    html = (STATIC / "index.html").read_text().replace("{{TOKEN}}", h.app.token)
    h._send(200, html, "text/html; charset=utf-8")


def r_static(h, q, rel):
    f = core.inside(STATIC, rel)
    if f.suffix not in (".js", ".css", ".svg", ".png", ".woff2", ".ico"):
        raise HTTPError(404, "not found")
    h.send_file(f, app_asset=True)


def r_project_file(h, q, slug, rel):
    pd = core.project_path(slug)
    f = core.inside(pd, rel)
    h.send_file(f, download=q.get("dl") == "1")


def r_cache_theme(h, q, key, name):
    if not re.match(r"^[0-9a-f]{10}$", key) or not re.match(r"^frame\d{2}\.jpg$", name):
        raise HTTPError(404, "not found")
    h.send_file(core.inside(core.CACHE / "themes", f"{key}/{name}"), cache=True)


def r_state(h, q):
    return h.app.state()


def r_catalog(h, q):
    return core.catalog()


def r_prefs(h, q):
    return core.load_prefs()


def r_directors(h, q):
    return core.directors()


def r_jobs(h, q):
    return {"jobs": h.app.jobs.list()}


def r_job(h, q, jid):
    v = h.app.jobs.view(jid, since=int(q.get("since") or 0))
    if not v:
        raise HTTPError(404, "no such job")
    return v


def r_projects(h, q):
    ps = library.list_projects(h.app.running_projects())
    for p in ps:  # rating / series / style for the unified Library filters
        pd = core.PROJECTS / p["slug"]
        if pd.is_symlink():
            continue
        spec = core.read_json(pd / "video.json", {}) or {}
        d = spec.get("director") if isinstance(spec.get("director"), dict) else {}
        p["rating"] = shorts._rating(pd)
        p["series"] = shorts._project_series(pd, spec)
        st = d.get("short_preset") or library.get_meta(p["slug"]).get("style")
        p["style"] = st if isinstance(st, str) else None
    return {"projects": ps}


def r_project(h, q, slug):
    d = library.detail(slug, h.app.running_projects())
    fin = library._final(core.project_path(slug))
    d["final_path"] = str(fin) if fin else None   # for "Copy path" (the page never builds paths itself)
    d["jobs"] = [j for j in h.app.jobs.list() if j.get("project") == slug][:8]
    pd = core.project_path(slug)
    spec = core.read_json(pd / "video.json", {}) or {}
    d.update(longform.extras(pd, spec))
    try:
        d["music"] = music.project_info(pd, spec)
    except Exception:  # the music panel is optional
        d["music"] = None
    return d


def r_project_status(h, q, slug):
    """`studio status --json`: per-chapter cached/stale render state and script trust (read-only)."""
    core.project_path(slug)
    if "status" not in core.commands():
        return {"available": False}
    code, out, err = core.run_studio("status", slug, "--json", timeout=60)
    i = out.find("{") if out.lstrip().startswith("{") else out.find("\n{") + 1  # engine warnings may come first
    try:
        st = json.loads(out[i:])
    except Exception:
        return {"available": True, "error": (err or out).strip()[-300:]}
    sc = st.get("scripts") or {}
    st["available"] = True
    # scripts that won't run until the user reviews and allows them (Review and allow scripts on the project page)
    st["needs_trust"] = bool(sc.get("state") not in (None, "trusted", "none") and (sc.get("html_js") or sc.get("manim_code")))
    for c in st.get("chapters") or []:
        if isinstance(c.get("render"), str) and "studio tts" in c["render"]:
            c["render"] = "not voiced yet"
    if isinstance(st.get("timeline"), str):
        st["timeline"] = re.sub(r"`[^`]*`", "", st["timeline"]).strip()
    st.pop("project", None)
    if st.get("final"):
        st["final"] = Path(st["final"]).name
    return st


def p_clean_preview(h, q):
    """Storage: what `studio clean` would remove (dry run) + a confirmation token bound to exactly these choices."""
    d = h._json_body()
    args = actions.clean_args(d)
    code, out, err = core.run_studio(*args, "--dry-run", timeout=300)
    if code != 0:
        raise HTTPError(500, "the preview couldn't be made: " + ((err or out).strip().splitlines() or ["unknown error"])[-1][:200])
    lines = [ln for ln in out.strip().splitlines() if not ln.startswith("[studio]")]
    total = lines[-1] if lines else ""
    m = re.search(r"total:\s*([0-9.]+\s*[KMGT]?B)", total)
    return {"report": "\n".join(lines[-400:]), "total": total, "would_free": m.group(1) if m else None,
            "token": h.app.confirms.issue("clean", {"args": args})}


def r_styles(h, q):
    return core.styles()


def r_sources_zip(h, q, slug):
    z = library.sources_zip(slug)
    h.send_file(z, download=True, name=f"{slug}-sources.zip")


def r_theme_frames(h, q):
    opts = {k: q.get(k) for k in ("theme", "accent", "bg", "font", "captionStyle", "format")}
    names = {t["name"] for t in core.catalog()["themes"]}
    if opts["theme"] not in names:
        raise HTTPError(400, "unknown theme")
    if opts.get("accent") and not re.match(r"^#[0-9a-fA-F]{6}$", opts["accent"]):
        raise HTTPError(400, "accent must be #rrggbb")
    if opts.get("format") not in (None, "", "landscape", "vertical"):
        raise HTTPError(400, "bad format")
    if opts.get("font") and len(opts["font"]) > 120:
        raise HTTPError(400, "font too long")
    cat = core.catalog()
    if opts.get("bg") and opts["bg"] not in cat["backgrounds"]:
        raise HTTPError(400, "bad background")
    if opts.get("captionStyle") and opts["captionStyle"] not in cat["caption_styles"]:
        raise HTTPError(400, "bad caption style")
    return h.app.frames.get(opts, enqueue=q.get("render") != "0")


def r_voices(h, q):
    cat = {v["id"]: v for v in core.catalog()["voices"]}
    kv = h.app.voices.kokoro_voices()
    for v in kv:
        c = cat.get(v["id"])
        if c:
            v["character"] = c.get("character") or c.get("desc") or c.get("look") or ""
            v["good_for"] = c.get("good_for", "")
            v["featured"] = True
    if not kv:  # Kokoro voice file missing: at least list the catalog voices
        kv = [{"id": k, "lang": "American English" if k[0] == "a" else "British English", "english": True,
               "featured": True, **v} for k, v in cat.items()]
    return {"kokoro": kv, "presets": core.voice_presets(), "premium": core.premium_voices(),
            "natural": core.natural_voice_status(), "kokoro_installed": (core.MODELS / "kokoro-v1.0.onnx").exists()}


VOICE_RE = re.compile(r"^[a-z]{2}_[a-z]+(\+[a-z]{2}_[a-z]+)?$")


def r_voice_sample(h, q):
    v = q.get("voice", "")
    text = (q.get("text") or "").strip()
    if len(text) > 400:
        raise HTTPError(400, "sample text is limited to 400 characters")
    if core.PRESET_NAME_RE.match(v) and not VOICE_RE.match(v):  # a named preset: rendered as a video would render it
        pr = next((x for x in core.voice_presets() if x["id"] == v), None)
        if not pr:
            raise HTTPError(400, "unknown voice")
        if pr.get("engine") not in ("kokoro", "qwen"):
            raise HTTPError(400, f"the {v} preset uses the {pr.get('engine') or 'other'} engine: no sample here")
        try:
            f = h.app.voices.preset_sample(v, text or None)
        except Exception:
            raise HTTPError(500, "voice synthesis failed")
        return h.send_file(f, cache=True)
    if not VOICE_RE.match(v):
        raise HTTPError(400, "bad voice")
    names = {x["id"] for x in h.app.voices.kokoro_voices()}
    if names and any(p not in names for p in v.split("+")):
        raise HTTPError(400, "unknown voice")
    try:
        speed = float(q.get("speed") or 1.0)
    except ValueError:
        raise HTTPError(400, "bad speed")
    f = h.app.voices.sample(v, speed, text or None)
    h.send_file(f, cache=True)


def r_lessons(h, q):
    return core.lessons()


# ---------------------------------------------------------------------- music library (GET)
def r_music(h, q):
    return music.state()


def r_music_preview(h, q, tid):
    """A track preview (m4a). Only files inside the music library folder are ever served (music.preview_file)."""
    h.send_file(music.preview_file(tid), cache=True)


def r_system(h, q):
    a = h.app
    doc = dict(a.doctor)
    doc["checks"] = actions.doctor_checks(doc.get("output"))
    return {"doctor": doc, "models": core.local_models(), "ollama": actions.ollama_status(), "disk": library.disk(),
            "commands": sorted(core.commands()), "directors": core.directors(), "home": str(core.HOME),
            "writer": core.writer_check(), "key": actions.key_status(), "agent": actions.agent_env()}


def r_draft(h, q, did):
    d = h.app.drafts.get(did)
    if not d:
        raise HTTPError(404, "no such draft")
    return _draft_view(d)


def r_command_help(h, q, cmd):
    if cmd not in core.commands():
        return {"installed": False}
    f = core.flags(cmd)
    return {"installed": True, "flags": f["flags"]}


# ---------------------------------------------------------------------- Shorts Factory (GET)
def r_shorts_state(h, q):
    d = core.directors()
    p = core.load_prefs()
    return {"caps": shorts.caps(), "styles": shorts.styles(), "looks": shorts.looks(), "series": [
        {k: x[k] for k in ("name", "title", "style", "look")} | {"episodes": len(x["episodes"])} for x in shorts.list_series()],
        "directors": {"local": d["local"], "claude": d["claude"], "api": d["api"]}, "fast": bool((p.get("defaults") or {}).get("shorts_fast")),
        "fb_tags": shorts.FB_TAGS, "max_count": shorts.MAX_COUNT, "max_premise": shorts.MAX_PREMISE,
        "ai_look": {"styles": list(shorts.AI_LOOK_STYLES), "reason": shorts.ai_look_reason()}}


def _batch_projects(h, jid):
    j = h.app.jobs.view(jid, log=False)
    if not j:
        raise HTTPError(404, "no such job")
    return [it["project"] for it in (j.get("items") or []) if it.get("project")] or ([j["project"]] if j.get("project") else [])


def r_shorts_results(h, q):
    running = h.app.running_projects()
    try:
        limit = max(1, min(60, int(q.get("limit") or 24)))
    except ValueError:
        raise HTTPError(400, "bad limit")
    if q.get("batch"):
        if not re.match(r"^[A-Za-z0-9\-]{1,40}$", q["batch"]):
            raise HTTPError(400, "bad job id")
        out = []
        for slug in _batch_projects(h, q["batch"]):
            try:
                pd = core.project_path(slug)
            except core.PathError:
                continue
            if (pd / "video.json").exists():
                out.append(shorts.project_card(pd, running))
        return {"results": out}
    return {"results": [p for p in shorts.short_projects(limit=limit, running=running)]}


def r_shorts_preview(h, q):
    sid = q.get("style", "")
    st = shorts.style_by_id(sid) if shorts.STYLE_RE.match(sid) else None
    if not st:
        raise HTTPError(400, "unknown style")
    look = q.get("look") or st.get("look_id") or None
    if look and look not in shorts.looks():
        raise HTTPError(400, "unknown look")
    ex = next((p for p in shorts.short_projects(limit=80) if p.get("style") == sid and p.get("video")), None)
    res = {"style": sid, "example": {k: ex.get(k) for k in ("slug", "title", "video", "thumb")} if ex else None}
    render = q.get("render") != "0"
    if st["scene3d"] or st.get("sample"):
        res.update(h.app.styleframes.get(style_spec(st, look), enqueue=render, style_id=sid))
    else:
        theme = st.get("theme") if st.get("theme") in core.theme_names() else "poster"
        f = h.app.frames.get({"theme": theme, "format": "vertical"}, enqueue=render)
        res.update({k: f[k] for k in ("key", "frames", "status", "stale", "error")})
        res["frames"] = res["frames"][:1]
    return res


def _prewarm_styles(app):
    """Queue a preview still for every short style that has none yet, so every card gets a real still."""
    try:
        specs = []
        for st in shorts.styles():
            if st.get("accepted") and (st["scene3d"] or st.get("sample")):
                look = st.get("look_id") if st.get("look_id") in shorts.looks() else None
                specs.append((st["id"], style_spec(st, look)))
        app.styleframes.prewarm(specs)
    except Exception as e:  # previews are optional
        sys.stderr.write(f"[studio] style previews: {e}\n")


def r_shorts_topics(h, q):
    """The mathshort catalogue for the topic picker (read-only): used flags from history or the given series."""
    if q.get("style", "mathshort") != "mathshort":
        raise HTTPError(400, "topics are listed for mathshort only")
    series = q.get("series") or None
    if series is not None and not shorts.SERIES_RE.match(series):
        raise HTTPError(400, "bad series name")
    return shorts.math_topics(series)


def r_cache_style(h, q, key, name):
    if not re.match(r"^[0-9a-f]{10}$", key) or not re.match(r"^frame\d{2}\.jpg$", name):
        raise HTTPError(404, "not found")
    h.send_file(core.inside(core.CACHE / "styles", f"{key}/{name}"), cache=True)


def r_series_list(h, q):
    return {"series": shorts.list_series(), "supported": shorts.caps()["series"], "dir": str(shorts.SERIES)}


def r_series(h, q, name):
    return shorts.series_summary(shorts._series_file(name))


def r_shorts_speed(h, q):
    sp = shorts.speed()
    c = shorts.caps()
    sp["fast_flag"] = c["fast"]
    sp["fast"] = bool((core.load_prefs().get("defaults") or {}).get("shorts_fast"))
    return sp


# ---------------------------------------------------------------------- Content Studio (GET)
def r_release_state(h, q):
    st = content.status(refresh=q.get("refresh") == "1")
    pp = content._prefs_publish()
    return {"release": content.release_info(refresh=q.get("refresh") == "1"), "publish": content.publish_installed(),
            "platforms": content.PLATFORMS, "status": st, "steps": content.CONNECT_STEPS,
            "slots": content.slots(), "caps": content.caps(),
            "prefs": {"default_privacy": pp.get("default_privacy") if pp.get("default_privacy") in ("private", "unlisted", "public") else None,
                      "unattended_pref": pp.get("unattended") is True}}


def r_release_board(h, q):
    return content.board(h.app.running_projects())


def r_release_detail(h, q, slug):
    return content.detail(slug, h.app.running_projects())


def r_release_week(h, q):
    return content.week(q.get("start"))


def r_release_op(h, q, oid):
    v = h.app.ops.view(oid)
    if not v:
        raise HTTPError(404, "no such operation")
    return v


def r_release_stats(h, q):
    return content.stats_report()




# ====================================================================== POST routes
def p_prefs(h, q):
    d = h._json_body()
    d.pop("music", None)  # music defaults are validated by their own route (/api/music/default)
    if isinstance(d.get("defaults"), dict) and "director" in d["defaults"] and d["defaults"]["director"] not in ("local", "claude", "api"):
        raise HTTPError(400, "bad director")
    return core.save_prefs(d)


def _clean_text(s, n=8000):
    s = str(s or "").replace("\x00", "")
    return s[:n]


def _sources(raw):
    """Validate sources: existing local paths, http(s) URLs or arXiv IDs. Returns argv-safe strings."""
    out = []
    for s in raw or []:
        s = str(s).strip()
        if not s:
            continue
        if len(s) > 2000 or "\n" in s or "\x00" in s:
            raise HTTPError(400, "source too long or malformed")
        if re.match(r"^https?://[^\s]+$", s):
            out.append(s); continue
        if ARXIV_RE.match(s):
            out.append(s if s.lower().startswith("arxiv:") else "arxiv:" + s); continue
        p = Path(s).expanduser()
        if not p.is_absolute():
            raise HTTPError(400, f"not a full path, URL or arXiv ID: {s[:80]}")
        p = p.resolve()
        if not p.exists():
            raise HTTPError(400, f"file or folder not found: {s[:120]}")
        out.append(str(p))
    for s in out:
        if s.startswith("-"):
            raise HTTPError(400, "bad source")
    return out


def _num(v, lo, hi, default=None):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return default
    return max(lo, min(hi, x))


ENUMS = {"depth": {"overview", "standard", "deep"}, "pacing": {"calm", "steady", "lively", "fast"},
         "density": {"low", "medium", "high"}, "music": {"calm", "focus", "upbeat", "tense", "epic", "wonder", "none"}}
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9_\-]{0,30}$")


def new_project_name(title, taken=None):
    """`studio auto --project` takes the name verbatim: date + slug, made unique here (and among `taken`)."""
    base = f"{time.strftime('%Y-%m-%d')}-{core.slugify(title, 48)}"
    name, k = base, 2
    while (core.PROJECTS / name).exists() or (taken is not None and name in taken):
        name, k = f"{base}-{k}", k + 1
    if taken is not None:
        taken.add(name)
    return name


def build_auto(d):
    """Map the New Video form onto `studio auto` flags (contract 9). Every value is checked before it reaches argv."""
    mode = d.get("mode")
    if mode not in core.MODES:
        raise HTTPError(400, "pick a video type")
    fl = set(core.flags("auto")["flags"])
    prompt = _clean_text(d.get("prompt"), 6000).strip()
    srcs = _sources(d.get("sources"))
    argv = ["auto", None, "--mode", mode]
    style = None
    if mode == "short" and d.get("style"):
        st = {x["id"]: x for x in core.styles()["short"]}
        style = st.get(str(d["style"]))
        if not style:
            raise HTTPError(400, core.retired_style_message(str(d["style"])) or "unknown short style")
        if style["premise_required"] and len(prompt) < 8:
            raise HTTPError(400, "this style starts from your premise: write one line describing the joke or situation")
        argv += ["--style", style["id"]]
    if not prompt and not srcs:
        raise HTTPError(400, "add a prompt or at least one source")
    if not prompt:
        prompt = f"Make a {core.MODE_LABEL[mode].lower()} video from the attached sources."

    def put(flag, val):
        if val not in (None, "", []) and flag in fl:
            argv.extend([flag, str(val)])
    if mode == "short":
        put("--seconds", int(_num(d.get("seconds"), 10, 180, 45)))
    elif str(d.get("minutes", "auto")) != "auto":
        argv += ["--minutes", f"{_num(d.get('minutes'), 1, 180, 10):g}"]
    theme = d.get("theme") or None
    if theme and theme not in core.theme_names():
        raise HTTPError(400, "unknown theme")
    put("--theme", theme)
    voice = d.get("voice") or None
    if voice and not VOICE_RE.match(str(voice)) and str(voice) not in {x["id"] for x in core.voice_presets()}:
        raise HTTPError(400, "bad voice")
    put("--voice", voice)
    llm = d.get("director", "local")
    if llm not in ("local", "claude", "api"):
        raise HTTPError(400, "bad director")
    put("--llm", llm)
    for key, flag in (("depth", "--depth"), ("pacing", "--pace"), ("density", "--density"), ("music", "--music")):
        v = d.get(key) or None
        if v and v not in ENUMS[key]:
            raise HTTPError(400, f"bad {key}")
        put(flag, v)
    if d.get("speed") not in (None, ""):
        put("--speed", f"{_num(d.get('speed'), 0.5, 2.0, 1.0):.2f}")
    acc = d.get("accent") or None
    if acc and not re.match(r"^#[0-9a-fA-F]{6}$", str(acc)):
        raise HTTPError(400, "accent must be #rrggbb")
    put("--accent", acc)
    put("--captions", "off" if d.get("captions") is False else "on")
    cat = core.catalog()
    cs = d.get("caption_style") or None
    if cs and cs not in cat["caption_styles"]:
        raise HTTPError(400, "unknown caption style")
    put("--caption-style", cs)
    bg = d.get("bg") or None
    if bg and bg not in cat["backgrounds"]:
        raise HTTPError(400, "unknown background")
    put("--bg", bg)
    font = _clean_text(d.get("font"), 120).strip() or None
    if font and (font.startswith("-") or not re.match(r"^[A-Za-z0-9 ,'\-]+$", font)):
        raise HTTPError(400, "bad font")
    put("--font", font)
    types = {t["type"] for t in cat["visual_types"]}
    # retired types (rig2d: 2D stick-figure skits) may linger in a saved draft: drop them instead of failing the job
    vb = [str(x) for x in (d.get("visual_bias") or []) if str(x) not in core.RETIRED_TYPES][:8]
    if any(not NAME_RE.match(x) or (types and x not in types) for x in vb):
        raise HTTPError(400, "unknown visual type")
    put("--visual-bias", ",".join(vb))
    extra = []
    sid = d.get("structure") or None
    if sid and mode != "short":  # no structure flag on `studio auto`: name the backbone in the instructions
        lf = {x["id"]: x for x in core.styles()["longform"].get(mode, [])}
        if sid not in lf:
            raise HTTPError(400, "unknown structure preset")
        x = lf[sid]
        extra.append(f"Use the '{x['name']}' structure ({sid}): " + " → ".join(s for s in x["structure"] if s) + ".")
    cast = [v for v in (d.get("cast") or []) if isinstance(v, str)][:3]
    if mode == "short" and len(cast) >= 2:
        if not all(VOICE_RE.match(v) for v in cast):
            raise HTTPError(400, "bad cast voice")
        extra.append("Cast voices (one per character, in order): " + ", ".join(cast) + ".")
    ei = _clean_text(d.get("extra_instructions"), 3000).strip()
    if ei:
        extra.append(ei)
    if extra:
        txt = " ".join(re.sub(r"\s+", " ", e) for e in extra)
        put("--instructions", txt if not txt.startswith("-") else " " + txt)
    # project name: an analyzed draft project is reused only if it already exists; else a fresh date-slug
    project = d.get("project") or None
    if project and not (core.SLUG_RE.match(project) and (core.PROJECTS / project).is_dir()):
        project = None
    project = project or new_project_name(d.get("_name") or prompt.split("\n")[0], d.get("_taken"))
    if not core.SLUG_RE.match(project) or project.startswith("-"):
        raise HTTPError(400, "bad project name")
    argv += ["--project", project]
    if srcs:
        argv += ["--sources", *srcs]  # last: nargs='+'
    argv[1] = prompt if not prompt.startswith("-") else " " + prompt
    return argv, project


def _short_title(t, fallback):
    t = _clean_text(t, 400).split("\n")[0].strip()
    if len(t) > 72:
        t = t[:72].rsplit(" ", 1)[0].rstrip(",;:.") + "\u2026"
    return t or fallback


def _job_projects(h):
    """Project names any known job (queued, running, cancelled…) already uses: never hand one out twice."""
    return {j.get("project") for j in h.app.jobs.list() if j.get("project")}


def plan_jobs(d, taken=None):
    """The New-video form as a list of jobs: one video (default), one per source ("one video per file/folder"),
    plus an optional 45 s short from the same sources. Each item: (argv, project, title, mode)."""
    mode = d.get("mode")
    if mode not in core.MODES:
        raise HTTPError(400, "pick a video type")
    taken = set(taken or ())
    srcs = _sources(d.get("sources"))
    out = []
    if d.get("per_source") and len(srcs) > 1 and mode != "short":
        if len(srcs) > 20:
            raise HTTPError(400, "one video per source is limited to 20 sources")
        for s in srcs:
            stem = Path(s).stem if not re.match(r"^https?://|^arxiv:", s) else s.rsplit("/", 1)[-1]
            dd = dict(d, sources=[s], project=None, _name=stem, _taken=taken)
            argv, project = build_auto(dd)
            out.append((argv, project, _short_title(stem, core.MODE_LABEL[mode]), mode))
    else:
        argv, project = build_auto(dict(d, _taken=taken))
        out.append((argv, project, _short_title(d.get("prompt") or (Path(srcs[0]).stem if srcs else ""), core.MODE_LABEL[mode]), mode))
    if d.get("also_short") and mode != "short":
        if not srcs and not _clean_text(d.get("prompt"), 10).strip():
            raise HTTPError(400, "the short needs the same prompt or sources")
        base = _short_title(d.get("prompt") or (Path(srcs[0]).stem if srcs else ""), "Short")
        sd = {"mode": "short", "prompt": f"45-second short: the single most surprising idea from {base}",
              "sources": srcs, "seconds": 45, "voice": d.get("voice"), "director": d.get("director", "local"),
              "_name": "short " + base, "_taken": taken}
        argv, project = build_auto(sd)
        out.append((argv, project, "Short · " + base, "short"))
    return out


def p_jobs_plan(h, q):
    try:
        items = plan_jobs(h._json_body(), _job_projects(h))
    except HTTPError as e:
        if e.code != 400:  # 415 / 413 etc. stay real errors; only form validation is shown inline
            raise
        return {"error": e.msg, "commands": []}
    return {"commands": [shorts._display(a) for a, _, _, _ in items], "count": len(items)}


def p_new_job(h, q):
    d = h._json_body()
    if "auto" not in core.commands(refresh=True):
        raise HTTPError(409, "Making videos isn't set up on this Mac yet — open System and click Run check to see why. "
                             "You can still re-render existing projects from the Library.")
    jobs = []
    for argv, project, title, mode in plan_jobs(d, _job_projects(h)):
        if project:
            library.set_meta(project, mode=mode, created_by_app=True)
        jobs.append(h.app.jobs.create("auto", core.studio_argv(*argv), title, mode=mode, project=project,
                                      meta={"director": d.get("director")}))
    j = dict(jobs[0])
    j["also"] = [x["id"] for x in jobs[1:]]
    return j


def p_job_action(h, q, jid, action):
    J = h.app.jobs
    if action == "cancel":
        return {"ok": J.cancel(jid)}
    if action == "resume":
        v = J.resume(jid)
        if not v:
            raise HTTPError(409, "job can't be resumed")
        return v
    if action == "delete":
        return {"ok": J.delete(jid)}
    raise HTTPError(404, "not found")


def p_project_action(h, q, slug, action):
    pd = core.project_path(slug)
    a = h.app
    if action == "rerender":
        if a.jobs.running_for(slug):
            raise HTTPError(409, "a job for this project is already queued or running")
        if not (pd / "video.json").exists():
            raise HTTPError(409, "this project has no video.json yet")
        spec = core.read_json(pd / "video.json", {}) or {}
        return a.jobs.create("make", core.studio_argv("make", slug, *(["--progress-json"] if "--progress-json" in core.flags("make")["flags"] else [])), "Re-render · " + (spec.get("title") or slug),
                             mode=library.mode_of(pd, spec, library.get_meta(slug)), project=slug)
    if action == "reveal":
        library.reveal(library._final(pd) or pd)
        return {"ok": True}
    if action == "open":  # play the finished video in the Mac's default player
        f = library._final(pd)
        if not f:
            raise HTTPError(409, "there is no finished video yet — click Re-render to make one")
        # only a real .mp4 file that lives inside this project is handed to `open` (never a symlink, a folder or an app bundle)
        root = pd.resolve()
        if f.is_symlink() or not f.is_file() or f.suffix.lower() != ".mp4" or root not in f.resolve().parents:
            raise HTTPError(400, "the finished video is not a plain .mp4 file inside this project")
        subprocess.run(["open", "--", str(f.resolve())], timeout=10, check=False)
        return {"ok": True}
    if action == "open-folder":  # show the folder with the finished video (out/), else the project folder, in Finder
        out = pd / "out"
        target = out if out.is_dir() and not out.is_symlink() else pd
        if target.is_symlink() or not target.is_dir():
            raise HTTPError(400, "the project folder is not a plain folder")
        subprocess.run(["open", "-R", "--", str(target.resolve())], timeout=10, check=False)   # -R reveals in Finder, never launches anything
        return {"ok": True}
    if action == "trash":
        d = h._json_body()
        if d.get("confirm") != slug:
            raise HTTPError(400, "confirmation required")
        if a.jobs.running_for(slug):
            raise HTTPError(409, "cancel the running job first")
        return {"ok": True, "trashed_to": library.trash(slug)}
    if action == "feedback":
        return feedback(h, slug, pd, h._json_body())
    if action == "revise":
        d = h._json_body()
        return start_revise(h, slug, pd, _clean_text(d.get("text"), 4000))
    if action in ("revise-chapter", "chapter-short"):
        d = h._json_body()
        spec = core.read_json(pd / "video.json", {}) or {}
        chs = longform.chapters(pd, spec)
        n = d.get("chapter")
        if not isinstance(n, int) or isinstance(n, bool) or not any(c["n"] == n for c in chs):
            raise HTTPError(400, "no such chapter")
        c = next(c for c in chs if c["n"] == n)
        if action == "revise-chapter":
            text = re.sub(r"\s+", " ", _clean_text(d.get("text"), 3000)).strip()
            if len(text) < 4:
                raise HTTPError(400, "say what to change in this chapter")
            return start_revise(h, slug, pd, f"Change only chapter {n} (\u201c{c['title']}\u201d): {text} "
                                             f"Leave every other chapter exactly as it is so only chapter {n} re-renders.")
        if "auto" not in core.commands():
            raise HTTPError(409, "making shorts isn't set up yet — open System and click Run check")
        try:
            src, c = longform.chapter_source(pd, spec, n)
        except ValueError as e:
            raise HTTPError(409, str(e))
        sd = {"mode": "short", "prompt": f"45-second short from \u201c{c['title']}\u201d", "sources": [str(src)], "seconds": 45,
              "director": d.get("director") if d.get("director") in ("local", "claude", "api") else "local",
              "_name": f"short {spec.get('title') or slug} ch{n}", "_taken": _job_projects(h)}
        argv, project = build_auto(sd)
        library.set_meta(project, mode="short", created_by_app=True, from_project=slug, from_chapter=n)
        return h.app.jobs.create("auto", core.studio_argv(*argv), f"Short · {c['title']}"[:90], mode="short", project=project,
                                 meta={"from": slug, "chapter": n})
    raise HTTPError(404, "not found")


TAG_LESSONS = {
    "too fast": "narration felt too fast; slow the voice slightly (speed ~0.95) and leave a beat after key points",
    "too slow": "pacing dragged; tighten narration and cut repetition",
    "too dense": "too much on screen at once; fewer items per scene and one idea per scene",
    "too shallow": "go deeper: explain why, not just what, and work through at least one full example",
    "more examples": "use more worked examples, each tied to the concept it illustrates",
    "visuals too plain": "visuals were too plain; use more diagrams and animated reveals, fewer text-only scenes",
    "too much text": "too much text on screen; show it as a visual instead of bullets wherever possible",
    "voice": "the narrator voice didn't suit this; try a different voice for this type",
    "music too loud": "music competed with the narration; keep the bed quieter",
    "wrong content": "some content was wrong; verify every claim against the sources before scripting",
    "missing content": "important source material was skipped; cover every major section of the sources",
    "too long": "the video ran too long for its content; trim to the essentials",
    "too short": "the video felt rushed; give each section more room",
    "great": "this style worked well; keep it for this type",
    "more worked problems": "work more problems step by step on screen, exam-style, before moving on",
    "more quizzes": "add quick check-yourself questions (with a pause, then the answer) after each section",
    **shorts.FB_TAG_LESSONS,
}


def _fmt_t(t):
    t = int(t or 0)
    return f"{t // 3600}:{t % 3600 // 60:02d}:{t % 60:02d}" if t >= 3600 else f"{t // 60}:{t % 60:02d}"


def feedback(h, slug, pd, d):
    rating = d.get("rating")
    rating = int(rating) if isinstance(rating, (int, float)) and 1 <= rating <= 5 else None
    tags = [str(t)[:40] for t in (d.get("tags") or [])][:20]
    text = _clean_text(d.get("text"), 4000).strip()
    notes = []
    for n in (d.get("notes") or [])[:100]:
        if isinstance(n, dict) and str(n.get("text", "")).strip():
            notes.append({"t": _num(n.get("t"), 0, 10 ** 6, 0), "chapter": _clean_text(n.get("chapter"), 120),
                          "text": _clean_text(n.get("text"), 1000).strip()})
    if not (rating or tags or text or notes):
        raise HTTPError(400, "nothing to submit")
    spec = core.read_json(pd / "video.json", {}) or {}
    mode = library.mode_of(pd, spec, library.get_meta(slug))
    rec = {"project": slug, "mode": mode, "rating": rating, "tags": tags, "text": text, "notes": notes,
           "created": time.strftime("%Y-%m-%dT%H:%M:%S"), "via": None}
    fdir = pd / "feedback"; fdir.mkdir(exist_ok=True)
    ff = fdir / (time.strftime("%Y%m%d-%H%M%S") + ".json")
    core.write_json(ff, rec)
    result = {"saved": str(ff), "lessons_added": []}
    cmds = core.commands(refresh=True)
    if "feedback" in cmds:
        fl = core.flags("feedback")
        flags_ = set(fl["flags"])
        body = text
        if tags:
            body = (body + "\n" if body else "") + "Quick tags: " + ", ".join(tags) + "."
        if notes:
            body += ("\n" if body else "") + "\n".join(
                f"At {_fmt_t(n['t'])}{' (chapter: ' + n['chapter'] + ')' if n['chapter'] else ''}: {n['text']}" for n in notes)
        if not body:
            body = f"Rated {rating}/5."
        argv = ["feedback", slug]
        if rating and "--rating" in flags_:
            argv += ["--rating", str(rating)]
        if not d.get("apply_now") and "--no-revise" in flags_:
            argv.append("--no-revise")
        argv.append(body if not body.startswith("-") else " " + body)
        if h.app.jobs.running_for(slug) and d.get("apply_now"):
            raise HTTPError(409, "a job for this project is already running — submit without 'apply now' or wait")
        job = h.app.jobs.create("feedback", core.studio_argv(*argv),
                                ("Feedback + revise · " if d.get("apply_now") else "Feedback · ") + (spec.get("title") or slug),
                                mode=mode, project=slug)
        rec["via"] = "studio feedback"
        core.write_json(ff, rec)
        result.update({"via": "studio feedback", "ok": True, "job": job})
        return result
    else:
        lessons = []
        for t in tags:
            if t in TAG_LESSONS:
                lessons.append(f"{core.MODE_LABEL[mode].lower()}: {TAG_LESSONS[t]}")
        if text:
            lessons.append(f"{core.MODE_LABEL[mode].lower()}: {text}")
        added = []
        for ls in lessons:
            code, out, err = core.add_lesson(ls, mode)
            if code == 0:
                added.append(ls)
        rec["via"] = "studio learn add"
        result.update({"via": "studio learn add", "ok": True, "lessons_added": added,
                       "note": "Timestamped notes are kept with the project for revisions; general lessons were stored."})
    core.write_json(ff, rec)
    if d.get("apply_now"):
        instr = text
        if notes:
            instr += ("\n" if instr else "") + "\n".join(f"At {_fmt_t(n['t'])}: {n['text']}" for n in notes)
        if tags:
            instr += ("\n" if instr else "") + "Also: " + "; ".join(tags)
        try:
            result["revise_job"] = start_revise(h, slug, pd, instr)
        except HTTPError as e:
            result["revise_error"] = e.msg
    return result


def start_revise(h, slug, pd, text):
    if "revise" not in core.commands(refresh=True):
        raise HTTPError(409, "revising isn't set up yet — open System and click Run check")
    if h.app.jobs.running_for(slug):
        raise HTTPError(409, "a job for this project is already queued or running")
    fl = core.flags("revise")
    argv = ["revise", slug]
    usage = re.search(r"usage:[^\n]*revise(.*)", fl["help"])
    positional_text = bool(usage and re.search(r"\b(?:note|notes|text|instruction|instructions|feedback|request)\b", usage.group(1).split("]")[-1]))
    if text:
        if "--text" in fl["flags"]:
            argv += ["--text", text]
        elif "--instructions" in fl["flags"]:
            argv += ["--instructions", text]
        elif positional_text:
            argv.append(text if not text.startswith("-") else " " + text)
    spec = core.read_json(pd / "video.json", {}) or {}
    return h.app.jobs.create("revise", core.studio_argv(*argv), "Revise · " + (spec.get("title") or slug),
                             mode=library.mode_of(pd, spec, library.get_meta(slug)), project=slug)


def p_upload(h, q):
    did = q.get("draft", "")
    if not DRAFT_RE.match(did):
        raise HTTPError(400, "bad draft id")
    rel = q.get("path", "")
    parts = [p for p in rel.replace("\\", "/").split("/") if p not in ("", ".")]
    if not parts or len(parts) > 12 or any(p == ".." or p.startswith(".") or len(p) > 180 for p in parts):
        raise HTTPError(400, "bad file name")
    parts = [re.sub(r"[^\w.\- ()\[\]+,&@]+", "_", p) for p in parts]
    ext = Path(parts[-1]).suffix.lower()
    if ext not in UPLOAD_EXT:
        raise HTTPError(415, f"file type {ext or '(none)'} is not accepted")
    try:
        n = int(h.headers.get("Content-Length", ""))
    except ValueError:
        raise HTTPError(411, "length required")
    if n < 0 or n > MAX_UPLOAD:
        raise HTTPError(413, "file too large (limit 2 GB)")
    base = core.UPLOADS / did
    base.mkdir(parents=True, exist_ok=True)
    if core.dir_size(base) + n > MAX_DRAFT:
        raise HTTPError(413, "too much uploaded for one video (limit 12 GB)")
    dst = core.inside(base, "/".join(parts))
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(dst.name + ".part")
    left = n
    with open(tmp, "wb") as fh:
        while left > 0:
            chunk = h.rfile.read(min(1 << 20, left))
            if not chunk:
                break
            fh.write(chunk); left -= len(chunk)
    if left:
        tmp.unlink(missing_ok=True)
        raise HTTPError(400, "upload interrupted")
    os.replace(tmp, dst)
    return {"path": str(dst), "name": "/".join(parts), "size": n, "root": str(base / parts[0])}


def _draft_view(d):
    return {k: d[k] for k in ("id", "status", "log", "estimate", "stats", "plan", "project", "error", "via", "plan_md") if k in d}


def estimate_minutes(mode, depth, stats):
    words, pages = stats.get("words") or 0, stats.get("pages") or 0
    cover = {"overview": 0.22, "standard": 0.38, "deep": 0.55}.get(depth or "standard", 0.38)
    if mode == "slides" and pages:
        m = pages * {"overview": 0.45, "standard": 0.7, "deep": 1.0}.get(depth or "standard", 0.7)
    elif mode == "paper":
        m = words / 150 * cover * 0.45
    elif mode == "short":
        return None
    else:
        m = words / 150 * cover
        if pages and words < pages * 60:  # slide-heavy material: little text per page
            m = max(m, pages * 0.6 * (cover / 0.38))
    return int(max(5, min(90, round(m))))


def _rough_stats(srcs):
    words = pages = files = 0
    for s in srcs:
        p = Path(s)
        if not p.exists():
            continue
        for f in ([p] if p.is_file() else [x for x in p.rglob("*") if x.is_file()])[:2000]:
            files += 1
            ext = f.suffix.lower()
            try:
                if ext in (".md", ".txt", ".tex", ".rst", ".py", ".java", ".ml", ".html"):
                    words += len(f.read_text(errors="ignore").split())
                elif ext == ".pdf":
                    b = f.read_bytes()
                    np_ = len(re.findall(rb"/Type\s*/Page[^s]", b))
                    pages += np_
                    words += np_ * 250
                elif ext in (".pptx", ".key"):
                    pages += 20; words += 20 * 40
            except Exception:
                pass
    return {"words": words, "pages": pages, "files": files}


def p_draft_analyze(h, q):
    """Ingest the sources into the project (if `studio ingest` exists) and estimate a fitting length."""
    d = h._json_body()
    mode = d.get("mode") if d.get("mode") in core.MODES else "lecture"
    srcs = _sources(d.get("sources"))
    if not srcs:
        raise HTTPError(400, "add sources first")
    did = d.get("draft") if DRAFT_RE.match(str(d.get("draft", ""))) else None
    if not did:
        raise HTTPError(400, "bad draft id")
    project = d.get("project") or (time.strftime("%Y-%m-%d-") + core.slugify(d.get("prompt") or Path(srcs[0]).stem, 40))
    if not core.SLUG_RE.match(project) or "/" in project:
        raise HTTPError(400, "bad project name")
    st = {"id": did, "status": "running", "log": "", "project": project, "estimate": None, "stats": None,
          "mode": mode, "depth": d.get("depth")}
    h.app.drafts[did] = st
    threading.Thread(target=_analyze, args=(st, srcs), daemon=True).start()
    return _draft_view(st)


def _analyze(st, srcs):
    try:
        if "ingest" in core.commands(refresh=True):
            pd = core.PROJECTS / st["project"]
            pd.mkdir(parents=True, exist_ok=True)
            library.set_meta(st["project"], mode=st["mode"], created_by_app=True)
            extra = ["--plan", "--json"] if "--plan" in core.flags("ingest")["flags"] else []
            p = subprocess.Popen(core.studio_argv("ingest", st["project"], *srcs, *extra), stdout=subprocess.PIPE,
                                 stderr=subprocess.STDOUT, text=True, env=core.child_env(), cwd=str(core.HOME),
                                 stdin=subprocess.DEVNULL)
            result = None
            for line in p.stdout:
                if line.lstrip().startswith("{") and line.rstrip().endswith("}"):
                    try:
                        result = json.loads(line)
                        continue
                    except Exception:
                        pass
                st["log"] = (st["log"] + line)[-6000:]
            code = p.wait()
            pack = core.read_json(pd / "sources" / "pack.json", {}) or {}
            if code != 0 or not (pack or result):
                st["error"] = "ingest failed: " + st["log"].strip().splitlines()[-1][:200] if st["log"].strip() else "ingest failed"
                st["status"] = "error"
                return
            stats = (result or {}).get("stats") or pack.get("stats") or {}
            st["stats"] = {"words": stats.get("words", 0), "pages": stats.get("pages", 0), "figures": stats.get("figures", 0),
                           "sections": stats.get("sections", len(pack.get("sections") or [])), "sources": stats.get("sources", 0)}
            plan = stats.get("plan") or {}
            if plan.get("minutes"):
                st["plan"] = {"minutes": plan.get("minutes"), "suggested": plan.get("suggested_minutes"),
                              "chapters": len(plan.get("chapters") or []), "full_read": plan.get("full_read_minutes")}
            st["via"] = "studio ingest"
            pm = pd / "sources" / "plan.md"
            if pm.is_file() and not pm.is_symlink():
                st["plan_md"] = pm.read_text(errors="replace")[:6000]
        else:
            st["stats"] = _rough_stats(srcs)
            st["via"] = "rough count"
            st["project"] = None
        st["estimate"] = (round(st["plan"]["minutes"]) if st.get("plan") and st["mode"] != "short"
                          else estimate_minutes(st["mode"], st.get("depth"), st["stats"]))
        st["status"] = "done"
    except Exception as e:
        st["status"] = "error"; st["error"] = str(e)[:300]


def p_lesson_add(h, q):
    d = h._json_body()
    text = re.sub(r"\s+", " ", _clean_text(d.get("text"), 1000)).strip()
    niche = d.get("niche") or "global"
    if not text:
        raise HTTPError(400, "empty lesson")
    if not re.match(r"^[a-z0-9_\-]{1,30}$", niche):
        raise HTTPError(400, "bad niche")
    code, out, err = core.add_lesson(text, niche)
    if code != 0:
        raise HTTPError(500, (err or out)[-300:])
    return core.lessons()


def p_lesson_edit(h, q, lid, action):
    if not core.LESSON_ID.match(lid):
        raise HTTPError(400, "bad id")
    d = h._json_body()
    try:
        if action == "delete":
            core.edit_lesson(lid, delete=True)
        else:
            core.edit_lesson(lid, text=_clean_text(d.get("text"), 1000))
    except KeyError as e:
        raise HTTPError(404, f"studio learn could not change it: {e}"[:240])
    except ValueError as e:
        raise HTTPError(400, str(e))
    return core.lessons()


def p_doctor(h, q):
    a = h.app
    with a.lock:
        if a.doctor["status"] == "running":
            return a.doctor
        a.doctor = {"status": "running", "output": a.doctor.get("output", ""), "t": time.time()}

    def go():
        code, out, err = core.run_studio("doctor", timeout=240)
        a.doctor = {"status": "done", "ok": code == 0, "output": (out + err).strip(), "t": time.time()}
    threading.Thread(target=go, daemon=True).start()
    return a.doctor


def p_cleanup(h, q):
    d = h._json_body()
    kind = d.get("kind")
    a = h.app
    active = a.running_projects()
    if kind == "jobs":
        freed = 0
        for j in a.jobs.list():
            if j["status"] in ("done", "cancelled", "failed", "interrupted"):
                freed += core.dir_size(core.JOBS / j["id"])
                a.jobs.delete(j["id"])
        return {"freed": freed}
    if kind == "engine":  # `studio clean`: regenerable caches only (finals, specs and sources are never touched)
        args = a.confirms.take("clean", d.get("token"))["args"]   # exactly what the preview showed
        if active:
            raise HTTPError(409, "wait for the running job to finish, then preview and remove again")
        code, out, err = core.run_studio(*args, timeout=600)
        if code != 0:
            raise HTTPError(500, "cleanup failed: " + ((err or out).strip().splitlines() or ["unknown error"])[-1][:200])
        return {"freed": None, "report": out.strip()[-8000:]}
    try:
        freed = library.cleanup(kind, active, active_uploads=set(a.drafts))
    except ValueError as e:
        raise HTTPError(400, str(e))
    return {"freed": freed}


def p_refresh(h, q):
    core.commands(refresh=True)
    return h.app.state()


# ---------------------------------------------------------------------- Shorts Factory (POST)
def _known_voices(h):
    return [v["id"] for v in h.app.voices.kokoro_voices()]


def _plan(h, d, dry):
    try:
        return shorts.plan(d, voices_known=_known_voices(h), directors=core.directors(), dry=dry)
    except shorts.Bad as e:
        raise HTTPError(400, str(e))


def p_shorts_plan(h, q):
    try:  # validation problems are part of the preview, not an HTTP error
        pl = shorts.plan(h._json_body(), voices_known=_known_voices(h), directors=core.directors(), dry=True)
    except shorts.Bad as e:
        return {"error": str(e), "commands": [], "notes": []}
    return {"mode": pl["mode"], "count": pl["count"], "commands": pl["display"], "notes": pl["notes"],
            "premises": [it.get("premise") for it in pl["items"]]}


def p_shorts_batch(h, q):
    d = h._json_body()
    if "auto" not in core.commands(refresh=True):
        raise HTTPError(409, "making shorts isn't set up yet — open System and click Run check")
    pl = _plan(h, d, dry=False)
    st = pl["style"]
    n = pl["count"]
    first = next((it.get("premise") for it in pl["items"] if it.get("premise")), None)
    title = f"{n} × {st['name']}" if n > 1 else (first or st["name"])
    title = title if len(title) <= 72 else title[:72].rsplit(" ", 1)[0] + "\u2026"
    for it in pl["items"]:
        if it.get("project"):
            library.set_meta(it["project"], mode="short", created_by_app=True, style=st["id"], series=pl["series"],
                             look=pl["look"], premise=it.get("premise"), batch=True)
    med = shorts.speed(limit=10)["medians"]
    meta = {"style": st["id"], "series": pl["series"], "look": pl["look"], "count": n, "director": d.get("director") or "local",
            "batch_mode": pl["mode"], "medians": med, "template": pl.get("template"), "retries": {}}
    if pl["mode"] == "engine":
        return h.app.jobs.create("batch", core.studio_argv(*pl["argvs"][0]), title, mode="short", meta=meta,
                                 items=[{"i": it["i"], "premise": it.get("premise"), "argv": None} for it in pl["items"]])
    items = [{"i": it["i"], "premise": it.get("premise"), "project": it.get("project"), "argv": core.studio_argv(*it["argv"])}
             for it in pl["items"]]
    return h.app.jobs.create("batch", items[0]["argv"], title, mode="short", meta=meta, items=items)


def p_item_retry(h, q, jid, idx):
    J = h.app.jobs
    with J.lock:
        j = J.jobs.get(jid)
        if not j or j["kind"] != "batch":
            raise HTTPError(404, "no such batch")
        i = int(idx)
        items = {it["i"]: it for it in j.get("items") or []}
        view = J.view(jid, log=False)
        cur = next((it for it in view.get("items") or [] if it["i"] == i), None)
        if cur is None:
            raise HTTPError(404, "no such short in this batch")
        if cur["status"] in ("running", "queued"):
            raise HTTPError(409, "that short is still queued or running")
        if i in items and items[i].get("argv"):
            argv = list(items[i]["argv"])
        elif j["meta"].get("template"):
            argv = core.studio_argv(*j["meta"]["template"])
            if cur.get("project") and "--project" in core.flags("auto")["flags"]:
                core.project_path(cur["project"])
                argv += ["--project", cur["project"]]
        else:
            raise HTTPError(409, "nothing to retry")
    proj = cur.get("project")
    if proj and J.running_for(proj):
        raise HTTPError(409, "a job for this short is already running")
    nj = J.create("auto", argv, f"Retry · {cur.get('premise') or j['title']}"[:90], mode="short", project=proj,
                  meta={"retry_of": jid, "item": i})
    with J.lock:
        j["meta"].setdefault("retries", {})[str(i)] = nj["id"]
        J._save(j)
    return nj


def p_music_default(h, q):
    d = h._json_body()
    try:
        return {"defaults": music.set_default(d.get("style"), d.get("track"))}
    except ValueError as e:
        raise HTTPError(400, str(e))


def p_project_music(h, q, slug):
    """Change a finished project's music: `studio music set` (music -> mix -> qa; picture and voice caches reused)."""
    pd = core.project_path(slug)
    a = h.app
    if a.jobs.running_for(slug):
        raise HTTPError(409, "a job for this project is already queued or running")
    if not (pd / "render" / "video.mp4").exists():
        raise HTTPError(409, "this project has no rendered picture yet; re-render it first")
    try:
        args = music.set_args(slug, h._json_body())
    except ValueError as e:
        raise HTTPError(400, str(e))
    if "--progress-json" in core.flags("music")["flags"]:
        args.append("--progress-json")
    spec = core.read_json(pd / "video.json", {}) or {}
    return a.jobs.create("music", core.studio_argv(*args), "Change music · " + (spec.get("title") or slug),
                         mode=library.mode_of(pd, spec, library.get_meta(slug)), project=slug)


def p_shorts_prefs(h, q):
    d = h._json_body()
    if not isinstance(d.get("fast"), bool):
        raise HTTPError(400, "expected {fast: true|false}")
    core.save_prefs({"defaults": {"shorts_fast": d["fast"]}})
    return {"fast": d["fast"]}


# ---------------------------------------------------------------------- Content Studio (POST)
def p_release_action(h, q, kind):
    d = h._json_body()
    steps = content.plan_steps(kind, d.get("projects"), d.get("platforms"), d.get("when"))
    n = len(steps)
    title = {"prepare": "Prepare", "check": "Check", "queue": "Add to queue"}[kind] + (f" · {n} videos" if n > 1 else f" · {steps[0][3]}")
    return h.app.ops.start(kind, title, steps)


def p_release_queue_item(h, q, qid, action):
    d = h._json_body()
    return content.queue_action(qid, action, d.get("url"))


def p_release_dry_run(h, q):
    h._json_body()
    return content.dry_run()


def p_release_edit(h, q, slug):
    pd = core.project_path(slug)
    d = h._json_body()
    if not isinstance(d.get("platform"), str) or not isinstance(d.get("field"), str):
        raise HTTPError(400, "expected {platform, field, value}")
    return content.save_edit(pd, d["platform"], d["field"], d.get("value"))


def p_release_reveal_pack(h, q, slug):
    h._json_body()
    library.reveal(content.ensure_pack(slug))
    return {"ok": True}


def p_release_stats_import(h, q):
    d = h._json_body()
    return content.stats_import(d.get("text"), d.get("format") or "csv")


# ---------------------------------------------------------------------- in-app actions (were terminal commands)
def _job_free(h, what):
    if any(j["status"] in ("running", "queued") and j["kind"] == what for j in h.app.jobs.list()):
        raise HTTPError(409, "that is already running — follow it in the Library's job list")


def p_trust_review(h, q, slug):
    """Step 1 of allowing scripts: the exact scenes and code, plus a single-use token bound to this spec digest."""
    h._json_body()
    r = actions.trust_review(slug)
    r["agent"] = actions.agent_env()
    r["token"] = None if r["agent"] or not r["scenes"] else h.app.confirms.issue("trust", {"slug": slug, "digest": r["digest"]})
    r.pop("digest", None)
    return r


def p_trust(h, q, slug):
    """Step 2: only with the review's token, for the same project and unchanged spec. Refused under STUDIO_AGENT."""
    d = h._json_body()
    if actions.agent_env():
        raise HTTPError(403, "refused: scripts can only be allowed by you clicking in the app, not by an agent or automation")
    data = h.app.confirms.take("trust", d.get("token"))
    if data.get("slug") != slug:
        raise HTTPError(403, "that confirmation was for another project")
    return actions.trust_grant(slug, data["digest"])


def p_untrust(h, q, slug):
    h._json_body()
    return actions.trust_revoke(slug)


def r_key(h, q):
    return actions.key_status()


def p_key_save(h, q):
    d = h._json_body()
    r = actions.save_key(d.pop("key", None))
    d.clear()
    return r


def p_key_remove(h, q):
    h._json_body()
    return actions.remove_key()


def p_key_test(h, q):
    h._json_body()
    return actions.test_key()


def p_key_fix(h, q):
    h._json_body()
    return actions.fix_key_permissions()


def p_budget(h, q):
    return actions.set_budget(h._json_body().get("usd"))


def r_ollama(h, q):
    return actions.ollama_status()


def p_ollama_start(h, q):
    h._json_body()
    return actions.start_ollama()


def p_models_review(h, q):
    d = h._json_body()
    r = actions.pull_review(str(d.get("name") or ""))
    r["token"] = h.app.confirms.issue("pull", {"name": r["name"]})
    return r


def p_models_install(h, q):
    d = h._json_body()
    name = h.app.confirms.take("pull", d.get("token"))["name"]
    _job_free(h, "models")
    return h.app.jobs.create("models", core.studio_argv("models", "pull", name), f"Install local model · {name}")


def r_addons(h, q):
    return {"ps2assets": actions.ps2_status(), "ailook": actions.ailook_status()}


def p_addon_review(h, q, which):
    h._json_body()
    if which == "ps2assets":
        st = actions.ps2_status()
        if not st["can_build"]:
            raise HTTPError(409, st["reason"])
        return {"which": which, "status": st, "downloads": False,
                "what": [{"what": f"Convert the {k} pack on this Mac (Blender + Pillow), nothing downloaded", "size": f"{v / 1e6:.0f} MB of raw files read"}
                         for k, v in st["sources"].items()],
                "time": "about 10–30 minutes; uses Blender in the background through the memory guard",
                "token": h.app.confirms.issue("addon", {"which": which})}
    st = actions.ailook_status()
    if st["installed"]:
        raise HTTPError(409, "the AI look is already installed")
    if not st["can_install"]:
        raise HTTPError(409, st["install_blocked"] or "the AI look can't be installed from here")
    return {"which": which, "status": st, "downloads": True, "what": actions.AILOOK_WHAT, "total": "about 16 GB download",
            "free_gb": round(shutil.disk_usage(str(core.HOME)).free / 1e9, 1), "time": "about 20–60 minutes, depending on the connection",
            "token": h.app.confirms.issue("addon", {"which": which})}


def p_addon_start(h, q, which):
    d = h._json_body()
    data = h.app.confirms.take("addon", d.get("token"))
    if data.get("which") != which:
        raise HTTPError(403, "that confirmation was for something else")
    _job_free(h, which)
    if which == "ps2assets":
        if not actions.ps2_status()["can_build"]:
            raise HTTPError(409, actions.ps2_status()["reason"])
        return h.app.jobs.create(which, actions.ps2_argv(), "Build PS2 asset packs")
    return h.app.jobs.create(which, actions.ailook_argv(), "Install the AI look (~16 GB)")


def p_transcribe(h, q):
    d = h._json_body()
    p = actions.audio_path(d.get("path"))
    return h.app.tasks.start(lambda: actions.transcribe(p))


def r_transcribe(h, q, tid):
    v = h.app.tasks.view(tid)
    if not v:
        raise HTTPError(404, "no such transcription")
    return v


def p_music_build(h, q):
    """Empty music library: make four original synth beds for the cutscene mood (numpy, local, nothing downloaded)."""
    h._json_body()
    _job_free(h, "musiclib")
    return h.app.jobs.create("musiclib", [core.python_exe(), str(core.ENGINE / "music_library.py"), "build", "--mood", "cutscene",
                                          "--source", "synth"], "Build original music beds")


def r_doctor(h, q):
    d = dict(h.app.doctor)
    d["checks"] = actions.doctor_checks(d.get("output"))
    return d


GET_ROUTES = [
    (re.compile(r"^/(?:index\.html)?$"), r_index),
    (re.compile(r"^/api/release/state$"), r_release_state),
    (re.compile(r"^/api/release/board$"), r_release_board),
    (re.compile(r"^/api/release/week$"), r_release_week),
    (re.compile(r"^/api/release/stats$"), r_release_stats),
    (re.compile(r"^/api/release/ops/([0-9]{6}-[0-9a-f]{6})$"), r_release_op),
    (re.compile(r"^/api/release/p/([^/]+)$"), r_release_detail),
    (re.compile(r"^/cache/styles/([^/]+)/([^/]+)$"), r_cache_style),
    (re.compile(r"^/api/shorts/state$"), r_shorts_state),
    (re.compile(r"^/api/shorts/results$"), r_shorts_results),
    (re.compile(r"^/api/shorts/preview$"), r_shorts_preview),
    (re.compile(r"^/api/shorts/topics$"), r_shorts_topics),
    (re.compile(r"^/api/shorts/speed$"), r_shorts_speed),
    (re.compile(r"^/api/series$"), r_series_list),
    (re.compile(r"^/api/series/([^/]+)$"), r_series),
    (re.compile(r"^/static/([A-Za-z0-9_\-./]+)$"), r_static),
    (re.compile(r"^/files/p/([^/]+)/(.+)$"), r_project_file),
    (re.compile(r"^/cache/themes/([^/]+)/([^/]+)$"), r_cache_theme),
    (re.compile(r"^/api/state$"), r_state),
    (re.compile(r"^/api/catalog$"), r_catalog),
    (re.compile(r"^/api/prefs$"), r_prefs),
    (re.compile(r"^/api/directors$"), r_directors),
    (re.compile(r"^/api/jobs$"), r_jobs),
    (re.compile(r"^/api/jobs/([A-Za-z0-9\-]+)$"), r_job),
    (re.compile(r"^/api/projects$"), r_projects),
    (re.compile(r"^/api/projects/([^/]+)$"), r_project),
    (re.compile(r"^/api/projects/([^/]+)/sources\.zip$"), r_sources_zip),
    (re.compile(r"^/api/projects/([^/]+)/status$"), r_project_status),
    (re.compile(r"^/api/styles$"), r_styles),
    (re.compile(r"^/api/themes/frames$"), r_theme_frames),
    (re.compile(r"^/api/voices$"), r_voices),
    (re.compile(r"^/api/voices/sample$"), r_voice_sample),
    (re.compile(r"^/api/lessons$"), r_lessons),
    (re.compile(r"^/api/music$"), r_music),
    (re.compile(r"^/api/music/preview/([^/]+)$"), r_music_preview),
    (re.compile(r"^/api/system$"), r_system),
    (re.compile(r"^/api/system/key$"), r_key),
    (re.compile(r"^/api/system/ollama$"), r_ollama),
    (re.compile(r"^/api/system/addons$"), r_addons),
    (re.compile(r"^/api/system/doctor$"), r_doctor),
    (re.compile(r"^/api/transcribe/([0-9a-f]{12})$"), r_transcribe),
    (re.compile(r"^/api/drafts/([a-z0-9\-]+)$"), r_draft),
    (re.compile(r"^/api/commands/([a-z]+)$"), r_command_help),
]


POST_ROUTES = [
    (re.compile(r"^/api/release/(prepare|check|queue)$"), p_release_action),
    (re.compile(r"^/api/release/queue/([0-9a-f]{6,16})/(remove|retry|done)$"), p_release_queue_item),
    (re.compile(r"^/api/release/dry-run$"), p_release_dry_run),
    (re.compile(r"^/api/release/p/([^/]+)/edit$"), p_release_edit),
    (re.compile(r"^/api/release/p/([^/]+)/reveal-pack$"), p_release_reveal_pack),
    (re.compile(r"^/api/release/stats/import$"), p_release_stats_import),
    (re.compile(r"^/api/shorts/plan$"), p_shorts_plan),
    (re.compile(r"^/api/shorts/batch$"), p_shorts_batch),
    (re.compile(r"^/api/shorts/prefs$"), p_shorts_prefs),
    (re.compile(r"^/api/jobs/([A-Za-z0-9\-]+)/items/([0-9]{1,2})/retry$"), p_item_retry),
    (re.compile(r"^/api/prefs$"), p_prefs),
    (re.compile(r"^/api/music/default$"), p_music_default),
    (re.compile(r"^/api/projects/([^/]+)/music$"), p_project_music),
    (re.compile(r"^/api/jobs$"), p_new_job),
    (re.compile(r"^/api/jobs/plan$"), p_jobs_plan),
    (re.compile(r"^/api/jobs/([A-Za-z0-9\-]+)/(cancel|resume|delete)$"), p_job_action),
    (re.compile(r"^/api/projects/([^/]+)/(rerender|reveal|open|open-folder|trash|feedback|revise|revise-chapter|chapter-short)$"), p_project_action),
    (re.compile(r"^/api/projects/([^/]+)/trust/review$"), p_trust_review),
    (re.compile(r"^/api/projects/([^/]+)/trust$"), p_trust),
    (re.compile(r"^/api/projects/([^/]+)/untrust$"), p_untrust),
    (re.compile(r"^/api/system/key$"), p_key_save),
    (re.compile(r"^/api/system/key/remove$"), p_key_remove),
    (re.compile(r"^/api/system/key/test$"), p_key_test),
    (re.compile(r"^/api/system/key/fix-permissions$"), p_key_fix),
    (re.compile(r"^/api/system/budget$"), p_budget),
    (re.compile(r"^/api/system/ollama/start$"), p_ollama_start),
    (re.compile(r"^/api/system/models/review$"), p_models_review),
    (re.compile(r"^/api/system/models/install$"), p_models_install),
    (re.compile(r"^/api/system/addons/(ps2assets|ailook)/review$"), p_addon_review),
    (re.compile(r"^/api/system/addons/(ps2assets|ailook)/start$"), p_addon_start),
    (re.compile(r"^/api/system/clean/preview$"), p_clean_preview),
    (re.compile(r"^/api/transcribe$"), p_transcribe),
    (re.compile(r"^/api/music/build$"), p_music_build),
    (re.compile(r"^/api/uploads$"), p_upload),
    (re.compile(r"^/api/drafts/analyze$"), p_draft_analyze),
    (re.compile(r"^/api/lessons$"), p_lesson_add),
    (re.compile(r"^/api/lessons/([A-Za-z0-9][A-Za-z0-9_\-]{3,39})/(edit|delete)$"), p_lesson_edit),
    (re.compile(r"^/api/system/doctor$"), p_doctor),
    (re.compile(r"^/api/system/cleanup$"), p_cleanup),
    (re.compile(r"^/api/refresh$"), p_refresh),
]


# ====================================================================== entry point
class Server(http.server.ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True  # TIME_WAIT only; macOS/Linux still refuse a second live listener

    def handle_error(self, request, client_address):
        if isinstance(sys.exc_info()[1], (ConnectionResetError, BrokenPipeError, TimeoutError)):
            return  # the browser dropped a media/range connection: normal
        super().handle_error(request, client_address)


def _existing():
    info = core.read_json(core.APPDATA / "server.json")
    if not info:
        return None
    try:
        os.kill(int(info["pid"]), 0)
    except Exception:
        return None
    try:
        with socket.create_connection(("127.0.0.1", int(info["port"])), timeout=0.5):
            return info
    except OSError:
        return None


def serve(port=8765, open_browser=True):
    ex = _existing()
    if ex and ex.get("pid") != os.getpid():
        url = f"http://127.0.0.1:{ex['port']}/"
        print(f"[studio] the Studio is already running at {url}")
        if open_browser:
            import webbrowser
            webbrowser.open(url)
        return
    httpd = None
    for p in range(port, port + 30):
        try:
            httpd = Server(("127.0.0.1", p), Handler)
            port = p
            break
        except OSError:
            continue
    if not httpd:
        raise SystemExit("[studio] no free port for the Studio app")
    Handler.app = App(port)
    core.write_json(core.APPDATA / "server.json", {"pid": os.getpid(), "port": port, "started": time.time()})
    threading.Timer(3.0, _prewarm_styles, args=(Handler.app,)).start()
    url = f"http://127.0.0.1:{port}/"
    print(f"[studio] Studio running at {url}  (Ctrl-C to stop)", flush=True)
    if open_browser:
        import webbrowser
        threading.Timer(0.4, lambda: webbrowser.open(url)).start()
    import signal

    def _term(*_):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, _term)
    try:
        httpd.serve_forever(poll_interval=0.5)
    except KeyboardInterrupt:
        print("\n[studio] Studio stopped. Running jobs keep going; reopen with `studio app`.")
    finally:
        httpd.server_close()
        info = core.read_json(core.APPDATA / "server.json") or {}
        if info.get("pid") == os.getpid():
            (core.APPDATA / "server.json").unlink(missing_ok=True)
