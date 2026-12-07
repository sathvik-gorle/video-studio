"""Manim bridge: render a Manim scene (raw code or a manim_lib template) to a JPEG frame sequence.

    studio manim-test <file.py> [Scene] [--dur 8] [--cues '{"phrase": 2.5}'] [--res 1280x720] [--theme midnight]
    studio manim-test --template attention --args '{"tokens": [...]}'

Used by engine/prebuild.py for `{"type":"manim", ...}` visuals. Frames are cached by content hash under
<project>/cache/manim/<key>/frames/%05d.jpg; the final frame is held until the scene's duration.
"""
import hashlib, json, math, os, re, shutil, subprocess, sys, time
from pathlib import Path

ENGINE = Path(__file__).resolve().parent.parent
if str(ENGINE) not in sys.path:
    sys.path.insert(0, str(ENGINE))
LIB = ENGINE / "manim_lib"
PY = sys.executable
DEFAULT_PALETTE = {"bg": "#0b0f1a", "fg": "#f2f4fa", "muted": "#9aa3b8", "acc": "#7c6cff", "acc2": "#33d6ff",
                   "c3": "#ff7ab6", "c4": "#ffd166"}


class ManimError(RuntimeError):
    def __init__(self, msg, log=""):
        super().__init__(msg)
        self.log = log


def log(*a):
    print("[studio]", *a, flush=True)


def lib_hash():
    h = hashlib.sha1()
    for f in sorted(LIB.glob("*.py")):
        h.update(f.read_bytes())
    return h.hexdigest()[:10]


def manim_version():
    try:
        from importlib.metadata import version
        return version("manim")
    except Exception:
        return "?"


_FONTS = None


def _installed_fonts():
    global _FONTS
    if _FONTS is None:
        try:
            out = subprocess.run(["fc-list", ":", "family"], capture_output=True, text=True, timeout=20).stdout
            _FONTS = {f.strip().lower() for line in out.splitlines() for f in line.split(",")}
        except Exception:
            _FONTS = set()
    return _FONTS


def _pick_font(stack):
    fams = [f.strip().strip("'\"") for f in stack.split(",")]
    inst = _installed_fonts()
    for f in fams:
        if f.lower() in inst:
            return f
    generic = fams[-1].lower() if fams else ""
    if "serif" == generic or any("katex" in f.lower() or "modern" in f.lower() for f in fams):
        return "Times New Roman"
    if "monospace" == generic:
        return "Menlo"
    return None


def theme_palette(theme="midnight", overrides=None):
    """Palette for Manim clips from the runtime theme (engine/runtime/src/themes.css or themes.css, aliases from
    catalog.json): bg fg muted acc acc2 c3 c4 + the semantic math colours (blue teal green yellow red purple orange)
    and the theme's body/display fonts. Flat colours only; spec theme overrides (accent, accent2, bgColor, fg) win."""
    pal = dict(DEFAULT_PALETTE)
    rt = ENGINE / "runtime"
    try:
        cat = json.loads((rt / "catalog.json").read_text())
        theme = cat.get("theme_aliases", {}).get(theme, theme)
    except Exception:
        pass
    for css_f in (rt / "src" / "themes.css", rt / "themes.css"):
        try:
            css = css_f.read_text()
        except Exception:
            continue
        m = re.search(r"\.theme-" + re.escape(theme) + r"\s*\{([^}]*)\}", css)
        if not m:
            continue
        vars_ = dict((k, v.strip()) for k, v in re.findall(r"--([\w-]+)\s*:\s*([^;]+);", m.group(1)))
        def col(*names):
            for n in names:
                v = vars_.get(n, "")
                if re.fullmatch(r"#[0-9a-fA-F]{6}", v):
                    return v
                if re.fullmatch(r"#[0-9a-fA-F]{3}", v):
                    return "#" + "".join(c * 2 for c in v[1:])
            return None
        for key, names in (("bg", ("bg",)), ("fg", ("fg",)), ("muted", ("muted",)), ("acc", ("acc",)), ("acc2", ("acc2",)),
                           ("c3", ("c3", "m-teal", "m-green")), ("c4", ("c4", "m-yellow", "m-orange")),
                           ("blue", ("m-blue",)), ("teal", ("m-teal",)), ("green", ("m-green",)), ("yellow", ("m-yellow",)),
                           ("red", ("m-red",)), ("purple", ("m-purple",)), ("orange", ("m-orange",))):
            c = col(*names)
            if c:
                pal[key] = c
        for key, var in (("font", "font-body"), ("font_display", "font-display")):
            if vars_.get(var):
                f = _pick_font(vars_[var])
                if f:
                    pal[key] = f
        break
    for k, v in (overrides or {}).items():
        if isinstance(v, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", v):
            pal[k] = v
    return pal


def scene_source(visual):
    """Return (code, scene_name) for a manim visual (raw code or template)."""
    if visual.get("template"):
        import importlib.util
        spec = importlib.util.spec_from_file_location("_studio_manim_catalog", LIB / "catalog.py")
        cat = importlib.util.module_from_spec(spec); spec.loader.exec_module(cat)
        name = cat.resolve(visual["template"])
        if not name:
            raise ManimError(f"unknown manim template '{visual['template']}' (have: {', '.join(sorted(cat.CLASSES))})")
        cls = cat.CLASSES[name]
        return f"from manim_lib import templates as _t\n\n\nclass StudioClip(_t.{cls}):\n    pass\n", "StudioClip"
    code = visual.get("code") or ""
    if not code.strip():
        raise ManimError("manim visual has neither 'code' nor 'template'")
    name = visual.get("scene")
    if not name:
        m = re.search(r"^class\s+(\w+)\s*\(\s*[\w.]*(Scene|StudioScene)\w*\s*\)", code, re.M)
        if not m:
            raise ManimError("could not find a Scene class in the manim code (set 'scene')")
        name = m.group(1)
    return code, name


def build_file(code, duration, cues, palette, args, phrases, w, h, fps):
    header = (
        "# generated by studio prebuild\n"
        "import sys\n"
        f"sys.path.insert(0, {str(ENGINE)!r})\n"
        "from manim import *\n"
        "import manim_lib as studio_lib\n"
        "from manim_lib import *\n"
        f"DURATION = {float(duration)!r}\n"
        f"CUES = {json.dumps(cues or {})}\n"
        f"PHRASES = {json.dumps(phrases or [])}\n"
        f"PALETTE = {json.dumps(palette)}\n"
        f"ARGS = json_args = __import__('json').loads({json.dumps(json.dumps(args or {}))})\n"
        f"WIDTH, HEIGHT, FPS = {w}, {h}, {fps}\n"
        "studio_lib.setup(DURATION, CUES, PALETTE, ARGS, PHRASES)\n"
        "config.background_color = PALETTE['bg']\n\n"
    )
    return header + code


def clip_key(src, w, h, fps, duration):
    return hashlib.sha1(f"{src}|{w}x{h}@{fps}|{duration:.2f}|{lib_hash()}|{manim_version()}".encode()).hexdigest()[:16]


def _last_error(text):
    lines = [l for l in text.splitlines() if l.strip()]
    tb = [i for i, l in enumerate(lines) if "Traceback" in l or "│" in l]
    errs = [l for l in lines if re.search(r"(Error|Exception)\b", l) and not l.strip().startswith("File")]
    msg = errs[-1].strip() if errs else (lines[-1].strip() if lines else "unknown error")
    return re.sub(r"\s+", " ", msg.strip("│ ").strip())[:400]


def render_clip(visual, cache_root, w, h, fps, duration, cues=None, palette=None, phrases=None, timeout=900):
    """Render to cache_root/<key>/frames; returns dict(key, dir, count, seconds, cached)."""
    code, scene = scene_source(visual)
    palette = palette or DEFAULT_PALETTE
    args = visual.get("args") or {}
    duration = max(.5, float(duration))
    scale = float(visual.get("scale", os.environ.get("STUDIO_MANIM_SCALE", 1.0)))
    rw, rh = int(round(w * scale / 2) * 2), int(round(h * scale / 2) * 2)
    src = build_file(code, duration, cues, palette, args, phrases, rw, rh, fps)
    key = clip_key(src + scene, rw, rh, fps, duration)
    d = Path(cache_root) / key
    fdir = d / "frames"
    n = int(math.ceil(duration * fps))
    meta = d / "meta.json"
    if meta.exists() and len(list(fdir.glob("*.jpg"))) >= n:
        m = json.loads(meta.read_text())
        return {**m, "dir": str(fdir), "cached": True}
    err_f = d / "error.json"
    if err_f.exists() and not os.environ.get("STUDIO_MANIM_RETRY"):   # same code failed before: don't re-run it
        e = json.loads(err_f.read_text())
        raise ManimError(e["error"] + " (cached failure; edit the scene or set STUDIO_MANIM_RETRY=1)", e.get("log", ""))
    if d.exists():
        shutil.rmtree(d, ignore_errors=True)
    d.mkdir(parents=True)
    (d / "scene.py").write_text(src)
    t0 = time.time()
    env = dict(os.environ, PYTHONPATH=str(ENGINE) + os.pathsep + os.environ.get("PYTHONPATH", ""), PYTHONWARNINGS="ignore")
    cmd = [PY, "-m", "manim", "render", "scene.py", scene, "-r", f"{rw},{rh}", "--fps", str(fps), "--format", "mp4",
           "--media_dir", "media", "-o", "clip", "--disable_caching", "-v", "WARNING", "--progress_bar", "none"]
    try:
        r = subprocess.run(cmd, cwd=d, capture_output=True, text=True, timeout=timeout, env=env)
    except subprocess.TimeoutExpired:
        raise ManimError(f"manim timed out after {timeout}s", "")
    out = (r.stdout or "") + "\n" + (r.stderr or "")
    (d / "manim.log").write_text(out)
    mp4s = sorted((d / "media").rglob("clip.mp4"))
    if r.returncode != 0 or not mp4s:
        msg = _last_error(out)
        err_f.write_text(json.dumps({"error": msg, "log": out[-20000:]}))
        raise ManimError(msg, out)
    fdir.mkdir()
    # frames: hold the last frame until the scene duration; truncate anything longer
    fr = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(mp4s[0]), "-vf", f"fps={fps},tpad=stop_mode=clone:stop_duration={duration + 1:.2f}",
                         "-frames:v", str(n), "-q:v", "3", str(fdir / "%05d.jpg")], capture_output=True, text=True)
    count = len(list(fdir.glob("*.jpg")))
    if fr.returncode != 0 or count == 0:
        raise ManimError("ffmpeg frame extraction failed: " + fr.stderr[-300:], fr.stderr)
    probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(mp4s[0])], capture_output=True, text=True)
    anim = float(probe.stdout.strip() or 0)
    if anim > duration + .1:
        log(f"  note: animation is {anim:.1f}s but the scene is {duration:.1f}s — truncated (use DURATION/self.beat to pace it)")
    shutil.rmtree(d / "media", ignore_errors=True)   # keep only frames + scene.py + log
    m = {"key": key, "count": count, "fps": fps, "w": rw, "h": rh, "duration": duration, "anim_seconds": round(anim, 2),
         "seconds": round(time.time() - t0, 1), "scene": scene}
    meta.write_text(json.dumps(m))
    return {**m, "dir": str(fdir), "cached": False}


def contact_sheet(frames_dir, out, n=6):
    from PIL import Image, ImageDraw
    fs = sorted(Path(frames_dir).glob("*.jpg"))
    if not fs:
        return None
    pick = [fs[min(len(fs) - 1, int(i * (len(fs) - 1) / max(1, n - 1)))] for i in range(n)]
    ims = [Image.open(p) for p in pick]
    tw = 640
    th = int(ims[0].height * tw / ims[0].width)
    cols = 3
    rows = math.ceil(len(ims) / cols)
    sheet = Image.new("RGB", (cols * tw + (cols + 1) * 8, rows * (th + 30) + 8), (20, 20, 24))
    dr = ImageDraw.Draw(sheet)
    for i, (im, p) in enumerate(zip(ims, pick)):
        x, y = 8 + (i % cols) * (tw + 8), 8 + (i // cols) * (th + 30)
        sheet.paste(im.resize((tw, th)), (x, y))
        dr.text((x + 4, y + th + 6), f"frame {p.stem}", fill=(220, 220, 230))
    sheet.save(out, quality=88)
    return out


def cmd_manim_test(a):
    home = Path(os.environ.get("STUDIO_HOME", Path.home() / "VideoStudio")).expanduser()
    w, h = (int(x) for x in a.res.lower().split("x"))
    if a.template:
        visual = {"template": a.template, "args": json.loads(a.args or "{}")}
        name = a.template
    else:
        if not a.file:
            print("give a .py file or --template NAME", file=sys.stderr); sys.exit(2)
        visual = {"code": Path(a.file).read_text(), "scene": a.scene}
        name = Path(a.file).stem + (("-" + a.scene) if a.scene else "")
    pal = theme_palette(a.theme)
    cues = json.loads(a.cues) if a.cues else {}
    root = home / "manim-test"
    t0 = time.time()
    try:
        res = render_clip(visual, root / "cache", w, h, a.fps, a.dur, cues, pal)
    except ManimError as e:
        print(f"[studio] MANIM ERROR: {e}", file=sys.stderr)
        if e.log:
            print("\n".join(e.log.strip().splitlines()[-25:]), file=sys.stderr)
        sys.exit(1)
    out = root / f"{re.sub(r'[^A-Za-z0-9_-]+', '-', name)}.jpg"
    contact_sheet(res["dir"], out)
    log(f"{'cached' if res['cached'] else 'rendered'} {res['count']} frames {res['w']}x{res['h']}@{res['fps']} "
        f"(animation {res.get('anim_seconds')}s, render {res.get('seconds')}s, wall {time.time() - t0:.1f}s)")
    log(f"frames: {res['dir']}")
    log(f"contact sheet: {out}")


def register(sub):
    a = sub.add_parser("manim-test", help="render a Manim scene/template to frames + contact sheet for quick iteration")
    a.add_argument("file", nargs="?")
    a.add_argument("scene", nargs="?")
    a.add_argument("--template")
    a.add_argument("--args", help="JSON args for --template")
    a.add_argument("--dur", type=float, default=8.0)
    a.add_argument("--cues", help='JSON {"phrase": seconds}')
    a.add_argument("--res", default="1280x720")
    a.add_argument("--fps", type=int, default=30)
    a.add_argument("--theme", default="midnight")
    a.set_defaults(func=cmd_manim_test)


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(prog="manim_clip")
    sp = ap.add_subparsers(dest="cmd", required=True)
    register(sp)
    x = ap.parse_args()
    x.func(x)
