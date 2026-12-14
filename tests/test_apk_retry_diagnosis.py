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

class AutomaticProjectTests(unittest.TestCase):
 def setUp(self):server.EXACT_HTML.clear();server.EXACT_HTML['html']=HTML
 def tearDown(self):server.EXACT_HTML.clear()
 def run_action(self, rows, create_result=PROJECT, mode='html'):
  ctx={'project':'','token':'user-token','owner_id':'u'}
  with patch.object(server,'APK_STORAGE_ENABLED',True),patch.object(server.integrations,'AUDIENCE','owner'),patch.object(server.integrations,'URL','https://example.supabase.co'),patch.object(server.integrations,'PUBLIC_KEY','anon'),patch.dict(os.environ,{'DAYTONA_API_KEY':'fake','QUOTA_SUPABASE_SECRET_KEY':'sb_secret_fake'}),patch.object(server.workspace_client,'projects',return_value=rows) as ls,patch.object(server.workspace_client,'create_project',return_value=create_result) as make,patch.object(server,'_prepare_build',side_effect=RuntimeError('reached preparation')):
   action=server._chat_apk_action({'id':'u'},'user-token',ctx)
   if mode=='html':
    with self.assertRaisesRegex(RuntimeError,'reached preparation'):action({'mode':mode,'title':'Stitch Calculator'})
   else:
    self.assertIn('project',action({'mode':mode})['error'])
   return ctx,ls.call_count,make.call_count
 def test_creates_when_needed(self):
  ctx,listed,created=self.run_action([]);self.assertEqual(ctx['project'],PROJECT);self.assertEqual((listed,created),(1,1))
 def test_reuses_matching_title(self):
  ctx,listed,created=self.run_action([{'id':PROJECT,'title':'Stitch Calculator'}]);self.assertEqual(ctx['project'],PROJECT);self.assertEqual(created,0)
 def test_project_mode_does_not_create_empty_project(self):
  ctx,listed,created=self.run_action([],mode='project');self.assertEqual((listed,created),(0,0))
 def test_creation_failure_is_explained(self):
  ctx={'project':'','token':'user-token'}
  with patch.object(server,'APK_STORAGE_ENABLED',True),patch.object(server.integrations,'AUDIENCE','owner'),patch.dict(os.environ,{'DAYTONA_API_KEY':'fake'}),patch.object(server.workspace_client,'projects',side_effect=RuntimeError('internal secret')):
   out=server._chat_apk_action({'id':'u'},'user-token',ctx)({'mode':'html','title':'Stitch'})
  self.assertIn('project nahin ban saka',out['error']);self.assertNotIn('internal secret',out['error'])
