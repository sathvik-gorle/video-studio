"""App: batch markers ([[skipped]] / [[summary]] from engine/ext/auto.py), story files in the project view, empty
project folders hidden, voice presets read from engine/voice/presets.py. Temp STUDIO_HOME; nothing real is touched.

    cd engine && ~/VideoStudio/.venv/bin/python -m unittest app.tests.test_app_batch -v
"""
import json, os, sys, tempfile, time, unittest
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="studio-batch-"))
os.environ["STUDIO_HOME"] = str(TMP / "home")
ENGINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ENGINE))

from app import core, jobs, library, shorts  # noqa: E402


def parser():
    j = object.__new__(jobs.Jobs)  # the parser only; no job thread
    return j


def fresh(engine_batch=True):
    return {"stage": "starting", "pct": 0, "msg": "", "stages": [], "engine_batch": engine_batch, "result": None, "error": "",
            "structured": False, "frames": 0, "items": {}, "cur": None, "skipped": [], "summary": None}


# the exact lines engine/ext/auto.py prints for a 3-item batch where item 2 is refused
ENGINE_LOG = [
    '[[item]] {"i": 1, "n": 3, "project": "/p/a", "premise": "A"}',
    '[[progress]] {"short": 1, "of": 3, "stage": "tts", "pct": 40, "msg": "voicing"}',
    '[[item-done]] {"project": "/p/a", "video": "/p/a/out/a.mp4", "title": "A"}',
    '[[done]] {"project": "/p/a", "video": "/p/a/out/a.mp4", "title": "A", "short": 1, "of": 3}',
    '[[item]] {"i": 2, "n": 3, "project": "/p/b", "premise": "B"}',
    '[[skipped]] {"i": 2, "n": 3, "topic": "B", "reason": "no sources could be found for this topic", "project": "/p/b"}',
    '[[progress]] {"short": 2, "of": 3, "stage": "skipped", "pct": 100, "msg": "no sources could be found for this topic"}',
    '[[item]] {"i": 3, "n": 3, "project": "/p/c", "premise": "C"}',
    '[[progress]] {"short": 3, "of": 3, "stage": "render", "pct": 70, "msg": "frames"}',
    '[[item-done]] {"project": "/p/c", "video": "/p/c/out/c.mp4", "title": "C"}',
    '[[done]] {"project": "/p/c", "video": "/p/c/out/c.mp4", "title": "C", "short": 3, "of": 3}',
    '[[summary]] {"summary": true, "project": "/p/a", "video": "/p/a/out/a.mp4", "videos": ["/p/a/out/a.mp4", null, "/p/c/out/c.mp4"], '
    '"projects": ["/p/a", "/p/b", "/p/c"], "items": [{"project": "/p/a", "video": "/p/a/out/a.mp4", "title": "A"}, '
    '{"project": "/p/b", "video": null, "skipped": "no sources could be found for this topic", "topic": "B"}, {"project": "/p/c", "video": "/p/c/out/c.mp4", "title": "C"}]}',
]


class BatchMarkers(unittest.TestCase):
    def test_engine_batch(self):
        P, st = parser(), fresh()
        for line in ENGINE_LOG:
            P._line(st, line)
        self.assertEqual(st["items"][0]["status"], "done")
        self.assertEqual(st["items"][1]["status"], "skipped")
        self.assertEqual(st["items"][1]["reason"], "no sources could be found for this topic")
        self.assertEqual(st["items"][1]["project"], "b")
        self.assertEqual(st["items"][2]["status"], "done")
        self.assertEqual(st["items"][2]["project"], "c")
        self.assertEqual(len(st["skipped"]), 1)
        s = jobs.summarize_batch(st["summary"], st["skipped"])
        self.assertEqual((s["made"], s["skipped"], s["failed"]), (2, 1, 0))
        self.assertEqual([r["status"] for r in s["items"]], ["made", "skipped", "made"])

    def test_skipped_before_items(self):
        """styleshort prints [[skipped]] lines (no project) for topics it couldn't plan, before the real items."""
        P, st = parser(), fresh()
        P._line(st, '[[skipped]] {"i": 3, "n": 3, "topic": null, "reason": "no usable distinct topic was found"}')
        P._line(st, '[[summary]] {"summary": true, "project": null, "video": null, "videos": [], "projects": [], "items": []}')
        self.assertEqual(st["items"][2]["status"], "skipped")
        self.assertEqual(jobs.summarize_batch(st["summary"], st["skipped"])["skipped"], 1)

    def test_runner_batch_keeps_skipped_on_exit(self):
        P, st = parser(), fresh(engine_batch=False)
        P._line(st, "[[app]] item 0 start 1.0")
        P._line(st, '[[skipped]] {"i": 1, "n": 1, "topic": "T", "reason": "false premise"}')
        P._line(st, '[[summary]] {"summary": true, "project": "/p/t", "items": [{"project": "/p/t", "video": null, "skipped": "false premise"}]}')
        P._line(st, "[[app]] item 0 exit 1 2.0")
        P._line(st, "[[app]] item 1 start 3.0")
        P._line(st, '[[summary]] {"summary": true, "project": "/p/u", "items": [{"project": "/p/u", "video": "/p/u/out/u.mp4"}]}')
        P._line(st, "[[app]] item 1 exit 0 4.0")
        self.assertEqual(st["items"][0]["status"], "skipped")
        self.assertEqual(st["items"][0]["reason"], "false premise")
        self.assertEqual(st["items"][1]["status"], "done")
        s = jobs.summarize_batch(st["summary"], st["skipped"])
        self.assertEqual((s["made"], s["skipped"]), (1, 1))

    def test_bad_json_ignored(self):
        P, st = parser(), fresh()
        P._line(st, "[[skipped]] {not json}")
        P._line(st, "[[summary]] {nope}")
        self.assertEqual(st["summary"], {})
        self.assertEqual(st["skipped"][0]["reason"], "skipped")

    def test_auto_marker_format_matches(self):
        """The format the parser expects is the one engine/ext/auto.py prints."""
        src = (ENGINE / "ext" / "auto.py").read_text()
        self.assertIn('say("[[skipped]] " + json.dumps({"i": i, "n": n, "topic": topic, "reason": str(reason)[:400]', src)
        self.assertIn('say("[[summary]] " + json.dumps({"summary": True, "project": first["project"]', src)


class ProjectView(unittest.TestCase):
    def test_story_files(self):
        pd = core.PROJECTS / "story-p"
        (pd / "director").mkdir(parents=True, exist_ok=True)
        (pd / "video.json").write_text(json.dumps({"title": "S", "format": "vertical", "scenes": []}))
        self.assertIsNone(library.story_files(pd))
        (pd / "director" / "readthrough.txt").write_text("HONEY\n 1. WE SEE: Nori points.\n    NORI: Is it a fossil?\n")
        (pd / "director" / "critic.json").write_text(json.dumps({"picked_round": 1, "drafts": [{"round": 0, "score": 40}, {"round": 1, "score": 48.3, "scores": {"sense": 9}}],
                                                                 "notes": ["round 1: redrafted"], "remaining": [{"n": 3, "code": "critic", "msg": "prop not in catalog"}]}))
        s = library.story_files(pd)
        self.assertIn("NORI: Is it a fossil?", s["readthrough"])
        self.assertEqual(s["critic"]["picked_round"], 1)
        self.assertEqual(s["critic"]["score"], 48.3)
        self.assertEqual(s["critic"]["remaining"][0]["msg"], "prop not in catalog")
        (pd / "readthrough.txt").write_text("TOP LEVEL")  # the project folder itself wins
        self.assertEqual(library.story_files(pd)["readthrough"], "TOP LEVEL")
        d = library.detail("story-p")
        self.assertEqual(d["story"]["readthrough"], "TOP LEVEL")

    def test_empty_folders_not_listed(self):
        for n in ("real", "aborted", "final-only"):
            (core.PROJECTS / n).mkdir(parents=True, exist_ok=True)
        (core.PROJECTS / "real" / "video.json").write_text(json.dumps({"title": "Real", "scenes": []}))
        (core.PROJECTS / "aborted" / "director").mkdir(exist_ok=True)
        (core.PROJECTS / "final-only" / "out").mkdir(exist_ok=True)
        (core.PROJECTS / "final-only" / "out" / "x.mp4").write_bytes(b"x")
        slugs = {p["slug"] for p in library.list_projects()}
        self.assertIn("real", slugs); self.assertIn("final-only", slugs); self.assertNotIn("aborted", slugs)
        self.assertIn("aborted", {p["slug"] for p in library.list_projects(running={"aborted"})})  # a job is filling it right now
        self.assertTrue(library.is_empty_project(core.PROJECTS / "aborted"))
        library.set_meta("aborted", mode="short", batch=True)
        self.assertNotIn("aborted", {p["slug"] for p in shorts.short_projects()})


class VoicePresets(unittest.TestCase):
    def test_presets_from_engine(self):
        sys.path.insert(0, str(ENGINE))
        from voice import presets as vp
        want = set(vp.describe())
        got = core.voice_presets()
        self.assertEqual({p["id"] for p in got}, want)  # read dynamically: every preset the engine has, no fixed list
        for p in got:
            self.assertTrue(core.PRESET_NAME_RE.match(p["id"]))
            if p["engine"] != "kokoro":
                self.assertIsNone(p["sample_voice"])
        self.assertEqual(core._sample_voice("am_michael:0.6+am_fenrir:0.4"), "am_michael+am_fenrir")
        self.assertEqual(core._sample_voice("af_heart"), "af_heart")
        self.assertIsNone(core._sample_voice("Miles"))

    def test_cache_follows_file_changes(self):
        core._presets_cache.update(key=None, list=[])
        a = core.voice_presets()
        self.assertEqual(core.voice_presets(), a)
        core._presets_cache["key"] = ("stale",)  # a changed presets.py (other mtimes) is read again
        self.assertEqual(core.voice_presets(), a)


class WriterCheck(unittest.TestCase):
    def test_parsed_and_redacted(self):
        import subprocess
        real = subprocess.run
        fake_out = ("key:          found (env ANTHROPIC_API_KEY)\nmode:         auto (comedy)\nmodel:        claude-x  critic: claude-x\n"
                    "month spend:  $1.20 of $40.00 (2026-12)\nrun cap:      400000 tokens per short\nsdk:          anthropic 9\nleak sk-ant-api03-ABCdef_123\n")
        subprocess.run = lambda *a, **k: subprocess.CompletedProcess(a, 0, fake_out, "")
        try:
            core._writer_cache.update(t=0.0, v=None)
            w = core.writer_check()
        finally:
            subprocess.run = real
            core._writer_cache.update(t=0.0, v=None)
        self.assertTrue(w["ok"] and w["key_found"])
        self.assertEqual(w["fields"]["month spend"], "$1.20 of $40.00 (2026-12)")
        self.assertNotIn("ABCdef", w["output"])  # nothing key-shaped ever reaches the page

    def test_key_panel_never_shows_the_key(self):
        """The key is typed once into a password field and POSTed; the panel only ever shows "…last 4"."""
        js = (ENGINE / "app" / "static" / "app.js").read_text()
        body = js[js.index("function keyPanel"):js.index("async function reviewScripts")]
        self.assertIn('type: "password"', body)
        self.assertIn('api("/api/system/key", { body: { key: v } })', body)
        self.assertIn('inp.value = ""', body)
        self.assertNotIn("textarea", body)

    def test_auto_writer_default(self):
        src = (ENGINE / "ext" / "auto.py").read_text()
        self.assertIn('choices=["auto", "claude", "local"]', src)
        self.assertIn('str(p.get("writer") or "auto")', src)


class ApiDirector(unittest.TestCase):
    """The third director card, "Claude (API key)" (`--llm api`): on only when a key is found; never shows the key."""
    FAKE = "sk-ant-api03-" + "TESTONLY" * 6   # invented test value

    def setUp(self):
        from unittest import mock
        self.mock = mock
        self.ledger = TMP / "home" / "state" / "writer_usage.json"
        if self.ledger.exists():
            self.ledger.unlink()

    def dirs(self, env):
        m = self.mock
        with m.patch.dict(os.environ, env, clear=False), m.patch.object(core, "available", return_value=True), \
                m.patch.object(core, "local_models", return_value={"runtimes": [], "models": []}):
            if "ANTHROPIC_API_KEY" not in env:
                os.environ.pop("ANTHROPIC_API_KEY", None)
            return core.directors()

    def test_without_key(self):
        d = self.dirs({})
        self.assertFalse(d["api"]["ok"])
        self.assertTrue(d["api"]["note"].startswith("no API key"), d["api"])
        self.assertIn("Claude Code login", d["claude"]["note"])          # the CLI card says what it uses
        self.assertIn("ok", d["local"])

    def test_with_key(self):
        d = self.dirs({"ANTHROPIC_API_KEY": self.FAKE})
        self.assertTrue(d["api"]["ok"])
        self.assertEqual(d["api"]["note"], "key found · $0.00 of $40.00 used this month")
        self.assertNotIn(self.FAKE, json.dumps(d))

    def test_budget_used_up(self):
        month = time.strftime("%Y-%m")
        self.ledger.parent.mkdir(parents=True, exist_ok=True)
        self.ledger.write_text(json.dumps({"months": {month: {"usd": 41.5, "calls": 3, "tokens": 9}}}))
        d = self.dirs({"ANTHROPIC_API_KEY": self.FAKE})
        self.assertFalse(d["api"]["ok"])
        self.assertIn("monthly budget reached · $41.50 of $40.00", d["api"]["note"])
        self.ledger.unlink()

    def test_ui_and_routes_know_api(self):
        js = (ENGINE / "app" / "static" / "app.js").read_text()
        self.assertIn('dirCard("api", "Claude (API key)", d.api, !d.api.ok)', js)
        self.assertIn('dirCard("local", "Local model", d.local), dirCard("claude", "Claude", d.claude)', js)
        srv = (ENGINE / "app" / "server.py").read_text()
        self.assertIn('if llm not in ("local", "claude", "api"):', srv)
        self.assertEqual((ENGINE / "app" / "shorts.py").read_text().count('if llm not in ("local", "claude", "api"):'), 2)


if __name__ == "__main__":
    unittest.main()
