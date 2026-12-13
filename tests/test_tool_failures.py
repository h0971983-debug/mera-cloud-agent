import os, unittest
from unittest.mock import patch

os.environ.setdefault('GEMINI_API_KEY', 'test-placeholder')
os.environ.setdefault('AGENT_PASSWORD', 'test-password-not-real')
import server

PROJECT = 'a761c5a3-e0b5-4bd1-b8ab-c954997e9685'


class _Response:
    def __init__(self, parts):
        self._body = {'candidates': [{'content': {'role': 'model', 'parts': parts}}]}
    def get(self, key, default=None):
        return self._body.get(key, default)


def _ws():
    return {'token': 'user-token', 'project': PROJECT, 'conversation': 'c', 'owner_id': 'owner-1'}


class ToolFailureTests(unittest.TestCase):
    """A broken tool must never take the whole answer down with it."""

    def test_unexpected_tool_error_is_reported_and_the_answer_continues(self):
        script = [{'functionCall': {'name': 'workspace_list_files', 'args': {}}},
                  {'text': 'Mujhe list nahin mili, dobara koshish karta hoon.'}]
        seen = []

        def fake_model(contents):
            seen.append(contents)
            return _Response([script.pop(0)])

        with patch.object(server, 'model_call', side_effect=fake_model):
            out = server.ask('files dikhao', workspace=_ws())
        self.assertIn('dobara', out['reply'])
        # The model was told the tool failed instead of being cut off.
        tool_reply = seen[1][-1]['parts'][0]['functionResponse']
        self.assertIn('error', tool_reply['response']['result'])

    def test_unknown_exception_type_is_reported_not_raised(self):
        script = [{'functionCall': {'name': 'workspace_list_files', 'args': {}}},
                  {'text': 'theek hai'}]
        def fake_model(contents):
            return _Response([script.pop(0)])
        with patch.object(server, 'model_call', side_effect=fake_model), \
             patch.object(server, '_workspace_io', side_effect=KeyError('weird')):
            out = server.ask('files', workspace=_ws())
        self.assertEqual(out['reply'], 'theek hai')

    def test_a_failing_tool_is_logged_without_its_arguments(self):
        script = [{'functionCall': {'name': 'workspace_list_files', 'args': {'secret_path': '/etc/passwd'}}},
                  {'text': 'ok'}]
        def fake_model(contents):
            return _Response([script.pop(0)])
        printed = []
        with patch.object(server, 'model_call', side_effect=fake_model), \
             patch.object(server, '_workspace_io', side_effect=RuntimeError('boom')), \
             patch('builtins.print', side_effect=lambda *a, **k: printed.append(' '.join(map(str, a)))):
            server.ask('files', workspace=_ws())
        self.assertTrue(any('tool_error' in line for line in printed))
        self.assertFalse(any('/etc/passwd' in line for line in printed))


if __name__ == '__main__':
    unittest.main()
