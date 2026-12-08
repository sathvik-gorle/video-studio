"""AI-look stage: the OpenCV steps (run by engine/neural/__init__.py in the mflux venv, each one through ~/VideoStudio/bin/memguard).

    python stage.py plan   job.json    the clean (caption-free) render -> shots (cut detection), one keyframe per shot (mouth
                                       closed, YuNet), the people in it -> <work>/plan.json + <work>/key_<i>.png
    python stage.py finish job.json    each shot's restyled keyframe carried through the shot (propagate.py), the captions
                                       composited back from the captioned render, the audio muxed -> job["out"];
                                       gates (temporal flicker, hero identity drift) -> <work>/gates.json

job.json: {"clean": mp4, "captioned": mp4, "work": dir, "out": mp4, "yunet": onnx, "sface": onnx, "restyled": {i: png}}
No model weights beyond the two OpenCV-zoo ONNX nets (YuNet 230 KB, SFace 37 MB, both Apache-2.0 / MIT) load here.
"""
import json
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import propagate as P  # noqa: E402

THUMB = (96, 72)          # cut detection works on tiny grey frames of the picture band
CUT_MIN = 18.0            # a cut: mean abs change of the tiny frame above this AND 5x the clip's median change
ID_MIN_FACE = 96           # px: SFace on a smaller (wide-shot, 3/4) CG face is noise; the identity gate skips it
FADE = 12                 # frames of crossfade where one key's stretch hands over to the next
CLOSE_FACE = .12           # a face wider than this share of the band = a close-up (one key)
SEG = 75                  # frames per key at most (2.5 s at 30 fps: further from a key, head turns melt)
MIN_SHOT = 8              # frames; a shorter "shot" is a flash/transition and stays with its neighbour


def probe(path):
    p = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,r_frame_rate,nb_frames",
                        "-of", "json", str(path)], capture_output=True, text=True, check=True)
    s = json.loads(p.stdout)["streams"][0]
    a, b = s["r_frame_rate"].split("/")
    return int(s["width"]), int(s["height"]), float(a) / float(b)


class Reader:
    """sequential RGB frames of a video through one ffmpeg pipe (constant memory)"""

    def __init__(self, path):
        self.w, self.h, self.fps = probe(path)
        self.p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", str(path), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                                  stdout=subprocess.PIPE)
        self.n = self.w * self.h * 3

    def read(self):
        b = self.p.stdout.read(self.n)
        return None if len(b) < self.n else np.frombuffer(b, np.uint8).reshape(self.h, self.w, 3)

    def close(self):
        self.p.stdout.close()
        self.p.wait()


class Writer:
    def __init__(self, path, w, h, fps, crf=15):
        self.p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", f"{fps:g}",
                                   "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", str(crf), "-pix_fmt", "yuv420p",
                                   "-movflags", "+faststart", str(path)], stdin=subprocess.PIPE)

    def write(self, fr):
        self.p.stdin.write(np.ascontiguousarray(fr).tobytes())

    def close(self):
        self.p.stdin.close()
        if self.p.wait() != 0:
            raise RuntimeError("ffmpeg encode failed")


# ---------------------------------------------------------------------------------------------------------------- geometry
def find_band(frames):
    """(y0, y1, x0, x1) of the picture band (the non-black letterbox interior) over sample frames"""
    m = np.max([f.max(-1) for f in frames], axis=0) > 12
    rows, cols = np.nonzero(m.mean(1) > .2)[0], np.nonzero(m.mean(0) > .2)[0]
    if not len(rows) or not len(cols):
        h, w = frames[0].shape[:2]
        return 0, h, 0, w
    y0, y1, x0, x1 = int(rows.min()), int(rows.max()) + 1, int(cols.min()), int(cols.max()) + 1
    return y0 - y0 % 2, y1 + y1 % 2, x0 - x0 % 2, x1 + x1 % 2


def cuts_from_diffs(d, cut_min=CUT_MIN, min_shot=MIN_SHOT):
    """d[t] = change from frame t-1 to t (d[0] ignored) -> shot start frames [0, ...]"""
    d = np.asarray(d, np.float32)
    if len(d) < 2:
        return [0]
    med = float(np.median(d[1:])) if len(d) > 1 else 0.0
    starts = [0]
    for t in range(1, len(d)):
        if d[t] > cut_min and d[t] > 5 * max(med, .5) and t - starts[-1] >= min_shot:
            starts.append(t)
    if len(d) - starts[-1] < min_shot and len(starts) > 1:
        starts.pop()
    return starts


def shots_of(starts, n):
    return [(s, e) for s, e in zip(starts, starts[1:] + [n])]


def where(face, w):
    cx = (face[0] + face[2] / 2) / w
    return "on the left" if cx < .38 else "on the right" if cx > .62 else "in the centre"


# ---------------------------------------------------------------------------------------------------------------- plan
def plan(job):
    work = Path(job["work"])
    work.mkdir(parents=True, exist_ok=True)
    det = P.Faces(job["yunet"])
    r = Reader(job["clean"])
    small, sample, n = [], [], 0
    frames_band = None
    # pass 1: band + cut detection on tiny frames
    while True:
        f = r.read()
        if f is None:
            break
        if n % 15 == 0:
            sample.append(f[::4, ::4].copy())
        small.append(cv2.resize(cv2.cvtColor(f, cv2.COLOR_RGB2GRAY), (THUMB[0], int(THUMB[0] * f.shape[0] / f.shape[1])),
                                interpolation=cv2.INTER_AREA))
        n += 1
    r.close()
    y0, y1, x0, x1 = [v * 4 for v in find_band(sample)]
    y1, x1 = min(y1, r.h), min(x1, r.w)
    ty0, ty1 = int(y0 * small[0].shape[0] / r.h), max(int(y0 * small[0].shape[0] / r.h) + 2, int(y1 * small[0].shape[0] / r.h))
    sb = [s[ty0:ty1].astype(np.float32) for s in small]
    d = [0.0] + [float(np.abs(sb[t] - sb[t - 1]).mean()) for t in range(1, n)]
    shots = shots_of(cuts_from_diffs(d), n)
    # pass 2: per shot, the keyframe and its people
    out = []
    r = Reader(job["clean"])
    for i, (s, e) in enumerate(shots):
        band = []
        for _ in range(s, e):
            f = r.read()
            band.append(f[y0:y1, x0:x1].copy())
        frames_band = np.stack(band)
        # the keys: one per segment of at most SEG frames (a key carried further than ~2.5 s melts on head turns), each
        # mouth closed and inside the middle 40 % of its segment (carried both ways)
        L = len(band)
        mid = det(frames_band[L // 2])
        close = len(mid) == 1 and mid[0][2] > CLOSE_FACE * frames_band.shape[2]
        # a single-face close-up keeps ONE key: two repaints of a big face never agree on its shape, and the hand-over
        # between them shows as a melting face; small faces in wider shots move further and need the denser keys
        nseg = 1 if close else max(1, -(-L // SEG))
        ks = []
        for j in range(nseg):
            a, b = j * L // nseg, (j + 1) * L // nseg
            lo, hi = a + int(.3 * (b - a)), max(a + int(.3 * (b - a)) + 1, b - int(.3 * (b - a)))
            ks.append(lo + P.pick_keyframe(frames_band[lo:hi], det, step=2, centre=(hi - lo) // 2))
        # the primary key (its people name the shot in the prompt): the one nearest the middle
        prim = min(range(len(ks)), key=lambda j: abs(ks[j] - L // 2))
        files = []
        for j, kk in enumerate(ks):
            fp = work / f"key_{i}_{j}.png"
            cv2.imwrite(str(fp), cv2.cvtColor(frames_band[kk], cv2.COLOR_RGB2BGR))
            files.append(str(fp))
        k = ks[prim]
        faces = sorted(det(frames_band[k]), key=lambda f: -f[2] * f[3])
        W = frames_band.shape[2]
        out.append({"i": i, "s": s, "e": e, "k": k, "key": files[prim], "keys": ks, "key_files": files, "primary": prim,
                    "faces": len(faces), "people": [{"pos": where(f, W), "area": float(f[2] * f[3])} for f in faces[:3]]})
    r.close()
    ident = None
    singles = [o for o in out if o["faces"] == 1] or [o for o in out if o["faces"]]
    if singles:
        ident = max(singles, key=lambda o: o["people"][0]["area"])["i"]
    # who is the hero in each key: the face closest (SFace) to the identity shot's face (a single-face close-up is the
    # narrator's); without the recogniser, the biggest face
    idn = Ident(job["yunet"], job.get("sface"))
    ref = idn(cv2.cvtColor(cv2.imread(out[ident]["key"]), cv2.COLOR_BGR2RGB)) if ident is not None else None
    for o in out:
        if not o["people"]:
            continue
        hero = 0
        if ref is not None and len(o["people"]) > 1:
            img = cv2.cvtColor(cv2.imread(o["key"]), cv2.COLOR_BGR2RGB)
            fs = sorted(det(img), key=lambda f: -f[2] * f[3])[:3]
            sims = []
            for f in fs:
                fr = np.append(f, 1.0).astype(np.float32)
                emb = idn.rec.feature(idn.rec.alignCrop(cv2.cvtColor(img, cv2.COLOR_RGB2BGR), fr))
                sims.append(idn.cos(emb, ref))
            hero = int(np.argmax(sims)) if sims else 0
        for j, p in enumerate(o["people"]):
            p["hero"] = j == hero
    res = {"n": n, "fps": r.fps, "size": [r.w, r.h], "band": [y0, y1, x0, x1], "shots": out, "identity_shot": ident}
    (work / "plan.json").write_text(json.dumps(res, indent=1))
    print(f"[neural] plan: {len(out)} shots, band {x1 - x0}x{y1 - y0} at y={y0}, identity shot {ident}", flush=True)
    return res


# ---------------------------------------------------------------------------------------------------------------- gates
def accel(prev2, prev, cur):
    """mean |second temporal difference| of three tiny grey frames: what flicker is (a change that reverses)"""
    return float(np.abs(cur - 2 * prev + prev2).mean())


def flicker_ratio(acc_n, acc_c):
    """the neural clip's temporal 'jerk' over the render's, excluding cut frames -> (ratio, worst single-frame excess)"""
    a, c = np.asarray(acc_n, np.float32), np.asarray(acc_c, np.float32)
    if not len(a):
        return 1.0, 0.0
    return float(a.mean() / (c.mean() + .5)), float(np.max(a - c))


class Ident:
    """SFace face embedding of the biggest YuNet face (OpenCV zoo, Apache-2.0)"""

    def __init__(self, yunet, sface):
        self.det = cv2.FaceDetectorYN.create(str(yunet), "", (320, 320), 0.6)
        self.rec = cv2.FaceRecognizerSF.create(str(sface), "") if sface and Path(sface).exists() else None

    def __call__(self, rgb):
        if self.rec is None:
            return None
        bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
        self.det.setInputSize((bgr.shape[1], bgr.shape[0]))
        _, fs = self.det.detect(bgr)
        if fs is None or not len(fs):
            return None
        f = max(fs, key=lambda f: f[2] * f[3])
        return self.rec.feature(self.rec.alignCrop(bgr, f)).copy()

    def all(self, rgb):
        """embeddings of every face (the hero is not always the biggest one in a two-shot)"""
        if self.rec is None:
            return []
        bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
        self.det.setInputSize((bgr.shape[1], bgr.shape[0]))
        _, fs = self.det.detect(bgr)
        return [] if fs is None else [self.rec.feature(self.rec.alignCrop(bgr, f)).copy() for f in fs]

    def best(self, rgb, ref, min_w=0):
        """the hero's cosine to ref: the best-matching face in the frame at least min_w px wide (None without one)"""
        if self.rec is None or ref is None:
            return None
        bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
        self.det.setInputSize((bgr.shape[1], bgr.shape[0]))
        _, fs = self.det.detect(bgr)
        cs = [self.cos(self.rec.feature(self.rec.alignCrop(bgr, f)).copy(), ref) for f in (fs if fs is not None else []) if f[2] >= min_w]
        return max(cs) if cs else None

    def cos(self, a, b):
        return None if a is None or b is None else float(self.rec.match(a, b, cv2.FaceRecognizerSF_FR_COSINE))


# ---------------------------------------------------------------------------------------------------------------- finish
def caption_alpha(cap, clean):
    """where the captioned render differs from the clean one (the caption cards): a soft alpha (H, W, 1)"""
    d = np.abs(cap.astype(np.int16) - clean.astype(np.int16)).max(-1).astype(np.float32)
    core = (d > 40).astype(np.uint8)
    if not core.any():
        return None
    nl, lab, st, _ = cv2.connectedComponentsWithStats(core, 8)
    keep = np.zeros(nl, np.uint8)
    keep[1:] = st[1:, cv2.CC_STAT_AREA] >= 12           # isolated encoder speckle is not a caption
    core = keep[lab]
    if not core.any():
        return None
    region = cv2.dilate(core, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11)))
    a = region * np.clip((d - 6.0) / 34.0, 0, 1)
    return cv2.GaussianBlur(a, (0, 0), .8)[..., None]


def finish(job):
    work = Path(job["work"])
    pl = json.loads((work / "plan.json").read_text())
    y0, y1, x0, x1 = pl["band"]
    det = P.Faces(job["yunet"])
    idn = Ident(job["yunet"], job.get("sface"))
    rc, rp = Reader(job["clean"]), Reader(job["captioned"])
    tmp = work / "video_only.mp4"
    wr = Writer(tmp, rc.w, rc.h, rc.fps)
    restyled = {str(k): v for k, v in job["restyled"].items()}
    gates = {"shots": []}
    ref_emb = None
    ish = pl.get("identity_shot")
    if ish is not None:
        prim = pl["shots"][ish].get("primary", 0)
        png = restyled.get(f"{ish}_{prim}") or restyled.get(str(ish))
        ref_emb = idn(cv2.cvtColor(cv2.imread(png), cv2.COLOR_BGR2RGB)) if png else None
    for sh in pl["shots"]:
        s, e, k = sh["s"], sh["e"], sh["k"]
        band = np.stack([rc.read()[y0:y1, x0:x1].copy() for _ in range(s, e)])
        H, W = band.shape[1:3]
        st = {}
        keys = []
        for j, kk in enumerate(sh.get("keys") or [k]):
            png = restyled.get(f"{sh['i']}_{j}") or (restyled.get(str(sh["i"])) if j == sh.get("primary", 0) else None)
            if png:
                im = cv2.resize(cv2.cvtColor(cv2.imread(png), cv2.COLOR_BGR2RGB), (W, H), interpolation=cv2.INTER_AREA)
                keys.append((kk, im))
        if keys:
            neu = P.propagate(band, keys, faces_fn=det, stats=st, fade=FADE)
        else:
            neu = band.copy()
            st["skipped"] = True
        # gates: the neural clip's temporal jerk against the render's; the hero's identity mid-shot against the reference
        tiny = lambda x: cv2.resize(cv2.cvtColor(x, cv2.COLOR_RGB2GRAY), (160, 120), interpolation=cv2.INTER_AREA).astype(np.float32)
        tn, tc = [tiny(x) for x in neu], [tiny(x) for x in band]
        an = [accel(tn[t - 2], tn[t - 1], tn[t]) for t in range(2, len(tn))]
        ac = [accel(tc[t - 2], tc[t - 1], tc[t]) for t in range(2, len(tc))]
        ratio, spike = flicker_ratio(an, ac)
        mids = [neu[min(len(neu) - 1, int(len(neu) * q))] for q in (.25, .5, .75)]
        ids = [idn.best(m, ref_emb, ID_MIN_FACE) for m in mids]
        ids = [v for v in ids if v is not None]
        own = idn.best(neu[k], idn(band[k])) if sh["faces"] else None
        gates["shots"].append({"i": sh["i"], "frames": [s, e], "key": k, "flicker_ratio": round(ratio, 3), "flicker_spike": round(spike, 2),
                               "identity_cos": round(min(ids), 3) if ids else None, "vs_render_cos": None if own is None else round(own, 3),
                               "occluded": st.get("occluded"), "faces": sh["faces"]})
        for t in range(e - s):
            cap = rp.read()
            o = cap.copy()
            cb = cap[y0:y1, x0:x1]
            a = caption_alpha(cb, band[t])
            nb = neu[t]
            o[y0:y1, x0:x1] = nb if a is None else np.clip(nb * (1 - a) + cb * a, 0, 255).astype(np.uint8)
            wr.write(o)
        print(f"[neural] shot {sh['i'] + 1}/{len(pl['shots'])}: frames {s}-{e}, key {k}, flicker x{ratio:.2f}, "
              f"identity {gates['shots'][-1]['identity_cos']}", flush=True)
        del band, neu
    rc.close(), rp.close(), wr.close()
    out = Path(job["out"])
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(tmp), "-i", str(job["captioned"]), "-map", "0:v", "-map", "1:a?",
                    "-c", "copy", "-shortest", "-movflags", "+faststart", str(out)], check=True)
    tmp.unlink(missing_ok=True)
    (work / "gates.json").write_text(json.dumps(gates, indent=1))
    return gates


if __name__ == "__main__":
    step, jp = sys.argv[1], sys.argv[2]
    j = json.loads(Path(jp).read_text())
    {"plan": plan, "finish": finish}[step](j)
