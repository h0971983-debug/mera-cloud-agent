"""Static checks only. PostgreSQL integration is required before release."""
from pathlib import Path
import re,unittest
SQL=re.sub(r'\s+',' ',(Path(__file__).resolve().parents[1]/'workspace_draft/schema.sql').read_text().lower())
class WorkspaceSchemaTests(unittest.TestCase):
 def test_ownership_and_write_gating(self):
  self.assertIn('using (owner_id = auth.uid())',SQL)
  self.assertIn('foreign key (project_id, owner_id) references public.workspace_projects(id, owner_id)',SQL)
  self.assertIn('revoke all on public.workspace_projects, public.workspace_files from public, anon, authenticated',SQL)
  self.assertIn('grant select on public.workspace_projects, public.workspace_files to authenticated',SQL)
  self.assertEqual(SQL.count('caller uuid := auth.uid()'),4)
 def test_quota_and_locks(self):
  self.assertEqual(SQL.count('pg_advisory_xact_lock(hashtextextended(caller::text, 74910))'),4)
  self.assertIn('150000000',SQL);self.assertIn('pg_advisory_xact_lock(723941,782)',SQL);self.assertIn('if n >= 20',SQL);self.assertIn('if n >= 30',SQL);self.assertIn('octet_length(p_content) > 32768',SQL)
 def test_revision_conflicts_fail_closed(self):
  self.assertIn("p_expected <> old_revision",SQL);self.assertIn("errcode='23505'",SQL)
 def test_untrusted_users_cannot_execute_anonymous_rpc(self):
  for signature in ('workspace_create_project(text)','workspace_save_file(uuid,text,text,uuid)','workspace_delete_project(uuid)','workspace_delete_file(uuid,text,uuid)'):
   self.assertIn('revoke all on function public.'+signature+' from public, anon, authenticated',SQL)
   self.assertIn('grant execute on function public.'+signature+' to authenticated',SQL)
