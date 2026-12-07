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
      own iso render, shown when WebGL is unavailable), lib (three.js copied from engine/runtime/vendor/three/),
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


def _walk(v, out, scene_idx):
    if isinstance(v, dict):
        if v.get("type") in ("manim", "page", "figure", "model3d"):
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
    if isinstance(fb, dict) and fb.get("type") and fb.get("type") not in ("manim", "model3d"):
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
            elif kind == "model3d":
                models.append((i, v, sc))
            else:
                jobs.append((i, v, sc, st))
        except Exception as e:
            log(f"  scene {i + 1} ({sc.get('id', '')}): {kind} visual failed: {e}")
            v.clear(); v.update({"type": "statement", "text": sc.get("visual", {}).get("heading") or " ", "_error": str(e)[:200]})
    if jobs:
        _do_manim(jobs, spec, pd, rd, w, h, fps)
    _do_models(models, pd, rd)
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


# ---------------------------------------------------------------------------------------------- model3d (Sculta)
SCULTA_PIN = "0.4.6"
THREE_LIB = ENGINE / "runtime" / "vendor" / "three" / "three-r187.min.js"
_UNSAFE_PIPE = re.compile(r"\b(load|import|include|export|open|file|read|write)\s*\(", re.I)


def sculta_cmd():
    """argv prefix for the Sculta CLI (external tool, GPL-3.0: called, never vendored), or None when absent."""
    env = os.environ.get("STUDIO_SCULTA")
    cands = [Path(env).expanduser()] if env else []
    cands.append(Path.home() / "VideoStudio" / "tools" / "sculta" / "node_modules" / ".bin" / "sculta")
    w = shutil.which("sculta")
    if w:
        cands.append(Path(w))
    for c in cands:
        if c.exists():
            return [str(c)]
    return None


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
    """Run Sculta on untrusted Pipe source (passed only as a file argument, argv list, no shell). Cached by hash."""
    import hashlib, subprocess, tempfile
    if len(src_text) > 60000:
        raise ValueError("model source too long (> 60 000 chars)")
    m = _UNSAFE_PIPE.search(src_text)
    if m:
        raise ValueError(f"model source may not use {m.group(1)}() (no file access from video specs)")
    key = hashlib.sha256(f"sculta {SCULTA_PIN} scene glb+iso768\n{src_text}".encode()).hexdigest()[:16]
    out = Path(cache_root) / key
    if (out / "model.glb").exists() and (out / "info.json").exists():
        return key, out, True, 0.0
    cmd = sculta_cmd()
    if not cmd:
        raise FileNotFoundError("Sculta is not installed (expected ~/VideoStudio/tools/sculta/node_modules/.bin/sculta "
                                "or STUDIO_SCULTA); install: npm i --prefix ~/VideoStudio/tools/sculta sculta-3d@" + SCULTA_PIN)
    t0 = time.time()
    with tempfile.TemporaryDirectory(prefix="sculta-") as td:
        td = Path(td)
        (td / "model.sculta").write_text(src_text)
        argv = cmd + ["eval", "--scene", "--json", "--strict", "--out", str(td / "model.glb"),
                      "--render", str(td / "poster.png"), "--view", "iso", "--size", "768", str(td / "model.sculta")]
        env = {k: v for k, v in os.environ.items() if k in ("PATH", "HOME", "LANG", "TMPDIR")}
        r = subprocess.run(argv, cwd=td, capture_output=True, text=True, timeout=timeout, env=env)
        info = None
        try:
            info = json.loads(r.stdout)
        except Exception:
            pass
        if r.returncode != 0 or not (td / "model.glb").exists() or (info is not None and not info.get("ok", True)):
            msg = (info or {}).get("error") or (info or {}).get("text") or r.stderr or r.stdout
            err = RuntimeError(f"sculta exit {r.returncode}: {str(msg).strip()[:400]}")
            err.log = f"$ {' '.join(argv)}\n--- stdout\n{r.stdout[-6000:]}\n--- stderr\n{r.stderr[-4000:]}"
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


def _glb_file(v, pd, cache_root):
    """A ready-made GLB given as src (project-relative or absolute)."""
    import hashlib
    p = Path(str(v["src"])).expanduser()
    cands = [p] if p.is_absolute() else [pd / p, pd / "sources" / p, pd / "assets" / p]
    f = next((c for c in cands if c.exists()), None)
    if f is None:
        raise FileNotFoundError(f"model file missing: {v['src']}")
    if f.suffix.lower() != ".glb":
        raise ValueError(f"model3d src must be a .glb (got {f.suffix})")
    data = f.read_bytes()
    if data[:4] != b"glTF":
        raise ValueError(f"{f.name} is not a binary glTF file")
    key = "g" + hashlib.sha256(data).hexdigest()[:15]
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
            try:
                if isinstance(v.get("model"), str) and v["model"].strip():
                    key, out, cached, secs = _sculta_build(v["model"], cache_root, timeout)
                elif isinstance(v.get("src"), str) and not v["src"].startswith("assets/models/"):
                    key, out, cached, secs = _glb_file(v, pd, cache_root)
                elif str(v.get("src", "")).startswith("assets/models/"):
                    keep.add(Path(v["src"]).name); continue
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
                v.update({"src": f"assets/models/{key}.glb.js", "lib": f"assets/vendor/{THREE_LIB.name}", "_unit": info.get("unit", 1.0), "_parts": info.get("parts", [])})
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
