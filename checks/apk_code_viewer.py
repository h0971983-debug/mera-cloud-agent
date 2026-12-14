"""Offline mock preview: the real Code UI with a previously built HTML APK."""
import threading
from pathlib import Path
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[1]/'static'
class H(SimpleHTTPRequestHandler):
 def __init__(self,*a,**kw):super().__init__(*a,directory=str(root),**kw)
 def log_message(self,*a):pass
http=ThreadingHTTPServer(('127.0.0.1',0),H);threading.Thread(target=http.serve_forever,daemon=True).start()
with sync_playwright() as p:
 b=p.chromium.launch(headless=True,args=['--no-sandbox']);page=b.new_page(viewport={'width':390,'height':844})
 page.route('**/api/config',lambda r:r.fulfill(json={'authMode':'password','workspaceEnabled':True,'apkStorageEnabled':True}))
 page.route('**/api/workspace/apks?*',lambda r:r.fulfill(json={'apks':[{'id':'test','filename':'STITCH-CALCULATOR.apk','bytes':110000}]}))
 page.route('**/api/workspace/apk-source?*',lambda r:r.fulfill(json={'filename':'STITCH-CALCULATOR.apk','source':'// ===== assets/index.html (APK se) =====\n<!DOCTYPE html>\n<html>\n<head><title>Stitch Calculator</title></head>\n<body>\n  <!-- Original HTML -->\n</body>\n</html>','notice':'HTML APK ke andar se mili hai. Purani build ka Java/manifest source save nahin hua tha; woh yahan recover nahin hota.'}))
 page.goto('http://127.0.0.1:%s'%http.server_port);page.locator('#password').fill('test-password-not-real')
 page.evaluate('''async()=>{config={workspaceEnabled:true,apkStorageEnabled:true};session={access_token:'test'};wsProject='test';document.querySelector('#workspace').hidden=false;document.querySelector('#ws-panel').hidden=false;document.querySelector('#ws-apks').hidden=false;document.querySelector('#ws-apks').open=true;await apkLoad()}''')
 page.locator('.code-btn').click();page.get_by_text('HTML APK ke andar se mili hai.',exact=False).wait_for()
 assert 'Original HTML' in page.locator('.apk-body pre').inner_text()
 assert page.get_by_text('Raw (hex)').is_visible()
 page.evaluate('window.scrollTo(0, document.body.scrollHeight)');page.wait_for_timeout(500);page.screenshot(path='/home/user/apk-code-viewer-preview.png')
 print('PASS: existing APK HTML displayed; Raw (hex) remains')
 b.close()
http.shutdown()
