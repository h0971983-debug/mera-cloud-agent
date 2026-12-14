"""Draft Supabase client; always uses the verified user's session, never server secret."""
import json, urllib.parse, urllib.request, uuid
from workspace_draft.prototype import clean_path, clean_title, MAX_FILE_BYTES

def _uuid(value):
    try: return str(uuid.UUID(value))
    except (ValueError, TypeError, AttributeError): raise ValueError('Invalid project') from None

def _request(url,key,token,resource,method='GET',body=None):
    if not url or not key or not token: raise ValueError('Missing credentials')
    req=urllib.request.Request(url.rstrip('/')+'/rest/v1/'+resource,
        data=json.dumps(body,ensure_ascii=True).encode() if body is not None else None,
        method=method,headers={'apikey':key,'Authorization':'Bearer '+token,'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=10) as res:
        data=res.read(240000)
    return json.loads(data) if data else None

def projects(url,key,token):
    return _request(url,key,token,'workspace_projects?select=id,title,created_at&order=created_at.asc&limit=20')

def files(url,key,token,project):
    project=_uuid(project)
    return _request(url,key,token,'workspace_files?select=path,updated_at&project_id=eq.'+project+'&order=path.asc&limit=30')

def read_file(url,key,token,project,path):
    project,path=_uuid(project),clean_path(path)
    encoded=urllib.parse.quote(path,safe='')
    return _request(url,key,token,'workspace_files?select=path,content,updated_at,revision&project_id=eq.'+project+'&path=eq.'+encoded+'&limit=1')

def create_project(url,key,token,title):
    return _request(url,key,token,'rpc/workspace_create_project','POST',{'p_title':clean_title(title)})

def save_file(url,key,token,project,path,content,expected):
    project,path=_uuid(project),clean_path(path)
    if not isinstance(content,str) or '\x00' in content or len(content.encode('utf-8'))>MAX_FILE_BYTES: raise ValueError('Invalid content')
    if expected is not None: expected=_uuid(expected)
    return _request(url,key,token,'rpc/workspace_save_file','POST',{'p_project':project,'p_path':path,'p_content':content,'p_expected':expected})

def delete_file(url,key,token,project,path,expected):
    project,path,expected=_uuid(project),clean_path(path),_uuid(expected)
    return _request(url,key,token,'rpc/workspace_delete_file','POST',{'p_project':project,'p_path':path,'p_expected':expected})

def delete_project(url,key,token,project):
    return _request(url,key,token,'rpc/workspace_delete_project','POST',{'p_project':_uuid(project)})

def list_history(url,key,token,project,path):
    project,path=_uuid(project),clean_path(path)
    return _request(url,key,token,'rpc/workspace_list_history','POST',{'p_project':project,'p_path':path})

def restore_file(url,key,token,project,path,expected,restore):
    project,path=_uuid(project),clean_path(path)
    expected,restore=_uuid(expected),_uuid(restore)
    return _request(url,key,token,'rpc/workspace_restore_file','POST',{'p_project':project,'p_path':path,'p_expected':expected,'p_restore':restore})
