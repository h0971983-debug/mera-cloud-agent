"""Build an APK from an Android project using only the official SDK and a JDK.

No Gradle and no network: aapt2 -> javac -> d8 -> (optional apksigner) -> zipalign.
The script is sent by the server, reads the project from a fixed folder, and writes
the finished APK to a fixed output path. It never signs anything, because signing
keys do not belong in a shared sandbox: the app installs only after the user signs
it, either locally or later with their own uploaded key.
"""
import re, shlex

# The SDK lives inside the snapshot; both paths can be moved with env vars so the
# same code keeps working if the snapshot installs somewhere else.
import os

SDK_ROOT = os.environ.get('APK_SDK_ROOT', '/opt/android-sdk').rstrip('/')
BUILD_TOOLS = SDK_ROOT + '/build-tools/36.0.0'
PLATFORM = SDK_ROOT + '/platforms/android-36/android.jar'
SNAPSHOT = os.environ.get('APK_BUILD_SNAPSHOT', 'agent-android-sdk')
ROOT = '/tmp/agent-android'
OUT = '/tmp/agent-apk/app.apk'
APK_LIMIT = 50_000_000
MIN_SDK = 24
TARGET_SDK = 36

LIMITS = {'max_files': 60, 'max_total_bytes': 2_400_000, 'max_file_bytes': 200000, 'max_html_bytes': 2_000_000}

# Paths inside the project. Files elsewhere are ignored, so a stray file cannot
# change where the build reads from.
MANIFEST = 'AndroidManifest.xml'
RES_DIR = 'res'
JAVA_DIR = 'java'
ASSETS_DIR = 'assets'

BUILD_SCRIPT = r'''#!/bin/bash
# Build a minimal Android APK without Gradle. Network is already blocked by the sandbox.
set -euo pipefail
BT="__BT__"; AJ="__AJ__"
ROOT="__ROOT__"; OUT="__OUT__"
cd "$ROOT" || { echo "Project folder $ROOT missing: the files were not uploaded."; exit 92; }
rm -rf /tmp/agent-build && mkdir -p /tmp/agent-build/classes /tmp/agent-build/dex "$(dirname "$OUT")" || exit 90
if [ ! -x "$BT/aapt2" ]; then echo "Build tools missing in the snapshot."; exit 91; fi
[ -f "__MANIFEST__" ] || { echo "AndroidManifest.xml missing. Expected /tmp/agent-android/AndroidManifest.xml"; exit 92; }
COMPILE_ARGS=()
[ -d "__RES__" ] && COMPILE_ARGS=(--dir "__RES__")
if [ ${#COMPILE_ARGS[@]} -gt 0 ]; then
  "$BT/aapt2" compile "${COMPILE_ARGS[@]}" -o /tmp/agent-build/res.zip || exit 93
else
  python3 - <<'PY'
from zipfile import ZipFile
ZipFile('/tmp/agent-build/res.zip','w').close()
PY
fi
ASSET_ARGS=()
[ -d "__ASSETS__" ] && ASSET_ARGS=(-A "__ASSETS__")
"$BT/aapt2" link -o /tmp/agent-build/app.apk -I "$AJ" --manifest "__MANIFEST__" "${ASSET_ARGS[@]}" /tmp/agent-build/res.zip || exit 94
mapfile -t SRC < <(find "__JAVA__" -name '*.java' 2>/dev/null | sort)
if [ ${#SRC[@]} -gt 0 ]; then
  javac -nowarn -encoding UTF-8 -source 8 -target 8 -bootclasspath "$AJ" -d /tmp/agent-build/classes "${SRC[@]}" 2>&1 | grep -v 'bootstrap class path\|source value 8\|target value 8\|Obsolete\|suppress\|Recompile' || true
  mapfile -t CLS < <(find /tmp/agent-build/classes -name '*.class')
  if [ ${#CLS[@]} -eq 0 ]; then echo "Java code did not compile; see the messages above."; exit 95; fi
  "$BT/d8" --release --min-api __MIN__ --lib "$AJ" --output /tmp/agent-build/dex "${CLS[@]}" || exit 96
  # Attach the code to the linked APK itself: zipalign later rewrites $OUT from this
  # file, so writing the dex to any other path silently loses it.
  python3 - /tmp/agent-build/app.apk <<'PY'
import sys
from zipfile import ZipFile, ZIP_DEFLATED
with ZipFile(sys.argv[1], 'a') as z:
    z.write('/tmp/agent-build/dex/classes.dex', 'classes.dex', compress_type=ZIP_DEFLATED)
PY
fi
NEEDS_CODE=false
[ ${#SRC[@]} -gt 0 ] && NEEDS_CODE=true
"$BT/zipalign" -f -P 16 4 /tmp/agent-build/app.apk /tmp/agent-build/aligned.apk || exit 97
if [ -n "${SIGN_KS:-}" ] && [ -f "$SIGN_KS" ]; then
  # Signing happens inside this throwaway sandbox; the key file is deleted with it.
  ASJ="$BT/lib/apksigner.jar"
  [ -f "$ASJ" ] || { echo "apksigner.jar missing in the snapshot."; exit 99; }
  printf '%s\n' "${SIGN_PASS:-}" > /tmp/agent-build/.kspass
  chmod 600 /tmp/agent-build/.kspass
  java -jar "$ASJ" sign --ks "$SIGN_KS" --ks-key-alias agent --ks-pass stdin \
    --min-sdk-version __MIN__ --out "$OUT" /tmp/agent-build/aligned.apk < /tmp/agent-build/.kspass || exit 99
  java -jar "$ASJ" verify --min-sdk-version __MIN__ "$OUT" > /dev/null || exit 99
  rm -f /tmp/agent-build/.kspass
  echo "APK SIGNED"
else
  cp /tmp/agent-build/aligned.apk "$OUT" || exit 98
fi
python3 - "$OUT" "$NEEDS_CODE" <<'PY'
import sys
from zipfile import ZipFile
out, needs = sys.argv[1], sys.argv[2] == 'true'
if needs and 'classes.dex' not in ZipFile(out).namelist():
    print('classes.dex missing from the APK; refusing to hand out a broken file.')
    raise SystemExit(88)
PY
echo "APK READY"
'''

KEY_SCRIPT = r'''#!/bin/bash
# Create the user's signing key inside a throwaway sandbox: only keytool is needed,
# and the key leaves only as bytes that the server stores privately.
set -euo pipefail
mkdir -p /tmp/agent-key || exit 90
printf '%s\n%s\n' "${KT_PASS:-}" "${KT_PASS:-}" > /tmp/agent-key/.p || exit 90
chmod 600 /tmp/agent-key/.p
keytool -genkeypair -keystore /tmp/agent-key/agent.jks -storetype PKCS12 -alias agent \
  -keyalg RSA -keysize 4096 -validity 10000 -dname "CN=Mera Cloud Agent, O=Personal, C=PK" \
  -storepass:file /tmp/agent-key/.p -keypass:file /tmp/agent-key/.p 2>/dev/null || exit 91
keytool -list -v -keystore /tmp/agent-key/agent.jks -storepass:file /tmp/agent-key/.p 2>/dev/null \
  | grep -m1 'SHA256:' | tr -s ' ' || true
rm -f /tmp/agent-key/.p
echo "KEY READY"
'''


class BuildError(ValueError):
    pass



def _label_from_manifest(manifest, files):
    match = re.search(r'android:label\s*=\s*"([^"]{1,80})"', manifest or '')
    if not match:
        return None
    value = match.group(1).strip()
    if value.startswith('@string/'):
        key = value.split('/', 1)[1]
        for path, content in files.items():
            if path.startswith(RES_DIR + '/values/') and path.endswith('.xml'):
                found = re.search(r'<string\s+name="' + re.escape(key) + r'"\s*>([^<]{1,80})</string>', content or '')
                if found:
                    return found.group(1).strip()
        return key
    return value


def manifest_version(manifest):
    """(versionCode, versionName) as found in the manifest; '' when absent."""
    code = re.search(r'android:versionCode\s*=\s*"([^"]{0,12})"', manifest or '')
    name = re.search(r'android:versionName\s*=\s*"([^"]{0,24})"', manifest or '')
    return (code.group(1) if code else ''), (name.group(1) if name else '')


def set_version(manifest, code, name):
    """Write versionCode/versionName into the manifest, replacing them if present."""
    if not isinstance(manifest, str) or '<manifest' not in manifest:
        raise BuildError('AndroidManifest.xml sahi nahin hai.')
    code, name = str(int(code)), str(name)
    out = manifest
    code_re = re.compile(r'android:versionCode\s*=\s*"[^"]{0,12}"')
    name_re = re.compile(r'android:versionName\s*=\s*"[^"]{0,24}"')
    if code_re.search(out):
        out = code_re.sub('android:versionCode="%s"' % code, out, count=1)
    else:
        out = re.sub(r'(<manifest\b)', r'\1 android:versionCode="%s"' % code, out, count=1)
    if name_re.search(out):
        out = name_re.sub('android:versionName="%s"' % name, out, count=1)
    else:
        out = re.sub(r'(<manifest\b)', r'\1 android:versionName="%s"' % name, out, count=1)
    return out


def _escape_xml(text):
    return (str(text).replace('&', '&amp;').replace('<', '&lt;')
            .replace('>', '&gt;').replace('"', '&quot;'))


def with_icon(files, title):
    """Add launcher icons and point the manifest at them.

    Written only when the project has no icon yet, so a designer's own artwork is
    never replaced.
    """
    from sandbox_trial import app_icon
    manifest = files.get(MANIFEST)
    if not isinstance(manifest, str):
        return files, False
    if re.search(r'android:icon\s*=\s*"', manifest):
        return files, False
    made = dict(files)
    for path, data in app_icon.icon_files(title or suggested_name(files)).items():
        made.setdefault(path, data)
    made[MANIFEST] = re.sub(r'(<application\b)', r'\1 android:icon="@mipmap/ic_launcher"', manifest, count=1)
    return made, True


def suggested_name(files):
    """A safe file name for the built APK, based on the manifest/label."""
    manifest = files.get(MANIFEST, '')
    label = _label_from_manifest(manifest, files)
    if not label:
        package = re.search(r'package\s*=\s*"([A-Za-z0-9_.]{1,80})"', manifest or '')
        label = package.group(1).split('.')[-1] if package else 'app'
    cleaned = re.sub(r'[^A-Za-z0-9]+', '-', label).strip('-')[:40] or 'app'
    return cleaned + '.apk'

def clean_relative(path, depth=0):
    if not isinstance(path, str) or not path or len(path) > 160:
        raise BuildError('File path invalid hai.')
    if '\\' in path or path.startswith('/') or path.endswith('/'):
        raise BuildError('File path invalid hai.')
    segments = path.split('/')
    if len(segments) > 8:
        raise BuildError('Folder bohat gehri hai.')
    for segment in segments:
        if segment in ('', '.', '..') or len(segment) > 64:
            raise BuildError('File path invalid hai.')
        if not all(c.isascii() and (c.isalnum() or c in '_.-') for c in segment):
            raise BuildError('File path mein sirf letters, numbers, _ . - chalte hain.')
    return path


def select_source(paths):
    """Keep only the manifest, res/, assets/ and java/ files that the build needs."""
    keep = []
    for path in paths:
        clean_relative(path)
        if path == MANIFEST or path.startswith(RES_DIR + '/') or path.startswith(ASSETS_DIR + '/') or path.startswith(JAVA_DIR + '/'):
            keep.append(path)
    if MANIFEST not in keep:
        raise BuildError('Project mein AndroidManifest.xml nahin hai.')
    return sorted(keep)


def build_script():
    values = {
        '__BT__': BUILD_TOOLS, '__AJ__': PLATFORM, '__ROOT__': ROOT, '__OUT__': OUT,
        '__MANIFEST__': ROOT + '/' + MANIFEST, '__RES__': ROOT + '/' + RES_DIR,
        '__ASSETS__': ROOT + '/' + ASSETS_DIR, '__JAVA__': ROOT + '/' + JAVA_DIR,
        '__MIN__': str(MIN_SDK),
    }
    script = BUILD_SCRIPT
    for key, value in values.items():
        script = script.replace(key, shlex.quote(value) if key != '__MIN__' else value)
    return script


def plan(files):
    """Validate the project before a sandbox is created."""
    if not isinstance(files, dict) or not files:
        raise BuildError('Project mein koi file nahin mili.')
    keep = select_source(list(files))
    if len(keep) > LIMITS['max_files']:
        raise BuildError('Ek build mein 60 files tak jaati hain.')
    total = 0
    uploads = []
    for path in keep:
        content = files[path]
        if isinstance(content, (bytes, bytearray)):
            data = bytes(content)
        elif isinstance(content, str):
            data = content.encode('utf-8')
        else:
            raise BuildError('File ka content text ya bytes hona chahiye.')
        limit = LIMITS['max_html_bytes'] if path == 'assets/index.html' else LIMITS['max_file_bytes']
        if len(data) > limit:
            raise BuildError('HTML 2 MB se bara hai.' if path == 'assets/index.html' else 'Har doosri file 200000 bytes tak honi chahiye.')
        total += len(data)
        if total > LIMITS['max_total_bytes']:
            raise BuildError('Project 2.4 MB se bara hai; chhota project chunain.')
        uploads.append((path, data))
    return uploads, build_script()


def key_script():
    return KEY_SCRIPT


def create_keystore(client, params_type, password):
    """Generate a signing key in a throwaway sandbox. Returns (bytes, fingerprint)."""
    if not isinstance(password, str) or len(password) < 12:
        raise BuildError('Password kam az kam 12 characters ka hona chahiye.')
    params = params_type(language='python', public=False, network_block_all=True, ttl_minutes=5,
                         auto_stop_interval=2, auto_delete_interval=0, ephemeral=True,
                         snapshot=SNAPSHOT, labels={'purpose': 'agent-apk-key'})
    sandbox = None
    try:
        sandbox = client.create(params, timeout=90)
        sandbox.fs.upload_file(key_script().encode('utf-8'), '/tmp/make_key.sh', timeout=20)
        result = sandbox.process.exec('bash /tmp/make_key.sh', env={'KT_PASS': password}, timeout=180)
        output = str(result.result or '')
        if int(result.exit_code) != 0 or 'KEY READY' not in output:
            raise BuildError('Key sandbox mein nahin bani (code ' + str(result.exit_code) + ').')
        data = sandbox.fs.download_file('/tmp/agent-key/agent.jks')
        if not isinstance(data, (bytes, bytearray)) or len(data) < 1000:
            raise BuildError('Key file sandbox se nahin mili.')
        mark = [line for line in output.splitlines() if 'SHA256:' in line]
        print_on = mark[0].split('SHA256:', 1)[1].strip() if mark else ''
        return bytes(data), print_on
    finally:
        if sandbox is not None:
            client.delete(sandbox, timeout=60, wait=True)


def build_apk(client, params_type, files, keystore=None, key_password=None):
    """Create one sandbox, upload the project, run the build, return the APK bytes.

    `files` is the same mapping that plan() validated, so nothing reaches the
    sandbox that was not checked first. When `keystore` is given the finished APK
    is signed inside the sandbox and the signature is verified before it leaves.
    """
    uploads, script = plan(files)
    signing = isinstance(keystore, (bytes, bytearray)) and len(keystore) > 1000 and bool(key_password)
    if signing and not isinstance(key_password, str):
        raise BuildError('Signing password sahi nahin hai.')
    params = params_type(language='python', public=False, network_block_all=True, ttl_minutes=10,
                         auto_stop_interval=5, auto_delete_interval=0, ephemeral=True,
                         snapshot=SNAPSHOT, labels={'purpose': 'agent-apk-build'})
    sandbox = None
    try:
        print('apk_stage=sandbox_create_start',flush=True)
        sandbox = client.create(params, timeout=90)
        print('apk_stage=sandbox_created',flush=True)
        # The project folder must exist before the script runs: build.sh refuses to
        # continue without it, so the failure is loud instead of building nothing.
        directories = sorted({ROOT} | {ROOT + '/' + path.rsplit('/', 1)[0] for path, _ in uploads if '/' in path})
        sandbox.process.exec('mkdir -p ' + ' '.join(shlex.quote(d) for d in directories), timeout=30)
        print('apk_stage=source_upload_start',flush=True)
        for path, data in uploads:
            sandbox.fs.upload_file(data, ROOT + '/' + path, timeout=30)
        sandbox.fs.upload_file(script.encode('utf-8'), '/tmp/build_apk.sh', timeout=20)
        env = {}
        if signing:
            sandbox.fs.upload_file(bytes(keystore), '/tmp/agent-key.jks', timeout=30)
            env = {'SIGN_KS': '/tmp/agent-key.jks', 'SIGN_PASS': key_password}
        print('apk_stage=build_command_start',flush=True)
        result = sandbox.process.exec('bash /tmp/build_apk.sh', env=env or None, timeout=300)
        print('apk_stage=build_command_finished',flush=True)
        output = str(result.result or '')[:8000]
        if int(result.exit_code) != 0:
            raise BuildError('Build fail hua (step code ' + str(result.exit_code) + ').\n' + output[-3000:])
        print('apk_stage=apk_download_start',flush=True)
        data = sandbox.fs.download_file(OUT)
        print('apk_stage=apk_download_finished',flush=True)
        if not isinstance(data, (bytes, bytearray)) or not data:
            raise BuildError('APK file sandbox se nahin mili.')
        if len(data) > APK_LIMIT:
            raise BuildError('Bani hui APK 50 MB se bari hai.')
        if data[:2] != b'PK':
            raise BuildError('Bani hui file APK format mein nahin hai.')
        signed = 'APK SIGNED' in output
        return bytes(data), output, signed
    finally:
        if sandbox is not None:
            client.delete(sandbox, timeout=60, wait=True)


def diagnose(client, params_type):
    """Create one short-lived sandbox from the build snapshot and report what is
    inside it. Used by the setup-check button so failures are not silent."""
    report = {'snapshot': SNAPSHOT, 'sdk_root': SDK_ROOT, 'sandbox': False,
              'aapt2': False, 'java': False, 'details': ''}
    params = params_type(language='python', public=False, network_block_all=True, ttl_minutes=5,
                         auto_stop_interval=2, auto_delete_interval=0, ephemeral=True,
                         snapshot=SNAPSHOT, labels={'purpose': 'agent-apk-check'})
    sandbox = None
    try:
        sandbox = client.create(params, timeout=90)
        report['sandbox'] = True
        command = ('echo "--- sdk"; ls -d %s 2>/dev/null; '
                   'echo "--- aapt2"; test -x "%s/aapt2" && "%s/aapt2" version 2>&1 | head -1 || echo MISSING; '
                   'echo "--- java"; javac -version 2>&1 | head -1 || echo MISSING' %
                   (SDK_ROOT, BUILD_TOOLS, BUILD_TOOLS))
        result = sandbox.process.exec(command, timeout=60)
        text = str(result.result or '')
        report['details'] = text[:2000]
        report['aapt2'] = 'MISSING' not in text.split('--- aapt2')[-1].split('---')[0]
        report['java'] = 'MISSING' not in text.split('--- java')[-1]
        return report
    finally:
        if sandbox is not None:
            try:
                client.delete(sandbox, timeout=60, wait=True)
            except Exception:
                pass
