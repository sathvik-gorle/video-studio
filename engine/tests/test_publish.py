"""Publish layer tests — all against a local mock server; nothing contacts a real platform.

Covers: resumable upload happy path, resume after a dropped chunk, quota error -> failed with a clear message,
duplicate prevention (ledger + queue), agent/TTY refusal for `run` and `connect`, unattended opt-in, secrets file
modes, daily cap / slots, metadata length limits and name/claim filtering, privacy defaults.
Run: ~/VideoStudio/.venv/bin/python engine/tests/test_publish.py"""
import io, json, os, subprocess, sys, tempfile, threading, contextlib
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

tmp = Path(tempfile.mkdtemp(prefix="studio-pub-"))
os.environ["STUDIO_HOME"] = str(tmp / "home")
os.environ.pop("STUDIO_AGENT", None)
ENG = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ENG))
import studio  # noqa: E402
sys.modules.setdefault("studio", studio)
from ext import publish as pub  # noqa: E402

ok = True


def check(c, msg):
    global ok
    ok &= bool(c)
    print(("PASS " if c else "FAIL ") + msg)


# ---------------------------------------------------------------- fixture project (fake mp4 bytes are fine: nothing decodes them)
def make_project(name, size=700_000, title="Why Binary Search Halves the List", seed=b"x"):
    pd = tmp / "home" / "projects" / name
    (pd / "out").mkdir(parents=True, exist_ok=True)
    spec = {"title": title, "mode": "short", "format": "vertical", "scenes": [
        {"say": "Binary search looks at the middle of a sorted list. Each step throws away half."},
        {"say": "So a million items take about twenty steps."}]}
    (pd / "video.json").write_text(json.dumps(spec))
    (pd / "out" / "Video.mp4").write_bytes((seed * size)[:size])
    (pd / "out" / "Video.srt").write_text("1\n00:00:00,000 --> 00:00:01,000\nhi\n")
    return pd


# ---------------------------------------------------------------- mock Google endpoints
class Mock:
    mode = "ok"          # ok | drop | quota
    received = bytearray()
    session_hits = 0
    dropped = False
    inits = 0
    auth_seen = []


class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def _send(self, code, body=b"", headers=None):
        self.send_response(code)
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(n)
        if self.path.startswith("/token"):
            return self._send(200, json.dumps({"access_token": "mock-access", "expires_in": 3600}).encode())
        if self.path.startswith("/upload"):
            Mock.inits += 1
            Mock.auth_seen.append(self.headers.get("Authorization"))
            Mock.meta = json.loads(body)
            Mock.total = int(self.headers["X-Upload-Content-Length"])
            if Mock.mode == "quota":
                err = {"error": {"code": 403, "message": "quota", "errors": [{"reason": "quotaExceeded"}]}}
                return self._send(403, json.dumps(err).encode())
            Mock.received = bytearray()
            return self._send(200, headers={"Location": f"http://127.0.0.1:{self.server.server_address[1]}/session/abc"})
        self._send(404)

    def do_PUT(self):
        n = int(self.headers.get("Content-Length") or 0)
        cr = self.headers.get("Content-Range", "")
        if cr.startswith("bytes */"):
            self.rfile.read(n)
            if len(Mock.received) >= Mock.total:
                return self._send(201, json.dumps({"id": "vid123", "status": {"privacyStatus": Mock.meta["status"]["privacyStatus"]}}).encode())
            h = {"Range": f"bytes=0-{len(Mock.received) - 1}"} if Mock.received else {}
            return self._send(308, headers=h)
        a, b = cr.split(" ")[1].split("/")[0].split("-")
        a, b = int(a), int(b)
        data = self.rfile.read(n)
        Mock.session_hits += 1
        if a != len(Mock.received):
            return self._send(400, b'{"error":{"message":"non-contiguous"}}')
        if Mock.mode == "drop" and not Mock.dropped and Mock.session_hits == 2:
            Mock.received += data[: len(data) // 3]        # server got part of the chunk, then the connection died
            Mock.dropped = True
            self.close_connection = True
            self.connection.shutdown(2)
            return
        Mock.received += data
        if len(Mock.received) >= Mock.total:
            return self._send(201, json.dumps({"id": "vid123", "status": {"privacyStatus": Mock.meta["status"]["privacyStatus"]}}).encode())
        return self._send(308, headers={"Range": f"bytes=0-{len(Mock.received) - 1}"})


srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{srv.server_address[1]}"
pub.YouTube.UPLOAD_URL = base + "/upload/youtube/v3/videos"
pub.YouTube.TOKEN_URL = base + "/token"
pub.YouTube.CHUNK = 256 * 1024
pub.YouTube.RETRY_BASE = 0.01

# ---------------------------------------------------------------- secrets
pub.write_secret("youtube_client.json", {"installed": {"client_id": "cid.apps.googleusercontent.com", "client_secret": "csecret"}})
pub.write_secret("youtube_token.json", {"refresh_token": "mock-refresh", "access_token": None, "expires_at": 0})
sd = tmp / "home" / ".secrets"
check(oct(os.stat(sd).st_mode & 0o777) == "0o700", "secrets dir is 0700")
check(all(oct(os.stat(f).st_mode & 0o777) == "0o600" for f in sd.iterdir()), "secret files are 0600")
os.chmod(sd / "youtube_token.json", 0o644)
try:
    pub.read_secret("youtube_token.json"); loose = False
except pub.PublishError as e:
    loose = "0600" in str(e)
check(loose, "a group/world-readable token file is refused")
os.chmod(sd / "youtube_token.json", 0o600)
old = studio.HOME
studio.HOME = ENG.parent / "x-home"   # secrets would land inside the repo
try:
    pub.secrets_dir(); inrepo = False
except pub.PublishError:
    inrepo = True
studio.HOME = old
check(inrepo and not (ENG.parent / "x-home").exists(), "a secrets dir inside the repo is refused")


def quiet(fn, *a, **k):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        r = fn(*a, **k)
    return r, buf.getvalue()


def add(pd, platforms="youtube", privacy=None, when=None, tty=True):
    ns = type("A", (), {"project": str(pd), "platforms": platforms, "when": when, "privacy": privacy, "no_llm": True})()
    orig = pub.has_tty
    pub.has_tty = lambda: tty
    try:
        return quiet(pub.cmd_queue_add, ns)[1]
    finally:
        pub.has_tty = orig


def item(pid):
    return next(i for i in pub.Store().items() if Path(i["project"]).name == pid and i["platform"] == "youtube")


# ---------------------------------------------------------------- 1. happy path
p1 = make_project("p1")
add(p1)
r, out = quiet(pub.run_queue)
it = item("p1")
check(it["state"] == "uploaded" and it["remote_id"] == "vid123" and bytes(Mock.received) == (p1 / "out/Video.mp4").read_bytes(),
      "resumable upload: chunks reassemble to the exact file, video id stored")
check(Mock.meta["status"] == {"privacyStatus": "private", "selfDeclaredMadeForKids": False, "containsSyntheticMedia": True},
      "defaults: private, not made for kids, synthetic-media disclosure on")
check(Mock.auth_seen[-1] == "Bearer mock-access" and "mock-access" not in out and "mock-refresh" not in out, "token refreshed and never printed")
check(len(Mock.meta["snippet"]["title"]) <= 100, "title within 100 chars")

# ---------------------------------------------------------------- 2. duplicate prevention
o = add(p1)
check("already on youtube" in o and sum(1 for i in pub.Store().items() if i["platform"] == "youtube") == 1, "same file is never re-queued for the same platform")
with pub.Store().locked() as (q, _):    # force a stale duplicate item past the add check
    d = dict(it); d.update(id="dup00001", state="queued", remote_id=None); q["items"].append(d)
inits = Mock.inits
quiet(pub.run_queue)
check(Mock.inits == inits and next(i for i in pub.Store().items() if i["id"] == "dup00001")["state"] == "uploaded",
      "run skips an item whose (platform, sha256) is in the ledger — no second upload")

# ---------------------------------------------------------------- 3. resume after a dropped chunk
p2 = make_project("p2", seed=b"y")
add(p2)
Mock.mode = "drop"; Mock.session_hits = 0
quiet(pub.run_queue)
it = item("p2")
check(Mock.dropped and it["state"] == "uploaded" and bytes(Mock.received) == (p2 / "out/Video.mp4").read_bytes(),
      "dropped connection mid-chunk: status query + resume from the server's Range, file intact")

# ---------------------------------------------------------------- 4. quota error
Mock.mode = "ok"
p3 = make_project("p3", seed=b"z")
add(p3)
Mock.mode = "quota"
_, out = quiet(pub.run_queue)
it = item("p3")
check(it["state"] == "failed" and "quotaExceeded" in it["last_error"] and "100 uploads/day" in it["last_error"],
      "quota error -> failed with a clear message")
Mock.mode = "ok"

# ---------------------------------------------------------------- 5. changed file after queueing
p4 = make_project("p4", seed=b"w")
add(p4)
(p4 / "out/Video.mp4").write_bytes(b"swapped" * 1000)
quiet(pub.run_queue)
check(item("p4")["state"] == "failed" and "changed" in item("p4")["last_error"], "a video swapped after queueing is refused")

# ---------------------------------------------------------------- 6. privacy rules
p5 = make_project("p5", seed=b"v")
add(p5, privacy="public", tty=False)
check(item("p5")["privacy"] == "private", "public requested without a terminal is downgraded to private")
quiet(pub.cmd_queue_remove, type("A", (), {"target": "p5", "force": False})())
check(not any(Path(i["project"]).name == "p5" for i in pub.Store().items()), "queue remove by project name")
p6 = make_project("p6", seed=b"u")
when = (datetime.now(timezone.utc) + timedelta(days=2)).replace(microsecond=0)
add(p6, privacy="public", when=when.isoformat())
quiet(pub.run_queue)
check(Mock.meta["status"].get("publishAt") == pub.iso(when) and Mock.meta["status"]["privacyStatus"] == "private",
      "explicit --privacy public --when: uploaded private with publishAt (YouTube schedules it)")

# ---------------------------------------------------------------- 7. daily cap + slots
for k in range(5):
    add(make_project(f"cap{k}", seed=bytes([65 + k])))
r, out = quiet(pub.run_queue)
today = datetime.now().astimezone().date()
n_today = pub.posted_on("youtube", today, pub.Store().items(), pub.Store().ledger())
check(n_today == 3 and "daily cap" in out, f"daily cap 3/day enforced ({n_today} today)")
with pub.Store().locked() as (q, led):
    s1 = pub.next_slot("youtube", q["items"], led["uploads"])
check(s1.astimezone().date() > today, "next-slot skips a full day")
prefs = tmp / "home" / "prefs.json"
prefs.write_text(json.dumps({"publish": {"daily_cap": {"youtube": 10}, "slots": ["07:30"]}}))
check(pub.cap_for("youtube") == 10 and pub.slots() == [(7, 30)], "cap and slots configurable in prefs.json")
prefs.write_text("{}")

# ---------------------------------------------------------------- 8. metadata limits and filters
long_title = "A " + "very " * 60 + "long title"
p9 = make_project("p9", title=long_title)
m = pub.get_meta(p9, use_llm=False)
check(len(m["youtube"]["title"]) <= 100 and len(m["youtube"]["description"]) <= 5000 and len(m["x"]["caption"]) <= 280
      and all(len(m[p]["caption"]) <= pub.LIMITS[p]["caption"] for p in ("tiktok", "instagram", "pinterest", "snapchat")),
      "per-platform length limits hold")
check(sum(len(t) + 1 for t in m["youtube"]["tags"]) <= 501, "YouTube tags within 500 chars")
check(all(pub.DISCLOSURE in m[p].get("caption", m[p].get("description", "")) for p in ("youtube", "tiktok", "instagram")),
      "AI disclosure line in every caption")
src = pub._words("binary search halves the list")
check(not pub._safe_field("Elon Musk explains binary search", src), "names not in the script are rejected")
check(not pub._safe_field("You won't believe binary search", src), "clickbait phrasing is rejected")
check(pub._safe_field("Binary search halves the list.", src), "plain honest text passes")
orig = pub.llm_meta
pub.llm_meta = lambda spec, script, log=print: {"title": "MrBeast reacts to binary search", "hook": "x", "description": "Guaranteed results!",
                                                  "hashtags": ["nike", "binary", "search"], "pinned_comment": "Which step surprised you?"}
m = pub.get_meta(p1, refresh=True, use_llm=True)
pub.llm_meta = orig
check(m["youtube"]["title"] == "Why Binary Search Halves the List" and "nike" not in m["youtube"]["tags"] and "Guaranteed" not in m["youtube"]["description"],
      "unsafe model output falls back to the template per field; brand hashtag dropped")

# ---------------------------------------------------------------- 9. agent / TTY refusal (real subprocesses, no TTY)
env = dict(os.environ)
r = subprocess.run([sys.executable, studio.__file__, "publish", "run"], stdin=subprocess.DEVNULL, capture_output=True, text=True, env=env)
check(r.returncode != 0 and "terminal" in r.stderr, "`publish run` refuses without a TTY")
r = subprocess.run([sys.executable, studio.__file__, "publish", "connect", "youtube"], stdin=subprocess.DEVNULL, capture_output=True, text=True, env=env)
check(r.returncode != 0 and "terminal" in r.stderr, "`publish connect` refuses without a TTY")
r = subprocess.run([sys.executable, studio.__file__, "publish", "run", "--dry-run"], stdin=subprocess.DEVNULL, capture_output=True, text=True, env=env)
check(r.returncode == 0, "`publish run --dry-run` works without a TTY")
os.environ["STUDIO_AGENT"] = "1"
orig = pub.has_tty
pub.has_tty = lambda: True
for fn, nm in ((lambda: pub.gate("run", allow_unattended=True), "run"), (lambda: pub.gate("connect"), "connect")):
    try:
        fn(); refused = False
    except SystemExit:
        refused = True
    check(refused, f"STUDIO_AGENT refuses `{nm}` even with a TTY")
pub.has_tty = orig
del os.environ["STUDIO_AGENT"]
# unattended: pref alone is not enough; pref + terminal-written marker is; STUDIO_AGENT always wins
prefs.write_text(json.dumps({"publish": {"unattended": True}}))
check(not pub.unattended_ok(), "unattended pref without the terminal-written marker is not enough")
pub.write_secret("unattended.json", {"enabled": True})
check(pub.unattended_ok(), "pref + marker enables unattended posting")
r = subprocess.run([sys.executable, studio.__file__, "publish", "run", "--limit", "0"], stdin=subprocess.DEVNULL, capture_output=True, text=True, env=env)
check(r.returncode == 0, "unattended `publish run` (launchd-style, no TTY) is allowed after opt-in")
r = subprocess.run([sys.executable, studio.__file__, "publish", "run"], stdin=subprocess.DEVNULL, capture_output=True, text=True, env=dict(env, STUDIO_AGENT="1"))
check(r.returncode != 0 and "agent" in r.stderr, "STUDIO_AGENT refuses even with unattended on")
prefs.write_text("{}")

# ---------------------------------------------------------------- 10. manual platforms + no secrets in queue/meta/logs
pt = make_project("pt", seed=b"t")
add(pt, platforms="tiktok,ig")
quiet(pub.run_queue)
nu = [i for i in pub.Store().items() if Path(i["project"]).name == "pt"]
check(all(i["state"] == "needs-user" and i["open_url"].startswith("https://") and Path(i["pack"], "tiktok.txt").exists() or
          i["platform"] == "instagram" and i["state"] == "needs-user" for i in nu) and len(nu) == 2,
      "TikTok/Instagram: pack exported, item needs-user with the upload page URL")
blob = "".join(p.read_text(errors="ignore") for p in (tmp / "home").rglob("*") if p.is_file() and ".secrets" not in p.parts and p.suffix in (".json", ".txt", ""))
check("csecret" not in blob and "mock-refresh" not in blob and "mock-access" not in blob, "no secret appears outside .secrets")
check(oct(os.stat(tmp / "home" / "publish" / "queue.json").st_mode & 0o777) == "0o600", "queue.json is 0600")

srv.shutdown()
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
