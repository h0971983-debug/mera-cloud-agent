"""The WebView must not change how the user's page looks.

Every check here exists because a real build broke: a title bar ate screen height
and the system repainted a dark page in its own colours.
"""
import hashlib
import unittest

from sandbox_trial import html_app

PAGE = '''<!DOCTYPE html>
<html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>body{background:#0b1120;color:#f8fafc;height:100dvh}</style></head>
<body><div id="app"></div>
<script>localStorage.setItem('k','v');document.getElementById('app').textContent='ok';</script>
</body></html>
'''


class FidelityTests(unittest.TestCase):
    def build(self, html=PAGE):
        return html_app.project_from_html('Calc', html=html, version_code=3, version_name='1.2')

    def test_html_goes_in_byte_identical(self):
        files = self.build()
        self.assertEqual(files['assets/index.html'], PAGE)
        self.assertEqual(hashlib.sha256(files['assets/index.html'].encode()).hexdigest(),
                         hashlib.sha256(PAGE.encode()).hexdigest())

    def test_no_title_bar(self):
        manifest = self.build()['AndroidManifest.xml']
        self.assertIn('NoActionBar', manifest)

    def test_page_keeps_full_height(self):
        manifest = self.build()['AndroidManifest.xml']
        self.assertIn('android:hardwareAccelerated="true"', manifest)
        self.assertIn('adjustResize', manifest)

    def test_webview_features_for_real_pages(self):
        code = self.build()['java/com/agent/webapp/MainActivity.java']
        for needed in ('setJavaScriptEnabled(true)', 'setDomStorageEnabled(true)',
                       'setDatabaseEnabled(true)', 'setAllowFileAccess(true)',
                       'setAlgorithmicDarkeningAllowed(false)', 'setForceDark(WebSettings.FORCE_DARK_OFF)',
                       'setTextZoom(100)', 'setSupportZoom(false)'):
            self.assertIn(needed, code, needed)

    def test_links_stay_inside_app(self):
        code = self.build()['java/com/agent/webapp/MainActivity.java']
        self.assertIn('setWebViewClient(new WebViewClient()', code)
        self.assertIn('canGoBack()', code)


    def test_status_bar_does_not_cover_the_page(self):
        code = self.build()['java/com/agent/webapp/MainActivity.java']
        manifest = self.build()['AndroidManifest.xml']
        # Edge-to-edge hid the app's own header behind the clock on a real phone.
        self.assertNotIn('SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN', code)
        self.assertIn('setDecorFitsSystemWindows(true)', code)
        self.assertIn('setStatusBarColor(BAR_COLOR)', code)

    def test_old_webviews_get_a_height_fallback(self):
        code = self.build()['java/com/agent/webapp/MainActivity.java']
        # Pages built on 100dvh collapse on WebViews older than Chrome 108.
        self.assertIn('VH_FALLBACK', code)
        self.assertIn('100dvh', code)
        self.assertIn('100vh!important', code)
        self.assertIn('onPageFinished', code)

    def test_fragment_is_wrapped_but_full_page_is_not(self):
        frag = self.build('<p>hi</p>')['assets/index.html']
        self.assertTrue(frag.startswith('<!doctype html>'))
        self.assertIn('<p>hi</p>', frag)
        self.assertEqual(self.build()['assets/index.html'], PAGE)

    def test_oversize_html_is_rejected_not_truncated(self):
        big = PAGE + 'x' * html_app.HTML_LIMIT
        with self.assertRaises(html_app.HtmlAppError):
            self.build(big)


if __name__ == '__main__':
    unittest.main()
