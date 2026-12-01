import os, subprocess, pathlib, json, shutil, time, hashlib
root=pathlib.Path.cwd(); lab=root/'.l'; evidence=pathlib.Path('~/.no-mistakes/evidence/01M8S7CH7ZHQ41VM2GX64MB228')
env=os.environ.copy()
for k in list(env):
    if k.startswith(('FM_', 'HERDR_', 'GIT_', 'TASKS_AXI_', 'REX_')) or k in ['TMUX','CLAUDE_CONFIG_DIR']:
        env.pop(k,None)
env.update(FM_HOME=str(lab), FM_BACKEND='tmux', HOME=str(lab/'user'), CLAUDE_CONFIG_DIR=str(lab/'user'), GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL='/dev/null')
log=[]; results=[]
def run(args, ok=True, cwd=root, timeout=90):
    p=subprocess.run([str(x) for x in args],cwd=cwd,env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=timeout)
    log.append('$ '+ ' '.join(map(str,args))+'\n'+p.stdout+f'\nexit={p.returncode}\n')
    if ok and p.returncode: raise RuntimeError(log[-1])
    return p

def check(condition,message):
    log.append(('VERIFIED: ' if condition else 'FAILED: ')+message+'\n')
    if not condition: raise AssertionError(message)

def scaffold(id):
    run(['bin/fm-brief.sh',id,'fixture','--mode','local-only'])
    p=lab/f'data/{id}/brief.md'; p.write_text(p.read_text().replace('{TASK}','Preserve the synthetic test work.').replace('{FIRSTMATE_SPEC}','Wait for all dispatch guards.'))

def add(id,state='queued'):
    run(['bin/fm-tasks-axi.sh','add',id,'Disposable '+id,'--kind','ship'])
    if state=='in_flight': run(['bin/fm-tasks-axi.sh','start',id])
    scaffold(id)

def endpoint(id):
    run(['tmux','-S',lab/'fm-lab','new-window','-d','-t','lab','-n','fm-'+id,'-c',lab/'worker','bash --noprofile --norc'])
    p=lab/f'state/{id}.meta'
    p.write_text(f'window=lab:fm-{id}\nendpoint_task_id={id}\nworktree={lab}/worker\nproject={lab}/project\nharness=claude\nkind=ship\nmode=local-only\nyolo=off\nmodel=default\neffort=default\nbackend=tmux\n')
    return p

def fingerprint():
    return {str(p.relative_to(lab)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [lab/'data/backlog.md',lab/'worker/uncommitted.txt',*sorted((lab/'state').glob('*.meta'))]}

def windows(): return run(['tmux','-S',lab/'fm-lab','list-windows','-t','lab','-F','#{window_id}:#{window_name}:#{pane_id}']).stdout

def record(name,start,body):
    try:
        body(); results.append({'name':name,'result':'pass'})
    except Exception as e:
        log.append('SCENARIO FAILED: '+repr(e)); results.append({'name':name,'result':'fail','error':str(e)})
    (evidence/(name+'.txt')).write_text('\n'.join(log[start:]))

try:
    run(['bin/fm-lab-home.sh','create',lab]); (lab/'user').mkdir()
    (lab/'config/backend').write_text('tmux\n')
    run(['git','init','-q','-b','main',lab/'project'])
    run(['git','-C',lab/'project','-c','user.name=Lab','-c','user.email=lab@example.invalid','-c','core.hooksPath=/dev/null','commit','--allow-empty','-qm','fixture'])
    run(['git','-C',lab/'project','worktree','add','-qb','fixture',lab/'worker'])
    (lab/'worker/uncommitted.txt').write_text('Uncommitted user work must survive.\n')
    run(['tmux','-S',lab/'fm-lab','new-session','-d','-s','lab','-n','anchor','-x','120','-y','40','-c',lab/'worker','bash --noprofile --norc'])
    env['TMUX']=str(lab/'fm-lab')+',0,0'
    (lab/'data/backlog.md').write_text('# Backlog\n\n## In flight\n\n## Queued\n\n## Done\n')
    add('ext','in_flight'); endpoint('ext')
    run(['bin/fm-tasks-axi.sh','hold','ext','--reason','waiting for supplier','--kind','external'])
    # Execute the actual base-version CLI against the same disposable data.
    base=lab/'base'; shutil.copytree(root/'bin',base/'bin')
    for f in ['fm-backlog-transition-lib.sh','fm-spawn.sh']:
        p=run(['git','show','8bfcc8832d002f6d864d0ecd1454b2ee41f96808:bin/'+f]); (base/'bin'/f).write_text(p.stdout)
        log.pop() # Source bytes are not product-level evidence.
    start=len(log)
    prior=fingerprint()
    p=run([base/'bin/fm-control.sh','ext','relaunch','--note','Resume after dependency review'],ok=False)
    check(p.returncode==1 and 'not dispatchable in state in_flight yes no' in p.stdout,'Base CLI reproduces the opaque held-relaunch refusal')
    check('waiting for supplier' not in p.stdout,'Base CLI omits the stored hold reason')
    check(fingerprint()==prior,'Baseline refusal preserves backlog, durable task record, and user work')
    (evidence/'baseline-reproduction.txt').write_text('\n'.join(log[start:]))

    def external():
        prior=fingerprint(); ws=windows()
        p=run(['bin/fm-control.sh','ext','relaunch','--note','Resume after dependency review'],ok=False)
        check(p.returncode==1,'External-held relaunch exits 1')
        check('held (kind: external, reason: waiting for supplier)' in p.stdout,'Refusal names actual external hold kind and reason')
        check('bin/fm-tasks-axi.sh unhold ext' in p.stdout,'Refusal supplies the external hold release command')
        check(fingerprint()==prior and windows()==ws,'Hold, task record, uncommitted work, and endpoint identities remain unchanged')
        run(['bin/fm-tasks-axi.sh','show','ext'])
    record('external-held-relaunch',len(log),external)

    reason='Choose supplier (A or B) and confirm "budget".\nWait for approval.'
    add('cap','in_flight'); endpoint('cap')
    run(['bin/fm-captain-hold.sh','hold','cap','--reason',reason])
    def captain():
        prior=fingerprint(); ws=windows()
        p=run(['bin/fm-control.sh','cap','relaunch','--note','Resume only after the decision'],ok=False)
        check(p.returncode==1,'Captain-held relaunch exits 1')
        check('held (kind: captain,' in p.stdout and 'Choose supplier (A or B)' in p.stdout and '\\"budget\\"' in p.stdout and '\\nWait for approval.' in p.stdout,'Encoded captain reason decodes with parentheses, quotes, and line break intact')
        check('fm-hold-v1:' not in p.stdout,'Refusal does not expose encoded storage text')
        check('bin/fm-captain-hold.sh answer cap --decision-file <path> --release' in p.stdout,'Refusal supplies answer-and-release command')
        check('fm-tasks-axi.sh unhold cap' not in p.stdout,'Captain hold does not suggest ordinary unhold')
        check(fingerprint()==prior and windows()==ws,'Captain hold, record, work, and endpoint identities remain unchanged')
        run(['bin/fm-tasks-axi.sh','show','cap'])
    record('captain-held-relaunch',len(log),captain)

    def fresh():
        for id,kind in [('fresh-ext','external'),('fresh-cap','captain')]:
            add(id)
            if kind=='captain': run(['bin/fm-captain-hold.sh','hold',id,'--reason','Choose a supplier (A or B).'])
            else: run(['bin/fm-tasks-axi.sh','hold',id,'--reason','supplier not ready','--kind',kind])
            prior=fingerprint(); ws=windows(); wts=run(['git','-C',lab/'project','worktree','list','--porcelain']).stdout
            p=run(['bin/fm-spawn.sh',id,lab/'project','--mode','local-only','--yolo','off','--harness','claude'],ok=False)
            check(p.returncode==1 and f'held (kind: {kind},' in p.stdout,'Fresh '+kind+'-held dispatch refuses with hold details')
            command='bin/fm-captain-hold.sh answer '+id+' --decision-file <path> --release' if kind=='captain' else 'bin/fm-tasks-axi.sh unhold '+id
            check(command in p.stdout,'Fresh refusal supplies the kind-specific recovery command')
            check(fingerprint()==prior and windows()==ws,'Fresh refusal preserves backlog and existing endpoints')
            check(not (lab/f'state/{id}.meta').exists() and run(['git','-C',lab/'project','worktree','list','--porcelain']).stdout==wts,'Fresh refusal creates no task record or local worktree')
            run(['bin/fm-tasks-axi.sh','show',id])
    record('fresh-held-spawn',len(log),fresh)

    def boundaries():
        add('dependency'); add('blocked'); run(['bin/fm-tasks-axi.sh','block','blocked','--by','dependency'])
        add('finished'); run(['bin/fm-tasks-axi.sh','done','finished'])
        for id,row in [('blocked','queued no yes'),('finished','done no no')]:
            prior=fingerprint(); ws=windows()
            p=run(['bin/fm-spawn.sh',id,lab/'project','--mode','local-only','--yolo','off','--harness','claude'],ok=False)
            check(p.returncode==1 and 'not dispatchable in state '+row in p.stdout,'Unheld '+id+' row retains its correct state refusal')
            check('is held' not in p.stdout and 'fm-tasks-axi.sh unhold' not in p.stdout,'Unheld '+id+' row receives no false hold diagnosis or release advice')
            check(fingerprint()==prior and windows()==ws and not (lab/f'state/{id}.meta').exists(),'Boundary refusal preserves data and creates no endpoint record')
    record('nonheld-dispatch-boundaries',len(log),boundaries)
finally:
    if (lab/'fm-lab').exists():
        p=run(['tmux','-S',lab/'fm-lab','kill-server'],ok=False)
        check(p.returncode==0,'Owned private tmux server stopped successfully')
    if lab.exists(): shutil.rmtree(lab)
    log.append('CLEANUP: removed disposable lab, baseline code copy, fixture repositories, private home, and socket.\n')
    (evidence/'live-validation-transcript.txt').write_text('\n'.join(log))
    (evidence/'scenario-results.json').write_text(json.dumps(results,indent=2)+'\n')
print(json.dumps(results,indent=2))
if any(r['result']=='fail' for r in results): raise SystemExit(1)
