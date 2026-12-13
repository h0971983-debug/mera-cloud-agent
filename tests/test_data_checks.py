import os,unittest
from unittest.mock import patch
from data_checks import check_json,text_sha256
os.environ.setdefault('GEMINI_API_KEY','test-placeholder');os.environ.setdefault('AGENT_PASSWORD','test-password-not-real')
import server
class DataChecksTests(unittest.TestCase):
 def test_valid_and_invalid_json(self):
  self.assertEqual(check_json('{"a": 1}')['type'],'object');self.assertEqual(check_json('true')['type'],'boolean')
  err=check_json('{\n"a":,}');self.assertFalse(err['ok']);self.assertEqual(err['line'],2)
  for x in ('NaN','Infinity','',None,'x'*12001):self.assertFalse(check_json(x)['ok'])
 def test_hash_utf8_and_limit(self):
  self.assertEqual(text_sha256('abc')['sha256'],'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad')
  self.assertNotEqual(text_sha256('abc')['sha256'],text_sha256('abc\n')['sha256'])
  self.assertEqual(text_sha256('é')['bytes'],2);self.assertIn('error',text_sha256('x'*12001))
 def test_tool_handoff(self):
  for tool,text,expected in [('check_json','{"a":1}','ok'),('text_sha256','abc','sha256')]:
   call={'candidates':[{'content':{'role':'model','parts':[{'functionCall':{'name':tool,'args':{'text':text}}}]}}]}
   answer={'candidates':[{'content':{'role':'model','parts':[{'text':'Done'}]}}]}
   with patch.object(server,'model_call',side_effect=[call,answer]) as model:
    self.assertEqual(server.ask('check')['reply'],'Done')
    result=model.call_args_list[1].args[0][-1]['parts'][0]['functionResponse']['response']['result'];self.assertIn(expected,result)
