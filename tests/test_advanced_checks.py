import os,unittest
from unittest.mock import patch
import advanced_checks as a
os.environ.setdefault('GEMINI_API_KEY','test-placeholder');os.environ.setdefault('AGENT_PASSWORD','test-password-not-real')
import server
class AdvancedTests(unittest.TestCase):
 def test_all_python_modes(self):
  code='import os\nfrom math import sqrt\ndef run(x):\n if x: return eval(x)\ndef run(x):\n return x\ndef test_hello():\n pass\n'
  self.assertEqual(len(a.python_analysis(code,'imports')['imports']),2)
  self.assertEqual(len(a.python_analysis(code,'outline')['definitions']),3)
  self.assertGreaterEqual(a.python_analysis(code,'complexity')['decision_points'],1)
  self.assertEqual(a.python_analysis(code,'risky_calls')['potentially_sensitive_calls'][0]['call'],'eval')
  self.assertEqual(a.python_analysis(code,'duplicate_defs')['duplicates'][0]['lines'],[3,5])
  self.assertEqual(a.python_analysis(code,'test_inventory')['count'],1)
 def test_invalid_and_limits(self):
  for mode in a.MODES:self.assertIn('error',a.python_analysis('def f(',mode));self.assertIn('error',a.python_analysis('a'*12001,mode))
  self.assertIn('error',a.python_analysis('pass','unknown'))
 def test_json_diff(self):
  r=a.json_structure_diff('{"a":1,"b":2}', '{"a":3,"c":4}');self.assertEqual((r['added'],r['removed'],r['changed']),(['c'],['b'],['a']));self.assertIn('error',a.json_structure_diff('[]','{}'))
 def test_traceback(self):
  r=a.traceback_summary('Traceback (most recent call last):\n  File "main.py", line 7, in main\n    1/0\nZeroDivisionError: division by zero');self.assertEqual(r['frames'][0]['line'],7);self.assertTrue(r['last_line'].startswith('ZeroDivisionError'))
 def test_tool_dispatch(self):
  calls=[('python_static_analysis',{'code':'import os','mode':'imports'},'imports'),('json_structure_diff',{'before':'{}','after':'{"a":1}'},'added'),('python_traceback_summary',{'text':'  File "a.py", line 2, in f\nValueError: bad'},'frames')]
  for name,args,key in calls:
   call={'candidates':[{'content':{'role':'model','parts':[{'functionCall':{'name':name,'args':args}}]}}]};answer={'candidates':[{'content':{'role':'model','parts':[{'text':'done'}]}}]}
   with self.subTest(name=name),patch.object(server,'model_call',side_effect=[call,answer]) as f:
    server.ask('check');self.assertIn(key,f.call_args_list[1].args[0][-1]['parts'][0]['functionResponse']['response']['result'])
 def test_sixteen_rounds_with_twelve_call_cap(self):
  call={'candidates':[{'content':{'role':'model','parts':[{'functionCall':{'name':'calculate','args':{'expression':'1'}}}]}}]};answer={'candidates':[{'content':{'role':'model','parts':[{'text':'done'}]}}]}
  with patch.object(server,'model_call',side_effect=[call]*11+[answer]):self.assertEqual(server.ask('x')['reply'],'done')
