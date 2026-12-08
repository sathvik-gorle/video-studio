"""scene3d "ink" tests (46f-scene3d-ink.js + engine/director/inkstory.py): ink cast cards driven by the rig, world ink,
optional lens blur, the glide camera grammar, determinism, and the inkstory spec builder.
Run: ~/VideoStudio/.venv/bin/python engine/runtime/tests/test_ink.py"""
import hashlib, json, sys, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright

R = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R.parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_scene3d import spec_of, page  # noqa: E402
from engine.director import inkstory  # noqa: E402

VERBS = {"type": "scene3d", "look": "ink", "set": {"kind": "town", "time": "day"},
         "cast": [{"name": "Milo", "role": "hero", "hat": "cap", "accessory": ["scarf"]}, {"name": "Nana", "body": "elder", "accessory": ["glasses"]},
                  {"name": "Rex", "body": "round", "hair": "afro", "accessory": ["beard", "backpack"]}],
         "shots": [{"shot": "medium", "subject": "Milo", "actions": [{"who": "Milo", "do": "point", "at": 0.2}, {"who": "Milo", "do": "shrug", "at": 1.0}]},
                   {"shot": "wide", "subject": "street", "at": 2, "actions": [{"who": "Nana", "do": "walk", "to": "bakery"}, {"who": "Rex", "do": "run", "to": "Milo"}]},
                   {"shot": "full", "subject": "Rex", "at": 4, "actions": [{"who": "Rex", "do": "cheer"}, {"who": "Milo", "do": "carry", "item": "box"},
                                                                          {"who": "Nana", "do": "react", "expr": "sad"}, {"who": "Milo", "do": "fall", "at": 5}]}]}
LUMA_SD = "(()=>{const c=document.querySelector('.s3-cv'); const g=c.getContext('2d').getImageData(0,0,c.width,c.height).data; let s=0,s2=0,n=0; for(let i=0;i<g.length;i+=4*97){const l=(g[i]+g[i+1]+g[i+2])/3; s+=l; s2+=l*l; n++;} return Math.sqrt(s2/n-(s/n)**2);})()"
CARDS = "(()=>{const W=window.__s3.chains[0].W; return W.chars.filter(c=>c.rig&&c.rig.ink).map(c=>[c.name, !!(c.rig.ink.card&&c.rig.ink.card.visible), c.rig.ink.card?c.rig.ink.card.layers.mask:0, c.rig.style])})()"


def main():
    fails, checks = 0, 0

    def check(ok, msg):
        nonlocal fails, checks
        checks += 1
        if not ok:
            fails += 1; print("FAIL", msg)

    # 1. inkstory: beat order, vertical spec, cues copied from narration, demo sources, data stays data
    spec = inkstory.make_spec(None, 1)
    beats = spec["director"]["beats"]
    check(spec["format"] == "vertical" and spec["scenes"][0]["visual"]["look"] == "ink", "demo is not a vertical ink spec")
    check(beats[0] == "hook" and beats[1] == "setting" and beats[-1] == "callback" and beats.index("snap") < beats.index("deadpan") < beats.index("analogy") < beats.index("consequence"),
          f"beat order wrong: {beats}")
    check(spec["director"]["warnings"] == [], f"demo warnings: {spec['director']['warnings']}")
    check(len(spec["director"]["sources"]) >= 3 and all(u.startswith("https://") for u in spec["director"]["sources"]), "demo sources missing")
    norm = lambda s: " ".join(w.strip(".,!?").lower() for w in s.split())
    for sc in spec["scenes"]:
        for a in sc["visual"].get("actions", []):
            check(not a.get("cue") or norm(a["cue"]) in norm(sc["say"]), f"cue not in narration: {a.get('cue')!r} / {sc['say']!r}")
    check(json.dumps(spec) == json.dumps(inkstory.make_spec(None, 1)), "make_spec not deterministic")
    o = {"title": "<script>x</script>T", "cast": [{"name": "Al", "src": "../../x.glb"}],
         "beats": [{"beat": "callback", "say": "Back again."}, {"beat": "hook", "say": "A <b>thing</b> happened."}, {"beat": "weird", "say": "Then more."}]}
    s2 = inkstory.make_spec(o, 0); txt = json.dumps(s2)
    check(s2["director"]["beats"] == ["hook", "beat", "callback"], f"outline not reordered: {s2['director']['beats']}")
    check("<" not in txt and '"src"' not in txt, "outline markup or src leaked into the spec")
    check(any("missing beat: snap" in w for w in s2["director"]["warnings"]), "missing beats not reported")

    d = Path(tempfile.mkdtemp())
    pd = d / "p"; (pd / "render" / "assets" / "vendor").mkdir(parents=True, exist_ok=True)
    (pd / "render" / "assets" / "vendor" / "three-r187.min.js").write_bytes((R / "vendor" / "three" / "three-r187.min.js").read_bytes())
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome")
        pg = b.new_page(viewport={"width": 540, "height": 960})
        shot = lambda t: (pg.evaluate(f"async()=>{{await window.seek({t})}}"), hashlib.md5(pg.screenshot()).hexdigest())[1]

        def load(v, dur=6):
            s, tl = spec_of(v, dur=dur)
            pg.goto(page(pd, s, tl)); pg.wait_for_function("window.__ready===true", timeout=60000)

        # 2. look ink + every verb on ink characters: renders, cards on their own layer, no errors, deterministic
        load(VERBS)
        hs = {t: shot(t) for t in (0.3, 1.2, 2.6, 3.4, 4.4, 5.4)}
        check(pg.evaluate(LUMA_SD) > 12, "ink frame looks blank")
        check(pg.evaluate("window.__errors") == [], f"runtime errors: {pg.evaluate('window.__errors')}")
        cards = pg.evaluate(CARDS)
        check(len(cards) == 3 and all(c[3] == "ink" for c in cards), f"ink cast not built: {cards}")
        check(all(c[2] == 8 for c in cards if c[1]) and any(c[1] for c in cards), f"cards not on layer 3: {cards}")
        check(len(set(hs.values())) == len(hs), "frames do not change across verbs")
        check(shot(3.4) == hs[3.4] and shot(0.3) == hs[0.3], "ink seek is not deterministic")
        # the rig still drives the card: a walker's card moves with its root
        mv = pg.evaluate("""async()=>{const W=window.__s3.chains[0].W, c=W.chars.find(c=>c.name==='Nana'); const r=[];
          for (const t of [2.1, 3.9]) { await window.seek(t); const m=c.rig.ink.card.matrixWorld.elements; r.push([m[12], m[14], c.rig.root.position.x, c.rig.root.position.z]); } return r;}""")
        dc = ((mv[1][0] - mv[0][0]) ** 2 + (mv[1][1] - mv[0][1]) ** 2) ** .5; dr = ((mv[1][2] - mv[0][2]) ** 2 + (mv[1][3] - mv[0][3]) ** 2) ** .5
        check(dr > .5 and abs(dc - dr) < .6 * dr + .3, f"card does not follow the runner: card {dc:.2f} m, root {dr:.2f} m")
        # 3. glide grammar defaults on in an ink world: holds creep in, some shots roll, transitions are glides or cuts
        info = [pg.evaluate(f"async()=>{{await window.seek({t}); return window.__s3.inkCam}}") for t in (0.5, 1.5, 2.5, 4.2, 5.8)]
        check(all(i and "roll" in i for i in info), f"glide camera inactive: {info}")
        c1 = pg.evaluate("async()=>{await window.seek(0.5); return window.__s3.inkCam.pos}")
        c2 = pg.evaluate("async()=>{await window.seek(1.5); return window.__s3.inkCam.pos}")
        check(c1 != c2, "hold does not creep")
        trs = pg.evaluate("window.__s3.chains[0].W.inkShots.slice(1).map(s=>s._inkTr && s._inkTr.D)")
        check(all(x == 0 or 18 <= x <= 40 for x in trs if x is not None), f"glide lengths outside 18-40 frames: {trs}")
        # 4. world ink: turning it off changes the picture; lens blur only with ink-lens and only on close/medium framings
        a = shot(0.6)
        load({**VERBS, "look": {"base": "ink", "ink": 0}}); b0 = shot(0.6)
        check(a != b0, "world ink pass has no effect")
        check(pg.evaluate("window.__s3.inkFocus || null") is not None, "ink should focus the lens on the subject")
        load({**VERBS, "look": "ink-sharp"}); s0 = shot(0.6)
        check(pg.evaluate("window.__s3.inkFocus || null") is None, "ink-sharp should not compute lens blur")
        check(s0 != a, "lens blur has no effect on a medium shot")
        f = None
        load(VERBS); shot(0.6); f = pg.evaluate("window.__s3.inkFocus")
        check(f and f["d"] > 0 and f["hf"] > .25, f"ink did not focus on the subject: {f}")
        check(pg.evaluate("window.__errors") == [], f"ink lens errors: {pg.evaluate('window.__errors')}")
        # 5. castStyle ink outside an ink world (cards on layer 0, toon renderer), and cameraStyle glide on a toon world
        load({**VERBS, "look": "toon", "castStyle": "ink", "cameraStyle": "glide"})
        shot(2.6); cards = pg.evaluate(CARDS)
        check(cards and all(c[2] == 1 for c in cards if c[1]) and any(c[1] for c in cards), f"ink cast in toon world: {cards}")
        check(pg.evaluate("!!window.__s3.inkCam") and pg.evaluate(LUMA_SD) > 12, "glide on toon world failed")
        check(pg.evaluate("window.__errors") == [], f"toon+ink errors: {pg.evaluate('window.__errors')}")
        # 6. default look is untouched: no ink cast, no glide grammar
        load({**VERBS, "look": "ps2"}); shot(2.6)
        check(pg.evaluate(CARDS) == [] and not pg.evaluate("window.__s3.inkCam && window.__s3.chains[0].W.inkCam"), "ink leaked into a ps2 world")
        # 7. the demo story's first scenes build and render in an ink world
        sv = inkstory.make_spec(None, 1)
        v = sv["scenes"][0]["visual"]
        load(v, dur=4); shot(1.0)
        check(pg.evaluate(LUMA_SD) > 12 and pg.evaluate("window.__errors") == [], f"demo scene failed: {pg.evaluate('window.__errors')}")
        b.close()
    print(f"{checks - fails}/{checks} ink checks passed")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
