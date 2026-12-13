"""Turn a single HTML page (or a short title) into a minimal Android project.

The generated app is a WebView that loads one local asset. It deliberately has no
INTERNET permission, so the page cannot send anything out: what the user sees is
exactly what they pasted.
"""
import re

PACKAGE = 'com.agent.webapp'
TITLE_LIMIT = 60
HTML_LIMIT = 200000

MANIFEST = '''<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="__PACKAGE__" android:versionCode="__CODE__" android:versionName="__NAME__">
  <uses-sdk android:minSdkVersion="24" android:targetSdkVersion="36"/>
  <application android:label="@string/app_name" android:hasCode="true">
    <activity android:name=".MainActivity" android:exported="true" android:configChanges="orientation|screenSize|keyboardHidden">
      <intent-filter>
        <action android:name="android.intent.action.MAIN"/>
        <category android:name="android.intent.category.LAUNCHER"/>
      </intent-filter>
    </activity>
  </application>
</manifest>
'''

STRINGS = '''<?xml version="1.0" encoding="utf-8"?>
<resources><string name="app_name">__LABEL__</string></resources>
'''

ACTIVITY = '''package __PACKAGE__;

import android.app.Activity;
import android.os.Bundle;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

public class MainActivity extends Activity {
  private WebView view;

  @Override
  protected void onCreate(Bundle state) {
    super.onCreate(state);
    view = new WebView(this);
    WebSettings settings = view.getSettings();
    settings.setJavaScriptEnabled(true);
    settings.setDomStorageEnabled(true);
    // Keep every link inside the app instead of opening a browser.
    view.setWebViewClient(new WebViewClient());
    // Local file only: the app has no INTERNET permission, so nothing can be uploaded.
    view.loadUrl("file:///android_asset/index.html");
    setContentView(view);
  }
}
'''

HTML_TEMPLATE = '''<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>__LABEL__</title>
<style>body{font-family:system-ui,sans-serif;margin:0;padding:24px;line-height:1.5}</style>
</head><body>
<h1>__LABEL__</h1>
<p>Ye app ban gayi hai. Apna HTML paste karke dobara build karein.</p>
</body></html>
'''


class HtmlAppError(ValueError):
    pass


def clean_label(title):
    text = re.sub(r'[<>&"\'\\\\]', ' ', str(title or ''))
    text = re.sub(r'\s+', ' ', text).strip()
    if not text:
        text = 'Meri App'
    return text[:TITLE_LIMIT]


def project_from_html(title, html=None, version_code=1, version_name='1.0', with_icon=True):
    """Build the file set for one HTML-to-APK app."""
    label = clean_label(title)
    if html is None or not str(html).strip():
        body = HTML_TEMPLATE.replace('__LABEL__', label)
    else:
        if not isinstance(html, str):
            raise HtmlAppError('HTML text hona chahiye.')
        if len(html.encode('utf-8')) > HTML_LIMIT:
            raise HtmlAppError('HTML 200 KB se bara hai; chhota page dein.')
        body = html
    if '</html>' not in body.lower() and '<html' not in body.lower():
        # A fragment is fine: wrap it so the WebView always has a document.
        body = ('<!doctype html><html><head><meta charset="utf-8">'
                '<meta name="viewport" content="width=device-width,initial-scale=1">'
                '<title>' + label + '</title></head><body>' + body + '</body></html>')
    manifest = (MANIFEST.replace('__PACKAGE__', PACKAGE)
                .replace('__CODE__', str(int(version_code)))
                .replace('__NAME__', str(version_name)[:24]))
    files = {
        'AndroidManifest.xml': manifest,
        'res/values/strings.xml': STRINGS.replace('__LABEL__', label),
        'java/com/agent/webapp/MainActivity.java': ACTIVITY.replace('__PACKAGE__', PACKAGE),
        'assets/index.html': body,
    }
    if with_icon:
        from sandbox_trial import app_icon
        for path, data in app_icon.icon_files(label).items():
            files[path] = data
        files['AndroidManifest.xml'] = files['AndroidManifest.xml'].replace(
            '<application ', '<application android:icon="@mipmap/ic_launcher" ')
    return files
