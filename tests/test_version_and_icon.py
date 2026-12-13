import io, os, re, unittest, zipfile
from unittest.mock import patch

os.environ.setdefault('GEMINI_API_KEY', 'test-placeholder')
os.environ.setdefault('AGENT_PASSWORD', 'test-password-not-real')
import server
from sandbox_trial import apk_builder as ab, app_icon, html_app

PROJECT = 'a761c5a3-e0b5-4bd1-b8ab-c954997e9685'
OWNER = 'fd774259-f3e2-4446-b403-0c39e2c0b72d'
MANIFEST = ('<manifest xmlns:android="http://schemas.android.com/apk/res/android" '
            'package="com.example.hello"><application android:label="Hello"/></manifest>')


class VersionTests(unittest.TestCase):
    def test_missing_version_is_detected(self):
        self.assertEqual(ab.manifest_version(MANIFEST), ('', ''))

    def test_version_is_written_into_the_manifest(self):
        out = ab.set_version(MANIFEST, 3, '1.2')
        self.assertEqual(ab.manifest_version(out), ('3', '1.2'))
        self.assertIn('package="com.example.hello"', out)  # nothing else touched

    def test_existing_version_is_replaced_not_duplicated(self):
        once = ab.set_version(MANIFEST, 3, '1.2')
        twice = ab.set_version(once, 9, '1.8')
        self.assertEqual(ab.manifest_version(twice), ('9', '1.8'))
        self.assertEqual(twice.count('android:versionCode'), 1)

    def test_bad_manifest_is_refused(self):
        with self.assertRaises(ab.BuildError):
            ab.set_version('not a manifest', 1, '1.0')
        with self.assertRaises(ab.BuildError):
            ab.set_version(None, 1, '1.0')


class NextVersionTests(unittest.TestCase):
    def test_first_build_is_one(self):
        with patch.object(server.apk_ledger, '_req', return_value=[]):
            self.assertEqual(server.apk_ledger.next_version('https://x.supabase.co', 'sb_secret_k',
                                                            OWNER, PROJECT), 1)

    def test_next_build_is_one_higher(self):
        with patch.object(server.apk_ledger, '_req', return_value=[{'version_code': 7}]):
            self.assertEqual(server.apk_ledger.next_version('https://x.supabase.co', 'sb_secret_k',
                                                            OWNER, PROJECT), 8)

    def test_lookup_failure_is_visible_to_the_caller(self):
        # _prepare_build is what turns this into "start at 1"; the lookup itself
        # must not pretend it saw no history.
        with patch.object(server.apk_ledger, '_req', side_effect=server.apk_ledger.LedgerError(503)):
            with self.assertRaises(server.apk_ledger.LedgerError):
                server.apk_ledger.next_version('https://x.supabase.co', 'sb_secret_k', OWNER, PROJECT)


class PrepareBuildTests(unittest.TestCase):
    def files(self):
        return {'AndroidManifest.xml': MANIFEST, 'java/com/example/hello/MainActivity.java': 'class A {}'}

    def test_prepare_sets_version_and_icon(self):
        ledger = type('L', (), {'next_version': lambda self, *a: 4})()
        with patch.object(server.apk_ledger, 'next_version', return_value=4):
            files, info = server._prepare_build(self.files(), PROJECT, 'Hello Agent', ledger, OWNER)
        self.assertEqual(info['version_code'], 4)
        self.assertEqual(ab.manifest_version(files['AndroidManifest.xml'])[0], '4')
        self.assertTrue(info['icon_added'])
        self.assertEqual(len([p for p in files if p.endswith('.png')]), 5)

    def test_a_higher_author_version_is_respected(self):
        files = {'AndroidManifest.xml': ab.set_version(MANIFEST, 12, '2.0')}
        with patch.object(server.apk_ledger, 'next_version', return_value=3):
            out, info = server._prepare_build(files, PROJECT, 'X', object(), OWNER)
        self.assertEqual(info['version_code'], 12)

    def test_an_existing_icon_is_never_replaced(self):
        files = {'AndroidManifest.xml': MANIFEST.replace('<application ', '<application android:icon="@drawable/mine" ')}
        with patch.object(server.apk_ledger, 'next_version', return_value=1):
            out, info = server._prepare_build(files, PROJECT, 'X', object(), OWNER)
        self.assertFalse(info['icon_added'])
        self.assertIn('@drawable/mine', out['AndroidManifest.xml'])

    def test_prepare_never_breaks_a_build(self):
        with patch.object(server.apk_ledger, 'next_version', side_effect=RuntimeError('db down')):
            files, info = server._prepare_build(self.files(), PROJECT, 'X', object(), 'u')
        self.assertEqual(info['version_code'], None)
        self.assertIn('AndroidManifest.xml', files)


class IconTests(unittest.TestCase):
    def test_every_density_is_a_real_png(self):
        files = app_icon.icon_files('Meri Dukaan')
        self.assertEqual(len(files), 5)
        for path, data in files.items():
            self.assertTrue(data.startswith(b'\x89PNG\r\n\x1a\n'), path)
            self.assertIn('ic_launcher.png', path)

    def test_sizes_match_android_densities(self):
        self.assertEqual(app_icon.SIZES['xxxhdpi'], 192)
        self.assertEqual(app_icon.SIZES['mdpi'], 48)

    def test_initial_is_picked_safely(self):
        self.assertEqual(app_icon.initial('Meri Dukaan'), 'M')
        self.assertEqual(app_icon.initial('  counter'), 'C')
        self.assertEqual(app_icon.initial(''), 'A')
        self.assertEqual(app_icon.initial('!!!'), 'A')

    def test_long_names_are_trimmed(self):
        files = app_icon.icon_files('X' * 200)
        self.assertEqual(len(files), 5)


class HtmlBuildTests(unittest.TestCase):
    def test_html_apps_get_version_and_icons(self):
        files = html_app.project_from_html('Meri Dukaan', '<h1>x</h1>', version_code=5, version_name='1.4')
        self.assertEqual(ab.manifest_version(files['AndroidManifest.xml']), ('5', '1.4'))
        self.assertIn('android:icon="@mipmap/ic_launcher"', files['AndroidManifest.xml'])
        pngs = [p for p in files if p.endswith('.png')]
        self.assertEqual(len(pngs), 5)
        for p in pngs:
            self.assertTrue(files[p].startswith(b'\x89PNG'), p)


class BuiltApkTests(unittest.TestCase):
    """The prepared project must really carry the version and the icons."""

    def test_plan_uploads_icon_bytes(self):
        files, _ = html_app.project_from_html('Meri Dukaan', '<h1>x</h1>', version_code=2, version_name='1.1'), None
        uploads, script = ab.plan(files)
        paths = [p for p, _ in uploads]
        self.assertIn('res/mipmap-xxxhdpi/ic_launcher.png', paths)
        self.assertIn('classes.dex', script)  # guard still present


if __name__ == '__main__':
    unittest.main()
