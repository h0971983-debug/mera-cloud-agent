"""Turn a single HTML page (or a short title) into a minimal Android project.

The generated app is a WebView that loads one local asset. It deliberately has no
INTERNET permission, so the page cannot send anything out: what the user sees is
exactly what they pasted.

The wrapper is deliberately boring: no title bar, no forced dark mode, no zoom and
no scrollbars. A page that looks right in Chrome has to look the same here, so the
WebView is told to behave like a plain full-screen browser and nothing more.
"""
import re

PACKAGE = 'com.agent.webapp'
TITLE_LIMIT = 60
HTML_LIMIT = 2_000_000

MANIFEST = '''<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="__PACKAGE__" android:versionCode="__CODE__" android:versionName="__NAME__">
  <uses-sdk android:minSdkVersion="24" android:targetSdkVersion="36"/>
  <application android:label="@string/app_name" android:hasCode="true" android:hardwareAccelerated="true">
    <activity
        android:name=".MainActivity"
        android:exported="true"
        android:theme="@android:style/Theme.DeviceDefault.NoActionBar"
        android:windowSoftInputMode="adjustResize"
        android:configChanges="orientation|screenSize|screenLayout|keyboardHidden|keyboard|smallestScreenSize|uiMode|density">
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
import android.graphics.Color;
import android.os.Build;
import android.os.Bundle;
import android.view.View;
import android.view.ViewGroup;
import android.view.Window;
import android.view.WindowManager;
import android.webkit.WebChromeClient;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;

public class MainActivity extends Activity {
  private static final int BAR_COLOR = 0xFF070A12;
  private WebView view;

  // Old WebViews (before Chrome 108) do not know 100dvh, so a page built on it
  // collapses. This one stylesheet rescues those pages without touching the file.
  private static final String VH_FALLBACK =
      "(function(){try{"
      + "if(window.CSS&&CSS.supports&&CSS.supports('height','100dvh'))return;"
      + "var s=document.createElement('style');"
      + "s.textContent='html,body,.app{height:100vh!important;max-height:100vh!important;}';"
      + "(document.head||document.documentElement).appendChild(s);"
      + "}catch(e){}})();";

  @Override
  protected void onCreate(Bundle state) {
    super.onCreate(state);

    // The page must never slide under the status bar: that hides the app's own header
    // behind the clock. Bars stay outside the page, coloured like the page background.
    Window window = getWindow();
    window.addFlags(WindowManager.LayoutParams.FLAG_DRAWS_SYSTEM_BAR_BACKGROUNDS);
    window.setStatusBarColor(BAR_COLOR);
    window.setNavigationBarColor(BAR_COLOR);
    if (Build.VERSION.SDK_INT >= 30) {
      window.setDecorFitsSystemWindows(true);
      window.setNavigationBarContrastEnforced(false);
    }

    view = new WebView(this);
    view.setLayoutParams(new FrameLayout.LayoutParams(
        ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
    // The page brings its own background; a white WebView would flash on open.
    view.setBackgroundColor(BAR_COLOR);

    WebSettings settings = view.getSettings();
    settings.setJavaScriptEnabled(true);
    settings.setDomStorageEnabled(true);
    // Local pages use localStorage/sessionStorage heavily; allow it for file:// too.
    settings.setDatabaseEnabled(true);
    settings.setAllowFileAccess(true);
    settings.setAllowContentAccess(false);
    settings.setCacheMode(WebSettings.LOAD_NO_CACHE);
    // Do not let the system repaint the page in its own colours: that is what made
    // dark pages turn into washed-out grey. The CSS decides the look.
    if (Build.VERSION.SDK_INT >= 33) {
      settings.setAlgorithmicDarkeningAllowed(false);
    } else {
      settings.setForceDark(WebSettings.FORCE_DARK_OFF);
    }
    // A page with its own zoom/scale must not be double-scaled by the WebView.
    settings.setUseWideViewPort(true);
    settings.setLoadWithOverviewMode(false);
    settings.setSupportZoom(false);
    settings.setBuiltInZoomControls(false);
    settings.setDisplayZoomControls(false);
    settings.setTextZoom(100);
    settings.setJavaScriptCanOpenWindowsAutomatically(false);
    settings.setMediaPlaybackRequiresUserGesture(false);

    // Keep every link inside the app instead of opening a browser, and patch the
    // viewport units once the page is in.
    view.setWebViewClient(new WebViewClient() {
      @Override
      public void onPageFinished(WebView web, String url) {
        web.evaluateJavascript(VH_FALLBACK, null);
      }
    });
    view.setWebChromeClient(new WebChromeClient());
    view.setOverScrollMode(View.OVER_SCROLL_NEVER);
    view.setVerticalScrollBarEnabled(false);
    view.setHorizontalScrollBarEnabled(false);

    FrameLayout root = new FrameLayout(this);
    root.addView(view);
    setContentView(root);

    // Local file only: the app has no INTERNET permission, so nothing can be uploaded.
    view.loadUrl("file:///android_asset/index.html");
  }

  @Override
  public void onBackPressed() {
    if (view != null && view.canGoBack()) {
      view.goBack();
    } else {
      super.onBackPressed();
    }
  }
}
'''

HTML_TEMPLATE = '''<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>__LABEL__</title></head>
<body style="margin:0;font-family:system-ui,sans-serif">
<div style="padding:24px">
<h1 style="margin:0 0 8px">__LABEL__</h1>
<p style="color:#666">Ye app tayyar hai. Isay badalne ke liye chat mein HTML dein.</p>
</div>
</body></html>
'''


class HtmlAppError(ValueError):
    pass


def clean_label(title):
    """A safe app label from whatever the user typed."""
    if not isinstance(title, str):
        raise HtmlAppError('App ka naam text hona chahiye.')
    text = re.sub(r'<[^>]{0,80}>', ' ', title)
    text = re.sub(r'[^\w \u0600-\u06FF/&+.-]', ' ', text)
    text = re.sub(r'\s+', ' ', text).strip(' .-/')
    return (text or 'Meri App')[:TITLE_LIMIT]


def project_from_html(title, html=None, version_code=1, version_name='1.0', with_icon=True):
    """Build the file set for one HTML-to-APK app."""
    label = clean_label(title)
    if html is None or not str(html).strip():
        body = HTML_TEMPLATE.replace('__LABEL__', label)
    else:
        if not isinstance(html, str):
            raise HtmlAppError('HTML text hona chahiye.')
        if len(html.encode('utf-8')) > HTML_LIMIT:
            raise HtmlAppError('HTML 2 MB se bara hai; chhota page dein.')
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
