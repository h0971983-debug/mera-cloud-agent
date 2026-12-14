import base64,json,os,threading,unittest,urllib.request
from unittest.mock import patch
os.environ.setdefault('GEMINI_API_KEY','test-placeholder')
os.environ.setdefault('AGENT_PASSWORD','test-password-not-real')
import server
class HtmlUploadRequestTests(unittest.TestCase):
 def test_http_html_reaches_chat_exactly_without_model_copy(self):
  html='<!doctype html><html><body>سلام '+('test ' * 7000)+'</body></html>'
  seen=[]
  def fake_ask(*args,**kwargs):
   seen.append((server.EXACT_HTML.get('html'),kwargs.get('file_text')))
   return {'reply':'received','tools':[],'apks':[]}
  with patch.object(server.Handler,'identity',return_value=({'id':None},None)),patch.object(server,'ask',side_effect=fake_ask):
   http=server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler)
   thread=threading.Thread(target=http.serve_forever,daemon=True);thread.start()
   try:
    data={'message':'is HTML se APK banao','file':{'name':'stitch.html','base64':base64.b64encode(html.encode()).decode()}}
    req=urllib.request.Request('http://127.0.0.1:%s/api/chat'%http.server_port,data=json.dumps(data).encode(),headers={'Content-Type':'application/json'},method='POST')
    with urllib.request.urlopen(req,timeout=10) as response: self.assertEqual(response.status,200)
   finally:http.shutdown();http.server_close();thread.join()
  self.assertEqual(seen[0][0],html)
  self.assertIn('stored exactly',seen[0][1])
 def test_request_html_is_thread_isolated(self):
  server.EXACT_HTML.clear();server.EXACT_HTML['html']='main'
  def other():
   self.assertIsNone(server.EXACT_HTML.get('html'))
   server.EXACT_HTML['html']='other'
  t=threading.Thread(target=other);t.start();t.join()
  self.assertEqual(server.EXACT_HTML['html'],'main');server.EXACT_HTML.clear()
