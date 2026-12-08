"""mathshort runtime tests: every type renders non-empty, frames are deterministic, generated step counts are sane,
spec text is escaped (inert), the chalk theme resolves, and the shared layout keeps clear of platform UI zones.
Run: ~/VideoStudio/.venv/bin/python engine/runtime/tests/test_mathshort.py [--shots DIR]"""
import json, sys, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright

R = Path(__file__).resolve().parents[1]
DUR = 8.0

def page_html(spec, dur=DUR):
    tl = {"total": dur, "fps": 30, "scenes": [{"id": f"s{i}", "start": i * dur, "dur": dur, "phrases": [], "cues": {}} for i in range(len(spec["scenes"]))], "captions": []}
    tl["total"] = dur * len(spec["scenes"])
    safe = lambda o: json.dumps(o).replace("</", "<\\/")
    return (f"<!DOCTYPE html><html><head><meta charset='utf-8'><style>{(R / 'themes.css').read_text()}</style></head>"
            f"<body><div id='stage'></div><script>window.__SPEC={safe(spec)};window.__TL={safe(tl)};window.__errors=[];window.__pwned=0;</script>"
            f"<script>{(R / 'runtime.js').read_text()}</script></body></html>")

def spec_with(visual, fmt="vertical"):
    w, h = (1080, 1920) if fmt == "vertical" else (1920, 1080)
    return {"title": "t", "format": fmt, "theme": "chalk", "_w": w, "_h": h, "_fps": 30, "captionStyle": "none", "scenes": [{"visual": visual}]}

HEAD = {"title": "Test", "subtitle": "a subtitle"}
CASES = {
    "algo_array/binary": {"type": "algo_array", "values": [3, 8, 15, 21, 30, 42, 57, 67, 88, 91, 95], "algo": "binary_search", "target": 67},
    "algo_array/miss": {"type": "algo_array", "values": [2, 4, 6, 8, 10, 12, 14], "algo": "binary_search", "target": 9, "layout": "b"},
    "algo_array/bubble": {"type": "algo_array", "values": [5, 1, 4, 2, 8, 3], "algo": "bubble_sort", "layout": "c", "titleStyle": "rule"},
    "algo_array/selection": {"type": "algo_array", "values": [29, 10, 14, 37, 13], "algo": "selection_sort"},
    "algo_array/insertion": {"type": "algo_array", "values": [7, 3, 5, 1, 9, 2], "algo": "insertion_sort", "view": "cells"},
    "algo_array/twoptr": {"type": "algo_array", "values": [1, 3, 4, 6, 8, 11, 14], "algo": "two_pointer", "target": 14},
    "algo_array/partition": {"type": "algo_array", "values": [7, 2, 9, 4, 1, 8, 5], "algo": "partition"},
    "algo_array/kadane": {"type": "algo_array", "values": [-2, 1, -3, 4, -1, 2, 1, -5, 4], "algo": "kadane"},
    "algo_array/linear": {"type": "algo_array", "values": [9, 4, 7, 1, 6], "algo": "linear_search", "target": 1},
    "num_grid/sieve": {"type": "num_grid", "mode": "sieve", "n": 100},
    "num_grid/fizz": {"type": "num_grid", "mode": "fizzbuzz", "n": 30},
    "num_grid/squares": {"type": "num_grid", "mode": "squares", "n": 100},
    "num_grid/pascal": {"type": "num_grid", "mode": "pascal", "rows": 16},
    "num_grid/dice": {"type": "num_grid", "mode": "dice"},
    "num_grid/flips": {"type": "num_grid", "mode": "flips", "n": 100, "seed": 3},
    "num_grid/mult": {"type": "num_grid", "mode": "multiples", "n": 60, "k": [4, 6]},
    "descent/bowl": {"type": "descent", "a": 1, "b": 6, "rot": .5, "lr": .13, "start": [-2.4, 1.3], "iters": 12},
    "descent/big_lr": {"type": "descent", "a": 1, "b": 6, "lr": .31, "iters": 8},
    "linmap/shear": {"type": "linmap", "matrix": [[1, 1], [0, 1]], "show": ["det", "eigen"], "vector": [1, 2]},
    "linmap/compose": {"type": "linmap", "matrices": [[[0, -1], [1, 0]], [[1, 1], [0, 1]]], "show": ["det"]},
    "circle_fn/euler": {"type": "circle_fn", "angles": [0, "pi/4", "pi/2", "pi"], "formula": "euler", "labels": "complex"},
    "circle_fn/wave": {"type": "circle_fn", "angles": [0, "pi/2", "pi", "3pi/2", "2pi"], "wave": True},
    "buckets/chain": {"type": "buckets", "keys": ["cat", "dog", "owl", "emu", "fox", "yak", "bee"], "m": 5, "find": "emu", "resize": True},
    "buckets/ints": {"type": "buckets", "keys": [12, 7, 22, 3, 17], "m": 5},
    "graph_walk/bfs": {"type": "graph_walk", "nodes": ["A", "B", "C", "D", "E", "F"], "edges": ["A-B", "A-C", "B-D", "C-D", "D-E", "E-F"], "algo": "bfs", "start": "A", "target": "F"},
    "graph_walk/dfs": {"type": "graph_walk", "nodes": ["A", "B", "C", "D", "E"], "edges": ["A-B", "A-C", "B-D", "C-E"], "algo": "dfs", "start": "A"},
    "graph_walk/dijkstra": {"type": "graph_walk", "nodes": [{"id": "S", "x": 5, "y": 50}, {"id": "A", "x": 35, "y": 15}, {"id": "B", "x": 35, "y": 85}, {"id": "C", "x": 70, "y": 30}, {"id": "T", "x": 95, "y": 60}], "edges": [["S", "A", 4], ["S", "B", 1], ["B", "A", 2], ["A", "C", 1], ["B", "C", 5], ["C", "T", 3]], "algo": "dijkstra", "start": "S", "target": "T"},
    "graph_walk/topo": {"type": "graph_walk", "directed": True, "nodes": ["shop", "cook", "eat", "wash"], "edges": [["shop", "cook"], ["cook", "eat"], ["eat", "wash"], ["shop", "wash"]], "algo": "topo"},
    "fn_plot/tangent": {"type": "fn_plot", "fn": "x^3 - 3x", "x": [-2.5, 2.5], "mode": "tangent", "at": [-2, -1, 0, 1, 2]},
    "fn_plot/area": {"type": "fn_plot", "fn": "x^2", "x": [0, 2], "mode": "area", "from": 0, "to": 2},
    "fn_plot/secant": {"type": "fn_plot", "fn": "x^2", "x": [0, 3], "mode": "secant", "x0": 1},
    "long/binary16": {"type": "algo_array", "values": [2, 17, 19, 27, 30, 45, 46, 53, 58, 59, 62, 70, 84, 87, 89, 96], "algo": "binary_search", "target": 17, "title": "Odd Numbers Draw a Fractal", "subtitle": "keep only the odd ones and look", "kicker": "algorithms", "titleStyle": "kicker"},
    "long/sieve": {"type": "num_grid", "mode": "sieve", "n": 100, "title": "Every Prime, No Division", "subtitle": "a 2000-year-old algorithm", "kicker": "algorithms", "titleStyle": "kicker", "layout": "b"},
    "long/graph": {"type": "graph_walk", "nodes": ["A", "B", "C", "D", "E", "F", "G", "H"], "edges": ["A-B:4", "A-C:2", "B-D:5", "C-D:8", "C-E:10", "D-F:2", "E-F:3", "F-G:1", "G-H:6"], "algo": "dijkstra", "start": "A", "target": "H", "title": "When a Table Gets Crowded", "subtitle": "shortest path, settled one by one", "titleStyle": "rule"},
    "fn_plot/newton": {"type": "fn_plot", "fn": "x^2 - 2", "x": [0, 3], "mode": "newton", "x0": 3},
}
SIZES = """() => { const out = [], root = document.querySelector('.ms-root');
  for (const e of root.querySelectorAll('svg.ms-svg:not(.ms-scratch) text')) { const t = e.textContent.trim(); if (!t || +getComputedStyle(e).opacity === 0) continue;
    const m = e.getScreenCTM(); out.push(['svg', t.slice(0, 14), parseFloat(getComputedStyle(e).fontSize) * Math.hypot(m.a, m.b)]); }
  for (const c of ['ms-title', 'ms-sub', 'ms-kick', 'ms-read', 'ms-state', 'ms-note']) { const e = root.querySelector('.' + c); if (e && e.textContent.trim()) out.push([c, e.textContent.trim().slice(0, 14), parseFloat(getComputedStyle(e).fontSize)]); }
  return out; }"""
# minimums at 1080 wide: msFitVert may fit a long title / subtitle to one line and scale the text under the stage down
# (never below these floors) so the stage keeps >= 55 % of the frame
MINPX = {"svg": 30, "ms-title": 60, "ms-sub": 34, "ms-kick": 26, "ms-read": 38, "ms-state": 46, "ms-note": 28}
CAP_TOP = 1920 * .84 - 70   # captionY .84 (director make_spec): two 66 px caption lines span y 1543-1683; bottom 12 % stays clear
HOSTILE = "<img src=x onerror=\"window.__pwned=1\"><script>window.__pwned=1</script>"

def main():
    shots = Path(sys.argv[sys.argv.index("--shots") + 1]) if "--shots" in sys.argv else None
    if shots: shots.mkdir(parents=True, exist_ok=True)
    fails, checks = 0, 0
    def bad(*a):
        nonlocal fails; fails += 1; print("FAIL", *a)
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome"); pg = b.new_page(viewport={"width": 1080, "height": 1920})
        f = Path(tempfile.mkdtemp()) / "a.html"
        def load(spec):
            f.write_text(page_html(spec)); pg.goto(f.as_uri()); pg.wait_for_function("window.__ready===true")
        for name, vis in CASES.items():
            v = {**HEAD, **vis}
            load(spec_with(v))
            checks += 1
            # theme resolves to chalk (not the old chalk→chalkboard alias)
            if pg.evaluate("window.__runtime.theme") != "chalk": bad(name, "theme", pg.evaluate("window.__runtime.theme"))
            steps = pg.evaluate("v => window.__msSteps(v)", v)
            n = len(steps or [])
            checks += 1
            if not (2 <= n <= 160): bad(name, "step count", n)
            if sum(1 for s in steps if s["g"]) < 1 and n > 4: bad(name, "no step groups")
            if any("unknown" in (s["cap"] or "") for s in steps): bad(name, "unknown algo/mode", steps[0])
            frames = {}
            for t in (0, 2.5, 7.9):
                pg.evaluate(f"async()=>{{await window.seek({t})}}")
                frames[t] = pg.evaluate("document.querySelector('.ms-svg').innerHTML + '|' + document.querySelector('.ms-state').textContent")
                checks += 1
                if len(frames[t]) < 200: bad(name, "empty svg at", t)
            checks += 1
            if frames[0] == frames[7.9]: bad(name, "nothing changes over the scene")
            # determinism: seeking back reproduces the frame exactly
            pg.evaluate("async()=>{await window.seek(2.5)}")
            checks += 1
            if pg.evaluate("document.querySelector('.ms-svg').innerHTML + '|' + document.querySelector('.ms-state').textContent") != frames[2.5]: bad(name, "not deterministic")
            # layout: everything above the spoken captions (which end above the bottom 12 %) and out of the right 10 % (vertical)
            box = pg.evaluate("""() => { const o = {}; for (const c of ['ms-head','ms-read','ms-stage','ms-state','ms-note']) { const e = document.querySelector('.'+c); const r = e.getBoundingClientRect(); o[c] = [r.left, r.top, r.right, r.bottom, e.textContent.trim().length]; } return o; }""")
            checks += 1
            for k, (l, t_, r_, bt, ln) in box.items():
                if r_ > 1080 * .9 + 1 or bt > CAP_TOP + 1: bad(name, "safe zone", k, (l, t_, r_, bt))
            # phone legibility (px at 1080 wide): diagram text ≥ 30, title ≥ 84, subtitle ≥ 40, state ≥ 52, readout ≥ 44, note/kicker ≥ 30
            for t in (1.5, 5.0):
                pg.evaluate(f"async()=>{{await window.seek({t})}}")
                checks += 1
                for kind, txt, px in pg.evaluate(SIZES):
                    if px < MINPX.get(kind, 30) - .5: bad(name, "text too small", t, kind, repr(txt), round(px, 1))
            # the diagram is the hero: its stage spans ≥ 83 % of the width and ≥ 55 % of the height, and the SVG's design box has
            # the stage's aspect (the drawing fills the stage, no letterbox)
            st_w, st_h = pg.evaluate("(() => { const r = document.querySelector('.ms-stage').getBoundingClientRect(); return [r.width, r.height]; })()")
            checks += 1
            if st_w < 1080 * .83 or st_h < 1920 * .55: bad(name, "diagram stage too small", round(st_w), round(st_h))
            vbw, vbh = pg.evaluate("(() => { const b = document.querySelector('.ms-svg').viewBox.baseVal; return [b.width, b.height]; })()")
            checks += 1
            if abs(vbw / vbh - st_w / st_h) > .02: bad(name, "viewBox aspect differs from the stage (letterbox)", round(vbw / vbh, 3), round(st_w / st_h, 3))
            errs = pg.evaluate("window.__errors")
            checks += 1
            if errs: bad(name, "errors", errs)
            if shots:
                pg.evaluate("async()=>{await window.seek(5)}"); pg.screenshot(path=str(shots / (name.replace('/', '_') + ".png")))
        # deterministic across fresh page loads too
        v = {**HEAD, **CASES["descent/bowl"]}
        outs = []
        for _ in range(2):
            load(spec_with(v)); pg.evaluate("async()=>{await window.seek(3.3)}"); outs.append(pg.evaluate("document.querySelector('.ms-svg').innerHTML"))
        checks += 1
        if outs[0] != outs[1]: bad("descent reload not deterministic")
        # escaping: hostile text in every text field stays inert text
        for vis in (CASES["buckets/chain"], CASES["graph_walk/bfs"], CASES["algo_array/linear"], CASES["num_grid/fizz"]):
            v = {**vis, "title": HOSTILE, "subtitle": HOSTILE, "kicker": HOSTILE, "titleStyle": "kicker", "readout": HOSTILE, "caption": HOSTILE, "note": HOSTILE}
            if vis["type"] == "buckets": v["keys"] = [HOSTILE, "<b>x</b>", "a&b"]; v["find"] = HOSTILE
            if vis["type"] == "graph_walk": v["nodes"] = ["<i>A", "B"]; v["edges"] = [["<i>A", "B"]]; v["start"] = "<i>A"
            if vis["type"] == "algo_array": v["values"] = [HOSTILE, 3, "<svg/onload=1>"]
            v["steps"] = None
            load(spec_with(v))
            for t in (0, 3, 7):
                pg.evaluate(f"async()=>{{await window.seek({t})}}")
            pg.wait_for_timeout(200)
            n_bad = pg.evaluate("document.querySelectorAll('.ms-root img, .ms-root script, .ms-root b, .ms-root i:not(.katex *)').length")
            checks += 1
            if pg.evaluate("window.__pwned") or n_bad: bad("escaping", vis["type"], n_bad)
        # hostile colour / role strings (pointer colours, roles) never become markup or attributes
        HC = ['var(x)" onload="window.__pwned=1', 'color-mix(in srgb, red 50%, blue)"><script>window.__pwned=1</script>', '#fff" onmouseover="x', 'red;background:url(x)']
        v = {**HEAD, "type": "algo_array", "values": [1, 2, 3, 4], "steps": [{"ptr": {"lo": 0}, "pcol": {"lo": HC[0]}, "hl": {"0": HC[1]}, "cap": "a"}, {"g": 1, "mk": {"1": HC[2]}, "hl": {"2": HC[3]}, "pcol": {"lo": HC[1]}, "ptr": {"lo": 2}, "cap": "b"}]}
        load(spec_with(v))
        for t in (0, 1, 2.5, 4, 7.9):
            pg.evaluate(f"async()=>{{await window.seek({t})}}")
            n_bad = pg.evaluate("""() => { let bad = 0; for (const e of document.querySelectorAll('.ms-root svg *')) { if (/^(script|foreignObject|image|a)$/i.test(e.tagName)) bad++; for (const a of e.attributes) if (/^on/i.test(a.name) || /url\\(|onload|script/i.test(a.value)) bad++; } return bad; }""")
            checks += 1
            if n_bad or pg.evaluate("window.__pwned"): bad("hostile colours", t, n_bad)
        # explicit steps + span/from windows + cues
        v = {**HEAD, "type": "algo_array", "values": [1, 2, 3, 4], "steps": [{"cap": "zero"}, {"g": 1, "hl": {"0": "hot"}, "cap": "one"}, {"g": 1, "swap": [0, 3], "cap": "two"}, {"g": 1, "mk": {"3": "ok"}, "cap": "three"}], "from": 2, "to": 4}
        load(spec_with(v))
        pg.evaluate("async()=>{await window.seek(0)}"); a0 = pg.evaluate("document.querySelector('.ms-state').textContent")
        pg.evaluate("async()=>{await window.seek(7.9)}"); a1 = pg.evaluate("document.querySelector('.ms-state').textContent")
        checks += 1
        if (a0, a1) != ("one", "three"): bad("window from/to", a0, a1)
        v = {**v, "from": None, "to": None, "span": [0.5, 1]}
        load(spec_with(v)); pg.evaluate("async()=>{await window.seek(0)}")
        checks += 1
        if pg.evaluate("document.querySelector('.ms-state').textContent") != "one": bad("span window start")
        # ---------- motion (47-motion.js): one case per type ----------
        import random, io
        from PIL import Image, ImageChops
        rnd = random.Random(7)
        SNAP = "(() => { const r = document.querySelector('.ms-root'); return document.querySelector('.ms-svg').getAttribute('viewBox') + '|' + r.outerHTML.replaceAll(' style=\"\"', ''); })()"
        GEOM = """(() => { const o = [], r = document.querySelector('.ms-root'); const vb = document.querySelector('.ms-svg').getAttribute('viewBox').split(' ').map(Number);
          o.push(...vb); const s = r.querySelector('.ms-stage').getBoundingClientRect(); o.push(s.top, s.height, s.width);
          for (const c of ['ms-read','ms-state','ms-note']) o.push(r.querySelector('.'+c).getBoundingClientRect().height); return o; })()"""
        # per-shape draw-on progress recorded by moCreate (1 for every shape once the opening is drawn)
        PROG = "(() => { const s = document.querySelector('.ms-svg'); return s.__ia < 1 && s.__moq ? s.__moq : null; })()"
        MOTION = ["algo_array/binary", "num_grid/sieve", "descent/bowl", "linmap/shear", "circle_fn/wave", "buckets/chain", "graph_walk/dijkstra", "fn_plot/newton"]
        for name in MOTION:
            v = {**HEAD, **CASES[name]}
            load(spec_with(v))
            # determinism under random seeks: the same time gives the same DOM (svg, camera, text morph state) whatever
            # was visited before it
            ts = [round(rnd.uniform(0, DUR - .05), 3) for _ in range(6)]
            ref = {}
            for t in ts:
                pg.evaluate(f"async()=>{{await window.seek({t})}}"); ref[t] = pg.evaluate(SNAP)
            order = ts[:]; rnd.shuffle(order)
            for t in order:
                pg.evaluate(f"async()=>{{await window.seek({round(rnd.uniform(0, DUR), 3)})}}")
                pg.evaluate(f"async()=>{{await window.seek({t})}}")
                checks += 1
                got = pg.evaluate(SNAP)
                if got != ref[t]:
                    i = next((i for i in range(min(len(got), len(ref[t]))) if got[i] != ref[t][i]), 0)
                    bad(name, "random-seek not deterministic at", t, repr(ref[t][max(0, i - 60):i + 40]), "vs", repr(got[max(0, i - 60):i + 40]))
            # no instant flips of the camera or the layout: frame-to-frame change is bounded (at 30 fps)
            prev, worst, dvs = None, [0, 0, None], []
            for i in range(int(DUR * 30)):
                pg.evaluate(f"async()=>{{await window.seek({i / 30})}}"); g = pg.evaluate(GEOM)
                if prev:
                    dv = max(abs(a - b) for a, b in zip(g[:4], prev[:4])) / max(1, prev[2]); dl = max(abs(a - b) for a, b in zip(g[4:], prev[4:]))
                    dvs.append(dv)
                    if dl > worst[1]: worst[1], worst[2] = dl, i / 30
                prev = g
            checks += 1
            # a jump = a frame moving > 3x both neighbours (and > 1 % of the view), or anything over 8 % in one frame;
            # a fast but eased move (zooming in on a converging root) is allowed
            jumps = [round((i + 1) / 30, 3) for i, x in enumerate(dvs) if x > .08 or (x > .01 and x > 3 * max(dvs[i - 1] if i else 0, dvs[i + 1] if i + 1 < len(dvs) else 0))]
            if jumps: bad(name, "camera jumps at", jumps[:4], round(max(dvs), 4))
            checks += 1
            if worst[1] > 10: bad(name, "layout jumps", round(worst[1], 1), "px at", worst[2])
            # no single-frame pixel pops in the diagram (a frame changing > 4x both neighbours and > 3 % of the stage)
            box = pg.evaluate("(() => { const r = document.querySelector('.ms-stage').getBoundingClientRect(); return {x: r.left, y: r.top, width: r.width, height: r.height}; })()")
            ims = []
            for i in range(60, 150):
                pg.evaluate(f"async()=>{{await window.seek({i / 30})}}")
                ims.append(Image.open(io.BytesIO(pg.screenshot(type="jpeg", quality=80, clip=box))).convert("L").reduce(4))
            ch = []
            for a_, b_ in zip(ims, ims[1:]):
                d = ImageChops.difference(a_, b_).point(lambda x: 255 if x > 10 else 0); ch.append(sum(d.histogram()[255:]) / (d.width * d.height))
            pops = [(60 + i + 1) / 30 for i in range(len(ch)) if ch[i] > .03 and ch[i] > 4 * max(ch[i - 1] if i else 0, ch[i + 1] if i + 1 < len(ch) else 0)]
            checks += 1
            if pops: bad(name, "single-frame pops at", pops[:4])
            # draw-on (Create / DrawBorderThenFill) only ever progresses during the opening
            load(spec_with({**v, "teaser": False}))
            last, back, ended = None, [], False
            for i in range(0, 60):
                pg.evaluate(f"async()=>{{await window.seek({i / 30})}}"); q = pg.evaluate(PROG)
                if q is None: ended = last is not None; continue
                q = sorted(q)   # order statistics: drawers may re-stack shapes (z-order), so compare sorted progress
                if last and len(last) == len(q):
                    worst = max((a_ - b_ for a_, b_ in zip(last, q)), default=0)
                    if worst > .02: back.append((round(i / 30, 3), round(worst, 4)))
                last = q
            checks += 1
            if back: bad(name, "draw-on goes backwards", back[:3])
            checks += 1
            if not ended: bad(name, "draw-on never completes")
        # landscape layout renders too
        load(spec_with({**HEAD, **CASES["linmap/shear"]}, fmt="landscape")); pg.evaluate("async()=>{await window.seek(4)}")
        checks += 1
        if len(pg.evaluate("document.querySelector('.ms-svg').innerHTML")) < 200: bad("landscape linmap empty")
        b.close()
    print(f"{checks} checks, {fails} failed"); sys.exit(1 if fails else 0)

if __name__ == "__main__":
    main()
