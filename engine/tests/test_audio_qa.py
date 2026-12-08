"""Audio profile "ps2cutscene" (maxim) and the objective audio QA gates (audio_qa.py): synthetic signals only, a temp
STUDIO_HOME, no TTS model needed.

    cd engine && ~/VideoStudio/.venv/bin/python -m unittest tests.test_audio_qa -v
"""
import json, os, sys, tempfile, unittest, wave
from pathlib import Path

import numpy as np

TMP = Path(tempfile.mkdtemp(prefix="studio-aqa-"))
os.environ["STUDIO_HOME"] = str(TMP / "home")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import studio  # noqa: E402
import audio_qa  # noqa: E402
import audio_profiles  # noqa: E402
import music_sting  # noqa: E402
import sfx  # noqa: E402
from voice import dsp, presets  # noqa: E402


def wav(path, x, sr):
    x = np.asarray(x, dtype=np.float64)
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1 if x.ndim == 1 else x.shape[1]); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())


def word(sr, dur=0.3, f=180.0, amp=0.3, fade=0.01):
    """A 'word': a harmonic tone with raised-cosine edges."""
    t = np.arange(int(dur * sr)) / sr
    x = amp * (np.sin(2 * np.pi * f * t) + 0.4 * np.sin(4 * np.pi * f * t) + 0.2 * np.sin(6 * np.pi * f * t)) / 1.6
    k = int(fade * sr)
    if k:
        r = np.sin(np.linspace(0, np.pi / 2, k)) ** 2
        x[:k] *= r; x[-k:] *= r[::-1]
    return x


def voice_track(sr, total, starts, dur=0.3, **kw):
    v = np.zeros(int(total * sr))
    for s in starts:
        w = word(sr, dur, **kw)
        i = int(s * sr)
        v[i:i + len(w)] += w[:len(v) - i]
    return v


class Joins(unittest.TestCase):
    def test_hard_cut_is_a_click_faded_is_not(self):
        sr = 24000
        good = voice_track(sr, 2.0, [0.5, 1.2])
        self.assertEqual(audio_qa.join_clicks(good, sr), [])
        bad = good.copy()
        i = int(0.5 * sr) + int(0.15 * sr)
        bad[i:int(1.2 * sr)] = 0.0  # word cut off mid-waveform: a step into digital silence
        cl = audio_qa.join_clicks(bad, sr)
        self.assertTrue(cl and abs(cl[0][0] - i / sr) < 0.002 and "step" in cl[0][1], cl)

    def test_zero_crossings_inside_words_are_not_joins(self):
        sr = 24000
        v = voice_track(sr, 1.0, [0.2], dur=0.5)
        v[int(0.4 * sr)] = 0.0  # a lone exact zero inside a word (16-bit rounding)
        self.assertEqual(audio_qa.join_clicks(v, sr), [])


class Floor(unittest.TestCase):
    def test_gap_floor(self):
        sr = 24000
        starts = [0.3, 1.0, 1.7]
        v = voice_track(sr, 2.5, starts)
        words = [(s, s + 0.3) for s in starts]
        med, worst, n = audio_qa.gap_floor(v, sr, words)
        self.assertEqual(n, 2)
        self.assertLess(worst, -100)
        hiss = v + np.random.default_rng(1).normal(0, 0.01, len(v))
        med, worst, n = audio_qa.gap_floor(hiss, sr, words)
        self.assertGreater(med, -60)  # -40 dBFS hiss between words fails the -60 gate

    def test_hf_in_gaps(self):
        sr = 48000
        rng = np.random.default_rng(2)
        x = audio_qa._fft_band(rng.normal(0, 0.05, 3 * sr), sr, hi=4000, order=8)  # a lo-fi bed: nothing up top
        words = [(0.5, 0.8), (1.6, 1.9)]
        self.assertLess(audio_qa.hf_in_gaps(x, sr, words, 3.0), -60)
        y = x + rng.normal(0, 0.01, len(x))  # broadband hiss on top
        self.assertGreater(audio_qa.hf_in_gaps(y, sr, words, 3.0), -60)


class LastWordAndOffsets(unittest.TestCase):
    def test_last_word(self):
        sr = 24000
        v = voice_track(sr, 3.0, [1.0, 2.0])
        ok, _ = audio_qa.last_word(v, sr, 3.0, 2.3)
        self.assertTrue(ok)
        cut = voice_track(sr, 2.15, [1.0, 2.0])  # the video ends 0.15 s into the last word
        ok, txt = audio_qa.last_word(cut, sr, 2.15, 2.3)
        self.assertFalse(ok, txt)

    def test_onsets_and_lag(self):
        sr = 24000
        v = voice_track(sr, 3.0, [0.5, 1.5], fade=0.002)
        offs = audio_qa.onset_offsets(v, sr, [0.5, 1.55])
        self.assertLess(abs(offs[0]), 0.01)
        self.assertAlmostEqual(offs[1], -0.05, delta=0.01)
        v48 = voice_track(48000, 3.0, [0.5, 1.5])
        late = np.concatenate([np.zeros(240), v48])[:len(v48)]  # final 5 ms late
        self.assertAlmostEqual(audio_qa.mix_lag(v48, late), 5.0, delta=0.5)


class Balance(unittest.TestCase):
    def test_speech_over_gap(self):
        sr = 48000
        rng = np.random.default_rng(3)
        starts = np.arange(0.3, 9.0, 1.2)
        v = voice_track(sr, 10.0, starts, dur=0.6, amp=0.3)
        words = [(s, s + 0.6) for s in starts]
        bed = audio_qa._fft_band(rng.normal(0, 1, len(v)), sr, 100, 4000)
        for under, lo, hi in ((0.0, 1.5, 4.5), (12.0, 10.0, 15.0)):  # bed level relative to the voice (K-weighted)
            kv = np.mean(audio_qa.k_weight(v)[v != 0] ** 2)
            kb = np.mean(audio_qa.k_weight(bed) ** 2)
            b = bed * np.sqrt(kv / kb) * 10 ** (-under / 20)
            sog = audio_qa.speech_over_gap(v + b, words, 10.0)
            self.assertTrue(lo <= sog <= hi, (under, sog))

    def test_ride_never_pumps_sidechain_does(self):
        spans = [(0.2, 1.4), (1.8, 3.0), (4.5, 6.0)]
        g = music_sting.ride_gain(8000, spans, 1.5, sr=1000)
        gd = 20 * np.log10(g)
        self.assertLessEqual(audio_qa.gain_moves(gd, 1000), 1.6)
        self.assertAlmostEqual(float(gd.min()), -1.5, delta=0.01)
        step = np.where((np.arange(8000) > 2000) & (np.arange(8000) < 3000), -12.0, 0.0)  # a 12 dB ducker grab
        self.assertGreater(audio_qa.gain_moves(step, 1000), 3.0)
        # the real ffmpeg sidechain, as cmd_mix configures it for plain beds, on stems: speech bursts over a steady bed
        sr = 48000
        d = TMP / "sc"
        wav(d / "voice.wav", voice_track(24000, 6.0, [1.0, 3.5], dur=1.2, amp=0.5), 24000)
        t = np.arange(6 * sr) / sr
        wav(d / "music.wav", np.stack([0.3 * np.sin(2 * np.pi * 220 * t)] * 2, 1), sr)
        gd, pps = audio_qa.sidechain_gain(d / "voice.wav", d / "music.wav", 0.5, studio.DUCK_BED, studio.VOICE_CHAIN)
        self.assertGreater(audio_qa.gain_moves(gd, pps), 3.0)  # the old met-me mixes moved 12 dB per 0.25 s


class Profile(unittest.TestCase):
    def spec(self, **kw):
        s = {"title": "x", "format": "vertical", "scenes": [{"say": "One line here."}, {"say": "Two."}, {"say": "Three is the closer."}]}
        s.update(kw)
        return s

    def test_aliases_and_defaults(self):
        for name in ("ps2cutscene", "maxim", "ps2-cutscene", {"profile": "MAXIM"}):
            s = audio_profiles.apply(self.spec(audio=name))
            self.assertEqual(s["_audio"], "ps2cutscene")
            self.assertEqual(s["voice"], {"preset": "maxim-monologue"})
            self.assertEqual(s["music"]["mood"], "cutscene-bed")
            self.assertEqual(s["sfx"], {"style": "retro", "lowpass": 6000})
            self.assertEqual((s["leadIn"], s["sceneHead"], s["sceneTail"]), (0.06, 0.08, 0.08))
            self.assertEqual(s["scenes"][-2]["pause"], 0.7)  # the beat before the closing line
            self.assertTrue(0 <= s["scenes"][0]["pause"] <= 0.2)
            self.assertNotIn("pause", s["scenes"][-1])
        self.assertIsNone(audio_profiles.apply(self.spec())["scenes"][0].get("pause"))
        self.assertIsNone(audio_profiles.canon("nope"))
        nat = audio_profiles.apply(self.spec(audio={"profile": "maxim", "voice": "natural"}))
        self.assertEqual(nat["voice"]["preset"], "natural-maxim")

    def test_explicit_keys_win(self):
        s = audio_profiles.apply(self.spec(audio="maxim", voice={"preset": "cutscene-monologue"}, music={"file": "a.wav"},
                                           sceneTail=0.4, sfx={"style": None}))
        self.assertEqual(s["voice"], {"preset": "cutscene-monologue"})
        self.assertEqual(s["music"], {"file": "a.wav"})
        self.assertEqual(s["sceneTail"], 0.4)
        self.assertIsNone(s["sfx"]["style"])
        self.assertEqual(s["sfx"]["lowpass"], 6000)

    def test_resolve_spec_and_mix_info(self):
        pd = TMP / "proj"; (pd / "audio").mkdir(parents=True, exist_ok=True)
        r = studio.resolve_spec(pd, self.spec(audio="maxim"))
        self.assertEqual(studio.voice_cfg(r)["voice"], presets.PRESETS["maxim-monologue"]["voice"])
        (pd / "audio" / "music.flac").write_bytes(b"x")
        self.assertEqual(studio.duck_info(pd, r), {"mode": "ride", "ride_db": 1.5})
        plain = studio.resolve_spec(pd, self.spec(music={"mood": "calm"}))
        self.assertEqual(studio.duck_info(pd, plain)["mode"], "sidechain")
        self.assertEqual(studio.duck_info(pd, studio.resolve_spec(pd, self.spec(music="none"))), None)

    def test_scene_sets(self):
        sc = lambda k: {"say": "x", "visual": {"type": "scene3d", "set": {"kind": k}}}
        spec = {"scenes": [sc("ps2_trading_lodge"), {"say": "y", "visual": {"type": "scene3d"}}, sc("ski_slope"), sc("golf_course"), sc("office")]}
        self.assertEqual(audio_profiles.scene_sets(spec), ["interior", "interior", "outdoor", "outdoor", "interior"])
        self.assertEqual(audio_profiles.scene_sets({"scenes": [{"say": "a"}]}), ["interior"])

    def test_loudness_target(self):
        self.assertTrue(studio.loudness_check("narration", -14.4, -14.0, 1.5)[2])
        self.assertFalse(studio.loudness_check("narration", -12.0, -14.0, 1.5)[2])
        self.assertTrue(studio.loudness_check("narration", -12.0)[2])  # default tolerance unchanged


class Bed(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sr = music_sting.SR
        speech = [(0.1, 2.5), (2.9, 4.6), (5.0, 7.2), (8.3, 10.6)]
        cls.x = music_sting.synth_bed(12.0, closer=8.3, last_word=10.6, speech=speech, seed=3,
                                      ambience=[(0, 5, "interior"), (5, 13, "outdoor")])

    def test_shape_start_end(self):
        x, sr = self.x, self.sr
        self.assertEqual(x.shape, (12 * sr, 2))
        self.assertLessEqual(np.abs(x).max(), 1.0)
        self.assertEqual(float(np.abs(x[-1]).max()), 0.0)  # lands on digital zero: no click at the cut
        self.assertLess(audio_qa.db(audio_qa.rms(x[:int(0.002 * sr)])), -40)  # 30 ms fade-in from silence...
        self.assertGreater(audio_qa.db(audio_qa.rms(x[int(0.1 * sr):int(0.4 * sr)])), -30)  # ...then present from the start
        mid = audio_qa.db(audio_qa.rms(x[int(3 * sr):int(8 * sr)]))
        self.assertLess(abs(audio_qa.db(audio_qa.rms(x[int(0.3 * sr):int(1.0 * sr)])) - mid), 8)  # no long fade-in

    def test_dark_and_deterministic(self):
        m = self.x.mean(1)
        S = np.abs(np.fft.rfft(m)) ** 2
        f = np.fft.rfftfreq(len(m), 1 / self.sr)
        share = lambda a, b: 10 * np.log10(S[(f >= a) & (f < b)].sum() / S.sum())
        self.assertLess(share(8000, 22050), -30)  # lo-fi top like the references' beds
        self.assertGreater(share(0, 100), -6)     # heavy low end like theirs
        self.assertGreater(share(300, 2000), -9)  # but not only bass
        y = music_sting.synth_bed(12.0, closer=8.3, last_word=10.6, speech=[(0.1, 2.5)], seed=3,
                                  ambience=[(0, 5, "interior"), (5, 13, "outdoor")])
        z = music_sting.synth_bed(12.0, closer=8.3, last_word=10.6, speech=[(0.1, 2.5)], seed=3,
                                  ambience=[(0, 5, "interior"), (5, 13, "outdoor")])
        self.assertTrue(np.array_equal(y, z))

    def test_loop_is_seamless(self):
        x = music_sting.synth_bed(8.0, seed=5, loop=True)
        step = np.abs(x[0] - x[-1]).max()
        typical = np.percentile(np.abs(np.diff(x[:, 0])), 99)
        self.assertLess(step, 3 * typical)

    def test_from_timeline(self):
        tl = {"total": 6.0, "scenes": [{"start": 0.0, "dur": 3.0, "phrases": [{"start": 0.1, "end": 2.6}]},
                                       {"start": 3.0, "dur": 3.0, "phrases": [{"start": 0.3, "end": 2.0}]}]}
        x = music_sting.bed_from_timeline(tl, sets=["interior", "outdoor"])
        self.assertEqual(x.shape[0], 6 * music_sting.SR)


class VoiceAndSfx(unittest.TestCase):
    def test_presets(self):
        p = presets.PRESETS
        self.assertEqual(p["maxim-monologue"]["fx"], "maxim")
        self.assertEqual(p["natural-maxim"]["persona"], p["natural-cutscene"]["persona"])  # same designed voice
        self.assertEqual(p["natural-maxim"]["fallback"], "maxim-monologue")
        self.assertEqual(presets.NATURAL["maxim-monologue"], "natural-maxim")
        self.assertEqual(presets.for_style("maxim", 2, natural=False)["narrator"], "maxim-monologue")
        self.assertEqual(presets.for_style("ps2-cutscene", 0, natural=True)["narrator"], "natural-maxim")
        self.assertEqual(audio_profiles.PROFILES["ps2cutscene"]["voice"], "maxim-monologue")

    def test_maxim_fx(self):
        sr = 24000
        self.assertLess(np.abs(dsp.apply_fx(np.zeros(sr), sr, "maxim")).max(), 1e-9)
        n = np.random.default_rng(4).standard_normal(4 * sr) * 0.1
        a, b = dsp.apply_fx(n, sr, "maxim"), dsp.apply_fx(n, sr, "dry")
        S0, Sa, Sb = (np.abs(np.fft.rfft(y)) ** 2 for y in (n, a, b))
        f = np.fft.rfftfreq(len(n), 1 / sr)
        band = lambda S, lo, hi: 10 * np.log10(S[(f >= lo) & (f < hi)].sum() / S0[(f >= lo) & (f < hi)].sum())
        self.assertGreater(band(Sa, 1200, 1800) - band(Sb, 1200, 1800), 1.5)   # more presence than `dry`
        self.assertLess(band(Sa, 150, 280) - band(Sb, 150, 280), -2.0)        # less low-mid weight
        self.assertLess(band(Sa, 8000, 12000), -20)                            # same dull top

    def test_sfx_lowpass(self):
        tl = {"total": 2.0, "fps": 30, "scenes": [{"start": 0.0, "dur": 2.0, "phrases": []}], "captions": []}
        out = TMP / "fx" / "a.wav"
        base = {"scenes": [{}], "sfx": {"auto": False, "events": [{"name": "typing", "at": 0.3, "dur": 1.0}]}}
        self.assertTrue(sfx.render_track(base, tl, str(out)))
        x0, _ = sfx.read_wav(out)
        lp = json.loads(json.dumps(base)); lp["sfx"]["lowpass"] = 6000
        self.assertTrue(sfx.render_track(lp, tl, str(out)))
        x1, sr = sfx.read_wav(out)
        def hf(x):  # energy above 10 kHz, dB
            S = np.abs(np.fft.rfft(x)) ** 2
            return 10 * np.log10(S[np.fft.rfftfreq(len(x), 1 / sr) >= 10000].sum() + 1e-20)
        self.assertLess(hf(x1), hf(x0) - 15)


class ProjectGates(unittest.TestCase):
    """audio_qa.checks() end to end on a synthetic project (voice stem, ride bed, final as a 48 kHz wav)."""

    def make(self, bad=False):
        pd = TMP / ("gates-bad" if bad else "gates")
        total = 6.0
        starts = [0.3, 1.2, 2.4, 3.5]
        v = voice_track(24000, total, starts, dur=0.6)
        if bad:
            v[int(2.7 * 24000):int(2.9 * 24000)] = 0.0  # a clip cut mid-word
        wav(pd / "audio" / "voice.wav", v, 24000)
        tl = {"total": total, "scenes": [{"start": 0.0, "dur": total, "phrases": [{"start": s, "end": s + 0.6} for s in starts]}],
              "captions": [{"start": s, "end": s + 0.6, "words": [{"w": "w", "s": s, "e": s + 0.6}]} for s in starts]}
        v48 = np.interp(np.arange(int(total * 48000)) / 2, np.arange(len(v)), v)
        rng = np.random.default_rng(5)
        bed = audio_qa._fft_band(rng.normal(0, 0.02, len(v48)), 48000, 100, 3000)
        g = music_sting.ride_gain(len(bed), [(s, s + 0.6) for s in starts], 1.5, sr=48000)
        mix = v48 + bed * g
        k = int(0.03 * 48000)
        mix[:k] *= np.linspace(0, 1, k); mix[-k:] *= np.linspace(1, 0, k)
        wav(pd / "out" / "final.wav", np.stack([mix, mix], 1), 48000)
        return pd, tl

    def test_good_and_bad(self):
        pd, tl = self.make()
        prof = audio_profiles.PROFILES["ps2cutscene"]
        res = {k: (v, ok) for k, v, ok in audio_qa.checks(pd, {}, tl, pd / "out" / "final.wav", prof, duck={"mode": "ride", "ride_db": 1.5})}
        for k in ("clicks at joins", "noise floor between words", "last word not cut", "a/v offset (word timing vs audio)",
                  "a/v offset (final vs voice stem)", "true peak / clipping", "ducking pumping", "hiss band in pauses",
                  "clean start/end", "stereo balance / DC", "line levels"):
            self.assertTrue(res[k][1], (k, res[k][0]))
        self.assertIn("voice over music", res)
        pd, tl = self.make(bad=True)
        res = {k: (v, ok) for k, v, ok in audio_qa.checks(pd, {}, tl, pd / "out" / "final.wav", prof, duck={"mode": "ride", "ride_db": 1.5})}
        self.assertFalse(res["clicks at joins"][1], res["clicks at joins"][0])


if __name__ == "__main__":
    unittest.main()
