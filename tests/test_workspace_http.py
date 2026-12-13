import json,os,threading,unittest,urllib.request,urllib.error
from unittest.mock import patch
os.environ.setdefault('GEMINI_API_KEY','test-placeholder');os.environ.setdefault('AGENT_PASSWORD','test-password-not-real')
import server
from workspace_draft import client
PROJECT='a761c5a3-e0b5-4bd1-b8ab-c954997e9685'
class Reply:
 def __init__(self,data):self.data=data
 def __enter__(self):return self
 def __exit__(self,*args):pass
 def read(self,n):return self.data
class ClientTests(unittest.TestCase):
 def test_uses_user_token_never_server_secret(self):
  requests=[]
  def fake(req,timeout):requests.append(req);return Reply(b'[]')
  with patch('urllib.request.urlopen',side_effect=fake):client.read_file('https://example.supabase.co','public-key','user-token',PROJECT,'src/main.py')
  req=requests[0];self.assertEqual(req.get_header('Authorization'),'Bearer user-token');self.assertEqual(req.get_header('Apikey'),'public-key');self.assertIn('src%2Fmain.py',req.full_url)
 def test_traversal_and_oversize_rejected_before_network(self):
  with patch('urllib.request.urlopen') as network:
   with self.assertRaises(ValueError):client.save_file('https://example.supabase.co','key','token',PROJECT,'../bad','x',None)
   with self.assertRaises(ValueError):client.save_file('https://example.supabase.co','key','token',PROJECT,'file','x'*32769,None)
   network.assert_not_called()
class WorkspaceHTTPTests(unittest.TestCase):
 def setUp(self):
  self.http=server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler);threading.Thread(target=self.http.serve_forever,daemon=True).start();self.base='http://127.0.0.1:%s'%self.http.server_port
 def tearDown(self):self.http.shutdown();self.http.server_close()
 def request(self,path,data=None):
  req=urllib.request.Request(self.base+path,data=json.dumps(data).encode() if data is not None else None,headers={'Content-Type':'application/json'})
  try:
   with urllib.request.urlopen(req,timeout=5) as r:return r.status,json.load(r)
  except urllib.error.HTTPError as e:return e.code,json.load(e)
 def test_disabled_by_default(self):
  with patch.object(server,'WORKSPACE_ENABLED',False),patch.object(server.workspace_client,'projects') as db:
   self.assertEqual(self.request('/api/workspace/projects')[0],404);db.assert_not_called()
 def test_workspace_requires_google_identity(self):
  with patch.object(server,'WORKSPACE_ENABLED',True),patch.object(server.Handler,'identity',return_value=({'id':None},None)),patch.object(server.workspace_client,'projects') as db:
   self.assertEqual(self.request('/api/workspace/projects')[0],401);db.assert_not_called()
 def test_signed_in_token_passed_untouched_and_ignores_owner_field(self):
  with patch.object(server,'WORKSPACE_ENABLED',True),patch.object(server.Handler,'identity',return_value=({'id':'verified'},'user-token')),patch.object(server.workspace_client,'save_file',return_value=PROJECT) as save:
   status,_=self.request('/api/workspace/files',{'project':PROJECT,'path':'main.py','content':'test','owner_id':'victim'})
   self.assertEqual(status,200);self.assertEqual(save.call_args.args[2:5],('user-token',PROJECT,'main.py'))
 def test_read_failure_does_not_expose_details(self):
  with patch.object(server,'WORKSPACE_ENABLED',True),patch.object(server.Handler,'identity',return_value=({'id':'verified'},'user-token')),patch.object(server.workspace_client,'files',side_effect=RuntimeError('private secret')):
   status,data=self.request('/api/workspace/files?project='+PROJECT);self.assertEqual(status,503);self.assertNotIn('private secret',str(data))
