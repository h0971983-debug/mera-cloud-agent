import os,threading,unittest,urllib.request,urllib.error
from unittest.mock import patch
os.environ.setdefault('GEMINI_API_KEY','test-placeholder');os.environ.setdefault('AGENT_PASSWORD','test-password-not-real')
import server
class SandboxRouteTest(unittest.TestCase):
 def test_owner_only_and_success(self):
  h=server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler);threading.Thread(target=h.serve_forever,daemon=True).start();url='http://127.0.0.1:%s/api/sandbox-test'%h.server_port
  def post():return urllib.request.urlopen(urllib.request.Request(url,method='POST'),timeout=5)
  try:
   with patch.object(server.Handler,'identity',return_value=({'id':None},None)),patch.dict(os.environ,{'DAYTONA_API_KEY':'fake'}):
    with self.assertRaises(urllib.error.HTTPError) as x:post()
    self.assertEqual(x.exception.code,401)
   with patch.object(server.Handler,'identity',return_value=({'id':'owner'},'token')),patch.dict(os.environ,{'DAYTONA_API_KEY':'fake'}),patch.object(server,'sandbox_smoke',return_value='Sandbox test: 7 + 5 = 12'):
    server.sandbox_last_attempt=0
    with post() as r:self.assertEqual(r.status,200);self.assertIn(b'"deleted": true',r.read())
    with self.assertRaises(urllib.error.HTTPError) as x:post()
    self.assertEqual(x.exception.code,429)
  finally:h.shutdown();h.server_close();server.sandbox_last_attempt=0
