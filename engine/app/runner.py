"""Detached job runner: `python runner.py <jobdir>`.

Started in its own session by the app so a job keeps running if the app is closed. It runs the job's argv
(a list — never a shell), appends all output to <jobdir>/log.txt and writes <jobdir>/exit.json when the
command finishes, so a restarted app can tell finished, failed and interrupted jobs apart.
"""
import json, os, signal, subprocess, sys, time
from pathlib import Path


def main():
    jd = Path(sys.argv[1])
    job = json.loads((jd / "job.json").read_text())
    argv = job["argv"]
    if not isinstance(argv, list) or not all(isinstance(a, str) for a in argv):
        sys.exit(2)
    env = dict(os.environ)
    env["PYTHONUNBUFFERED"] = "1"
    log = open(jd / "log.txt", "ab", buffering=0)
    log.write(f"\n[[app]] start {time.strftime('%Y-%m-%d %H:%M:%S')}\n".encode())
    child = subprocess.Popen(argv, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                             cwd=job.get("cwd") or str(Path.home()), env=env)
    (jd / "child.pid").write_text(str(child.pid))

    def stop(signum, frame):
        try:
            child.terminate()
        except Exception:
            pass
    signal.signal(signal.SIGTERM, stop)
    code = child.wait()
    log.write(f"\n[[app]] exit {code}\n".encode())
    (jd / "exit.json").write_text(json.dumps({"code": code, "ended": time.time()}))


if __name__ == "__main__":
    main()
