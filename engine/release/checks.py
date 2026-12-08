"""Pre-flight checks for `studio release check`. Each check -> {id, name, status: pass|warn|fail, value, detail}."""
import zlib

import numpy as np

from . import media
from .limits import DEFAULT_BANDS, PLATFORMS, SAFE_BANDS

DEAD_THR = 0.6       # mean |frame diff| on a 0-255 scale at 128x72; below = nothing visibly changes
CUT_THR = 25.0       # a hard cut between two sampled frames
MOTION_STRONG = 3.0  # mean diff over the first 2 s that reads as strong motion


def C(cid, name, status, value, detail=""):
    return {"id": cid, "name": name, "status": status, "value": value, "detail": detail}


class Analysis:
    """Decoded once, shared by the checks."""

    def __init__(self, path, info):
        self.path, self.info = path, info
        self.dur = info["duration"]
        self.vertical = info["height"] >= info["width"]
        self.fps = 10.0 if self.dur <= 240 else 4.0
        w, h = (72, 128) if self.vertical else (128, 72)
        self.g = media.gray_frames(path, self.fps, w, h)
        self.d = media.diffs(self.g)
        sw, sh = (270, 480) if self.vertical else (480, 270)
        self.sw, self.sh = sw, sh
        self.head = media.gray_frames(path, 4, sw, sh, dur=min(1.0, self.dur))
        n = 12 if self.dur <= 240 else 24
        ts = np.linspace(min(0.3, self.dur / 4), max(0.0, self.dur - 0.3), n)
        self.samples = [(float(t), media.gray_frames(path, 1, sw, sh, start=float(t), dur=0.5)) for t in ts]
        self.samples = [(t, f[0]) for t, f in self.samples if len(f)]


def hook_checks(proj, A, first_word):
    out = []
    if first_word is None:
        st = "warn" if not proj.script else "fail"
        out.append(C("hook_speech", "Hook: first spoken word", st, None, "no narration timings (timeline.json) found"))
    else:
        st = "pass" if first_word < 0.5 else ("warn" if first_word < 1.0 else "fail")
        out.append(C("hook_speech", "Hook: first spoken word", st, round(first_word, 2), f"starts at {first_word:.2f}s (target < 0.5s)"))
    # on-screen text or a clear subject within 1 s
    caps = proj.tl.get("captions") or []
    cap_style = str(proj.spec.get("captionStyle") or "").lower()
    cap_t = None
    if caps and isinstance(caps[0], dict) and cap_style != "none":
        try:
            cap_t = float(caps[0].get("start"))
        except (TypeError, ValueError):
            cap_t = None
    if cap_t is None and cap_style != "none" and proj.phrases:
        cap_t = proj.phrases[0]["start"]   # captions follow speech when captions are on
    txt = max((float(media.text_blocks(f).mean()) for f in A.head), default=0.0)
    subj = max((float(f[int(A.sh * .2):int(A.sh * .75), int(A.sw * .2):int(A.sw * .8)].std()) for f in A.head), default=0.0)
    sharp = max((media.sharpness(f) for f in A.head), default=0.0)
    has_cap = cap_t is not None and cap_t < 1.0
    has_txt = txt >= 0.004
    has_subj = subj >= 35 and sharp >= 40
    st = "pass" if (has_cap or has_txt or has_subj) else "fail"
    out.append(C("hook_visual", "Hook: text or clear subject in first 1s", st,
                 {"caption_at": None if cap_t is None else round(cap_t, 2), "text_blocks": round(txt, 4),
                  "center_contrast": round(subj, 1), "sharpness": round(sharp, 1)},
                 ("captions from " + (f"{cap_t:.2f}s" if cap_t is not None else "-") + f"; pixel text {txt:.3f}; subject contrast {subj:.0f}")))
    # a cut or strong motion within 2 s
    k = int(2 * A.fps)
    dd = A.d[:k]
    if dd.size:
        mx, mean = float(dd.max()), float(dd.mean())
        cut_at = (int(dd.argmax()) + 1) / A.fps if mx >= CUT_THR else None
        st = "pass" if (cut_at is not None or mean >= MOTION_STRONG) else ("warn" if mean >= 1.5 or proj.is_long else "fail")
        det = (f"cut at {cut_at:.1f}s" if cut_at is not None else "no cut") + f"; motion energy {mean:.2f} (strong >= {MOTION_STRONG})"
        out.append(C("hook_motion", "Hook: cut or strong motion in first 2s", st,
                     {"max_diff": round(mx, 2), "mean_diff": round(mean, 2), "cut_at": cut_at}, det))
    return out


def caption_band(proj, H=1920):
    """(top, bottom) of the engine's caption box as fractions of height, from the spec (vertical only)."""
    style = str(proj.spec.get("captionStyle") or "").lower()
    if style == "none":
        return None
    cy = proj.spec.get("captionY")
    try:
        cy = float(cy) if cy is not None else None
    except (TypeError, ValueError):
        cy = None
    if cy is not None:
        c = cy if cy <= 1 else cy / H
        return (round(c - 0.035, 3), round(c + 0.035, 3))
    # themes.css: .vertical .captions { bottom: calc(var(--u)*340) } -> box ends at 82.3%; glyphs end ~2% above it
    bottom = 1 - 340 / 1920 - 0.021
    return (round(bottom - 0.08, 3), round(bottom, 3))


def safe_zone_checks(proj, A, platforms):
    if not A.vertical:
        return [C("safe_zones", "Safe zones (UI overlays)", "pass", None, "16:9 long-form: player controls auto-hide; bands not applied")]
    plats = [p for p in platforms if PLATFORMS[p].get("vertical")] or ["yt"]
    bands = {k: max(SAFE_BANDS.get(p, DEFAULT_BANDS)[k] for p in plats) for k in ("top", "bottom", "right")}
    hits = {"top": [], "bottom": [], "right": []}
    for t, f in A.samples:
        tb = media.text_blocks(f)
        if tb.size == 0:
            continue
        hb, wb = tb.shape
        top = tb[: max(1, int(round(hb * bands["top"])))]
        bot = tb[hb - max(1, int(round(hb * bands["bottom"]))):]
        right = tb[:, wb - max(1, int(round(wb * bands["right"]))):]
        for k, reg in (("top", top), ("bottom", bot), ("right", right)):
            if reg.sum() >= 3:
                hits[k].append(round(t, 1))
    n = max(1, len(A.samples))
    out = []
    for k in ("bottom", "right", "top"):
        frac = len(hits[k]) / n
        st = "fail" if frac >= 0.25 else ("warn" if hits[k] else "pass")
        out.append(C(f"safe_{k}", f"Safe zone: {k} {int(bands[k] * 100)}% band", st, round(frac, 2),
                     (f"text-like pixels in {len(hits[k])}/{n} sampled frames (at {', '.join(map(str, hits[k][:6]))}s)" if hits[k]
                      else f"clear in {n} sampled frames")))
    cb = caption_band(proj)
    if cb:
        lo, hi = cb
        edge = 1 - bands["bottom"]
        st = "fail" if hi > edge + 0.02 or lo < bands["top"] else ("warn" if hi > edge - 0.01 else "pass")
        out.append(C("safe_captions", "Safe zone: engine caption band", st, {"top": lo, "bottom": hi},
                     f"captions span {lo * 100:.0f}%-{hi * 100:.0f}% of height (bottom band starts at {100 - bands['bottom'] * 100:.0f}%)"))
    return out


def dead_time(A, long_form):
    if A.d.size == 0:
        return C("dead_time", "Dead time (no visible change)", "warn", None, "too short to measure")
    s, n = media.longest_run(A.d < DEAD_THR)
    secs = n / A.fps
    at = s / A.fps
    if long_form:
        st = "pass" if secs <= 1.5 else "warn"
        det = f"longest still stretch {secs:.1f}s at {at:.1f}s (long-form: still slides are normal; review if > 20s)"
        if secs > 20:
            det += "; `studio qa` measures static stretches from the renderer and owns the hard limit"
    else:
        st = "pass" if secs <= 1.5 else "fail"
        det = f"longest still stretch {secs:.1f}s at {at:.1f}s (fail > 1.5s)"
    return C("dead_time", "Dead time (no visible change)", st, round(secs, 2), det)


def audio_checks(A, long_form, planned=()):
    a = media.audio_stats(A.path, silence_d=0.7)
    out = []
    I, tp = a["lufs"], a["true_peak"]
    if I is None or I < -70:
        out.append(C("loudness", "Loudness (integrated)", "fail", I, "no audible audio track"))
    else:
        st = "pass" if abs(I + 14) <= 2 else ("warn" if abs(I + 14) <= 4 else "fail")
        out.append(C("loudness", "Loudness (integrated)", st, I, f"{I:.1f} LUFS (target -14 +/- 2)"))
    if tp is not None:
        st = "pass" if tp <= -1.0 else ("warn" if tp <= 0.0 else "fail")
        out.append(C("true_peak", "True peak", st, tp, f"{tp:.1f} dBTP (<= -1.0)"))
    dur = A.dur
    gaps = []
    for s, e in a["silences"]:
        e = dur if e is None else e
        if s < 0.3 or e > dur - 0.3:
            continue          # lead-in / tail handled by hook and loop checks
        if any(ps - 1 <= s and e <= pe + 1.5 for ps, pe in planned):
            continue          # a scene written to be quiet (no narration, or an explicit pause/hold)
        gaps.append((round(s, 2), round(e, 2), round(e - s, 2)))
    longest = max((g[2] for g in gaps), default=0.0)
    lim_w, lim_f = (2.0, 6.0) if long_form else (0.7, 2.0)
    st = "pass" if longest <= lim_w else ("warn" if longest <= lim_f else "fail")
    out.append(C("silence_gaps", "Silence gaps (< -45 dB)", st, longest,
                 (f"{len(gaps)} gap(s), longest {longest:.2f}s: " + ", ".join(f"{s}-{e}s" for s, e, _ in gaps[:5])) if gaps
                 else "no silent gaps"))
    return out, a


def loop_seam(proj, A, long_form):
    if long_form:
        return [C("loop_seam", "Loop seam", "pass", None, "long-form: not a loop format")]
    k = max(1, int(0.5 * A.fps))
    if len(A.g) < 2 * k:
        return [C("loop_seam", "Loop seam", "warn", None, "too short")]
    first, last = A.g[:k].astype(np.float32), A.g[-k:].astype(np.float32)
    d_edge = float(np.abs(first[0] - last[-1]).mean())
    d_mean = float(np.abs(first.mean(0) - last.mean(0)).mean())
    sim = round(max(0.0, 1 - min(d_edge, d_mean) / 64), 3)
    wants_loop = bool(proj.spec.get("loop"))
    st = "pass" if sim >= 0.85 else ("fail" if wants_loop else "warn")
    out = [C("loop_seam", "Loop seam: video (last vs first 0.5s)", st, sim,
             f"similarity {sim:.2f} (>= 0.85 replays seamlessly){'; spec asks for a loop' if wants_loop else ''}")]
    a0 = media.rms_db(media.pcm(A.path, 0, 0.25))
    a1 = media.rms_db(media.pcm(A.path, max(0.0, A.dur - 0.25), 0.25))
    jump = round(abs(a1 - a0), 1)
    st = "pass" if jump <= 6 else ("fail" if wants_loop else "warn")
    out.append(C("loop_audio", "Loop seam: audio level", st, jump, f"end {a1:.1f} dB vs start {a0:.1f} dB (jump {jump} dB, <= 6)"))
    return out


# ----------------------------------------------------------------------------- variation
def grams(text, k=3, cap=4000):
    from .text import words
    w = words(text)
    s = {zlib.crc32(" ".join(w[i:i + k]).encode()) for i in range(max(0, len(w) - k + 1))}
    return sorted(s)[:cap]


WEIGHTS = {"style": .2, "title_pattern": .2, "set": .15, "cast": .15, "music": .1, "length": .1, "hook": .1}


def similarity(a, b):
    """a/b: {'features': {...}, 'grams': [...]} -> (score 0..1, parts)."""
    ga, gb = set(a.get("grams") or []), set(b.get("grams") or [])
    jac = len(ga & gb) / len(ga | gb) if ga and gb else 0.0
    fa, fb = a.get("features") or {}, b.get("features") or {}
    same = [k for k in WEIGHTS if fa.get(k) and fa.get(k) == fb.get(k) and fa.get(k) != "unknown"]
    attr = sum(WEIGHTS[k] for k in same)
    return round(0.45 * min(1.0, jac * 2) + 0.55 * attr, 3), {"script_overlap": round(jac, 3), "same": same}


def variation_check(me, history):
    if not history:
        return C("variation", "Variation vs last 30 releases", "pass", 1.0, "no earlier releases to compare")
    scored = []
    for h in history:
        s, parts = similarity(me, h)
        scored.append((s, h.get("project"), parts))
    scored.sort(key=lambda x: -x[0])
    top, proj, parts = scored[0]
    mean = sum(s for s, _, _ in scored) / len(scored)
    variation = round(1 - top, 3)
    st = "pass" if top < 0.6 else "warn"
    det = (f"most similar: {proj} (similarity {top:.2f}; script overlap {parts['script_overlap']:.2f}; same "
           f"{', '.join(parts['same']) or 'nothing'}); mean similarity {mean:.2f} over {len(scored)}")
    if st == "warn":
        det += " - YouTube's repetitive-content policy names template-looking uploads; change the hook, set or title pattern"
    return C("variation", "Variation vs last 30 releases", st, variation, det)


def disclosure_check(release, platforms):
    if not release:
        return C("disclosure", "AI / synthetic-content disclosure", "fail", None, "no release.json - run `studio release prepare` first")
    miss = [p for p in platforms if PLATFORMS[p]["disclosure"] and not ((release.get("platforms") or {}).get(p) or {}).get("ai_disclosure")]
    if miss:
        return C("disclosure", "AI / synthetic-content disclosure", "fail", miss, "disclosure flag missing for " + ", ".join(miss))
    how = "; ".join(f"{p}: {PLATFORMS[p]['disclosure']}" for p in platforms if PLATFORMS[p]["disclosure"])
    return C("disclosure", "AI / synthetic-content disclosure", "pass", True, "flag set; at upload use " + how)


def limit_checks(release):
    out = []
    for p, v in ((release or {}).get("platforms") or {}).items():
        var = v.get("video") or {}
        st = var.get("status", "ok")
        s = "pass" if st == "ok" else ("fail" if st == "fail" else "warn")
        out.append(C(f"limits_{p}", f"Limits: {PLATFORMS.get(p, {}).get('label', p)}", s, var.get("duration"),
                     "; ".join(var.get("notes") or []) or "within platform limits"))
    return out
