"""Cover-frame choice and carousel slides (PIL, engine-shipped font)."""
import re
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from . import media
from .text import STOP, clean, words

ENGINE = Path(__file__).resolve().parent.parent
FONT_FILES = [ENGINE / "runtime/vendor/katex/fonts/KaTeX_SansSerif-Bold.woff2",
              Path("/System/Library/Fonts/Helvetica.ttc"), Path("/Library/Fonts/Arial.ttf")]
FONT_REG = [ENGINE / "runtime/vendor/katex/fonts/KaTeX_SansSerif-Regular.woff2"] + FONT_FILES[1:]
BG, FG, MUTED, ACCENT = (16, 17, 20), (245, 245, 240), (150, 152, 160), (255, 200, 58)


def font(size, bold=True):
    for f in (FONT_FILES if bold else FONT_REG):
        try:
            return ImageFont.truetype(str(f), size)
        except OSError:
            continue
    return ImageFont.load_default()


# ----------------------------------------------------------------------------- cover
def content_box(g):
    """(y0, y1, x0, x1) of the non-letterbox area of a gray frame."""
    lit = g > 14                       # bars are near-black; a caption inside a bar lights only part of a row
    rows = np.where(lit.mean(axis=1) > 0.6)[0]
    if len(rows) < 8:
        return 0, g.shape[0], 0, g.shape[1]
    cols = np.where(lit[rows[0]:rows[-1] + 1].mean(axis=0) > 0.6)[0]
    if len(cols) < 8:
        return 0, g.shape[0], 0, g.shape[1]
    return int(rows[0]), int(rows[-1]) + 1, int(cols[0]), int(cols[-1]) + 1


def cover_candidates(path, dur, w, h):
    """Score sampled frames; returns (best_t, [{t, score, parts}]).
    score = 0.20 sharpness + 0.40 subject (motion concentrated in the centre of the picture, or a contrasty centre)
          + 0.20 on-picture text (titles/HUD; captions in letterbox bars do not count) + 0.15 not-a-transition
          + 0.05 earliness."""
    sw, sh = (270, 480) if h >= w else (480, 270)
    fps = min(2.0, max(0.2, 300.0 / max(dur, 1)))
    g = media.gray_frames(path, fps, sw, sh)
    if len(g) == 0:
        return 0.0, []
    n = len(g)
    box = content_box(np.median(g[:: max(1, n // 15)], axis=0).astype(np.uint8))
    y0, y1, x0, x1 = box
    gc = g[:, y0:y1, x0:x1]
    sharp = np.array([media.sharpness(x) for x in gc])
    med = float(np.median(sharp)) or 1.0
    d = media.diffs(gc)
    ch, cw = gc.shape[1], gc.shape[2]
    cy0, cy1, cx0, cx1 = int(ch * .2), int(ch * .8), int(cw * .2), int(cw * .8)
    rows = []
    hi = max(1, int(n * 0.92)) if dur > 4 else n      # skip the very end (end cards, fades)
    for i in range(0, hi):
        x = gc[i].astype(np.int16)
        dp = float(d[i - 1]) if i > 0 else 0.0
        dn = float(d[i]) if i < n - 1 else 0.0
        motion = np.zeros_like(x, dtype=bool)
        if i > 0 and dp < 22:
            motion |= np.abs(x - gc[i - 1]) > 18
        if i < n - 1 and dn < 22:
            motion |= np.abs(gc[i + 1].astype(np.int16) - x) > 18
        mall = float(motion.mean())
        mcen = float(motion[cy0:cy1, cx0:cx1].mean())
        conc = (mcen / mall) if mall > 0 else 0.0         # 1 = uniform (camera move), ~2.8 = all in the centre
        s_motion = min(1.0, max(0.0, (conc - 1.0) / 1.2)) * min(1.0, mcen * 25)
        cen = x[cy0:cy1, cx0:cx1]
        s_contrast = min(1.0, max(0.0, (float(cen.std()) - float(x.std()) * 0.8) / 20 + 0.3))
        subj = max(s_motion, 0.6 * s_contrast)
        tb = media.text_blocks(g[i][y0:y1, x0:x1])
        txt = min(1.0, float(tb.mean()) * 40) if tb.size else 0.0
        transition = (dp > 22 and dn > 22) or float(x.mean()) < 18 or float(x.std()) < 10
        s_sharp = min(2.0, sharp[i] / med) / 2
        early = 1 - min(1.0, (i / fps) / max(dur, 1))
        score = 0.20 * s_sharp + 0.40 * subj + 0.20 * txt + (0.15 if not transition else -0.5) + 0.05 * early
        rows.append({"t": round(i / fps, 2), "score": round(score, 3),
                     "parts": {"sharp": round(s_sharp, 2), "subject": round(subj, 2), "text": round(txt, 2),
                               "transition": transition}})
    best = max(rows, key=lambda r: r["score"]) if rows else {"t": 0.0}
    return best["t"], rows


def fit_crop(img, W, H, cy=0.5):
    """Scale to cover W x H, crop around vertical centre fraction cy."""
    sw, sh = img.size
    s = max(W / sw, H / sh)
    im = img.resize((max(W, round(sw * s)), max(H, round(sh * s))), Image.LANCZOS)
    x0 = (im.width - W) // 2
    y0 = int(min(max(0, im.height * cy - H / 2), im.height - H))
    return im.crop((x0, y0, x0 + W, y0 + H))


# ----------------------------------------------------------------------------- carousel
def key_line(group):
    def score(p):
        t = p["text"]
        content = [w for w in words(t) if w not in STOP and len(w) > 2]
        return len(content) - max(0, len(t) - 120) / 10
    return max(group, key=score)


def carousel_beats(phrases, dur, n_min=6, n_max=8):
    full = [p for p in phrases if len(p["text"].split()) >= 4]
    phrases = full if len(full) >= n_min else phrases
    if not phrases:
        return []
    n = max(n_min, min(n_max, len(phrases)))
    n = min(n, len(phrases))
    edges = np.linspace(phrases[0]["start"], max(phrases[-1]["end"], phrases[0]["start"] + 1), n + 1)
    beats, used = [], set()
    for k in range(n):
        grp = [p for p in phrases if edges[k] <= p["start"] < edges[k + 1] or (k == n - 1 and p["start"] >= edges[k])]
        grp = [p for p in grp if id(p) not in used]
        if not grp:
            continue
        p = key_line(grp)
        used.add(id(p))
        t = min(max(0.0, p["end"] - 0.15), max(0.0, dur - 0.1))
        beats.append({"t": round(t, 2), "line": clean(p["text"], 160), "start": p["start"], "end": p["end"]})
    return beats


def wrap(draw, text, fnt, width):
    lines, cur = [], ""
    for w in text.split():
        nxt = f"{cur} {w}".strip()
        if draw.textlength(nxt, font=fnt) <= width or not cur:
            cur = nxt
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def video_box(path, dur, w, h):
    """Content box of the whole video as fractions (y0, y1, x0, x1): the median frame ignores captions that come
    and go inside letterbox bars."""
    sw, sh = (270, 480) if h >= w else (480, 270)
    g = media.gray_frames(path, min(2.0, 15.0 / max(dur, 1)), sw, sh)
    if len(g) == 0:
        return (0.0, 1.0, 0.0, 1.0)
    y0, y1, x0, x1 = content_box(np.median(g, axis=0).astype(np.uint8))
    if (y1 - y0) * (x1 - x0) < 0.2 * sw * sh:
        return (0.0, 1.0, 0.0, 1.0)
    return (y0 / sh, y1 / sh, x0 / sw, x1 / sw)


def settle(path, t, dur, span=1.6, fps=10):
    """Move t forward to where on-screen animation has come to rest (3 still steps in a row); else keep t."""
    try:
        g = media.gray_frames(path, fps, 192, 108, start=t, dur=min(span, max(0.2, dur - t - 0.05)))
    except media.MediaError:
        return t
    d = media.diffs(g)
    for i in range(len(d) - 2):
        if d[i] < 0.4 and d[i + 1] < 0.4 and d[i + 2] < 0.4:
            return round(t + i / fps, 2)
    return t


def card(frame, title, W, H):
    """A 16:9 frame on a flat card with the title above it (vertical/4:5 covers for landscape masters)."""
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    pic = frame.resize((W, round(W * frame.height / frame.width)), Image.LANCZOS)
    m = 72
    for size in range(96, 40, -6):
        f = font(size)
        lines = wrap(d, title, f, W - 2 * m)
        if len(lines) <= 3:
            break
    lh = int(size * 1.15)
    block = 10 + 36 + len(lines) * lh + 56 + pic.height
    y = max(60, (H - block) // 2)
    d.rectangle((m, y, m + 96, y + 10), fill=ACCENT)
    y += 46
    for ln in lines:
        d.text((m, y), ln, font=f, fill=FG)
        y += lh
    img.paste(pic, (0, y + 56))
    return img


def crop_content(img, box):
    y0, y1, x0, x1 = box
    if box == (0.0, 1.0, 0.0, 1.0):
        return img, False
    W, H = img.size
    inset = 0.004
    return img.crop((round((x0 + inset) * W), round((y0 + inset) * H), round((x1 - inset) * W), round((y1 - inset) * H))), True


def best_frame(path, beat, box):
    """Most detailed non-transition frame inside the beat (avoids whip pans and blank walls)."""
    s, e = beat["start"], beat["end"]
    ts = sorted({round(max(0.0, x), 2) for x in (s + 0.35 * (e - s), s + 0.65 * (e - s), e - 0.15)})
    ts = sorted({settle(path, t, e + 1.0, span=1.0) if t + 0.3 < e else t for t in ts})
    best = None
    for t in ts:
        try:
            im = media.frame_image(path, t)
        except media.MediaError:
            continue
        pic, _ = crop_content(im, box)
        g = np.asarray(pic.convert("L").resize((240, max(1, round(240 * pic.height / pic.width)))))
        sc = media.edge_density(g) + float(g.std()) / 400
        if best is None or sc > best[0]:
            best = (sc, t, im)
    return best[2], best[1]


def slide(frame, line, idx, total, title, box=(0.0, 1.0, 0.0, 1.0), W=1080, H=1350):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    m = 72
    footer = 110
    # text first: its height decides how much room the picture gets
    for size in range(60, 32, -4):
        f = font(size)
        lines = wrap(d, line, f, W - 2 * m)
        lh = int(size * 1.22)
        if len(lines) <= 4:
            break
    if len(lines) > 5:
        lines = lines[:5]
        lines[-1] = lines[-1].rstrip(",;:. ") + "…"
    text_h = 44 + 10 + 40 + len(lines) * lh + 24
    pic, cropped = crop_content(frame, box)
    if pic.width > pic.height:    # 16:9: the bottom ~13% holds burned-in captions and the progress bar
        pic = pic.crop((0, 0, pic.width, round(pic.height * 0.87)))
    fw, fh = pic.size
    ph = max(640, min(H - footer - text_h, 1010))
    if fh / fw > ph / W:          # tall picture: crop a band above the caption zone
        im = fit_crop(pic, W, ph, cy=0.5 if cropped else 0.42)
    else:                         # wide picture: full width, crop the sides only if it is taller than the room
        im = fit_crop(pic, W, min(ph, round(W * fh / fw)))
    ph = im.height
    img.paste(im, (0, 0))
    block = 10 + 40 + len(lines) * lh
    y0 = ph + max(44, (H - footer - ph - block) // 2)
    d.rectangle((m, y0, m + 96, y0 + 10), fill=ACCENT)
    y = y0 + 40
    for ln in lines:
        d.text((m, y), ln, font=f, fill=FG)
        y += lh
    small = font(28, bold=False)
    d.text((m, H - 64), clean(title, 60), font=small, fill=MUTED)
    tag = f"{idx}/{total}"
    d.text((W - m - d.textlength(tag, font=small), H - 64), tag, font=small, fill=MUTED)
    return img


def cover_4x5(c916):
    """1080x1350 crop of the 9:16 cover, centred on the picture (not on letterbox bars)."""
    g = np.asarray(c916.convert("L"))
    y0, y1, _, _ = content_box(g)
    cy = (y0 + y1) / 2 if (y1 - y0) > 200 else c916.height / 2
    top = int(min(max(0, cy - 675), c916.height - 1350))
    return c916.crop((0, top, 1080, top + 1350))


def safe_name(s):
    return re.sub(r"[^A-Za-z0-9._-]+", "-", s)[:60] or "x"
