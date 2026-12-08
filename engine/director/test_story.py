"""Story pipeline: every deterministic check (passing AND failing cases), catalog validation, compile, and the staged
loop with canned model outputs (no LLM, no network, no render).

    cd engine && ~/VideoStudio/.venv/bin/python -m unittest director.test_story -v
"""
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from director import story as ST  # noqa: E402
from director import presets as PR  # noqa: E402

CARD = {"title": "The Mayor's Lemonade Tax", "want": "Pip wants to sell lemonade on the plaza.",
        "obstacle": "The mayor taxes every cup of lemonade with a second cup.", "rule": "In this town every purchase costs a cup of lemonade.",
        "ending": "Pip pays the lemonade tax with the mayor's own lemonade.", "setting": "town", "props": ["cup", "cash"],
        "cast": [{"name": "Pip", "kind": "kid", "role": "hero"}, {"name": "Mo", "kind": "mayor", "role": "support"}]}
BEATS = [{"kind": "hook", "happens": "Pip opens a stand", "changes": "Pip is in business"},
         {"kind": "setup", "happens": "the mayor arrives", "changes": "the tax rule is stated"},
         {"kind": "escalation", "happens": "the tax doubles", "changes": "Pip loses half the cups"},
         {"kind": "escalation", "happens": "the tax applies to the tax", "changes": "Pip has no cups left"},
         {"kind": "turn", "happens": "Pip sells to the mayor", "changes": "the mayor owes the tax"},
         {"kind": "payoff", "happens": "the mayor pays Pip in lemonade", "changes": "Pip is rich in lemonade"},
         {"kind": "button", "happens": "Pip taxes the viewer", "changes": "the joke lands on us"}]


def shot(n, beat, who, say, on=None, props=(), st="town", move="push", text="", trans="continue", sees="Pip stands at a stand on the plaza with cups."):
    on = on if on is not None else [{"name": who, "do": "talk" if who == "Pip" else "point", "emote": "happy"}]
    return {"n": n, "beat": beat, "set": st, "transition": trans, "on_screen": on, "props": [{"name": p, "mode": "item", "value": p} for p in props],
            "camera": {"framing": "medium", "move": move}, "line": {"who": who, "say": say} if say else None, "text": text, "sees": sees}


def good_shots():
    return [shot(1, 1, "Pip", "Would you pay a cup of lemonade to buy one?", props=["cup"], trans="cut"),
            shot(2, 2, "Mo", "Every cup sold owes one cup of lemonade to the town.", props=["cup"]),
            shot(3, 3, "Pip", "So I sell two cups and keep one cup.", props=["cup"]),
            shot(4, 4, "Mo", "The tax cup owes a tax cup too.", props=["cup"]),
            shot(5, 5, "Pip", "Then the mayor buys my last cup.", props=["cup"]),
            shot(6, 6, "Mo", "Fine, I pay the lemonade tax in lemonade.", props=["cup"]),
            shot(7, 7, "Pip", "And you owe me a cup for watching.", props=["cup"])]


class Fixture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cat = ST.Catalog("town-rule-story", PR.get_lowpoly("town-rule-story"))
        cls.cat.cast = CARD["cast"]

    def codes(self, shots, **kw):
        return {p["code"] for p in ST.check_shots(shots, self.cat, kw.get("card", CARD), kw.get("beats", BEATS))}


class Premise(Fixture):
    def test_good(self):
        self.assertEqual(ST.check_premise(CARD), [])

    def test_missing_field(self):
        c = dict(CARD, obstacle="")
        self.assertTrue(any("obstacle" in p for p in ST.check_premise(c)))

    def test_two_sentences(self):
        c = dict(CARD, rule="Everything costs lemonade. Even the lemonade costs lemonade.")
        self.assertTrue(any("ONE sentence" in p for p in ST.check_premise(c)))

    def test_ending_does_not_follow(self):
        c = dict(CARD, ending="Suddenly aliens land and everyone goes bowling forever.")
        self.assertTrue(any("does not follow" in p for p in ST.check_premise(c)))

    def test_no_cast_or_title(self):
        p = ST.check_premise(dict(CARD, cast=[], title=""))
        self.assertTrue(any("named character" in x for x in p) and any("title" in x for x in p))


class Beats(Fixture):
    def test_good(self):
        kept, probs = ST.check_beats(BEATS)
        self.assertEqual((len(kept), probs), (7, []))

    def test_beat_that_changes_nothing_is_cut(self):
        b = copy.deepcopy(BEATS)
        b.insert(3, {"kind": "escalation", "happens": "Pip waits", "changes": "nothing"})
        kept, probs = ST.check_beats(b)
        self.assertEqual(len(kept), 7)
        self.assertEqual(probs, [])

    def test_missing_kinds_and_order(self):
        kept, probs = ST.check_beats([BEATS[1], BEATS[0], BEATS[2], BEATS[6], BEATS[5]])
        txt = " ".join(probs)
        self.assertIn("first beat must be the hook", txt)
        self.assertIn("turn", txt)
        self.assertIn("at least 2 escalation", txt)
        self.assertIn("out of order", txt)

    def test_too_few(self):
        _, probs = ST.check_beats(BEATS[:3])
        self.assertTrue(any("need 5-8" in p for p in probs))


class Shots(Fixture):
    def test_good_script_passes(self):
        self.assertEqual(ST.check_shots(good_shots(), self.cat, CARD, BEATS), [])

    def test_speaker_not_in_shot(self):
        s = good_shots()
        s[1]["on_screen"] = [{"name": "Pip", "do": "talk", "emote": "happy"}]
        self.assertIn("speaker", self.codes(s))

    def test_narrator_only_where_allowed(self):
        s = good_shots()
        s[2]["line"]["who"] = "narrator"
        self.assertNotIn("speaker", self.codes(s))
        duo = ST.Catalog("duo")
        duo.cast = [{"name": "Max"}, {"name": "Pip"}]
        self.assertIn("speaker", {p["code"] for p in ST.check_shots([shot(1, 0, "narrator", "Is a hot dog a sandwich, really?", on=[{"name": "Max", "do": "point"}])], duo)})

    def test_prop_used_before_introduced(self):
        s = good_shots()
        s[2]["on_screen"][0]["to"] = "trophy"
        self.assertIn("prop_intro", self.codes(s))
        s[2]["props"].append({"name": "trophy", "mode": "item", "value": "trophy"})
        self.assertNotIn("prop_intro", self.codes(s))

    def test_named_thing_must_be_visible(self):
        s = good_shots()
        s[3]["line"]["say"] = "The tax cup owes a pizza to the town."
        self.assertIn("visible", self.codes(s))
        s[3]["props"].append({"name": "pizza", "mode": "item", "value": "pizza"})
        self.assertNotIn("visible", self.codes(s))

    def test_set_must_exist(self):
        s = good_shots()
        s[0]["set"] = None
        self.assertIn("set", self.codes(s))

    def test_no_action(self):
        s = good_shots()
        s[4]["on_screen"] = [{"name": "Pip", "emote": "happy"}]
        self.assertIn("action", self.codes(s))

    def test_line_too_long_for_one_shot(self):
        s = good_shots()
        s[2]["line"]["say"] = " ".join(["cup"] + ["word"] * 30)
        self.assertIn("too_long", self.codes(s))

    def test_static_shot_over_4s(self):
        s = good_shots()
        s[2]["line"]["say"] = "So I sell two cups, keep one cup, and hand the other cup over to the town."
        s[2]["camera"]["move"] = "static"
        self.assertIn("static", self.codes(s))
        s[2]["text"] = "TAX: 1 CUP"
        self.assertNotIn("static", self.codes(s))

    def test_teleport_without_cut(self):
        s = good_shots()
        for x in s[3:]:
            x["set"] = "cafe"
        s[3]["transition"] = "continue"
        self.assertIn("teleport", self.codes(s))
        s[3]["transition"] = "cut"
        self.assertNotIn("teleport", self.codes(s))

    def test_repeated_line(self):
        s = good_shots()
        s[3]["line"]["say"] = "So I sell two cups and keep one cup!"
        self.assertIn("repeat", self.codes(s))

    def test_dangling_pronoun(self):
        s = good_shots()
        s[0]["line"]["say"] = "He wants a cup of lemonade for one cup?"
        s[0]["on_screen"] = [{"name": "Mo", "do": "point"}]
        s[0]["line"]["who"] = "narrator"
        self.assertIn("pronoun", self.codes(s))

    def test_payoff_without_setup(self):
        s = good_shots()
        for k, say in ((5, "Anyway the volcano erupted at noon sharp."), (6, "Then everybody went bowling until dawn.")):
            s[k]["line"]["say"] = say
            s[k]["props"] = []
            s[k]["sees"] = "A volcano erupts far away behind hills."
        self.assertIn("payoff", self.codes(s))

    def test_title_must_match(self):
        self.assertIn("hook_match", self.codes(good_shots(), card=dict(CARD, title="Dragon Racing Championship")))

    def test_beat_without_shot(self):
        s = [x for x in good_shots() if x["beat"] != 5]
        self.assertIn("beat_cover", self.codes(s))

    def test_sees_required(self):
        s = good_shots()
        s[1]["sees"] = ""
        self.assertIn("sees", self.codes(s))

    def test_hook_rule(self):
        s = good_shots()
        s[0]["line"]["say"] = "Watch this video about the lemonade tax in our town today friends."
        self.assertIn("hook", self.codes(s))


class Normalize(Fixture):
    def test_unknown_values_are_mapped_or_dropped_and_recorded(self):
        self.cat.notes = []
        raw = [{"n": 1, "beat": 1, "set": "laboratory", "on_screen": [{"name": "Pip", "do": "dance wildly", "emote": "ecstatic"}, {"name": "Zed", "do": "wave"}],
                "props": ["cup", "plutonium"], "camera": {"framing": "extreme close-up", "move": "whip pan"}, "line": {"who": "Pip", "say": "Hi."}, "sees": "x"}]
        out = ST.normalize_shots(raw, self.cat, CARD)[0]
        self.assertTrue(out["set"] in self.cat.sets)
        self.assertTrue(all(c["name"] in ("Pip", "Mo") for c in out["on_screen"]))
        self.assertIn(out["camera"]["framing"], self.cat.framings)
        self.assertIn(out["camera"]["move"], self.cat.moves)
        for c in out["on_screen"]:
            self.assertTrue(c.get("do") in (None, *self.cat.verbs))
            self.assertTrue(c.get("emote") in (None, *self.cat.emotes))
        notes = " | ".join(self.cat.notes)
        self.assertIn("laboratory", notes)
        self.assertIn("Zed", notes)
        self.assertIn("plutonium", notes)


class Compile(Fixture):
    def test_lowpoly_compile_and_stage(self):
        from director import stage3d as S3
        s = good_shots()
        s[1]["props"].append({"name": "banner", "mode": "world", "value": "banner", "exact": True})
        script, props = ST.compile_lowpoly(CARD, BEATS, s, self.cat, hud_kinds=["objective", "location"])
        self.assertEqual(len(script["scenes"]), 7)
        self.assertTrue(all(sc["lines"] and sc["actions"] for sc in script["scenes"]))
        self.assertEqual([p["value"] for p in props], ["banner"])
        p = PR.get_lowpoly("town-rule-story")
        scenes, castinfo, report = S3.stage(script, p, self.cat.vocab, None, 1.12, log=lambda *a: None, props=props)
        self.assertTrue(scenes)
        self.assertTrue(any(a.get("do") == "show" and a.get("item") == "cup" for sc in scenes for a in sc["visual"].get("actions") or []))

    def test_duo_compile(self):
        from director import duo
        cat = ST.Catalog("duo")
        cat.cast = [{"name": "Max"}, {"name": "Pip"}]
        raw = [{"n": 1, "beat": 1, "set": "studio", "on_screen": [{"name": "Pip", "do": "think", "emote": "confused"}, {"name": "Max", "do": "nod", "emote": "smug"}],
                "props": ["money"], "camera": {"framing": "close", "move": "static"}, "line": {"who": "Pip", "say": "Is a penny worth less than a cent?"}, "text": "PENNY?", "sees": "Pip squints."}]
        lines = ST.compile_duo({}, ST.normalize_shots(raw, cat), "Max", "Pip")
        self.assertEqual(lines[0]["who"], "sidekick")
        self.assertEqual(lines[0]["icon"], "money")
        self.assertEqual(lines[0]["gesture"], "think")
        self.assertEqual(lines[0]["sticker"]["text"], "PENNY?")
        spec = duo.make_spec({"topic": "x", "title": "x", "host": "Max", "sidekick": "Pip", "format": "myth_vs_fact", "lines": lines * 4}, 1)
        self.assertTrue(spec["scenes"])


class FakeAsk:
    """Canned model answers by job; records calls."""

    def __init__(self, table):
        self.table, self.calls = table, []

    def __call__(self, job, system, user, schema, tag=None, **kw):
        self.calls.append(job)
        v = self.table[job]
        return copy.deepcopy(v.pop(0) if isinstance(v, list) and len(v) > 1 else (v[0] if isinstance(v, list) else v))


class Loop(Fixture):
    def test_staged_loop_rewrites_failing_shots_and_saves(self):
        bad = good_shots()
        bad[1]["on_screen"] = [{"name": "Pip", "do": "talk", "emote": "happy"}]     # Mo speaks off screen
        to_raw = lambda ss: [dict(s, props=[p["name"] for p in s["props"]]) for s in ss]
        fixed = to_raw([good_shots()[1]])
        ask = FakeAsk({"premise": [dict(CARD, ending="Aliens land."), CARD], "check": {"ok": True, "problems": []},
                       "draft": [{"beats": BEATS}, {"shots": to_raw(bad)}],
                       "critique": {"shots": [], "scores": {k: 8 for k in ST.CRIT + ["funny"]}}, "rewrite": {"shots": fixed}})
        st = ST.Story("town-rule-story", self.cat, ask, log=lambda *a: None, seconds=20, rate_key="town-rule-story")
        card, beats, shots, best = st.run("lemonade tax")
        self.assertEqual(card["ending"], CARD["ending"])        # the first card's ending did not follow: regenerated
        self.assertEqual(st.cat.cast_names(), ["Pip", "Mo"])
        self.assertEqual(len(st.record["premise_attempts"]), 2)
        self.assertIn("rewrite", ask.calls)
        self.assertNotIn("speaker", {p["code"] for p in best["deterministic"]})
        with tempfile.TemporaryDirectory() as d:
            st.save(d, card, beats, shots, best)
            for f in ("premise.json", "beats.json", "shots.json", "critic.json", "readthrough.txt"):
                self.assertTrue((Path(d) / f).exists(), f)
            self.assertIn("MO:", (Path(d) / "readthrough.txt").read_text())
            self.assertEqual(json.loads((Path(d) / "critic.json").read_text())["picked_round"], best["round"])

    def test_cast_follows_the_card_actually_kept(self):
        a = dict(CARD, ending="Aliens land.")                                              # 1 problem, cast Pip/Mo
        b = dict(CARD, ending="Aliens land.", obstacle="", cast=[{"name": "Gus", "kind": "elder", "role": "x"}])   # 2 problems
        ask = FakeAsk({"premise": [a, b, b], "check": {"ok": True, "problems": []}})
        st = ST.Story("town-rule-story", self.cat, ask, log=lambda *a: None, seconds=20, rate_key="town-rule-story")
        card = st.premise("lemonade tax")
        self.assertEqual([c["name"] for c in card["cast"]], ["Pip", "Mo"])
        self.assertEqual(st.cat.cast_names(), ["Pip", "Mo"])

    def test_best_draft_wins_when_rewrite_makes_it_worse(self):
        worse = [dict(s, props=[p["name"] for p in s["props"]]) for s in good_shots()[:1]]
        worse[0]["line"]["say"] = "Watch this video now please everyone friends."
        good = [dict(s, props=[p["name"] for p in s["props"]]) for s in good_shots()]
        ask = FakeAsk({"premise": CARD, "check": {"ok": True, "problems": []}, "draft": [{"beats": BEATS}, {"shots": good}],
                       "critique": [{"shots": [{"n": 1, "problems": ["the hook is weak"]}], "scores": {k: 8 for k in ST.CRIT + ["funny"]}},
                                    {"shots": [], "scores": {k: 3 for k in ST.CRIT + ["funny"]}}],
                       "rewrite": {"shots": worse}})
        st = ST.Story("town-rule-story", self.cat, ask, log=lambda *a: None, seconds=20, rate_key="town-rule-story")
        _, _, shots, best = st.run("lemonade tax", rounds=1)
        self.assertEqual(best["round"], 0)
        self.assertTrue(shots[0]["line"]["say"].startswith("Would you"))


class NoRig2d(unittest.TestCase):
    def test_no_director_offers_rig2d(self):
        from director import catalog as C
        self.assertIn("rig2d", C.NEVER_LLM)
        self.assertFalse(any("rig2d" in json.dumps(p) for p in PR.shorts()["presets"]))
        for f in (Path(__file__).parent / "prompts").rglob("*.txt"):
            self.assertNotIn("rig2d", f.read_text(), f)


if __name__ == "__main__":
    unittest.main()


class VocabAndSettings(unittest.TestCase):
    def test_sets_are_places_not_vehicles(self):
        from director import stage3d as S3
        v = S3.Vocab()
        sets = v.extra.get("sets") or []
        self.assertIn("career_fair", sets)
        self.assertFalse(set(sets) & set(S3.VEHICLE_KINDS))
        self.assertNotIn("car", v.values("kind"))

    def test_setting_without_a_set_warns(self):
        from director import stage3d as S3
        setd, kw, warn = S3.setting_for("the bridge over the river swayed", "bridge", S3.Vocab())
        self.assertTrue(warn and "bridge" in warn)

    def test_prop_mapping(self):
        from director import stage3d as S3
        v = S3.Vocab()
        self.assertEqual(S3.map_prop("latte", v)["value"], "coffee")
        self.assertEqual(S3.map_prop("pigeon", v)["mode"], "animal")
        self.assertFalse(S3.map_prop("plutonium rod", v).get("exact", True))
