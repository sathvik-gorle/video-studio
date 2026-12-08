"""scene3d tests: prebuild safety (no script/asset URLs from the spec), runtime robustness and determinism.
Run: ~/VideoStudio/.venv/bin/python engine/runtime/tests/test_scene3d.py"""
import hashlib, json, sys, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright

R = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R.parent))
import prebuild  # noqa: E402

TOWN = {"type": "scene3d", "set": {"kind": "town", "time": "golden"},
        "cast": [{"name": "Milo", "role": "hero", "accessory": ["scarf"]}, {"name": "Nana", "body": "elder", "holds": "fish"}],
        "crowd": {"count": 12, "rule": "everyone carries a fish", "except": "Milo"},
        "shots": [{"shot": "medium", "subject": "Milo"}, {"shot": "wide", "subject": "street", "at": 2},
                  {"shot": "full", "subject": "Milo", "at": 4, "actions": [{"who": "Milo", "do": "walk", "to": "bakery"}]}]}
LOOP = {"type": "scene3d", "loop": True, "set": {"kind": "room", "room": "bedroom", "diorama": True, "time": "night", "weather": "rain"},
        "cast": [{"name": "Ren", "at": "desk"}, {"name": "Mochi", "kind": "cat"}],
        "actions": [{"who": "Ren", "do": "sit", "to": "desk", "at": 0}, {"who": "Ren", "do": "type", "dur": "loop", "at": 0},
                    {"who": "Mochi", "do": "sleep", "to": "bed", "at": 0}], "shots": [{"shot": "iso", "camera": "orbit"}]}
# a sloppy script from a small local model: unknown verbs, strings for actions, missing fields, a bad target
SLOPPY = {"type": "scene3d", "set": "town", "cast": ["Bob", {"name": "Al", "hat": "wizard"}], "crowd": True,
          "shots": ["closeup", {"shot": "drone shot", "subject": "the moon", "actions": ["Bob moonwalks to the bakery", {"who": "Al", "do": "yeet"}]}]}


def spec_of(visual, dur=6, w=540, h=960, loop=False):
    s = {"title": "t", "format": "vertical", "theme": "poster", "_w": w, "_h": h, "_fps": 30, "progress": False, "transition": "cut",
         "scenes": [{"id": "s1", "visual": visual}]}
    if loop:
        s["loop"] = True
    return s, {"total": dur, "fps": 30, "scenes": [{"id": "s1", "start": 0, "dur": dur, "phrases": [], "cues": {}}], "captions": []}


def page(pd, spec, tl):
    safe = lambda o: json.dumps(o).replace("</", "<\\/")
    (pd / "render").mkdir(parents=True, exist_ok=True)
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
    # 1. prebuild: script/asset URL fields are stripped anywhere in a scene3d visual (incl. a prop src with ".."), three.js is copied
    v = json.loads(json.dumps(TOWN)); v["lib"] = "https://evil.example/three.js"
    v["props"] = [{"kind": "fish", "src": "../../secret.glb"}]; v["cast"][0]["src"] = "assets/models/../../x.glb.js"
    spec, tl = spec_of(v)
    (d / "p1" / "render").mkdir(parents=True, exist_ok=True); (d / "p1" / "timeline.json").write_text(json.dumps(tl))
    prebuild.prebuild(spec, d / "p1", d / "p1" / "render")
    out = json.dumps(spec["scenes"][0]["visual"])
    check(spec["scenes"][0]["visual"]["type"] == "scene3d", "scene3d survived prebuild")
    check("evil.example" not in out and ".." not in out and '"src"' not in out and '"lib"' not in out, f"URL fields not stripped: {out[:200]}")
    check((d / "p1" / "render" / "assets" / "vendor" / "three-r187.min.js").exists(), "three.js not copied for scene3d")
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome")
        pg = b.new_page(viewport={"width": 540, "height": 960})
        reqs = []; pg.on("request", lambda r: reqs.append(r.url))
        # 2. a spec-supplied lib is ignored by the runtime too (prebuild bypassed): only the vendored file is requested
        spec, tl = spec_of({**TOWN, "lib": "https://evil.example/three.js", "src": "../x.js"})
        pd = d / "p2"; (pd / "render" / "assets" / "vendor").mkdir(parents=True, exist_ok=True)
        (pd / "render" / "assets" / "vendor" / "three-r187.min.js").write_bytes((R / "vendor" / "three" / "three-r187.min.js").read_bytes())
        pg.goto(page(pd, spec, tl)); pg.wait_for_function("window.__ready===true", timeout=60000)
        check(not any("evil" in u or u.endswith("/x.js") for u in reqs), f"spec lib/src was requested: {reqs}")
        check(any(u.endswith("assets/vendor/three-r187.min.js") for u in reqs), "vendored three.js not loaded")
        check(pg.evaluate("window.__pwned") == 0, "pwned")
        # 3. renders, frame 0 is not blank, no runtime errors
        pg.evaluate("async()=>{await window.seek(0)}")
        stdev = pg.evaluate("(()=>{const c=document.querySelector('.s3-cv'); const g=c.getContext('2d').getImageData(0,0,c.width,c.height).data; let s=0,s2=0,n=0; for(let i=0;i<g.length;i+=4*97){const l=(g[i]+g[i+1]+g[i+2])/3; s+=l; s2+=l*l; n++;} return Math.sqrt(s2/n-(s/n)**2);})()")
        check(stdev > 12, f"frame 0 looks blank (luma sd {stdev:.1f})")
        check(pg.evaluate("window.__errors").__len__() == 0, f"runtime errors: {pg.evaluate('window.__errors')}")
        # 4. determinism: seeking back to the same time gives the same pixels, in any seek order
        shot = lambda t: (pg.evaluate(f"async()=>{{await window.seek({t})}}"), hashlib.md5(pg.screenshot()).hexdigest())[1]
        a1 = shot(3.3); shot(5.1); shot(0.4); a2 = shot(3.3)
        check(a1 == a2, "seek is not deterministic")
        # rule: extras carry fish, the exception (Milo) does not
        held = pg.evaluate("(()=>{const W=window.__s3.chains[0].W; return W.chars.filter(c=>c.kind==='person').map(c=>[c.name, c.extra, c.props.some(p=>p.item==='fish')])})()")
        check(all(h[2] for h in held if h[1]) and not next(h for h in held if h[0] == "Milo")[2], f"crowd rule/exception wrong: {held}")
        # 4b. composition (debug mode): every shot keeps its subject in the safe area, facing the lens, face uncovered
        spec, tl = spec_of(TOWN); spec["debug"] = {"scene3d": True}
        pg.goto(page(pd, spec, tl)); pg.wait_for_function("window.__ready===true", timeout=60000)
        for sh in pg.evaluate("window.__s3.shotList"): pg.evaluate(f"async()=>{{await window.seek({sh['t']})}}")
        comp = pg.evaluate("window.__s3.comp")
        check(len(comp) >= 3, f"composition reports missing: {comp}")
        check(all(r["ok"] for r in comp), f"composition failed: {[r for r in comp if not r['ok']]}")
        check(not any("composition" in e for e in pg.evaluate("window.__errors")), "composition errors reported")
        # 4c. sfx events for engine/sfx.py: same shape as rig2d's (t, name, gain), with crowd bed and footsteps on a surface
        ev = pg.evaluate("window.__sfxEvents ? window.__sfxEvents() : []")
        kinds = {e.get("kind") for e in ev}
        check(all(isinstance(e.get("t"), (int, float)) and e.get("name") and "gain" in e for e in ev), f"bad event shape: {ev[:3]}")
        check({"crowd", "footstep"} <= kinds and all(e.get("surface") for e in ev if e.get("kind") == "footstep"), f"missing scene3d events: {kinds}")
        check(ev == sorted(ev, key=lambda e: e["t"]) and ev == pg.evaluate("window.__sfxEvents()"), "events not sorted/deterministic")
        # 5. sloppy script still plays (unknown verbs degrade, bad targets ignored)
        spec, tl = spec_of(SLOPPY)
        pg.goto(page(pd, spec, tl)); pg.wait_for_function("window.__ready===true", timeout=60000)
        pg.evaluate("async()=>{await window.seek(2.5)}")
        errs = pg.evaluate("window.__errors")
        check(not any("failed" in e or "update" in e for e in errs) and pg.evaluate("!!document.querySelector('.s3-cv')"), f"sloppy script broke: {errs}")
        # 6. seamless loop: the last frame equals frame 0
        spec, tl = spec_of(LOOP, dur=8, loop=True)
        pg.goto(page(pd, spec, tl)); pg.wait_for_function("window.__ready===true", timeout=60000)
        f0 = shot(0); fl = shot(8 - 1 / 30)
        check(f0 == fl, "loop: last frame differs from frame 0")
        check(shot(4) != f0, "loop: nothing moves")
        b.close()
    print(f"{checks} checks, {fails} failed")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
