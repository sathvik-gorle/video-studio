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
    real = prebuild.sculta_cmd
    if not sculta:
        prebuild.sculta_cmd = lambda: None
    try:
        prebuild.prebuild(spec, pd, pd / "render")
    finally:
        prebuild.sculta_cmd = real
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
    # 1. hostile source (file access) is refused before Sculta runs, and the scene falls back
    spec, _ = run_prebuild({"type": "model3d", "heading": "H", "model": 'x = load("/etc/passwd")'}, d / "p1")
    v = spec["scenes"][0]["visual"]
    check(v["type"] != "model3d" and (d / "p1" / "logs" / "models" / "s1.log").exists(), f"hostile source not refused: {v}")
    # 2. Sculta absent -> graceful fallback
    spec, _ = run_prebuild({"type": "model3d", "heading": "H", "model": GEARS}, d / "p2", sculta=False)
    check(spec["scenes"][0]["visual"]["type"] != "model3d", "missing Sculta did not fall back")
    if not prebuild.sculta_cmd():
        print("sculta not installed: skipping render checks"); print(f"{checks} checks, {fails} failed"); sys.exit(1 if fails else 0)
    # 3. build + cache reuse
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
        # 4. missing three.js -> clear error, no crash
        bad = json.loads(json.dumps(spec)); bad["scenes"][0]["visual"]["lib"] = "assets/vendor/nope.js"
        pg.goto(page(d / "p3", bad, tl)); pg.wait_for_function("window.__ready===true"); pg.evaluate("async()=>{await window.seek(1)}")
        errs = pg.evaluate("window.__errors")
        check(any("three.js missing" in e for e in errs), f"missing lib not reported: {errs}")
        b.close()
    print(f"{checks} checks, {fails} failed"); sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
