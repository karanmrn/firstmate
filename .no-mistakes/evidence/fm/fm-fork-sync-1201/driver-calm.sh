#!/usr/bin/env bash
set -eu
unset FM_ROOT_OVERRIDE FM_STATE_OVERRIDE FM_DATA_OVERRIDE FM_CONFIG_OVERRIDE FM_PROJECTS_OVERRIDE FM_HOME FM_TASK_ID FM_GATE_REFUSE_BYPASS HERDR_ENV HERDR_PANE_ID HERDR_SOCKET_PATH TMUX
ROOT=$PWD
LAB="$ROOT/.gate-test-tmp/calm-home"
EVIDENCE=~/.no-mistakes/evidence/01M8TV5R034J9K9HTX8KQV95M3
bash bin/fm-lab-home.sh create "$LAB"
SOCKET_DIR=$(bash bin/fm-lab-home.sh tmux-dir "$LAB")
export TMUX_TMPDIR="$SOCKET_DIR"
cleanup() {
  tmux -L fm-lab kill-server 2>/dev/null || true
  bash "$ROOT/bin/fm-lab-home.sh" teardown "$LAB"
  rm -rf "$LAB"
}
trap cleanup EXIT
mkdir -p "$LAB/project" "$LAB/pi-config"
printf 'on\n' > "$LAB/config/calm"
printf 'spaceship\n' > "$LAB/config/calm-ship"
cat > "$LAB/provider.ts" <<'TS'
import { createAssistantMessageEventStream } from '@earendil-works/pi-ai';
export default function(pi) {
  pi.registerProvider('fm-local', {
    baseUrl: 'http://127.0.0.1/unused', apiKey: 'local-only', api: 'fm-local-api',
    models: [{id:'delayed', name:'Local synthetic delayed response', reasoning:false, input:['text'], cost:{input:0,output:0,cacheRead:0,cacheWrite:0}, contextWindow:4096, maxTokens:128}],
    streamSimple(model, context, options) {
      const stream = createAssistantMessageEventStream();
      const output = {role:'assistant', content:[], api:model.api, provider:model.provider, model:model.id, usage:{input:0,output:0,cacheRead:0,cacheWrite:0,totalTokens:0,cost:{input:0,output:0,cacheRead:0,cacheWrite:0,total:0}}, stopReason:'stop',timestamp:Date.now()};
      void (async () => {
        await new Promise(resolve => setTimeout(resolve, 18000));
        output.content.push({type:'text',text:'LOCAL_CALM_RESPONSE_COMPLETE'});
        stream.push({type:'done',reason:'stop',message:output}); stream.end();
      })();
      return stream;
    }
  });
}
TS
printf -v launch 'env FM_HOME=%q PI_CODING_AGENT_DIR=%q PI_OFFLINE=1 pi --approve --tui-mode regular --no-extensions --no-mcp --no-skills --no-prompt-templates --no-context-files --no-tools --extension %q --extension %q --provider fm-local --model delayed --session %q' "$LAB" "$LAB/pi-config" "$ROOT/.pi/extensions/fm-calm.ts" "$LAB/provider.ts" "$LAB/session.jsonl"
tmux -L fm-lab new-session -d -s primary -c "$LAB/project" -x 100 -y 30 "$launch"
sleep 4
tmux -L fm-lab capture-pane -p -e -t primary > "$EVIDENCE/calm-idle.ansi"
tmux -L fm-lab capture-pane -p -t primary > "$EVIDENCE/calm-idle.txt"
cat "$EVIDENCE/calm-idle.txt"
grep -Fq '(|)' "$EVIDENCE/calm-idle.txt"
grep -Fq '|^|' "$EVIDENCE/calm-idle.txt"
tmux -L fm-lab send-keys -t primary -l 'Show the local delayed response.'
tmux -L fm-lab send-keys -t primary Enter
sleep 3
tmux -L fm-lab capture-pane -p -e -t primary > "$EVIDENCE/calm-working.ansi"
tmux -L fm-lab capture-pane -p -t primary > "$EVIDENCE/calm-working.txt"
cat "$EVIDENCE/calm-working.txt"
grep -Fq '( * )' "$EVIDENCE/calm-working.txt"
tmux -L fm-lab resize-window -t primary -x 12 -y 20
sleep 1
tmux -L fm-lab capture-pane -p -e -t primary > "$EVIDENCE/calm-narrow.ansi"
tmux -L fm-lab capture-pane -p -t primary > "$EVIDENCE/calm-narrow.txt"
cat "$EVIDENCE/calm-narrow.txt"
tmux -L fm-lab resize-window -t primary -x 100 -y 30
for i in $(seq 1 30); do
  tmux -L fm-lab capture-pane -p -t primary > "$EVIDENCE/calm-settled.txt"
  grep -Fq LOCAL_CALM_RESPONSE_COMPLETE "$EVIDENCE/calm-settled.txt" && break
  sleep 1
done
grep -Fq LOCAL_CALM_RESPONSE_COMPLETE "$EVIDENCE/calm-settled.txt"
sleep 3
tmux -L fm-lab capture-pane -p -e -t primary > "$EVIDENCE/calm-settled.ansi"
tmux -L fm-lab send-keys -t primary -l '/calm'
tmux -L fm-lab send-keys -t primary Enter
sleep 1
[ "$(cat "$LAB/config/calm")" = off ]
tmux -L fm-lab capture-pane -p -t primary > "$EVIDENCE/calm-off.txt"
if grep -Fq '|^|' "$EVIDENCE/calm-off.txt"; then exit 74; fi
printf 'Pi 1.7.0: idle spaceship, working warp, narrow resize, settled response, and persisted Calm toggle observed.\n'
