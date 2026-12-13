import os,json,threading,unittest,urllib.request,urllib.error
from unittest.mock import patch
os.environ.setdefault('GEMINI_API_KEY','test-placeholder');os.environ.setdefault('AGENT_PASSWORD','test-password-not-real')
import server
class PythonRouteTest(unittest.TestCase):
 def test_auth_valid_run_and_throttle(self):
  http=server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler);threading.Thread(target=http.serve_forever,daemon=True).start()
  url='http://127.0.0.1:%s/api/python-run'%http.server_port
  def post(data):return urllib.request.urlopen(urllib.request.Request(url,data=json.dumps(data).encode(),method='POST'),timeout=5)
  try:
   with patch.object(server.Handler,'identity',return_value=({'id':None},None)),patch.dict(os.environ,{'DAYTONA_API_KEY':'fake'}):
    with self.assertRaises(urllib.error.HTTPError) as x:post({'code':'print(1)'})
    self.assertEqual(x.exception.code,401)
   with patch.object(server.Handler,'identity',return_value=({'id':'owner'},'token')),patch.dict(os.environ,{'DAYTONA_API_KEY':'fake'}),patch.object(server,'run_python',return_value={'output':'42','exit_code':0}) as runner:
    server.sandbox_last_attempt=0
    with self.assertRaises(urllib.error.HTTPError) as x:post({'code':'x'*12001})
    self.assertEqual(x.exception.code,400);runner.assert_not_called()
    with post({'code':'print(42)'}) as r:self.assertEqual(r.status,200);self.assertIn(b'42',r.read())
    with self.assertRaises(urllib.error.HTTPError) as x:post({'code':'print(1)'})
    self.assertEqual(x.exception.code,429)
  finally:http.shutdown();http.server_close();server.sandbox_last_attempt=0
