"""Story pipeline: every deterministic check (passing AND failing cases), catalog validation, compile, and the staged
loop with canned model outputs (no LLM, no network, no render).

    cd engine && ~/VideoStudio/.venv/bin/python -m unittest director.test_story -v
"""
import copy
import json
import os
import stat
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

os.environ["STUDIO_WRITER"] = "local"     # the tests never reach the real API (a mocked client is injected where Claude is tested)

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
        self.assertEqual(len(scenes), 7)
        # the shot script is followed exactly: its actions and shots only (no "show" of the cup, no filler, no split shots)
        acts = [(a["who"], a["do"]) for sc in scenes for a in sc["visual"]["actions"]]
        self.assertEqual(acts, [(c["name"], c["do"]) for x in s for c in x["on_screen"]])
        self.assertTrue(all(len(sc["visual"]["shots"]) == 1 and sc["visual"]["shots"][0]["exact"] for sc in scenes))
        self.assertEqual(castinfo["names"], ["Pip", "Mo"])                 # the script's names (a role name is never replaced)
        self.assertEqual(scenes[0]["visual"]["props"][0]["kind"], "banner")    # a world prop is placed once, in its set's first scene
        self.assertFalse(any(sc["visual"].get("props") for sc in scenes[1:]))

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


# ================================================================================================ Claude writer (mocked client)
from director import claude_writer as CW  # noqa: E402

FAKE_KEY = "sk-ant-api03-" + "TESTONLY" * 6           # an invented test value: never a real key, never sent anywhere


def usage(i=1000, o=500, cw=0, cr=0):
    return SimpleNamespace(input_tokens=i, output_tokens=o, cache_creation_input_tokens=cw, cache_read_input_tokens=cr)


def reply(obj, stop="end_turn", u=None, text=None):
    return SimpleNamespace(content=[SimpleNamespace(type="text", text=text if text is not None else json.dumps(obj))],
                           usage=u or usage(), stop_reason=stop, model="claude-opus-5-5")


def job_of(kw):
    """Which stage a request is, from its structured-output schema."""
    props = kw["output_config"]["format"]["schema"].get("properties", {})
    for k, job in (("scores", "critique"), ("ok", "check"), ("beats", "beats"), ("shots", "shots"), ("title", "premise")):
        if k in props:
            return job
    return "?"


class FakeClient:
    """Stands in for anthropic.Anthropic: messages.create(**kw) answers from a table by stage (or raises)."""

    def __init__(self, table=None, raise_=None):
        self.table, self.raise_, self.requests = table or {}, raise_, []
        self.messages = SimpleNamespace(create=self.create)

    def create(self, **kw):
        self.requests.append(kw)
        if self.raise_ is not None:
            raise self.raise_
        v = self.table[job_of(kw)]
        v = v.pop(0) if isinstance(v, list) and len(v) > 1 else (v[0] if isinstance(v, list) else v)
        return v if isinstance(v, SimpleNamespace) else reply(copy.deepcopy(v))


def api_error(cls, code, msg="boom"):
    import anthropic
    import httpx
    req = httpx.Request("POST", "https://api.anthropic.com/v1/messages")
    if cls in (anthropic.APITimeoutError,):
        return cls(request=req)
    return cls(msg, response=httpx.Response(code, request=req), body=None)


def no_local(*a, **k):
    raise AssertionError("the local writer must not be called")


RICH_CARD = dict(CARD, game="Every purchase is taxed in lemonade, and the tax is taxed too.", crowd_rule="")


class ClaudeBase(Fixture):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ledger = CW.Ledger(Path(self.tmp.name) / "writer_usage.json")
        self.logs = []

    def tearDown(self):
        self.tmp.cleanup()

    def writer(self, client, **kw):
        kw.setdefault("budget_usd", 40.0)
        kw.setdefault("run_token_cap", 400_000)
        return CW.ClaudeWriter(client=client, log=self.logs.append, ledger=self.ledger, prefs={}, **kw)

    def story(self, claude, ask=no_local):
        return ST.Story("town-rule-story", self.cat, ask, log=self.logs.append, seconds=20, rate_key="town-rule-story", claude=claude)

    def good_table(self):
        raw = [dict(s, props=[p["name"] for p in s["props"]]) for s in good_shots()]
        return {"premise": RICH_CARD, "check": {"ok": True, "problems": []}, "beats": {"beats": BEATS}, "shots": {"shots": raw},
                "critique": {"shots": [], "scores": {k: 9 for k in ST.CRIT + ["funny"]}}}


class ClaudeSuccess(ClaudeBase):
    def test_whole_story_through_claude(self):
        client = FakeClient(self.good_table())
        st = self.story(self.writer(client))
        self.assertEqual(st.writer, "claude")
        card, beats, shots, best = st.run("lemonade tax", rounds=1)
        self.assertEqual(card["game"], RICH_CARD["game"])                 # the rich card fields survive cleaning
        self.assertEqual(len(shots), 7)
        self.assertTrue(all(c["writer"] == "claude" for c in st.record["writer_calls"]))
        r0 = client.requests[0]
        self.assertEqual(r0["model"], CW.DEFAULT_MODEL)
        self.assertNotIn("cache_control", r0["system"][0])                # the guide block
        self.assertEqual(r0["system"][-1]["cache_control"], {"type": "ephemeral"})   # cache breakpoint on the last static block
        self.assertIn("KIT", r0["system"][-1]["text"])
        self.assertEqual(r0["output_config"]["format"]["type"], "json_schema")
        self.assertFalse(r0["output_config"]["format"]["schema"]["additionalProperties"])
        self.assertTrue(all(r["system"] == r0["system"] for r in client.requests))   # identical prefix -> cache hits
        self.assertGreater(self.ledger.spent(), 0)
        with tempfile.TemporaryDirectory() as d:
            st.save(d, card, beats, shots, best)
            crit = json.loads((Path(d) / "critic.json").read_text())
            self.assertIn("claude", json.dumps(crit))

    def test_critic_model_is_used_for_critique(self):
        client = FakeClient(self.good_table())
        st = self.story(self.writer(client, model="claude-opus-5-5", critic_model="claude-sonnet-5-5"))
        st.run("lemonade tax", rounds=1)
        by_job = {job_of(r): r["model"] for r in client.requests}
        self.assertEqual(by_job["critique"], "claude-sonnet-5-5")
        self.assertEqual(by_job["shots"], "claude-opus-5-5")

    def test_prefs_choose_models_and_budget(self):
        s = CW.settings({"writer": {"model": "claude-sonnet-5-5", "monthly_budget_usd": 12, "effort": "bogus"}})
        self.assertEqual((s["model"], s["critic_model"], s["monthly_budget_usd"], s["effort"]), ("claude-sonnet-5-5", "claude-sonnet-5-5", 12.0, "high"))
        d = CW.settings({})
        self.assertEqual((d["model"], d["monthly_budget_usd"]), ("claude-opus-5-5", 40.0))


class ClaudeFallback(ClaudeBase):
    def local(self):
        raw = [dict(s, props=[p["name"] for p in s["props"]]) for s in good_shots()]
        return FakeAsk({"premise": CARD, "check": {"ok": True, "problems": []}, "draft": [{"beats": BEATS}, {"shots": raw}],
                        "critique": {"shots": [], "scores": {k: 8 for k in ST.CRIT + ["funny"]}}, "rewrite": {"shots": raw[:1]}})

    def assert_falls_back(self, exc, reason_part):
        import anthropic  # noqa: F401
        client = FakeClient(raise_=exc)
        local = self.local()
        st = self.story(self.writer(client), ask=local)
        card, beats, shots, best = st.run("lemonade tax", rounds=1)
        self.assertEqual(len(client.requests), 1)                          # fatal: Claude is not tried again this run
        self.assertIn("premise", local.calls)
        msg = [m for m in self.logs if "Claude writer unavailable" in m]
        self.assertEqual(len(msg), 1, self.logs)
        self.assertTrue(msg[0].startswith("Claude writer unavailable (") and msg[0].endswith("), using local model"), msg[0])
        self.assertIn(reason_part, msg[0])
        self.assertEqual(st.writer, "local (Claude fell back)")
        self.assertEqual(len(shots), 7)

    def test_401(self):
        import anthropic
        self.assert_falls_back(api_error(anthropic.AuthenticationError, 401), "401")

    def test_timeout(self):
        import anthropic
        self.assert_falls_back(api_error(anthropic.APITimeoutError, 0), "timed out")

    def test_overload(self):
        import anthropic
        self.assert_falls_back(api_error(anthropic.APIStatusError, 529, "Overloaded"), "overloaded")

    def test_overload_without_sdk_types(self):
        self.assert_falls_back(RuntimeError("upstream overloaded_error"), "overloaded")

    def test_no_key(self):
        with tempfile.TemporaryDirectory() as d:
            w, note = CW.for_story("town-rule-story", "claude", log=self.logs.append, prefs={}, env={}, secret_file=Path(d) / "none", ledger=self.ledger)
        self.assertIsNone(w)
        self.assertTrue(note.startswith("Claude writer unavailable (no API key") and note.endswith(", using local model"), note)

    def test_story_logs_the_no_key_line_and_runs_local(self):
        with mock.patch.object(CW, "find_key", return_value=(None, None, CW.NO_KEY_HINT)):
            st = ST.Story("town-rule-story", self.cat, self.local(), log=self.logs.append, seconds=20, rate_key="town-rule-story", writer="claude")
        self.assertEqual(st.writer, "local")
        self.assertTrue(any(m.startswith("Claude writer unavailable (no API key") for m in self.logs))

    def test_refusal_and_bad_json_fall_back_for_one_step_only(self):
        t = self.good_table()
        t["premise"] = [reply({}, stop="refusal"), reply(None, text="not json at all"), reply(RICH_CARD)]
        client = FakeClient(t)
        local = self.local()
        st = self.story(self.writer(client), ask=local)
        st.run("lemonade tax", rounds=1)
        self.assertEqual(st.writer, "claude")                              # non-fatal: Claude keeps writing
        self.assertTrue(any("for this step" in m for m in self.logs))
        self.assertIn("shots", [job_of(r) for r in client.requests])

    def test_local_requested_and_math_stays_local(self):
        self.assertEqual(CW.wants_claude("town-rule-story", "local"), "local")
        self.assertEqual(CW.wants_claude("mathshort", "claude"), "local")
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("STUDIO_WRITER", None)
            self.assertEqual(CW.wants_claude("duo", None, prefs={}), "claude")              # auto is the default for comedy
            self.assertEqual(CW.wants_claude("inkstory", "auto", prefs={}), "claude")
            self.assertEqual(CW.wants_claude("duo", None, prefs={"writer": {"mode": "local"}}), "local")
        self.assertEqual(CW.for_story("town-rule-story", "local"), (None, None))


class ClaudeSpendGuard(ClaudeBase):
    def test_monthly_budget_blocks_before_any_call(self):
        self.ledger.add("claude-opus-5-5", usage(i=2_000_000, o=0))          # $8 this month
        client = FakeClient(self.good_table())
        w, note = CW.for_story("town-rule-story", "claude", client=client, prefs={}, ledger=self.ledger, budget_usd=5.0)
        self.assertIsNone(w)
        self.assertIn("monthly writer budget reached", note)
        self.assertTrue(note.endswith("using local model"))
        self.assertEqual(client.requests, [])

    def test_budget_reached_mid_run_falls_back(self):
        client = FakeClient(dict(self.good_table(), premise=reply(RICH_CARD, u=usage(i=1_000_000, o=100_000))))  # $6 in one call
        st = self.story(self.writer(client, budget_usd=5.0), ask=ClaudeFallback.local(self))
        st.run("lemonade tax", rounds=1)
        self.assertTrue(any("monthly writer budget reached" in m for m in self.logs))
        self.assertEqual(len(client.requests), 1)

    def test_run_token_cap(self):
        client = FakeClient(self.good_table())
        w = self.writer(client, run_token_cap=1000)
        w.ask("premise", [("guide", False), ("kit", True)], "u", ST.PREMISE_SCHEMA)        # 1500 tokens: over the cap afterwards
        with self.assertRaises(CW.Unavailable) as cm:
            w.ask("premise", [("guide", False), ("kit", True)], "u", ST.PREMISE_SCHEMA)
        self.assertIn("token cap", cm.exception.reason)
        self.assertTrue(cm.exception.fatal)
        self.assertEqual(len(client.requests), 1)

    def test_ledger_is_per_month_and_costs_cache(self):
        t = [1_796_000_000.0]                                            # Dec 2026
        led = CW.Ledger(Path(self.tmp.name) / "u.json", clock=lambda: t[0])
        usd = led.add("claude-opus-5-5", usage(i=1000, o=1000, cw=1000, cr=10_000))
        self.assertAlmostEqual(usd, (1000 * 4 + 1000 * 20 + 1000 * 4 * 1.25 + 10_000 * 0.20) / 1e6)
        t[0] += 40 * 86400
        self.assertEqual(led.spent(), 0.0)                               # a new month starts at zero
        self.assertEqual(CW.price("claude-mystery-9"), CW.UNKNOWN_PRICE)


class ClaudeSecrets(ClaudeBase):
    def test_key_never_in_output(self):
        import anthropic
        with tempfile.TemporaryDirectory() as d:
            w = CW.ClaudeWriter(log=self.logs.append, ledger=self.ledger, prefs={}, env={"ANTHROPIC_API_KEY": FAKE_KEY}, secret_file=Path(d) / "x")
            self.assertTrue(w.available()[0])
            self.assertNotIn(FAKE_KEY, repr(w))
            self.assertNotIn(FAKE_KEY, json.dumps(w.report()))
            leaky = api_error(anthropic.BadRequestError, 400, f"invalid x-api-key {FAKE_KEY}")
            w._client = FakeClient(raise_=leaky)
            st = self.story(w, ask=ClaudeFallback.local(self))
            card, beats, shots, best = st.run("lemonade tax", rounds=1)
            st.save(d, card, beats, shots, best)
            files = " ".join(f.read_text() for f in Path(d).glob("*") if f.is_file())
            self.assertNotIn(FAKE_KEY, files)
            self.assertNotIn(FAKE_KEY, " ".join(map(str, self.logs)))
            self.assertNotIn(FAKE_KEY, self.ledger.path.read_text() if self.ledger.path.exists() else "")
            self.assertTrue(any("400" in m for m in self.logs))
        self.assertEqual(CW.redact(f"bad key {FAKE_KEY}!"), "bad key sk-ant-[redacted]!")
        self.assertEqual(CW.redact("token abc123", key="abc123"), "token [redacted]")

    def test_unavailable_reason_is_redacted_without_sdk_types(self):
        w = self.writer(FakeClient(raise_=RuntimeError(f"weird failure with {FAKE_KEY}")))
        with self.assertRaises(CW.Unavailable) as cm:
            w.ask("premise", [("g", False)], "u", ST.PREMISE_SCHEMA)
        self.assertNotIn(FAKE_KEY, cm.exception.reason)
        self.assertNotIn(FAKE_KEY, str(cm.exception))
        self.assertIsNone(cm.exception.__context__)                       # not raised inside the except: no chained SDK error

    def test_key_file_permissions(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "secrets" / "anthropic_api_key"
            CW.save_key(FAKE_KEY, f)
            self.assertEqual(stat.S_IMODE(f.stat().st_mode), 0o600)
            self.assertEqual(stat.S_IMODE(f.parent.stat().st_mode), 0o700)
            self.assertEqual(CW.find_key({}, f)[:2], (FAKE_KEY, "file"))
            os.chmod(f, 0o644)
            key, src, prob = CW.find_key({}, f)
            self.assertIsNone(key)
            self.assertIn("chmod 600", prob)
            self.assertNotIn(FAKE_KEY, prob)
            self.assertEqual(CW.find_key({"ANTHROPIC_API_KEY": FAKE_KEY}, f)[1], "env")     # env wins

    def test_check_cli_never_prints_the_key(self):
        import io
        from contextlib import redirect_stdout
        buf = io.StringIO()
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": FAKE_KEY}), mock.patch.object(CW, "Ledger", lambda *a, **k: self.ledger), redirect_stdout(buf):
            CW._check(ping=False)
        out = buf.getvalue()
        self.assertIn("found", out)
        self.assertNotIn(FAKE_KEY, out)
        self.assertNotIn(FAKE_KEY[:20], out)


class KitValidation(Fixture):
    def test_rich_fields_are_validated_against_the_kit(self):
        self.cat.notes = []
        raw = [{"n": 1, "beat": 1, "set": "town", "transition": "cut",
                "on_screen": [{"name": "Pip", "at": "plaza", "do": "dance wildly", "item": "plutonium", "emote": "ecstatic"}],
                "props": ["cup"], "camera": {"framing": "wide", "move": "push", "subject": "Pip", "intent": "establishing"},
                "line": {"who": "Pip", "say": "One cup please.", "emote": "happy"}, "text": "TOWN", "text_kind": "banner",
                "sfx": "kaboom_xyz", "duck": True, "secs": 2.1, "sees": "Pip stands on the plaza holding a cup."},
               {"n": 2, "beat": 2, "set": "moon_base", "transition": "continue",
                "on_screen": [{"name": "Pip", "do": "talk", "item": "cup"}], "props": ["cup"], "camera": {"framing": "close", "move": "static"},
                "line": {"who": "Pip", "say": "Two cups please."}, "text": "TRY 1", "text_kind": "objective", "sfx": "ding", "sees": "Pip holds up two cups."}]
        a, b = ST.normalize_shots(raw, self.cat, CARD)
        c = a["on_screen"][0]
        self.assertIn(c.get("do"), (None, *self.cat.verbs))
        self.assertIsNone(c.get("item"))                                 # an item the kit lacks is dropped
        self.assertEqual(a["text_kind"], "sticker")                       # not a HUD kind of this format
        self.assertNotIn("sfx", a)                                        # unknown sound dropped
        self.assertTrue(a["duck"])
        self.assertEqual(b["set"], "town")                                # unknown set repaired to the previous shot's set
        self.assertEqual(b["text_kind"], "objective")
        self.assertEqual(b["on_screen"][0]["item"], "cup")
        notes = " | ".join(self.cat.notes)
        for w in ("dance wildly", "plutonium", "banner", "kaboom_xyz", "moon_base"):
            self.assertIn(w, notes)

    def test_kit_text_lists_the_real_kit(self):
        t = self.cat.kit_text()
        for w in ("HUD KINDS", "plaza", "fish", "NARRATOR"):
            self.assertIn(w, t)
        self.assertIn("SOUND", t.upper())

    def test_strict_schema(self):
        s = CW.strict_schema(ST.shots_schema(7, 12, rich=True))
        self.assertFalse(s["additionalProperties"])
        shot_ = s["properties"]["shots"]["items"]
        self.assertFalse(shot_["additionalProperties"])
        self.assertFalse(shot_["properties"]["camera"]["additionalProperties"])
        self.assertNotIn("minItems", json.dumps(s))


class NewChecks(Fixture):
    def test_narrator_first_person(self):
        s = good_shots()
        s[2]["line"] = {"who": "narrator", "say": "I always sell two cups and keep one cup."}
        self.assertIn("narrator_person", self.codes(s))
        s[2]["line"]["say"] = "Pip sells two cups and keeps one cup."
        self.assertNotIn("narrator_person", self.codes(s))

    def test_object_swap(self):
        card = dict(CARD, props=["cup", "pizza"])
        s = good_shots()
        s[3]["line"]["say"] = "The tax cup owes a sandwich too."
        self.assertIn("object_swap", self.codes(s, card=card))
        s[3]["line"]["say"] = "The tax cup owes a pizza too."
        self.assertNotIn("object_swap", self.codes(s, card=card))

    def test_callback_must_change_a_word(self):
        s = good_shots()
        s[6]["line"]["say"] = s[0]["line"]["say"]
        self.assertIn("verbatim", self.codes(s))
        s[6]["line"]["say"] = "Would you pay a cup of lemonade to watch one?"
        c = self.codes(s)
        self.assertNotIn("verbatim", c)
        self.assertNotIn("repeat", c)                                     # a deliberate callback is not a restatement


class CompileRich(Fixture):
    def shots(self):
        s = good_shots()
        s[0]["on_screen"] = [{"name": "Pip", "at": "plaza", "do": "talk", "item": "cup", "emote": "happy"}]
        s[1]["on_screen"] = [{"name": "Mo", "at": "town hall", "do": "point", "to": "Pip"}, {"name": "Pip", "at": "plaza", "do": "look"}]
        s[2]["on_screen"] = [{"name": "Pip", "at": "crosswalk", "do": "talk", "emote": "proud"}]
        s[3]["duck"], s[3]["sfx"], s[3]["text"], s[3]["text_kind"] = True, "bonk", "TRY 2", "objective"
        return s

    def test_walks_holders_hud_and_duck(self):
        script, _ = ST.compile_lowpoly(CARD, BEATS, self.shots(), self.cat, hud_kinds=["objective", "location"])
        sc = script["scenes"]
        walk = next(a for a in sc[2]["actions"] if a.get("do") == "walk")                       # place change -> visible walk
        self.assertEqual((walk["who"], walk["to"]), ("Pip", "crosswalk"))
        self.assertTrue(0.8 <= walk["arrive"] <= 12)                                          # (a long way: cut on action)
        self.assertFalse(any(a.get("do") == "walk" for a in sc[1]["actions"]))                 # first placement: no walk
        shows = [a for x in sc for a in x["actions"] if a.get("do") == "show" and a.get("item") == "cup"]
        self.assertEqual(shows, [])                                                          # Pip already holds the cup
        self.assertEqual(sc[0]["actions"][0].get("expr"), "happy")
        self.assertEqual(sc[3]["hud"], {"kind": "objective", "text": "TRY 2"})
        self.assertEqual((sc[3]["sfx"], sc[3]["duck"]), ("bonk", True))
        spec = [{"lines": [{"say": x["lines"][0]["say"]}]} for x in sc] + [{"lines": []}]
        self.assertEqual(ST.apply_story_extras(spec, script), 1)
        self.assertEqual(spec[3]["musicVolume"], 0.25)
        self.assertNotIn("musicVolume", spec[2])

    def test_silent_shot_rides_on_the_previous_line(self):
        s = self.shots()
        s.insert(4, shot(5, 4, "Pip", "", on=[{"name": "Pip", "do": "fall"}], props=["cup"]))
        s[4]["sfx"] = "bonk"
        script, _ = ST.compile_lowpoly(CARD, BEATS, s, self.cat)
        self.assertEqual(len(script["scenes"]), 7)
        self.assertTrue(any(a.get("do") == "fall" for a in script["scenes"][3]["actions"]))



class StoryFixes(Fixture):
    def test_hook_counts_number_words(self):
        from director.pipeline import hook_problems
        self.assertEqual(hook_problems("At Penn we do forty coffee chats."), [])
        self.assertEqual(hook_problems("Brick owns a dozen bananas."), [])

    def test_unknown_place_fails_check_with_the_valid_places(self):
        s = good_shots()
        s[0]["on_screen"] = [{"name": "Pip", "at": "moon base", "do": "talk"}]
        probs = [p for p in ST.check_shots(s, self.cat, CARD, BEATS) if p["code"] == "place"]
        self.assertEqual(len(probs), 1)
        self.assertIn("moon base", probs[0]["msg"] if "msg" in probs[0] else str(probs[0]))
        self.assertIn("plaza", str(probs[0]))                      # the list of valid places, never a guess
        s[0]["on_screen"] = [{"name": "Pip", "at": "market stall", "do": "walk", "to": "Bakery"}]
        self.assertNotIn("place", self.codes(s))
        self.assertEqual(self.cat.resolve_place("market stall", "town"), "market")
        self.assertIsNone(self.cat.resolve_place("moon base", "town"))

    def test_place_subject_and_still_are_kept(self):
        raw = [{"n": 1, "beat": 1, "set": "town", "on_screen": [{"name": "Pip", "at": "plaza", "do": "still"}], "props": [],
                "camera": {"framing": "wide", "move": "static", "subject": "plaza", "angle": "front"}, "still": True,
                "line": {"who": "narrator", "say": "Nobody moved."}, "sees": "x"}]
        out = ST.normalize_shots(raw, self.cat, CARD)[0]
        self.assertEqual(out["camera"].get("subject"), "plaza")
        self.assertEqual(out["camera"].get("angle"), "front")
        self.assertTrue(out.get("still"))
        script, _ = ST.compile_lowpoly(CARD, BEATS, [out], self.cat)
        self.assertTrue(script["scenes"][0]["shots"][0].get("still"))

    def test_scripted_compile_keeps_names_and_adds_nothing(self):
        card = dict(CARD, cast=[{"name": "Pip", "kind": "kid", "role": "hero"}, {"name": "Mayor", "kind": "mayor", "role": "support"}])
        s = good_shots()
        for x in s:
            x["on_screen"] = [dict(c, name="Mayor" if c["name"] == "Mo" else c["name"]) for c in x["on_screen"]]
            if x["line"] and x["line"]["who"] == "Mo":
                x["line"]["who"] = "Mayor"
        s[0]["on_screen"][0]["at"] = "plaza"
        script, _ = ST.compile_lowpoly(card, BEATS, s, self.cat)
        self.assertTrue(script["scripted"])
        self.assertEqual([c["name"] for c in script["cast"]], ["Pip", "Mayor"])
        self.assertEqual(sum(len(sc["actions"]) for sc in script["scenes"]), sum(len(x["on_screen"]) for x in s))   # no "show", no filler
        from director import stage3d as S3
        scenes, ci, rep = S3.stage(script, PR.get_lowpoly("town-rule-story"), self.cat.vocab, None, 1.1, log=lambda *a: None)
        self.assertEqual(ci["names"], ["Pip", "Mayor"])
        self.assertEqual(sum(len(sc["visual"]["shots"]) for sc in scenes), len(s))
        self.assertTrue(rep["scripted"])

    def test_place_change_walks_and_arrives(self):
        s = good_shots()
        s[0]["on_screen"] = [{"name": "Pip", "at": "plaza", "do": "talk"}]
        s[1]["on_screen"] = [{"name": "Mo", "at": "plaza", "do": "point", "to": "Pip"}, {"name": "Pip", "at": "plaza", "do": "look"}]
        s[2]["on_screen"] = [{"name": "Pip", "at": "town hall", "do": "talk"}, {"name": "Mo", "at": "town hall", "do": "nod"}]
        s[2]["secs"] = 3.0
        script, _ = ST.compile_lowpoly(CARD, BEATS, s, self.cat)
        acts = script["scenes"][2]["actions"]
        self.assertEqual((acts[0]["do"], acts[0]["to"]), ("walk", "town hall"))
        self.assertEqual((acts[2]["do"], acts[2]["to"]), ("walk", "Pip"))       # someone already headed there: walk up to them
        self.assertAlmostEqual(acts[0]["arrive"], 3.5)                            # 3 s x 1.3 m/s x 0.9 on screen, the rest a cut

    def test_vertical_frame_note(self):
        self.assertIn("ignored in a vertical video", ST.frame_note({"frame": "4:3"}))
        self.assertIsNone(ST.frame_note({}))
        import prebuild
        spec = {"format": "vertical", "scenes": [{"visual": {"type": "scene3d", "frame": "4:3"}}]}
        self.assertIn("ignored in a vertical video", prebuild.frame_note(spec))
        self.assertIsNone(prebuild.frame_note(dict(spec, format="horizontal")))

if __name__ == "__main__":
    unittest.main()
