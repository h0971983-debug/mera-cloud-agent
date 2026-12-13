import json, os, threading, unittest, urllib.error, urllib.request
from unittest.mock import patch

os.environ.setdefault('GEMINI_API_KEY', 'test-placeholder')
os.environ.setdefault('AGENT_PASSWORD', 'test-password-not-real')
import server

PROJECT = 'a761c5a3-e0b5-4bd1-b8ab-c954997e9685'
STORED = 'print("stored file")\n'


class LanguageTests(unittest.TestCase):
    def test_language_comes_only_from_the_extension(self):
        self.assertEqual(server.workspace_run_language('a.py'), 'python')
        self.assertEqual(server.workspace_run_language('src/B.JS'), 'javascript')
        self.assertEqual(server.workspace_run_language('x.cpp'), 'cpp')
        self.assertEqual(server.workspace_run_language('x.cc'), 'cpp')
        self.assertEqual(server.workspace_run_language('Main.java'), 'java')
        for bad in ('run.sh', 'a.pyc', 'noext', '', None, 'a.py '):
            with self.assertRaises(ValueError):
                server.workspace_run_language(bad)


class WorkspaceRunHTTPTests(unittest.TestCase):
    def setUp(self):
        self.http = server.ThreadingHTTPServer(('127.0.0.1', 0), server.Handler)
        threading.Thread(target=self.http.serve_forever, daemon=True).start()
        self.base = 'http://127.0.0.1:%s' % self.http.server_port
        server.sandbox_last_attempt = 0

    def tearDown(self):
        self.http.shutdown(); self.http.server_close()

    def post(self, data, token='user-token'):
        req = urllib.request.Request(self.base + '/api/workspace/run', data=json.dumps(data).encode(),
                                     headers={'Content-Type': 'application/json', 'Authorization': 'Bearer ' + token}, method='POST')
        try:
            with urllib.request.urlopen(req, timeout=10) as r: return r.status, json.load(r)
        except urllib.error.HTTPError as e: return e.code, json.load(e)

    def runner(self, *args, **kwargs):
        return {'output': 'ran stored', 'exit_code': 0}

    def test_runs_the_stored_file_not_the_browser_body(self):
        with patch.object(server, 'WORKSPACE_ENABLED', True), \
             patch.object(server.Handler, 'identity', return_value=({'id': 'u1'}, 'user-token')), \
             patch.dict(os.environ, {'DAYTONA_API_KEY': 'x'}), \
             patch.object(server.workspace_client, 'read_file', return_value=[{'path': 'a.py', 'content': STORED, 'revision': PROJECT}]) as read, \
             patch.object(server, '_daytona', return_value=(object(), object())), \
             patch.object(server, 'run_python', side_effect=self.runner) as run:
            status, data = self.post({'project': PROJECT, 'path': 'a.py', 'code': 'print("hacked")'})
        self.assertEqual(status, 200)
        self.assertEqual(data['language'], 'python')
        self.assertTrue(data['deleted'])
        self.assertEqual(run.call_args.args[2], STORED)
        self.assertEqual(read.call_args.args[2], 'user-token')

    def test_requires_login(self):
        with patch.object(server, 'WORKSPACE_ENABLED', True), \
             patch.object(server.Handler, 'identity', return_value=(None, None)), \
             patch.object(server.workspace_client, 'read_file') as read:
            self.assertEqual(self.post({'project': PROJECT, 'path': 'a.py'})[0], 401)
            read.assert_not_called()

    def test_unsupported_language_and_empty_file_are_refused(self):
        with patch.object(server, 'WORKSPACE_ENABLED', True), \
             patch.object(server.Handler, 'identity', return_value=({'id': 'u1'}, 'user-token')), \
             patch.dict(os.environ, {'DAYTONA_API_KEY': 'x'}), \
             patch.object(server.workspace_client, 'read_file', return_value=[{'path': 'a.sh', 'content': 'x', 'revision': PROJECT}]), \
             patch.object(server, 'run_python') as run:
            self.assertEqual(self.post({'project': PROJECT, 'path': 'run.sh'})[0], 400)
            run.assert_not_called()
        with patch.object(server, 'WORKSPACE_ENABLED', True), \
             patch.object(server.Handler, 'identity', return_value=({'id': 'u1'}, 'user-token')), \
             patch.dict(os.environ, {'DAYTONA_API_KEY': 'x'}), \
             patch.object(server.workspace_client, 'read_file', return_value=[{'path': 'a.py', 'content': '   ', 'revision': PROJECT}]), \
             patch.object(server, 'run_python') as run:
            self.assertEqual(self.post({'project': PROJECT, 'path': 'a.py'})[0], 400)
            run.assert_not_called()

    def test_missing_daytona_key_is_reported_before_any_sandbox(self):
        with patch.object(server, 'WORKSPACE_ENABLED', True), \
             patch.object(server.Handler, 'identity', return_value=({'id': 'u1'}, 'user-token')), \
             patch.dict(os.environ, {}, clear=False), \
             patch.object(server, 'run_python') as run:
            os.environ.pop('DAYTONA_API_KEY', None)
            self.assertEqual(self.post({'project': PROJECT, 'path': 'a.py'})[0], 503)
            run.assert_not_called()

    def test_guest_quota_is_checked_before_running(self):
        with patch.object(server, 'WORKSPACE_ENABLED', True), \
             patch.object(server.Handler, 'identity', return_value=({'id': 'guest'}, 'user-token')), \
             patch.dict(os.environ, {'DAYTONA_API_KEY': 'x'}), \
             patch.object(server.integrations, 'AUDIENCE', 'all_google'), \
             patch.object(server.integrations, 'is_owner', return_value=False), \
             patch.object(server, 'reserve_guest_usage', return_value=False) as reserve, \
             patch.object(server.workspace_client, 'read_file', return_value=[{'path': 'a.py', 'content': STORED, 'revision': PROJECT}]), \
             patch.object(server, 'run_python') as run:
            self.assertEqual(self.post({'project': PROJECT, 'path': 'a.py'})[0], 429)
            reserve.assert_called_once()
            run.assert_not_called()

    def test_failure_message_does_not_leak_details(self):
        with patch.object(server, 'WORKSPACE_ENABLED', True), \
             patch.object(server.Handler, 'identity', return_value=({'id': 'u1'}, 'user-token')), \
             patch.dict(os.environ, {'DAYTONA_API_KEY': 'x'}), \
             patch.object(server.workspace_client, 'read_file', return_value=[{'path': 'a.py', 'content': STORED, 'revision': PROJECT}]), \
             patch.object(server, '_daytona', return_value=(object(), object())), \
             patch.object(server, 'run_python', side_effect=RuntimeError('secret internals')):
            status, data = self.post({'project': PROJECT, 'path': 'a.py'})
        self.assertEqual(status, 502)
        self.assertNotIn('secret', json.dumps(data))


if __name__ == '__main__':
    unittest.main()


class ProjectScopeTests(unittest.TestCase):
    def setUp(self):
        self.http = server.ThreadingHTTPServer(('127.0.0.1', 0), server.Handler)
        threading.Thread(target=self.http.serve_forever, daemon=True).start()
        self.base = 'http://127.0.0.1:%s' % self.http.server_port
        server.sandbox_last_attempt = 0

    def tearDown(self):
        self.http.shutdown(); self.http.server_close()

    def post(self, data):
        req = urllib.request.Request(self.base + '/api/workspace/run', data=json.dumps(data).encode(),
                                     headers={'Content-Type': 'application/json', 'Authorization': 'Bearer t'}, method='POST')
        try:
            with urllib.request.urlopen(req, timeout=10) as r: return r.status, json.load(r)
        except urllib.error.HTTPError as e: return e.code, json.load(e)

    def listing(self, paths):
        return [{'path': p} for p in paths]

    def fake_read(self, mapping):
        return lambda url, key, token, project, path: [{'path': path, 'content': mapping[path], 'revision': PROJECT}]

    def test_project_scope_sends_every_saved_file(self):
        mapping = {'main.py': 'import util\nprint(util.x)', 'util.py': 'x = 1'}
        with patch.object(server, 'WORKSPACE_ENABLED', True), \
             patch.object(server.Handler, 'identity', return_value=({'id': 'u1'}, 't')), \
             patch.dict(os.environ, {'DAYTONA_API_KEY': 'x'}), \
             patch.object(server.workspace_client, 'files', return_value=self.listing(mapping)), \
             patch.object(server.workspace_client, 'read_file', side_effect=self.fake_read(mapping)), \
             patch.object(server, '_daytona', return_value=(object(), object())), \
             patch.object(server.project_runner, 'run_project', return_value={'output': 'ok', 'exit_code': 0, 'files': 2}) as run:
            status, data = self.post({'project': PROJECT, 'path': 'main.py', 'scope': 'project'})
        self.assertEqual(status, 200)
        self.assertEqual(data['scope'], 'project')
        self.assertEqual(run.call_args.args[4], mapping)

    def test_project_scope_refuses_unsafe_stored_path(self):
        mapping = {'main.py': 'x', '../evil.py': 'x'}
        with patch.object(server, 'WORKSPACE_ENABLED', True), \
             patch.object(server.Handler, 'identity', return_value=({'id': 'u1'}, 't')), \
             patch.dict(os.environ, {'DAYTONA_API_KEY': 'x'}), \
             patch.object(server.workspace_client, 'files', return_value=self.listing(mapping)), \
             patch.object(server.workspace_client, 'read_file', side_effect=self.fake_read(mapping)), \
             patch.object(server, '_daytona') as daytona:
            status, data = self.post({'project': PROJECT, 'path': 'main.py', 'scope': 'project'})
        self.assertEqual(status, 400)
        daytona.assert_not_called()

    def test_project_scope_requires_an_entry_file(self):
        mapping = {'util.py': 'x = 1'}
        with patch.object(server, 'WORKSPACE_ENABLED', True), \
             patch.object(server.Handler, 'identity', return_value=({'id': 'u1'}, 't')), \
             patch.dict(os.environ, {'DAYTONA_API_KEY': 'x'}), \
             patch.object(server.workspace_client, 'files', return_value=self.listing(mapping)), \
             patch.object(server.workspace_client, 'read_file', side_effect=self.fake_read(mapping)), \
             patch.object(server, '_daytona') as daytona:
            self.assertEqual(self.post({'project': PROJECT, 'path': 'main.py', 'scope': 'project'})[0], 404)
            daytona.assert_not_called()
