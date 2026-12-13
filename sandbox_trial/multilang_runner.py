"""Run a single approved code block inside a disposable, network-blocked sandbox."""
from sandbox_trial.python_runner import run_python

# Fixed paths and commands. User code is uploaded as bytes, never interpolated into shell commands.
CONFIG={
 'javascript':('/tmp/agent-main.js','command -v node >/dev/null 2>&1 || { echo "Node.js is not installed in this sandbox."; exit 127; }; timeout 20s node /tmp/agent-main.js'),
 'cpp':('/tmp/agent-main.cpp','command -v g++ >/dev/null 2>&1 || { echo "C++ compiler g++ is not installed in this sandbox."; exit 127; }; timeout 20s g++ -std=c++17 /tmp/agent-main.cpp -o /tmp/agent-program && timeout 20s /tmp/agent-program'),
 'java':('/tmp/Main.java','command -v javac >/dev/null 2>&1 && command -v java >/dev/null 2>&1 || { echo "Java compiler or runtime is not installed in this sandbox."; exit 127; }; timeout 20s javac -d /tmp /tmp/Main.java && timeout 20s java -cp /tmp Main'),
}
def run_code(client,params_type,language,code):
 if language not in ('python',*CONFIG):raise ValueError('Language supported nahin hai.')
 if not isinstance(code,str) or not code.strip() or len(code.encode('utf-8'))>12000:raise ValueError('Code invalid ya bohat bara hai.')
 if language=='python':return run_python(client,params_type,code)
 path,command=CONFIG[language]
 options={'language':'python','public':False,'network_block_all':True,'ttl_minutes':5,'auto_stop_interval':2,'auto_delete_interval':0,'ephemeral':True,'labels':{'purpose':'agent-code-run'}}
 if language=='java':options['snapshot']='agent-java-17'
 params=params_type(**options)
 sandbox=None
 try:
  sandbox=client.create(params,timeout=60)
  sandbox.fs.upload_file(code.encode('utf-8'),path,timeout=20)
  result=sandbox.process.exec(command,timeout=50)
  return {'output':str(result.result or '')[:12000],'exit_code':int(result.exit_code)}
 finally:
  if sandbox is not None:client.delete(sandbox,timeout=60,wait=True)
