import subprocess, unittest

from sandbox_trial import apk_builder as ab

MANIFEST = '''<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="com.example.hello">
  <uses-sdk android:minSdkVersion="24" android:targetSdkVersion="36"/>
  <application android:label="Hello" android:hasCode="true">
    <activity android:name=".MainActivity" android:exported="true">
      <intent-filter>
        <action android:name="android.intent.action.MAIN"/>
        <category android:name="android.intent.category.LAUNCHER"/>
      </intent-filter>
    </activity>
  </application>
</manifest>
'''
ACTIVITY = '''package com.example.hello;
import android.app.Activity;
import android.os.Bundle;
import android.widget.TextView;
public class MainActivity extends Activity {
  @Override protected void onCreate(Bundle state) {
    super.onCreate(state);
    TextView view = new TextView(this);
    view.setText("Hello from the agent sandbox");
    setContentView(view);
  }
}
'''
STRINGS = '<?xml version="1.0" encoding="utf-8"?>\n<resources><string name="app_name">Hello</string></resources>\n'


def project():
    return {
        'AndroidManifest.xml': MANIFEST,
        'res/values/strings.xml': STRINGS,
        'java/com/example/hello/MainActivity.java': ACTIVITY,
        'notes/readme.txt': 'ignored, not part of the build',
    }


class PlanTests(unittest.TestCase):
    def test_only_build_inputs_are_sent(self):
        uploads, script = ab.plan(project())
        paths = [p for p, _ in uploads]
        self.assertEqual(paths, ['AndroidManifest.xml', 'java/com/example/hello/MainActivity.java', 'res/values/strings.xml'])
        self.assertNotIn('notes/readme.txt', paths)

    def test_script_is_valid_bash(self):
        _, script = ab.plan(project())
        run = subprocess.run(['bash', '-n'], input=script, text=True, capture_output=True)
        self.assertEqual(run.returncode, 0, run.stderr)

    def test_script_paths_are_fixed_and_quoted(self):
        _, script = ab.plan(project())
        self.assertIn('BT="' + ab.BUILD_TOOLS + '"', script)
        self.assertIn(' "$BT/aapt2" ', script)
        # No user-supplied file name is ever pasted into the script: paths come from
        # the fixed ROOT plus a validated relative path that starts with a known folder.
        self.assertNotIn('MainActivity', script.split('find')[0])

    def test_manifest_is_required(self):
        files = project(); files.pop('AndroidManifest.xml')
        with self.assertRaises(ab.BuildError):
            ab.plan(files)

    def test_uploaded_files_must_be_text_or_bytes_and_small(self):
        files = project(); files['java/A.java'] = 'x' * 200001
        with self.assertRaises(ab.BuildError):
            ab.plan(files)
        # bytes are allowed now, so launcher icons can be uploaded...
        files = project(); files['res/mipmap-mdpi/ic_launcher.png'] = b'\x89PNG\r\n\x1a\n' + b'x' * 40
        uploads, _ = ab.plan(files)
        png = [data for path, data in uploads if path.endswith('.png')]
        self.assertEqual(len(png), 1)
        # ...but anything that is neither text nor bytes is still refused.
        files = project(); files['java/A.java'] = 12345
        with self.assertRaises(ab.BuildError):
            ab.plan(files)

    def test_unsafe_paths_are_refused(self):
        for bad in ('java/../../../etc/passwd', '/java/A.java', 'java/a b.java', 'java/x;rm.java'):
            files = project(); files[bad] = 'class A{}'
            with self.assertRaises(ab.BuildError):
                ab.plan(files)


class FakeFs:
    def __init__(self, data):
        self.data = data
        self.uploads = []
    def upload_file(self, content, path, timeout):
        self.uploads.append((path, content))
    def download_file(self, path):
        return self.data


class FakeProcess:
    def __init__(self, code, output='built'):
        self.code = code
        self.output = output
    def exec(self, command, timeout, env=None):
        self.last_env = env
        self.last_command = command
        class R:
            exit_code = self.code
            result = self.output
        return R()


class FakeSandbox:
    def __init__(self, fs, process):
        self.fs = fs
        self.process = process


class FakeClient:
    def __init__(self, sandbox):
        self.sandbox = sandbox
        self.deleted = []
    def create(self, params, timeout):
        return self.sandbox
    def delete(self, sandbox, timeout, wait):
        self.deleted.append(True)


PROJECT_FILES = {
    'AndroidManifest.xml': '<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="a.b"><application/></manifest>',
    'res/values/strings.xml': '<?xml version="1.0" encoding="utf-8"?>\n<resources/>\n',
    'java/com/example/hello/MainActivity.java': 'package com.example.hello; public class MainActivity {}',
    'notes.txt': 'ignored',
}


class BuildTests(unittest.TestCase):
    def test_apk_name_comes_from_the_app_label(self):
        files = {
            'AndroidManifest.xml': '<manifest xmlns:android="x" package="com.example.hello"><application android:label="@string/app_name"/></manifest>',
            'res/values/strings.xml': '<resources><string name="app_name">Hello Agent</string></resources>',
        }
        self.assertEqual(ab.suggested_name(files), 'Hello-Agent.apk')
        self.assertEqual(ab.suggested_name({'AndroidManifest.xml': '<manifest xmlns:android="x" package="com.x.hello"><application/></manifest>'}), 'hello.apk')

    def test_dex_is_written_into_the_linked_apk(self):
        # zipalign rewrites $OUT from /tmp/agent-build/app.apk, so the dex has to be
        # added to that file. Writing it to $OUT leaves a code-less APK behind.
        script = ab.build_script()
        self.assertIn("python3 - /tmp/agent-build/app.apk <<'PY'", script)
        self.assertNotIn('python3 - "$OUT" <<\'PY\'', script)

    def test_a_codeless_apk_is_refused(self):
        script = ab.build_script()
        self.assertIn('classes.dex missing from the APK', script)
        self.assertIn('raise SystemExit(88)', script)
        self.assertIn('NEEDS_CODE=true', script)

    def test_signing_keeps_the_code(self):
        script = ab.build_script()
        sign_at = script.index('apksigner')
        dex_at = script.index("classes.dex', compress_type")
        self.assertLess(dex_at, sign_at, 'code must be added before signing')
        self.assertIn('APK SIGNED', script)

    def test_build_output_is_quiet(self):
        script = ab.build_script()
        self.assertIn('javac -nowarn', script)
        self.assertIn('echo "APK READY"', script)
        self.assertNotIn('ls -l "$OUT"', script)

    def test_build_uploads_the_project_files_before_running(self):
        fs = FakeFs(b'PK\x03\x04apk')
        client = FakeClient(FakeSandbox(fs, FakeProcess(0)))
        ab.build_apk(client, lambda **kw: kw, PROJECT_FILES)
        uploaded = [p for p, _ in fs.uploads]
        self.assertIn('/tmp/agent-android/AndroidManifest.xml', uploaded)
        self.assertIn('/tmp/agent-android/res/values/strings.xml', uploaded)
        self.assertIn('/tmp/agent-android/java/com/example/hello/MainActivity.java', uploaded)
        self.assertNotIn('/tmp/agent-android/notes.txt', uploaded)
        commands = [c for c in client.calls if isinstance(c, str)] if hasattr(client, 'calls') else []
        mkdirs = [c for c in fs.uploads if c[0] == '/tmp/build_apk.sh']
        self.assertTrue(mkdirs, 'the build script must be uploaded')

    def test_build_uses_the_android_snapshot_and_sdk_paths(self):
        seen = {}
        class Client(FakeClient):
            def create(self, params, timeout):
                seen.update(params)
                return self.sandbox
        client = Client(FakeSandbox(FakeFs(b'PK'), FakeProcess(0)))
        ab.build_apk(client, lambda **kw: kw, PROJECT_FILES)
        self.assertEqual(seen['snapshot'], ab.SNAPSHOT)
        self.assertTrue(ab.PLATFORM.startswith(ab.SDK_ROOT))
        script = ab.build_script()
        self.assertIn(ab.BUILD_TOOLS, script)

    def test_success_returns_apk_and_deletes_sandbox(self):
        client = FakeClient(FakeSandbox(FakeFs(b'PK\x03\x04rest'), FakeProcess(0)))
        data, output, signed = ab.build_apk(client, lambda **kw: kw, PROJECT_FILES)
        self.assertEqual(data, b'PK\x03\x04rest')
        self.assertTrue(client.deleted)

    def test_failure_surfaces_step_code_and_still_deletes(self):
        client = FakeClient(FakeSandbox(FakeFs(b''), FakeProcess(95, 'error: cannot find symbol')))
        with self.assertRaises(ab.BuildError) as ctx:
            ab.build_apk(client, lambda **kw: kw, PROJECT_FILES)
        self.assertIn('95', str(ctx.exception))
        self.assertTrue(client.deleted)

    def test_non_apk_output_is_refused(self):
        client = FakeClient(FakeSandbox(FakeFs(b'not-a-zip'), FakeProcess(0)))
        with self.assertRaises(ab.BuildError):
            ab.build_apk(client, lambda **kw: kw, PROJECT_FILES)
        self.assertTrue(client.deleted)


if __name__ == '__main__':
    unittest.main()
