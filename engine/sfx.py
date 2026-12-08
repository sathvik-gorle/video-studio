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


def tone(freq, n=None, wave_="sine", phase=0.0):
    """Oscillator with a per-sample frequency array (or a constant with n)."""
    f = np.full(n, float(freq)) if np.isscalar(freq) else np.asarray(freq, float)
    ph = phase + np.cumsum(f) / SR
    if wave_ == "sine":
        return np.sin(TAU * ph)
    if wave_ == "square":
        return np.sign(np.sin(TAU * ph))
    if wave_ == "saw":
        return 2 * (ph % 1.0) - 1
    if wave_ == "tri":
        return 2 * np.abs(2 * (ph % 1.0) - 1) - 1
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


def fft_filter(x, lo=None, hi=None, tilt=0.0):
    """Static band filter in the frequency domain (fast for long beds). tilt: dB/octave above 1 kHz."""
    X = np.fft.rfft(x)
    fr = np.fft.rfftfreq(len(x), 1 / SR)
    g = np.ones_like(fr)
    if lo:
        g *= 1 / np.sqrt(1 + (lo / np.maximum(fr, 1e-3)) ** 4)
    if hi:
        g *= 1 / np.sqrt(1 + (fr / hi) ** 4)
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
    place(x, seg, at)
    return x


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
    x = fft_filter(noise(rng, n), hi=300) * 1.0 + fft_filter(noise(rng, n), lo=2000, hi=6000) * 0.04 + 0.03 * tone(60, n)
    return norm(x, 0.12)


def s_rain(rng, p):
    d = _P(p, "dur", 4.0)
    n = _n(d)
    x = fft_filter(noise(rng, n), lo=900, hi=9000) * 0.5
    drops = np.zeros(n)
    k = int(d * 140)
    for i in rng.integers(0, n - 200, k):
        drops[i] += rng.uniform(0.3, 1.0) * rng.choice([-1, 1])
    x += fft_filter(drops, lo=2000, hi=7000) * 3
    return norm(x, 0.3)


def s_wind(rng, p):
    d = _P(p, "dur", 4.0)
    n = _n(d)
    u = _t(n)
    fc = 500 + 300 * np.sin(TAU * 0.23 * u + rng.uniform(0, 6)) + 120 * np.sin(TAU * 0.61 * u)
    x = svf(noise(rng, n), fc, 1.4) * (0.6 + 0.4 * np.sin(TAU * 0.17 * u + rng.uniform(0, 6)))
    return norm(x, 0.3)


def s_clock_tick(rng, p):
    d = _P(p, "dur", 4.0)
    out = np.zeros(_n(d) + _n(0.1))
    for k in range(int(d)):
        n = _n(0.05)
        f = 2100 if k % 2 == 0 else 1650
        place(out, tone(f, n) * env_ad(n, 0.0005, 0.008) + click(n, 0, 0.2, rng), _n(k + 0.02))
    return norm(out, 0.4)


def s_crowd_murmur(rng, p):
    d = _P(p, "dur", 4.0)
    n = _n(d)
    u = _t(n)
    x = np.zeros(n)
    for f in (520, 1150, 2450):
        am = np.abs(fft_filter(noise(rng, n), hi=5)) * 40
        x += fft_filter(noise(rng, n), lo=f * 0.8, hi=f * 1.25) * np.clip(am, 0, 1)
    return norm(x, 0.25)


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
        x = svf(noise(rng, n), rng.uniform(2800, 3600), 3.0) * env_ad(n, 0.0003, None, 14) * 1.4 + tone(sweep(110, 70, n)) * env_ad(n, 0.001, None, 8) * 0.4
    elif surf == "stone":
        x = svf(noise(rng, n), rng.uniform(1300, 1800), 1.2) * env_ad(n, 0.0005, None, 7) + svf(noise(rng, n), 4500, 2) * env_ad(n, 0.004, None, 5) * 0.35
    elif surf == "asphalt":
        x = svf(noise(rng, n), rng.uniform(900, 1300), 0.9) * env_ad(n, 0.002, None, 5) * 0.8 + tone(sweep(90, 55, n)) * env_ad(n, 0.001, None, 7) * 0.35
    else:  # grass: a soft crunch of tiny crackles
        x = np.zeros(n)
        for i in rng.integers(0, int(n * 0.7), 18):
            place(x, svf(noise(rng, 120), 3000, 2) * np.linspace(1, 0, 120) * rng.uniform(0.3, 1), int(i))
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


SOUNDS = {k[2:]: v for k, v in globals().items() if k.startswith("s_") and callable(v)}
ALIASES = {"step": "footstep_soft", "footstep": "footstep_soft", "steps": "run_patter", "hit": "punch", "smack": "slap",
           "drop": "thud", "fall": "thud", "spring": "boing", "scratch": "record_scratch", "whistle_up": "slide_whistle_up",
           "whistle_down": "slide_whistle_down", "fail": "sad_trombone", "trombone": "sad_trombone", "ba_dum_tss": "rimshot",
           "boom": "deep_boom", "dramatic": "deep_boom", "crickets": "cricket", "silence": "cricket", "success": "tada",
           "send": "blip_send", "receive": "blip_receive", "message": "blip_receive", "typing_tick": "typing_tick",
           "keyboard": "typing", "ding": "notification_ding", "notification": "notification_ding", "wrong": "buzzer_wrong",
           "buzzer": "buzzer_wrong", "correct": "ding_right", "right": "ding_right", "shutter": "camera_shutter",
           "photo": "camera_shutter", "tick": "counter_tick", "clock": "clock_tick", "room": "room_tone", "ambience": "room_tone",
           "crowd": "crowd_murmur", "swoosh": "whoosh", "swish": "swish_small", "woosh": "whoosh", "poof": "pop", "bubble": "pop"}
BEDS = {"room_tone", "rain", "wind", "crowd_murmur", "clock_tick", "snore", "cricket"}
ALIGN_START = BEDS | {"car_pass", "typing", "run_patter"}  # placed by their start, not their transient
# scene3d event kinds -> sounds (window.__sfxEvents from 46*-scene3d: {t, name, gain, kind, surface?, dur?})
KIND_MAP = {"vehicle": "car_pass", "door": "door", "splash": "splash", "water": "splash", "gull": "squawk", "squawk": "squawk"}


def map_world(e):
    """Name for a world event: footsteps follow the surface, kinds map to their dedicated sounds."""
    k, nm = e.get("kind"), e.get("name", "")
    if k == "footstep" and e.get("surface") in ("wood", "tile", "stone", "asphalt", "grass"):
        return "footstep_" + e["surface"]
    if k == "bird" and nm in ("swish_small", "whoosh"):
        return "squawk"
    return KIND_MAP.get(k, nm)


def canon(name):
    n = str(name or "").strip().lower().replace("-", "_").replace(" ", "_")
    return n if n in SOUNDS else ALIASES.get(n)


_CACHE = {}


def synth(name, variant=0, **params):
    """Deterministic render of one sound: same (name, variant, params) -> same samples."""
    nm = canon(name)
    if not nm:
        raise KeyError(f"unknown sound {name!r}")
    key = json.dumps([nm, int(variant), {k: params[k] for k in sorted(params)}], default=str)
    if key not in _CACHE:
        seed = int(hashlib.sha1(key.encode()).hexdigest()[:8], 16)
        params = dict(params)
        if "pitch" not in params and int(variant):  # tonal sounds: variants are slightly detuned (+-0.6 semitone)
            params["pitch"] = float(np.random.default_rng(seed ^ 0x5F5).uniform(-0.6, 0.6))
        x = SOUNDS[nm](np.random.default_rng(seed), dict(params)).astype(np.float64)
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


def plan_events(spec, tl, auto=None):
    """All events [{t, name, gain, variant, params, src}] after the comedic-timing rules."""
    cfg = spec.get("sfx")
    cfg_d = cfg if isinstance(cfg, dict) else {}
    master = float(cfg_d.get("gain", 1.0))
    words = _words(tl)
    evs = []
    # automatic page events
    if cfg_d.get("auto", True) and auto:
        for e in auto:
            if e.get("name", "").startswith("_"):
                continue
            nm = map_world(e)
            prm = {"dur": round(float(e["dur"]), 2)} if e.get("dur") and canon(nm) in ALIGN_START | {"typing"} else {}
            evs.append({"t": float(e["t"]), "name": nm, "gain": float(e.get("gain", 1)) * (0.8 if nm == "squawk" else 1), "params": prm, "src": "auto", "kind": e.get("kind")})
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


def mix(events, total, bed=None, bed_gain=0.3):
    n = _n(total)
    buf = np.zeros(n + _n(2), np.float64)
    for e in events:
        x = synth(e["name"], e.get("variant", 0), **e.get("params", {})).astype(np.float64)
        i0 = int(round(e["t"] * SR)) - (0 if e["name"] in ALIGN_START else transient(x))
        place(buf, x * e["gain"], i0)
    if bed:
        nm = canon(bed)
        if nm:
            seg = synth(nm, 0, dur=8.0).astype(np.float64)
            fade = _n(0.5)
            reps = int(math.ceil(n / (len(seg) - fade))) + 1
            loop = np.zeros(reps * len(seg))
            for r in range(reps):  # cross-faded loop
                s = seg.copy()
                s[:fade] *= np.linspace(0, 1, fade)
                s[-fade:] *= np.linspace(1, 0, fade)
                place(loop, s, r * (len(seg) - fade))
            buf[:n] += loop[:n] * bed_gain
    buf = buf[:n]
    # rule 3: no tails past the cut; short fade only on the very last 8 ms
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


def _project_dir(out_wav):
    p = Path(out_wav).resolve()
    return p.parent.parent if p.parent.name == "audio" else None


def render_track(spec, timeline, out_wav, events=None):
    """CORE hook: write the effects bed for `spec` on `timeline` to out_wav. Returns a summary dict (False = nothing)."""
    pd = _project_dir(out_wav)
    if events is None:
        events = page_events(pd) if pd else []
    evs, pt = plan_events(spec, timeline, events)
    cfg = spec.get("sfx") if isinstance(spec.get("sfx"), dict) else {}
    bed = cfg.get("bed")
    if not evs and not bed:
        return False
    buf = mix(evs, float(timeline["total"]), bed, float(cfg.get("bedGain", 0.3)))
    write_wav(out_wav, buf)
    return {"events": len(evs), "punchline": pt, "peak": float(np.max(np.abs(buf))) if len(buf) else 0.0, "list": evs}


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
