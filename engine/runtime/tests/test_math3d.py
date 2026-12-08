"""math3d runtime tests (49-math3d.js: surface3d, vectors3d, neural_net3d, points3d), in a real GPU Chrome:
  * every case renders (no runtime errors, the WebGL canvas is not empty)
  * random-seek determinism: the same t gives identical pixels however it was reached
  * no single-frame pops: dense frame-to-frame differences stay continuous (no frame jumps far more than its neighbours)
  * the subject (camera fit points) stays inside the stage; labels stay inside the stage, off the title and the captions band
  * text sizes: 3D labels and the shared mathshort text keep their minimum sizes
  * hostile spec values are inert: markup in every text field, bad colours, huge / NaN / string numbers, formula strings,
    oversized arrays — no script runs, no element is injected, nothing hangs
Run: ~/VideoStudio/.venv/bin/python engine/runtime/tests/test_math3d.py [--shots DIR]"""
import io
import json
import shutil
import sys
import tempfile
import time
from pathlib import Path

from PIL import Image, ImageChops, ImageStat
from playwright.sync_api import sync_playwright

R = Path(__file__).resolve().parents[1]
THREE = R / "vendor" / "three" / "three-r187.min.js"
DUR = 8.0

CASES = {
    "surface/valley": {"type": "surface3d", "fn": "valley", "lr": .12, "start": [-2.3, 1.2], "iters": 14},
    "surface/lr3": {"type": "surface3d", "fn": "bowl", "b": 3, "iters": 14, "start": [-2, 1], "runs": [{"lr": .03}, {"lr": .35}, {"lr": .8}]},
    "surface/momentum": {"type": "surface3d", "fn": "two_minima", "iters": 40, "runs": [{"lr": .3, "label": "plain"}, {"lr": .3, "momentum": .85, "label": "momentum"}]},
    "surface/saddle": {"type": "surface3d", "fn": "saddle", "lr": .15, "iters": 40, "start": [-2.6, .004], "layout": "b"},
    "surface/ripples": {"type": "surface3d", "fn": "ripples", "lr": .1, "iters": 24, "start": [-2.6, .2], "titleStyle": "rule"},
    "surface/rosenbrock": {"type": "surface3d", "fn": "rosenbrock", "lr": .02, "momentum": .8, "iters": 60},
    "surface/sgd": {"type": "surface3d", "fn": "bowl", "lr": .1, "noise": .8, "seed": 4},
    "vectors/transform": {"type": "vectors3d", "mode": "transform", "matrix": [[1.5, 1, 0], [0, 1, 0], [0, .5, 1.2]], "vectors": [{"v": [1, 1, 1]}]},
    "vectors/cross": {"type": "vectors3d", "mode": "cross"},
    "vectors/eigen": {"type": "vectors3d", "mode": "eigen", "layout": "c"},
    "vectors/span": {"type": "vectors3d", "mode": "span"},
    "vectors/project": {"type": "vectors3d", "mode": "project"},
    "vectors/vectors": {"type": "vectors3d", "mode": "vectors", "vectors": [[2, 1, 1.5], [-1, 2, .5]]},
    "net/both": {"type": "neural_net3d", "layers": [3, 4, 4, 2], "outputs": ["cat", "dog"], "inputs": ["ears", "fur", "size"], "target": 1},
    "net/wide": {"type": "neural_net3d", "layers": [4, 8, 6, 3], "mode": "forward", "activation": "tanh"},
    "points/kmeans": {"type": "points3d", "mode": "kmeans", "k": 3},
    "points/pca": {"type": "points3d", "mode": "pca"},
    "points/classify": {"type": "points3d", "mode": "classify", "classes": ["cats", "dogs"]},
    "points/knn": {"type": "points3d", "mode": "knn", "kn": 5},
}
LAND = ["surface/lr3", "vectors/transform", "net/both", "points/pca"]
HOSTILE = "<img src=x onerror=\"window.__pwned=1\"><script>window.__pwned=1</script>"
HOSTILE_CASES = {
    "surface": {"type": "surface3d", "fn": "process.exit(1)||x*x", "a": "1e309", "b": float("nan") if False else "NaN", "rot": 1e300, "height": -5, "grid": 1e9,
                "iters": 1e12, "lr": "9e99", "momentum": 7, "noise": -3, "seed": "x", "start": ["1e400", None], "domain": "<b>", "az": "javascript:alert(1)",
                "runs": [{"lr": 1e9, "label": HOSTILE, "color": "red;background:url(http://x)"}, {"lr": "abc", "color": "var(--x);}"}] * 5, "contours": HOSTILE,
                "steps": [{"cap": HOSTILE, "read": HOSTILE, "it": [1e9, -5], "grad": 99, "on": [HOSTILE]}]},
    "vectors": {"type": "vectors3d", "mode": "<svg onload=alert(1)>", "matrix": [["1e999", "x", None], [1e308, -1e308, 2], [0]], "names": [HOSTILE, HOSTILE, HOSTILE],
                "vectors": [{"v": [1e9, "NaN", None], "label": HOSTILE, "color": "url(javascript:x)"}] * 20},
    "net": {"type": "neural_net3d", "layers": [1e6, -3, "x", 50, 50, 50, 50, 50], "inputs": [HOSTILE] * 20, "outputs": [HOSTILE] * 20, "activation": "eval",
            "input": ["1e400"] * 50, "target": 1e9, "lr": "Infinity", "seed": -1, "mode": HOSTILE, "steps": [{"f": 1e9, "b": -9, "hl": [HOSTILE, 1e9], "cap": HOSTILE}]},
    "points": {"type": "points3d", "mode": "kmeans", "points": [[1e9, "x", None, 99]] * 20 + [[i % 7, i % 5, i % 3, i] for i in range(5000)], "k": 1e9,
               "init": [[HOSTILE]], "classes": [HOSTILE] * 9, "query": ["1e999"], "kn": 1e9},
    "points_knn": {"type": "points3d", "mode": "knn", "clusters": [{"center": [1e9, 0, 0], "n": 1e9, "spread": -1}] * 9, "classes": [HOSTILE] * 5, "kn": "lots"},
}


def page_html(spec, dur=DUR):
    tl = {"total": dur * len(spec["scenes"]), "fps": 30, "scenes": [{"id": f"s{i}", "start": i * dur, "dur": dur, "phrases": [], "cues": {}} for i in range(len(spec["scenes"]))], "captions": []}
    safe = lambda o: json.dumps(o).replace("</", "<\\/")
    return (f"<!DOCTYPE html><html><head><meta charset='utf-8'><style>{(R / 'themes.css').read_text()}</style></head>"
            f"<body style='margin:0'><div id='stage'></div><script>window.__SPEC={safe(spec)};window.__TL={safe(tl)};window.__errors=[];window.__pwned=0;</script>"
            f"<script>{(R / 'runtime.js').read_text()}</script></body></html>")


def spec_with(visual, fmt="vertical"):
    w, h = (1080, 1920) if fmt == "vertical" else (1920, 1080)
    v = {"title": "Test title", "subtitle": "a subtitle", **visual}
    return {"title": "t", "format": fmt, "theme": "chalk", "_w": w, "_h": h, "_fps": 30, "captionStyle": "none", "scenes": [{"visual": v}]}


PROBE = "() => JSON.parse(JSON.stringify((window.__m3Probe || [])[0] || null))"
HEAD = "() => { const e = document.querySelector('.ms-head'); if (!e) return null; const r = e.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; }"
SIZES = """() => { const out = [], root = document.querySelector('.ms-root');
  for (const c of ['ms-title', 'ms-sub', 'ms-read', 'ms-state', 'ms-note']) { const e = root.querySelector('.' + c); if (e && e.textContent.trim()) out.push([c, parseFloat(getComputedStyle(e).fontSize)]); }
  for (const e of root.querySelectorAll('.m3-lab text')) { const m = e.getScreenCTM(); out.push(['label', parseFloat(e.style.fontSize || getComputedStyle(e).fontSize) * Math.hypot(m.a, m.b)]); }
  return out; }"""
MINPX = {"ms-title": 84, "ms-sub": 40, "ms-read": 44, "ms-state": 52, "ms-note": 30, "label": 34}
MINPX_LAND = {"ms-title": 60, "ms-sub": 32, "ms-read": 32, "ms-state": 40, "ms-note": 28, "label": 26}


def overlap(a, b):
    return max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))


def main():
    shots = Path(sys.argv[sys.argv.index("--shots") + 1]) if "--shots" in sys.argv else None
    if shots:
        shots.mkdir(parents=True, exist_ok=True)
    fails, checks = 0, 0
    perf = {}

    def bad(*a):
        nonlocal fails
        fails += 1
        print("FAIL", *a)

    d = Path(tempfile.mkdtemp())
    (d / "assets" / "vendor").mkdir(parents=True)
    shutil.copy2(THREE, d / "assets" / "vendor" / THREE.name)
    f = d / "a.html"
    args = ["--font-render-hinting=none", "--hide-scrollbars", "--disable-lcd-text"]
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome", args=args)

        def run_case(name, vis, fmt):
            nonlocal checks
            w, h = (1080, 1920) if fmt == "vertical" else (1920, 1080)
            pg = b.new_page(viewport={"width": w, "height": h})
            f.write_text(page_html(spec_with(vis, fmt)))
            pg.goto(f.as_uri())
            pg.wait_for_function("window.__ready===true", timeout=30000)
            seek = lambda t: pg.evaluate(f"async()=>{{await window.seek({t})}}")
            shot = lambda clip=None: Image.open(io.BytesIO(pg.screenshot(clip=clip))).convert("RGB")
            tag = f"{name} [{fmt}]"
            errs = pg.evaluate("window.__errors")
            checks += 1
            if errs:
                bad(tag, "runtime errors", errs[:3])
            head = pg.evaluate(HEAD)
            capTop = h * (1394 / 1920) if fmt == "vertical" else h * .86
            # dense sampling: probe checks at every frame, pops from the frame-to-frame difference
            seek(0)
            pr = pg.evaluate(PROBE)
            if not pr or not pr.get("stage"):
                bad(tag, "no probe (3D stage did not render)")
                pg.close()
                return
            st = pr["stage"]
            clip = {"x": st[0], "y": st[1], "width": st[2] - st[0], "height": st[3] - st[1]}
            diffs, prev, t0, nfr = [], None, time.time(), 0
            fps = 15
            for i in range(int(DUR * fps)):
                t = i / fps
                seek(t)
                nfr += 1
                pr = pg.evaluate(PROBE)
                sj, sg = pr["subject"], pr["stage"]
                tol = 2
                if pr["ia"] >= .999 and (sj[0] < sg[0] - tol or sj[1] < sg[1] - tol or sj[2] > sg[2] + tol or sj[3] > sg[3] + tol):
                    bad(tag, f"t={t:.2f}: subject {[round(x) for x in sj]} leaves the stage {[round(x) for x in sg]}")
                    break
                for L in pr["labels"]:
                    if L[0] < sg[0] - tol or L[1] < sg[1] - tol or L[2] > sg[2] + tol or L[3] > sg[3] + tol:
                        bad(tag, f"t={t:.2f}: label outside the stage {L}")
                        break
                    if head and overlap(L, head) > 4:
                        bad(tag, f"t={t:.2f}: label over the title {L}")
                        break
                    if L[3] > capTop:
                        bad(tag, f"t={t:.2f}: label in the captions band {L}")
                        break
                if pr["minLabelPx"] is not None and pr["minLabelPx"] < (34 if fmt == "vertical" else 26) * min(w, h) / 1080 - .01:
                    bad(tag, f"label size {pr['minLabelPx']}")
                im = shot(clip).resize((int(clip["width"] / 4), int(clip["height"] / 4)), Image.BILINEAR)
                if prev is not None:
                    diffs.append(sum(ImageStat.Stat(ImageChops.difference(im, prev)).mean) / 3)
                prev = im
            perf[tag] = (time.time() - t0) / nfr
            checks += 3
            # pops: a frame whose change is far above both neighbours (a jump, not a move); the opening draw-on is skipped
            for i in range(int(fps * 1.6), len(diffs) - 1):
                a, m, c = diffs[i - 1], diffs[i], diffs[i + 1]
                if m > 6 and m > 4 * max(a, c, .4):
                    bad(tag, f"pop at t≈{(i + 1) / fps:.2f}s: frame diff {m:.2f} vs neighbours {a:.2f}, {c:.2f}")
            # non-empty: the stage has drawn pixels near the end (the last half second is the scene's fade-out)
            seek(DUR * .8)
            last = shot(clip)
            checks += 1
            if max(ImageStat.Stat(last).stddev) < 6:
                bad(tag, "stage looks empty")
            if shots:
                last.save(shots / f"{name.replace('/', '_')}_{fmt}.png")
            # random-seek determinism
            checks += 1
            for t in (2.37, 5.1, 6.93):
                seek(t)
                a1 = shot(clip)
                seek(.4)
                seek(7.6)
                seek(t)
                a2 = shot(clip)
                dd = ImageChops.difference(a1, a2).getbbox()
                if dd:
                    mx = max(e[1] for e in ImageChops.difference(a1, a2).getextrema())
                    bad(tag, f"t={t}: not deterministic after random seeks (max channel diff {mx}, box {dd})")
                    break
            # text sizes (shared mathshort text + 3D labels)
            checks += 1
            mins = MINPX if fmt == "vertical" else MINPX_LAND
            for kind, px in pg.evaluate(SIZES):
                lim = mins.get(kind, 0) * min(w, h) / 1080
                if px < lim - .6:
                    bad(tag, f"{kind} text {px:.1f}px < {lim:.0f}px")
                    break
            pg.close()

        for name, vis in CASES.items():
            run_case(name, vis, "vertical")
        for name in LAND:
            run_case(name, CASES[name], "landscape")

        # hostile inputs: inert, bounded, no injection
        for name, vis in HOSTILE_CASES.items():
            checks += 1
            pg = b.new_page(viewport={"width": 1080, "height": 1920})
            v = {**vis, "title": HOSTILE, "subtitle": HOSTILE}
            f.write_text(page_html(spec_with(v)))
            t0 = time.time()
            pg.goto(f.as_uri())
            pg.wait_for_function("window.__ready===true", timeout=30000)
            for t in (0, 2, 5, 7.9):
                pg.evaluate(f"async()=>{{await window.seek({t})}}")
            el = time.time() - t0
            res = pg.evaluate("""() => ({ pwned: window.__pwned, img: document.querySelectorAll('#stage img, #stage script, .m3-lab foreignObject, .m3-lab image').length,
                 steps: (window.__m3Steps(window.__SPEC.scenes[0].visual) || []).length, errs: window.__errors.slice(0, 3),
                 lab: [...document.querySelectorAll('.m3-lab text')].map(t => t.textContent).join(' | ').slice(0, 300),
                 style: [...document.querySelectorAll('.m3-lab text')].some(t => /url\\(|javascript|;\\s*background/i.test(t.getAttribute('style') || '')) })""")
            if res["pwned"] or res["img"]:
                bad("hostile", name, "markup executed or injected", res)
            if res["style"]:
                bad("hostile", name, "colour value reached a style attribute", res)
            if not (0 < res["steps"] <= 60):
                bad("hostile", name, "step count out of bounds", res["steps"])
            if el > 25:
                bad("hostile", name, f"took {el:.1f}s (bounded inputs should stay fast)")
            if any("math3d" in e and "Error" in e for e in res["errs"]):
                bad("hostile", name, "runtime exception", res["errs"])
            pg.close()
        b.close()
    print("render s/frame (incl. probe + screenshot):", json.dumps({k: round(v, 3) for k, v in perf.items()}))
    print(f"{checks - fails}/{checks} checks passed" if not fails else f"{fails} FAILED of {checks}")
    shutil.rmtree(d, ignore_errors=True)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
