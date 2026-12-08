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
