"""Choosing the music (engine/music_choice.py, engine/music_cli.py): track / mood validation, the precedence
explicit > prefs default > auto, previews, `studio music list` and `studio music set` (music -> mix -> qa only).
A temp library with one tiny generated tone and a temp STUDIO_HOME: no model, no network, no render.

    cd engine && ~/VideoStudio/.venv/bin/python -m unittest tests.test_music_choice -v
"""
import io
import json
import os
import subprocess
import sys
import tempfile
import types
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="studio-mchoice-"))
os.environ["STUDIO_HOME"] = str(TMP / "home")
os.environ["STUDIO_MUSIC_LIB"] = str(TMP / "lib")
ENGINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ENGINE))
import music_choice as MC  # noqa: E402
import music_cli  # noqa: E402

LIB = TMP / "lib"


def _make_lib():
    (LIB / "cutscene").mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "sine=f=220:d=6", "-ac", "2", str(LIB / "cutscene" / "cs-ok.flac")],
                   check=True)
    tracks = [
        {"id": "cs-ok", "source": "synth", "seed": 3, "mood": "cutscene", "file": "cutscene/cs-ok.flac", "duration": 6.0,
         "loop": [1.0, 5.0], "start": 1.0, "accepted": True, "closeness": 0.2},
        {"id": "cs-bad", "source": "cc0", "title": "Bad", "author": "x", "mood": "cutscene", "file": "cutscene/cs-ok.flac",
         "duration": 6.0, "accepted": False, "rejected_because": ["tracks a reference"]},
        {"id": "mx-missing", "source": "synth", "mood": "maxim", "file": "maxim/nope.flac", "duration": 6.0, "accepted": True},
    ]
    (LIB / "manifest.json").write_text(json.dumps({"version": 1, "tracks": tracks}))


_make_lib()


class Rules(unittest.TestCase):
    def test_moods_in_step_with_library(self):
        import music_library as ml
        self.assertEqual(set(MC.LIB_MOODS), set(ml.MOODS))
        self.assertTrue(set(MC.LIB_ALIASES.values()) <= set(ml.MOODS))
        for k, v in ml.ALIASES.items():
            if k != "slowed":  # "slowed" stays an engine tune mood here, not an alias of hustle-slowed
                self.assertEqual(MC.LIB_ALIASES.get(k), v, k)

    def test_check_track(self):
        self.assertEqual(MC.check_track("cs-ok"), "cs-ok")
        self.assertEqual(MC.check_track("AUTO"), "auto")
        self.assertEqual(MC.check_track("none"), "none")
        for bad in ("cs-bad", "mx-missing", "nope", "../manifest", "", "x" * 80):
            with self.assertRaises(MC.Bad, msg=bad):
                MC.check_track(bad)

    def test_music_for(self):
        self.assertIsNone(MC.music_for())
        self.assertEqual(MC.music_for("cs-ok"), {"mood": "cutscene-bed", "ride": 1.5, "bed": "cutscene", "track": "cs-ok"})
        self.assertEqual(MC.music_for("none"), {"mood": "none"})
        self.assertEqual(MC.music_for(None, "hustle"), {"mood": "cutscene-bed", "ride": 1.5, "bed": "hustle-slowed"})
        self.assertEqual(MC.music_for(None, "calm"), {"mood": "calm"})
        self.assertEqual(MC.music_for("auto"), {"mood": "cutscene-bed", "ride": 1.5, "bed": "auto"})
        for t, m in (("cs-ok", "maxim"), ("cs-ok", "calm"), ("none", "calm"), (None, "jazzz")):
            with self.assertRaises(MC.Bad, msg=(t, m)):
                MC.music_for(t, m)

    def test_precedence(self):
        prefs = {"music": {"default": {"met-me": "cs-ok", "maxim": "none"}}}
        # explicit choice wins
        m, src = MC.resolve("met-me", track="auto", prefs=prefs)
        self.assertEqual((m["bed"], src), ("auto", "your choice"))
        # then the saved default for the style (aliases map to the same key)
        self.assertEqual(MC.resolve("met-me", prefs=prefs)[0]["track"], "cs-ok")
        self.assertEqual(MC.resolve("ps2-cutscene", prefs=prefs)[0], {"mood": "none"})
        # then auto (None = the style profile's own default bed)
        self.assertEqual(MC.resolve("met-me", prefs={}), (None, "auto"))
        # a stale default falls back to auto with a note; a non-cutscene style ignores defaults
        m, src = MC.resolve("met-me", prefs={"music": {"default": {"met-me": "cs-bad"}}})
        self.assertIsNone(m)
        self.assertIn("unusable", src)
        self.assertEqual(MC.resolve("duo", prefs=prefs), (None, "auto"))

    def test_rows_and_list(self):
        rows = MC.tracks()
        self.assertEqual([r["id"] for r in rows], ["cs-ok", "cs-bad", "mx-missing"])
        ok = rows[0]
        self.assertEqual((ok["title"], ok["kind"], ok["present"]), ("Studio dreamwave #3", "synth", True))
        self.assertFalse(rows[2]["present"])
        self.assertEqual([r["id"] for r in MC.tracks("met-me")], ["cs-ok", "cs-bad"])
        with self.assertRaises(MC.Bad):
            MC.tracks("bogus")

    def test_preview(self):
        p = MC.preview("cs-ok", seconds=2.0)
        self.assertEqual(p, LIB / "previews" / "cs-ok.m4a")
        self.assertGreater(p.stat().st_size, 0)
        self.assertEqual(MC.preview("cs-ok", seconds=2.0).stat().st_mtime, p.stat().st_mtime)  # cached
        for bad in ("../manifest", "mx-missing", "nope"):
            with self.assertRaises(MC.Bad, msg=bad):
                MC.preview(bad)


def _cli(*argv):
    """Run `studio music …` in-process through the real parser; (exit code, stdout, stderr)."""
    import studio
    out, err = io.StringIO(), io.StringIO()
    code = 0
    with redirect_stdout(out), redirect_stderr(err):
        try:
            studio.main(list(argv))
        except SystemExit as e:
            code = e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
    return code, out.getvalue(), err.getvalue()


class CLI(unittest.TestCase):
    def test_list(self):
        code, out, _ = _cli("music", "list", "--json")
        self.assertEqual(code, 0)
        d = json.loads(out)
        self.assertEqual(d["library"], str(LIB))
        self.assertEqual({t["id"] for t in d["tracks"]}, {"cs-ok", "cs-bad", "mx-missing"})
        code, out, _ = _cli("music", "list", "--mood", "cutscene")
        self.assertEqual(code, 0)
        self.assertIn("cs-ok", out)
        self.assertNotIn("mx-missing", out)

    def test_one_line_errors(self):
        for argv in (("music", "list", "--mood", "bogus"), ("music", "preview", "nope"), ("music", "preview"),
                     ("music", "set", "no-such-project", "--track", "cs-ok"), ("music", "set", "x"),
                     ("music", "set", "x", "--track", "cs-ok", "--none")):
            code, out, err = _cli(*argv)
            self.assertEqual(code, 2, argv)
            self.assertEqual(len(err.strip().splitlines()), 1, (argv, err))
            self.assertIn("ERROR", err)


class Set(unittest.TestCase):
    """cmd_set writes the choice into video.json and runs only music -> mix -> qa."""

    def setUp(self):
        self.pd = TMP / "proj"
        (self.pd / "render").mkdir(parents=True, exist_ok=True)
        (self.pd / "render" / "video.mp4").write_bytes(b"x")
        (self.pd / "video.json").write_text(json.dumps({"title": "t", "director": {"style": "met-me"},
                                                        "music": {"mood": "cutscene-bed", "bed": "auto", "volume": 0.3, "ride": 1.5}}))
        self.calls = []
        c = self.calls
        self.st = types.SimpleNamespace(
            PROJECTS=TMP, proj_dir=lambda p: self.pd, log=lambda *a: None, progress=lambda *a: None, _window=lambda *a: None,
            _PROG={"on": False}, resolve_spec=lambda pd: json.loads((pd / "video.json").read_text()),
            cmd_music=lambda pd, spec: c.append(("music", spec.get("music"))), cmd_mix=lambda pd, spec: c.append(("mix",)) or "final.mp4",
            cmd_qa=lambda pd: c.append(("qa",)) or True,
            cmd_render=lambda *a, **k: c.append(("render",)), cmd_tts=lambda *a, **k: c.append(("tts",)))

    def _set(self, **kw):
        with self.assertRaises(SystemExit) as cm:
            music_cli.cmd_set(self.st, "proj", **kw)
        return cm.exception.code, json.loads((self.pd / "video.json").read_text())["music"]

    def test_track(self):
        code, m = self._set(track="cs-ok")
        self.assertEqual(code, 0)
        self.assertEqual(m, {"mood": "cutscene-bed", "bed": "cutscene", "volume": 0.3, "ride": 1.5, "track": "cs-ok"})
        self.assertEqual([x[0] for x in self.calls], ["music", "mix", "qa"])

    def test_auto_uses_style_mood(self):
        self.assertEqual(self._set(track="auto")[1]["bed"], "cutscene")

    def test_none_and_engine_mood(self):
        self.assertEqual(self._set(none=True)[1], {"mood": "none"})
        self.assertEqual(self._set(mood="calm")[1], {"mood": "calm"})

    def test_needs_a_render(self):
        (self.pd / "render" / "video.mp4").unlink()
        err = io.StringIO()
        with redirect_stderr(err), self.assertRaises(SystemExit) as cm:
            music_cli.cmd_set(self.st, "proj", track="cs-ok")
        self.assertEqual(cm.exception.code, 2)
        self.assertIn("no rendered picture", err.getvalue())
        self.assertEqual(self.calls, [])


if __name__ == "__main__":
    unittest.main()
