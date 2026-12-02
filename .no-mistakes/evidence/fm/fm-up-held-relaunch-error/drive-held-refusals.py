import os, pathlib, subprocess, json, shutil, time, shlex, traceback
ROOT=pathlib.Path('{run-worktree}')
EVID=pathlib.Path('~/.no-mistakes/evidence/01M8VXH6EX4760W5131YQ5F40J')
FIX=ROOT/'.held-live'
LAB=FIX/'lab'
PROJ=FIX/'project'
BACKLOG=LAB/'data/backlog.md'
BASE=os.environ.copy()
for k in list(BASE):
    if k.startswith(('FM_', 'HERDR_', 'TASKS_AXI_')) or k=='TMUX': BASE.pop(k,None)
BASE.update(FM_HOME=str(LAB),FM_BACKEND='tmux',TASKS_AXI_BACKEND='markdown')
TASKS=shutil.which('tasks-axi')
LOG=None
RESULTS=[]
SOCKDIR=None

def call(args, env=None, cwd=None, timeout=90):
    args=[str(x) for x in args]
    LOG.write('$ '+shlex.join(args)+'\n'); LOG.flush()
    p=subprocess.run(args,env=env or BASE,cwd=cwd or ROOT,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=timeout)
    LOG.write(p.stdout+f'\n[exit={p.returncode}]\n'); LOG.flush()
    return p

def ok(args, **kw):
    p=call(args,**kw)
    assert p.returncode==0,p.stdout
    return p.stdout

def add(id, inflight=False):
    (LAB/'data'/id).mkdir(parents=True,exist_ok=True)
    (LAB/'data'/id/'brief.md').write_text("# Task\n## Captain's intent\nResume the synthetic held task after a decision.\n\n## Firstmate spec\nPreserve the hold and explain the safe next action.\n\n# Definition of done\nDelivery contract: mode=no-mistakes\n")
    ok([TASKS,'add',id,'Synthetic validation task','--kind','ship','--file',BACKLOG])
    if inflight: ok([TASKS,'start',id,'--file',BACKLOG])

def hold(id,kind,reason):
    if kind=='captain':
        ok([ROOT/'bin/fm-captain-hold.sh','hold',id,'--reason',reason])
    else: ok([TASKS,'hold',id,'--reason',reason,'--kind',kind,'--file',BACKLOG])

def show(id): return ok([TASKS,'show',id,'--file',BACKLOG])
def spawn(id,env=None):
    return call([ROOT/'bin/fm-spawn.sh',id,PROJ,'--mode','no-mistakes','--yolo','off','--harness','claude'],env=env)

def check_refusal(p,id,kind,reason,state='queued',away=False):
    assert p.returncode==1,p.stdout
    assert f'is held in state {state} yes no' in p.stdout,p.stdout
    assert any(f'kind: {kind}, reason: {r}' in p.stdout for r in [reason,json.dumps(reason,ensure_ascii=False)]),p.stdout
    remedy=f'bin/fm-captain-hold.sh answer {id} --decision-file <path> --release' if kind=='captain' else f'bin/fm-tasks-axi.sh unhold {id}'
    assert remedy in p.stdout,p.stdout
    if kind=='captain': assert 'fm-tasks-axi.sh unhold' not in p.stdout,p.stdout
    if away: assert 'queued unblocked work' in p.stdout,p.stdout

def check_no_effect(id,before):
    assert BACKLOG.read_bytes()==before,'Backlog changed during refusal'
    assert not (LAB/'state'/f'{id}.meta').exists(),'Task record created'
    assert not list(PROJ.glob('.treehouse*')),'Project resource created'
    LOG.write('Observed: backlog bytes unchanged; no task metadata or worker copy created.\n')

def scenario(name,fn):
    global LOG
    path=EVID/(name+'.log')
    with path.open('w') as LOG:
        LOG.write(f'Head: 86a2c7082e803ea5f1ff670d05a8d338e848310b\nSurface: real Firstmate scripts, tasks-axi markdown backend, synthetic isolated lab.\n')
        try:
            fn(); result='pass'; reason=''
            LOG.write('SCENARIO PASSED\n')
        except Exception as e:
            result='fail'; reason=str(e); LOG.write(traceback.format_exc())
        RESULTS.append(dict(name=name,result=result,live=True,evidence=str(path),reason=reason))
        print(name,result,reason[:500],flush=True)
    (EVID/'scenario-results.json').write_text(json.dumps(RESULTS,indent=2))

def attended():
    for kind,reason,inflight in [('external','waiting for supplier',False),('captain','Approve the order (budget £500)\nbefore work resumes.',False),('external','waiting for review',True)]:
        id=f'attended-{kind}-'+('flight' if inflight else 'queue')
        add(id,inflight); hold(id,kind,reason)
        before=BACKLOG.read_bytes()
        p=spawn(id)
        expected=reason if kind!='captain' else '"Approve the order (budget £500)\\nbefore work resumes."'
        check_refusal(p,id,kind,expected,'in_flight' if inflight else 'queued')
        check_no_effect(id,before); show(id)

def missing_reason():
    id='missing-reason'; add(id); hold(id,'external','placeholder')
    # Public persisted markdown contract: legacy empty hold reason.
    BACKLOG.write_text(BACKLOG.read_text().replace('(hold: placeholder)','(hold: )'))
    show(id)
    before=BACKLOG.read_bytes(); p=spawn(id)
    check_refusal(p,id,'external','unknown'); check_no_effect(id,before)

def relaunch():
    global SOCKDIR
    SOCKDIR=ok([ROOT/'bin/fm-lab-home.sh','tmux-dir',LAB]).strip()
    env=BASE.copy(); env['TMUX_TMPDIR']=SOCKDIR
    env['FM_CONTROL_POLL']='0.05'
    env['FM_CONTROL_EXIT_WAIT']='2'
    ok(['tmux','-L','fm-lab','new-session','-d','-s','primary','-x','120','-y','40','-c',PROJ],env=env)
    env['TMUX']=ok(['tmux','-L','fm-lab','display-message','-p','#{socket_path},#{pid},0'],env=env).strip()
    for kind,reason in [('external','waiting for supplier'),('captain','Approve the change (budget £500).')]:
        id='relaunch-'+kind; add(id,True); hold(id,kind,reason)
        wt=FIX/('wt-'+id)
        ok(['git','-C',PROJ,'worktree','add','-q','-b','fm/'+id,wt])
        (wt/'uncommitted.txt').write_text('Keep this unlanded work.\n')
        endpoint='primary:fm-'+id
        ok(['tmux','-L','fm-lab','new-window','-d','-t','primary','-n','fm-'+id,'-c',wt],env=env)
        meta=LAB/'state'/f'{id}.meta'
        meta.write_text(f'window={endpoint}\nendpoint_task_id={id}\nworktree={wt}\nproject={PROJ}\nharness=claude\nkind=ship\nmode=no-mistakes\nyolo=off\nmodel=default\neffort=default\n')
        before=BACKLOG.read_bytes(); meta_before=meta.read_bytes()
        p=call([ROOT/'bin/fm-control.sh',id,'relaunch','--note','Resume only after the hold is resolved.'],env=env)
        expected=reason if kind!='captain' else '"Approve the change (budget £500)."'
        check_refusal(p,id,kind,expected,'in_flight')
        assert BACKLOG.read_bytes()==before,'Relaunch changed the hold'
        assert meta.read_bytes()==meta_before,'Relaunch changed task identity'
        assert (wt/'uncommitted.txt').read_text()=='Keep this unlanded work.\n','Relaunch lost work'
        ok(['tmux','-L','fm-lab','list-windows','-t','primary','-F','#{window_name} #{pane_current_command}'],env=env)
        show(id)
        LOG.write('Observed: refused replacement; original metadata, held backlog, shell endpoint and uncommitted work preserved.\n')
        # Synthetic task setup is discarded between variants, not a production teardown.
        meta.unlink()

def away():
    ok([ROOT/'bin/fm-afk-contract.sh','enter','--spend','2'])
    for timing in ['early','late']:
        for kind in ['external','captain']:
            id=f'away-{timing}-{kind}'; add(id)
            reason='waiting for approval'
            env=BASE.copy(); env['FM_SUPERVISION_ACTOR']='branch'
            if timing=='early': hold(id,kind,reason)
            else:
                # A transparent process-boundary interposer never replaces output.
                # It applies a real concurrent hold after the first real show read.
                fb=FIX/('race-'+id); fb.mkdir()
                marker=fb/'first-read'
                wrapper=fb/'tasks-axi'
                wrapper.write_text('#!/usr/bin/env python3\nimport os,sys,subprocess,pathlib\n'+
                    f'real={TASKS!r}\nmarker=pathlib.Path({str(marker)!r})\n'+
                    f'if len(sys.argv)>2 and sys.argv[1:3]==["show",{id!r}]:\n'+
                    ' if marker.exists():\n'+
                    f'  subprocess.run([real,"hold",{id!r},"--reason",{reason!r},"--kind",{kind!r},"--file",{str(BACKLOG)!r}],check=True,stdout=subprocess.DEVNULL)\n'+
                    ' else: marker.touch()\n'+
                    'os.execv(real,[real]+sys.argv[1:])\n')
                wrapper.chmod(0o755); env['PATH']=str(fb)+os.pathsep+BASE['PATH']
            if timing=='early': before=BACKLOG.read_bytes()
            p=spawn(id,env)
            check_refusal(p,id,kind,reason,away=True)
            if timing=='early': check_no_effect(id,before)
            else:
                out=show(id)
                assert 'held: yes' in out and 'state: queued' in out,out
                assert not (LAB/'state'/f'{id}.meta').exists()
                assert marker.exists(),'Race was not reached'
                LOG.write('Observed: real hold introduced between reads; late preflight refused without metadata creation.\n')
            show(id)
    (LAB/'state/.afk-contract').unlink()

def boundaries():
    for variant in ['blocked','done','away-inflight']:
        id='boundary-'+variant; add(id,variant=='away-inflight')
        if variant=='blocked':
            add('unresolved-dependency')
            ok([TASKS,'block',id,'--by','unresolved-dependency','--file',BACKLOG])
        if variant=='done': ok([TASKS,'done',id,'--file',BACKLOG])
        env=BASE.copy()
        if variant=='away-inflight':
            ok([ROOT/'bin/fm-afk-contract.sh','enter','--spend','2'])
            env['FM_SUPERVISION_ACTOR']='branch'
        before=BACKLOG.read_bytes(); p=spawn(id,env)
        assert p.returncode==1,p.stdout
        assert 'is held in state' not in p.stdout,p.stdout
        assert 'unhold '+id not in p.stdout,p.stdout
        assert ('queued unblocked work' if variant=='away-inflight' else 'is not dispatchable in state') in p.stdout,p.stdout
        check_no_effect(id,before); show(id)
        if variant=='away-inflight': (LAB/'state/.afk-contract').unlink()

try:
    with (EVID/'setup.log').open('w') as LOG:
        if FIX.exists(): shutil.rmtree(FIX)
        FIX.mkdir()
        ok([ROOT/'bin/fm-lab-home.sh','create',LAB])
        ok(['git','init','-q',PROJ])
        ok(['git','-C',PROJ,'-c','user.name=Fixture','-c','user.email=fixture@example.invalid','commit','-q','--allow-empty','-m','fixture'])
        ok(['git','-C',PROJ,'remote','add','origin',FIX/'origin.git'])
        ok(['git','clone','-q','--bare',PROJ,FIX/'origin.git'])
        (LAB/'.tasks.toml').write_text('backend = "markdown"\n[markdown]\npath = "data/backlog.md"\n')
        BACKLOG.write_text('# Backlog\n\n## In flight\n\n## Queued\n\n## Done\n')
    scenario('attended-held-dispatch',attended)
    scenario('legacy-empty-hold-reason',missing_reason)
    scenario('stopped-task-control-relaunch',relaunch)
    scenario('away-early-and-concurrent-holds',away)
    scenario('nonheld-dispatch-boundaries',boundaries)
finally:
    with (EVID/'cleanup.log').open('w') as LOG:
        if SOCKDIR:
            env=BASE.copy();env['TMUX_TMPDIR']=SOCKDIR
            p=call(['tmux','-L','fm-lab','kill-server'],env=env)
            assert p.returncode==0,'Private tmux cleanup failed'
            ok([ROOT/'bin/fm-lab-home.sh','teardown',LAB])
        LOG.write('All foreground product commands finished. Private tmux server stopped.\n')
print(json.dumps(RESULTS,indent=2))
raise SystemExit(0 if all(x['result']=='pass' for x in RESULTS) else 1)
