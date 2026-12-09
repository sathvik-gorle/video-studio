"""App: the in-app actions that replaced terminal commands, and the protections on their endpoints.
A real server on 127.0.0.1 with a temp STUDIO_HOME; nothing real is touched, no model is loaded, nothing is downloaded.

    cd engine && ~/VideoStudio/.venv/bin/python -m unittest app.tests.test_app_actions -v
"""
import http.client, json, os, stat, sys, tempfile, threading, unittest
from pathlib import Path
from unittest import mock

TMP = Path(tempfile.mkdtemp(prefix="studio-actions-"))
os.environ["STUDIO_HOME"] = str(TMP / "home")
os.environ.pop("ANTHROPIC_API_KEY", None)
ENGINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ENGINE))

from app import actions, core, runner, server, shorts  # noqa: E402

FAKE = "sk-ant-api03-" + "TESTONLY" * 5 + "wxyz"   # invented test value, never a real key


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = server.Server(("127.0.0.1", 0), server.Handler)
        cls.port = cls.httpd.server_address[1]
        server.Handler.app = server.App(cls.port)
        cls.app = server.Handler.app
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def req(self, method, path, body=None, token=True, host=None, origin=None, ctype="application/json"):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=60)
        hd = {"Host": host or f"127.0.0.1:{self.port}"}
        if token:
            hd["X-Studio-Token"] = self.app.token if token is True else token
        if origin:
            hd["Origin"] = origin
        data = None
        if body is not None:
            data = json.dumps(body).encode()
            hd["Content-Type"] = ctype
        c.request(method, path, body=data, headers=hd)
        r = c.getresponse()
        raw = r.read().decode()
        c.close()
        try:
            return r.status, json.loads(raw), raw
        except Exception:
            return r.status, None, raw

    def post(self, path, body=None, **kw):
        return self.req("POST", path, body if body is not None else {}, **kw)

    def get(self, path, **kw):
        return self.req("GET", path, token=False, **kw)


def make_project(name, js="document.body.dataset.x = '1'"):
    pd = core.PROJECTS / name
    pd.mkdir(parents=True, exist_ok=True)
    (pd / "video.json").write_text(json.dumps({"title": name, "format": "landscape", "scenes": [
        {"say": "Hello there.", "visual": {"type": "html", "html": "<div id='x'></div>", "js": js}}]}))
    return pd


class Origin(Base):
    def test_binds_loopback_only(self):
        src = (ENGINE / "app" / "server.py").read_text()
        self.assertIn('Server(("127.0.0.1", p), Handler)', src)
        self.assertEqual(self.httpd.server_address[0], "127.0.0.1")

    def test_foreign_origin_refused_on_every_new_post(self):
        for path in ("/api/system/key", "/api/system/key/remove", "/api/system/clean/preview", "/api/system/ollama/start",
                     "/api/system/addons/ailook/start", "/api/system/models/install", "/api/transcribe"):
            code, d, _ = self.post(path, {"key": FAKE}, origin="http://evil.example")
            self.assertEqual(code, 403, path)
        self.assertFalse(Path(core.HOME / "secrets" / "anthropic_api_key").exists())

    def test_bad_host_refused(self):
        code, d, _ = self.post("/api/system/key", {"key": FAKE}, host=f"evil.example:{self.port}")
        self.assertEqual(code, 403)

    def test_token_required(self):
        for tok in (False, "wrong"):
            code, d, _ = self.post("/api/system/key", {"key": FAKE}, token=tok)
            self.assertEqual(code, 403)
        self.assertFalse(Path(core.HOME / "secrets" / "anthropic_api_key").exists())

    def test_no_get_for_state_changes(self):
        for path in ("/api/system/key/remove", "/api/system/clean/preview", "/api/projects/x/trust", "/api/system/ollama/start",
                     "/api/system/addons/ps2assets/start", "/api/system/clean-preview"):
            code, _, _ = self.get(path)
            self.assertEqual(code, 404, path)

    def test_page_token_embedded_not_in_url(self):
        code, _, raw = self.get("/")
        self.assertIn(f'content="{self.app.token}"', raw)
        js = (ENGINE / "app" / "static" / "app.js").read_text()
        self.assertNotIn("token=", js.split("function api")[1][:600])


class Key(Base):
    def tearDown(self):
        f = core.HOME / "secrets" / "anthropic_api_key"
        if f.exists():
            f.unlink()

    def test_key_saved_never_echoed(self):
        code, d, raw = self.post("/api/system/key", {"key": FAKE})
        self.assertEqual(code, 200, raw)
        self.assertEqual(d, {"saved": True, "last4": "wxyz"})
        self.assertNotIn(FAKE, raw)
        f = core.HOME / "secrets" / "anthropic_api_key"
        self.assertEqual(f.read_text().strip(), FAKE)
        self.assertEqual(stat.S_IMODE(f.stat().st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(f.parent.stat().st_mode), 0o700)
        for path in ("/api/system/key", "/api/system", "/api/state", "/api/directors", "/api/shorts/state", "/api/prefs", "/api/jobs"):
            code, _, raw = self.get(path)
            self.assertNotIn(FAKE, raw, path)
            self.assertNotIn(FAKE[10:30], raw, path)
        code, d, _ = self.get("/api/system/key")
        self.assertTrue(d["present"])
        self.assertEqual(d["last4"], "wxyz")
        # never in a job log or the app folder
        for p in core.APPDATA.rglob("*"):
            if p.is_file():
                self.assertNotIn(FAKE, p.read_text(errors="ignore"), p)

    def test_bad_key_rejected_without_echo(self):
        code, d, raw = self.post("/api/system/key", {"key": "not-a-key-but-secret-123"})
        self.assertEqual(code, 400)
        self.assertNotIn("secret-123", raw)

    def test_remove(self):
        self.post("/api/system/key", {"key": FAKE})
        code, d, _ = self.post("/api/system/key/remove")
        self.assertTrue(d["removed"])
        self.assertFalse((core.HOME / "secrets" / "anthropic_api_key").exists())
        self.assertFalse(self.get("/api/system/key")[1]["present"])

    def test_fix_permissions(self):
        self.post("/api/system/key", {"key": FAKE})
        f = core.HOME / "secrets" / "anthropic_api_key"
        os.chmod(f, 0o644)
        k = self.get("/api/system/key")[1]
        self.assertFalse(k["present"])
        self.assertTrue(k["perm_fixable"])
        self.assertNotIn("chmod", k["problem"])
        self.post("/api/system/key/fix-permissions")
        self.assertEqual(stat.S_IMODE(f.stat().st_mode), 0o600)
        self.assertTrue(self.get("/api/system/key")[1]["present"])

    def test_budget(self):
        code, d, _ = self.post("/api/system/budget", {"usd": 25})
        self.assertEqual(d["budget"], 25.0)
        self.assertEqual(core.read_json(core.PREFS)["writer"]["monthly_budget_usd"], 25.0)
        self.assertEqual(self.post("/api/system/budget", {"usd": -3})[0], 400)
        self.assertEqual(self.post("/api/system/budget", {"usd": "lots"})[0], 400)

    def test_key_field_is_password(self):
        js = (ENGINE / "app" / "static" / "app.js").read_text()
        body = js[js.index("function keyPanel"):js.index("async function reviewScripts")]
        self.assertIn('type: "password"', body)
        self.assertIn('"Test (uses a few tokens)"', body)
        self.assertNotIn("localStorage", body)
        self.assertNotIn("sessionStorage", body)


class Trust(Base):
    def setUp(self):
        self.pd = make_project("trust-me")
        make_project("other-proj")

    def review(self, slug="trust-me"):
        return self.post(f"/api/projects/{slug}/trust/review")

    def trusted(self):
        st = actions._studio()
        return st.trust_state(self.pd)["trusted"]

    def test_review_shows_exact_code(self):
        with mock.patch.dict(os.environ, {"STUDIO_AGENT": ""}):
            code, d, raw = self.review()
        self.assertEqual(code, 200, raw)
        self.assertEqual(len(d["scenes"]), 1)
        self.assertIn("document.body.dataset.x", d["scenes"][0]["code"])
        self.assertTrue(d["token"])
        self.assertNotIn("digest", d)
        self.assertFalse(self.trusted())  # reviewing alone changes nothing

    def test_trust_needs_confirm_token(self):
        with mock.patch.dict(os.environ, {"STUDIO_AGENT": ""}):
            for body in ({}, {"token": ""}, {"token": "made-up"}):
                code, d, _ = self.post("/api/projects/trust-me/trust", body)
                self.assertEqual(code, 403, body)
        self.assertFalse(self.trusted())

    def test_token_bound_to_project_and_single_use(self):
        with mock.patch.dict(os.environ, {"STUDIO_AGENT": ""}):
            tok = self.review("other-proj")[1]["token"]
            self.assertEqual(self.post("/api/projects/trust-me/trust", {"token": tok})[0], 403)
            self.assertFalse(self.trusted())
            tok = self.review()[1]["token"]
            code, d, raw = self.post("/api/projects/trust-me/trust", {"token": tok})
            self.assertEqual(code, 200, raw)
            self.assertTrue(d["trusted"] and self.trusted())
            self.assertEqual(self.post("/api/projects/trust-me/trust", {"token": tok})[0], 403)  # used up
            self.post("/api/projects/trust-me/untrust")
            self.assertFalse(self.trusted())

    def test_changed_spec_after_review_refused(self):
        with mock.patch.dict(os.environ, {"STUDIO_AGENT": ""}):
            tok = self.review()[1]["token"]
            make_project("trust-me", js="fetch('https://evil.example')")
            code, d, _ = self.post("/api/projects/trust-me/trust", {"token": tok})
        self.assertEqual(code, 409)
        self.assertFalse(self.trusted())

    def test_agent_env_refused(self):
        with mock.patch.dict(os.environ, {"STUDIO_AGENT": ""}):
            tok = self.review()[1]["token"]
        with mock.patch.dict(os.environ, {"STUDIO_AGENT": "1"}):
            code, d, _ = self.review()
            self.assertIsNone(d["token"])
            self.assertTrue(d["agent"])
            code, d, _ = self.post("/api/projects/trust-me/trust", {"token": tok})
            self.assertEqual(code, 403)
            st = actions._studio()
            with self.assertRaises(PermissionError):
                st.grant_trust(self.pd, st.spec_digest(self.pd))
        self.assertFalse(self.trusted())

    def test_path_traversal(self):
        for slug in ("..", "..%2F..%2Fetc", "%2E%2E"):
            code, _, _ = self.post(f"/api/projects/{slug}/trust/review")
            self.assertIn(code, (400, 404), slug)


class Clean(Base):
    def test_remove_needs_preview_token(self):
        make_project("clean-me")
        for body in ({"kind": "engine"}, {"kind": "engine", "token": "x"}):
            self.assertEqual(self.post("/api/system/cleanup", body)[0], 403)
        code, d, raw = self.post("/api/system/clean/preview", {})
        self.assertEqual(code, 200, raw)
        self.assertTrue(d["token"])
        self.assertIn("finals, specs and sources untouched", d["report"])
        code, d2, raw = self.post("/api/system/cleanup", {"kind": "engine", "token": d["token"]})
        self.assertEqual(code, 200, raw)
        self.assertTrue((core.PROJECTS / "clean-me" / "video.json").exists())  # specs are never deleted
        self.assertEqual(self.post("/api/system/cleanup", {"kind": "engine", "token": d["token"]})[0], 403)  # single use

    def test_bad_options(self):
        self.assertEqual(self.post("/api/system/clean/preview", {"older_than": "30d; rm -rf ~"})[0], 400)
        self.assertEqual(self.post("/api/system/clean/preview", {"project": "../.."})[0], 400)


class Installs(Base):
    def test_addons_and_models_need_confirm_token(self):
        for path in ("/api/system/addons/ailook/start", "/api/system/addons/ps2assets/start", "/api/system/models/install"):
            for body in ({}, {"token": "guess"}):
                code, _, _ = self.post(path, body)
                self.assertEqual(code, 403, path)
        self.assertFalse(any(j["kind"] in ("ailook", "ps2assets", "models") for j in self.app.jobs.list()))

    def test_token_kinds_do_not_cross(self):
        tok = self.app.confirms.issue("addon", {"which": "ps2assets"})
        self.assertEqual(self.post("/api/system/addons/ailook/start", {"token": tok})[0], 403)
        tok = self.app.confirms.issue("clean", {"args": ["clean"]})
        self.assertEqual(self.post("/api/system/models/install", {"token": tok})[0], 403)

    def test_only_recommended_models(self):
        code, d, _ = self.post("/api/system/models/review", {"name": "evil; rm -rf ~"})
        self.assertEqual(code, 400)

    def test_heavy_jobs_go_through_memguard(self):
        self.assertTrue(actions.ps2_argv()[0].endswith("/memguard") and actions.ps2_argv()[1] == "--")
        self.assertEqual(actions.ailook_argv()[-1], "--yes")
        src = (ENGINE / "app" / "actions.py").read_text()
        self.assertIn('argv = [str(MEMGUARD), "--", *core.studio_argv("transcribe"', src)

    def test_runner_judges_through_memguard(self):
        st = str(ENGINE / "studio.py")
        self.assertTrue(runner._refused(["/x/bin/memguard", "--", "py", st, "publish", "connect", "youtube"]))
        self.assertFalse(runner._refused(["/x/bin/memguard", "--", "py", st, "make", "p"]))


class Transcribe(Base):
    def test_paths_confined(self):
        for p in ("/etc/passwd", "../../etc/hosts", "relative.m4a", str(Path.home() / "nope.m4a"), "", None):
            code, _, _ = self.post("/api/transcribe", {"path": p})
            self.assertIn(code, (400, 404, 415), p)
        txt = TMP / "home" / "note.txt"
        txt.write_text("x")
        with mock.patch.object(Path, "home", return_value=TMP):
            self.assertEqual(self.post("/api/transcribe", {"path": str(txt)})[0], 415)


class AiLook(unittest.TestCase):
    def test_toggle_maps_to_look_flag(self):
        with mock.patch.object(shorts, "ai_look_reason", return_value=""), \
                mock.patch.object(shorts, "caps", return_value={**shorts.caps(), "installed": True, "look": True, "style": True}):
            pl = shorts.plan({"style": "ps2-cutscene", "premises": ["crypto"], "count": 1, "ai_look": True}, dry=True)
        self.assertIn("--look", pl["argvs"][0])
        self.assertEqual(pl["argvs"][0][pl["argvs"][0].index("--look") + 1], "maxim-ai")

    def test_refused_when_not_installed_or_wrong_style(self):
        with mock.patch.object(shorts, "ai_look_reason", return_value="The AI look isn't installed yet — install it from System → Add-ons."):
            with self.assertRaises(shorts.Bad) as e:
                shorts.plan({"style": "met-me", "premises": ["golf"], "count": 1, "ai_look": True}, dry=True)
            self.assertIn("System", str(e.exception))
        with mock.patch.object(shorts, "ai_look_reason", return_value=""):
            with self.assertRaises(shorts.Bad):
                shorts.plan({"style": "town-pov", "premises": ["x y z premise"], "count": 1, "ai_look": True}, dry=True)


class Doctor(unittest.TestCase):
    def test_checklist_is_plain(self):
        out = "  ✓ python 3.12\n  ✗ ffmpeg   → brew install ffmpeg\n  ✗ numpy   → pip install numpy\n  · info: kokoro v1"
        c = actions.doctor_checks(out)
        self.assertEqual([x["ok"] for x in c], [True, False, False, None])
        for x in c:
            self.assertNotIn("brew", x.get("plain") or "")
            self.assertNotIn("pip ", x.get("plain") or "")
        self.assertIn("installer", c[1]["plain"])


class NoTerminalText(unittest.TestCase):
    """The page never tells the user to type a command; the exact command sits behind a closed disclosure."""
    BANNED = ("in Terminal", "in a terminal", "python -m", "brew install", "--set-key", "studio trust", "install.sh",
              "bootstrap.sh", "Run in Terminal", "ollama serve", "studio publish run", "studio clean", "studio doctor")

    def test_static_files(self):
        for f in ("app.js", "shorts.js", "content.js", "home.js", "index.html"):
            src = (ENGINE / "app" / "static" / f).read_text()
            for b in self.BANNED:
                self.assertNotIn(b, src, f"{f}: {b}")

    def test_command_preview_collapsed(self):
        js = (ENGINE / "app" / "static" / "app.js").read_text()
        self.assertIn('h("details", { class: "advcmd" }, h("summary", { class: "tiny muted" }, "Advanced: show command")', js)
        self.assertNotIn('class: "advcmd", open', js)
        self.assertEqual((ENGINE / "app" / "static" / "shorts.js").read_text().count("advancedCmd(cmdEl)"), 2)

    def test_api_messages(self):
        st = server.App.state
        rs = core.directors.__doc__ or ""
        src = (ENGINE / "app" / "server.py").read_text() + (ENGINE / "app" / "content.py").read_text()
        for b in ("in Terminal", "trust_command", "TERMINAL_CMDS", "--set-key"):
            self.assertNotIn(b, src, b)


if __name__ == "__main__":
    unittest.main()
