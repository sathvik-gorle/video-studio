"""ffmpeg/numpy helpers for the release layer. No shell; every path is passed as one argv item."""
import io
import json
import re
import struct
import subprocess

import numpy as np

FFMPEG, FFPROBE = "ffmpeg", "ffprobe"


class MediaError(RuntimeError):
    pass


def _run(cmd, timeout=1800, binary=False):
    r = subprocess.run(cmd, capture_output=True, timeout=timeout, text=not binary)
    return r


def probe(path):
    r = _run([FFPROBE, "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)], timeout=60)
    if r.returncode != 0:
        raise MediaError(f"ffprobe failed on {path.name if hasattr(path, 'name') else path}")
    d = json.loads(r.stdout or "{}")
    v = next((s for s in d.get("streams", []) if s.get("codec_type") == "video"), None)
    a = next((s for s in d.get("streams", []) if s.get("codec_type") == "audio"), None)
    if not v:
        raise MediaError("no video stream")
    num, _, den = str(v.get("avg_frame_rate") or "30/1").partition("/")
    try:
        fps = float(num) / float(den or 1)
    except (ValueError, ZeroDivisionError):
        fps = 30.0
    fmt = d.get("format") or {}
    return {"duration": float(fmt.get("duration") or v.get("duration") or 0), "width": int(v["width"]),
            "height": int(v["height"]), "fps": round(fps, 3), "vcodec": v.get("codec_name"),
            "acodec": a.get("codec_name") if a else None, "has_audio": bool(a), "size": int(fmt.get("size") or 0),
            "faststart": faststart(path)}


def faststart(path):
    """True if the top-level 'moov' atom comes before 'mdat'."""
    try:
        with open(path, "rb") as f:
            for _ in range(64):
                hdr = f.read(8)
                if len(hdr) < 8:
                    return False
                size, typ = struct.unpack(">I4s", hdr)
                if typ == b"moov":
                    return True
                if typ == b"mdat":
                    return False
                if size == 1:
                    size = struct.unpack(">Q", f.read(8))[0]
                    f.seek(size - 16, 1)
                elif size == 0:
                    return False
                else:
                    f.seek(size - 8, 1)
    except OSError:
        return False
    return False


def gray_frames(path, fps, w, h, start=None, dur=None, timeout=1800):
    """-> uint8 array (n, h, w), sampled at `fps`."""
    cmd = [FFMPEG, "-nostdin", "-v", "error"]
    if start:
        cmd += ["-ss", f"{max(0.0, start):.3f}"]
    cmd += ["-i", str(path)]
    if dur:
        cmd += ["-t", f"{dur:.3f}"]
    cmd += ["-an", "-sn", "-dn", "-vf", f"fps={fps},scale={w}:{h}:flags=area,format=gray", "-f", "rawvideo", "-"]
    r = _run(cmd, timeout=timeout, binary=True)
    if r.returncode != 0:
        raise MediaError("frame decode failed")
    n = len(r.stdout) // (w * h)
    return np.frombuffer(r.stdout[: n * w * h], dtype=np.uint8).reshape(n, h, w)


def frame_image(path, t, timeout=120):
    """Full-resolution RGB PIL image at time t (seconds)."""
    from PIL import Image
    r = _run([FFMPEG, "-nostdin", "-v", "error", "-ss", f"{max(0.0, t):.3f}", "-i", str(path), "-frames:v", "1",
              "-an", "-f", "image2pipe", "-vcodec", "png", "-"], timeout=timeout, binary=True)
    if r.returncode != 0 or not r.stdout:
        raise MediaError(f"could not grab a frame at {t:.2f}s")
    return Image.open(io.BytesIO(r.stdout)).convert("RGB")


def audio_stats(path, silence_db=-45, silence_d=0.7):
    """Integrated loudness, true peak, LRA and silences (start, end) from ebur128 + silencedetect."""
    r = _run([FFMPEG, "-nostdin", "-nostats", "-i", str(path), "-vn", "-af",
              f"ebur128=peak=true:framelog=quiet,silencedetect=noise={silence_db}dB:d={silence_d}", "-f", "null", "-"])
    err = r.stderr or ""
    summ = err[err.rfind("Summary:"):] if "Summary:" in err else err
    num = lambda pat: (float(m.group(1)) if (m := re.search(pat, summ)) else None)  # noqa: E731
    starts = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", err)]
    ends = [float(x) for x in re.findall(r"silence_end: (-?[\d.]+)", err)]
    sil = [(max(0.0, s), e) for s, e in zip(starts, ends)]
    if len(starts) > len(ends):
        sil.append((max(0.0, starts[-1]), None))     # silence runs to the end
    return {"lufs": num(r"I:\s+(-?[\d.]+) LUFS"), "lra": num(r"LRA:\s+(-?[\d.]+) LU"),
            "true_peak": num(r"Peak:\s+(-?[\d.]+) dBFS"), "silences": sil}


def pcm(path, start, dur, sr=16000):
    cmd = [FFMPEG, "-nostdin", "-v", "error", "-ss", f"{max(0.0, start):.3f}", "-i", str(path), "-t", f"{dur:.3f}",
           "-vn", "-ac", "1", "-ar", str(sr), "-f", "s16le", "-"]
    r = _run(cmd, timeout=120, binary=True)
    return np.frombuffer(r.stdout or b"", dtype="<i2").astype(np.float32) / 32768.0


def rms_db(x):
    if x.size == 0:
        return -120.0
    return float(20 * np.log10(max(1e-6, float(np.sqrt(np.mean(x * x))))))


def make_variant(src, dst, end=None, timeout=1800):
    """Stream copy (no re-encode) to dst with +faststart; optional end trim (cut at `end` seconds)."""
    cmd = [FFMPEG, "-nostdin", "-v", "error", "-y", "-i", str(src), "-map", "0:v:0", "-map", "0:a:0?", "-c", "copy",
           "-dn", "-sn", "-map_chapters", "-1"]
    if end:
        cmd += ["-t", f"{end:.3f}"]
    cmd += ["-movflags", "+faststart", "-f", "mp4", str(dst)]
    r = _run(cmd, timeout=timeout)
    if r.returncode != 0:
        raise MediaError("ffmpeg variant failed: " + (r.stderr or "")[-300:])


# ----------------------------------------------------------------------------- image measures (numpy)
def diffs(frames):
    """Mean absolute difference between consecutive frames, 0..255 scale. len = n-1."""
    if len(frames) < 2:
        return np.zeros(0)
    f = frames.astype(np.int16)
    return np.abs(f[1:] - f[:-1]).mean(axis=(1, 2))


def longest_run(mask):
    """(start index, length) of the longest run of True."""
    best, cur, bs, s = 0, 0, 0, 0
    for i, m in enumerate(mask):
        if m:
            if cur == 0:
                s = i
            cur += 1
            if cur > best:
                best, bs = cur, s
        else:
            cur = 0
    return bs, best


def sharpness(g):
    """Variance of a 4-neighbour Laplacian (higher = sharper)."""
    g = g.astype(np.float32)
    lap = -4 * g[1:-1, 1:-1] + g[:-2, 1:-1] + g[2:, 1:-1] + g[1:-1, :-2] + g[1:-1, 2:]
    return float(lap.var())


def text_blocks(g, block=12, grad=80, dens=0.2, contrast=190):
    """Boolean block map of text-like regions: dense strong horizontal gradients with high local contrast
    (caption glyphs, HUD labels, titles). g: uint8 gray (h, w)."""
    g = g.astype(np.int16)
    h, w = g.shape
    gx = np.zeros_like(g, dtype=bool)
    gx[:, 1:] = np.abs(g[:, 1:] - g[:, :-1]) > grad
    hb, wb = h // block, w // block
    if hb == 0 or wb == 0:
        return np.zeros((0, 0), bool)
    gx = gx[: hb * block, : wb * block].reshape(hb, block, wb, block)
    gg = g[: hb * block, : wb * block].reshape(hb, block, wb, block)
    d = gx.mean(axis=(1, 3))
    rng = gg.max(axis=(1, 3)) - gg.min(axis=(1, 3))
    m = (d > dens) & (rng > contrast)
    # text is horizontal: keep blocks with at least one text-like horizontal neighbour
    nb = np.zeros_like(m)
    nb[:, 1:] |= m[:, :-1]
    nb[:, :-1] |= m[:, 1:]
    return m & nb


def edge_density(g, grad=40):
    g = g.astype(np.int16)
    gx = np.abs(g[:, 1:] - g[:, :-1]) > grad
    gy = np.abs(g[1:, :] - g[:-1, :]) > grad
    return float((gx.mean() + gy.mean()) / 2)
