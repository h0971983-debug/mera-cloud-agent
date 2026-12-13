import unittest
from unittest.mock import Mock
from sandbox_trial.daytona_smoke import run, CODE, EXPECTED
class SmokeTest(unittest.TestCase):
 def test_fixed_code_and_cleanup(self):
  p=Mock(side_effect=lambda **kw:kw); client=Mock()
  client.create.return_value.process.code_run.return_value=Mock(exit_code=0,result=EXPECTED+'\n')
  self.assertEqual(run(client,p),EXPECTED)
  args=p.call_args.kwargs
  self.assertTrue(args['network_block_all']);self.assertFalse(args['public']);self.assertEqual(args['ttl_minutes'],5)
  client.create.return_value.process.code_run.assert_called_once_with(CODE,timeout=20)
  client.delete.assert_called_once()
 def test_cleanup_on_execution_failure(self):
  client=Mock();client.create.return_value.process.code_run.side_effect=RuntimeError('failure')
  with self.assertRaises(RuntimeError):run(client,lambda **kw:kw)
  client.delete.assert_called_once()
 def test_bad_output_is_not_success(self):
  client=Mock();client.create.return_value.process.code_run.return_value=Mock(exit_code=1,result='bad')
  with self.assertRaises(RuntimeError):run(client,lambda **kw:kw)
  client.delete.assert_called_once()
