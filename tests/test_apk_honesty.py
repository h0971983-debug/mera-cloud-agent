"""The agent must never say an APK was built when it was not.

The user was told "APK ban gayi hai" while the list stayed empty: the build tool was
switched off server-side and the model filled the gap with a claim.
"""
import os
import unittest

os.environ.setdefault('GEMINI_API_KEY', 'test-placeholder')
os.environ.setdefault('AGENT_PASSWORD', 'test-password-not-real')

import server


class DisabledBuildTests(unittest.TestCase):
    def setUp(self):
        self.enabled = server.APK_STORAGE_ENABLED
        server.APK_STORAGE_ENABLED = False

    def tearDown(self):
        server.APK_STORAGE_ENABLED = self.enabled

    def test_tool_exists_even_when_build_is_off(self):
        action = server._chat_apk_action({'id': '11111111-1111-1111-1111-111111111111'}, 'tok', {})
        self.assertIsNotNone(action, 'tool band hone par bhi error dena chahiye, chup rehna nahin')

    def test_error_names_the_missing_setting(self):
        os.environ.pop('DAYTONA_API_KEY', None)
        action = server._chat_apk_action({'id': '11111111-1111-1111-1111-111111111111'}, 'tok', {})
        out = action({'mode': 'html', 'title': 'x', 'html': '<html></html>'})
        self.assertFalse(out['built'])
        self.assertIn('APK build is server par band hai', out['error'])
        self.assertIn('APK_STORAGE_ENABLED=true', out['error'])
        self.assertIn('DAYTONA_API_KEY', out['error'])
        self.assertNotIn('ban gayi', out['error'])


class ClaimGuardTests(unittest.TestCase):
    """A reply that claims a build without a stored APK gets a correction appended."""

    def guard(self, reply, apks):
        claimed = server.re.search(
            r'(apk[a-z ]{0,30}(bana|ban gaya|ban gai|build|tayyar|ready))|(build[a-z ]{0,20}(mukammal|ho gaya))',
            reply, server.re.I)
        return bool(claimed and not apks)

    def test_claim_without_apk_is_detected(self):
        for text in ('APK bana di hai, install kar lein.',
                     'Aapki APK tayyar hai.',
                     'Build ho gaya hai bhai.',
                     'APK build mukammal.'):
            self.assertTrue(self.guard(text, []), text)

    def test_claim_with_a_real_apk_is_fine(self):
        self.assertFalse(self.guard('APK bana di hai.', [{'id': 'x', 'name': 'a.apk'}]))

    def test_plain_answers_are_not_flagged(self):
        for text in ('HTML mein masla hai.', 'Ye code theek hai.', 'Build fail hua:'):
            self.assertFalse(self.guard(text, []), text)


if __name__ == '__main__':
    unittest.main()

class RealReplyTests(unittest.TestCase):
    def test_not_called(self):
        out=server._honest_apk_reply({'reply':'APK dobara build kar raha hoon. Intezar karein!', 'tools':[], 'apks':[]})
        self.assertIn('tool call nahin kiya',out)
        self.assertNotIn('Render settings',out)
    def test_failure_visible(self):
        out=server._honest_apk_reply({'reply':'Build ho gaya','tools':['build_apk_from_chat'],'apks':[],'apk_failure':'Project kholain'})
        self.assertIn('Project kholain',out)
        self.assertNotIn('Build ho gaya',out)
    def test_success_untouched(self):
        out=server._honest_apk_reply({'reply':'APK tayyar hai','tools':['build_apk_from_chat'],'apks':[{'id':'x'}]})
        self.assertEqual(out,'APK tayyar hai')
