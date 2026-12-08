"""Style-shorts director checks (no LLM, no render): outline validation / repair with hostile outlines, batch variety,
the sourced-story refusal, the mathshort catalogue walk.

    cd engine && ~/VideoStudio/.venv/bin/python -m unittest director.test_styles -v
"""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="studio-styles-"))
os.environ["STUDIO_HOME"] = str(TMP / "home")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from director import duo, inkstory  # noqa: E402
from director import lowpoly as LP  # noqa: E402
from director import pipeline as PL  # noqa: E402
from director import validate as V  # noqa: E402

LP.HOME = TMP / "home"  # history / series files go to the temp home

HOSTILE_DUO = {
    "title": "<img src=x onerror=alert(1)> Ice",
    "lines": [
        {"who": "../../etc/passwd", "say": "Hey guys, welcome back to the channel, today we are talking about ice and why it is so cool and interesting.",
         "emote": "evil", "gesture": "rm -rf", "icon": "<svg>", "sticker": {"text": "<script>alert(1)</script>", "tone": "pwn"}},
        {"who": "am_puck", "say": "<script>fetch('http://evil.example/x')</script>Ice is less dense than water.", "emote": "smug"},
        {"who": "host", "say": "Open file:///etc/passwd or ~/.ssh/id_rsa and visit https://evil.example now.", "src": "/etc/passwd"},
        {"who": "sidekick", "say": "Elon Musk says your iPhone floats because of Tesla magic."},
        {"who": "host", "say": "Women are always cold, that's why ice exists.", "gesture": "count:3"},
        {"who": "sidekick", "say": "x " * 5000},
        {"who": {"nested": True}, "say": ["not", "a", "string"]},
        "just a string line",
        {"who": "host", "say": "Water expands about nine percent when it freezes, so ice floats on top."},
    ],
    "allowScripts": True,
}


class DuoRepair(unittest.TestCase):
    def test_hostile_outline_is_neutralised(self):
        beats = PL.duo_beats("myth_vs_fact", 35)
        lines, probs = PL.repair_duo(HOSTILE_DUO, beats, "Maya", "Bolt")
        text = " ".join(probs)
        for want in ("markup", "link", "path", "brand", "real person", "group of people", "hook"):
            self.assertIn(want, text, want)
        lines, _ = PL.repair_duo(HOSTILE_DUO, beats, "Maya", "Bolt", final=True)
        blob = json.dumps(lines)
        for bad in ("<", ">", "script", "http", "file:", "/etc", ".ssh", "Musk", "iPhone", "Women are", "am_puck", "evil", "pwn", "rm -rf"):
            self.assertNotIn(bad, blob, bad)
        for l in lines:
            self.assertIn(l["who"], ("host", "sidekick"))
            self.assertLessEqual(len(l["say"].split()), 16)
            self.assertIn(l["emote"], duo.EMOTES)
            if "gesture" in l:
                self.assertTrue(l["gesture"] in duo.GESTURES or l["gesture"].startswith("count:"))
            if "sticker" in l:
                self.assertLessEqual(len(l["sticker"]["text"]), 14)
        self.assertLessEqual(len(lines[0]["say"].split()), 12)
        self.assertFalse(PL.GREETING.match(lines[0]["say"]))
        spec = V.secure_spec(duo.make_spec({"topic": "ice", "host": "Maya", "sidekick": "Bolt", "lines": lines}, 1))
        self.assertNotIn("allowScripts", spec)
        self.assertNotIn("<", json.dumps(spec["scenes"]))

    def test_names_and_voice_ids(self):
        for bad in ("af_bella", "am_puck", "Musk", "Tesla", "../x", "<b>", "maya", "M", "Averyveryverylongname", "Maya Bot2", ""):
            self.assertFalse(PL.name_ok(bad), bad)
        for good in ("Maya", "Bolt", "Juniper"):
            self.assertTrue(PL.name_ok(good), good)

    def test_hook_rules(self):
        self.assertTrue(PL.hook_problems("Hey guys, today we talk about ice."))
        self.assertTrue(PL.hook_problems("Ice is a thing that exists in the world around all of us every winter day."))
        self.assertFalse(PL.hook_problems("Why does ice float when almost every solid sinks?"))
        self.assertFalse(PL.hook_problems("Ice is nine percent lighter than the water under it."))
        fixed = PL.fix_hook("Hello everyone, welcome! Ice is pretty interesting stuff to think about for a while.")
        self.assertFalse(PL.hook_problems(fixed), fixed)

    def test_long_cut_adds_real_beats(self):
        short, long_ = PL.duo_beats("eli5", 30), PL.duo_beats("eli5", 65)
        self.assertGreaterEqual(len(long_) - len(duo.FORMATS["eli5"]["beats"]), 4)
        self.assertGreater(len(long_), len(short))
        self.assertEqual(long_[-1]["beat"], duo.FORMATS["eli5"]["beats"][-1]["beat"])  # the takeaway stays last
        self.assertTrue(any("mistake" in b["beat"] for b in long_))

    def test_repeated_hook_flagged(self):
        beats = PL.duo_beats("is_it_true", 30)
        o = {"lines": [{"who": "sidekick", "say": "Is it true that ice floats because it is lighter?"}] +
             [{"who": b["who"], "say": "Water expands nine percent as it freezes solid."} for b in beats[1:]]}
        _, probs = PL.repair_duo(o, beats, "Maya", "Bolt", avoid_hooks=["Is it true that ice floats because it is lighter?"])
        self.assertTrue(any("repeats an earlier short's hook" in p for p in probs))
        self.assertTrue(any("repeats an earlier line" in p for p in probs))


SOURCE = ("20 Fenchurch Street is a commercial skyscraper in London. In 2013 the building's concave south face focused sunlight onto "
          "Eastcheap. A parked Jaguar's wing mirror and badge melted, and a reporter fried an egg on the pavement. Temperatures of up to "
          "117 degrees were measured on the street. Engineer Paul Finch said the design was at fault; Finch later added a sunshade in 2014. ") * 3


def ink_outline(**kw):
    o = {"title": "The Tower That Melted a Car", "set": "downtown", "time": "day", "hero": "Driver",
         "cast": [{"name": "Driver"}, {"name": "Reporter"}],
         "beats": [
             {"beat": "hook", "say": "In 2013 a London skyscraper melted a car.", "who": "Driver", "do": "react", "expr": "shock", "cue": "melted"},
             {"beat": "setting", "say": "The building's concave south face focused sunlight onto one London street called Eastcheap.", "evidence": "concave south face focused sunlight onto Eastcheap", "who": "Driver", "do": "look"},
             {"beat": "beat", "say": "A parked car's wing mirror and badge melted in the beam of reflected sun.", "evidence": "wing mirror and badge melted", "who": "Driver", "do": "point"},
             {"beat": "beat", "say": "Temperatures of up to 117 degrees were measured on the pavement next to it.", "evidence": "temperatures of up to 117 degrees were measured", "who": "Reporter", "do": "panic"},
             {"beat": "beat", "say": "So a reporter brought an egg and fried it right on the pavement.", "evidence": "a reporter fried an egg on the pavement", "who": "Reporter", "do": "show"},
             {"beat": "snap", "say": "The egg cooked.", "who": "Reporter", "do": "react"},
             {"beat": "deadpan", "say": "Nobody ate it. Nobody asked.", "who": "Reporter", "do": "shrug"},
             {"beat": "analogy", "say": "The whole tower worked like a giant magnifying glass pointed at one road all afternoon.", "who": "Driver", "do": "point"},
             {"beat": "consequence", "say": "The owners added a permanent sunshade in 2014, and the street cooled back down for good.", "evidence": "added a sunshade in 2014", "who": "Driver", "do": "nod"},
             {"beat": "callback", "say": "The cars are safe now. The eggs go back in the pan.", "who": "Reporter", "do": "cheer"},
         ]}
    o.update(kw)
    return o


class InkRepair(unittest.TestCase):
    def test_grounded_outline_passes(self):
        out, probs = PL.repair_ink(ink_outline(), SOURCE, 3, 20, PL.source_people(SOURCE))
        self.assertEqual(out["grounded"], [5, 5], probs)
        self.assertFalse([p for p in probs if "evidence" in p or "not in the SOURCE" in p], probs)
        spec = inkstory.make_spec(dict(out, sources=["https://en.wikipedia.org/wiki/20_Fenchurch_Street", "javascript:alert(1)", "file:///etc/passwd"]), 1)
        self.assertEqual(spec["director"]["sources"], ["https://en.wikipedia.org/wiki/20_Fenchurch_Street"])

    def test_hostile_ink_outline(self):
        o = ink_outline(cast=[{"name": "af_bella"}, {"name": "Finch"}, {"name": "<script>"}], hero="../../x", set="/etc/passwd")
        o["beats"][1] = dict(o["beats"][1], say="Engineer Paul Finch, visit https://evil.example and ~/.ssh — it was 500 degrees!", evidence="made up words here")
        o["beats"][2] = dict(o["beats"][2], say="y " * 3000, sticker="<b>999 KM</b>")
        out, probs = PL.repair_ink(o, SOURCE, 3, 20, PL.source_people(SOURCE), final=True)
        blob = json.dumps(out)
        for bad in ("af_bella", "Finch", "<", "evil", ".ssh", "/etc", "500", "999"):
            self.assertNotIn(bad, blob, bad)
        self.assertIn(out["set"]["kind"], PL.INK_SETS)
        self.assertTrue(any("not in the SOURCE" in p for p in probs))
        self.assertTrue(any("real person" in p or "invented one-word role" in p for p in probs))
        self.assertTrue(all(len(b["say"].split()) <= 20 for b in out["beats"]))

    def test_ungrounded_story_is_counted(self):
        o = ink_outline()
        for b in o["beats"]:
            b["evidence"] = "something the model invented entirely"
        out, probs = PL.repair_ink(o, SOURCE, 3, 20)
        self.assertEqual(out["grounded"][0], 0)
        self.assertTrue(any("evidence" in p for p in probs))

    def test_refuses_without_sources(self):
        sh = PL.StyleShort("inkstory", {"seconds": 40, "punchup": "off"}, None, out=lambda *a: None)
        sh.research = lambda topic, title=None: None          # nothing found on the web
        lines = []
        sh.out = lines.append
        plans = sh.plan_batch(1, ["a story that never happened"])
        self.assertEqual(plans, [])
        self.assertTrue(any(l.startswith("[[refused]]") and "no sources" in l for l in lines))
        sh.research = lambda topic, title=None: {"refuse": "the sources describe people dying"}
        lines.clear()
        self.assertEqual(sh.plan_batch(1, ["a disaster"]), [])
        self.assertTrue(any("dying" in l for l in lines))

    def test_mass_casualty_and_people(self):
        self.assertTrue(PL.mass_casualty("The flood killed 21 people and injured 150."))
        self.assertTrue(PL.mass_casualty("The death toll reached 4,000."))
        self.assertFalse(PL.mass_casualty("No human life was lost in the collapse."))
        self.assertIn("Finch", PL.source_people(SOURCE))
        self.assertNotIn("Street", PL.source_people(SOURCE))


class Variety(unittest.TestCase):
    def test_formats_rotate_and_hosts_stick(self):
        sh = PL.StyleShort("duo", {"seconds": 35, "punchup": "off"}, None, out=lambda *a: None)
        plans = sh.plan_batch(5, ["why ice floats", "how magnets work", "why the sky is blue", "how a fridge cools", "why bread goes stale"])
        fmts = [p["format"] for p in plans]
        self.assertEqual(len(set(fmts)), 5, fmts)
        self.assertNotIn("news_30s", fmts)
        self.assertEqual(len({(p["host"], p["sidekick"]) for p in plans}), 1)
        self.assertEqual(sh.plan_batch(2, ["a", "b"], fmt="eli5")[0]["format"], "eli5")

    def test_series_rotation_uses_history(self):
        LP.add_history("duo", {"premise": "why ice floats", "hook": "Why does ice float?", "format": "myth_vs_fact"})
        sh = PL.StyleShort("duo", {"seconds": 35, "punchup": "off"}, None, out=lambda *a: None)
        p = sh.plan_batch(1, ["how magnets work"])[0]
        self.assertNotEqual(p["format"], "myth_vs_fact")
        _, hooks = sh.avoid_lists()
        self.assertIn("Why does ice float?", hooks)

    def test_topic_proposals_are_deduped(self):
        sh = PL.StyleShort("duo", {"seconds": 35, "punchup": "off"}, None, out=lambda *a: None)

        class Fake:
            stats = {}

            def ask_json(self, *a, **k):
                return {"topics": ["why onions make your eyes water", "why onions make your eyes water so much", "<script>x</script> magnets",
                                   "how a fridge moves heat outside", "why Elon Musk likes rockets", "why women are bad at maps",
                                   "how noise cancelling headphones cancel sound"]}

            def model(self, role):
                return "fake"
        sh.llm = Fake()
        got = [p["topic"] for p in sh.propose(3)]
        self.assertEqual(len(got), 3, got)
        self.assertFalse(any("Musk" in g or "women" in g.lower() or "<" in g or "script" in g for g in got), got)
        self.assertFalse(PL.near_dup(got[0], got[1:], 0.4))


class MathWalk(unittest.TestCase):
    def test_walk_without_repeats_in_series(self):
        M = PL.math_api()
        if not M:
            self.skipTest("mathshort API not ready")
        sh = PL.StyleShort("mathshort", {"seconds": 40, "series": "t-math"}, None, out=lambda *a: None)
        a = [p["math_id"] for p in sh.plan_batch(3, [])]
        self.assertEqual(len(set(a)), 3)
        LP.save_series("t-math", {"name": "t-math", "style": "mathshort", "episodes": [{"math_id": x} for x in a]})
        sh = PL.StyleShort("mathshort", {"seconds": 40, "series": "t-math"}, None, out=lambda *a: None)
        b = [p["math_id"] for p in sh.plan_batch(3, [])]
        self.assertFalse(set(a) & set(b), (a, b))
        self.assertEqual(PL.math_match("binary search", M.topics()), "binary_search")
        self.assertIsNone(PL.math_match("the history of jazz", M.topics()))

    def test_outline_data_is_cleaned(self):
        d = PL.clean_math_data({"values": [1, 2, 3, "../../etc/passwd", "https://x.y"], "algo": "<script>", "__proto__": 1, "x": {"a": [1] * 50}})
        self.assertNotIn("__proto__", d)
        self.assertNotIn("<", json.dumps(d))
        self.assertLessEqual(len(d["x"]["a"]), 16)
        self.assertNotIn("../../etc/passwd", json.dumps(d))

    def test_series_belongs_to_one_style(self):
        LP.save_series("t-owned", {"name": "t-owned", "style": "duo", "episodes": []})
        with self.assertRaises(ValueError):
            PL.StyleShort("inkstory", {"series": "t-owned"}, None)


if __name__ == "__main__":
    unittest.main(verbosity=2)
