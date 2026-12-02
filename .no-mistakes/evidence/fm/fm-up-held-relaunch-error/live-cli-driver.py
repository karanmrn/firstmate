import os, pathlib, subprocess, json, shutil, sys, time
ROOT=pathlib.Path.cwd()
EVIDENCE=pathlib.Path('~/.no-mistakes/evidence/01M8TXYGN0WW960JHD39BKNS12')
LAB=ROOT/'.held-lab'
SOCKET=ROOT/'.held-sock'
base=os.environ.copy()
for k in list(base):
    if (k.startswith('FM_') and k.endswith('_OVERRIDE')) or k in ('FM_GATE_REFUSE_BYPASS','HERDR_ENV','HERDR_PANE_ID','HERDR_SESSION','HERDR_SOCKET_PATH','HERDR_TAB_ID','HERDR_WORKSPACE_ID','TMUX'):
        base.pop(k, None)
results=[]

def run(args, env=None, check=True, cwd=None):
    p=subprocess.run([str(x) for x in args],env=env or base,cwd=cwd or ROOT,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=90)
    if check and p.returncode:
        raise RuntimeError(f'{args}: exit {p.returncode}\n{p.stdout}')
    return p

def cli(args, check=True):
    return run([ROOT/'bin'/args[0],*args[1:]],env=env,check=check)

def task(args):
    return run(['tasks-axi',*args,'--file',LAB/'data/backlog.md'],env=env)

def show(id):
    p=task(['show',id]); print(p.stdout,flush=True); return p.stdout

def windows():
    return run(['tmux','-S',SOCKET,'list-windows','-a','-F','#{window_id}:#{window_name}:#{pane_pid}:#{pane_current_path}']).stdout

def add(id, state='in_flight', meta=True):
    task(['add',id,'Disposable held-relaunch validation','--kind','ship'])
    if state=='in_flight': task(['start',id])
    d=LAB/'data'/id; d.mkdir()
    (d/'brief.md').write_text("# Task\n## Captain's intent\nValidate refusal of a held disposable task.\n\n## Firstmate spec\nPreserve the hold and local work.\n")
    if meta:
        run(['tmux','-S',SOCKET,'new-window','-d','-t','fm-lab-held','-n','fm-'+id,'-c',LAB/'wt','/bin/bash --noprofile --norc'],env=env)
        (LAB/'state'/f'{id}.meta').write_text(f'window=fm-lab-held:fm-{id}\nbackend=tmux\nendpoint_task_id={id}\nworktree={LAB}/wt\nproject={LAB}/repo\nharness=claude\nkind=ship\nmode=no-mistakes\nyolo=off\nmodel=default\neffort=default\n')

def refuse(id, args, expected, forbidden=(), meta=True):
    before=(LAB/'data/backlog.md').read_bytes()
    record=(LAB/'state'/f'{id}.meta')
    old=record.read_bytes() if meta else None
    inventory=windows()
    head=run(['git','-C',LAB/'wt','rev-parse','HEAD'],env=env).stdout
    print('$ bin/'+' '.join(map(str,args)),flush=True)
    p=cli(args,check=False)
    print(p.stdout,flush=True); print('exit_status:',p.returncode,flush=True)
    assert p.returncode==1, (id,p.returncode)
    for s in expected: assert s in p.stdout, (id,'missing',s)
    for s in forbidden: assert s not in p.stdout, (id,'forbidden',s)
    assert before==(LAB/'data/backlog.md').read_bytes(), 'backlog changed'
    assert old==(record.read_bytes() if meta else None), 'metadata changed'
    after_inventory=windows()
    print('Endpoint inventory before:',inventory,'after:',after_inventory,flush=True)
    assert inventory==after_inventory, 'endpoint inventory or shell identity changed'
    assert head==run(['git','-C',LAB/'wt','rev-parse','HEAD'],env=env).stdout
    assert (LAB/'wt/unfinished.txt').read_text()=='Keep this uncommitted work.\n'
    print('Observed: backlog and hold unchanged, task metadata unchanged, endpoint inventory and shell PID unchanged, committed and uncommitted work preserved.',flush=True)
    show(id)
    return p.stdout

try:
    if LAB.exists() or SOCKET.exists(): raise RuntimeError('refusing existing fixture')
    run([ROOT/'bin/fm-lab-home.sh','create',LAB])
    (LAB/'user').mkdir()
    env=base.copy(); env.update(FM_HOME=str(LAB),HOME=str(LAB/'user'),FM_BACKEND='tmux',FM_HARNESS='claude')
    (LAB/'config/backend').write_text('tmux\n')
    (LAB/'data/backlog.md').write_text('# Backlog\n\n## In flight\n\n## Queued\n\n## Done\n')
    run(['git','init','-q',LAB/'repo'],env=env)
    (LAB/'repo/README.md').write_text('Disposable product validation repository.\n')
    run(['git','-C',LAB/'repo','add','README.md'],env=env)
    run(['git','-C',LAB/'repo','-c','user.name=Test','-c','user.email=test@example.invalid','-c','core.hooksPath=/dev/null','-c','commit.gpgsign=false','commit','-qm','fixture'],env=env)
    run(['git','-C',LAB/'repo','worktree','add','-qb','fm/live',LAB/'wt'],env=env)
    (LAB/'wt/unfinished.txt').write_text('Keep this uncommitted work.\n')
    run(['tmux','-S',SOCKET,'-f','/dev/null','new-session','-d','-s','fm-lab-held','-x','120','-y','40','-c',LAB/'wt','/bin/bash --noprofile --norc'],env=env)
    run(['tmux','-S',SOCKET,'set-window-option','-g','automatic-rename','off'])
    pid=run(['tmux','-S',SOCKET,'display-message','-p','#{pid}']).stdout.strip()
    env['TMUX']=f'{SOCKET},{pid},0'
    print('Product head:',run(['git','rev-parse','HEAD']).stdout.strip(),flush=True)
    print('Real tools:',run(['tasks-axi','--version']).stdout.strip(),run(['tmux','-V']).stdout.strip(),flush=True)
    print('Surface: real Firstmate CLI, real tasks-axi markdown backend, real private 120x40 tmux session, synthetic stopped tasks. No harness or backend stubs.',flush=True)
    add('live-external')
    task(['hold','live-external','--reason','waiting for supplier','--kind','external'])
    refuse('live-external',['fm-control.sh','live-external','relaunch','--note','Resume after checking hold'],['held in state in_flight yes no','kind: external','waiting for supplier','bin/fm-tasks-axi.sh unhold live-external'])
    results.append({'name':'external-relaunch','result':'pass'})
    add('live-captain')
    print(cli(['fm-captain-hold.sh','hold','live-captain','--reason','Approve (scope)\nCheck the release decision']).stdout,flush=True)
    refuse('live-captain',['fm-control.sh','live-captain','relaunch','--note','Attempt a held restart'],['kind: captain','Approve (scope)','Check the release decision','bin/fm-captain-hold.sh answer live-captain --decision-file <path> --release'],['fm-hold-v1:','fm-tasks-axi.sh unhold live-captain'])
    results.append({'name':'captain-relaunch','result':'pass'})
    for kind in ('external','captain'):
        id='fresh-'+kind
        add(id,'queued',False)
        if kind=='captain': cli(['fm-captain-hold.sh','hold',id,'--reason','Await an explicit release'])
        else: task(['hold',id,'--kind',kind,'--reason','Await supplier response'])
        action=f'fm-captain-hold.sh answer {id}' if kind=='captain' else f'fm-tasks-axi.sh unhold {id}'
        refuse(id,['fm-spawn.sh',id,LAB/'repo','--mode','no-mistakes','--yolo','off','--harness','claude','--backend','tmux'],['held in state queued yes no',f'kind: {kind}',action,'refusing before creating its endpoint or local copy'],meta=False)
        assert not (LAB/'state'/f'{id}.meta').exists()
    results.append({'name':'held-fresh-spawn','result':'pass'})
    add('live-blocker','queued',False); add('live-blocked','queued',False)
    task(['block','live-blocked','--by','live-blocker'])
    refuse('live-blocked',['fm-spawn.sh','live-blocked',LAB/'repo','--mode','no-mistakes','--yolo','off','--harness','claude','--backend','tmux'],['not dispatchable in state queued no yes'],['is held','fm-tasks-axi.sh unhold','fm-captain-hold.sh answer'],meta=False)
    results.append({'name':'blocked-unheld-spawn','result':'pass'})
except Exception as e:
    print('DRIVER ERROR:',repr(e),flush=True)
    raise
finally:
    if SOCKET.exists():
        p=run(['tmux','-S',SOCKET,'kill-server'],check=False)
        print('Private tmux cleanup exit_status:',p.returncode,flush=True)
        if p.returncode: sys.exit(2)
        for _ in range(30):
            if not SOCKET.exists(): break
            time.sleep(.1)
        if SOCKET.exists(): SOCKET.unlink()
    if LAB.exists(): shutil.rmtree(LAB)
    (EVIDENCE/'live-results.json').write_text(json.dumps(results,indent=2)+'\n')
    print('Disposable lab removed.',flush=True)
