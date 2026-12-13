import concurrent.futures,tempfile,unittest,uuid
from pathlib import Path
from workspace_draft.apk_prototype import APKStore
class APKTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.path=str(Path(self.tmp.name)/'binary.sqlite');self.store=APKStore(self.path,per_user=10,shared=15);self.addCleanup(self.store.close);self.a=str(uuid.uuid4());self.b=str(uuid.uuid4())
 def test_private_and_limits(self):
  self.store.put(self.a,'app.apk',b'1234567890')
  with self.assertRaises(FileNotFoundError):self.store.get(self.b,'app.apk')
  with self.assertRaises(ValueError):self.store.put(self.a,'extra.apk',b'x')
  self.store.put(self.b,'b.apk',b'12345')
  with self.assertRaises(ValueError):self.store.put(self.b,'b.apk',b'123456')
  self.assertEqual(self.store.get(self.b,'b.apk'),b'12345')
  self.assertFalse(self.store.delete(self.b,'app.apk'));self.assertTrue(self.store.delete(self.a,'app.apk'))
  self.store.put(self.b,'b.apk',b'123456')
 def test_bad_names(self):
  for name in ('../evil.apk','/evil.apk','x.txt','a..b.apk','a\\b.apk'):
   with self.subTest(name=name),self.assertRaises(ValueError):self.store.put(self.a,name,b'x')
 def test_parallel_global_limit(self):
  owners=[str(uuid.uuid4()) for _ in range(10)]
  def put(owner):
   s=APKStore(self.path,per_user=10,shared=15)
   try:
    try:s.put(owner,'x.apk',b'abcde');return True
    except ValueError:return False
   finally:s.close()
  with concurrent.futures.ThreadPoolExecutor(max_workers=10) as e:r=list(e.map(put,owners))
  self.assertEqual(sum(r),3)
