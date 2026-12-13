import io, os, unittest, zipfile
from unittest.mock import patch

os.environ.setdefault('GEMINI_API_KEY', 'test-placeholder')
os.environ.setdefault('AGENT_PASSWORD', 'test-password-not-real')
import server


def make_apk(files):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as z:
        for name, data in files.items():
            z.writestr(name, data)
    return buf.getvalue()


APK = make_apk({
    'AndroidManifest.xml': b'\x03\x00\x08\x00binary xml here',
    'classes.dex': b'dex\n037\x00' + bytes(range(0, 60)),
    'assets/index.html': b'<!doctype html><h1>Meri Dukaan</h1>',
})


class EntryTests(unittest.TestCase):
    def test_lists_what_is_really_inside(self):
        names = [e['name'] for e in server._apk_entries(APK)]
        self.assertEqual(names, ['AndroidManifest.xml', 'classes.dex', 'assets/index.html'])

    def test_sizes_are_the_real_sizes(self):
        entry = [e for e in server._apk_entries(APK) if e['name'] == 'assets/index.html'][0]
        self.assertEqual(entry['bytes'], len(b'<!doctype html><h1>Meri Dukaan</h1>'))


class RawViewTests(unittest.TestCase):
    def test_hex_shows_bytes_and_offsets_like_a_binary_viewer(self):
        out = server._apk_raw(APK, 'classes.dex', 'hex')
        self.assertEqual(out['mode'], 'hex')
        self.assertTrue(out['lines'][0].startswith('000000  '))
        # the dex magic is visible as hex, exactly as the user expects to see it
        self.assertIn('64 65 78 0a', out['lines'][0])
        self.assertIn('|dex.', out['lines'][0])

    def test_hex_line_format_is_aligned(self):
        line = server._apk_raw(APK, 'classes.dex', 'hex')['lines'][1]
        self.assertRegex(line, r'^000010  ([0-9a-f]{2} ){15}[0-9a-f]{2}  \|.{16}\|$')

    def test_binary_is_not_pretended_to_be_text(self):
        out = server._apk_raw(APK, 'classes.dex', 'text')
        self.assertEqual(out['mode'], 'binary')
        self.assertIn('hex', out['note'])

    def test_real_text_is_returned_as_text(self):
        out = server._apk_raw(APK, 'assets/index.html', 'text')
        self.assertEqual(out['mode'], 'text')
        self.assertIn('Meri Dukaan', out['content'])

    def test_info_mode_only_reports_size(self):
        out = server._apk_raw(APK, 'classes.dex', 'info')
        self.assertEqual(out['mode'], 'info')
        self.assertNotIn('content', out)

    def test_unknown_member_is_refused(self):
        with self.assertRaises(ValueError):
            server._apk_raw(APK, 'not-there.txt', 'hex')

    def test_path_tricks_are_refused(self):
        for bad in ('../secret', '/etc/passwd', 'a\\b', '', None, 'x' * 300):
            with self.assertRaises(ValueError):
                server._apk_raw(APK, bad or '', 'hex')

    def test_big_files_are_capped_and_say_so(self):
        big = make_apk({'classes.dex': b'dex\n' + b'x' * 400000})
        out = server._apk_raw(big, 'classes.dex', 'hex')
        self.assertTrue(out['truncated'])
        self.assertLess(out['shown'], 200000)


if __name__ == '__main__':
    unittest.main()
