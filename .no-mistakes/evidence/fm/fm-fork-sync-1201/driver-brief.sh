#!/usr/bin/env bash
set -eu
unset FM_ROOT_OVERRIDE FM_STATE_OVERRIDE FM_DATA_OVERRIDE FM_CONFIG_OVERRIDE FM_PROJECTS_OVERRIDE FM_HOME FM_TASK_ID FM_GATE_REFUSE_BYPASS TASKS_AXI_FILE TASKS_AXI_BACKEND
ROOT=$PWD
LAB="$ROOT/.gate-test-tmp/brief-home"
bash bin/fm-lab-home.sh create "$LAB"
export FM_HOME="$LAB"
cleanup() { rm -rf "$LAB"; }
trap cleanup EXIT
bash bin/fm-brief.sh linked-example example --mode no-mistakes --closes 321
cat "$LAB/data/linked-example/brief.md"
grep -Fq 'closes=321' "$LAB/data/linked-example/brief.md"
grep -Fq -- '--closes 321' "$LAB/data/linked-example/brief.md"
bash bin/fm-brief.sh unlinked-example example --mode no-mistakes
if grep -q 'closes=' "$LAB/data/unlinked-example/brief.md"; then exit 71; fi
for issue in 0 -1 nonsense; do
  rc=0
  bash bin/fm-brief.sh bad-example example --mode no-mistakes --closes "$issue" || rc=$?
  printf 'invalid issue %s returned %s\n' "$issue" "$rc"
  [ "$rc" -ne 0 ]
  [ ! -f "$LAB/data/bad-example/brief.md" ]
done
rc=0
bash bin/fm-brief.sh local-example example --mode local-only --closes 321 || rc=$?
printf 'local-only with issue returned %s\n' "$rc"
[ "$rc" -ne 0 ]
printf 'Unlinked task emits no closing issue. Invalid inputs emit no brief.\n'
