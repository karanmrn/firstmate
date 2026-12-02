#!/usr/bin/env bash
set -eu
unset FM_ROOT_OVERRIDE FM_STATE_OVERRIDE FM_DATA_OVERRIDE FM_CONFIG_OVERRIDE FM_PROJECTS_OVERRIDE FM_HOME FM_TASK_ID FM_GATE_REFUSE_BYPASS
ROOT=$PWD
LAB="$ROOT/.gate-test-tmp/process-home"
bash bin/fm-lab-home.sh create "$LAB"
export FM_HOME="$LAB" FM_PROCEVENT_CLAIM_ROOT="$LAB/claims"
cleanup() { bash "$ROOT/bin/fm-procevent.sh" sweep-home; rm -rf "$LAB"; }
trap cleanup EXIT
bash bin/fm-procevent.sh register lavish local-completion -- bash -c 'while [ ! -f "$1" ]; do sleep 0.1; done; printf "LOCAL_PROCESS_COMPLETED\n"' _ "$LAB/release"
bash bin/fm-procevent.sh reconcile
bash bin/fm-procevent.sh list
bash bin/fm-procevent.sh start local-completion
: > "$LAB/release"
for i in $(seq 1 100); do
  [ -f "$LAB/state/.wake-queue" ] && break
  sleep 0.1
done
cat "$LAB/state/.wake-queue"
grep -Fq 'procevent lavish local-completion 1' "$LAB/state/.wake-queue"
if grep -Fq LOCAL_PROCESS_COMPLETED "$LAB/state/.wake-queue"; then exit 75; fi
RESULT=$(rg -l LOCAL_PROCESS_COMPLETED "$LAB/state/procevent-inbox" | head -1)
[ -n "$RESULT" ]
printf 'Captured result %s:\n' "$RESULT"
cat "$RESULT"
bash bin/fm-procevent.sh handled local-completion 1
bash bin/fm-procevent.sh handled local-completion 1
bash bin/fm-procevent.sh retire local-completion
bash bin/fm-procevent.sh list
