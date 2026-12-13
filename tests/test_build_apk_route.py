import io, json, os, threading, unittest, urllib.error, urllib.request
from unittest.mock import patch

os.environ.setdefault('GEMINI_API_KEY', 'test-placeholder')
os.environ.setdefault('AGENT_PASSWORD', 'test-password-not-real')
import server
server.integrations.URL='https://example.supabase.co'

PROJECT = 'a761c5a3-e0b5-4bd1-b8ab-c954997e9685'
MANIFEST = '<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="a.b"><application/></manifest>'
APK = b'PK\x03\x04' + b'x' * 100


class BuildRouteTests(unittest.TestCase):
    def setUp(self):
        self.http = server.ThreadingHTTPServer(('127.0.0.1', 0), server.Handler)
        threading.Thread(target=self.http.serve_forever, daemon=True).start()
        self.base = 'http://127.0.0.1:%s' % self.http.server_port

    def tearDown(self):
        self.http.shutdown(); self.http.server_close()

    def post(self, data, token='t'):
        req = urllib.request.Request(self.base + '/api/workspace/build-apk', data=json.dumps(data).encode(),
                                     headers={'Content-Type': 'application/json', 'Authorization': 'Bearer ' + token}, method='POST')
        try:
            with urllib.request.urlopen(req, timeout=15) as r: return r.status, json.load(r)
        except urllib.error.HTTPError as e: return e.code, json.load(e)

    def store(self):
        return {'path': 'AndroidManifest.xml', 'content': MANIFEST, 'revision': PROJECT}

    def owner(self):
        return [patch.object(server, 'WORKSPACE_ENABLED', True), patch.object(server, 'APK_STORAGE_ENABLED', True),
                patch.object(server.Handler, 'identity', return_value=({'id': 'u1'}, 't')),
                patch.object(server.integrations, 'AUDIENCE', 'test_google'),
                patch.object(server.integrations, 'is_owner', return_value=True),
                patch.dict(os.environ, {'DAYTONA_API_KEY': 'x', 'QUOTA_SUPABASE_SECRET_KEY': 'sb_secret_fake'}), patch.object(server.integrations, 'URL', 'https://example.supabase.co'),
                patch.object(server.workspace_client, 'files', return_value=[{'path': 'AndroidManifest.xml'}]),
                patch.object(server.workspace_client, 'read_file', return_value=[self.store()])]

    def run_with(self, patches, **extra):
        ctx = patches[0]
        for p in patches[1:]:
            ctx = ctx.__enter__(); extra.setdefault('_opened', []).append(ctx)
        return ctx

    def test_successful_build_is_stored_and_reported(self):
        with patch.object(server, 'WORKSPACE_ENABLED', True), patch.object(server, 'APK_STORAGE_ENABLED', True), \
             patch.object(server.Handler, 'identity', return_value=({'id': 'u1'}, 't')), \
             patch.object(server.integrations, 'AUDIENCE', 'test_google'), \
             patch.object(server.integrations, 'is_owner', return_value=True), \
             patch.dict(os.environ, {'DAYTONA_API_KEY': 'x', 'QUOTA_SUPABASE_SECRET_KEY': 'sb_secret_fake'}), patch.object(server.integrations, 'URL', 'https://example.supabase.co'), \
             patch.object(server.workspace_client, 'files', return_value=[{'path': 'AndroidManifest.xml'}]), \
             patch.object(server.workspace_client, 'read_file', return_value=[self.store()]), \
             patch.object(server, '_daytona', return_value=(object(), object())), \
             patch.object(server.apk_builder, 'build_apk', return_value=(APK, 'built ok')), \
             patch.object(server.apk_coordinator, 'upload_verified_stream', return_value=PROJECT) as store:
            status, data = self.post({'project': PROJECT, 'name': 'Hello App'})
        self.assertEqual(status, 200)
        self.assertEqual(data['bytes'], len(APK))
        self.assertEqual(data['id'], PROJECT)
        args = store.call_args.args
        self.assertEqual(args[0], 'u1')
        self.assertEqual(args[2], 'Hello-App.apk')
        self.assertEqual(args[4], len(APK))

    def test_non_owner_cannot_build(self):
        with patch.object(server, 'WORKSPACE_ENABLED', True), patch.object(server, 'APK_STORAGE_ENABLED', True), \
             patch.object(server.Handler, 'identity', return_value=({'id': 'g'}, 't')), \
             patch.object(server.integrations, 'AUDIENCE', 'all_google'), \
             patch.object(server.integrations, 'is_owner', return_value=False), \
             patch.object(server.apk_builder, 'build_apk') as build:
            self.assertEqual(self.post({'project': PROJECT})[0], 403)
            build.assert_not_called()

    def test_missing_manifest_is_refused_before_a_sandbox(self):
        with patch.object(server, 'WORKSPACE_ENABLED', True), patch.object(server, 'APK_STORAGE_ENABLED', True), \
             patch.object(server.Handler, 'identity', return_value=({'id': 'u1'}, 't')), \
             patch.object(server.integrations, 'AUDIENCE', 'test_google'), \
             patch.object(server.integrations, 'is_owner', return_value=True), \
             patch.dict(os.environ, {'DAYTONA_API_KEY': 'x', 'QUOTA_SUPABASE_SECRET_KEY': 'sb_secret_fake'}), patch.object(server.integrations, 'URL', 'https://example.supabase.co'), \
             patch.object(server.workspace_client, 'files', return_value=[{'path': 'main.py'}]), \
             patch.object(server.workspace_client, 'read_file', return_value=[{'path': 'main.py', 'content': 'print(1)', 'revision': PROJECT}]), \
             patch.object(server.apk_builder, 'build_apk') as build:
            status, data = self.post({'project': PROJECT})
            self.assertEqual(status, 400)
            self.assertIn('AndroidManifest', json.dumps(data, ensure_ascii=False))
            build.assert_not_called()

    def test_build_failure_reports_step_code(self):
        with patch.object(server, 'WORKSPACE_ENABLED', True), patch.object(server, 'APK_STORAGE_ENABLED', True), \
             patch.object(server.Handler, 'identity', return_value=({'id': 'u1'}, 't')), \
             patch.object(server.integrations, 'AUDIENCE', 'test_google'), \
             patch.object(server.integrations, 'is_owner', return_value=True), \
             patch.dict(os.environ, {'DAYTONA_API_KEY': 'x', 'QUOTA_SUPABASE_SECRET_KEY': 'sb_secret_fake'}), patch.object(server.integrations, 'URL', 'https://example.supabase.co'), \
             patch.object(server.workspace_client, 'files', return_value=[{'path': 'AndroidManifest.xml'}]), \
             patch.object(server.workspace_client, 'read_file', return_value=[self.store()]), \
             patch.object(server, '_daytona', return_value=(object(), object())), \
             patch.object(server.apk_builder, 'build_apk', side_effect=server.apk_builder.BuildError('Build fail hua (step code 95).')), \
             patch.object(server.apk_coordinator, 'upload_verified_stream') as store:
            status, data = self.post({'project': PROJECT})
            self.assertEqual(status, 502)
            self.assertIn('95', data['detail'])
            store.assert_not_called()

    def test_storage_limit_is_reported_without_claiming_success(self):
        with patch.object(server, 'WORKSPACE_ENABLED', True), patch.object(server, 'APK_STORAGE_ENABLED', True), \
             patch.object(server.Handler, 'identity', return_value=({'id': 'u1'}, 't')), \
             patch.object(server.integrations, 'AUDIENCE', 'test_google'), \
             patch.object(server.integrations, 'is_owner', return_value=True), \
             patch.dict(os.environ, {'DAYTONA_API_KEY': 'x', 'QUOTA_SUPABASE_SECRET_KEY': 'sb_secret_fake'}), patch.object(server.integrations, 'URL', 'https://example.supabase.co'), \
             patch.object(server.workspace_client, 'files', return_value=[{'path': 'AndroidManifest.xml'}]), \
             patch.object(server.workspace_client, 'read_file', return_value=[self.store()]), \
             patch.object(server, '_daytona', return_value=(object(), object())), \
             patch.object(server.apk_builder, 'build_apk', return_value=(APK, 'ok')), \
             patch.object(server.apk_coordinator, 'upload_verified_stream', side_effect=server.apk_coordinator.LimitError('full')):
            status, data = self.post({'project': PROJECT})
            self.assertEqual(status, 413)
            self.assertNotIn('ok', json.dumps(data).replace('"ok"', ''))


if __name__ == '__main__':
    unittest.main()
