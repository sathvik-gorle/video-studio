"""math3d runtime tests (49-math3d.js: surface3d, vectors3d, neural_net3d, points3d), in a real GPU Chrome:
  * every case renders (no runtime errors, the WebGL canvas is not empty)
  * random-seek determinism: the same t gives identical pixels however it was reached
  * no single-frame pops: dense frame-to-frame differences stay continuous (no frame jumps far more than its neighbours)
  * the subject (camera fit points) stays inside the stage; labels stay inside the stage, off the title and the captions band
  * text sizes: 3D labels and the shared mathshort text keep their minimum sizes
  * text morphs (47-motion.js moTextMorph, every mathshort type): at no sampled moment of a transition are two different
    strings legible on top of each other (every step change of every case, plus known hard pairs)
  * subject fill: the drawn 3D subject spans >= 80 % of the stage width or height at every sampled frame
  * labels: their real rendered boxes stay inside the stage (no edge cropping), off the title and the captions band
  * hostile spec values are inert: markup in every text field, bad colours, huge / NaN / string numbers, formula strings,
    oversized arrays — no script runs, no element is injected, nothing hangs
Run: ~/VideoStudio/.venv/bin/python engine/runtime/tests/test_math3d.py [--shots DIR]"""
import io
import json
import shutil
import os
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
LABRECTS = """() => [...document.querySelectorAll('.m3-lab text')].filter(e => parseFloat(e.style.opacity || '1') > .3).map(e => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom, e.textContent]; })"""
HEAD = "() => { const e = document.querySelector('.ms-head'); if (!e) return null; const r = e.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; }"
SIZES = """() => { const out = [], root = document.querySelector('.ms-root');
  for (const c of ['ms-title', 'ms-sub', 'ms-read', 'ms-state', 'ms-note']) { const e = root.querySelector('.' + c); if (e && e.textContent.trim()) out.push([c, parseFloat(getComputedStyle(e).fontSize)]); }
  for (const e of root.querySelectorAll('.m3-lab text')) { const m = e.getScreenCTM(); out.push(['label', parseFloat(e.style.fontSize || getComputedStyle(e).fontSize) * Math.hypot(m.a, m.b)]); }
  return out; }"""
MINPX = {"ms-title": 60, "ms-sub": 34, "ms-read": 38, "ms-state": 46, "ms-note": 28, "label": 40}   # shared mathshort floors (msFitVert)
MINPX_LAND = {"ms-title": 60, "ms-sub": 32, "ms-read": 30, "ms-state": 40, "ms-note": 28, "label": 28}


MORPH_JS = r"""async (pairs) => {
  const host = document.createElement('div'); host.className = 'ms-root ms-vert m3-root'; host.style.setProperty('--k', (Math.min(innerWidth, innerHeight) / 1080) + 'px');
  host.innerHTML = '<div class="ms-read"></div><div class="ms-state"></div><div class="ms-note"></div>'; document.querySelector('#stage').appendChild(host);
  const bad = []; let n = 0;
  const vis = e => parseFloat(e.style.opacity === '' ? '1' : e.style.opacity) > .12;
  const R = e => { const r = e.getBoundingClientRect(), q = r.height * .14; return [r.left + 1, r.top + q, r.right - 1, r.bottom - q]; };
  for (const [cls, prev, str] of pairs) {
    const el = host.querySelector('.' + cls), m = window.__moMorph(el);
    for (let k = 0; k <= 40; k++) {
      const p = k / 40; m(str, prev, p); n++;
      const boxes = [];
      el.querySelectorAll('.mo-old > .mo-t').forEach(t => { if (vis(t)) boxes.push(['o' + t.dataset.i, t.textContent, R(t)]); });
      el.querySelectorAll('.mo-now > .mo-t').forEach(t => {
        const gl = t.querySelectorAll('.mo-g');
        if (t.__w && gl.length) gl.forEach(g => { if (vis(g)) boxes.push(['n' + t.dataset.i, t.textContent, R(g)]); });
        else if (vis(t)) boxes.push(['n' + t.dataset.i, t.textContent, R(t)]);
      });
      for (let a = 0; a < boxes.length && bad.length < 12; a++) for (let b = a + 1; b < boxes.length; b++) {
        if (boxes[a][0] === boxes[b][0]) continue;
        const A = boxes[a][2], B = boxes[b][2], w = Math.min(A[2], B[2]) - Math.max(A[0], B[0]), h = Math.min(A[3], B[3]) - Math.max(A[1], B[1]);
        if (w <= 0 || h <= 0) continue;
        const f = w * h / Math.max(1, Math.min((A[2] - A[0]) * (A[3] - A[1]), (B[2] - B[0]) * (B[3] - B[1])));
        if (f > .15) { bad.push(`${cls} p=${p.toFixed(3)}: "${boxes[a][1]}" over "${boxes[b][1]}" (${prev.replace(/\n/g, ' / ')} -> ${str.replace(/\n/g, ' / ')})`); break; }
      }
    }
    m.reset(); el.innerHTML = '';
  }
  host.remove();
  return { n, bad };
}"""
MORPH_PAIRS = [
    ["ms-state", "height is the loss", "the gradient points uphill"],
    ["ms-state", "loss 1.745 → 1.144", "loss 1.144 → 0.751"],
    ["ms-state", "loss 2.704 → 2.161", "loss 2.161 → 1.745"],
    ["ms-state", "the most spread at right angles", "what is left is thin"],
    ["ms-state", "the direction of most spread", "the most spread at right angles"],
    ["ms-read", "loss = 2.704\nstep 2", "loss = 2.161\nstep 3"],
    ["ms-read", "PC1: 77%", "PC1: 77%\nPC2: 20%"],
    ["ms-read", "apple 0.49\npear 0.51", "loss = −log 0.51 = 0.68"],
    ["ms-read", "spread = 41.2", "spread = 38.7"],
    ["ms-read", "x = 10", "x = 9.75"],
    ["ms-state", "a b c d", "d c b a"],
]
STEPS_JS = "(v) => (window.__m3Steps(v) || []).map(s => [s.cap || '', s.read || '', s.note || ''])"


def overlap(a, b):
    return max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))


def main():
    shots = Path(sys.argv[sys.argv.index("--shots") + 1]) if "--shots" in sys.argv else None
    if shots:
        shots.mkdir(parents=True, exist_ok=True)
    fails, checks = 0, 0
    perf, fillstat = {}, {}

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
            capTop = h * (.84 - 70 / 1920) if fmt == "vertical" else h * .86   # captionY .84: two caption lines from y 1543
            # dense sampling: probe checks at every frame, pops from the frame-to-frame difference
            seek(0)
            pr = pg.evaluate(PROBE)
            if not pr or not pr.get("stage"):
                bad(tag, "no probe (3D stage did not render)")
                pg.close()
                return
            st = pr["stage"]
            if fmt == "vertical":
                checks += 1
                if st[3] - st[1] < h * .55 - .5:
                    bad(tag, f"stage only {(st[3] - st[1]) / h:.1%} of the frame height (< 55 %)")
                txt = pg.evaluate("() => Math.max(...['ms-head','ms-read','ms-stage','ms-state','ms-note'].map(c => { const e = document.querySelector('.' + c); return e && e.textContent.trim() || c === 'ms-stage' ? e.getBoundingClientRect().bottom : 0; }))")
                if txt > capTop + 1:
                    bad(tag, f"layout reaches y {txt:.0f}, into the captions band (from {capTop:.0f})")
            clip = {"x": st[0], "y": st[1], "width": st[2] - st[0], "height": st[3] - st[1]}
            diffs, prev, t0, nfr, fills = [], None, time.time(), 0, []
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
                if pr["minLabelPx"] is not None and pr["minLabelPx"] < (40 if fmt == "vertical" else 28) * min(w, h) / 1080 - .01:
                    bad(tag, f"label size {pr['minLabelPx']}")
                # labels as rendered (their real ink boxes): fully inside the stage, never cropped at its edge
                for L in pg.evaluate(LABRECTS):
                    if L[0] < sg[0] - tol or L[1] < sg[1] - tol or L[2] > sg[2] + tol or L[3] > sg[3] + tol:
                        bad(tag, f"t={t:.2f}: label '{L[4]}' cropped / outside the stage {[round(x) for x in L[:4]]} vs {[round(x) for x in sg]}")
                        break
                full = shot(clip)
                # subject fill: the drawn subject (labels hidden) spans >= 80 % of the stage width or height
                if pr["ia"] >= .999 and 1.0 < t < DUR - .7:
                    pg.evaluate("document.querySelectorAll('.m3-lab').forEach(e => e.style.visibility = 'hidden')")
                    g = shot(clip).convert("L").resize((int(clip["width"] / 4), int(clip["height"] / 4)), Image.BILINEAR)
                    pg.evaluate("document.querySelectorAll('.m3-lab').forEach(e => e.style.visibility = '')")
                    bb = g.point(lambda x: 255 if x > 34 else 0).getbbox()
                    fw = (bb[2] - bb[0]) / g.width if bb else 0
                    fh = (bb[3] - bb[1]) / g.height if bb else 0
                    fills.append(max(fw, fh))
                    if max(fw, fh) < .8:
                        bad(tag, f"t={t:.2f}: subject fills only {fw:.2f} of the stage width, {fh:.2f} of its height")
                im = full.resize((int(clip["width"] / 4), int(clip["height"] / 4)), Image.BILINEAR)
                if prev is not None:
                    diffs.append(sum(ImageStat.Stat(ImageChops.difference(im, prev)).mean) / 3)
                prev = im
            perf[tag] = (time.time() - t0) / nfr
            fillstat[tag] = round(min(fills), 2) if fills else None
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

        only = os.environ.get("M3_ONLY")  # dev: comma-separated case-name prefixes, layout checks only
        for name, vis in CASES.items():
            if not only or name.startswith(tuple(only.split(","))):
                run_case(name, vis, "vertical")
        for name in LAND:
            if not only or name.startswith(tuple(only.split(","))):
                run_case(name, CASES[name], "landscape")

        if not only:
            # text morphs: every step change of every case, plus known hard pairs, sampled at 41 moments each
            pairs = list(MORPH_PAIRS)
            pg = b.new_page(viewport={"width": 1080, "height": 1920})
            f.write_text(page_html(spec_with(CASES["surface/lr3"])))
            pg.goto(f.as_uri())
            pg.wait_for_function("window.__ready===true", timeout=30000)
            for name, vis in CASES.items():
                st = pg.evaluate(STEPS_JS, vis)
                for a, b2 in zip(st, st[1:]):
                    for k, cls in enumerate(["ms-state", "ms-read", "ms-note"]):
                        if a[k] and b2[k] and a[k] != b2[k]:
                            pairs.append([cls, a[k], b2[k]])
            res = pg.evaluate(MORPH_JS, pairs)
            checks += 1
            if res["bad"]:
                for x in res["bad"]:
                    bad("morph", x)
            print(f"morph: {len(pairs)} transitions, {res['n']} sampled moments, {len(res['bad'])} overlaps")
            pg.close()

        # narration sync: each step is pinned to the spoken word that names it (a word said several times elsewhere —
        # the hook — must not steal it), and the scenes of one visual split the steps between them without gaps or repeats
        for name in [] if only and "sync" not in only.split(",") else ["surface/valley", "points/kmeans", "net/both", "vectors/eigen"]:
            checks += 1
            vis = dict(CASES[name])
            sp = spec_with(vis)
            n_sc, dur = 3, 7.0
            sp["scenes"] = [{"visual": {**sp["scenes"][0]["visual"], "span": [i / n_sc, (i + 1) / n_sc]}} for i in range(n_sc)]
            f.write_text(page_html(sp, dur))
            pg = b.new_page(viewport={"width": 1080, "height": 1920})
            pg.goto(f.as_uri())
            pg.wait_for_function("window.__ready===true", timeout=30000)
            keys = pg.evaluate("([v]) => window.__m3Sync(v, 0).keys", [sp["scenes"][0]["visual"]])
            pg.close()
            N = len(keys)
            own = {}
            for i in range(1, N):
                others = set().union(*[set(k) for j, k in enumerate(keys) if j != i])
                u = [k for k in keys[i] if k not in others and len(k) >= 5]
                if u:
                    own[i] = u[0]
            # words: a hook that says every step word once (decoys), then the steps' words in order, spread over the visual
            words, t = [], .3
            for i in sorted(own):
                words.append({"w": own[i], "s": round(t, 2)}); t += .25
            want = {}
            t = 3.0
            for i in sorted(own):
                words += [{"w": "and", "s": round(t - .6, 2)}, {"w": own[i], "s": round(t, 2)}]
                want[i] = round(t, 2); t += (n_sc * dur - 4) / max(1, len(own))
            tl = {"total": dur * n_sc, "fps": 30, "scenes": [{"id": f"s{i}", "start": i * dur, "dur": dur, "phrases": [], "cues": {}} for i in range(n_sc)],
                  "captions": [{"start": 0, "end": dur * n_sc, "text": "x", "words": words}]}
            safe = lambda o: json.dumps(o).replace("</", "<\\/")
            html = page_html(sp, dur).replace("window.__TL=", "window.__TL=" + safe(tl) + ";window.__TL0=", 1)
            f.write_text(html)
            pg = b.new_page(viewport={"width": 1080, "height": 1920})
            pg.goto(f.as_uri())
            pg.wait_for_function("window.__ready===true", timeout=30000)
            res = pg.evaluate("([v, n]) => Array.from({length: n}, (_, i) => window.__m3Sync(v, i).sy)", [sp["scenes"][0]["visual"], n_sc])
            pg.close()
            if not all(res):
                bad(name, "sync: no word-timed plan", res)
                continue
            T = res[0]["T"]
            for i, tw in want.items():
                if abs((T[i] or 0) - tw) > .02:
                    bad(name, f"sync: step {i} ({own[i]!r}) at {T[i]}, spoken at {tw}")
            cover = []
            for r in res:
                cover += list(range(max(1, r["from"]), r["to"]))
            if cover != list(range(1, N)):
                bad(name, "sync: scenes split the steps badly", [(r["from"], r["to"]) for r in res])
            print(f"sync {name}: {len(want)} of {N - 1} steps word-pinned, scenes {[(r['from'], r['to']) for r in res]}")

        if only:
            print(f"{checks} checks, {fails} failures (M3_ONLY={only})")
            sys.exit(1 if fails else 0)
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
    print("min subject fill (of stage width or height):", json.dumps(fillstat))
    print("render s/frame (incl. probe + screenshot):", json.dumps({k: round(v, 3) for k, v in perf.items()}))
    print(f"{checks - fails}/{checks} checks passed" if not fails else f"{fails} FAILED of {checks}")
    shutil.rmtree(d, ignore_errors=True)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
