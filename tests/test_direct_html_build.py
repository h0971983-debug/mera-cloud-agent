import os,unittest
from unittest.mock import patch
os.environ.setdefault('GEMINI_API_KEY','test-placeholder')
os.environ.setdefault('AGENT_PASSWORD','test-password-not-real')
import server

class ExplicitHtmlBuildTests(unittest.TestCase):
 def setUp(self):server.EXACT_HTML.clear();server.EXACT_HTML['html']='<!doctype html><html><body>test</body></html>'
 def tearDown(self):server.EXACT_HTML.clear()
 def test_uses_agent_build_tool_without_waiting_for_model(self):
  calls=[]
  def action(args):
   calls.append(args);return {'built':True,'name':'Stitch.apk','bytes':1234,'id':'test','signing':'signed','note':'APK signed hai.'}
  ctx={'project':'','html_filename':'Stitch Calculator.html'}
  with patch.object(server,'model_call',side_effect=AssertionError('model should not be needed')):
   result=server.ask('Is html ki apk file bana kar do',workspace=ctx,apk_action=action)
  self.assertEqual(calls,[{'mode':'html','title':'Stitch Calculator'}])
  self.assertEqual(result['tools'],['build_apk_from_chat']);self.assertEqual(result['apks'][0]['id'],'test')
 def test_failure_is_real_tool_error(self):
  with patch.object(server,'model_call',side_effect=AssertionError('no model')):
   result=server.ask('APK banao',apk_action=lambda args:{'error':'Snapshot missing'})
  self.assertIn('Snapshot missing',server._honest_apk_reply(result));self.assertEqual(result['apks'],[])
 def test_unsupported_guest_never_calls_action(self):
  self.assertIn('login',server.ask('APK banao')['reply'])
 def test_questions_or_negations_do_not_start_build(self):
  for text in ('APK kaise banayein?', 'APK mat banao', 'How to build an APK?', 'APK kya hai?'):
   with self.subTest(text=text),patch.object(server,'model_call',return_value={'candidates':[{'content':{'parts':[{'text':'jawab'}]}}]}):
    result=server.ask(text,apk_action=lambda _:self.fail('unexpected build'))
    self.assertEqual(result['reply'],'jawab')
 def test_fenced_code_with_apk_does_not_trigger_build(self):
  self.assertFalse(server._explicit_html_build_request('Is code ko samjhao\n```html\n<!-- APK bana do -->\n```'))
