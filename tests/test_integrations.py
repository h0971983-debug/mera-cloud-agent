import io,json,unittest
from unittest.mock import patch
import integrations
class FakeResponse:
 def __init__(self,data):self.data=data
 def __enter__(self):return self
 def __exit__(self,*args):pass
 def read(self,*args):return json.dumps(self.data).encode()
class AuthorizationTests(unittest.TestCase):
 def setUp(self):
  self.p=patch.multiple(integrations,URL='https://example.supabase.co',PUBLIC_KEY='fake',OWNER='owner@example.com',GH_TOKEN='fake');self.p.start();self.addCleanup(self.p.stop)
 def test_only_confirmed_google_owner(self):
  good={'id':'user-id','email':'owner@example.com','email_confirmed_at':'2026-01-01','app_metadata':{'providers':['google']}}
  with patch('urllib.request.urlopen',return_value=FakeResponse(good)):
   self.assertEqual(integrations.user_for_token('valid')['id'],'user-id')
  for bad in [{**good,'email':'other@example.com'},{**good,'email_confirmed_at':None},{**good,'app_metadata':{'providers':['email']}},{**good,'app_metadata':{'providers':'google'}},{**good,'app_metadata':None}]:
   with patch('urllib.request.urlopen',return_value=FakeResponse(bad)):self.assertIsNone(integrations.user_for_token('valid'))
 def test_google_guest_only_when_audience_enabled(self):
  guest={'id':'other-id','email':'other@example.com','email_confirmed_at':'2026-01-01','app_metadata':{'providers':['google']}}
  with patch('urllib.request.urlopen',return_value=FakeResponse(guest)),patch.object(integrations,'AUDIENCE','owner'):self.assertIsNone(integrations.user_for_token('guest'))
  with patch('urllib.request.urlopen',return_value=FakeResponse(guest)),patch.object(integrations,'AUDIENCE','all_google'):
   self.assertEqual(integrations.user_for_token('guest')['id'],'other-id');self.assertFalse(integrations.is_owner(guest))
 def test_staged_mode_allows_only_approved_guest(self):
  guest={'id':'other-id','email':'guest@example.com','email_confirmed_at':'2026-01-01','app_metadata':{'providers':['google']}}
  with patch.object(integrations,'AUDIENCE','test_google'),patch.object(integrations,'TEST_GOOGLE_EMAILS',{'guest@example.com'}),patch('urllib.request.urlopen',return_value=FakeResponse(guest)):
   self.assertEqual(integrations.user_for_token('guest'),guest)
  with patch.object(integrations,'AUDIENCE','test_google'),patch.object(integrations,'TEST_GOOGLE_EMAILS',set()),patch('urllib.request.urlopen',return_value=FakeResponse(guest)):
   self.assertIsNone(integrations.user_for_token('guest'))
 def test_github_is_fixed_to_test_repo_and_get(self):
  requests=[]
  def fake(req,**kw):requests.append(req);return FakeResponse([])
  with patch('urllib.request.urlopen',side_effect=fake):
   self.assertEqual(integrations.github_read(''),{'entries':[]});self.assertIn('/repos/h0971983-debug/agent-read-practice/contents/',requests[0].full_url);self.assertEqual(requests[0].get_method(),'GET')
   self.assertIn('error',integrations.github_read('../stitch-calculator'));self.assertEqual(len(requests),1)
 def test_delete_owner_filter(self):
  requests=[]
  def fake(req,**kw):requests.append(req);return FakeResponse([])
  with patch('urllib.request.urlopen',side_effect=fake):
   integrations.history('token','DELETE','12345678-1234-1234-1234-123456789abc')
   self.assertIn('owner_id=eq.12345678',requests[0].full_url)
if __name__=='__main__':unittest.main()
