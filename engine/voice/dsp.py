"""Voice DSP: resampling, pitch, pause splicing, mastering, gating, character effects.

numpy only (scipy.signal costs ~0.85 s to import, a sixth of a short's whole voice budget). Filters are applied as
zero-phase magnitude responses in the frequency domain (equivalent to sosfiltfilt of the same biquads), envelopes
are moving RMS via cumulative sums. Offline and deterministic. Every stage is linear or a gain change except the
limiter/expander gains, the de-esser band gain and the character effects, and none adds noise: silence in stays
digital silence out, and the gate makes pauses exactly zero."""
import math

import numpy as np

MASTER_VERSION = "master-2"


# ----------------------------------------------------------------------------- spectra
def _nfft(n):
    m = 1
    while m < n:
        m <<= 1
    return m


def _biquad(kind, f0, sr, q=0.707, gain_db=0.0):
    """RBJ cookbook biquad -> (b, a)."""
    a = 10 ** (gain_db / 40)
    w = 2 * math.pi * f0 / sr
    al = math.sin(w) / (2 * q)
    c = math.cos(w)
    if kind == "hp":
        b = [(1 + c) / 2, -(1 + c), (1 + c) / 2]; aa = [1 + al, -2 * c, 1 - al]
    elif kind == "lp":
        b = [(1 - c) / 2, 1 - c, (1 - c) / 2]; aa = [1 + al, -2 * c, 1 - al]
    elif kind == "peak":
        b = [1 + al * a, -2 * c, 1 - al * a]; aa = [1 + al / a, -2 * c, 1 - al / a]
    elif kind == "notch":
        b = [1, -2 * c, 1]; aa = [1 + al, -2 * c, 1 - al]
    else:
        raise ValueError(kind)
    return np.array(b) / aa[0], np.array(aa) / aa[0]


def _mag2(filters, n, sr):
    """|H(f)|^2 of a chain of biquads on the rfft grid of length n (what filtfilt applies)."""
    w = 2 * math.pi * np.fft.rfftfreq(n, 1.0 / sr) / sr
    z1, z2 = np.exp(-1j * w), np.exp(-2j * w)
    h2 = np.ones(len(w))
    for b, a in filters:
        h = (b[0] + b[1] * z1 + b[2] * z2) / (a[0] + a[1] * z1 + a[2] * z2)
        h2 *= np.abs(h) ** 2
    return h2


def _apply(x, filters, sr, pad=None):
    """Zero-phase filtering through the frequency domain (padding keeps the circular wrap out of the signal)."""
    n = len(x)
    if not n:
        return x
    m = _nfft(n + (pad if pad is not None else int(0.25 * sr)))
    return np.fft.irfft(np.fft.rfft(x, m) * _mag2(filters, m, sr), m)[:n]


def _env(x, sr, ms):
    """Moving RMS over a centred window of `ms` milliseconds (no lag)."""
    w = max(1, int(sr * ms / 1000))
    c = np.concatenate([[0.0], np.cumsum(np.asarray(x, dtype=np.float64) ** 2)])
    h = w // 2
    i = np.arange(len(x))
    lo, hi = np.maximum(0, i - h), np.minimum(len(x), i + w - h)
    return np.sqrt(np.maximum(0.0, (c[hi] - c[lo]) / np.maximum(1, hi - lo)))


def _smooth(x, n):
    """Centred moving average of length n."""
    n = max(1, int(n))
    c = np.concatenate([[0.0], np.cumsum(x)])
    h = n // 2
    i = np.arange(len(x))
    lo, hi = np.maximum(0, i - h), np.minimum(len(x), i + n - h)
    return (c[hi] - c[lo]) / np.maximum(1, hi - lo)


def _movmax(x, n):
    """Centred moving maximum (block decomposition, O(len))."""
    n = max(1, int(n)) | 1
    h = n // 2
    p = np.concatenate([np.full(h, -np.inf), x, np.full(h + n, -np.inf)])
    m = len(p) // n * n
    blk = p[:m].reshape(-1, n)
    pre = np.maximum.accumulate(blk, axis=1).ravel()
    suf = np.maximum.accumulate(blk[:, ::-1], axis=1)[:, ::-1].ravel()
    i = np.arange(len(x))
    return np.maximum(suf[i], pre[i + n - 1])


# ----------------------------------------------------------------------------- resampling / pitch
def resample(x, sr_in, sr_out):
    """Band-limited (FFT) resampling of a whole clip: exact sinc interpolation, no aliasing for downsampling."""
    x = np.asarray(x, dtype=np.float64)
    if sr_in == sr_out or len(x) == 0:
        return x.astype(np.float32)
    n_out = int(round(len(x) * sr_out / sr_in))
    return _fft_resize(x, n_out).astype(np.float32)


def _fft_resize(x, n_out):
    n = len(x)
    pad = int(0.05 * n) + 64  # silence pad on both ends keeps the circular edges clean
    xp = np.concatenate([np.zeros(pad), x, np.zeros(pad)])
    N = len(xp)
    M = int(round(N * n_out / n))
    X = np.fft.rfft(xp)
    k = min(len(X), M // 2 + 1)
    Y = np.zeros(M // 2 + 1, dtype=complex)
    Y[:k] = X[:k]
    if k == M // 2 + 1 and M % 2 == 0 and M < N:
        Y[-1] = Y[-1].real
    y = np.fft.irfft(Y, M) * (M / N)
    p2 = int(round(pad * M / N))
    return y[p2:p2 + n_out]


def pitch_ratio(semitones):
    return 2.0 ** (float(semitones or 0) / 12.0)


def pitch_shift_resample(x, ratio):
    """Play x back `ratio` times faster: pitch and formants up by ratio, duration / ratio. The caller synthesizes at
    speed / ratio first so the speaking rate is unchanged. Returns (audio, time_scale) with new_t = t * time_scale."""
    if abs(ratio - 1.0) < 1e-4:
        return np.asarray(x, dtype=np.float32), 1.0
    n_out = int(round(len(x) / ratio))
    return _fft_resize(np.asarray(x, dtype=np.float64), n_out).astype(np.float32), n_out / max(1, len(x))


def speech_rms_db(x, sr, floor_db=-50):
    f = int(0.02 * sr)
    if len(x) < f:
        return -120.0
    fr = np.asarray(x[: len(x) // f * f], dtype=np.float64).reshape(-1, f)
    r = np.sqrt((fr ** 2).mean(1))
    top = r.max() if len(r) else 0
    if top <= 0:
        return -120.0
    act = r[r > top * 10 ** (floor_db / 20)]
    return 20 * math.log10(max(1e-9, math.sqrt((act ** 2).mean())))


# ----------------------------------------------------------------------------- mastering
def master(x, sr, energy=0.5, target_db=-20.0, ceiling=0.89, gain_db=0.0, tones=(4800.0, 9600.0)):
    """Voice chain: high-pass 70 Hz -> narrow notches at Kokoro's faint vocoder tones (4.8/9.6 kHz, about -90 dB,
    visible as lines on the spectrogram) -> mud cut 280 Hz -> presence lift 3.2 kHz -> de-ess 5-9 kHz ->
    2:1..3.5:1 compression -> loudness to target_db (speech RMS) -> downward expander -> peak limiter.
    `energy` (0..1) scales presence, ratio and level."""
    x = np.asarray(x, dtype=np.float64)
    if not len(x) or not np.any(x):
        return x.astype(np.float32)
    e = min(1.0, max(0.0, float(energy)))
    # applied as power responses (zero-phase, like filtfilt): dB below are halved, slopes doubled (HP is 24 dB/oct)
    flt = [_biquad("hp", 70, sr, 0.707), _biquad("peak", 280, sr, 1.0, -0.75), _biquad("peak", 3200, sr, 0.9, 0.5 + 1.0 * e)]
    for f0 in tones or ():
        if f0 < sr / 2 - 200:
            flt.append(_biquad("notch", f0, sr, 30.0))
    y = _apply(x, flt, sr)
    y = deess(y, sr)
    lvl = speech_rms_db(y, sr)
    thr_db = lvl + 2.0 - 4.0 * e
    ratio = 2.0 + 1.5 * e
    env_db = 20 * np.log10(_env(y, sr, 10) + 1e-9)
    gr_db = -np.maximum(0.0, env_db - thr_db) * (1 - 1 / ratio)
    y = y * 10 ** (_smooth(gr_db, int(0.01 * sr)) / 20)
    lvl = speech_rms_db(y, sr)
    y = y * 10 ** ((target_db + 1.5 * e + float(gain_db) - lvl) / 20)
    y = expand(y, sr)
    return limit(y, sr, ceiling).astype(np.float32)


def deess(y, sr, lo=5000.0, hi=9000.0, thr=0.42, max_cut_db=8.0):
    """When the 5-9 kHz band carries more than `thr` of the signal's RMS, turn that band down (up to max_cut_db)."""
    if sr < 20000:
        return y
    m = _nfft(len(y) + int(0.25 * sr))
    Y = np.fft.rfft(y, m)
    f = np.fft.rfftfreq(m, 1.0 / sr)
    mask = np.clip(np.minimum((f - lo * 0.8) / (lo * 0.2), (hi * 1.2 - f) / (hi * 0.2)), 0, 1)  # soft band edges
    band = np.fft.irfft(Y * mask, m)[:len(y)]
    ratio = _env(band, sr, 4) / (_env(y, sr, 4) + 1e-9)
    g = np.where(ratio > thr, np.maximum(10 ** (-max_cut_db / 20), (thr / np.maximum(ratio, 1e-9)) ** 0.8), 1.0)
    g = _smooth(g, int(0.003 * sr))
    return y - band * (1 - g)


def expand(y, sr, thr_db=-52.0, ratio=3.0):
    """Downward expander: below thr_db (10 ms RMS) the level falls `ratio` times faster, so the model's low-level
    background between words (and tails the compressor lifted) sinks under -70 dBFS; speech, 25+ dB above the
    threshold, is untouched."""
    env_db = 20 * np.log10(_env(y, sr, 10) + 1e-12)
    under = np.minimum(0.0, env_db - thr_db)
    return y * 10 ** (under * (ratio - 1) / 20)


def limit(y, sr, ceiling=0.89, look_ms=3.0, rel_ms=40.0):
    """Look-ahead peak limiter: needed gain = ceiling / (peak within +-look_ms), smoothed over rel_ms but never
    less reduction than needed; a final clip only catches rounding."""
    pk = _movmax(np.abs(y), int(2 * look_ms * sr / 1000))
    g = np.minimum(1.0, ceiling / np.maximum(pk, 1e-9))
    gs = _smooth(_movmax(1 - g, int(rel_ms * sr / 1000)), int(rel_ms * sr / 1000))
    g2 = 1 - np.maximum(1 - g, gs)
    return np.clip(y * g2, -ceiling, ceiling)


# ----------------------------------------------------------------------------- splicing
def fade(n, out=False):
    r = np.sin(np.linspace(0, math.pi / 2, max(1, n))) ** 2
    return r[::-1] if out else r


def splice_silence(x, at, n, fade_ms, sr):
    """Insert n zero samples at index `at`, fading the audio out before and in after (equal-power) so a non-silent
    splice point cannot click."""
    f = int(fade_ms * sr / 1000)
    a = x[:at].copy(); b = x[at:].copy()
    k = min(f, len(a)); a[len(a) - k:] *= fade(k, out=True)
    k = min(f, len(b)); b[:k] *= fade(k)
    return np.concatenate([a, np.zeros(int(n), dtype=x.dtype), b])


def cut_span(x, a, b, fade_ms, sr):
    """Remove x[a:b] with an equal-power crossfade of the edges."""
    f = min(int(fade_ms * sr / 1000), a, len(x) - b, (b - a))
    if f <= 0:
        return np.concatenate([x[:a], x[b:]])
    head, tail = x[:a], x[b:]
    xf = head[-f:] * fade(f, out=True) + tail[:f] * fade(f)
    return np.concatenate([head[:-f], xf, tail[f:]])


def gate_spans(x, spans, sr, fade_ms=8.0, thresh_db=-48.0):
    """Make the quiet part of each (a, b) span digital silence, with short fades at the edges of the zeroed run.
    Only samples whose 5 ms envelope is below thresh_db (dBFS) are zeroed, so word tails are never cut."""
    y = x.copy()
    if not spans:
        return y
    env = 20 * np.log10(_env(x, sr, 5) + 1e-12)
    f = int(fade_ms * sr / 1000)
    for a, b in spans:
        a, b = max(0, int(a)), min(len(y), int(b))
        if b - a < 2 * f + int(0.01 * sr):
            continue
        q = env[a:b] < thresh_db
        if not q.any():
            continue
        idx = np.flatnonzero(np.diff(np.concatenate([[0], q.astype(np.int8), [0]])))
        s, e = max(zip(idx[::2], idx[1::2]), key=lambda r: r[1] - r[0])
        s, e = a + s, a + e
        if e - s < 2 * f + int(0.006 * sr):
            continue
        y[s:s + f] *= fade(f, out=True)
        y[e - f:e] *= fade(f)
        y[s + f:e - f] = 0.0
    return y


# ----------------------------------------------------------------------------- character effects
def robot(x, sr, carrier=60.0, mix=0.55, delay_ms=7.0, fb=0.45):
    """Friendly-robot colour: ring modulation (metallic sidebands) + short feedback comb (resonant 'tube') + band
    limit. Pure function of the input: silence stays silence (up to the comb's ~50 ms decay)."""
    x = np.asarray(x, dtype=np.float64)
    t = np.arange(len(x)) / sr
    y = (1 - mix) * x + mix * x * np.sin(2 * math.pi * carrier * t) * 1.6
    m = _nfft(len(y) + int(0.3 * sr))
    w = 2 * math.pi * np.fft.rfftfreq(m, 1.0 / sr) / sr
    d = delay_ms * sr / 1000
    comb = (1 - fb) / (1 - fb * np.exp(-1j * w * d))
    y = np.fft.irfft(np.fft.rfft(y, m) * comb, m)[:len(x)]
    y = _apply(y, [_biquad("hp", 180, sr), _biquad("lp", min(7000, sr / 2 - 500), sr), _biquad("peak", 1500, sr, 1.2, 3.0)], sr)
    return y.astype(np.float32)


def radio(x, sr):
    x = np.asarray(x, dtype=np.float64)
    y = _apply(x, [_biquad("hp", 320, sr), _biquad("lp", 3400, sr), _biquad("peak", 1800, sr, 1.0, 4.0)], sr)
    pk = np.abs(y).max() or 1.0
    return (np.tanh(2.0 * y / pk) * pk / np.tanh(2.0)).astype(np.float32)


# ----------------------------------------------------------------------------- "PS2-era" / shorts colour
# All of these are pure functions of the input with no noise source: digital silence in stays digital silence out
# (apart from a reverb's decaying tail), so they cannot add hiss between words. The reverb impulse response is
# built from seeded noise once (deterministic), and only ever convolved with the voice.
_IR = {}


def _room_ir(sr, rt60, predelay_ms, seed, lp_hz=5200.0):
    key = (sr, rt60, predelay_ms, seed, lp_hz)
    if key not in _IR:
        rng = np.random.default_rng(seed)
        n = int(sr * rt60)
        t = np.arange(n) / sr
        ir = rng.standard_normal(n) * 10 ** (-3 * t / rt60)  # -60 dB at rt60
        ir = _apply(ir, [_biquad("lp", lp_hz, sr), _biquad("hp", 250, sr)], sr)
        er = 6 * np.sqrt(np.mean(ir[:max(1, int(0.03 * sr))] ** 2))
        for i, (d_ms, g) in enumerate(((5.3, 0.9), (9.7, -0.7), (14.1, 0.55), (21.4, -0.4), (27.9, 0.3))):
            k = int(d_ms * sr / 1000)  # discrete early reflections (small hard room)
            if k < n:
                ir[k] += g * er
        ir = np.concatenate([np.zeros(int(predelay_ms * sr / 1000)), ir])
        _IR[key] = ir / math.sqrt(np.sum(ir ** 2))  # unit energy: wet RMS ~ dry RMS before `wet`
    return _IR[key]


def room(x, sr, rt60=0.3, wet=0.12, predelay_ms=10.0, seed=7, lp_hz=5200.0, duck_db=30.0, release_ms=70.0):
    """Short room: dry + wet * (x convolved with a decaying, darkened, seeded-noise impulse response). The wet
    signal is keyed by the dry voice (gated reverb): it is open while the voice is within duck_db of its peak and
    closes over release_ms after, so the room colours the words without a noise-like wash filling the gaps between
    them. The output is longer than the input by the release, so the last word's tail is not cut."""
    x = np.asarray(x, dtype=np.float64)
    if not len(x) or wet <= 0:
        return x.astype(np.float32)
    ir = _room_ir(sr, float(rt60), float(predelay_ms), int(seed), float(lp_hz))
    n = len(x) + len(ir) - 1
    m = _nfft(n)
    w = np.fft.irfft(np.fft.rfft(x, m) * np.fft.rfft(ir, m), m)[:n]
    env = np.concatenate([_env(x, sr, 10), np.zeros(n - len(x))])
    top = env.max() or 1.0
    key = np.clip((20 * np.log10(env / top + 1e-12) + duck_db) / 6.0, 0.0, 1.0)  # 6 dB soft knee
    rel = max(1, int(release_ms * sr / 1000))
    key = _smooth(_movmax(key, rel), rel // 2)  # hold, then a smooth release
    y = w * wet * key
    y = y[:min(n, len(x) + rel)]
    y[:len(x)] += x
    return y.astype(np.float32)


def band_limit(x, sr, rate=22050):
    """What a voice sample stored at `rate` Hz sounds like: brick-wall low-pass at rate/2 (FFT resample down and
    back up, no aliasing). 22050 Hz is the common PS2-era streamed-voice rate."""
    x = np.asarray(x, dtype=np.float64)
    if rate >= sr or not len(x):
        return x.astype(np.float32)
    return resample(resample(x, sr, rate), rate, sr)[:len(x)]


def crush(x, sr=24000, bits=12, keep_db=24.0):
    """Bit-depth reduction relative to the clip's peak (mid-tread: zero stays exactly zero). Quantisation error
    is white, so on quiet word tails it would read as hiss: the error is only let through where the voice is within
    keep_db of its peak (fading out over the next 10 dB), giving grit on the words and clean decays between them."""
    x = np.asarray(x, dtype=np.float64)
    pk = np.abs(x).max()
    if pk <= 0 or bits >= 24:
        return x.astype(np.float32)
    q = 2.0 ** (int(bits) - 1)
    err = np.round(x / pk * q) / q * pk - x
    env_db = 20 * np.log10(_env(x, sr, 10) / pk + 1e-12)
    key = np.clip((env_db + keep_db + 10.0) / 10.0, 0.0, 1.0)
    return (x + err * key).astype(np.float32)


def saturate(x, drive=1.5):
    """Soft tanh saturation normalised to the peak (odd harmonics, a little 'cheap mic / console DAC' edge)."""
    x = np.asarray(x, dtype=np.float64)
    pk = np.abs(x).max()
    if pk <= 0 or drive <= 0:
        return x.astype(np.float32)
    return (np.tanh(drive * x / pk) / math.tanh(drive) * pk).astype(np.float32)


def eq(x, sr, bands):
    """bands: [(kind, f0, q, gain_db)] RBJ biquads, zero-phase (power response, so gains/slopes are doubled)."""
    return _apply(np.asarray(x, dtype=np.float64), [_biquad(k, f, sr, q, g) for k, f, q, g in bands], sr).astype(np.float32)


def ps2(x, sr):
    """PS2-era game voice line: 22.05 kHz band-limit, gentle 12-bit crush, light saturation, small hard room."""
    y = band_limit(x, sr, 22050)
    y = eq(y, sr, [("hp", 90, 0.707, 0), ("peak", 2500, 0.8, 1.0)])
    y = crush(saturate(y, 1.3), sr, 12)
    return room(y, sr, rt60=0.28, wet=0.11, predelay_ms=8, seed=11, duck_db=22, release_ms=50)


def cutscene(x, sr):
    """PS2 cutscene narrator: 22.05 kHz band-limit, warm low end, subtle 12-bit crush, a slightly bigger room."""
    y = band_limit(x, sr, 22050)
    y = eq(y, sr, [("hp", 60, 0.707, 0), ("peak", 140, 0.9, 1.2), ("peak", 3000, 0.9, 0.6)])
    y = crush(saturate(y, 1.15), sr, 12)
    return room(y, sr, rt60=0.42, wet=0.13, predelay_ms=14, seed=23, lp_hz=4500, duck_db=22, release_ms=60)


def npc(x, sr):
    """Background-NPC bark: 16 kHz band, 300 Hz-6 kHz 'console speaker' EQ, 10-bit crush, tiny room."""
    y = band_limit(x, sr, 16000)
    y = eq(y, sr, [("hp", 300, 0.707, 0), ("lp", 6000, 0.707, 0), ("peak", 1500, 0.9, 1.5)])
    y = crush(saturate(y, 1.8), sr, 10)
    return room(y, sr, rt60=0.18, wet=0.07, predelay_ms=4, seed=5)


def doc(x, sr):
    """Mockumentary interview room: slight warmth, a dry small room, no lo-fi."""
    y = eq(x, sr, [("peak", 160, 0.9, 0.8), ("peak", 4200, 1.0, 0.5)])
    return room(y, sr, rt60=0.22, wet=0.06, predelay_ms=6, seed=31)


def bro(x, sr):
    """Podcast / phone-in-hand 'finance bro': close, saturated, forward presence, no room."""
    y = eq(x, sr, [("hp", 110, 0.707, 0), ("peak", 200, 0.9, 0.8), ("peak", 4000, 0.9, 1.5)])
    return saturate(y, 1.9)


def dry(x, sr):
    """'AI-video cutscene' dialogue colour: dull and dry, no room. Matched to the spectral tilt measured on three
    reference shorts (99.9 % of the voice energy below 4.3-5.5 kHz, 4-8 kHz about 24-27 dB under the total, almost
    nothing above 8 kHz): 16 kHz band-limit, a gentle low-pass at 5 kHz, a little low-mid body."""
    y = band_limit(x, sr, 16000)
    return eq(y, sr, [("hp", 70, 0.707, 0), ("lp", 5200, 0.6, 0), ("peak", 220, 0.9, 1.0)])


def maxim(x, sr):
    """PS2-cutscene ('maxim') dialogue colour, matched to four reference shorts measured in
    docs/research/maxim-audio.md: the same dull top as `dry` (16 kHz band-limit, soft 5.2 kHz low-pass: 99.9 % of the
    energy under ~4.5-5.7 kHz), but less low-mid weight and more 1-2 kHz than `dry` (refs: 100-300 Hz -6..-10 dB of
    the total and 1-2 kHz -8..-13 dB; Kokoro through `dry`: -3.7 and -13.5). No room, crush or saturation: the
    references show no measurable room on the voice. eq() gains are power, so 1.25 = +2.5 dB, -1.0 = -2 dB."""
    y = band_limit(x, sr, 16000)
    return eq(y, sr, [("hp", 80, 0.707, 0), ("peak", 210, 0.8, -1.0), ("peak", 1500, 0.7, 1.25), ("lp", 5200, 0.6, 0)])


def clean(x, sr):
    """Gentle polish only (the `*-clean` presets): 70 Hz high-pass, +0.8 dB of body at 180 Hz, -1 dB around 3.2 kHz
    where Kokoro's male voices get edgy, a soft low-pass at 11 kHz (eq() gains are power, so 0.4 here = +0.8 dB).
    No band-limit, crush, saturation or room; compression is the mastering's."""
    return eq(x, sr, [("hp", 70, 0.707, 0), ("peak", 180, 0.9, 0.4), ("peak", 3200, 1.2, -0.5), ("lp", 11000, 0.5, 0)])


FX = {"clean": clean, "robot": robot, "dry": dry, "maxim": maxim, "radio": radio, "ps2": ps2, "cutscene": cutscene, "npc": npc, "doc": doc, "bro": bro,
      "room": lambda x, sr: room(x, sr)}


def apply_fx(x, sr, spec):
    """Apply an fx name or a chain 'a+b' (left to right). Unknown names are ignored."""
    for name in str(spec or "").split("+"):
        f = FX.get(name.strip())
        if f:
            x = f(x, sr)
    return x
