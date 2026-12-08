"""Keyframe propagation: carry restyled keyframes through a rendered shot with the render's own motion.

No neural network here except the 230 KB YuNet face detector (OpenCV DIS optical flow + NumPy), so it is cheap, CPU-only and
deterministic. For a shot with caption-free render frames C_0..C_n and a restyled key K (the image model's repaint of C_k):
  F_t   dense flow from C_t to C_k (DIS on half-res luma, initialised from the previous frame's flow); inside the face
        features it is smoothed, so the head moves the repaint but the lips do not drag it around
  out_t K warped by F_t
  mouth the render's own lips and mouth opening (its viseme track: the audio's timing) transplanted onto the repaint's mouth
        by a similarity fit of the render's 5 YuNet landmarks to the repaint's, colour-matched on a ring ("transplant");
        blinks as a luma-ratio shading of the eyes
  holes where the flow is inconsistent forward-backward AND the render really shows something new there (a disoccluded
        arm, a turned head), the render colour-shifted toward the repaint
Several keys per shot: each frame comes from its nearest key; fade=F hands over in an F-frame dissolve at the midpoint
(Klein's repaints of two frames are never pixel-aligned, so a long crossfade shows both faces as a ghost).

    python propagate.py clean_shot.mp4 out.mp4 key1.png [key2.png ...] --k k1 [k2 ...] [--fade 12]
"""
import argparse
import subprocess
from pathlib import Path

import cv2
import numpy as np


def read_frames(path):
    p = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                        "-of", "csv=p=0", str(path)], capture_output=True, text=True, check=True)
    w, h = [int(v) for v in p.stdout.strip().split(",")[:2]]
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, h, w, 3)


def write_frames(path, frames, fps=30, crf=12):
    h, w = frames.shape[1:3]
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(fps),
                    "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", str(crf), "-pix_fmt", "yuv420p", str(path)],
                   input=np.ascontiguousarray(frames).tobytes(), check=True)


MOUTH_MOVING = 6.0   # mean abs change (0-255) of a render mouth against its key pose, above which the lips are transplanted


def _grid(h, w):
    ys, xs = np.mgrid[0:h, 0:w].astype(np.float32)
    return xs, ys


def _warp(img, flow, xs, ys):
    return cv2.remap(img, xs + flow[..., 0], ys + flow[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def match_colour(src, ref, mask=None):
    """per-channel mean/std transfer of src (float32 0-255) toward ref, measured over mask (bool) when given"""
    out = src.copy()
    for c in range(3):
        a, b = src[..., c], ref[..., c]
        if mask is not None and mask.sum() > 100:
            a_, b_ = a[mask], b[mask]
        else:
            a_, b_ = a, b
        out[..., c] = (a - a_.mean()) * (b_.std() / max(a_.std(), 1e-3)) + b_.mean()
    return out


class Faces:
    """YuNet face detector (OpenCV zoo, MIT, 230 KB ONNX): boxes + 5 landmarks (eyes, nose, mouth corners) per frame."""

    def __init__(self, model):
        self.det = cv2.FaceDetectorYN.create(str(model), "", (320, 320), 0.6) if model and Path(model).exists() else None

    def __call__(self, rgb):
        if self.det is None:
            return []
        h, w = rgb.shape[:2]
        self.det.setInputSize((w, h))
        _, fs = self.det.detect(cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR))
        return [] if fs is None else [f[:14].astype(np.float32) for f in fs if f[-1] > 0.6]


def lips_mask(f, h, w):
    """soft ellipse over the lips and mouth opening of one face (from its mouth corners)"""
    m = np.zeros((h, w), np.float32)
    re, le, mr, ml = f[4:6], f[6:8], f[10:12], f[12:14]
    iod = max(4.0, float(np.hypot(*(le - re))))
    mc = (mr + ml) / 2
    mw = max(float(np.hypot(*(ml - mr))), .5 * iod)
    ang = float(np.degrees(np.arctan2(ml[1] - mr[1], ml[0] - mr[0])))
    cv2.ellipse(m, (int(mc[0]), int(mc[1] + .06 * iod)), (int(.68 * mw), int(.3 * iod)), ang, 0, 360, 1.0, -1)
    return np.clip(cv2.GaussianBlur(m, (0, 0), max(1.5, .07 * iod)) * 1.3, 0, 1)


def feature_mask(faces, h, w, mouth=True):
    """soft mask over the mouths and eyes of the detected faces: where the render's residual (visemes, blinks) is laid on"""
    m = np.zeros((h, w), np.float32)
    for f in faces:
        x, y, bw, bh = f[:4]
        re, le, nose, mr, ml = f[4:6], f[6:8], f[8:10], f[10:12], f[12:14]
        iod = max(4.0, float(np.hypot(*(le - re))))
        mc = (mr + ml) / 2
        mw = max(float(np.hypot(*(ml - mr))), .55 * iod)
        # the mouth and jaw: from just under the nose to below the lower lip
        if mouth:
            cv2.ellipse(m, (int(mc[0]), int(mc[1] + .12 * iod)), (int(.85 * mw), int(.62 * iod)), 0, 0, 360, 1.0, -1)
        for e in (re, le):
            cv2.ellipse(m, (int(e[0]), int(e[1])), (int(.32 * iod), int(.2 * iod)), 0, 0, 360, 1.0, -1)
    if m.any():
        m = cv2.GaussianBlur(m, (0, 0), max(2.0, .02 * w))
        m = np.clip(m * 1.6, 0, 1)
    return m


def mouth_closed_score(rgb, faces):
    """higher = mouth more closed (brighter between the corners); -inf without a face"""
    if not faces:
        return -1e9
    f = max(faces, key=lambda f: f[2] * f[3])
    mr, ml = f[10:12], f[12:14]
    iod = max(4.0, float(np.hypot(*(f[6:8] - f[4:6]))))
    x0, x1 = int(min(mr[0], ml[0]) + .1 * iod), int(max(mr[0], ml[0]) - .1 * iod)
    yc = int((mr[1] + ml[1]) / 2)
    y0, y1 = yc - int(.12 * iod), yc + int(.22 * iod)
    if x1 <= x0 or y1 <= y0:
        return -1e9
    patch = rgb[max(0, y0):y1, max(0, x0):x1].astype(np.float32).mean(-1)
    return float(np.percentile(patch, 20)) if patch.size else -1e9


def pick_keyframe(clean, faces_fn, step=3, centre=None):
    """the frame the repaint is made from: the mouth closed (so the transplanted visemes only ever open it), near `centre`
    (default: the start; the middle halves the furthest any frame is carried, so long shots drift half as far)"""
    best, bi = -1e18, 0
    c = 0 if centre is None else centre
    for i in range(0, len(clean), step):
        sc = mouth_closed_score(clean[i], faces_fn(clean[i])) - .02 * abs(i - c)
        if sc > best:
            best, bi = sc, i
    return bi


def _luma(x):
    return x[..., 0] * .299 + x[..., 1] * .587 + x[..., 2] * .114


def _face_pairs(fr, fk):
    """match render faces to repaint faces by centre distance -> [(render face, repaint face)]"""
    out = []
    for f in fr:
        c = f[:2] + f[2:4] / 2
        best = min(fk, key=lambda g: float(np.hypot(*((g[:2] + g[2:4] / 2) - c))), default=None)
        if best is not None and np.hypot(*((best[:2] + best[2:4] / 2) - c)) < .6 * max(f[2], f[3]):
            out.append((f, best))
    return out


def carry(clean, key, k, frames, faces, faces_fn=None, scale=0.5, gain=1.0, acc=None, mode="transplant"):
    """the repaint `key` of clean[k], carried to each frame t in `frames` (ordered away from k) -> {t: float32 frame}.
    faces[t]: YuNet faces of clean[t]; faces_fn detects the repaint's faces (to align the render's visemes to them)."""
    T, H, W = clean.shape[:3]
    kf = key.astype(np.float32)
    ck = clean[k].astype(np.float32)
    lk = _luma(ck)
    sh, sw = int(H * scale), int(W * scale)
    small = lambda im: cv2.cvtColor(cv2.resize(im, (sw, sh), interpolation=cv2.INTER_AREA), cv2.COLOR_RGB2GRAY)
    gk = small(clean[k])
    dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
    xs, ys = _grid(H, W)
    sxs, sys_ = _grid(sh, sw)
    shift = match_colour(ck, kf) - ck          # the repaint's colour offset, for fallback pixels
    out, prev = {}, None
    sig = max(3.0, .035 * sw)
    for t in frames:
        if t == k:
            out[t] = kf.copy()
            continue
        gt = small(clean[t])
        fb = dis.calc(gt, gk, prev.copy() if prev is not None else None)    # t -> k
        prev = fb
        ffw = dis.calc(gk, gt, None)                                          # k -> t (occlusion check)
        back = cv2.remap(ffw, sxs + fb[..., 0], sys_ + fb[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        err = np.hypot(*(fb + back).transpose(2, 0, 1))
        occ = np.clip((err - 3.0) / 3.0, 0, 1).astype(np.float32)
        occ = cv2.resize(cv2.GaussianBlur(occ, (0, 0), 2), (W, H), interpolation=cv2.INTER_LINEAR)[..., None]
        fm = feature_mask(faces[t], H, W) if faces is not None and faces[t] else np.zeros((H, W), np.float32)
        F = cv2.resize(fb, (W, H), interpolation=cv2.INTER_LINEAR) / scale
        if fm.any():
            # inside the face features the flow follows the head, not the lips: a smooth (rigid-ish) flow there, so the
            # opening mouth stays in the residual instead of dragging the repaint's lips around
            Fs = cv2.resize(cv2.GaussianBlur(fb, (0, 0), sig), (W, H), interpolation=cv2.INTER_LINEAR) / scale
            F = F * (1 - fm[..., None]) + Fs * fm[..., None]
        wk = _warp(kf, F, xs, ys)
        pc = _warp(ck, F, xs, ys)
        ct = clean[t].astype(np.float32)
        o = wk
        if fm.any():
            # visemes and blinks: the render's change in shading (its luma now / its luma under the head motion alone),
            # moved onto the repaint's own face (a similarity fit of the render's 5 landmarks to the repaint's: the repaint
            # draws the face a little bigger / lower than the render) and applied as a ratio, so the mouth opens and the
            # eyes close in the repaint's colours, where the repaint's mouth and eyes are
            r = (_luma(ct) + 8.0) / (_warp(lk, F, xs, ys) + 8.0)
            r = np.clip(1.0 + gain * (r - 1.0), .2, 1.7) - 1.0
            fk = faces_fn(np.clip(wk, 0, 255).astype(np.uint8)) if faces_fn else []
            d = np.zeros((H, W), np.float32)
            for fr, fkk in _face_pairs(faces[t], fk):
                M, _ = cv2.estimateAffinePartial2D(fr[4:14].reshape(5, 2), fkk[4:14].reshape(5, 2))
                if M is None:
                    continue
                lm = lips_mask(fr, H, W)
                mv = float(np.abs(ct - pc)[lm > .5].mean()) if (lm > .5).any() else 0.0
                speaking = float(np.clip((mv - MOUTH_MOVING / 2) / MOUTH_MOVING, 0, 1))   # soft: no pop as the mouth closes
                if mode == "transplant" and speaking > 0:
                    # the render's own lips and mouth opening, moved onto the repaint's mouth and colour-matched to it
                    # (only on a mouth that moves: a silent listener keeps the repaint's own mouth, beard and all)
                    lw = cv2.warpAffine(lm, M, (W, H), flags=cv2.INTER_LINEAR) * speaking
                    cw = cv2.warpAffine(ct, M, (W, H), flags=cv2.INTER_LINEAR)
                    ring = (cv2.GaussianBlur(lw, (0, 0), 6) > .05) & (lw < .5)
                    cw = match_colour(cw, o, ring | (lw > .5)) if ring.sum() > 50 else cw
                    o = o * (1 - lw[..., None]) + cw * lw[..., None]
                    eyes = feature_mask([fr], H, W, mouth=False) * r
                    d += cv2.warpAffine(eyes, M, (W, H), flags=cv2.INTER_LINEAR)
                else:
                    # ratio mode, or a silent face under transplant: blinks only (no mouth shading on a closed mouth)
                    part = feature_mask([fr], H, W, mouth=mode != "transplant") * r
                    d += cv2.warpAffine(part, M, (W, H), flags=cv2.INTER_LINEAR)
            o = o * (1 + np.clip(d, -.8, .7)[..., None])
        # fall back to the render only where the flow failed AND the render really shows something else there (a
        # disoccluded arm, a turned head): flow noise on smooth or moving-sky areas keeps the warped repaint
        surprise = np.clip((np.abs(ct - pc).mean(-1) - 30.0) / 40.0, 0, 1)
        occ = occ * cv2.GaussianBlur(surprise, (0, 0), 3)[..., None] * (1 - fm[..., None])
        fbk = ct + _warp(shift, F, xs, ys)
        out[t] = o * (1 - occ) + fbk * occ
        if acc is not None:
            acc["occ"].append(float(occ.mean()))
    return out


def morph(a, b, alpha, scale=0.5):
    """the hand-over frame between two keys' carries a and b (float RGB, the same render frame): b's repaint is never
    pixel-aligned with a's (Klein re-frames a little), so instead of a crossfade (a double face) each is pulled toward the
    other along the dense flow between them, alpha (0 = a, 1 = b) of the way, and then blended"""
    H, W = a.shape[:2]
    sh, sw = int(H * scale), int(W * scale)
    g = lambda x: cv2.cvtColor(cv2.resize(np.clip(x, 0, 255).astype(np.uint8), (sw, sh), interpolation=cv2.INTER_AREA), cv2.COLOR_RGB2GRAY)
    ga, gb = g(a), g(b)
    dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
    u_ba = cv2.resize(dis.calc(gb, ga, None), (W, H)) / scale      # b(x) ~ a(x + u_ba(x))
    u_ab = cv2.resize(dis.calc(ga, gb, None), (W, H)) / scale      # a(x) ~ b(x + u_ab(x))
    xs, ys = _grid(H, W)
    wa = _warp(a.astype(np.float32), alpha * u_ba, xs, ys)
    wb = _warp(b.astype(np.float32), (1 - alpha) * u_ab, xs, ys)
    return np.clip((1 - alpha) * wa + alpha * wb, 0, 255).astype(np.uint8)


def propagate(clean, keys, gain=1.0, scale=0.5, faces_fn=None, log=None, stats=None, fade=None):
    """clean: uint8 [T,H,W,3] render frames; keys: [(k, uint8 [H,W,3] repaint of clean[k])] -> uint8 [T,H,W,3].
    Each frame comes from its nearest key. Between two keys: fade=None crossfades over the whole gap (smoothstep); fade=F
    hands over in an F-frame window at the midpoint (the repaints of two keys are never pixel-aligned, so a long crossfade
    shows both as a ghost; a short one is a brief dissolve)."""
    T, H, W = clean.shape[:3]
    keys = sorted((int(k), kk if kk.shape[:2] == (H, W) else cv2.resize(kk, (W, H), interpolation=cv2.INTER_AREA)) for k, kk in keys)
    faces = [faces_fn(clean[t]) if faces_fn else [] for t in range(T)]
    acc = {"occ": []}
    ks = [k for k, _ in keys]

    def weight(n, t):
        """the share of key n in frame t"""
        k = ks[n]
        w = 1.0
        if n > 0 and t < k:
            lo = ks[n - 1]
            if fade:
                m = (lo + k) / 2
                w = np.clip((t - (m - fade / 2)) / fade, 0, 1)
            else:
                w = (t - lo) / max(1, k - lo)
        elif n + 1 < len(ks) and t > k:
            hi = ks[n + 1]
            if fade:
                m = (k + hi) / 2
                w = 1 - np.clip((t - (m - fade / 2)) / fade, 0, 1)
            else:
                w = 1 - (t - k) / max(1, hi - k)
        return float(w * w * (3 - 2 * w))

    buf = {}            # frames shared by two keys: {t: [(key index, weight, float frame)]} (only those: memory)
    out = np.empty_like(clean)
    for n, (k, key) in enumerate(keys):
        lo = 0 if n == 0 else (int((ks[n - 1] + k) / 2 - fade / 2) if fade else ks[n - 1])
        hi = T - 1 if n + 1 == len(ks) else (int(np.ceil((k + ks[n + 1]) / 2 + fade / 2)) if fade else ks[n + 1])
        lo, hi = max(0, lo), min(T - 1, hi)
        fwd = carry(clean, key, k, list(range(k, hi + 1)), faces, faces_fn, scale, gain, acc)
        bwd = carry(clean, key, k, list(range(k, lo - 1, -1)), faces, faces_fn, scale, gain, acc)
        for t, fr in {**bwd, **fwd}.items():
            w = weight(n, t) if len(ks) > 1 else 1.0
            if w >= 1.0:
                out[t] = np.clip(fr, 0, 255).astype(np.uint8)
            elif w > 0:
                buf.setdefault(t, []).append((n, w, fr))
        if log:
            log(f"[propagate] key {n + 1}/{len(keys)} at frame {k}")
    for t, parts in buf.items():
        if len(parts) == 2 and fade:
            (_, wa, fa), (_, wb, fb_) = sorted(parts)
            out[t] = morph(fa, fb_, wb / max(wa + wb, 1e-6))
        else:
            out[t] = np.clip(sum(w * f for _, w, f in parts), 0, 255).astype(np.uint8)
    if stats is not None and acc["occ"]:
        stats.update(occluded=round(float(np.mean(acc["occ"])), 4), occluded_max=round(float(np.max(acc["occ"])), 4), keys=ks)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("clean"); ap.add_argument("out"); ap.add_argument("keys", nargs="+")
    ap.add_argument("--gain", type=float, default=1.0)
    ap.add_argument("--k", type=int, nargs="+", default=[0], help="frame index of each key (same order as the key images)")
    ap.add_argument("--fade", type=int, default=12, help="hand-over dissolve between keys, frames (0: crossfade the whole gap)")
    ap.add_argument("--faces", default=str(Path.home() / "VideoStudio/models/ai-look/yunet/face_detection_yunet_2023mar.onnx"))
    a = ap.parse_args()
    clean = read_frames(a.clean)
    keys = [(k, cv2.cvtColor(cv2.imread(p), cv2.COLOR_BGR2RGB)) for k, p in zip(a.k, a.keys)]
    st = {}
    out = propagate(clean, keys, a.gain, faces_fn=Faces(a.faces), log=print, stats=st, fade=a.fade or None)
    write_frames(a.out, out)
    print(st)


if __name__ == "__main__":
    main()
