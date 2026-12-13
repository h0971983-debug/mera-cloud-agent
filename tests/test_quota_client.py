import io,json,os,unittest,urllib.error
from unittest.mock import patch
from multiuser_draft.quota_client import reserve
USER='a07b5ea7-b74c-44e7-8843-81790b3ef015'
class Response:
 def __init__(self,body):self.body=body
 def __enter__(self):return self
 def __exit__(self,*args):pass
 def read(self,n):return self.body
class QuotaClientTests(unittest.TestCase):
 def test_exact_boolean_true_only(self):
  for body,expected in [(b'true',True),(b'false',False),(b'1',False),(b'"true"',False),(b'{}',False),(b'invalid',False)]:
   with self.subTest(body=body),patch.dict(os.environ,{'QUOTA_SUPABASE_SECRET_KEY':'sb_secret_test_key'}),patch('urllib.request.urlopen',return_value=Response(body)):
    self.assertEqual(reserve('https://example.supabase.co',USER,'sandbox'),expected)
 def test_failure_closed(self):
  for error in (urllib.error.URLError('offline'),TimeoutError()):
   with patch.dict(os.environ,{'QUOTA_SUPABASE_SECRET_KEY':'sb_secret_test_key'}),patch('urllib.request.urlopen',side_effect=error):self.assertFalse(reserve('https://example.supabase.co',USER,'sandbox'))
  with patch.dict(os.environ,{'QUOTA_SUPABASE_SECRET_KEY':''}),patch('urllib.request.urlopen') as req:
   self.assertFalse(reserve('https://example.supabase.co',USER,'chat'));req.assert_not_called()
  with patch.dict(os.environ,{'QUOTA_SUPABASE_SECRET_KEY':'sb_secret_test_key'}),patch('urllib.request.urlopen') as req:
   for uid in ('',None,'other-account', 'guest-token'):
    self.assertFalse(reserve('https://example.supabase.co',uid,'chat'))
   self.assertFalse(reserve('https://example.supabase.co',USER,'bad'));req.assert_not_called()
 def test_server_credential_and_validated_user_are_used(self):
  seen=[]
  def fake(req,timeout):seen.append(req);return Response(b'true')
  with patch.dict(os.environ,{'QUOTA_SUPABASE_SECRET_KEY':'sb_secret_test_key'}),patch('urllib.request.urlopen',side_effect=fake):self.assertTrue(reserve('https://example.supabase.co/',USER,'chat'))
  self.assertEqual(seen[0].get_method(),'POST');self.assertEqual(json.loads(seen[0].data),{'p_kind':'chat','p_user_id':USER})
  self.assertIsNone(seen[0].get_header('Authorization'));self.assertEqual(seen[0].get_header('Apikey'),'sb_secret_test_key')
