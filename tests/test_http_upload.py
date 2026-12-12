import base64,io,json,os,threading,unittest,urllib.request
os.environ['GEMINI_API_KEY']='test-placeholder'
os.environ['AGENT_PASSWORD']='test-password-not-real'
import server
from reportlab.pdfgen import canvas
class UploadHTTPTests(unittest.TestCase):
 def test_pdf_to_model_to_http(self):
  buf=io.BytesIO();c=canvas.Canvas(buf);c.drawString(100,700,'My teacher is helpful');c.save()
  old=server.model_call; captured=[]
  def fake(contents):
   captured.append(contents);return {'candidates':[{'content':{'role':'model','parts':[{'text':'Teacher helpful hai.'}]}}]}
  server.model_call=fake
  http=server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler)
  t=threading.Thread(target=http.serve_forever,daemon=True);t.start()
  try:
   data={'message':'Is mein kya hai?','file':{'name':'test.pdf','base64':base64.b64encode(buf.getvalue()).decode()}}
   req=urllib.request.Request('http://127.0.0.1:%s/api/chat'%http.server_port,data=json.dumps(data).encode(),headers={'Content-Type':'application/json','Authorization':'Bearer test-password-not-real'},method='POST')
   with urllib.request.urlopen(req,timeout=10) as response:result=json.load(response)
   self.assertIn('Teacher',result['reply']);self.assertIn('My teacher is helpful',captured[0][0]['parts'][0]['text'])
  finally:http.shutdown();http.server_close();server.model_call=old
if __name__=='__main__':unittest.main()
