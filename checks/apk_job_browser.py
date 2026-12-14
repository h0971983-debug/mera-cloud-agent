"""Mobile browser job-polling check; local mock responses, no real build."""
import json, threading
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[1]/'static'
class H(SimpleHTTPRequestHandler):
 def __init__(self,*a,**kw):super().__init__(*a,directory=str(root),**kw)
 def log_message(self,*a):pass
http=ThreadingHTTPServer(('127.0.0.1',0),H);threading.Thread(target=http.serve_forever,daemon=True).start()
with sync_playwright() as p:
 b=p.chromium.launch(headless=True,args=['--no-sandbox']);page=b.new_page(viewport={'width':390,'height':844});polls=[]
 page.route('**/api/config',lambda r:r.fulfill(json={'authMode':'password','workspaceEnabled':False}))
 page.route('**/api/chat',lambda r:r.fulfill(status=202,json={'job_id':'test-job','state':'running'}))
 def status(r):
  polls.append(1)
  if len(polls)==1:r.abort('failed')
  elif len(polls)==2:r.fulfill(json={'state':'running','result':None})
  else:r.fulfill(json={'state':'done','result':{'reply':'Test APK build complete','apks':[],'files':[],'edits':[]}})
 page.route('**/api/apk-job?*',status)
 page.goto('http://127.0.0.1:%s'%http.server_port);page.locator('#password').fill('test-password-not-real')
 page.locator('#file').set_input_files({'name':'stitch.html','mimeType':'text/html','buffer':b'<!doctype html><html><body>hello</body></html>'})
 page.locator('#message').fill('Is HTML ki APK bana do');page.locator('#send').click()
 page.get_by_text('APK build request mil gayi hai;',exact=False).wait_for();page.screenshot(path='/home/user/apk-job-preview.png')
 page.get_by_text('Test APK build complete').wait_for(timeout=13000)
 assert len(polls)==3 and page.evaluate("sessionStorage.getItem('pendingApkJob')") is None
 print('PASS: 202 job accepted, transient network recovered, progress shown, result displayed')
 b.close()
http.shutdown()
