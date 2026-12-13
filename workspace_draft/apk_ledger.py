"""Server-only draft ledger RPC client, plus user-token-protected metadata reads."""
import json,os,re,urllib.parse,urllib.request,uuid
from workspace_draft.apk_prototype import uid

def _req(base,key,token,path,body=None):
 if not re.fullmatch(r'https://[a-z0-9-]+\.supabase\.co',base):raise ValueError('Invalid host')
 headers={'apikey':key,'Content-Type':'application/json'}
 if token:headers['Authorization']='Bearer '+token
 req=urllib.request.Request(base+'/rest/v1/'+path,data=json.dumps(body).encode() if body is not None else None,headers=headers,method='POST' if body is not None else 'GET')
 with urllib.request.urlopen(req,timeout=15) as response:raw=response.read(65536)
 return json.loads(raw) if raw else None

class Ledger:
 def __init__(self,url,secret):
  if not isinstance(secret,str) or not secret.startswith('sb_secret_'):raise ValueError('Invalid secret')
  self.url=url;self.secret=secret
 def _call(self,name,data):return _req(self.url,self.secret,None,'rpc/'+name,data)
 def reserve(self,owner,project,name,length):return self._call('apk_reserve',{'p_owner':uid(owner),'p_project':uid(project),'p_filename':name,'p_bytes':length})
 def mark_ready(self,owner,obj):return self._call('apk_mark_ready',{'p_owner':uid(owner),'p_id':uid(obj)})
 def mark_deleting(self,owner,obj):return self._call('apk_mark_deleting',{'p_owner':uid(owner),'p_id':uid(obj)})
 def release_deleted(self,owner,obj):return self._call('apk_release_after_delete',{'p_owner':uid(owner),'p_id':uid(obj)})

def list_for_user(url,key,token,project):
 project=uid(project)
 return _req(url,key,token,'workspace_apks?select=id,filename,bytes,created_at&project_id=eq.'+project+'&order=created_at.desc&limit=200')

def get_for_user(url,key,token,obj):
 obj=uid(obj)
 data=_req(url,key,token,'workspace_apks?select=id,filename,bytes&id=eq.'+obj+'&limit=1')
 return data[0] if isinstance(data,list) and len(data)==1 else None
