"""Library of original music beds for the PS2-cutscene shorts (audio profile "ps2cutscene": the `maxim` and `met-me`
directors), stored OUTSIDE the repo under ~/VideoStudio/assets/music/ with a manifest, and made on command.

What the beds should sound like (docs/research/reference-music.md): a slowed + reverb, dreamy, melancholic electronic
loop. A pulsing eighth-note synth-pluck / keys chord texture drenched in reverb over a loud sustained sub bass that moves
with each chord (one chord per bar, a four-bar minor-key loop), maj7/add9 colours, no drums, ~108-117 bpm, slightly off
concert pitch, low-passed at ~5 kHz, near-mono (L/R correlation ~0.86), level steady from the first frame.

Sources, in order of preference (each track's licence is in the manifest; CREDITS.txt lists required credits):
  acestep  ACE-Step 1.5 turbo (MIT code, MIT weights; the model card allows commercial use of outputs), generated
           locally from a genre/instrument/tempo text prompt (never an artist, title or lyric), always through
           ~/VideoStudio/bin/memguard, then "slowed + reverb" post-processed here (resample, convolution reverb,
           match-EQ to the reference long-term spectrum, 5 kHz wall, M/S width).
  cc0      free-licensed recordings (CC0 / public domain / CC-BY with the credit recorded) put through the same chain.
Fallback: music_sting.synth_bed (numpy), with one printed line, whenever the library is missing or empty.

Every accepted track passes an originality gate: chroma similarity (harmony band and melody band, all 12
transpositions, tempo scales 0.8-1.25) against the reference music stems must stay below ORIGINALITY_MAX.

    python engine/music_library.py list
    python engine/music_library.py build --mood cutscene --n 4 [--refs <dir of reference music stems>] [--seed 1]
    python engine/music_library.py import --mood cutscene --file x.mp3 --title T --author A --url U --licence CC0 [--credit C]
    python engine/music_library.py check <audio> --refs <dir>          # originality score of any file
    python engine/music_library.py render --mood cutscene --seconds 30 --out bed.m4a [--track ID]
"""
import argparse
import datetime
import fractions
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

SR = 44100
HOME = Path(os.environ.get("STUDIO_HOME", Path.home() / "VideoStudio")).expanduser()
ENGINE = Path(__file__).resolve().parent
MEMGUARD = HOME / "bin" / "memguard"
ACESTEP_REPO = HOME / "tools" / "acestep"
ACESTEP_PY = ACESTEP_REPO / ".venv" / "bin" / "python"
ACESTEP_CKPT = HOME / "models" / "acestep"
MANIFEST = "manifest.json"
ORIGINALITY_MAX = 0.42   # max 8-s-window centred-chroma cosine vs any reference stem. Calibration (reference-music.md):
                         # the same song re-used across references 0.49-0.72, unrelated music 0.25-0.35; 0.42 sits
                         # halfway with a 0.07 margin each side
CLOSENESS_MAX = 0.9      # max profile distance (0 = the reference average; references 0.37-0.67, old synth bed 1.06-1.57)


def lib_dir():
    return Path(os.environ.get("STUDIO_MUSIC_LIB") or (HOME / "assets" / "music")).expanduser()


# ----------------------------------------------------------------------------------------------- moods (recipes)
# Prompts describe genre / instruments / tempo / mood only. Generation tempo x slow = output tempo.
MOODS = {
    "cutscene": {
        "about": "Kosher-Capital-style met-me bed: slowed + reverb dreamy melancholic synth-pluck pulse over sub bass, no drums",
        "caption": "dreamy melancholic electronic instrumental, slowed and reverb aesthetic, pulsing staccato synth pluck chords "
                   "on every eighth note, warm deep sub bass holding long notes, airy soft pad, beatless ambient, washed-out "
                   "muffled lo-fi texture, nostalgic, emotional, cinematic, minor key",
        "bpm": 128, "key": "B minor", "slow": 0.86, "verb": 0.30, "rt60": 2.6, "width": 0.55, "lp": 5200.0,
    },
    "maxim": {
        "about": "Luca-Maxim-style PS2 cutscene bed: darker, glassier slowed + reverb arpeggio over sub bass, no drums",
        "caption": "dark ethereal electronic instrumental, slowed and reverb aesthetic, repeating soft synth arpeggio of eighth "
                   "notes, glassy bell plucks, deep sustained sub bass, hazy pads, beatless, dreamy, melancholic, late night, "
                   "lo-fi muffled, minor key",
        "bpm": 124, "key": "D minor", "slow": 0.88, "verb": 0.32, "rt60": 2.8, "width": 0.5, "lp": 5200.0,
    },
    "hustle-slowed": {
        "about": "Penn/entrepreneur parody: playlist-style slowed + reverb ethereal electronic, soft muffled breakbeat, wordless vocal pads",
        "caption": "slowed and reverb ethereal electronic instrumental, sad dreamy synth chords, soft muffled breakbeat drums, "
                   "pitched-down wordless vocal pad, deep 808 sub bass, heavy hall reverb, night drive, emotional, nostalgic, lo-fi",
        "bpm": 140, "key": "A minor", "slow": 0.80, "verb": 0.40, "rt60": 3.4, "width": 0.6, "lp": 5000.0, "drums": True,
    },
}
ALIASES = {"kosher": "cutscene", "met-me": "cutscene", "metme": "cutscene", "ps2-cutscene": "maxim", "hustle": "hustle-slowed",
           "slowed": "hustle-slowed", "penn": "hustle-slowed"}
STYLE_MOOD = {"met-me": "cutscene", "ps2-cutscene": "maxim", "maxim": "maxim"}


def canon_mood(name):
    n = str(name or "").strip().lower()
    n = ALIASES.get(n, n)
    return n if n in MOODS else None


def mood_for(spec, music=None):
    """Library mood for a spec: music["bed"] if it names one, else by the director style (met-me -> cutscene,
    ps2-cutscene -> maxim), else cutscene."""
    m = music if isinstance(music, dict) else (spec or {}).get("music") or {}
    if isinstance(m, dict):
        b = canon_mood(m.get("bed"))
        if b:
            return b
    st = str(((spec or {}).get("director") or {}).get("style") or "").lower()
    return STYLE_MOOD.get(st, "cutscene")


# ----------------------------------------------------------------------------------------------- DSP helpers
def to_stereo(x):
    x = np.asarray(x, dtype=np.float64)
    if x.ndim == 1:
        x = x[:, None]
    if x.shape[1] == 1:
        x = np.repeat(x, 2, 1)
    return x[:, :2]


def read_audio(path):
    """(n, 2) float64 at SR from any file (ffmpeg decode)."""
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"],
                       capture_output=True, check=True)
    return np.frombuffer(r.stdout, dtype="<f4").reshape(-1, 2).astype(np.float64)


def write_audio(path, x, codec=None):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    ext = path.suffix.lower()
    args = {".flac": ["-c:a", "flac"], ".m4a": ["-c:a", "aac", "-b:a", "256k"], ".wav": ["-c:a", "pcm_s16le"]}.get(ext, [])
    tmp = path.with_name(path.stem + ".part" + ext)
    p = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", *args, str(tmp)],
                         stdin=subprocess.PIPE)
    p.stdin.write(np.clip(to_stereo(x), -1, 1).astype("<f4").tobytes())
    p.stdin.close()
    if p.wait() != 0:
        raise RuntimeError(f"encode failed: {path}")
    os.replace(tmp, path)
    return path


def resample(x, ratio):
    """Resample by output/input length ratio (polyphase, scipy)."""
    from scipy.signal import resample_poly
    fr = fractions.Fraction(ratio).limit_denominator(400)
    return np.stack([resample_poly(x[:, c], fr.numerator, fr.denominator) for c in range(x.shape[1])], 1)


def _fft_filter(x, gain_fn):
    """Zero-phase filter of the whole signal: gain_fn(freqs) -> linear gain."""
    n = x.shape[0]
    nf = 1 << (n - 1).bit_length()
    f = np.fft.rfftfreq(nf, 1 / SR)
    g = gain_fn(f)
    return np.stack([np.fft.irfft(np.fft.rfft(x[:, c], nf) * g, nf)[:n] for c in range(x.shape[1])], 1)


def lowpass(x, fc, order=8):
    return _fft_filter(x, lambda f: 1 / np.sqrt(1 + (f / fc) ** (2 * order)))


def reverb_ir(rt60, seed=0, secs=None, predelay=0.025):
    """Synthetic stereo hall IR: decorrelated noise with an exponential decay (high band decays twice as fast), a few
    early reflections, unit energy per channel."""
    rnd = np.random.RandomState(seed)
    secs = secs or min(5.0, 1.3 * rt60)
    n = int(secs * SR)
    t = np.arange(n) / SR
    ir = np.zeros((n, 2))
    for c in range(2):
        lo = _fft_filter(rnd.normal(0, 1, (n, 1)), lambda f: 1 / np.sqrt(1 + (f / 1500.0) ** 4))[:, 0]
        hi = rnd.normal(0, 1, n) - lo
        ir[:, c] = lo * np.exp(-6.9 * t / rt60) + 0.5 * hi * np.exp(-6.9 * t / (0.5 * rt60))
        for k in range(6):
            i = int((0.007 + 0.011 * k + rnd.uniform(0, 0.006)) * SR)
            ir[i, c] += rnd.uniform(0.3, 0.7) * (0.8 ** k)
    pd = int(predelay * SR)
    ir = np.concatenate([np.zeros((pd, 2)), ir])
    return ir / np.sqrt((ir ** 2).sum(0, keepdims=True))


def reverb(x, rt60, mix, seed=0):
    from scipy.signal import fftconvolve
    ir = reverb_ir(rt60, seed)
    wet = np.stack([fftconvolve(x[:, c], ir[:, c])[:len(x)] for c in range(2)], 1)
    rd, rw = np.sqrt(np.mean(x ** 2)) + 1e-12, np.sqrt(np.mean(wet ** 2)) + 1e-12
    return np.sqrt(1 - mix) * x + np.sqrt(mix) * wet * rd / rw


# Long-term music-stem spectrum of the references (third-octave band shares in dB, the Kosher Capital clip counted twice),
# from the demucs music stems. Used only as a match-EQ target after 3-band smoothing (no song-specific notches).
TARGET_CENTERS = [25.0 * 2 ** (i / 3) for i in range(29)]
TARGET_DB = [-30.8, -26.6, -11.7, -4.7, -6.5, -11.9, -24.2, -17.0, -12.8, -16.3, -17.7, -14.9, -15.2, -19.0, -18.3, -16.9,
             -21.0, -22.2, -25.4, -24.8, -24.6, -23.0, -24.9, -29.5, -53.4, -55.6, -58.1, -61.8, -63.7]


def third_octave_db(x):
    from scipy.signal import welch
    f, P = welch(x.mean(1), SR, nperseg=16384)
    tot = P.sum() + 1e-20
    return np.array([10 * np.log10(P[(f >= c / 2 ** (1 / 6)) & (f < c * 2 ** (1 / 6))].sum() / tot + 1e-14) for c in TARGET_CENTERS])


def _smooth3(v):
    v = np.asarray(v, float)
    return np.convolve(np.pad(v, 1, mode="edge"), np.ones(3) / 3, "valid")


def match_eq(x, max_db=8.0, upto=5000.0):
    """Tilt the long-term spectrum toward the (smoothed) reference curve, corrections capped at +-max_db, only up to
    `upto` Hz (the wall low-pass handles the top). Two passes."""
    tgt = _smooth3(TARGET_DB)
    lc = np.log(TARGET_CENTERS)
    for _ in range(2):
        cur = _smooth3(third_octave_db(x))
        d = np.clip(tgt - cur, -max_db, max_db)
        d[np.array(TARGET_CENTERS) > upto] = 0.0
        d -= np.average(d, weights=10 ** (tgt / 10))  # keep overall level

        def g(f, d=d):
            lf = np.log(np.clip(f, TARGET_CENTERS[0], TARGET_CENTERS[-1]))
            return 10 ** (np.interp(lf, lc, d) / 20)
        x = _fft_filter(x, g)
    return x


def set_width(x, width):
    mid, side = x.mean(1, keepdims=True), (x[:, :1] - x[:, 1:]) / 2
    return np.concatenate([mid + width * side, mid - width * side], 1)


def slowed_reverb(x, sr_in, rc, seed=0):
    """The "slowed + reverb" chain: play at rc['slow'] speed (pitch and tempo down together), hall reverb, match-EQ,
    5 kHz wall, narrow image, peak 0.6."""
    x = to_stereo(x)
    x = resample(x, (SR / float(rc.get("slow", 1.0))) / sr_in)   # n_out = n_in * SR / (sr_in * slow)
    x = x - x.mean(0, keepdims=True)
    x = reverb(x, rc.get("rt60", 2.6), rc.get("verb", 0.3), seed)
    x = match_eq(x, upto=float(rc.get("eq_upto", 5000.0)))
    x = lowpass(x, rc.get("lp", 5200.0), order=8)
    if rc.get("air", 0):  # tape/codec air: band noise 3-10 kHz, rc['air'] dB under the music (the refs' top octave)
        rnd = np.random.RandomState(seed + 99)
        nz = _fft_filter(rnd.normal(0, 1, x.shape), lambda f: ((f > 3000) & (f < 10000)).astype(float))
        x = x + nz / (np.sqrt(np.mean(nz ** 2)) + 1e-12) * np.sqrt(np.mean(x ** 2)) * 10 ** (-float(rc["air"]) / 20)
    x = _fft_filter(x, lambda f: 1 / np.sqrt(1 + (22.0 / np.maximum(f, 1e-3)) ** 8))   # rumble below 20 Hz
    x = set_width(x, rc.get("width", 0.55))
    return x / (np.abs(x).max() + 1e-12) * 0.6


# ----------------------------------------------------------------------------------------------- measurements
# features() of the demucs music stems of the five reference clips, averaged (Kosher Capital counted twice). The references
# themselves score 0.37-0.67 against it; our old synth bed 1.06-1.57.
PROFILE = {"b20": -2.705, "b60": -7.36, "b120": -9.92, "b250": -10.858, "b500": -13.0, "b1000": -17.829, "b2000": -18.548,
           "b4000": -26.594, "b8000": -54.35, "corr": 0.857, "pulse": 0.419, "envdepth": 10.074}
PROFILE_SCALE = {"b20": 3, "b60": 3, "b120": 3, "b250": 3, "b500": 3, "b1000": 3, "b2000": 3, "b4000": 4, "b8000": 20,
                 "corr": 0.08, "pulse": 0.12, "envdepth": 3.0}
BANDS = [(20, 60), (60, 120), (120, 250), (250, 500), (500, 1000), (1000, 2000), (2000, 4000), (4000, 8000), (8000, 16000)]


def _flux_env(m, hop=256, nfft=1024):
    from scipy.signal import stft
    _, _, Z = stft(m, SR, nperseg=nfft, noverlap=nfft - hop, boundary=None, padded=False)
    S = np.log1p(100 * np.abs(Z))
    return np.maximum(0, np.diff(S, axis=1)).sum(0)


def features(x):
    """Timbre / pulse / dynamics features (numpy+scipy only, no melody): band shares, L/R correlation, pulse strength
    (onset-envelope autocorrelation peak at 0.2-1.2 s), envelope depth (p90-p10 of 46 ms RMS, dB)."""
    from scipy.signal import welch
    x = to_stereo(x)
    m = x.mean(1)
    f, P = welch(m, SR, nperseg=8192)
    tot = P.sum() + 1e-20
    out = {f"b{a}": float(10 * np.log10(P[(f >= a) & (f < b)].sum() / tot + 1e-12)) for a, b in BANDS}
    L, R = x[:, 0], x[:, 1]
    out["corr"] = float(np.corrcoef(L, R)[0, 1]) if L.std() > 0 and R.std() > 0 else 1.0
    e = _flux_env(m)
    e = e - e.mean()
    ac = np.correlate(e, e, "full")[len(e) - 1:]
    ac /= ac[0] + 1e-12
    lag = np.arange(len(ac)) * 256 / SR
    out["pulse"] = float(ac[(lag > 0.2) & (lag < 1.2)].max())
    fr = 2048
    r = np.sqrt(np.convolve(m ** 2, np.ones(fr) / fr, "valid")[::512] + 1e-18)
    rdb = 20 * np.log10(r)
    out["envdepth"] = float(np.percentile(rdb, 90) - np.percentile(rdb, 10))
    return out


def estimate_bpm(x, lo=70.0, hi=150.0):
    """Tempo (bpm) from the onset-envelope autocorrelation peak in [lo, hi]."""
    e = _flux_env(to_stereo(x).mean(1)[: int(60 * SR)])
    e = e - e.mean()
    ac = np.correlate(e, e, "full")[len(e) - 1:]
    lag = np.arange(len(ac)) * 256 / SR
    sel = (lag >= 60 / hi) & (lag <= 60 / lo)
    bpm = 60 / lag[sel]
    prior = np.exp(-0.5 * (np.log2(bpm / 110.0) / 0.6) ** 2)   # log-Gaussian tempo prior (the genre sits near 110)
    return float(bpm[int(np.argmax(ac[sel] * prior))])


def closeness(x, profile=None):
    """RMS of z-scored feature differences to the reference profile (0 = the reference average)."""
    p = profile or PROFILE
    f = features(x)
    d = {k: (f[k] - p[k]) / s for k, s in PROFILE_SCALE.items() if k in p}
    return float(np.sqrt(np.mean([v * v for v in d.values()]))), f


def chroma(x, band=(80.0, 1000.0), hop_s=0.1, smooth=3, down=2, centre=True):
    """Pitch-class profile sequence (12, T) of a stereo signal: STFT at 22.05 kHz, bins in `band` folded to pitch classes,
    frame-normalised, smoothed over `smooth` frames, every `down`-th frame (0.2 s). centre=True subtracts each pitch
    class's mean over the clip (removes the key profile, keeps the chord/melody movement) before the final
    normalisation; without it every minor-key loop looks alike (0.97+)."""
    from scipy.signal import stft, resample_poly
    m = resample_poly(to_stereo(x).mean(1), 1, 2)
    sr = SR / 2
    hop = int(hop_s * sr)
    _, _, Z = stft(m, sr, nperseg=8192, noverlap=8192 - hop, boundary=None, padded=False)
    f = np.fft.rfftfreq(8192, 1 / sr)
    sel = (f >= band[0]) & (f < band[1])
    pc = np.mod(np.round(12 * np.log2(f[sel] / 440.0)) + 9, 12).astype(int)
    A = np.abs(Z[sel]) ** 0.5
    C = np.zeros((12, A.shape[1]))
    np.add.at(C, pc, A)
    C /= np.linalg.norm(C, axis=0, keepdims=True) + 1e-9
    if smooth > 1:
        k = np.ones(smooth) / smooth
        C = np.stack([np.convolve(r, k, "same") for r in C])
    C = C[:, ::down]
    if centre:
        C = C - C.mean(1, keepdims=True)
    return C / (np.linalg.norm(C, axis=0, keepdims=True) + 1e-9)


def chroma_similarity(cand, ref, win_s=8.0, frame_s=0.2, scales=None):
    """Best mean cosine between any `win_s` window of cand and of ref over 12 transpositions and tempo scales
    (cand time-stretched by each scale). Inputs: chroma() outputs."""
    from scipy.signal import fftconvolve
    W = int(round(win_s / frame_s))
    scales = scales if scales is not None else np.arange(0.80, 1.2501, 0.05)
    best = 0.0
    if ref.shape[1] < W:
        return 0.0
    for s in scales:
        T = int(cand.shape[1] * s)
        if T < W:
            continue
        src = np.linspace(0, cand.shape[1] - 1, T)
        Cs = np.stack([np.interp(src, np.arange(cand.shape[1]), r) for r in cand])
        Cs /= np.linalg.norm(Cs, axis=0, keepdims=True) + 1e-9
        for k in range(12):
            S = np.roll(Cs, k, axis=0).T @ ref
            D = fftconvolve(S, np.eye(W) / W, mode="valid")
            best = max(best, float(D.max()))
    return best


def originality(x, ref_dir):
    """{"harm": max sim, "mel": max sim, "worst_ref": name, "ok": bool} against every *.wav / *.flac in ref_dir (the
    reference music stems; they are never copied anywhere)."""
    refs = sorted([p for p in Path(ref_dir).expanduser().rglob("*") if p.suffix.lower() in (".wav", ".flac")])
    if not refs:
        return None
    ch, cm = chroma(x), chroma(x, band=(400.0, 2500.0))
    res = {"harm": 0.0, "mel": 0.0, "worst_ref": None}
    for p in refs:
        r = read_audio(p)
        h, mel = chroma_similarity(ch, chroma(r)), chroma_similarity(cm, chroma(r, band=(400.0, 2500.0)))
        if max(h, mel) > max(res["harm"], res["mel"]):
            res["worst_ref"] = p.parent.name + "/" + p.name
        res["harm"], res["mel"] = round(max(res["harm"], h), 3), round(max(res["mel"], mel), 3)
    res["ok"] = max(res["harm"], res["mel"]) <= ORIGINALITY_MAX
    return res


# ----------------------------------------------------------------------------------------------- loops
def _bands_frames(x, hop_s=0.25):
    from scipy.signal import stft
    m = x.mean(1)
    hop = int(hop_s * SR)
    f, _, Z = stft(m, SR, nperseg=4096, noverlap=4096 - hop, boundary=None, padded=False)
    edges = [30 * 2 ** (i / 2) for i in range(16)]
    B = np.stack([(np.abs(Z[(f >= a) & (f < b)]) ** 2).sum(0) for a, b in zip(edges[:-1], edges[1:])])
    return np.log10(B + 1e-10)


def find_loop(x, bpm, min_s=12.0, max_s=32.0, head=2.0, tail=5.0, xf=0.5):
    """Musical loop points (a, b) in seconds: b - a a whole number of bars (4/4 at `bpm`) in [min_s, max_s], both on the
    beat grid (phase from the onset envelope), chosen where the 2 s after a and after b look most alike (band energy
    and chroma) and the level is steady. Avoids the first `head` s and the last `tail` s (intros/endings)."""
    beat = 60.0 / bpm
    bar = 4 * beat
    dur = len(x) / SR
    e = _flux_env(x.mean(1))
    fr = SR / 256
    phases = np.linspace(0, beat, 16, endpoint=False)
    sc = [sum(e[int((p + k * beat) * fr)] for k in range(int((dur - p) / beat)) if int((p + k * beat) * fr) < len(e)) for p in phases]
    ph = float(phases[int(np.argmax(sc))])
    Bf = _bands_frames(x)
    Cf = chroma(x, hop_s=0.125, smooth=3, down=2)        # 0.25 s frames
    lv = Bf.max(0)
    med = np.median(lv)

    def frames(t):
        return int(t / 0.25)
    best = None
    grid = [ph + k * beat for k in range(int(dur / beat)) if head <= ph + k * beat]
    for a in grid:
        for nb in range(int(np.ceil(min_s / bar)), int(max_s / bar) + 1):
            b = a + nb * bar
            if b + max(2.0, xf) > dur - tail:
                break
            ia, ib = frames(a), frames(b)
            if ib + 8 > Bf.shape[1] or ib + 8 > Cf.shape[1]:
                break
            d1 = float(np.mean(np.abs(Bf[:, ia:ia + 8] - Bf[:, ib:ib + 8])))
            d2 = 1 - float(np.mean(np.sum(Cf[:, ia:ia + 8] * Cf[:, ib:ib + 8], 0)))
            low = max(0.0, med - 0.5 - lv[ia:ib].min())     # a quiet hole inside the loop (break / ending)
            score = d1 + 3 * d2 + low - 0.002 * (b - a)
            if best is None or score < best[0]:
                best = (score, a, b)
    if best is None:
        return None
    return round(best[1], 4), round(best[2], 4), round(best[0], 4)


def tile(x, total, a, b, start=None, xf=0.5):
    """(round(total*SR), 2): play from `start` (default a) to b, then jump back to a with an equal-power crossfade of
    `xf` s between the material running on past b and the material at a; repeat. Seamless and click-free."""
    n = int(round(total * SR))
    ia, ib = int(round(a * SR)), int(round(b * SR))
    s = ia if start is None else int(round(start * SR))
    f = int(round(xf * SR))
    if ib + f > len(x):
        f = max(0, len(x) - ib)
    out = np.zeros((n, 2))
    pos = 0
    seg = x[s:ib]
    t = np.linspace(0, np.pi / 2, f)[:, None] if f else None
    first = True
    while pos < n:
        if not first:
            seg = x[ia:ib].copy()
            if f:
                seg[:f] = seg[:f] * np.sin(t) + x[ib:ib + f] * np.cos(t)
        k = min(len(seg), n - pos)
        out[pos:pos + k] = seg[:k]
        pos += k
        first = False
        if len(seg) == 0:
            break
    return out


# ----------------------------------------------------------------------------------------------- dreamwave synth
# An original numpy arrangement in the reference genre: one chord per bar, eighth-note synth-pluck chord pulse with
# accents, a sub bass on the bar root, a soft pad, a sparse seeded bell figure, all through the slowed + reverb chain.
# Progressions are scale-degree recipes in natural minor (0 = i). None is the reference loop's i-v-III-VII.
DW_PROGS = {
    "cutscene": [[(0, "m9"), (8, "maj7"), (5, "m7"), (10, "sus2")],     # i9 - VImaj7 - iv7 - VIIsus2
                 [(8, "maj7"), (10, "6"), (0, "m9"), (0, "m9")],       # VImaj7 - VII6 - i9 - i9
                 [(0, "m9"), (3, "maj7"), (8, "maj7"), (5, "m9")]],    # i9 - IIImaj7 - VImaj7 - iv9
    "maxim": [[(0, "m9"), (5, "m9"), (8, "maj7"), (8, "maj7")],         # i9 - iv9 - VImaj7 - VImaj7
              [(5, "m7"), (8, "maj7"), (0, "m9"), (10, "sus2")]],       # iv7 - VImaj7 - i9 - VIIsus2
    "hustle-slowed": [[(8, "maj7"), (0, "m9"), (5, "m7"), (3, "maj7")],  # VImaj7 - i9 - iv7 - IIImaj7
                      [(0, "m9"), (8, "maj9"), (3, "maj7"), (10, "6")]],  # i9 - VImaj9 - IIImaj7 - VII6
}
DW_SHAPES = {"m9": [0, 3, 7, 10, 14], "m7": [0, 3, 7, 10], "maj7": [0, 4, 7, 11], "maj9": [0, 4, 7, 11, 14],
             "sus2": [0, 2, 7, 12], "6": [0, 4, 7, 9]}
DW_RHYTHMS = [[1, 1, 1, 1, 1, 1, 1, 1], [1, 1, 0, 1, 1, 1, 0, 1], [2, 0, 1, 1, 2, 0, 1, 1], [1, 1, 1, 0, 1, 1, 2, 0]]
DW_TONIC = {"cutscene": 47, "maxim": 50, "hustle-slowed": 45}    # B2, D3, A2 before slowing


def _hz(m):
    return 440.0 * 2 ** ((m - 69) / 12.0)


def _voicing(root_pc_midi, shape, lo=52, hi=72):
    """Close voicing of the chord tones inside [lo, hi), root left to the bass."""
    out = []
    for iv in DW_SHAPES[shape][1:]:
        m = root_pc_midi + iv
        while m < lo:
            m += 12
        while m >= hi:
            m -= 12
        out.append(m)
    return sorted(set(out))


def _pluck(f, dur, rnd, bright=1.0):
    n = int(dur * SR)
    t = np.arange(n) / SR
    x = np.zeros(n)
    for det in (-0.06, 0.06):
        fd = f * 2 ** (det / 12)
        ph = 2 * np.pi * fd * t + rnd.uniform(0, 2 * np.pi)
        for h in range(1, 14):
            if fd * h > 12000:
                break
            # harmonic amplitudes decay with time faster for higher harmonics (a filter envelope)
            x += np.sin(h * ph) / h * np.exp(-t * (1.5 + 5.0 * (h - 1) / bright))
    env = np.minimum(1, t / 0.006) * (0.6 + 0.4 * np.exp(-t / 0.2)) * np.clip((dur - t) / 0.06, 0, 1)
    return x * env / 2


def _pad(notes, dur, rnd):
    n = int(dur * SR)
    t = np.arange(n) / SR
    x = np.zeros(n)
    for m in notes:
        for det in (-0.1, 0.0, 0.1):
            ph = 2 * np.pi * _hz(m) * 2 ** (det / 12) * t + rnd.uniform(0, 2 * np.pi)
            for h in range(1, 7):
                x += np.sin(h * ph) / h ** 1.6
    env = np.minimum(1, t / 0.6) * np.clip((dur - t) / 0.8, 0, 1)
    return x * env / max(1, 3 * len(notes))


def _sub(m, dur):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = _hz(m)
    x = np.sin(2 * np.pi * f * t) + 0.15 * np.sin(4 * np.pi * f * t)
    return x * np.minimum(1, t / 0.03) * np.clip((dur - t) / 0.25, 0, 1)


def _bell(m, dur):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = _hz(m)
    x = np.sin(2 * np.pi * f * t + 1.2 * np.exp(-t / 0.3) * np.sin(2 * np.pi * 3.5 * f * t))
    return x * np.minimum(1, t / 0.003) * np.exp(-t / 0.9)


def _drum(kind, rnd):
    if kind == "k":
        n = int(0.35 * SR)
        t = np.arange(n) / SR
        f = 48 + 70 * np.exp(-t / 0.03)
        return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.12)
    if kind == "s":
        n = int(0.3 * SR)
        t = np.arange(n) / SR
        nz = _fft_filter(rnd.normal(0, 1, (n, 1)), lambda f: ((f > 400) & (f < 4000)).astype(float))[:, 0]
        return (0.6 * nz / (np.abs(nz).max() + 1e-9) + 0.4 * np.sin(2 * np.pi * 190 * t)) * np.exp(-t / 0.07)
    n = int(0.06 * SR)
    t = np.arange(n) / SR
    nz = _fft_filter(rnd.normal(0, 1, (n, 1)), lambda f: (f > 5000).astype(float))[:, 0]
    return nz / (np.abs(nz).max() + 1e-9) * np.exp(-t / 0.015)


def synth_dreamwave(mood, seed=1, bpm=None, bars=4):
    """(stereo float, bpm after slowing, (a, b) loop) of an original dreamwave loop for `mood`. Rendered three times in a
    row before the slowed + reverb chain; the loop is the middle pass (its reverb tails carry over seamlessly)."""
    rc = MOODS[mood]
    rnd = np.random.RandomState(seed)
    progs = DW_PROGS[mood]
    prog = progs[seed % len(progs)]
    bpm = float(bpm or rc["bpm"])
    beat = 60.0 / bpm
    bar = 4 * beat
    tonic = DW_TONIC[mood] + int(rnd.randint(-2, 3))
    L = bars * bar
    passes = 3
    n = int((passes * L + 4.0) * SR)
    y = np.zeros((n, 2))

    def put(sig, t, gain, pan=0.0):
        i = int(round(t * SR))
        if i < 0:
            sig, i = sig[-i:], 0
        j = min(n, i + len(sig))
        if j <= i:
            return
        y[i:j, 0] += sig[:j - i] * gain * np.sqrt(0.5 * (1 - pan))
        y[i:j, 1] += sig[:j - i] * gain * np.sqrt(0.5 * (1 + pan))
    accents = [1.0, 0.8, 0.88, 0.8, 0.95, 0.8, 0.88, 0.82]
    motif = [(int(rnd.randint(8)), int(rnd.randint(5))) for _ in range(3)]
    rhythm = DW_RHYTHMS[seed % len(DW_RHYTHMS)]   # eighth-note slots: 0 rest, 1 one eighth, 2 held for two   # seeded bell figure: (eighth, chord tone)
    for p in range(passes):
        for k in range(bars):
            deg, shape = prog[k % len(prog)]
            root = tonic + deg
            t0 = p * L + k * bar
            voi = _voicing(root, shape)
            voi2 = _voicing(root, shape, 55, 77)          # second half of the bar: the next inversion up (top line moves)
            for e in range(8):
                if not rhythm[e]:
                    continue
                acc = accents[e] * (0.8 + 0.3 * rnd.rand())
                tj = rnd.uniform(-0.012, 0.012)
                for i_m, m in enumerate(voi if e < 4 else voi2):
                    put(_pluck(_hz(m), beat * 0.5 * rhythm[e], rnd, bright=2.4 + 1.0 * acc), t0 + e * beat / 2 + tj + 0.003 * i_m,
                        0.22 * acc, pan=(i_m / max(1, len(voi) - 1) - 0.5) * 0.5)
            pad = _pad(voi, bar + 0.8, rnd)
            tt = np.arange(len(pad)) / SR
            pad *= 1 - 0.55 * np.exp(-(tt % beat) / (0.4 * beat))   # a soft quarter-note pump on the pad
            put(pad, t0, 0.45)
            b = 24 + root % 12          # sub in C1..B1 (33-62 Hz), ~2.6 semitones lower after slowing
            if b < 27:
                b += 12
            fifth = b + 7 if b + 7 <= 40 else b - 5
            for bt, d, m_ in ((0, 2, b), (2, 1, fifth), (3, 1, b + 12 if b + 12 <= 41 else b)):   # root, fifth, octave
                put(_sub(m_, beat * d * 0.97), t0 + bt * beat, 0.9 if bt == 0 else 0.75)
            if rc.get("drums"):   # muffled half-time breakbeat (kick 1 / 2-and, snare 3, soft 8th hats)
                for pos, kind, g in ((0, "k", 1.0), (2.5, "k", 0.7), (2, "s", 0.8), (3.75, "s", 0.25)):
                    put(_drum(kind, rnd), t0 + pos * beat + rnd.uniform(-0.006, 0.006), 0.5 * g)
                for e in range(8):
                    put(_drum("h", rnd), t0 + e * beat / 2 + rnd.uniform(-0.005, 0.005), 0.06 * (1.0 if e % 2 else 0.6))
            if k % 2 == 1:
                tones = sorted(set(_voicing(root, shape, 72, 86)))
                for e8, ti in motif:
                    put(_bell(tones[ti % len(tones)], 2.0), t0 + e8 * beat / 2, 0.10, pan=rnd.uniform(-0.3, 0.3))
    y = slowed_reverb(y, SR, dict(rc, lp=6000.0, eq_upto=6000.0, air=42.0), seed=seed)
    slow = rc["slow"]
    a, b = L / slow, 2 * L / slow
    return y, bpm * slow, (round(a, 4), round(b, 4))


def build_synth(mood, n=3, seed=1, refs=None, lib=None, log=print):
    lib = Path(lib or lib_dir())
    man = load_manifest(lib)
    out = []
    for i in range(n):
        s = seed + i
        t0 = time.time()
        y, bpm_out, (a, b) = synth_dreamwave(mood, s)
        tid = f"{mood}-dw-s{s}"
        rel = f"{mood}/{tid}.flac"
        write_audio(lib / rel, y)
        clo, feats = closeness(y[int(a * SR):int(b * SR)])
        org = originality(y[int(a * SR):int(b * SR)], refs) if refs else None
        reasons = []
        if clo > CLOSENESS_MAX:
            reasons.append(f"closeness {clo:.2f} > {CLOSENESS_MAX}")
        if org is not None and not org["ok"]:
            reasons.append(f"tracks a reference (chroma {max(org['harm'], org['mel']):.2f} > {ORIGINALITY_MAX})")
        prog = DW_PROGS[mood][s % len(DW_PROGS[mood])]
        ent = {"id": tid, "mood": mood, "source": "synth", "model": "engine/music_library.synth_dreamwave (numpy)",
               "licence": "original, generated by this studio (no third-party material)", "credit": None, "seed": s,
               "recipe": {"progression": prog, "bpm_gen": MOODS[mood]["bpm"], "slow": MOODS[mood]["slow"]},
               "file": rel, "duration": round(len(y) / SR, 2), "loop": [a, b], "start": a, "xfade": 0.5, "bpm": round(bpm_out, 1),
               "closeness": round(clo, 3), "features": {k: round(v, 3) for k, v in feats.items()}, "originality": org,
               "gen_seconds": round(time.time() - t0, 1), "accepted": not reasons, "rejected_because": reasons or None,
               "created": datetime.datetime.now().isoformat(timespec="seconds")}
        upsert(man, ent)
        out.append(ent)
        log(f"  {tid}: {ent['gen_seconds']} s, closeness {ent['closeness']}, originality "
            f"{org and max(org['harm'], org['mel'])}, {'ACCEPTED' if ent['accepted'] else 'rejected: ' + '; '.join(reasons)}")
    save_manifest(man, lib)
    return out


# ----------------------------------------------------------------------------------------------- manifest
def load_manifest(lib=None):
    p = Path(lib or lib_dir()) / MANIFEST
    try:
        d = json.loads(p.read_text())
        return d if isinstance(d, dict) and isinstance(d.get("tracks"), list) else {"version": 1, "tracks": []}
    except (OSError, ValueError):
        return {"version": 1, "tracks": []}


def save_manifest(man, lib=None):
    lib = Path(lib or lib_dir())
    lib.mkdir(parents=True, exist_ok=True)
    tmp = lib / (MANIFEST + ".part")
    tmp.write_text(json.dumps(man, indent=1))
    os.replace(tmp, lib / MANIFEST)
    write_credits(man, lib)


def write_credits(man, lib=None):
    """CREDITS.txt: one line per track that needs or offers a credit (CC-BY must; CC0 courtesy; generated: model note)."""
    lines = ["Music credits for videos that use beds from this library (append the relevant lines to a description).", ""]
    for t in man.get("tracks", []):
        if not t.get("accepted"):
            continue
        if t.get("credit"):
            lines.append(f"{t['id']}: {t['credit']}")
        elif t.get("source") == "acestep":
            lines.append(f"{t['id']}: original music generated locally with ACE-Step 1.5 (MIT); no credit required")
        else:
            lines.append(f"{t['id']}: \"{t.get('title')}\" by {t.get('author')} ({t.get('licence')}, {t.get('url')}); no credit required")
    (Path(lib or lib_dir()) / "CREDITS.txt").write_text("\n".join(lines) + "\n")


def tracks_for(mood, lib=None, man=None):
    lib = Path(lib or lib_dir())
    man = man or load_manifest(lib)
    out = [t for t in man["tracks"] if t.get("mood") == mood and t.get("accepted") and (lib / t["file"]).exists()]
    return sorted(out, key=lambda t: (t.get("closeness", 9), t["id"]))


def pick(mood, key, lib=None, track_id=None, top=4):
    """Deterministic choice for a project: the pinned track id if present, else hash(key) over the `top` closest
    accepted tracks of the mood. None when the library has none."""
    ts = tracks_for(mood, lib)
    if track_id:
        for t in load_manifest(lib)["tracks"]:
            if t["id"] == track_id and (Path(lib or lib_dir()) / t["file"]).exists():
                return t
    if not ts:
        return None
    ts = ts[:top]
    i = int(hashlib.sha1(str(key).encode()).hexdigest()[:8], 16) % len(ts)
    return ts[i]


# ----------------------------------------------------------------------------------------------- studio bed
def speech_from_timeline(tl):
    scs = tl.get("scenes") or []
    speech, closer, last = [], None, None
    for i, s in enumerate(scs):
        for j, p in enumerate(s.get("phrases") or []):
            a, b = s["start"] + p["start"], s["start"] + p["end"]
            speech.append((a, b))
            if i == len(scs) - 1 and j == 0:
                closer = a
            last = b
    return speech, closer, last


def render_bed(track, total, speech=(), closer=None, last_word=None, ride_db=1.5, loop=False, lib=None, intro_db=-2.0, x=None):
    """A library track fitted to `total` s for the mix: tiled on its loop points, 30 ms fade-in with a short rise
    (intro_db over 1.5 s; the references start at full level), +1 dB under the closing line, an outro fade over the
    tail (0.25-1.5 s) ending at digital zero, and the same word-timed ride as the synth bed (music_sting.ride_gain), so
    the QA "ducking pumping" gate reconstructs it exactly."""
    import music_sting
    if x is None:
        x = read_audio(Path(lib or lib_dir()) / track["file"])
    a, b = track["loop"]
    f = int(0.5 * SR)
    y = tile(x, total + (0.5 if loop else 0.0), a, b, start=track.get("start"), xf=track.get("xfade", 0.5))
    if loop:  # seamless file: the 0.5 s past the end is crossfaded (equal power) into the head
        n = int(round(total * SR))
        w = np.linspace(0, np.pi / 2, f)[:, None]
        y[:f] = y[:f] * np.sin(w) + y[n:n + f] * np.cos(w)
        y = y[:n]
    n = len(y)
    t = np.arange(n) / SR
    g = np.ones(n)
    if not loop:
        g *= 10 ** (intro_db * np.clip(1 - t / 1.5, 0, 1) / 20)
        fi = int(0.03 * SR)
        g[:fi] *= np.sin(np.linspace(0, np.pi / 2, fi)) ** 2
        tail = total - (last_word if last_word is not None else total - 1.0)
        fo = max(0.25, min(1.5, 0.8 * tail))
        g *= np.clip((total - t) / fo, 0, 1) ** 1.5
        if closer is not None and 0 < closer < total:
            g *= 1 + (10 ** (1 / 20) - 1) * np.clip((t - closer + 0.4) / 0.8, 0, 1)
    g *= music_sting.ride_gain(n, speech, ride_db)
    y = y * g[:, None]
    if not loop:
        y[-1] = 0.0
    return np.clip(y, -1, 1)


def bed_for_timeline(tl, spec, music, ride_db=1.5, loop=False, lib=None):
    """(stereo float array, info) for a cutscene project from the library, or (None, reason)."""
    lib = Path(lib or lib_dir())
    mood = mood_for(spec, music)
    m = music if isinstance(music, dict) else {}
    key = H_key(spec)
    if m.get("generate"):   # render-time: a fresh dreamwave arrangement for this project (numpy, ~2-3 s, no model)
        seed = int(hashlib.sha1(key.encode()).hexdigest()[:6], 16) % 100000
        y, bpm, (a, b) = synth_dreamwave(mood, seed)
        speech, closer, last = speech_from_timeline(tl)
        tr = {"id": f"{mood}-dw-live-s{seed}", "loop": [a, b], "start": a}
        x = render_bed(tr, float(tl["total"]), speech, closer, last, ride_db, loop, x=y)
        return x, {"mood": mood, "track": tr["id"], "file": None, "source": "synth (render time)", "credit": "",
                   "licence": "original, generated by this studio (no third-party material)"}
    if not (lib / MANIFEST).exists():
        return None, f"no music library at {lib}"
    tr = pick(mood, key, lib, track_id=m.get("track"))
    if tr is None:
        return None, f"no accepted '{mood}' tracks in {lib}"
    speech, closer, last = speech_from_timeline(tl)
    x = render_bed(tr, float(tl["total"]), speech, closer, last, ride_db, loop, lib)
    return x, {"mood": mood, "track": tr["id"], "file": tr["file"], "source": tr.get("source"), "licence": tr.get("licence"),
               "title": tr.get("title"), "author": tr.get("author"), "url": tr.get("url"), "credit": credit_line(tr)}


def credit_line(t):
    """The line to append to a video description for this track ("" when none is needed)."""
    if t.get("credit"):
        return t["credit"]
    if t.get("source") in ("cc0", "pd"):
        return f"Music: \"{t.get('title')}\" by {t.get('author')} (CC0, {t.get('url')}), slowed + reverb edit"
    return ""


def H_key(spec):
    d = (spec or {}).get("director") or {}
    return json.dumps([spec.get("title"), d.get("x"), d.get("seed")], default=str)


def library_digest(lib=None):
    p = Path(lib or lib_dir()) / MANIFEST
    try:
        return hashlib.sha1(p.read_bytes()).hexdigest()[:16]
    except OSError:
        return None


# ----------------------------------------------------------------------------------------------- generation
def acestep_available():
    need = [ACESTEP_PY, ACESTEP_CKPT / "acestep-v15-turbo" / "model.safetensors", ACESTEP_CKPT / "vae",
            ACESTEP_CKPT / "Qwen3-Embedding-0.6B", MEMGUARD]
    miss = [str(p) for p in need if not p.exists()]
    return (not miss), miss


def generate_acestep(jobs, workdir):
    """Run ACE-Step for [{caption,bpm,key,duration,seed,out}] through memguard (one heavy job, 24 GB / 30 % free limits).
    Returns (results list, peak RSS MB or None, return code)."""
    ok, miss = acestep_available()
    if not ok:
        return [], None, f"ACE-Step not installed ({', '.join(miss)})"
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    jf = workdir / "acestep-jobs.json"
    jf.write_text(json.dumps({"repo": str(ACESTEP_REPO), "checkpoints": str(ACESTEP_CKPT), "jobs": jobs}))
    cmd = [str(MEMGUARD), "--max-rss", "24000", "--min-free", "30", "--", "/usr/bin/time", "-l", str(ACESTEP_PY),
           str(ENGINE / "music_acestep_run.py"), str(jf)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    res = [json.loads(line) for line in r.stdout.splitlines() if line.startswith("{")]
    peak = None
    for line in r.stderr.splitlines():
        if "maximum resident set size" in line:
            peak = int(line.split()[0]) / 1e6
    err = None
    if r.returncode != 0:
        tail = [ln for ln in r.stderr.splitlines() if "memguard" in ln or "Error" in ln][-2:]
        err = f"rc {r.returncode}: " + " | ".join(tail)
    return res, peak, err


def process_and_register(raw, sr_in, mood, meta, refs=None, lib=None, seed=0):
    """Slowed + reverb chain, loop points, closeness, originality; writes <lib>/<mood>/<id>.flac and returns the
    manifest entry (accepted or not, with the reasons)."""
    lib = Path(lib or lib_dir())
    rc = MOODS[mood]
    slow = float(meta.get("slow", rc["slow"]))
    y = slowed_reverb(raw, sr_in, dict(rc, slow=slow), seed=seed)
    bpm_out = float(meta["bpm_gen"]) * slow if meta.get("bpm_gen") else estimate_bpm(y)
    lp = find_loop(y, bpm_out) if bpm_out else None
    if lp is None:  # no tempo: loop the middle on 2 s grid
        d = len(y) / SR
        lp = (round(min(2.0, d / 4), 3), round(max(d - 6, d * 0.75), 3), None)
    a, b = lp[0], lp[1]
    clo, feats = closeness(y[int(a * SR):int(b * SR)])
    org = originality(y[int(a * SR):int(b * SR)], refs) if refs else None
    tid = meta["id"]
    rel = f"{mood}/{tid}.flac"
    write_audio(lib / rel, y)
    reasons = []
    if clo > CLOSENESS_MAX:
        reasons.append(f"closeness {clo:.2f} > {CLOSENESS_MAX}")
    if org is not None and not org["ok"]:
        reasons.append(f"tracks a reference (chroma {max(org['harm'], org['mel']):.2f} > {ORIGINALITY_MAX})")
    if b - a < 8:
        reasons.append("loop shorter than 8 s")
    ent = dict(meta, mood=mood, file=rel, duration=round(len(y) / SR, 2), loop=[a, b], start=a, xfade=0.5,
               loop_score=lp[2], bpm=round(bpm_out, 1) if bpm_out else None, closeness=round(clo, 3),
               features={k: round(v, 3) for k, v in feats.items()}, originality=org,
               chain={k: rc[k] for k in ("verb", "rt60", "width", "lp")} | {"slow": slow},
               accepted=not reasons, rejected_because=reasons or None,
               created=datetime.datetime.now().isoformat(timespec="seconds"))
    return ent


def gate(t):
    """Re-apply the acceptance thresholds to a manifest entry's stored measurements (after a threshold change)."""
    reasons = []
    if t.get("closeness", 9) > CLOSENESS_MAX:
        reasons.append(f"closeness {t.get('closeness'):.2f} > {CLOSENESS_MAX}")
    o = t.get("originality")
    if o and max(o["harm"], o["mel"]) > ORIGINALITY_MAX:
        reasons.append(f"tracks a reference (chroma {max(o['harm'], o['mel']):.2f} > {ORIGINALITY_MAX})")
    if o:
        o["ok"] = max(o["harm"], o["mel"]) <= ORIGINALITY_MAX
    lp = t.get("loop") or [0, 0]
    if lp[1] - lp[0] < 8:
        reasons.append("loop shorter than 8 s")
    t["accepted"], t["rejected_because"] = not reasons, reasons or None
    return t


def upsert(man, ent):
    man["tracks"] = [t for t in man["tracks"] if t["id"] != ent["id"]] + [ent]
    return man


def build(mood, n=4, seed=1, refs=None, lib=None, duration=40.0, log=print):
    lib = Path(lib or lib_dir())
    rc = MOODS[mood]
    with tempfile.TemporaryDirectory(prefix="mlib-") as td:
        jobs = [{"caption": rc["caption"], "bpm": rc["bpm"], "key": rc["key"], "duration": duration, "seed": seed + i,
                 "out": str(Path(td) / f"{mood}-{seed + i}.wav")} for i in range(n)]
        t0 = time.time()
        res, peak, err = generate_acestep(jobs, td)
        if err:
            log(f"music library: ACE-Step run stopped ({err}); keeping what finished")
        man = load_manifest(lib)
        out = []
        for j, r in zip(jobs, res[1:] if res and "init_seconds" in res[0] else res):
            if not r.get("ok") or not Path(j["out"]).exists():
                log(f"  seed {j['seed']}: failed {r.get('error')}")
                continue
            raw = read_audio(j["out"])
            tid = f"{mood}-ace-s{j['seed']}"
            meta = {"id": tid, "source": "acestep", "model": "ACE-Step 1.5 turbo (acestep-v15-turbo, no LM), 8 steps, shift 3",
                    "licence": "generated output; ACE-Step 1.5 code MIT, weights MIT (commercial use of outputs allowed)",
                    "url": "https://huggingface.co/ACE-Music/Ace-Step1.5", "prompt": rc["caption"], "seed": j["seed"],
                    "bpm_gen": rc["bpm"], "key_gen": rc["key"], "gen_duration": duration, "gen_seconds": r.get("seconds"),
                    "peak_rss_mb": round(peak) if peak else None, "credit": None}
            ent = process_and_register(raw, SR, mood, meta, refs, lib, seed=j["seed"])
            upsert(man, ent)
            out.append(ent)
            log(f"  {tid}: {r.get('seconds')} s gen, closeness {ent['closeness']}, loop {ent['loop']}, "
                f"originality {ent['originality'] and max(ent['originality']['harm'], ent['originality']['mel'])}, "
                f"{'ACCEPTED' if ent['accepted'] else 'rejected: ' + '; '.join(ent['rejected_because'])}")
        save_manifest(man, lib)
        log(f"music library: {len(out)} '{mood}' tracks in {time.time() - t0:.0f} s (peak RSS {peak and round(peak)} MB)")
        return out


def import_track(mood, file, title, author, url, licence, credit=None, bpm=None, slow=None, refs=None, lib=None, tid=None):
    lic = str(licence).upper().replace(" ", "")
    if not (lic.startswith("CC0") or lic.startswith("PUBLICDOMAIN") or lic.startswith("PD") or lic.startswith("CC-BY") and "NC" not in lic and "ND" not in lic):
        raise SystemExit(f"licence '{licence}' is not commercial-friendly (CC0 / public domain / CC-BY only)")
    if lic.startswith("CC-BY") and not credit:
        raise SystemExit("CC-BY needs --credit (the attribution line to publish)")
    lib = Path(lib or lib_dir())
    raw = read_audio(file)
    tid = tid or f"{mood}-cc0-{hashlib.sha1(Path(file).read_bytes()).hexdigest()[:8]}"
    meta = {"id": tid, "source": "cc0" if lic.startswith(("CC0", "PD", "PUBLIC")) else "cc-by", "title": title, "author": author,
            "url": url, "licence": licence, "credit": credit, "bpm_gen": bpm, "slow": slow or MOODS[mood]["slow"],
            "source_sha1": hashlib.sha1(Path(file).read_bytes()).hexdigest()}
    ent = process_and_register(raw, SR, mood, meta, refs, lib)
    man = upsert(load_manifest(lib), ent)
    save_manifest(man, lib)
    return ent




def main(argv=None):
    ap = argparse.ArgumentParser(description="original music beds for PS2-cutscene shorts")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("list")
    s = sub.add_parser("regate")
    s = sub.add_parser("build"); s.add_argument("--mood", required=True); s.add_argument("--n", type=int, default=4)
    s.add_argument("--seed", type=int, default=1); s.add_argument("--refs"); s.add_argument("--duration", type=float, default=40.0)
    s.add_argument("--source", choices=("acestep", "synth"), default="acestep")
    s = sub.add_parser("import"); s.add_argument("--mood", required=True); s.add_argument("--file", required=True)
    for k in ("title", "author", "url", "licence"):
        s.add_argument("--" + k, required=True)
    s.add_argument("--credit"); s.add_argument("--bpm", type=float); s.add_argument("--slow", type=float); s.add_argument("--refs"); s.add_argument("--id")
    s = sub.add_parser("check"); s.add_argument("file"); s.add_argument("--refs", required=True)
    s = sub.add_parser("render"); s.add_argument("--mood", required=True); s.add_argument("--seconds", type=float, default=30)
    s.add_argument("--out", required=True); s.add_argument("--track"); s.add_argument("--key", default="sample")
    a = ap.parse_args(argv)
    if a.cmd == "list":
        man = load_manifest()
        for t in sorted(man["tracks"], key=lambda t: (t["mood"], t.get("closeness", 9))):
            o = t.get("originality") or {}
            print(f"{'OK ' if t.get('accepted') else 'REJ'} {t['mood']:14s} {t['id']:28s} clo {t.get('closeness')}  "
                  f"orig {o.get('harm')}/{o.get('mel')}  loop {t.get('loop')}  {t.get('licence', '')[:40]}")
        return 0
    if a.cmd == "regate":
        man = load_manifest()
        for t in man["tracks"]:
            gate(t)
        save_manifest(man)
        print(f"{sum(t['accepted'] for t in man['tracks'])} of {len(man['tracks'])} tracks accepted")
        return 0
    if a.cmd == "build":
        m = canon_mood(a.mood) or sys.exit(f"unknown mood {a.mood}; one of {sorted(MOODS)}")
        if a.source == "synth":
            build_synth(m, a.n, a.seed, a.refs)
        else:
            build(m, a.n, a.seed, a.refs, duration=a.duration)
        return 0
    if a.cmd == "import":
        m = canon_mood(a.mood) or sys.exit(f"unknown mood {a.mood}")
        ent = import_track(m, a.file, a.title, a.author, a.url, a.licence, a.credit, a.bpm, a.slow, a.refs, tid=a.id)
        print(json.dumps({k: ent[k] for k in ("id", "closeness", "loop", "originality", "accepted", "rejected_because")}))
        return 0
    if a.cmd == "check":
        x = read_audio(a.file)
        print(json.dumps({"originality": originality(x, a.refs), "closeness": closeness(x)[0]}))
        return 0
    if a.cmd == "render":
        m = canon_mood(a.mood) or sys.exit(f"unknown mood {a.mood}")
        tr = pick(m, a.key, track_id=a.track)
        if not tr:
            sys.exit(f"no '{m}' tracks in {lib_dir()}")
        y = render_bed(tr, a.seconds, intro_db=0.0)
        write_audio(a.out, y)
        print(f"wrote {a.out} from {tr['id']}")
        return 0


if __name__ == "__main__":
    sys.path.insert(0, str(ENGINE))
    sys.exit(main())
