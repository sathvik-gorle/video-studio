"""engine/neural (the optional AI-look stage): off by default, spec switch, prompts, cache keys, gates, cut detection, and the
one-line fallback when it cannot run. No model is loaded here.

    cd engine && ~/VideoStudio/.venv/bin/python -m unittest tests.test_neural -v
"""
import json
import sys
from pathlib import Path

import tempfile
import unittest

ENGINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ENGINE))
import neural  # noqa: E402

SPEC = {
    "narrator": "Grant",
    "scenes": [
        {"visual": {"type": "scene3d", "set": {"kind": "ps2_car_backseat"}, "shots": [{"type": "medium"}],
                    "cast": [{"name": "Derek", "model": "ma05"}, {"name": "Grant", "model": "ma04"}]}},
        {"visual": {"type": "scene3d", "shots": [{"type": "close"}, {"type": "wide"}]}},
    ],
}



class NeuralTest(unittest.TestCase):
    def test_off_by_default(self):
        assert neural.config({}) is None
        assert neural.config({"neural": {"on": False}}) is None
        assert neural.config({"neural": False}) is None
        assert neural.DEFAULT["on"] is False


    def test_on_and_defaults(self):
        c = neural.config({"neural": True})
        assert c["seed"] == 7 and c["steps"] == 4 and c["quant"] == 8
        c = neural.config({"neural": {"on": True, "seed": 3, "junk": 1}})
        assert c["seed"] == 3 and "junk" not in c


    def test_enable_locks_every_shot(self):
        s = json.loads(json.dumps(SPEC))
        neural.enable(s, 5)
        assert s["neural"] == {"on": True, "seed": 5}
        assert all(sh["lock"] is True for sc in s["scenes"] for sh in sc["visual"]["shots"])


    def test_cast_narrator_first(self):
        assert [c[0] for c in neural.cast_of(SPEC)] == ["Grant", "Derek"]


    def test_prompts_name_only_visible_people(self):
        two = {"people": [{"pos": "on the right", "hero": False}, {"pos": "in the centre", "hero": True}]}
        p = neural.prompt_for(two, SPEC)
        assert "in the centre is " + neural.APPEARANCE["ma04"] in p and "on the right is " + neural.APPEARANCE["ma05"] in p
        assert "image 2" in p and "quilted leather seats" in p    # the car set's materials
        one = neural.prompt_for({"people": [{"pos": "on the left", "hero": True}]}, SPEC, identity=True)
        assert "The only person is " + neural.APPEARANCE["ma04"] in one and "image 2" not in one and "ma05" not in one
        assert neural.APPEARANCE["ma05"] not in one
        empty = neural.prompt_for({"people": []}, SPEC)
        assert "The person" not in empty and "only person" not in empty
        for q in (p, one, empty):
            assert "No text" in q


    def test_unknown_avatar_uses_manifest_note(self):
        assert neural.describe("bm04", "m", {"bm04": "bald, grey vest over shirt"}) == "a man (bald, grey vest over shirt)"
        assert neural.describe("zz", "f", {}) == "a woman"


    def test_cache_key_deterministic(self):
        a = neural.cache_key(b"img", "prompt", 7, 4)
        assert a == neural.cache_key(b"img", "prompt", 7, 4)
        assert a != neural.cache_key(b"img", "prompt", 8, 4)
        assert a != neural.cache_key(b"img2", "prompt", 7, 4)


    def test_gate_lines(self):
        g = {"shots": [{"i": 0, "flicker_ratio": 1.2, "identity_cos": .6},
                       {"i": 1, "flicker_ratio": neural.FLICKER_MAX + 1, "identity_cos": .1},
                       {"i": 2, "flicker_ratio": 1.0, "identity_cos": None}]}
        bad = neural.gate_lines(g)
        assert len(bad) == 2 and all("shot 2" in b for b in bad)


    def test_falls_back_with_one_line(self):
        tmp_path = Path(tempfile.mkdtemp())
        old = neural.MEMGUARD
        (tmp_path / "video.json").write_text(json.dumps({**SPEC, "neural": {"on": True}}))
        neural.MEMGUARD = tmp_path / "no-memguard"
        try:
            lines = []
            assert neural.run(tmp_path, tmp_path / "v.mp4", log=lines.append) is None
            assert len(lines) == 1 and "keeping the normal render" in lines[0] and "memguard" in lines[0]
        finally:
            neural.MEMGUARD = old


    def test_off_does_nothing(self):
        tmp_path = Path(tempfile.mkdtemp())
        (tmp_path / "video.json").write_text(json.dumps(SPEC))
        lines = []
        assert neural.run(tmp_path, tmp_path / "v.mp4", log=lines.append) is None and lines == []


    def test_memguard_refusal_is_a_skip(self):
        tmp_path = Path(tempfile.mkdtemp())
        mg = tmp_path / "memguard"
        mg.write_text("#!/bin/bash\necho 'memguard: REFUSED (free 40%)'\nexit 3\n")
        mg.chmod(0o755)
        old = neural.MEMGUARD
        neural.MEMGUARD = mg
        try:
            with self.assertRaisesRegex(neural.Skip, "memguard"):
                neural._guarded(["true"], tmp_path / "log.txt", "plan")
        finally:
            neural.MEMGUARD = old


    def test_cuts_and_band(self):
        try:
            import numpy as np
            import cv2  # noqa: F401
        except ImportError:
            raise unittest.SkipTest("numpy / OpenCV not in this venv (the stage runs in the mflux venv)")
        sys.path.insert(0, str(ENGINE / "neural"))
        import stage
        d = [0] + [1.0] * 50 + [60.0] + [1.2] * 40 + [70.0] + [1.0] * 3
        assert stage.cuts_from_diffs(d) == [0, 51]          # the cut 3 frames before the end is a tail, not a shot
        d2 = [0] + [1.0] * 50 + [60.0] + [1.2] * 40 + [70.0] + [1.0] * 30
        assert stage.cuts_from_diffs(d2) == [0, 51, 92]
        f = np.zeros((480, 270, 3), np.uint8)
        f[138:341, :] = 120
        assert stage.find_band([f]) == (138, 342, 0, 270)
        a, c = [5.0] * 10, [1.0] * 10
        r, sp = stage.flicker_ratio(a, c)
        assert r > 3 and sp == 4.0

    def test_short_handover_between_keys(self):
        try:
            import numpy as np
            import cv2  # noqa: F401
        except ImportError:
            raise unittest.SkipTest("numpy / OpenCV not in this venv")
        sys.path.insert(0, str(ENGINE / "neural"))
        import propagate as P
        rng = np.random.default_rng(0)
        base = (rng.random((48, 64, 3)) * 255).astype(np.uint8)
        clean = np.stack([base] * 40)
        a, b = np.full((48, 64, 3), 100, np.uint8), np.full((48, 64, 3), 200, np.uint8)
        out = P.propagate(clean, [(10, a), (30, b)], fade=6)
        m = out.reshape(40, -1).mean(1)
        assert abs(m[0] - 100) < 2 and abs(m[16] - 100) < 2      # key 1 alone up to the window
        assert abs(m[24] - 200) < 2 and abs(m[39] - 200) < 2     # key 2 alone after it
        assert 120 < m[20] < 180                                  # a dissolve only around the midpoint


if __name__ == "__main__":
    unittest.main()
