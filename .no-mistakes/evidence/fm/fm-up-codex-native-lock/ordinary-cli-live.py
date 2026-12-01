import http.server,json,os,pathlib,shlex,shutil,signal,subprocess,threading
ROOT=pathlib.Path.cwd(); WORK=ROOT/'.test-native-lock/ordinary-cli-final';WORK.mkdir()
NP=ROOT/'.test-native-lock/fallback/no-python'
BASE={k:os.environ[k] for k in ('PATH','LANG','LC_ALL') if k in os.environ}
BASE.update(OTEL_SDK_DISABLED='true',GIT_CONFIG_GLOBAL='/dev/null',GIT_CONFIG_NOSYSTEM='1')
class Responses(http.server.BaseHTTPRequestHandler):
 step=0;command='';observed=[]
 def log_message(self,*args):pass
 def do_POST(self):
  request=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
  self.observed.append(request)
  Responses.step+=1
  if self.step==1:
   names=[x.get('name') for x in request.get('tools',[])];print('PROVIDER TOOL NAMES',names,flush=True)
   assert 'exec_command' in names,names
   item={'id':'fc_fixture','type':'function_call','call_id':'call_fixture','name':'exec_command','arguments':json.dumps({'cmd':Responses.command,'yield_time_ms':10000,'max_output_tokens':1200})}
  else:
   import time
   deadline=time.monotonic()+25
   while not Responses.status_file.exists() and time.monotonic()<deadline: time.sleep(.1)
   item={'id':'msg_fixture','type':'message','role':'assistant','status':'completed','phase':'final_answer','content':[{'type':'output_text','text':'Isolated CLI check complete.','annotations':[]}]}
  events=[{'type':'response.created','response':{'id':'resp_'+str(self.step),'status':'in_progress','output':[]}}, {'type':'response.output_item.added','output_index':0,'item':item}, {'type':'response.output_item.done','output_index':0,'item':item}, {'type':'response.completed','response':{'id':'resp_'+str(self.step),'status':'completed','output':[item],'usage':{'input_tokens':1,'output_tokens':1,'total_tokens':2}}}]
  data=''.join('event: '+x['type']+'\ndata: '+json.dumps(x)+'\n\n' for x in events).encode()
  self.send_response(200);self.send_header('Content-Type','text/event-stream');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
server=http.server.ThreadingHTTPServer(('127.0.0.1',0),Responses);thread=threading.Thread(target=server.serve_forever);thread.start()
try:
 for number,(hidden,token,expected) in enumerate(((False,True,0),(True,True,1),(True,False,0))):
  lab=WORK/str(number);lab.mkdir();home=lab/'home';config=lab/'codex';config.mkdir();subprocess.run([str(ROOT/'bin/fm-lab-home.sh'),'create',str(home)],check=True,stdout=subprocess.DEVNULL)
  (config/'config.toml').write_text(f'''model="fixture"
model_provider="fixture"
[model_providers.fixture]
name="Local CLI driver"
base_url="http://127.0.0.1:{server.server_port}/v1"
wire_api="responses"
requires_openai_auth=false
request_max_retries=0
stream_max_retries=0
[features]
hooks=false
shell_snapshot=false
[analytics]
enabled=false
''')
  if hidden:prefix='export PATH='+shlex.quote(str(NP))+'; '
  else:prefix=''
  lock=shlex.quote(str(ROOT/'bin/fm-lock.sh'))
  output=shlex.quote(str(lab/'product.log'));status=shlex.quote(str(lab/'status'))
  Responses.command=prefix+lock+' > '+output+' 2>&1; rc=$?; cat '+output+'; printf "%s\\n" "$rc" > '+status
  Responses.step=0;Responses.observed=[];Responses.status_file=lab/'status'
  env=BASE|dict(HOME=str(lab),CODEX_HOME=str(config),FM_HOME=str(home),TMPDIR=str(WORK))
  prompt='Inspect codex '+('app-server ' if token else '')+'ownership'
  cmd=['codex','--no-daemon','-m','fixture','--dangerously-bypass-approvals-and-sandbox','exec','--skip-git-repo-check','-C',str(home),prompt]
  p=subprocess.Popen(cmd,cwd=home,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,start_new_session=True)
  try:out,err=p.communicate(timeout=40)
  except BaseException:
   os.killpg(p.pid,signal.SIGTERM);p.wait(timeout=10);raise
  print('REAL CLI',{'python_hidden':hidden,'prompt_has_app_server':token,'exit':p.returncode,'stdout':out,'stderr':err},flush=True)
  assert p.returncode==0,(out,err)
  assert (lab/'status').exists(),'Codex did not execute the real product command'
  rc=int((lab/'status').read_text());print('PRODUCT STATUS',rc,'OUTPUT',(lab/'product.log').read_text(),flush=True)
  assert rc==expected,(rc,expected)
  if rc==0:
   assert (home/'state/.lock').exists();assert not (home/'state/.lock-session').exists()
   print('ORDINARY PID LOCK',(home/'state/.lock').read_text().strip(),'NO NATIVE IDENTITY',flush=True)
  else:assert not (home/'state/.lock').exists();assert not (home/'state/.lock-session').exists()
 print('PASS: ordinary real CLI prompt classification with readable and unavailable argv',flush=True)
finally:server.shutdown();thread.join();server.server_close()
