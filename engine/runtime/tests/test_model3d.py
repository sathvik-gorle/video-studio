"""model3d tests: prebuild safety/fallbacks (Sculta called as an external tool) and runtime determinism.
Run: ~/VideoStudio/.venv/bin/python engine/runtime/tests/test_model3d.py
The render checks are skipped when Sculta is not installed (the fallback checks still run)."""
import json, sys, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright

R = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R.parent))
import prebuild  # noqa: E402

GEARS = 'units("mm")\npinion = gear(12, module=2, h=8, bore=3)\nwheel = gear(24, module=2, h=8, bore=5) | rot(0, 0, 7.5) | move(36, 0, 0)'


def spec_of(visual, dur=6):
    return {"title": "t", "format": "landscape", "theme": "slate", "_w": 1280, "_h": 720, "_fps": 30,
            "scenes": [{"id": "s1", "visual": visual}]}, {"total": dur, "fps": 30, "scenes": [{"id": "s1", "start": 0, "dur": dur, "phrases": [], "cues": {}}], "captions": []}


def run_prebuild(visual, pd, sculta=True):
    spec, tl = spec_of(visual)
    (pd / "render").mkdir(parents=True, exist_ok=True)
    (pd / "timeline.json").write_text(json.dumps(tl))
    real = prebuild.sculta_pkg
    if not sculta:
        prebuild.sculta_pkg = lambda: None
    try:
        prebuild.prebuild(spec, pd, pd / "render")
    finally:
        prebuild.sculta_pkg = real
    return spec, tl


def page(pd, spec, tl):
    safe = lambda o: json.dumps(o).replace("</", "<\\/")
    f = pd / "render" / "t.html"
    f.write_text(f"<!DOCTYPE html><html><head><meta charset='utf-8'><style>{(R / 'themes.css').read_text()}</style></head>"
                 f"<body><div id='stage'></div><script>window.__SPEC={safe(spec)};window.__TL={safe(tl)};window.__errors=[];window.__pwned=0;</script>"
                 f"<script>{(R / 'runtime.js').read_text()}</script></body></html>")
    return f.as_uri()


def main():
    fails, checks = 0, 0

    def check(ok, msg):
        nonlocal fails, checks
        checks += 1
        if not ok:
            fails += 1; print("FAIL", msg)

    d = Path(tempfile.mkdtemp())
    has_type = lambda x, t: (isinstance(x, dict) and (x.get("type") == t or any(has_type(y, t) for y in x.values()))) or (isinstance(x, list) and any(has_type(y, t) for y in x))
    # 1. hostile sources are refused by the lexer before Sculta runs, and the scene falls back
    for bad in ['x = load("/etc/passwd")', 'x = box(1,1,1)\nexport("/tmp/x.glb")', 'units("../../etc")\nx = box(1,1,1)']:
        spec, _ = run_prebuild({"type": "model3d", "heading": "H", "model": bad}, d / "p1")
        v = spec["scenes"][0]["visual"]
        check(v["type"] != "model3d" and (d / "p1" / "logs" / "models" / "s1.log").exists(), f"hostile source not refused: {bad!r} -> {v}")
    # 2. Sculta absent -> graceful fallback
    spec, _ = run_prebuild({"type": "model3d", "heading": "H", "model": GEARS}, d / "p2", sculta=False)
    check(spec["scenes"][0]["visual"]["type"] != "model3d", "missing Sculta did not fall back")
    # 3. src paths: absolute, ~, traversal, fake prebuilt names, symlinks out of the project -> fallback, never passed through
    outside = d / "outside.glb"; outside.write_bytes(b"glTF" + b"\0" * 40)
    (d / "p5").mkdir(); (d / "p5" / "link.glb").symlink_to(outside)
    for src in ["/etc/passwd", str(outside), "~/x.glb", "../outside.glb", "assets/models/../../x.js", "assets/models/0123456789abcdef.glb.js",
                "assets/models/0123456789abcdef.glb.js?x=1", "link.glb", "https://example.com/x.glb"]:
        spec, _ = run_prebuild({"type": "model3d", "heading": "H", "src": src, "lib": "https://example.com/evil.js", "poster": "https://example.com/p.png"}, d / "p5")
        v = spec["scenes"][0]["visual"]
        check(v["type"] != "model3d" and "lib" not in v, f"bad src passed through: {src!r} -> {v}")
    # 4. a fallback never smuggles in an unprocessed model3d/manim
    spec, _ = run_prebuild({"type": "model3d", "heading": "H", "src": "/etc/passwd",
                            "fallback": {"type": "split", "left": {"type": "model3d", "src": "assets/models/../../x.js"}, "right": [{"type": "manim", "code": "x"}]}}, d / "p6")
    v = spec["scenes"][0]["visual"]
    check(v["type"] == "split" and not has_type(v, "model3d") and not has_type(v, "manim"), f"fallback kept a prebuild visual: {v}")
    if not prebuild.sculta_pkg():
        print("sculta not installed: skipping render checks"); print(f"{checks} checks, {fails} failed"); sys.exit(1 if fails else 0)
    # 5. the real boundary, with the lexer switched off: the runner has no file loader and never writes where a script says
    import secrets
    probe = Path(tempfile.gettempdir()) / f"m3d-probe-{secrets.token_hex(4)}.glb"
    real_check = prebuild._pipe_check
    prebuild._pipe_check = lambda s: None
    try:
        for bad in ['units("mm")\nx = load("/etc/passwd")', f'x = box(1,1,1)\nexport("{probe}")', f'x = box(1,1,1) | save("{probe}")']:
            try:
                prebuild._sculta_build(bad, d / "p7", 60); ok = False
            except Exception as e:
                ok = "root:" not in str(e) + getattr(e, "log", "")
            check(ok and not probe.exists(), f"runner allowed file access: {bad!r}")
    finally:
        prebuild._pipe_check = real_check
    if sys.platform == "darwin" and Path("/usr/bin/sandbox-exec").exists():   # the OS sandbox on its own
        import subprocess
        td = Path(tempfile.mkdtemp()).resolve(); a = prebuild._sandbox_argv(td, prebuild.sculta_pkg()); n = a.index(prebuild.shutil.which("node"))
        for js in [f"require('fs').writeFileSync('{probe}', 'x')", "require('fs').readFileSync(require('os').userInfo().homedir + '/.zshrc')",
                   "require('net').connect(80, 'example.com').on('error', () => process.exit(3)).on('connect', () => process.exit(0))"]:
            r = subprocess.run(a[:n + 1] + ["-e", js], cwd=td, capture_output=True, text=True, timeout=30)
            check(r.returncode != 0 and not probe.exists(), f"sandbox allowed: {js}")
    # 6. build + cache reuse
    vis = {"type": "model3d", "heading": "Gears", "model": GEARS,
           "steps": [{"action": "spin", "part": "pinion", "speed": 72, "at": 0}, {"action": "spin", "part": "wheel", "speed": -36, "at": 0},
                     {"action": "label", "part": "pinion", "text": "Pinion", "at": .5}]}
    spec, tl = run_prebuild(json.loads(json.dumps(vis)), d / "p3")
    v = spec["scenes"][0]["visual"]
    check(v["type"] == "model3d" and v["src"].endswith(".glb.js") and v["_parts"] == ["pinion", "wheel"], f"build failed: {v}")
    key, _, cached, _ = prebuild._sculta_build(GEARS, d / "p3" / "cache" / "models", 60)
    check(cached, "second build not served from the cache")
    still = json.loads(json.dumps(vis)); still["steps"] = []; still["camera"] = {"drift": 0}
    spec_still, _ = run_prebuild(still, d / "p4")
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome"); pg = b.new_page(viewport={"width": 1280, "height": 720})
        grab = "async t => { await window.seek(t); return document.querySelector('.m3-cv').toDataURL('image/png'); }"
        pg.goto(page(d / "p3", spec, tl)); pg.wait_for_function("window.__ready===true")
        errs = pg.evaluate("window.__errors")
        check(not errs, f"runtime errors: {errs}")
        a1, a3 = pg.evaluate(grab, 1.0), pg.evaluate(grab, 3.0)
        b3, b1 = pg.evaluate(grab, 3.0), pg.evaluate(grab, 1.0)   # different seek order
        check(a1 == b1 and a3 == b3, "frames depend on seek history")
        check(a1 != a3, "spinning gears did not move")
        check(not pg.evaluate("window.__isStatic(2, 2.001)"), "spinning scene reported static")   # tiny span: the progress bar is quantised per pixel
        pg.goto(page(d / "p4", spec_still, tl)); pg.wait_for_function("window.__ready===true")
        check(pg.evaluate("window.__isStatic(2, 2.001)"), "still scene (drift 0, no steps) not reported static")
        # 7. runtime ignores spec-supplied script paths: lib, traversal / remote src, poster
        (d / "p3" / "render" / "x.js").write_text("window.__pwned = 1")
        for src in ["assets/models/../x.js", "https://example.com/x.glb.js", "x.js", v["src"] + "?", "ASSETS/models/" + v["src"][14:]]:
            bad = json.loads(json.dumps(spec)); bv = bad["scenes"][0]["visual"]
            bv.update({"src": src, "lib": "x.js", "poster": "https://example.com/p.png"})
            pg.goto(page(d / "p3", bad, tl)); pg.wait_for_function("window.__ready===true"); pg.evaluate("async()=>{await window.seek(1)}")
            scripts = pg.evaluate("[...document.scripts].map(s => s.getAttribute('src')).filter(Boolean)")
            imgs = pg.evaluate("[...document.images].map(i => i.getAttribute('src'))")
            check(not pg.evaluate("window.__pwned") and scripts == ["assets/vendor/three-r187.min.js"] and not any("example.com" in str(i) for i in imgs),
                  f"runtime loaded spec-named resources for src={src!r}: scripts={scripts} imgs={imgs}")
        # 8. missing three.js -> clear error, no crash
        lib = d / "p3" / "render" / "assets" / "vendor" / "three-r187.min.js"; lib.rename(lib.with_suffix(".bak"))
        pg.goto(page(d / "p3", spec, tl)); pg.wait_for_function("window.__ready===true"); pg.evaluate("async()=>{await window.seek(1)}")
        errs = pg.evaluate("window.__errors")
        check(any("three.js missing" in e for e in errs), f"missing lib not reported: {errs}")
        b.close()
    print(f"{checks} checks, {fails} failed"); sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
