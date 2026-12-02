#!/usr/bin/env bash
set -eu
unset FM_ROOT_OVERRIDE FM_STATE_OVERRIDE FM_DATA_OVERRIDE FM_CONFIG_OVERRIDE FM_PROJECTS_OVERRIDE FM_HOME FM_TASK_ID FM_GATE_REFUSE_BYPASS HERDR_ENV HERDR_PANE_ID HERDR_SOCKET_PATH TMUX
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1
ROOT=$PWD
LAB="$ROOT/.gate-test-tmp/boot-home"
bash bin/fm-lab-home.sh create "$LAB"
SOCKET_DIR=$(bash bin/fm-lab-home.sh tmux-dir "$LAB")
export TMUX_TMPDIR="$SOCKET_DIR"
HOLDER=
cleanup() {
  [ -z "$HOLDER" ] || { kill "$HOLDER" 2>/dev/null || true; wait "$HOLDER" 2>/dev/null || true; }
  tmux -L fm-lab kill-server 2>/dev/null || true
  bash "$ROOT/bin/fm-lab-home.sh" teardown "$LAB"
  rm -rf "$LAB"
}
trap cleanup EXIT
git -C "$LAB" init -q
: > "$LAB/AGENTS.md"
ln -s "$ROOT/bin" "$LAB/bin"
printf 'herdr\n' > "$LAB/config/backend"
printf 'malformed\n' > "$LAB/state/.lock"
rc=0
bash bin/fm-primary-boot.sh "$LAB" fm-lab-boot-guard || rc=$?
[ "$rc" -ne 0 ]
[ "$(cat "$LAB/state/.lock")" = malformed ]
[ ! -e "$LAB/config/monitoring-autostart/attempt" ]
sleep 120 & HOLDER=$!
printf '%s\n' "$HOLDER" > "$LAB/state/.lock"
rc=0
bash bin/fm-primary-boot.sh "$LAB" fm-lab-boot-guard || rc=$?
[ "$rc" -ne 0 ]
[ ! -e "$LAB/config/monitoring-autostart/attempt" ]
kill "$HOLDER"; wait "$HOLDER" || true; HOLDER=
rm "$LAB/state/.lock"
# Real installed Codex TUI, hooks disabled so no external home can be armed.
env -u NO_MISTAKES_GATE -u FM_GATE_REFUSE_BYPASS -u FM_ROOT_OVERRIDE -u FM_STATE_OVERRIDE -u FM_DATA_OVERRIDE -u FM_CONFIG_OVERRIDE -u FM_PROJECTS_OVERRIDE TMUX_TMPDIR="$SOCKET_DIR" tmux -L fm-lab new-session -d -s primary -c "$ROOT" -x 100 -y 30 -e FM_HOME="$LAB" 'codex --disable hooks --no-alt-screen'
sleep 4
PANE_PID=$(tmux -L fm-lab display-message -p -t primary '#{pane_pid}')
# The npm shim may retain an interpreter parent. Select the real native child.
CODEX_PID=$(ps -A -o pid= -o ppid= -o comm= | awk -v parent="$PANE_PID" '$2==parent && $3 ~ /codex/ {print $1;exit}')
[ -n "$CODEX_PID" ] || CODEX_PID=$PANE_PID
ps -p "$CODEX_PID" -o pid= -o comm=
printf '%s\n' "$CODEX_PID" > "$LAB/state/.lock"
bash bin/fm-primary-boot.sh "$LAB" fm-lab-boot-guard
[ ! -e "$LAB/config/monitoring-autostart/attempt" ]
tmux -L fm-lab capture-pane -p -t primary | head -10
printf 'Malformed and non-harness locks refused. Real Codex owner caused stand-down before boot activation.\n'
printf 'Linux cold boot remains unavailable: Darwin has no /proc/sys/kernel/random/boot_id or flock.\n'
