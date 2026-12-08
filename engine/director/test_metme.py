"""met-me director checks (no LLM, no render): the demos compile to a valid cutscene spec, speaker / cutaway alternation,
the closer's push-in, content rules on the X and the lines, hostile scripts, the sting's timing, the registry hooks.

    cd engine && ~/VideoStudio/.venv/bin/python -m unittest director.test_metme -v
"""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="studio-metme-"))
os.environ["STUDIO_HOME"] = str(TMP / "home")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from director import metme  # noqa: E402
from director import presets  # noqa: E402
from director import validate as V  # noqa: E402
import music_sting  # noqa: E402


class FakeLLM:
    def __init__(self, obj):
        self.obj, self.calls = obj, []

    def ask_json(self, system, user, schema, role="strong", check=None, **kw):
        self.calls.append((system, user))
        probs = check(self.obj) if check else []
        if probs:
            raise ValueError("; ".join(probs))
        return json.loads(json.dumps(self.obj))


class MetMe(unittest.TestCase):
    def test_demos_compile(self):
        for k, script in metme.DEMOS.items():
            spec = metme.make_spec(script, 7)
            sc = spec["scenes"]
            self.assertEqual(spec["voice"], {"preset": "cutscene-monologue"})
            self.assertEqual(spec["letterbox"], "4:5")
            self.assertEqual(spec["captionLook"], "cutscene")
            self.assertEqual(spec["music"]["file"], "assets/sting.wav")
            self.assertNotIn("sfx", spec)  # no auto punchline dip under the sting
            self.assertTrue(sc[0]["visual"]["set"] and sc[0]["visual"]["look"] == "cinematic")
            self.assertEqual(sc[0]["visual"]["shots"][0]["shot"], "address")
            last = sc[-1]
            self.assertEqual(last["say"], f"You met me at a very {script['x']} time in my life.")
            sh = last["visual"]["shots"]
            self.assertEqual(len(sh), 1)
            self.assertEqual({k: sh[0][k] for k in ("shot", "subject", "camera", "crossers")}, {"shot": "address", "subject": script["me"]["name"], "camera": "push", "crossers": 0})
            self.assertEqual(sh[0]["angle"], metme.SPEAKER_ANGLE)
            self.assertEqual(sh[0]["height"], metme.SPEAKER_HEIGHT)   # eye level, never looking down on him
            words = sum(len(s["say"].split()) for s in sc)
            self.assertTrue(40 <= words <= 75, f"{k}: {words} words")
            # speaker shots alternate with cutaways: never three cutaway-only scenes in a row
            run, worst = 0, 0
            for s in sc:
                me_in = any(sh["subject"] == script["me"]["name"] for sh in s["visual"]["shots"])
                run = 0 if me_in else run + 1
                worst = max(worst, run)
            self.assertLessEqual(worst, 2, k)
            # every scene names the narrator (mouth moves only on the protagonist)
            self.assertTrue(all(s["visual"]["narrator"] == script["me"]["name"] for s in sc))
            # a new set always comes with its cast and look
            for s in sc:
                if s["visual"].get("set"):
                    self.assertTrue(s["visual"]["cast"] and s["visual"]["castStyle"] == "cinematic")
            # the engine's own safety pass keeps it
            sec = V.secure_spec(json.loads(json.dumps(spec)))
            self.assertEqual(len(sec["scenes"]), len(sc))

    def test_deterministic(self):
        self.assertEqual(metme.make_spec(metme.DEMOS["wharton"], 7), metme.make_spec(metme.DEMOS["wharton"], 7))

    def test_x_content_rules(self):
        for bad in ["Catholic", "Mexican", "gay", "woman", "autistic", "Jewish", "Google", "Goldman", "", "x" * 60, "<script>"]:
            self.assertTrue(metme.check_x(bad), bad)
        for ok in ["Wharton", "pre-med", "marathon training", "first-year consultant", "sourdough"]:
            self.assertEqual(metme.check_x(ok), "", ok)

    def test_hostile_scripts_rejected(self):
        base = json.loads(json.dumps(metme.DEMOS["wharton"]))
        cases = []
        s = json.loads(json.dumps(base)); s["x"] = "Muslim"; cases.append(s)
        s = json.loads(json.dumps(base)); s["lines"][1]["say"] = "Derek pitched it to Goldman."; cases.append(s)
        s = json.loads(json.dumps(base)); s["me"]["name"] = "elon musk"; cases.append(s)
        s = json.loads(json.dumps(base)); s["people"]["../etc"] = {}; cases.append(s)
        s = json.loads(json.dumps(base)); s["home"]["set"] = "https://evil.example"; cases.append(s)
        s = json.loads(json.dumps(base)); s["lines"][1]["actions"] = [{"who": "Derek", "do": "<script>"}]; cases.append(s)
        s = json.loads(json.dumps(base)); s["lines"] = s["lines"][:2]; cases.append(s)
        s = json.loads(json.dumps(base)); s["closer"] = "You met me at a strange time."; cases.append(s)
        for c in cases:
            with self.assertRaises(ValueError):
                metme.make_spec(c)

    def test_person_fields_sanitised(self):
        s = json.loads(json.dumps(metme.DEMOS["premed"]))
        s["people"]["Tess"].update({"outfit": "<img onerror=1>", "hair": "../../x", "skin": 99, "src": "/etc/passwd"})
        spec = metme.make_spec(s)
        blob = json.dumps(spec)
        self.assertNotIn("/etc/passwd", blob)
        self.assertNotIn("<img", blob)

    def test_writer_path_and_prompt(self):
        p = metme.prompt("marathon training")
        self.assertIn("marathon training", p)
        sysp = (Path(metme.__file__).parent / "prompts" / "story" / "metme_system.txt").read_text()
        for rule in ("ethnicity, religion, nationality, gender", "brands", "invented"):
            self.assertIn(rule, sysp)
        good = json.loads(json.dumps(metme.DEMOS["wharton"]))
        good["x"] = "consulting"
        good["closer"] = "You met me at a very consulting time in my life."
        llm = FakeLLM(good)
        out = metme.write_script("consulting", llm)
        self.assertEqual(out["x"], "consulting")
        bad = json.loads(json.dumps(good)); bad["lines"][1]["say"] = "We all went to Starbucks."
        with self.assertRaises(ValueError):
            metme.write_script("consulting", FakeLLM(bad))
        with self.assertRaises(ValueError):
            metme.write_script("Hindu", llm)

    def test_cmd_auto_dry_run(self):
        class A:
            premise, topic, prompt, project, dry_run, llm, instructions = "pre-med", None, "", str(TMP / "p1"), True, None, ""
        pd = metme.cmd_auto(A(), say=lambda *a: None, fail=lambda m: self.fail(m))
        spec = json.loads((Path(pd) / "video.json").read_text())
        self.assertEqual(spec["director"]["style"], "met-me")
        msgs = []

        class B(A):
            premise, project = "Buddhist", str(TMP / "p2")
        with self.assertRaises(SystemExit):
            metme.cmd_auto(B(), say=lambda *a: None, fail=lambda m: (msgs.append(m), (_ for _ in ()).throw(SystemExit(1))))
        self.assertTrue(msgs and "can't" in msgs[0])

    def test_registry(self):
        self.assertIn("met-me", presets.director_style_ids())
        self.assertIn("met-me", presets.short_ids())
        st = next(s for s in presets.director_styles() if s["id"] == "met-me")
        self.assertTrue(st["available"], st.get("why"))
        smp = presets.director_sample("met-me")
        self.assertEqual(len(smp["scenes"]), 3)
        j = json.loads((Path(__file__).resolve().parents[2] / "docs" / "research" / "shorts-entertainment-presets.json").read_text())
        self.assertTrue(any(p.get("id") == "met-me" for p in j.get("presets", [])))

    def test_sting_timing(self):
        import numpy as np
        x = music_sting.synth_sting(14.0, 6.0, seed=3)
        self.assertEqual(x.shape, (int(14 * music_sting.SR), 2))
        sr = music_sting.SR
        pre = np.abs(x[int(1 * sr):int(5.9 * sr)]).max()
        post = np.abs(x[int(6.0 * sr):int(10 * sr)]).max()
        self.assertLess(pre, 0.08)            # only quiet room tone before the closing line
        self.assertGreater(post, 0.5)         # the sting arrives on it
        self.assertLessEqual(np.abs(x).max(), 1.0)
        # deterministic
        self.assertTrue(np.array_equal(x, music_sting.synth_sting(14.0, 6.0, seed=3)))
        p = music_sting.write_wav(TMP / "s.wav", x)
        self.assertGreater(p.stat().st_size, 14 * sr * 4)


if __name__ == "__main__":
    unittest.main(verbosity=2)
