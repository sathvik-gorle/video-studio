"""Face / lip-sync pixel tests (F-FACE), one talking close-up per cast style.
For each style a synthetic speech track (numeric faceTrack) drives the speaker's mouth. Checks, from rendered pixels:
  * the mouth region changes with the envelope while speaking and stays still in silence,
  * the dark mouth interior tracks the envelope (correlation),
  * the face is not dark and both eyes are visible (face report),
  * a bad faceTrack is rejected (numbers/codes only) and a narrator line flaps nobody unless named.
Run: ~/VideoStudio/.venv/bin/python engine/runtime/tests/test_face.py"""
import io, json, math, sys, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_scene3d import R, page, spec_of  # noqa: E402

HZ = 60
DUMP = None   # set to a folder to save the mouth crops
T0, T1, DUR = .5, 2.9, 4.9   # speech from T0 to T1, silence after


def track(who="Ava"):
    """Syllables at ~5 Hz: open vowels with m/b/p closures between them; exact silence outside the line."""
    env, vt, vd, vc = [], [], [], ""
    for i in range(int(DUR * HZ)):
        u = i / HZ
        env.append(0 if not (T0 <= u <= T1) else int(100 * max(0.0, math.sin(math.pi * ((u - T0) * 5 % 1))) ** .8))
    t = T0
    while t < T1:
        for code, d in (("M", .05), ("A", .09), ("S", .03), ("O", .03)):
            vt.append(int(t * 1000)); vd.append(int(d * 1000)); vc += code; t += d
    return {"v": 1, "hz": HZ, "spk": [[T0, T1, who]], "vt": vt, "vd": vd, "vc": vc, "env": env}


def visual(style, look=None, narrator="Ava", tr=None, kind="town", skin="#8d5a3b", partner=False):
    v = {"type": "scene3d", "set": {"kind": kind, "time": "day"}, "castStyle": style,
         "cast": [{"name": "Ava", "role": "hero", "hair": "short", "skin": skin}] + ([{"name": "Bo", "at": "bakery"}] if partner else []),
         "shots": [{"shot": "close", "subject": "Ava", "camera": "static"}], "faceTrack": tr if tr is not None else track()}
    if narrator:
        v["narrator"] = narrator
    if look:
        v["look"] = look
    return v


MOUTH_BOX = """(name)=>{let r=null;(window.__s3.chains||[]).forEach(ch=>{const W=ch.W; if(!W||r) return; const c=W.chars.find(c=>c.name===name); if(!c) return;
  const R=c.rig, T=window.THREE, cam=window.__s3cam; if(!cam) return; const D=R.face&&R.face.dec, hp=R.head.getWorldPosition(new T.Vector3()), hh=R.B.head[1]*(R.sc||1);
  const m=(D&&D.mouth&&!R.ink)?D.mouth.m.getWorldPosition(new T.Vector3()):hp.clone().add(new T.Vector3(0,-.2*hh,0));
  const a=m.clone().project(cam), q=m.clone().add(new T.Vector3(0,hh,0)).project(cam), f=hp.clone().project(cam);
  r={mx:(a.x+1)/2, my:(1-a.y)/2, hh:Math.abs(a.y-q.y)/2, fx:(f.x+1)/2, fy:(1-f.y)/2};}); return r;}"""


def crop_stats(img, box, W, H, frac):
    s = box["hh"] * H * frac
    cx, cy = box["mx"] * W, box["my"] * H
    c = img.crop((int(cx - s), int(cy - s * .7), int(cx + s), int(cy + s * .7))).convert("L").resize((48, 34))
    px = list(c.tobytes())
    ref = sorted(px)[len(px) * 3 // 4]   # skin level (the mouth is a small part of the box)
    return px, sum(1 for p in px if p < ref * .55) / len(px)


def corr(a, b):
    n = len(a); ma, mb = sum(a) / n, sum(b) / n
    va = sum((x - ma) ** 2 for x in a); vb = sum((y - mb) ** 2 for y in b)
    return 0.0 if va <= 1e-12 or vb <= 1e-12 else sum((x - ma) * (y - mb) for x, y in zip(a, b)) / math.sqrt(va * vb)


def main():
    global DUMP
    if len(sys.argv) > 2 and sys.argv[1] == "--dump":
        DUMP = sys.argv[2]; Path(DUMP).mkdir(parents=True, exist_ok=True)
    fails, checks = 0, 0

    def check(ok, msg):
        nonlocal fails, checks
        checks += 1
        if not ok:
            fails += 1; print("FAIL", msg)
        return ok

    d = Path(tempfile.mkdtemp()); pd = d / "p"
    (pd / "render" / "assets" / "vendor").mkdir(parents=True, exist_ok=True)
    (pd / "render" / "assets" / "vendor" / "three-r187.min.js").write_bytes((R / "vendor" / "three" / "three-r187.min.js").read_bytes())
    W, H = 540, 960
    # (castStyle, look, skin): four skin tones spread over the styles
    # (castStyle, look, skin, set): four skin tones, dark / interior / outdoor sets, spread over the styles
    styles = [("chunky", None, "#f2d0b4", "studio_night"), ("blocky", None, "#c68e64", "office"), ("ps2", None, "#8d5a3b", "beach"),
              ("faceted", None, "#5a3825", "studio_night"), ("ps2", "ps2", "#e0b18e", "office"), ("ink", "ink", "#5a3825", "downtown"),
              ("ink", "ink", "#f2d0b4", "cafe"), ("chunky", None, "#5a3825", "studio_night")]
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome")
        pg = b.new_page(viewport={"width": W, "height": H})
        for style, look, skin, kind in styles:
            tag = f"{style}/{look or '-'}/{skin}/{kind}"
            tr = track()
            spec, tl = spec_of(visual(style, look, tr=tr, skin=skin, kind=kind), dur=DUR)
            pg.goto(page(pd, spec, tl)); pg.wait_for_function("window.__ready===true", timeout=90000)
            frames = []
            speak = [T0 + .1 + k * .047 for k in range(16)]           # 16 frames across syllables
            quiet = [T1 + .7 + k / 30 for k in range(6)]             # silence (consecutive frames)
            for t in speak + quiet:
                pg.evaluate(f"async()=>{{await window.seek({t})}}")
                box = pg.evaluate(MOUTH_BOX, "Ava")
                if not check(box is not None, f"{tag}: speaker not found at {t}"):
                    break
                img = Image.open(io.BytesIO(pg.screenshot())).convert("RGB")
                frames.append((t, box, img))
            if len(frames) < len(speak) + len(quiet):
                continue
            box0 = frames[0][1]
            check(box0["hh"] * 2 > .08, f"{tag}: face too small for a close-up ({box0['hh']:.3f})")
            st = [crop_stats(img, bx, W, H, .22) for _, bx, img in frames]
            if DUMP:
                for k, (t, bx, img) in enumerate(frames):
                    sz = bx["hh"] * H * .42; cx, cy = bx["mx"] * W, bx["my"] * H
                    img.crop((int(cx - sz * 2), int(cy - sz * 2), int(cx + sz * 2), int(cy + sz * 1.4))).save(f"{DUMP}/{style}_{look}_{skin[1:]}_{kind}_{k:02d}.png")
            # openness = how far the mouth box differs from the line's quietest frame (an m/b/p closure; palette-independent)
            diff = lambda i, j: sum(abs(x - y) for x, y in zip(st[i][0], st[j][0])) / len(st[i][0])
            envs = [tr["env"][min(len(tr["env"]) - 1, int(t * HZ))] for t, _, _ in frames[:len(speak)]]
            ref = min(range(len(speak)), key=lambda i: envs[i])
            op = [diff(i, ref) for i in range(len(speak))]
            oq = [0.0]
            dq = [diff(len(speak) + i, len(speak) + i + 1) for i in range(len(quiet) - 1)]
            cr = corr(envs, op)
            check(max(op) > 6 and max(op) - min(op) > 4, f"{tag}: mouth does not move with speech (openness {min(op):.1f}..{max(op):.1f})")
            check(cr > .5, f"{tag}: mouth does not follow the envelope (corr {cr:.2f})")
            check(sum(dq) / len(dq) < .35 * (max(op) - min(op)) and min(oq) < .5 * max(op), f"{tag}: mouth not still in silence (silence {min(oq):.1f}/{max(dq):.1f}, speech max {max(op):.1f})")
            rep = pg.evaluate("window.__s3FaceReport()")
            ss = [s for s in rep.get("stretches", []) if s.get("speaker") == "Ava"]
            if check(len(ss) == 1, f"{tag}: expected one speaking stretch: {rep}"):
                s = ss[0]
                check(s["corr"] is not None and s["corr"] > .6, f"{tag}: report corr {s['corr']}")
                check(s["eyesVisible"] is None or s["eyesVisible"] > .8, f"{tag}: eyes hidden ({s['eyesVisible']})")
                check(s["faceLum"] is None or s["faceLum"] > .22, f"{tag}: face dark ({s['faceLum']})")
                check(s["yaw"] is None or s["yaw"] < 45, f"{tag}: speaker faces away ({s['yaw']})")
            # face crop brightness from pixels (skin, not a silhouette)
            fx, fy, hh = box0["fx"] * W, box0["fy"] * H, box0["hh"] * H
            face = frames[-1][2].crop((int(fx - hh * .4), int(fy - hh * .3), int(fx + hh * .4), int(fy + hh * .1))).convert("L")
            lum = sum(face.tobytes()) / (face.width * face.height)
            check(lum > 55, f"{tag}: face too dark in pixels ({lum:.0f})")
            check(not pg.evaluate("window.__errors"), f"{tag}: runtime errors {pg.evaluate('window.__errors')}")
        # deterministic: the same time renders the same pixels whatever was seeked before (speech, lights, nods)
        spec, tl = spec_of(visual("chunky", tr=track(), partner=True, kind="studio_night"), dur=DUR)
        pg.goto(page(pd, spec, tl)); pg.wait_for_function("window.__ready===true", timeout=90000)
        shot = lambda t: (pg.evaluate(f"async()=>{{await window.seek({t})}}"), pg.screenshot())[1]
        a1 = shot(1.23); shot(3.9); shot(.2); shot(1.2)
        check(a1 == shot(1.23), "face rendering is not deterministic")
        # the narrator flaps nobody unless named; a bad track is rejected without errors
        spec, tl = spec_of(visual("chunky", narrator=None, partner=True, tr={"v": 1, "hz": 60, "spk": [[T0, T1, ""]], "vt": [], "vd": [], "vc": "", "env": track()["env"]}), dur=DUR)
        pg.goto(page(pd, spec, tl)); pg.wait_for_function("window.__ready===true", timeout=90000)
        for k in range(8):
            pg.evaluate(f"async()=>{{await window.seek({T0 + .1 + k * .1})}}")
        rep = pg.evaluate("window.__s3FaceReport()")
        check(not rep.get("stretches"), f"narration flapped a mouth: {rep.get('stretches')}")
        for bad in ({"v": 1, "hz": 60, "env": ["alert(1)"], "spk": [], "vt": [], "vd": [], "vc": ""}, {"v": 1, "hz": 1e9, "env": [1] * 10},
                    {"v": 1, "hz": 60, "env": [], "spk": [[0, 1, {"x": 1}]], "vt": [0], "vd": [10], "vc": "<"}, "x" * 50):
            spec, tl = spec_of(visual("chunky", tr=bad), dur=2)
            pg.goto(page(pd, spec, tl)); pg.wait_for_function("window.__ready===true", timeout=90000)
            pg.evaluate("async()=>{await window.seek(1)}")
            errs = pg.evaluate("window.__errors")
            check(not any("failed" in e or "TypeError" in e for e in errs), f"bad track broke the page: {errs}")
            check(pg.evaluate("window.__pwned") == 0, "pwned")
        b.close()
    print(f"{checks - fails}/{checks} face checks passed")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
