"""Project library: listing, details, chapters, downloads, trash, disk use and cleanup."""
import json, os, re, shutil, subprocess, threading, time, zipfile
from pathlib import Path

from . import core

META = core.APPDATA / "project_meta.json"   # slug -> {mode, job, created_by_app}
PROBE = core.CACHE / "ffprobe.json"
_lock = threading.Lock()


def set_meta(slug, **kw):
    with _lock:
        m = core.read_json(META, {}) or {}
        m[slug] = {**m.get(slug, {}), **kw}
        core.write_json(META, m)


def get_meta(slug):
    return (core.read_json(META, {}) or {}).get(slug, {})


def duration(f):
    f = Path(f)
    try:
        st = f.stat()
    except OSError:
        return None
    key = f"{f}|{st.st_mtime_ns}|{st.st_size}"
    with _lock:
        cache = core.read_json(PROBE, {}) or {}
        if key in cache:
            return cache[key]
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(f)],
                           capture_output=True, text=True, timeout=20)
        d = float(json.loads(r.stdout)["format"]["duration"])
    except Exception:
        d = None
    with _lock:
        cache = core.read_json(PROBE, {}) or {}
        cache = {k: v for k, v in cache.items() if not k.startswith(f"{f}|")}
        cache[key] = d
        core.write_json(PROBE, cache)
    return d


def _final(pd):
    outs = sorted((pd / "out").glob("*.mp4"), key=lambda p: p.stat().st_mtime) if (pd / "out").exists() else []
    return outs[-1] if outs else None


def _rel(pd, f):
    return f"/files/p/{pd.name}/" + "/".join(f.relative_to(pd).parts) if f else None


def mode_of(pd, spec, meta):
    m = meta.get("mode") or (spec or {}).get("mode") or ((spec or {}).get("studio") or {}).get("mode")
    if m in core.MODES:
        return m
    if (spec or {}).get("format") == "vertical":
        return "short"
    # projects made before modes were recorded: infer from the sources and the title
    title = str((spec or {}).get("title") or pd.name).lower()
    try:
        man = (pd / "sources" / "manifest.json").read_text(errors="ignore")[:40000].lower()
    except OSError:
        man = ""
    if "arxiv" in man or re.search(r"\bpaper\b|attention is all", title):
        return "paper"
    if re.search(r"\.(pptx|key|ppt)\b", man) or re.search(r"\bslides?\b|\bdeck\b", title):
        return "slides"
    if re.search(r"review|midterm|final|exam|lecture|cram|study guide", title):
        return "lecture"
    return "explainer"


def summary(pd, running=()):
    spec = core.read_json(pd / "video.json", {}) or {}
    meta = get_meta(pd.name)
    fin = _final(pd)
    thumb = None
    if fin:
        t = fin.with_name(fin.stem + "-thumbnail.png")
        thumb = t if t.exists() else None
    if not thumb:
        qa = pd / "qa"
        cands = sorted(qa.glob("final_[0-9]*.jpg")) + [qa / "scene01.png"] if qa.is_dir() else []
        for c in cands:
            if c.exists():
                thumb = c; break
    status = "rendering" if pd.name in running else ("ready" if fin else ("draft" if (pd / "video.json").exists() else "empty"))
    th = spec.get("theme")
    try:
        mtime = max((pd / x).stat().st_mtime for x in ("video.json", "out", ".") if (pd / x).exists())
    except ValueError:
        mtime = pd.stat().st_mtime
    return {"slug": pd.name, "title": spec.get("title") or pd.name, "mode": mode_of(pd, spec, meta),
            "format": spec.get("format", "landscape"), "theme": th.get("name") if isinstance(th, dict) else th,
            "status": status, "duration": duration(fin) if fin else None, "video": _rel(pd, fin),
            "thumb": _rel(pd, thumb), "mtime": mtime}


def is_empty_project(pd):
    """An empty/aborted folder (no video.json and nothing in out/): a skipped batch item, a run killed before its spec."""
    if (pd / "video.json").exists():
        return False
    o = pd / "out"
    try:
        return not (o.is_dir() and any(f.is_file() for f in o.iterdir()))
    except OSError:
        return True


def list_projects(running=()):
    out = []
    for pd in core.PROJECTS.iterdir():
        if pd.is_dir() and not pd.name.startswith(".") and (pd.name in running or not is_empty_project(pd)):
            try:
                out.append(summary(pd, running))
            except Exception as e:
                out.append({"slug": pd.name, "title": pd.name, "status": "error", "error": str(e), "mtime": 0, "mode": "explainer"})
    out.sort(key=lambda x: x.get("mtime") or 0, reverse=True)
    return out


TS_RE = re.compile(r"^\s*((?:\d+:)?\d{1,2}:\d{2})\s*[-–—]?\s*(.+?)\s*$")


def _secs(ts):
    s = 0
    for p in ts.split(":"):
        s = s * 60 + int(p)
    return s


def chapters(pd, spec):
    f = pd / "out" / "chapters.txt"
    if f.exists():
        out = []
        for line in f.read_text().splitlines():
            m = TS_RE.match(line)
            if m:
                out.append({"t": _secs(m.group(1)), "title": m.group(2)})
        if out:
            return out
    tl = core.read_json(pd / "timeline.json", {}) or {}
    scenes = tl.get("scenes") or []
    labels = []
    flat = spec.get("scenes")
    if scenes and any("chapter" in s for s in scenes):
        labels = [s.get("chapter") for s in scenes]
    elif isinstance(flat, list) and len(flat) == len(scenes):
        labels = [s.get("chapter") for s in flat]
    elif isinstance(spec.get("chapters"), list):
        for c in spec["chapters"]:
            n = len(c.get("scenes") or []) if isinstance(c, dict) else 0
            labels += [c.get("title")] + [None] * max(0, n - 1)
    out, last = [], None
    for s, lab in zip(scenes, labels):
        if lab and lab != last:
            out.append({"t": float(s.get("start", 0)), "title": lab})
            last = lab
    return out


def detail(slug, running=()):
    pd = core.project_path(slug)
    spec = core.read_json(pd / "video.json", {}) or {}
    s = summary(pd, running)
    fin = _final(pd)
    files = []
    if fin:
        files.append({"label": "Video (MP4)", "url": _rel(pd, fin), "size": fin.stat().st_size})
        for suf, lab in ((".srt", "Captions (SRT)"), ("-thumbnail.png", "Thumbnail")):
            g = fin.with_name(fin.stem + suf)
            if g.exists():
                files.append({"label": lab, "url": _rel(pd, g), "size": g.stat().st_size})
    ch = pd / "out" / "chapters.txt"
    if ch.exists():
        files.append({"label": "Chapters (YouTube)", "url": _rel(pd, ch), "size": ch.stat().st_size})
    if (pd / "sources").exists() and any((pd / "sources").iterdir()):
        files.append({"label": "Sources (zip)", "url": f"/api/projects/{pd.name}/sources.zip", "size": None})
    for n, lab in (("qa/report.md", "QA report"), ("brief.md", "Brief"), ("video.json", "Spec (video.json)")):
        g = pd / n
        if g.exists() and g.stat().st_size:
            files.append({"label": lab, "url": _rel(pd, g), "size": g.stat().st_size})
    voice = spec.get("voice")
    voice = voice.get("voice") if isinstance(voice, dict) else voice
    fb = sorted((pd / "feedback").glob("*.json")) if (pd / "feedback").exists() else []
    qa = pd / "qa"
    stills = []
    if qa.is_dir():  # sampled finals and per-chapter contact sheets from QA
        sheets = sorted(qa.glob("final_contact_sheet*.jpg")) + sorted(qa.glob("final_ch*.jpg"))
        stills = [{"label": f.stem.replace("final_", "").replace("_", " "), "url": _rel(pd, f), "sheet": True} for f in sheets]
        stills += [{"label": f.stem.replace("final_", "still "), "url": _rel(pd, f), "sheet": False}
                   for f in sorted(qa.glob("final_[0-9]*.jpg"))]
    music = next((pd / "audio" / n for n in ("music.flac", "music.wav") if (pd / "audio" / n).exists()), None)
    prem = core.read_json(pd / "director" / "premise.json", {}) or {}
    prem = prem.get("data") or {}
    s.update({"stills": stills[:40], "music": _rel(pd, music),
              "premise": {k: prem.get(k) for k in ("premise", "premise_runner_up", "premise_pool")} if prem.get("premise") else None,
              "chapters": chapters(pd, spec), "files": files, "voice": voice,
              "scenes": len(spec.get("scenes") or []) or sum(len(c.get("scenes") or []) for c in spec.get("chapters") or [] if isinstance(c, dict)),
              "qa": (pd / "qa" / "report.md").read_text()[:4000] if (pd / "qa" / "report.md").exists() else "",
              "feedback": [core.read_json(f, {}) for f in fb[-10:]], "path": str(pd), "story": story_files(pd)})
    return s


def story_files(pd):
    """The staged story pipeline's read-through (plain text) and critic verdict (summarised), from the project folder or
    its director/ subfolder; None when the project has neither."""
    out = {}
    for base in (pd, pd / "director"):
        f = base / "readthrough.txt"
        if "readthrough" not in out and f.is_file():
            try:
                out["readthrough"] = f.read_text(errors="replace")[:20000]
                out["readthrough_url"] = _rel(pd, f)
            except OSError:
                pass
        f = base / "critic.json"
        if "critic" not in out and f.is_file():
            d = core.read_json(f, None)
            if isinstance(d, dict):
                drafts = [x for x in d.get("drafts") or [] if isinstance(x, dict)]
                picked = d.get("picked_round")
                best = next((x for x in drafts if x.get("round") == picked), None)
                rem = [x for x in d.get("remaining") or [] if isinstance(x, dict)]
                out["critic"] = {
                    "picked_round": picked, "rounds": len(drafts),
                    "score": best.get("score") if best else None,
                    "scores": best.get("scores") if best and isinstance(best.get("scores"), dict) else None,
                    "notes": [str(x)[:300] for x in (d.get("notes") or [])][:20],
                    "remaining": [{"n": x.get("n"), "code": x.get("code"), "msg": str(x.get("msg") or "")[:400]} for x in rem][:30],
                }
                out["critic_url"] = _rel(pd, f)
    return out or None


def sources_zip(slug):
    pd = core.project_path(slug)
    src = pd / "sources"
    out = core.CACHE / "zips" / f"{slug}-sources.zip"
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(src.rglob("*")):
            if f.is_file() and not f.is_symlink():
                z.write(f, f.relative_to(src))
    return out


def trash(slug):
    """Move a project to the macOS Trash (~/.Trash) — recoverable, never a hard delete."""
    pd = core.project_path(slug)
    tr = Path.home() / ".Trash"
    tr.mkdir(exist_ok=True)
    dst = tr / pd.name
    if dst.exists():
        dst = tr / f"{pd.name} {time.strftime('%H-%M-%S')}"
    shutil.move(str(pd), str(dst))
    return str(dst)


def reveal(path):
    subprocess.run(["open", "-R", str(path)], timeout=10, check=False)


# ----------------------------------------------------------------------------- disk use + cleanup
def disk():
    projects, totals = [], {"final": 0, "intermediate": 0, "audio_cache": 0, "sources": 0, "other": 0}
    for pd in sorted(core.PROJECTS.iterdir()):
        if not pd.is_dir():
            continue
        tot = core.dir_size(pd)
        inter = sum(core.dir_size(pd / x) for x in ("render/units", "render/pages", "render/segments", "render/frames",
                                                    "render/chapters", "qa"))
        rv = pd / "render" / "video.mp4"
        if rv.exists() and _final(pd):
            inter += rv.stat().st_size
        ac = core.dir_size(pd / "audio" / "cache")
        fin = core.dir_size(pd / "out")
        srcs = core.dir_size(pd / "sources")
        projects.append({"slug": pd.name, "total": tot, "intermediate": inter, "final": fin, "audio_cache": ac,
                         "sources": srcs, "finished": bool(_final(pd))})
        totals["final"] += fin; totals["intermediate"] += inter; totals["audio_cache"] += ac; totals["sources"] += srcs
        totals["other"] += max(0, tot - inter - fin - ac - srcs)
    caches = [{"id": "app-cache", "label": "Studio app previews (theme frames, voice samples)", "path": str(core.CACHE), "size": core.dir_size(core.CACHE)},
              {"id": "uploads", "label": "Uploaded source files (copies)", "path": str(core.UPLOADS), "size": core.dir_size(core.UPLOADS)},
              {"id": "jobs", "label": "Job logs", "path": str(core.JOBS), "size": core.dir_size(core.JOBS)}]
    for extra in ("cache", "manim_cache", "clip_cache"):
        p = core.HOME / extra
        if p.exists():
            caches.append({"id": "home-" + extra, "label": f"Engine cache (~/VideoStudio/{extra})", "path": str(p), "size": core.dir_size(p)})
    models = core.dir_size(core.MODELS)
    venv = core.dir_size(core.HOME / ".venv") if (core.HOME / ".venv").exists() else 0
    return {"projects": projects, "totals": totals, "caches": caches, "models": models, "venv": venv,
            "free": shutil.disk_usage(str(core.HOME)).free}


def cleanup(kind, active_projects=(), active_uploads=()):
    """Remove regenerable files only. Returns bytes freed."""
    freed = 0
    if kind in ("intermediates", "audio-cache"):
        raise ValueError("project caches are cleaned from the Storage panel (Preview what would be removed)")
    elif kind == "app-cache":
        for p in core.CACHE.iterdir():
            freed += core.dir_size(p) if p.is_dir() else p.stat().st_size
            shutil.rmtree(p, ignore_errors=True) if p.is_dir() else p.unlink()
    elif kind == "uploads":
        for p in core.UPLOADS.iterdir():
            if p.name in active_uploads:
                continue
            freed += core.dir_size(p); shutil.rmtree(p, ignore_errors=True)
    elif kind == "jobs":
        pass  # handled by the job manager (finished jobs only)
    else:
        raise ValueError("unknown cleanup kind")
    return freed
