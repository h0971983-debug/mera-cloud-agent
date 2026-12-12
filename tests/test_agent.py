import os,unittest
os.environ['GEMINI_API_KEY']='test-placeholder'
os.environ['AGENT_PASSWORD']='test-password-not-real'
import server
class CalculatorTests(unittest.TestCase):
 def test_math(self): self.assertEqual(server.calculate('(1250 * 34) / 2'),21250)
 def test_rejects_code(self):
  with self.assertRaises(ValueError): server.calculate('__import__("os").getcwd()')
 def test_rejects_power(self):
  with self.assertRaises(ValueError): server.calculate('9**999')
 def test_zero(self):
  with self.assertRaises(ZeroDivisionError): server.calculate('1/0')
if __name__=='__main__':unittest.main()
