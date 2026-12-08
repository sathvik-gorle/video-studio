"""Original wistful "cutscene" sting for the met-me shorts (director/metme.py): a quiet room tone under the monologue, then
on the closing line a clean plucked arpeggio, a soft pad and light drums that ring out over the end card.

Nothing here quotes an existing song: the progression is Dmaj7 - F#m7 - Gmaj7#11 - Em9 -> Dmaj9 (I-iii-IV-ii -> I) at 84 bpm,
the arpeggio is a 3+3+2 eighth-note grouping over chord tones, and the drums are a half-time kick/rim pattern.

    python music_sting.py <project_dir>          # reads timeline.json, writes <project_dir>/assets/sting.wav
    python music_sting.py --out x.wav --total 24 --start 17.5

studio.py plays it as `"music": {"file": "assets/sting.wav", ...}`: the file is looped to the total, faded in over 2 s and out
over the last 3 s, so the sting is pre-compensated for that fade. Pure numpy + stdlib (wave)."""
import argparse
import json
import sys
import wave
from pathlib import Path

import numpy as np

SR = 44100
BPM = 84.0
BEAT = 60.0 / BPM
BAR = 4 * BEAT

# MIDI notes. Each chord: (bass, arpeggio tones low -> high, pad voicing). Two beats per chord, the last one rings.
CHORDS = [
    (38, [50, 54, 57, 61, 64], [54, 57, 61, 64]),       # Dmaj7      D  F# A  C# E(9)
    (42, [49, 54, 57, 61, 64], [52, 57, 61, 64]),       # F#m7       F# A  C# E
    (43, [50, 55, 59, 61, 66], [54, 59, 61, 66]),       # Gmaj7#11   G  B  C# F#
    (40, [47, 52, 54, 59, 62], [50, 54, 59, 62]),       # Em9        E  G  B  D F#
    (38, [50, 57, 61, 64, 66], [54, 57, 61, 64, 69]),   # Dmaj9      D  A  C# E F#
]
# 3+3+2 grouping: (eighth index, tone index) per bar; each group climbs, the "2" falls back
ARP = [(0, 0), (1, 2), (2, 3), (3, 1), (4, 3), (5, 4), (6, 3), (7, 2)]


def hz(m):
    return 440.0 * 2 ** ((m - 69) / 12.0)


def _pluck(f, dur, rnd, bright=0.55, decay=0.996):
    """Karplus-Strong string, vectorised one period at a time (every sample of a period only reads the previous one)."""
    n = int(dur * SR)
    N = max(2, int(round(SR / f - 0.5)))
    y = np.zeros(n + N + 2)  # y[0] is a zero guard so y[k-N-1] exists for the first period
    burst = rnd.uniform(-1, 1, N)
    burst = np.convolve(burst, [bright, 1 - bright], "same")  # pick position / softness
    y[1:N + 1] = burst - burst.mean()
    k = N + 1
    while k < n + N + 2:
        e = min(k + N, n + N + 2)
        y[k:e] = decay * 0.5 * (y[k - N:e - N] + y[k - N - 1:e - N - 1])
        k = e
    out = y[N + 1:N + 1 + n].copy()
    out *= np.minimum(1.0, np.arange(n) / (0.002 * SR))  # no click
    return out


def _pad(notes, dur, rnd, attack=1.6, release=2.4):
    t = np.arange(int(dur * SR)) / SR
    x = np.zeros_like(t)
    for m in notes:
        f = hz(m)
        for det in (-0.07, 0.0, 0.06):
            ph = rnd.uniform(0, 2 * np.pi)
            fd = f * 2 ** (det / 12)
            for h, a in ((1, 1.0), (2, 0.35), (3, 0.12), (4, 0.05)):
                x += a * np.sin(2 * np.pi * fd * h * t + ph * h)
    x /= max(1, len(notes) * 3)
    env = np.minimum(1, t / attack) * np.minimum(1, np.maximum(0, (dur - t) / release))
    vib = 1 + 0.08 * np.sin(2 * np.pi * 0.23 * t)
    return x * env * vib


def _kick(rnd):
    t = np.arange(int(0.45 * SR)) / SR
    f = 46 + 70 * np.exp(-t * 28)
    ph = 2 * np.pi * np.cumsum(f) / SR
    return np.sin(ph) * np.exp(-t * 9) * 0.9


def _rim(rnd):
    t = np.arange(int(0.25 * SR)) / SR
    n = rnd.uniform(-1, 1, t.size)
    n = n - np.convolve(n, np.ones(6) / 6, "same")  # crude high-pass
    tone = np.sin(2 * np.pi * 410 * t) * 0.5 + np.sin(2 * np.pi * 190 * t) * 0.4
    return (n * 0.45 * np.exp(-t * 32) + tone * np.exp(-t * 40)) * 0.6


def _hat(rnd):
    t = np.arange(int(0.08 * SR)) / SR
    n = rnd.uniform(-1, 1, t.size)
    n = n - np.convolve(n, np.ones(3) / 3, "same")
    return n * np.exp(-t * 70) * 0.25


def _reverb(x, rnd, secs=1.8, mix=0.28):
    """Convolution with decaying stereo noise (FFT), a small warm room."""
    L = int(secs * SR)
    t = np.arange(L) / SR
    out = []
    for ch in range(2):
        ir = rnd.uniform(-1, 1, L) * np.exp(-t * 3.4)
        ir = np.convolve(ir, np.ones(8) / 8, "same")  # darker tail
        ir /= np.sqrt((ir ** 2).sum())
        n = x.shape[0] + L
        nf = 1 << (n - 1).bit_length()
        wet = np.fft.irfft(np.fft.rfft(x[:, ch], nf) * np.fft.rfft(ir, nf), nf)[:x.shape[0]]
        out.append((1 - mix) * x[:, ch] + mix * wet)
    return np.stack(out, 1)


def _band(x, lo, hi):
    """Band-limit with an FFT mask (soft edges): cheap and exact enough for noise beds."""
    nf = 1 << (x.size - 1).bit_length()
    X = np.fft.rfft(x, nf)
    f = np.fft.rfftfreq(nf, 1 / SR)
    m = 1 / (1 + (lo / np.maximum(f, 1)) ** 4) / (1 + (f / hi) ** 2)
    return np.fft.irfft(X * m, nf)[:x.size]


def _room(n, rnd, level=0.022):
    """Quiet room tone: air between ~120 Hz and ~1.4 kHz (a still interior, no rumble), with a slow breath."""
    out = []
    for ch in range(2):
        b = _band(rnd.normal(0, 1, n), 120, 1400)
        out.append(b)
    x = np.stack(out, 1)
    breath = 1 + 0.15 * np.sin(2 * np.pi * np.arange(n) / SR / 7.3)[:, None]
    return x / (np.abs(x).max() + 1e-9) * level * breath


def synth_sting(total, start, seed=7, room=True):
    """Stereo float array (n, 2) of `total` seconds; the sting's first note lands at `start`."""
    rnd = np.random.RandomState(seed)
    n = int(total * SR)
    mus = np.zeros((n + int(4 * SR), 2))

    def put(sig, t, gain=1.0, pan=0.0):
        i = int(t * SR)
        if i >= mus.shape[0] or i + sig.size <= 0:
            return
        j = min(mus.shape[0], i + sig.size)
        s = sig[:j - i] * gain
        mus[i:j, 0] += s * np.sqrt(0.5 * (1 - pan))
        mus[i:j, 1] += s * np.sqrt(0.5 * (1 + pan))

    eighth = BEAT / 2
    # chord k occupies beats [2k, 2k+2); the last chord rings from bar 3
    for k, (bass, arp, pad) in enumerate(CHORDS):
        t0 = start + k * 2 * BEAT
        last = k == len(CHORDS) - 1
        # arpeggio: 4 eighths of the 3+3+2 bar pattern per chord (first half / second half of the bar)
        steps = ARP[:4] if k % 2 == 0 else ARP[4:]
        if last:
            steps = [(0, 0), (1, 1), (2, 2), (3, 3), (4, 4)]
        for e, ti in steps:
            tt = t0 + (e - (0 if k % 2 == 0 or last else 4)) * eighth
            tt += rnd.uniform(-0.006, 0.012)  # human timing
            m = arp[min(ti, len(arp) - 1)]
            dur = 3.2 if last else 1.8
            put(_pluck(hz(m), dur, rnd, bright=0.5 + 0.1 * rnd.rand()), tt, 0.33 * (0.85 + 0.2 * rnd.rand()), pan=-0.25 + 0.5 * (ti / 4))
        put(_pluck(hz(bass), 3.6 if last else 2.2, rnd, bright=0.7, decay=0.998), t0, 0.32, pan=0.0)
        put(_pad(pad, (4.5 if last else 2 * BEAT + 0.9), rnd, attack=0.9 if k else 1.4, release=1.6 if not last else 3.0), t0, 0.16)
    # drums: half-time, from the second bar (after the line has landed), out before the final chord rings
    d0 = start + BAR
    for b in range(4 + 1):
        tb = d0 + b * BEAT
        if b < 4:
            if b in (0, 2):
                put(_kick(rnd), tb, 0.4)
            if b == 2:
                put(_rim(rnd), tb, 0.35, pan=0.1)
            if b == 1:
                put(_kick(rnd), tb + BEAT / 2, 0.3)
            for h in range(2):
                put(_hat(rnd), tb + h * eighth + rnd.uniform(0, 0.01), 0.3 if h else 0.18, pan=0.3)
        else:  # the downbeat of the last chord: one soft kick, then nothing
            put(_kick(rnd), tb, 0.45)
    mus = _reverb(mus, rnd)[:n]
    # pre-compensate studio.py's 3 s fade-out (mildly: the ring still dies away)
    t = np.arange(n) / SR
    fade = np.clip((total - t) / 3.0, 0, 1)
    comp = np.where(t >= total - 3.0, 1.0 / np.maximum(fade, 0.4), 1.0)
    mus *= comp[:, None]
    # gentle swell into the sting
    peak = np.abs(mus).max()
    if peak > 0:
        mus = mus / peak * 0.85
    if room:
        mus += _room(n, rnd)
    return np.clip(mus, -1, 1)


# ----------------------------------------------------------------------------- PS2-cutscene bed (audio profile "ps2cutscene")
# A continuous, original bed for the whole monologue, shaped by measurements of four reference shorts
# (docs/research/maxim-audio.md): present from the first frame, slow (~76 bpm) and beat-light (no drums: the refs show
# 0.04-0.43 strong onsets/s), sustained harmony over a heavy sub bass (half the refs' bed energy is under 100 Hz), dark
# (low-passed: almost nothing above ~5 kHz), wet, near-constant level. Harmony: Em9 - Cmaj7 - Gmaj7 - Dsus2 (i-VI-III-VII)
# at 76 bpm, a sparse Rhodes-like figure from bar 2 that picks chord tones per bar from a seeded generator (no fixed tune),
# the closing line lifts to Cmaj9 and the bed lands on Em(add9), which rings out over the tail. Nothing here quotes or
# imitates an existing song.
BED_BPM = 76.0
BED_CHORDS = [  # (sub-bass root, pad voicing, figure tones) as MIDI notes
    (28, [52, 55, 59, 66], [64, 66, 67, 71, 74]),   # Em9      E  G  B  F#
    (36, [48, 52, 55, 59], [64, 67, 71, 72, 76]),   # Cmaj7    C  E  G  B
    (31, [50, 54, 55, 59], [62, 66, 67, 71, 74]),   # Gmaj7    D  F# G  B
    (38, [50, 52, 57, 62], [62, 64, 69, 71, 74]),   # Dsus2    D  E  A  D
]
BED_LIFT = (36, [48, 52, 55, 59, 62], [64, 67, 71, 74, 76])   # Cmaj9 under the closing line
BED_HOME = (28, [52, 55, 59, 62, 66], [64, 66, 71, 74, 79])   # Em(add9) after the last word


def _pad2(notes, dur, rnd, attack=0.7, release=1.4, wow=None):
    """Soft saw-ish pad (6 harmonics at 1/h^1.6), three detuned voices per note, slow attack/release, shared tape wow."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    x = np.zeros(n)
    w = wow[:n] if wow is not None else np.zeros(n)
    for m in notes:
        f = hz(m)
        for det in (-0.07, 0.0, 0.07):
            fd = f * 2 ** (det / 12)
            ph = 2 * np.pi * np.cumsum(fd * (1 + w)) / SR + rnd.uniform(0, 2 * np.pi)
            for h in range(1, 11):
                if fd * h > 6000:
                    break
                x += np.sin(h * ph) / h ** BED_MIX["pad_tilt"]
    x /= max(1, len(notes) * 3)
    env = np.minimum(1, t / attack) * np.clip((dur - t) / release, 0, 1)
    return x * env


def _sub(m, dur, attack=0.12, release=0.6):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = hz(m)
    x = np.sin(2 * np.pi * f * t) + 0.22 * np.sin(4 * np.pi * f * t) + 0.08 * np.sin(6 * np.pi * f * t)
    return x * np.minimum(1, t / attack) * np.clip((dur - t) / release, 0, 1)


def _keys(m, dur, rnd):
    """Rhodes-like FM note: a sine carrier with a decaying 1:1 modulator (bark) and a faint 14:1 tine, slow decay."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = hz(m)
    idx = 1.6 * np.exp(-t / 0.25)
    x = np.sin(2 * np.pi * f * t + idx * np.sin(2 * np.pi * f * t)) + 0.05 * np.sin(2 * np.pi * 14 * f * t) * np.exp(-t / 0.03)
    env = np.minimum(1, t / 0.004) * np.exp(-t / 1.4) * np.clip((dur - t) / 0.3, 0, 1)
    return x * env


def _lowpass(x, fc, order=2):
    nf = 1 << (x.shape[0] - 1).bit_length()
    f = np.fft.rfftfreq(nf, 1 / SR)
    m = 1 / np.sqrt(1 + (f / fc) ** (2 * order))
    return np.stack([np.fft.irfft(np.fft.rfft(x[:, c], nf) * m, nf)[:x.shape[0]] for c in range(x.shape[1])], 1)


def ride_gain(n, spans, ride_db=1.5, attack=0.25, release=0.6, merge=0.7, sr=SR):
    """Per-sample gain for a bed under speech: a shallow, word-timed dip (`ride_db`) with smooth ramps (raised cosine,
    `attack` s before a speech span, `release` s after it), spans closer than `merge` s joined into one dip. Unlike a
    sidechain compressor it cannot pump: the gain only moves at the start and end of each spoken stretch."""
    g = np.ones(n)
    if not spans or ride_db <= 0:
        return g
    sp = sorted((max(0.0, a), max(0.0, b)) for a, b in spans if b > a)
    merged = [list(sp[0])]
    for a, b in sp[1:]:
        if a - merged[-1][1] < merge:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    depth = 1 - 10 ** (-ride_db / 20)
    d = np.zeros(n)
    for a, b in merged:
        i0, i1 = int((a - attack) * sr), int(a * sr)
        j0, j1 = int(b * sr), int((b + release) * sr)
        seg = np.zeros(n)
        seg[max(0, i1):max(0, min(n, j0))] = 1
        if i1 > 0:
            k = np.arange(max(0, i0), min(n, i1))
            seg[k] = 0.5 - 0.5 * np.cos(np.pi * (k - i0) / max(1, i1 - i0))
        k = np.arange(max(0, j0), min(n, j1))
        seg[k] = 0.5 + 0.5 * np.cos(np.pi * (k - j0) / max(1, j1 - j0))
        d = np.maximum(d, seg)
    return 1 - depth * d


def _ambience(n, spans, rnd):
    """Set ambience under the music, (n, 2) at RMS ~0.1: `spans` = [(t0, t1, kind)], kind "interior" (still room air,
    120 Hz-1.5 kHz) or "outdoor" (open air, 200 Hz-3.5 kHz, slow gusts). Band-limited noise only, nothing above ~4 kHz
    (no hiss); 0.3 s crossfades at set changes. The reference beds are noise-like between words (spectral flatness
    0.54-0.60 in the pauses), which a clean synth bed alone is not (0.01)."""
    out = np.zeros((n, 2))
    t = np.arange(n) / SR
    for kind in ("interior", "outdoor"):
        m = np.zeros(n)
        for a, b, k in spans:
            if k != kind:
                continue
            i0, i1 = int(max(0.0, a) * SR), int(min(n / SR, b) * SR)
            if i1 <= i0:
                continue
            m[i0:i1] = 1.0
        if not m.any():
            continue
        f = int(0.3 * SR)
        m = np.convolve(m, np.ones(f) / f, "same")
        lo, hi = (120, 1500) if kind == "interior" else (200, 3500)
        x = np.stack([_band(rnd.normal(0, 1, n), lo, hi) for _ in range(2)], 1)
        x /= np.sqrt(np.mean(x ** 2)) + 1e-12
        if kind == "outdoor":
            x *= (1 + 0.35 * np.sin(2 * np.pi * t / 6.1) * np.sin(2 * np.pi * t / 2.3 + 1.0))[:, None]
        else:
            x *= (1 + 0.12 * np.sin(2 * np.pi * t / 7.3))[:, None]
        out += 0.1 * x * m[:, None]
    return out


BED_MIX = {"pad": 0.30, "pad_hi": 0.16, "pad_tilt": 1.1, "sub": 0.2, "sub_low": 0.1, "keys": 0.26, "amb": 0.4, "lp": 6500.0, "wall": 6500.0,
           "width": 0.45}
# tuned so the bed between words measures like the references' (gap spectrum shares and flatness in maxim-audio.md)


def synth_bed(total, closer=None, last_word=None, speech=(), seed=11, ride_db=1.5, loop=False, intro_db=-4.0, lowpass=None,
              ambience=None):
    """Stereo float (n, 2) cutscene bed of `total` s. `closer` = start of the closing line (lift chord there),
    `last_word` = end of the last word (home chord rings from there), `speech` = [(t0, t1)] spoken spans (shallow ride).
    The bed starts at t=0 (30 ms fade-in, intro_db below full rising over the first 2.5 s), and unless `loop` ends at
    digital zero after a fade over the tail (0.25-1.5 s). loop=True: the reverb overhang is wrapped into the start, no
    intro/outro shaping, so the file tiles seamlessly."""
    rnd = np.random.RandomState(seed)
    beat = 60.0 / BED_BPM
    bar = 4 * beat
    n = int(round(total * SR))
    over = int(4.0 * SR)
    mus = np.zeros((n + over, 2))
    wow = 0.0006 * np.sin(2 * np.pi * 0.27 * np.arange(n + over) / SR) + 0.0003 * np.sin(2 * np.pi * 0.71 * np.arange(n + over) / SR)

    def put(sig, t, gain=1.0, pan=0.0):
        i = int(round(t * SR))
        if i >= mus.shape[0] or i + sig.size <= 0:
            return
        if i < 0:
            sig, i = sig[-i:], 0
        j = min(mus.shape[0], i + sig.size)
        s = sig[:j - i] * gain
        mus[i:j, 0] += s * np.sqrt(0.5 * (1 - pan))
        mus[i:j, 1] += s * np.sqrt(0.5 * (1 + pan))

    lift = closer if (closer is not None and not loop and 0 < closer < total) else None
    home = last_word if (last_word is not None and not loop and lift is not None and lift < last_word < total) else None
    # chord timeline: the 4-bar loop until the lift, then lift until home, then home to the end
    segs, t, k = [], 0.0, 0
    end_grid = lift if lift is not None else total
    while t < end_grid - 0.05:
        segs.append((t, min(bar, end_grid - t), BED_CHORDS[k % 4], k)); t += bar; k += 1
    if lift is not None:
        segs.append((lift, (home if home is not None else total) - lift, BED_LIFT, -1))
        if home is not None:
            segs.append((home, total - home, BED_HOME, -2))
    for t0, d, (root, pad, tones), k in segs:
        if d <= 0.05:
            continue
        ring = 1.6 if k != -2 else 2.5  # notes overlap into the next chord (smooth changes)
        pw = wow[int(t0 * SR):]
        put(_pad2(pad, d + ring, rnd, attack=0.7 if t0 > 0 else 0.05, release=1.6, wow=pw), t0, BED_MIX["pad"])
        put(_pad2([m + 12 for m in pad[1:3]], d + ring, rnd, attack=0.9 if t0 > 0 else 0.05, release=1.6, wow=pw), t0, BED_MIX["pad_hi"], pan=0.2)
        put(_sub(root + 12 if root < 30 else root, d + 0.5, release=0.7), t0, BED_MIX["sub"])
        put(_sub(root, d + 0.5, release=0.7), t0, BED_MIX["sub_low"])
        if k >= 1 or k < 0:  # the figure enters from bar 2 (the refs' beds build over the first seconds)
            steps = [1.5, 2.5, 3.5] + ([4.5] if k % 2 == 1 else [])
            if k < 0:
                steps = [0.5, 1.5, 2.5] if k == -1 else [0.0, 1.0]
            for s in steps:
                tt = t0 + s * beat
                if tt >= t0 + d - 0.05 and k >= 0:
                    continue
                m = tones[rnd.randint(len(tones))]
                put(_keys(m, 2.6, rnd), tt + rnd.uniform(-0.01, 0.015), BED_MIX["keys"] * (0.85 + 0.3 * rnd.rand()), pan=rnd.uniform(-0.35, 0.35))
    mus = _reverb(mus, rnd, secs=2.8, mix=0.34)
    if ambience:
        mus += _ambience(n + over, ambience, rnd) * BED_MIX["amb"] * np.sqrt(np.mean(mus[:n] ** 2)) / 0.1
    mus = _lowpass(mus, lowpass or BED_MIX["lp"], order=2)
    mus = _lowpass(mus, BED_MIX["wall"], order=8)  # and a steep wall: the refs' beds have almost nothing above ~7 kHz
    if loop:  # fold the overhang (reverb + release past the end) onto the start: seamless tiling
        mus[:over] += mus[n:n + over]
    mus = mus[:n]
    mid, side = mus.mean(1, keepdims=True), (mus[:, :1] - mus[:, 1:]) / 2
    mus = np.concatenate([mid + BED_MIX["width"] * side, mid - BED_MIX["width"] * side], 1)  # refs: L/R corr 0.82-0.93
    pk = np.abs(mus).max()
    if pk > 0:
        mus = mus / pk * 0.6
    t = np.arange(n) / SR
    g = np.ones(n)
    if not loop:
        g *= 10 ** (intro_db * np.clip(1 - t / 2.5, 0, 1) / 20)
        fi = int(0.03 * SR)
        g[:fi] *= np.sin(np.linspace(0, np.pi / 2, fi)) ** 2
        tail = total - (last_word if last_word is not None else total - 1.0)
        fo = max(0.25, min(1.5, 0.8 * tail))
        g *= np.clip((total - t) / fo, 0, 1) ** 1.5
        if lift is not None:  # +1 dB under the closing line
            g *= 1 + (10 ** (1 / 20) - 1) * np.clip((t - lift + 0.4) / 0.8, 0, 1)
    g *= ride_gain(n, speech, ride_db)
    mus *= g[:, None]
    if not loop:
        mus[-1] = 0.0
    return np.clip(mus, -1, 1)


def bed_from_timeline(tl, seed=11, ride_db=1.5, loop=False, sets=None):
    """synth_bed() arguments from a timeline.json dict: closing line = last scene's first phrase, speech spans per phrase."""
    scs = tl.get("scenes") or []
    speech, closer, last = [], None, None
    for i, s in enumerate(scs):
        for j, p in enumerate(s.get("phrases") or []):
            a, b = s["start"] + p["start"], s["start"] + p["end"]
            speech.append((a, b))
            if i == len(scs) - 1 and j == 0:
                closer = a
            last = b
    amb = None
    if sets:  # per-scene ambience kind ("interior" / "outdoor" / None), aligned with the timeline's scenes
        amb = [(s["start"], s["start"] + s["dur"], k) for s, k in zip(scs, sets) if k]
        if amb:  # the last ambience runs to the end of the video
            amb[-1] = (amb[-1][0], float(tl["total"]) + 1.0, amb[-1][2])
    return synth_bed(float(tl["total"]), closer, last, speech, seed=seed, ride_db=ride_db, loop=loop, ambience=amb)


def write_wav(path, x):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    pcm = (np.clip(x, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    return path


def closing_start(pd):
    """(closing-line start, total) from a project's timeline.json: the last scene's start."""
    tl = json.loads((Path(pd) / "timeline.json").read_text())
    scs = tl.get("scenes") or []
    if not scs:
        raise ValueError("timeline has no scenes")
    return float(scs[-1]["start"]), float(tl["total"])


def main(argv=None):
    ap = argparse.ArgumentParser(description="original wistful cutscene sting (+ room tone) as a WAV")
    ap.add_argument("project", nargs="?", help="project dir with timeline.json; writes assets/sting.wav")
    ap.add_argument("--out")
    ap.add_argument("--total", type=float)
    ap.add_argument("--start", type=float, help="closing-line start (s)")
    ap.add_argument("--lead", type=float, default=0.0, help="shift the first note by this many seconds (negative = earlier)")
    ap.add_argument("--seed", type=int, default=7)
    a = ap.parse_args(argv)
    if a.project:
        st, tot = closing_start(a.project)
        start, total = (a.start if a.start is not None else st), (a.total or tot)
        out = a.out or str(Path(a.project) / "assets" / "sting.wav")
    else:
        if a.total is None or a.start is None or not a.out:
            ap.error("give a project dir, or --out --total --start")
        start, total, out = a.start, a.total, a.out
    x = synth_sting(total, max(0.0, start + a.lead), a.seed)
    p = write_wav(out, x)
    print(f"wrote {p} ({total:.2f}s, sting at {start + a.lead:.2f}s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
