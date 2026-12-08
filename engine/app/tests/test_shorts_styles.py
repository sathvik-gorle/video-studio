"""Shorts Factory: validation of the duo / inkstory / mathshort options and the new endpoints (token, Host/Origin, JSON
content type, allowlisted argv). Runs against a temporary STUDIO_HOME:
    ~/VideoStudio/.venv/bin/python engine/app/tests/test_shorts_styles.py
"""
import http.client, json, os, socket, sys, tempfile, threading, unittest
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="studio-sstyles-"))
os.environ["STUDIO_HOME"] = str(TMP / "home")
ENGINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ENGINE))

from app import core, samples, server, shorts  # noqa: E402

CAPS = {"installed": True, "count": True, "premise": True, "topic": True, "format": True, "host": True, "music": True, "premise_auto": True,
        "series": True, "style": True, "look": True, "cast": True, "seconds": True, "fast": "--fast", "llm": True, "instructions": True,
        "project": True, "voice": True, "speed": True, "stages": []}
shorts.caps = lambda: dict(CAPS)
(core.HOME / "series").mkdir(parents=True, exist_ok=True)


def plan(**d):
    return shorts.plan(d, dry=True)


class Validation(unittest.TestCase):
    def test_styles_listed_with_samples(self):
        ids = {s["id"]: s for s in shorts.styles() if s["family"] == "studio"}
        self.assertEqual(set(ids), {"duo", "inkstory", "mathshort"})
        for s in ids.values():
            self.assertIn("sample", s, s["id"])
            spec = samples.style_spec(s)
            self.assertTrue(spec["scenes"])
            self.assertNotIn("allowScripts", json.dumps(spec))
        self.assertTrue(ids["duo"]["formats"] and ids["duo"]["hosts"] and ids["duo"]["sidekicks"])

    def test_duo_argv(self):
        p = plan(style="duo", count=3, surprise=True, format="eli5", host="Maya", sidekick="Bolt", seconds=65, music="calm")
        a = p["argvs"][0]
        self.assertEqual(p["mode"], "engine")
        for x in ("--style", "duo", "--count", "3", "--topic", "auto", "--format", "eli5", "--host", "Maya", "--sidekick", "Bolt", "--seconds", "65", "--music", "calm"):
            self.assertIn(x, a)

    def test_topics_are_single_args_never_flags(self):
        p = plan(style="inkstory", count=1, premises=["--allow-scripts", "-rf; rm -rf ~", "trust me"])
        a = p["argvs"][0]
        self.assertNotIn("--allow-scripts", a)
        self.assertNotIn("trust", [x for x in a if not x.startswith(" ") and x != "trust me"])
        self.assertTrue(all(not t.startswith("-") for k, t in enumerate(a) if k and a[k - 1] == "--topic"))
        self.assertEqual(p["count"], 3)  # one short per topic

    def test_rejections(self):
        bad = [dict(style="duo", host="af_bella"), dict(style="duo", sidekick="Bolt; rm"), dict(style="duo", host="Maya", sidekick="Maya"),
               dict(style="duo", format="--allow-scripts"), dict(style="duo", format="unknown_fmt"), dict(style="inkstory", format="eli5"),
               dict(style="mathshort", host="Maya"), dict(style="mathshort", math_topics=["../../etc/passwd"]),
               dict(style="mathshort", math_topics=["not_a_topic"]), dict(style="mathshort", math_topics="binary_search"),
               dict(style="duo", premises=["x" * 301]), dict(style="duo", premises=["t"] * 12), dict(style="duo", count=-1),
               dict(style="duo", count=99), dict(style="duo", seconds=5), dict(style="duo", seconds="a lot"), dict(style="duo", series="../x"),
               dict(style="inkstory", voice="--voice"), dict(style="duo", music="calm; rm"), dict(style="duo", director="shell"),
               dict(style="mathshort", math_topics=["binary_search"] * 11)]
        for d in bad:
            with self.assertRaises(shorts.Bad, msg=str(d)):
                plan(**d)

    def test_mathshort_ids(self):
        cat = shorts.math_topics()
        if not cat["available"]:
            self.skipTest("mathshort not ready")
        ids = [t["id"] for t in cat["topics"]][:3]
        p = plan(style="mathshort", math_topics=ids)
        self.assertEqual(p["count"], 3)
        self.assertNotIn("--llm", p["argvs"][0])
        self.assertEqual([p["argvs"][0][k + 1] for k, x in enumerate(p["argvs"][0]) if x == "--topic"], ids)
        self.assertEqual(len(cat["next"]), len(cat["topics"]))


def _free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


class Retired(unittest.TestCase):
    """Styles retired for quality (2D stick figures, the generic slide presets, the old 3D presets): never listed or
    offered; a request for one gets a clear message that names its replacement."""
    GONE = {"stick-skit": "inkstory", "stick-action": "inkstory", "stick-scenario": "inkstory", "pov-skit": "inkstory",
            "in-my-x-deadpan": "inkstory",
            "explain-45": "mathshort", "guess-reveal": "mathshort", "number-hurts": "mathshort", "algo-race": "mathshort",
            "visual-proof": "mathshort", "myth-fact": "duo", "paper-in-60": "duo", "two-voice": "duo", "map-history": "inkstory",
            "rule-town-3d": "town-rule-story", "object-faces": "toy-storytime", "diorama-loop": "cozy-diorama-loop",
            "day-in-life-parody": "ps2-day-in-the-life", "rhythm-loop": "cozy-diorama-loop", "ranking-gag": "lowpoly-ranking",
            "text-story": "met-me"}

    def test_not_listed(self):
        ids = {s["id"] for s in shorts.styles()}
        self.assertFalse(ids & set(self.GONE), ids & set(self.GONE))
        self.assertFalse({s["id"] for s in core.styles()["short"]} & set(self.GONE))
        self.assertNotIn("rig2d", {t["type"] for t in core.catalog()["visual_types"]})
        self.assertEqual({k: v["replaced_by"] for k, v in core.retired_styles().items()}, self.GONE)
        for rep in set(self.GONE.values()):
            self.assertIn(rep, ids, f"replacement {rep} must be a listed style")

    def test_kept_styles(self):
        st = shorts.styles()
        ids = {s["id"] for s in st}
        self.assertTrue({"duo", "inkstory", "mathshort", "met-me", "ps2-cutscene"} <= ids)
        self.assertEqual(sum(1 for s in st if s["family"] == "lowpoly"), 16)
        self.assertFalse([s for s in st if s["family"] == "educational"], "no generic educational preset is left")

    def test_factory_rejects_with_reason(self):
        for sid, rep in self.GONE.items():
            with self.assertRaises(shorts.Bad, msg=sid) as cm:
                plan(style=sid, premise="my roommate labels every shelf")
            self.assertIn("retired style", str(cm.exception))
            self.assertIn(f"Try the {rep} style", str(cm.exception))

    def test_new_video_form(self):
        for sid in ("stick-skit", "explain-45", "rule-town-3d"):
            with self.assertRaises(server.HTTPError) as cm:
                server.build_auto({"mode": "short", "style": sid, "prompt": "my roommate labels every shelf"})
            self.assertIn("retired style", str(cm.exception))

    def test_auto_cli_names_replacement(self):
        sys.path.insert(0, str(ENGINE / "ext"))
        import auto
        self.assertEqual({k: v[0] for k, v in auto.retired_styles().items()}, self.GONE)


class TextStory(unittest.TestCase):
    """text-story is retired from the offering (met-me replaces it); auto.chat_only stays for old projects: one full-screen
    chat, no title/outro cards, no empty chat frame."""

    def test_chat_only(self):
        sys.path.insert(0, str(ENGINE / "ext"))
        import auto
        chat = lambda msgs, **kw: {"type": "chat", "contact": kw.get("contact", "Boss"), "messages": msgs, "frame": True}
        spec = {"chapters": [{"title": "a", "scenes": [
            {"say": "Title card.", "visual": {"type": "title", "text": "OOPS"}},
            {"say": "I meant the group chat.", "visual": chat([{"from": "me", "text": "he is SO boring", "cue": "meant"}, {"from": "Boss", "typing": 2}])},
            {"say": "Then it got worse.", "pause": 0.6, "visual": {"type": "statement", "text": "worse"}}]},
            {"title": "b", "scenes": [
            {"say": "Typing...", "visual": chat([{"from": "them", "text": "My office. Now.", "zoom": True}], contact="Someone else")},
            {"say": "Bye.", "visual": {"type": "outro", "text": "follow"}}]}]}
        out, rep = auto.chat_only(spec)
        scenes = [s for c in out["chapters"] for s in c["scenes"]]
        self.assertEqual(len(out["chapters"]), 1)
        self.assertEqual([s["visual"]["type"] for s in scenes], ["chat", "chat"])
        self.assertTrue(all(s["visual"]["frame"] is False for s in scenes))
        self.assertTrue(all(s["visual"]["contact"] == "Boss" for s in scenes))
        a, b = (s["visual"]["messages"] for s in scenes)
        self.assertEqual(a[0]["at"], 0)
        self.assertNotIn("cue", a[0])
        self.assertEqual(b[0]["text"], "he is SO boring")
        self.assertEqual(b[0]["at"], -1)  # the earlier message is already on screen: never an empty chat
        self.assertTrue(all(m.get("text") for m in a + b), "a text-less typing message must not become an empty bubble")
        self.assertEqual(b[1].get("pause"), 2.0)  # ...it becomes a pause before the next message
        self.assertNotIn("zoom", b[1])  # the punch-in zoom crops a full-bleed screen
        again, _ = auto.chat_only(json.loads(json.dumps(out)))  # a resumed run folds again: same result
        self.assertEqual(again, out)
        self.assertTrue(scenes[1]["visual"].get("continue"))
        self.assertIn("Title card.", scenes[0]["say"])
        self.assertIn("Then it got worse.", scenes[0]["say"])
        self.assertIn("Bye.", scenes[1]["say"])
        self.assertEqual(scenes[0]["pause"], 0.6)
        self.assertIn("5 scenes -> 2 chat scenes", rep)

    def test_no_chat_fails(self):
        sys.path.insert(0, str(ENGINE / "ext"))
        import auto
        out, rep = auto.chat_only({"scenes": [{"say": "x", "visual": {"type": "title"}},
                                              {"say": "y", "visual": {"type": "chat", "messages": [{"from": "Boss", "typing": 2}]}}]})
        self.assertIsNone(out)

    def test_retired_from_offering(self):
        st = {s["id"]: s for s in shorts.styles()}
        self.assertNotIn("text-story", st)
        self.assertEqual(core.retired_styles()["text-story"]["replaced_by"], "met-me")


class HTTP(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.port = _free_port()
        cls.httpd = server.Server(("127.0.0.1", cls.port), server.Handler)
        server.Handler.app = server.App(cls.port)
        cls.token = server.Handler.app.token
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()

    def req(self, method, path, body=None, headers=None, token=True, ctype="application/json"):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=90)
        hd = {"Host": f"127.0.0.1:{self.port}"}
        if token:
            hd["X-Studio-Token"] = self.token
        if body is not None:
            hd["Content-Type"] = ctype
        hd.update(headers or {})
        c.request(method, path, body=json.dumps(body) if isinstance(body, (dict, list)) else body, headers=hd)
        r = c.getresponse()
        data = r.read()
        c.close()
        return r.status, data

    def test_topics_endpoint(self):
        st, data = self.req("GET", "/api/shorts/topics?style=mathshort", token=False)
        self.assertEqual(st, 200)
        d = json.loads(data)
        self.assertIn("topics", d)
        self.assertEqual(self.req("GET", "/api/shorts/topics?style=duo")[0], 400)
        self.assertEqual(self.req("GET", "/api/shorts/topics?style=mathshort&series=..%2F..%2Fx")[0], 400)
        self.assertEqual(self.req("GET", "/api/shorts/topics?style=mathshort", headers={"Host": "evil.example"}, token=False)[0], 403)
        self.assertEqual(self.req("GET", "/api/shorts/topics?style=mathshort", headers={"Sec-Fetch-Site": "cross-site"}, token=False)[0], 403)

    def test_plan_and_batch_guards(self):
        body = {"style": "duo", "count": 2, "surprise": True, "format": "eli5"}
        st, data = self.req("POST", "/api/shorts/plan", body)
        self.assertEqual(st, 200)
        self.assertIn("--format eli5", json.loads(data)["commands"][0])
        self.assertEqual(self.req("POST", "/api/shorts/plan", body, token=False)[0], 403)
        self.assertEqual(self.req("POST", "/api/shorts/batch", body, headers={"X-Studio-Token": "nope"})[0], 403)
        self.assertEqual(self.req("POST", "/api/shorts/batch", body, headers={"Origin": "http://evil.example"})[0], 403)
        self.assertEqual(self.req("POST", "/api/shorts/plan", "style=duo", ctype="text/plain")[0], 415)
        st, data = self.req("POST", "/api/shorts/plan", {"style": "duo", "host": "<script>"})
        self.assertEqual(st, 200)
        self.assertIn("names are one capitalised word", json.loads(data)["error"])

    def test_preview_for_new_styles(self):
        for sid in ("duo", "inkstory", "mathshort"):
            st, data = self.req("GET", f"/api/shorts/preview?style={sid}&render=0", token=False)
            self.assertEqual(st, 200, sid)
            self.assertIn(json.loads(data)["status"], ("missing", "ready", "queued", "rendering", "error"))
        self.assertEqual(self.req("GET", "/api/shorts/preview?style=..%2Fx")[0], 400)


if __name__ == "__main__":
    unittest.main(verbosity=2)
