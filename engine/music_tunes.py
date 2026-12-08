"""Procedural comedy / shorts tunes: real melodies (motif + answer, A/B phrases) over harmony, bass and light percussion.

Everything is synthesized here (wavetable-additive reeds/strings/organs, additive "Karplus-Strong-like" plucks with
per-harmonic decay, FM e-piano/bells, modal mallets) - no samples, no copied melodies. Melodies come from a scale +
rhythm grammar with seeded variation, so every (mood, seed) pair is a different original tune.

    synth_tune(total_seconds, mood, seed=1, fade_in=1.5, loop=False) -> float32 (n, 2) at 44100 Hz

Conventions match engine/studio.py synth_section: RMS normalised to 0.12, then tanh(x*1.4)/1.4 soft clip (peak < 0.72).
Non-loop tunes end with a cadence + stinger whose hit lands at total_seconds - 0.3; loop=True ends on the dominant and
wraps every note tail around to the start so the last bar flows into the first.
No noise floor: every sound is an enveloped note that decays to zero; noise-based hits are short, band-limited, quiet.

    python engine/music_tunes.py --demo <outdir> [--seconds 20] [--seed 1]
"""
import math
import sys
import time

import numpy as np

SR = 44100
HF_CAP = 7800.0  # no partial above this: keeps the band above ~8 kHz silent (owner complained about hiss)

TUNE_MOODS = {
    "mockumentary": "bouncy minor-key oom-pah: tuba on 1 and 3, accordion stabs on 2 and 4, nasal reed lead with grace notes and trills (harmonic minor, ~126-138 bpm)",
    "sitcom": "sneaky major-key tiptoe: walking pizzicato bass, pizzicato off-beat stabs, staccato marimba lead with chromatic leaning notes (~104-116 bpm)",
    "corporate": "relentlessly positive corporate-video parody: muted-guitar 8ths, claps on 2 and 4, glockenspiel lead (I-V-vi-IV, ~112-120 bpm)",
    "ps2menu": "early-2000s console menu: mellow FM e-piano 7th/9th chords, soft drum-machine groove, synth bass, sparse FM bell lead (~92-100 bpm)",
    "hustle": "motivational-speech parody bed: big slow piano chords, swelling strings, a boom on the downbeat (~72-80 bpm)",
    "elevator": "bossa-nova lounge: nylon-guitar bossa comping, upright bass, flute lead, rim clave and a whisper of shaker (~124-136 bpm)",
    "chase": "frantic comedy chase: xylophone 16th-note runs, banjo off-beats, tuba oom-pah, light snare (minor, ~160-176 bpm)",
    "sad": "tiny fake-emotional moment: broken-chord piano and a vibrato violin (minor, ~62-70 bpm), no drums",
    "lofi": "relaxed swung loop for cozy dioramas: e-piano 7th/9th chords, sine bass, soft kick/snare, sparse bell lead (~76-84 bpm)",
    "slowed": "slowed + reverb Y2K dance (PS2 parody flagship): a ~90-104 bpm minor dance loop rendered and slowed to 0.8x (~72-83 bpm, "
              "pitched down), detuned supersaw pads, plaintive gliding 'ooh' formant lead, deep sub, slowed break or four-on-floor "
              "with soft clap, sidechain breathing, dark low-pass, long lush reverb, tape wobble",
    "dreamcore": "near-beatless washed pads, music-box arpeggio and a faint 'ooh', slowed 0.8x into a long reverb with tape wobble; loading screens",
    "y2k_trance": "the un-slowed parent: bright ~136-140 bpm trance-pop, 16th saw-pluck arpeggio, off-beat bass, four-on-floor, saw lead; montages",
    "jungle_slow": "atmospheric slowed jungle: a seeded chopped break at ~160-170 bpm slowed 0.8x, warm 9th pads, sub, gliding 'ooh', long reverb",
}

MAJOR = (0, 2, 4, 5, 7, 9, 11)
MINOR = (0, 2, 3, 5, 7, 8, 10)

# rhythm cells in 16ths (sum 4 = one beat, 8 = two beats, 16 = bar); negative = rest
V_BOUNCY = [((2, 2), 4), ((3, 1), 3), ((1, 1, 2), 2), ((2, 1, 1), 2), ((4,), 2), ((2, -2), 2), ((-2, 2), 1)]
V_SNEAKY = [((2, -2), 4), ((-2, 2), 2), ((1, 1, -2), 2), ((2, 2), 2), ((1, -1, 2), 2), ((4,), 1)]
V_CORP = [((2, 2), 3), ((4,), 3), ((-2, 2), 2), ((3, 1), 1), ((6, 2), 2), ((8,), 1)]
V_SPARSE = [((4,), 2), ((8,), 2), ((-4,), 3), ((2, 2), 1), ((3, 3, 2), 2), ((-2, 2), 1)]
V_SLOW = [((8,), 3), ((4,), 3), ((6, 2), 2), ((3, 1), 1), ((16,), 1)]
V_BOSSA = [((3, 3, 2), 3), ((4,), 2), ((-2, 2), 2), ((2, 2), 2), ((8,), 1), ((-4,), 1)]
V_FAST = [((1, 1, 1, 1), 4), ((2, 2), 2), ((1, 1, 2), 2), ((2, 1, 1), 2), ((4,), 1)]

MOOD_DEF = {
    "mockumentary": dict(bpm=(126, 138), keys=(62, 64, 60, 65), scale=MINOR, harmonic=True, seventh=0,
                         A=(0, 3, 0, 4), A2=(0, 3, 4, 0), B=(2, 5, 3, 4), B2=(5, 2, 4, 0),
                         lead="reed", center=7, chord="organ", ccenter=5, bass="tuba", boct=-2, comp="oompah", drums="polka",
                         vocab=V_BOUNCY, art=0.62, grace=0.3, chroma=0.15, trill=0.35, thirds=True, swing=0.0, verb=0.12,
                         g=dict(lead=1.0, harm=0.5, chord=0.36, bass=0.7, perc=0.45)),
    "sitcom": dict(bpm=(104, 116), keys=(60, 62, 65), scale=MAJOR, harmonic=False, seventh=0,
                   A=(0, 5, 1, 4), A2=(0, 3, 4, 0), B=(3, 0, 1, 4), B2=(3, 4, 0, 0),
                   lead="marimba", center=7, chord="pizz", ccenter=5, bass="pizzbass", boct=-2, comp="walk", drums="tiptoe",
                   vocab=V_SNEAKY, art=0.5, grace=0.1, chroma=0.35, trill=0.0, thirds=True, swing=0.07, verb=0.15,
                   g=dict(lead=1.0, harm=0.45, chord=0.45, bass=0.75, perc=0.4)),
    "corporate": dict(bpm=(112, 120), keys=(64, 62, 67), scale=MAJOR, harmonic=False, seventh=0,
                      A=(0, 4, 5, 3), A2=(0, 4, 3, 0), B=(3, 0, 4, 5), B2=(3, 4, 0, 0),
                      lead="glock", center=14, chord="mutegtr", ccenter=4, bass="mutebass", boct=-2, comp="strum8", drums="corp",
                      vocab=V_CORP, art=0.8, grace=0.0, chroma=0.0, trill=0.0, thirds=False, swing=0.0, verb=0.16,
                      g=dict(lead=0.8, harm=0.4, chord=0.4, bass=0.7, perc=0.5)),
    "ps2menu": dict(bpm=(92, 100), keys=(60, 62, 63), scale=MAJOR, harmonic=False, seventh=2,
                    A=(0, 3, 2, 5), A2=(1, 4, 0, 0), B=(5, 1, 3, 4), B2=(3, 4, 0, 0),
                    lead="fmbell", center=9, chord="epiano", ccenter=4, bass="synbass", boct=-2, comp="epcomp", drums="machine",
                    vocab=V_SPARSE, art=0.9, grace=0.0, chroma=0.0, trill=0.0, thirds=False, swing=0.0, verb=0.3,
                    g=dict(lead=0.7, harm=0.4, chord=0.55, bass=0.75, perc=0.4)),
    "hustle": dict(bpm=(72, 80), keys=(60, 62, 57), scale=MAJOR, harmonic=False, seventh=0,
                   A=(5, 3, 0, 4), A2=(5, 3, 4, 0), B=(3, 0, 4, 5), B2=(3, 4, 0, 0),
                   lead="piano", center=9, chord="piano", ccenter=3, bass="piano", boct=-2, comp="block", drums="boom",
                   vocab=V_SLOW, art=1.0, grace=0.0, chroma=0.0, trill=0.0, thirds=False, swing=0.0, verb=0.32,
                   g=dict(lead=0.8, harm=0.4, chord=0.5, bass=0.6, perc=0.8)),
    "elevator": dict(bpm=(124, 136), keys=(62, 65, 60), scale=MAJOR, harmonic=False, seventh=1,
                     A=(0, 5, 1, 4), A2=(2, 5, 1, 0), B=(3, 2, 1, 4), B2=(3, 4, 0, 0),
                     lead="flute", center=8, chord="nylon", ccenter=4, bass="upright", boct=-2, comp="bossa", drums="bossa",
                     vocab=V_BOSSA, art=0.9, grace=0.0, chroma=0.1, trill=0.0, thirds=False, swing=0.0, verb=0.22,
                     g=dict(lead=0.75, harm=0.4, chord=0.6, bass=0.7, perc=0.4)),
    "chase": dict(bpm=(160, 176), keys=(62, 64, 60), scale=MINOR, harmonic=True, seventh=0,
                  A=(0, 4, 0, 4), A2=(0, 3, 4, 0), B=(5, 3, 5, 4), B2=(3, 5, 4, 0),
                  lead="xylo", center=9, chord="banjo", ccenter=5, bass="tuba", boct=-2, comp="chase", drums="chase",
                  vocab=V_FAST, art=0.75, grace=0.15, chroma=0.1, trill=0.15, thirds=True, swing=0.0, verb=0.1,
                  g=dict(lead=0.9, harm=0.45, chord=0.38, bass=0.7, perc=0.45)),
    "sad": dict(bpm=(62, 70), keys=(62, 64, 57), scale=MINOR, harmonic=True, seventh=0,
                A=(0, 5, 3, 4), A2=(0, 5, 4, 0), B=(5, 2, 3, 4), B2=(5, 3, 4, 0),
                lead="violin", center=7, chord="piano", ccenter=0, bass="piano", boct=-2, comp="arp", drums="none",
                vocab=V_SLOW, art=1.0, grace=0.0, chroma=0.0, trill=0.0, thirds=False, swing=0.0, verb=0.35,
                g=dict(lead=0.75, harm=0.4, chord=0.4, bass=0.5, perc=0.0)),
    "lofi": dict(bpm=(76, 84), keys=(62, 60, 65), scale=MAJOR, harmonic=False, seventh=2,
                 A=(1, 4, 0, 5), A2=(1, 4, 0, 0), B=(3, 2, 1, 4), B2=(3, 4, 0, 0),
                 lead="fmbell", center=7, chord="epiano", ccenter=3, bass="synbass", boct=-2, comp="lofi", drums="lofi",
                 vocab=V_SPARSE, art=0.9, grace=0.0, chroma=0.0, trill=0.0, thirds=False, swing=0.1, verb=0.25,
                 g=dict(lead=0.55, harm=0.4, chord=0.6, bass=0.75, perc=0.45)),
}

_WAVE = dict(rt60=3.2, wet=0.45, wobble=True, lp=6500, fo=0.25, duck=0.45)
MOOD_DEF.update({
    "slowed": dict(bpm=(88, 104), slow=0.8, keys=(64, 66, 62, 65), scale=MINOR, harmonic=False, seventh=1, end=6,
                   A=(0, 5, 2, 6), A2=(0, 5, 2, 6), B=(3, 5, 0, 6), B2=(5, 6, 0, 0),
                   lead="vox", glide=True, center=9, chord="supersaw", ccenter=3, bass="sub", boct=-2, comp="padloop",
                   drums=("slowbreak", "slow4"), vocab=V_SPARSE, art=0.95, grace=0.0, chroma=0.0, trill=0.0, thirds=False,
                   swing=0.0, verb=0.0, rev=_WAVE, g=dict(lead=0.5, harm=0.35, chord=0.35, bass=0.6, perc=0.9)),
    "dreamcore": dict(bpm=(80, 90), slow=0.8, keys=(64, 67, 62), scale=MINOR, harmonic=False, seventh=1, end=6,
                      A=(0, 3, 5, 6), A2=(0, 3, 5, 6), B=(5, 2, 3, 6), B2=(3, 6, 0, 0),
                      lead="vox", glide=True, center=10, chord="supersaw", ccenter=3, bass="sub", boct=-2, comp="dream",
                      drums="none", vocab=[((-8,), 4), ((8,), 2), ((16,), 1), ((4, -4), 1)], art=0.95, grace=0.0, chroma=0.0,
                      trill=0.0, thirds=False, swing=0.0, verb=0.0, rev=dict(_WAVE, rt60=4.5, wet=0.55, lp=6000, fo=0.3, duck=0.0),
                      g=dict(lead=0.35, harm=0.6, chord=0.35, bass=0.45, perc=0.0)),
    "y2k_trance": dict(bpm=(136, 140), keys=(62, 64, 60, 65), scale=MINOR, harmonic=False, seventh=0, end=6,
                       A=(0, 5, 2, 6), A2=(0, 5, 3, 4), B=(3, 0, 5, 6), B2=(5, 6, 0, 0),
                       lead="sawlead", center=9, chord="supersaw", ccenter=3, bass="tbass", boct=-2, comp="trance",
                       drums="trance", kick="kick909", vocab=V_CORP, art=0.85, grace=0.0, chroma=0.0, trill=0.0, thirds=False, swing=0.0,
                       verb=0.0, rev=dict(rt60=1.8, wet=0.25, wobble=False, lp=7900, fo=0.15, duck=0.5),
                       g=dict(lead=0.5, harm=0.5, chord=0.4, bass=0.75, perc=0.7)),
    "jungle_slow": dict(bpm=(160, 170), slow=0.8, keys=(64, 66, 63), scale=MINOR, harmonic=False, seventh=2, end=6,
                        A=(0, 0, 5, 5), A2=(3, 3, 6, 6), B=(2, 2, 5, 5), B2=(3, 3, 6, 0),
                        lead="vox", glide=True, center=9, chord="supersaw", ccenter=3, bass="sub", boct=-2, comp="jpad",
                        drums="jungle", vocab=[((8,), 3), ((-8,), 3), ((16,), 2), ((4, 4), 1), ((6, 2), 1)], art=0.95,
                        grace=0.0, chroma=0.0, trill=0.0, thirds=False, swing=0.0, verb=0.0,
                        rev=dict(_WAVE, rt60=3.0, wet=0.4, lp=7000, duck=0.3),
                        g=dict(lead=0.45, harm=0.45, chord=0.33, bass=0.6, perc=1.0)),
})

FORM = ("A", "A2", "B", "A3", "B", "B2", "A", "A3")


# ----------------------------------------------------------------------------- instruments
def _hz(m):
    return 440.0 * 2 ** ((m - 69) / 12)


_TABLES = {}
TN = 2048


def _table(amps):
    key = tuple(round(a, 4) for a in amps)
    t = _TABLES.get(key)
    if t is None:
        ph = np.arange(TN + 1) / TN * 2 * np.pi
        t = np.zeros(TN + 1)
        for k, a in enumerate(amps, 1):
            if a:
                t += a * np.sin(k * ph)
        t /= max(1e-9, np.abs(t).max())
        _TABLES[key] = t = t.astype(np.float32)
    return t


def _osc(table, ph):
    x = (ph % 1.0) * TN
    i = x.astype(np.int32)
    fr = (x - i).astype(np.float32)
    return table[i] * (1 - fr) + table[i + 1] * fr


def _phase(f, n, vib=0.0, rate=5.5, delay=0.15, scoop=0.0):
    t = np.arange(n) / SR
    if not vib and not scoop:
        return f * t
    inst = np.full(n, f)
    if vib:
        inst = inst * (1 + vib * np.clip((t - delay) / 0.25, 0, 1) * np.sin(2 * np.pi * rate * t))
    if scoop:
        inst = inst * (1 - scoop * np.exp(-t * 60))
    return np.cumsum(inst) / SR


def _gate_env(n, gate, a, r, decay=0.0, floor=0.0):
    t = np.arange(n, dtype=np.float32) / SR
    e = np.minimum(1, t / max(a, 1e-4))
    if decay:
        e = e * (floor + (1 - floor) * np.exp(-decay * t))
    rel = np.clip(1 - (t - gate) / r, 0, 1) ** 2
    return (e * rel).astype(np.float32)


def _harm(f, amps, cap=HF_CAP):
    kmax = max(1, int(cap // f))
    return list(amps[:kmax])


def _sustain(f, dur, amps, a, r, decay=0.0, floor=0.0, vib=0.0, rate=5.5, delay=0.15, det=(), scoop=0.0, cap=HF_CAP):
    n = int((dur + r) * SR) + 1
    tb = _table(_harm(f, amps, cap))
    ph = _phase(f, n, vib, rate, delay, scoop)
    x = _osc(tb, ph)
    for d, g in det:
        x = x + g * _osc(tb, ph * (1 + d) + 0.37)
    return x * _gate_env(n, dur, a, r, decay, floor)


def _modal(f, dur, modes, rel=0.06, click=0.0, max_len=3.0):
    """modes: (ratio, amp, decay/s). Free-ringing mallet/pluck, damped after dur."""
    slowest = min(m[2] for m in modes)
    L = min(dur + rel, 7.0 / slowest, max_len)
    n = int(L * SR) + 1
    t = np.arange(n) / SR
    x = np.zeros(n)
    for ratio, amp, dec in modes:
        fr = f * ratio
        if fr < HF_CAP:
            x += amp * np.sin(2 * np.pi * fr * t) * np.exp(-dec * t)
    if click:
        x += click * np.sin(2 * np.pi * min(HF_CAP, 6 * f) * t) * np.exp(-t * 400)
    x *= np.minimum(1, t / 0.0015)
    if dur + rel < L + 1e-9:
        x *= np.clip(1 - (t - dur) / rel, 0, 1) ** 2
    return x.astype(np.float32)


def _pluck(f, dur, bright=0.5, decay=3.0, pos=0.2, rel=0.05, inharm=0.0, twang=0.0):
    """Additive model of a plucked string (what Karplus-Strong converges to): 1/k partials shaped by the pluck
    position, higher partials dying faster. Exact tuning, deterministic, cheap."""
    K = max(1, min(16, int(HF_CAP // f)))
    L = min(dur + rel, 6.5 / decay + 0.02)
    n = int(L * SR) + 1
    t = np.arange(n) / SR
    x = np.zeros(n)
    bend = (1 + twang * np.exp(-t * 40)) if twang else 1.0
    for k in range(1, K + 1):
        amp = (1.0 / k) ** (1.7 - bright) * abs(math.sin(math.pi * k * pos))
        rate = decay * (1 + (k - 1) * 0.45 * (1.25 - bright))
        fk = k * f * math.sqrt(1 + inharm * k * k)
        if fk >= HF_CAP:
            break
        ph = 2 * np.pi * fk * (np.cumsum(np.full(n, 1.0) * bend) / SR if twang else t)
        x += amp * np.sin(ph) * np.exp(-rate * t)
    x *= np.minimum(1, t / 0.002)
    if dur + rel < L + 1e-9:
        x *= np.clip(1 - (t - dur) / rel, 0, 1) ** 2
    return (x / max(1e-9, np.abs(x).max())).astype(np.float32)


def _fm(f, dur, ratio, index, idecay, adecay, rel=0.15, tine=0.0, a=0.003, max_len=4.0):
    L = min(dur + rel, max_len)
    n = int(L * SR) + 1
    t = np.arange(n) / SR
    imax = max(0.05, (HF_CAP / f - 1) / ratio - 1.5)  # keep significant sidebands (~I+1.5 of them) below HF_CAP
    I = np.minimum(index * np.exp(-idecay * t) + 0.15, imax)
    x = np.sin(2 * np.pi * f * t + I * np.sin(2 * np.pi * ratio * f * t)) * np.exp(-adecay * t)
    if tine and 14 * f < HF_CAP:
        x += tine * np.sin(2 * np.pi * 14 * f * t) * np.exp(-t * 35)
    x *= np.minimum(1, t / a)
    x *= np.clip(1 - (t - dur) / rel, 0, 1) ** 2
    return x.astype(np.float32)


REED = (1, .16, .72, .2, .5, .12, .3, .08, .18, .05, .1, .04, .05)
ORGAN = (1, .6, .45, .3, .2, .15, .1, .07)
TUBA = (1, .55, .3, .18, .1, .05)
STRING = tuple((1 / k) * (1 if k < 7 else 0.6) for k in range(1, 15))
VIOLIN = tuple((1 / k ** 0.85) * (1.4 if 3 <= k <= 5 else 1) for k in range(1, 16))
FLUTE = (1, .22, .09, .04)


def _piano(f, dur, rel=0.18):
    K = max(1, min(10, int(HF_CAP // f)))
    L = min(dur + rel, 4.5)
    n = int(L * SR) + 1
    t = np.arange(n) / SR
    x = np.zeros(n)
    for k in range(1, K + 1):
        fk = k * f * math.sqrt(1 + 0.0004 * k * k)
        if fk >= HF_CAP:
            break
        r1 = 2.2 * (1 + 0.35 * k)
        x += (1 / k ** 1.25) * np.sin(2 * np.pi * fk * t) * (0.65 * np.exp(-r1 * t) + 0.35 * np.exp(-0.45 * (1 + 0.2 * k) * t))
    x *= np.minimum(1, t / 0.002)
    if dur + rel < L + 1e-9:
        x *= np.clip(1 - (t - dur) / rel, 0, 1) ** 2
    return (x / max(1e-9, np.abs(x).max())).astype(np.float32)


def _inst(name, m, dur):
    f = _hz(m)
    if name == "reed":
        return _sustain(f, dur, REED, 0.012, 0.05, 0.5, 0.75, vib=0.004 if dur > 0.28 else 0.0, rate=5.8, delay=0.12,
                        det=((0.0035, 0.45),), scoop=0.012)
    if name == "organ":
        return _sustain(f, dur, ORGAN, 0.006, 0.04, 4.0, 0.15, det=((0.004, 0.6), (-0.0035, 0.4)))
    if name == "tuba":
        return _sustain(f, dur, TUBA, 0.018, 0.06, 2.5, 0.35, scoop=0.02)
    if name == "strings":
        return _sustain(f, dur, STRING, min(0.45, dur * 0.4), 0.4, vib=0.0025, rate=5.0, delay=0.3,
                        det=((-0.0028, 0.8), (0.003, 0.8)))
    if name == "violin":
        return _sustain(f, dur, VIOLIN, 0.09, 0.18, vib=0.0045, rate=5.6, delay=0.14, det=((0.0016, 0.3),))
    if name == "flute":
        return _sustain(f, dur, FLUTE, 0.035, 0.08, 0.3, 0.7, vib=0.003, rate=5.0, delay=0.18)
    if name == "synbass":
        return _sustain(f, dur, (1, .3, .12), 0.008, 0.07, 1.3, 0.3)
    if name == "piano":
        return _piano(f, dur)
    if name == "epiano":
        return _fm(f, dur, 1.0, 1.6, 3.5, 1.1, rel=0.2, tine=0.12)
    if name == "fmbell":
        return _fm(f, dur, 3.5, 2.2, 4.5, 2.4, rel=0.3, a=0.002)
    if name == "marimba":
        return _modal(f, dur, ((1, 1, 4.0), (3.99, .22, 13), (10.7, .05, 30)), rel=0.08, click=0.05)
    if name == "xylo":
        return _modal(f, dur, ((1, 1, 7.5), (3.0, .35, 18), (6.1, .1, 35)), rel=0.05, click=0.08)
    if name == "glock":
        return _modal(f, dur, ((1, 1, 1.8), (2.76, .3, 4.5), (5.4, .1, 9)), rel=0.25)
    if name == "pizz":
        return _pluck(f, dur, 0.3, 11.0, 0.22, rel=0.04)
    if name == "pizzbass":
        return _pluck(f, dur, 0.25, 7.0, 0.25, rel=0.05)
    if name == "upright":
        return _pluck(f, dur, 0.2, 3.5, 0.2, rel=0.06)
    if name == "banjo":
        return _pluck(f, dur, 0.85, 7.0, 0.1, rel=0.03, inharm=0.0002, twang=0.006)
    if name == "mutegtr":
        return _pluck(f, dur, 0.45, 20.0, 0.15, rel=0.03)
    if name == "mutebass":
        return _pluck(f, dur, 0.3, 9.0, 0.2, rel=0.04)
    if name == "nylon":
        return _pluck(f, dur, 0.35, 2.6, 0.18, rel=0.1)
    if name == "supersaw":  # 5 detuned saws, soft-capped harmonics, slow swell
        return _sustain(f, dur, PAD, min(0.35, dur * 0.3), 0.7, cap=6000,
                        det=((-0.0062, 0.8), (0.0058, 0.8), (-0.0021, 0.9), (0.0024, 0.9))) * 0.45
    if name == "sawlead":
        return _sustain(f, dur, SAW, 0.01, 0.12, 0.8, 0.6, vib=0.003, rate=5.5, delay=0.2, cap=6500,
                        det=((-0.004, 0.7), (0.0045, 0.7))) * 0.6
    if name.startswith("vox"):  # sung 'ooh': low-formant spectrum, vibrato, portamento from the previous note
        semis = int(name[3:] or 0)
        n = int((dur + 0.3) * SR) + 1
        t = np.arange(n) / SR
        inst = f * (1 + (2 ** (semis / 12) - 1) * np.exp(-t / 0.045))
        inst = inst * (1 + 0.005 * np.clip((t - 0.22) / 0.3, 0, 1) * np.sin(2 * np.pi * 5.0 * t))
        ph = np.cumsum(inst) / SR
        amps = [math.exp(-((k * f - 380) / 420) ** 2) + 0.35 * math.exp(-((k * f - 850) / 300) ** 2) + 0.02
                for k in range(1, 8)]
        x = _osc(_table(_harm(f, amps, 4000)), ph)
        return x * _gate_env(n, dur, 0.07, 0.3)
    if name == "sub":
        return _sustain(f, dur, (1, .12), 0.012, 0.12, 0.5, 0.6)
    if name == "tbass":
        return _sustain(f, dur, (1, .5, .33, .25, .2, .16), 0.003, 0.03, 7.0, 0.25, cap=3000)
    if name == "musicbox":
        return _modal(f, dur, ((1, 1, 2.2), (4.2, .22, 7), (9.6, .05, 16)), rel=0.4, click=0.03)
    if name == "tpluck":  # trance saw pluck: bright part dies fast, dark body lingers (a filter-envelope stand-in)
        n = int((dur + 0.08) * SR) + 1
        t = np.arange(n) / SR
        ph = f * t
        x = _osc(_table(_harm(f, SAW, 7000)), ph) * np.exp(-t * 18) + 0.6 * _osc(_table(_harm(f, SAW[:3])), ph + 0.2) * np.exp(-t * 6)
        return (x * _gate_env(n, dur, 0.002, 0.08)).astype(np.float32)
    raise KeyError(name)


SAW = tuple(1 / k for k in range(1, 40))
PAD = tuple(1 / k ** 1.35 for k in range(1, 40))  # darker than a raw saw: less airy wash in 3-6 kHz under the voice
_PERC = {}


def _bandnoise(n, lo, hi, seed):
    from scipy.signal import butter, sosfilt
    x = np.random.default_rng(seed).standard_normal(n)
    return sosfilt(butter(4, [lo, hi], btype="band", fs=SR, output="sos"), x)


def _perc(name):
    x = _PERC.get(name)
    if x is not None:
        return x
    def tt(s):
        return np.arange(int(s * SR)) / SR
    if name == "kick":
        t = tt(0.32)
        x = np.sin(2 * np.pi * np.cumsum(50 + 100 * np.exp(-t * 35)) / SR) * np.exp(-t * 11)
    elif name == "boom":
        t = tt(1.6)
        x = np.sin(2 * np.pi * np.cumsum(36 + 70 * np.exp(-t * 18)) / SR) * np.exp(-t * 3.2)
        x += 0.35 * np.sin(2 * np.pi * 110 * t) * np.exp(-t * 9)
    elif name == "snare":  # mostly tone; a short, quiet, band-limited rattle
        t = tt(0.14)
        x = 0.8 * np.sin(2 * np.pi * 185 * t) * np.exp(-t * 28) + 0.25 * np.sin(2 * np.pi * 330 * t) * np.exp(-t * 35)
        x += 0.35 * _bandnoise(len(t), 1200, 4500, 11) * np.exp(-t * 45)
    elif name == "brush":
        t = tt(0.09)
        x = 0.5 * _bandnoise(len(t), 1500, 5000, 12) * np.exp(-t * 55) + 0.3 * np.sin(2 * np.pi * 220 * t) * np.exp(-t * 40)
    elif name == "clap":
        t = tt(0.13)
        env = sum(np.exp(-np.maximum(0, t - d) * 180) * (t >= d) for d in (0, 0.011, 0.022)) * 0.5 + np.exp(-np.maximum(0, t - 0.03) * 40) * (t >= 0.03)
        x = _bandnoise(len(t), 900, 2600, 13) * env
    elif name == "hat":  # metallic partials, no noise
        t = tt(0.05)
        x = sum(np.sin(2 * np.pi * fr * t + i) for i, fr in enumerate((3150, 4270, 5310, 6020, 7130))) * np.exp(-t * 90) / 3
    elif name == "shaker":
        t = tt(0.07)
        x = _bandnoise(len(t), 3000, 6500, 14) * np.minimum(1, t / 0.012) * np.exp(-t * 60)
    elif name == "rim":
        t = tt(0.04)
        x = (np.sin(2 * np.pi * 1700 * t) + 0.6 * np.sin(2 * np.pi * 620 * t)) * np.exp(-t * 130)
    elif name == "block":
        t = tt(0.07)
        x = (np.sin(2 * np.pi * 980 * t) + 0.3 * np.sin(2 * np.pi * 2570 * t)) * np.exp(-t * 65)
    elif name == "kickdeep":
        t = tt(0.5)
        x = np.sin(2 * np.pi * np.cumsum(42 + 85 * np.exp(-t * 28)) / SR) * np.exp(-t * 6.5)
    elif name == "kick909":
        t = tt(0.35)
        x = np.sin(2 * np.pi * np.cumsum(50 + 130 * np.exp(-t * 40)) / SR) * np.exp(-t * 9)
        x += 0.25 * np.sin(2 * np.pi * 1800 * t) * np.exp(-t * 300)
    elif name == "ohat":  # open hat: metallic partials only
        t = tt(0.16)
        x = sum(np.sin(2 * np.pi * fr * t + i) for i, fr in enumerate((3350, 4410, 5230, 6170, 7020))) * np.exp(-t * 26) / 3
    elif name == "block2":
        t = tt(0.07)
        x = (np.sin(2 * np.pi * 760 * t) + 0.3 * np.sin(2 * np.pi * 2010 * t)) * np.exp(-t * 65)
    else:
        raise KeyError(name)
    x = x * np.minimum(1, np.arange(len(x)) / (0.001 * SR))
    x = (x / max(1e-9, np.abs(x).max())).astype(np.float32)
    _PERC[name] = x
    return x


# ----------------------------------------------------------------------------- composition
def _wchoice(rng, items):
    w = np.array([b for _, b in items], float)
    return items[int(rng.choice(len(items), p=w / w.sum()))][0]


def _rhythm(rng, vocab):
    cells, pos = [], 0
    while pos < 16:
        c = _wchoice(rng, vocab)
        if pos + sum(abs(v) for v in c) > 16:
            c = (16 - pos,)
        cells.append(c)
        pos += sum(abs(v) for v in c)
    if rng.random() < 0.55 and len(cells) >= 2:  # repeat the first half's rhythm in the second half (catchy)
        half, acc = [], 0
        for c in cells:
            if acc >= 8:
                break
            half.append(c); acc += sum(abs(v) for v in c)
        if acc == 8:
            cells = half + half
    out, pos = [], 0
    for c in cells:
        for v in c:
            if v > 0:
                out.append((pos, v))
            pos += abs(v)
    if not out or (out[0][0] != 0 and rng.random() < 0.6):
        out = [(0, out[0][0] if out else 4)] + out
    return out


def _motif(rng, vocab):
    rh = _rhythm(rng, vocab)
    d = int(rng.choice([0, 2, 4, 2]))
    notes, direction = [], int(rng.choice([-1, 1]))
    for i, (p, L) in enumerate(rh):
        if i:
            step = int(rng.choice([1, 1, 1, 2, 2, 0, 3, 4], p=[.2, .2, .15, .15, .1, .1, .06, .04]))
            if rng.random() < 0.28:
                direction = -direction
            d += direction * step
            if d > 5:
                d, direction = d - 2 * step, -1
            if d < -3:
                d, direction = d + 2 * step, 1
        notes.append((p, L, d))
    return notes


def _mutate(rng, motif):
    m = list(motif)
    for _ in range(int(rng.integers(1, 3))):
        i = int(rng.integers(len(m)))
        p, L, d = m[i]
        if L >= 4 and rng.random() < 0.4:  # split a long note into two
            h = L // 2
            m[i:i + 1] = [(p, h, d), (p + h, L - h, d + int(rng.choice([-1, 1])))]
        else:
            m[i] = (p, L, d + int(rng.choice([-2, -1, 1, 2])))
    return m


def _cadence(rng, kind, final=False):
    """Returns cadence-bar template: list of (pos16, len16, role) where role 'T' = target, int = steps away from it."""
    if final:
        return [[(0, 4, 2), (4, 4, 1), (8, 8, "T")], [(0, 2, 3), (2, 2, 2), (4, 4, 1), (8, 8, "T")]][int(rng.integers(2))]
    opts = [[(0, 8, "T"), (8, 2, -4), (10, 2, -3), (12, 2, -2), (14, 2, -1)],
            [(0, 4, 2), (4, 4, 1), (8, 8, "T")],
            [(0, 2, 3), (2, 2, 2), (4, 4, 1), (8, 6, "T")],
            [(0, 6, "T"), (6, 2, 1), (8, 8, "T")]]
    return opts[int(rng.integers(len(opts)))]


class _Plan:
    def __init__(self, mood, seed, bars):
        D = MOOD_DEF[mood]
        self.D = D
        rng = np.random.default_rng([seed, sum(map(ord, mood))])
        self.rng = rng
        self.tonic = int(D["keys"][int(rng.integers(len(D["keys"])))])
        self.bpm_nom = float(rng.uniform(*D["bpm"]))
        self.scale = D["scale"]
        self.mA1, self.mA2 = _motif(rng, D["vocab"]), _motif(rng, D["vocab"])
        self.mB1, self.mB2 = _motif(rng, D["vocab"]), _motif(rng, D["vocab"])
        self.mA2v, self.mA1v = _mutate(rng, self.mA2), _mutate(rng, self.mA1)
        self.mB1v = _mutate(rng, self.mB1)
        self.cadH, self.cadF, self.cadB = _cadence(rng, "h"), _cadence(rng, "f"), _cadence(rng, "h")
        self.cadEnd = _cadence(rng, "h", final=True)

    def chord_scale(self, root):
        s = list(self.scale)
        if self.D["harmonic"] and root % 7 in (4, 6):
            s[6] = 11
        return s

    def deg2midi(self, d, root):
        s = self.chord_scale(root)
        return self.tonic + 12 * (d // 7) + s[d % 7]

    def chord_degs(self, root):
        n = 3 + (1 if self.D["seventh"] >= 1 else 0)
        degs = [root + 2 * i for i in range(n)]
        if self.D["seventh"] >= 2:
            degs.append(root + 8)
        return degs


def _snap(d, tones):
    best = None
    for t in tones:
        for o in (-14, -7, 0, 7, 14):
            c = t + o
            if best is None or abs(c - d) < abs(best - d) or (abs(c - d) == abs(best - d) and c < best):
                best = c
    return best


def _anchor(root, center):
    return root + 7 * round((center - 1 - root) / 7)


def _phrase_bars(pl, ptype, last):
    """-> list of 4 (chord_root, lead_notes[(pos16, len16, degree)])."""
    D = pl.D
    key = {"A": "A", "A2": "A2", "A3": "A2", "B": "B", "B2": "B2"}[ptype]
    prog = list(D[key])
    if last:
        prog[3] = D.get("end", 4)
    if ptype.startswith("A"):
        m = [pl.mA1, pl.mA1v if ptype == "A3" else pl.mA1, pl.mA2v if ptype != "A" else pl.mA2]
        cad = pl.cadH if prog[3] == 4 else pl.cadF
        ctr = D["center"]
    else:
        m = [pl.mB1, pl.mB1v, pl.mB2]
        cad = pl.cadB if prog[3] == 4 else pl.cadF
        ctr = D["center"] + 1
    if last:
        cad = pl.cadEnd
    bars, prev = [], None
    for b in range(4):
        root = prog[b]
        tones = pl.chord_degs(root)[:3]
        notes = []
        if b < 3:
            anc = _anchor(root, ctr)
            last_d = prev
            for p, L, off in m[b]:
                raw = d = anc + off
                if p % 4 == 0 and L >= 2:
                    d = _snap(d, tones)
                    if last_d is not None and d == last_d and raw != last_d:  # don't let snapping flatten the contour
                        sgn = 1 if raw > last_d else -1
                        d = min((t + o for t in tones for o in (-14, -7, 0, 7, 14) if (t + o - last_d) * sgn > 0),
                                key=lambda c: abs(c - raw))
                notes.append((p, L, d))
                last_d = d
            mean = sum(x[2] for x in notes) / max(1, len(notes))
            shift = -7 if mean > ctr + 3.5 else 7 if mean < ctr - 3.5 else 0
            notes = [(p, L, d + shift) for p, L, d in notes]
        else:
            ref = prev if prev is not None else ctr
            goal = [4, 6, 8] if root == 4 else [0] if root == 0 else tones
            tgt = _snap(ref, goal)
            if abs(tgt - ctr) > 4:
                tgt = _snap(ctr, goal)
            for p, L, role in cad:
                notes.append((p, L, tgt if role == "T" else tgt + role))
        if notes:
            prev = notes[-1][2]
        bars.append((root, notes))
    return bars


# ----------------------------------------------------------------------------- arrangement
def _voicing(pl, root, center):
    out = []
    for d in pl.chord_degs(root):
        m = pl.deg2midi(d, root)
        pc = (m - center + 5) % 12
        out.append(center - 5 + pc)
    return sorted(set(out))


def _bassnote(pl, deg, root):
    m = pl.deg2midi(deg % 7, root)
    target = pl.tonic + 12 * pl.D["boct"]
    return target + ((m - target) % 12) - (12 if (m - target) % 12 > 7 else 0)


def synth_tune(total_seconds, mood="mockumentary", seed=1, fade_in=1.5, loop=False):
    """Original procedural tune. float32 (n, 2) at 44100 Hz; deterministic for (mood, seed, total_seconds, loop)."""
    if mood not in MOOD_DEF:
        raise ValueError(f"unknown tune mood {mood!r}; one of {', '.join(TUNE_MOODS)}")
    D = MOOD_DEF[mood]
    total_seconds = float(total_seconds)
    N_out = int(round(total_seconds * SR))
    if N_out <= 0:
        return np.zeros((0, 2), np.float32)
    slow = float(D.get("slow", 1.0))  # "slowed": compose + mix at 1/slow speed, then resample down (pitch and tempo drop)
    N = N_out if slow == 1.0 else max(1, int(round(N_out * slow)))
    T_total = N / SR
    pl = _Plan(mood, int(seed), 0)
    rng = pl.rng
    if isinstance(D["drums"], tuple):
        D = dict(D, drums=D["drums"][int(rng.integers(len(D["drums"])))])
    if D["drums"] == "jungle":
        D = dict(D, jpat=_jungle_pattern(rng))
    T_end = T_total if loop else max(0.05, T_total - 0.3 * slow)
    bar_nom = 240.0 / pl.bpm_nom
    nb = max(1, int(round(T_end / bar_nom)))
    bar = T_end / nb
    t0 = 0.0
    if abs(bar / bar_nom - 1) > 0.08:  # too few bars to bend the tempo: keep tempo, start a little late
        nb = max(1, int(T_end // bar_nom))
        bar = bar_nom
        t0 = T_end - nb * bar
        if t0 > bar * 0.5 and not loop:
            t0 = max(0.0, t0)
    beat = bar / 4
    s16 = beat / 4
    G = D["g"]
    ev = []  # (time, kind, name, midi, dur, vel, pan, part)

    # ---- form: intro vamp (remainder bars) + 4-bar phrases
    P, r = divmod(nb, 4)
    bars = []  # (root, notes, ptype, phrase_index, bar_in_phrase)
    vamp = {1: [0], 2: [0, 4], 3: [0, 3, 4]}
    if P == 0:
        ph = _phrase_bars(pl, "A", True)
        sel = ph[:nb - 1] + [ph[3]] if nb > 1 else [ph[3]]
        bars = [(c, n, "A", 0, i if i < nb - 1 else 3) for i, (c, n) in enumerate(sel)]
    else:
        for i, c in enumerate(vamp.get(r, [])):
            bars.append((c, [], "intro", -1, i))
        for k in range(P):
            ptype = FORM[k % len(FORM)]
            for i, (c, n) in enumerate(_phrase_bars(pl, ptype, k == P - 1)):
                bars.append((c, n, ptype, k, i))
    cycle_of = lambda k: k // len(FORM)

    def sw(p16):  # swing offbeat 8ths
        return p16 * s16 + (D["swing"] * beat if p16 % 4 == 2 else 0.0)

    def hum():
        return float(rng.normal(0, 0.004))

    def add(t, name, m, dur, vel, pan, part, kind="n"):
        ev.append((t, kind, name, int(m), round(dur, 3), vel, pan, part))

    lead_oct = 0
    prevm = None
    for bi, (root, notes, ptype, k, ib) in enumerate(bars):
        tb = t0 + bi * bar
        busy = ptype in ("B", "B2", "A3")
        # ---- lead (+ parallel thirds)
        for j, (p, L, d) in enumerate(notes):
            m = pl.deg2midi(d, root) + lead_oct
            on = tb + sw(p) + hum()
            dur = L * s16 * (D["art"] if L < 8 else 0.92)
            vel = (1.0 if p == 0 else 0.9 if p == 8 else 0.8 if p % 4 == 0 else 0.7) * float(rng.uniform(0.92, 1.0))
            if L >= 4 and D["trill"] and rng.random() < D["trill"] * (1.4 if busy else 0.8):
                up = pl.deg2midi(d + 1, root) + lead_oct
                step = beat / 6
                nt = max(2, int(L * s16 * 0.55 / step))
                for q in range(nt):
                    add(on + q * step, D["lead"], up if q % 2 else m, step * 0.95, vel * (0.85 if q % 2 else 1), 0.05, "lead")
                rest = dur - nt * step
                if rest > 0.05:
                    add(on + nt * step, D["lead"], m, rest, vel * 0.9, 0.05, "lead")
                continue
            if p % 4 == 0 and L >= 2 and rng.random() < D["grace"]:
                g = pl.deg2midi(d + 1, root) + lead_oct
                add(on - 0.045, D["lead"], g, 0.05, vel * 0.7, 0.05, "lead")
            elif p % 4 == 0 and L >= 2 and rng.random() < D["chroma"]:
                add(on - min(0.07, s16), D["lead"], m - 1, min(0.07, s16) * 0.9, vel * 0.7, 0.05, "lead")
            name = D["lead"]
            if D.get("glide") and prevm is not None and 0 < abs(prevm - m) <= 7 and j > 0:
                name = f"{name}{prevm - m:+d}"
            add(on, name, m, dur, vel, 0.05, "lead")
            prevm = m
            if D["thirds"] and ptype in ("A3", "B2") or (D["thirds"] and ptype == "B" and cycle_of(max(k, 0)) % 2 == 1):
                add(on + 0.006, D["lead"], pl.deg2midi(d - 2, root) + lead_oct, dur, vel * 0.8, -0.35, "harm")
        # ---- accompaniment
        _comp(D, pl, root, bars[bi + 1][0] if bi + 1 < len(bars) else 0, tb, beat, s16, ib, busy, ptype, add, sw, rng)
        _drums(D, tb, beat, s16, ib, busy, ptype, bi, add, sw)
    # ---- ending
    if not loop:
        te = t0 + nb * bar
        ton = pl.deg2midi(D["center"] - (D["center"] % 7), 0)
        st = {"hustle": 1.2, "sad": 1.2, "ps2menu": 0.6, "lofi": 0.6, "elevator": 0.5}.get(mood, 0.3 if "rev" in D else 0.22)
        if mood not in ("sad", "hustle", "lofi", "ps2menu") and "rev" not in D:  # comedy "da-DUM" pickup on the and-of-4
            add(te - beat / 2, D["lead"], pl.deg2midi(D["center"] - (D["center"] % 7) - 3, 4), beat * 0.4, 0.85, 0.05, "lead")
            add(te - beat / 2, D["bass"], _bassnoteabs(pl, 4), beat * 0.4, 0.9, 0.0, "bass")
        add(te, D["lead"], ton, st, 1.0, 0.05, "lead")
        for m in _voicing(pl, 0, pl.tonic + D["ccenter"]):
            add(te, D["chord"], m, st, 0.95, -0.25, "chord")
        add(te, D["bass"], _bassnoteabs(pl, 0), st, 1.0, 0.0, "bass")
        if D["drums"] != "none":
            add(te, "boom" if mood == "hustle" else D.get("kick", "kickdeep" if "rev" in D else "kick"), 0, 0, 1.0, 0.0, "perc", "p")
            if mood in ("mockumentary", "chase", "corporate", "sitcom"):
                add(te, "clap" if mood == "corporate" else "snare" if mood == "chase" else "block", 0, 0, 0.7, 0.2, "perc", "p")
    if "rev" not in D:
        return _render(ev, N, D, loop, fade_in, total_seconds)
    dry = _mix(ev, N, D, loop)
    if slow != 1.0:
        dry = _slow_down(dry, N_out, slow, loop)
    return _post_wave(dry, N_out, D, loop, fade_in, total_seconds, mood)


def _bassnoteabs(pl, root):
    return _bassnote(pl, root, root)


def _comp(D, pl, root, nxt, tb, beat, s16, ib, busy, ptype, add, sw, rng):
    style, ci, bi_ = D["comp"], D["chord"], D["bass"]
    cen = pl.tonic + D["ccenter"]
    V = _voicing(pl, root, cen)
    rootb = _bassnote(pl, root, root)
    fifth = _bassnote(pl, root + 4, root)
    if fifth > rootb + 7:
        fifth -= 12
    if style in ("oompah", "chase"):
        bdur = beat * (0.5 if style == "oompah" else 0.45)
        walk = ib == 3 and nxt != root and rng.random() < 0.7
        tgt = _bassnote(pl, nxt, nxt)
        for q in range(4):
            if q % 2 == 0:
                if walk and q == 2:  # walk into the next chord: scale step, then chromatic approach
                    add(tb + 2 * beat, bi_, _bassnote(pl, nxt - 1, nxt), bdur, 0.85, 0.0, "bass")
                    add(tb + 3 * beat, bi_, tgt - 1, bdur, 0.8, 0.0, "bass")
                else:
                    add(tb + q * beat, bi_, rootb if q == 0 else fifth, bdur, 1.0 if q == 0 else 0.9, 0.0, "bass")
            if style == "oompah" and q % 2 == 1:
                for m in V:
                    add(tb + q * beat + 0.004, ci, m, beat * 0.32, 0.9, -0.3, "chord")
            if style == "chase":
                for m in V:
                    add(tb + q * beat + beat / 2, ci, m, beat * 0.3, 0.85 if q % 2 else 0.75, -0.3, "chord")
        if style == "oompah" and busy:
            for m in V:
                add(tb + 3.5 * beat, ci, m, beat * 0.25, 0.65, -0.3, "chord")
    elif style == "walk":
        nb_ = _bassnote(pl, nxt, nxt)
        line = [rootb, _bassnote(pl, root + 2, root), fifth, nb_ + (1 if rng.random() < 0.5 else -1)]
        for q, m in enumerate(line):
            add(tb + sw(q * 4), bi_, m, beat * 0.5, 1.0 if q == 0 else 0.85, 0.0, "bass")
        for q in (1, 3) if not busy else (0, 1, 2, 3):
            for m in V:
                add(tb + sw(q * 4 + 2), ci, m, beat * 0.25, 0.8 if q in (1, 3) else 0.6, -0.3, "chord")
    elif style == "strum8":
        arp = [V[0], V[-1], V[1 % len(V)], V[-1]]
        for e in range(8):
            add(tb + e * beat / 2, ci, arp[e % 4] + (12 if busy and e % 4 == 1 else 0), beat * 0.45, 0.9 if e % 2 == 0 else 0.7, -0.35, "chord")
            add(tb + e * beat / 2, bi_, rootb, beat * 0.4, 0.95 if e % 2 == 0 else 0.7, 0.0, "bass")
    elif style == "epcomp":
        for at, L, v in ((0, 1.4, 0.9), (1.5, 0.9, 0.7), (2.5, 1.4, 0.8)):
            for m in V:
                add(tb + at * beat, ci, m, L * beat, v, -0.2, "chord")
        for at, m in ((0, rootb), (1.5, rootb), (3, fifth if busy else rootb + 12)):
            add(tb + at * beat, bi_, m, beat * 0.9, 0.9, 0.0, "bass")
    elif style == "block":
        hits = (0, 1, 2, 3) if busy else (0,)
        for at in hits:
            for m in V + [V[0] + 12]:
                add(tb + at * beat, ci, m, (4 if len(hits) == 1 else 1) * beat * 0.98, 0.85 if at == 0 else 0.65, -0.15, "chord")
        add(tb, bi_, rootb, 4 * beat, 1.0, 0.0, "bass")
        add(tb, bi_, rootb + 12, 4 * beat, 0.6, 0.0, "bass")
        for m in V:
            add(tb + 0.01, "strings", m - 12 if m - 12 >= pl.tonic - 7 else m, 4 * beat, 0.5 if busy else 0.32, 0.3, "chord")
    elif style == "bossa":
        add(tb, bi_, rootb, beat * 1.4, 1.0, 0.0, "bass")
        add(tb + 2 * beat, bi_, fifth, beat * 1.4, 0.85, 0.0, "bass")
        pat = (0, 3, 6) if ib % 2 == 0 else (2, 5)
        for e in pat:
            for m in V[1:] if len(V) > 3 else V:
                add(tb + e * beat / 2 + 0.008, ci, m, beat * 0.45, 0.8, -0.3, "chord")
    elif style == "arp":
        seq = [rootb, rootb + 7, V[1 % len(V)] + 12 if V[1 % len(V)] + 12 < pl.tonic + 16 else V[1 % len(V)], rootb + 7] * 2
        for e, m in enumerate(seq):
            add(tb + e * beat / 2, ci, m, (8 - e) * beat / 2, 0.75 if e % 4 == 0 else 0.55, -0.2 + 0.1 * (e % 3), "chord")
    elif style in ("padloop", "dream", "trance", "jpad"):
        for i, m in enumerate(V):
            add(tb, ci, m, 4 * beat * 0.98, 0.5 if style == "trance" else 0.8, -0.35 if i % 2 else 0.35, "chord")
        tones = V + [v + 12 for v in V]
        if style == "padloop":
            add(tb, bi_, rootb, 1.6 * beat, 1.0, 0.0, "bass")
            add(tb + 2.5 * beat, bi_, rootb, 1.3 * beat, 0.85, 0.0, "bass")
            if busy:
                for e in range(8):
                    add(tb + e * beat / 2, "fmbell", tones[(e * 2) % len(tones)], beat * 0.4, 0.5, 0.45 if e % 2 else -0.45, "harm")
        elif style == "dream":
            add(tb, bi_, rootb, 3.5 * beat, 0.8, 0.0, "bass")
            order = list(range(len(tones))) + list(range(len(tones) - 2, 0, -1))
            for e in range(8):
                add(tb + e * beat / 2, "musicbox", tones[order[(e + 2 * ib) % len(order)]] + 12, beat * 0.9, 0.7 if e % 4 == 0 else 0.5,
                    0.5 if e % 2 else -0.5, "harm")
        elif style == "trance":
            for e in range(4):
                add(tb + e * beat + beat / 2, bi_, rootb, 0.4 * beat, 1.0, 0.0, "bass")
            pat = (0, 1, 2, 3, 2, 1, 2, 4) if not busy else (0, 2, 4, 3, 5, 4, 2, 1)
            for e in range(16):
                add(tb + e * s16, "tpluck", tones[pat[e % 8] % len(tones)] + 12, s16 * 0.9, 0.8 if e % 4 == 0 else 0.6,
                    0.4 if e % 2 else -0.4, "harm")
        else:  # jpad
            add(tb, bi_, rootb, 2.5 * beat, 1.0, 0.0, "bass")
            add(tb + 3 * beat, bi_, fifth, 0.9 * beat, 0.8, 0.0, "bass")
            if busy:
                for at, i in ((0, 2), (1.5, 3), (2.5, 1)):
                    add(tb + at * beat, "fmbell", tones[i % len(tones)] + 12, beat * 0.8, 0.45, 0.4 - 0.4 * i % 2, "harm")
    elif style == "lofi":
        for m in V:
            add(tb + 0.012 * (m % 3), ci, m, 3.4 * beat, 0.8, -0.2, "chord")
        if busy:
            for m in V[1:]:
                add(tb + sw(14), ci, m, 0.4 * beat, 0.5, -0.2, "chord")
        add(tb, bi_, rootb, 1.5 * beat, 1.0, 0.0, "bass")
        add(tb + sw(10), bi_, rootb, 0.6 * beat, 0.75, 0.0, "bass")
        add(tb + 3 * beat, bi_, fifth, 0.8 * beat, 0.8, 0.0, "bass")


DRUMS = {  # name -> list of (part, positions16, vel, only_busy)
    "polka": [("kick", (0, 8), 0.55, False), ("brush", (4, 12), 0.4, False), ("block", (14,), 0.25, True)],
    "tiptoe": [("block", (4,), 0.35, False), ("block2", (12,), 0.35, False), ("hat", (2, 6, 10, 14), 0.18, True)],
    "corp": [("kick", (0, 8, 10), 0.6, False), ("clap", (4, 12), 0.5, False), ("hat", (2, 6, 10, 14), 0.22, False)],
    "machine": [("kick", (0, 10), 0.55, False), ("rim", (4, 12), 0.3, False), ("snare", (12,), 0.25, True),
                ("hat", (0, 2, 4, 6, 8, 10, 12, 14), 0.12, False)],
    "boom": [("boom", (0,), 1.0, False), ("kick", (8,), 0.35, True)],
    "bossa": [("kick", (0, 8), 0.35, False), ("kick", (6, 14), 0.2, False), ("shaker", (2, 6, 10, 14), 0.14, False),
              ("shaker", (0, 4, 8, 12), 0.08, False)],
    "chase": [("kick", (0, 8), 0.6, False), ("snare", (4, 12), 0.45, False), ("snare", (14, 15), 0.18, True),
              ("hat", (2, 6, 10, 14), 0.2, False)],
    "lofi": [("kick", (0, 10), 0.6, False), ("snare", (4, 12), 0.38, False), ("hat", (2, 6, 10, 14), 0.13, False),
             ("hat", (0, 4, 8, 12), 0.08, False)],
    "slowbreak": [("kickdeep", (0, 10), 0.9, False), ("kickdeep", (7,), 0.5, True), ("snare", (4, 12), 0.55, False),
                  ("snare", (15,), 0.15, True), ("hat", (2, 6, 10, 14), 0.18, False), ("hat", (0, 4, 8, 12), 0.1, True)],
    "slow4": [("kickdeep", (0, 4, 8, 12), 0.85, False), ("clap", (4, 12), 0.4, False), ("ohat", (2, 6, 10, 14), 0.14, False)],
    "trance": [("kick909", (0, 4, 8, 12), 0.9, False), ("clap", (4, 12), 0.45, False), ("ohat", (2, 6, 10, 14), 0.2, False),
               ("hat", (1, 3, 5, 7, 9, 11, 13, 15), 0.08, True)],
    "jungle": [("hat", (2, 6, 10, 14), 0.14, False), ("hat", (0, 4, 8, 12), 0.08, True)],
    "none": [],
}


def _jungle_pattern(rng):
    """Two seeded bars of a chopped break: kick on 1, snares on 2 and 4, then shuffled kicks and ghost snares."""
    bars = []
    for b in range(2):
        hits = [("kickdeep", 0, 1.0), ("snare", 4, 0.8), ("snare", 12, 0.8)]
        for p in sorted(rng.choice([6, 7, 10, 11], size=int(rng.integers(1, 3)), replace=False)):
            hits.append(("kickdeep", int(p), 0.75))
        for p in sorted(rng.choice([1, 3, 6, 9, 11, 14, 15], size=int(rng.integers(2, 4)), replace=False)):
            if not any(h[1] == p for h in hits):
                hits.append(("snare", int(p), float(rng.uniform(0.15, 0.3))))
        bars.append(hits)
    return bars
BOSSA_RIM = ((0, 6, 12), (4, 10))


def _drums(D, tb, beat, s16, ib, busy, ptype, bi, add, sw):
    kit = D["drums"]
    for name, pos, vel, ob in DRUMS[kit]:
        if ob and not busy:
            continue
        if kit == "boom" and name == "boom" and not busy and ib % 2 == 1:
            continue
        for p in pos:
            add(tb + sw(p), name, 0, 0, vel, 0.25 if name in ("hat", "shaker", "rim") else 0.0, "perc", "p")
    if kit == "jungle":
        for name, p, vel in D["jpat"][ib % 2]:
            add(tb + p * s16, name, 0, 0, vel, 0.0, "perc", "p")
    if kit == "bossa":
        for p in BOSSA_RIM[ib % 2]:
            add(tb + p * s16, "rim", 0, 0, 0.22, -0.2, "perc", "p")


# ----------------------------------------------------------------------------- render
def _render(ev, N, D, loop, fade_in, total):
    from scipy.signal import butter, lfilter, sosfilt
    G = D["g"]
    pad = int(6.0 * SR)
    out = np.zeros((N + pad, 2), np.float32)
    cache = {}
    for t, kind, name, m, dur, vel, pan, part in ev:
        if kind == "p":
            x = _perc(name)
        else:
            k = (name, m, dur)
            x = cache.get(k)
            if x is None:
                x = cache[k] = _inst(name, m, dur)
        s = int(round(t * SR))
        if s < 0:
            x = x[-s:]; s = 0
        if s >= N + pad or not len(x):
            continue
        x = x[: N + pad - s]
        g = vel * G[part]
        th = (pan + 1) * np.pi / 4
        out[s:s + len(x), 0] += x * (g * math.cos(th) * 1.414)
        out[s:s + len(x), 1] += x * (g * math.sin(th) * 1.414)
    if loop:
        tail = out[N:]
        for i in range(0, len(tail), N):
            seg = tail[i:i + N]
            out[:len(seg)] += seg
        out = out[:N]
    else:
        out = out[:N]
    # small room: low-passed multi-tap echo (circular in loop mode)
    wet_src = 0.5 * (out[:, 0] + out[:, 1])
    b, a = [0.35], [1, -0.65]
    if loop:
        pre = min(N, SR)
        wet_src = lfilter(b, a, np.concatenate([wet_src[-pre:], wet_src]))[pre:]
    else:
        wet_src = lfilter(b, a, wet_src)
    wet_src = wet_src.astype(np.float32) * D["verb"]
    for i, (ms, g) in enumerate(((23, 0.9), (37, 0.75), (53, 0.6), (71, 0.5), (97, 0.38), (131, 0.28), (173, 0.18))):
        d = int(ms * SR / 1000)
        c = i % 2
        if d >= N:
            continue
        if loop:
            out[:, c] += g * np.roll(wet_src, d)
        else:
            out[d:, c] += g * wet_src[:-d]
    def filt(sos, x):  # circular pre-roll in loop mode so the seam stays continuous
        if not loop:
            return sosfilt(sos, x, axis=0)
        pre = min(N, SR // 2)
        return sosfilt(sos, np.concatenate([x[-pre:], x]), axis=0)[pre:]

    eq = _peaking(2800, -4.5, 0.9)  # speech pocket: the tune sits ~7 dB under the voice, keep 2-4 kHz for consonants
    if loop:
        out = filt(eq, out)
        out -= out.mean(axis=0, keepdims=True)
    else:
        out = filt(np.vstack([butter(2, 25, btype="high", fs=SR, output="sos"), eq]), out)
    rms = float(np.sqrt(np.mean(out ** 2))) or 1e-6
    out *= 0.12 / rms
    out = np.tanh(out * 1.4) / 1.4
    # the soft clip adds a little 3rd-order distortion (~-40 dB); keep it out of the >8 kHz band
    out = filt(butter(8, 7900, btype="low", fs=SR, output="sos"), out).astype(np.float32)
    if not loop:
        fi = int(min(fade_in, total / 3) * SR)
        if fi > 0:
            out[:fi] *= (np.sin(np.linspace(0, np.pi / 2, fi)) ** 2)[:, None]
        fo = min(N, int(0.12 * SR))
        out[-fo:] *= (np.cos(np.linspace(0, np.pi / 2, fo)) ** 2)[:, None]
    return np.ascontiguousarray(out, dtype=np.float32)


KICKS = ("kick", "kickdeep", "kick909")


def _mix(ev, N, D, loop):
    """Dry stereo mix with kick-keyed sidechain 'breathing' on chords and bass; note tails wrap around in loop mode."""
    G = D["g"]
    pad = int(6.0 * SR)
    out = np.zeros((N + pad, 2), np.float32)
    bus = np.zeros((N + pad, 2), np.float32)
    depth = D["rev"].get("duck", 0.0)
    kicks = []
    cache = {}
    for t, kind, name, m, dur, vel, pan, part in ev:
        if kind == "p":
            x = _perc(name)
            if name in KICKS:
                kicks.append((t, vel))
        else:
            k = (name, m, dur)
            x = cache.get(k)
            if x is None:
                x = cache[k] = _inst(name, m, dur)
        s = int(round(t * SR))
        if s < 0:
            x = x[-s:]; s = 0
        if s >= N + pad or not len(x):
            continue
        x = x[: N + pad - s]
        g = vel * G[part]
        th = (pan + 1) * np.pi / 4
        dst = bus if (depth and part in ("chord", "bass")) else out
        dst[s:s + len(x), 0] += x * (g * math.cos(th) * 1.414)
        dst[s:s + len(x), 1] += x * (g * math.sin(th) * 1.414)

    def fold(buf):
        if loop:
            for i in range(N, len(buf), N):
                seg = buf[i:i + N]
                buf[:len(seg)] += seg
        return buf[:N]
    out, bus = fold(out), fold(bus)
    if depth:
        env = np.ones(N, np.float32)
        L = int(0.5 * SR)
        tl = np.arange(L) / SR
        shape = (depth * np.minimum(1, tl / 0.004) * np.exp(-tl / 0.16)).astype(np.float32)
        for t, vel in kicks:
            s = int(round(t * SR))
            idx = np.arange(s, s + L)
            idx = idx % N if loop else idx[(idx >= 0) & (idx < N)]
            env[idx] = np.minimum(env[idx], 1 - shape[: len(idx)] * min(1.0, vel + 0.1))
        out += bus * env[:, None]
    return out


def _slow_down(x, n_out, slow, loop):
    """Resample so everything plays at `slow` x speed (pitch drops with it, like a slowed upload)."""
    from fractions import Fraction
    from scipy.signal import resample_poly
    fr = Fraction(slow).limit_denominator(16)
    up, down = fr.denominator, fr.numerator
    if loop:
        k = down * (SR // (4 * down))
        ext = np.concatenate([x[-k:], x, x[:k]])
        y = resample_poly(ext, up, down, axis=0)[k * up // down:]
    else:
        y = resample_poly(x, up, down, axis=0)
    y = y[:n_out]
    if len(y) < n_out:
        y = np.concatenate([y, np.zeros((n_out - len(y), 2))])
    return y.astype(np.float32)


def _reverb_ir(rt60, ch):
    """Synthetic hall impulse response: band-limited decaying noise (the IR only - the dry path stays clean), 20 ms
    pre-delay, -90 dB at its end and then exactly zero, unit energy. Different seed per channel = decorrelated L/R."""
    from scipy.signal import butter, sosfilt
    L = int(rt60 * 1.5 * SR)
    t = np.arange(L) / SR
    x = np.random.default_rng(9001 + ch).standard_normal(L)
    lo = sosfilt(butter(2, 2500, btype="low", fs=SR, output="sos"), x)
    hi = sosfilt(butter(2, [2500, 5500], btype="band", fs=SR, output="sos"), x)
    ir = lo * np.exp(-6.9 * t / rt60) + 0.5 * hi * np.exp(-6.9 * t / (rt60 * 0.45))  # highs die sooner (dark tail)
    ir *= np.minimum(1, t / 0.03)
    ir[-int(0.1 * L):] *= np.linspace(1, 0, int(0.1 * L))
    ir = np.concatenate([np.zeros(int(0.02 * SR)), ir])
    return ir / np.sqrt(np.sum(ir ** 2))


def _post_wave(x, N, D, loop, fade_in, total, mood):
    from scipy.signal import butter, sosfilt, fftconvolve
    R = D["rev"]
    x = x.astype(np.float64)
    if R.get("wobble"):  # tape wobble: slowly modulated delay, peak pitch drift ~ +-10 cents
        t = np.arange(N) / SR
        r1, r2 = 0.23, 0.83
        if loop:  # whole number of cycles over the loop so the seam matches
            r1, r2 = max(1, round(r1 * total)) / total, max(1, round(r2 * total)) / total
        d = 0.005 + 0.0034 * np.sin(2 * np.pi * r1 * t) + 0.0004 * np.sin(2 * np.pi * r2 * t + 1.3)
        pos = np.arange(N) - d * SR
        if loop:
            pos %= N
            xe = np.concatenate([x, x[:1]])
        else:
            pos = np.clip(pos, 0, N - 1)
            xe = x
        i0 = np.floor(pos).astype(np.int64)
        fr = (pos - i0)[:, None]
        x = xe[i0] * (1 - fr) + xe[np.minimum(i0 + 1, len(xe) - 1)] * fr
    mono = 0.5 * (x[:, 0] + x[:, 1])
    wet = np.zeros_like(x)
    for c in range(2):
        ir = _reverb_ir(R["rt60"], c)
        if loop:  # circular convolution (IR folded onto the loop length)
            irf = np.zeros(N)
            for i in range(0, len(ir), N):
                seg = ir[i:i + N]
                irf[:len(seg)] += seg
            wet[:, c] = np.fft.irfft(np.fft.rfft(mono) * np.fft.rfft(irf), N)
        else:
            wet[:, c] = fftconvolve(mono, ir)[:N]
    x = x + R["wet"] * wet

    def filt(sos, y):
        if not loop:
            return sosfilt(sos, y, axis=0)
        pre = min(N, SR // 2)
        return sosfilt(sos, np.concatenate([y[-pre:], y]), axis=0)[pre:]
    eq = _peaking(2800, -4.5, 0.9)
    if loop:
        x = filt(eq, x)
        x -= x.mean(axis=0, keepdims=True)
    else:
        x = filt(np.vstack([butter(2, 25, btype="high", fs=SR, output="sos"), eq]), x)
    rms = float(np.sqrt(np.mean(x ** 2))) or 1e-6
    x *= 0.12 / rms
    x = np.tanh(x * 1.4) / 1.4
    x = filt(butter(8, R.get("lp", 7900), btype="low", fs=SR, output="sos"), x).astype(np.float32)
    if not loop:
        fi = int(min(fade_in, total / 3) * SR)
        if fi > 0:
            x[:fi] *= (np.sin(np.linspace(0, np.pi / 2, fi)) ** 2)[:, None]
        fo = min(N, int(R.get("fo", 0.12) * SR))
        x[-fo:] *= (np.cos(np.linspace(0, np.pi / 2, fo)) ** 2)[:, None]
    return np.ascontiguousarray(x, dtype=np.float32)


def _peaking(f0, gain_db, q):
    """RBJ peaking biquad as one sos row."""
    A = 10 ** (gain_db / 40)
    w = 2 * np.pi * f0 / SR
    al = math.sin(w) / (2 * q)
    b = np.array([1 + al * A, -2 * math.cos(w), 1 - al * A])
    a = np.array([1 + al / A, -2 * math.cos(w), 1 - al / A])
    return np.concatenate([b / a[0], a / a[0]])[None, :]


def write_wav(path, x):
    import wave
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())


def _demo(outdir, seconds=20.0, seed=1):
    from pathlib import Path
    od = Path(outdir); od.mkdir(parents=True, exist_ok=True)
    for mood in TUNE_MOODS:
        t = time.process_time()
        x = synth_tune(seconds, mood, seed)
        dt = time.process_time() - t
        write_wav(od / f"{mood}.wav", x)
        print(f"{mood:13s} {dt:5.2f}s cpu  peak {np.abs(x).max():.3f}  rms {np.sqrt(np.mean(x ** 2)):.4f}  "
              f"dc {x.mean(axis=0).max():+.1e}  -> {od / (mood + '.wav')}")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "--demo" and len(a) >= 2:
        sec = float(a[a.index("--seconds") + 1]) if "--seconds" in a else 20.0
        sd = int(a[a.index("--seed") + 1]) if "--seed" in a else 1
        _demo(a[1], sec, sd)
    else:
        print(__doc__)
        print("moods:", ", ".join(TUNE_MOODS))
