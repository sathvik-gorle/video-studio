"""Content Studio security tests: the publish/release allowlist, edit validation and the HTTP guards.

Runs against a temporary STUDIO_HOME (a fake finished project), so nothing real is touched:
    ~/VideoStudio/.venv/bin/python -m pytest engine/app/tests/test_content_studio.py -q
or  ~/VideoStudio/.venv/bin/python engine/app/tests/test_content_studio.py
"""
import http.client, json, os, socket, sys, tempfile, threading, unittest
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="studio-ctab-"))
os.environ["STUDIO_HOME"] = str(TMP / "home")
ENGINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ENGINE))

from app import content, core, runner, server  # noqa: E402

PD = core.PROJECTS / "demo-short"
(PD / "out").mkdir(parents=True, exist_ok=True)
(PD / "out" / "Demo.mp4").write_bytes(b"\0" * 64)
(PD / "qa").mkdir(exist_ok=True)
(PD / "qa" / "final_01.jpg").write_bytes(b"\xff\xd8\xff")
(PD / "video.json").write_text(json.dumps({"title": "Demo", "format": "vertical", "scenes": []}))
(TMP / "outside.png").write_bytes(b"x")

REFUSED = [["publish", "connect", "youtube"], ["publish", "connect", "youtube", "--client-file", "/tmp/x.json"],
           ["publish", "unattended", "on"], ["publish", "unattended", "off"], ["publish", "run"], ["publish", "run", "--limit", "1"],
           ["publish", "run", "--dry-run", "--force"], ["publish", "run", "--limit", "1", "--dry-run"],
           ["publish", "queue", "add", "p", "--privacy", "public"], ["publish", "frobnicate"], ["publish"],
           ["release", "stats", "pull"], ["release", "stats", "pull", "--json"], ["release", "publish"], ["release"]]
ALLOWED = [["publish", "run", "--dry-run"], ["publish", "run", "--dry-run", "--limit", "2"], ["publish", "status"],
           ["publish", "queue", "list", "--json"], ["publish", "queue", "add", "p", "--platforms", "youtube", "--when", "next-slot"],
           ["publish", "queue", "remove", "abc123"], ["publish", "queue", "retry", "abc123"], ["publish", "queue", "done", "abc123"],
           ["publish", "meta", "p", "--json"], ["publish", "pack", "p"], ["release", "prepare", "p", "--json"],
           ["release", "check", "p", "--json"], ["release", "stats", "report", "--json"], ["release", "stats", "import", "f", "--json"],
           ["publish", "-h"], ["release", "-h"], ["make", "p"]]


class Allowlist(unittest.TestCase):
    def test_refused_in_core(self):
        for a in REFUSED:
            with self.assertRaises(core.Refused, msg=a):
                core.studio_argv(*a)

    def test_allowed_in_core(self):
        for a in ALLOWED:
            core.studio_argv(*a)

    def test_refused_in_runner(self):
        for a in REFUSED:
            if a[0] == "publish" and len(a) > 1 and a[1] in ("connect", "unattended", "run") or "--privacy" in a:
                argv = ["/py", "/x/engine/studio.py", *a]
                self.assertFalse(runner._ok(argv), a)
        self.assertTrue(runner._ok(["/py", "/x/engine/studio.py", "publish", "run", "--dry-run"]))

    def test_ops_refuse_before_queueing(self):
        ops = content.Ops()
        with self.assertRaises(core.Refused):
            ops.start("queue", "x", [("bad", ["publish", "connect", "youtube"], 10, None)])
        self.assertEqual(ops.ops, {})

    def test_plan_steps_never_builds_forbidden(self):
        with self.assertRaises(content.Bad):
            content.plan_steps("queue", ["demo-short"], ["youtube"], when="--privacy")
        with self.assertRaises(content.Bad):
            content.plan_steps("connect", ["demo-short"], ["youtube"])
        steps = content.plan_steps("queue", ["demo-short"], ["youtube", "tiktok"], when="next-slot")
        self.assertEqual(steps[0][1], ["publish", "queue", "add", "demo-short", "--platforms", "youtube,tiktok", "--when", "next-slot"])

    def test_publish_runs_as_agent(self):
        self.assertEqual(content._env("publish").get("STUDIO_AGENT"), "1")

    def test_prefs_never_take_publish_keys(self):
        core.save_prefs({"publish": {"unattended": True, "default_privacy": "public"}, "defaults": {"theme": "paper"}})
        self.assertNotIn("publish", core.read_json(core.PREFS, {}))


class Edits(unittest.TestCase):
    def test_caps_and_validation(self):
        v, capped = content.validate_edit(PD, "x", "caption", "a" * 400)
        self.assertEqual(len(v), 280); self.assertTrue(capped)
        v, capped = content.validate_edit(PD, "tiktok", "caption", "\U0001F600" * 1200)   # 2 UTF-16 units each
        self.assertLessEqual(content.utf16_len(v), 2200); self.assertTrue(capped)
        with self.assertRaises(content.Bad):
            content.validate_edit(PD, "youtube", "title", "<script>")
        with self.assertRaises(content.Bad):
            content.validate_edit(PD, "tiktok", "title", "no titles on tiktok")
        with self.assertRaises(content.Bad):
            content.validate_edit(PD, "myspace", "caption", "x")
        with self.assertRaises(content.Bad):
            content.validate_edit(PD, "instagram", "hashtags", ["ok", "<b>"])
        for bad in ("../../outside.png", "/etc/passwd", "video.json", "qa/nope.jpg"):
            with self.assertRaises(content.Bad, msg=bad):
                content.validate_edit(PD, "youtube", "cover", bad)
        self.assertEqual(content.validate_edit(PD, "youtube", "cover", "qa/final_01.jpg")[0], "qa/final_01.jpg")
        tags, capped = content.validate_edit(PD, "youtube", "hashtags", ["t%03d" % i for i in range(200)])
        self.assertLessEqual(len(",".join(tags)), 500); self.assertTrue(capped)

    def test_saved_in_release_folder(self):
        r = content.save_edit(PD, "instagram", "caption", "hello\x00 world\x07")
        self.assertEqual(r["value"], "hello world")
        self.assertEqual(content.read_edits(PD)["platforms"]["instagram"]["caption"], "hello world")


def _free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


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
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=60)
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

    def test_guards(self):
        self.assertEqual(self.req("POST", "/api/release/dry-run", {}, token=False)[0], 403)
        self.assertEqual(self.req("POST", "/api/release/dry-run", {}, headers={"X-Studio-Token": "nope"})[0], 403)
        self.assertEqual(self.req("GET", "/api/release/board", headers={"Host": "evil.example:80"}, token=False)[0], 403)
        self.assertEqual(self.req("POST", "/api/release/p/demo-short/edit", {"platform": "x", "field": "caption", "value": "x"},
                                  headers={"Origin": "http://evil.example"})[0], 403)
        self.assertEqual(self.req("GET", "/api/release/board", headers={"Sec-Fetch-Site": "cross-site"}, token=False)[0], 403)
        self.assertEqual(self.req("POST", "/api/release/p/demo-short/edit", "platform=x", ctype="text/plain")[0], 415)

    def test_names(self):
        self.assertEqual(self.req("GET", "/api/release/p/..%2F..%2Fetc")[0], 404)   # never matches a route
        self.assertEqual(self.req("GET", "/api/release/p/%3Bbad")[0], 400)
        self.assertEqual(self.req("GET", "/api/release/p/..")[0], 400)
        self.assertEqual(self.req("GET", "/api/release/p/no-such-project")[0], 404)
        self.assertEqual(self.req("POST", "/api/release/p/bad%20name%3B/edit", {"platform": "x", "field": "caption", "value": "x"})[0], 400)
        self.assertEqual(self.req("POST", "/api/release/queue", {"projects": ["../x"], "platforms": ["youtube"]})[0], 400)
        self.assertEqual(self.req("POST", "/api/release/queue/ZZZ/remove", {})[0], 404)
        self.assertEqual(self.req("POST", "/api/release/p/demo-short/edit", {"platform": "x", "field": "cover", "value": "../../outside.png"})[0], 400)

    def test_forbidden_publish_never_reachable(self):
        for path in ("/api/release/connect", "/api/release/unattended", "/api/release/run", "/api/release/queue/abcdef12/connect",
                     "/api/release/publish/connect"):
            self.assertEqual(self.req("POST", path, {})[0], 404, path)
        st, data = self.req("POST", "/api/release/queue", {"projects": ["demo-short"], "platforms": ["youtube"], "when": "--privacy public"})
        self.assertEqual(st, 400)

    def test_edit_roundtrip(self):
        st, data = self.req("POST", "/api/release/p/demo-short/edit", {"platform": "x", "field": "caption", "value": "y" * 500})
        self.assertEqual(st, 200)
        d = json.loads(data)
        self.assertTrue(d["capped"]); self.assertEqual(len(d["value"]), 280)


if __name__ == "__main__":
    unittest.main(verbosity=2)
