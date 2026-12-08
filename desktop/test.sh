#!/usr/bin/env bash
# Smoke test for Video Studio.app: build, launch, server reachable + UI loaded, quit stops the server,
# crash (SIGKILL) stops the server, missing-engine path shows the alert and starts nothing.
# If a Studio server is already running (one you started), it tests attach-and-leave-running instead.
# Usage: desktop/test.sh [--no-build]
set -uo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP="$HERE/build/Video Studio.app"
BIN_PAT="Video Studio.app/Contents/MacOS/VideoStudio"
LOG="$HOME/Library/Logs/Video Studio/desktop.log"
INFO="${VIDEOSTUDIO_HOME:-$HOME/VideoStudio}/app/server.json"
fails=0
ok()   { echo "  ok   $*"; }
bad()  { echo "  FAIL $*"; fails=$((fails+1)); }
apppid() { pgrep -f "$BIN_PAT" | head -1; }
info_field() { [ -f "$INFO" ] && /usr/bin/python3 -c "import json,sys;print(json.load(open(sys.argv[1]))[sys.argv[2]])" "$INFO" "$1" 2>/dev/null; }
answers() { curl -s --max-time 2 "http://127.0.0.1:$1/" | grep -q 'name="studio-token"'; }
wait_for() { local n=$1; shift; for _ in $(seq 1 "$n"); do "$@" && return 0; sleep 0.5; done; return 1; }
app_gone() { [ -z "$(apppid)" ]; }
pid_gone() { ! kill -0 "$1" 2>/dev/null; }
loaded_by() { grep -q "\[$1\] ui loaded" "$LOG" 2>/dev/null; }

if [ -n "$(apppid)" ]; then echo "Video Studio.app is already running; quit it first." >&2; exit 2; fi
if [ "${1:-}" != "--no-build" ]; then
  echo "build"; "$HERE/build.sh" >/dev/null || { echo "  FAIL build"; exit 1; }; ok "built $(lipo -archs "$APP/Contents/MacOS/VideoStudio")"
fi
codesign --verify --deep --strict "$APP" 2>/dev/null && ok "signature verifies (ad-hoc)" || bad "codesign verify"

pre_pid="$(info_field pid)"; pre_port="$(info_field port)"
if [ -n "$pre_pid" ] && kill -0 "$pre_pid" 2>/dev/null && answers "$pre_port"; then
  echo "attach (a server is already running: pid $pre_pid, port $pre_port)"
  open "$APP"
  wait_for 60 test -n "$(apppid)" || bad "app did not start"
  P="$(apppid)"
  wait_for 60 loaded_by "$P" && ok "UI loaded from the running server" || bad "UI did not load"
  grep -q "\[$P\] attached to running server on port $pre_port" "$LOG" && ok "attached (did not start a second server)" || bad "did not attach"
  kill -TERM "$P"; wait_for 20 app_gone && ok "app quit" || bad "app did not quit"
  kill -0 "$pre_pid" 2>/dev/null && answers "$pre_port" && ok "your server was left running" || bad "the running server was stopped"
  echo; [ $fails -eq 0 ] && echo "PASS" || echo "$fails failure(s)"; exit $fails
fi

echo "launch (no server running: the app starts one)"
open "$APP"
wait_for 60 test -n "$(apppid)" && ok "app process running (pid $(apppid))" || bad "app did not start"
P="$(apppid)"
lsappinfo info -only bundleID "Video Studio" 2>/dev/null | grep -q local.videostudio.app && ok "lsappinfo sees local.videostudio.app" || bad "lsappinfo"
wait_for 120 loaded_by "$P" && ok "UI loaded (desktop.log)" || bad "UI did not load in 60 s"
SP="$(info_field pid)"; PORT="$(info_field port)"
[ -n "$SP" ] && answers "$PORT" && ok "server answers on 127.0.0.1:$PORT (pid $SP)" || bad "server not reachable"
lsof -nP -a -p "$SP" -iTCP -sTCP:LISTEN 2>/dev/null | awk 'NR>1{print $9}' | grep -qv '^127\.0\.0\.1:' && bad "server listens beyond 127.0.0.1" || ok "server listens on 127.0.0.1 only"
code=$(curl -s -o /dev/null -w "%{http_code}" -H "Host: evil.example:$PORT" "http://127.0.0.1:$PORT/")
[ "$code" = 403 ] && ok "Host check intact (foreign Host -> 403)" || bad "Host check returned $code"

echo "quit (SIGTERM = same path as ⌘Q)"
kill -TERM "$P"
wait_for 30 app_gone && ok "app quit" || bad "app did not quit"
wait_for 20 pid_gone "$SP" && ok "server stopped" || bad "server still running (pid $SP)"
[ ! -f "$INFO" ] && ok "server.json removed" || bad "server.json left behind"
pgrep -f videostudio-server >/dev/null && bad "wrapper process left" || ok "no wrapper left"

echo "crash (SIGKILL the app: the watchdog must stop the server)"
open "$APP"
wait_for 60 test -n "$(apppid)"; P="$(apppid)"
wait_for 120 loaded_by "$P" || bad "UI did not load (2nd launch)"
SP="$(info_field pid)"
kill -KILL "$P"
wait_for 20 pid_gone "$SP" && ok "server stopped after app crash" || bad "server survived the crash (pid $SP)"

echo "missing engine (VIDEOSTUDIO_HOME -> empty folder)"
E="$(mktemp -d)"
open -n --env VIDEOSTUDIO_HOME="$E" "$APP"
wait_for 30 test -n "$(apppid)"; P="$(apppid)"
wait_for 20 grep -q "\[$P\] engine missing alert shown" "$LOG" && ok "missing-engine alert shown" || bad "no missing-engine alert"
pgrep -f "studio.py app" >/dev/null && bad "a server was started" || ok "no server started"
kill -TERM "$P"; wait_for 20 app_gone && ok "app quit" || { bad "app did not quit"; kill -KILL "$P" 2>/dev/null; }
rmdir "$E" 2>/dev/null

echo; [ $fails -eq 0 ] && echo "PASS" || echo "$fails failure(s)"
exit $fails
