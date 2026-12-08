"""Release layer tests - synthetic videos from ffmpeg lavfi, a temp STUDIO_HOME, a local mock server. No network.

Covers: platform text limits + hashtag hygiene, the TikTok 61 s rule (flag, never pad), over-limit trims, check
detections (dead time, late hook, text in the bottom band, clean control), variation score, stats import/math/report,
YouTube Analytics adapter against a mock, refusal of `stats pull` under STUDIO_AGENT / without a TTY, path safety,
--json output.
Run: ~/VideoStudio/.venv/bin/python engine/tests/test_release.py"""
import json, os, subprocess, sys, tempfile, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

tmp = Path(tempfile.mkdtemp(prefix="studio-rel-"))
os.environ["STUDIO_HOME"] = str(tmp / "home")
os.environ.pop("STUDIO_AGENT", None)
ENG = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ENG))
import studio  # noqa: E402
sys.modules.setdefault("studio", studio)
from ext import release as rel  # noqa: E402
from ext import publish as pub  # noqa: E402
from release import checks, limits, media, stats, text  # noqa: E402
from release.project import Project  # noqa: E402

ok = True


def check(c, msg):
    global ok
    ok &= bool(c)
    print(("PASS " if c else "FAIL ") + msg, flush=True)


PROJ = Path(os.environ["STUDIO_HOME"]) / "projects"
PROJ.mkdir(parents=True)
W, H = 270, 480


def ff(args):
    r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y"] + args, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-800:]


def overlay_png(path, text_, w=W, h=H, y=0.88):
    from PIL import Image, ImageDraw, ImageFont
    from release import art
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    f = art.font(30)
    tw = d.textlength(text_, font=f)
    d.text(((w - tw) / 2, h * y), text_, font=f, fill="white", stroke_width=3, stroke_fill="black")
    im.save(path)


def make_video(path, dur, freeze=None, text_png=None, fps=15):
    """A moving square over flat grey + a tone. freeze=(a, b) holds frames a..b seconds; text_png overlays a still."""
    path.parent.mkdir(parents=True, exist_ok=True)
    inputs = ["-f", "lavfi", "-i", f"color=c=0x707070:s={W}x{H}:r={fps}:d={dur}",
              "-f", "lavfi", "-i", f"color=c=0xf0e0c0:s=140x140:r={fps}:d={dur}",
              "-f", "lavfi", "-i", f"sine=frequency=330:sample_rate=48000:duration={dur}"]
    fc = f"[0:v][1:v]overlay=x='{(W - 140) // 2}+60*sin(t*5)':y='{H // 3}+80*sin(t*4)'[v0]"
    last = "v0"
    if text_png:
        inputs += ["-loop", "1", "-i", str(text_png)]
        fc += f";[{last}][3:v]overlay=0:0:shortest=1[v1]"
        last = "v1"
    if freeze:
        a, b = int(freeze[0] * fps), int(freeze[1] * fps)
        fc += f";[{last}]split[fa][fb];[fa][fb]freezeframes=first={a + 1}:last={b}:replace={a}[vf]"
        last = "vf"
    fc += f";[2:a]volume=0.6[a]"
    ff(inputs + ["-filter_complex", fc, "-map", f"[{last}]", "-map", "[a]", "-t", str(dur), "-c:v", "libx264",
                 "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(path)])


def make_project(name, dur, first=0.2, script=None, caption=None, freeze=None, text_png=None, spec_extra=None):
    pd = PROJ / name
    sents = script or ["Binary search looks at the middle of a sorted list.", "Each step throws away half of the list.",
                       "So a million items take about twenty steps.", "That is why it is logarithmic.",
                       "Halving beats scanning every single time.", "Try it on a phone book tonight."]
    step = max(0.8, (dur - first - 0.3) / len(sents))
    scenes = []
    t = first
    for i, s in enumerate(sents):
        scenes.append({"id": f"s{i}", "start": 0.0 if i == 0 else round(t - 0.05, 3), "dur": step,
                       "phrases": [{"text": s, "start": first if i == 0 else 0.05, "end": (first if i == 0 else 0.05) + step * 0.8}],
                       "lines": [{"words": [{"w": s.split()[0], "s": first if i == 0 else 0.05, "e": 0.4}]}]})
        t += step
    spec = {"title": "Why Binary Search Is Fast", "mode": "short", "format": "vertical",
            "scenes": [{"say": s} for s in sents]}
    spec.update(spec_extra or {})
    pd.mkdir(parents=True, exist_ok=True)
    (pd / "video.json").write_text(json.dumps(spec))
    (pd / "timeline.json").write_text(json.dumps({"total": dur, "scenes": scenes}))
    if caption:
        (pd / "director").mkdir(exist_ok=True)
        (pd / "director" / "caption.json").write_text(json.dumps(caption))
    make_video(pd / "out" / "Video.mp4", dur, freeze=freeze, text_png=text_png)
    return pd


class Args:
    def __init__(self, **kw):
        self.__dict__.update({"platforms": None, "loop_trim": False, "no_video": False, "llm": "off", "json": False}, **kw)


def prepare(pd, **kw):
    rel._JSON["on"] = False
    rel.cmd_prepare(Args(project=str(pd), **kw))
    return json.loads((pd / "release" / "release.json").read_text())


def run_check(pd, **kw):
    rel._JSON["on"] = False
    rel.cmd_check(Args(project=str(pd), **kw))
    return {c["id"]: c for c in json.loads((pd / "release" / "check.json").read_text())["checks"]}


# ---------------------------------------------------------------- 1. text limits + hashtag hygiene
long_cap = "Binary search halves the list every step 😀 " * 150
pd = make_project("t-text", 6, caption={"caption": long_cap, "hashtags": ["fyp", "viral", "binary", "search", "foryou", "logarithmic", "algorithms", "halving", "xyzbca"]})
r = prepare(pd)
for p, v in r["platforms"].items():
    L = limits.PLATFORMS[p]
    n = text.utf16_len(v["caption"]) if p == "tiktok" else len(v["caption"])
    check(n <= L["caption"], f"{p}: caption {n} <= {L['caption']} characters")
    lo, hi = L["tags"]
    check(1 <= len(v["hashtags"]) <= 5 and len(v["hashtags"]) <= hi, f"{p}: {len(v['hashtags'])} hashtags (platform max {hi}, never > 5)")
    check(not (set(v["hashtags"]) & limits.SPAM_TAGS), f"{p}: no spam/bait hashtags ({v['hashtags']})")
    if v.get("title"):
        check(len(v["title"]) <= L["title"], f"{p}: title within {L['title']}")
    check(v["ai_disclosure"] == bool(L["disclosure"]), f"{p}: disclosure flag matches platform")
check(r["platforms"]["yt"]["hashtags"][:2] == ["binary", "search"], "specific tags the video says come first")
check(len(r["carousel"]["slides"]) == 6 and (pd / r["carousel"]["slides"][0]["file"]).exists(), "6 carousel slides written")
from PIL import Image
check(Image.open(pd / r["carousel"]["slides"][0]["file"]).size == (1080, 1350), "carousel slide is 1080x1350")
check(Image.open(pd / r["cover"]["files"]["9x16"]).size == (1080, 1920) and Image.open(pd / r["cover"]["files"]["4x5"]).size == (1080, 1350), "cover 9:16 and 4:5 exported")
th = (pd / "release" / "thread.txt").read_text().split("\n\n")
check(all(len(x) <= 280 for x in th) and th[0].startswith("1/"), "thread posts numbered and <= 280 chars")
vi = media.probe(pd / r["platforms"]["yt"]["video"]["file"])
check(vi["faststart"] and r["platforms"]["yt"]["video"]["stream_copy"], "variant is stream-copied with faststart")
pm = json.loads((pd / "release" / "publish_meta.json").read_text())
check(set(pm) == {"youtube", "tiktok", "instagram", "facebook", "x"} and pm["youtube"]["contains_synthetic_media"], "publish.py meta adapter shape")

# ---------------------------------------------------------------- 2. 61 s rule + over-limit trims
pd62 = make_project("t-62", 95)
r = prepare(pd62, platforms="tiktok,fb,x")
tk = r["platforms"]["tiktok"]["video"]
check(tk["payable"] is True and abs(tk["duration"] - 95) < 0.5, "95 s master: TikTok payable, not altered")
check(r["platforms"]["fb"]["video"]["duration"] <= 90 and r["platforms"]["fb"]["video"]["status"] == "warn", "Facebook Reels trimmed to <= 90 s at a boundary")
check(abs(r["platforms"]["x"]["video"]["duration"] - 95) < 0.5, "X: 95 s fits its 140 s limit, untouched")
r = prepare(pd, platforms="tiktok")
tk = r["platforms"]["tiktok"]["video"]
check(tk["payable"] is False and abs(tk["duration"] - 6) < 0.3, "6 s master: not payable and NOT padded")
check(any("61 s rule" in n for n in tk["notes"]), "61 s shortfall reported")

# ---------------------------------------------------------------- 3. check detections
png = tmp / "bottom.png"
overlay_png(png, "FOLLOW FOR MORE")
good = make_project("t-good", 8)
dead = make_project("t-dead", 8, freeze=(2.0, 5.5))
late = make_project("t-late", 8, first=1.2)
band = make_project("t-band", 8, text_png=png)
for p in (good, dead, late, band):
    prepare(p, no_video=True)
cg, cd, cl, cb = run_check(good), run_check(dead), run_check(late), run_check(band)
check(cg["dead_time"]["status"] == "pass", f"clean video: dead time passes ({cg['dead_time']['value']}s)")
check(cd["dead_time"]["status"] == "fail" and cd["dead_time"]["value"] > 3, f"frozen 3.5 s: dead time fails ({cd['dead_time']['value']}s)")
check(cg["hook_speech"]["status"] == "pass" and cl["hook_speech"]["status"] == "fail", f"late hook detected ({cl['hook_speech']['value']}s)")
check(cg["safe_bottom"]["status"] == "pass", "clean video: bottom band clear")
check(cb["safe_bottom"]["status"] == "fail", f"text in bottom band flagged ({cb['safe_bottom']['detail']})")
check(cg["hook_motion"]["status"] == "pass", "moving subject counts as motion in the first 2 s")
check(cg["disclosure"]["status"] == "pass", "disclosure flag present after prepare")
check(cg["loudness"]["value"] is not None and "silence_gaps" in cg, "loudness and silence measured")
check("loop_seam" in cg and 0 <= cg["loop_seam"]["value"] <= 1, "loop seam similarity in 0..1")
md = (good / "release" / "check.md").read_text()
check("| PASS |" in md and "Dead time" in md, "check.md written with statuses and numbers")
cap = make_project("t-capy", 4, spec_extra={"captionY": 0.9})
check(checks.safe_zone_checks(Project(cap), checks.Analysis(cap / "out" / "Video.mp4", media.probe(cap / "out" / "Video.mp4")), ["tiktok"])[-1]["status"] == "fail",
      "captionY 0.9 puts engine captions in the bottom band")

# ---------------------------------------------------------------- 4. variation score
a = {"features": {"style": "rule-town", "title_pattern": "in this town …6w", "set": "street", "cast": "kid", "music": "town", "length": "30-60s", "hook": "rule"},
     "grams": checks.grams("in this town every door must be thanked before you open it or it slams")}
b = {"features": dict(a["features"]), "grams": checks.grams("in this town every door must be thanked before you open it or it bites")}
c = {"features": {"style": "explainer", "title_pattern": "why binary search …5w", "set": "", "cast": "", "music": "focus", "length": "3-10min", "hook": "question"},
     "grams": checks.grams("binary search looks at the middle of a sorted list and throws away half")}
sab, _ = checks.similarity(a, b)
sac, _ = checks.similarity(a, c)
check(sab >= 0.8 and sac < 0.2, f"similarity: template twin {sab:.2f}, unrelated {sac:.2f}")
check(checks.variation_check(a, [{"project": "twin", **b}])["status"] == "warn", "too-similar release warns")
check(checks.variation_check(a, [{"project": "other", **c}])["status"] == "pass", "different release passes")
hist = rel.history("t-good")
check(len(hist) >= 3 and all(h["project"] != "t-good" for h in hist), "history reads other projects' release.json, not itself")
check(cd["variation"]["status"] == "warn", "same-template synthetic projects flagged as repetitive")

# ---------------------------------------------------------------- 5. stats import + math + report
csvt = ("Content,Video title,Views,Average view duration,Average percentage viewed (%),Likes,Shares,Subscribers gained\n"
        "Total,,300,,,,,\n"
        "abc123,One,1000,0:00:30,50,40,10,5\n"
        "def456,Two,3000,0:00:20,25,60,30,3\n")
rows = stats.parse_text(csvt, {"project": "t-good", "platform": "yt"})
check(len(rows) == 2 and rows[0]["avg_view_duration"] == 30 and rows[1]["avg_view_pct"] == 25, "CSV export parsed (Total row skipped, h:mm:ss)")
kv = "project=t-dead platform=tiktok video_id=777 views=2k reach=1500 shares=30 saves=15 follows=4 avg_view_pct=40\n"
rows2 = stats.parse_text(kv)
check(rows2[0]["views"] == 2000 and rows2[0]["platform"] == "tiktok", "key=value line parsed (2k -> 2000)")
for bad in ("project=../x platform=yt video_id=1 views=1", "project=ok platform=myspace video_id=1 views=1", "project=ok platform=yt video_id=1 avg_view_pct=150"):
    try:
        stats.parse_text(bad)
        check(False, f"rejects bad record {bad!r}")
    except stats.StatsError:
        check(True, f"rejects bad record {bad[:40]!r}")
con = stats.connect(Path(os.environ["STUDIO_HOME"]))
stats.upsert(con, rows, "t")
stats.upsert(con, rows2, "t")
stats.upsert(con, stats.parse_text("project=t-good platform=yt video_id=abc123 views=1200 avg_view_pct=50 shares=10 subscribers=6"), "t")
allr = stats.all_rows(con)
check(len(allr) == 3, "upsert keyed by (project, platform, video id)")
g = stats.group_stats(allr, ["platform"], {})
yt = g["platform"]["yt"]
check(abs(yt["hold"] - 0.375) < 1e-9, f"hold = mean avg-view % ({yt['hold']})")
check(abs(yt["shares_per_reach"] - 40 / 4200) < 1e-9, "shares per reach pooled (40/4200)")
check(abs(yt["follows_per_1k"] - 1000 * 9 / 4200) < 1e-9, "follows per 1k views pooled")
tk = g["platform"]["tiktok"]
check(abs(tk["saves_per_reach"] - 0.01) < 1e-9 and abs(tk["shares_per_reach"] - 0.02) < 1e-9, "TikTok rates use reach when given")
check(yt["low_n"] and tk["low_n"], "n < 10 flagged")
learn_before = json.dumps(studio.learn_notes()) if hasattr(studio, "learn_notes") else ""
rel._JSON["on"] = False
rel.cmd_stats_report(Args())
rp = Path(os.environ["STUDIO_HOME"]) / "publish" / "report.md"
txt = rp.read_text()
check("fewer than 10" in txt and "hold" in txt, "report.md written with the low-n warning")
check((json.dumps(studio.learn_notes()) if hasattr(studio, "learn_notes") else "") == learn_before, "report does not write lessons")
les = stats.lessons({"hook_type": {"question": {"hold": .6, "n": 12}, "statement": {"hold": .3, "n": 11}}})
check(les and les[0]["better"] == "question" and "studio learn add" in les[0]["command"] and not les[0]["tentative"], "lesson suggestion text + command")

# ---------------------------------------------------------------- 6. YouTube Analytics adapter (mock) + refusal
class MockH(BaseHTTPRequestHandler):
    seen = []

    def log_message(self, *a):
        pass

    def do_GET(self):
        MockH.seen.append((self.path, self.headers.get("Authorization")))
        if "forbid" in self.path:
            self.send_response(403); self.end_headers(); return
        body = json.dumps({"columnHeaders": [{"name": n} for n in ["video"] + stats.YT_METRICS],
                           "rows": [["abc123", 900, 700, 31, 48.5, 20, 3, 7, 2]]}).encode()
        self.send_response(200); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)


srv = ThreadingHTTPServer(("127.0.0.1", 0), MockH)
threading.Thread(target=srv.serve_forever, daemon=True).start()
stats.YT_ANALYTICS_URL = f"http://127.0.0.1:{srv.server_address[1]}/v2/reports"
got = stats.youtube_pull(["abc123"], lambda: "tok-SECRET", lambda m, u, h: pub.request(m, u, h))
check(got["abc123"]["engaged_views"] == 700 and got["abc123"]["avg_view_pct"] == 48.5 and got["abc123"]["follows"] == 2, "analytics rows mapped to metrics")
check("ids=channel%3D%3DMINE" in MockH.seen[0][0] and "dimensions=video" in MockH.seen[0][0] and "filters=video%3D%3Dabc123" in MockH.seen[0][0], "documented query parameters sent")
stats.YT_ANALYTICS_URL = f"http://127.0.0.1:{srv.server_address[1]}/forbid"
try:
    stats.youtube_pull(["abc123"], lambda: "tok-SECRET", lambda m, u, h: pub.request(m, u, h))
    check(False, "403 raises")
except stats.StatsError as e:
    check("scope" in str(e) and "SECRET" not in str(e), "403 explains the missing scope and never shows the token")
try:
    pub.request("GET", "https://evil.example.com/v2/reports", {})
    check(False, "foreign host refused")
except pub.PublishError:
    check(True, "publish.request refuses non-Google hosts (token never sent elsewhere)")

env = dict(os.environ, STUDIO_AGENT="1")
r = subprocess.run([sys.executable, studio.__file__, "release", "stats", "pull"], stdin=subprocess.DEVNULL, capture_output=True, text=True, env=env)
check(r.returncode != 0 and "agent" in (r.stdout + r.stderr), "`stats pull` refuses under STUDIO_AGENT")
env.pop("STUDIO_AGENT")
r = subprocess.run([sys.executable, studio.__file__, "release", "stats", "pull", "--json"], stdin=subprocess.DEVNULL, capture_output=True, text=True, env=env)
check(r.returncode != 0 and "terminal" in r.stdout and json.loads(r.stdout)["ok"] is False, "`stats pull` refuses without a TTY (JSON error)")

# ---------------------------------------------------------------- 7. path safety + JSON mode
outside = tmp / "outside.txt"
outside.write_text("keep")
(good / "release" / "yt").mkdir(parents=True, exist_ok=True)
tgt = good / "release" / "yt" / "post.txt"
tgt.unlink(missing_ok=True)
tgt.symlink_to(outside)
prepare(good, no_video=True, platforms="yt")
check(outside.read_text() == "keep" and not tgt.is_symlink(), "a planted symlink in release/ is replaced, never written through")
evil = PROJ / "t-evil"
(evil / "out").mkdir(parents=True)
(evil / "video.json").write_text("{}")
os.symlink(tmp, evil / "release")
make_video(evil / "out" / "Video.mp4", 3)
r = subprocess.run([sys.executable, studio.__file__, "release", "prepare", str(evil), "--no-video", "--json"], capture_output=True, text=True, env=env)
check(r.returncode != 0 and "symlink" in json.loads(r.stdout)["error"], "release/ as a symlink is refused")
try:
    rel.project("../../etc")
    check(False, "bad project name refused")
except rel.ReleaseError:
    check(True, "bad project name refused")
r = subprocess.run([sys.executable, studio.__file__, "release", "check", str(good), "--json"], capture_output=True, text=True, env=env)
try:
    j = json.loads(r.stdout)
    check(j["ok"] and j["schema"] == 1 and j["status"] in ("pass", "warn", "fail") and isinstance(j["checks"], list), "check --json: one clean JSON object")
except ValueError:
    check(False, "check --json: stdout is not JSON: " + r.stdout[:200])
r = subprocess.run([sys.executable, studio.__file__, "release", "stats", "import", "--text", "project=t-good platform=ig video_id=9 views=10 saves=1", "--json"], capture_output=True, text=True, env=env)
check(r.returncode == 0 and json.loads(r.stdout)["imported"] == 1, "stats import --json")

srv.shutdown()
print("\nALL PASS" if ok else "\nSOME FAILED")
sys.exit(0 if ok else 1)
