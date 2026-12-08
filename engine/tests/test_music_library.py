"""engine/music_library.py: library selection, fallback to the synth bed, loop tiling, licence and originality gates,
and the studio wiring (cmd_music with the ps2cutscene profile). Synthetic signals and a temp library only: no model,
no reference audio, no network.

    cd engine && ~/VideoStudio/.venv/bin/python -m unittest tests.test_music_library -v
"""
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import numpy as np

TMP = Path(tempfile.mkdtemp(prefix="studio-mlib-"))
os.environ["STUDIO_HOME"] = str(TMP / "home")
os.environ["STUDIO_MUSIC_LIB"] = str(TMP / "lib")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import music_library as ml  # noqa: E402
import music_sting  # noqa: E402

SR = ml.SR


def tone_loop(bpm=110.0, bars=4, reps=4, seed=0):
    """A repeating 'song': a chord per bar (pitch differs per bar) with an eighth-note pulse, `reps` repeats."""
    rnd = np.random.RandomState(seed)
    beat = 60 / bpm
    n_bar = int(round(4 * beat * SR))
    roots = [110.0, 92.5, 123.5, 82.4]
    one = []
    for b in range(bars):
        t = np.arange(n_bar) / SR
        env = 0.5 + 0.5 * np.exp(-(t % (beat / 2)) / 0.08)
        x = sum(np.sin(2 * np.pi * roots[b % 4] * r * t) / r for r in (1, 1.5, 2, 3)) * env * 0.2
        one.append(x)
    y = np.concatenate(one * reps)
    y = y + rnd.normal(0, 1e-4, len(y))
    return np.stack([y, y * 0.98], 1), 4 * bars * beat


def make_lib(tracks):
    lib = TMP / "lib"
    lib.mkdir(parents=True, exist_ok=True)
    man = {"version": 1, "tracks": []}
    for t in tracks:
        x = t.pop("_x")
        ml.write_audio(lib / t["file"], x)
        man["tracks"].append(t)
    ml.save_manifest(man, lib)
    return lib


class Tiling(unittest.TestCase):
    def test_tile_length_and_seamless(self):
        x, L = tone_loop()
        a, b = L, 2 * L
        y = ml.tile(x, 3.3 * L, a, b, xf=0.5)
        self.assertEqual(len(y), int(round(3.3 * L * SR)))
        ib = int(round(b * SR))
        for k in (1, 2, 3):   # at each jump back to a the output continues exactly like the source past b (no step)
            i = (ib - int(round(a * SR))) * k
            if i < len(y) - 10:
                self.assertLess(np.abs(y[i - 5:i + 5, 0] - x[ib - 5:ib + 5, 0]).max(), 0.02)
        self.assertTrue(np.allclose(y[:1000], x[int(round(a * SR)):int(round(a * SR)) + 1000]))

    def test_find_loop_is_whole_bars(self):
        x, L = tone_loop(bpm=110.0, reps=5)
        lp = ml.find_loop(x, 110.0, min_s=8.0, max_s=20.0, head=1.0, tail=2.0)
        self.assertIsNotNone(lp)
        a, b, _ = lp
        bar = 4 * 60 / 110.0
        self.assertAlmostEqual(((b - a) / bar) % 1, 0.0, places=3)
        self.assertGreaterEqual(b - a, 8.0)

    def test_estimate_bpm(self):
        x, _ = tone_loop(bpm=110.0)
        self.assertLess(abs(ml.estimate_bpm(x) - 110.0), 4.0)


class Selection(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        x, L = tone_loop()
        tr = []
        for i, clo in enumerate((0.3, 0.5, 0.7, 0.4, 0.95)):
            tr.append({"_x": x, "id": f"cutscene-t{i}", "mood": "cutscene", "file": f"cutscene/t{i}.flac", "loop": [L, 2 * L],
                       "start": L, "closeness": clo, "accepted": clo <= ml.CLOSENESS_MAX, "source": "synth", "licence": "original"})
        tr.append({"_x": x, "id": "maxim-t0", "mood": "maxim", "file": "maxim/t0.flac", "loop": [L, 2 * L], "start": L,
                   "closeness": 0.4, "accepted": True, "source": "cc0", "licence": "CC0", "title": "T", "author": "A", "url": "u"})
        tr.append({"_x": x, "id": "maxim-gone", "mood": "maxim", "file": "maxim/missing.flac", "loop": [L, 2 * L],
                   "closeness": 0.1, "accepted": True})
        cls.lib = make_lib(tr)
        (cls.lib / "maxim" / "missing.flac").unlink()
        cls.L = L

    def test_tracks_for_filters_and_sorts(self):
        ids = [t["id"] for t in ml.tracks_for("cutscene", self.lib)]
        self.assertEqual(ids, ["cutscene-t0", "cutscene-t3", "cutscene-t1", "cutscene-t2"])  # rejected t4 left out
        self.assertEqual([t["id"] for t in ml.tracks_for("maxim", self.lib)], ["maxim-t0"])   # missing file left out

    def test_pick_deterministic_and_pinned(self):
        a = ml.pick("cutscene", "A very Wharton time", self.lib)
        self.assertEqual(a["id"], ml.pick("cutscene", "A very Wharton time", self.lib)["id"])
        picks = {ml.pick("cutscene", f"title {i}", self.lib)["id"] for i in range(40)}
        self.assertGreater(len(picks), 1)
        self.assertNotIn("cutscene-t4", picks)
        self.assertEqual(ml.pick("cutscene", "x", self.lib, track_id="cutscene-t2")["id"], "cutscene-t2")
        self.assertIsNone(ml.pick("hustle-slowed", "x", self.lib))

    def test_mood_for(self):
        self.assertEqual(ml.mood_for({"director": {"style": "met-me"}}), "cutscene")
        self.assertEqual(ml.mood_for({"director": {"style": "ps2-cutscene"}}), "maxim")
        self.assertEqual(ml.mood_for({"director": {"style": "ps2-cutscene"}}, {"bed": "hustle"}), "hustle-slowed")
        self.assertEqual(ml.mood_for({}), "cutscene")

    def test_bed_for_timeline_shape_ride_and_end(self):
        tl = {"total": 7.5, "scenes": [{"start": 0.0, "dur": 4.0, "phrases": [{"start": 0.0, "end": 1.5}, {"start": 2.0, "end": 3.6}]},
                                       {"start": 4.0, "dur": 3.5, "phrases": [{"start": 0.2, "end": 2.4}]}]}
        spec = {"title": "t", "director": {"style": "ps2-cutscene"}}
        x, info = ml.bed_for_timeline(tl, spec, {"mood": "cutscene-bed"}, ride_db=1.5, lib=self.lib)
        self.assertEqual(info["track"], "maxim-t0")
        self.assertEqual(x.shape, (int(round(7.5 * SR)), 2))
        self.assertEqual(float(np.abs(x[-1]).max()), 0.0)
        self.assertIn("CC0", info["credit"])
        g = music_sting.ride_gain(len(x), [(0.0, 1.5), (2.0, 3.6), (4.2, 6.4)], 1.5)
        self.assertLess(g.min(), 0.9)  # the same ride the QA gate reconstructs

    def test_render_time_generation_without_library(self):
        tl = {"total": 5.0, "scenes": [{"start": 0.0, "dur": 5.0, "phrases": [{"start": 0.1, "end": 3.0}]}]}
        spec = {"title": "gen", "director": {"style": "met-me"}}
        x, info = ml.bed_for_timeline(tl, spec, {"generate": True}, lib=TMP / "nolib")
        self.assertEqual(x.shape, (5 * SR, 2))
        self.assertTrue(info["track"].startswith("cutscene-dw-live"))
        x2, _ = ml.bed_for_timeline(tl, spec, {"generate": True}, lib=TMP / "nolib")
        self.assertTrue(np.array_equal(x, x2))   # deterministic per project

    def test_no_library_is_a_reason_not_an_error(self):
        x, why = ml.bed_for_timeline({"total": 3.0, "scenes": []}, {}, {}, lib=TMP / "nolib")
        self.assertIsNone(x)
        self.assertIn("no music library", why)

    def test_credits_file(self):
        txt = (self.lib / "CREDITS.txt").read_text()
        self.assertIn("maxim-t0", txt)
        self.assertNotIn("cutscene-t4", txt)


class Gates(unittest.TestCase):
    def test_licence_gate(self):
        f = TMP / "nc.wav"
        x, _ = tone_loop(reps=1)
        ml.write_audio(f, x)
        for bad in ("CC-BY-NC 4.0", "CC-BY-ND 4.0", "All rights reserved"):
            with self.assertRaises(SystemExit):
                ml.import_track("cutscene", f, "t", "a", "u", bad, lib=TMP / "lib-nc")
        with self.assertRaises(SystemExit):   # CC-BY without a credit line
            ml.import_track("cutscene", f, "t", "a", "u", "CC-BY 4.0", lib=TMP / "lib-nc")

    def test_regate(self):
        t = {"closeness": 0.5, "originality": {"harm": 0.30, "mel": ml.ORIGINALITY_MAX + 0.05}, "loop": [1.0, 12.0]}
        self.assertFalse(ml.gate(t)["accepted"])
        t["originality"]["mel"] = 0.2
        self.assertTrue(ml.gate(t)["accepted"])
        t["closeness"] = ml.CLOSENESS_MAX + 0.1
        self.assertFalse(ml.gate(t)["accepted"])

    def test_originality_flags_a_copy_not_a_different_tune(self):
        x, L = tone_loop(reps=3)
        refd = TMP / "refs"
        ml.write_audio(refd / "ref.wav", x)
        same = ml.originality(ml.resample(x, 1 / 0.9)[: int(16 * SR)], refd)    # the same loop, 10 % slower
        self.assertFalse(same["ok"], same)
        rnd = np.random.RandomState(3)
        t = np.arange(int(16 * SR)) / SR
        other = sum(np.sin(2 * np.pi * f * t) * (np.sin(2 * np.pi * t / p) > 0) for f, p in
                    ((rnd.uniform(150, 400), rnd.uniform(1.3, 3.1)) for _ in range(6))) * 0.05
        diff = ml.originality(np.stack([other, other], 1), refd)
        self.assertLess(max(diff["harm"], diff["mel"]), max(same["harm"], same["mel"]))


class Synth(unittest.TestCase):
    def test_dreamwave_shape_loop_and_determinism(self):
        y, bpm, (a, b) = ml.synth_dreamwave("cutscene", seed=3)
        self.assertAlmostEqual(bpm, ml.MOODS["cutscene"]["bpm"] * ml.MOODS["cutscene"]["slow"], places=3)
        self.assertGreater(b - a, 8.0)
        self.assertGreater(len(y) / SR, b + 0.5)            # material past b for the crossfade
        self.assertLessEqual(np.abs(y).max(), 0.6 + 1e-6)
        y2, _, _ = ml.synth_dreamwave("cutscene", seed=3)
        self.assertTrue(np.array_equal(y, y2))
        f = ml.features(y[int(a * SR):int(b * SR)])
        self.assertGreater(f["corr"], 0.7)                   # near-mono like the references
        self.assertGreater(f["b20"], f["b1000"])             # sub-heavy


class StudioWiring(unittest.TestCase):
    """cmd_music for a ps2cutscene spec: library bed when present, one printed line + synth bed when not."""

    def project(self, name):
        import studio
        pd = TMP / "home" / "projects" / name
        (pd / "audio").mkdir(parents=True, exist_ok=True)
        tl = {"total": 6.0, "scenes": [{"start": 0.0, "dur": 6.0, "phrases": [{"start": 0.1, "end": 2.0}, {"start": 2.6, "end": 4.8}]}],
              "captions": []}
        (pd / "timeline.json").write_text(json.dumps(tl))
        spec = {"title": name, "audio": "ps2cutscene", "director": {"style": "met-me"}, "scenes": [{"say": "a"}]}
        (pd / "video.json").write_text(json.dumps(spec))
        return studio, pd, spec

    def test_fallback_prints_one_line(self):
        studio, pd, spec = self.project("mlib-fallback")
        old = os.environ["STUDIO_MUSIC_LIB"]
        os.environ["STUDIO_MUSIC_LIB"] = str(TMP / "empty-lib")
        try:
            buf = io.StringIO()
            with redirect_stdout(buf):
                out = studio.cmd_music(pd)
            lines = [ln for ln in buf.getvalue().splitlines() if "library bed unavailable" in ln]
            self.assertEqual(len(lines), 1, buf.getvalue())
            self.assertTrue(Path(out).exists())
            self.assertFalse((pd / "audio" / "music.json").exists())
        finally:
            os.environ["STUDIO_MUSIC_LIB"] = old

    def test_library_bed_used(self):
        x, L = tone_loop()
        make_lib([{"_x": x, "id": "cutscene-w0", "mood": "cutscene", "file": "cutscene/w0.flac", "loop": [L, 2 * L], "start": L,
                   "closeness": 0.2, "accepted": True, "source": "synth", "licence": "original"}])
        studio, pd, spec = self.project("mlib-used")
        out = studio.cmd_music(pd)
        info = json.loads((pd / "audio" / "music.json").read_text())
        self.assertEqual(info["mood"], "cutscene")
        self.assertTrue(info["track"].startswith("cutscene-"))
        y = ml.read_audio(out)
        self.assertLess(abs(len(y) / SR - 6.0), 0.01)
        duck = studio.duck_info(pd, studio.resolve_spec(pd, None))
        self.assertEqual(duck["mode"], "ride")   # the QA pumping gate still reconstructs the ride


if __name__ == "__main__":
    unittest.main()
