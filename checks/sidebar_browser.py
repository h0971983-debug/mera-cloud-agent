"""Mocked mobile sidebar and scroll regression; no external service or build."""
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
 page.route('**/api/config',lambda r:r.fulfill(json={'authMode':'password','workspaceEnabled':True}))
 page.route('**/api/conversations',lambda r:r.fulfill(json={'conversations':[{'id':'legacy','updated':'2026-01-01'}]}))
 page.route('**/api/history?*',lambda r:r.fulfill(json={'messages':[{'role':'user','content':'Stitch calculator ki range settings theek karo'}]}))
 page.route('**/api/workspace/projects',lambda r:r.fulfill(json={'projects':[{'id':'p','title':'Stitch Calculator'}]}))
 page.route('**/api/workspace/files?*',lambda r:r.fulfill(json={'files':[]}))
 page.goto('http://127.0.0.1:%d/'%http.server_port)
 page.evaluate("session={access_token:'test'};document.querySelector('#password').value='test';document.querySelector('#workspace').hidden=false;document.querySelector('#chat-controls').hidden=false")
 page.evaluate('refreshChatList()');page.locator('#sidebar-toggle').click();page.locator('.chat-item').get_by_text('Stitch calculator ki range settings theek karo').wait_for()
 page.locator('#ws-toggle').click();page.locator('#ws-project').wait_for();page.wait_for_timeout(300)
 assert page.locator('#ws-create-project').is_visible() and page.locator('#ws-delete-file').is_visible()
 page.screenshot(path='/home/user/agent-sidebar-preview.png')
 page.locator('#sidebar-close').click()
 page.evaluate("for(let i=0;i<24;i++)add('Message '+i+' '+('content '.repeat(40)),'user');scrollBottom()")
 page.evaluate('window.scrollTo(0,200)');page.wait_for_timeout(250);pos=page.evaluate('window.scrollY')
 page.evaluate("add('Agent ka naya jawab','agent')");page.wait_for_timeout(200)
 assert abs(page.evaluate('window.scrollY')-pos)<10
 assert page.locator('#scroll-bottom').is_visible();page.locator('#scroll-bottom').click();page.wait_for_timeout(1000)
 assert page.evaluate('nearBottom()')
 print('PASS: sidebar workspace icons, topic excerpt, no forced scrolling, jump to bottom')
 b.close()
http.shutdown()
