import os,pathlib,subprocess,json
root=pathlib.Path.cwd(); lab=root/'.test-lab'; home=lab/'safety-home2'
evidence=pathlib.Path('~/.no-mistakes/evidence/01M8RWG94KXQKGJKTW0X5T9QYN')
env={k:v for k,v in os.environ.items() if not k.startswith(('FM_','HERDR_','TASKS_AXI_','GIT_'))}
env.update(FM_HOME=str(home),GIT_CONFIG_GLOBAL=os.devnull,GIT_CONFIG_NOSYSTEM='1',TMUX=str(root/'.test-lab/t')+',999,0')
log=[]
def run(args,expected=0,cwd=None):
 p=subprocess.run(args,env=env,cwd=cwd or root,text=True,capture_output=True,timeout=90)
 log.append('$ '+' '.join(map(str,args))+'\n'+p.stdout+p.stderr+f'exit={p.returncode}\n')
 assert p.returncode==expected,log[-1]
 return p
try:
 run(['bash','bin/fm-lab-home.sh','create',str(home)])
 (home/'config/backlog-backend').write_text('manual\n')
 project=lab/'safety-project2'
 run(['git','init','-q','-b','main',str(project)])
 (project/'proof.txt').write_text('retained owner data\n')
 run(['git','-C',str(project),'add','proof.txt'])
 run(['git','-C',str(project),'-c','user.name=Fixture','-c','user.email=fixture@example.invalid','commit','-qm','base'])
 run(['git','-C',str(project),'checkout','-qb','fm/owner'])
 meta=f'kind=ship\nbackend=tmux\nwindow=fm-lab-safety:fm-stale\nworktree={project}\nproject={project}\nmode=local-only\nharness=claude\n'
 (home/'state/waiter.meta').write_text(meta+'pr=https://github.com/example/repo/pull/7\n')
 (home/'state/waiter.check.sh').write_text('#!/bin/sh\nexit 0\n')
 for extra in ['', 'blocked [key=paused-overdue-waiter]: overdue\nresolved [key=paused-overdue-waiter]: keep waiting\ncaptain-held [key=other]: transferred\n']:
  (home/'state/waiter.status').write_text('paused [wait=job] [at=1]: waiting for local compilation\n'+extra)
  out=run(['bash','bin/fm-park.sh','park','waiter'],1)
  assert 'declared a wait for its own running job' in out.stderr
  assert not (home/'state/waiter.review-park').exists()
 (home/'state/waiter.meta').unlink()
 (home/'state/waiter.check.sh').unlink()
 (home/'state/stale.meta').write_text(meta+'branch=fm/stale\n')
 (home/'state/owner.meta').write_text(meta.replace('fm-stale','fm-owner')+'branch=fm/owner\n')
 (home/'config/reclaim-pool-slots').touch()
 (project/'ignored-output').mkdir()
 (project/'ignored-output/sentinel.txt').write_text('must survive shared-owner cleanup\n')
 before=run(['git','-C',str(project),'rev-parse','HEAD']).stdout
 # The different branch belongs to the neighbour even when its endpoint is gone.
 out=run(['bash','bin/fm-teardown.sh','stale'])
 assert 'task owner still records it' in out.stderr
 assert (home/'state/owner.meta').exists() and not (home/'state/stale.meta').exists()
 assert (project/'ignored-output/sentinel.txt').read_text()=='must survive shared-owner cleanup\n'
 assert run(['git','-C',str(project),'rev-parse','HEAD']).stdout==before
 assert run(['git','-C',str(project),'branch','--show-current']).stdout.strip()=='fm/owner'
 log.append('The real park command rejected both own-job waits before forge access. The real teardown removed only the stale record and preserved its neighbour, branch, head and data with reclaim enabled.\n')
finally:
 (evidence/'safety-cli.log').write_text('\n'.join(log))
print('\n'.join(log))
