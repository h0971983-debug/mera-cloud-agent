import json, os, threading, unittest, urllib.error, urllib.request, uuid
from unittest.mock import patch

os.environ.setdefault('GEMINI_API_KEY', 'test-placeholder')
os.environ.setdefault('AGENT_PASSWORD', 'test-password-not-real')
import server

PROJECT = 'a761c5a3-e0b5-4bd1-b8ab-c954997e9685'
REV = '3f1b3f0e-2c33-4a5f-9c2e-1a7e5d9b4c11'
PATH = 'src/main.py'


def _ws(project=PROJECT, token='user-token'):
    return {'token': token, 'project': project, 'conversation': 'legacy'}


class WorkspaceToolTests(unittest.TestCase):
    """The agent may only edit the signed-in user's own file, and never blindly."""

    def test_list_and_read_use_the_user_token_only(self):
        calls = []
        def files(url, key, token, project):
            calls.append(('files', token, project)); return [{'path': PATH}]
        def read_file(url, key, token, project, path):
            calls.append(('read', token, project, path))
            return [{'path': PATH, 'content': 'print(1)', 'revision': REV}]
        with patch.object(server.workspace_client, 'files', side_effect=files), \
             patch.object(server.workspace_client, 'read_file', side_effect=read_file):
            listed = server._workspace_io(_ws(), 'workspace_list_files', {})
            read = server._workspace_io(_ws(), 'workspace_read_file', {'path': PATH})
        self.assertEqual(listed['files'], [PATH])
        self.assertEqual(read['revision'], REV)
        self.assertTrue(all(c[1] == 'user-token' for c in calls))

    def test_write_requires_revision_and_refuses_stale(self):
        with patch.object(server.workspace_client, 'read_file',
                          return_value=[{'path': PATH, 'content': 'a', 'revision': REV}]), \
             patch.object(server.workspace_client, 'save_file') as save:
            with self.assertRaises(ValueError):
                server._workspace_write(_ws(), {'path': PATH, 'mode': 'replace', 'content': 'b', 'expected_revision': str(uuid.uuid4())})
            save.assert_not_called()

    def test_patch_must_match_exactly_once(self):
        with patch.object(server.workspace_client, 'read_file',
                          return_value=[{'path': PATH, 'content': 'x = 1\nx = 1\n', 'revision': REV}]), \
             patch.object(server.workspace_client, 'save_file') as save:
            with self.assertRaises(ValueError):
                server._workspace_write(_ws(), {'path': PATH, 'mode': 'patch', 'find_text': 'x = 1', 'replace_text': 'x = 2', 'expected_revision': REV})
            save.assert_not_called()

    def test_patch_saves_single_occurrence_with_expected_revision(self):
        with patch.object(server.workspace_client, 'read_file',
                          return_value=[{'path': PATH, 'content': 'a\nb\n', 'revision': REV}]), \
             patch.object(server.workspace_client, 'save_file', return_value=str(uuid.uuid4())) as save:
            result, edit = server._workspace_write(_ws(), {'path': PATH, 'mode': 'patch', 'find_text': 'b', 'replace_text': 'c', 'expected_revision': REV})
        self.assertTrue(result['saved'])
        self.assertEqual(edit['path'], PATH)
        args = save.call_args.args
        self.assertEqual(args[2], 'user-token')
        self.assertEqual(args[5], 'a\nc\n')
        self.assertEqual(args[6], REV)

    def test_cannot_write_outside_own_project_and_size_is_bounded(self):
        with patch.object(server.workspace_client, 'save_file') as save:
            with self.assertRaises(ValueError):
                server._workspace_write({'token': 't', 'project': ''}, {'path': PATH, 'mode': 'replace', 'content': 'x'})
            with patch.object(server.workspace_client, 'read_file', return_value=[]), \
                 patch.object(server.workspace_client, 'save_file', side_effect=ValueError('Invalid path')):
                with self.assertRaises(ValueError):
                    server._workspace_write({'token': 't', 'project': PROJECT}, {'path': '../evil', 'mode': 'replace', 'content': 'x'})
            save.assert_not_called()

    def test_new_file_creation_requires_that_it_does_not_exist(self):
        with patch.object(server.workspace_client, 'read_file', return_value=[{'path': PATH, 'content': 'old', 'revision': REV}]), \
             patch.object(server.workspace_client, 'save_file') as save:
            with self.assertRaises(ValueError):
                server._workspace_write(_ws(), {'path': PATH, 'mode': 'replace', 'content': 'x', 'expected_revision': ''})
            save.assert_not_called()
        with patch.object(server.workspace_client, 'read_file', return_value=[]), \
             patch.object(server.workspace_client, 'save_file', return_value=REV) as save:
            result, _ = server._workspace_write(_ws(), {'path': PATH, 'mode': 'replace', 'content': 'x', 'expected_revision': ''})
        self.assertTrue(result['saved'])
        self.assertIsNone(save.call_args.args[6])

    def test_large_file_is_truncated_for_the_model(self):
        big = 'a' * 20000
        with patch.object(server.workspace_client, 'read_file',
                          return_value=[{'path': PATH, 'content': big, 'revision': REV}]):
            out = server._workspace_io(_ws(), 'workspace_read_file', {'path': PATH})
        self.assertEqual(len(out['content']), server.WORKSPACE_TOOL_PRICED_LIMIT)
        self.assertTrue(out['note'])

    def test_tools_are_not_offered_without_a_workspace(self):
        seen = {}
        def model_call(contents):
            seen['names'] = [d['name'] for d in server.TOOLS[0]['functionDeclarations']]
            return {'candidates': [{'content': {'parts': [{'text': 'hi'}]}}]}
        with patch.object(server, 'model_call', side_effect=model_call):
            server.ask('hello', workspace=None)
        self.assertFalse(any(n.startswith('workspace_') for n in seen['names']))
        with patch.object(server, 'model_call', side_effect=model_call):
            server.ask('hello', workspace=_ws())
        self.assertTrue(any(n.startswith('workspace_') for n in seen['names']))


class ChatWorkspaceHTTPTests(unittest.TestCase):
    def setUp(self):
        self.http = server.ThreadingHTTPServer(('127.0.0.1', 0), server.Handler)
        threading.Thread(target=self.http.serve_forever, daemon=True).start()
        self.base = 'http://127.0.0.1:%s' % self.http.server_port

    def tearDown(self):
        self.http.shutdown(); self.http.server_close()

    def post(self, data, token='user-token'):
        req = urllib.request.Request(self.base + '/api/chat', data=json.dumps(data).encode(),
                                     headers={'Content-Type': 'application/json', 'Authorization': 'Bearer ' + token}, method='POST')
        try:
            with urllib.request.urlopen(req, timeout=10) as r: return r.status, json.load(r)
        except urllib.error.HTTPError as e: return e.code, json.load(e)

    def test_page_project_reaches_the_model_context(self):
        replies = {'reply': 'theek hai', 'tools': [], 'files': [], 'edits': [{'project': PROJECT, 'path': PATH, 'revision': REV}]}
        with patch.object(server, 'WORKSPACE_ENABLED', True), \
             patch.object(server.Handler, 'identity', return_value=({'id': 'u1'}, 'user-token')), \
             patch.object(server, 'ask', return_value=replies) as ask, \
             patch.object(server.integrations, 'history', return_value=None):
            status, data = self.post({'message': 'file theek karo', 'workspace_project': PROJECT})
        self.assertEqual(status, 200)
        self.assertEqual(data['edits'][0]['path'], PATH)
        self.assertEqual(ask.call_args.kwargs['workspace']['project'], PROJECT)

    def test_invalid_project_id_is_not_forwarded(self):
        with patch.object(server, 'WORKSPACE_ENABLED', True), \
             patch.object(server.Handler, 'identity', return_value=({'id': 'u1'}, 'user-token')), \
             patch.object(server, 'ask', return_value={'reply': 'ok', 'tools': [], 'files': [], 'edits': []}) as ask, \
             patch.object(server.integrations, 'history', return_value=None):
            self.post({'message': 'hi', 'workspace_project': '../../etc/passwd'})
        self.assertEqual(ask.call_args.kwargs['workspace']['project'], '')

    def test_workspace_disabled_means_no_tools(self):
        with patch.object(server, 'WORKSPACE_ENABLED', False), \
             patch.object(server.Handler, 'identity', return_value=({'id': 'u1'}, 'user-token')), \
             patch.object(server, 'ask', return_value={'reply': 'ok', 'tools': [], 'files': [], 'edits': []}) as ask, \
             patch.object(server.integrations, 'history', return_value=None):
            self.post({'message': 'hi', 'workspace_project': PROJECT})
        self.assertIsNone(ask.call_args.kwargs['workspace'])


if __name__ == '__main__':
    unittest.main()
