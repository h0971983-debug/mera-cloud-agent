import json, os, threading, unittest, urllib.error, urllib.request
from unittest.mock import patch

os.environ.setdefault('GEMINI_API_KEY', 'test-placeholder')
os.environ.setdefault('AGENT_PASSWORD', 'test-password-not-real')
import server
from sandbox_trial import html_app

PROJECT = 'a761c5a3-e0b5-4bd1-b8ab-c954997e9685'
APK = b'PK\x03\x04' + b'y' * 80
HTML = '<!doctype html><html><body><h1>Meri dukaan</h1></body></html>'


class HtmlAppTests(unittest.TestCase):
    def test_html_becomes_a_webview_project(self):
        files = html_app.project_from_html('Meri Dukaan', HTML)
        self.assertIn('assets/index.html', files)
        self.assertEqual(files['assets/index.html'], HTML)
        self.assertIn('com.agent.webapp', files['AndroidManifest.xml'])
        self.assertIn('WebView', files['java/com/agent/webapp/MainActivity.java'])
        self.assertIn('Meri Dukaan', files['res/values/strings.xml'])
        # No internet permission anywhere: the page cannot send data out.
        self.assertNotIn('INTERNET', files['AndroidManifest.xml'])

    def test_fragment_and_bad_inputs(self):
        files = html_app.project_from_html('X', '<h1>sirf hissa</h1>')
        self.assertIn('<html', files['assets/index.html'].lower())
        with self.assertRaises(html_app.HtmlAppError):
            html_app.project_from_html('X', 'a' * (html_app.HTML_LIMIT + 1))
        with self.assertRaises(html_app.HtmlAppError):
            html_app.project_from_html('X', 123)

    def test_label_is_cleaned(self):
        self.assertEqual(html_app.clean_label('  <b>Meri</b>   App '), 'Meri App')
        self.assertEqual(html_app.clean_label(''), 'Meri App')


class ChatApkActionTests(unittest.TestCase):
    def owner(self):
        return {'id': 'u1'}

    def build(self, patches, args, data=None):
        with patches():
            action = server._chat_apk_action(self.owner(), 'user-token', data or {'workspace_project': PROJECT})
            return action(args) if action else {'error': 'unavailable'}

    def env(self):
        from contextlib import contextmanager
        @contextmanager
        def ctx():
            with patch.object(server, 'APK_STORAGE_ENABLED', True), \
                 patch.object(server.integrations, 'AUDIENCE', 'test_google'), \
                 patch.object(server.integrations, 'is_owner', return_value=True), \
                 patch.object(server.integrations, 'URL', 'https://example.supabase.co'), \
                 patch.dict(os.environ, {'DAYTONA_API_KEY': 'x', 'QUOTA_SUPABASE_SECRET_KEY': 'sb_secret_fake'}), \
                 patch.object(server, '_daytona', return_value=(object(), object())), \
                 patch.object(server.apk_builder, 'build_apk', return_value=(APK, 'APK READY', False)), \
                 patch.object(server.apk_coordinator, 'upload_verified_stream', return_value=PROJECT) as store:
                self.store = store
                yield
        return ctx

    def test_html_request_builds_and_stores_an_apk(self):
        result = self.build(self.env(), {'mode': 'html', 'title': 'Meri Dukaan', 'html': HTML})
        self.assertTrue(result['built'])
        self.assertEqual(result['name'], 'Meri-Dukaan.apk')
        self.assertEqual(result['bytes'], len(APK))
        args = self.store.call_args.args
        self.assertEqual(args[0], 'u1')
        self.assertEqual(args[2], 'Meri-Dukaan.apk')

    def test_project_mode_uses_the_saved_android_files(self):
        manifest = '<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="com.example.hello"><application android:label="Hi"/></manifest>'
        with patch.object(server, 'APK_STORAGE_ENABLED', True), \
             patch.object(server.integrations, 'AUDIENCE', 'test_google'), \
             patch.object(server.integrations, 'is_owner', return_value=True), \
             patch.object(server.integrations, 'URL', 'https://example.supabase.co'), \
             patch.dict(os.environ, {'DAYTONA_API_KEY': 'x', 'QUOTA_SUPABASE_SECRET_KEY': 'sb_secret_fake'}), \
             patch.object(server, '_daytona', return_value=(object(), object())), \
             patch.object(server.workspace_client, 'files', return_value=[{'path': 'AndroidManifest.xml'}]), \
             patch.object(server.workspace_client, 'read_file', return_value=[{'path': 'AndroidManifest.xml', 'content': manifest, 'revision': PROJECT}]), \
             patch.object(server.apk_builder, 'build_apk', return_value=(APK, 'ok', False)) as build, \
             patch.object(server.apk_coordinator, 'upload_verified_stream', return_value=PROJECT):
            action = server._chat_apk_action(self.owner(), 't', {'workspace_project': PROJECT})
            result = action({'mode': 'project'})
        self.assertTrue(result['built'])
        self.assertEqual(build.call_args.args[2], {'AndroidManifest.xml': manifest})

    def test_only_one_build_per_message(self):
        with patch.object(server, 'APK_STORAGE_ENABLED', True), \
             patch.object(server.integrations, 'AUDIENCE', 'test_google'), \
             patch.object(server.integrations, 'is_owner', return_value=True), \
             patch.object(server.integrations, 'URL', 'https://example.supabase.co'), \
             patch.dict(os.environ, {'DAYTONA_API_KEY': 'x', 'QUOTA_SUPABASE_SECRET_KEY': 'sb_secret_fake'}), \
             patch.object(server, '_daytona', return_value=(object(), object())), \
             patch.object(server.apk_builder, 'build_apk', return_value=(APK, 'ok', False)) as build, \
             patch.object(server.apk_coordinator, 'upload_verified_stream', return_value=PROJECT):
            action = server._chat_apk_action(self.owner(), 't', {'workspace_project': PROJECT})
            first = action({'mode': 'html', 'title': 'A', 'html': HTML})
            second = action({'mode': 'html', 'title': 'B', 'html': HTML})
        self.assertTrue(first['built'])
        self.assertIn('error', second)
        self.assertEqual(build.call_count, 1)

    def test_missing_setup_explains_instead_of_hiding(self):
        # Chup rehna hi wo bug tha jis se model "APK ban gayi" keh deta tha.
        with patch.object(server, 'APK_STORAGE_ENABLED', False), \
             patch.dict(os.environ, {'DAYTONA_API_KEY': 'x'}):
            action = server._chat_apk_action(self.owner(), 't', {})
            self.assertIsNotNone(action)
            out = action({'mode': 'html', 'title': 'x', 'html': '<html></html>'})
            self.assertFalse(out['built'])
            self.assertIn('APK_STORAGE_ENABLED', out['error'])

    def test_guest_gets_no_build(self):
        with patch.object(server, 'APK_STORAGE_ENABLED', True), \
             patch.object(server.integrations, 'AUDIENCE', 'test_google'), \
             patch.object(server.integrations, 'is_owner', lambda u: False), \
             patch.dict(os.environ, {'DAYTONA_API_KEY': 'x'}):
            action = server._chat_apk_action({'id': '11111111-1111-1111-1111-111111111111'}, 't', {})
            out = action({'mode': 'html', 'title': 'x', 'html': '<html></html>'})
            self.assertFalse(out['built'])
            self.assertIn('owner', out['error'])
        with patch.object(server, 'APK_STORAGE_ENABLED', True), \
             patch.object(server.integrations, 'AUDIENCE', 'all_google'), \
             patch.object(server.integrations, 'is_owner', return_value=False), \
             patch.dict(os.environ, {'DAYTONA_API_KEY': 'x'}):
            guest = server._chat_apk_action({'id': '11111111-1111-1111-1111-111111111111'}, 't', {})
            self.assertIsNotNone(guest)
            self.assertFalse(guest({'mode': 'html', 'title': 'x', 'html': '<html></html>'})['built'])

    def test_build_failure_is_reported_honestly(self):
        with patch.object(server, 'APK_STORAGE_ENABLED', True), \
             patch.object(server.integrations, 'AUDIENCE', 'test_google'), \
             patch.object(server.integrations, 'is_owner', return_value=True), \
             patch.object(server.integrations, 'URL', 'https://example.supabase.co'), \
             patch.dict(os.environ, {'DAYTONA_API_KEY': 'x', 'QUOTA_SUPABASE_SECRET_KEY': 'sb_secret_fake'}), \
             patch.object(server, '_daytona', return_value=(object(), object())), \
             patch.object(server.apk_builder, 'build_apk', side_effect=server.apk_builder.BuildError('javac failed')), \
             patch.object(server.apk_coordinator, 'upload_verified_stream') as store:
            action = server._chat_apk_action(self.owner(), 't', {'workspace_project': PROJECT})
            result = action({'mode': 'html', 'title': 'A', 'html': HTML})
        self.assertIn('error', result)
        self.assertIn('javac failed', result['error'])
        store.assert_not_called()

    def test_tool_is_only_offered_when_the_action_exists(self):
        seen = {}
        def fake_model(contents):
            seen['names'] = [d['name'] for d in server.TOOLS[0]['functionDeclarations']]
            return {'candidates': [{'content': {'parts': [{'text': 'ok'}]}}]}
        with patch.object(server, 'model_call', side_effect=fake_model):
            server.ask('hello')
        self.assertNotIn('build_apk_from_chat', seen['names'])
        with patch.object(server, 'model_call', side_effect=fake_model):
            server.ask('hello', apk_action=lambda args: {'error': 'x'})
        self.assertIn('build_apk_from_chat', seen['names'])


class ChatRouteReturnsApks(unittest.TestCase):
    def setUp(self):
        self.http = server.ThreadingHTTPServer(('127.0.0.1', 0), server.Handler)
        threading.Thread(target=self.http.serve_forever, daemon=True).start()
        self.base = 'http://127.0.0.1:%s' % self.http.server_port

    def tearDown(self):
        self.http.shutdown(); self.http.server_close()

    def test_reply_includes_built_apk_for_the_page(self):
        reply = {'reply': 'APK ban gayi', 'tools': ['build_apk_from_chat'], 'files': [], 'edits': [],
                 'apks': [{'name': 'Meri-Dukaan.apk', 'bytes': 100, 'id': PROJECT}]}
        with patch.object(server, 'WORKSPACE_ENABLED', True), \
             patch.object(server.Handler, 'identity', return_value=({'id': 'u1'}, 't')), \
             patch.object(server, 'ask', return_value=reply), \
             patch.object(server.integrations, 'history', return_value=None):
            req = urllib.request.Request(self.base + '/api/chat', data=json.dumps({'message': 'apk bana do'}).encode(),
                                         headers={'Content-Type': 'application/json', 'Authorization': 'Bearer t'}, method='POST')
            with urllib.request.urlopen(req, timeout=10) as r:
                data = json.load(r)
        self.assertEqual(data['apks'][0]['name'], 'Meri-Dukaan.apk')


if __name__ == '__main__':
    unittest.main()


class SigningTests(unittest.TestCase):
    def test_no_password_means_no_signing_material(self):
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop('APK_SIGNING_PASSWORD', None)
            key, password = server._signing_material({'id': 'u'}, object())
        self.assertIsNone(key); self.assertIsNone(password)

    def test_no_stored_key_means_no_signing_material(self):
        with patch.dict(os.environ, {'APK_SIGNING_PASSWORD': 'password-12345'}), \
             patch.object(server.apk_ledger, 'signing_key', return_value=None):
            key, password = server._signing_material({'id': 'u'}, object())
        self.assertIsNone(key)

    def test_key_is_read_from_private_storage(self):
        fake_objects = type('O', (), {'download': lambda self, i, n: b'keystore-bytes'})()
        with patch.dict(os.environ, {'APK_SIGNING_PASSWORD': 'password-12345'}), \
             patch.object(server.apk_ledger, 'signing_key', return_value=('id', 14)):
            key, password = server._signing_material({'id': 'u'}, fake_objects)
        self.assertEqual(key, b'keystore-bytes')
        self.assertEqual(password, 'password-12345')

    def test_download_failure_never_breaks_a_build(self):
        class Boom:
            def download(self, i, n):
                raise RuntimeError('nope')
        with patch.dict(os.environ, {'APK_SIGNING_PASSWORD': 'password-12345'}), \
             patch.object(server.apk_ledger, 'signing_key', return_value=('id', 14)):
            key, _ = server._signing_material({'id': 'u'}, Boom())
        self.assertIsNone(key)

    def test_status_is_honest(self):
        self.assertEqual(server._sign_status(b'key', True), 'signed')
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop('APK_SIGNING_PASSWORD', None)
            self.assertEqual(server._sign_status(None, False), 'no_password')
        with patch.dict(os.environ, {'APK_SIGNING_PASSWORD': 'password-12345'}):
            self.assertEqual(server._sign_status(None, False), 'no_key')
            self.assertEqual(server._sign_status(b'key', False), 'sign_failed')


class SigningKeyRouteTests(unittest.TestCase):
    def setUp(self):
        self.http = server.ThreadingHTTPServer(('127.0.0.1', 0), server.Handler)
        threading.Thread(target=self.http.serve_forever, daemon=True).start()
        self.base = 'http://127.0.0.1:%s' % self.http.server_port

    def tearDown(self):
        self.http.shutdown(); self.http.server_close()

    def post(self, data):
        req = urllib.request.Request(self.base + '/api/workspace/signing-key', data=json.dumps(data).encode(),
                                     headers={'Content-Type': 'application/json', 'Authorization': 'Bearer t'}, method='POST')
        try:
            with urllib.request.urlopen(req, timeout=10) as r: return r.status, json.load(r)
        except urllib.error.HTTPError as e: return e.code, json.load(e)

    def ctx(self):
        from contextlib import ExitStack
        stack = ExitStack()
        stack.enter_context(patch.object(server, 'WORKSPACE_ENABLED', True))
        stack.enter_context(patch.object(server, 'APK_STORAGE_ENABLED', True))
        stack.enter_context(patch.object(server.Handler, 'identity', return_value=({'id': 'u1'}, 't')))
        stack.enter_context(patch.object(server.integrations, 'AUDIENCE', 'test_google'))
        stack.enter_context(patch.object(server.integrations, 'is_owner', return_value=True))
        stack.enter_context(patch.object(server.integrations, 'URL', 'https://example.supabase.co'))
        stack.enter_context(patch.dict(os.environ, {'QUOTA_SUPABASE_SECRET_KEY': 'sb_secret_fake', 'DAYTONA_API_KEY': 'x'}))
        stack.enter_context(patch.object(server, '_daytona', return_value=(object(), object())))
        return stack

    def test_short_password_is_refused(self):
        with self.ctx():
            status, data = self.post({'project': PROJECT, 'password': 'short', 'confirm': 'short'})
        self.assertEqual(status, 400)

    def test_wrong_project_gives_a_clear_message(self):
        with self.ctx(), \
             patch.object(server.apk_ledger, 'signing_key', return_value=None), \
             patch.object(server.apk_builder, 'create_keystore', return_value=(b'k' * 4310, 'AA:BB')), \
             patch.object(server.apk_ledger.Ledger, 'put_key', side_effect=server.apk_ledger.LedgerError(404)):
            status, data = self.post({'project': PROJECT, 'password': 'password-12345', 'confirm': 'password-12345'})
        self.assertEqual(status, 403)
        self.assertEqual(data['code'], 'project')
        self.assertIn('project', data['error'].lower())

    def test_storage_failure_rolls_the_row_back(self):
        with self.ctx(), \
             patch.object(server.apk_ledger, 'signing_key', return_value=None), \
             patch.object(server.apk_builder, 'create_keystore', return_value=(b'k' * 4310, 'AA:BB')), \
             patch.object(server.apk_ledger.Ledger, 'put_key', return_value=PROJECT), \
             patch.object(server.apk_ledger.Ledger, 'admin_release') as release, \
             patch.object(server.apk_storage_adapter.Storage, 'upload_new', side_effect=server.apk_storage_adapter.StorageError('boom')), \
             patch.object(server.apk_storage_adapter.Storage, 'delete') as delete:
            status, data = self.post({'project': PROJECT, 'password': 'password-12345', 'confirm': 'password-12345'})
        self.assertEqual(status, 503)
        self.assertEqual(data['code'], 'storage')
        self.assertTrue(delete.called)
        self.assertTrue(release.called)

    def test_sandbox_key_failure_is_named(self):
        with self.ctx(), \
             patch.object(server.apk_ledger, 'signing_key', return_value=None), \
             patch.object(server.apk_builder, 'create_keystore', side_effect=server.apk_builder.BuildError('no sandbox')):
            status, data = self.post({'project': PROJECT, 'password': 'password-12345', 'confirm': 'password-12345'})
        self.assertEqual(status, 502)
        self.assertEqual(data['code'], 'sandbox_key')

    def test_key_is_created_once_and_password_is_not_echoed(self):
        with self.ctx(), \
             patch.object(server.apk_ledger, 'signing_key', return_value=None), \
             patch.object(server.apk_ledger.Ledger, 'put_key', return_value=PROJECT), \
             patch.object(server.apk_storage_adapter.Storage, 'upload_new') as upload, \
             patch.object(server.apk_storage_adapter.Storage, 'verified_size', return_value=4310), \
             patch.object(server.apk_builder, 'create_keystore', return_value=(b'k' * 4310, 'AA:BB')):
            status, data = self.post({'project': PROJECT, 'password': 'password-12345', 'confirm': 'password-12345'})
        self.assertEqual(status, 200)
        self.assertEqual(data['fingerprint'], 'AA:BB')
        self.assertNotIn('password-12345', json.dumps(data))
        self.assertTrue(upload.called)

    def test_existing_key_blocks_a_second_one(self):
        with self.ctx(), \
             patch.object(server.apk_ledger, 'signing_key', return_value=('id', 4000)), \
             patch.object(server.apk_builder, 'create_keystore') as make:
            status, data = self.post({'project': PROJECT, 'password': 'password-12345', 'confirm': 'password-12345'})
        self.assertEqual(status, 409)
        make.assert_not_called()

    def test_guest_cannot_create_a_key(self):
        with patch.object(server, 'WORKSPACE_ENABLED', True), patch.object(server, 'APK_STORAGE_ENABLED', True), \
             patch.object(server.Handler, 'identity', return_value=({'id': 'g'}, 't')), \
             patch.object(server.integrations, 'AUDIENCE', 'all_google'), \
             patch.object(server.integrations, 'is_owner', return_value=False), \
             patch.object(server.apk_builder, 'create_keystore') as make:
            status, _ = self.post({'project': PROJECT, 'password': 'password-12345', 'confirm': 'password-12345'})
        self.assertEqual(status, 403)
        make.assert_not_called()


class ApkSourceTests(unittest.TestCase):
    """The answer must be able to show the exact code that went into the APK."""

    def files(self):
        return html_app.project_from_html('Meri Dukaan', HTML)

    def test_source_starts_with_the_manifest(self):
        source = server._apk_sources(self.files())
        self.assertEqual(source['files'][0]['path'], 'AndroidManifest.xml')
        paths = [f['path'] for f in source['files']]
        self.assertIn('java/com/agent/webapp/MainActivity.java', paths)
        self.assertIn('res/values/strings.xml', paths)

    def test_source_is_the_real_content_not_a_summary(self):
        files = self.files()
        source = server._apk_sources(files)
        for item in source['files']:
            self.assertEqual(item['content'], files[item['path']])

    def test_source_is_capped_and_says_what_was_left_out(self):
        files = {'AndroidManifest.xml': '<manifest/>', 'java/A.java': 'x' * 20000}
        source = server._apk_sources(files, limit=1000)
        self.assertEqual([f['path'] for f in source['files']], ['AndroidManifest.xml'])
        self.assertEqual(source['skipped'], ['java/A.java'])

    def test_build_reports_source_and_page_gets_it(self):
        files = self.files()
        with patch.object(server, 'APK_STORAGE_ENABLED', True), \
             patch.object(server.integrations, 'AUDIENCE', 'test_google'), \
             patch.object(server.integrations, 'is_owner', return_value=True), \
             patch.object(server.integrations, 'URL', 'https://example.supabase.co'), \
             patch.dict(os.environ, {'DAYTONA_API_KEY': 'x', 'QUOTA_SUPABASE_SECRET_KEY': 'sb_secret_fake'}), \
             patch.object(server, '_daytona', return_value=(object(), object())), \
             patch.object(server.apk_builder, 'build_apk', return_value=(APK, 'ok', False)), \
             patch.object(server.apk_coordinator, 'upload_verified_stream', return_value=PROJECT):
            action = server._chat_apk_action({'id': 'u1'}, 't', {'workspace_project': PROJECT})
            result = action({'mode': 'html', 'title': 'Meri Dukaan', 'html': HTML})
        self.assertTrue(result['built'])
        self.assertEqual(result['source']['files'][0]['path'], 'AndroidManifest.xml')

    def test_reply_carries_the_source_for_the_page(self):
        script = [{'functionCall': {'name': 'build_apk_from_chat', 'args': {'mode': 'html', 'title': 'X', 'html': HTML}}},
                  {'text': 'APK ban gayi.'}]
        class R:
            def __init__(self, parts): self._b = {'candidates': [{'content': {'role': 'model', 'parts': parts}}]}
            def get(self, k, d=None): return self._b.get(k, d)
        def fake(contents): return R([script.pop(0)])
        action = lambda args: {'built': True, 'name': 'X.apk', 'bytes': 10, 'id': PROJECT, 'signing': 'signed',
                               'source': {'files': [{'path': 'AndroidManifest.xml', 'content': '<manifest/>'}], 'skipped': []}}
        with patch.object(server, 'model_call', side_effect=fake):
            out = server.ask('is HTML ka APK banao', workspace={'token': 't', 'project': PROJECT, 'conversation': 'c'},
                             apk_action=action)
        self.assertEqual(out['apks'][0]['name'], 'X.apk')
        self.assertEqual(out['apk_source']['files'][0]['path'], 'AndroidManifest.xml')
