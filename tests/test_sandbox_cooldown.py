import os,json,threading,unittest,urllib.request,urllib.error
from unittest.mock import patch
os.environ.setdefault('GEMINI_API_KEY','test-placeholder');os.environ.setdefault('AGENT_PASSWORD','test-password-not-real')
import server
class CooldownTest(unittest.TestCase):
 def test_five_seconds_and_single_run(self):
  http=server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler);threading.Thread(target=http.serve_forever,daemon=True).start()
  url=f'http://127.0.0.1:{http.server_port}/api/python-run'
  def post():return urllib.request.urlopen(urllib.request.Request(url,data=json.dumps({'code':'print(1)'}).encode(),method='POST'),timeout=5)
  try:
   with patch.object(server.Handler,'identity',return_value=({'id':'owner'},'mock')),patch.dict(os.environ,{'DAYTONA_API_KEY':'fake'}),patch.object(server,'run_python',return_value={'output':'1','exit_code':0}),patch.object(server.time,'monotonic',return_value=100):
    server.sandbox_last_attempt=96
    with self.assertRaises(urllib.error.HTTPError) as e:post()
    self.assertEqual(e.exception.code,429);self.assertIn(b'5 second',e.exception.read())
    server.sandbox_last_attempt=95
    with post() as r:self.assertEqual(r.status,200)
    server.sandbox_last_attempt=0;server.sandbox_lock.acquire()
    try:
     with self.assertRaises(urllib.error.HTTPError) as e:post()
     self.assertEqual(e.exception.code,429)
    finally:server.sandbox_lock.release()
  finally:http.shutdown();http.server_close();server.sandbox_last_attempt=0
