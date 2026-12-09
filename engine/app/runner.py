"""Detached job runner: `python runner.py <jobdir>`.

Started in its own session by the app so a job keeps running if the app is closed. It runs the job's argv
(a list — never a shell), appends all output to <jobdir>/log.txt and writes <jobdir>/exit.json when the
command finishes, so a restarted app can tell finished, failed and interrupted jobs apart.

Batch jobs (`job["items"]`, each with its own argv list) run their items back to back; the log gets
`[[app]] item <i> start <epoch>` / `[[app]] item <i> exit <code> <epoch>` markers so the app can show per-item
progress. A failed item doesn't stop the batch; cancel (SIGTERM) stops the current item and the rest.
"""
import json, os, signal, subprocess, sys, time
from pathlib import Path


def _refused(argv):
    """Second line of the app's allowlist (core.check_engine_args is the first): a job may never connect an account,
    switch on unattended posting or post for real. Kept self-contained because the runner starts with `python -I`."""
    if argv and argv[0].endswith("/memguard"):  # memguard [opts] -- <command>: judge the wrapped command
        argv = argv[argv.index("--") + 1:] if "--" in argv else []
    if len(argv) < 3 or not argv[1].endswith("studio.py"):
        return False
    a = argv[2:]
    if a[0] != "publish":
        return False
    sub = a[1] if len(a) > 1 else ""
    if sub in ("connect", "unattended") or "--privacy" in a:
        return True
    if sub == "run":
        tail = a[2:]
        return not (tail[:1] == ["--dry-run"] and (len(tail) == 1 or (len(tail) == 3 and tail[1] == "--limit" and tail[2].isdigit())))
    return False


def _ok(argv):
    return isinstance(argv, list) and argv and all(isinstance(a, str) for a in argv) and not _refused(argv)


def main():
    jd = Path(sys.argv[1])
    job = json.loads((jd / "job.json").read_text())
    items = job.get("items")
    if items:
        runs = [(it.get("i", k), it.get("argv")) for k, it in enumerate(items) if not it.get("skip")]
    else:
        runs = [(None, job["argv"])]
    if not all(_ok(a) for _, a in runs):
        with open(jd / "log.txt", "ab") as lf:
            lf.write(b"\n[[app]] refused: this command is not allowed from the app (see the Content Studio connections panel)\n")
        (jd / "exit.json").write_text(json.dumps({"code": 126, "ended": time.time(), "codes": [126]}))
        sys.exit(2)
    env = dict(os.environ)
    env["PYTHONUNBUFFERED"] = "1"
    log = open(jd / "log.txt", "ab", buffering=0)
    log.write(f"\n[[app]] start {time.strftime('%Y-%m-%d %H:%M:%S')}\n".encode())
    state = {"child": None, "stop": False}

    def stop(signum, frame):
        state["stop"] = True
        try:
            state["child"] and state["child"].terminate()
        except Exception:
            pass
    signal.signal(signal.SIGTERM, stop)
    codes = []
    for i, argv in runs:
        if state["stop"]:
            break
        if i is not None:
            log.write(f"\n[[app]] item {i} start {time.time():.1f}\n".encode())
        child = subprocess.Popen(argv, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                 cwd=job.get("cwd") or str(Path.home()), env=env)
        state["child"] = child
        (jd / "child.pid").write_text(str(child.pid))
        code = child.wait()
        codes.append(code)
        if i is not None:
            log.write(f"\n[[app]] item {i} exit {code} {time.time():.1f}\n".encode())
    code = 0 if codes and all(c == 0 for c in codes) and not state["stop"] else (codes[-1] if codes and codes[-1] else 1)
    log.write(f"\n[[app]] exit {code}\n".encode())
    (jd / "exit.json").write_text(json.dumps({"code": code, "ended": time.time(), "codes": codes}))


if __name__ == "__main__":
    main()
