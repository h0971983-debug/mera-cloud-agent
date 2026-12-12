"""Small, gated demo agent. No shell, package installation, or arbitrary network access."""
import ast,datetime,hmac,json,math,operator,os,re,urllib.request,urllib.error
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from pathlib import Path

ROOT=Path(__file__).resolve().parent
KEY=os.environ.get('GEMINI_API_KEY','')
PASSWORD=os.environ.get('AGENT_PASSWORD','')
MODEL=os.environ.get('GEMINI_MODEL','gemini-3.5-flash-lite')
if not re.fullmatch(r'[A-Za-z0-9._-]+',MODEL): raise SystemExit('Invalid GEMINI_MODEL')
if len(PASSWORD)<16: raise SystemExit('Set AGENT_PASSWORD to a long random value (at least 16 characters).')
if not KEY: raise SystemExit('Set GEMINI_API_KEY in server environment, not in source code.')
OPS={ast.Add:operator.add,ast.Sub:operator.sub,ast.Mult:operator.mul,ast.Div:operator.truediv,ast.Mod:operator.mod,ast.USub:operator.neg,ast.UAdd:operator.pos}
def calculate(expr):
 if len(expr)>160: raise ValueError('Expression too long')
 def walk(n,depth=0):
  if depth>20: raise ValueError('Expression too complex')
  if isinstance(n,ast.Constant) and type(n.value) in (int,float): v=n.value
  elif isinstance(n,ast.BinOp) and type(n.op) in OPS: v=OPS[type(n.op)](walk(n.left,depth+1),walk(n.right,depth+1))
  elif isinstance(n,ast.UnaryOp) and type(n.op) in OPS: v=OPS[type(n.op)](walk(n.operand,depth+1))
  else: raise ValueError('Only basic arithmetic is supported')
  if abs(v)>1e100 or not math.isfinite(v): raise ValueError('Number too large')
  return v
 return walk(ast.parse(expr,mode='eval').body)
TOOLS=[{'functionDeclarations':[{'name':'calculate','description':'Calculate basic arithmetic. Supports +, -, *, /, %, parentheses; no powers.','parameters':{'type':'object','properties':{'expression':{'type':'string'}},'required':['expression']}},{'name':'current_time_utc','description':'Get the current UTC time.','parameters':{'type':'object','properties':{}}}]}]
SYSTEM='You are a helpful assistant. Speak Roman Urdu if the user does. Use tools for arithmetic or current UTC time. Never claim to have installed software, searched the web, accessed GitHub, or edited files: you cannot. Mention limits honestly. Do not ask for passwords or API keys.'
def model_call(contents):
 payload={'systemInstruction':{'parts':[{'text':SYSTEM}]},'contents':contents,'tools':TOOLS}
 req=urllib.request.Request('https://generativelanguage.googleapis.com/v1beta/models/'+MODEL+':generateContent',data=json.dumps(payload).encode(),headers={'Content-Type':'application/json','x-goog-api-key':KEY},method='POST')
 with urllib.request.urlopen(req,timeout=35) as res: return json.load(res)
def ask(message):
 contents=[{'role':'user','parts':[{'text':message}]}]; used=[]
 for _ in range(4):
  data=model_call(contents); candidates=data.get('candidates',[])
  if not candidates: raise ValueError('AI ne jawab nahin diya. Quota ya model settings check karein.')
  content=candidates[0]['content']; parts=content.get('parts',[]); calls=[p['functionCall'] for p in parts if 'functionCall' in p]
  if not calls:
   return {'reply':'\n'.join(p.get('text','') for p in parts).strip() or 'Koi text jawab nahin mila.','tools':used}
  contents.append(content);results=[]
  for call in calls[:3]:
   name=call.get('name','');args=call.get('args',{})
   try:
    if name=='calculate': output=str(calculate(str(args.get('expression',''))))
    elif name=='current_time_utc': output=datetime.datetime.now(datetime.timezone.utc).isoformat()
    else: output='Tool available nahin hai.'
   except (ValueError,TypeError,ZeroDivisionError,OverflowError,SyntaxError): output='Calculation nahin ho saki.'
   used.append(name);results.append({'functionResponse':{'name':name,'response':{'result':output}}})
  contents.append({'role':'user','parts':results})
 raise ValueError('Tool steps ki limit poori ho gai.')
class Handler(BaseHTTPRequestHandler):
 def log_message(self,format,*args): pass
 def send(self,status,body,ctype='application/json; charset=utf-8'):
  if isinstance(body,dict):body=json.dumps(body,ensure_ascii=False).encode()
  self.send_response(status);self.send_header('Content-Type',ctype);self.send_header('Content-Length',str(len(body)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('X-Frame-Options','DENY');self.send_header('Content-Security-Policy',"default-src 'self'; style-src 'self'; script-src 'self'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'");self.end_headers();self.wfile.write(body)
 def do_GET(self):
  files={'/':('index.html','text/html; charset=utf-8'),'/app.js':('app.js','text/javascript; charset=utf-8'),'/style.css':('style.css','text/css; charset=utf-8')}
  if self.path not in files: return self.send(404,{'error':'Not found'})
  name,ct=files[self.path];self.send(200,(ROOT/'static'/name).read_bytes(),ct)
 def do_POST(self):
  if self.path!='/api/chat':return self.send(404,{'error':'Not found'})
  auth=self.headers.get('Authorization','')
  if not hmac.compare_digest(auth,'Bearer '+PASSWORD):return self.send(401,{'error':'Access password durust nahin.'})
  try:
   length=int(self.headers.get('Content-Length','0'))
   if length<1 or length>12000:return self.send(413,{'error':'Message bohat bara hai.'})
   data=json.loads(self.rfile.read(length));message=data.get('message','')
   if not isinstance(message,str) or not 1<=len(message.strip())<=4000: raise ValueError('Message 1 se 4000 characters tak likhein.')
   return self.send(200,ask(message))
  except urllib.error.HTTPError as e:
   if e.code==429:return self.send(429,{'error':'AI ki free limit poori ho gayi. Baad mein dobara koshish karein.'})
   return self.send(502,{'error':f'AI service ne error diya ({e.code}). Server ki model aur API settings check karein.'})
  except (ValueError,TypeError,json.JSONDecodeError) as e:return self.send(400,{'error':str(e)[:200]})
  except Exception:return self.send(502,{'error':'AI service se rabta nahin ho saka. Baad mein koshish karein.'})
if __name__=='__main__': ThreadingHTTPServer(('0.0.0.0',int(os.environ.get('PORT','8000'))),Handler).serve_forever()
