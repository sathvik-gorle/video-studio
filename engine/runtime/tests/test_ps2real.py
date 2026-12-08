"""ps2real tests (46j-ps2-models.js cast, 46k-ps2-look.js look, 46l-ps2-sets.js sets, engine/ps2_assets.py prebuild), headless Chrome:
  * the manifest: every asset MIT / CC0 with an attribution line; prebuild stages the packs only for ps2real videos, as
    assets/ps2/<16 hex>.glb.js files, and replaces any author-supplied asset map,
  * models load: every cast member is a skinned Rocketbox model of adult height, the clip library is there,
  * animation is a pure function of time: the same frame rendered twice (with other frames in between, in any order) gives
    identical pixels; different frames differ (the bodies and faces move),
  * the look toggles: "look": "ps2real" gives the retro family with per-vertex lit materials and the ps2real flag, a
    "cinematic" look with "castStyle": "ps2real" keeps the models under per-pixel shading, no ps2real anything → no models,
  * a missing asset pack is a clear page error and the cast falls back to the procedural cinematic rig,
  * no page errors anywhere.
Needs the asset packs (~/VideoStudio/assets/ps2, built by engine/ps2assets/build.py); without them only the manifest, prebuild
and missing-pack checks run.
Run: ~/VideoStudio/.venv/bin/python engine/runtime/tests/test_ps2real.py"""
import hashlib, json, re, sys, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_scene3d import R, page, spec_of  # noqa: E402

sys.path.insert(0, str(R.parent))
import prebuild  # noqa: E402
import ps2_assets  # noqa: E402

CAST = [{"name": "Grant", "role": "hero", "model": "bm02", "at": "speaker spot", "expression": "deadpan"},
        {"name": "Derek", "role": "support", "outfit": "shirt", "at": "desks"},
        {"name": "Priya", "role": "support", "sex": "f", "outfit": "suit", "at": "desks"}]
ACTIONS = [{"who": "Derek", "do": "sit", "to": "desks", "time": 0}, {"who": "Priya", "do": "sit", "to": "desks", "time": 0},
           {"who": "Derek", "do": "type", "time": .2, "dur": 5}, {"who": "Grant", "do": "point", "time": 2.0, "dur": 1.5}]


def visual(look="ps2real", cast_style=None, kind="ps2_trading_lodge", shots=None):
    v = {"type": "scene3d", "look": look, "letterbox": "4:5", "set": {"kind": kind, "time": "day"}, "cast": json.loads(json.dumps(CAST)),
         "actions": json.loads(json.dumps(ACTIONS)), "shots": shots or [{"shot": "medium", "subject": "Grant", "camera": "drift", "crossers": 0}]}
    if cast_style:
        v["castStyle"] = cast_style
    if kind != "ps2_trading_lodge":
        v["cast"] = v["cast"][:1]; v["cast"][0]["at"] = "meadow"; v["actions"] = []
    return v


def speech_tl(tl, text="I quit my job and moved to the mountains to trade."):
    """even word timings for one narrated line (the face module drives visemes from them)"""
    ws = text.split()
    words = [{"w": w, "s": round(.3 + i * .3, 3), "e": round(.3 + i * .3 + .24, 3)} for i, w in enumerate(ws)]
    sc = tl["scenes"][0]
    sc["phrases"] = [{"text": text, "start": .3, "end": .3 + len(ws) * .3, "who": "Grant", "line": 0}]
    sc["lines"] = [{"line": 0, "who": "Grant", "start": .3, "end": .3 + len(ws) * .3, "words": words}]
    return tl


CANVAS_HASH = "(()=>{const c=document.querySelector('.s3-cv'); const d=c.getContext('2d').getImageData(0,0,c.width,c.height).data; let h=2166136261>>>0; for(let i=0;i<d.length;i+=7){h^=d[i]; h=Math.imul(h,16777619)>>>0;} return h+':'+c.width+'x'+c.height;})()"
CANVAS_STDEV = "(()=>{const c=document.querySelector('.s3-cv'); const g=c.getContext('2d').getImageData(0,0,c.width,c.height).data; let s=0,s2=0,n=0; for(let i=0;i<g.length;i+=4*97){const l=(g[i]+g[i+1]+g[i+2])/3; s+=l; s2+=l*l; n++;} return Math.sqrt(s2/n-(s/n)**2);})()"
WORLD = """(()=>{const W=window.__s3.chains[0].W, T=THREE; const ch=W.chars.filter(c=>c.kind==='person'&&!c.extra);
  const mats=new Set(); ch.forEach(c=>c.rig.root.traverse(o=>{ if(o.isSkinnedMesh) (Array.isArray(o.material)?o.material:[o.material]).forEach(m=>mats.add((m.type||'')+(m.defines&&'RX_LIT' in m.defines?'+RX_LIT':''))); }));
  return {look:{family:W.look.family, ps2r:!!W.look.ps2r, cine:!!W.look.cine, pixel:W.look.pixel}, mats:[...mats],
    chars: ch.map(c=>{const R=c.rig, A=R.ps2r; let fin=true; R.root.updateMatrixWorld(true); R.root.traverse(o=>{for(const x of o.matrixWorld.elements) if(!Number.isFinite(x)) fin=false;});
      let skinned=0; R.root.traverse(o=>{if(o.isSkinnedMesh) skinned++;});
      return {name:c.name, style:R.style, model:A?A.id:null, h:R.height, fin, skinned, bones:A?A.bones.length:0,
        head:A?+A.head.getWorldPosition(new T.Vector3()).y.toFixed(3):null, morphs:A?A.meshes.reduce((n,m)=>n+(m.morphTargetInfluences||[]).length,0):0};})};})()"""
POSE = """(()=>{const W=window.__s3.chains[0].W; return W.chars.filter(c=>c.rig&&c.rig.ps2r).map(c=>{const A=c.rig.ps2r; return [A.bones.map(b=>b.quaternion.toArray().map(x=>x.toFixed(5)).join(',')).join(';'),
  A.meshes.map(m=>Array.from(m.morphTargetInfluences||[]).map(x=>x.toFixed(4)).join(',')).join('|')];});})()"""


def main():
    fails, checks = 0, 0

    def check(ok, msg):
        nonlocal fails, checks
        checks += 1
        if not ok:
            fails += 1
            print("FAIL", msg)

    # 1. manifest: licences and attribution
    man = ps2_assets.manifest()
    check(set(man["packs"]) >= {"rocketbox", "polyhaven"}, f"packs: {list(man['packs'])}")
    for k, p in man["packs"].items():
        check(str(p.get("license", "")).split("-")[0] in ("MIT", "CC0"), f"pack {k} licence {p.get('license')}")
        check(len(p.get("attribution", "")) > 10, f"pack {k} attribution")
    kinds = {a["kind"] for a in man["assets"].values()}
    check(kinds >= {"avatar", "anim", "prop", "surfaces"}, f"asset kinds {kinds}")
    check("Rocketbox" in ps2_assets.attribution_line() and "Poly Haven" in ps2_assets.attribution_line(), "attribution line")
    check(not re.search(r"/Users/|/home/", json.dumps(man)), "manifest holds an absolute home path")
    have = all((ps2_assets.home() / a["file"]).exists() for a in man["assets"].values())
    if not have:
        print("NOTE asset packs not built under ~/VideoStudio/assets/ps2: model / render checks skipped")

    d = Path(tempfile.mkdtemp())

    def project(name, v, tl_fn=None):
        spec, tl = spec_of(v, dur=6)
        if tl_fn:
            tl = tl_fn(tl)
        pd = d / name
        (pd / "render").mkdir(parents=True, exist_ok=True)
        (pd / "timeline.json").write_text(json.dumps(tl))
        prebuild.prebuild(spec, pd, pd / "render")
        return spec, tl, pd

    # 2. prebuild: staged only for ps2real, safe names, author map replaced
    spec, tl, pd = project("plain", {"type": "scene3d", "set": {"kind": "town"}, "cast": [{"name": "A"}]})
    check("ps2assets" not in spec and not (pd / "render" / "assets" / "ps2").exists(), "assets staged for a non-ps2real video")
    v = visual(); spec0 = {"x": 1}
    spec, tl, pd = project("ps2", v, speech_tl)
    P = spec.get("ps2assets") or {}
    check(isinstance(P.get("assets"), dict), "no ps2assets map")
    check(all(re.fullmatch(r"assets/ps2/[0-9a-f]{16}\.glb\.js", s) for s in P.get("assets", {}).values()), "staged file names")
    if have:
        check(len(P["assets"]) == len(man["assets"]) and not P["missing"], f"staged {len(P['assets'])}/{len(man['assets'])}, missing {P.get('missing')}")
        check(all((pd / "render" / s).exists() for s in P["assets"].values()), "staged files exist")
    evil, _ = spec_of(visual(), dur=6); evil["ps2assets"] = {"assets": {"avatar:x": "https://evil.example/a.glb.js"}}
    (d / "evil" / "render").mkdir(parents=True, exist_ok=True); (d / "evil" / "timeline.json").write_text(json.dumps(tl))
    prebuild.prebuild(evil, d / "evil", d / "evil" / "render")
    check("evil.example" not in json.dumps(evil), "author-supplied ps2assets kept")

    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome")
        pg = b.new_page(viewport={"width": 540, "height": 960})
        perr, reqs = [], []
        pg.on("pageerror", lambda e: perr.append(str(e)))
        pg.on("request", lambda r: reqs.append(r.url))

        def load(pd_, spec_, tl_):
            perr.clear()
            pg.goto(page(pd_, spec_, tl_)); pg.wait_for_function("window.__ready===true", timeout=180000)

        # 3. missing pack: clear error, procedural fallback, nothing fetched from outside
        ms, mtl = spec_of(visual(), dur=6); ms["ps2assets"] = {"assets": {}, "meta": {}, "missing": ["rocketbox", "polyhaven"], "attribution": ""}
        mpd = d / "missing"; (mpd / "render" / "assets" / "vendor").mkdir(parents=True, exist_ok=True)
        (mpd / "render" / "assets" / "vendor" / "three-r187.min.js").write_bytes((R / "vendor" / "three" / "three-r187.min.js").read_bytes())
        load(mpd, ms, mtl); pg.evaluate("async()=>{await window.seek(1)}")
        errs = pg.evaluate("window.__errors")
        check(any("asset pack(s) missing" in e and "rocketbox" in e for e in errs), f"missing pack not reported: {errs}")
        w = pg.evaluate(WORLD)
        check(len(w["chars"]) == 3 and all(c["style"] == "cinematic" and c["fin"] for c in w["chars"]), f"fallback cast: {w['chars']}")
        check(not perr, f"page errors (missing pack): {perr}")
        check(pg.evaluate(CANVAS_STDEV) > 4, "blank picture with a missing pack")

        if have:
            # 4. models load
            load(pd, spec, tl); pg.evaluate("async()=>{await window.seek(1.3)}")
            info = pg.evaluate("({ready: window.__ps2r.ready, err: window.__ps2r.err, avatars: window.__ps2r.avatars(), clips: window.__ps2r.clips().length, chars: window.__ps2r.chars()})")
            check(info["ready"] and not info["err"], f"ps2r not ready: {info['err']}")
            check(len(info["avatars"]) >= 10 and info["clips"] >= 30, f"library: {len(info['avatars'])} avatars, {info['clips']} clips")
            w = pg.evaluate(WORLD)
            check(len(w["chars"]) == 3, f"cast size {len(w['chars'])}")
            for c in w["chars"]:
                check(c["style"] == "ps2real" and c["model"] and c["skinned"] >= 1 and c["bones"] >= 70, f"{c['name']}: not a skinned model {c}")
                check(1.55 < c["h"] < 2.0 and c["fin"], f"{c['name']}: height {c['h']} / finite {c['fin']}")
                check(c["morphs"] >= 15, f"{c['name']}: morph targets {c['morphs']}")
            g = {c["name"]: c for c in w["chars"]}
            check(g["Grant"]["model"] == "bm02", "explicit model ignored")
            check(g["Grant"]["head"] > 1.4 and g["Derek"]["head"] < g["Grant"]["head"] - .25, f"standing / seated heads: {g['Grant']['head']} {g['Derek']['head']}")
            check(pg.evaluate("window.__ps2r.chars()").__len__() >= 3, "__ps2r.chars()")
            # 5. the look
            check(w["look"]["family"] == "retro" and w["look"]["ps2r"] and w["look"]["pixel"] >= 1.5, f"look {w['look']}")
            check(all(m.endswith("+RX_LIT") and m.startswith("MeshLambert") for m in w["mats"]) and w["mats"], f"character materials not per-vertex lit: {w['mats']}")
            check(not any("evil" in u or u.startswith("http") for u in reqs), f"external requests: {[u for u in reqs if u.startswith('http')][:3]}")
            # 6. determinism: the same frame twice gives the same pixels and pose, in any order; different frames differ
            hs, poses = {}, {}
            for t in [1.3, 3.1, .4, 2.2, 1.3, 2.2, 4.75, 1.3]:
                pg.evaluate(f"async()=>{{await window.seek({t})}}")
                hh, po = pg.evaluate(CANVAS_HASH), pg.evaluate(POSE)
                if t in hs:
                    check(hs[t] == hh, f"t={t}: pixels differ between seeks ({hs[t]} vs {hh})")
                    check(poses[t] == po, f"t={t}: pose differs between seeks")
                hs[t], poses[t] = hh, po
            check(len(set(hs.values())) >= 4, f"frames do not change: {hs}")
            check(poses[1.3][0][0] != poses[2.2][0][0], "Grant's skeleton frozen")
            check(poses[1.3][0][1] != poses[2.2][0][1], "Grant's face frozen while speaking")
            check(poses[1.3][1][0] != poses[3.1][1][0], "Derek's skeleton frozen")
            # a fresh page seeking straight to a frame matches the page that got there through other frames
            load(pd, spec, tl); pg.evaluate("async()=>{await window.seek(2.2)}")
            check(pg.evaluate(CANVAS_HASH) == hs[2.2], "fresh page renders frame 2.2 differently")
            check(not perr and not pg.evaluate("window.__errors"), f"page errors: {perr} {pg.evaluate('window.__errors')}")
            # 7. the look toggles: cinematic look + ps2real cast keeps the models under per-pixel shading
            s2, tl2, pd2 = project("cine", visual(look="cinematic", cast_style="ps2real"), speech_tl)
            load(pd2, s2, tl2); pg.evaluate("async()=>{await window.seek(1)}")
            w2 = pg.evaluate(WORLD)
            check(not w2["look"]["ps2r"] and w2["look"]["cine"], f"cinematic look: {w2['look']}")
            check(all(c["style"] == "ps2real" for c in w2["chars"]), "ps2real cast under the cinematic look")
            check(w2["mats"] and all(m.startswith("MeshStandard") for m in w2["mats"]), f"cinematic materials: {w2['mats']}")
            check(pg.evaluate(CANVAS_HASH) != hs[1.3], "look change made no difference")
            check(not perr and not pg.evaluate("window.__errors"), f"page errors (cinematic): {perr} {pg.evaluate('window.__errors')}")
            # 8. the exterior set
            s3, tl3, pd3 = project("ext", visual(kind="ps2_lodge_exterior", shots=[{"shot": "wide", "subject": "Grant", "camera": "drift", "crossers": 0}]), speech_tl)
            load(pd3, s3, tl3); pg.evaluate("async()=>{await window.seek(1)}")
            check(pg.evaluate(CANVAS_STDEV) > 10, "exterior picture blank")
            check(not perr and not pg.evaluate("window.__errors"), f"page errors (exterior): {perr} {pg.evaluate('window.__errors')}")
            # 9. met-me on ps2real (director/metme.py): both demos and a framing sweep of the lodge places, every shot the
            #    director emits there, with the real assets: no page errors, lens outside every solid, subject in the picture,
            #    head not cut, every person a distinct model
            from director import metme

            def metme_page(name, spec_, each=2.6):
                spec_.update({"_w": 540, "_h": 960, "_fps": 30})
                scs, t0 = [], 0.0
                for sc in spec_["scenes"]:
                    scs.append({"id": sc["id"], "start": t0, "dur": each, "phrases": [], "cues": {}}); t0 += each
                tl_ = {"total": t0, "fps": 30, "scenes": scs, "captions": []}
                pdm = d / name; (pdm / "render").mkdir(parents=True, exist_ok=True); (pdm / "timeline.json").write_text(json.dumps(tl_))
                prebuild.prebuild(spec_, pdm, pdm / "render")
                load(pdm, spec_, tl_)
                return t0

            def frame_ok(label):
                fr = pg.evaluate("window.__s3FrameReport()")
                for sh in fr["shots"]:
                    subs = [x for x in (sh.get("subjects") or [sh.get("subject")]) if x]
                    bad = [x for x in sh.get("problems", []) if "inside geometry" in x or "no subject" in x or any(f"head of {s_} cut" in x for s_ in subs)]
                    check(not bad, f"met-me ps2real {label} scene {sh.get('scene', 0) + 1} {sh.get('type')}: {bad}")
                check(not perr and not pg.evaluate("window.__errors"), f"met-me ps2real {label}: page errors {perr} {pg.evaluate('window.__errors')}")

            for dk in metme.DEMOS:
                sp = metme.make_spec(metme.DEMOS[dk], 7, look="ps2real")
                tot = metme_page("mm-" + dk, sp)
                for tt in [tot * k / 9 + .3 for k in range(9)]:
                    pg.evaluate(f"async()=>{{await window.seek({tt:.2f})}}")
                ch = pg.evaluate("window.__ps2r.chars()")
                by = {}
                for c in ch:
                    by.setdefault(c["name"], set()).add(c["model"])
                check(all(len(v_) == 1 for v_ in by.values()) and len({next(iter(v_)) for v_ in by.values()}) == len(by), f"met-me {dk}: models shared or changing {by}")
                frame_ok(dk)
            sys.path.insert(0, str(Path(__file__).resolve().parent))
            from test_cutscene import sweep_script
            for place in metme.PS2_SETS["ps2_trading_lodge"]:
                if place == "speaker spot":
                    continue
                sc_ = sweep_script("mountain_house", "table", "day")
                sc_["people"]["Kip"]["at"] = place
                sc_["lines"][1]["places"] = {"Kip": place}
                sc_["home"]["set"] = "ps2_trading_lodge"
                metme_page("mm-sweep-" + place.replace(" ", "_"), metme.make_spec(sc_, 7, look="ps2real"))
                frame_ok("lodge/" + place)
            # 10. the "maxim" PS2 capture look (46m ps2out post chain) and the ps2-cutscene director (director/ps2cutscene.py):
            #     both demos (car, alps and snow) and a lodge variant: the post chain runs at the 640-wide internal size,
            #     frames are deterministic across seeks, the car's lens stays inside the cabin with the hero in the picture,
            #     ps2-caps captions, no page errors
            from director import ps2cutscene
            lodge = json.loads(json.dumps(ps2cutscene.DEMOS["crypto"])); lodge["set"] = "lodge"
            for dk, scr in list(ps2cutscene.DEMOS.items()) + [("lodge", lodge)]:
                sp = ps2cutscene.make_spec(scr, 7, look="maxim")
                tot = metme_page("pc-" + dk, sp)
                hs2 = {}
                for tt in [tot * k / 8 + .4 for k in range(8)]:
                    pg.evaluate(f"async()=>{{await window.seek({tt:.2f})}}")
                    hs2[round(tt, 2)] = pg.evaluate(CANVAS_HASH)
                    po = pg.evaluate("window.__ps2o.last")
                    check(po and 500 <= po["w"] <= 680 and po["h"] >= 360, f"ps2-cutscene {dk}: post chain not at a PS2-like internal size {po}")   # (640 wide at 1080; this page is 540)
                    if scr["set"] == "car":   # the lens stays inside the cabin (1.7 x 3.0 m, headliner 1.44 m at its crown)
                        cp = pg.evaluate("(()=>{const c=window.__s3cam; return c?[c.position.x,c.position.y,c.position.z]:null})()")
                        check(cp is None or (.5 < cp[1] < 1.32 and abs(cp[0]) < .85 and abs(cp[2]) < 1.5), f"ps2-cutscene {dk}: lens {cp} outside the cabin at t={tt:.2f}")
                t1 = sorted(hs2)[3]
                pg.evaluate(f"async()=>{{await window.seek({t1:.2f})}}")
                check(pg.evaluate(CANVAS_HASH) == hs2[t1], f"ps2-cutscene {dk}: frame {t1} differs on re-seek")
                check(len(set(hs2.values())) >= 3, f"ps2-cutscene {dk}: frames do not change {len(set(hs2.values()))}")
                wl = pg.evaluate("(()=>{const W=window.__s3.chains[0].W; return {ps2out:!!W.look.ps2out, ps2r:!!W.look.ps2r, room:W.room?{w:W.room.w,h:W.room.h}:null}})()")
                check(wl["ps2out"] and wl["ps2r"], f"ps2-cutscene {dk}: look {wl}")
                check(pg.evaluate("!!document.querySelector('.ps2-caps')"), f"ps2-cutscene {dk}: ps2 caption look missing")
                frame_ok("ps2-cutscene/" + dk)
        b.close()
    print(f"{checks - fails}/{checks} checks passed")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
