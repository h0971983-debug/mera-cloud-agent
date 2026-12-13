import os,unittest
from unittest.mock import patch
from syntax_checker import check_python_syntax
os.environ.setdefault('GEMINI_API_KEY','test-placeholder');os.environ.setdefault('AGENT_PASSWORD','test-password-not-real')
import server
class SyntaxTests(unittest.TestCase):
 def test_valid_without_execution(self):
  with patch('builtins.open',side_effect=AssertionError('should never execute')):
   self.assertTrue(check_python_syntax('open("/tmp/never", "w")')['ok'])
 def test_syntax_error_and_location(self):
  r=check_python_syntax('def f()\n    return 1');self.assertFalse(r['ok']);self.assertEqual(r['line'],1)
 def test_contextual_syntax(self):self.assertFalse(check_python_syntax('return 5')['ok'])
 def test_input_limits(self):
  for code in (None,'','a'*12001,'print(1)\x00'):
   self.assertFalse(check_python_syntax(code)['ok'])
 def test_model_tool_round_trip(self):
  call={'candidates':[{'content':{'role':'model','parts':[{'functionCall':{'name':'check_python_syntax','args':{'code':'def x()\n pass'}}}]}}]}
  answer={'candidates':[{'content':{'role':'model','parts':[{'text':'Syntax error on line 1'}]}}]}
  with patch.object(server,'model_call',side_effect=[call,answer]) as model:
   out=server.ask('Check Python');self.assertIn('line 1',out['reply']);self.assertIn('check_python_syntax',out['tools'])
   response=model.call_args_list[1].args[0][-1]['parts'][0]['functionResponse']['response']['result'];self.assertFalse(response['ok']);self.assertEqual(response['line'],1)
