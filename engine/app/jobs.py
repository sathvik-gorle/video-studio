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
ITEM_RE = re.compile(r"^\[\[app\]\] item (\d+) (start|exit)(?: (-?\d+))?(?: ([0-9.]+))?\s*$")
# batch runs of `studio auto` (engine/ext/auto.py): `[[skipped]] {"i","n","topic","reason"[,"project"]}` for an item
# that was refused (i is 1-based), and one `[[summary]] {"summary": true, "project", "video", "videos", "projects", "items"}`
SKIP_RE = re.compile(r"^\[\[skipped\]\]\s*(\{.*\})\s*$")
SUMM_RE = re.compile(r"^\[\[summary\]\]\s*(\{.*\})\s*$")


def summarize_batch(summary, skipped=()):
    """Counts + per-item outcome from a [[summary]] payload (and the [[skipped]] lines seen): {made, skipped, failed, items}."""
    rows = []
    for k, it in enumerate((summary or {}).get("items") or []):
        if not isinstance(it, dict):
            continue
        st = "made" if it.get("video") else ("skipped" if it.get("skipped") else ("failed" if it.get("error") else "no video"))
        rows.append({"i": k, "status": st, "project": Path(str(it["project"])).name if it.get("project") else None,
                     "title": it.get("title") or it.get("topic"), "reason": str(it.get("skipped") or it.get("error") or "")[:400] or None})
    # every refused item prints a [[skipped]] line; the summary only lists items that got a project folder
    sk = max(sum(1 for r in rows if r["status"] == "skipped"), len(list(skipped)))
    return {"made": sum(1 for r in rows if r["status"] == "made"), "skipped": sk,
            "failed": sum(1 for r in rows if r["status"] == "failed"), "items": rows}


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
    def create(self, kind, argv, title, mode=None, project=None, meta=None, front=False, items=None):
        jid = time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6]
        j = {"id": jid, "kind": kind, "argv": [str(a) for a in argv], "title": title, "mode": mode,
             "project": project, "meta": meta or {}, "status": "queued", "created": time.time(),
             "started": None, "ended": None, "pid": None, "exit": None, "cwd": str(core.HOME), "attempt": 1}
        if items:  # batch: one job, items run back to back by the runner
            j["items"] = [{"i": int(it["i"]), "argv": [str(a) for a in it["argv"]] if it.get("argv") else None,
                           "premise": it.get("premise"), "project": it.get("project")} for it in items]
            if all(it["argv"] is None for it in j["items"]):  # the engine makes all of them in one run
                j.pop("items")
                j["meta"]["engine_items"] = [{"i": it["i"], "premise": it.get("premise")} for it in items]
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
            v["skipped"] = list(st.get("skipped") or [])
            v["summary"] = summarize_batch(st["summary"], v["skipped"]) if st.get("summary") is not None else None
            if j.get("items") or j["meta"].get("engine_items"):
                v["items"] = self._items_view(j, st)
                n = len(v["items"])
                if n and j["status"] != "done":
                    v["pct"] = round(sum(100 if it["status"] in ("done", "skipped") else it["pct"] for it in v["items"]) / n, 1)
                v["meta"] = {k: j["meta"].get(k) for k in ("style", "series", "look", "count", "retries", "director", "batch_mode")}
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
            if j.get("items"):  # batch: re-run only the items that didn't finish
                done = {it["i"] for it in st["items"].values() if it["status"] == "done"}
                for it in j["items"]:
                    it["skip"] = it["i"] in done
            proj = j.get("project") or (st["result"] or {}).get("project")
            if j["kind"] == "auto" and not j.get("items") and proj and "--project" not in argv and "--project" in core.flags("auto")["flags"]:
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
            st = {"stage": "queued" if j["status"] == "queued" else "starting", "pct": 0, "msg": "", "stages": [], "engine_batch": bool(j["meta"].get("engine_items")),
                  "result": None, "error": "", "structured": False, "frames": 0, "items": {}, "cur": None, "skipped": [], "summary": None}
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

    def _item(self, st, i):
        it = st["items"].get(i)
        if it is None:
            it = st["items"][i] = {"i": i, "status": "queued", "stage": "queued", "pct": 0, "msg": "", "project": None,
                                   "result": None, "error": "", "started": None, "ended": None, "exit": None, "stage_t": {}}
        return it

    def _line(self, st, line):
        line = _clean(line)
        sk = SKIP_RE.match(line)
        if sk:
            try:
                d = json.loads(sk.group(1))
            except Exception:
                d = {}
            rec = {"i": d.get("i"), "n": d.get("n"), "topic": d.get("topic"), "reason": str(d.get("reason") or "skipped")[:400],
                   "project": Path(str(d["project"])).name if d.get("project") else None}
            st.setdefault("skipped", []).append(rec)
            it = None
            if st.get("engine_batch") and isinstance(d.get("i"), int):
                it = self._item(st, max(0, d["i"] - 1))  # engine batch items are 0-based
            elif st.get("cur") is not None:  # runner batch: one `studio auto` per item, the running one was skipped
                it = self._item(st, st["cur"])
            if it is not None:
                it.update(status="skipped", stage="skipped", pct=100, ended=time.time(), reason=rec["reason"], skipped_topic=rec["topic"])
                if rec["project"]:
                    it["project"] = rec["project"]
            return
        sm = SUMM_RE.match(line)
        if sm:
            try:
                d = json.loads(sm.group(1))
            except Exception:
                d = {}
            d = d if isinstance(d, dict) else {}
            if st.get("summary") and not st.get("engine_batch"):  # runner batch: one summary per item run; merge them
                prev = st["summary"]
                d = dict(prev, items=list(prev.get("items") or []) + list(d.get("items") or []),
                         videos=list(prev.get("videos") or []) + list(d.get("videos") or []),
                         projects=list(prev.get("projects") or []) + list(d.get("projects") or []))
            st["summary"] = d
            if not st.get("result") and isinstance(st["summary"], dict):
                st["result"] = {k: st["summary"].get(k) for k in ("project", "video", "videos", "projects")}
                rp = str(st["summary"].get("project") or "")
                if rp and not st.get("project"):
                    st["project"] = Path(rp).name
            return
        im = ITEM_RE.match(line)
        if im:
            it = self._item(st, int(im.group(1)))
            t = float(im.group(4)) if im.group(4) else time.time()
            if im.group(2) == "start":
                st["cur"] = it["i"]
                it.update(status="running", stage="starting", pct=0, started=t, ended=None, exit=None, error="", stage_t={})
            else:
                code = int(im.group(3) or 1)
                it.update(status="skipped" if it["status"] == "skipped" else ("done" if code == 0 else "failed"), exit=code, ended=t)
                if code == 0:
                    it["pct"] = 100
            return
        m = PROG_RE.match(line)
        cur = st["items"].get(st["cur"]) if st.get("cur") is not None else None
        if m and cur is not None or (m and st.get("engine_batch")):
            try:
                d = json.loads(m.group(1))
            except Exception:
                return
            k = next((x for x in ("short", "item", "index") if isinstance(d.get(x), int)), None)
            if k and st.get("engine_batch"):
                idx = d[k] - 1 if any(isinstance(d.get(x), int) for x in ("of", "total", "count", "n")) else d[k]
                cur = self._item(st, max(0, idx))
                if cur["status"] == "queued":
                    cur.update(status="running", started=time.time())
                st["cur"] = cur["i"]
            if cur is not None:
                stage = str(d.get("stage") or cur["stage"])
                if stage != cur["stage"]:
                    cur["stage_t"][stage] = time.time()
                cur["stage"] = stage
                if isinstance(d.get("pct"), (int, float)):
                    cur["pct"] = max(0, min(100, float(d["pct"])))
                cur["msg"] = str(d.get("msg") or "")[:300]
        dm = DONE_RE.match(line)
        if dm and (cur is not None or st.get("engine_batch")):
            try:
                res = json.loads(dm.group(1))
            except Exception:
                res = {}
            if cur is None or cur["status"] in ("done", "skipped"):
                nxt = 0 if st.get("cur") is None else st["cur"] + 1
                cur = self._item(st, nxt)
                st["cur"] = nxt
            cur["result"] = res
            if res.get("project"):
                cur["project"] = Path(str(res["project"])).name
            cur.update(stage="done", pct=100)
            if st.get("engine_batch"):
                cur.update(status="done", ended=time.time())
        if cur is not None and ("ERROR" in line or line.startswith("Traceback") or "Error:" in line):
            cur["error"] = (cur["error"] + "\n" + line).strip()[-800:]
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

    def _items_view(self, j, st):
        """Per-short state for a batch job, plus an ETA from measured stage times of recent shorts."""
        defs = j.get("items") or j["meta"].get("engine_items") or []
        med = (j["meta"].get("medians") or {})
        order = self.stage_list(j, st)
        total = med.get("total") or sum(v for k, v in med.items() if k != "total") or None
        out, remaining_after = [], 0
        for d in defs:
            it = dict(st["items"].get(d["i"]) or {"i": d["i"], "status": "queued", "stage": "queued", "pct": 0, "msg": "",
                                                   "project": None, "result": None, "error": "", "started": None, "ended": None, "exit": None, "stage_t": {}})
            it["premise"] = d.get("premise")
            it["project"] = it.get("project") or d.get("project")
            if d.get("skip") and it["status"] != "done":
                it["status"] = "done"
            if it["status"] in ("queued", "running") and j["status"] not in ("running", "queued"):
                it["status"] = "cancelled" if j["status"] == "cancelled" else ("not run" if it["status"] == "queued" else "interrupted")
            it["eta"] = None
            if it["status"] == "running" and med:
                now = time.time()
                cur = it["stage"]
                after = order[order.index(cur) + 1:] if cur in order else order
                in_stage = now - it["stage_t"].get(cur, it.get("started") or now)
                it["eta"] = round(max(0.0, med.get(cur, 0) - in_stage) + sum(med.get(s, 0) for s in after))
            if it["status"] == "queued" and total:
                remaining_after += total
            it.pop("stage_t", None)
            it["error"] = it["error"] if it["status"] in ("failed", "interrupted") else ""
            it.setdefault("reason", None)
            out.append(it)
        if total is not None:
            run = next((x for x in out if x["status"] == "running"), None)
            batch_eta = ((run["eta"] or 0) if run else 0) + remaining_after
            for x in out:
                x["batch_eta"] = round(batch_eta) if j["status"] in ("running", "queued") else None
        return out

    MAKE_STAGES = ["tts", "build", "preview", "render", "music", "mix", "qa"]

    def stage_list(self, j, st):
        """The stages to show: `studio auto`'s own pipeline (from its --from choices) or make's, plus any seen."""
        base = list(self.MAKE_STAGES)
        if j["kind"] in ("models", "ps2assets", "ailook", "musiclib"):  # setup jobs: no render pipeline to show
            base = []
        elif st.get("structured") or j["kind"] in ("auto", "batch"):
            m = re.search(r"--from \{([a-z,_\-]+)\}", core.flags("auto")["help"]) if j["kind"] in ("auto", "batch") else None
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
