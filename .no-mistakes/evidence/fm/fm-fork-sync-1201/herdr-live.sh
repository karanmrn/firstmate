#!/usr/bin/env bash
set -eu
ROOT=$PWD
EVIDENCE=~/.no-mistakes/evidence/01M8RWG94KXQKGJKTW0X5T9QYN
LAB=$ROOT/.test-lab/herdr
REAL_HERDR=$(command -v herdr)
export REAL_HERDR FM_LIVE_ROOT="$ROOT"
mkdir -p "$LAB/tools" "$LAB/login" "$LAB/home" "$LAB/state"
# The helper owns every lifecycle call. Its server call uses the actual
# production session-leader function, rather than a substitute implementation.
cat > "$LAB/tools/herdr" <<'WRAPPER'
#!/usr/bin/env bash
set -eu
if [ "${1:-}" = server ]; then
  export FM_HOME="$FM_LIVE_ROOT/.test-lab/herdr/home"
  . "$FM_LIVE_ROOT/bin/fm-backend.sh"
  fm_backend_source herdr
  fm_backend_herdr_session_leader "$REAL_HERDR" "$@"
else
  exec "$REAL_HERDR" "$@"
fi
WRAPPER
chmod +x "$LAB/tools/herdr"
export PATH="$LAB/tools:$PATH" HOME="$LAB/login" XDG_CONFIG_HOME=c
export XDG_DATA_HOME=d XDG_CACHE_HOME=k FM_HERDR_LAB_STATE_DIR="$LAB/state"
unset HERDR_ENV HERDR_PANE_ID HERDR_TAB_ID HERDR_WORKSPACE_ID HERDR_SOCKET_PATH HERDR_SESSION
cd "$LAB"
SESSION=fm-lab-sync
cleanup() {
  if [ -e "$LAB/state/$SESSION.fleet-state.json" ]; then
    bash "$ROOT/bin/fm-herdr-lab.sh" teardown "$SESSION"
  fi
}
trap cleanup EXIT
bash "$ROOT/bin/fm-herdr-lab.sh" prepare "$SESSION"
bash "$ROOT/bin/fm-herdr-lab.sh" provision "$SESSION"
bash "$ROOT/bin/fm-herdr-lab.sh" run "$SESSION" status --json > "$EVIDENCE/herdr-status.json"
cat "$EVIDENCE/herdr-status.json"
jq -e '.server.running == true and .server.capabilities.detached_server_daemon == true' "$EVIDENCE/herdr-status.json"
bash "$ROOT/bin/fm-herdr-lab.sh" run "$SESSION" session list --json
if bash "$ROOT/bin/fm-herdr-lab.sh" run "$SESSION" server stop; then
  echo 'ERROR: helper permitted an ambient server stop' >&2
  exit 1
fi
bash "$ROOT/bin/fm-herdr-lab.sh" teardown "$SESSION"
trap - EXIT
printf 'Real Herdr startup reports detached_server_daemon=true. The unsafe server-stop request was refused. Guarded teardown completed.\n'
