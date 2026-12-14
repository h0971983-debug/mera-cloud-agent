import json, os, threading, unittest, urllib.error, urllib.request
from unittest.mock import patch

os.environ.setdefault('GEMINI_API_KEY', 'test-placeholder')
os.environ.setdefault('AGENT_PASSWORD', 'test-password-not-real')
import server
from sandbox_trial import html_app

PROJECT = 'a761c5a3-e0b5-4bd1-b8ab-c954997e9685'
APK_ID = 'cbe44f49-e389-40ca-a5c2-027dbf376ffb'
SNAPSHOT = '// ===== AndroidManifest.xml =====\n<manifest/>\n\n// ===== java/A.java =====\nclass A {}'


class SnapshotTests(unittest.TestCase):
    def test_snapshot_is_plain_text_with_path_headers(self):
        files = html_app.project_from_html('X', '<h1>x</h1>')
        source = server._apk_sources(files)
        text = server._source_text(source)
        self.assertIn('// ===== AndroidManifest.xml =====', text)
        self.assertIn('<manifest', text)
        self.assertIn('MainActivity.java =====', text)

    def test_skipped_files_are_named_in_the_snapshot(self):
        text = server._source_text({'files': [{'path': 'a.txt', 'content': 'hi'}], 'skipped': ['big/A.java']})
        self.assertIn('big/A.java', text)

    def test_source_is_saved_with_the_apk(self):
        ledger = type('L', (), {'set_source': lambda self, oid, text: setattr(self, 'saved', (oid, text))})()
        ok = server._remember_source(ledger, APK_ID, {'files': [{'path': 'A.java', 'content': 'class A{}'}], 'skipped': []})
        self.assertTrue(ok)
        self.assertEqual(ledger.saved[0], APK_ID)
        self.assertIn('class A{}', ledger.saved[1])

    def test_a_failing_save_never_breaks_the_build(self):
        class Boom:
            def set_source(self, oid, text):
                raise RuntimeError('db down')
        self.assertFalse(server._remember_source(Boom(), APK_ID, {'files': [{'path': 'A', 'content': 'x'}]}))

    def test_oversized_snapshot_is_not_stored(self):
        ledger = type('L', (), {'set_source': lambda self, oid, text: None})()
        big = {'files': [{'path': 'A.java', 'content': 'x' * 300000}], 'skipped': []}
        self.assertFalse(server._remember_source(ledger, APK_ID, big))


class SourceRouteTests(unittest.TestCase):
    def setUp(self):
        self.http = server.ThreadingHTTPServer(('127.0.0.1', 0), server.Handler)
        threading.Thread(target=self.http.serve_forever, daemon=True).start()
        self.base = 'http://127.0.0.1:%s' % self.http.server_port

    def tearDown(self):
        self.http.shutdown(); self.http.server_close()

    def get(self, apk_id=APK_ID):
        req = urllib.request.Request(self.base + '/api/workspace/apk-source?id=' + apk_id,
                                     headers={'Authorization': 'Bearer t'})
        try:
            with urllib.request.urlopen(req, timeout=10) as r: return r.status, json.load(r)
        except urllib.error.HTTPError as e: return e.code, json.load(e)

    def ctx(self, own=True, row=None):
        from contextlib import ExitStack
        stack = ExitStack()
        stack.enter_context(patch.object(server, 'APK_STORAGE_ENABLED', True))
        stack.enter_context(patch.object(server.Handler, 'identity', return_value=({'id': 'u1'}, 't')))
        stack.enter_context(patch.object(server, 'WORKSPACE_ENABLED', True))
        stack.enter_context(patch.object(server.apk_ledger, 'get_for_user',
                                         return_value={'id': APK_ID} if own else None))
        stack.enter_context(patch.object(server.apk_ledger, 'source_for',
                                         return_value=row))
        return stack

    def test_returns_the_saved_code(self):
        with self.ctx(row={'id': APK_ID, 'filename': 'Counter-App.apk', 'source': SNAPSHOT}):
            status, data = self.get()
        self.assertEqual(status, 200)
        self.assertEqual(data['source'], SNAPSHOT)
        self.assertEqual(data['filename'], 'Counter-App.apk')

    def test_someone_elses_apk_is_refused(self):
        with self.ctx(own=False, row={'source': SNAPSHOT}):
            status, _ = self.get()
        self.assertEqual(status, 404)

    def test_apk_without_a_snapshot_says_so(self):
        with self.ctx(row={'id': APK_ID, 'filename': 'x.apk', 'source': None}):
            status, data = self.get()
        self.assertEqual(status, 404)
        self.assertIn('readable HTML', data['error'])

    def test_bad_id_is_rejected(self):
        with self.ctx(row={'source': SNAPSHOT}):
            status, _ = self.get('../../etc/passwd')
        self.assertEqual(status, 400)


if __name__ == '__main__':
    unittest.main()

class ExistingHtmlSourceTests(SourceRouteTests):
    def make_apk(self, content):
        import io,zipfile
        buf=io.BytesIO()
        with zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED) as z:
            z.writestr('assets/index.html',content)
            z.writestr('classes.dex',b'compiled-binary')
        return buf.getvalue()

    def test_existing_apk_recovers_complete_html_without_a_build(self):
        html='<!doctype html><html><body>سلام '+('x'*240000)+'</body></html>'
        binary=self.make_apk(html)
        storage=type('S',(),{'download':lambda self,obj,size:binary})()
        with self.ctx(row={'id':APK_ID,'filename':'old.apk','source':None}), \
             patch.object(server.apk_ledger,'get_for_user',return_value={'id':APK_ID,'filename':'old.apk','bytes':len(binary)}), \
             patch.object(server,'_apk_storage',return_value=(object(),storage)), \
             patch.object(server.apk_builder,'build_apk',side_effect=AssertionError('do not build')):
            status,data=self.get()
        self.assertEqual(status,200);self.assertEqual(data['source'].split('=====\n',1)[1],html)
        self.assertIn('Java/manifest source save nahin hua',data['notice'])

    def test_snapshot_and_embedded_html_are_both_shown(self):
        html='<!doctype html><html><body>abc</body></html>';binary=self.make_apk(html)
        storage=type('S',(),{'download':lambda self,obj,size:binary})()
        with self.ctx(row={'id':APK_ID,'filename':'new.apk','source':SNAPSHOT}), \
             patch.object(server.apk_ledger,'get_for_user',return_value={'id':APK_ID,'filename':'new.apk','bytes':len(binary)}), \
             patch.object(server,'_apk_storage',return_value=(object(),storage)):
            status,data=self.get()
        self.assertEqual(status,200);self.assertIn(SNAPSHOT,data['source']);self.assertTrue(data['source'].endswith(html))

    def test_does_not_extract_over_limit_asset(self):
        binary=self.make_apk('x'*(server.html_app.HTML_LIMIT+1))
        self.assertIsNone(server._apk_html_asset(binary))
