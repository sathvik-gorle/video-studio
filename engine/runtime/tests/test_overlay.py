"""Progress-bar overlay (engine/runtime/overlay.py) matches the bar the runtime draws in-page.
Run: ~/VideoStudio/.venv/bin/python engine/runtime/tests/test_overlay.py"""
import json, sys, subprocess, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
import numpy as np
from PIL import Image
R = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(R.parent))
from runtime.overlay import progress_filter
D = Path(tempfile.mkdtemp())
theme = "slate"
durs = [4, 7, 5]; starts = [0, 4, 11]; total = 16
tl = {"total": total, "fps": 30, "scenes": [{"id": f"s{i}", "start": s, "dur": d, "phrases": [], "cues": {}} for i, (s, d) in enumerate(zip(starts, durs))], "captions": [],
      "chapters": [{"title": f"C{i}", "start": s, "dur": d} for i, (s, d) in enumerate(zip(starts, durs))]}
def spec(**k): return {"title": "t", "format": "landscape", "theme": theme, "_w": 1920, "_h": 1080, "_fps": 30, "captions": False,
                     "scenes": [{"chapter": f"C{i}", "visual": {"type": "statement", "text": "x"}} for i in range(3)], **k}
def page(s):
    safe = lambda o: json.dumps(o).replace("</", "<\\/")
    return (f"<!DOCTYPE html><html><head><meta charset='utf-8'><style>{(R / 'themes.css').read_text()}</style></head>"
            f"<body><div id='stage' class='theme-{theme}'></div><script>window.__SPEC={safe(s)};window.__TL={safe(tl)};window.__errors=[];</script>"
            f"<script>{(R / 'runtime.js').read_text()}</script></body></html>")
T = [0.5, 2.0, 6.3, 12.9, 15.9]
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome"); pg = b.new_page(viewport={"width": 1920, "height": 1080})
    out = {}
    for name, s in (("on", spec()), ("off", spec(_progressOverlay=True))):
        f = D / f"{name}.html"; f.write_text(page(s)); pg.goto(f.as_uri()); pg.wait_for_function("window.__ready===true")
        for t in T:
            pg.evaluate(f"async()=>{{await window.seek({t})}}"); pg.screenshot(path=str(D / f"{name}_{t}.png"))
    b.close()
fc = progress_filter((R / "themes.css").read_text(), theme, {}, 1920, 1080, 30, total, tl["chapters"], {})
worst = 0
for t in T:
    o = D / f"ov_{t}.png"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-framerate", "30", "-t", str(total), "-i", str(D / f"off_{t}.png"),
                    "-filter_complex", fc.replace(",format=yuv420p[v]", "[v]"), "-map", "[v]", "-ss", str(t), "-frames:v", "1", str(o)], check=True)
    a = np.asarray(Image.open(D / f"on_{t}.png").convert("RGB")).astype(int)[1060:]
    c = np.asarray(Image.open(o).convert("RGB")).astype(int)[1060:]
    dd = np.abs(a - c); worst = max(worst, dd.max())
    cols = np.where(dd.max(axis=(0, 2)) > 6)[0]
    assert len(cols) <= 3, (t, cols)
print(f"max channel difference {worst} (only the antialiased segment-edge columns may differ)")
sys.exit(0 if worst <= 48 else 1)
