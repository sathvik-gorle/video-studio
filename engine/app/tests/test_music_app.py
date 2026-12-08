"""Music page back end: library state, per-style defaults in prefs.json, the Shorts form's music choice
(form > saved default > auto), the `studio music set` argv, and the preview endpoint's path safety.
Temp STUDIO_HOME and a temp library with one generated tone; no model, no render:
    ~/VideoStudio/.venv/bin/python engine/app/tests/test_music_app.py
"""
import http.client, json, os, socket, subprocess, sys, tempfile, threading, unittest
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="studio-musicapp-"))
os.environ["STUDIO_HOME"] = str(TMP / "home")
os.environ["STUDIO_MUSIC_LIB"] = str(TMP / "home" / "assets" / "music")
ENGINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ENGINE))

from app import core, music, server, shorts  # noqa: E402

LIB = Path(os.environ["STUDIO_MUSIC_LIB"])
(LIB / "cutscene").mkdir(parents=True, exist_ok=True)
subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "sine=f=220:d=4", str(LIB / "cutscene" / "cs-ok.flac")], check=True)
(LIB / "manifest.json").write_text(json.dumps({"version": 1, "tracks": [
    {"id": "cs-ok", "source": "synth", "seed": 1, "mood": "cutscene", "file": "cutscene/cs-ok.flac", "duration": 4.0, "accepted": True},
    {"id": "cs-bad", "source": "cc0", "title": "B", "author": "a", "mood": "cutscene", "file": "cutscene/cs-ok.flac", "duration": 4.0,
     "accepted": False, "rejected_because": ["too close"]},
    {"id": "mx-escape", "source": "synth", "mood": "maxim", "file": "../../secret.m4a", "duration": 4.0, "accepted": True}]}))
(TMP / "home" / "secret.m4a").write_bytes(b"not for you")
(core.HOME / "series").mkdir(parents=True, exist_ok=True)

CAPS = {"installed": True, "count": True, "premise": True, "topic": True, "format": True, "host": True, "music": True, "music_track": True,
        "premise_auto": True, "series": True, "style": True, "look": True, "cast": True, "seconds": True, "fast": "--fast", "llm": True,
        "instructions": True, "project": True, "voice": True, "speed": True, "stages": []}
shorts.caps = lambda: dict(CAPS)


def argv_of(**d):
    return shorts.plan(d, dry=True)["argvs"][0]


def flag(a, f):
    return a[a.index(f) + 1] if f in a else None


class State(unittest.TestCase):
    def setUp(self):
        core.save_prefs({"music": {"default": {"met-me": None, "maxim": None}}})

    def test_state(self):
        s = music.state()
        self.assertTrue(s["available"])
        self.assertEqual([m["id"] for m in s["moods"]], ["cutscene", "maxim", "hustle-slowed"])
        cut = s["moods"][0]["tracks"]
        self.assertEqual([t["id"] for t in cut], ["cs-ok", "cs-bad"])
        self.assertEqual((cut[0]["title"], cut[0]["kind"]), ("Studio dreamwave #1", "synth"))
        self.assertEqual(s["defaults"], {"met-me": "auto", "maxim": "auto"})

    def test_set_default(self):
        self.assertEqual(music.set_default("met-me", "cs-ok")["met-me"], "cs-ok")
        self.assertEqual(core.load_prefs()["music"]["default"]["met-me"], "cs-ok")
        self.assertEqual(music.set_default("maxim", "none")["maxim"], "none")
        self.assertEqual(music.set_default("met-me", None)["met-me"], "auto")
        self.assertNotIn("met-me", core.load_prefs()["music"]["default"])
        for style, track in (("duo", "cs-ok"), ("met-me", "cs-bad"), ("met-me", "nope"), ("met-me", "../x")):
            with self.assertRaises(ValueError, msg=(style, track)):
                music.set_default(style, track)

    def test_set_args(self):
        self.assertEqual(music.set_args("p", {"track": "cs-ok"}), ["music", "set", "p", "--track", "cs-ok"])
        self.assertEqual(music.set_args("p", {"track": "auto"}), ["music", "set", "p", "--track", "auto"])
        self.assertEqual(music.set_args("p", {"none": True}), ["music", "set", "p", "--none"])
        self.assertEqual(music.set_args("p", {"mood": "calm"}), ["music", "set", "p", "--mood", "calm"])
        for d in ({}, {"track": "cs-ok", "none": True}, {"track": "--allow-scripts"}, {"track": "cs-bad"}, {"mood": "calm; rm"},
                  {"mood": "jazz"}, {"none": "yes"}):
            with self.assertRaises(ValueError, msg=d):
                music.set_args("p", d)


class ShortsForm(unittest.TestCase):
    """met-me / ps2-cutscene: form choice > prefs default > auto (no flag)."""

    def tearDown(self):
        core.save_prefs({"music": {"default": {"met-me": None, "maxim": None}}})

    def test_precedence(self):
        base = dict(style="met-me", premises=["Wharton"])
        self.assertIsNone(flag(argv_of(**base), "--music-track"))                        # auto: the engine picks
        core.save_prefs({"music": {"default": {"met-me": "cs-ok"}}})
        self.assertEqual(flag(argv_of(**base), "--music-track"), "cs-ok")                # saved default
        self.assertEqual(flag(argv_of(**base, music_track="none"), "--music-track"), "none")   # the form wins
        self.assertEqual(flag(argv_of(**base, music_track="auto"), "--music-track"), "auto")
        core.save_prefs({"music": {"default": {"met-me": "cs-bad"}}})
        self.assertIsNone(flag(argv_of(**base), "--music-track"))                        # stale default -> auto

    def test_rejections(self):
        for d in (dict(style="met-me", premises=["x"], music_track="cs-bad"), dict(style="met-me", premises=["x"], music_track="--allow-scripts"),
                  dict(style="duo", music_track="cs-ok")):
            with self.assertRaises(shorts.Bad, msg=d):
                argv_of(**d)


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

    def req(self, method, path, body=None, token=True):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=60)
        hd = {"Host": f"127.0.0.1:{self.port}"}
        if token:
            hd["X-Studio-Token"] = self.token
        if body is not None:
            hd["Content-Type"] = "application/json"
        c.request(method, path, body=json.dumps(body) if body is not None else None, headers=hd)
        r = c.getresponse()
        data = r.read()
        ctype = r.getheader("Content-Type")
        c.close()
        return r.status, data, ctype

    def test_state_endpoint(self):
        st, data, _ = self.req("GET", "/api/music", token=False)
        self.assertEqual(st, 200)
        self.assertEqual(json.loads(data)["moods"][0]["tracks"][0]["id"], "cs-ok")

    def test_preview_serves_only_library_audio(self):
        st, data, ctype = self.req("GET", "/api/music/preview/cs-ok", token=False)
        self.assertEqual((st, ctype), (200, "audio/mp4"))
        self.assertGreater(len(data), 100)
        for bad in ("..%2F..%2Fsecret", "%2E%2E", "..", "manifest.json", "nope", "mx-escape", "cs-ok%2F..%2F..%2Fsecret",
                    "CS-OK", "-x"):
            st, data, _ = self.req("GET", f"/api/music/preview/{bad}", token=False)
            self.assertIn(st, (400, 404), bad)
            self.assertNotIn(b"not for you", data)
        st, _, _ = self.req("GET", "/api/music/preview/a/b", token=False)
        self.assertIn(st, (400, 404))

    def test_default_endpoint(self):
        self.assertEqual(self.req("POST", "/api/music/default", {"style": "met-me", "track": "cs-ok"}, token=False)[0], 403)
        st, data, _ = self.req("POST", "/api/music/default", {"style": "met-me", "track": "cs-ok"})
        self.assertEqual((st, json.loads(data)["defaults"]["met-me"]), (200, "cs-ok"))
        self.assertEqual(self.req("POST", "/api/music/default", {"style": "met-me", "track": "cs-bad"})[0], 400)
        self.assertEqual(self.req("POST", "/api/music/default", {"style": "met-me", "track": None})[0], 200)
        # prefs posts can't smuggle a music default past validation
        self.req("POST", "/api/prefs", {"music": {"default": {"met-me": "../../x"}}})
        self.assertNotEqual(MCdefault(), "../../x")

    def test_project_music_guards(self):
        pd = core.PROJECTS / "zz-test-music"
        pd.mkdir(parents=True, exist_ok=True)
        (pd / "video.json").write_text(json.dumps({"title": "t", "scenes": []}))
        self.assertEqual(self.req("POST", "/api/projects/zz-test-music/music", {"track": "cs-ok"})[0], 409)  # no render yet
        (pd / "render").mkdir(exist_ok=True)
        (pd / "render" / "video.mp4").write_bytes(b"x")
        self.assertEqual(self.req("POST", "/api/projects/zz-test-music/music", {"track": "--allow-scripts"})[0], 400)
        self.assertEqual(self.req("POST", "/api/projects/zz-test-music/music", {})[0], 400)
        self.assertIn(self.req("POST", "/api/projects/..%2F..%2Fetc/music", {"track": "cs-ok"})[0], (400, 404))


def MCdefault():
    return ((core.load_prefs().get("music") or {}).get("default") or {}).get("met-me")


if __name__ == "__main__":
    unittest.main()
