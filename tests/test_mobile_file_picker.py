from pathlib import Path
import unittest
import tools

class MobilePickerTests(unittest.TestCase):
    def test_chat_pickers_do_not_filter_device_files(self):
        for name in ('static/index.html','index.html'):
            markup=Path(name).read_text()
            element=markup.split('id="file"',1)[1].split('>',1)[0]
            self.assertNotIn('accept=',element)
    def test_html_is_supported(self):
        text,_=tools.upload_text('example.HTML',b'<!doctype html><html><body>Hi</body></html>')
        self.assertIn('<body>Hi</body>',text)
    def test_unsupported_file_has_clear_error(self):
        with self.assertRaisesRegex(ValueError,'ZIP ya APK'):
            tools.upload_text('app.zip',b'example')
