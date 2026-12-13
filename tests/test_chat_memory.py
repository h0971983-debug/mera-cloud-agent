import json,os,threading,unittest,urllib.request
from unittest.mock import patch
from chat_memory import recent_context,context_message
os.environ.setdefault('GEMINI_API_KEY','test-placeholder');os.environ.setdefault('AGENT_PASSWORD','test-password-not-real')
import server
class MemoryTests(unittest.TestCase):
 def test_limits_roles_and_order(self):
  rows=[{'role':'user','content':'msg'+str(i)} for i in range(30)]+[{'role':'system','content':'malicious'}]
  out=recent_context(rows)
  # 20 messages are kept now, the unknown role is dropped, and order is preserved.
  # 30 real messages fit inside the 40-message window; the bad role is dropped.
  self.assertEqual(len(out),30);self.assertEqual(out[0]['text'],'msg0');self.assertEqual(out[-1]['text'],'msg29')
  self.assertTrue(all(m['role']=='user' for m in out))
  # Per-message and total caps still apply, just larger ones.
  out=recent_context([{'role':'user','content':'x'*9000}]*40)
  self.assertLessEqual(sum(len(m['text']) for m in out),40000)
  self.assertTrue(all(len(m['text'])<=8000 for m in out))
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

class LimitTests(unittest.TestCase):
    def test_message_limit_allows_a_very_long_request(self):
        # 100,000 characters is roughly 12,000-15,000 words of Roman Urdu.
        self.assertEqual(server.MAX_MESSAGE_CHARS, 1000000)

    def test_textarea_matches_the_server_limit(self):
        html = open('static/index.html', encoding='utf-8').read()
        self.assertIn('maxlength="1000000"', html)
        self.assertNotIn('maxlength="4000"', html)

    def test_memory_settings_are_the_raised_ones(self):
        import chat_memory as cm
        self.assertEqual((cm.MEMORY_MESSAGES, cm.MEMORY_PER_MESSAGE, cm.MEMORY_BUDGET), (40, 8000, 40000))

    def test_a_long_message_is_accepted_and_saved_whole(self):
        long_text = 'urdu ' * 150000  # about 750,000 characters, well past the old ceiling
        self.assertLessEqual(len(long_text), server.MAX_MESSAGE_CHARS)
        saved = []
        h = server.ThreadingHTTPServer(('127.0.0.1', 0), server.Handler)
        threading.Thread(target=h.serve_forever, daemon=True).start()
        try:
            def history(token, method='GET', records=None, conversation='legacy'):
                if method == 'GET': return []
                saved.extend(records); return []
            def model(contents):
                # model_call returns plain JSON, exactly like the real one.
                return {'candidates': [{'content': {'role': 'model', 'parts': [{'text': 'theek hai'}]}}]}
            with patch.object(server.integrations, 'history', side_effect=history), \
                 patch.object(server, 'model_call', side_effect=model), \
                 patch.object(server.Handler, 'identity', return_value=({'id': 'u1'}, 't')):
                req = urllib.request.Request('http://127.0.0.1:%d/api/chat' % h.server_port,
                                             data=json.dumps({'message': long_text}).encode(),
                                             headers={'Content-Type': 'application/json', 'Authorization': 'Bearer t'},
                                             method='POST')
                with urllib.request.urlopen(req, timeout=60) as r:
                    self.assertEqual(r.status, 200)
        finally:
            h.shutdown(); h.server_close()
        self.assertEqual(saved[0]['content'], long_text)

    def test_over_the_limit_is_refused_plainly(self):
        h = server.ThreadingHTTPServer(('127.0.0.1', 0), server.Handler)
        threading.Thread(target=h.serve_forever, daemon=True).start()
        try:
            with patch.object(server, 'model_call') as model, \
                 patch.object(server.Handler, 'identity', return_value=({'id': 'u1'}, 't')):
                req = urllib.request.Request('http://127.0.0.1:%d/api/chat' % h.server_port,
                                             data=json.dumps({'message': 'x' * 1000001}).encode(),
                                             headers={'Content-Type': 'application/json', 'Authorization': 'Bearer t'},
                                             method='POST')
                try:
                    urllib.request.urlopen(req, timeout=15)
                    self.fail('should have been refused')
                except urllib.error.HTTPError as e:
                    self.assertEqual(e.code, 400)
                    body = json.loads(e.read())
                    self.assertIn('1000000', body['error'])
            model.assert_not_called()
        finally:
            h.shutdown(); h.server_close()
