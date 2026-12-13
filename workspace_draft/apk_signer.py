"""Sign APKs on the server, after they leave the sandbox.

The signing key never enters a sandbox. It lives as bytes in the user's private
APK bucket (status 'key', excluded from listings and never downloadable) and is
decrypted with a passphrase that exists only as a Render environment variable.

Chain: download unsigned APK (size-checked) -> apksigner sign -> verify signature
-> upload signed APK -> delete the unsigned object -> record the new row.
"""
import base64
import hashlib
import os
import re
import shutil
import subprocess
import tempfile

KEY_PASSWORD_ENV = 'APK_SIGNING_PASSWORD'
KEY_ALIAS = 'agent'
KEY_SIZE = 4096
MAX_SIGNED_BYTES = 50_000_000


class SigningError(RuntimeError):
    pass


def _env(name, default=''):
    return os.environ.get(name, default)


def _build_tools():
    return _env('APK_APKSIGNER', '/opt/android-sdk/build-tools/36.0.0/apksigner')


def _jdk():
    home = _env('APK_JAVA_HOME')
    if home:
        return os.path.join(home, 'bin', 'keytool'), os.path.join(home, 'bin', 'java')
    return 'keytool', 'java'


def passwords_match(password, confirm):
    return isinstance(password, str) and len(password) >= 12 and password == confirm


def _run(args, password=None, timeout=180):
    common = {'capture_output': True, 'timeout': timeout}
    if password is None:
        return subprocess.run(args, **common)
    # Passwords are handed over on stdin where the tool supports it, never on argv.
    return subprocess.run(args, input=(password + '\n' + password + '\n').encode(), **common)


def create_keystore(store_password):
    """Create a fresh keystore. Returns the keystore bytes."""
    if not isinstance(store_password, str) or len(store_password) < 12:
        raise SigningError('Password 12 characters se kam nahin hona chahiye.')
    keytool, _java = _jdk()
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, 'agent.jks')
        args = [keytool, '-genkeypair', '-v', '-keystore', path, '-storetype', 'PKCS12',
                '-alias', KEY_ALIAS, '-keyalg', 'RSA', '-keysize', str(KEY_SIZE),
                '-validity', '10000', '-dname', 'CN=Mera Cloud Agent, O=Personal, C=PK',
                '-storepass', store_password, '-keypass', store_password]
        result = subprocess.run(args, capture_output=True, timeout=180)
        if result.returncode != 0 or not os.path.exists(path):
            raise SigningError('Keystore nahin bana (keytool fail hua).')
        with open(path, 'rb') as handle:
            data = handle.read()
    if not data:
        raise SigningError('Keystore khali hai.')
    return data


def fingerprint(keystore_bytes, store_password):
    """SHA-256 of the certificate, so the user can recognise their key later."""
    keytool, _java = _jdk()
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, 'agent.jks')
        with open(path, 'wb') as handle:
            handle.write(keystore_bytes)
        result = subprocess.run([keytool, '-list', '-v', '-keystore', path, '-storepass', store_password,
                                 '-alias', KEY_ALIAS], capture_output=True, timeout=60)
    text = (result.stdout or b'').decode('utf-8', 'replace')
    match = re.search(r'SHA256:\s*([0-9A-F:]{40,})', text)
    if not match:
        raise SigningError('Certificate fingerprint nahin mila.')
    return match.group(1).strip()


def _resolve_apksigner(path=None):
    """Return the apksigner jar to run, whether the configured path is the jar or
    the shell wrapper that the Android build-tools ship."""
    path = path or _build_tools()
    if not path or not os.path.exists(path):
        return None
    if os.path.isdir(path):
        jar = os.path.join(path, 'lib', 'apksigner.jar')
        return jar if os.path.exists(jar) else None
    if path.endswith('.jar'):
        return path
    jar = os.path.join(os.path.dirname(path), 'lib', 'apksigner.jar')
    return jar if os.path.exists(jar) else (path if path.endswith('apksigner') else None)


def sign(apk_bytes, keystore_bytes, store_password, min_sdk=24):
    """Sign one APK and return the signed bytes, after verifying the signature."""
    if not isinstance(apk_bytes, (bytes, bytearray)) or len(apk_bytes) < 100:
        raise SigningError('APK data sahi nahin hai.')
    if apk_bytes[:2] != b'PK':
        raise SigningError('File APK format mein nahin hai.')
    apksigner = _resolve_apksigner()
    if not apksigner:
        raise SigningError('apksigner nahin mila (Render par APK_APKSIGNER set karein).')
    _keytool, java = _jdk()
    with tempfile.TemporaryDirectory() as tmp:
        ks = os.path.join(tmp, 'agent.jks')
        src = os.path.join(tmp, 'in.apk')
        out = os.path.join(tmp, 'out.apk')
        with open(ks, 'wb') as handle:
            handle.write(keystore_bytes)
        with open(src, 'wb') as handle:
            handle.write(apk_bytes)
        # Zipalign is required before v2 signing; keep it inside the temp folder.
        zipalign = os.path.join(os.path.dirname(apksigner), 'zipalign')
        aligned = src
        if os.path.exists(zipalign):
            aligned = os.path.join(tmp, 'aligned.apk')
            align = subprocess.run([zipalign, '-f', '-P', '16', '4', src, aligned], capture_output=True, timeout=120)
            if align.returncode != 0:
                raise SigningError('APK align nahin hui.')
        sign_cmd = [java, '-jar', apksigner, 'sign', '--ks', ks, '--ks-key-alias', KEY_ALIAS,
                    '--ks-pass', 'stdin', '--min-sdk-version', str(min_sdk), '--out', out, aligned]
        result = subprocess.run(sign_cmd, input=(store_password + '\n').encode(), capture_output=True, timeout=180)
        if result.returncode != 0 or not os.path.exists(out):
            raise SigningError('APK sign nahin hui.')
        verify = subprocess.run([java, '-jar', apksigner, 'verify', '--min-sdk-version', str(min_sdk), out],
                                capture_output=True, timeout=120)
        if verify.returncode != 0:
            raise SigningError('Signature verify nahin hui.')
        with open(out, 'rb') as handle:
            signed = handle.read()
    if len(signed) > MAX_SIGNED_BYTES:
        raise SigningError('Signed APK 50 MB se bari hai.')
    if signed[:2] != b'PK':
        raise SigningError('Signed output APK format mein nahin hai.')
    return signed


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def b64(data):
    return base64.b64encode(data).decode('ascii')


def unb64(text):
    return base64.b64decode(text, validate=True)
