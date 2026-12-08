#!/usr/bin/env python3
"""Synthesized sound effects for shorts (research §6c): original, deterministic, parameterized (numpy only).

Library: SOUNDS[name](rng, p) -> float32 mono at SR. Every call is deterministic in (name, variant, params);
repeats of the same sound in one track get different variants so they don't sound copied.

Track: render_track(spec, timeline, out_wav) places
  * scene-level  "sfx": [{"name": "boing", "cue": "Gerald" | "at": 1.2, "gain": 0.8, "variant": 2, "pitch": 3}]
    (cue = a timeline cue name or a spoken word of that scene; at = seconds from the scene start),
  * top-level    "sfx": [{"name", "at": <video seconds>}] or {"auto": true, "gain": 1, "bed": "room_tone", "bedGain": .3,
                         "punchline": "<word>" | false},
  * automatic events of rig2d / chat scenes (read from the built page: window.__sfxEvents()),
and follows the comedic timing rules: the transient (first sample >= 50% of peak) lands on the event frame,
one sound per event, a given whoosh at most twice (then a quieter swish), a 0.3-0.5 s dip in effects before the
punchline, and the track ends with the video (no tails past the cut).

CLI:  python engine/sfx.py <project>              -> <project>/audio/sfx.wav (+ a short analysis)
      python engine/sfx.py <project> --mux        -> also writes out/<name>.sfx.mp4 (final video + effects)
      python engine/sfx.py --demo <dir>           -> every sound as a wav + analysis table
"""
import hashlib
import json
import math
import sys
import wave
from pathlib import Path

import numpy as np

SR = 48000
TAU = 2 * math.pi


# ---------------------------------------------------------------- dsp helpers
def _n(d):
    return max(1, int(round(d * SR)))


def _t(n):
    return np.arange(n) / SR


def _blep(t, dt):
    """PolyBLEP residual (band-limits the discontinuities of naive saw/square: no aliasing fizz)."""
    r = np.zeros_like(t)
    a = t < dt
    x = t[a] / dt[a]
    r[a] = x + x - x * x - 1
    b = t > 1 - dt
    x = (t[b] - 1) / dt[b]
    r[b] = x * x + x + x + 1
    return r


def tone(freq, n=None, wave_="sine", phase=0.0):
    """Oscillator with a per-sample frequency array (or a constant with n). saw/square are polyBLEP band-limited."""
    f = np.full(n, float(freq)) if np.isscalar(freq) else np.asarray(freq, float)
    ph = phase + np.cumsum(f) / SR
    if wave_ == "sine":
        return np.sin(TAU * ph)
    dt = np.clip(np.abs(f) / SR, 1e-6, 0.45)
    t = ph % 1.0
    if wave_ == "square":
        return np.where(t < 0.5, 1.0, -1.0) + _blep(t, dt) - _blep((t + 0.5) % 1.0, dt)
    if wave_ == "saw":
        return 2 * t - 1 - _blep(t, dt)
    if wave_ == "tri":
        return 2 * np.abs(2 * t - 1) - 1
    raise ValueError(wave_)


def sweep(f0, f1, n, curve="exp"):
    u = np.linspace(0, 1, n)
    return f0 * (f1 / f0) ** u if curve == "exp" else f0 + (f1 - f0) * u


def env_ad(n, a=0.005, d=None, curve=4.0):
    """Attack (linear) then exponential-ish decay to 0 at the end."""
    na = min(n, _n(a)) if a > 0 else 0
    e = np.ones(n)
    if na:
        e[:na] = np.linspace(0, 1, na)
    nd = n - na
    if nd > 0:
        u = np.linspace(0, 1, nd)
        e[na:] = (1 - u) ** curve if d is None else np.exp(-u * nd / SR / d) * (1 - u)
    return e


def hump(n, peak=0.5, sharp=1.0):
    """Smooth 0 -> 1 -> 0 with the maximum at `peak` (fraction)."""
    u = np.linspace(0, 1, n)
    a = np.where(u < peak, u / max(peak, 1e-6), (1 - u) / max(1 - peak, 1e-6))
    return np.sin(a * math.pi / 2) ** (2 * sharp)


def svf(x, fc, q=0.7, mode="bp"):
    """Trapezoidal (TPT) state-variable filter, stable at any cutoff; fc may be an array (sweeps)."""
    fc = np.full(len(x), float(fc)) if np.isscalar(fc) else np.asarray(fc, float)
    g = np.tan(np.pi * np.clip(fc, 20, SR * 0.45) / SR)
    k = 1.0 / max(q, 0.3)
    a1 = 1 / (1 + g * (g + k))
    a2 = g * a1
    a3 = g * a2
    ic1 = ic2 = 0.0
    y = np.empty(len(x))
    m = {"lp": 0, "bp": 1, "hp": 2}[mode]
    for i in range(len(x)):
        v0 = x[i]
        v3 = v0 - ic2
        v1 = a1[i] * ic1 + a2[i] * v3
        v2 = ic2 + a2[i] * ic1 + a3[i] * v3
        ic1 = 2 * v1 - ic1
        ic2 = 2 * v2 - ic2
        y[i] = v2 if m == 0 else (v1 if m == 1 else v0 - k * v1 - v2)
    return y


def fft_filter(x, lo=None, hi=None, tilt=0.0, order=2):
    """Static band filter in the frequency domain (fast for long beds; circular, so a looped segment stays seamless).
    order: Butterworth-like magnitude order (2 = 12 dB/oct, 4 = 24 dB/oct ...). tilt: dB/octave above 1 kHz."""
    X = np.fft.rfft(x)
    fr = np.fft.rfftfreq(len(x), 1 / SR)
    g = np.ones_like(fr)
    if lo:
        g *= 1 / np.sqrt(1 + (lo / np.maximum(fr, 1e-3)) ** (2 * order))
    if hi:
        g *= 1 / np.sqrt(1 + (fr / hi) ** (2 * order))
    if tilt:
        g *= 10 ** (tilt * np.log2(np.maximum(fr, 20) / 1000) / 20)
    return np.fft.irfft(X * g, len(x))


def onepole_lp(x, fc):
    a = math.exp(-TAU * fc / SR)
    y = np.empty_like(x)
    s = 0.0
    for i in range(len(x)):
        s = (1 - a) * x[i] + a * s
        y[i] = s
    return y


def noise(rng, n, color="white"):
    w = rng.standard_normal(n)
    if color == "white":
        return w
    if color == "brown":
        b = np.cumsum(w)
        b -= np.convolve(b, np.ones(2001) / 2001, mode="same")  # remove drift
        return b / (np.max(np.abs(b)) + 1e-9)
    if color == "pink":
        return fft_filter(w, tilt=-3.0) * 2
    raise ValueError(color)


def norm(x, peak=0.9):
    m = np.max(np.abs(x)) + 1e-12
    return x * (peak / m)


def place(dst, src, i0):
    if i0 >= len(dst) or i0 + len(src) <= 0:
        return
    a = max(0, -i0)
    b = min(len(src), len(dst) - i0)
    dst[i0 + a:i0 + b] += src[a:b]


def click(n_total, at=0, amp=1.0, rng=None):
    x = np.zeros(n_total)
    k = min(n_total, _n(0.0015))
    seg = (rng.standard_normal(k) if rng is not None else np.ones(k)) * np.linspace(1, 0, k) * amp
    seg[:3] *= np.array([0.3, 0.6, 0.85])[:len(seg[:3])]  # no single-sample step
    place(x, seg, at)
    return x


def place_wrap(dst, src, i0):
    """Add src into a circular buffer (loop-safe placement for seamless segments)."""
    n = len(dst)
    idx = (np.arange(len(src)) + i0) % n
    np.add.at(dst, idx, src)


def loopify(a, L):
    """Seamless period-L segment from a render of length >= L + X: the overshoot is equal-power cross-faded into the
    start, so tiling the result has no seam (sample L-1 runs straight into sample 0)."""
    X = min(len(a) - L, L // 2)
    out = a[:L].copy()
    if X > 0:
        u = np.linspace(0, math.pi / 2, X, endpoint=False)
        out[:X] = a[:X] * np.sin(u) + a[L:L + X] * np.cos(u)
    return out


def rms_norm(x, level=0.05):
    r = float(np.sqrt(np.mean(x ** 2))) + 1e-12
    return x * (level / r)


def periodic_lfo(n, rng, rates=(0.17, 0.41, 0.9), depth=1.0):
    """Smooth random modulation whose components complete whole cycles in n samples (circular)."""
    L = n / SR
    u = np.arange(n) / n
    out = np.zeros(n)
    for r in rates:
        k = max(1, int(round(r * L)))
        out += np.sin(TAU * k * u + rng.uniform(0, TAU)) / len(rates)
    return out * depth


def formant_gain(fr, formants):
    """Vocal-tract-ish magnitude response: sum of resonances [(F, bandwidth, amp)]."""
    g = np.zeros_like(fr)
    for F, bw, a in formants:
        g += a / np.sqrt(1 + ((fr - F) / (bw / 2)) ** 2)
    return g


FORMANTS = {"a": [(750, 130, 1.0), (1180, 150, 0.6), (2550, 200, 0.25)], "e": [(500, 110, 1.0), (1800, 160, 0.55), (2600, 200, 0.3)],
          "i": [(300, 90, 1.0), (2250, 180, 0.4), (3000, 220, 0.25)], "o": [(480, 100, 1.0), (850, 120, 0.6), (2450, 200, 0.15)],
          "u": [(330, 90, 1.0), (750, 120, 0.4), (2300, 200, 0.1)], "ae": [(660, 120, 1.0), (1700, 160, 0.55), (2400, 200, 0.25)]}


def voice_filter(src, vowel, scale=1.0):
    """Static formant filter (FFT) of a whole signal — cheap 'voice' colour for crowd sounds."""
    X = np.fft.rfft(src)
    fr = np.fft.rfftfreq(len(src), 1 / SR)
    g = formant_gain(fr, [(F * scale, bw * scale, a) for F, bw, a in FORMANTS[vowel]])
    return np.fft.irfft(X * g, len(src))


def fm_bell(f, n, ratio=2.76, index=2.5, decay=0.3, idecay=None):
    """FM bell/chime partial: carrier f, modulator f*ratio, modulation index decaying faster than the amplitude."""
    t = _t(n)
    idx = index * np.exp(-t / (idecay or decay * 0.35))
    return np.sin(TAU * f * t + idx * np.sin(TAU * f * ratio * t)) * np.exp(-t / decay)


def retro(x, hi=9500.0, bits=12):
    """PS2/handheld flavour without harshness: a steep ~22 kHz-rate band limit, light 12-bit stepping only where the
    sound is loud (quiet tails stay smooth), the stepping's own fizz filtered off again, a touch of warmth."""
    pk = float(np.max(np.abs(x))) + 1e-12
    y = fft_filter(x / pk, hi=hi, order=6)
    q = 2 ** (bits - 1)
    yq = np.round(y * q) / q
    lvl = np.sqrt(np.convolve(y ** 2, np.ones(240) / 240, mode="same"))
    w = np.clip((lvl - 0.03) / 0.07, 0, 1)
    y = w * yq + (1 - w) * y
    y = fft_filter(np.tanh(1.15 * y) / math.tanh(1.15), lo=25, hi=hi * 1.05, order=6)
    return y * (pk / (float(np.max(np.abs(y))) + 1e-12))


# ---------------------------------------------------------------- the sounds
# p: params dict — common keys: dur (s), pitch (semitones), bright (0..1), and the variant rng.
def _P(p, k, d):
    v = p.get(k, d)
    return d if v is None else v


def _semi(p):
    return 2 ** (float(_P(p, "pitch", 0)) / 12)


def s_whoosh(rng, p):
    d = _P(p, "dur", 0.34) * rng.uniform(0.85, 1.15)
    n = _n(d)
    pk = rng.uniform(0.5, 0.68)
    top = rng.uniform(1700, 2600) * _semi(p)
    u = np.linspace(0, 1, n)
    fc = 280 + (top - 280) * np.where(u < pk, (u / pk) ** 1.3, ((1 - u) / (1 - pk)) ** 0.8 * 0.75 + 0.25 * (1 - u))
    x = svf(noise(rng, n), fc, q=3.2) + 0.3 * svf(noise(rng, n), fc * 2.1, q=4.0) + 0.08 * noise(rng, n)
    x = svf(x, 3800, 0.7, "lp")
    return norm(x * hump(n, pk, 1.3), 0.8)


def s_swish_small(rng, p):
    d = _P(p, "dur", 0.16) * rng.uniform(0.85, 1.15)
    n = _n(d)
    fc = sweep(1400 * _semi(p), rng.uniform(4200, 5600), n)
    return norm(svf(svf(noise(rng, n), fc, q=1.8), 6500, 0.7, "lp") * hump(n, 0.6, 1.2), 0.6)


def s_zip(rng, p):
    d = _P(p, "dur", 0.18)
    n = _n(d)
    f = sweep(rng.uniform(260, 340) * _semi(p), rng.uniform(1700, 2200), n)
    x = tone(f, wave_="saw") * 0.6 + svf(noise(rng, n), f * 3, q=3) * 0.5
    return norm(svf(x, 4000, 0.7, "lp") * env_ad(n, 0.01, None, 1.5), 0.6)


def _step(rng, bright, amp=1.0):
    n = _n(0.09)
    nz = svf(noise(rng, n), rng.uniform(500, 800) + 2600 * bright, q=0.7, mode="lp") * env_ad(n, 0.001, None, 6)
    th = tone(sweep(rng.uniform(95, 120), 55, n)) * env_ad(n, 0.002, None, 5) * (0.9 - 0.4 * bright)
    return (nz * (0.7 + bright) + th + click(n, 0, 0.25 * bright, rng)) * amp


def s_footstep_soft(rng, p):
    return norm(_step(rng, 0.05), 0.45)


def s_footstep_hard(rng, p):
    return norm(_step(rng, 0.7), 0.7)


def s_run_patter(rng, p):
    d = _P(p, "dur", 0.8)
    out = np.zeros(_n(d) + _n(0.1))
    t = 0.0
    k = 0
    while t < d:
        place(out, _step(rng, 0.25, 0.75 + 0.25 * (k % 2)), _n(t))
        t += rng.uniform(0.105, 0.13)
        k += 1
    return norm(out, 0.55)


def s_jump(rng, p):
    n = _n(0.16)
    f = sweep(220 * _semi(p) * rng.uniform(0.95, 1.05), 700, n)
    x = svf(tone(f, wave_="square"), 2500, 0.7, "lp")
    return norm(x * env_ad(n, 0.004, None, 1.6), 0.45)


def s_land(rng, p):
    n = _n(0.2)
    x = tone(sweep(85, 42, n)) * env_ad(n, 0.002, None, 3) + svf(noise(rng, n), 350, 0.7, "lp") * env_ad(n, 0.001, None, 8) * 1.5
    return norm(x, 0.75)


def s_pop(rng, p):
    n = _n(0.06)
    f = sweep(rng.uniform(760, 880) * _semi(p), 190, n)
    x = tone(f) * env_ad(n, 0.0015, None, 2.2) + click(n, 0, 0.15, rng)
    return norm(x, 0.7)


def s_thud(rng, p):
    n = _n(0.22)
    x = tone(sweep(rng.uniform(80, 95), 48, n)) * env_ad(n, 0.002, None, 2.5)
    x += svf(noise(rng, n), 420, 0.8, "lp") * env_ad(n, 0.001, None, 9) * 2.2
    x = np.tanh(1.6 * x)
    return norm(x, 0.95)


def s_punch(rng, p):
    n = _n(0.24)
    body = tone(sweep(rng.uniform(90, 110), 45, n)) * env_ad(n, 0.001, None, 3)
    crack = svf(noise(rng, n), rng.uniform(1400, 2200), 1.0) * env_ad(n, 0.0005, None, 14) * 3
    x = np.tanh(2.2 * (body + crack)) + click(n, 0, 0.6, rng)
    return norm(x, 0.95)


def s_slap(rng, p):
    n = _n(0.14)
    x = svf(noise(rng, n), 2600 * rng.uniform(0.9, 1.15), 0.7, "hp") * env_ad(n, 0.0005, None, 10)
    x2 = np.zeros(n)
    place(x2, svf(noise(rng, n // 2), 3200, 0.8, "hp") * env_ad(n // 2, 0.0005, None, 12) * 0.5, _n(0.009))
    return norm(svf(x + x2, 7500, 0.7, "lp") + 0.3 * svf(noise(rng, n), 900, 1.0) * env_ad(n, 0.001, None, 9), 0.85)


def s_crash(rng, p):
    d = _P(p, "dur", 1.3)
    n = _n(d)
    x = fft_filter(noise(rng, n), lo=700, hi=9000) * env_ad(n, 0.002, 0.28)
    for f in (523, 1170, 1840, 2630, 3710, 4980):
        x += 0.18 * tone(f * rng.uniform(0.96, 1.04), n) * env_ad(n, 0.002, rng.uniform(0.15, 0.5))
    x += tone(sweep(110, 55, n)) * env_ad(n, 0.002, 0.08) * 0.9
    return norm(np.tanh(1.3 * x), 0.9)


def s_splat(rng, p):
    n = _n(0.3)
    fc = sweep(3200, 280, n)
    wob = 1 + 0.6 * np.sin(TAU * np.cumsum(sweep(40, 14, n)) / SR)
    x = svf(noise(rng, n), fc, 2.2) * wob * env_ad(n, 0.002, None, 2.5) + tone(sweep(140, 70, n)) * env_ad(n, 0.002, None, 6) * 0.6
    return norm(x, 0.8)


def s_boing(rng, p):
    d = _P(p, "dur", 0.48)
    n = _n(d)
    u = np.linspace(0, 1, n)
    base = rng.uniform(165, 195) * _semi(p)
    f = base * (1 + 0.8 * u) * (1 + 0.12 * np.sin(TAU * 13 * u * d) * (1 - u))
    x = tone(f) + 0.25 * tone(f * 2.01)
    return norm(x * env_ad(n, 0.003, None, 1.4), 0.75)


def s_bonk(rng, p):
    n = _n(0.16)
    f0 = rng.uniform(720, 880) * _semi(p)
    x = tone(sweep(f0, f0 * 0.93, n)) * env_ad(n, 0.0007, 0.055) + 0.6 * tone(f0 * 2.44, n) * env_ad(n, 0.0007, 0.03)
    x += 0.45 * tone(f0 * 0.5, n) * env_ad(n, 0.001, 0.07) + click(n, 0, 0.5, rng)
    return norm(x, 0.85)


def s_record_scratch(rng, p):
    d = _P(p, "dur", 0.42)
    n = _n(d)
    u = np.linspace(0, 1, n)
    rate = np.sin(math.pi * np.clip(u * 1.9, 0, 1)) - 0.8 * np.sin(math.pi * np.clip(u * 1.9 - 0.9, 0, 1))
    fc = 350 + 2200 * np.abs(rate)
    x = svf(noise(rng, n), fc, 3.0) * (0.3 + np.abs(rate)) + 0.4 * tone(120 + 900 * np.abs(rate), wave_="saw") * np.abs(rate)
    return norm(svf(x, 5000, 0.7, "lp") * hump(n, 0.15, 0.3), 0.8)


def _whistle(rng, f0, f1, d):
    n = _n(d)
    u = np.linspace(0, 1, n)
    f = (f0 + (f1 - f0) * (u ** 0.85)) * (1 + 0.012 * np.sin(TAU * 6.2 * u * d))
    x = tone(f) + 0.06 * tone(f * 2) + 0.08 * svf(noise(rng, n), f, 6)
    return norm(x * hump(n, 0.12, 0.25) * env_ad(n, 0.0, None, 0.4), 0.6)


def s_slide_whistle_up(rng, p):
    s = _semi(p)
    return _whistle(rng, 480 * s, rng.uniform(1700, 1900) * s, _P(p, "dur", 0.62))


def s_slide_whistle_down(rng, p):
    s = _semi(p)
    return _whistle(rng, rng.uniform(1700, 1900) * s, 420 * s, _P(p, "dur", 0.62))


def s_sad_trombone(rng, p):
    s = _semi(p)
    notes = [(233.1, 0.36), (220.0, 0.36), (207.7, 0.36), (196.0, 1.05)]
    out = np.zeros(_n(sum(d for _, d in notes) + 0.1))
    t = 0.0
    for i, (f, d) in enumerate(notes):
        n = _n(d)
        u = np.linspace(0, 1, n)
        vib = 1 + (0.018 * np.sin(TAU * 5.5 * u * d) * u if i == 3 else 0)
        fr = f * s * vib * (1 - 0.01 * u)
        x = tone(fr, wave_="saw")
        wah = 380 + 1500 * np.sin(math.pi * np.clip(u * (1.6 if i < 3 else 0.7), 0, 1))
        x = svf(x, wah, 1.4, "lp") * env_ad(n, 0.03, None, 0.6 if i < 3 else 1.2)
        place(out, x, _n(t))
        t += d
    return norm(out, 0.7)


def s_rimshot(rng, p):
    out = np.zeros(_n(1.25))

    def drum(f, dec):
        n = _n(0.35)
        return tone(sweep(f * 1.4, f, n)) * env_ad(n, 0.001, dec) + svf(noise(rng, n), 1800, 0.8) * env_ad(n, 0.001, 0.04) * 0.6

    place(out, drum(170, 0.12), 0)
    place(out, drum(118, 0.14), _n(0.17))
    n = _n(0.85)
    cym = fft_filter(noise(rng, n), lo=6000) * env_ad(n, 0.001, 0.25) * 0.8
    snare = (svf(noise(rng, n), 2500, 0.6, "hp") * 0.9 + tone(190, n) * 0.5) * env_ad(n, 0.001, 0.07)
    place(out, cym + snare, _n(0.38))
    return norm(out, 0.85)


def s_deep_boom(rng, p):
    d = _P(p, "dur", 1.5)
    n = _n(d)
    x = tone(sweep(82, 30, n)) * env_ad(n, 0.004, 0.45)
    x += svf(noise(rng, n), 180, 0.7, "lp") * env_ad(n, 0.001, 0.05) * 2
    return norm(np.tanh(2.8 * x), 0.95)


def s_glitch(rng, p):
    d = _P(p, "dur", 0.36)
    n = _n(d)
    src = tone(sweep(rng.uniform(300, 900), rng.uniform(1500, 3000), n), wave_="square") * 0.5 + noise(rng, n) * 0.3
    out = np.zeros(n)
    i = 0
    while i < n:
        L = _n(rng.uniform(0.018, 0.05))
        j = int(rng.integers(0, max(1, n - L)))
        chunk = src[j:j + L].copy()
        hold = int(rng.choice([1, 4, 8, 16]))
        chunk = np.repeat(chunk[::hold], hold)[:len(chunk)]
        chunk = np.round(chunk * 6) / 6  # bit crush
        if rng.random() < 0.25:
            chunk *= 0
        place(out, chunk, i)
        i += L
    return norm(out * env_ad(n, 0.002, None, 0.3), 0.6)


def s_cricket(rng, p):
    d = _P(p, "dur", 1.8)
    out = np.zeros(_n(d) + _n(0.2))
    t = 0.12
    f = rng.uniform(4300, 4800)
    while t < d:
        for k in range(2):
            n = _n(0.075)
            am = np.clip(np.sin(TAU * 40 * _t(n)), 0, 1) ** 2
            place(out, tone(f, n) * am * env_ad(n, 0.003, None, 0.6), _n(t + k * 0.11))
        t += rng.uniform(0.55, 0.75)
    return norm(out, 0.35)


def s_tada(rng, p):
    s = _semi(p)
    out = np.zeros(_n(1.2))
    notes = [523.25, 659.25, 783.99, 1046.5]
    for i, f in enumerate(notes):
        n = _n(1.1 - i * 0.06)
        x = sum(a * tone(f * s * h, n) for h, a in ((1, 1), (2, 0.35), (3, 0.18), (4, 0.08)))
        place(out, x * env_ad(n, 0.004, 0.35 if i < 3 else 0.6) * (0.7 if i < 3 else 1), _n(i * 0.07))
    return norm(out, 0.75)


def _blip(f0, f1, d, harm=0.2):
    n = _n(d)
    f = sweep(f0, f1, n)
    return (tone(f) + harm * tone(f * 3)) * env_ad(n, 0.003, None, 2)


def s_blip_send(rng, p):
    s = _semi(p)
    out = np.zeros(_n(0.16))
    place(out, _blip(700 * s, 880 * s, 0.05), 0)
    place(out, _blip(1100 * s, 1320 * s, 0.08), _n(0.055))
    return norm(out, 0.55)


def s_blip_receive(rng, p):
    s = _semi(p)
    out = np.zeros(_n(0.32))
    for i, f in enumerate((1046.5 * s, 784.0 * s)):
        n = _n(0.25)
        x = (tone(f, n) + 0.3 * tone(f * 4.0, n) * env_ad(n, 0.001, 0.02)) * env_ad(n, 0.002, 0.07)
        place(out, x, _n(i * 0.07))
    return norm(out, 0.55)


def s_typing_tick(rng, p):
    n = _n(0.03)
    x = svf(noise(rng, n), rng.uniform(2500, 4200), 2.0) * env_ad(n, 0.0003, None, 10) + click(n, 0, 0.3, rng)
    return norm(x, 0.35)


def s_typing(rng, p):
    d = _P(p, "dur", 1.0)
    out = np.zeros(_n(d) + _n(0.05))
    t = 0.0
    while t < d:
        place(out, s_typing_tick(rng, {}) * rng.uniform(0.6, 1.0), _n(t))
        t += rng.uniform(0.06, 0.13) + (0.18 if rng.random() < 0.08 else 0)
    return norm(out, 0.35)


def s_notification_ding(rng, p):
    n = _n(0.75)
    f = 1320 * _semi(p)
    x = tone(f, n) * env_ad(n, 0.002, 0.22) + 0.3 * tone(f * 2.76, n) * env_ad(n, 0.002, 0.08) + 0.15 * tone(f * 5.4, n) * env_ad(n, 0.001, 0.03)
    return norm(x, 0.6)


def s_buzzer_wrong(rng, p):
    n = _n(0.55)
    k = _semi(p)
    x = tone(148 * k, n, "saw") + tone(153.5 * k, n, "saw") + 0.5 * tone(74 * k, n, "square")
    x = svf(x, 1600, 0.7, "lp")
    e = np.ones(n)
    e[:_n(0.005)] = np.linspace(0, 1, _n(0.005))
    e[-_n(0.04):] = np.linspace(1, 0, _n(0.04))
    return norm(np.tanh(1.5 * x) * e, 0.6)


def s_ding_right(rng, p):
    s = _semi(p)
    out = np.zeros(_n(0.8))
    for i, f in enumerate((1568 * s, 2093 * s)):
        n = _n(0.65)
        place(out, (tone(f, n) + 0.2 * tone(f * 2.0, n)) * env_ad(n, 0.002, 0.18), _n(i * 0.09))
    return norm(out, 0.6)


def s_camera_shutter(rng, p):
    out = np.zeros(_n(0.2))
    for i, at in enumerate((0, 0.065)):
        n = _n(0.04)
        place(out, svf(noise(rng, n), 3800 - 1200 * i, 1.2) * env_ad(n, 0.0005, None, 7), _n(at))
    n = _n(0.06)
    place(out, svf(noise(rng, n), 900, 2) * hump(n, 0.5) * 0.25, _n(0.012))
    return norm(out, 0.6)


def s_counter_tick(rng, p):
    n = _n(0.02)
    return norm(tone(2000 * _semi(p), n) * env_ad(n, 0.0005, None, 4), 0.35)


def s_room_tone(rng, p):
    d = _P(p, "dur", 4.0)
    n = _n(d)
    # low rumble only: the old 2-6 kHz layer read as hiss between words once the master gain lifted it
    x = fft_filter(noise(rng, n), lo=40, hi=220) * 1.0 + 0.03 * tone(60, n)
    return norm(x, 0.08)


def s_rain(rng, p):
    """Rain without the white-noise wash: sparse tonal droplet plinks over a soft sub-700 Hz patter (no hiss band)."""
    d = _P(p, "dur", 4.0)
    n = _n(d)
    x = fft_filter(noise(rng, n), lo=120, hi=650) * 0.18
    k = int(d * 38)
    for i in rng.integers(0, max(1, n - _n(0.03)), k):
        m = _n(rng.uniform(0.008, 0.022))
        f = rng.uniform(1400, 3800)
        place(x, tone(sweep(f, f * 0.82, m)) * env_ad(m, 0.0006, None, 5) * rng.uniform(0.15, 0.6), int(i))
    x = fft_filter(x, hi=4500)
    return norm(x, 0.22)


def s_wind(rng, p):
    d = _P(p, "dur", 4.0)
    n = _n(d)
    u = _t(n)
    fc = 500 + 300 * np.sin(TAU * 0.23 * u + rng.uniform(0, 6)) + 120 * np.sin(TAU * 0.61 * u)
    x = svf(noise(rng, n), fc, 1.4) * (0.6 + 0.4 * np.sin(TAU * 0.17 * u + rng.uniform(0, 6)))
    return norm(fft_filter(x, hi=1100), 0.22)  # keep it a low whoosh, never hiss


def s_clock_tick(rng, p):
    d = _P(p, "dur", 4.0)
    out = np.zeros(_n(d) + _n(0.1))
    for k in range(int(d)):
        n = _n(0.05)
        f = 2100 if k % 2 == 0 else 1650
        place(out, tone(f, n) * env_ad(n, 0.0005, 0.008) + click(n, 0, 0.2, rng), _n(k + 0.02))
    return norm(out, 0.4)


VOWELS = [(730, 1090), (530, 1840), (270, 2290), (570, 840), (440, 1020), (300, 870), (660, 1700)]


def _walla_grain(rng, m):
    """One distant syllable: a voiced saw at a speaking pitch through two vowel formants (tonal, no noise)."""
    f0 = rng.uniform(105, 235)
    f = sweep(f0 * rng.uniform(1.0, 1.12), f0 * rng.uniform(0.86, 1.0), m)
    f1, f2 = VOWELS[int(rng.integers(0, len(VOWELS)))]
    src = tone(f, wave_="saw")
    return (svf(src, f1, 5) + 0.5 * svf(src, f2, 6)) * hump(m, rng.uniform(0.3, 0.6), 0.8)


def s_crowd_murmur(rng, p):
    """Walla: sparse, overlapping distant syllables from a few talkers, low-passed. Replaces three bands of
    AM white noise, which was the broadband 'static' under the town shorts."""
    d = _P(p, "dur", 4.0)
    n = _n(d)
    x = np.zeros(n)
    bank = [_walla_grain(rng, _n(rng.uniform(0.08, 0.2))) for _ in range(18)]  # reused grains keep long beds cheap
    t = 0.0
    while t < d:
        g = bank[int(rng.integers(0, len(bank)))] * rng.uniform(0.25, 1.0)
        place(x, g, _n(t))
        t += rng.uniform(0.05, 0.22)  # ~7 syllables/s across the talkers
    x = fft_filter(x, lo=140, hi=1800)
    return norm(x, 0.2)


def s_snore(rng, p):
    d = _P(p, "dur", 3.2)
    n = _n(d)
    u = _t(n)
    cyc = 3.2
    ph = (u % cyc) / cyc
    breath = np.where(ph < 0.45, np.sin(math.pi * ph / 0.45), 0.35 * np.sin(math.pi * np.clip((ph - 0.5) / 0.45, 0, 1)))
    buzz = 0.55 + 0.45 * np.sign(np.sin(TAU * 32 * u)) * (ph < 0.45)
    x = svf(noise(rng, n), 380, 1.2, "lp") * breath * buzz
    return norm(x, 0.45)


def s_gasp(rng, p):
    n = _n(0.3)
    x = svf(noise(rng, n), 820, 3) + 0.7 * svf(noise(rng, n), 1250, 3) + 0.3 * svf(noise(rng, n), 2600, 4)
    return norm(x * hump(n, 0.7, 0.8), 0.4)


# --- world sounds (scene3d): surfaces, door, car pass-by, splash, gull-style squawk (all synthesized, original)
def _surface_step(rng, surf):
    n = _n(0.14 if surf == "grass" else 0.09)
    if surf == "wood":
        x = tone(sweep(rng.uniform(170, 210), 120, n)) * env_ad(n, 0.001, 0.025) + svf(noise(rng, n), 700, 2.5) * env_ad(n, 0.0005, None, 9) * 0.8
    elif surf == "tile":
        x = svf(noise(rng, n), rng.uniform(2200, 2900), 2.2) * env_ad(n, 0.0015, None, 12) * 1.3 + tone(sweep(110, 70, n)) * env_ad(n, 0.001, None, 8) * 0.4
    elif surf == "stone":
        x = svf(noise(rng, n), rng.uniform(1100, 1500), 1.2) * env_ad(n, 0.0015, None, 7) + svf(noise(rng, n), 2800, 2) * env_ad(n, 0.004, None, 5) * 0.25
    elif surf == "asphalt":
        x = svf(noise(rng, n), rng.uniform(900, 1300), 0.9) * env_ad(n, 0.002, None, 5) * 0.8 + tone(sweep(90, 55, n)) * env_ad(n, 0.001, None, 7) * 0.35
    else:  # grass: a soft crunch of tiny crackles
        x = np.zeros(n)
        for i in rng.integers(0, int(n * 0.7), 18):
            place(x, svf(noise(rng, 240), 2200, 1.5) * hump(240, 0.2, 0.6) * rng.uniform(0.3, 1), int(i))  # soft crackle, no step
        x = x * env_ad(n, 0.004, None, 2) + svf(noise(rng, n), 400, 0.7, "lp") * env_ad(n, 0.002, None, 6) * 0.6
    return x


def s_footstep_wood(rng, p):
    return norm(_surface_step(rng, "wood"), 0.5)


def s_footstep_tile(rng, p):
    return norm(_surface_step(rng, "tile"), 0.45)


def s_footstep_stone(rng, p):
    return norm(_surface_step(rng, "stone"), 0.5)


def s_footstep_asphalt(rng, p):
    return norm(_surface_step(rng, "asphalt"), 0.45)


def s_footstep_grass(rng, p):
    return norm(_surface_step(rng, "grass"), 0.4)


def s_door(rng, p):
    """Creak, then the latch and the wooden thump of the door closing (the thump is the aligned transient)."""
    out = np.zeros(_n(0.75))
    n = _n(0.38)
    u = np.linspace(0, 1, n)
    f = 330 + 120 * np.sin(TAU * 2.3 * u + rng.uniform(0, 3)) + 50 * rng.standard_normal(n).cumsum() / np.sqrt(n)
    creak = svf(tone(np.abs(f), wave_="saw") * (0.5 + 0.5 * np.abs(np.sin(TAU * 31 * u))), 1400, 3) * hump(n, 0.5, 0.5) * 0.35
    place(out, creak, 0)
    m = _n(0.3)
    thump = tone(sweep(120, 70, m)) * env_ad(m, 0.001, 0.06) + svf(noise(rng, m), 500, 1.5) * env_ad(m, 0.0005, None, 10) * 0.9
    place(out, thump, _n(0.4))
    place(out, svf(noise(rng, _n(0.02)), 3500, 3) * env_ad(_n(0.02), 0.0003, None, 6) * 0.4, _n(0.415))
    return norm(out, 0.7)


def s_car_pass(rng, p):
    """Engine + tyre roar with a Doppler drop; loudest at `peak` s after the start (aligned by its start)."""
    d = float(_P(p, "dur", 1.8))
    n = _n(d)
    tt = _t(n)
    pk = float(_P(p, "peak", min(0.45, d * 0.4)))
    v = rng.uniform(0.9, 1.15)
    dop = 1 + 0.11 * v * -np.tanh((tt - pk) * 3.5)
    f0 = rng.uniform(62, 78) * dop
    eng = tone(f0, wave_="saw") + 0.5 * tone(f0 * 2.01, wave_="saw") + 0.25 * tone(f0 * 3.02, wave_="square")
    eng = svf(eng, 900, 0.8, "lp")
    roar = fft_filter(noise(rng, n), lo=200, hi=2500)
    amp = 1 / (1 + ((tt - pk) * 4.0) ** 2)
    x = (eng * 0.6 + roar * 0.8) * amp
    x[:_n(0.05)] *= np.linspace(0, 1, _n(0.05))
    return norm(x * env_ad(n, 0.0, None, 0.6), 0.6)


def s_splash(rng, p):
    n = _n(0.9)
    body = svf(noise(rng, n), sweep(2500, 500, n), 1.2) * env_ad(n, 0.002, 0.12) + tone(sweep(160, 60, n)) * env_ad(n, 0.002, 0.05) * 0.6
    drops = np.zeros(n)
    for i in rng.integers(_n(0.05), n - 2000, 26):
        m = _n(0.025)
        f = rng.uniform(1200, 3800)
        place(drops, tone(sweep(f, f * 1.6, m)) * env_ad(m, 0.001, None, 3) * rng.uniform(0.15, 0.5) * (1 - i / n), int(i))
    return norm(body + drops, 0.75)


def s_squawk(rng, p):
    """A gull-style call: two or three nasal, falling cries (harmonic saw through vocal-ish formants)."""
    calls = int(_P(p, "calls", rng.integers(2, 4)))
    out = np.zeros(_n(0.2 + calls * 0.3))
    s = _semi(p)
    for k in range(calls):
        d = rng.uniform(0.17, 0.26)
        n = _n(d)
        u = np.linspace(0, 1, n)
        f = (rng.uniform(820, 980) + 520 * np.sin(np.pi * np.clip(u * 1.6, 0, 1)) - 300 * u) * s
        rough = 1 + 0.35 * np.sign(np.sin(TAU * 58 * u * d))
        x = tone(f, wave_="saw") * rough
        x = svf(x, 1500, 4) + 0.7 * svf(x, 2900, 5) + 0.2 * svf(x, 4200, 4)
        place(out, x * hump(n, 0.25, 0.6), _n(k * rng.uniform(0.24, 0.32)))
    return norm(out, 0.6)


# --- game HUD / hustle-parody / town sounds (all synthesized here, original melodies and timbres)
def _note(f, d, wave_="square", a=0.003, dec=None, curve=2.0, lp=5000):
    n = _n(d)
    x = tone(f, n, wave_) if wave_ != "sine" else tone(f, n)
    if wave_ != "sine":
        x = fft_filter(x, hi=lp, order=3)
    return x * env_ad(n, a, dec, curve)


def _seq(notes, total, **kw):
    """notes: [(t, freq, dur, amp)] -> one buffer."""
    out = np.zeros(_n(total))
    for t, f, d, a in notes:
        place(out, _note(f, d, **kw) * a, _n(t))
    return out


def s_menu_move(rng, p):
    s = _semi(p)
    return norm(_seq([(0, 990 * s, 0.035, 1.0)], 0.05, lp=4500, dec=None, curve=1.5), 0.45)


def s_menu_select(rng, p):
    s = _semi(p)
    return norm(_seq([(0, 784 * s, 0.05, 0.8), (0.05, 1175 * s, 0.09, 1.0)], 0.16, lp=5000), 0.5)


def s_menu_back(rng, p):
    s = _semi(p)
    return norm(_seq([(0, 880 * s, 0.05, 1.0), (0.05, 587 * s, 0.08, 0.8)], 0.15, lp=4000), 0.45)


def s_mission_card(rng, p):
    """Mission start stinger: low hit + minor brass-ish stab, then our own four-note pulse motif (A E D G)."""
    s = _semi(p)
    out = np.zeros(_n(1.7))
    n = _n(1.0)
    hit = tone(sweep(110, 42, n, "exp")) * env_ad(n, 0.002, 0.25)
    place(out, np.tanh(2.0 * hit) * 0.9, 0)
    m = _n(0.9)
    stab = sum(tone(f * s * k, m, "saw") for f in (110.0, 164.8, 220.0, 261.6) for k in (0.997, 1.003))
    stab = svf(stab, sweep(2600, 500, m), 0.8, "lp") * env_ad(m, 0.006, 0.28) * 0.18
    place(out, stab, 0)
    mot = _seq([(0.0, 440 * s, 0.11, 0.8), (0.11, 659.3 * s, 0.11, 0.8), (0.22, 587.3 * s, 0.11, 0.8), (0.33, 784 * s, 0.6, 1.0)],
               1.0, lp=4200, dec=0.35, curve=1.0)
    place(out, mot * 0.35, _n(0.18))
    return norm(out, 0.8)


def s_objective_ding(rng, p):
    s = _semi(p)
    out = np.zeros(_n(0.9))
    for i, f in enumerate((1318.5 * s, 1975.5 * s)):
        n = _n(0.75)
        place(out, fm_bell(f, n, ratio=1.4, index=1.2, decay=0.22), _n(i * 0.08))
    return norm(fft_filter(out, hi=9000, order=3), 0.55)


def s_money_tick(rng, p):
    n = _n(0.03)
    f = 2600 * _semi(p)
    return norm(fm_bell(f, n, ratio=2.3, index=1.0, decay=0.008) + 0.3 * tone(f / 2, n) * env_ad(n, 0.0005, 0.006), 0.35)


def s_money_count(rng, p):
    """A counter running up: ticks speeding up and rising for `dur` seconds (placed by its start)."""
    d = float(_P(p, "dur", 1.0))
    out = np.zeros(_n(d) + _n(0.05))
    t, k = 0.0, 0
    while t < d:
        u = t / max(d, 1e-3)
        place(out, s_money_tick(rng, {"pitch": 4 * u + (k % 2) * 0.5}) * (0.7 + 0.3 * u), _n(t))
        t += 0.075 - 0.04 * u
        k += 1
    return norm(out, 0.4)


def s_cash_register(rng, p):
    """Mechanical clunk, drawer rattle, then a bright two-partial bell 'ching'."""
    out = np.zeros(_n(1.1))
    n = _n(0.08)
    place(out, (tone(sweep(180, 90, n)) * env_ad(n, 0.001, 0.02) + svf(noise(rng, n), 1200, 1.5) * env_ad(n, 0.001, None, 8) * 0.5), 0)
    m = _n(0.25)
    place(out, svf(noise(rng, m), sweep(900, 1600, m), 3) * hump(m, 0.4) * 0.25, _n(0.04))
    b = _n(0.9)
    f = 2349 * _semi(p)
    bell = fm_bell(f, b, 1.0, 0.0, 0.35) + 0.5 * fm_bell(f * 1.5, b, 1.0, 0.0, 0.25) + 0.25 * fm_bell(f * 2.76, b, 1.0, 0.0, 0.08)
    place(out, bell * 0.8, _n(0.09))
    return norm(fft_filter(out, lo=60, hi=10000, order=3), 0.7)


def _coin(rng, f):
    n = _n(rng.uniform(0.08, 0.16))
    return sum(a * tone(f * r, n) * env_ad(n, 0.0008, dk) for r, a, dk in ((1, 1, 0.05), (2.31, 0.5, 0.03), (3.93, 0.3, 0.015)))


def s_coin_shower(rng, p):
    d = float(_P(p, "dur", 1.4))
    out = np.zeros(_n(d) + _n(0.2))
    t = 0.0
    while t < d:
        u = t / d
        place(out, _coin(rng, rng.uniform(2200, 4200) * _semi(p)) * rng.uniform(0.3, 1.0) * (1 - 0.7 * u), _n(t))
        t += rng.uniform(0.012, 0.05) * (1 + 2 * u)
    return norm(fft_filter(out, hi=9500, order=3), 0.55)


def s_level_up(rng, p):
    """Rising arpeggio riser into a shimmering major chord."""
    s = _semi(p)
    notes = [523.3, 659.3, 784.0, 1046.5, 1318.5]
    seq = [(i * 0.06, f * s, 0.09, 0.7 + 0.06 * i) for i, f in enumerate(notes)]
    out = _seq(seq, 1.2, lp=6000, dec=None, curve=1.2)
    n = _n(0.85)
    trem = 0.75 + 0.25 * np.sin(TAU * 11 * _t(n))
    chord = sum(_note(f * s, 0.85, "square", 0.005, 0.3, lp=3500) for f in (1046.5, 1318.5, 1568.0)) * trem * 0.35
    place(out, chord, _n(0.3))
    return norm(out, 0.6)


def s_bar_fill(rng, p):
    s = _semi(p)
    n = _n(0.3)
    x = fft_filter(tone(sweep(400 * s, 1400 * s, n), wave_="square"), hi=4000, order=3) * (0.6 + 0.4 * (np.sin(TAU * 30 * _t(n)) > 0))
    return norm(x * env_ad(n, 0.004, None, 0.8), 0.4)


def s_fail_buzzer(rng, p):
    k = _semi(p)
    out = np.zeros(_n(0.7))
    for at, d in ((0, 0.2), (0.27, 0.38)):
        n = _n(d)
        x = tone(110 * k, n, "square") + tone(116.5 * k, n, "square") + 0.6 * tone(55 * k, n, "saw")
        e = np.ones(n)
        e[:_n(0.006)] = np.linspace(0, 1, _n(0.006))
        e[-_n(0.03):] = np.linspace(1, 0, _n(0.03))
        place(out, fft_filter(x, hi=1600, order=3) * e, _n(at))
    return norm(np.tanh(1.3 * out), 0.45)


def s_loading_hum(rng, p):
    """Console 'loading' drone: soft low hum with a slow filter swirl (loopable)."""
    n = _n(_P(p, "dur", 4.0))
    L = n / SR
    f0 = round(55 * L) / L
    lfo = periodic_lfo(n, rng, (0.25, 0.5))
    x = tone(f0, n) + 0.35 * tone(2 * f0, n) + 0.12 * tone(3 * f0, n)
    pad = sum(tone(round(f * L) / L, n) for f in (220.0, 330.0, 440.0)) * (0.12 + 0.06 * lfo)
    return norm(x * (0.85 + 0.15 * lfo) + pad, 0.25)


def s_save_chime(rng, p):
    s = _semi(p)
    out = np.zeros(_n(1.0))
    for i, f in enumerate((659.3, 880.0, 1108.7)):
        n = _n(0.8)
        place(out, fm_bell(f * s, n, ratio=2.0, index=0.8, decay=0.25), _n(i * 0.09))
    return norm(out, 0.5)


def s_text_blip(rng, p):
    n = _n(0.032)
    f = 520 * _semi(p)
    return norm(fft_filter(tone(f, n, "square"), hi=3500, order=3) * env_ad(n, 0.002, None, 1.2), 0.35)


def s_text_blips(rng, p):
    """Dialogue text printing: a blip every ~2 letters at the speaker's pitch (placed by its start)."""
    d = float(_P(p, "dur", 1.0))
    base = float(_P(p, "pitch", 0))
    out = np.zeros(_n(d) + _n(0.06))
    t = 0.0
    while t < d:
        if rng.random() > 0.12:
            place(out, s_text_blip(rng, {"pitch": base + rng.choice([0, 0, 2, -1, 3])}) * rng.uniform(0.75, 1.0), _n(t))
        t += rng.uniform(0.055, 0.075)
    return norm(out, 0.35)


def s_pause_whoosh(rng, p):
    n = _n(0.4)
    fc = sweep(2400, 260, n)
    x = svf(noise(rng, n), fc, 2.5) * 0.6 + 0.5 * tone(sweep(700 * _semi(p), 160, n))
    x = fft_filter(x, hi=4000, order=3)
    return norm(x * env_ad(n, 0.004, None, 1.6), 0.5)


def s_impact_boom(rng, p):
    """Big low meme-style thud (original): fast pitch-dropped sine with saturation so phones hear its harmonics."""
    d = float(_P(p, "dur", 1.1))
    n = _n(d)
    t = _t(n)
    f = (48 + 90 * np.exp(-t / 0.035)) * _semi(p)
    body = tone(f) * np.exp(-t / 0.42)
    x = np.tanh(3.0 * body) * 0.9
    m = _n(0.012)
    place(x, svf(noise(rng, m), 1800, 1) * env_ad(m, 0.0008, None, 4) * 0.25, 0)
    return norm(fft_filter(x, lo=28, hi=6000, order=3), 0.95)


def s_air_blast(rng, p):
    """Party-horn style blast (original): two reedy saw voices a minor third apart, formant-shaped, scooped attack."""
    d = float(_P(p, "dur", 0.9))
    n = _n(d)
    t = _t(n)
    scoop = 2 ** ((-1.2 * np.exp(-t / 0.03) - 0.6 * np.clip((t - d + 0.12) / 0.12, 0, 1)) / 12)
    s = _semi(p)
    x = sum(tone(f * s * scoop * dt, wave_="saw") for f in (415.3, 493.9) for dt in (0.996, 1.004))
    x = svf(x, 1250, 2) + 0.6 * svf(x, 2600, 3) + 0.2 * x
    e = np.ones(n)
    e[:_n(0.008)] = np.linspace(0, 1, _n(0.008))
    e[-_n(0.07):] = np.linspace(1, 0, _n(0.07))
    return norm(fft_filter(np.tanh(1.8 * x / 4) * e, lo=150, hi=7000, order=3), 0.6)


def s_slowmo_whoosh(rng, p):
    """Slow-motion drop: a whoosh and a tone sinking in pitch (placed by its start)."""
    d = float(_P(p, "dur", 1.3))
    n = _n(d)
    fc = sweep(2200, 180, n)
    x = svf(noise(rng, n), fc, 2.0) * 0.5 + 0.6 * tone(sweep(330 * _semi(p), 55, n), wave_="saw") * 0.4
    x = fft_filter(x, hi=3500, order=3) + 0.5 * tone(sweep(90, 35, n))
    return norm(x * hump(n, 0.2, 0.6), 0.6)


def s_phone_buzz(rng, p):
    out = np.zeros(_n(0.9))
    for at in (0, 0.48):
        n = _n(0.34)
        f = 165 + 4 * np.sin(TAU * 9 * _t(n))
        x = tone(f, wave_="saw") * (0.8 + 0.2 * (rng.random(n) > 0.5))
        place(out, fft_filter(x, lo=90, hi=1100, order=3) * env_ad(n, 0.01, None, 0.3), _n(at))
    return norm(out, 0.5)


def s_treadmill(rng, p):
    """Running machine (loopable): belt rumble, faint motor whine, alternating footfalls."""
    n = _n(_P(p, "dur", 4.0))
    L = n / SR
    x = fft_filter(noise(rng, n), lo=40, hi=260, order=3) * 0.5
    x += 0.04 * tone(round(1900 * L) / L, n)
    steps = max(2, int(round(2.8 * L)))
    for k in range(steps):
        m = _n(0.09)
        st = tone(sweep(110, 60, m)) * env_ad(m, 0.002, None, 5) + svf(noise(rng, m), 600, 1) * env_ad(m, 0.002, None, 8) * 0.4
        place_wrap(x, st * (1.0 if k % 2 else 0.8), int(k * n / steps))
    return norm(x, 0.4)


def s_weights_clank(rng, p):
    out = np.zeros(_n(0.6))
    for i, at in enumerate((0, 0.03)):
        n = _n(0.45)
        f0 = rng.uniform(380, 460) * _semi(p)
        x = sum(a * tone(f0 * r, n) * env_ad(n, 0.0008, dk) for r, a, dk in ((1, 1, 0.12), (2.32, 0.6, 0.07), (3.87, 0.4, 0.04), (5.1, 0.25, 0.02)))
        x += tone(sweep(110, 60, n)) * env_ad(n, 0.001, 0.05) * 0.8
        place(out, x * (1 if i == 0 else 0.6), _n(at))
    return norm(fft_filter(out, hi=8000, order=3), 0.75)


def _engine(rng, fire, n):
    """Engine voice from a firing-rate curve: pulse train through a tracking low-pass, plus intake rumble."""
    x = tone(fire, wave_="saw") + 0.6 * tone(fire * 0.5, wave_="square") + 0.3 * tone(fire * 2.0, wave_="saw")
    x = svf(x, np.clip(fire * 6, 200, 2200), 0.9, "lp")
    rum = fft_filter(noise(rng, n), lo=60, hi=500, order=3)
    return x + 0.4 * rum * (0.6 + 0.4 * np.sin(TAU * np.cumsum(fire) / SR))


def s_car_idle(rng, p):
    n = _n(_P(p, "dur", 2.0))
    L = n / SR
    fire = np.full(n, round(31 * L) / L)
    return norm(_engine(rng, fire, n), 0.35)


def s_car_rev(rng, p):
    """Idle blip up to a rev and back (placed by its start)."""
    d = float(_P(p, "dur", 1.6))
    n = _n(d)
    u = np.linspace(0, 1, n)
    fire = 30 + 95 * np.sin(np.pi * np.clip(u / 0.55, 0, 1)) ** 1.5 * (u < 0.55) + (u >= 0.55) * (30 + 95 * np.exp(-(u - 0.55) * 9))
    x = _engine(rng, fire, n) * (0.5 + 0.5 * (fire - 30) / 95)
    x[:_n(0.03)] *= np.linspace(0, 1, _n(0.03))
    return norm(x * env_ad(n, 0.0, None, 0.3), 0.6)


def s_door_slam(rng, p):
    out = np.zeros(_n(0.6))
    n = _n(0.5)
    body = tone(sweep(95, 52, n)) * env_ad(n, 0.001, 0.09) + svf(noise(rng, n), 450, 1.0, "lp") * env_ad(n, 0.001, None, 9) * 1.4
    place(out, np.tanh(1.8 * body), 0)
    m = _n(0.025)
    place(out, svf(noise(rng, m), 3000, 2.5) * env_ad(m, 0.001, None, 6) * 0.35, _n(0.004))
    r = _n(0.2)
    place(out, svf(noise(rng, r), 1700, 6) * np.abs(np.sin(TAU * 38 * _t(r))) * env_ad(r, 0.01, None, 3) * 0.12, _n(0.05))
    return norm(fft_filter(out, hi=7000, order=3), 0.9)


def _crowd(rng, d, voices, vowels, f0r, shape, rate=None, breath=0.15):
    """Synthesized group vocal: each voice is a voiced saw (+ a little breath) through a vowel's formants, with its own
    envelope `shape(rng, n)`; `rate` adds 'ha' pulses. Static FFT formants keep it fast; the sum is low-passed."""
    n = _n(d)
    out = np.zeros(n)
    t = _t(n)
    for k in range(voices):
        f0 = rng.uniform(*f0r[k % len(f0r)])
        f = f0 * (1 + 0.03 * np.sin(TAU * rng.uniform(4, 6) * t + rng.uniform(0, 6))) * (1 + rng.uniform(-0.12, 0.15) * t / d)
        src = tone(f, wave_="saw") + breath * noise(rng, n)
        env = shape(rng, n)
        if rate:
            r = rng.uniform(*rate)
            ph = (t * r + rng.uniform(0, 1)) % 1.0
            env = env * np.exp(-ph * 7) * (1 - np.exp(-ph * 120))
        out += voice_filter(src * env, vowels[k % len(vowels)], rng.uniform(0.92, 1.12)) * rng.uniform(0.5, 1.0)
    return fft_filter(out, lo=120, hi=3800, order=4)


def s_crowd_gasp(rng, p):
    def sh(rng, n):
        o = _n(rng.uniform(0.0, 0.08))
        e = np.zeros(n)
        m = n - o
        e[o:] = hump(m, rng.uniform(0.15, 0.3), 0.7)
        return e
    x = _crowd(rng, 0.9, 10, ["a", "o", "ae"], [(110, 160), (190, 280)], sh, breath=1.2)
    return norm(x, 0.5)


def s_crowd_cheer(rng, p):
    d = float(_P(p, "dur", 2.2))

    def sh(rng, n):
        a = _n(rng.uniform(0.05, 0.25))
        e = np.ones(n)
        e[:a] = np.linspace(0, 1, a)
        return e * env_ad(n, 0, None, 0.5)
    x = _crowd(rng, d, 14, ["ae", "o", "e", "a"], [(110, 170), (200, 320)], sh, breath=0.3)
    n = len(x)
    claps = np.zeros(n)
    tt = 0.05
    while tt < d * 0.9:
        m = _n(0.012)
        place(claps, svf(noise(rng, m), rng.uniform(1100, 2200), 1.2) * env_ad(m, 0.001, None, 5) * rng.uniform(0.3, 1), _n(tt))
        tt += rng.uniform(0.01, 0.05)
    x = norm(x, 1) + 0.35 * fft_filter(claps, hi=5000, order=3) * env_ad(n, 0, None, 0.6)
    return norm(x, 0.55)


def s_crowd_laugh(rng, p):
    d = float(_P(p, "dur", 2.0))

    def sh(rng, n):
        o = _n(rng.uniform(0, 0.15))
        e = np.zeros(n)
        e[o:] = env_ad(n - o, 0.03, None, 0.9)
        return e
    x = _crowd(rng, d, 10, ["a", "ae", "a", "e"], [(120, 170), (210, 330)], sh, rate=(4.2, 5.8), breath=0.5)
    return norm(x, 0.55)


def s_alarm_clock(rng, p):
    """Digital alarm: bursts of four beeps (placed by its start)."""
    d = float(_P(p, "dur", 2.0))
    out = np.zeros(_n(d) + _n(0.1))
    t = 0.0
    f = 2050 * _semi(p)
    while t < d:
        for k in range(4):
            place(out, _note(f, 0.07, "square", 0.002, None, 0.15, lp=6000), _n(t + k * 0.12))
        t += 0.95
    return norm(out, 0.45)


def s_cash_counter(rng, p):
    """Bill-counting machine: motor whir + a fast flutter of paper flicks (placed by its start)."""
    d = float(_P(p, "dur", 1.4))
    n = _n(d)
    whir = fft_filter(tone(140, n, "saw"), hi=700, order=3) * 0.25
    out = whir.copy()
    t = 0.04
    while t < d - 0.05:
        m = _n(0.008)
        place(out, svf(noise(rng, m), rng.uniform(2200, 3800), 1.5) * env_ad(m, 0.001, None, 4) * rng.uniform(0.5, 1), _n(t))
        t += 1 / rng.uniform(24, 32)
    e = np.ones(n)
    e[:_n(0.04)] = np.linspace(0, 1, _n(0.04))
    e[-_n(0.08):] = np.linspace(1, 0, _n(0.08))
    return norm(fft_filter(out, hi=7000, order=3) * e, 0.5)


def s_paper_flutter(rng, p):
    """Bills thrown in the air: a swish then fluttering paper flaps (placed by its start)."""
    d = float(_P(p, "dur", 1.1))
    n = _n(d)
    out = svf(noise(rng, n), sweep(800, 2400, n), 1.5) * hump(n, 0.1, 0.6) * 0.4
    t = 0.05
    while t < d * 0.95:
        m = _n(rng.uniform(0.015, 0.03))
        place(out, svf(noise(rng, m), rng.uniform(1200, 2600), 2) * hump(m, 0.3) * rng.uniform(0.2, 0.7) * (1 - t / d), _n(t))
        t += rng.uniform(0.03, 0.08)
    return norm(fft_filter(out, hi=5500, order=3), 0.45)


def s_clasp(rng, p):
    """Handshake: a soft palm clasp and a small pat."""
    out = np.zeros(_n(0.3))
    for at, a in ((0, 1.0), (0.13, 0.45)):
        n = _n(0.08)
        x = svf(noise(rng, n), 1100, 0.8) * env_ad(n, 0.0015, None, 8) + tone(sweep(170, 110, n)) * env_ad(n, 0.002, None, 6) * 0.6
        place(out, x * a, _n(at))
    return norm(fft_filter(out, hi=5000, order=3), 0.55)


def s_mic_drop(rng, p):
    """Mic hits the floor: knock, the PA's low thump, one small bounce."""
    out = np.zeros(_n(1.1))
    n = _n(0.05)
    place(out, svf(noise(rng, n), 1500, 1.5) * env_ad(n, 0.001, None, 6) * 0.6 + tone(sweep(260, 140, n)) * env_ad(n, 0.001, None, 4) * 0.5, 0)
    m = _n(1.0)
    place(out, np.tanh(2.2 * tone(sweep(75, 40, m)) * env_ad(m, 0.003, 0.32)) * 0.9, _n(0.004))
    place(out, svf(noise(rng, n), 1400, 1.5) * env_ad(n, 0.001, None, 6) * 0.2, _n(0.24))
    return norm(fft_filter(out, lo=30, hi=6000, order=3), 0.9)


def s_gleam(rng, p):
    """Flex 'shine': a bright bell glint sliding up with a soft shimmer."""
    n = _n(0.55)
    f = sweep(2000, 3200, n) * _semi(p)
    x = tone(f) * env_ad(n, 0.004, 0.16) + 0.4 * tone(f * 1.5) * env_ad(n, 0.004, 0.09)
    x *= 0.8 + 0.2 * np.sin(TAU * 16 * _t(n))
    return norm(fft_filter(x, hi=8000, order=3), 0.4)


SOUNDS = {k[2:]: v for k, v in globals().items() if k.startswith("s_") and callable(v)}
ALIASES = {"step": "footstep_soft", "footstep": "footstep_soft", "steps": "run_patter", "hit": "punch", "smack": "slap",
           "drop": "thud", "fall": "thud", "spring": "boing", "scratch": "record_scratch", "whistle_up": "slide_whistle_up",
           "whistle_down": "slide_whistle_down", "fail": "sad_trombone", "trombone": "sad_trombone", "ba_dum_tss": "rimshot",
           "boom": "deep_boom", "dramatic": "deep_boom", "crickets": "cricket", "silence": "cricket", "success": "tada",
           "send": "blip_send", "receive": "blip_receive", "message": "blip_receive", "typing_tick": "typing_tick",
           "keyboard": "typing", "ding": "notification_ding", "notification": "notification_ding", "wrong": "buzzer_wrong",
           "buzzer": "buzzer_wrong", "correct": "ding_right", "right": "ding_right", "shutter": "camera_shutter",
           "photo": "camera_shutter", "tick": "counter_tick", "clock": "clock_tick", "room": "room_tone", "ambience": "room_tone",
           "crowd": "crowd_murmur", "swoosh": "whoosh", "swish": "swish_small", "woosh": "whoosh", "poof": "pop", "bubble": "pop",
           "airhorn": "air_blast", "horn": "air_blast", "big_boom": "impact_boom", "meme_boom": "impact_boom", "register": "cash_register",
           "cha_ching": "cash_register", "coins": "coin_shower", "levelup": "level_up", "mission": "mission_card", "objective": "objective_ding",
           "save": "save_chime", "pause": "pause_whoosh", "slowmo": "slowmo_whoosh", "slow_mo": "slowmo_whoosh", "vibrate": "phone_buzz",
           "alarm": "alarm_clock", "money_counter": "cash_counter", "handshake": "clasp", "slam": "door_slam", "cheer": "crowd_cheer",
           "laugh": "crowd_laugh", "engine": "car_idle", "rev": "car_rev", "flex": "gleam", "shine": "gleam", "bills": "paper_flutter",
           "dialogue": "text_blips", "blips": "text_blips", "menu": "menu_move", "select": "menu_select", "back": "menu_back",
           "loading": "loading_hum", "clank": "weights_clank", "weights": "weights_clank", "counter": "money_count"}
BEDS = {"room_tone", "rain", "wind", "crowd_murmur", "clock_tick", "snore", "cricket"}
# ambience beds rendered as a seamless loop segment, tiled to length, RMS-levelled very low and ducked under speech
LOOP_BEDS = {"room_tone", "rain", "wind", "crowd_murmur", "loading_hum", "treadmill", "car_idle"}
BED_LEVEL = 0.035  # RMS of a bed at gain 1 (-29 dBFS); scene3d's crowd (0.22) lands near -42 dBFS before the master
ALIGN_START = BEDS | LOOP_BEDS | {"car_pass", "typing", "run_patter", "money_count", "text_blips", "slowmo_whoosh", "car_rev",
                                  "alarm_clock", "cash_counter", "paper_flutter", "crowd_cheer", "crowd_laugh", "crowd_gasp", "save_chime"}  # placed by their start
# scene3d event kinds -> sounds (window.__sfxEvents from 46*-scene3d: {t, name, gain, kind, surface?, dur?})
KIND_MAP = {"vehicle": "car_pass", "door": "door", "splash": "splash", "water": "splash", "gull": "squawk", "squawk": "squawk"}
# HUD items (scene3d visual "hud": [{kind, cue|at, ...}]) -> (sound, gain)
HUD_MAP = {"mission": ("mission_card", 0.6), "objective": ("objective_ding", 0.5), "money": ("money_count", 0.45),
           "bar": ("bar_fill", 0.4), "dialogue": ("text_blips", 0.3), "loading": ("loading_hum", 0.6), "location": ("menu_select", 0.4),
           "pause": ("pause_whoosh", 0.5), "complete": ("level_up", 0.55), "passed": ("level_up", 0.55), "level_up": ("level_up", 0.55),
           "fail": ("fail_buzzer", 0.5), "failed": ("fail_buzzer", 0.5), "save": ("save_chime", 0.45), "menu": ("menu_move", 0.4),
           "xp": ("bar_fill", 0.4), "notification": ("phone_buzz", 0.4)}
# verbs in scene "actions" -> (sound, gain); sounds in ALIGN_START take the action's dur
VERB_MAP = {"flex": ("gleam", 0.45), "lift": ("weights_clank", 0.55), "type": ("typing", 0.35), "count_money": ("cash_counter", 0.45),
            "throw_money": ("paper_flutter", 0.5), "make_it_rain": ("paper_flutter", 0.5), "handshake": ("clasp", 0.55),
            "drive": ("car_rev", 0.45), "mic_drop": ("mic_drop", 0.75), "slam": ("door_slam", 0.65), "alarm": ("alarm_clock", 0.4),
            "freeze_frame": ("record_scratch", 0.65), "freeze": ("record_scratch", 0.65), "record_scratch": ("record_scratch", 0.65),
            "treadmill": ("treadmill", 0.8), "run_treadmill": ("treadmill", 0.8), "slowmo": ("slowmo_whoosh", 0.55),
            "slow_mo": ("slowmo_whoosh", 0.55), "airhorn": ("air_blast", 0.5), "boom": ("impact_boom", 0.7), "phone_buzz": ("phone_buzz", 0.4),
            "camera": ("camera_shutter", 0.5), "photo": ("camera_shutter", 0.5)}


def map_world(e):
    """Name for a world event: footsteps follow the surface, kinds map to their dedicated sounds."""
    k, nm = e.get("kind"), e.get("name", "")
    if k == "footstep" and e.get("surface") in ("wood", "tile", "stone", "asphalt", "grass"):
        return "footstep_" + e["surface"]
    if k == "bird" and nm in ("swish_small", "whoosh"):
        return "squawk"
    if k == "hud":
        h = str(e.get("hud") or nm).replace("hud_", "")
        return HUD_MAP[h][0] if h in HUD_MAP else nm
    if k in ("action", "verb"):
        v = str(e.get("do") or nm)
        return VERB_MAP[v][0] if v in VERB_MAP else (nm if canon(nm) and nm != v else "")   # a gesture with no sound of its own (nod, point, ...) is silent
    return KIND_MAP.get(k, nm)


def canon(name):
    n = str(name or "").strip().lower().replace("-", "_").replace(" ", "_")
    return n if n in SOUNDS else ALIASES.get(n)


_CACHE = {}


def _clean(x, hi):
    """Guard on every one-shot: steep low-pass (no broadband fizz), sub-25 Hz/DC removed. Zero-padded so the circular
    FFT never wraps a tail in front of the transient."""
    pad = 2048
    y = fft_filter(np.concatenate([np.zeros(pad), x, np.zeros(pad)]), lo=25, hi=hi, order=4)
    return y[pad:pad + len(x)]


def synth(name, variant=0, **params):
    """Deterministic render of one sound: same (name, variant, params) -> same samples.
    params: dur, pitch, ...; segn (loop beds: seamless period in samples); _style ('retro')."""
    nm = canon(name)
    if not nm:
        raise KeyError(f"unknown sound {name!r}")
    key = json.dumps([nm, int(variant), {k: params[k] for k in sorted(params)}], default=str)
    if key not in _CACHE:
        seed = int(hashlib.sha1(key.encode()).hexdigest()[:8], 16)
        params = dict(params)
        style = params.pop("_style", None)
        segn = params.pop("segn", None)
        if "pitch" not in params and int(variant) and nm not in LOOP_BEDS:  # tonal sounds: variants slightly detuned
            params["pitch"] = float(np.random.default_rng(seed ^ 0x5F5).uniform(-0.6, 0.6))
        rng = np.random.default_rng(seed)
        if segn:  # seamless loop segment: render a little long, fold the overshoot into the start, level by RMS
            segn = int(segn)
            params["dur"] = (segn + _n(0.3)) / SR
            x = SOUNDS[nm](rng, params).astype(np.float64)
            if len(x) < segn + _n(0.3):
                x = np.pad(x, (0, segn + _n(0.3) - len(x)))
            x = fft_filter(x, lo=30, hi=7000 if style == "retro" else 9000, order=4)
            x = rms_norm(loopify(x, segn), BED_LEVEL)
            x -= x.mean()
        else:
            x = SOUNDS[nm](rng, params).astype(np.float64)
            pk0 = float(np.max(np.abs(x))) + 1e-12
            x = _clean(x, 12000.0)
            x *= min(1.0, pk0 / (float(np.max(np.abs(x))) + 1e-12), 0.95 / (float(np.max(np.abs(x))) + 1e-12))  # no filter overshoot
            if style == "retro":
                x = retro(x)
            x[:_n(0.0005)] *= np.linspace(0, 1, _n(0.0005))  # de-click edges
            x[-_n(0.003):] *= np.linspace(1, 0, _n(0.003))
        _CACHE[key] = x.astype(np.float32)
    return _CACHE[key]


def transient(x):
    """Index of the first sample at >= 50% of the peak (aligned to the event frame)."""
    a = np.abs(x)
    return int(np.argmax(a >= 0.5 * a.max())) if len(a) else 0


# ---------------------------------------------------------------- the track
def _words(tl):
    out = []
    for c in tl.get("captions") or []:
        for w in c.get("words") or []:
            out.append((w.get("s", c["start"]), _tok(w.get("w", ""))))
    return out


def _tok(s):
    return "".join(ch for ch in str(s).lower() if ch.isalnum() or ch == "'").strip("'")


def _resolve(ev, sc_tl, words):
    """Video time of a scene sfx entry (cue name, spoken word, or seconds from the scene start)."""
    s0, s1 = sc_tl["start"], sc_tl["start"] + sc_tl["dur"]
    if isinstance(ev.get("at"), (int, float)):
        return s0 + float(ev["at"])
    cue = ev.get("cue") or ev.get("on") or ev.get("word")
    if cue is None:
        return s0
    cues = sc_tl.get("cues") or {}
    if cue in cues:
        return s0 + cues[cue] + float(ev.get("offset", 0))
    toks = [_tok(x) for x in str(cue).split() if _tok(x)]
    for i, (t, w) in enumerate(words):
        if s0 - 0.05 <= t <= s1 and toks and w == toks[0] and all(i + k < len(words) and words[i + k][1] == tk for k, tk in enumerate(toks)):
            return t + float(ev.get("offset", 0))
    return None


def page_events(pd):
    """Automatic rig2d/chat events from the built page (empty when the page has none or no browser is available)."""
    html = Path(pd) / "render" / "index.html"
    if not html.exists():
        return []
    try:
        from playwright.sync_api import sync_playwright
    except Exception:
        return []
    plan = {}
    try:
        plan = json.loads((Path(pd) / "render" / "plan.json").read_text())
    except Exception:
        pass
    w, h = int(plan.get("w", 1080)), int(plan.get("h", 1920))
    with sync_playwright() as p:
        try:
            b = p.chromium.launch(channel="chrome")
        except Exception:
            b = p.chromium.launch()
        try:
            pg = b.new_page(viewport={"width": w, "height": h})
            pg.goto(html.resolve().as_uri())
            pg.wait_for_function("window.__ready===true", timeout=90000)
            return pg.evaluate("window.__sfxEvents ? window.__sfxEvents() : []") or []
        finally:
            b.close()


def _punch_time(spec, tl, cfg):
    """The punchline: top-level sfx.punchline (word) / a scene's "punchline": "<word>", else the last phrase."""
    pl = cfg.get("punchline", True) if isinstance(cfg, dict) else True
    if pl is False:
        return None
    words = _words(tl)
    for i, sc in enumerate(spec.get("scenes", [])):
        w = sc.get("punchline")
        if w and i < len(tl["scenes"]):
            t = _resolve({"cue": w}, tl["scenes"][i], words)
            if t is not None:
                return t
    if isinstance(pl, str):
        for sct in tl["scenes"]:
            t = _resolve({"cue": pl}, sct, words)
            if t is not None:
                return t
    last = [(sct["start"] + ph["start"]) for sct in tl["scenes"] for ph in sct.get("phrases", [])]
    return last[-1] if last else None


def _num(v, d=None):
    try:
        return float(v)
    except (TypeError, ValueError):
        return d


def _who_pitch(who):
    """Stable per-character pitch offset (semitones) for dialogue blips."""
    if not who:
        return 0.0
    return float(int(hashlib.sha1(str(who).lower().encode()).hexdigest()[:4], 16) % 11 - 5)


def spec_events(spec, tl, words, skip_hud=(), skip_verbs=()):
    """Auto events read from the spec itself: HUD items (scene visual/shot "hud") and verbs in scene/shot "actions".
    Defensive: unknown kinds/verbs, missing cues or odd fields are skipped silently."""
    out = []
    for i, sc in enumerate(spec.get("scenes", [])):
        if i >= len(tl["scenes"]) or not isinstance(sc, dict):
            continue
        st = tl["scenes"][i]
        v = sc.get("visual") if isinstance(sc.get("visual"), dict) else {}
        shots = [s for s in (v.get("shots") or []) if isinstance(s, dict)]

        def when(item, parent=None):
            if not isinstance(item, dict):
                return st["start"]
            if _num(item.get("at")) is not None:
                return st["start"] + float(item["at"])
            if _num(item.get("t")) is not None:
                return st["start"] + float(item["t"])
            c = item.get("cue")
            if c is not None:
                return _resolve({"cue": c, "offset": item.get("offset", 0)}, st, words)
            return when(parent) if parent is not None else st["start"]

        def dur_of(item, d):
            x = item.get("dur") if isinstance(item, dict) else None
            if x == "loop":
                return float(st["dur"])
            return _num(x, d)

        def add(t, name, gain, params=None, item=None):
            if t is None or not (st["start"] - 0.05 <= t <= st["start"] + st["dur"] + 0.05):
                return
            g = _num((item or {}).get("gain"), gain) if isinstance(item, dict) else gain
            out.append({"t": t, "name": name, "gain": g, "params": params or {}, "src": "auto", "kind": "spec", "scene": i})

        # HUD
        if i not in skip_hud:
            huds = []
            for src, parent in [(v.get("hud"), None), (sc.get("hud"), None)] + [(s.get("hud"), s) for s in shots]:
                for h in (src if isinstance(src, list) else [src] if isinstance(src, dict) else []):
                    if isinstance(h, dict):
                        huds.append((h, parent))
            for h, parent in huds:
                kind = str(h.get("kind") or h.get("type") or "").lower()
                if h.get("sfx") is False or kind not in HUD_MAP and not isinstance(h.get("sfx"), str):
                    continue
                t = when(h, parent)
                if isinstance(h.get("sfx"), str):
                    add(t, h["sfx"], 0.5, item=h)
                    continue
                nm, g = HUD_MAP[kind]
                if kind == "money":
                    d = dur_of(h, 0.9)
                    add(t, "money_count", g, {"dur": round(d, 2)}, h)
                    if t is not None:
                        add(t + d, "cash_register", 0.5, None, h)
                elif kind in ("bar", "xp"):
                    val, mx = _num(h.get("value", h.get("to"))), _num(h.get("max"), 1.0 if _num(h.get("value", h.get("to")), 0) <= 1 else 100.0)
                    full = h.get("level_up") or (val is not None and mx and val >= mx)
                    add(t, "level_up" if full else "bar_fill", 0.55 if full else g, None, h)
                elif kind == "dialogue":
                    txt = str(h.get("text") or "")
                    d = dur_of(h, min(3.5, max(0.4, 0.045 * len(txt))))
                    add(t, "text_blips", g, {"dur": round(d, 2), "pitch": _who_pitch(h.get("who") or h.get("name") or h.get("speaker"))}, h)
                elif kind == "loading":
                    add(t, nm, g, {"dur": round(dur_of(h, 2.0), 2)}, h)
                else:
                    add(t, nm, g, None, h)
        # verbs
        if i not in skip_verbs:
            acts = [(a, None) for a in (v.get("actions") or []) if isinstance(a, dict)]
            acts += [(a, s) for s in shots for a in (s.get("actions") or []) if isinstance(a, dict)]
            for a, parent in acts:
                verb = str(a.get("do") or "").lower().replace("-", "_").replace(" ", "_")
                if verb not in VERB_MAP or a.get("sfx") is False:
                    continue
                nm, g = VERB_MAP[verb]
                t = when(a, parent)
                prm = {}
                if nm in ALIGN_START:
                    d = dur_of(a, None)
                    if d is None and nm == "typing":
                        d = 1.5
                    if d is not None:
                        prm["dur"] = round(min(d, st["dur"]), 2)
                add(t, nm, g, prm, a)
    return out


def plan_events(spec, tl, auto=None):
    """All events [{t, name, gain, variant, params, src}] after the comedic-timing rules."""
    cfg = spec.get("sfx")
    cfg_d = cfg if isinstance(cfg, dict) else {}
    master = float(cfg_d.get("gain", 1.0))
    words = _words(tl)
    evs = []
    use_auto = cfg_d.get("auto", True) is not False
    # automatic page events
    skip_hud, skip_verbs = set(), set()
    if use_auto and auto:
        for e in auto:
            if e.get("name", "").startswith("_"):
                continue
            if e.get("kind") == "hud":
                skip_hud.add(e.get("scene"))
            if e.get("kind") in ("action", "verb"):
                skip_verbs.add(e.get("scene"))
            nm = map_world(e)
            if not nm:
                continue
            prm = {"dur": round(float(e["dur"]), 2)} if e.get("dur") and canon(nm) in ALIGN_START else {}
            evs.append({"t": float(e["t"]), "name": nm, "gain": float(e.get("gain", 1)) * (0.8 if nm == "squawk" else 1), "params": prm, "src": "auto", "kind": e.get("kind")})
    # HUD items and verbs straight from the spec (when the page did not already emit them)
    if use_auto:
        try:
            evs += spec_events(spec, tl, words, skip_hud, skip_verbs)
        except Exception as ex:  # never break the bed on an odd spec
            print(f"[sfx] spec events skipped ({type(ex).__name__}: {ex})", file=sys.stderr)
    # top-level list (video seconds)
    top = cfg if isinstance(cfg, list) else cfg_d.get("events", [])
    for e in top or []:
        e = {"name": e} if isinstance(e, str) else e
        if isinstance(e.get("at"), (int, float)):
            evs.append({"t": float(e["at"]), "name": e["name"], "gain": float(e.get("gain", 1)), "params": _params(e), "variant": e.get("variant"), "src": "spec"})
    # scene lists
    for i, sc in enumerate(spec.get("scenes", [])):
        lst = sc.get("sfx")
        if not lst or i >= len(tl["scenes"]):
            continue
        for e in ([lst] if isinstance(lst, (str, dict)) else lst):
            e = {"name": e} if isinstance(e, str) else e
            t = _resolve(e, tl["scenes"][i], words)
            if t is None:
                print(f"[sfx] scene {i + 1}: cue {e.get('cue')!r} not found, skipped", file=sys.stderr)
                continue
            evs.append({"t": t, "name": e.get("name"), "gain": float(e.get("gain", 1)), "params": _params(e), "variant": e.get("variant"), "src": "spec"})
    out = []
    for e in evs:
        nm = canon(e["name"])
        if not nm:
            print(f"[sfx] unknown sound {e['name']!r}, skipped", file=sys.stderr)
            continue
        e["name"] = nm
        out.append(e)
    # rule 2: hit on the frame — auto events snap to the first video frame that shows them
    fps = float(tl.get("fps") or 30)
    for e in out:
        if e["src"] == "auto":
            e["t"] = math.ceil(e["t"] * fps - 1e-6) / fps
    out.sort(key=lambda e: (e["t"], e["src"] != "spec"))
    # rule 4: one sound per event (same name within 60 ms: keep the first / the explicit one)
    ded = []
    for e in out:
        if any(d["name"] == e["name"] and abs(d["t"] - e["t"]) < 0.06 for d in ded):
            continue
        ded.append(e)
    # rule 4: a given whoosh at most twice per short; later ones become a quieter swish; variants rotate
    count = {}
    for e in ded:
        if e["name"] == "whoosh" and count.get("whoosh", 0) >= 2 and e["src"] == "auto":
            e["name"], e["gain"] = "swish_small", e["gain"] * 0.7
        k = count.get(e["name"], 0)
        count[e["name"]] = k + 1
        if e.get("variant") is None:
            e["variant"] = k % 5
    # rule 1: dip before the punchline (auto effects in the 0.45 s before it are pulled down 12 dB)
    pt = _punch_time(spec, tl, cfg_d)
    for e in ded:
        e["gain"] *= master
        if pt is not None and e["src"] == "auto" and pt - 0.45 <= e["t"] < pt - 0.02:
            e["gain"] *= 0.25
            e["dipped"] = True
    return ded, pt


def _params(e):
    return {k: e[k] for k in ("dur", "pitch") if k in e}


def bed_track(name, variant, n_len, loop_whole=False, style=None):
    """A bed of n_len samples: one seamless segment (<= 8 s, or the whole length for a short loop video) tiled."""
    if loop_whole and n_len <= _n(40):
        L = n_len
    else:
        k = max(1, int(math.ceil(n_len / _n(8.0))))
        L = int(math.ceil(n_len / k))
    seg = synth(name, variant, segn=L, **({"_style": style} if style else {})).astype(np.float64)
    reps = int(math.ceil(n_len / L))
    return np.tile(seg, reps)[:n_len]


def _sliding(x, w, fn):
    pad = np.pad(x, (w, w), mode="edge")
    return fn(np.lib.stride_tricks.sliding_window_view(pad, 2 * w + 1), axis=1)


def duck_gains(n, fx, voice=None, vsr=24000, words=(), bed_db=-12.0, margin_db=-12.0):
    """Per-sample gains (fx_gain, bed_gain). Beds dip bed_db while anyone speaks (30 ms attack, ~330 ms release).
    One-shots are held at least `margin_db` under the voice's short-term level during words (look-ahead, so the
    transient is caught), and untouched between words."""
    F = 480
    nf = n // F + 1
    act = np.zeros(nf, bool)
    Lv = None
    if voice is not None and len(voice):
        hop = vsr / 100.0
        idx = (np.arange(nf) * hop).astype(int)
        cs = np.concatenate([[0.0], np.cumsum(voice.astype(np.float64) ** 2)])
        w = int(hop * 5)  # 100 ms window
        a = np.clip(idx - w, 0, len(voice))
        b = np.clip(idx + w, 0, len(voice))
        Lv = np.sqrt((cs[b] - cs[a]) / np.maximum(b - a, 1))
        loud = Lv[Lv > 1e-5]
        ref = float(np.percentile(loud, 95)) if len(loud) else 0.0
        act |= Lv > max(1e-3, ref * 0.05)
    for s, e in words:
        act[max(0, int(s * 100) - 3):max(0, min(nf, int(e * 100) + 5))] = True
    if act.any():  # close syllable gaps < 150 ms so nothing pumps inside a phrase
        act = _sliding(_sliding(act.astype(float), 7, np.max), 7, np.min) > 0.5
    sm = np.empty(nf)
    s = 0.0
    for i in range(nf):
        tg = 1.0 if act[i] else 0.0
        s += (0.3 if tg > s else 0.03) * (tg - s)
        sm[i] = s
    gb = 1 - (1 - 10 ** (bed_db / 20)) * sm
    # one-shots vs speech
    cs = np.concatenate([[0.0], np.cumsum(fx ** 2)])
    idx = np.arange(nf) * F
    a = np.clip(idx - 2400, 0, n)
    b = np.clip(idx + 2400, 0, n)
    Ls = np.sqrt((cs[b] - cs[a]) / np.maximum(b - a, 1)) + 1e-9
    Lref = (Lv[:nf] if len(Lv) >= nf else np.pad(Lv, (0, nf - len(Lv)))) if Lv is not None else np.full(nf, 0.12)
    Lref = Lref * 10 ** (margin_db / 20)
    g = np.where(act, np.minimum(1.0, Lref / Ls), 1.0)
    g = _sliding(g, 5, np.min)
    gs = np.empty(nf)
    s = g[0]
    for i in range(nf):
        s = g[i] if g[i] < s else s + 0.15 * (g[i] - s)
        gs[i] = s
    pos = np.arange(n) / F
    return np.interp(pos, np.arange(nf), gs), np.interp(pos, np.arange(nf), gb)


def mix(events, total, bed=None, bed_gain=0.3, voice=None, vsr=24000, words=(), loop=False, style=None):
    n = _n(total)
    fx = np.zeros(n + _n(4), np.float64)
    beds = np.zeros(n, np.float64)
    st = {"_style": style} if style else {}
    for e in events:
        nm = e["name"]
        if nm in LOOP_BEDS:
            t0 = max(0.0, e["t"])
            d = float(e.get("params", {}).get("dur") or (total - t0))
            i0, i1 = int(round(t0 * SR)), min(n, int(round((t0 + d) * SR)))
            if i1 - i0 < _n(0.2):
                continue
            whole = loop and i0 <= _n(0.05) and i1 >= n - _n(0.05)
            if whole:
                i0, i1 = 0, n
            x = bed_track(nm, e.get("variant", 0), i1 - i0, whole, style) * e["gain"]
            if not whole:  # gentle edges (no step at a scene cut)
                fi = _n(0.03) if i0 == 0 else _n(0.15)
                fo = _n(0.2) if i1 < n else _n(0.03)
                x[:fi] *= np.sin(np.linspace(0, math.pi / 2, fi)) ** 2
                x[-fo:] *= np.cos(np.linspace(0, math.pi / 2, fo)) ** 2
            beds[i0:i1] += x
            continue
        x = synth(nm, e.get("variant", 0), **e.get("params", {}), **st).astype(np.float64)
        i0 = int(round(e["t"] * SR)) - (0 if nm in ALIGN_START else transient(x))
        if loop:
            place_wrap(fx[:n], x * e["gain"], i0)
        else:
            place(fx, x * e["gain"], i0)
    if bed:
        nm = canon(bed)
        if nm:
            beds += bed_track(nm, 0, n, loop, style) * bed_gain
    fx = fx[:n]
    gfx, gbed = duck_gains(n, fx, voice, vsr, words)
    buf = fx * gfx + beds * gbed
    if not loop:  # rule 3: no tails past the cut; short fade only on the very last 8 ms (a loop must stay seamless)
        k = min(n, _n(0.008))
        buf[-k:] *= np.linspace(1, 0, k)
    # gentle peak control (effects sit under the voice): soft-knee above -3 dBFS
    lim = 0.7
    over = np.abs(buf) > lim
    buf[over] = np.sign(buf[over]) * (lim + (1 - lim) * np.tanh((np.abs(buf[over]) - lim) / (1 - lim)))
    return buf


def write_wav(path, x):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    pcm = (np.clip(x, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def read_wav(path):
    """(mono float array, rate) from a 16-bit PCM wav, or (None, 0)."""
    try:
        with wave.open(str(path), "rb") as w:
            ch, sw, sr, nfr = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()
            raw = w.readframes(nfr)
        if sw != 2:
            return None, 0
        x = np.frombuffer(raw, "<i2").astype(np.float64) / 32768
        return (x.reshape(-1, ch).mean(axis=1) if ch > 1 else x), sr
    except Exception:
        return None, 0


def _project_dir(out_wav):
    p = Path(out_wav).resolve()
    return p.parent.parent if p.parent.name == "audio" else None


def render_track(spec, timeline, out_wav, events=None):
    """CORE hook: write the effects bed for `spec` on `timeline` to out_wav. Returns a summary dict (False = nothing).
    Reads <project>/audio/voice.wav (when there) to keep effects under the speech."""
    pd = _project_dir(out_wav)
    if events is None:
        events = page_events(pd) if pd else []
    evs, pt = plan_events(spec, timeline, events)
    cfg = spec.get("sfx") if isinstance(spec.get("sfx"), dict) else {}
    bed = cfg.get("bed")
    if not evs and not bed:
        return False
    voice, vsr = read_wav(pd / "audio" / "voice.wav") if pd else (None, 0)
    words = [(w.get("s", c["start"]), w.get("e", c["end"])) for c in timeline.get("captions") or [] for w in c.get("words") or []]
    style = cfg.get("style") if cfg.get("style") in ("retro",) else None
    buf = mix(evs, float(timeline["total"]), bed, float(cfg.get("bedGain", 0.3)), voice, vsr, words, bool(spec.get("loop")), style)
    lp = cfg.get("lowpass")
    if isinstance(lp, (int, float)) and not isinstance(lp, bool) and 1000 <= lp < SR / 2:  # profile colour: e.g. 6 kHz for PS2 cutscenes
        pad = 0 if spec.get("loop") else _n(0.05)  # circular filter keeps a loop seamless; zero pad keeps a one-shot's tail off its start
        buf = fft_filter(np.concatenate([np.zeros(pad), buf, np.zeros(pad)]), hi=float(lp), order=4)[pad:pad + len(buf)]
    write_wav(out_wav, buf)
    return {"events": len(evs), "punchline": pt, "peak": float(np.max(np.abs(buf))) if len(buf) else 0.0, "style": style, "list": evs}


# ---------------------------------------------------------------- analysis + CLI
def analyse(x):
    a = np.abs(x)
    pk = float(a.max()) if len(a) else 0.0
    nz = np.nonzero(a > pk * 0.01)[0]
    dur = (nz[-1] - nz[0] + 1) / SR if len(nz) else 0.0
    X = np.abs(np.fft.rfft(x * np.hanning(len(x)))) if len(x) > 8 else np.zeros(2)
    fr = np.fft.rfftfreq(len(x), 1 / SR) if len(x) > 8 else np.zeros(2)
    X = X ** 2  # power-weighted spectral centroid
    cen = float((X * fr).sum() / (X.sum() + 1e-12))
    rms = float(np.sqrt(np.mean(x ** 2))) if len(x) else 0.0
    return {"dur": round(dur, 3), "peak_db": round(20 * math.log10(pk + 1e-9), 1), "rms_db": round(20 * math.log10(rms + 1e-9), 1),
            "centroid_hz": int(cen), "onset_ms": round(transient(x) / SR * 1000, 1)}


def _demo(d):
    d = Path(d)
    d.mkdir(parents=True, exist_ok=True)
    print(f"{'sound':20s} {'dur':>6s} {'peak':>6s} {'rms':>6s} {'centroid':>9s} {'onset':>7s}  variants-differ")
    for nm in sorted(SOUNDS):
        x = synth(nm, 0)
        y = synth(nm, 1)
        same = synth(nm, 0)
        assert np.array_equal(x, same), nm  # determinism
        diff = len(x) != len(y) or not np.allclose(x, y)
        write_wav(d / f"{nm}.wav", x)
        a = analyse(x.astype(np.float64))
        print(f"{nm:20s} {a['dur']:6.3f} {a['peak_db']:6.1f} {a['rms_db']:6.1f} {a['centroid_hz']:9d} {a['onset_ms']:6.1f}ms  {diff}")


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    if argv[0] == "--demo":
        _demo(argv[1] if len(argv) > 1 else "sfx-demo")
        return 0
    pd = Path(argv[0]).expanduser()
    if not (pd / "video.json").exists() and (Path.home() / "VideoStudio" / "projects" / argv[0] / "video.json").exists():
        pd = Path.home() / "VideoStudio" / "projects" / argv[0]
    spec = json.loads((pd / "video.json").read_text())
    tl = json.loads((pd / "timeline.json").read_text())
    out = pd / "audio" / "sfx.wav"
    res = render_track(spec, tl, str(out))
    if not res:
        print("no sound effects in this project")
        return 0
    print(f"wrote {out}  ({res['events']} events, punchline at {res['punchline']}, peak {20 * math.log10(res['peak'] + 1e-9):.1f} dBFS)")
    for e in res["list"]:
        x = synth(e["name"], e["variant"], **e.get("params", {})).astype(np.float64) * e["gain"]
        a = analyse(x)
        print(f"  {e['t']:7.3f}s  {e['name']:18s} v{e['variant']} gain {e['gain']:.2f}{' (dipped)' if e.get('dipped') else ''}  "
              f"dur {a['dur']:.2f}s peak {a['peak_db']:.1f} dB centroid {a['centroid_hz']} Hz onset {a['onset_ms']} ms  [{e['src']}]")
    if "--mux" in argv:
        import subprocess
        finals = sorted((pd / "out").glob("*.mp4"), key=lambda p: p.stat().st_mtime)
        finals = [f for f in finals if not f.name.endswith(".sfx.mp4") and not f.name.startswith(".")]
        if not finals:
            print("no final video in out/ to mux into")
            return 0
        src = finals[-1]
        dst = src.with_name(src.stem + ".sfx.mp4")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-i", str(out), "-filter_complex",
                        "[1:a]aresample=48000,aformat=channel_layouts=stereo[fx];[0:a][fx]amix=inputs=2:duration=first:normalize=0,"
                        "alimiter=limit=0.95[a]", "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", str(dst)], check=True)
        print("muxed", dst)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
