"""Prebuild hook (contract 2): called by studio.cmd_build before the HTML is written.

    prebuild(spec, project_dir, render_dir)

Mutates `spec` (CORE passes a copy) so the runtime can show things that need Python work:
  * {"type":"manim", "code"|"template", ...}  -> {"type":"clip", "frames":"assets/clips/<id>/%05d.jpg", ...}
      rendered with the scene's narration duration + cue times, cached by content hash under
      <project>/cache/manim/, rendered in parallel. On failure: error logged (and written to
      <project>/logs/manim/<scene>.log) and the visual replaced by its "fallback" (or a plain statement).
  * {"type":"page", "source":"<id>", "page":N}  -> page image copied to render/assets/pages/, sets "src","img_w","img_h"
  * {"type":"figure", "id":"<figure|table|equation id>"} -> crop copied to render/assets/figures/, sets "src","w","h"
    (and "caption" from the pack when absent)
  * {"type":"model3d", "model":"<Sculta-Pipe source>" | "src":"x.glb", ...} -> Sculta (external CLI, GPL, never vendored)
      builds a GLB, cached by content hash under <project>/cache/models/; the visual gets
      src:"assets/models/<key>.glb.js" (GLB as a base64 <script>, since file:// pages cannot fetch), poster (Sculta's
      own iso render, shown when WebGL is unavailable; three.js is copied to assets/vendor/ at a fixed name),
      _unit (metres per model unit) and _parts. On failure: logs/models/<scene>.log + the "fallback" visual.
Visuals nested inside other visuals (e.g. split layouts) are handled too.
"""
import json, os, re, shutil, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ENGINE = Path(__file__).resolve().parent
for p in (ENGINE, ENGINE / "ext"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))


def log(*a):
    print("[studio]", *a, flush=True)


MATH3D_TYPES = ("surface3d", "vectors3d", "neural_net3d", "points3d")


def _walk(v, out, scene_idx):
    if isinstance(v, dict):
        if v.get("type") in ("manim", "page", "figure", "image", "model3d", "scene3d") + MATH3D_TYPES:
            out.append((scene_idx, v))
        for k, x in v.items():
            if k in ("fallback",):
                continue
            if isinstance(x, (dict, list)):
                _walk(x, out, scene_idx)
    elif isinstance(v, list):
        for x in v:
            _walk(x, out, scene_idx)


def _scenes(spec):
    if spec.get("scenes"):
        return spec["scenes"]
    out = []
    for ch in spec.get("chapters", []):
        out += ch.get("scenes", [])
    return out


def _link(src, dst):
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        dst.unlink()
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)


def _link_tree(src_dir, dst_dir):
    dst_dir = Path(dst_dir)
    if dst_dir.exists():
        shutil.rmtree(dst_dir)
    dst_dir.mkdir(parents=True)
    for f in Path(src_dir).iterdir():
        _link(f, dst_dir / f.name)


def _pack(pd):
    f = pd / "sources" / "pack.json"
    try:
        return json.loads(f.read_text()) if f.exists() else None
    except Exception:
        return None


def _theme(spec):
    th = spec.get("_theme") or spec.get("theme") or "midnight"
    th0 = spec.get("theme") if isinstance(spec.get("theme"), dict) else {}
    name = th.get("name", "midnight") if isinstance(th, dict) else th
    return name, {"acc": th0.get("accent"), "acc2": th0.get("accent2"), "bg": th0.get("bgColor"), "fg": th0.get("fg")}


def _scrub_prebuilt(x):
    """Replace nested manim/model3d visuals (anywhere inside x) by plain statements; returns x."""
    if isinstance(x, dict):
        for k, y in list(x.items()):
            if isinstance(y, dict) and y.get("type") in ("manim", "model3d"):
                x[k] = {"type": "statement", "text": str(y.get("heading") or y.get("caption") or " ")[:200]}
            else:
                _scrub_prebuilt(y)
    elif isinstance(x, list):
        for i, y in enumerate(x):
            if isinstance(y, dict) and y.get("type") in ("manim", "model3d"):
                x[i] = {"type": "statement", "text": str(y.get("heading") or y.get("caption") or " ")[:200]}
            else:
                _scrub_prebuilt(y)
    return x


def _fallback(v, err):
    fb = v.get("fallback")
    if isinstance(fb, dict) and fb.get("type") and fb.get("type") not in ("manim", "model3d"):
        new = dict(fb)
    else:
        text = v.get("heading") or v.get("caption") or v.get("title") or (v.get("args") or {}).get("title") or ""
        new = {"type": "statement", "text": text or " "}
        if v.get("caption") and text != v.get("caption"):
            new["sub"] = v["caption"]
    _scrub_prebuilt(new)   # a fallback is never walked again, so it may not carry visuals that need prebuild
    new["_manim_error"] = str(err)[:300]
    return new


RETIRED_TYPES = {"rig2d": "inkstory"}  # retired visual type -> style to use instead (rig2d: 2D stick figures, cut for quality)


def retired_warnings(scenes):
    """One warning per retired visual type the spec uses. The scenes still render (old projects keep working)."""
    used = {}
    for i, sc in enumerate(scenes):
        t = ((sc or {}).get("visual") or {}).get("type") if isinstance(sc, dict) else None
        if t in RETIRED_TYPES:
            used.setdefault(t, []).append(i + 1)
    return [f"warning: retired style: scene{'s' if len(n) > 1 else ''} {', '.join(map(str, n[:8]))}{'…' if len(n) > 8 else ''} use '{t}' "
            f"(2D stick-figure skits, cut for quality). It still renders, but make new shorts with --style {RETIRED_TYPES[t]} "
            f"or a low-poly preset." for t, n in used.items()]


def frame_note(spec):
    """One clear note when a vertical video asks for a 4:3 (or other) scene3d "frame": vertical output never insets the
    picture (it fills the 9:16 page, by design), so the frame is ignored. None when there is nothing to say."""
    if str(spec.get("format") or "").lower() != "vertical":
        return None
    frs = {str(v.get("frame")) for sc in _scenes(spec) for v in [sc.get("visual") or {}]
           if isinstance(v, dict) and v.get("type") == "scene3d" and v.get("frame") not in (None, False)}
    if not frs:
        return None
    return (f"note: scene3d frame {', '.join(sorted(frs))} is ignored in a vertical video, by design (the picture fills the 9:16 "
            "frame; no bars). Use a horizontal format for a 4:3 inset, or the cutscene \"letterbox\" for bars.")


def prebuild(spec, project_dir, render_dir):
    t0 = time.time()
    pd, rd = Path(project_dir), Path(render_dir)
    scenes = _scenes(spec)
    for w_ in retired_warnings(scenes):
        log(w_)
    found = []
    for i, sc in enumerate(scenes):
        _walk(sc.get("visual"), found, i)
    _author_clips(scenes, pd, rd)
    note = frame_note(spec)
    if note:
        log(note)
    if not found:
        _sweep_static(scenes, pd, rd)
        return spec
    tl = {}
    try:
        tl = json.loads((pd / "timeline.json").read_text())
    except Exception:
        pass
    tls = tl.get("scenes", [])
    w, h = int(spec.get("_w", 1920)), int(spec.get("_h", 1080))
    fps = int(spec.get("_fps", spec.get("fps", 30)))
    pack = None
    jobs, models = [], []
    for i, v in found:
        sc = scenes[i]
        st = tls[i] if i < len(tls) else next((x for x in tls if x.get("id") == sc.get("id")), {})
        kind = v["type"]
        try:
            if kind == "page":
                pack = pack or _pack(pd)
                _do_page(v, pd, rd, pack)
            elif kind == "figure":
                pack = pack or _pack(pd)
                _do_figure(v, pd, rd, pack, fps)
            elif kind == "image":
                _do_image(v, pd, rd)
            elif kind == "model3d":
                models.append((i, v, sc))
            elif kind == "scene3d" or kind in MATH3D_TYPES:   # math3d (49-math3d.js) is procedural too: same vendored three.js
                _do_scene3d(v, rd, i)
            else:
                jobs.append((i, v, sc, st))
        except Exception as e:
            log(f"  scene {i + 1} ({sc.get('id', '')}): {kind} visual failed: {e}")
            v.clear(); v.update({"type": "statement", "text": sc.get("visual", {}).get("heading") or " ", "_error": str(e)[:200]})
    if any(v.get("type") == "scene3d" for _, v in found):   # F-FACE: speech tracks (envelope + visemes) for scene3d faces
        try:
            import face_track
            face_track.face_tracks(scenes, pd, rd, log)
        except Exception as e:
            log(f"  face tracks skipped: {type(e).__name__}: {e}")
        try:   # ps2real (46j/46k/46l): authored GLB characters, props and surfaces from ~/VideoStudio/assets/ps2
            import ps2_assets
            ps2_assets.prepare(spec, [v for _, v in found if v.get("type") == "scene3d"], rd, log)
        except Exception as e:
            log(f"  ps2real assets skipped: {type(e).__name__}: {e}")
    if jobs:
        _do_manim(jobs, spec, pd, rd, w, h, fps)
    _do_models(models, pd, rd)
    _sweep_static(scenes, pd, rd)   # fallbacks (never walked above) + final src rule for figure/page/image
    log(f"prebuild: {len(found)} visual(s) prepared in {time.time() - t0:.1f}s")
    return spec


# ---------------------------------------------------------------------------------------------- page / figure
def _source_pdf(pack, sid):
    for s in (pack or {}).get("sources", []):
        if s["id"] == sid and s.get("kind") == "pdf":
            return s.get("path")
    return None


def _do_page(v, pd, rd, pack):
    sid, page = v.get("source"), int(v.get("page", 1))
    if not sid and pack and pack.get("sources"):
        sid = pack["sources"][0]["id"]
    if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,80}", str(sid)) or ".." in str(sid):   # spec-named: no paths
        raise ValueError(f"page source id must be a plain id: {str(sid)[:80]!r}")
    src = pd / "sources" / "pages" / f"{sid}-{page}.jpg"
    if not src.exists():
        pdf = _source_pdf(pack, sid)
        if not pdf or not Path(pdf).exists():
            raise FileNotFoundError(f"page image {src.name} not found (run `studio ingest`)")
        import pymupdf
        doc = pymupdf.open(pdf)
        pg = doc[page - 1]
        z = 1600 / max(pg.rect.width, pg.rect.height)
        src.parent.mkdir(parents=True, exist_ok=True)
        pg.get_pixmap(matrix=pymupdf.Matrix(z, z), alpha=False).save(str(src), jpg_quality=84)
    dst = rd / "assets" / "pages" / src.name
    _link(src, dst)
    v.pop("image", None)   # the runtime prefers src, but never keep a spec-supplied image URL around
    v["src"] = f"assets/pages/{src.name}"
    try:
        from PIL import Image
        with Image.open(src) as im:
            v["w"], v["h"] = im.size
    except Exception:
        pass


def _find_asset(pack, fid):
    for s in (pack or {}).get("sections", []):
        for f in s.get("figures", []):
            if f["id"] == fid:
                return f.get("path"), f.get("caption", ""), s
        for t in s.get("tables", []):
            if t["id"] == fid and t.get("image"):
                return t["image"], "", s
        for e in s.get("equations", []):
            if e.get("id") == fid and e.get("image"):
                return e["image"], "", s
    return None, None, None


def _do_figure(v, pd, rd, pack, fps):
    """Resolve a figure/table/equation crop from the pack (by id) or a path, copy it into render/assets/figures/,
    and set src/w/h for the runtime's `figure` visual (zoomable image with callouts)."""
    fid = v.get("id") or v.get("figure")
    rel, cap, sec = _find_asset(pack, fid) if fid else (None, None, None)
    from_spec = not rel
    rel = rel or v.get("path") or v.get("src")
    if not rel:
        raise FileNotFoundError(f"figure '{fid}' not in sources/pack.json")
    if _ASSET_RE.match(str(rel)) and not from_spec:
        return
    _refuse_remote(rel, "figure")
    if str(rel).startswith("assets/"):
        src = _project_asset(rel, pd, rd, "figure")
        v.pop("path", None)
        v["src"] = str(rel)
        if src is None:
            return
    else:
        # spec-named or pack.json path: project-relative only (pack.json sits in the project and may be edited too)
        src = project_file(pd, rel, ("sources", ""))
        if src is None:
            raise FileNotFoundError(f"figure file missing: {rel}")
        if src.suffix.lower() not in (".jpg", ".jpeg", ".png", ".webp", ".gif", ".svg"):
            raise ValueError(f"unsupported figure format {src.suffix}")
        dst = rd / "assets" / "figures" / src.name
        _link(src, dst)
        v["src"] = f"assets/figures/{src.name}"
    if cap and not v.get("caption") and v.get("caption") != "":
        v["caption"] = _short_caption(cap)
    try:
        from PIL import Image
        with Image.open(src) as im:
            v["w"], v["h"] = im.size
    except Exception:
        pass


_ASSET_RE = re.compile(r"^assets/(?!.*\.\.)[A-Za-z0-9_][A-Za-z0-9_./-]{0,200}$")


def _short_caption(cap, limit=110):
    """Pack captions are whole paragraphs ("Figure 1: The Transformer - model architecture. …"); the figure shows one
    line under the image, so keep the first sentence, without the "Figure N:" prefix, cut at a word."""
    c = re.sub(r"\s+", " ", str(cap)).strip()
    c = re.sub(r"^(fig(ure)?|table|tab)\.?\s*[0-9A-Za-z.]*\s*[:.\-–—]\s*", "", c, flags=re.I)
    m = re.match(r"(.+?[.!?])(\s|$)", c)
    if m and len(m.group(1)) >= 12:
        c = m.group(1)
    if len(c) > limit:
        c = c[:limit].rsplit(" ", 1)[0].rstrip(",;:-–— ") + "…"
    return c


def _project_asset(rel, pd, rd, what):
    """A spec src "assets/<file>" names the project's own assets/ folder (where `studio images` and authors put
    files): copy it to the same path under render/ so the runtime's assets/… rule finds it. Same rules as every other
    spec path: must match _ASSET_RE (no '..'), resolves inside the project (symlinks followed), image formats only.
    Returns the source file, or None when the file is already only in render/assets (an earlier prebuild's output)."""
    rel = str(rel)
    if not _ASSET_RE.match(rel):
        raise ValueError(f"{what} path leaves the render assets: {rel[:80]!r}")
    src = project_file(pd, rel, ("",))
    dst = (Path(rd) / rel)
    if not dst.resolve().is_relative_to(Path(rd).resolve()):
        raise ValueError(f"{what} path leaves the render dir: {rel[:80]!r}")
    if src is None:
        if dst.is_file():
            return None
        raise FileNotFoundError(f"{what} file missing: {rel[:80]} (put it in the project's assets/ folder)")
    if src.suffix.lower() not in (".jpg", ".jpeg", ".png", ".webp", ".gif", ".svg"):
        raise ValueError(f"unsupported {what} format {src.suffix}")
    if src.resolve() != dst.resolve():
        _link(src, dst)
    return src
_CLIP_RE = re.compile(r"^assets/clips/([A-Za-z0-9_-]{1,64})/%0\dd\.(?:jpg|jpeg|png)$")

def _author_clips(scenes, pd, rd):
    """A `clip` the author wrote by hand points at frames in the project's own assets/clips/<name>/ folder: link
    that folder into render/ (manim clips are linked by _do_manim). Only a plain folder name is accepted, the folder
    must resolve inside the project, and only image files are linked."""
    def walk(x):
        if isinstance(x, dict):
            m = _CLIP_RE.match(str(x.get("frames") or "")) if x.get("type") == "clip" else None
            if m:
                src = (Path(pd) / "assets" / "clips" / m.group(1))
                dst = Path(rd) / "assets" / "clips" / m.group(1)
                if src.is_dir() and src.resolve().is_relative_to(Path(pd).resolve()) and not dst.exists():
                    dst.mkdir(parents=True, exist_ok=True)
                    for f in sorted(src.iterdir()):
                        if f.is_file() and not f.is_symlink() and f.suffix.lower() in (".jpg", ".jpeg", ".png"):
                            _link(f, dst / f.name)
            for y in list(x.values()):
                walk(y)
        elif isinstance(x, list):
            for y in x:
                walk(y)
    for sc in scenes:
        walk(sc.get("visual"))


_SCHEME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:|^//")
_STATIC = ("figure", "page", "image")


def _refuse_remote(src, what):
    """Render is offline and deterministic: no http(s)/data/file/… URLs from the spec. Remote images must be fetched
    first with `studio ingest <url>` (SSRF-checked) so they live in the project."""
    s = str(src or "")
    if _SCHEME_RE.match(s) or s.startswith("\\"):
        raise ValueError(f"{what} src must be a project file, not a URL ({s[:60]!r}); "
                         "download it into the project first with `studio ingest <url>`")


def _do_image(v, pd, rd):
    """`image` visual: copy a project file into render/assets/images/ (remote/absolute/.. srcs refused)."""
    rel = v.get("src") or v.get("path")
    if not rel:
        raise FileNotFoundError("image visual has no src")
    if str(rel).startswith("assets/"):
        _project_asset(rel, pd, rd, "image")
        v.pop("path", None)
        v["src"] = str(rel)
        return
    _refuse_remote(rel, "image")
    src = project_file(pd, rel, ("", "sources", "assets"))
    if src is None:
        raise FileNotFoundError(f"image file missing: {str(rel)[:80]}")
    if src.suffix.lower() not in (".jpg", ".jpeg", ".png", ".webp", ".gif", ".svg"):
        raise ValueError(f"unsupported image format {src.suffix}")
    import hashlib
    name = hashlib.sha1(str(src).encode()).hexdigest()[:8] + "-" + re.sub(r"[^A-Za-z0-9_.-]+", "-", src.name)
    _link(src, rd / "assets" / "images" / name)
    v.pop("path", None)
    v["src"] = f"assets/images/{name}"


def _sweep_static(scenes, pd, rd):
    """Last pass over every scene visual *including* `fallback` subtrees (which the main walk skips and which
    _fallback() produces after the fact): figure/page/image visuals that still need resolving go through the same
    project_file()-checked handlers, then every such visual must end with src matching assets/… (no scheme, no
    absolute path, no ..) or it is replaced by a statement."""
    pack = [None]
    def fix(v):
        kind = v.get("type")
        try:
            src = v.get("src")
            if not (isinstance(src, str) and _ASSET_RE.match(src) and (kind != "page" or "image" not in v)):
                if kind == "page":
                    pack[0] = pack[0] or _pack(pd)
                    _do_page(v, pd, rd, pack[0])
                elif kind == "figure":
                    pack[0] = pack[0] or _pack(pd)
                    _do_figure(v, pd, rd, pack[0], 30)
                else:
                    _do_image(v, pd, rd)
            if not (isinstance(v.get("src"), str) and _ASSET_RE.match(v["src"])):
                raise ValueError(f"unresolved {kind} src")
            if not (rd / v["src"]).resolve().is_relative_to(rd.resolve()):
                raise ValueError(f"{kind} src leaves the render dir")
        except Exception as e:
            log(f"  {kind} visual refused: {e}")
            text = str(v.get("caption") or v.get("heading") or " ")[:200]
            v.clear(); v.update({"type": "statement", "text": text, "_error": str(e)[:200]})

    def walk(x):
        if isinstance(x, dict):
            if x.get("type") in _STATIC:
                fix(x)
            for y in list(x.values()):
                walk(y)
        elif isinstance(x, list):
            for y in x:
                walk(y)
    for sc in scenes:
        walk(sc.get("visual"))


# ---------------------------------------------------------------------------------------------- manim
def _font_stack(theme):
    """The theme's --font-body CSS stack from the runtime's themes.css (aliases from catalog.json), or ""."""
    rt = Path(__file__).resolve().parent / "runtime"
    try:
        theme = json.loads((rt / "catalog.json").read_text()).get("theme_aliases", {}).get(theme, theme)
        css = (rt / "src" / "themes.css").read_text()
    except Exception:
        return ""
    m = re.search(r"\.theme-" + re.escape(str(theme)) + r"\s*\{([^}]*)\}", css)
    f = re.search(r"--font-body\s*:\s*([^;]+);", m.group(1)) if m else None
    return f.group(1).strip()[:300] if f else ""


def _do_manim(jobs, spec, pd, rd, w, h, fps):
    import manim_clip as mc
    name, over = _theme(spec)
    base_pal = mc.theme_palette(name, over)
    stack = _font_stack(name)
    if stack:   # manim_lib.resolve_font walks the theme's CSS stack (KaTeX_Main for slate/midnight, like the page)
        base_pal["font_stack"] = stack
    cache_root = pd / "cache" / "manim"
    logs = pd / "logs" / "manim"
    workers = max(1, min(len(jobs), int(os.environ.get("STUDIO_MANIM_WORKERS", max(1, min(6, (os.cpu_count() or 4) // 2))))))
    log(f"manim: {len(jobs)} clip(s), {workers} parallel, {w}x{h}@{fps}")
    allow_code = spec.get("allowScripts") is True

    def one(job):
        i, v, sc, st = job
        dur = float(st.get("dur") or sc.get("dur") or 6.0)
        cues = st.get("cues") or {}
        phrases = st.get("phrases") or []
        try:
            pal = {**mc.theme_palette(name, {**over, **dict(v.get("palette") or {})}), **({"font_stack": stack} if stack else {})} if v.get("palette") else base_pal
            # raw `code` is arbitrary Python: only with the spec's top-level "allowScripts": true (like html `js`);
            # render_clip validates before anything runs, and renders in a sandbox either way
            res = mc.render_clip(v, cache_root, w, h, fps, dur, cues, pal, phrases,
                                 timeout=int(os.environ.get("STUDIO_MANIM_TIMEOUT", 900)), allow_code=allow_code)
            return i, v, sc, res, None
        except Exception as e:
            return i, v, sc, None, e

    made = set()
    with ThreadPoolExecutor(workers) as ex:
        for i, v, sc, res, err in ex.map(one, jobs):
            sid = sc.get("id") or f"s{i + 1}"
            label = v.get("template") or v.get("scene") or "code"
            if err is not None:
                logs.mkdir(parents=True, exist_ok=True)
                lf = logs / f"{re.sub(r'[^A-Za-z0-9_-]+', '-', sid)}.log"
                lf.write_text(f"scene {i + 1} ({sid}) manim {label}\n{err}\n\n{getattr(err, 'log', '')}")
                if isinstance(err, mc.ScriptsDisabled):
                    log(f"  MANIM REFUSED scene {i + 1} ({sid}): raw `code` not run — spec lacks \"allowScripts\": true")
                log(f"  MANIM ERROR scene {i + 1} ({sid}, {label}): {err}")
                log(f"    full log: {lf} — using a plain fallback visual")
                new = _fallback(v, err)
                v.clear(); v.update(new)
                continue
            cid = f"{re.sub(r'[^A-Za-z0-9_-]+', '-', sid)}-{res['key'][:8]}"
            _link_tree(res["dir"], rd / "assets" / "clips" / cid)
            made.add(cid)
            keep = {k: v[k] for k in ("heading", "caption", "fit", "kicker", "credit") if k in v}
            v.clear()
            v.update({"type": "clip", "frames": f"assets/clips/{cid}/%05d.jpg", "count": res["count"], "fps": res["fps"],
                      "fit": keep.pop("fit", "contain"), "w": res["w"], "h": res["h"]})
            v.update(keep)
            log(f"  scene {i + 1} ({sid}): {label} -> {res['count']} frames"
                f" ({'cached' if res['cached'] else f'rendered in {res.get('seconds')}s'})")
    # drop stale manim clip dirs from earlier builds (ours are "<scene>-<8 hex>")
    cdir = rd / "assets" / "clips"
    if cdir.exists():
        for d in cdir.iterdir():
            if d.is_dir() and d.name not in made and re.search(r"-[0-9a-f]{8}$", d.name):
                shutil.rmtree(d, ignore_errors=True)


# ---------------------------------------------------------------------------------------------- scene3d
def _scrub_urls(x, path=""):
    """scene3d is fully procedural: drop every script/asset URL field (lib, src, url, href, script) anywhere in it."""
    dropped = []
    if isinstance(x, dict):
        for k in [k for k in x if k in ("lib", "src", "url", "href", "script", "poster")]:
            dropped.append(f"{path}.{k}={str(x.pop(k))[:60]!r}")
        for k, y in x.items():
            dropped += _scrub_urls(y, f"{path}.{k}")
    elif isinstance(x, list):
        for j, y in enumerate(x):
            dropped += _scrub_urls(y, f"{path}[{j}]")
    return dropped


def _do_scene3d(v, rd, i):
    """scene3d (46*-scene3d*.js): procedural low-poly world; needs only the vendored three.js (same file model3d uses)."""
    bad = _scrub_urls(v)
    if bad:
        log(f"  scene {i + 1}: scene3d ignores asset/script fields (procedural only): {', '.join(bad[:4])}")
    lib = rd / "assets" / "vendor" / THREE_LIB.name
    if not THREE_LIB.exists():
        raise FileNotFoundError(f"three.js runtime missing: {THREE_LIB}")
    if not lib.exists() or lib.stat().st_size != THREE_LIB.stat().st_size:
        lib.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(THREE_LIB, lib)


# ---------------------------------------------------------------------------------------------- model3d (Sculta)
SCULTA_PIN = "0.4.6"
THREE_LIB = ENGINE / "runtime" / "vendor" / "three" / "three-r187.min.js"
SCULTA_RUNNER = ENGINE / "sculta_run.mjs"
# The one name format for built models; the runtime (45-model3d.js, M3D_SRC_RE) accepts exactly this and nothing else.
MODEL_SRC_RE = re.compile(r"^assets/models/[0-9a-f]{16}\.glb\.js$")
# Defence in depth only (the real boundary is sculta_run.mjs + node --permission + sandbox-exec):
# an allowlist lexer: Pipe source is ASCII code, comments and short plain strings (units, colours, names) —
# never paths, so a string may not contain / \ or "..", and file-access built-ins are refused outright.
_PIPE_TOKEN = re.compile(r'\s+|#[^\n]*|//[^\n]*|"[A-Za-z0-9_ .,:#%+\-]*"|\'[A-Za-z0-9_ .,:#%+\-]*\'|[A-Za-z_][A-Za-z0-9_]*'
                         r'|\d+(?:\.\d*)?(?:[eE][+-]?\d+)?|\.\d+(?:[eE][+-]?\d+)?|\*\*|[-+*/%^=<>!&|(),\[\]{}:;.@~?]')
_PIPE_NO_CALL = {"load", "import", "include", "open", "read", "write", "save", "export", "file", "fetch", "require", "exec"}


def _pipe_check(src):
    pos, prev = 0, None
    while pos < len(src):
        m = _PIPE_TOKEN.match(src, pos)
        if not m:
            raise ValueError(f"model source: unexpected text at char {pos}: {src[pos:pos + 20]!r} (strings may not hold paths)")
        tok = m.group(0)
        if '..' in tok and tok[:1] in "\"'":
            raise ValueError("model source: strings may not contain '..'")
        if tok == "(" and prev and prev.lower() in _PIPE_NO_CALL:
            raise ValueError(f"model source may not use {prev}() (no file access from video specs)")
        if not tok.isspace() and not tok.startswith(("#", "//")):
            prev = tok
        pos = m.end()


def sculta_pkg():
    """Installed sculta-3d package dir (external tool, GPL-3.0: called, never vendored), or None when absent.
    STUDIO_SCULTA may name the package dir or its bin/sculta(.mjs)."""
    cands = []
    env = os.environ.get("STUDIO_SCULTA")
    if env:
        cands.append(Path(env).expanduser())
    cands.append(Path(os.environ.get("STUDIO_HOME") or Path.home() / "VideoStudio") / "tools" / "sculta" / "node_modules" / "sculta-3d")
    w = shutil.which("sculta")
    if w:
        cands.append(Path(w))
    for c in cands:
        try:
            c = c.resolve()
        except OSError:
            continue
        for d in (c, c.parent.parent):   # package dir, or bin/sculta.mjs inside it
            pj = d / "package.json"
            if pj.is_file() and (d / "lib" / "edge.mjs").is_file() and (d / "wasm" / "sculta.wasm").is_file():
                try:
                    if json.loads(pj.read_text()).get("name") == "sculta-3d":
                        return d
                except Exception:
                    pass
    return None


def sculta_cmd():
    """Kept for callers that only test for presence."""
    return sculta_pkg()


def _sandbox_argv(td, pkg):
    """argv for the runner: node with its permission model (fs read: package + runner only; fs write: temp dir only;
    no child processes, workers or addons), wrapped on macOS in sandbox-exec (no network, no writes outside td)."""
    import subprocess
    node = shutil.which("node")
    if not node:
        raise FileNotFoundError("node is not installed (needed to run Sculta)")
    argv = [node]
    try:
        major = int(subprocess.run([node, "--version"], capture_output=True, text=True, timeout=10).stdout.strip().lstrip("v").split(".")[0])
    except Exception:
        major = 0
    if major >= 20:
        argv += ["--permission" if major >= 22 else "--experimental-permission",
                 f"--allow-fs-read={pkg}", f"--allow-fs-read={SCULTA_RUNNER}", f"--allow-fs-write={td}"]
    argv += [str(SCULTA_RUNNER), str(pkg), str(td)]
    sb = Path("/usr/bin/sandbox-exec")
    if sys.platform == "darwin" and sb.exists():
        q = lambda p: '"' + str(p).replace("\\", "\\\\").replace('"', '\\"') + '"'
        prof = ("(version 1)(allow default)(deny network*)"
                f"(deny file-write* (require-all (require-not (subpath {q(td)})) (require-not (subpath \"/dev\"))))"
                f"(deny file-read-data (subpath {q(Path.home().resolve())}))"   # metadata stays readable (realpath)
                f"(allow file-read-data (subpath {q(pkg)}) (literal {q(SCULTA_RUNNER)}) (subpath {q(td)}))")
        argv = [str(sb), "-p", prof] + argv
    return argv


def _glb_bounds(glb):
    """(min, max) of all POSITION accessors in a GLB (metres, Y-up) — used to recover the model unit."""
    import struct
    b = Path(glb).read_bytes()
    n = struct.unpack("<I", b[12:16])[0]
    j = json.loads(b[20:20 + n])
    lo, hi = [1e30] * 3, [-1e30] * 3
    for m in j.get("meshes", []):
        for pr in m.get("primitives", []):
            a = j["accessors"][pr["attributes"]["POSITION"]]
            if "min" in a and "max" in a:
                lo = [min(x, y) for x, y in zip(lo, a["min"])]
                hi = [max(x, y) for x, y in zip(hi, a["max"])]
    return lo, hi, [nd.get("name", "") for nd in j.get("nodes", []) if "mesh" in nd]


def _sculta_build(src_text, cache_root, timeout):
    """Build untrusted Pipe source with Sculta's WASM through our runner (engine/sculta_run.mjs): source on stdin,
    no file loader, sandboxed (see _sandbox_argv), minimal env, empty temp cwd, timeout. Cached by content hash."""
    import hashlib, subprocess, tempfile
    if len(src_text) > 60000:
        raise ValueError("model source too long (> 60 000 chars)")
    _pipe_check(src_text)
    key = hashlib.sha256(f"sculta {SCULTA_PIN} runner1 scene glb+iso768\n{src_text}".encode()).hexdigest()[:16]
    out = Path(cache_root) / key
    if (out / "model.glb").exists() and (out / "info.json").exists():
        return key, out, True, 0.0
    pkg = sculta_pkg()
    if not pkg:
        raise FileNotFoundError("Sculta is not installed (expected ~/VideoStudio/tools/sculta/node_modules/sculta-3d "
                                "or STUDIO_SCULTA); install: npm i --prefix ~/VideoStudio/tools/sculta sculta-3d@" + SCULTA_PIN)
    t0 = time.time()
    with tempfile.TemporaryDirectory(prefix="sculta-") as td:
        td = Path(td).resolve()
        argv = _sandbox_argv(td, pkg)
        env = {"PATH": "/usr/bin:/bin", "HOME": str(td), "TMPDIR": str(td), "LANG": os.environ.get("LANG", "C.UTF-8")}
        r = subprocess.run(argv, input=src_text, cwd=td, capture_output=True, text=True, timeout=timeout, env=env)
        info = None
        try:
            info = json.loads(r.stdout.strip().splitlines()[-1])
        except Exception:
            pass
        if r.returncode != 0 or not (td / "model.glb").exists() or not (info or {}).get("ok"):
            msg = (info or {}).get("error") or (info or {}).get("text") or r.stderr or r.stdout
            err = RuntimeError(f"sculta exit {r.returncode}: {str(msg).strip()[:400]}")
            err.log = f"$ {argv[0]} … {SCULTA_RUNNER.name}\n--- stdout\n{r.stdout[-6000:]}\n--- stderr\n{r.stderr[-4000:]}"
            raise err
        parts = (info or {}).get("parts") or {}
        lo, hi, names = _glb_bounds(td / "model.glb")
        unit = 1.0   # metres per model unit: GLB x-extent / Sculta x-extent (units("mm") etc.)
        if parts:
            sx = max(q["bbox_max"][0] for q in parts.values()) - min(q["bbox_min"][0] for q in parts.values())
            if sx > 0 and hi[0] > lo[0]:
                unit = (hi[0] - lo[0]) / sx
        tmp = out.with_name(out.name + ".part")
        shutil.rmtree(tmp, ignore_errors=True); tmp.mkdir(parents=True)
        shutil.copy2(td / "model.glb", tmp / "model.glb")
        if (td / "poster.png").exists():
            shutil.copy2(td / "poster.png", tmp / "poster.png")
        (tmp / "info.json").write_text(json.dumps({"parts": names or list(parts), "unit": unit, "warnings": (info or {}).get("warnings", []),
                                                   "seconds": round(time.time() - t0, 3)}))
        shutil.rmtree(out, ignore_errors=True); os.replace(tmp, out)
    return key, out, False, time.time() - t0


def project_file(pd, name, subdirs=("",)):
    """Resolve a spec-named file inside the project: refuses absolute paths, ~ and anything that resolves
    (symlinks followed) outside project_dir. Returns the first existing candidate, else None."""
    s = str(name or "")
    if not s or s.startswith(("~", "/", "\\")) or re.match(r"^[A-Za-z]:", s) or "\x00" in s or Path(s).is_absolute():
        raise ValueError(f"file path must be relative to the project: {s[:80]!r}")
    root = Path(pd).resolve()
    for sub in subdirs:
        c = (root / sub / s).resolve()
        if not c.is_relative_to(root):
            raise ValueError(f"file path leaves the project: {s[:80]!r}")
        if c.is_file():
            return c
    return None


def _glb_file(v, pd, cache_root):
    """A ready-made GLB given as src: project-relative only (no absolute paths, no ~, must resolve inside the project)."""
    import hashlib
    f = project_file(pd, v["src"], ("", "sources", "assets"))
    if f is None:
        raise FileNotFoundError(f"model file missing: {v['src']}")
    if f.suffix.lower() != ".glb":
        raise ValueError(f"model3d src must be a .glb (got {f.suffix})")
    data = f.read_bytes()
    if data[:4] != b"glTF":
        raise ValueError(f"{f.name} is not a binary glTF file")
    try:
        import struct
        gj = json.loads(data[20:20 + struct.unpack("<I", data[12:16])[0]])
    except Exception:
        raise ValueError(f"{f.name}: unreadable glTF header")
    if any(isinstance(x, dict) and "uri" in x and not str(x["uri"]).startswith("data:")
           for x in (gj.get("buffers") or []) + (gj.get("images") or [])):
        raise ValueError(f"{f.name} references external files (only self-contained .glb is accepted)")
    key = hashlib.sha256(b"glb\n" + data).hexdigest()[:16]   # same name format as built models (MODEL_SRC_RE)
    out = Path(cache_root) / key
    if not (out / "info.json").exists():
        out.mkdir(parents=True, exist_ok=True)
        shutil.copy2(f, out / "model.glb")
        _, _, names = _glb_bounds(out / "model.glb")
        (out / "info.json").write_text(json.dumps({"parts": names, "unit": 1.0}))
        return key, out, False, 0.0
    return key, out, True, 0.0


def _do_models(models, pd, rd):
    mdir = rd / "assets" / "models"
    keep = set()
    if models:
        cache_root = pd / "cache" / "models"
        logs = pd / "logs" / "models"
        timeout = int(os.environ.get("STUDIO_SCULTA_TIMEOUT", 60))
        lib = rd / "assets" / "vendor" / THREE_LIB.name
        if THREE_LIB.exists() and (not lib.exists() or lib.stat().st_size != THREE_LIB.stat().st_size):
            lib.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(THREE_LIB, lib)
        for i, v, sc in models:
            sid = sc.get("id") or f"s{i + 1}"
            v.pop("lib", None); poster = v.pop("poster", None)   # never taken from the spec; the runtime ignores them too
            try:
                src = v.get("src")
                if isinstance(v.get("model"), str) and v["model"].strip():
                    key, out, cached, secs = _sculta_build(v["model"], cache_root, timeout)
                elif isinstance(src, str) and MODEL_SRC_RE.match(src):
                    # already-built model (spec prebuilt earlier): only our own file in render/assets/models
                    if not (mdir / Path(src).name).is_file():
                        raise FileNotFoundError(f"prebuilt model {src} is not in render/assets/models (give \"model\" or a .glb src)")
                    keep.add(Path(src).name)
                    png = Path(src).name[:16] + ".png"
                    if poster == f"assets/models/{png}" and (mdir / png).is_file():
                        v["poster"] = poster; keep.add(png)
                    continue
                elif isinstance(src, str) and src.startswith("assets/models/"):
                    raise ValueError(f"model3d src {src[:80]!r} is not a built model name")
                elif isinstance(src, str):
                    key, out, cached, secs = _glb_file(v, pd, cache_root)
                else:
                    raise ValueError('model3d needs "model" (Sculta-Pipe source) or "src" (a .glb file)')
                if not THREE_LIB.exists():
                    raise FileNotFoundError(f"three.js runtime missing: {THREE_LIB}")
                info = json.loads((out / "info.json").read_text())
                mdir.mkdir(parents=True, exist_ok=True)
                js = mdir / f"{key}.glb.js"
                if not js.exists():
                    import base64
                    b64 = base64.b64encode((out / "model.glb").read_bytes()).decode()
                    js.write_text(f'(window.__GLB=window.__GLB||{{}})["{key}"]="{b64}";\n')
                keep.add(js.name)
                if (out / "poster.png").exists():
                    _link(out / "poster.png", mdir / f"{key}.png"); keep.add(f"{key}.png")
                    v["poster"] = f"assets/models/{key}.png"
                v.pop("model", None)
                assert MODEL_SRC_RE.match(f"assets/models/{key}.glb.js")
                v.update({"src": f"assets/models/{key}.glb.js", "_unit": info.get("unit", 1.0), "_parts": info.get("parts", [])})
                bad = sorted({str(n) for st in (v.get("steps") or []) + (v.get("labels") or []) if isinstance(st, dict)
                              for n in ([st.get("part")] if isinstance(st.get("part"), str) else (st.get("parts") or []) if isinstance(st.get("parts"), list) else [])
                              if n not in ("*", "all", "none") and n not in info.get("parts", [])})
                if bad:
                    log(f"  scene {i + 1} ({sid}): model3d steps name unknown part(s) {bad}; parts are {info.get('parts')}")
                for w_ in info.get("warnings") or []:
                    log(f"  scene {i + 1} ({sid}): sculta warning: {str(w_)[:160]}")
                log(f"  scene {i + 1} ({sid}): model3d {len(info.get('parts', []))} part(s) -> {js.name}"
                    f" ({'cached' if cached else f'built in {secs:.2f}s'})")
            except Exception as e:
                logs.mkdir(parents=True, exist_ok=True)
                lf = logs / f"{re.sub(r'[^A-Za-z0-9_-]+', '-', sid)}.log"
                lf.write_text(f"scene {i + 1} ({sid}) model3d\n{e}\n\n{getattr(e, 'log', '')}\n\n--- model source\n{v.get('model', '')}")
                log(f"  MODEL3D ERROR scene {i + 1} ({sid}): {e}")
                log(f"    full log: {lf} — using a fallback visual")
                new = _fallback(v, e)
                v.clear(); v.update(new)
    if mdir.exists():   # drop stale model files from earlier builds
        for f in mdir.iterdir():
            if f.is_file() and f.name not in keep:
                f.unlink()
