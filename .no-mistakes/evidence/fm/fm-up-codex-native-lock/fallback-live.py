import pathlib,os,subprocess,json,select,time,signal,shutil,contextlib
ROOT=pathlib.Path.cwd(); WORK=ROOT/'.test-native-lock/fallback'; WORK.mkdir()
BASE={k:os.environ[k] for k in ('PATH','LANG','LC_ALL') if k in os.environ}
BASE.update(OTEL_SDK_DISABLED='true',GIT_CONFIG_GLOBAL='/dev/null',GIT_CONFIG_NOSYSTEM='1')
OWNER='00000000-0000-4000-8000-000000000001'; OTHER='00000000-0000-4000-8000-000000000002'
np=WORK/'no-python'; np.mkdir()
for tool in ('bash','basename','dirname','cat','grep','tr','uname','mkdir','mktemp','rm','date','mv','rmdir','sleep','head','tail','cut','sed','awk','jq','touch','git','ln','readlink','stat','chmod','cp','cmp','ps'):
 path=shutil.which(tool); assert path,tool; (np/tool).symlink_to(path)
assert not (np/'python3').exists()
class Server:
 def __init__(self,label,exe='codex',global_args=()):
  self.lab=WORK/label; self.lab.mkdir(); self.home=self.lab/'home'
  subprocess.run([str(ROOT/'bin/fm-lab-home.sh'),'create',str(self.home)],check=True,stdout=subprocess.DEVNULL)
  self.config=self.lab/'codex'; self.config.mkdir()
  (self.config/'config.toml').write_text('model_provider="fixture"\nmodel="fixture"\n[model_providers.fixture]\nname="fixture"\nbase_url="http://127.0.0.1:1/v1"\nwire_api="responses"\nrequires_openai_auth=false\n[features]\nshell_snapshot=false\n[analytics]\nenabled=false\n')
  self.env=BASE|dict(CODEX_HOME=str(self.config),HOME=str(self.lab),FM_HOME=str(self.home),TMPDIR=str(WORK))
  self.err=(self.lab/'stderr').open('w'); self.p=subprocess.Popen([str(exe),*map(str,global_args),'app-server','--stdio'],cwd=ROOT,env=self.env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=self.err,start_new_session=True)
  self.buf=bytearray();self.seq=0
  print('LAUNCH',label,[str(exe),*map(str,global_args),'app-server','--stdio'],'PID',self.p.pid,flush=True)
  print('INITIALIZE',self.rpc('initialize',{'clientInfo':{'name':'fm-live-boundaries','version':'1'},'capabilities':{'experimentalApi':True}}),flush=True)
 def rpc(self,m,params):
  self.seq+=1;seq=self.seq;self.p.stdin.write((json.dumps(dict(id=seq,method=m,params=params))+'\n').encode());self.p.stdin.flush();end=time.monotonic()+35
  while time.monotonic()<end:
   while b'\n' in self.buf:
    line,_,rest=self.buf.partition(b'\n');self.buf[:]=rest;msg=json.loads(line)
    if msg.get('id')==seq:
     assert 'error' not in msg,msg
     return msg['result']
   assert select.select([self.p.stdout],[],[],max(0,end-time.monotonic()))[0],m
   chunk=os.read(self.p.stdout.fileno(),65536);assert chunk,(m,self.p.poll());self.buf.extend(chunk)
  raise TimeoutError(m)
 def command(self,label,cmd,identity=None,expected=0,hidden=True):
  e=dict(CODEX_SESSION_ID=identity,CODEX_THREAD_ID=identity,PATH=str(np) if hidden else BASE['PATH'])
  result=self.rpc('command/exec',dict(command=['/bin/bash','-c',cmd],cwd=str(ROOT),env=e,sandboxPolicy={'type':'dangerFullAccess'},timeoutMs=30000))
  print('COMMAND',label,json.dumps(result),flush=True);assert result['exitCode']==expected,(label,result)
  return result
 def close(self):
  os.killpg(self.p.pid,signal.SIGTERM)
  rc=self.p.wait(timeout=10); self.err.close(); print('SERVER EXIT',self.p.pid,rc,flush=True)
lock=str(ROOT/'bin/fm-lock.sh')
own='. bin/fm-session-lock-lib.sh; fm_session_lock_owned_by_self "$FM_HOME/state"'
native=None
for number,fragment in enumerate(('My Home','My -m','My --model','My Home')):
 cwd=WORK/('dir-'+str(number))/fragment; cwd.mkdir(parents=True)
 args=['--cd' if number==2 else '-C',cwd]
 executable='codex'
 if number==3:
  link=WORK/'My Tools'/'codex';link.parent.mkdir();link.symlink_to(native);executable=link
 s=Server('server-'+str(number),executable,args)
 try:
  triple=subprocess.run(['ps','-o','comm=','-p',str(s.p.pid)],text=True,capture_output=True,check=True).stdout.strip()
  print('REAL COMM',triple,flush=True)
  if native is None:
   raw=subprocess.run(['python3','bin/fm-procinfo.py','--argv',str(s.p.pid)],capture_output=True,check=True).stdout
   native=os.fsdecode(raw.split(b'\0')[0]); assert pathlib.Path(native).is_file(),native
  s.command('prove argv reader absent','command -v python3',expected=1)
  s.command('readable native owner acquires',lock,OWNER,hidden=False)
  side=(s.home/'state/.lock-session').read_text(); assert side.strip()=='codex-native:'+OWNER
  print('READABLE IDENTITY',side.strip(),flush=True)
  (s.home/'state/.lock').unlink();(s.home/'state/.lock-session').unlink()
  for who in (None,OWNER,OTHER): s.command('unreadable fresh home refuses identity '+str(who),lock,who,expected=1)
  assert not (s.home/'state/.lock').exists();assert not (s.home/'state/.lock-session').exists()
  legacy=(str(s.p.pid)+'\n').encode(); (s.home/'state/.lock').write_bytes(legacy)
  s.command('legacy shared-PID ownership refused',own,OWNER,expected=1)
  s.command('legacy shared-PID takeover refused',lock,OTHER,expected=1)
  s.command('checkpoint refused before starting watcher',str(ROOT/'bin/fm-watch-checkpoint.sh')+' --seconds 1',OWNER,expected=1)
  assert (s.home/'state/.lock').read_bytes()==legacy;assert not (s.home/'state/.lock-session').exists()
  print('PERSISTED LEGACY UNCHANGED',legacy.decode().strip(),'NO IDENTITY SIDECAR',flush=True)
 finally:s.close()
print('PASS: real spaced cwd, option-shaped cwd, and spaced executable fallback refuse PID ownership',flush=True)
# Run the installed ordinary CLI's model-free sandbox command. The real
# command argv contains prompt-like standalone app-server text after sandbox.
lab=WORK/'ordinary';lab.mkdir();home=lab/'home';subprocess.run([str(ROOT/'bin/fm-lab-home.sh'),'create',str(home)],check=True,stdout=subprocess.DEVNULL)
config=lab/'codex';config.mkdir();(config/'config.toml').write_text('sandbox_mode="danger-full-access"\n[analytics]\nenabled=false\n')
script=lab/'drive.sh';script.write_text('#!/bin/bash\nif [ "$1" = hidden ]; then export PATH="$NO_PYTHON_PATH"; fi\n"$PRODUCT_LOCK"\n')
env=BASE|dict(HOME=str(lab),CODEX_HOME=str(config),FM_HOME=str(home),PRODUCT_LOCK=lock,NO_PYTHON_PATH=str(np),TMPDIR=str(WORK))
for hidden,token,expected in ((False,True,0),(True,True,1),(True,False,0)):
 cmd=['codex','sandbox','/bin/bash',str(script),'hidden' if hidden else 'readable','Inspect','codex']+(['app-server'] if token else [])+['ownership']
 for iteration in range(2 if expected==0 else 1):
  result=subprocess.run(cmd,env=env,cwd=ROOT,text=True,capture_output=True,timeout=30)
  print('ORDINARY CLI',{'python_hidden':hidden,'standalone_server_token':token,'iteration':iteration,'exit':result.returncode,'stdout':result.stdout,'stderr':result.stderr},flush=True)
  assert result.returncode==expected,result
  if expected==0:
   assert (home/'state/.lock').exists(); assert not (home/'state/.lock-session').exists()
 if expected==0:(home/'state/.lock').unlink()
 else: assert not (home/'state/.lock').exists()
print('PASS: ordinary CLI owns with readable argv, ambiguous unreadable prompt refuses, clear unreadable CLI owns',flush=True)
