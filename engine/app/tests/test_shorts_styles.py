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
    """rig2d (2D stick-figure skits) is retired: never listed or offered; a request for it gets a clear message."""
    GONE = ("stick-skit", "stick-action", "stick-scenario", "pov-skit", "in-my-x-deadpan")

    def test_not_listed(self):
        ids = {s["id"] for s in shorts.styles()}
        self.assertFalse(ids & set(self.GONE), ids & set(self.GONE))
        self.assertFalse({s["id"] for s in core.styles()["short"]} & set(self.GONE))
        self.assertNotIn("rig2d", {t["type"] for t in core.catalog()["visual_types"]})
        self.assertEqual(set(core.retired_styles()), set(self.GONE))

    def test_factory_rejects_with_reason(self):
        for sid in self.GONE:
            with self.assertRaises(shorts.Bad) as cm:
                plan(style=sid, premise="my roommate labels every shelf")
            self.assertIn("retired style", str(cm.exception))
            self.assertIn("inkstory", str(cm.exception))

    def test_new_video_form(self):
        with self.assertRaises(server.HTTPError) as cm:
            server.build_auto({"mode": "short", "style": "stick-skit", "prompt": "my roommate labels every shelf"})
        self.assertIn("retired style", str(cm.exception))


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
