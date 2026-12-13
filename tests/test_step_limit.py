import os,unittest
from unittest.mock import patch
os.environ.setdefault('GEMINI_API_KEY','test-placeholder');os.environ.setdefault('AGENT_PASSWORD','test-password-not-real')
import server
class LimitTests(unittest.TestCase):
 def test_ten_tool_calls_all_get_responses(self):
  calls=[{'functionCall':{'name':'calculate','args':{'expression':str(i)}}} for i in range(10)]
  answer={'candidates':[{'content':{'role':'model','parts':[{'text':'done'}]}}]}
  with patch.object(server,'model_call',side_effect=[{'candidates':[{'content':{'role':'model','parts':calls}}]},answer]) as m:
   self.assertEqual(server.ask('10')['reply'],'done')
   self.assertEqual(len(m.call_args_list[1].args[0][-1]['parts']),10)
 def test_limit_rejects_before_execution(self):
  calls=[{'functionCall':{'name':'calculate','args':{'expression':'1'}}} for _ in range(13)]
  with patch.object(server,'model_call',return_value={'candidates':[{'content':{'role':'model','parts':calls}}]}),patch.object(server,'calculate') as calc:
   with self.assertRaises(ValueError):server.ask('13')
   calc.assert_not_called()
 def test_five_rounds_succeed(self):
  call={'candidates':[{'content':{'role':'model','parts':[{'functionCall':{'name':'calculate','args':{'expression':'1'}}}]}}]};answer={'candidates':[{'content':{'role':'model','parts':[{'text':'done'}]}}]}
  with patch.object(server,'model_call',side_effect=[call]*5+[answer]):self.assertEqual(server.ask('rounds')['reply'],'done')
