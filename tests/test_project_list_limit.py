import os,unittest
from unittest.mock import patch
os.environ.setdefault('GEMINI_API_KEY','test-placeholder')
os.environ.setdefault('AGENT_PASSWORD','test-password-not-real')
import server
from workspace_draft import client
class ProjectListTests(unittest.TestCase):
 def test_client_requests_all_twenty_projects(self):
  with patch.object(client,'_request',return_value=[]) as req:
   client.projects('url','key','token')
  self.assertIn('limit=20',req.call_args.args[3])
 def test_agent_can_see_sixth_project(self):
  rows=[{'id':str(i),'title':str(i)} for i in range(6)]
  with patch.object(server.workspace_client,'projects',return_value=rows):
   result=server._workspace_projects({'token':'test','project':''},'list',{})
  self.assertEqual(len(result['projects']),6)
