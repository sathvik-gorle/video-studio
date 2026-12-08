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
MINPX = {"svg": 30, "ms-title": 84, "ms-sub": 40, "ms-kick": 30, "ms-read": 44, "ms-state": 52, "ms-note": 30}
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
            # layout: important text out of the bottom 20 % and the right 10 % (vertical)
            box = pg.evaluate("""() => { const o = {}; for (const c of ['ms-head','ms-read','ms-stage','ms-state','ms-note']) { const e = document.querySelector('.'+c); const r = e.getBoundingClientRect(); o[c] = [r.left, r.top, r.right, r.bottom, e.textContent.trim().length]; } return o; }""")
            checks += 1
            for k, (l, t_, r_, bt, ln) in box.items():
                if r_ > 1080 * .9 + 1 or bt > 1920 * .8 + 1: bad(name, "safe zone", k, (l, t_, r_, bt))
            # phone legibility (px at 1080 wide): diagram text ≥ 30, title ≥ 84, subtitle ≥ 40, state ≥ 52, readout ≥ 44, note/kicker ≥ 30
            for t in (1.5, 5.0):
                pg.evaluate(f"async()=>{{await window.seek({t})}}")
                checks += 1
                for kind, txt, px in pg.evaluate(SIZES):
                    if px < MINPX.get(kind, 30) - .5: bad(name, "text too small", t, kind, repr(txt), round(px, 1))
            # the diagram is the hero: its stage spans ≥ 83 % of the width and ≥ 33 % of the height
            st_w, st_h = pg.evaluate("(() => { const r = document.querySelector('.ms-stage').getBoundingClientRect(); return [r.width, r.height]; })()")
            checks += 1
            if st_w < 1080 * .83 or st_h < 1920 * .33: bad(name, "diagram stage too small", round(st_w), round(st_h))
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
        # landscape layout renders too
        load(spec_with({**HEAD, **CASES["linmap/shear"]}, fmt="landscape")); pg.evaluate("async()=>{await window.seek(4)}")
        checks += 1
        if len(pg.evaluate("document.querySelector('.ms-svg').innerHTML")) < 200: bad("landscape linmap empty")
        b.close()
    print(f"{checks} checks, {fails} failed"); sys.exit(1 if fails else 0)

if __name__ == "__main__":
    main()
