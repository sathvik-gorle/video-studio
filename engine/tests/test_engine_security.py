"""Security tests: forged in-project trust marker ignored; trust is HMAC'd outside the project; clean never
deletes through symlinks. Uses a temp STUDIO_HOME so the user's real trust store is untouched."""
import os, sys, json, subprocess, tempfile, hashlib
from pathlib import Path
tmp = Path(tempfile.mkdtemp(prefix="studio-sec-"))
os.environ["STUDIO_HOME"] = str(tmp / "home")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import studio
ok = True
def check(c, msg):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + msg)
pd = tmp / "home" / "projects" / "p"; pd.mkdir(parents=True)
(pd / "video.json").write_text(json.dumps({"title": "t", "allowScripts": True, "scenes": [{"say": "hi", "visual": {"type": "html", "js": "1"}}]}))
# 1. forged legacy marker with the correct digest
(pd / ".studio-trust").write_text(studio.spec_digest(pd) + "\n")
check(not studio.trust_state(pd)["trusted"], "forged in-project .studio-trust (correct digest) is ignored")
# forged store entry without the secret key
d = studio._trust_dir(); d.mkdir(parents=True, mode=0o700)
f = d / "trust.json"; fd = os.open(f, os.O_WRONLY | os.O_CREAT, 0o600); os.write(fd, json.dumps({str(pd.resolve()): hashlib.sha256(studio.spec_digest(pd).encode()).hexdigest()}).encode()); os.close(fd)
check(not studio.trust_state(pd)["trusted"], "store entry not HMAC'd with the user key is rejected")
# non-tty refusal, then --yes
r = subprocess.run([sys.executable, studio.__file__, "trust", str(pd)], stdin=subprocess.DEVNULL, capture_output=True, text=True, env=os.environ)
check(r.returncode != 0 and "terminal" in (r.stdout + r.stderr), "`studio trust` refuses without a TTY")
r = subprocess.run([sys.executable, studio.__file__, "trust", str(pd), "--yes"], stdin=subprocess.DEVNULL, capture_output=True, text=True, env=os.environ)
check(r.returncode != 0 and not studio.trust_state(pd)["trusted"], "`studio trust --yes` also refuses without a TTY (agents, automation)")
check(not studio._has_tty(), "no TTY here, so --allow-scripts would be ignored")
_tty = studio._has_tty; studio._has_tty = lambda: True          # stand in for a person at a terminal
os.environ["STUDIO_AGENT"] = "1"
check(not _tty(), "STUDIO_AGENT marks an agent session as not a terminal")
del os.environ["STUDIO_AGENT"]
studio.cmd_trust(pd, True, yes=True)
studio._has_tty = _tty
check(studio.trust_state(pd)["trusted"], "trusted via store after a terminal `trust --yes`")
check(oct(os.stat(d).st_mode & 0o777) == "0o700" and oct(os.stat(d / "key").st_mode & 0o777) == "0o600" and oct(os.stat(f).st_mode & 0o777) == "0o600", "store dir 0700, key/trust.json 0600")
(pd / "video.json").write_text((pd / "video.json").read_text().replace('"hi"', '"hi there"'))
check(not studio.trust_state(pd)["trusted"] and studio.trust_state(pd)["stale"], "spec edit voids trust")
# STUDIO_HOME inside the project
old = studio.HOME; studio.HOME = pd / "x"
check(not studio._trust_store_ok(pd) and not studio.trust_state(pd)["trusted"], "trust store inside the project is refused")
studio.HOME = old
# 2. clean through symlinks
outside = tmp / "outside"; (outside / "sub").mkdir(parents=True)
for n in ("a.mp4", "b.json", "x.part.mp4", "sub/c.mp4"):
    (outside / n).write_text("keep")
(pd / "render").mkdir()
os.symlink(outside, pd / "render" / "units")
(pd / "render" / "plan.json").write_text(json.dumps({"units": [{"key": "zzz"}]}))
(pd / "audio").mkdir(); os.symlink(outside, pd / "audio" / "music_cache"); os.symlink(outside, pd / "qa")
os.symlink(outside / "a.mp4", pd / "render" / "video.mp4")
studio.cmd_clean(pd, "0d", dry=False)
check(all((outside / n).exists() for n in ("a.mp4", "b.json", "x.part.mp4", "sub/c.mp4")), "symlinked render/units, music_cache, qa targets left intact")
check(not studio.safe_rm(pd, outside / "a.mp4") and (outside / "a.mp4").exists(), "safe_rm refuses a path outside the project")
check(not studio.safe_rm(pd, pd / "render" / "units" / "a.mp4") and (outside / "a.mp4").exists(), "safe_rm refuses a path behind a symlinked dir")
check(studio.safe_rm(pd, pd / "render" / "units") and not os.path.lexists(pd / "render" / "units") and (outside / "a.mp4").exists(), "a symlink inside the project is unlinked, target kept")
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
