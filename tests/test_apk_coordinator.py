import io,os,tempfile,unittest,uuid
from unittest.mock import Mock
from workspace_draft.apk_coordinator import upload_verified_stream,delete_verified,PendingError
U=str(uuid.uuid4());P=str(uuid.uuid4());O=str(uuid.uuid4())
class CoordinatorTests(unittest.TestCase):
 def setUp(self):
  self.ledger=Mock();self.ledger.reserve.return_value=O;self.ledger.mark_ready.return_value=True;self.ledger.mark_deleting.return_value=True;self.ledger.release_deleted.return_value=True
  self.objects=Mock();self.objects.verified_size.return_value=4;self.objects.exists.return_value=False
 def test_success_uses_server_uuid_and_removes_temp(self):
  seen=[]
  def upload(name,path,length):
   seen.append((name,path,length))
   with open(path,'rb') as f:self.assertEqual(f.read(),b'data')
  self.objects.upload_new.side_effect=upload
  self.assertEqual(upload_verified_stream(U,P,'demo.apk',io.BytesIO(b'data'),4,self.ledger,self.objects),O)
  self.assertFalse(os.path.exists(seen[0][1]));self.ledger.mark_ready.assert_called_once_with(U,O)
 def test_incomplete_never_reserves(self):
  with self.assertRaises(ValueError):upload_verified_stream(U,P,'demo.apk',io.BytesIO(b'xx'),4,self.ledger,self.objects)
  self.ledger.reserve.assert_not_called()
 def test_timeout_never_releases_quota(self):
  self.objects.upload_new.side_effect=TimeoutError()
  with self.assertRaises(PendingError):upload_verified_stream(U,P,'demo.apk',io.BytesIO(b'data'),4,self.ledger,self.objects)
  self.ledger.release_deleted.assert_not_called();self.ledger.mark_ready.assert_not_called()
 def test_delete_only_releases_after_verified_absent(self):
  self.objects.exists.return_value=True
  with self.assertRaises(PendingError):delete_verified(U,O,self.ledger,self.objects)
  self.ledger.release_deleted.assert_not_called()
  self.objects.exists.return_value=False;delete_verified(U,O,self.ledger,self.objects);self.ledger.release_deleted.assert_called_once_with(U,O)
 def test_other_user_denied_before_object_access(self):
  self.ledger.mark_deleting.return_value=False
  with self.assertRaises(PermissionError):delete_verified(U,O,self.ledger,self.objects)
  self.objects.delete.assert_not_called()
