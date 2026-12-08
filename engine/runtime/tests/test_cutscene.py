"""Cutscene look tests (46h-cutscene.js rig / look / letterbox, 46i-cutscene-sets.js sets), driven in headless Chrome:
  * the realistic rig builds for every outfit and hair: ~7.5 heads tall, adult height, finite transforms, arms down at rest
    (no T-pose), the face decals exist, skinned knees/elbows follow the bones,
  * every cutscene set (and two older sets under the cinematic look) loads with no page errors and a non-blank picture,
  * every gesture the met-me director may ask for runs on the rig with finite transforms and no errors,
  * letterbox math (pure function) and the rendered band: black above and below, picture inside, captions under it,
  * framing sweep: every met-me set x place x day/night, the speaker shot and every cutaway shot type the director emits,
    with no camera inside geometry, no empty frame and no head cut by the frame edge (the framing QA gate's flags).
Run: ~/VideoStudio/.venv/bin/python engine/runtime/tests/test_cutscene.py"""
import json, math, sys, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_scene3d import R, page, spec_of  # noqa: E402

sys.path.insert(0, str(R.parent))
from director import metme  # noqa: E402

SETS = ["mountain_house", "ski_slope", "golf_course", "frat_living", "coffee_house", "stone_quad", "lecture", "trading_floor"]
OUTFITS = ["suit", "blazer", "quarterzip", "vest", "track", "ski", "polo", "oxford", "sweater", "hoodie", "tee", "dress"]
HAIRS = ["short", "side", "slick", "messy", "buzz", "curly", "long", "bob", "ponytail", "bun", "bald"]


def cine(cast, kind="mountain_house", **kw):
    v = {"type": "scene3d", "look": "cinematic", "castStyle": "cinematic", "letterbox": "6:5", "set": {"kind": kind, "time": "day"},
         "cast": cast, "shots": [{"shot": "wide", "subject": cast[0]["name"] if cast else "room", "camera": "static"}]}
    v.update(kw)
    return v


RIG_INFO = """()=>{const W=window.__s3.chains[0].W, T=window.THREE; return W.chars.filter(c=>c.kind==='person'&&!c.extra).map(c=>{const R=c.rig;
  R.root.updateMatrixWorld(true); let fin=true; R.root.traverse(o=>{const e=o.matrixWorld.elements; for(const x of e) if(!Number.isFinite(x)) fin=false;});
  const shp=R.sh.map(g=>g.getWorldPosition(new T.Vector3())), hdp=R.hand.map(g=>g.getWorldPosition(new T.Vector3()));
  const sh=shp.map(v=>v.y), hd=hdp.map(v=>v.y), tpose=[0,1].every(k=>Math.abs(hdp[k].y-shp[k].y)<.15&&Math.hypot(hdp[k].x-shp[k].x,hdp[k].z-shp[k].z)>.45);
  let skin=0; R.root.traverse(o=>{if(o.userData&&o.userData.s3skin) skin++;});
  return {name:c.name, tpose, style:R.style, cut:R.cut, h:R.height, heads:R.headsTall, fin, sh, hd, face:!!(R.face&&R.face.dec), fing:!!R.fing, skin};});}"""


LENS_ON_WALL_JS = """(() => { const S3 = window.__s3, out = [];
  (S3.chains || []).forEach(ch => { const W = ch.W; if (!W) return; ch.scenes.forEach(s => { const f = S3.camAtScene && S3.camAtScene[s.i]; if (!f) return;
    for (let k = 0; k <= 12; k++) { const t = s.a + (s.b - s.a) * k / 12.5, cp = f(t); if (!cp || !cp.pos) continue;
      const w = (W.solids || []).find(b => b.max.y >= 2.4 && b.max.y < 8 && cp.tgt.y < b.max.y && cp.pos.y >= b.max.y - .01 && cp.pos.y < b.max.y + 1.2
        && cp.pos.x > b.min.x - .5 && cp.pos.x < b.max.x + .5 && cp.pos.z > b.min.z - .5 && cp.pos.z < b.max.z + .5);
      if (w) out.push([s.i + 1, +t.toFixed(2), +cp.pos.y.toFixed(2)]); } }); });
  return out; })()"""


def sweep_script(kind, place, time_="day"):
    """a met-me script that puts one person at `place` and cuts to every shot type metme emits (each on both sides, one
    with a speaker beat first); the hero stands where metme puts him, the closer pushes in. A set the hero may not address
    from (not in metme.HOME_SETS) is an away set: the hero talks from mountain_house and the cutaways cut away to it."""
    away = kind not in metme.HOME_SETS
    lines = [{"say": "One two three four five six.", "speaker": True}]
    for k, shot in enumerate(["medium", "close", "full", "wide", "medium", "close", "full", "wide"]):
        lines.append({"say": "One two three four five six seven.", "shot": shot, "subject": "Kip", "beat": k == 4,
                      **({"places": {"Kip": place}} if k == 0 else {}), **({"set": kind, "cast": ["Kip"]} if away and k == 0 else {})})
    return {"x": "testing", "me": {"name": "Finn", "outfit": "hoodie", "hair": "messy"},
            "people": {"Kip": {"outfit": "tee", "hair": "short", "at": place}},
            "home": {"set": "mountain_house" if away else kind, "time": time_, "cast": [] if away else ["Kip"]}, "lines": lines}


def main():
    fails, checks = 0, 0

    def check(ok, msg):
        nonlocal fails, checks
        checks += 1
        if not ok:
            fails += 1
            print("FAIL", msg)

    d = Path(tempfile.mkdtemp())
    (d / "render" / "assets" / "vendor").mkdir(parents=True, exist_ok=True)
    (d / "render" / "assets" / "vendor" / "three-r187.min.js").write_bytes((R / "vendor" / "three" / "three-r187.min.js").read_bytes())

    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome")
        pg = b.new_page(viewport={"width": 540, "height": 960})
        perr = []
        pg.on("pageerror", lambda e: perr.append(str(e)))

        def load(v, dur=4, extra=None):
            perr.clear()
            spec, tl = spec_of(v, dur=dur)
            spec.update(extra or {})
            pg.goto(page(d, spec, tl))
            pg.wait_for_function("window.__ready===true", timeout=90000)

        # 1. letterbox math (pure) on the page's own function
        load(cine([{"name": "Ava", "outfit": "suit"}]))
        rect = pg.evaluate("window.__s3cut.frameRect(1.2, 1080, 1920, .5)")
        check(rect == {"a": 1.2, "x": 0, "y": 510, "w": 1080, "h": 900}, f"6:5 band in 1080x1920: {rect}")
        rect = pg.evaluate("window.__s3cut.frameRect(2.5, 540, 960, .9)")
        check(rect["y"] + rect["h"] <= 960 and rect["y"] >= 0 and rect["w"] == 540 and rect["h"] == 216, f"wide band clamped inside: {rect}")
        rect = pg.evaluate("window.__s3cut.frameRect(.5, 540, 960)")
        check(rect["h"] == 960 and rect["w"] == 480 and rect["x"] == 30, f"tall picture pillarboxed: {rect}")
        asp = pg.evaluate("['6:5','16:9','4x3',true,'cutscene','wide','nonsense',1.5].map(window.__s3cut.aspect)")
        check([round(x, 3) for x in asp] == [1.2, 1.778, 1.333, 1.2, 1.2, 1.778, 0, 1.5], f"aspect parsing: {asp}")
        check(set(pg.evaluate("window.__s3cut.outfits")) >= set(OUTFITS) and set(pg.evaluate("window.__s3cut.hairs")) >= set(HAIRS), "outfit/hair tables")
        # rendered band: black rows above and below, a picture in between
        pg.evaluate("async()=>{await window.seek(1)}")
        rows = pg.evaluate("""(()=>{const c=document.querySelector('.s3-cv'); const g=c.getContext('2d'); const H=c.height, W=c.width;
          const row=y=>{const d=g.getImageData(0,Math.round(y*H),W,1).data; let s=0; for(let i=0;i<d.length;i+=4) s+=d[i]+d[i+1]+d[i+2]; return s/(W*3);};
          return [row(.1), row(.25), row(.4), row(.5), row(.6), row(.9)];})()""")
        check(rows[0] < 4 and rows[-1] < 4, f"letterbox bars not black: {rows}")
        check(min(rows[2:5]) > 20, f"picture band blank: {rows}")
        check(not perr and not pg.evaluate("window.__errors"), f"errors on letterbox page: {perr} {pg.evaluate('window.__errors')}")

        # 2. the rig: every outfit and hair, both sexes, glasses/hats
        cast = []
        for i, o in enumerate(OUTFITS):
            cast.append({"name": f"P{i}a", "outfit": o, "hair": HAIRS[i % len(HAIRS)], "skin": i % 6, "sex": "f" if i % 2 else "m",
                         "glasses": [False, True, "sun"][i % 3], "hat": "beanie" if o == "ski" else None, "at": [((i % 6) - 2.5) * 1.1, 1.5 + (i // 6) * 1.6]})
        for j, h in enumerate(HAIRS):
            cast.append({"name": f"H{j}b", "outfit": "tee", "hair": h, "skin": (j + 2) % 6, "sex": "f" if j % 2 else "m", "at": [((j % 6) - 2.5) * 1.1, -1.8 - (j // 6) * 1.6]})
        cast = [{k: v for k, v in c.items() if v is not None} for c in cast]
        load(cine(cast, set={"kind": "stone_quad", "time": "day"}))
        pg.evaluate("async()=>{await window.seek(.5)}")
        info = pg.evaluate(RIG_INFO)
        check(len(info) == len(cast), f"built {len(info)} of {len(cast)} people")
        for r in info:
            check(r["style"] == "cinematic" and r["cut"], f"{r['name']}: not the cinematic rig ({r['style']})")
            check(r["fin"], f"{r['name']}: non-finite transform")
            check(1.5 < r["h"] < 2.05, f"{r['name']}: height {r['h']:.2f} m")
            check(r["heads"] and 6.0 <= r["heads"] <= 7.2, f"{r['name']}: {r['heads']} heads tall")
            check(not r["tpose"], f"{r['name']}: T-pose (both hands out at shoulder height)")
            check(any(hd < s - .35 for hd, s in zip(r["hd"], r["sh"])), f"{r['name']}: neither hand below the shoulders {r['hd']} vs {r['sh']}")
            check(r["face"] and r["fing"] and r["skin"] >= 1, f"{r['name']}: face decals / fingers / skin-tagged head missing")
        # skinning: a bent elbow moves the forearm vertices (the skin follows the bone)
        moved = pg.evaluate("""async()=>{const W=window.__s3.chains[0].W, c=W.chars[0], R=c.rig; await window.seek(.5);
          let arm=null; R.sh[0].traverse(o=>{if(!arm&&o.isMesh&&o.geometry&&o.geometry.attributes.position.count>100) arm=o;});
          if(!arm) return -1; const a=arm.geometry.attributes.position.array.slice(); R.el[0].rotation.x-=1.2; W.anims.forEach(f=>f(.5));
          const b=arm.geometry.attributes.position.array; let m=0; for(let i=0;i<a.length;i++) m=Math.max(m,Math.abs(a[i]-b[i])); return m;}""")
        check(moved > .05, f"elbow skinning: forearm vertices moved {moved}")
        check(not perr and not pg.evaluate("window.__errors"), f"errors on rig page: {perr} {pg.evaluate('window.__errors')}")

        # 3. every set loads (new cutscene sets + two older ones under the cinematic look)
        for k in SETS:
            load(cine([{"name": "Ava", "outfit": "quarterzip", "hair": "side"}], kind=k))
            pg.evaluate("async()=>{await window.seek(1.2)}")
            sd = pg.evaluate("(()=>{const c=document.querySelector('.s3-cv'); const g=c.getContext('2d').getImageData(0,0,c.width,c.height).data; let s=0,s2=0,n=0; for(let i=0;i<g.length;i+=4*97){const l=(g[i]+g[i+1]+g[i+2])/3; s+=l; s2+=l*l; n++;} return Math.sqrt(s2/n-(s/n)**2);})()")
            places = pg.evaluate("(()=>{const W=window.__s3.chains[0].W; const P=W.places||[]; return P instanceof Map ? [...P.keys()] : Array.isArray(P) ? P.map(p=>p.name) : Object.keys(P);})()")
            errs = pg.evaluate("window.__errors")
            check(not perr and not errs, f"set {k}: errors {perr} {errs}")
            check(sd > 15, f"set {k}: picture looks blank (sd {sd:.1f})")
            norm = lambda x: "".join(ch for ch in x.lower() if ch.isalnum())
            for want in metme.SETS.get(k, []):
                check(norm(want) in {norm(x) for x in places}, f"set {k}: place {want!r} missing (have {places})")

        # 4. every gesture the director allows runs on the rig (one person per gesture, staggered), plus pockets / sit
        dos = sorted(metme.DOS - {"walk", "stand", "sit"})
        cast, acts = [], []
        for i, g in enumerate(dos):
            nm = "G" + "abcdefghijklmnopqrstuvwxyz"[i % 26] + "abcdefghijklmnopqrstuvwxyz"[i // 26]
            cast.append({"name": nm, "outfit": OUTFITS[i % len(OUTFITS)], "hair": "short", "at": [((i % 8) - 3.5) * 1.3, 3 - (i // 8) * 2.2]})
            acts.append({"who": nm, "do": g, "time": .2, "dur": 2.5, **({"to": "Ga"} if g in ("point", "give", "handshake", "high_five", "fist_bump", "look") and nm != "Ga" else {})})
        cast.append({"name": "Sitter", "outfit": "suit", "hair": "side", "at": "bench"})
        acts.append({"who": "Sitter", "do": "sit", "to": "bench", "time": 0})
        load(cine(cast, kind="stone_quad", actions=acts), dur=4)
        for t in (.3, 1.0, 1.8, 2.6):
            pg.evaluate(f"async()=>{{await window.seek({t})}}")
            info = pg.evaluate(RIG_INFO)
            bad = [r["name"] for r in info if not r["fin"]]
            check(not bad, f"gestures: non-finite transforms at {t}s for {bad}")
        errs = pg.evaluate("window.__errors")
        check(not perr and not errs, f"gestures: errors {perr} {errs[:5]}")
        sit = pg.evaluate("(()=>{const W=window.__s3.chains[0].W, c=W.chars.find(c=>c.name==='Sitter'); return c.rig.root.position.y + c.rig.hipY*(c.rig.sc||1);})()")
        check(.25 < sit < 1.1, f"sitter hip height {sit}")

        # 5. a whole met-me demo spec renders without page errors (captions in cutscene style, under the band)
        spec = metme.make_spec(metme.DEMOS["wharton"], 7, look="cinematic")   # this file tests the cutscene look (ps2real: test_ps2real)
        spec.update({"_w": 540, "_h": 960, "_fps": 30})
        scs, t = [], 0.0
        for s in spec["scenes"]:
            scs.append({"id": s["id"], "start": t, "dur": 3.0, "phrases": [], "cues": {}}); t += 3.0
        perr.clear()
        pg.goto(page(d, spec, {"total": t, "fps": 30, "scenes": scs, "captions": []}))
        pg.wait_for_function("window.__ready===true", timeout=90000)
        for tt in (1, 7, 10, 13, 19):
            pg.evaluate(f"async()=>{{await window.seek({tt})}}")
        check(not perr and not pg.evaluate("window.__errors"), f"met-me demo: errors {perr} {pg.evaluate('window.__errors')}")
        check(pg.evaluate("document.getElementById('stage').classList.contains('cut-caps')"), "cutscene caption look not applied")

        # 6. framing sweep: for every met-me set, place and time of day, every shot metme emits (speaker address / beat with its
        #    angle, height and zoom; medium / close / full / wide cutaways with theirs; both sides) solves with the lens outside
        #    every solid, the subject in the picture and the subject's head not cut by the frame edge
        for kind, places in metme.SETS.items():
            for place in places:
                for tm in ("day", "night"):
                    spec = metme.make_spec(sweep_script(kind, place, tm), 7, look="cinematic")
                    spec.update({"_w": 540, "_h": 960, "_fps": 30})
                    scs, t = [], 0.0
                    for s in spec["scenes"]:
                        scs.append({"id": s["id"], "start": t, "dur": 2.6, "phrases": [], "cues": {}}); t += 2.6
                    perr.clear()
                    pg.goto(page(d, spec, {"total": t, "fps": 30, "scenes": scs, "captions": []}))
                    pg.wait_for_function("window.__ready===true", timeout=90000)
                    fr = pg.evaluate("window.__s3FrameReport()")
                    for sh in fr["shots"]:
                        subs = [x for x in (sh.get("subjects") or [sh.get("subject")]) if x]
                        bad = [x for x in sh.get("problems", []) if "inside geometry" in x or "no subject" in x or any(f"head of {s} cut" in x for s in subs)]
                        check(not bad, f"framing {kind}/{place}/{tm} scene {sh.get('scene', 0) + 1} {sh.get('type')}: {bad}")
                    # the rendered lens path never sits on top of a room wall looking down through the ceiling (a grey frame the
                    # frame report does not see): sampled on the registered path the renderer and both reports read
                    up = pg.evaluate(LENS_ON_WALL_JS)
                    check(not up, f"framing {kind}/{place}/{tm}: lens above a room wall at {up[:3]}")
                    check(not perr, f"framing {kind}/{place}/{tm}: page errors {perr}")
        b.close()
    print(f"{checks - fails}/{checks} checks passed")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
