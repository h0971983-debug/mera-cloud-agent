"""Static regression checks only; these do not replace database role/concurrency tests."""
import pathlib,re,unittest
SQL=(pathlib.Path(__file__).resolve().parents[1]/'multiuser_draft/quota-migration.sql').read_text().lower()
class QuotaMigrationSecurityTests(unittest.TestCase):
 def test_rpc_execution_is_server_only(self):
  normalized=re.sub(r'\s+',' ',SQL)
  self.assertIn('revoke all on function public.reserve_agent_usage(text, uuid) from public, anon, authenticated;',normalized)
  self.assertIn('grant execute on function public.reserve_agent_usage(text, uuid) to service_role;',normalized)
  self.assertNotRegex(normalized,r'grant execute on function public\.reserve_agent_usage\(text, uuid\) to (public|anon|authenticated)')
 def test_table_and_limits(self):
  normalized=re.sub(r'\s+',' ',SQL)
  self.assertIn('alter table public.agent_usage_counters enable row level security',normalized)
  self.assertIn('revoke all on table public.agent_usage_counters from public, anon, authenticated',normalized)
  self.assertIn('global_limit := 100; user_limit := 20',normalized)
  self.assertIn('global_limit := 200; user_limit := 40',normalized)
  self.assertGreaterEqual(normalized.count('for update'),2)
