import io,tempfile,unittest,uuid
from workspace_draft.apk_storage_adapter import Storage,StorageError
OBJ=str(uuid.uuid4())
class Response:
 def __init__(self,status,body=b''):self.status=status;self.body=body
 def read(self,n):return self.body
class Connection:
 instances=[];responses=[]
 def __init__(self,host,timeout):self.host=host;self.headers={};self.chunks=[];Connection.instances.append(self)
 def putrequest(self,method,path):self.method=method;self.path=path
 def putheader(self,k,v):self.headers[k]=v
 def endheaders(self):pass
 def send(self,b):self.chunks.append(b)
 def getresponse(self):return Connection.responses.pop(0)
 def close(self):pass
 def request(self,method,path,body=None,headers=None):self.method=method;self.path=path;self.body=body;self.headers=headers or {}
class StorageTests(unittest.TestCase):
 def setUp(self):Connection.instances=[];Connection.responses=[];self.s=Storage('https://example.supabase.co','sb_secret_fake',Connection)
 def test_streamed_new_object(self):
  Connection.responses=[Response(200)]
  with tempfile.NamedTemporaryFile() as f:
   f.write(b'abc');f.flush();self.s.upload_new(OBJ,f.name,3)
  c=Connection.instances[-1];self.assertEqual(b''.join(c.chunks),b'abc');self.assertEqual(c.headers['x-upsert'],'false');self.assertEqual(c.headers['Authorization'],'Bearer sb_secret_fake');self.assertEqual(c.headers['Content-Length'],'3');self.assertEqual(c.path,'/storage/v1/object/workspace-apks/'+OBJ+'.apk')
 def test_metadata_and_uncertain_absence(self):
  Connection.responses=[Response(200,b'{"size":3,"metadata":{}}'),Response(404),Response(403)]
  self.assertEqual(self.s.verified_size(OBJ),3);self.assertIs(self.s.exists(OBJ),False)
  with self.assertRaises(StorageError):self.s.exists(OBJ)
 def test_untrusted_metadata_cannot_replace_top_level_size(self):
  Connection.responses=[Response(200,b'{"metadata":{"size":3}}')]
  with self.assertRaises(StorageError):self.s.verified_size(OBJ)
 def test_url_and_secret_never_untrusted(self):
  for url in ('http://example.supabase.co','https://evil.example/','https://example.supabase.co/other','https://user@example.supabase.co'):
   with self.assertRaises(ValueError):Storage(url,'sb_secret_fake')
  with self.assertRaises(ValueError):Storage('https://example.supabase.co','public-key')
 def test_metadata_requests_send_bearer_token(self):
  Connection.responses=[Response(200,b'{"size":3}')]
  self.assertEqual(self.s.verified_size(OBJ),3)
  self.assertEqual(Connection.instances[-1].headers['Authorization'],'Bearer sb_secret_fake')

 def test_authorization_failure_is_not_treated_as_valid(self):
  Connection.responses=[Response(400,b'{"message":"headers must have required property authorization"}')]
  with self.assertRaises(StorageError):self.s.verified_size(OBJ)
 def test_missing_object_is_reported_as_absent_not_uncertain(self):
  notfound=b'{"statusCode":"404","error":"not_found","message":"Object not found","code":"NoSuchKey"}'
  Connection.responses=[Response(400,notfound)]
  self.assertIs(self.s.exists(OBJ),False)
  Connection.responses=[Response(400,notfound)]
  with self.assertRaises(StorageError):self.s.verified_size(OBJ)
  Connection.responses=[Response(400,b'{"statusCode":"400","code":"InvalidRequest"}')]
  with self.assertRaises(StorageError):self.s.exists(OBJ)

 def test_download_is_size_capped(self):
  Connection.responses=[Response(200,b'PKdata')]
  self.assertEqual(self.s.download(OBJ,6),b'PKdata')
  Connection.responses=[Response(200,b'PKdata')]
  with self.assertRaises(StorageError):self.s.download(OBJ,3)
  Connection.responses=[Response(404,b'')]
  with self.assertRaises(StorageError):self.s.download(OBJ,6)
 def test_deletion_uses_storage_api(self):
  Connection.responses=[Response(200,b'[]')];self.s.delete(OBJ);c=Connection.instances[-1]
  self.assertEqual(c.method,'DELETE');self.assertEqual(c.path,'/storage/v1/object/workspace-apks');self.assertIn(OBJ.encode(),c.body)
