import os,unittest
from unittest.mock import patch
import more_tools as m
os.environ.setdefault('GEMINI_API_KEY','test-placeholder');os.environ.setdefault('AGENT_PASSWORD','test-password-not-real')
import server
class MoreToolsTests(unittest.TestCase):
 def test_ten_actions(self):
  cases=[('count_text','hello world','', 'words',2),('number_lines','a\nb','','result','1: a\n2: b'),('deduplicate_lines','a\nb\na','','removed',1),('sort_lines','b\na','asc','result','a\nb'),('find_text','cat\ndog\ncat','cat','matching_lines',[1,3]),('change_case','Hello','upper','result','HELLO'),('json_keys','{"a":1,"b":2}','','keys',['a','b']),('csv_column','name,age\nAli,20\nSara,30','name','values',['Ali','Sara']),('date_difference','2024-02-28','2024-03-01','days',2),('url_encode','hello world','encode','result','hello%20world')]
  for action,text,option,key,value in cases:
   with self.subTest(action=action):self.assertEqual(m.run(action,text,option)[key],value)
 def test_limits_and_invalid(self):
  for action,text,option in [('date_difference','bad','2020-01-01'),('json_keys','[1]',''),('csv_column','a,a\n1,2','a'),('url_encode','%zz','decode'),('find_text','x',''),('bad','',''),('count_text','x'*12001,'')]:
   with self.subTest(action=action):self.assertIn('error',m.run(action,text,option))
 def test_decode_is_not_plus_conversion(self):self.assertEqual(m.run('url_encode','a+b%20c','decode')['result'],'a+b c')
 def test_dispatch(self):
  call={'candidates':[{'content':{'role':'model','parts':[{'functionCall':{'name':'text_data_helper','args':{'action':'count_text','text':'one two'}}}]}}]};answer={'candidates':[{'content':{'role':'model','parts':[{'text':'2 words'}]}}]}
  with patch.object(server,'model_call',side_effect=[call,answer]) as f:
   self.assertEqual(server.ask('Count')['reply'],'2 words');self.assertEqual(f.call_args_list[1].args[0][-1]['parts'][0]['functionResponse']['response']['result']['words'],2)
