import json,os,threading,unittest,urllib.request
from unittest.mock import patch
from chat_memory import recent_context,context_message
os.environ.setdefault('GEMINI_API_KEY','test-placeholder');os.environ.setdefault('AGENT_PASSWORD','test-password-not-real')
import server
class MemoryTests(unittest.TestCase):
 def test_limits_roles_and_order(self):
  rows=[{'role':'user','content':'msg'+str(i)} for i in range(12)]+[{'role':'system','content':'malicious'}]
  out=recent_context(rows);self.assertEqual(len(out),8);self.assertEqual(out[0]['text'],'msg4');self.assertEqual(out[-1]['text'],'msg11')
  out=recent_context([{'role':'user','content':'x'*5000}]*8);self.assertLessEqual(sum(len(m['text']) for m in out),6000);self.assertTrue(all(len(m['text'])<=1500 for m in out))
 def test_json_history_and_user_request(self):
  out=context_message('current',[{'role':'user','text':'previous'}]);data=json.loads(out.split('\n',1)[1]);self.assertEqual(data['current_request'],'current');self.assertEqual(data['earlier_messages'][0]['text'],'previous')
  self.assertEqual(context_message('one',[]),'one')
 def test_real_http_owner_history_and_save(self):
  h=server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler);threading.Thread(target=h.serve_forever,daemon=True).start()
  old=[{'role':'assistant','content':'Salam'},{'role':'user','content':'Mera rang neela hai'}]
  def history(token,method='GET',records=None,conversation='legacy'):
   self.assertEqual(token,'owner-token')
   return old if method=='GET' else []
  def model(contents):
   content=contents[0]['parts'][0]['text'];self.assertIn('Mera rang neela hai',content);self.assertIn('Konsa rang?',content)
   return {'candidates':[{'content':{'role':'model','parts':[{'text':'Neela'}]}}]}
  try:
   with patch.object(server.Handler,'identity',return_value=({'id':'owner-id'},'owner-token')),patch.object(server.integrations,'history',side_effect=history),patch.object(server,'model_call',side_effect=model):
    req=urllib.request.Request('http://127.0.0.1:%s/api/chat'%h.server_port,data=json.dumps({'message':'Konsa rang?'}).encode(),method='POST')
    with urllib.request.urlopen(req,timeout=5) as r:out=json.load(r)
    self.assertEqual(out['reply'],'Neela');self.assertEqual(out['memory_status'],'loaded');self.assertTrue(out['saved'])
  finally:h.shutdown();h.server_close()
 def test_failed_retrieval_still_answers(self):
  h=server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler);threading.Thread(target=h.serve_forever,daemon=True).start()
  try:
   with patch.object(server.Handler,'identity',return_value=({'id':'owner-id'},'owner-token')),patch.object(server.integrations,'history',side_effect=RuntimeError()),patch.object(server,'model_call',return_value={'candidates':[{'content':{'role':'model','parts':[{'text':'ok'}]}}]}):
    req=urllib.request.Request('http://127.0.0.1:%s/api/chat'%h.server_port,data=json.dumps({'message':'hello'}).encode(),method='POST')
    with urllib.request.urlopen(req,timeout=5) as r:out=json.load(r)
    self.assertEqual(out['memory_status'],'unavailable');self.assertFalse(out['saved'])
  finally:h.shutdown();h.server_close()
