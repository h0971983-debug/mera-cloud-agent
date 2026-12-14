import concurrent.futures, tempfile, unittest, uuid
from pathlib import Path
from workspace_draft.prototype import Workspace, clean_path, MAX_FILES, MAX_PROJECTS, MAX_FILE_BYTES

def uid(): return str(uuid.uuid4())
class WorkspaceTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.path=str(Path(self.tmp.name)/'test.sqlite');self.w=Workspace(self.path);self.addCleanup(self.w.close);self.a=uid();self.b=uid()
 def test_private_projects_files_and_reopen(self):
  p=self.w.create_project(self.a,'My project');self.w.save_file(self.a,p,'src/main.py','print(42)')
  self.assertEqual(self.w.projects(self.b),[])
  with self.assertRaises(PermissionError):self.w.files(self.b,p)
  with self.assertRaises(PermissionError):self.w.save_file(self.b,p,'src/main.py','steal')
  with self.assertRaises(FileNotFoundError):self.w.read_file(self.b,p,'src/main.py')
  second=Workspace(self.path)
  try:self.assertEqual(second.read_file(self.a,p,'src/main.py'),'print(42)')
  finally:second.close()
 def test_paths_cannot_escape(self):
  for p in ('../x','/x','x/../y','x//y','x\\y','./x','','x/','a\x00b'):
   with self.subTest(path=p),self.assertRaises(ValueError):clean_path(p)
  self.assertEqual(clean_path('src/main.py'),'src/main.py')
 def test_size_encoding_and_count(self):
  p=self.w.create_project(self.a,'Test')
  with self.assertRaises(ValueError):self.w.save_file(self.a,p,'x','é'*(MAX_FILE_BYTES//2+1))
  for i in range(MAX_FILES):self.w.save_file(self.a,p,f'f{i}.py','x')
  with self.assertRaises(ValueError):self.w.save_file(self.a,p,'extra','x')
  self.w.save_file(self.a,p,'f0.py','update');self.assertEqual(self.w.read_file(self.a,p,'f0.py'),'update')
 def test_project_limit_is_per_user(self):
  for i in range(MAX_PROJECTS):self.w.create_project(self.a,str(i))
  with self.assertRaises(ValueError):self.w.create_project(self.a,'too many')
  self.w.create_project(self.b,'another')
 def test_concurrent_project_limit(self):
  def create(_):
   w=Workspace(self.path)
   try:
    try:w.create_project(self.a,'concurrent');return True
    except ValueError:return False
   finally:w.close()
  with concurrent.futures.ThreadPoolExecutor(max_workers=10) as ex: results=list(ex.map(create,range(MAX_PROJECTS+10)))
  self.assertEqual(sum(results),MAX_PROJECTS)
 def test_invalid_identifiers_fail(self):
  with self.assertRaises(ValueError):self.w.create_project('forged','project')
  with self.assertRaises(ValueError):self.w.create_project(self.a,'   ')
