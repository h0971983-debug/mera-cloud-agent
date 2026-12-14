import os,unittest
from unittest.mock import patch
os.environ.setdefault('GEMINI_API_KEY','test-placeholder')
os.environ.setdefault('AGENT_PASSWORD','test-password-not-real')
import server
PROJECT='a761c5a3-e0b5-4bd1-b8ab-c954997e9685'
HTML='<!doctype html><html><body>Test</body></html>'
class BuildRetryTests(unittest.TestCase):
 def test_retry_after_missing_project_uses_project_created_in_same_request(self):
  with patch.object(server,'APK_STORAGE_ENABLED',True),patch.object(server.integrations,'AUDIENCE','owner'),patch.object(server.integrations,'URL','https://example.supabase.co'),patch.dict(os.environ,{'DAYTONA_API_KEY':'fake','QUOTA_SUPABASE_SECRET_KEY':'sb_secret_fake'}),patch.object(server,'_prepare_build',side_effect=RuntimeError('reached preparation')):
   workspace={'project':''}; action=server._chat_apk_action({'id':'u'},'token',workspace)
   self.assertIn('project',action({'mode':'html','html':HTML})['error'])
   workspace['project']=PROJECT
   with self.assertRaisesRegex(RuntimeError,'reached preparation'):
    action({'mode':'html','html':HTML})
 def test_second_call_does_not_hide_original_error(self):
  answers=iter([
   {'candidates':[{'content':{'parts':[{'functionCall':{'name':'build_apk_from_chat','args':{'mode':'html'}}}]}}]},
   {'candidates':[{'content':{'parts':[{'functionCall':{'name':'build_apk_from_chat','args':{'mode':'html'}}}]}}]},
   {'candidates':[{'content':{'parts':[{'text':'Build nahi hui'}]}}]},
  ])
  outputs=iter([{'error':'Asal error: snapshot missing'}, {'error':'Ek message mein sirf ek APK ban sakti hai.'}])
  with patch.object(server,'model_call',side_effect=lambda _:next(answers)):
   result=server.ask('APK banao',apk_action=lambda _:next(outputs))
  self.assertIn('snapshot missing',server._honest_apk_reply(result))
 def test_actual_build_only_once_even_on_failure(self):
  with patch.object(server,'APK_STORAGE_ENABLED',True),patch.object(server.integrations,'AUDIENCE','owner'),patch.object(server.integrations,'URL','https://example.supabase.co'),patch.dict(os.environ,{'DAYTONA_API_KEY':'fake','QUOTA_SUPABASE_SECRET_KEY':'sb_secret_fake'}),patch.object(server,'_daytona',side_effect=RuntimeError('snapshot missing')) as build:
   action=server._chat_apk_action({'id':'u'},'token',{'workspace_project':PROJECT})
   first=action({'mode':'html','html':HTML});second=action({'mode':'html','html':HTML})
   self.assertIn('snapshot',first['error'].lower());self.assertIn('sirf ek',second['error']);self.assertEqual(build.call_count,1)
