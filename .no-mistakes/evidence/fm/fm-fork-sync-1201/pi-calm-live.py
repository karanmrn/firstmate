import os,pty,fcntl,termios,struct,subprocess,time,select,pathlib,signal,re,html,json
root=pathlib.Path.cwd(); lab=root/'.test-lab/pi'; lab.mkdir(parents=True,exist_ok=True)
evidence=pathlib.Path('~/.no-mistakes/evidence/01M8RWG94KXQKGJKTW0X5T9QYN')
for name in ['config','agent','login']: (lab/name).mkdir(exist_ok=True)
(lab/'config/calm').write_text('on\n'); (lab/'config/calm-ship').write_text('spaceship\n')
env={k:v for k,v in os.environ.items() if not k.startswith(('FM_','PI_','HERDR_','CLAUDE_','OPENAI_','ANTHROPIC_'))}
env.update(HOME=str(lab/'login'),FM_HOME=str(lab),FM_CONFIG_OVERRIDE=str(lab/'config'),PI_CODING_AGENT_DIR=str(lab/'agent'),PI_OFFLINE='1',TERM='xterm-256color')
master,slave=pty.openpty(); fcntl.ioctl(slave,termios.TIOCSWINSZ,struct.pack('HHHH',40,120,0,0))
command=['pi','--approve','--offline','--no-session','--no-extensions','--no-skills','--no-prompt-templates','--no-context-files','--no-mcp','--tui-mode','regular','-e',str(root/'.pi/extensions/fm-calm.ts')]
process=subprocess.Popen(command,cwd=lab,env=env,stdin=slave,stdout=slave,stderr=slave,start_new_session=True)
os.close(slave); captured=bytearray()
def drain(seconds):
 end=time.monotonic()+seconds
 while time.monotonic()<end:
  ready,_,_=select.select([master],[],[],0.15)
  if ready:
   try: data=os.read(master,65536)
   except OSError: break
   if not data: break
   captured.extend(data)
try:
 drain(8)
 (evidence/'pi-calm-start.ansi').write_bytes(captured)
 assert (lab/'config/calm').read_text().strip()=='on'
 os.write(master,b'/calm\r'); drain(3)
 assert (lab/'config/calm').read_text().strip()=='off', 'Calm did not turn off'
 (evidence/'pi-calm-off.ansi').write_bytes(captured)
 os.write(master,b'/calm\r'); drain(3)
 assert (lab/'config/calm').read_text().strip()=='on', 'Calm did not turn on'
 (evidence/'pi-calm-on.ansi').write_bytes(captured)
 os.write(master,b'\x04'); drain(2)
finally:
 if process.poll() is None:
  os.killpg(process.pid,signal.SIGTERM)
  try: process.wait(timeout=5)
  except subprocess.TimeoutExpired: os.killpg(process.pid,signal.SIGKILL); process.wait()
 drain(.2); os.close(master)
 text=captured.decode('utf-8','replace')
 (evidence/'pi-calm.ansi').write_text(text)
 # Keep terminal output verbatim as evidence, including control sequences.
 (evidence/'pi-calm-result.json').write_text(json.dumps({'command':command,'grid':[40,120],'exit':process.returncode,'config':(lab/'config/calm').read_text(),'bytes':len(captured)},indent=2))
print(json.dumps({'exit':process.returncode,'bytes':len(captured),'tail':re.sub(r'\x1b\[[0-?]*[ -/]*[@-~]','',text)[-2500:]}))
assert 'presentation adapter unavailable' not in text, 'Calm adapter did not load'
assert process.returncode in (0,-15), 'Pi failed to run'
