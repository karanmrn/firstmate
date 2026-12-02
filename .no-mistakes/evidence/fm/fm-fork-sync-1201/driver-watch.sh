#!/usr/bin/env bash
set -eu
unset FM_ROOT_OVERRIDE FM_STATE_OVERRIDE FM_DATA_OVERRIDE FM_CONFIG_OVERRIDE FM_PROJECTS_OVERRIDE FM_HOME FM_TASK_ID FM_GATE_REFUSE_BYPASS HERDR_ENV HERDR_PANE_ID HERDR_SOCKET_PATH TMUX TASKS_AXI_FILE TASKS_AXI_BACKEND
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1
ROOT=$PWD
LAB="$ROOT/.gate-test-tmp/watch-home"
EVIDENCE=~/.no-mistakes/evidence/01M8TV5R034J9K9HTX8KQV95M3
bash bin/fm-lab-home.sh create "$LAB"
SOCKET_DIR=$(bash bin/fm-lab-home.sh tmux-dir "$LAB")
export TMUX_TMPDIR="$SOCKET_DIR" FM_HOME="$LAB"
WPID=
cleanup() {
  if [ -n "$WPID" ]; then kill "$WPID" 2>/dev/null || true; wait "$WPID" 2>/dev/null || true; fi
  tmux -L fm-lab kill-server 2>/dev/null || true
  bash "$ROOT/bin/fm-lab-home.sh" teardown "$LAB"
  rm -rf "$LAB"
}
trap cleanup EXIT
tmux -L fm-lab new-session -d -s primary -n primary -c "$ROOT" -x 100 -y 30 'bash --noprofile --norc'
export TMUX="$(tmux -L fm-lab display-message -p -t primary '#{socket_path}'),0,0"
printf 'backend = "markdown"\n[markdown]\npath = "data/backlog.md"\narchive = "data/done-archive.md"\ndone_keep = 10\n' > "$LAB/.tasks.toml"
TODAY=$(date -u +%Y-%m-%d)
cat > "$LAB/data/backlog.md" <<EOF
# Backlog

## Queued
- [ ] due-hold - Due held task (since 2026-01-01) (hold: choose) (hold-kind: captain) (hold-until: $TODAY)
- [ ] future-hold - Future held task (since 2026-01-01) (hold: choose) (hold-kind: captain) (hold-until: 2099-01-01)
- [ ] undated-hold - No date (since 2026-01-01) (hold: choose) (hold-kind: captain)
- [ ] external-hold - External (since 2026-01-01) (hold: wait) (hold-kind: external) (hold-until: 2026-01-01)

## In flight

## Done
- [x] done-hold - Answered (since 2026-01-01) (hold: choose) (hold-kind: captain) (hold-until: 2026-01-01)
EOF
bash bin/fm-tasks-axi.sh list --fields hold_kind,hold_until,held
start_watch() {
  FM_POLL=1 FM_SIGNAL_GRACE=1 FM_CHECK_INTERVAL=999999 FM_HEARTBEAT=999999 bash "$ROOT/bin/fm-watch.sh" > "$1" 2>&1 &
  WPID=$!
}
start_watch "$EVIDENCE/watch-disabled.log"
sleep 3
kill -0 "$WPID"
[ ! -s "$LAB/state/.wake-queue" ]
kill "$WPID"; wait "$WPID" || true; WPID=
printf 'No reminder flag: watcher remained active and emitted no wake.\n'
touch "$LAB/config/open-decision-reminders"
start_watch "$EVIDENCE/watch-due.log"
for i in $(seq 1 100); do kill -0 "$WPID" 2>/dev/null || break; sleep 0.1; done
if kill -0 "$WPID" 2>/dev/null; then cat "$EVIDENCE/watch-due.log"; exit 76; fi
wait "$WPID"; WPID=
cat "$EVIDENCE/watch-due.log"
cat "$LAB/state/.wake-queue"
[ "$(wc -l < "$LAB/state/.wake-queue" | tr -d ' ')" = 1 ]
grep -Fq "check: captain hold due-hold recheck due $TODAY" "$LAB/state/.wake-queue"
cp "$LAB/state/.wake-queue" "$EVIDENCE/watcher-wake.tsv"
cp "$LAB/state/.captain-hold-due" "$EVIDENCE/watcher-due-ledger.tsv"
# The operator acknowledges the exact delivered sequence through the public drain.
SEQ=$(awk -F '\t' 'NR==1 {print $2}' "$LAB/state/.wake-queue")
bash bin/fm-wake-drain.sh > "$EVIDENCE/watch-drain.log" 2>&1
cat "$EVIDENCE/watch-drain.log"
GEN=$(sed -n 's/.*--recovery-generation //p' "$EVIDENCE/watch-drain.log" | head -1)
[ -n "$GEN" ]
bash bin/fm-wake-drain.sh --ack-through "$SEQ" --recovery-generation "$GEN"
start_watch "$EVIDENCE/watch-restart.log"
sleep 3
kill -0 "$WPID"
[ ! -s "$LAB/state/.wake-queue" ]
kill "$WPID"; wait "$WPID" || true; WPID=
printf 'Restart: the delivered task/date pair did not fire again. Future, undated, external and done tasks emitted no wake.\n'
# Real endpoint and worktree, but an explicit wait for its own job must refuse before any forge read or control action.
mkdir "$LAB/project"
git -C "$LAB/project" init -q
git -C "$LAB/project" -c user.name=Fixture -c user.email=fixture@example.invalid commit -qm initial --allow-empty
tmux -L fm-lab new-window -t primary: -n fm-own-job -c "$LAB/project" 'sleep 120'
printf 'window=primary:fm-own-job\nbackend=tmux\nkind=ship\nworktree=%s\npr=https://github.com/example/example/pull/1\n' "$LAB/project" > "$LAB/state/own-job.meta"
printf 'paused [wait=job]: waiting for the local background job\n' > "$LAB/state/own-job.status"
touch "$LAB/state/own-job.check.sh"
rc=0
bash bin/fm-park.sh park own-job > "$EVIDENCE/park-own-job.log" 2>&1 || rc=$?
cat "$EVIDENCE/park-own-job.log"
[ "$rc" -ne 0 ]
grep -Fq 'worker declared a wait for its own running job' "$EVIDENCE/park-own-job.log"
tmux -L fm-lab has-session -t primary
tmux -L fm-lab list-panes -t primary:fm-own-job -F 'endpoint survives: #{pane_current_command} pid=#{pane_pid}'
