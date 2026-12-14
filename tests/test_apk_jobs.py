import base64,json,os,threading,unittest,urllib.error,urllib.request
from unittest.mock import patch
os.environ.setdefault('GEMINI_API_KEY','test-placeholder')
os.environ.setdefault('AGENT_PASSWORD','test-password-not-real')
import server
from apk_jobs import ApkJobs,JobBusy

class BackgroundJobTests(unittest.TestCase):
 def test_job_lifecycle_owner_isolation_and_duplicate_prevention(self):
  jobs=ApkJobs(); started=threading.Event();finish=threading.Event();done=threading.Event()
  def work():started.set();finish.wait(5);done.set();return {'reply':'done'}
  job=jobs.start('u1',work);self.assertTrue(started.wait(3))
  self.assertIsNone(jobs.get('u2',job));self.assertEqual(jobs.get('u1',job)['state'],'running')
  with self.assertRaises(JobBusy):jobs.start('u1',lambda:{})
  finish.set();self.assertTrue(done.wait(3))
  # A second job can begin after the running job has finished.
  for i in range(1000):
   state=jobs.get('u1',job)
   if state['state']=='done':break
   threading.Event().wait(.001)
  self.assertEqual(state['result']['reply'],'done')

 def test_http_returns_immediately_and_worker_gets_identical_html(self):
  html='<!doctype html><html><body>'+('x'*250000)+'</body></html>'
  started=threading.Event();finish=threading.Event();done=threading.Event();received=[]
  def action_factory(user,token,ctx):
   def action(args):
    received.append((server.EXACT_HTML.get('html'),args));started.set();finish.wait(5);done.set()
    return {'built':True,'name':'Stitch.apk','bytes':123,'id':'safe-id','signing':'signed'}
   return action
  def request(url,body=None):
   req=urllib.request.Request(url,data=(json.dumps(body).encode() if body else None),headers={'Content-Type':'application/json','Authorization':'Bearer test'})
   with urllib.request.urlopen(req,timeout=3) as response:return response.status,json.load(response)
  with patch.object(server,'WORKSPACE_ENABLED',True),patch.object(server,'apk_jobs',ApkJobs()),patch.object(server.Handler,'identity',return_value=({'id':'user-one'},'user-token')),patch.object(server,'_chat_apk_action',side_effect=action_factory),patch.object(server.integrations,'history',return_value=[]),patch.object(server,'model_call',side_effect=AssertionError('model should not handle HTML build')):
   http=server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler);t=threading.Thread(target=http.serve_forever,daemon=True);t.start()
   base='http://127.0.0.1:%s'%http.server_port
   try:
    body={'message':'Is html ki apk bana do','file':{'name':'Stitch.html','base64':base64.b64encode(html.encode()).decode()}}
    code,ack=request(base+'/api/chat',body);self.assertEqual(code,202);self.assertTrue(started.wait(3))
    code,status=request(base+'/api/apk-job?id='+ack['job_id']);self.assertEqual(status['state'],'running')
    with patch.object(server.Handler,'identity',return_value=({'id':'another-user'},'other-token')):
     with self.assertRaises(urllib.error.HTTPError) as err:request(base+'/api/apk-job?id='+ack['job_id'])
     self.assertEqual(err.exception.code,404)
    finish.set();self.assertTrue(done.wait(3))
    for i in range(100):
     code,status=request(base+'/api/apk-job?id='+ack['job_id'])
     if status['state']=='done':break
     threading.Event().wait(.01)
    self.assertEqual(status['result']['apks'][0]['name'],'Stitch.apk')
    self.assertEqual(received[0][0],html);self.assertEqual(received[0][1]['title'],'Stitch')
   finally:finish.set();http.shutdown();http.server_close();t.join()
