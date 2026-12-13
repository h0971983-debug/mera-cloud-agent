import os,unittest
from unittest.mock import patch
import coding_tools as c
os.environ.setdefault('GEMINI_API_KEY','test-placeholder');os.environ.setdefault('AGENT_PASSWORD','test-password-not-real')
import server
class CodingToolsTests(unittest.TestCase):
 def test_compare(self):
  self.assertTrue(c.compare_text('a','a')['same']);r=c.compare_text('a\nb','a\nc');self.assertIn('-b',r['diff']);self.assertIn('+c',r['diff']);self.assertIn('error',c.compare_text('x'*12001,''))
 def test_json_formatter(self):
  self.assertIn('\n',c.format_json('{"a":1}')['formatted']);self.assertIn('error',c.format_json('{oops}'));self.assertIn('error',c.format_json('NaN'))
 def test_csv(self):
  r=c.csv_summary('name,age\nAli,22\nSara\n');self.assertEqual((r['data_rows'],r['columns'],r['inconsistent_rows']),(2,2,1));self.assertIn('error',c.csv_summary('x'*12001))
 def test_base64(self):
  self.assertEqual(c.base64_text('hello','encode')['result'],'aGVsbG8=');self.assertEqual(c.base64_text('aGVsbG8=','decode')['result'],'hello');self.assertIn('error',c.base64_text('%%','decode'));self.assertIn('error',c.base64_text('a','unknown'))
 def test_url(self):
  r=c.inspect_url('https://example.com/a?x=1');self.assertEqual(r['host'],'example.com');self.assertTrue(r['has_query']);self.assertNotIn('x=1',str(r));self.assertIn('error',c.inspect_url('https://a:b@example.com'));self.assertIn('error',c.inspect_url('file:///etc/passwd'))
 def test_all_model_dispatch(self):
  examples=[('compare_text',{'before':'a','after':'b'},'diff'),('format_json',{'text':'{}'},'formatted'),('csv_summary',{'text':'name\nAli'},'data_rows'),('base64_text',{'text':'hi','operation':'encode'},'result'),('inspect_url',{'url':'https://example.com/'},'host')]
  for name,args,expected in examples:
   call={'candidates':[{'content':{'role':'model','parts':[{'functionCall':{'name':name,'args':args}}]}}]};answer={'candidates':[{'content':{'role':'model','parts':[{'text':'Done'}]}}]}
   with self.subTest(name=name),patch.object(server,'model_call',side_effect=[call,answer]) as m:
    server.ask('test');self.assertIn(expected,m.call_args_list[1].args[0][-1]['parts'][0]['functionResponse']['response']['result'])
