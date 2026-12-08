"""Content Studio (server side): releases board, per-platform variants, pre-flight checks, posting queue, stats.

It drives two engine command groups and nothing else:
  * `studio publish …`  (engine/ext/publish.py): queue add|list|remove|retry|done, meta, pack, run --dry-run, status
  * `studio release …`  (engine/ext/release.py, may not be installed yet): prepare, check, stats [import]
`core.check_engine_args` is the allowlist; `publish connect`, `publish unattended` and a real `publish run` are
refused there (and again in runner.py), so no route here can start them. Publish commands also run with
STUDIO_AGENT=1 and no TTY, which makes publish.py itself refuse anything that needs a person.

The app never reads ~/VideoStudio/.secrets and never writes `publish.*` prefs. Text that comes from projects or the
engine is returned as data; the front end renders it with textContent only.
"""
import json, os, re, subprocess, threading, time, uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import core, library, shorts

# ---------------------------------------------------------------------------------------------- platforms
# limits mirror engine/ext/publish.py LIMITS (sources in docs/PUBLISHING.md; (c) = conservative guess there)
PLATFORMS = [
    {"id": "youtube", "label": "YouTube", "main": True, "caption_label": "Description", "tags_in_caption": False,
     "limits": {"title": 100, "caption": 5000, "tags_total": 500, "first_comment": 500, "hashtags": 60},
     "upload_page": "https://studio.youtube.com/", "ai_label": "Details > 'Altered content' = Yes (the API upload sets it)."},
    {"id": "tiktok", "label": "TikTok", "main": True, "caption_label": "Caption", "tags_in_caption": True,
     "limits": {"caption": 2200, "first_comment": 500, "hashtags": 30, "utf16": True},
     "upload_page": "https://www.tiktok.com/tiktokstudio/upload", "ai_label": "More options > turn on 'AI-generated content'."},
    {"id": "instagram", "label": "Instagram", "main": True, "caption_label": "Caption", "tags_in_caption": True,
     "limits": {"caption": 2200, "first_comment": 500, "hashtags": 30},
     "upload_page": "https://www.instagram.com/", "ai_label": "Advanced settings > turn on 'AI info'."},
    {"id": "facebook", "label": "Facebook", "main": True, "caption_label": "Caption", "tags_in_caption": True,
     "limits": {"caption": 2200, "first_comment": 500, "hashtags": 30},
     "upload_page": "https://www.facebook.com/reels/create", "ai_label": "Turn on the AI info / 'AI-generated' label if offered."},
    {"id": "x", "label": "X", "main": True, "caption_label": "Post", "tags_in_caption": True,
     "limits": {"caption": 280, "first_comment": 280, "hashtags": 5, "thread_post": 272, "thread_posts": 25},
     "upload_page": "https://x.com/compose/post", "ai_label": "No platform AI toggle confirmed; the post says 'AI-made'."},
    {"id": "pinterest", "label": "Pinterest", "main": False, "caption_label": "Description", "tags_in_caption": True,
     "limits": {"title": 100, "caption": 500, "hashtags": 20},
     "upload_page": "https://www.pinterest.com/pin-creation-tool/", "ai_label": "The description carries the disclosure."},
    {"id": "linkedin", "label": "LinkedIn", "main": False, "caption_label": "Post text", "tags_in_caption": True,
     "limits": {"caption": 3000, "first_comment": 500, "hashtags": 10},
     "upload_page": "https://www.linkedin.com/feed/", "ai_label": "The post text carries the disclosure."},
    {"id": "snapchat", "label": "Snapchat", "main": False, "caption_label": "Caption", "tags_in_caption": True,
     "limits": {"caption": 160, "hashtags": 5},
     "upload_page": "https://my.snapchat.com/", "ai_label": "The caption carries the disclosure."},
]
PLAT = {p["id"]: p for p in PLATFORMS}
ALIASES = {"yt": "youtube", "tt": "tiktok", "ig": "instagram", "fb": "facebook", "twitter": "x", "pin": "pinterest",
           "li": "linkedin", "snap": "snapchat"}
FIELDS = ("title", "caption", "hashtags", "first_comment", "thread", "cover")
QID_RE = re.compile(r"^[0-9a-f]{6,16}$")
WHEN_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2})?(?:Z|[+-]\d{2}:\d{2})?$")
TAG_RE = re.compile(r"^[^\s#<>\"'`\\]{1,60}$")
IMG_EXT = {".png", ".jpg", ".jpeg", ".webp"}
EDITS = "release/edits.json"

# What the user must do, per platform (condensed from docs/PUBLISHING.md). Shown verbatim in the Connections panel.
CONNECT_STEPS = {
    "youtube": {
        "today": "Uploads by API once you connect a Google account (private by default).",
        "steps": [
            "Go to console.cloud.google.com and create a project, e.g. “video-studio-uploads”.",
            "APIs & Services → Library: enable YouTube Data API v3.",
            "OAuth consent screen: user type External; add your own email under Test users.",
            "Credentials → Create credentials → OAuth client ID → Desktop app → Download JSON.",
            "In Terminal (not through the app, Claude or vs), run the connect command below and sign in.",
            "Delete the downloaded JSON afterwards. While the consent screen is in Testing, reconnect about once a week.",
        ],
        "command": "~/VideoStudio/bin/studio publish connect youtube --client-file ~/Downloads/client_secret_XXXX.json",
    },
    "tiktok": {"today": "Ready-to-post pack; you post in TikTok Studio and turn on “AI-generated content”.",
               "steps": ["To automate later: register at developers.tiktok.com, add Login Kit and Content Posting.",
                         "Request video.upload (and video.publish for direct post); unaudited apps can only post privately.",
                         "Then the TikTok adapter in engine/ext/publish.py can be implemented."]},
    "instagram": {"today": "Ready-to-post pack; you post in the app and turn on “AI info”.",
                  "steps": ["Switch Instagram to a professional (creator or business) account linked to a Facebook Page.",
                            "API posting also needs a Meta app with content-publish permissions and a publicly reachable video URL (hosting)."]},
    "facebook": {"today": "Ready-to-post pack; you post the Reel yourself.",
                 "steps": ["API posting works for Facebook Pages only and needs a Meta app with Page permissions (30 API posts / 24 h)."]},
    "x": {"today": "Ready-to-post pack; you post (and the thread) yourself.",
          "steps": ["API posting needs an X developer account; current pricing is unconfirmed."]},
    "pinterest": {"today": "Ready-to-post pack.", "steps": ["Needs an approved Pinterest app; video Pins are reportedly not available in sandbox."]},
    "linkedin": {"today": "Ready-to-post pack.", "steps": ["Needs a LinkedIn app with w_member_social (Videos + Posts API)."]},
    "snapchat": {"today": "Ready-to-post pack.", "steps": ["No public Spotlight posting API was found."]},
}
TERMINAL_CMDS = {
    "run": "~/VideoStudio/bin/studio publish run",
    "status": "~/VideoStudio/bin/studio publish status",
    "unattended": "~/VideoStudio/bin/studio publish unattended on",
}


class Bad(Exception):
    def __init__(self, code, msg):
        super().__init__(msg)
        self.code, self.msg = code, msg


def norm_platform(p):
    p = str(p or "").strip().lower()
    p = ALIASES.get(p, p)
    if p not in PLAT:
        raise Bad(400, "unknown platform")
    return p


# ---------------------------------------------------------------------------------------------- engine calls
def _env(group):
    env = core.child_env()
    if group == "publish":
        env["STUDIO_AGENT"] = "1"   # publish.py then refuses connect / unattended / real uploads by itself too
    return env


def run(*args, timeout=120, input_text=None):
    """One allowlisted engine call. Raises core.Refused for anything outside the allowlist."""
    argv = core.studio_argv(*args)  # checks the allowlist
    try:
        r = subprocess.run(argv, capture_output=True, text=True, timeout=timeout, env=_env(args[0]), cwd=str(core.HOME),
                           stdin=subprocess.DEVNULL if input_text is None else None, input=input_text)
        return r.returncode, r.stdout, r.stderr
    except subprocess.TimeoutExpired:
        return 124, "", "timed out"


def _last_json(out):
    out = (out or "").strip()
    if not out:
        return None
    try:
        return json.loads(out)
    except ValueError:
        pass
    for i in [m.start() for m in re.finditer(r"^[\[{]", out, re.M)]:
        try:
            return json.loads(out[i:])
        except ValueError:
            continue
    return None


_rel_cache = {"t": 0, "v": None}


def release_info(refresh=False):
    """Is `studio release` installed (exit code of `studio release -h`), and which subcommands does it offer?"""
    if not refresh and _rel_cache["v"] is not None and time.time() - _rel_cache["t"] < 20:
        return _rel_cache["v"]
    info = {"installed": False, "subcommands": [], "stats_import": False}
    if "release" in core.commands(refresh=refresh):
        code, out, err = core.run_studio("release", "-h", timeout=30)
        if code == 0:
            m = re.search(r"\{([a-z0-9_,\-]+)\}", out)
            info = {"installed": True, "subcommands": m.group(1).split(",") if m else [], "stats_import": False}
            if "stats" in info["subcommands"]:
                c2, o2, e2 = core.run_studio("release", "stats", "-h", timeout=30)
                info["stats_import"] = c2 == 0 and "import" in o2
                info["stats_help"] = o2[:2000]
    _rel_cache.update(t=time.time(), v=info)
    return info


def publish_installed():
    return "publish" in core.commands()


# ---------------------------------------------------------------------------------------------- queue
_q_cache = {"t": 0, "items": None, "err": None}
_q_lock = threading.Lock()


def queue_items(refresh=False):
    with _q_lock:
        if not refresh and _q_cache["items"] is not None and time.time() - _q_cache["t"] < 3:
            return _q_cache["items"], _q_cache["err"]
    items, err = [], None
    if publish_installed():
        code, out, e = run("publish", "queue", "list", "--json", timeout=30)
        data = _last_json(out) if code == 0 else None
        if isinstance(data, list):
            items = [_q_view(i) for i in data if isinstance(i, dict)]
        else:
            err = (e or out).strip()[-300:] or "publish queue list failed"
    else:
        err = "studio publish is not installed"
    with _q_lock:
        _q_cache.update(t=time.time(), items=items, err=err)
    return items, err


def _q_view(i):
    """Only the fields the UI needs (paths reduced to names; no session URIs)."""
    proj = Path(str(i.get("project") or "")).name
    meta = i.get("meta") if isinstance(i.get("meta"), dict) else {}
    return {"id": str(i.get("id", ""))[:16], "platform": str(i.get("platform", "")), "project": proj,
            "state": str(i.get("state", "")), "privacy": i.get("privacy"), "when": i.get("when"),
            "publish_at": i.get("publish_at"), "attempts": i.get("attempts") or 0, "last_error": _s(i.get("last_error"), 400),
            "open_url": i.get("open_url") if isinstance(i.get("open_url"), str) and i["open_url"].startswith("https://") else None,
            "remote_url": i.get("remote_url") if isinstance(i.get("remote_url"), str) and i["remote_url"].startswith("https://") else None,
            "pack": Path(str(i.get("pack"))).name if i.get("pack") else None, "created": i.get("created"),
            "uploaded_at": i.get("uploaded_at"), "handed_at": i.get("handed_at"), "next_try": i.get("next_try"),
            "title": _s(meta.get("title") or (meta.get("caption") or "").split("\n")[0], 120),
            "video": Path(str(i.get("video") or "")).name}


def _s(v, n):
    return str(v)[:n] if v not in (None, "") else None


def _prefs_publish():
    """Read-only view of prefs.json `publish` (the app never writes these keys)."""
    p = (core.read_json(core.PREFS, {}) or {}).get("publish")
    return p if isinstance(p, dict) else {}


def caps():
    c = _prefs_publish().get("daily_cap", 3)
    out = {}
    for p in PLAT:
        v = c.get(p, c.get("default", 3)) if isinstance(c, dict) else c
        try:
            out[p] = max(0, int(v))
        except (TypeError, ValueError):
            out[p] = 3
    return out


def slots():
    s = _prefs_publish().get("slots") or ["09:00", "13:00", "18:00"]
    out = sorted({f"{int(m.group(1)):02d}:{m.group(2)}" for x in s if isinstance(x, str)
                  for m in [re.match(r"^(\d{1,2}):(\d{2})$", x)] if m and int(m.group(1)) < 24 and int(m.group(2)) < 60})
    return out or ["09:00", "13:00", "18:00"]


_st_cache = {"t": 0, "v": None}


def status(refresh=False):
    """`studio publish status`, parsed. The secrets-dir line and connection dates are dropped."""
    if not refresh and _st_cache["v"] is not None and time.time() - _st_cache["t"] < 10:
        return _st_cache["v"]
    res = {"ok": False, "connections": {}, "unattended": None, "default_privacy": None, "today": {}}
    if publish_installed():
        code, out, err = run("publish", "status", timeout=30)
        res["ok"] = code == 0
        if code != 0:
            res["error"] = (err or out).strip()[-300:]
        for line in out.splitlines():
            m = re.match(r"^\s{2}([a-z]+)\s+(.*)$", line)
            if m and m.group(1) in PLAT and not re.match(r"^[a-z]+=", m.group(2)):
                p, rest = m.group(1), m.group(2)
                if rest.startswith("connected"):
                    res["connections"][p] = {"state": "connected", "note": "connected"}
                elif rest.startswith("PROBLEM"):
                    res["connections"][p] = {"state": "problem", "note": re.sub(r"(/Users|~)/\S*\.secrets\S*", "<secrets>", rest)[:300]}
                elif rest.startswith("not connected"):
                    res["connections"][p] = {"state": "not-connected", "note": "not connected"}
                else:
                    why = re.match(r"pack \+ manual post \((.*)\)$", rest)
                    res["connections"][p] = {"state": "manual", "note": why.group(1) if why else rest[:300]}
            m = re.match(r"^\s{2}([a-z]+)\s+.*today (\d+)/(\d+)", line)
            if m and m.group(1) in PLAT:
                res["today"][m.group(1)] = {"posted": int(m.group(2)), "cap": int(m.group(3))}
            m = re.match(r"^Default privacy: (\w+)\s+unattended: (\w+)", line)
            if m:
                res["default_privacy"], res["unattended"] = m.group(1), m.group(2) == "ON"
    _st_cache.update(t=time.time(), v=res)
    return res


# ---------------------------------------------------------------------------------------------- release data
def _release_dir(pd):
    d = pd / "release"
    if d.is_symlink():
        raise core.PathError("release folder is a symlink")
    return d


REL_CODE = {"youtube": "yt", "tiktok": "tiktok", "instagram": "ig", "facebook": "fb", "x": "x"}  # release.py platform keys
MAX_REL_JSON = 8 * 1024 * 1024


def _rel_file(pd, rel, max_bytes=MAX_REL_JSON):
    """A file inside the project (no symlinks, size-limited) or None."""
    if not isinstance(rel, str) or not rel or rel.startswith("/") or "\x00" in rel:
        return None
    try:
        f = core.inside(pd, rel)
    except core.PathError:
        return None
    try:
        if Path(pd, rel).is_symlink() or not f.is_file() or f.stat().st_size > max_bytes:
            return None
    except OSError:
        return None
    return f


def _read_release_files(pd):
    """What `studio release prepare/check` left in <project>/release (schema 1, see engine/ext/release.py)."""
    d = _release_dir(pd)
    out = {"variants": {}, "checks": None, "carousel": [], "covers": [], "thread": None, "files": [], "prepared_at": None,
           "limits": {}}
    if not d.is_dir():
        return out
    rel = core.read_json(_rel_file(pd, "release/release.json"), None) if _rel_file(pd, "release/release.json") else None
    if isinstance(rel, dict):
        out["files"].append("release.json")
        out["prepared_at"] = _s(rel.get("prepared_at"), 40)
        for k, v in (rel.get("platforms") or {}).items() if isinstance(rel.get("platforms"), dict) else []:
            pid = ALIASES.get(str(k).lower(), str(k).lower())
            if pid in PLAT and isinstance(v, dict):
                out["variants"][pid] = v
                lim = v.get("limits") if isinstance(v.get("limits"), dict) else {}
                vid = v.get("video") if isinstance(v.get("video"), dict) else {}
                out["limits"][pid] = {"caption": lim.get("caption") if isinstance(lim.get("caption"), int) else None,
                                      "title": lim.get("title") if isinstance(lim.get("title"), int) else None,
                                      "hashtags_hint": _s(lim.get("hashtags"), 20),
                                      "video": {"file": _s(vid.get("file"), 300), "status": _s(vid.get("status"), 20),
                                                "duration": vid.get("duration") if isinstance(vid.get("duration"), (int, float)) else None,
                                                "notes": [_s(n, 400) for n in (vid.get("notes") or [])[:8] if isinstance(n, str)],
                                                "payable": vid.get("payable") if isinstance(vid.get("payable"), bool) else None},
                                      "disclosure_how": _s(v.get("disclosure_how"), 200),
                                      "search_phrases": [_s(x, 120) for x in (v.get("search_phrases") or [])[:10] if isinstance(x, str)]}
        cov = rel.get("cover") if isinstance(rel.get("cover"), dict) else {}
        for lab, path in (cov.get("files") or {}).items() if isinstance(cov.get("files"), dict) else []:
            out["covers"].append({"path": path, "label": f"cover {lab}"})
        car = rel.get("carousel") if isinstance(rel.get("carousel"), dict) else {}
        out["carousel"] = [{"image": x.get("file"), "text": x.get("line")} for x in (car.get("slides") or []) if isinstance(x, dict)][:12]
        tf = _rel_file(pd, rel.get("thread"), 256 * 1024)
        if tf:
            posts = [p.strip() for p in re.split(r"\n\s*\n", tf.read_text(errors="replace")) if p.strip()]
            out["thread"] = [re.sub(r"^\d+/\d+\s+", "", p) for p in posts][:25]
    cf = _rel_file(pd, "release/check.json")
    if cf:
        out["files"].append("check.json")
        out["checks"] = core.read_json(cf, None)
    return out


def _publish_meta(slug):
    f = core.HOME / "publish" / "meta" / f"{slug}.json"
    if f.is_file() and not f.is_symlink() and f.stat().st_size < 4 * 1024 * 1024:
        m = core.read_json(f, None)
        return m if isinstance(m, dict) else None
    return None


def _str(v, n=20000):
    return v.replace("\x00", "")[:n] if isinstance(v, str) else None


def _tags(v):
    if isinstance(v, str):
        v = re.findall(r"#?([^\s#,]+)", v)
    return [str(t).lstrip("#")[:60] for t in v if str(t).strip("# ")][:60] if isinstance(v, list) else []


def normalize_variant(p, v):
    """Map a variant from release.py or publish meta onto the fields the editor shows."""
    if not isinstance(v, dict):
        return {}
    cap = v.get("caption") if isinstance(v.get("caption"), str) else v.get("description") if isinstance(v.get("description"), str) else v.get("text")
    tags = v.get("hashtags") if v.get("hashtags") is not None else v.get("tags")
    out = {"title": _str(v.get("title"), 500), "caption": _str(cap), "hashtags": _tags(tags or []),
           "first_comment": _str(v.get("first_comment") or v.get("pinned_comment") or v.get("comment"), 5000),
           "thread": [_str(x if isinstance(x, str) else (x or {}).get("text"), 2000) for x in v.get("thread")][:40]
           if isinstance(v.get("thread"), list) else None,
           "cover": _str(v.get("cover") if isinstance(v.get("cover"), str) else (v.get("cover") or {}).get("path") if isinstance(v.get("cover"), dict) else None, 400)}
    res = {k: x for k, x in out.items() if x not in (None, [], "")} | {"hashtags": out["hashtags"]}
    capt = res.get("caption") or ""
    res["tags_embedded"] = bool(out["hashtags"]) and all(("#" + t).lower() in capt.lower() for t in out["hashtags"])
    return res


def project_summary(pd, running=()):
    s = library.summary(pd, running)
    spec = core.read_json(pd / "video.json", {}) or {}
    d = spec.get("director") if isinstance(spec.get("director"), dict) else {}
    st = d.get("short_preset") or library.get_meta(pd.name).get("style")
    s["series"] = shorts._project_series(pd, spec)
    s["style"] = st if isinstance(st, str) else None
    return s


def platform_states(slug, rel, meta, edits, items, checks):
    """Status chip per platform: uploaded > needs you > queued > failed > checks failing > prepared > not prepared."""
    out = {}
    fails = checks_failing(checks)
    prepared = lambda p: p in rel["variants"] or bool(meta and p in meta) or p in (edits.get("platforms") or {})  # noqa: E731
    for p in PLAT:
        its = [i for i in items if i["project"] == slug and i["platform"] == p]
        pick = lambda st: next((i for i in sorted(its, key=lambda x: x.get("created") or "", reverse=True) if i["state"] == st), None)  # noqa: E731
        up, nu, qd, ul, fl = pick("uploaded"), pick("needs-user"), pick("queued"), pick("uploading"), pick("failed")
        if up:
            out[p] = {"state": "uploaded", "url": up.get("remote_url"), "id": up["id"]}
        elif nu:
            out[p] = {"state": "needs-you", "id": nu["id"], "detail": nu.get("last_error"), "url": nu.get("open_url")}
        elif ul:
            out[p] = {"state": "uploading", "id": ul["id"]}
        elif qd:
            out[p] = {"state": "queued", "when": qd.get("when"), "id": qd["id"]}
        elif fl:
            out[p] = {"state": "failed", "id": fl["id"], "detail": fl.get("last_error")}
        elif p in fails or ("*" in fails and prepared(p)):
            out[p] = {"state": "checks-failing", "detail": fails.get(p) or fails.get("*")}
        elif prepared(p):
            out[p] = {"state": "prepared"}
        else:
            out[p] = {"state": "not-prepared"}
    return out


def board(running=()):
    items, qerr = queue_items()
    out = []
    for pd in sorted(core.PROJECTS.iterdir()):
        if not pd.is_dir() or pd.is_symlink() or pd.name.startswith("."):
            continue
        try:
            if not library._final(pd):
                continue
            s = project_summary(pd, running)
            if s["status"] != "ready":
                continue
            rel = _read_release_files(pd)
            edits = read_edits(pd)
            checks = normalize_checks(rel["checks"] or _cached_checks(pd.name))
            s["platforms"] = platform_states(pd.name, rel, _publish_meta(pd.name), edits, items, checks)
            s["checked"] = bool(checks["items"])
            out.append({k: s.get(k) for k in ("slug", "title", "mode", "format", "series", "style", "duration", "thumb", "video", "mtime", "platforms", "checked")})
        except (OSError, core.PathError):
            continue
    out.sort(key=lambda x: x.get("mtime") or 0, reverse=True)
    return {"projects": out, "queue_error": qerr, "release": release_info(), "platforms": PLATFORMS}


# ---------------------------------------------------------------------------------------------- checks
CHECK_CACHE = core.CACHE / "release-checks"


def _cached_checks(slug):
    f = CHECK_CACHE / f"{slug}.json"
    return core.read_json(f, None) if f.is_file() else None


def normalize_checks(data):
    """→ {"items": [{name, status pass|warn|fail, value, limit, detail, platform}], "summary": {...}}."""
    rows = []

    def walk(x, plat=None, depth=0):
        if depth > 4:
            return
        if isinstance(x, list):
            for y in x[:400]:
                walk(y, plat, depth + 1)
        elif isinstance(x, dict):
            st = str(x.get("status") or x.get("result") or x.get("level") or x.get("verdict") or "").lower()
            if st in ("pass", "ok", "passed", "warn", "warning", "fail", "failed", "error", "skip", "skipped", "info"):
                st = {"ok": "pass", "passed": "pass", "warning": "warn", "failed": "fail", "error": "fail", "skipped": "skip"}.get(st, st)
                p = x.get("platform") or plat
                m = re.search(r"_(yt|tiktok|ig|fb|x|youtube|instagram|facebook)$", str(x.get("id") or ""))
                if not p and m:
                    p = m.group(1)
                val = x.get("value", x.get("measured", x.get("actual")))
                rows.append({"name": _s(x.get("name") or x.get("label") or x.get("id") or x.get("check"), 160) or "check",
                             "status": st, "value": _s(_fmt_val(val), 200),
                             "limit": _s(x.get("limit", x.get("threshold", x.get("target"))), 120),
                             "unit": _s(x.get("unit"), 20), "detail": _s(x.get("detail") or x.get("message") or x.get("why") or x.get("note"), 600),
                             "platform": ALIASES.get(str(p).lower(), str(p).lower()) if p else None})
                return
            for k, v in x.items():
                kk = ALIASES.get(str(k).lower(), str(k).lower())
                walk(v, kk if kk in PLAT else plat, depth + 1)
    if data is not None:
        walk(data.get("checks") if isinstance(data, dict) and "checks" in data else data)
    summ = {s: sum(1 for r in rows if r["status"] == s) for s in ("pass", "warn", "fail")}
    when = data.get("checked_at") or data.get("created") if isinstance(data, dict) else None
    return {"items": rows, "summary": summ, "checked_at": _s(when, 40)}


def _fmt_val(v):
    if isinstance(v, dict):
        return " · ".join(f"{k.replace('_', ' ')} {_fmt_val(x)}" for k, x in list(v.items())[:6])
    if isinstance(v, list):
        return ", ".join(_fmt_val(x) for x in v[:8])
    if v is None:
        return "—"
    if isinstance(v, bool):
        return "yes" if v else "no"
    if isinstance(v, float):
        return f"{v:.3g}" if abs(v) < 1000 else f"{v:.0f}"
    return v


def checks_failing(checks):
    out = {}
    for r in checks["items"]:
        if r["status"] == "fail":
            out.setdefault(r["platform"] or "*", r["name"])
    return out


# ---------------------------------------------------------------------------------------------- edits
def read_edits(pd):
    d = core.read_json(pd / EDITS, {}) if (pd / EDITS).is_file() and not (pd / EDITS).is_symlink() else {}
    return d if isinstance(d, dict) else {}


def utf16_len(s):
    return len(s.encode("utf-16-le")) // 2


def _clean_text(s, n, utf16=False):
    s = str(s).replace("\r\n", "\n").replace("\x00", "")
    s = re.sub(r"[\x01-\x08\x0b\x0c\x0e-\x1f\x7f]", "", s)
    if utf16 and utf16_len(s) > n:  # TikTok counts UTF-16 units
        out = s[:n]
        while utf16_len(out) > n:
            out = out[:-1]
        return out, True
    return s[:n], len(s) > n


def validate_edit(pd, platform, field, value):
    """→ (stored value, capped?). Raises Bad(400) on anything malformed."""
    p = PLAT[norm_platform(platform)]
    lim = p["limits"]
    if field not in FIELDS:
        raise Bad(400, "unknown field")
    if field == "title" and "title" not in lim:
        raise Bad(400, f"{p['label']} has no title field")
    if field == "first_comment" and "first_comment" not in lim:
        raise Bad(400, f"{p['label']} has no first comment")
    if field == "thread" and p["id"] != "x":
        raise Bad(400, "threads are for X only")
    if value is None:
        return None, False
    if field in ("title", "caption", "first_comment"):
        if not isinstance(value, str):
            raise Bad(400, "expected text")
        v, capped = _clean_text(value, lim["title" if field == "title" else field], utf16=bool(lim.get("utf16")) and field == "caption")
        if field == "title":
            v = re.sub(r"\s+", " ", v)
        if p["id"] == "youtube" and field in ("title", "caption") and re.search(r"[<>]", v):
            raise Bad(400, "YouTube does not allow < or > in titles or descriptions")
        return v, capped
    if field == "hashtags":
        if isinstance(value, str):
            value = re.findall(r"[^\s,]+", value)
        if not isinstance(value, list):
            raise Bad(400, "expected a list of hashtags")
        tags = []
        for t in value:
            t = str(t).strip().lstrip("#")
            if not t:
                continue
            if not TAG_RE.match(t):
                raise Bad(400, f"bad hashtag: {t[:40]}")
            if t not in tags:
                tags.append(t)
        mx = lim.get("hashtags", 30)
        capped = len(tags) > mx
        tags = tags[:mx]
        if p["id"] == "youtube":  # tags_total, counted like publish.py: commas between, quotes around tags with spaces
            keep, total = [], 0
            for t in tags:
                add = len(t) + (1 if keep else 0)
                if total + add > lim["tags_total"]:
                    capped = True
                    break
                keep.append(t); total += add
            tags = keep
        return tags, capped
    if field == "thread":
        if not isinstance(value, list):
            raise Bad(400, "expected a list of posts")
        posts, capped = [], len(value) > lim["thread_posts"]
        for x in value[:lim["thread_posts"]]:
            if not isinstance(x, str):
                raise Bad(400, "expected text posts")
            v, c = _clean_text(x, lim["thread_post"])
            capped |= c
            if v.strip():
                posts.append(v)
        return posts, capped
    if field == "cover":
        if not isinstance(value, str) or len(value) > 400 or value.startswith("/") or "\\" in value or "\x00" in value:
            raise Bad(400, "bad cover path")
        try:
            f = core.inside(pd, value)
        except core.PathError:
            raise Bad(400, "the cover must be an image inside the project")
        if f.suffix.lower() not in IMG_EXT or not f.is_file():
            raise Bad(400, "the cover must be an existing png/jpg/webp in the project")
        return "/".join(f.relative_to(pd.resolve()).parts), False
    raise Bad(400, "unknown field")


_edit_lock = threading.Lock()


def save_edit(pd, platform, field, value):
    platform = norm_platform(platform)
    v, capped = validate_edit(pd, platform, field, value)
    with _edit_lock:
        d = _release_dir(pd)
        d.mkdir(exist_ok=True)
        core.inside(pd, EDITS)
        cur = read_edits(pd)
        plats = cur.get("platforms") if isinstance(cur.get("platforms"), dict) else {}
        cur["platforms"] = plats
        e = plats.get(platform) if isinstance(plats.get(platform), dict) else {}
        if v is None:
            e.pop(field, None)
        else:
            e[field] = v
        plats[platform] = e
        if not e:
            plats.pop(platform)
        cur["updated"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        cur["note"] = "Edits made in the Studio app; they override the prepared variant for these fields."
        core.write_json(pd / EDITS, cur)
        applied = _apply_release(pd, platform, field, v) if v is not None else []
    return {"platform": platform, "field": field, "value": v, "capped": capped, "applied_to": applied}


def _write_json_safe(pd, rel, obj):
    f = pd / rel
    if f.is_symlink() or f.parent.is_symlink():
        return False
    core.inside(pd, rel)
    core.write_json(f, obj)
    return True


def _apply_release(pd, platform, field, v):
    """Carry an edit into the files `studio release` wrote, so `release check` and its publish_meta see it.
    The overlay in release/edits.json stays the record (a later `release prepare` rewrites these files)."""
    code = REL_CODE.get(platform)
    done = []
    if not code:
        return done
    if field == "thread":
        if platform == "x" and _rel_file(pd, "release/thread.txt"):
            n = len(v)
            txt = "\n\n".join(f"{i + 1}/{n} {p}" for i, p in enumerate(v)) + "\n"
            (pd / "release" / "thread.txt").write_text(txt)
            done.append("release/thread.txt")
        return done
    if field not in ("title", "caption", "hashtags", "first_comment"):
        return done

    def patch(x):
        if not isinstance(x, dict):
            return False
        x[field] = v
        if field == "hashtags" and code == "yt":
            x["tags"] = v
        if field in ("caption", "title") and isinstance(x.get("lengths"), dict):
            x["lengths"][field] = (utf16_len if code == "tiktok" else len)(v or "")
        return True
    relf = _rel_file(pd, "release/release.json")
    if relf:
        rel = core.read_json(relf, None)
        if isinstance(rel, dict) and isinstance(rel.get("platforms"), dict) and patch(rel["platforms"].get(code)):
            if _write_json_safe(pd, "release/release.json", rel):
                done.append("release/release.json")
    tf = _rel_file(pd, f"release/{code}/text.json")
    if tf:
        t = core.read_json(tf, None)
        if patch(t) and _write_json_safe(pd, f"release/{code}/text.json", t):
            done.append(f"release/{code}/text.json")
    mf = _rel_file(pd, "release/publish_meta.json")
    if mf:
        m = core.read_json(mf, None)
        e = m.get(platform) if isinstance(m, dict) else None
        if isinstance(e, dict):
            key = {"caption": "description" if code == "yt" else "caption", "first_comment": "pinned_comment",
                   "hashtags": "tags" if code == "yt" else None, "title": "title" if code == "yt" else None}[field]
            if key:
                e[key] = v
                if _write_json_safe(pd, "release/publish_meta.json", m):
                    done.append("release/publish_meta.json")
    return done


# ---------------------------------------------------------------------------------------------- detail
def detail(slug, running=()):
    pd = core.project_path(slug)
    s = project_summary(pd, running)
    if not library._final(pd):
        raise Bad(409, "this project has no finished video yet")
    rel = _read_release_files(pd)
    meta = _publish_meta(slug) or {}
    edits = read_edits(pd)
    items, qerr = queue_items()
    checks = normalize_checks(rel["checks"] or _cached_checks(slug))
    plats = {}
    for p in PLATFORMS:
        pid = p["id"]
        src = "release" if pid in rel["variants"] else "publish meta" if pid in meta else None
        base = normalize_variant(pid, rel["variants"].get(pid) or meta.get(pid) or {})
        ed = (edits.get("platforms") or {}).get(pid) or {}
        merged = dict(base)
        for k, v in ed.items():
            if k in FIELDS:
                merged[k] = v
        if pid == "x" and not merged.get("thread") and rel["thread"]:
            merged["thread"] = [x if isinstance(x, str) else (x or {}).get("text", "") for x in rel["thread"]][:40]
        plats[pid] = {"variant": merged, "source": src, "edited": sorted(k for k in ed if k in FIELDS),
                      "release": rel["limits"].get(pid),
                      "checks": [r for r in checks["items"] if r["platform"] in (pid, None)]}
    states = platform_states(slug, rel, meta, edits, items, checks)
    # cover candidates: release covers, final thumbnail, QA stills (all inside the project)
    covers = []
    for c in rel["covers"][:24]:
        path = c if isinstance(c, str) else (c or {}).get("path") if isinstance(c, dict) else None
        if isinstance(path, str):
            try:
                f = core.inside(pd, path)
            except core.PathError:
                continue
            if f.is_file() and f.suffix.lower() in IMG_EXT:
                covers.append(_img(pd, f, (c.get("label") if isinstance(c, dict) else None) or "prepared"))
                covers[-1]["prepared"] = True
    fin = library._final(pd)
    th = fin.with_name(fin.stem + "-thumbnail.png") if fin else None
    if th and th.is_file():
        covers.append(_img(pd, th, "thumbnail"))
    for f in sorted((pd / "release").glob("cover*.*"))[:12] if (pd / "release").is_dir() else []:
        if f.suffix.lower() in IMG_EXT and not f.is_symlink() and not any(c["path"] == _relp(pd, f) for c in covers):
            covers.append(_img(pd, f, f.stem))
    if (pd / "qa").is_dir():
        for f in sorted((pd / "qa").glob("final_[0-9]*.jpg"))[:12]:
            covers.append(_img(pd, f, f.stem.replace("final_", "still ")))
    carousel = []
    for c in rel["carousel"][:12]:
        path = c if isinstance(c, str) else (c or {}).get("image") or (c or {}).get("path") if isinstance(c, (str, dict)) else None
        text = (c or {}).get("text") if isinstance(c, dict) else None
        url = None
        if isinstance(path, str):
            try:
                f = core.inside(pd, path)
                url = library._rel(pd, f) if f.is_file() and f.suffix.lower() in IMG_EXT else None
            except core.PathError:
                url = None
        carousel.append({"image": url, "text": _s(text, 600)})
    pack = core.HOME / "publish" / "packs" / slug
    return {"slug": slug, "title": s["title"], "mode": s["mode"], "format": s["format"], "duration": s["duration"],
            "video": s["video"], "thumb": s["thumb"], "series": s["series"], "style": s["style"],
            "platforms": plats, "states": states, "checks": checks, "covers": covers, "carousel": carousel,
            "queue": [i for i in items if i["project"] == slug], "queue_error": qerr,
            "pack_exists": pack.is_dir() and not pack.is_symlink(), "release_files": rel["files"],
            "release": release_info(), "has_publish_meta": bool(meta), "edits_file": f"{slug}/{EDITS}"}


def _relp(pd, f):
    return "/".join(Path(f).resolve().relative_to(pd.resolve()).parts)


def _img(pd, f, label):
    f = Path(f).resolve()
    return {"path": _relp(pd, f), "url": library._rel(pd.resolve(), f), "label": label}


# ---------------------------------------------------------------------------------------------- calendar
def week(start=None):
    items, err = queue_items()
    today = datetime.now().astimezone().date()
    if start:
        try:
            d0 = datetime.strptime(start, "%Y-%m-%d").date()
        except ValueError:
            raise Bad(400, "start looks like 2026-12-07")
    else:
        d0 = today - timedelta(days=today.weekday())
    days = [(d0 + timedelta(days=i)) for i in range(7)]
    cal = {}

    def day_of(s):
        try:
            return datetime.fromisoformat(str(s).replace("Z", "+00:00")).astimezone()
        except ValueError:
            return None
    placed = []
    for it in items:
        t = day_of(it.get("when")) or day_of(it.get("uploaded_at")) or day_of(it.get("handed_at"))
        if t is None and it["state"] == "queued":
            placed.append(dict(it, slot=None, day=None))
            continue
        if t is None:
            continue
        placed.append(dict(it, day=t.date().isoformat(), slot=t.strftime("%H:%M")))
    for d in days:
        ds = d.isoformat()
        cal[ds] = {p: sum(1 for i in placed if i["day"] == ds and i["platform"] == p and i["state"] != "failed") for p in PLAT}
    return {"days": [d.isoformat() for d in days], "today": today.isoformat(), "slots": slots(), "caps": caps(),
            "counts": cal, "items": placed, "error": err, "tz": datetime.now().astimezone().strftime("%Z %z")}


# ---------------------------------------------------------------------------------------------- operations
class Ops:
    """Release operations (prepare / check / queue add) run one at a time in a background thread with a log."""

    def __init__(self):
        self.ops = {}
        self.lock = threading.Lock()
        self.q = []
        self.cv = threading.Condition(self.lock)
        threading.Thread(target=self._loop, daemon=True, name="release-ops").start()

    def start(self, kind, title, steps):
        oid = time.strftime("%H%M%S-") + uuid.uuid4().hex[:6]
        op = {"id": oid, "kind": kind, "title": title, "status": "queued", "created": time.time(), "ended": None,
              "steps": [{"label": lab, "args": list(args), "timeout": to, "project": proj, "status": "queued", "code": None,
                         "output": "", "json": None} for lab, args, to, proj in steps]}
        for st in op["steps"]:
            core.check_engine_args(st["args"])   # refuse before anything is queued
        with self.cv:
            self.ops[oid] = op
            self.q.append(oid)
            for k in sorted(self.ops)[:-60]:
                if self.ops[k]["status"] in ("done", "failed"):
                    self.ops.pop(k, None)
            self.cv.notify()
        return self.view(oid)

    def view(self, oid):
        with self.lock:
            op = self.ops.get(oid)
            if not op:
                return None
            return {**{k: op[k] for k in ("id", "kind", "title", "status", "created", "ended")},
                    "steps": [{k: s[k] for k in ("label", "status", "code", "project")} | {"output": s["output"][-4000:]} for s in op["steps"]]}

    def _loop(self):
        while True:
            with self.cv:
                while not self.q:
                    self.cv.wait()
                oid = self.q.pop(0)
                op = self.ops.get(oid)
                if not op:
                    continue
                op["status"] = "running"
            for st in op["steps"]:
                st["status"] = "running"
                try:
                    code, out, err = run(*st["args"], timeout=st["timeout"])
                except core.Refused as e:
                    code, out, err = 126, "", str(e)
                except Exception as e:  # noqa
                    code, out, err = 1, "", f"{type(e).__name__}: {e}"[:300]
                st.update(code=code, output=_tidy(out + ("\n" + err if err.strip() else "")), status="done" if code == 0 else "failed",
                          json=_last_json(out) if "--json" in st["args"] else None)
                if op["kind"] == "check" and st["json"] is not None and st["project"]:
                    try:
                        CHECK_CACHE.mkdir(parents=True, exist_ok=True)
                        core.write_json(CHECK_CACHE / f"{st['project']}.json", st["json"] if isinstance(st["json"], dict)
                                        else {"checks": st["json"], "checked_at": time.strftime("%Y-%m-%dT%H:%M:%S")})
                    except OSError:
                        pass
            with self.lock:
                op["status"] = "done" if all(s["status"] == "done" for s in op["steps"]) else "failed"
                op["ended"] = time.time()
            with _q_lock:
                _q_cache["t"] = 0
            _st_cache["t"] = 0


def _tidy(s):
    s = re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", s or "")
    return re.sub(r"(?m)^.*\.secrets.*$", "[line about the secrets folder hidden]", s)[-20000:]


def plan_steps(kind, projects, platforms=None, when=None):
    """Validated argv steps for a multi-select action."""
    if not isinstance(projects, list) or not projects or len(projects) > 50:
        raise Bad(400, "pick 1 to 50 projects")
    slugs = []
    for s in projects:
        pd = core.project_path(s)   # 400/404 via PathError for bad names
        if not library._final(pd):
            raise Bad(409, f"{s[:60]} has no finished video")
        slugs.append(pd.name)
    plats = [norm_platform(p) for p in (platforms or [])][:len(PLAT)]
    plats = list(dict.fromkeys(plats))
    info = release_info()
    steps = []
    if kind in ("prepare", "check"):
        if not info["installed"] or kind not in info["subcommands"]:
            raise Bad(409, f"`studio release {kind}` is not installed yet")
        for s in slugs:
            args = ["release", kind, s]
            rp = [REL_CODE[p] for p in plats if p in REL_CODE]
            if plats and not rp:
                raise Bad(400, "studio release covers YouTube, TikTok, Instagram, Facebook and X")
            if rp:
                args += ["--platforms", ",".join(rp)]
            args.append("--json")
            steps.append((f"{kind} {s}", args, 900 if kind == "prepare" else 600, s))
    elif kind == "queue":
        if not publish_installed():
            raise Bad(409, "`studio publish` is not installed")
        if not plats:
            raise Bad(400, "pick at least one platform")
        if when is not None and when != "next-slot" and not WHEN_RE.match(str(when)):
            raise Bad(400, "when must be next-slot or an ISO time like 2026-12-08T13:00")
        for s in slugs:
            args = ["publish", "queue", "add", s, "--platforms", ",".join(plats)]
            if when:
                args += ["--when", when]
            steps.append((f"queue {s} → {', '.join(plats)}", args, 600, s))
    else:
        raise Bad(404, "unknown action")
    return steps


def queue_action(qid, action, url=None):
    if not QID_RE.match(str(qid or "")):
        raise Bad(400, "bad queue item id")
    if action not in ("remove", "retry", "done"):
        raise Bad(404, "unknown action")
    args = ["publish", "queue", action, qid]
    if action == "done" and url:
        if not re.match(r"^https://[^\s\"'<>]{4,500}$", str(url)):
            raise Bad(400, "the post URL must start with https://")
        args += ["--url", url]
    code, out, err = run(*args, timeout=60)
    with _q_lock:
        _q_cache["t"] = 0
    _st_cache["t"] = 0
    if code != 0:
        raise Bad(409, _tidy(err or out).strip()[-300:] or f"publish queue {action} failed")
    return {"ok": True, "output": _tidy(out).strip()[-1000:]}


def dry_run():
    if not publish_installed():
        raise Bad(409, "`studio publish` is not installed")
    code, out, err = run("publish", "run", "--dry-run", timeout=120)
    lines = [ln for ln in _tidy(out + "\n" + err).splitlines() if ln.strip()]
    return {"ok": code == 0, "output": "\n".join(lines[-200:])}


def ensure_pack(slug):
    pd = core.project_path(slug)
    pack = core.HOME / "publish" / "packs" / pd.name
    if not pack.is_dir():
        code, out, err = run("publish", "pack", pd.name, timeout=600)
        if code != 0:
            raise Bad(409, _tidy(err or out).strip()[-300:] or "publish pack failed")
    if pack.is_symlink() or not pack.is_dir():
        raise Bad(409, "no pack folder")
    return pack


# ---------------------------------------------------------------------------------------------- stats
MAX_STATS = 1024 * 1024


def stats_report():
    info = release_info()
    if not info["installed"] or "stats" not in info["subcommands"]:
        return {"installed": False}
    args = ["release", "stats", "--json"]
    if "report" in (info.get("stats_help") or ""):
        args = ["release", "stats", "report", "--json"]
    code, out, err = run(*args, timeout=120)
    data = _last_json(out)
    if code != 0 or data is None:
        return {"installed": True, "error": _tidy(err or out).strip()[-300:] or "release stats failed"}
    groups = []
    for dim, vals in (data.get("groups") or {}).items() if isinstance(data.get("groups"), dict) else []:
        rows = []
        for val, m in (vals or {}).items() if isinstance(vals, dict) else []:
            if isinstance(m, dict):
                rows.append({"value": _s(val, 120), **{k: (x if isinstance(x, (int, float, bool)) or x is None else _s(x, 80))
                                                         for k, x in list(m.items())[:12]}})
        rows.sort(key=lambda r: -(r.get("n") or 0))
        groups.append({"dimension": _s(dim, 60), "rows": rows[:80]})
    lessons = []
    for l in (data.get("lessons") or [])[:60]:
        if isinstance(l, dict) and isinstance(l.get("text"), str):
            lessons.append({"text": l["text"][:1000], "dimension": _s(l.get("dimension"), 60), "better": _s(l.get("better"), 120),
                            "worse": _s(l.get("worse"), 120), "tentative": bool(l.get("tentative")),
                            "n": l.get("n") if isinstance(l.get("n"), int) else None})
        elif isinstance(l, str):
            lessons.append({"text": l[:1000]})
    return {"installed": True, "total": data.get("total") if isinstance(data.get("total"), int) else None,
            "groups": groups, "lessons": lessons}


def stats_import(text, fmt):
    info = release_info()
    if not info["installed"] or not info["stats_import"]:
        raise Bad(409, "`studio release stats import` is not installed yet")
    if not isinstance(text, str) or not text.strip():
        raise Bad(400, "paste some numbers or a CSV first")
    if len(text.encode()) > MAX_STATS:
        raise Bad(413, "that is more than 1 MB of stats")
    if fmt not in ("csv", "paste", "json"):
        raise Bad(400, "bad format")
    d = core.CACHE / "stats-import"
    d.mkdir(parents=True, exist_ok=True)
    f = d / f"{time.strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:6]}.{'json' if fmt == 'json' else 'csv' if fmt == 'csv' else 'txt'}"
    f.write_text(text.replace("\x00", ""))
    args = ["release", "stats", "import", str(f), "--json"]
    code, out, err = run(*args, timeout=120)
    if code != 0:
        raise Bad(409, _tidy(err or out).strip()[-400:] or "release stats import failed")
    j = _last_json(out)
    return {"ok": True, "imported": j.get("imported") if isinstance(j, dict) else None, "output": _tidy(out).strip()[-3000:]}
