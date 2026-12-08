"""QA gates, fail-fast page errors, loudness modes, soxr detection, `studio clean` (<project>, --all, --empty) and the
stale-narration guard. Unit tests on synthetic data; a temp STUDIO_HOME, so nothing real is touched.

    cd engine && ~/VideoStudio/.venv/bin/python -m unittest tests.test_qa_gates -v

The gate thresholds (studio.GATE) were chosen from these measurements of 16 good scene3d shorts (re-voiced, rebuilt
and read through collect_scene_reports at 10 fps on 2026-12-08). Columns: worst judged lip-sync corr, smallest
mouthVar, largest median speaker yaw (face report), largest frozen share of a shot (ink looks excluded), largest
frame-report speakFacing (subject, shot types that may not show a back), largest head-centre distance outside the
safe box (px of 1080, subjects in non-wide shots).
"""
import json, os, sys, tempfile, time, unittest
from pathlib import Path
from unittest import mock

TMP = Path(tempfile.mkdtemp(prefix="studio-qa-"))
os.environ["STUDIO_HOME"] = str(TMP / "home")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import studio  # noqa: E402

GOOD = [  # (sample, corr min, mouthVar min, yaw max, frozen frac max, speakFacing max, head off-safe px max)
    ("duo-why-ice-floats", 0.757, 0.0535, 13.5, 0.07, 18, 0),
    ("duo-phone-battery", 0.542, 0.0471, 13.2, 0.07, 21, 0),
    ("inkstory-tacoma-narrows", None, None, None, 0.0, 29, 0),
    ("mockumentary-leaf-blower", 0.586, 0.0418, 66.6, 0.27, 32, 0),
    ("ps2-hustle-bake-sale", 0.596, 0.0195, 32.5, 0.08, 23, 0),
    ("in-this-town-bag-v3", 0.582, 0.0328, 31.9, 0.44, 32, 0),
    ("test-duo-money", 0.734, 0.0263, 28.2, 0.0, 22, 0),
    ("test-face-duo", 0.732, 0.0252, 29.3, 0.06, 8, 0),
    ("test-face-ink", 0.711, 0.0344, 32.3, 0.0, 0, 0),
    ("test-face-ps2", 0.756, 0.0189, 48.7, 0.1, 32, 24),
    ("test-face-town", 0.706, 0.0494, 87.6, 0.05, 61, 0),
    ("test-frame-bake", 0.615, 0.0195, 32.3, 0.08, 32, 0),
    ("test-frame-leaf", 0.583, 0.0353, 66.6, 0.27, 87, 158),
    ("test-scene3d-town", None, None, None, 0.11, 0, 0),
    ("test-sdirect-fish", None, None, None, 0.11, 0, 0),
    ("test-wire-duo-demo", 0.799, 0.0333, 27.9, 0.07, 20, 0),
]


def stretch(scene=0, corr=0.7, mv=0.03, yaw=20, frames=20, on=1.0, who="Maya", t0=1.0):
    return {"speaker": who, "scene": scene, "t0": t0, "t1": t0 + 2, "frames": frames, "mouthVar": mv, "corr": corr, "yaw": yaw, "onScreen": on}


def shot(scene=0, k=0, ln=3.0, dead=0.2, **kw):
    return dict({"scene": scene, "shot": k, "t0": 0.0, "len": ln, "type": "medium", "subject": "Maya", "dead": dead}, **kw)


def fshot(scene=0, typ="medium", chars=()):
    return {"scene": scene, "shot": 0, "t0": 1.0, "t1": 3.0, "type": typ, "chars": list(chars), "ok": True, "problems": []}


def char(name="Maya", subject=True, in_safe=True, head=(400, 500, 680, 780), speaking=False, facing=None):
    return {"name": name, "subject": subject, "nearShoulder": False, "inSafe": in_safe, "speaking": speaking, "speakFacing": facing,
            "head": {"x0": head[0], "y0": head[1], "x1": head[2], "y1": head[3]}}


META = {"ref": {"w": 1080, "h": 1920}, "safe": {"x0": 90, "x1": 972, "y0": 260, "y1": 1536}}


def rep(face=(), motion=(), frame=None, scenes=(0, 1, 2)):
    return {"scenes": list(scenes), "face": list(face), "motion": list(motion), "frame": frame, "frame_meta": META, "notes": []}


def by_name(lines):
    return {k: (v, ok) for k, v, ok in lines}


class Thresholds(unittest.TestCase):
    def test_good_samples_inside_thresholds(self):
        g = studio.GATE
        for name, corr, mv, yaw, frozen, sf, off in GOOD:
            if corr is not None:
                self.assertGreater(corr, g["corr_min"], name)
                self.assertGreater(mv, g["mouthvar_min"], name)
                self.assertLess(yaw, g["back_yaw"], name)
            self.assertLess(frozen, g["static_frac"], name)
            self.assertLess(sf, g["back_yaw"], name)
            self.assertLess(off, g["safe_off"] * 1080, name)


class Gates(unittest.TestCase):
    def test_good_report_passes(self):
        r = rep([stretch(0), stretch(1, corr=0.55)], [shot(0), shot(1, dead=1.0)], [fshot(0, chars=[char(speaking=True, facing=40)])])
        lines = studio.scene_gates(r)
        self.assertEqual([k for k, _, _ in lines], ["lip sync", "motion", "framing"])
        self.assertTrue(all(ok for _, _, ok in lines), lines)

    def test_lip_sync_off_fails_with_scene_numbers(self):
        r = rep([stretch(0), stretch(2, corr=0.05, who="Theo", t0=12.0)], [shot(0)])
        v, ok = by_name(studio.scene_gates(r))["lip sync"]
        self.assertFalse(ok)
        self.assertIn("scene 3", v); self.assertIn("Theo", v); self.assertIn("doesn't follow the voice", v)

    def test_frozen_mouth_fails(self):
        v, ok = by_name(studio.scene_gates(rep([stretch(1, corr=0.0, mv=0.0001)])))["lip sync"]
        self.assertFalse(ok); self.assertIn("scene 2", v); self.assertIn("barely moves", v)

    def test_flat_envelope_and_short_stretches_not_judged(self):
        r = rep([stretch(0, corr=0.0, mv=0.05), stretch(1, corr=0.01, frames=4), stretch(2, corr=0.01, on=0.1)])
        v, ok = by_name(studio.scene_gates(r))["lip sync"]
        self.assertTrue(ok, v); self.assertIn("flat voice envelope", v)

    def test_frozen_shot_fails(self):
        v, ok = by_name(studio.scene_gates(rep([], [shot(0), shot(1, k=2, ln=4.0, dead=3.5)])))["motion"]
        self.assertFalse(ok); self.assertIn("scene 2 shot 3", v); self.assertIn("frozen", v)

    def test_jerk_field_when_runtime_reports_one(self):
        v, ok = by_name(studio.scene_gates(rep([], [shot(0, jerky=True)])))["motion"]
        self.assertFalse(ok); self.assertIn("jerky", v)
        v, ok = by_name(studio.scene_gates(rep([], [shot(0, jerk=9.0)]), g={"jerk_max": 5.0}))["motion"]
        self.assertFalse(ok)

    def test_ink_look_shots_not_judged_for_motion(self):
        spec = {"look": "ink", "scenes": [{"visual": {"type": "scene3d"}}, {"visual": {"type": "scene3d"}}]}
        v, ok = by_name(studio.scene_gates(rep([], [shot(0, dead=2.9), shot(1, dead=2.9)]), spec))["motion"]
        self.assertTrue(ok, v); self.assertIn("ink", v)
        spec2 = {"scenes": [{"visual": {"type": "scene3d", "look": "ink"}}, {"visual": {"type": "scene3d"}}, {"visual": {"type": "title"}}, {"visual": {"type": "scene3d"}}]}
        self.assertEqual(studio._ink_scenes(spec2), {0, 1})

    def test_head_outside_safe_box_fails(self):
        far = char("Kip", in_safe=False, head=(-300, 40, -60, 300))  # centre ~ (-180, 170): 280 px left of the box
        v, ok = by_name(studio.scene_gates(rep([], [shot(0)], [fshot(4, chars=[far])])))["framing"]
        self.assertFalse(ok); self.assertIn("scene 5", v); self.assertIn("Kip's head is outside the safe area", v)

    def test_head_poking_out_or_wide_shot_passes(self):
        edge = char("Kip", in_safe=False, head=(20, 300, 200, 480))            # centre inside the box: only the edge pokes out
        wide = char("Kip", in_safe=False, head=(-300, 40, -60, 300))
        r = rep([], [], [fshot(0, chars=[edge]), fshot(1, typ="wide", chars=[wide])])
        v, ok = by_name(studio.scene_gates(r))["framing"]
        self.assertTrue(ok, v)

    def test_back_to_camera_fails(self):
        r = rep([], [], [fshot(2, chars=[char("Dana", speaking=True, facing=150)]), fshot(3, typ="over_shoulder", chars=[char("Dana", speaking=True, facing=170)])])
        v, ok = by_name(studio.scene_gates(r))["framing"]
        self.assertFalse(ok); self.assertIn("scene 3", v); self.assertNotIn("scene 4", v); self.assertIn("back to camera", v)
        v, ok = by_name(studio.scene_gates(rep([stretch(1, yaw=140, who="Rex")], [])))["framing"]  # face report yaw too
        self.assertFalse(ok); self.assertIn("Rex", v)

    def test_still_shot_is_not_frozen(self):
        r = rep([], [shot(0, ln=3.0, dead=2.9, still=True)])                       # the runtime marks it
        v, ok = by_name(studio.scene_gates(r))["motion"]
        self.assertTrue(ok, v)
        spec = {"scenes": [{"visual": {"type": "scene3d", "shots": [{"shot": "medium", "still": True}]}}]}   # or the spec does
        v, ok = by_name(studio.scene_gates(rep([], [shot(0, ln=3.0, dead=2.9)]), spec))["motion"]
        self.assertTrue(ok, v)
        v, ok = by_name(studio.scene_gates(rep([], [shot(0, ln=3.0, dead=2.9)])))["motion"]   # without it: frozen
        self.assertFalse(ok)

    def test_narrator_lines_never_speak_with_the_back(self):
        nar = dict(stretch(1, yaw=160, who="narrator"), narrator=True)
        v, ok = by_name(studio.scene_gates(rep([nar, dict(stretch(2, yaw=150, who="Maya"), narrator=True)], [])))["framing"]
        self.assertTrue(ok, v)
        v, ok = by_name(studio.scene_gates(rep([stretch(2, yaw=150, who="Maya")], [])))["framing"]
        self.assertFalse(ok)

    def test_camera_inside_geometry_and_no_subject_fail(self):
        a = dict(fshot(1, chars=[char()]), cameraInside=True, problems=["camera inside geometry: a wall"])
        b = dict(fshot(2, typ="wide", chars=[]), noSubject=True, problems=["no subject visible"])
        v, ok = by_name(studio.scene_gates(rep([], [], [a, b])))["framing"]
        self.assertFalse(ok)
        self.assertIn("scene 2", v); self.assertIn("camera inside geometry", v)
        self.assertIn("scene 3", v); self.assertIn("no subject visible", v)
        v, ok = by_name(studio.scene_gates(rep([], [], [dict(a, cameraInside=False), dict(b, noSubject=False)])))["framing"]
        self.assertTrue(ok, v)

    def test_missing_reports_are_skipped_not_failed(self):
        r = {"scenes": [0], "face": None, "motion": None, "frame": None, "notes": ["face report not available"]}
        lines = studio.scene_gates(r)
        self.assertTrue(all(ok for _, _, ok in lines))
        self.assertTrue(all("not measured" in v for _, v, _ in lines))
        self.assertEqual(studio.scene_gates({"scenes": []}), [])
        self.assertEqual(studio.scene_gates(None), [])

    def test_flat_frame_report_shape(self):
        r = rep([], [], [{"scene": 1, "who": "Ana", "inSafe": False}, {"scene": 2, "name": "Bo", "speaking": True, "yaw": 170}])
        v, ok = by_name(studio.scene_gates(r))["framing"]
        self.assertFalse(ok); self.assertIn("Ana", v); self.assertIn("Bo", v)

    def test_page_failure_fails(self):
        lines = studio.scene_gates({"scenes": [0], "error": "p01.html failed to load: Uncaught SyntaxError"})
        self.assertEqual(len(lines), 1); self.assertFalse(lines[0][2])

    def test_globalize_and_markdown(self):
        g = studio._globalize([{"scene": 1, "t0": 0.5, "t1": 1.0}, "junk"], 10, 100.0)
        self.assertEqual(g, [{"scene": 11, "t0": 100.5, "t1": 101.0}])
        md = studio.scene_report_md(rep([stretch(0)], [shot(0)], []))
        self.assertTrue(any("scene3d quality reports" in x for x in md))


class PageErrors(unittest.TestCase):
    def test_fatal_classification(self):
        errs = ["scene 3 (scene3d): boom", "scene 2 update: x is undefined", "init: failed", "Uncaught SyntaxError: Unexpected token 'case'",
                "page error: TypeError", "scene 1 (html): js ignored — set allowScripts", "scene3d: unknown verb", "image not found: a.png",
                "plot: bad expression: x", "scene 4: rig warning"]
        bad = studio.fatal_page_errors(errs)
        self.assertEqual(bad, errs[:5])
        self.assertEqual(studio.fatal_page_errors(["scene 2 (chat): nope"], scene0=7), ["scene 9 (chat): nope"])

    def test_check_page_raises(self):
        class Pg:
            _studio_errs = []
            def evaluate(self, js):
                return ["scene 1 (scene3d): Cannot read properties of undefined"]
        with self.assertRaises(studio.PageError) as cm:
            studio.check_page(Pg(), 4, "render")
        self.assertIn("scene 5", str(cm.exception))
        with mock.patch.dict(os.environ, {"STUDIO_ALLOW_PAGE_ERRORS": "1"}):
            studio.check_page(Pg(), 4, "render")  # warns only

    def test_unknown_visual_types(self):
        js = "S.title = (a) => 1; S.statement = x; S['scene3d'] = y; if (S.chart == 1) {}"
        known = studio.known_visual_types(js)
        self.assertEqual(known, {"title", "statement", "scene3d"})
        scenes = [{"visual": {"type": "title"}}, {"visual": {"type": "titel"}}, {"say": "x"}, {"visual": {"type": "scene3d"}}]
        self.assertEqual(studio.unknown_visuals(scenes, known), [(2, "titel")])
        self.assertEqual(studio.unknown_visuals(scenes, set()), [])  # runtime unreadable: never block
        real = studio.known_visual_types()
        self.assertIn("scene3d", real); self.assertIn("title", real); self.assertGreater(len(real), 30)


class Loudness(unittest.TestCase):
    def test_modes(self):
        self.assertEqual(studio.loudness_check("silent", -70.0), ("loudness", "no audio by design (no narration, music or effects)", True))
        self.assertTrue(studio.loudness_check("narration", -14.6)[2])
        self.assertFalse(studio.loudness_check("narration", -24.0)[2])
        self.assertFalse(studio.loudness_check("narration", None)[2])
        self.assertTrue(studio.loudness_check("music", -16.5)[2])
        self.assertFalse(studio.loudness_check("music", -24.0)[2])
        self.assertIn("music only", studio.loudness_check("music", -16.0)[1])
        self.assertTrue(studio.loudness_check("effects", -24.0)[2])
        self.assertFalse(studio.loudness_check("effects", -6.0)[2])

    def test_audio_mode(self):
        pd = TMP / "loud"; (pd / "audio").mkdir(parents=True, exist_ok=True)
        silent = {"voice": "none", "music": {"mood": "none"}, "sfx": {"auto": False}, "scenes": [{"say": "Hello there.", "visual": {"type": "title", "title": "x"}}]}
        with mock.patch.object(studio, "has_narration", return_value=False):
            self.assertEqual(studio.audio_mode(pd, silent), "silent")
            (pd / "audio" / "music.flac").write_bytes(b"x")
            self.assertEqual(studio.audio_mode(pd, dict(silent, music={"mood": "calm"})), "music")
            self.assertEqual(studio.audio_mode(pd, silent), "silent")  # music off in the spec: a stale file doesn't count
        with mock.patch.object(studio, "has_narration", return_value=True):
            self.assertEqual(studio.audio_mode(pd, silent), "narration")

    def test_has_narration_silent_voice(self):
        spec = {"voice": "none", "scenes": [{"say": "Hello there.", "visual": {"type": "title", "title": "x"}}]}
        self.assertFalse(studio.has_narration(studio.resolve_spec(TMP, spec)))
        spec = {"voice": {"voice": "af_heart"}, "scenes": [{"say": "Hello there.", "visual": {"type": "title", "title": "x"}}]}
        self.assertTrue(studio.has_narration(studio.resolve_spec(TMP, spec)))


class Soxr(unittest.TestCase):
    def test_filter_and_detection(self):
        self.assertEqual(studio.resample_48k(True), "aresample=48000:resampler=soxr")
        self.assertEqual(studio.resample_48k(False), "aresample=48000")
        with mock.patch.dict(os.environ, {"STUDIO_SOXR": "0"}):
            self.assertFalse(studio.ffmpeg_has_soxr())
        with mock.patch.dict(os.environ, {"STUDIO_SOXR": "1"}):
            self.assertTrue(studio.ffmpeg_has_soxr())
        studio._SOXR.clear()
        with mock.patch.dict(os.environ, {"STUDIO_SOXR": ""}), mock.patch.object(studio.subprocess, "run", side_effect=OSError("no ffmpeg")):
            self.assertFalse(studio.ffmpeg_has_soxr())  # falls back cleanly
        studio._SOXR.clear()
        with mock.patch.dict(os.environ, {"STUDIO_SOXR": ""}):
            v = studio.ffmpeg_has_soxr()  # the real ffmpeg: whatever it is, a bool and a working filter string
            self.assertIsInstance(v, bool)
            self.assertIn(studio.resample_48k(), ("aresample=48000", "aresample=48000:resampler=soxr"))


class Clean(unittest.TestCase):
    def setUp(self):
        self.root = TMP / "home" / "projects"
        self.root.mkdir(parents=True, exist_ok=True)

    def make_project(self, name):
        pd = self.root / name
        for d in ("render/units", "render/units-draft", "render/pages", "audio/cache", "out", "qa", "assets"):
            (pd / d).mkdir(parents=True, exist_ok=True)
        (pd / "video.json").write_text(json.dumps({"title": "t", "voice": "none", "scenes": [{"say": "Hi.", "visual": {"type": "title", "title": "x"}}]}))
        (pd / "out" / "t.mp4").write_bytes(b"final")
        (pd / "render" / "units-draft" / "abc.mp4").write_bytes(b"draft")
        (pd / "render" / "units" / "old.mp4").write_bytes(b"unit")
        (pd / "render" / "pages" / "p01.html").write_text("x")
        (pd / "audio" / "cache" / "deadbeef.wav").write_bytes(b"phrase")
        (pd / "qa" / "final_01.jpg").write_bytes(b"jpg")
        (pd / "assets" / "a.png").write_bytes(b"png")
        return pd

    def test_project_clean_keeps_finals_spec_narration(self):
        pd = self.make_project("c1")
        studio.cmd_clean(pd)
        self.assertFalse((pd / "render" / "units-draft").exists())
        self.assertFalse((pd / "render" / "units" / "old.mp4").exists())  # not in the (missing) plan
        for keep in ("out/t.mp4", "video.json", "assets/a.png", "render/pages/p01.html"):
            self.assertTrue((pd / keep).exists(), keep)

    def test_all_drops_narration_cache_too(self):
        pd = self.make_project("c2")
        studio.cmd_clean(pd, full=True)
        self.assertFalse((pd / "audio" / "cache").exists())
        self.assertFalse((pd / "render" / "pages").exists())
        self.assertFalse((pd / "qa").exists())
        self.assertTrue((pd / "out" / "t.mp4").exists() and (pd / "video.json").exists() and (pd / "assets" / "a.png").exists())

    def test_dry_run_deletes_nothing(self):
        pd = self.make_project("c3")
        studio.cmd_clean(pd, dry=True, full=True)
        self.assertTrue((pd / "render" / "units-draft" / "abc.mp4").exists() and (pd / "audio" / "cache" / "deadbeef.wav").exists())

    def test_empty_projects(self):
        root = TMP / "emp"; root.mkdir()
        (root / "aborted" / "director").mkdir(parents=True); (root / "aborted" / "director" / "premise.json").write_text("{}")
        (root / "bare").mkdir()
        (root / "has-spec").mkdir(); (root / "has-spec" / "video.json").write_text("{}")
        (root / "has-final" / "out").mkdir(parents=True); (root / "has-final" / "out" / "v.mp4").write_bytes(b"v")
        (root / "empty-out" / "out").mkdir(parents=True)
        (root / "fresh").mkdir(); (root / "fresh" / "note.txt").write_text("being made")
        old = time.time() - 7200
        for d in ("aborted", "bare", "empty-out"):
            for p in [root / d, *(root / d).rglob("*")]:
                os.utime(p, (old, old))
        (root / "link").symlink_to(root / "bare")
        rem, recent = studio.empty_projects(root)
        self.assertEqual(sorted(p.name for p in rem), ["aborted", "bare", "empty-out"])
        self.assertEqual([p.name for p in recent], ["fresh"])
        self.assertEqual(studio.cmd_clean_empty(dry=True, root=root), [])
        self.assertTrue((root / "aborted").exists())
        gone = studio.cmd_clean_empty(root=root)
        self.assertEqual(sorted(p.name for p in gone), ["aborted", "bare", "empty-out"])
        for keep in ("has-spec", "has-final", "fresh"):
            self.assertTrue((root / keep).exists(), keep)
        self.assertTrue((root / "link").is_symlink())

    def test_cli_help_and_args(self):
        import subprocess
        r = subprocess.run([sys.executable, studio.__file__, "clean", "-h"], capture_output=True, text=True, env=os.environ)
        self.assertEqual(r.returncode, 0)
        for s in ("--all", "--empty", "--dry-run", "narration", "project"):
            self.assertIn(s, r.stdout)
        r = subprocess.run([sys.executable, studio.__file__, "clean", "--all"], capture_output=True, text=True, env=os.environ)
        self.assertNotEqual(r.returncode, 0)
        r = subprocess.run([sys.executable, studio.__file__, "clean", "--empty", "--dry-run"], capture_output=True, text=True, env=os.environ)
        self.assertEqual(r.returncode, 0, r.stderr)


class StaleNarration(unittest.TestCase):
    def test_mix_refuses_stale_audio(self):
        pd = TMP / "home" / "projects" / "stale"
        (pd / "render").mkdir(parents=True, exist_ok=True)
        spec = {"title": "s", "voice": "none", "music": {"mood": "none"}, "scenes": [{"say": "One two three.", "visual": {"type": "title", "title": "x"}}]}
        (pd / "video.json").write_text(json.dumps(spec))
        s = studio.resolve_spec(pd)
        tts, plan = studio.tts_plan(s)
        key = studio._tl_key(s, tts, plan)
        (pd / "timeline.json").write_text(json.dumps({"key": key, "scenes": [{}], "chapters": []}))
        (pd / "render" / "plan.json").write_text(json.dumps({"tl_key": key}))
        self.assertIsNone(studio.narration_stale(pd, s))
        spec["scenes"][0]["say"] = "Four five six seven, a longer line now."   # text edited after voicing
        (pd / "video.json").write_text(json.dumps(spec))
        s2 = studio.resolve_spec(pd)
        self.assertIn("narration", studio.narration_stale(pd, s2))
        with self.assertRaises(SystemExit):
            studio.cmd_mix(pd)
        (pd / "video.json").write_text(json.dumps(dict(spec, scenes=[{"say": "One two three.", "visual": {"type": "title", "title": "x"}}])))
        (pd / "render" / "plan.json").write_text(json.dumps({"tl_key": "older"}))
        self.assertIn("older narration", studio.narration_stale(pd, studio.resolve_spec(pd)))

    def test_load_timeline_revoices_instead_of_dying(self):
        pd = TMP / "home" / "projects" / "revoice"
        pd.mkdir(parents=True, exist_ok=True)
        spec = {"title": "s", "voice": {"voice": "af_heart"}, "scenes": [{"say": "Brand new words here.", "visual": {"type": "title", "title": "x"}}]}
        (pd / "video.json").write_text(json.dumps(spec))
        (pd / "timeline.json").write_text(json.dumps({"key": "old", "scenes": [{}], "chapters": []}))
        s = studio.resolve_spec(pd)
        with mock.patch.object(studio, "cmd_tts", return_value={"key": "new"}) as t:
            self.assertEqual(studio.load_timeline(pd, s), {"key": "new"})
            t.assert_called_once()
        with mock.patch.dict(os.environ, {"STUDIO_NO_AUTO_TTS": "1"}), mock.patch.object(studio, "cmd_tts") as t:
            with self.assertRaises(SystemExit):
                studio.load_timeline(pd, s)
            t.assert_not_called()


if __name__ == "__main__":
    unittest.main()
