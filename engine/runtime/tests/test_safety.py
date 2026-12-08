"""Runtime safety tests: plot expression parser (no eval) and the html visual's script gate.
Run: ~/VideoStudio/.venv/bin/python engine/runtime/tests/test_safety.py"""
import json, math, sys, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright

R = Path(__file__).resolve().parents[1]

def page_html(spec):
    tl = {"total": 4, "fps": 30, "scenes": [{"id": "s0", "start": 0, "dur": 4, "phrases": [], "cues": {}}], "captions": []}
    safe = lambda o: json.dumps(o).replace("</", "<\\/")
    return (f"<!DOCTYPE html><html><head><meta charset='utf-8'><style>{(R / 'themes.css').read_text()}</style></head>"
            f"<body><div id='stage'></div><script>window.__SPEC={safe(spec)};window.__TL={safe(tl)};window.__errors=[];window.__pwned=0;</script>"
            f"<script>{(R / 'runtime.js').read_text()}</script></body></html>")

def spec_with(visual, **top):
    return {"title": "t", "format": "landscape", "theme": "slate", "_w": 1920, "_h": 1080, "_fps": 30, "scenes": [{"visual": visual}], **top}

OK = [  # (expr, params, x, expected)
    ("1+2*3", {}, 0, 7), ("(1+2)*3", {}, 0, 9), ("2^3^2", {}, 0, 512), ("-x^2", {}, 3, -9), ("(-x)^2", {}, 3, 9),
    ("2-3-4", {}, 0, -5), ("8/4/2", {}, 0, 1), ("--x", {}, 5, 5), ("2x+1", {}, 4, 9), ("3(x+1)", {}, 1, 6),
    ("a*sin(x)+b", {"a": 2, "b": 1}, math.pi / 2, 3), ("max(1, x, 3)", {}, 7, 7), ("pow(2,10)", {}, 0, 1024),
    ("e^0 + pi - pi", {}, 0, 1), ("ln(e)", {}, 0, 1), ("x**2", {}, 4, 16), ("1.5e2", {}, 0, 150), ("sqrt(abs(x))", {}, -16, 4),
]
BAD = ["constructor.constructor('window.__pwned=1')()", "alert(1)", "x; window.__pwned=1", "Math.sin(x)", "this", "x.constructor",
       "__proto__", "(()=>1)()", "`${1}`", "x[0]", "sin", "1 +", "foo(x)", "toString(x)", "valueOf"]
BAD_SRC = ["/etc/passwd", "file:///etc/passwd", "http://example.com/x.png", "//example.com/x.png", "data:image/svg+xml,<svg/>",
           "assets/../../secret.png", "assets\\x.png", "javascript:alert(1)", "../assets/x.png", "assets/.hidden/../x.png", "assets//evil.com/x.png"]

PRICES = [("$5 and $10", 0), ("$1,200 at 5%", 0), ("$5-$10 range", 0), ("Revenue rose from $1.2B to $3.4B", 0), ("price: $5,$10,$15", 0),
          ("$1,200 × 1.05 = $1,260", 0), ("a $5 fee (or $10) for $x$ items", 1), ("$e^{rt}$ with $1,000 invested", 1), ("$2^n$ grows", 1)]

def main():
    fails = 0
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome"); pg = b.new_page()
        d = Path(tempfile.mkdtemp())
        f = d / "a.html"; f.write_text(page_html(spec_with({"type": "statement", "text": "x"})))
        pg.goto(f.as_uri()); pg.wait_for_function("window.__ready===true")
        for src, prm, x, want in OK:
            got = pg.evaluate("([s,p,x])=>window.__parseExpr(s,p)(x)", [src, prm, x])
            if got is None or abs(got - want) > 1e-9: fails += 1; print("FAIL", src, got, "!=", want)
        for src in BAD:
            r = pg.evaluate("s=>{try{window.__parseExpr(s,{})(1);return 'accepted'}catch(e){return 'rejected'}}", src)
            if r != "rejected": fails += 1; print("FAIL accepted:", src)
        # a plot with a hostile curve renders nothing for it, logs an error, and never runs it
        f.write_text(page_html(spec_with({"type": "plot", "x": [0, 1], "y": [0, 1], "curves": [{"fn": "constructor.constructor('window.__pwned=1')()"}, {"fn": "x"}]})))
        pg.goto(f.as_uri()); pg.wait_for_function("window.__ready===true"); pg.evaluate("async()=>{await window.seek(3)}")
        errs, pwned = pg.evaluate("[window.__errors, window.__pwned]")
        if pwned or not any("plot: bad expression" in e for e in errs): fails += 1; print("FAIL hostile plot", errs, pwned)
        # html visual: js ignored without allowScripts; inline handlers stripped; runs with allowScripts
        hv = {"type": "html", "html": "<h2 class='heading'>hi</h2><img src='x' onerror='window.__pwned=1'><script>window.__pwned=1</script><a href='javascript:window.__pwned=1'>l</a>", "js": "window.__pwned = 2"}
        f.write_text(page_html(spec_with(hv)))
        pg.goto(f.as_uri()); pg.wait_for_function("window.__ready===true"); pg.evaluate("async()=>{await window.seek(1)}"); pg.wait_for_timeout(300)
        errs, pwned, href = pg.evaluate("[window.__errors, window.__pwned, document.querySelector('.scene a')?.getAttribute('href')]")
        if pwned or href or not any("js ignored" in e for e in errs): fails += 1; print("FAIL html gate", errs, pwned, href)
        f.write_text(page_html(spec_with(hv, allowScripts=True)))
        pg.goto(f.as_uri()); pg.wait_for_function("window.__ready===true"); pg.evaluate("async()=>{await window.seek(1)}"); pg.wait_for_timeout(300)
        if pg.evaluate("window.__pwned") != 2: fails += 1; print("FAIL allowScripts did not run js")
        # media sources: only assets/… loads; everything else is refused, logged, and never requested
        reqs = []; pg.on("request", lambda r: reqs.append(r.url))
        def media(v):
            f.write_text(page_html(spec_with(v))); reqs.clear()
            pg.goto(f.as_uri()); pg.wait_for_function("window.__ready===true"); pg.evaluate("async()=>{await window.seek(1)}")
            return pg.evaluate("[window.__errors, [...document.querySelectorAll('#stage img')].map(i => i.getAttribute('src')).filter(Boolean)]"), [u for u in reqs if not u.endswith("a.html")]
        for bad in BAD_SRC:
            for v in ({"type": "image", "src": bad}, {"type": "figure", "src": bad}, {"type": "page", "src": bad}, {"type": "page", "image": bad, "source": "../../x", "page": 1}):
                (errs, srcs), net = media(v)
                if srcs or net or not any("refused src" in e for e in errs): fails += 1; print("FAIL media src", v, srcs, net, errs)
        for v in ({"type": "image", "src": "assets/x.png"}, {"type": "figure", "src": "assets/figures/f-1.png"}, {"type": "page", "source": "notes", "page": 3}):
            (errs, srcs), net = media(v)
            if len(srcs) != 1 or any("refused" in e for e in errs): fails += 1; print("FAIL good media src", v, srcs, errs)
        # finance prose: dollar amounts are never typeset as math; real $…$ still is
        for txt, want in PRICES:
            f.write_text(page_html(spec_with({"type": "statement", "text": txt})))
            pg.goto(f.as_uri()); pg.wait_for_function("window.__ready===true"); pg.evaluate("async()=>{await window.seek(2)}")
            n = pg.evaluate("document.querySelectorAll('#stage .katex').length")
            if n != want: fails += 1; print("FAIL math parse", repr(txt), n, "!=", want)
        b.close()
    print(f"{len(OK) + len(BAD) + 3 + 4 * len(BAD_SRC) + 3 + len(PRICES)} checks, {fails} failed"); sys.exit(1 if fails else 0)

if __name__ == "__main__":
    main()
