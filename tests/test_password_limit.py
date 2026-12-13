import os,unittest
from unittest.mock import patch
os.environ.setdefault('GEMINI_API_KEY','test-placeholder');os.environ.setdefault('AGENT_PASSWORD','test-password-not-real')
import server
class PasswordLimitTests(unittest.TestCase):
 def setUp(self):server.password_attempts.clear()
 def tearDown(self):server.password_attempts.clear()
 def test_attempts_are_limited_and_window_expires(self):
  with patch.object(server.time,'monotonic',return_value=100):
   for _ in range(5):self.assertFalse(server.password_allowed('wrong'))
   self.assertFalse(server.password_allowed(server.PASSWORD))
  with patch.object(server.time,'monotonic',return_value=160):self.assertTrue(server.password_allowed(server.PASSWORD))
 def test_valid_password_clears_counter_and_unicode_safe(self):
  self.assertFalse(server.password_allowed('wrong'));self.assertFalse(server.password_allowed('غلط'))
  self.assertTrue(server.password_allowed(server.PASSWORD));self.assertEqual(len(server.password_attempts),0)
 def test_google_owner_not_blocked_by_password_limit(self):
  server.password_attempts.extend([server.time.monotonic()]*5)
  handler=object.__new__(server.Handler);handler.headers={'Authorization':'Bearer mock-google-token'}
  with patch.object(server.integrations,'MODE','hybrid'),patch.object(server.integrations,'user_for_token',return_value={'id':'owner'}):
   self.assertEqual(handler.identity(),({'id':'owner'},'mock-google-token'))
