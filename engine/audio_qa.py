"""Objective audio QA gates for a finished video (studio.py cmd_qa), plus the pure measurements behind them.

Each gate is (name, value text, ok). Measurements work on numpy arrays so tests can feed synthetic signals; checks()
reads a project (audio/voice.wav, audio/music.flac, the final MP4, timeline.json) and runs them all:

  clicks at joins     voice stem: a step out of / into digital silence (gate and clip edges) larger than -34 dBFS, or a
                      broadband burst right at such an edge (>= join_click_db over the following 20 ms)
  peaks               final: true peak <= ceiling (BS.1770 4x oversampled) and no clipped samples
  gap noise floor     voice stem: room between words (40 ms in from each word) <= -60 dBFS median, <= -50 worst; for a
                      lo-fi profile also the final's 8-16 kHz band in those gaps <= -60 dBFS (no hiss above the lo-fi top)
  voice over bed      final: K-weighted speech level minus pause level during the read (needs music; range per profile)
  pumping             final: the bed may not swell back > 4 dB within 0.7 s after a spoken stretch ends
  last word           voice stem ends in a decay (not cut mid-word) and >= 0.1 s before the video ends
  A/V offset          voice-stem onsets vs timeline phrase starts (median <= 40 ms, worst <= 120 ms) and the final's
                      audio vs the voice stem (cross-correlation lag <= 10 ms)
  line levels         speech RMS spread across lines <= 4 dB (lines that jump in level / colour)
  edges, balance, DC  final: first sample and last 5 ms quiet (no step at either end), L/R within 1.5 dB, |DC| < 0.002
"""
import json, math, re, subprocess
from pathlib import Path

import numpy as np

SR = 48000


# ----------------------------------------------------------------------------- io
def load(path, sr=SR, ch=1, af=None):
    """Decode to float (mono or (n, ch)) at sr; af = an ffmpeg filter chain applied first (e.g. the mix's voice bus)."""
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-vn", *(["-af", af] if af else []), "-f", "f32le", "-ac", str(ch),
                        "-ar", str(sr), "-"], capture_output=True)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.decode(errors="replace")[-300:])
    x = np.frombuffer(r.stdout, "<f4").astype(np.float64)
    return x.reshape(-1, ch) if ch > 1 else x


def true_peak(path):
    """(true peak dBTP, LRA) from ffmpeg ebur128 peak=true."""
    r = subprocess.run(["ffmpeg", "-nostats", "-hide_banner", "-i", str(path), "-vn", "-af", "ebur128=peak=true:framelog=quiet", "-f", "null", "-"],
                       capture_output=True, text=True)
    tp = re.findall(r"Peak:\s+(-?[\d.]+|-inf) dBFS", r.stderr)
    lra = re.findall(r"LRA:\s+(-?[\d.]+) LU", r.stderr)
    return (float(tp[-1]) if tp and tp[-1] != "-inf" else -120.0), (float(lra[-1]) if lra else None)


# ----------------------------------------------------------------------------- helpers
def db(x):
    return 20 * math.log10(max(1e-12, float(x)))


def rms(x):
    x = np.asarray(x, dtype=np.float64)
    return float(np.sqrt(np.mean(x ** 2))) if x.size else 0.0


def env(x, sr, ms):
    w = max(1, int(sr * ms / 1000))
    c = np.concatenate([[0.0], np.cumsum(np.asarray(x, dtype=np.float64) ** 2)])
    i = np.arange(len(x))
    lo, hi = np.maximum(0, i - w // 2), np.minimum(len(x), i + w - w // 2)
    return np.sqrt(np.maximum(0.0, (c[hi] - c[lo]) / np.maximum(1, hi - lo)))


def _fft_band(x, sr, lo=None, hi=None, order=4):
    n = len(x)
    m = 1 << (n + 2048 - 1).bit_length()
    f = np.fft.rfftfreq(m, 1 / sr)
    g = np.ones(len(f))
    if lo:
        g /= np.sqrt(1 + (lo / np.maximum(f, 1e-3)) ** (2 * order))
    if hi:
        g /= np.sqrt(1 + (f / hi) ** (2 * order))
    return np.fft.irfft(np.fft.rfft(x, m) * g, m)[:n]


def k_weight(x, sr=SR):
    """BS.1770 K-weighting (pre-filter + RLB) at 48 kHz."""
    from scipy import signal
    if sr != 48000:
        raise ValueError("k_weight expects 48 kHz")
    b1, a1 = [1.53512485958697, -2.69169618940638, 1.19839281085285], [1.0, -1.69065929318241, 0.73248077421585]
    b2, a2 = [1.0, -2.0, 1.0], [1.0, -1.99004745483398, 0.99007225036621]
    return signal.lfilter(b2, a2, signal.lfilter(b1, a1, x))


def gaps_between(words, total, min_gap=0.3, pad_in=0.08, pad_out=0.05, until=None):
    """Pause spans [(a, b)] between spoken words (and before the first), at least min_gap long, shrunk by the pads."""
    ws = sorted(words)
    out = []
    edges = [(0.0, ws[0][0])] if ws else []
    edges += [(ws[i][1], ws[i + 1][0]) for i in range(len(ws) - 1)]
    for a, b in edges:
        if b - a >= min_gap:
            a2, b2 = a + pad_in, b - pad_out
            if until is not None:
                b2 = min(b2, until)
            if b2 > a2:
                out.append((a2, b2))
    return out


# ----------------------------------------------------------------------------- measurements
def join_clicks(v, sr, min_zero_ms=1.0, step_db=-34.0, burst_db=12.0):
    """Clicks at the voice stem's joins: edges of digital-silence runs (>= min_zero_ms) where the first/last non-zero
    sample is a step larger than step_db (dBFS), or where the 3 ms of >4 kHz energy at the edge is burst_db above the
    20 ms after/before it. Returns [(time_s, why)]."""
    v = np.asarray(v, dtype=np.float64)
    if not len(v):
        return []
    z = v == 0.0
    k = max(1, int(min_zero_ms * sr / 1000))
    d = np.diff(np.concatenate([[0], z.astype(np.int8), [0]]))
    rs, re_ = np.flatnonzero(d == 1), np.flatnonzero(d == -1)
    hf = _fft_band(v, sr, lo=4000) if sr > 8000 else v
    out = []
    w3, w20 = int(0.003 * sr), int(0.02 * sr)
    thr = 10 ** (step_db / 20)
    for a, b in zip(rs, re_):
        if b - a < k:
            continue
        for edge, side in ((a - 1, "end"), (b, "start")):  # last sample before the zero run / first after it
            if edge < 0 or edge >= len(v):
                continue
            if abs(v[edge]) > thr:
                out.append((round(edge / sr, 3), f"step {db(abs(v[edge])):.0f} dBFS at a {side}"))
                continue
            if side == "start":
                near, far = hf[edge:edge + w3], hf[edge + w3:edge + w20]
            else:
                near, far = hf[max(0, edge - w3 + 1):edge + 1], hf[max(0, edge - w20):max(0, edge - w3)]
            if len(far) and rms(near) > 1e-4 and db(rms(near)) - db(rms(far) + 1e-9) > burst_db:
                out.append((round(edge / sr, 3), f"HF burst {db(rms(near)) - db(rms(far) + 1e-9):.0f} dB at a {side}"))
    return out


def gap_floor(v, sr, words, inset=0.04, min_gap=0.12):
    """(median dBFS, worst dBFS, n) of the voice stem inside pauses between words, `inset` s in from each word."""
    lv = []
    ws = sorted(words)
    for i in range(len(ws) - 1):
        a, b = ws[i][1] + inset, ws[i + 1][0] - inset
        if b - a >= min_gap - 2 * inset and b > a:
            seg = v[int(a * sr):int(b * sr)]
            if len(seg):
                lv.append(db(rms(seg)))
    if not lv:
        return None, None, 0
    return float(np.median(lv)), float(max(lv)), len(lv)


def hf_in_gaps(x, sr, words, total, lo=8000.0, hi=16000.0, until=None):
    """RMS dBFS of the lo..hi band inside pauses (the hiss band of a lo-fi mix)."""
    g = gaps_between(words, total, 0.3, until=until)
    if not g or sr < 2 * hi:
        return None
    b = _fft_band(x, sr, lo=lo, hi=hi, order=16)  # steep: 4-8 kHz content of a dull mix must not leak into the reading
    seg = np.concatenate([b[int(a * sr):int(c * sr)] for a, c in g])
    return db(rms(seg)) if len(seg) else None


def speech_over_gap(x48, words, total, until=None):
    """K-weighted level of the speech minus the level in the pauses during the read (dB). The references measure
    2.4-4.1 dB here (bed right under the voice); a narration bed meant to stay out of the way measures 10+."""
    k = k_weight(x48)
    vm = np.zeros(len(k), bool)
    for s, e in words:
        vm[int(s * SR):int(e * SR)] = True
    gm = np.zeros(len(k), bool)
    for a, b in gaps_between(words, total, 0.3, until=until):
        gm[int(a * SR):int(b * SR)] = True
    gm &= ~vm
    if not vm.any() or gm.sum() < int(0.2 * SR):
        return None
    return 10 * math.log10(np.mean(k[vm] ** 2) + 1e-20) - 10 * math.log10(np.mean(k[gm] ** 2) + 1e-20)


def gain_moves(g_db, sr, step=0.25):
    """Largest change (dB) of a gain trace between points `step` s apart."""
    k = max(1, int(step * sr))
    pts = np.asarray(g_db)[::k]
    return float(np.max(np.abs(np.diff(pts)))) if len(pts) > 1 else 0.0


def sidechain_gain(voice, music, mvol, filt, voice_chain, sr=SR):
    """The music gain (dB, 20 ms resolution) the mix's sidechain compressor applies: the same graph as cmd_mix run on the
    stems, ducked vs un-ducked music. Points where the music is under -60 dBFS are held (no information there)."""
    graph = (f"[0:a]aresample={sr},aformat=channel_layouts=mono,{voice_chain}[sc];"
             f"[1:a]aresample={sr},aformat=channel_layouts=mono,volume={mvol},asplit=2[m][m2];"
             f"[m][sc]sidechaincompress={filt}[md];[md][m2]amerge=inputs=2[o]")
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(voice), "-i", str(music), "-filter_complex", graph, "-map", "[o]",
                        "-f", "f32le", "-ac", "2", "-ar", str(sr), "-"], capture_output=True)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.decode(errors="replace")[-300:])
    x = np.frombuffer(r.stdout, "<f4").astype(np.float64).reshape(-1, 2)
    h = int(0.02 * sr)
    n = len(x) // h
    d = np.sqrt((x[:n * h, 0].reshape(n, h) ** 2).mean(1))
    u = np.sqrt((x[:n * h, 1].reshape(n, h) ** 2).mean(1))
    g = 20 * np.log10((d + 1e-12) / (u + 1e-12))
    ok = u > 10 ** (-60 / 20)
    if not ok.any():
        return np.zeros(n), 50
    idx = np.where(ok, np.arange(n), 0)
    np.maximum.accumulate(idx, out=idx)
    return g[idx], 50  # trace, points per second


def last_word(v, sr, total, last_end, step_db=-34.0):
    """(ok, text): the voice stem goes quiet >= 0.1 s before the video ends (not cut off by the end of the file), does
    not stop on a step (its last non-zero sample under step_db: a decay or a fade, not a word cut mid-waveform), and
    the timeline's last word ends >= 0.1 s before the end too."""
    e = env(v, sr, 5)
    loud = np.flatnonzero(e > 10 ** (-50 / 20))
    if not len(loud):
        return False, "no voice"
    stop = loud[-1] / sr
    nz = np.flatnonzero(np.asarray(v) != 0.0)
    end_amp = abs(float(v[nz[-1]])) if len(nz) else 0.0
    cut_by_end = stop > total - 0.1 or (len(nz) and nz[-1] >= len(v) - 2 and end_amp > 10 ** (step_db / 20))
    ok = not cut_by_end and end_amp <= 10 ** (step_db / 20) and last_end <= total - 0.1
    return ok, (f"voice ends {stop:.2f}s ({total - stop:.2f}s before the end), last word {last_end:.2f}s, "
                f"last sample {db(end_amp):.0f} dBFS")


def onset_offsets(v, sr, starts, thr_db=-45.0):
    """Measured onset minus planned start (s) for each phrase start: first 5 ms envelope crossing of thr_db within
    -0.25..+0.25 s of the plan."""
    e = 20 * np.log10(env(v, sr, 5) + 1e-12) > thr_db
    out = []
    for t in starts:
        a = max(0, int((t - 0.25) * sr))
        idx = np.flatnonzero(e[a:a + int(0.5 * sr)])
        if len(idx):
            out.append((a + idx[0]) / sr - t)
    return out


def mix_lag(v48, x48, max_ms=50.0, secs=12.0):
    """Lag (ms) of the final's audio relative to the voice stem (positive = final late), by cross-correlation of the
    first `secs` seconds' 1-4 kHz bands."""
    n = int(min(len(v48), len(x48), secs * SR))
    if n < SR:
        return None
    a = _fft_band(v48[:n], SR, 1000, 4000)
    b = _fft_band(x48[:n], SR, 1000, 4000)
    m = 1 << (2 * n - 1).bit_length()
    c = np.fft.irfft(np.fft.rfft(b, m) * np.conj(np.fft.rfft(a, m)), m)
    L = int(max_ms * SR / 1000)
    cand = np.concatenate([c[-L:], c[:L + 1]])
    return (int(np.argmax(cand)) - L) / SR * 1000


def bed_gain_db(voice_path, music_path, tl, target_db=4.0, voice_af=None):
    """Gain (dB) for the music stem so that, in the mix, the K-weighted speech level is target_db above the level in
    the pauses during the read (the quantity speech_over_gap() measures on the final). From the stems: V = voice power
    during words, Mw / Mg = music power during words / in the pauses; solve (V + g*Mw) / (g*Mg) = 10^(target/10).
    None when it cannot be solved (no pauses, silent stems)."""
    total = float(tl["total"])
    words = _words(tl)
    phr = [s["start"] + p["end"] for s in tl.get("scenes") or [] for p in s.get("phrases") or []]
    if not words:
        return None
    v = k_weight(load(voice_path, SR, af=voice_af))  # the voice as the mix hears it (after its bus compressor)
    m = k_weight(load(music_path, SR, ch=2).mean(1))  # the mix's mono sum convention (checks() measures (L+R)/2)
    n = min(len(v), len(m))
    v, m = v[:n], m[:n]
    vm = np.zeros(n, bool)
    for a, b in words:
        vm[int(a * SR):int(b * SR)] = True
    gm = np.zeros(n, bool)
    for a, b in gaps_between(words, total, 0.3, until=max(phr or [total])):
        gm[int(a * SR):int(b * SR)] = True
    gm &= ~vm
    if not vm.any() or gm.sum() < int(0.2 * SR):
        return None
    V, Mw, Mg = float(np.mean(v[vm] ** 2)), float(np.mean(m[vm] ** 2)), float(np.mean(m[gm] ** 2))
    t = 10 ** (target_db / 10)
    if V <= 0 or Mg <= 0 or t * Mg <= Mw:
        return None
    return 10 * math.log10(V / (t * Mg - Mw))


def phrase_levels(v, sr, spans):
    return [db(rms(v[int(a * sr):int(b * sr)])) for a, b in spans if b - a > 0.2]


# ----------------------------------------------------------------------------- project gates
def _words(tl):
    return [(float(w["s"]), float(w["e"])) for c in tl.get("captions") or [] for w in c.get("words") or [] if w.get("e", 0) > w.get("s", 0)]


def checks(pd, spec, tl, final, profile=None, duck=None):
    """Audio gates for a narrated project -> [(name, value, ok)]. duck: studio.duck_info() (None = no music)."""
    has_music = bool(duck)
    pd = Path(pd)
    qa = (profile or {}).get("qa") or {}
    loud = (profile or {}).get("loudness") or {}
    out = []
    total = float(tl["total"])
    words = _words(tl)
    vf = pd / "audio" / "voice.wav"
    v24 = load(vf, 24000) if vf.exists() else None
    x2 = load(final, SR, 2)
    x = x2.mean(1)
    phr = [(s["start"] + p["start"], s["start"] + p["end"]) for s in tl.get("scenes") or [] for p in s.get("phrases") or []]
    read_end = max([b for _, b in phr] or [total])
    if v24 is not None:
        cl = join_clicks(v24, 24000, burst_db=float(qa.get("join_click_db", 12.0)))
        out.append(("clicks at joins", ", ".join(f"{t:.2f}s {w}" for t, w in cl[:4]) or "none (voice stem, every gate/clip edge)", not cl))
        med, worst, n = gap_floor(v24, 24000, words)
        out.append(("noise floor between words", f"median {med:.0f} dBFS, worst {worst:.0f} dBFS over {n} pauses (voice stem)" if n else "no pauses",
                    not n or (med <= -60 and worst <= -50)))
        ok, txt = last_word(v24, 24000, total, max([e for _, e in words] or [0.0]))
        out.append(("last word not cut", txt, ok))
        offs = onset_offsets(v24, 24000, [a for a, _ in phr])
        if offs:
            mo, wo = float(np.median(np.abs(offs))) * 1000, float(np.max(np.abs(offs))) * 1000
            out.append(("a/v offset (word timing vs audio)", f"median {mo:.0f} ms, worst {wo:.0f} ms over {len(offs)} phrases", mo <= 40 and wo <= 120))
        lag = mix_lag(np.interp(np.arange(int(len(v24) * 2)) / 2, np.arange(len(v24)), v24), x)
        if lag is not None:
            out.append(("a/v offset (final vs voice stem)", f"{lag:+.1f} ms", abs(lag) <= 10))
        lv = phrase_levels(v24, 24000, phr)
        if len(lv) > 1:
            out.append(("line levels", f"spread {max(lv) - min(lv):.1f} dB over {len(lv)} lines", max(lv) - min(lv) <= 4.0))
    tp, lra = true_peak(final)
    clip = int((np.abs(x2) >= 0.999).sum())
    tpmax = float(loud.get("tp_max", -0.5))
    out.append(("true peak / clipping", f"{tp:.1f} dBTP (max {tpmax:g}), {clip} clipped samples", tp <= tpmax and clip == 0))
    if loud.get("lra_max") is not None and lra is not None:
        out.append(("loudness range", f"{lra:.1f} LU (max {loud['lra_max']:g})", lra <= float(loud["lra_max"])))
    if has_music and words:
        sog = speech_over_gap(x, words, total, until=read_end)
        lo, hi = qa.get("speech_over_gap", (6.0, 60.0))
        out.append(("voice over music", "not measurable (no pauses)" if sog is None else f"{sog:.1f} dB K-weighted speech over pauses (range {lo:g}-{hi:g})",
                    sog is None or lo <= sog <= hi))

    if duck:  # the music's gain under the voice may move, but never jump: <= 3 dB per 0.25 s
        if duck["mode"] == "ride":
            import music_sting
            g = music_sting.ride_gain(int(total * 1000), phr, duck.get("ride_db", 1.5), sr=1000)  # same ride, 1 kHz grid
            gd, pps = 20 * np.log10(np.maximum(g, 1e-6)), 1000
        else:
            gd, pps = sidechain_gain(pd / "audio" / "voice.wav", pd / "audio" / "music.flac", duck["mvol"], duck["filter"], duck["voice_chain"])
        mv, depth = gain_moves(gd, pps), float(-np.min(gd)) if len(gd) else 0.0
        out.append(("ducking pumping", f"music gain moves at most {mv:.1f} dB per 0.25 s (deepest duck {depth:.1f} dB, {duck['mode']})", mv <= 3.0))
    if profile and words:
        hfg = hf_in_gaps(x, SR, words, total, until=read_end)
        if hfg is not None:
            out.append(("hiss band in pauses", f"{hfg:.0f} dBFS at 8-16 kHz (lo-fi profile: <= -60)", hfg <= -60))
    first, last5 = abs(float(x[0])) if len(x) else 0.0, rms(x[-int(0.005 * SR):])
    out.append(("clean start/end", f"first sample {db(first):.0f} dBFS, last 5 ms {db(last5):.0f} dBFS", first < 10 ** (-40 / 20) and last5 < 10 ** (-40 / 20)))
    L, R = rms(x2[:, 0]), rms(x2[:, 1])
    dc = float(np.max(np.abs(x2.mean(0))))
    out.append(("stereo balance / DC", f"L-R {db(L) - db(R):+.2f} dB, DC {dc:.5f}", abs(db(L) - db(R)) <= 1.5 and dc < 0.002))
    return out
