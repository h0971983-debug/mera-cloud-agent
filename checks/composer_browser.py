"""Run standalone: python3 tests/test_composer_browser.py (Playwright required)."""
import base64, json, threading
from pathlib import Path
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[1]/'static'
class Handler(SimpleHTTPRequestHandler):
 def __init__(self,*a,**kw):super().__init__(*a,directory=str(root),**kw)
 def log_message(self,*args):pass
http=ThreadingHTTPServer(('127.0.0.1',0),Handler)
threading.Thread(target=http.serve_forever,daemon=True).start()
with sync_playwright() as p:
 browser=p.chromium.launch(headless=True,args=['--no-sandbox'])
 page=browser.new_page(viewport={'width':390,'height':844})
 received=[]
 page.route('**/api/config',lambda route:route.fulfill(json={'authMode':'password','workspaceEnabled':False}))
 def chat(route):
  data=route.request.post_data_json;received.append(data)
  if len(received)==1:route.fulfill(status=400,json={'error':'Sample upload error'})
  else:route.fulfill(json={'reply':'File mili hai.', 'apks':[], 'tools':[]})
 page.route('**/api/chat',chat)
 page.goto('http://127.0.0.1:%d/'%http.server_port)
 page.locator('#password').fill('test-password-not-real')
 content=b'<!doctype html><html><body>' + b'x'*199000 + b'</body></html>'
 page.locator('#file').set_input_files({'name':'stitch.html','mimeType':'text/html','buffer':content})
 assert 'stitch.html' in page.locator('#file-selected').inner_text()
 prompt='APK banao. '+('Testing long prompt. '*35)
 page.locator('#message').fill(prompt)
 page.locator('#send').click()
 page.get_by_text('Message/file nahin bheji ja saki:',exact=False).wait_for()
 assert page.locator('#message').input_value()==prompt.strip()
 assert page.locator('#file-selected').is_visible()
 assert base64.b64decode(received[0]['file']['base64'])==content
 page.locator('#send').click()
 page.get_by_text('File mili hai.').wait_for()
 assert page.locator('#message').input_value()==''
 assert page.locator('#message').evaluate('(e)=>e.clientHeight') < 80
 assert page.locator('#file-selected').is_hidden()
 assert base64.b64decode(received[1]['file']['base64'])==content
 page.evaluate('window.scrollTo(0, document.body.scrollHeight)')
 page.wait_for_timeout(900)
 page.screenshot(path='/home/user/agent-upload-composer-preview.png')
 print('PASS: selected filename, real 199 KB HTML payload, error recovery, clear and shrink after send')
 browser.close()
http.shutdown()
