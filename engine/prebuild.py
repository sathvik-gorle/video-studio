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


def _walk(v, out, scene_idx):
    if isinstance(v, dict):
        if v.get("type") in ("manim", "page", "figure"):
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


def _fallback(v, err):
    fb = v.get("fallback")
    if isinstance(fb, dict) and fb.get("type") and fb.get("type") != "manim":
        new = dict(fb)
    else:
        text = v.get("heading") or v.get("caption") or v.get("title") or (v.get("args") or {}).get("title") or ""
        new = {"type": "statement", "text": text or " "}
        if v.get("caption") and text != v.get("caption"):
            new["sub"] = v["caption"]
    new["_manim_error"] = str(err)[:300]
    return new


def prebuild(spec, project_dir, render_dir):
    t0 = time.time()
    pd, rd = Path(project_dir), Path(render_dir)
    scenes = _scenes(spec)
    found = []
    for i, sc in enumerate(scenes):
        _walk(sc.get("visual"), found, i)
    if not found:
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
    jobs = []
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
            else:
                jobs.append((i, v, sc, st))
        except Exception as e:
            log(f"  scene {i + 1} ({sc.get('id', '')}): {kind} visual failed: {e}")
            v.clear(); v.update({"type": "statement", "text": sc.get("visual", {}).get("heading") or " ", "_error": str(e)[:200]})
    if jobs:
        _do_manim(jobs, spec, pd, rd, w, h, fps)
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
    rel = rel or v.get("path") or v.get("src")
    if not rel:
        raise FileNotFoundError(f"figure '{fid}' not in sources/pack.json")
    if str(rel).startswith(("http:", "https:", "data:", "assets/")):
        return
    p = Path(rel).expanduser()
    cands = [p] if p.is_absolute() else [pd / "sources" / p, pd / p]
    src = next((c for c in cands if c.exists()), None)
    if src is None:
        raise FileNotFoundError(f"figure file missing: {rel}")
    if src.suffix.lower() not in (".jpg", ".jpeg", ".png", ".webp", ".gif", ".svg"):
        raise ValueError(f"unsupported figure format {src.suffix}")
    dst = rd / "assets" / "figures" / src.name
    _link(src, dst)
    v["src"] = f"assets/figures/{src.name}"
    if cap and not v.get("caption") and v.get("caption") != "":
        v["caption"] = cap
    try:
        from PIL import Image
        with Image.open(src) as im:
            v["w"], v["h"] = im.size
    except Exception:
        pass


# ---------------------------------------------------------------------------------------------- manim
def _do_manim(jobs, spec, pd, rd, w, h, fps):
    import manim_clip as mc
    name, over = _theme(spec)
    base_pal = mc.theme_palette(name, over)
    cache_root = pd / "cache" / "manim"
    logs = pd / "logs" / "manim"
    workers = max(1, min(len(jobs), int(os.environ.get("STUDIO_MANIM_WORKERS", max(1, min(6, (os.cpu_count() or 4) // 2))))))
    log(f"manim: {len(jobs)} clip(s), {workers} parallel, {w}x{h}@{fps}")

    def one(job):
        i, v, sc, st = job
        dur = float(st.get("dur") or sc.get("dur") or 6.0)
        cues = st.get("cues") or {}
        phrases = st.get("phrases") or []
        pal = mc.theme_palette(name, {**over, **(v.get("palette") or {})}) if v.get("palette") else base_pal
        try:
            res = mc.render_clip(v, cache_root, w, h, fps, dur, cues, pal, phrases,
                                 timeout=int(os.environ.get("STUDIO_MANIM_TIMEOUT", 900)))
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
