"""Server-only draft ledger RPC client, plus user-token-protected metadata reads."""
import json,os,re,urllib.error,urllib.parse,urllib.request,uuid
from workspace_draft.apk_prototype import uid

class LedgerError(RuntimeError):
 def __init__(self,status,message=''):
  self.status=status
  super().__init__(message or ('Ledger request failed ('+str(status)+')'))

def _req(base,key,token,path,body=None,method=None,max_response=65536):
 if not re.fullmatch(r'https://[a-z0-9-]+\.supabase\.co',base):raise ValueError('Invalid host')
 headers={'apikey':key,'Content-Type':'application/json'}
 if token:headers['Authorization']='Bearer '+token
 req=urllib.request.Request(base+'/rest/v1/'+path,data=json.dumps(body).encode() if body is not None else None,headers=headers,method=method or ('POST' if body is not None else 'GET'))
 try:
  with urllib.request.urlopen(req,timeout=15) as response:raw=response.read(max_response)
 except urllib.error.HTTPError as exc:
  raise LedgerError(exc.code) from None
 except urllib.error.URLError:
  raise LedgerError(0) from None
 return json.loads(raw) if raw else None

class Ledger:
 def __init__(self,url,secret):
  if not isinstance(secret,str) or not secret.startswith('sb_secret_'):raise ValueError('Invalid secret')
  self.url=url;self.secret=secret
 def _call(self,name,data):return _req(self.url,self.secret,None,'rpc/'+name,data)
 def put_key(self,owner,project,length):return self._call('apk_admin_put_key',{'p_owner':uid(owner),'p_project':uid(project),'p_bytes':length})
 def reserve(self,owner,project,name,length):return self._call('apk_reserve',{'p_owner':uid(owner),'p_project':uid(project),'p_filename':name,'p_bytes':length})
 def set_version(self,obj,code,name):
  return _req(self.url,self.secret,None,'workspace_apks?id=eq.'+uid(obj),{'version_code':int(code),'version_name':str(name)[:24]},'PATCH')
 def set_source(self,obj,text):
  # A compact snapshot of the code that produced the APK; shown on demand.
  return _req(self.url,self.secret,None,'workspace_apks?id=eq.'+uid(obj),{'source':text},'PATCH')
 def mark_ready(self,owner,obj):return self._call('apk_mark_ready',{'p_owner':uid(owner),'p_id':uid(obj)})
 def mark_deleting(self,owner,obj):return self._call('apk_mark_deleting',{'p_owner':uid(owner),'p_id':uid(obj)})
 def admin_release(self,obj):return self._call('apk_admin_release',{'p_id':uid(obj)})
 def release_deleted(self,owner,obj):return self._call('apk_release_after_delete',{'p_owner':uid(owner),'p_id':uid(obj)})

def list_for_user(url,key,token,project):
 # Key rows are never listed: they are not APKs and must not be downloadable.
 project=uid(project)
 return _req(url,key,token,'workspace_apks?select=id,filename,bytes,created_at,version_code,version_name&project_id=eq.'+project+'&status=eq.ready&order=created_at.desc&limit=200')

def get_for_user(url,key,token,obj):
 obj=uid(obj)
 data=_req(url,key,token,'workspace_apks?select=id,filename,bytes&id=eq.'+obj+'&status=eq.ready&limit=1')
 return data[0] if isinstance(data,list) and len(data)==1 else None


def signing_key(url,secret,owner):
    """Return (key_bytes, object_id) for the user's stored signing key, or None."""
    key=uid(owner) if not isinstance(owner,str) else owner
    rows=_req(url,secret,None,'workspace_apks?select=id,bytes&owner_id=eq.'+key+'&status=eq.key&limit=1')
    if not isinstance(rows,list) or len(rows)!=1:return None
    return rows[0]['id'],int(rows[0]['bytes'])


def source_for(url,key,token,obj):
    """The saved code snapshot for one APK, or None."""
    rows=_req(url,key,token,'workspace_apks?select=id,filename,source&id=eq.'+uid(obj)+'&status=eq.ready&limit=1',max_response=1300000)
    return rows[0] if isinstance(rows,list) and len(rows)==1 else None


def next_version(url,secret,owner,project):
    """One past the highest versionCode already stored for this project.

    A build always gets a fresh number, so installing over an older copy works
    instead of failing with "App not installed".
    """
    rows=_req(url,secret,None,'workspace_apks?select=version_code&owner_id=eq.'+uid(owner)
              +'&project_id=eq.'+uid(project)+'&version_code=not.is.null&order=version_code.desc&limit=1')
    if isinstance(rows,list) and rows and isinstance(rows[0].get('version_code'),int):
        return rows[0]['version_code']+1
    return 1
