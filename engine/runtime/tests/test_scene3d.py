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


# one clean two-person script staged by every low-poly preset (original characters, no brands)
SAMPLE_SCRIPT = {"title": "Sample", "cast": [{"name": "Mabel", "preset": "intern", "role": "hero"}, {"name": "Otto", "preset": "ceo", "role": "support"}],
                 "scenes": [{"lines": [{"who": "Mabel", "say": "Rule one in this town: every meeting starts with a snack."}], "shot": {"type": "medium", "subject": "Mabel"}},
                            {"lines": [{"who": "Otto", "say": "I brought one grape. For all of us."}], "shot": {"type": "close", "subject": "Otto"}},
                            {"lines": [{"who": "Mabel", "say": "Bold. I respect the grape."}], "shot": {"type": "over_shoulder", "subject": "Mabel"}}]}


def synth_tl(spec):
    """A timeline with even word timings (0.3 s a word) for every line, so the face module knows who speaks when."""
    scenes, t = [], 0.0
    for k, s in enumerate(spec["scenes"]):
        lines, phr, cur = [], [], .3
        for i, l in enumerate(s.get("lines") or ([{"say": s.get("say", "")}] if s.get("say") else [])):
            ws = [w for w in str(l.get("say", "")).split() if w]
            words = [{"w": w, "s": round(cur + j * .3, 3), "e": round(cur + j * .3 + .24, 3)} for j, w in enumerate(ws)]
            end = cur + len(ws) * .3
            lines.append({"line": i, "who": l.get("who"), "start": round(cur, 3), "end": round(end, 3), "words": words})
            phr.append({"text": l.get("say", ""), "start": round(cur, 3), "end": round(end, 3), "who": l.get("who"), "line": i})
            cur = end + .25
        dur = max(2.5, cur + .3)
        scenes.append({"id": s.get("id") or f"s{k + 1}", "start": round(t, 3), "dur": round(dur, 3), "phrases": phr, "lines": lines, "cues": {}})
        t += dur
    return {"total": round(t, 3), "fps": 30, "scenes": scenes, "captions": []}


def sample_spec(pid, PR, ST3):
    if pid in ("duo", "inkstory"):
        spec = PR.director_sample(pid)
    else:
        sc, _, _ = ST3.stage(json.loads(json.dumps(SAMPLE_SCRIPT)), PR.get_lowpoly(pid), ST3.Vocab(), None, 1.05, log=lambda *a: None)
        for i, s in enumerate(sc):
            s["id"] = f"s{i + 1}"
        spec = {"title": "t", "format": "vertical", "theme": "poster", "transition": "cut", "scenes": sc}
    spec.update({"_w": 540, "_h": 960, "_fps": 30, "progress": False})
    return spec, synth_tl(spec)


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
        # 7. world kits (S-SETS): every kind builds cleanly with named places and a drawn frame 0; ambient motion with a still
        # camera and no people; ambient 0 is still; a kit loop is seamless; unknown kinds fall back to town with a warning
        kits = pg.evaluate("window.__s3sets ? window.__s3sets.kinds() : []")
        # world state after running only the world's ambient animations at time t (camera and people excluded)
        wstate = lambda t: pg.evaluate(f"""(()=>{{const W=window.__s3.chains[0].W; W.anims.forEach(f=>f({t})); const ppl=new Set(); W.chars.forEach(c=>c.rig.root.traverse(o=>ppl.add(o)));
          let h=0, i=0; W.scene.traverse(o=>{{ if(ppl.has(o)) return; i++; const e=o.position, r=o.rotation, k=o.scale; h+=(e.x*1.3+e.y*1.7+e.z*1.9+r.x*2.3+r.y*2.9+r.z*3.1+k.x+k.y*1.1+k.z*1.2+(o.visible?.5:0))*((i%97)+1);
            if(o.isInstancedMesh) {{ const a=o.instanceMatrix.array; for(let j=12;j<a.length;j+=16*7) h+=a[j]*(j%13+1); }}
            if(o.material&&o.material.map) h+=o.material.map.offset.x*7+o.material.map.offset.y*11; }}); return Math.round(h*1e4)/1e4;}})()""")
        check(len(kits) >= 25, f"world kits missing: {kits}")
        luma = "(()=>{const c=document.querySelector('.s3-cv'); const g=c.getContext('2d').getImageData(0,0,c.width,c.height).data; let s=0,s2=0,n=0; for(let i=0;i<g.length;i+=4*97){const l=(g[i]+g[i+1]+g[i+2])/3; s+=l; s2+=l*l; n++;} return Math.sqrt(s2/n-(s/n)**2);})()"
        for kind in kits:
            for amb in (None, 0):
                st = {"kind": kind, "time": "day"}
                if amb is not None: st["ambient"] = amb
                spec, tl = spec_of({"type": "scene3d", "set": st, "shots": [{"shot": "wide", "camera": "static", "subject": "everyone"}]}, dur=4)
                pg.goto(page(pd, spec, tl)); pg.wait_for_function("window.__ready===true", timeout=60000)
                if amb is None:
                    places = pg.evaluate("window.__s3.chains[0].W.placeList.map(p=>p.name)")
                    check(len(places) >= 3, f"{kind}: too few places {places}")
                    pg.evaluate("async()=>{await window.seek(0)}"); check(pg.evaluate(luma) > 8, f"{kind}: frame 0 looks blank")
                    check(not pg.evaluate("window.__errors"), f"{kind}: runtime errors {pg.evaluate('window.__errors')}")
                    check(wstate(1.0) != wstate(1.5), f"{kind}: no ambient motion")
                elif kind in ("office", "downtown", "gym"):
                    check(wstate(1.0) == wstate(1.5), f"{kind}: ambient 0 still moves")
        spec, tl = spec_of({"type": "scene3d", "loop": True, "set": {"kind": "downtown", "time": "day"}, "shots": [{"shot": "wide", "camera": "static", "subject": "street"}]}, dur=6, loop=True)
        pg.goto(page(pd, spec, tl)); pg.wait_for_function("window.__ready===true", timeout=60000)
        check(wstate(0) == wstate(6 - 1 / 30) and wstate(2) != wstate(0), "kit loop: ambient state at the end differs from frame 0 (or nothing moves)")
        spec, tl = spec_of({"type": "scene3d", "set": {"kind": "volcano lair"}}, dur=2)
        pg.goto(page(pd, spec, tl)); pg.wait_for_function("window.__ready===true", timeout=60000)
        check(any("unknown set kind" in e for e in pg.evaluate("window.__errors")) and pg.evaluate("!!window.__s3.chains[0].W.places.bakery"), "unknown kind did not fall back to town with a warning")
        # vehicles: a parked supercar drives along a path; its seat follows; a pile grows
        spec, tl = spec_of({"type": "scene3d", "set": {"kind": "garage", "turntable": False}, "props": [{"kind": "pile", "text": "cash", "at": "garage"}]}, dur=4)
        pg.goto(page(pd, spec, tl)); pg.wait_for_function("window.__ready===true", timeout=60000)
        mv = pg.evaluate("""(()=>{const W=window.__s3.chains[0].W, S=window.__s3sets, v=S.find(W,'supercar'); const p0=v.poseAt(0); S.drive(W,v,[[p0.x,p0.z+6]],{t0:1,dur:2}); const p1=v.poseAt(3.5), s=S.seat(v,0,3.5);
          const pl=W.piles[0]; S.pileGrow(W,pl,0,2,1,0); W.anims.forEach(f=>f(0)); const k0=pl.k; W.anims.forEach(f=>f(3)); return [p0.z, p1.z, Math.hypot(s.x-p1.x,s.z-p1.z), k0, pl.k];})()""")
        check(abs(mv[1] - mv[0] - 6) < .05 and mv[2] < 1.5 and mv[3] < .01 and mv[4] > .99, f"vehicle drive / seat / pile grow wrong: {mv}")
        # looks (46e): every preset renders (at this 540-wide test size ps2-cutscene's internal size equals the output), is deterministic, and retro looks really render at a low internal size
        lum = "(()=>{const c=document.querySelector('.s3-cv'); const g=c.getContext('2d').getImageData(0,0,c.width,c.height).data; let s=0,s2=0,n=0; for(let i=0;i<g.length;i+=4*97){const l=(g[i]+g[i+1]+g[i+2])/3; s+=l; s2+=l*l; n++;} return Math.sqrt(s2/n-(s/n)**2);})()"
        for look, small in (("ps2", True), ("ps1", True), ("ps2-cutscene", False), ("toy", False), ({"base": "ps2", "pixel": 99, "levels": -5, "grade": "warm", "scanlines": True}, True)):
            spec, tl = spec_of({**TOWN, "look": look}, dur=6)
            pg.goto(page(pd, spec, tl)); pg.wait_for_function("window.__ready===true", timeout=60000)
            pg.evaluate("async()=>{await window.seek(1.2)}")
            check(pg.evaluate(lum) > 8, f"look {look}: frame looks blank")
            check(not pg.evaluate("window.__errors"), f"look {look}: runtime errors {pg.evaluate('window.__errors')}")
            a1 = shot(3.3); shot(0.7); check(a1 == shot(3.3), f"look {look}: seek is not deterministic")
            last = pg.evaluate("window.__s3.renderer.last")
            check((last["w"] < 540) == small and last["w"] >= 16, f"look {look}: internal size {last['w']}x{last['h']}")
        # HUD: elements appear on cue with the spec's text (textContent only); a 4:3 frame draws no bars in vertical
        bad = "<img src=x onerror=window.__pwned=1>"
        hud = [{"kind": "mission", "title": bad, "sub": "Day 1", "at": 0.2}, {"kind": "money", "from": 0, "to": 1e30, "at": 0.2, "count": 0.2},
               {"kind": "dialogue", "who": "Milo", "text": "hello there", "at": 0.2}, {"kind": "minimap"}, {"kind": "objective", "text": "Find it", "done": 1},
               {"kind": "bar", "label": "Hype", "from": 0, "to": 100}, {"kind": "location", "text": "Harbour St", "at": 0.1}, {"kind": "nonsense"}]
        spec, tl = spec_of({**TOWN, "look": "ps2", "frame": "4:3", "hud": hud}, dur=6)
        pg.goto(page(pd, spec, tl)); pg.wait_for_function("window.__ready===true", timeout=60000)
        pg.evaluate("async()=>{await window.seek(1.5)}")
        st = pg.evaluate("""(()=>{const q=s=>document.querySelector(s); const op=s=>q(s)?+getComputedStyle(q(s)).opacity:-1;
          const c=q('.s3-cv').getContext('2d').getImageData(270,5,1,1).data;
          return {mt:q('.s3h-mt').textContent, img:!!q('.s3h img'), money:q('.s3h-money').textContent, dlg:q('.s3h-dt').textContent, map:op('.s3h-map'), mis:op('.s3h-mission'),
                  done:q('.s3h-obj').classList.contains('done'), segs:document.querySelectorAll('.s3h-bt i.on').length, bar:[c[0],c[1],c[2]], kinds:q('.s3h').children.length}})()""")
        check(st["mt"] == bad and not st["img"] and pg.evaluate("window.__pwned") == 0, f"hud text not inert: {st}")
        check(st["money"] == "$1,000,000,000,000" and st["dlg"] == "hello there" and st["map"] > .9 and st["mis"] > .9 and st["done"], f"hud state wrong: {st}")
        # vertical output never letterboxes: a 4:3 "frame" is ignored in 9:16 (the picture runs to the top edge)
        check(st["bar"] != [0, 0, 0] and st["kinds"] == 8, f"vertical 4:3 frame drew a bar / hud kinds wrong: {st}")
        check(not pg.evaluate("window.__s3FrameReport().letterbox"), "frame report: letterbox in vertical")
        check(not pg.evaluate("window.__errors"), f"hud runtime errors {pg.evaluate('window.__errors')}")
        ev = pg.evaluate("window.__sfxEvents()")
        check(any(e.get("kind") == "hud" and e["name"] == "mission_card" for e in ev), "hud sfx events missing")
        # 8. cast (S-CAST): presets/styles/creatures build; a standing-still cast is alive (hands and heads move, not in unison);
        # new expressions show their face extras; unknown preset/outfit/accessory warn and fall back
        presets = ["hustler", "ceo", "intern", "gymbro", "podcaster", "investor", "barista", "landlord", "mom", "grandpa", "cop", "mayor", "influencer",
                   "courier", "professor", "trader", "analyst", "dean", "student", "recruiter", "banker", "commuter"]
        cast = [{"name": f"P{i}", "preset": p, "at": [(i % 8 - 3.5) * .95, (i // 8) * 1.4], "facing": 0, **({"style": "ps2"} if i % 3 == 1 else {"style": "blocky"} if i % 3 == 2 else {})} for i, p in enumerate(presets)]
        cast += [{"name": "Rex", "kind": "rat", "at": [-3, 4]}, {"name": "Gus", "kind": "goat", "at": [3, 4]}, {"name": "Pidge", "kind": "pigeon", "at": [0, 4]},
                 {"name": "Mad", "expression": "rage", "at": [-1, 5]}, {"name": "Sob", "expression": "crying", "at": [1, 5]},
                 {"name": "Odd", "preset": "wizardking", "outfit": "spacesuit", "accessory": ["jetpack"], "at": [2, 5]}]
        spec, tl = spec_of({"type": "scene3d", "set": {"kind": "room", "room": "living"}, "cast": cast, "shots": [{"shot": "wide", "subject": "everyone"}],
                            "actions": [{"who": "Rex", "do": "walk", "to": [-1, 6], "at": 1}]}, dur=12)
        pg.goto(page(pd, spec, tl)); pg.wait_for_function("window.__ready===true", timeout=60000)
        mo = pg.evaluate("""async()=>{const W=window.__s3.chains[0].W, T=window.THREE, v=new T.Vector3(), o={}; let rl=0;
          for(let t=1;t<11;t+=0.25){ await window.seek(t); W.scene.updateMatrixWorld(true);
            W.chars.forEach(c=>{ const R=c.rig; if(R.kind!=='person') return; const a=o[c.name]||(o[c.name]=[]); R.hand[0].getWorldPosition(v); const h=[v.x,v.y,v.z]; R.head.getWorldPosition(v); a.push(h.concat([v.x,v.y,v.z])); });
            const rx=W.chars.find(c=>c.name==='Rex'); rl=Math.max(rl, Math.abs(rx.rig.legs[0].rotation.x)); }
          await window.seek(3); const f=n=>W.chars.find(c=>c.name===n).rig.face;
          const rng=(a,k)=>{let m=0; for(const x of a) for(const y of a) m=Math.max(m,Math.hypot(x[k]-y[k],x[k+1]-y[k+1],x[k+2]-y[k+2])); return m};
          const names=Object.keys(o); const hand=names.map(n=>rng(o[n],0)), head=names.map(n=>rng(o[n],3));
          const ps2=W.chars.find(c=>c.name==='P1').rig, ch=W.chars.find(c=>c.name==='P0').rig;
          return {hand, head, kinds:W.chars.map(c=>c.rig.kind), rl, vein:f('Mad').vein.visible, tears:f('Sob').tears[0].visible,
                  heads:[ps2.height/(ps2.B.head[1]*ps2.sc), ch.height/(ch.B.head[1]*ch.sc)], errs:window.__errors}}""")
        check(min(mo["hand"]) > .02 and sorted(mo["hand"])[len(mo["hand"]) // 2] > .08, f"cast not alive: hand travel {mo['hand']}")
        check(min(mo["head"]) > .015 and len({round(h, 3) for h in mo["head"]}) > len(mo["head"]) // 2, f"cast heads still or in unison: {mo['head']}")
        check("rat" in mo["kinds"] and "goat" in mo["kinds"] and mo["rl"] > .2, f"rat/goat missing or not walking: {mo['kinds']} legs {mo['rl']}")
        check(mo["vein"] and mo["tears"], "rage vein / crying tears not shown")
        check(6 < mo["heads"][0] < 8.5 and mo["heads"][1] < 4.5, f"ps2 should be ~7 heads tall, chunky big-headed: {mo['heads']}")
        errs = mo["errs"]
        check(all(any(w in e for e in errs) for w in ("unknown cast preset", "unknown outfit", "unknown accessory")), f"unknown cast values not warned: {errs}")
        check(not any("live layer" in e or "build failed" in e for e in errs), f"cast errors: {errs}")
        a1 = shot(4.4); shot(1.1); check(a1 == shot(4.4), "cast live layer is not deterministic")
        # 9. direction (S-DIRECT): no static shot unless asked, pace splits long shots, new verbs/shots run clean and deterministic
        spec, tl = spec_of({**TOWN, "pace": "frantic", "shots": [{"shot": "medium", "subject": "Milo"}]}, dur=8)
        pg.goto(page(pd, spec, tl)); pg.wait_for_function("window.__ready===true", timeout=60000)
        mr = pg.evaluate("window.__s3MotionReport()")
        check(mr["staticShots"] == 0 and len(mr["shots"]) >= 4 and mr["deadSeconds"] < 1, f"motion: static/dead shots or no pace cuts: {mr}")
        spec, tl = spec_of({**TOWN, "shots": [{"shot": "medium", "subject": "Milo", "camera": "static"}]}, dur=4)
        pg.goto(page(pd, spec, tl)); pg.wait_for_function("window.__ready===true", timeout=60000)
        check(pg.evaluate("window.__s3MotionReport()")["shots"][0]["move"] == "static", "an authored static shot was not kept")
        verbs = ["flex", "handshake", "high_five", "throw_money", "selfie", "slam", "sprint", "trip", "point_at_camera", "walk_and_talk", "freeze_frame", "zorblax"]
        acts = [{"who": "Milo", "do": vb, "to": "Nana" if vb in ("handshake", "high_five") else None, "at": .3 + i * .6} for i, vb in enumerate(verbs)]
        spec, tl = spec_of({**TOWN, "frame": "4:3", "pace": "lively", "actions": [{k: x for k, x in a.items() if x is not None} for a in acts] +
                           [{"who": "Nana", "do": "spray", "to": "Milo", "what": "foam", "dur": 1.5, "at": 2, "name": "the mess"},
                            {"who": "everyone", "do": "group_photo", "at": 6, "dur": 2, "banner": "<b>TEAM</b>"}],
                           "shots": [{"shot": "address", "subject": "Milo"}, {"shot": "aftermath", "subject": "Milo", "at": 4}, {"shot": "full", "subject": "everyone", "at": 6}]}, dur=9)
        pg.goto(page(pd, spec, tl)); pg.wait_for_function("window.__ready===true", timeout=60000)
        for t in (0.5, 2.5, 4.5, 7.5): pg.evaluate(f"async()=>{{await window.seek({t})}}")
        errs = pg.evaluate("window.__errors")
        check(not any("failed" in e or "update" in e for e in errs) and any("zorblax" in e for e in errs), f"new verbs: errors or unknown verb not warned: {errs}")
        check(pg.evaluate("window.__pwned") == 0 and not pg.evaluate("!!document.querySelector('.s3-cv ~ * b, .s3 b')"), "banner text not inert")
        check(pg.evaluate("(window.__s3.chains[0].W.piles||[]).some(p=>p.place&&p.place.name==='the mess')"), "spray did not leave a named pile")
        a1 = shot(7.6); shot(2.2); check(a1 == shot(7.6), "direction: seek is not deterministic")
        # 10. duo (S-DUO): faceted host + sidekick bot over one-line scenes; new expressions, inert stickers, one continuous
        # world across line-scenes, never-static camera, deterministic seek; framing guard fields; empty wides capped at 1.5 s
        bad = "<img src=x onerror=window.__pwned=1>"
        L = [{"who": "Maya", "say": "Is it true that a cent per view is normal?", "emote": "skeptical", "gesture": "palms"},
             {"who": "Bolt", "say": "Myth. Most pay is far less than that.", "emote": "smug", "sticker": {"text": bad, "tone": "no", "cue": "Myth"}},
             {"who": "Maya", "say": "Hold on, let me count the reasons.", "emote": "thinking", "gesture": "count", "sticker": "YES"}]
        v0 = {"type": "scene3d", "set": {"kind": "studio_night", "time": "night"}, "castStyle": "faceted", "style": "flat", "outline": False,
              "cast": [{"name": "Maya", "style": "faceted", "at": "host chair"}, {"name": "Bolt", "kind": "sidekick", "at": "bot spot"}],
              "actions": [{"who": "Maya", "do": "sit", "at": 0}]}
        spec, tl = spec_of(v0, dur=9)
        spec["scenes"] = [{"id": f"s{i + 1}", "say": ln["say"], "lines": [ln], "visual": v0 if i == 0 else {"type": "scene3d"}} for i, ln in enumerate(L)]
        tl["scenes"] = [{"id": f"s{i + 1}", "start": i * 3, "dur": 3, "phrases": [], "cues": {}} for i in range(3)]
        pg.goto(page(pd, spec, tl)); pg.wait_for_function("window.__ready===true", timeout=60000)
        for t in (0.5, 2.9, 3.1, 4.5, 7.5): pg.evaluate(f"async()=>{{await window.seek({t})}}")
        errs = pg.evaluate("window.__errors")
        check(not any("failed" in e or "skeptical" in e or "thinking" in e for e in errs), f"duo: runtime errors or unknown expressions: {errs}")
        check(pg.evaluate("window.__s3.chains.length") == 1, "duo: line-scenes did not share one world")
        check(pg.evaluate("(()=>{const W=window.__s3.chains[0].W; return W.chars.some(c=>c.kind==='sidekick') && W.chars.some(c=>c.rig&&c.rig.fac);})()"),
              "duo: faceted host or sidekick bot missing")
        jump = pg.evaluate("(()=>{const W=window.__s3.chains[0].W; return Math.max(...W.chars.map(c=>{const a=window.__s3d.posAt(c,2.98), b=window.__s3d.posAt(c,3.02); return Math.hypot(a.x-b.x,a.y-b.y,a.z-b.z);}));})()")
        check(jump < .05, f"duo: cast jumps across the line-scene cut ({jump})")
        check(pg.evaluate("window.__pwned") == 0 and not pg.evaluate("!!document.querySelector('#stage img')"), "duo: sticker markup executed")
        check(pg.evaluate(f"[...document.querySelectorAll('#stage *')].some(e=>e.children.length===0&&e.textContent.includes({json.dumps(bad[:8])}))"),
              "duo: sticker text not shown as plain text")
        mr = pg.evaluate("window.__s3MotionReport()")
        check(mr["staticShots"] == 0 and len(mr["shots"]) >= 3, f"duo: static camera or no cuts: {mr}")
        check(all(all(k in s for k in ("subjectVisible", "faceAngle", "occluded")) for s in mr["shots"]), "guard: report lacks subjectVisible/faceAngle/occluded")
        a1 = shot(4.4); shot(8.2); check(a1 == shot(4.4), "duo: seek is not deterministic")
        spec, tl = spec_of({**TOWN, "shots": [{"shot": "wide", "subject": "bakery"}]}, dur=6)
        pg.goto(page(pd, spec, tl)); pg.wait_for_function("window.__ready===true", timeout=60000)
        sh0 = pg.evaluate("window.__s3MotionReport()")["shots"]
        check(sh0[0]["len"] <= 1.55 and len(sh0) >= 2, f"guard: empty wide not capped at 1.5 s: {sh0[:2]}")
        # 11. framing guard on a real generated short (fixtures/frame_leaf.json: a crowded 4:3 office mockumentary that used to
        # show a blank wall at ~35% and ~55% of the runtime and a tiny back-turned figure at ~85%): rays against set geometry,
        # a wall on the lens, head size/centre in the visible (inset) picture, sampled at start/middle/end of every shot
        fx = json.loads((Path(__file__).parent / "fixtures" / "frame_leaf.json").read_text())
        spec, tl = fx["spec"], fx["timeline"]; spec.update({"_w": 540, "_h": 960, "_fps": 30})
        pg.goto(page(pd, spec, tl)); pg.wait_for_function("window.__ready===true", timeout=60000)
        tot = tl["total"]
        for i in range(int(tot / .5)): pg.evaluate(f"async()=>{{await window.seek({i * .5})}}")
        mr = pg.evaluate("window.__s3MotionReport()")["shots"]
        ppl = [x for x in mr if x.get("subjectVisible") is not None and x["type"] not in ("iso", "top_down", "insert")]
        check(len(ppl) >= 8 and all("headFrac" in x for x in ppl), f"leaf: guard fields missing: {mr[:2]}")
        check(not any(x.get("wallOnLens") for x in ppl), f"leaf: a wall covers the lens: {[x for x in ppl if x.get('wallOnLens')]}")
        check(not any(x.get("occluded") for x in ppl), f"leaf: subject blocked: {[(x['scene'], x['shot'], x['type']) for x in ppl if x.get('occluded')]}")
        # (vertical output shows the whole 9:16 picture, not a 4:3 inset: wides hold a slightly smaller head)
        check(all((x.get("headFrac") or 0) >= (.04 if x["type"] in ("wide", "full", "aftermath") else .045) for x in ppl), f"leaf: a subject's head is tiny: {[(x['scene'], x['shot'], x['type'], x.get('headFrac')) for x in ppl]}")
        check(max(x["dead"] for x in mr) < 1, f"leaf: a dead stretch of 1 s or more: {[(x['scene'], x['shot'], x['dead']) for x in mr if x['dead'] >= 1]}")
        # the reported problem frames: a blank wall is a flat picture; demand detail in the 4:3 picture at those moments
        pstd = "(()=>{const c=document.querySelector('.s3-cv'); const g=c.getContext('2d').getImageData(0,c.height*.2|0,c.width,c.height*.55|0).data; let s=0,s2=0,n=0; for(let i=0;i<g.length;i+=4*53){const l=(g[i]+g[i+1]+g[i+2])/3; s+=l; s2+=l*l; n++;} return Math.sqrt(s2/n-(s/n)**2);})()"
        flat = []
        for f in (.33, .35, .37, .53, .55, .57, .82, .85, .88):
            pg.evaluate(f"async()=>{{await window.seek({tot * f})}}"); sd = pg.evaluate(pstd)
            if sd < 22: flat.append((f, round(sd, 1)))
        check(not flat, f"leaf: flat (blank-wall) pictures at {flat}")
        # 12. B-BAG: house_party set + dj booth, bag item, powder noses, sniff/sneeze/give/still/open_bag/dj verbs. Hostile
        # sign/banner/booth text stays inert (canvas text only); the bag rule gives extras bags + powder, the exception stays clean;
        # pixels are the same at a time whatever order the seeks came in (random seek order, beat-synced lights included)
        bad = "<img src=x onerror=window.__pwned=1>"
        party = {"type": "scene3d", "set": {"kind": "frat house", "time": "night", "sign": bad, "banner": bad + "<script>window.__pwned=2</script>"},
                 "look": {"base": "toy", "outline": True},
                 "cast": [{"name": "Darsh", "preset": "investor", "outfit": "finance", "powder": True, "fidget": ["sniff", "check_watch", "sip"], "every": 2.4,
                           "sniff_bag": True, "at": "booth", "facing": 0},
                          {"name": "Sai", "role": "hero", "at": [5.3, 2.3], "facing": [0, -3.4]}],
                 "crowd": {"count": 14, "rule": "everyone carries a bag", "except": ["Sai", "Darsh"]},
                 "shots": [{"shot": "wide", "subject": "dance floor"}, {"shot": "medium", "subject": "Darsh", "at": 2},
                           {"shot": "medium", "subject": ["Darsh", "Sai"], "at": 4}, {"shot": "close", "subject": "Sai", "at": 6}],
                 "actions": [{"who": "Darsh", "do": "dj", "at": 0, "dur": 3.5}, {"who": "crowd", "do": "sniff", "at": 1.5, "big": True},
                             {"who": "Darsh", "do": "give", "item": "bag", "to": "Sai", "at": 3.6}, {"who": "Sai", "do": "open_bag", "at": 6.0},
                             {"who": "Sai", "do": "sniff", "at": 6.4}, {"who": "Sai", "do": "sneeze", "at": 6.9},
                             {"who": "crowd", "do": "still", "at": 7.2, "dur": 1.2}],
                 "stickers": [{"text": bad, "at": 1, "style": "sticker", "tone": "money"}]}
        spec, tl = spec_of(party, dur=9)
        pg.goto(page(pd, spec, tl)); pg.wait_for_function("window.__ready===true", timeout=60000)
        for t in (0.5, 2.5, 4.5, 6.6, 7.4, 8.5): pg.evaluate(f"async()=>{{await window.seek({t})}}")
        errs = pg.evaluate("window.__errors")
        check(not any("failed" in e or "unknown" in e for e in errs), f"bag: runtime errors / unknown verbs or set: {errs}")
        check(pg.evaluate("window.__s3.chains[0].W.set.kind") == "house_party" or pg.evaluate("!!window.__s3.chains[0].W.places.booth"), "bag: 'frat house' did not build house_party")
        check(pg.evaluate("window.__pwned") == 0 and not pg.evaluate("!!document.querySelector('#stage img, #stage script')"), "bag: sign/banner/sticker markup executed")
        st = pg.evaluate("""async()=>{const W=window.__s3.chains[0].W; await window.seek(5.2);
          const ex=W.chars.filter(c=>c.extra&&c.kind==='person'), by=n=>W.chars.find(c=>c.name===n);
          return {bags: ex.filter(c=>c.props.some(p=>p.item==='bag')).length, n: ex.length, pex: ex.filter(c=>c.rig.face&&c.rig.face.powder&&c.rig.face.powder.visible).length,
                  darsh: !!(by('Darsh').rig.face.powder&&by('Darsh').rig.face.powder.visible), sai: !!(by('Sai').rig.face.powder&&by('Sai').rig.face.powder.visible),
                  saiBag: by('Sai').props.some(p=>p.item==='bag'&&p.t>3.5), booth: !!W.places.booth, floor: !!(W.places['dance floor']||W.places.dancefloor)}}""")
        check(st["n"] >= 10 and st["bags"] == st["n"], f"bag: crowd rule did not give every extra a bag: {st}")
        check(st["darsh"] and not st["sai"] and st["pex"] >= st["n"] // 2, f"bag: powder noses wrong (cast powder on, exception clean, extras powdered): {st}")
        check(st["saiBag"] and st["booth"] and st["floor"], f"bag: give / house_party places wrong: {st}")
        # world state (every visible object's world matrix and opacity, summed order-free since props are built lazily: bags, puffs, beams, powder, held props) after a seek,
        # compared across random seek orders. Pixels are not compared here: 46g's painted faces ease brows between frames
        # (a pre-existing, face-module behaviour also present before B-BAG), which is outside this module.
        import random
        wst = lambda t: pg.evaluate("""async(t)=>{await window.seek(t); const W=window.__s3.chains[0].W; W.scene.updateMatrixWorld(true); let h=0;
          W.scene.traverseVisible(o=>{ const e=o.matrixWorld.elements; let s=0; for(let k=0;k<16;k++) s+=Math.sin(e[k]*(k+1.3)+k); h+=s*s+(o.material&&o.material.opacity!=null?Math.sqrt(o.material.opacity+1):0); });
          return Math.round(h*1e3)/1e3;}""", t)
        rnd = random.Random(7); ts = [1.7, 2.7, 4.2, 6.95, 7.6]
        ref = {t: wst(t) for t in ts}
        for _ in range(3):
            order = ts + [round(rnd.uniform(0, 9), 2) for _ in range(5)]; rnd.shuffle(order)
            got = {}
            for t in order:
                h = wst(t)
                if t in ref: got[t] = h
            check(all(got[t] == ref[t] for t in ts), f"bag: random seek order changed the world at {[t for t in ts if got[t] != ref[t]]} (order {order})")
        a1 = shot(2.7); shot(7.6); shot(0.3); check(a1 == shot(2.7), "bag: seek is not deterministic (pixels, party wide/medium)")
        # 13. frame report (window.__s3FrameReport) on every non-retired short preset's sample spec (the low-poly presets staged
        # from one clean script by the director's stage3d, duo and inkstory from their own director samples), vertical 540x960:
        # no letterbox; speakers face the lens (no back of a speaking head); the subjects' heads are never cut by the picture edge
        # (the near shoulder of an over-the-shoulder is meant to be); at most 2 shots per preset flagged for anything else
        sys.path.insert(0, str(R.parent))
        from director import presets as PR, stage3d as ST3
        pd = d / "p13"
        ids = [i for i in PR.lowpoly_ids() if PR.get_lowpoly(i).get("id") == i] + ["duo", "inkstory"]
        check(len(ids) >= 12, f"frame report: too few presets {ids}")
        for pid in ids:
            fspec, ftl = sample_spec(pid, PR, ST3)
            (pd / "render").mkdir(parents=True, exist_ok=True); (pd / "timeline.json").write_text(json.dumps(ftl))
            prebuild.prebuild(fspec, pd, pd / "render")
            pg.goto(page(pd, fspec, ftl)); pg.wait_for_function("window.__ready===true", timeout=90000)
            rep = pg.evaluate("window.__s3FrameReport()")
            sh = rep.get("shots") or []
            check(rep.get("vertical") is True and rep.get("letterbox") is False and rep.get("ref") == {"w": 1080, "h": 1920}, f"{pid}: report header {dict((k, rep.get(k)) for k in ('vertical', 'letterbox', 'ref', 'note'))}")
            check(len(sh) >= 3 and all(all(k in x for k in ("scene", "shot", "type", "subjects", "chars", "ok", "problems", "solve")) for x in sh), f"{pid}: report shots malformed ({len(sh)})")
            face = [(x["scene"], x["shot"], p) for x in sh for p in x["problems"] if " speaks " in p or "the back of" in p]
            check(not face, f"{pid}: a speaker turned from the lens: {face}")
            cut = [(x["scene"], x["shot"], c["name"]) for x in sh if x["type"] != "over_shoulder" for c in x["chars"] if c["subject"] and c["clipped"]]
            check(not cut, f"{pid}: a subject's head cut by the frame edge: {cut}")
            check(rep["bad"] <= 2, f"{pid}: {rep['bad']} of {len(sh)} shots flagged: {[(x['scene'], x['shot'], x['type'], x['problems']) for x in sh if not x['ok']]}")
            check(not pg.evaluate("window.__errors"), f"{pid}: runtime errors {pg.evaluate('window.__errors')[:3]}")
        # 14. story-compile fixes (scripted shot scripts staged exactly)
        pd = d / "p14"

        def load(spec, tl=None):
            tl = tl or synth_tl(spec)
            (pd / "render").mkdir(parents=True, exist_ok=True); (pd / "timeline.json").write_text(json.dumps(tl))
            prebuild.prebuild(spec, pd, pd / "render")
            pg.goto(page(pd, spec, tl)); pg.wait_for_function("window.__ready===true", timeout=90000)

        def multi(visuals, lines=None):
            sc = [{"id": f"s{i + 1}", "lines": (lines or [[{"who": "Ana", "say": "One two three four five six seven eight nine ten."}]] * len(visuals))[i], "visual": v}
                  for i, v in enumerate(visuals)]
            return {"title": "t", "format": "vertical", "theme": "poster", "_w": 540, "_h": 960, "_fps": 30, "progress": False, "transition": "cut", "scenes": sc}
        # a prop at a character, talk distance + facing, a walk that arrives (cut on action), party hats (crowd rule and wear),
        # a tall neat stack with a count, a still shot, frame-report fields
        v = {"type": "scene3d", "set": {"kind": "town"}, "cast": [{"name": "Ana", "at": "plaza", "role": "hero"}, {"name": "Ben", "at": "Ana"}, {"name": "Cy", "at": "bus stop"}],
             "crowd": {"count": 8, "rule": "wears a party hat", "except": "Cy"}, "props": [{"kind": "banner", "at": "Ben", "text": "HI"}],
             "shots": [{"shot": "medium", "subject": "Ana", "camera": "static", "still": True, "exact": True}],
             "actions": [{"who": "Cy", "do": "walk", "to": "Ana", "arrive": 2}, {"who": "Cy", "do": "wear", "item": "party hat"},
                         {"who": "Ana", "do": "pile", "what": "paper", "stack": True, "count": 80, "name": "notes"}]}
        load(multi([v]))
        errs = pg.evaluate("window.__errors")
        check(not any("unknown target" in e for e in errs), f"story: a prop at a character is an unknown target: {errs}")
        st = pg.evaluate("""async()=>{await window.seek(3.2); const W=window.__s3.chains[0].W, by=n=>W.chars.find(c=>c.name===n), q=(c,t)=>({x:c.x0,z:c.z0});
          const A=by('Ana'), B=by('Ben'), C=by('Cy'); const d=(a,b)=>Math.hypot(a.x0-b.x0,a.z0-b.z0);
          const face=(c,o)=>{const y=Math.atan2(o.x0-c.x0,o.z0-c.z0); return Math.abs(Math.atan2(Math.sin(y-c.yaw0),Math.cos(y-c.yaw0)))*180/Math.PI;};
          const mv=C.moves[C.moves.length-1], end=mv&&mv.cv&&mv.cv.pts?mv.cv.pts[mv.cv.pts.length-1]:null;
          const hat=c=>Object.values(c.rig.propG||{}).some(x=>x&&x.g&&x.g.userData&&x.g.userData.hat==='party'&&x.g.visible);
          const ex=W.chars.filter(c=>c.extra&&c.kind==='person');
          const ban=(W.scene.children||[]).length;
          return {ab:d(A,B), bFace:face(B,A), tp:C.moves.some(m=>m.tp), nMoves:C.moves.length, exHats:ex.filter(hat).length, nEx:ex.length, cyHat:hat(C), anaHat:hat(A),
                  stack:!!W.places.notes, stackH:(W.piles||[]).filter(p=>p.stack).map(p=>p.h||p.height||0)}}""")
        check(.8 < st["ab"] < 1.35 and st["bFace"] < 30, f"story: 'at' a person is not a conversation (distance {st['ab']:.2f}, facing off by {st['bFace']:.0f}°)")
        check(st["tp"], f"story: a far walk with 'arrive' was not cut on action: {st}")
        check(st["nEx"] >= 6 and st["exHats"] == st["nEx"] and st["cyHat"] and st["anaHat"], f"story: party hat meshes missing (crowd rule / wear): {st}")
        check(st["stack"], f"story: the stack pile did not register its place: {st}")
        cpos = pg.evaluate("""async()=>{await window.seek(3.4); const W=window.__s3.chains[0].W, C=W.chars.find(c=>c.name==='Cy'), A=W.chars.find(c=>c.name==='Ana');
          W.scene.updateMatrixWorld(true); const a=C.rig.root.position, b=A.rig.root.position; return Math.hypot(a.x-b.x,a.z-b.z)}""")
        check(.8 < cpos < 1.4, f"story: a walk 'to' a person does not stop at talking distance ({cpos:.2f} m)")
        mr = pg.evaluate("window.__s3MotionReport()")
        check(mr["shots"][0].get("still") is True and not mr["shots"][0]["static"], f"story: a still shot is reported as frozen: {mr['shots'][0]}")
        fr = pg.evaluate("window.__s3FrameReport()")
        check(all("cameraInside" in x and "noSubject" in x for x in fr["shots"]) and not any(x["cameraInside"] or x["noSubject"] for x in fr["shots"]),
              f"story: frame report camera/subject flags missing or set: {[(x.get('cameraInside'), x.get('noSubject'), x['problems']) for x in fr['shots']]}")
        # money HUD: cents and a long prefix (12 characters at most)
        v = {"type": "scene3d", "set": {"kind": "town"}, "cast": [{"name": "Ana"}], "shots": [{"shot": "medium", "subject": "Ana"}],
             "hud": [{"kind": "money", "from": 0, "to": 0.25, "prefix": "NET WORTH: $", "at": 0.1, "count": 0.3}]}
        load(multi([v]))
        pg.evaluate("async()=>{await window.seek(2.5)}")
        money = pg.evaluate("document.querySelector('.s3h-money').textContent")
        check(money == "NET WORTH: $0.25", f"story: money HUD lost the cents or the prefix: {money!r}")
        v["hud"] = [{"kind": "money", "from": 1.5, "to": 2000000, "prefix": "TOTAL PORTFOLIO VALUE $", "at": 0.1, "count": 0.3}]
        load(multi([v]))
        pg.evaluate("async()=>{await window.seek(2.5)}")
        money = pg.evaluate("document.querySelector('.s3h-money').textContent")
        check(money.endswith("2,000,000.00") and len(money.split("2,000,000")[0]) <= 12, f"story: long money prefix not cut to 12: {money!r}")
        # narrator lines never count as a character speaking (with their back to the lens)
        v = {"type": "scene3d", "set": {"kind": "town"}, "cast": [{"name": "Ana", "at": "plaza"}, {"name": "Ben", "at": "Ana"}],
             "shots": [{"shot": "medium", "subject": "Ana", "angle": "back", "exact": True}]}
        load(multi([v], lines=[[{"say": "One two three four five six seven eight nine ten."}]]))
        fr = pg.evaluate("window.__s3FrameReport()")
        check(not any(" speaks " in p or "the back of" in p for x in fr["shots"] for p in x["problems"]), f"story: a narrator line counted as a speaker: {[x['problems'] for x in fr['shots']]}")
        # cafe coffee chat: the second person sits across; a two-shot and both over-shoulders frame both faces
        cv = [{"type": "scene3d", "set": {"kind": "coffee_chat"}, "cast": [{"name": "Ana", "at": "coffee chat"}, {"name": "Ben", "at": "Ana"}],
               "actions": [{"who": "Ana", "do": "sit", "at": 0}, {"who": "Ben", "do": "sit", "at": 0}],
               "shots": [{"shot": "medium", "subject": ["Ana", "Ben"], "exact": True}]},
              {"type": "scene3d", "shots": [{"shot": "over_shoulder", "subject": ["Ana", "Ben"], "exact": True}]},
              {"type": "scene3d", "shots": [{"shot": "over_shoulder", "subject": ["Ben", "Ana"], "exact": True}]}]
        load(multi(cv, lines=[[{"who": "Ana", "say": "One two three four five six."}], [{"who": "Ben", "say": "One two three four five six."}], [{"who": "Ana", "say": "One two three four five six."}]]))
        pos = pg.evaluate("""(()=>{const W=window.__s3.chains[0].W, seat=n=>{const s=W.chars.find(c=>c.name===n).post.find(p=>p.kind==='sit'); return s&&s.seat&&s.seat.p},
          pl=W.placeList.find(p=>p.name==='coffee chat'); return {ana:seat('Ana'), ben:seat('Ben'), me:pl.p, across:pl.spots.across.p}})()""")
        near = lambda a, b: bool(a) and __import__('math').hypot(a[0] - b[0], a[1] - b[1]) < .6
        check(near(pos["ana"], pos["me"]) and near(pos["ben"], pos["across"]), f"story: the second person at the coffee chat does not sit across the table: {pos}")
        fr = pg.evaluate("window.__s3FrameReport()")
        bad = [(x["scene"], x["type"], x["problems"]) for x in fr["shots"] if any("covered" in p or "camera inside" in p or "no subject" in p or "out of the picture" in p for p in x["problems"])]
        check(len(fr["shots"]) == 3 and not bad, f"story: coffee chat two-shot / over-shoulders blocked: {bad}")
        # an establishing wide of people looks at their faces (the side they face), not their backs
        v = {"type": "scene3d", "set": {"kind": "town"}, "cast": [{"name": "Ana", "at": "plaza", "facing": 90}, {"name": "Ben", "at": "Ana"}],
             "shots": [{"shot": "wide", "subject": ["Ana", "Ben"], "exact": True}]}
        load(multi([v], lines=[[{"say": "One two three four five six seven eight."}]]))
        fr = pg.evaluate("window.__s3FrameReport()")
        fa = [c["facing"] for x in fr["shots"] for c in x["chars"] if c["name"] == "Ana"]
        check(fa and max(fa) < 100, f"story: the establishing wide shows the leads' backs (Ana facing {fa})")
        # pose_row: one row, no flash / freeze; group photo with a banner
        v = {"type": "scene3d", "set": {"kind": "campus"}, "cast": [{"name": "Ana", "at": "quad"}, {"name": "Ben", "at": "Ana"}, {"name": "Cy", "at": "Ana"}],
             "actions": [{"who": ["Ana", "Ben", "Cy"], "do": "pose_row", "at": 0.2}], "shots": [{"shot": "wide", "subject": "Ana", "exact": True}]}
        load(multi([v]))
        pr = pg.evaluate("""async()=>{await window.seek(3); const W=window.__s3.chains[0].W, ph=(W.photos||[])[0]; if(!ph) return null;
          const f=[Math.sin(ph.f),Math.cos(ph.f)], ds=ph.mem.map(c=>{const p=c.rig.root.position; return (p.x-ph.ctr[0])*f[0]+(p.z-ph.ctr[1])*f[1];});
          return {n:ph.mem.length, depth:Math.max(...ds)-Math.min(...ds), flash:(W.vfx||[]).some(x=>x.kind==='flash')}}""")
        check(pr and pr["n"] == 3 and pr["depth"] < .3 and not pr["flash"], f"story: pose_row is not one row without a flash: {pr}")
        # no place or spot of any set stands inside a prop (the boardroom's head of the table is clear of the screen)
        sys.path.insert(0, str(R.parent))
        from director import stage3d as ST3
        kinds = list(ST3._named_set_places()) + ["town"]
        load(multi([{"type": "scene3d", "set": {"kind": k}, "cast": [{"name": "Al"}]} for k in kinds], lines=[[{"say": "Hello there friend."}]] * len(kinds)))
        audit = pg.evaluate("window.__s3PlaceAudit()")
        check(audit == [], f"story: places inside a prop's footprint: {audit[:6]}")
        hd = pg.evaluate("""(()=>{const W=window.__s3.chains.map(c=>c.W).find(w=>w&&w.set&&w.set.kind==='boardroom'); if(!W) return null;
          const h=W.placeList.find(p=>p.name==='head of the table'), s=W.placeList.find(p=>p.name==='screen'); return Math.hypot(h.p[0]-s.p[0],h.p[1]-s.p[1])})()""")
        check(hd is not None and hd > 1.5, f"story: boardroom head of the table overlaps the screen ({hd})")
        b.close()
    print(f"{checks} checks, {fails} failed")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
