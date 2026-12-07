"""Job manager: queue, detached execution, progress parsing, cancel and resume (survives app restarts)."""
import json, os, re, signal, subprocess, sys, threading, time, uuid
from pathlib import Path

from . import core

STAGES = ["ingest", "plan", "script", "tts", "build", "preview", "render", "music", "mix", "qa"]
# `studio make` and friends don't print [[progress]] lines; infer stages from their log lines.
LOG_STAGES = [
    (re.compile(r"\[studio\] voice engine:"), "tts", 8, "Voicing the narration"),
    (re.compile(r"\[studio\] narration:"), "tts", 20, "Narration ready"),
    (re.compile(r"\[studio\] built "), "build", 24, "Built the scenes"),
    (re.compile(r"\[studio\] preview:"), "preview", 32, "Checked layout stills"),
    (re.compile(r"\[studio\] rendering (\d+) frames"), "render", 36, "Rendering frames"),
    (re.compile(r"\[studio\] video rendered"), "render", 82, "Frames rendered"),
    (re.compile(r"\[studio\] music:"), "music", 86, "Music bed ready"),
    (re.compile(r"\[studio\] final:"), "mix", 92, "Mixed and encoded"),
    (re.compile(r"^# QA report"), "qa", 96, "Quality checks"),
    (re.compile(r"\[studio\] done in"), "done", 100, "Done"),
]
PROJ_RE = re.compile(r"project:\s+(/.+?)(?:\s{2,}\w+:.*)?$")
PROG_RE = re.compile(r"^\[\[progress\]\]\s*(\{.*\})\s*$")
DONE_RE = re.compile(r"^\[\[done\]\]\s*(\{.*\})\s*$")


class Jobs:
    def __init__(self, on_project=None):
        self.on_project = on_project  # called when a job's real project folder becomes known
        self.lock = threading.RLock()
        self.jobs = {}
        self._parse_cache = {}  # id -> (offset, state)
        for d in sorted(core.JOBS.glob("*")):
            j = core.read_json(d / "job.json")
            if j and j.get("id"):
                self.jobs[j["id"]] = j
        self._recover()
        threading.Thread(target=self._loop, daemon=True, name="jobs").start()

    # -------------------------------------------------------------- persistence
    def _dir(self, jid):
        return core.JOBS / jid

    def _save(self, j):
        core.write_json(self._dir(j["id"]) / "job.json", j)

    def _recover(self):
        """After an app restart: re-attach to jobs still running, mark the rest finished or interrupted."""
        for j in self.jobs.values():
            if j["status"] == "running":
                self._refresh_status(j)

    # -------------------------------------------------------------- public API
    def create(self, kind, argv, title, mode=None, project=None, meta=None, front=False):
        jid = time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6]
        j = {"id": jid, "kind": kind, "argv": [str(a) for a in argv], "title": title, "mode": mode,
             "project": project, "meta": meta or {}, "status": "queued", "created": time.time(),
             "started": None, "ended": None, "pid": None, "exit": None, "cwd": str(core.HOME), "attempt": 1}
        self._dir(jid).mkdir(parents=True, exist_ok=True)
        (self._dir(jid) / "log.txt").touch()
        with self.lock:
            self.jobs[jid] = j
            self._save(j)
        return self.view(jid)

    def list(self):
        with self.lock:
            ids = sorted(self.jobs, reverse=True)
        return [self.view(i, log=False) for i in ids]

    def view(self, jid, log=True, since=0):
        with self.lock:
            j = self.jobs.get(jid)
            if not j:
                return None
            self._refresh_status(j)
            st = self._parse(j)
            if st.get("project") and j.get("project") != st["project"]:
                j["project"] = st["project"]
                self._save(j)
                if self.on_project:
                    self.on_project(j)
            v = {k: j[k] for k in ("id", "kind", "title", "mode", "project", "status", "created", "started", "ended", "exit", "attempt")}
            v["argv_display"] = [Path(j["argv"][1]).name if i == 1 else a for i, a in enumerate(j["argv"])][1:]
            v.update({"stage": st["stage"], "pct": st["pct"], "msg": st["msg"], "stages": st["stages"],
                      "result": st["result"] or j.get("result"), "project": j.get("project")})
            v["error"] = st["error"] if j["status"] in ("failed", "interrupted") else None
            v["stage_list"] = self.stage_list(j, st)
        if log:
            v["log"], v["log_offset"] = self.tail(jid, since)
        return v

    def tail(self, jid, since=0, max_bytes=64000):
        f = self._dir(jid) / "log.txt"
        try:
            size = f.stat().st_size
        except OSError:
            return "", 0
        since = int(since or 0)
        if since <= 0 or since > size:
            since = max(0, size - max_bytes)
        with open(f, "rb") as fh:
            fh.seek(since)
            data = fh.read(max_bytes * 4)
        return _clean(data.decode("utf-8", "replace")), since + len(data)

    def cancel(self, jid):
        with self.lock:
            j = self.jobs.get(jid)
            if not j:
                return False
            if j["status"] == "queued":
                j["status"] = "cancelled"; j["ended"] = time.time(); self._save(j); return True
            if j["status"] != "running":
                return False
            j["cancel_requested"] = True
            self._save(j)
            pid = j.get("pid")
        if pid and _alive(pid):
            try:
                os.killpg(pid, signal.SIGTERM)
            except Exception:
                try:
                    os.kill(pid, signal.SIGTERM)
                except Exception:
                    pass
            for _ in range(30):
                if not _alive(pid):
                    break
                time.sleep(0.1)
            if _alive(pid):
                try:
                    os.killpg(pid, signal.SIGKILL)
                except Exception:
                    pass
        with self.lock:
            j["status"] = "cancelled"; j["ended"] = time.time(); self._save(j)
        return True

    def resume(self, jid):
        """Queue the same command again. Engine stages are cached, so finished work is reused."""
        with self.lock:
            j = self.jobs.get(jid)
            if not j or j["status"] in ("running", "queued"):
                return None
            argv = list(j["argv"])
            st = self._parse(j)
            proj = j.get("project") or (st["result"] or {}).get("project")
            if j["kind"] == "auto" and proj and "--project" not in argv and "--project" in core.flags("auto")["flags"]:
                argv += ["--project", proj]
            j.update({"argv": argv, "status": "queued", "exit": None, "ended": None, "pid": None,
                      "attempt": j.get("attempt", 1) + 1, "cancel_requested": False})
            (self._dir(jid) / "exit.json").unlink(missing_ok=True)
            with open(self._dir(jid) / "log.txt", "ab") as fh:
                fh.write(f"\n[[app]] resume (attempt {j['attempt']})\n".encode())
            self._parse_cache.pop(jid, None)
            self._save(j)
        return self.view(jid, log=False)

    def delete(self, jid):
        import shutil
        with self.lock:
            j = self.jobs.get(jid)
            if not j or j["status"] in ("running",):
                return False
            self.jobs.pop(jid)
        shutil.rmtree(self._dir(jid), ignore_errors=True)
        return True

    def running_for(self, project):
        with self.lock:
            return [j["id"] for j in self.jobs.values() if j.get("project") == project and j["status"] in ("running", "queued")]

    # -------------------------------------------------------------- internals
    def _start(self, j):
        jd = self._dir(j["id"])
        runner = Path(__file__).with_name("runner.py")
        p = subprocess.Popen([core.python_exe(), "-I", str(runner), str(jd)], stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=open(jd / "runner.err", "ab"),
                             start_new_session=True, env=core.child_env(), cwd=str(core.HOME), close_fds=True)
        j.update({"status": "running", "started": time.time(), "pid": p.pid})
        self._save(j)
        self._popen = getattr(self, "_popen", {})
        self._popen[j["id"]] = p  # reap when done

    def _refresh_status(self, j):
        if j["status"] != "running":
            return
        jd = self._dir(j["id"])
        ex = core.read_json(jd / "exit.json")
        p = getattr(self, "_popen", {}).get(j["id"])
        if p is not None:
            p.poll()
        if ex is not None:
            j["exit"] = ex.get("code")
            j["ended"] = ex.get("ended", time.time())
            j["status"] = "cancelled" if j.get("cancel_requested") else ("done" if ex.get("code") == 0 else "failed")
            st = self._parse(j)
            if st["result"]:
                j["result"] = st["result"]
                j["project"] = j.get("project") or st["result"].get("project")
            self._save(j)
        elif not j.get("pid") or not _alive(j["pid"]):
            j["status"] = "cancelled" if j.get("cancel_requested") else "interrupted"
            j["ended"] = time.time()
            self._save(j)

    def _parse(self, j):
        """Incrementally parse the log for [[progress]] / [[done]] lines (or infer stages for plain commands)."""
        jid = j["id"]
        f = self._dir(jid) / "log.txt"
        off, st, rest = self._parse_cache.get(jid, (0, None, b""))
        if st is None:
            st = {"stage": "queued" if j["status"] == "queued" else "starting", "pct": 0, "msg": "", "stages": [],
                  "result": None, "error": "", "structured": False, "frames": 0}
        try:
            size = f.stat().st_size
        except OSError:
            size = 0
        if size < off:
            off, rest = 0, b""
        if size > off:
            with open(f, "rb") as fh:
                fh.seek(off)
                data = rest + fh.read(size - off)
            lines = data.split(b"\n")
            rest = lines.pop()  # partial last line
            for raw in lines:
                self._line(st, raw.decode("utf-8", "replace").rstrip("\r"))
            off = size
        self._parse_cache[jid] = (off, st, rest)
        out = dict(st)
        if j["status"] == "done":
            out["pct"], out["stage"] = 100, "done"
        return out

    def _line(self, st, line):
        line = _clean(line)
        m = PROG_RE.match(line)
        if m:
            try:
                d = json.loads(m.group(1))
            except Exception:
                return
            st["structured"] = True
            stage = str(d.get("stage") or st["stage"])
            self._stage(st, stage)
            if isinstance(d.get("pct"), (int, float)):
                st["pct"] = max(0, min(100, float(d["pct"])))
            st["msg"] = str(d.get("msg") or "")[:300]
            return
        m = DONE_RE.match(line)
        if m:
            try:
                st["result"] = json.loads(m.group(1))
            except Exception:
                st["result"] = {}
            rp = str(st["result"].get("project") or "")
            if rp:
                st["project"] = Path(rp).name
            self._stage(st, "done"); st["pct"] = 100
            return
        pm = PROJ_RE.search(line) if not st.get("project") else None
        if pm:
            pp = Path(pm.group(1).strip())
            if pp.parent == core.PROJECTS or pp.parent.resolve() == core.PROJECTS.resolve():
                st["project"] = pp.name
        if "ERROR" in line or line.startswith("Traceback") or "Error:" in line:
            st["error"] = (st["error"] + "\n" + line).strip()[-1200:]
        if st["structured"]:
            return
        for rx, stage, pct, msg in LOG_STAGES:
            mm = rx.search(line)
            if mm:
                self._stage(st, stage)
                st["pct"], st["msg"] = max(st["pct"], pct), msg
                if stage == "render" and mm.groups():
                    st["frames"] = int(mm.group(1)); st["msg"] = f"Rendering {st['frames']} frames"
                break

    MAKE_STAGES = ["tts", "build", "preview", "render", "music", "mix", "qa"]

    def stage_list(self, j, st):
        """The stages to show: `studio auto`'s own pipeline (from its --from choices) or make's, plus any seen."""
        base = list(self.MAKE_STAGES)
        if st.get("structured") or j["kind"] in ("auto",):
            m = re.search(r"--from \{([a-z,_\-]+)\}", core.flags("auto")["help"]) if j["kind"] == "auto" else None
            base = ["pack" if x == "ingest" else x for x in m.group(1).split(",")] if m else []
        for s in st["stages"]:
            if s not in base and s not in ("done", "starting", "queued"):
                base.append(s)
        return base

    @staticmethod
    def _stage(st, stage):
        if stage != st["stage"]:
            st["stage"] = stage
        if stage not in st["stages"] and stage not in ("starting", "queued"):
            st["stages"].append(stage)

    def _loop(self):
        while True:
            try:
                with self.lock:
                    for j in self.jobs.values():
                        self._refresh_status(j)
                    busy = any(j["status"] == "running" for j in self.jobs.values())
                    if not busy:
                        q = sorted((j for j in self.jobs.values() if j["status"] == "queued"), key=lambda j: j["created"])
                        if q:
                            self._start(q[0])
            except Exception as e:  # keep the loop alive
                print("[app] job loop:", e, file=sys.stderr)
            time.sleep(0.7)


def _alive(pid):
    """True if `pid` is a live (non-zombie) job runner of ours — guards against PID reuse after a reboot."""
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return False
    try:
        r = subprocess.run(["ps", "-o", "stat=,command=", "-p", str(int(pid))], capture_output=True, text=True, timeout=3)
        out = r.stdout.strip()
        return bool(out) and not out.startswith("Z") and "runner.py" in out
    except Exception:
        return True


ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")


def _clean(s):
    return ANSI.sub("", s)
