import json,os,threading,unittest,urllib.request,urllib.error
from unittest.mock import patch
os.environ.setdefault('GEMINI_API_KEY','test-placeholder');os.environ.setdefault('AGENT_PASSWORD','test-password-not-real')
import server,integrations
A='a761c5a3-e0b5-4bd1-b8ab-c954997e9685';B='c33a76ca-24fa-47c5-ae50-3d791ea36a12'
class SessionsTest(unittest.TestCase):
 def test_input_validation(self):
  for value in ('legacy',A,B):self.assertTrue(integrations.valid_conversation(value))
  for value in ('foo','legacy&owner_id=neq.x','../../',None):self.assertFalse(integrations.valid_conversation(value))
 def test_real_http_separate_threads_and_old_chat(self):
  h=server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler);threading.Thread(target=h.serve_forever,daemon=True).start();url='http://127.0.0.1:%s'%h.server_port
  stored={'legacy':[{'role':'user','content':'Old secret phrase'}],A:[{'role':'user','content':'Blue banana'}],B:[]};seen=[]
  def hist(token,method='GET',records=None,conversation='legacy'):
   self.assertEqual(token,'owner-token')
   if method=='GET':return list(reversed(stored[conversation]))
   if method=='POST':
    for record in records:stored[record.get('conversation_id') or 'legacy'].append(record)
    return []
  def model(contents):
   text=contents[0]['parts'][0]['text'];seen.append(text)
   return {'candidates':[{'content':{'role':'model','parts':[{'text':'answer'}]}}]}
  try:
   with patch.object(server.Handler,'identity',return_value=({'id':'owner'},'owner-token')),patch.object(server.integrations,'history',side_effect=hist),patch.object(server,'model_call',side_effect=model):
    for conv in (A,B,'legacy'):
     req=urllib.request.Request(url+'/api/chat',data=json.dumps({'message':'question','conversation':conv}).encode(),method='POST')
     with urllib.request.urlopen(req,timeout=5) as r:self.assertTrue(json.load(r)['saved'])
    self.assertIn('Blue banana',seen[0]);self.assertNotIn('Old secret phrase',seen[0]);self.assertNotIn('Blue banana',seen[1]);self.assertNotIn('Old secret phrase',seen[1]);self.assertIn('Old secret phrase',seen[2]);self.assertEqual(stored[A][-1]['conversation_id'],A);self.assertEqual(stored['legacy'][-1]['conversation_id'],None)
    with urllib.request.urlopen(url+'/api/history?conversation='+A,timeout=5) as r:out=json.load(r)
    self.assertIn('Blue banana',str(out));self.assertNotIn('Old secret phrase',str(out))
    with self.assertRaises(urllib.error.HTTPError) as e:urllib.request.urlopen(url+'/api/history?conversation=invalid',timeout=5)
    self.assertEqual(e.exception.code,400)
  finally:h.shutdown();h.server_close()
