import unittest
from unittest.mock import Mock
from sandbox_trial.python_runner import run_python
class PythonRunnerTests(unittest.TestCase):
 def test_success_uses_isolation_and_cleans_up(self):
  client=Mock();box=client.create.return_value;box.process.code_run.return_value=Mock(result='42\n',exit_code=0)
  params=Mock(side_effect=lambda **kw:kw)
  self.assertEqual(run_python(client,params,'print(42)'),{'output':'42\n','exit_code':0})
  self.assertTrue(params.call_args.kwargs['network_block_all']);self.assertFalse(params.call_args.kwargs['public']);self.assertEqual(params.call_args.kwargs['ttl_minutes'],5)
  box.process.code_run.assert_called_once_with('print(42)',timeout=20);client.delete.assert_called_once_with(box,timeout=60,wait=True)
 def test_cleanup_when_execution_fails(self):
  client=Mock();client.create.return_value.process.code_run.side_effect=TimeoutError()
  with self.assertRaises(TimeoutError):run_python(client,lambda **kw:kw,'while True: pass')
  client.delete.assert_called_once()
 def test_invalid_code_never_creates(self):
  client=Mock()
  for code in ('','x'*12001,None):
   with self.assertRaises(ValueError):run_python(client,lambda **kw:kw,code)
  client.create.assert_not_called()
 def test_failed_cleanup_is_not_reported_as_success(self):
  client=Mock();client.create.return_value.process.code_run.return_value=Mock(result='ok',exit_code=0);client.delete.side_effect=RuntimeError()
  with self.assertRaises(RuntimeError):run_python(client,lambda **kw:kw,'print(1)')
