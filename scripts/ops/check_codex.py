import tempfile,subprocess as sp,json,selectors
from pathlib import Path
tmp=Path(tempfile.mkdtemp(dir='/private/tmp'))
root=Path(__file__).resolve().parents[2]
bin='/Applications/ChatGPT.app/Contents/Resources/codex-cli/CodexCLI.app/Contents/MacOS/codex'
home=tmp/'codex'
home.mkdir()
(home/'config.toml').write_text(f"""
[analytics]
enabled = false
[mcp_servers.stateverge]
command = "{root}/scripts/ops/bridge"
args = ["--state", "{tmp}/queue", "--allow-tasks", "--worker", "serve"]
enabled = true
""")
process=sp.Popen([bin,'app-server','--listen','stdio://'],env=dict(PATH='/usr/bin:/bin',HOME=str(tmp),CODEX_HOME=str(home),TMPDIR=str(tmp)),cwd=tmp,stdin=sp.PIPE,stdout=sp.PIPE,stderr=sp.DEVNULL,bufsize=0)
def ask(i,m,p):
 x={'method':m,'params':p}
 if i:x['id']=i
 process.stdin.write(json.dumps(x).encode()+b'\n')
 if not i:return
 sel=selectors.DefaultSelector();sel.register(process.stdout,1)
 while sel.select(8):
  raw=process.stdout.readline()
  if not raw:break
  z=json.loads(raw)
  if z.get('id')==i:
   print(m,z.get('error',{}).get('code'),list(z.get('result',{}))[:8])
   return z.get('result',{})
 raise RuntimeError('no response')
try:
 ask(1,'initialize',{'clientInfo':{'name':'stateverge','version':'1.0'}})
 ask(None,'initialized',{})
 t=ask(2,"thread/start",dict(ephemeral=True,cwd=str(tmp),sandbox="read-only",approvalPolicy="on-request"))
 if 'thread' not in t:raise RuntimeError("thread unavailable")
 tid=t['thread']['id']
 import time
 for i in range(6):
  out=ask(3+i,"mcpServerStatus/list",dict(threadId=tid))
  if any(x.get('name')=='stateverge' and len(x.get('tools',{}))==11 for x in out.get('data',[])):break
  time.sleep(.5)
 def call(n,tool,**args):
  a=ask(n,'mcpServer/tool/call',dict(threadId=tid,server='stateverge',tool=tool,arguments=args))
  if not a or a.get('isError'):raise RuntimeError('tool unavailable')
  return a.get('structuredContent') or json.loads(a['content'][0]['text'])
 j=call(11,'submit_task',kind='project_status',request_id='acceptance')
 for i in range(12):
  time.sleep(.4)
  a=call(12+i,'get_task_result',job_id=j['id'])
  if a.get('state')=='COMPLETED':break
 print(a['state'],a['id'],a['result']['operation'],a['result']['sha256'])
 assert a['result']['sha256']==__import__('hashlib').sha256((root/'docs/PROJECT_STATUS.md').read_bytes()).hexdigest()
finally:
 process.stdin.close()
 try:process.wait(timeout=3)
 except sp.TimeoutExpired:process.terminate();process.wait()
