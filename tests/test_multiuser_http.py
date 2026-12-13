import json,os,threading,unittest,urllib.request,urllib.error
from unittest.mock import patch
os.environ.setdefault('GEMINI_API_KEY','test-placeholder');os.environ.setdefault('AGENT_PASSWORD','test-password-not-real')
import server,integrations
class MultiuserHTTPTests(unittest.TestCase):
 def setUp(self):
  self.http=server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler);threading.Thread(target=self.http.serve_forever,daemon=True).start();self.base='http://127.0.0.1:%s'%self.http.server_port;server.sandbox_last_attempt=0
 def tearDown(self):self.http.shutdown();self.http.server_close();server.sandbox_last_attempt=0
 def post(self,path,data):
  req=urllib.request.Request(self.base+path,data=json.dumps(data).encode(),method='POST')
  try:
   with urllib.request.urlopen(req,timeout=10) as r:return r.status,json.load(r)
  except urllib.error.HTTPError as e:return e.code,json.load(e)
 def test_guest_cannot_access_private_github(self):
  guest={'id':'guest','email':'guest@example.com'}
  with patch.object(server.Handler,'identity',return_value=(guest,'guest-token')),patch.object(integrations,'AUDIENCE','all_google'),patch.object(integrations,'OWNER','owner@example.com'),patch.object(integrations,'history',return_value=[]),patch.object(server,'reserve_guest_usage',return_value=True),patch.object(server,'ask',return_value={'reply':'ok','files':[]}) as ask:
   self.assertEqual(self.post('/api/chat',{'message':'read repo'})[0],200);self.assertFalse(ask.call_args.kwargs['github_allowed'])
 def test_guest_sandbox_needs_durable_quota(self):
  guest={'id':'guest','email':'guest@example.com'}
  with patch.object(server.Handler,'identity',return_value=(guest,'guest-token')),patch.object(integrations,'AUDIENCE','all_google'),patch.object(integrations,'OWNER','owner@example.com'),patch.dict(os.environ,{'DAYTONA_API_KEY':'fake'}),patch.object(server,'reserve_guest_usage',return_value=False) as reserve,patch.object(server,'run_code') as run:
   self.assertEqual(self.post('/api/code-run',{'code':'print(1)','language':'python'})[0],429);reserve.assert_called_once();run.assert_not_called()
 def test_guest_chat_quota_failure_stops_model(self):
  guest={'id':'guest','email':'guest@example.com'}
  with patch.object(server.Handler,'identity',return_value=(guest,'guest-token')),patch.object(integrations,'AUDIENCE','all_google'),patch.object(integrations,'OWNER','owner@example.com'),patch.object(server,'reserve_guest_usage',return_value=False),patch.object(server,'ask') as ask:
   self.assertEqual(self.post('/api/chat',{'message':'Hello'})[0],429);ask.assert_not_called()
 def test_owner_bypasses_guest_quota_but_keeps_private_repo(self):
  owner={'id':'owner','email':'owner@example.com'}
  with patch.object(server.Handler,'identity',return_value=(owner,'owner-token')),patch.object(integrations,'AUDIENCE','all_google'),patch.object(integrations,'OWNER','owner@example.com'),patch.object(integrations,'history',return_value=[]),patch.object(server,'reserve_guest_usage') as reserve,patch.object(server,'ask',return_value={'reply':'ok','files':[]}) as ask:
   self.assertEqual(self.post('/api/chat',{'message':'Hello'})[0],200);reserve.assert_not_called();self.assertTrue(ask.call_args.kwargs['github_allowed'])
 def test_guest_successful_run_requires_guest_token_quota(self):
  guest={'id':'guest','email':'guest@example.com'}
  with patch.object(server.Handler,'identity',return_value=(guest,'guest-token')),patch.object(integrations,'AUDIENCE','all_google'),patch.object(integrations,'OWNER','owner@example.com'),patch.dict(os.environ,{'DAYTONA_API_KEY':'fake'}),patch.object(server,'reserve_guest_usage',return_value=True) as reserve,patch.object(server,'run_code',return_value={'exit_code':0,'output':'1'}) as run:
   status,body=self.post('/api/code-run',{'code':'print(1)','language':'python'});self.assertEqual(status,200);self.assertTrue(body['deleted']);self.assertEqual(reserve.call_args.args[-2:],('guest','sandbox'));run.assert_called_once()
 def test_owner_and_guest_memory_separate_even_same_thread_id(self):
  users={'owner-token':{'id':'owner','email':'owner@example.com'},'guest-token':{'id':'guest','email':'guest@example.com'}};messages={'owner-token':'owner private phrase','guest-token':'guest personal phrase'};contexts=[]
  def identity(handler):
   token=handler.headers['Authorization'].split(' ',1)[1];return users[token],token
  def history(token,method='GET',records=None,conversation='legacy'):
   return [{'role':'user','content':messages[token]}] if method=='GET' else []
  def ask(message,**kwargs):contexts.append(kwargs['history_context']);return {'reply':'ok','files':[]}
  with patch.object(server.Handler,'identity',identity),patch.object(integrations,'AUDIENCE','all_google'),patch.object(integrations,'OWNER','owner@example.com'),patch.object(integrations,'history',side_effect=history),patch.object(server,'reserve_guest_usage',return_value=True),patch.object(server,'ask',side_effect=ask):
   for token in ('owner-token','guest-token'):
    req=urllib.request.Request(self.base+'/api/chat',data=b'{"message":"hello","conversation":"legacy"}',method='POST',headers={'Authorization':'Bearer '+token})
    with urllib.request.urlopen(req,timeout=5) as r:self.assertEqual(r.status,200)
  self.assertIn('owner private phrase',str(contexts[0]));self.assertNotIn('guest personal phrase',str(contexts[0]));self.assertIn('guest personal phrase',str(contexts[1]));self.assertNotIn('owner private phrase',str(contexts[1]))
 def test_guest_search_is_limited_per_message(self):
  calls=[{'functionCall':{'name':'web_search','args':{'query':'one'}}},{'functionCall':{'name':'web_search','args':{'query':'two'}}}]
  first={'candidates':[{'content':{'role':'model','parts':calls}}]};last={'candidates':[{'content':{'role':'model','parts':[{'text':'done'}]}}]}
  with patch.object(server,'model_call',side_effect=[first,last]),patch.object(server.tools,'search',return_value={'results':[]}) as search:
   self.assertEqual(server.ask('search',guest=True)['reply'],'done');self.assertEqual(search.call_count,1)
 def test_guest_cannot_choose_another_user_for_quota(self):
  guest={'id':'verified-user','email':'guest@example.com'}
  with patch.object(server.Handler,'identity',return_value=(guest,'guest-token')),patch.object(integrations,'AUDIENCE','all_google'),patch.object(integrations,'OWNER','owner@example.com'),patch.object(server,'reserve_guest_usage',return_value=False) as reserve:
   status,_=self.post('/api/chat',{'message':'Hello','user_id':'victim-user','owner_id':'victim-user'})
   self.assertEqual(status,429);self.assertEqual(reserve.call_args.args,(integrations.URL,'verified-user','chat'))
 def test_staged_guest_still_requires_quota(self):
  guest={'id':'guest','email':'guest@example.com'}
  with patch.object(server.Handler,'identity',return_value=(guest,'guest-token')),patch.object(integrations,'AUDIENCE','test_google'),patch.object(integrations,'OWNER','owner@example.com'),patch.object(server,'reserve_guest_usage',return_value=False) as quota,patch.object(server,'ask') as ask:
   self.assertEqual(self.post('/api/chat',{'message':'Hello'})[0],429);quota.assert_called_once();ask.assert_not_called()
