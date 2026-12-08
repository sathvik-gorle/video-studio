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
            self.assertEqual(spec["audio"], "ps2cutscene"); self.assertNotIn("music", spec)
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
        for bad in ["Catholic", "Mexican", "gay", "woman", "autistic", "Jewish", "Google", "Goldman", "God", "church choir", "praying", "", "x" * 60, "<script>"]:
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

    def test_title_content_rules(self):
        s = json.loads(json.dumps(metme.DEMOS["wharton"]))
        s["title"] = "The Red Bull Coma"
        self.assertEqual(metme.make_spec(s, 7)["title"], "You met me at a very Wharton time in my life")
        s["title"] = "The Infinite Loop"
        self.assertEqual(metme.make_spec(s, 7)["title"], "The Infinite Loop")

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


# ------------------------------------------------------------------------------------------ writer selection, repair, failures
def to_claude(script, x):
    """a DEMOS-style script as the Claude writer answers it (CLAUDE_SCHEMA: people as a list, places as pairs)"""
    s = json.loads(json.dumps(script))
    s["people"] = [dict(v, name=k) for k, v in s["people"].items()]
    for ln in s["lines"]:
        if isinstance(ln.get("places"), dict):
            ln["places"] = [{"who": k, "place": v} for k, v in ln["places"].items()]
    s.pop("closer", None)
    s["x"] = x
    return s


def one_set(script):
    """the same script with every cutaway moved into the home set"""
    s = json.loads(json.dumps(script))
    for ln in s["lines"]:
        for k in ("set", "cast", "time"):
            ln.pop(k, None)
        ln.pop("places", None)
        for a in ln.get("actions") or []:
            a.pop("to", None)
    return s


class FakeClaude:
    """stands in for anthropic.Anthropic (messages.create): answers in order, or raises"""

    def __init__(self, answers=(), raise_=None):
        self.answers, self.raise_, self.requests = list(answers), raise_, []
        self.messages = type("M", (), {"create": self.create})()

    def create(self, **kw):
        from types import SimpleNamespace as NS
        self.requests.append(kw)
        if self.raise_ is not None:
            raise self.raise_
        a = self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]
        return NS(content=[NS(type="text", text=json.dumps(a))], stop_reason="end_turn", model="claude-opus-5-5",
                  usage=NS(input_tokens=1000, output_tokens=500, cache_creation_input_tokens=0, cache_read_input_tokens=0))


class SeqLLM:
    """local backend that answers a sequence and, like llm.ask_json after its repairs, returns its best answer even if check fails"""

    def __init__(self, *objs):
        self.objs, self.calls = list(objs), []

    def ask_json(self, system, user, schema, role="strong", check=None, **kw):
        self.calls.append(user)
        return json.loads(json.dumps(self.objs.pop(0) if len(self.objs) > 1 else self.objs[0]))


def no_local():
    raise AssertionError("the local writer must not be built")


class Writer(unittest.TestCase):
    def setUp(self):
        from director import claude_writer as CW
        self.CW, self.logs = CW, []
        self.ledger = CW.Ledger(TMP / f"usage-{self._testMethodName}.json")
        self.good = json.loads(json.dumps(metme.DEMOS["wharton"]))

    def writer(self, client):
        return self.CW.ClaudeWriter(client=client, log=self.logs.append, ledger=self.ledger, prefs={}, budget_usd=40.0, run_token_cap=400_000)

    def test_quality_rules(self):
        self.assertEqual(metme.quality(self.good), [])
        probs = metme.quality(one_set(self.good))
        self.assertTrue(any("different sets" in p for p in probs), probs)
        s = json.loads(json.dumps(self.good))
        s["lines"][1]["actions"] = [{"who": "Derek", "do": "sit", "to": "table", "time": 0}]
        probs = metme.quality(s)
        self.assertTrue(any("line 2" in p and "no visible gag" in p for p in probs), probs)

    def test_claude_writer_used_and_retried(self):
        bad, good = to_claude(one_set(self.good), "consulting"), to_claude(self.good, "consulting")
        fc = FakeClaude([bad, good])
        out = metme.write_script("consulting", no_local, claude=self.writer(fc), log=self.logs.append)
        self.assertEqual(out["closer"], "You met me at a very consulting time in my life.")
        self.assertEqual(out["people"]["Derek"]["outfit"], "vest")                      # list -> dict
        self.assertEqual(out["lines"][1]["places"], {"Derek": "table", "Mara": "table"})  # pairs -> dict
        self.assertEqual(len(fc.requests), 2)
        self.assertIn("rejected", fc.requests[1]["messages"][0]["content"])
        self.assertIn("different sets", fc.requests[1]["messages"][0]["content"])
        self.assertEqual(fc.requests[0]["output_config"]["format"]["type"], "json_schema")
        metme.make_spec(out, 7)   # compiles
        # still bad after the retry: an error, never a silent bad script
        with self.assertRaises(ValueError):
            metme.write_script("consulting", no_local, claude=self.writer(FakeClaude([bad])), log=self.logs.append)

    def test_claude_unavailable_falls_back_to_local(self):
        good = dict(self.good, x="consulting", closer=metme.exact_closer("consulting"))
        llm = SeqLLM(good)
        out = metme.write_script("consulting", lambda: llm, claude=self.writer(FakeClaude(raise_=RuntimeError("down"))), log=self.logs.append)
        self.assertEqual(out["x"], "consulting")
        self.assertEqual(len(llm.calls), 1)
        notes = [m for m in self.logs if "Claude writer unavailable" in str(m)]
        self.assertEqual(len(notes), 1)
        self.assertIn("using local model", notes[0])

    def test_cmd_auto_writer_selection(self):
        class A:
            premise, topic, prompt, project, dry_run, llm, instructions, writer = "consulting", None, "", str(TMP / "pw"), True, None, "", None
        good = dict(self.good, x="consulting", closer=metme.exact_closer("consulting"))
        msgs = []
        # local asked for: no Claude, the local backend writes
        pd = metme.cmd_auto(A(), say=msgs.append, fail=lambda m: self.fail(m), llm_backend=lambda w: SeqLLM(good), writer="local")
        self.assertTrue((Path(pd) / "video.json").exists())
        self.assertFalse(any("Claude" in str(m) for m in msgs))
        # a Claude writer given: used, the local backend never built
        msgs.clear()
        pd = metme.cmd_auto(A(), say=msgs.append, fail=lambda m: self.fail(m), llm_backend=lambda w: no_local(),
                            claude=self.writer(FakeClaude([to_claude(self.good, "consulting")])))
        self.assertTrue(any("[met-me] script:" in str(m) for m in msgs))

    def test_local_retry_once(self):
        bad = dict(one_set(self.good), x="consulting", closer=metme.exact_closer("consulting"))
        good = dict(self.good, x="consulting", closer=metme.exact_closer("consulting"))
        llm = SeqLLM(bad, good)
        out = metme.write_script("consulting", llm, log=self.logs.append)
        self.assertEqual(metme.quality(out), [])
        self.assertEqual(len(llm.calls), 2)
        self.assertIn("rejected", llm.calls[1])
        self.assertTrue(any("retrying once" in str(m) for m in self.logs))
        # exactly one retry: a model that keeps failing quality is used with a warning (never a third call)
        llm = SeqLLM(bad)
        self.logs.clear()
        metme.write_script("consulting", llm, log=self.logs.append)
        self.assertEqual(len(llm.calls), 2)
        self.assertTrue(any("⚠" in str(m) for m in self.logs))


class Make(unittest.TestCase):
    def test_project_path(self):
        P = TMP / "projects"
        self.assertEqual(metme.project_path("2026-12-08-met-me-x", P), P / "2026-12-08-met-me-x")
        self.assertEqual(metme.project_path(str(TMP / "abs"), P), (TMP / "abs").resolve())
        self.assertEqual(metme.project_path("~/foo", P), (Path.home() / "foo").resolve())
        self.assertIsNone(metme.project_path(None, P))
        for bad in ("a/b", "-x", "x y", "x;rm"):
            self.assertIs(metme.project_path(bad, P), False, bad)

    def test_bare_project_name_goes_under_projects(self):
        class A:
            premise, topic, prompt, project, dry_run, llm, instructions = "pre-med", None, "", "2026-12-08-met-me-pre-med", True, None, ""
        P = TMP / "projects"
        pd = metme.cmd_auto(A(), say=lambda *a: None, fail=lambda m: self.fail(m), projects=P)
        self.assertEqual(Path(pd), P / "2026-12-08-met-me-pre-med")
        self.assertTrue((P / "2026-12-08-met-me-pre-med" / "video.json").exists())

    def test_act_and_cutaway_timing(self):
        self.assertEqual(metme._act({"do": "Point", "cue": "cup", "time": 1.0}, "Jo"), {"who": "Jo", "do": "point", "cue": "cup"})
        self.assertEqual(metme._act({"do": "nod", "time": 1.0}, "Jo")["time"], 1.0)
        acts = [{"who": "Jo", "do": "sit", "to": "table", "time": 0}, {"who": "Jo", "do": "type", "time": 0.3}]
        metme._time_cutaway(acts, "Jo", "model", 0)
        self.assertEqual(acts[0]["time"], 0)                                   # placement stays at the scene start
        self.assertEqual(acts[1].get("cue"), "model")                          # the gag moves into the cutaway
        self.assertNotIn("time", acts[1])
        acts = [{"who": "Jo", "do": "sit", "to": "table", "time": 0}]
        metme._time_cutaway(acts, "Jo", None, 1)
        self.assertEqual(acts[-1], {"who": "Jo", "do": metme.LIFE[1], "time": 0.6})   # a still subject gets a little life
        # every cutaway of the demos has a non-positional gesture of its subject
        for k, script in metme.DEMOS.items():
            me = script["me"]["name"]
            for sc in metme.make_spec(script, 7)["scenes"]:
                for sh in sc["visual"]["shots"]:
                    if sh["subject"] != me:
                        self.assertTrue(any(a["who"] == sh["subject"] and a["do"] not in metme.POSITIONAL for a in sc["visual"]["actions"]),
                                        (k, sc["say"]))

    def test_flagged_scenes_and_repair_order(self):
        d = TMP / "flag"
        (d / "qa").mkdir(parents=True, exist_ok=True)
        (d / "qa" / "layout_issues.txt").write_text(
            "motion: jerky or frozen in scene 3 — scene 3 shot 2 (medium): frozen for 1.6s\n"
            "framing: problems in scene 4 — scene 4 @00:12: camera inside geometry; scene 6 @00:20: no subject visible\n"
            "layout: something unrelated in scene 9\n")
        f = metme.flagged_scenes(d)
        self.assertEqual(sorted(f), [2, 3, 5])
        self.assertTrue(f[2][0].startswith("motion:") and "camera inside geometry" in f[3][0])
        spec = metme.make_spec(metme.DEMOS["wharton"], 7)
        i = next(j for j, sc in enumerate(spec["scenes"]) if sc["visual"].get("set") and j and sc["visual"]["shots"][-1]["shot"] in ("full", "medium"))
        sh = spec["scenes"][i]["visual"]["shots"][-1]
        side0, shot0 = sh.get("side"), sh["shot"]
        steps = [metme.repair_scene(spec, i, r) for r in range(4)]
        self.assertTrue(steps[0].startswith("side") and sh["side"] != side0)
        self.assertTrue(steps[1].startswith("angle"))
        self.assertEqual(steps[2], f"shot {shot0} -> {metme.STEP[shot0]}")
        self.assertIn("moved", steps[3])
        # the repaired spec still passes the engine's own safety pass
        self.assertEqual(len(V.secure_spec(json.loads(json.dumps(spec)))["scenes"]), len(spec["scenes"]))

    def test_make_failure_is_one_line(self):
        fake = TMP / "fakestudio"
        fake.write_text("#!/bin/sh\necho \"ERROR: kokoro voice missing\"\nexit 3\n")
        fake.chmod(0o755)
        old = metme.studio_cmd
        metme.studio_cmd = lambda: [str(fake)]
        try:
            class A:
                premise, topic, prompt, project, dry_run, llm, instructions = "pre-med", None, "", str(TMP / "pf"), False, None, ""
            msgs = []
            with self.assertRaises(SystemExit):
                metme.cmd_auto(A(), say=lambda *a: None, fail=lambda m: (msgs.append(m), (_ for _ in ()).throw(SystemExit(1))))
            self.assertEqual(len(msgs), 1)
            self.assertIn("studio tts failed (exit 3)", msgs[0])
            self.assertIn("kokoro voice missing", msgs[0])
            self.assertNotIn("\n", msgs[0])
        finally:
            metme.studio_cmd = old

    def test_gestures_without_a_sound_are_silent(self):
        import sfx
        for g in ("point", "shake_head", "facepalm", "nod", "shrug", "think"):
            self.assertEqual(sfx.map_world({"kind": "action", "name": g, "do": g}), "", g)
        self.assertEqual(sfx.map_world({"kind": "action", "name": "type", "do": "type"}), "typing")   # a gesture with a sound keeps it

    def test_ps2real_spec(self):
        for k, script in metme.DEMOS.items():
            spec = metme.make_spec(script, 7, look="ps2real")
            sc = spec["scenes"]
            self.assertEqual((sc[0]["visual"]["look"], sc[0]["visual"]["castStyle"]), ("ps2real", "ps2real"), k)
            self.assertEqual(spec["captionLook"], "cutscene")   # captions, band, sting unchanged
            self.assertEqual(spec["letterbox"], "4:5")
            self.assertEqual(spec["audio"], "ps2cutscene"); self.assertNotIn("music", spec)
            models = {}
            for s in sc:
                for c in s["visual"].get("cast") or []:
                    self.assertTrue(c.get("model"), (k, c["name"]))
                    self.assertEqual(models.setdefault(c["name"], c["model"]), c["model"], (k, c["name"]))   # one face per person
                    kind = s["visual"]["set"]["kind"]
                    if c.get("at"):
                        self.assertIn(c["at"], metme._places(kind), (k, kind, c))
            self.assertEqual(len(set(models.values())), len(models), (k, models))   # nobody shares a model
            self.assertEqual(json.loads(json.dumps(spec)), metme.make_spec(script, 7, look="ps2real"))
            self.assertEqual(len(V.secure_spec(json.loads(json.dumps(spec)))["scenes"]), len(sc))
        # wharton: the lodge home is the trading lodge; desk cutaways are over the shoulder or wide, with a typist; away sets stay
        spec = metme.make_spec(metme.DEMOS["wharton"], 7, look="ps2real")
        kinds = [s["visual"]["set"]["kind"] for s in spec["scenes"] if s["visual"].get("set")]
        self.assertEqual(kinds[0], "ps2_trading_lodge")
        self.assertIn("ski_slope", kinds)
        self.assertIn("golf_course", kinds)
        desk = 0
        seated = set()
        for s in spec["scenes"]:
            acts = s["visual"].get("actions") or []
            if s["visual"].get("set"):
                seated = set()
            seated |= {a["who"] for a in acts if a["do"] == "sit" and a.get("to") == "desks"}
            cut = s["visual"]["shots"][-1]
            if cut["subject"] in seated:
                desk += 1
                self.assertIn(cut["shot"], ("over_shoulder", "wide"))
                self.assertTrue(any(a["who"] == cut["subject"] and a["do"] == "type" for a in acts))
        self.assertGreaterEqual(desk, 1)
        # a non-finance premise keeps its cutscene home set
        spec = metme.make_spec(metme.DEMOS["finals"], 7, look="ps2real")
        self.assertEqual(spec["scenes"][0]["visual"]["set"]["kind"], "coffee_house")
        # a finance X with a non-lodge home moves to the lodge, places mapped
        s = json.loads(json.dumps(metme.DEMOS["premed"]))
        s.update(x="consulting", closer="You met me at a very consulting time in my life.")
        spec = metme.make_spec(s, 7, look="ps2real")
        self.assertEqual(spec["scenes"][0]["visual"]["set"]["kind"], "ps2_trading_lodge")
        self.assertEqual(spec["scenes"][0]["visual"]["cast"][0]["at"], "speaker spot")

    def test_ps2real_models_distinct(self):
        ppl = [(f"P{i}", {"outfit": o, "sex": "f" if i % 3 == 0 else "m"}) for i, o in enumerate(metme.OUTFITS)]
        got = metme.ps2_models(ppl, 3)
        self.assertEqual(len(set(got.values())), len(metme._ps2_avatars()))   # every avatar used before any repeats
        self.assertEqual(metme.ps2_models([("A", {"outfit": "suit"}), ("B", {"outfit": "suit"})], 1)["A"],
                         metme.ps2_models([("A", {"outfit": "suit"}), ("B", {"outfit": "suit"})], 1)["A"])
        self.assertNotEqual(*metme.ps2_models([("A", {"outfit": "suit"}), ("B", {"outfit": "suit"})], 1).values())

    def test_ps2real_fallback(self):
        # STUDIO_HOME points at an empty temp home here: no packs, so the cutscene look, said once
        why = metme.ps2_status()
        self.assertIn("not built", why)
        spec = metme.make_spec(metme.DEMOS["wharton"], 7)
        self.assertEqual(spec["scenes"][0]["visual"]["look"], "cinematic")
        self.assertFalse(any("model" in c for s in spec["scenes"] for c in s["visual"].get("cast") or []))
        line = metme.look_line(why)
        self.assertIn("falling back to the cutscene look", line)
        self.assertNotIn("\n", line)
        # a script naming the ps2 sets still renders without the packs (their cutscene stand-ins)
        s = json.loads(json.dumps(metme.DEMOS["wharton"]))
        s["home"]["set"] = "ps2_trading_lodge"
        s["lines"][1]["places"] = {"Derek": "desks", "Mara": "desks"}
        s["lines"][1]["actions"] = [{"who": "Derek", "do": "sit", "to": "desks", "time": 0}, {"who": "Derek", "do": "type", "time": .3}]
        spec = metme.make_spec(s, 7)
        v = spec["scenes"][1]["visual"]
        self.assertEqual(v["set"]["kind"], "mountain_house")
        self.assertEqual({c["name"]: c.get("at") for c in v["cast"]}["Derek"], "table")
        self.assertEqual(v["actions"][0]["to"], "table")
        msgs = []

        class A:
            premise, topic, prompt, project, dry_run, llm, instructions = "wharton", None, "", str(TMP / "pfb"), True, None, ""
        metme.cmd_auto(A(), say=msgs.append, fail=lambda m: self.fail(m))
        self.assertEqual(sum("falling back to the cutscene look" in m for m in msgs), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
