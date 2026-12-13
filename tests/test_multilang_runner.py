import unittest
from unittest.mock import Mock,patch
from sandbox_trial.multilang_runner import run_code,CONFIG
class MultiTests(unittest.TestCase):
 def test_supported_languages_fixed_paths_and_cleanup(self):
  for lang in CONFIG:
   with self.subTest(lang=lang):
    client=Mock();box=client.create.return_value;box.process.exec.return_value=Mock(result='42',exit_code=0);params=Mock(side_effect=lambda **kw:kw)
    code='malicious quote \"; $(not-shell-code)'
    self.assertEqual(run_code(client,params,lang,code)['output'],'42')
    self.assertTrue(params.call_args.kwargs['network_block_all']);self.assertEqual(params.call_args.kwargs['ttl_minutes'],5)
    if lang=='java':self.assertEqual(params.call_args.kwargs['snapshot'],'agent-java-17')
    else:self.assertNotIn('snapshot',params.call_args.kwargs)
    box.fs.upload_file.assert_called_once_with(code.encode(),CONFIG[lang][0],timeout=20)
    command=box.process.exec.call_args.args[0];self.assertNotIn(code,command);client.delete.assert_called_once()
 def test_invalid_before_create(self):
  client=Mock()
  for lang,code in [('rust','hi'),('java',''),('cpp','x'*12001)]:
   with self.assertRaises(ValueError):run_code(client,lambda **kw:kw,lang,code)
  client.create.assert_not_called()
 def test_cleanup_on_upload_failure(self):
  client=Mock();client.create.return_value.fs.upload_file.side_effect=RuntimeError()
  with self.assertRaises(RuntimeError):run_code(client,lambda **kw:kw,'java','public class Main {}')
  client.delete.assert_called_once()
