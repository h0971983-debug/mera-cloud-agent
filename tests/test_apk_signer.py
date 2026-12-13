import os, shutil, subprocess, unittest

from workspace_draft import apk_signer as s

SDK = os.environ.get('TEST_APK_SDK', '')
APKSIGNER = os.path.join(SDK, 'build-tools/36.0.0/apksigner') if SDK else ''
HAVE_TOOLS = bool(APKSIGNER) and os.path.exists(APKSIGNER) and shutil.which('keytool')

SAMPLE_APK = os.environ.get('TEST_APK_SAMPLE', '')


class PolicyTests(unittest.TestCase):
    def test_password_rules(self):
        self.assertFalse(s.passwords_match('short', 'short'))
        self.assertFalse(s.passwords_match('long-enough-123', 'different-12345'))
        self.assertFalse(s.passwords_match(None, None))
        self.assertTrue(s.passwords_match('long-enough-123', 'long-enough-123'))

    def test_apksigner_path_resolution(self):
        self.assertIsNone(s._resolve_apksigner('/nope/apksigner'))
        if HAVE_TOOLS:
            jar = s._resolve_apksigner(APKSIGNER)
            self.assertTrue(jar.endswith('apksigner.jar'), jar)

    def test_sign_rejects_non_apk_bytes(self):
        with self.assertRaises(s.SigningError):
            s.sign(b'not a zip', b'x' * 200, 'password-12345')
        with self.assertRaises(s.SigningError):
            s.sign(b'', b'x' * 200, 'password-12345')


@unittest.skipUnless(HAVE_TOOLS and SAMPLE_APK and os.path.exists(SAMPLE_APK), 'needs local SDK + sample APK')
class RealSigningTests(unittest.TestCase):
    password = 'test-password-12345'

    def setUp(self):
        os.environ['APK_APKSIGNER'] = APKSIGNER
        self.key = s.create_keystore(self.password)

    def test_signed_apk_verifies_and_differs(self):
        original = open(SAMPLE_APK, 'rb').read()
        signed = s.sign(original, self.key, self.password)
        self.assertNotEqual(original, signed)
        self.assertEqual(signed[:2], b'PK')
        verify = subprocess.run(['java', '-jar', s._resolve_apksigner(), 'verify', '--min-sdk-version', '24',
                                 '--print-certs', '-'], input=signed, capture_output=True)
        # apksigner cannot verify from stdin, so check via a temp file instead.
        import tempfile
        with tempfile.NamedTemporaryFile(suffix='.apk') as tmp:
            tmp.write(signed); tmp.flush()
            verify = subprocess.run(['java', '-jar', s._resolve_apksigner(), 'verify', '--min-sdk-version', '24',
                                     '--print-certs', tmp.name], capture_output=True)
        self.assertEqual(verify.returncode, 0, verify.stderr.decode()[:300])
        self.assertIn(b'CN=Mera Cloud Agent', verify.stdout)

    def test_wrong_password_cannot_sign(self):
        original = open(SAMPLE_APK, 'rb').read()
        with self.assertRaises(s.SigningError):
            s.sign(original, self.key, 'wrong-password-999')

    def test_fingerprint_is_stable(self):
        first = s.fingerprint(self.key, self.password)
        second = s.fingerprint(self.key, self.password)
        self.assertEqual(first, second)
        self.assertIn(':', first)


if __name__ == '__main__':
    unittest.main()
