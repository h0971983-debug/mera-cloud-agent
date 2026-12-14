"""The agent must build from the user's own file, not from a retyped copy.

Every check here guards a real failure: the model retyped a long page into the tool
call, dropped parts of it, and the app came out with broken layout and missing
features while the original HTML was fine all along.
"""
import os
import unittest

os.environ.setdefault('GEMINI_API_KEY', 'test-placeholder')
os.environ.setdefault('AGENT_PASSWORD', 'test-password-not-real')

import server


PAGE = '''<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>Crypto</title>
<style>body{background:#0b1120;color:#f8fafc}</style></head>
<body><div id="app"></div>
<script>
  var hits = 0;
  document.getElementById('app').textContent = 'ok';
  localStorage.setItem('saved', '1');
  function save() { hits++; }
</script></body></html>
'''


class ExactHtmlTests(unittest.TestCase):
    def setUp(self):
        server.EXACT_HTML.clear()

    def tearDown(self):
        server.EXACT_HTML.clear()

    def attach(self, name, text):
        raw = text.encode('utf-8')
        read, truncated = server.tools.upload_text(name, raw)
        return server._attach_html({'name': name}, raw, read), read, truncated

    def test_html_attachment_is_kept_byte_identical(self):
        note, _, _ = self.attach('calc.html', PAGE)
        self.assertIn('stored exactly', note)
        self.assertEqual(server.EXACT_HTML['html'], PAGE)

    def test_utf8_page_survives_round_trip(self):
        page = PAGE.replace('Crypto', 'کرپٹو')
        self.attach('calc.htm', page)
        self.assertEqual(server.EXACT_HTML['html'], page)

    def test_html_detected_without_extension(self):
        self.attach('notes.txt', '<!DOCTYPE html><html><body>hi</body></html>')
        self.assertIn('html', server.EXACT_HTML)

    def test_plain_text_is_not_treated_as_html(self):
        note, _, _ = self.attach('shopping.txt', 'doodh, anda, cheeni')
        self.assertIsNone(note)
        self.assertEqual(server.EXACT_HTML, {})

    def test_broken_encoding_is_not_treated_as_html(self):
        raw = b'<html>\xff\xfe\x00 binary</html>'
        self.assertIsNone(server._attach_html({'name': 'x.html'}, raw, '<html>'))
        self.assertEqual(server.EXACT_HTML, {})

    def test_oversize_html_is_refused_not_cut(self):
        big = '<html><body>' + 'x' * (server.HTML_ATTACH_LIMIT + 10) + '</body></html>'
        note = server._attach_html({'name': 'big.html'}, big.encode(), big[:100])
        self.assertTrue(note.startswith('HTML 2 MB se bara hai'))
        self.assertEqual(server.EXACT_HTML, {})

    def test_notes_to_model_are_short_even_for_a_huge_page(self):
        big = '<html><body>' + 'y' * 300000 + '</body></html>'
        note = server._attach_html({'name': 'big.html'}, big.encode(), big[:100])
        self.assertLess(len(note), 200)
        self.assertEqual(server.EXACT_HTML['html'], big)


class PastedHtmlTests(unittest.TestCase):
    """The user pastes the page into the chat, so the code block is the source."""

    def setUp(self):
        server.EXACT_HTML.clear()

    def tearDown(self):
        server.EXACT_HTML.clear()

    def test_paste_is_picked_up_byte_identical(self):
        got = server._pasted_html(PAGE)
        self.assertEqual(got, PAGE.strip())

    def test_fenced_paste_is_unwrapped_exactly(self):
        msg = 'ye mera code hai, is se apk banao:\n```html\n' + PAGE + '```\n'
        self.assertEqual(server._pasted_html(msg), PAGE)

    def test_plain_fence_without_language_works(self):
        self.assertEqual(server._pasted_html('```\n' + PAGE + '```'), PAGE)

    def test_small_snippet_is_not_a_page(self):
        self.assertIsNone(server._pasted_html('```html\n<div>hi</div>\n```'))

    def test_plain_chat_text_is_not_a_page(self):
        self.assertIsNone(server._pasted_html('salam, apk banao meri html se'))

    def test_agent_review_echo_is_not_taken(self):
        # The assistant echoes the page back for review; that must not bury the original.
        msg = ('Path: assets/index.html\n```html\n' + PAGE + '```\n'
               'aur ye doosri file:\n```html\n' + PAGE.replace('Crypto', 'Copy') + '```')
        self.assertIsNone(server._pasted_html(msg))

    def test_first_page_wins_when_user_pastes_twice(self):
        msg = '```html\n' + PAGE + '```\n```html\n' + PAGE.replace('ok', 'no') + '```'
        self.assertEqual(server._pasted_html(msg), PAGE)


class StopBuild(Exception):
    """Raised by the fake builder to look at the files without uploading anything."""


class BuildUsesUserHtmlTests(unittest.TestCase):
    """The build path itself: which HTML reaches the project builder."""

    def setUp(self):
        server.EXACT_HTML.clear()
        server.EXACT_HTML['html'] = PAGE
        self.captured = {}
        self.original_prepare = server._prepare_build
        captured = self.captured

        def fake_prepare(files, project, label, ledger, owner):
            captured['files'] = files
            captured['label'] = label
            raise StopBuild()

        server._prepare_build = fake_prepare
        os.environ['DAYTONA_API_KEY'] = os.environ.get('DAYTONA_API_KEY') or 'test-key'
        self.original_enabled = server.APK_STORAGE_ENABLED
        server.APK_STORAGE_ENABLED = True
        self.act = server._chat_apk_action(
            {'id': '11111111-1111-1111-1111-111111111111'}, 'tok',
            {'workspace_project': '22222222-2222-2222-2222-222222222222'})

    def tearDown(self):
        server._prepare_build = self.original_prepare
        server.APK_STORAGE_ENABLED = self.original_enabled
        server.EXACT_HTML.clear()

    def build(self, args):
        self.assertIsNotNone(self.act, 'APK build disabled in this environment')
        with self.assertRaises(StopBuild):
            self.act(args)
        return self.captured['files']['assets/index.html']

    def test_model_copy_never_replaces_the_user_page(self):
        got = self.build({'mode': 'html', 'title': 'Crypto',
                          'html': '<html><body>short retyped copy</body></html>'})
        self.assertEqual(got, PAGE)

    def test_missing_html_argument_still_uses_the_user_page(self):
        self.assertEqual(self.build({'mode': 'html', 'title': 'Crypto'}), PAGE)

    def test_empty_html_argument_still_uses_the_user_page(self):
        self.assertEqual(self.build({'mode': 'html', 'title': 'Crypto', 'html': '   '}), PAGE)

    def test_page_written_by_the_agent_is_used_when_user_sent_none(self):
        server.EXACT_HTML.clear()
        self.assertEqual(self.build({'mode': 'html', 'title': 'Naya', 'html': PAGE}), PAGE)

    def test_nothing_to_build_is_a_clear_error(self):
        server.EXACT_HTML.clear()
        out = self.act({'mode': 'html', 'title': 'Naya'})
        self.assertIn('HTML nahin mila', out.get('error', ''))


if __name__ == '__main__':
    unittest.main()
