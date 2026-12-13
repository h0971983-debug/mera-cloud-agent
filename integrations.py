"""Server-side authentication, private history and tightly scoped GitHub reading."""
import json,os,re,urllib.request,urllib.error,urllib.parse
URL=os.environ.get('SUPABASE_URL','').rstrip('/')
PUBLIC_KEY=os.environ.get('SUPABASE_PUBLISHABLE_KEY','')
OWNER=os.environ.get('OWNER_GOOGLE_EMAIL','').strip().lower()
MODE=os.environ.get('AUTH_MODE','password')
AUDIENCE=os.environ.get('AUTH_AUDIENCE','owner')
TEST_GOOGLE_EMAILS={email.strip().lower() for email in os.environ.get('TEST_GOOGLE_EMAILS','').split(',') if email.strip()}
GH_TOKEN=os.environ.get('GITHUB_READ_TOKEN','')
GH_REPO='h0971983-debug/agent-read-practice'
if MODE not in ('password','hybrid','google'): raise SystemExit('AUTH_MODE invalid')
if AUDIENCE not in ('owner','test_google','all_google'): raise SystemExit('AUTH_AUDIENCE invalid')
if URL and not re.fullmatch(r'https://[a-z0-9-]+\.supabase\.co',URL): raise SystemExit('Invalid SUPABASE_URL')
if MODE in ('hybrid','google') and (not URL or not PUBLIC_KEY or not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+',OWNER)): raise SystemExit('Supabase URL, publishable key and owner email required')
def is_owner(user):
 return isinstance(user,dict) and isinstance(user.get('email'),str) and bool(OWNER) and user['email'].strip().lower()==OWNER

def user_for_token(token):
 if not URL or not PUBLIC_KEY or not OWNER or len(token)>5000: return None
 req=urllib.request.Request(URL+'/auth/v1/user',headers={'apikey':PUBLIC_KEY,'Authorization':'Bearer '+token})
 try:
  with urllib.request.urlopen(req,timeout=8) as resp: data=json.load(resp)
  metadata=data.get('app_metadata') if isinstance(data,dict) else None
  providers=metadata.get('providers') if isinstance(metadata,dict) else None
  valid=(isinstance(data,dict) and isinstance(data.get('email'),str) and data.get('email_confirmed_at') and isinstance(providers,list) and 'google' in providers and isinstance(data.get('id'),str) and data['id'])
  return data if valid and (AUDIENCE=='all_google' or is_owner(data) or (AUDIENCE=='test_google' and data['email'].strip().lower() in TEST_GOOGLE_EMAILS)) else None
 except (urllib.error.URLError,TimeoutError,ValueError): return None

def valid_conversation(value):
 return value=='legacy' or (isinstance(value,str) and bool(re.fullmatch(r'[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}',value)))

def history(token,method='GET',records=None,conversation='legacy'):
 if not valid_conversation(conversation):raise ValueError('Invalid conversation')
 target=URL+'/rest/v1/agent_messages'
 if method=='GET': target+='?select=role,content,created_at&order=id.desc&limit=80&conversation_id='+('is.null' if conversation=='legacy' else 'eq.'+conversation)
 if method=='DELETE':
  if not isinstance(records,str) or not re.fullmatch(r'[0-9a-fA-F-]{36}',records): raise ValueError('Invalid owner')
  target+='?owner_id=eq.'+records;records=None
 body=json.dumps(records).encode() if records is not None else None
 headers={'apikey':PUBLIC_KEY,'Authorization':'Bearer '+token,'Content-Type':'application/json','Prefer':'return=minimal'}
 req=urllib.request.Request(target,data=body,headers=headers,method=method)
 with urllib.request.urlopen(req,timeout=10) as resp:
  raw=resp.read(4000000)
  return json.loads(raw) if raw else []

def conversations(token):
 target=URL+'/rest/v1/agent_messages?select=conversation_id,created_at&order=id.desc&limit=500'
 req=urllib.request.Request(target,headers={'apikey':PUBLIC_KEY,'Authorization':'Bearer '+token})
 with urllib.request.urlopen(req,timeout=10) as resp:data=json.loads(resp.read(300000))
 found=[];seen=set()
 for row in data:
  cid=row.get('conversation_id') or 'legacy'
  if valid_conversation(cid) and cid not in seen:
   seen.add(cid);found.append({'id':cid,'updated':row.get('created_at')})
 return found

def github_read(path=''):
 if not GH_TOKEN: return {'error':'GitHub read-only access abhi configure nahin hai.'}
 if not isinstance(path,str) or len(path)>300 or path.startswith('/') or any(x in path.split('/') for x in ('.','..')) or not re.fullmatch(r'[A-Za-z0-9_./ -]*',path): return {'error':'Invalid file path.'}
 # Fixed GitHub endpoint + fixed selected practice repository. No write method.
 url='https://api.github.com/repos/'+GH_REPO+'/contents/'+urllib.parse.quote(path,safe='/')
 req=urllib.request.Request(url,headers={'Accept':'application/vnd.github+json','Authorization':'Bearer '+GH_TOKEN,'User-Agent':'MeraCloudAgent','X-GitHub-Api-Version':'2022-11-28'})
 try:
  with urllib.request.urlopen(req,timeout=15) as r: data=json.loads(r.read(300000))
  if isinstance(data,list): return {'entries':[{'name':x.get('name'),'type':x.get('type'),'path':x.get('path')} for x in data[:100]]}
  import base64
  if data.get('encoding')!='base64' or int(data.get('size',0))>50000: return {'error':'File read limit ya type supported nahin.'}
  raw=base64.b64decode(data['content']);return {'path':data.get('path'),'content':raw.decode('utf-8','replace')[:30000]}
 except (urllib.error.URLError,TimeoutError,ValueError,KeyError):return {'error':'Test repo parhne mein masla. Access aur repo permission check karein.'}
