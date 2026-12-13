"""Static checks only; these do not establish Storage API isolation."""
import re, unittest
from pathlib import Path
SQL=re.sub(r'\s+',' ',(Path(__file__).resolve().parents[1]/'workspace_draft/apk_schema.sql').read_text().lower())
class APKSchemaTests(unittest.TestCase):
 def test_backend_only_mutations(self):
  for f in ('apk_reserve(uuid,uuid,text,bigint)','apk_mark_ready(uuid,uuid)','apk_mark_deleting(uuid,uuid)','apk_release_after_delete(uuid,uuid)'):
   self.assertIn('revoke all on function public.'+f+' from public,anon,authenticated',SQL)
   self.assertIn('grant execute on function public.'+f+' to service_role',SQL)
 def test_user_reads_only_ready_own_metadata(self):
  self.assertIn("using (owner_id=auth.uid() and status='ready')",SQL)
  self.assertIn('foreign key (project_id,owner_id) references public.workspace_projects(id,owner_id) on delete restrict',SQL)
 def test_limits_count_pending_and_deleting(self):
  self.assertIn('total_bytes+p_bytes>500000000',SQL)
  self.assertIn('user_bytes+p_bytes>50000000',SQL)
  self.assertIn('sum(bytes) filter (where owner_id=p_owner)',SQL)
  self.assertIn('pg_advisory_xact_lock(723941,781)',SQL)
