import io,json,os,threading,unittest,urllib.error,urllib.request,uuid
from unittest.mock import patch,Mock
os.environ.setdefault('GEMINI_API_KEY','test-placeholder');os.environ.setdefault('AGENT_PASSWORD','test-password-not-real')
import server
USER=str(uuid.uuid4());PROJECT=str(uuid.uuid4());OBJECT=str(uuid.uuid4())
class APKHTTPTests(unittest.TestCase):
 def setUp(self):
  self.http=server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler);threading.Thread(target=self.http.serve_forever,daemon=True).start();self.base='http://127.0.0.1:%d'%self.http.server_port
 def tearDown(self):self.http.shutdown();self.http.server_close()
 def call(self,path,data=None):
  req=urllib.request.Request(self.base+path,data=data,headers={'Authorization':'Bearer fake-token'})
  try:
   with urllib.request.urlopen(req,timeout=5) as r:return r.status,r.read()
  except urllib.error.HTTPError as e:return e.code,e.read()
 def test_disabled_by_default(self):
  with patch.object(server,'APK_STORAGE_ENABLED',False),patch.object(server.apk_ledger,'list_for_user') as get:
   self.assertEqual(self.call('/api/workspace/apks?project='+PROJECT)[0],404);get.assert_not_called()
 def test_no_password_fallback(self):
  with patch.object(server,'APK_STORAGE_ENABLED',True),patch.object(server.Handler,'identity',return_value=({'id':None},None)):
   self.assertEqual(self.call('/api/workspace/apks?project='+PROJECT)[0],401)
 def test_upload_owner_comes_from_verified_session(self):
  def upload(owner,project,name,stream,length,ledger,objects):
   self.assertEqual(owner,USER);self.assertEqual(project,PROJECT);self.assertEqual(name,'test.apk');self.assertEqual(stream.read(length),b'fake-apk');return OBJECT
  with patch.object(server,'APK_STORAGE_ENABLED',True),patch.object(server.Handler,'identity',return_value=({'id':USER},'user-token')),patch.object(server.apk_ledger,'Ledger'),patch.object(server.apk_storage_adapter,'Storage'),patch.object(server.apk_coordinator,'upload_verified_stream',side_effect=upload):
   code,body=self.call('/api/workspace/apk-upload?project='+PROJECT+'&name=test.apk&owner=other',b'fake-apk');self.assertEqual(code,200);self.assertEqual(json.loads(body)['id'],OBJECT)
 def test_cross_user_download_never_reaches_storage(self):
  with patch.object(server,'APK_STORAGE_ENABLED',True),patch.object(server.Handler,'identity',return_value=({'id':USER},'user-token')),patch.object(server.apk_ledger,'get_for_user',return_value=None),patch.object(server.apk_storage_adapter,'Storage') as store:
   self.assertEqual(self.call('/api/workspace/apk-download?id='+OBJECT)[0],404);store.assert_not_called()
 def test_delete_requires_user_visible_metadata(self):
  with patch.object(server,'APK_STORAGE_ENABLED',True),patch.object(server.Handler,'identity',return_value=({'id':USER},'user-token')),patch.object(server.apk_ledger,'Ledger'),patch.object(server.apk_storage_adapter,'Storage'),patch.object(server.apk_ledger,'get_for_user',return_value=None),patch.object(server.apk_coordinator,'delete_verified') as remove:
   self.assertEqual(self.call('/api/workspace/apk-delete',json.dumps({'id':OBJECT}).encode())[0],404);remove.assert_not_called()
