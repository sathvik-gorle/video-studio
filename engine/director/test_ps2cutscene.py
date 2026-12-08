"""ps2-cutscene (alias maxim) director checks (no LLM, no render): the demos compile to the measured four-shot format, the
look / band / caption settings, the audio profile hook, content rules, the writer path with a fake model, the registry and
the `studio auto` dispatch for both names.

    cd engine && ~/VideoStudio/.venv/bin/python -m unittest director.test_ps2cutscene -v
"""
import json
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="studio-ps2cut-"))
os.environ["STUDIO_HOME"] = str(TMP / "home")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from director import ps2cutscene as P  # noqa: E402
from director import presets  # noqa: E402
from director import validate as V  # noqa: E402


class FakeLLM:
    def __init__(self, obj):
        self.obj, self.calls = obj, []

    def ask_json(self, system, user, schema, role="strong", check=None, **kw):
        self.calls.append((system, user))
        probs = check(self.obj) if check else []
        if probs:
            raise ValueError("; ".join(probs))
        return json.loads(json.dumps(self.obj))


def good():
    d = json.loads(json.dumps(P.DEMOS["crypto"]))
    d.pop("x")
    return d


class Ps2Cutscene(unittest.TestCase):
    def test_demos_compile_to_the_format(self):
        for k, script in P.DEMOS.items():
            for look in ("maxim", "cinematic"):
                spec = P.make_spec(script, 7, look=look)
                sc = spec["scenes"]
                self.assertEqual(len(sc), 4, k)
                self.assertEqual([s["visual"]["shots"][0]["shot"] for s in sc], ["address", "full", "close", "address"])
                self.assertTrue(all(s["visual"]["shots"][0].get("hold") for s in sc), "long takes are held, not re-cut")
                self.assertEqual(sc[1]["visual"]["shots"][0]["subject"], [script["me"]["name"], script["buddy"]["name"]])
                self.assertEqual(sc[2]["visual"]["shots"][0]["camera"], "push")
                v0 = sc[0]["visual"]
                self.assertEqual(v0["look"], look)
                self.assertEqual(v0["letterbox"], "4:3")
                self.assertEqual(v0["set"]["kind"], P.SETS[script["set"]][0])
                self.assertEqual(len(v0["cast"]), 2)
                self.assertTrue(all(c.get("model") for c in v0["cast"]) == (look == "maxim"))
                self.assertTrue(all(s["visual"].get("set") is None for s in sc[1:]), "one location for the whole short")
                sits = [a for a in v0["actions"] if a["do"] == "sit"]
                self.assertEqual(len(sits), 2)
                self.assertEqual(sc[-1]["say"], f"You met me at a very {script['x']} time in my life.")
                self.assertTrue(sc[2]["say"].endswith("Haha."))
                ex = {c["name"]: c.get("expression") for c in v0["cast"]}
                self.assertEqual(ex[script["me"]["name"]], "neutral", "the narrator's eyes stay open on the lens")
                self.assertEqual(ex[script["buddy"]["name"]], "deadpan")
                self.assertTrue(any(a["do"] == "smile" and a["who"] == script["me"]["name"] for a in sc[2]["visual"]["actions"]))
                self.assertEqual([bool(s["visual"]["shots"][0].get("still")) for s in sc], [False, True, True, False])
                self.assertEqual((spec["captionStyle"], spec["captionLook"], spec["captionWords"]), ("subtle", "ps2", 7))
                self.assertAlmostEqual(spec["captionY"], .643)
                self.assertEqual(spec["audio"], "ps2cutscene")
                self.assertNotIn("voice", spec)   # the audio profile fills voice / music / sfx
                self.assertNotIn("music", spec)
                self.assertEqual(spec["director"]["style"], "ps2-cutscene")
                words = sum(len(s["say"].split()) for s in sc)
                self.assertTrue(P.WORDS[0] <= words <= P.WORDS[1], f"{k}: {words} words")
                for s in sc:   # every gesture cue is a word of its own line
                    for a in s["visual"].get("actions") or []:
                        if a.get("cue"):
                            self.assertIn(a["cue"].lower(), s["say"].lower())
                self.assertEqual(spec, P.make_spec(script, 7, look=look), "not deterministic")
                V.secure_spec(json.loads(json.dumps(spec)))

    def test_snow_sky_only_for_the_car(self):
        spec = P.make_spec(P.DEMOS["marathon"], 7, look="maxim")
        self.assertEqual(spec["scenes"][0]["visual"]["set"].get("sky"), "snow")
        lodge = dict(P.DEMOS["marathon"], set="lodge")
        spec = P.make_spec(lodge, 7, look="maxim")
        self.assertEqual(spec["scenes"][0]["visual"]["set"]["kind"], "ps2_trading_lodge")
        self.assertNotIn("sky", spec["scenes"][0]["visual"]["set"])

    def test_content_rules(self):
        for x in ("Chinese", "Azerbaijani", "Catholic", "gay", "Nike", "women", "", "Pakistani", "Swedish", "<b>"):
            with self.assertRaises(ValueError, msg=x):
                P.validate(dict(P.DEMOS["crypto"], x=x))
        bad = json.loads(json.dumps(P.DEMOS["crypto"]))
        bad["specifics"][0] = "You've got a Tesla and a Rolex on your phone."
        with self.assertRaises(ValueError):
            P.validate(bad)
        bad = json.loads(json.dumps(P.DEMOS["crypto"]))
        bad["hook"][0] = "French guys will tell you they got in early."
        with self.assertRaises(ValueError):
            P.validate(bad)
        bad = json.loads(json.dumps(P.DEMOS["crypto"]))
        bad["me"]["name"] = "grant smith"
        with self.assertRaises(ValueError):
            P.validate(bad)
        bad = json.loads(json.dumps(P.DEMOS["crypto"]))
        bad["specifics"] = ["You check the price at red lights."]
        with self.assertRaises(ValueError):
            P.validate(bad)
        bad = dict(P.DEMOS["crypto"], set="moon base")
        with self.assertRaises(ValueError):
            P.validate(bad)
        # a hostile title never reaches the output name
        with self.assertRaises(ValueError):
            P.validate(dict(P.DEMOS["crypto"], title="Sponsored by Google"))
        # the closer is always the exact line, whatever the script says
        s = P.validate(dict(P.DEMOS["crypto"], closer="Buy my course."))
        self.assertEqual(s["closer"], "You met me at a very crypto time in my life.")

    def test_writer_local(self):
        llm = FakeLLM(good())
        obj = P.write_script("crypto", llm, log=lambda *a: None)
        self.assertEqual(obj["x"], "crypto")
        self.assertIn("crypto", llm.calls[0][1])
        self.assertIn("nationality", llm.calls[0][0])
        P.make_spec(obj, 3, look="cinematic")
        with self.assertRaises(ValueError):
            P.write_script("crypto", FakeLLM({"me": {"name": "x"}}), log=lambda *a: None)
        with self.assertRaises(ValueError):
            P.write_script("Mexican", FakeLLM(good()), log=lambda *a: None)

    def test_prompt(self):
        p = P.prompt("golf")
        self.assertIn("golf guys will tell you", p)
        self.assertIn("You met me at a very golf time in my life.", p)
        self.assertNotIn("{", p.replace('{"', "").replace("{}", ""))

    def test_registry_and_dispatch(self):
        self.assertIn("ps2-cutscene", presets.director_style_ids())
        self.assertIn("ps2-cutscene", presets.short_ids())
        st = next(s for s in presets.director_styles() if s["id"] == "ps2-cutscene")
        self.assertTrue(st["available"], st.get("why"))
        self.assertIn("maxim", st["aliases"])
        smp = presets.director_sample("ps2-cutscene")
        self.assertEqual(len(smp["scenes"]), 3)
        src = (Path(P.__file__).resolve().parent.parent / "ext" / "auto.py").read_text()
        self.assertIn('"ps2-cutscene", "maxim"', src)
        pj = json.loads((Path(P.__file__).resolve().parents[2] / "docs" / "research" / "shorts-entertainment-presets.json").read_text())
        self.assertTrue(any(p["id"] == "ps2-cutscene" for p in pj["presets"]))

    def test_cmd_auto_dry_run(self):
        out = []
        for style in ("maxim", "ps2-cutscene"):
            args = types.SimpleNamespace(premise="crypto", topic=None, prompt="", project=None, dry_run=True, short_style=style,
                                         instructions="", llm=None, writer="local")
            pd = TMP / f"proj-{style}"
            P.cmd_auto(args, say=out.append, fail=lambda m: self.fail(m), project_dir=pd)
            spec = json.loads((pd / "video.json").read_text())
            self.assertEqual(spec["director"]["style"], "ps2-cutscene")
            self.assertTrue(any("built-in 'crypto'" in m for m in out))
        with self.assertRaises(SystemExit):
            P.cmd_auto(types.SimpleNamespace(premise="Chinese", topic=None, prompt="", project=None, dry_run=True), say=out.append,
                       project_dir=TMP / "nope")


if __name__ == "__main__":
    unittest.main()
