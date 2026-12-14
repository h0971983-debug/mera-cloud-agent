import unittest
from sandbox_trial import html_app, apk_builder

class LargeHtmlBuildTests(unittest.TestCase):
 def test_600kb_html_is_not_truncated_and_reaches_build_upload(self):
  html='<!doctype html><html><body>'+('x'*600_000)+'</body></html>'
  files=html_app.project_from_html('Stitch Calculator',html)
  uploads,_=apk_builder.plan(files)
  self.assertEqual(dict(uploads)['assets/index.html'],html.encode())
  uploaded={}
  class FS:
   def upload_file(self,data,path,timeout=None):uploaded[path]=bytes(data)
   def download_file(self,path):return b'PK\x03\x04fake-apk'
  class Process:
   def exec(self,*args,**kwargs):return type('Result',(),{'result':'APK ready','exit_code':0})()
  class Sandbox:fs=FS();process=Process()
  class Client:
   def create(self,*a,**kw):return Sandbox()
   def delete(self,*a,**kw):pass
  apk_builder.build_apk(Client(),lambda **kw:kw,files)
  self.assertEqual(uploaded[apk_builder.ROOT+'/assets/index.html'],html.encode())
 def test_limits_are_bounded(self):
  with self.assertRaises(html_app.HtmlAppError):html_app.project_from_html('X','x'*(html_app.HTML_LIMIT+1))
  files=html_app.project_from_html('X','<html></html>')
  files['java/A.java']='x'*(apk_builder.LIMITS['max_file_bytes']+1)
  with self.assertRaises(apk_builder.BuildError):apk_builder.plan(files)
