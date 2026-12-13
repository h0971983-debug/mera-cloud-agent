import os, unittest, uuid
from unittest.mock import patch

os.environ.setdefault('GEMINI_API_KEY', 'test-placeholder')
os.environ.setdefault('AGENT_PASSWORD', 'test-password-not-real')
import server

PROJECT = 'a761c5a3-e0b5-4bd1-b8ab-c954997e9685'
OTHER = 'b862d6b4-f1c6-4ce2-9ac0-3a8fa5e4a1de'
OWNER = 'fd774259-f3e2-4446-b403-0c39e2c0b72d'
REV = '3f1b3f0e-2c33-4a5f-9c2e-1a7e5d9b4c11'


def _ws(project=PROJECT):
    return {'token': 'user-token', 'project': project, 'conversation': 'legacy', 'owner_id': OWNER}


def _files(*paths):
    return [{'path': p} for p in paths]


class _Env:
    """Patched workspace client + APK storage, with every call recorded."""

    def __init__(self, files=None, apks=None, projects=None):
        self.files = files if files is not None else _files('counter/app.py', 'counter/main.py', 'notes/other.txt')
        self.apks = apks if apks is not None else [
            {'id': str(uuid.uuid4()), 'filename': 'Counter-App.apk', 'bytes': 20000, 'project': PROJECT},
            {'id': str(uuid.uuid4()), 'filename': 'Other.apk', 'bytes': 5000, 'project': PROJECT},
        ]
        self.projects = projects or [{'id': PROJECT, 'title': 'Counter App'}, {'id': OTHER, 'title': 'Notes'}]
        self.calls = []
        self.deleted_apks = []


def _patch(env, apk_delete=None):
    from contextlib import ExitStack
    stack = ExitStack()
    stack.enter_context(patch.object(server, 'APK_STORAGE_ENABLED', True))
    stack.enter_context(patch.dict(os.environ, {'QUOTA_SUPABASE_SECRET_KEY': 'sb_secret_fake'}))
    stack.enter_context(patch.object(server.apk_ledger, 'Ledger', create=True))
    stack.enter_context(patch.object(server.apk_storage_adapter, 'Storage', create=True))
    stack.enter_context(patch.object(server.workspace_client, 'projects', return_value=env.projects))
    stack.enter_context(patch.object(server.workspace_client, 'files', side_effect=lambda u, k, t, p: env.files))
    stack.enter_context(patch.object(server.workspace_client, 'read_file',
                                     return_value=[{'path': 'x', 'content': 'c', 'revision': REV}]))
    stack.enter_context(patch.object(server.workspace_client, 'delete_file',
                                     side_effect=lambda u, k, t, p, path, rev: env.calls.append(('delete_file', path))))
    stack.enter_context(patch.object(server.workspace_client, 'delete_project',
                                     side_effect=lambda u, k, t, p: env.calls.append(('delete_project', p))))
    stack.enter_context(patch.object(server.apk_ledger, 'list_for_user', return_value=env.apks))
    stack.enter_context(patch.object(server.apk_coordinator, 'delete_verified',
                                     side_effect=apk_delete or (lambda owner, oid, l, o: env.deleted_apks.append(oid))))
    return stack


class PreviewTests(unittest.TestCase):
    def test_preview_deletes_nothing(self):
        env = _Env()
        with _patch(env):
            plan, removed = server._workspace_delete(_ws(), {'keep_pattern': 'counter'})
        self.assertFalse(plan['confirmed'])
        self.assertEqual(removed, [])
        self.assertEqual(env.calls, [])
        self.assertEqual(env.deleted_apks, [])
        self.assertEqual(len(plan['files']), 2)  # only counter/*
        self.assertEqual(len(plan['apks']), 1)   # only Counter-App.apk

    def test_preview_reports_freed_bytes(self):
        env = _Env()
        with _patch(env):
            plan, _ = server._workspace_delete(_ws(), {'keep_pattern': 'counter'})
        self.assertEqual(plan['frees_bytes'], 20000)

    def test_keep_pattern_is_how_a_topic_is_kept(self):
        env = _Env()
        with _patch(env):
            plan, _ = server._workspace_delete(_ws(), {'keep_pattern': 'counter|Counter'})
        self.assertEqual([f['path'] for f in plan['files']], ['counter/app.py', 'counter/main.py'])

    def test_empty_pattern_means_everything_goes(self):
        env = _Env()
        with _patch(env):
            plan, _ = server._workspace_delete(_ws(), {})
        self.assertEqual(len(plan['files']), 3)
        self.assertEqual(len(plan['apks']), 2)

    def test_broken_pattern_is_refused_before_anything_is_listed(self):
        env = _Env()
        with _patch(env) as stack, patch.object(server.workspace_client, 'files') as files:
            with self.assertRaises(ValueError):
                server._workspace_delete(_ws(), {'keep_pattern': '([unclosed'})
        files.assert_not_called()

    def test_nothing_to_delete_is_said_plainly(self):
        env = _Env(files=_files('keep/a.txt'), apks=[])
        with _patch(env):
            plan, _ = server._workspace_delete(_ws(), {'keep_pattern': 'nomatch-xyz'})
        self.assertIn('nahin mila', plan['note'])


class RealDeletionTests(unittest.TestCase):
    def test_confirmed_delete_removes_files_and_apks(self):
        env = _Env()
        with _patch(env):
            plan, removed = server._workspace_delete(_ws(), {'keep_pattern': 'counter', 'confirm': True})
        self.assertTrue(plan['confirmed'])
        self.assertEqual(sorted(removed['files']), ['counter/app.py', 'counter/main.py'])
        self.assertEqual(removed['apks'], ['Counter-App.apk'])
        self.assertEqual(removed['freed_bytes'], 20000)
        self.assertIn('delete_file', [c[0] for c in env.calls])

    def test_apk_deletion_uses_the_verified_coordinator(self):
        env = _Env()
        with _patch(env):
            server._workspace_delete(_ws(), {'keep_pattern': 'counter', 'confirm': True})
        self.assertEqual(env.deleted_apks, [env.apks[0]['id']])

    def test_storage_failure_is_reported_not_claimed(self):
        env = _Env()
        def boom(owner, oid, ledger, objects):
            raise RuntimeError('storage said no')
        with _patch(env, apk_delete=boom):
            plan, removed = server._workspace_delete(_ws(), {'keep_pattern': 'counter', 'confirm': True})
        self.assertEqual(removed['apks'], [])
        self.assertEqual(removed['freed_bytes'], 0)
        self.assertTrue(removed['errors'])

    def test_projects_are_only_deleted_when_asked(self):
        env = _Env()
        with _patch(env):
            server._workspace_delete(_ws(), {'confirm': True})
        self.assertNotIn('delete_project', [c[0] for c in env.calls])

        env2 = _Env()
        with _patch(env2):
            server._workspace_delete(_ws(), {'confirm': True, 'delete_projects': True})
        self.assertIn('delete_project', [c[0] for c in env2.calls])

    def test_signing_key_is_never_deleted_silently(self):
        env = _Env()
        with _patch(env):
            plan, removed = server._workspace_delete(_ws(), {'keep_pattern': 'counter', 'include_key': True, 'confirm': True})
        self.assertTrue(plan['deletes_signing_key'])
        self.assertTrue(any('key' in e for e in removed['errors']))

    def test_unavailable_apk_storage_is_never_silent(self):
        env = _Env()
        with patch.object(server, 'APK_STORAGE_ENABLED', True), \
             patch.dict(os.environ, {'QUOTA_SUPABASE_SECRET_KEY': 'not-a-real-key'}), \
             patch.object(server.apk_ledger, 'Ledger', side_effect=ValueError('Invalid secret')), \
             patch.object(server.apk_storage_adapter, 'Storage', side_effect=ValueError('Invalid secret')):
            with self.assertRaises(ValueError) as caught:
                server._workspace_delete(_ws(), {'confirm': True})
        self.assertIn('APK storage', str(caught.exception))

    def test_files_only_delete_still_works_without_apk_storage(self):
        env = _Env()
        with _patch(env), patch.object(server, '_apk_storage', return_value=(None, None)):
            plan, removed = server._workspace_delete(_ws(), {'keep_pattern': 'counter', 'include_apks': False, 'confirm': True})
        self.assertEqual(sorted(removed['files']), ['counter/app.py', 'counter/main.py'])
        self.assertFalse(plan['apks'])

    def test_owner_id_comes_from_the_session(self):
        env = _Env()
        seen = []
        def record(owner, oid, ledger, objects):
            seen.append(owner)
        with _patch(env, apk_delete=record):
            server._workspace_delete(_ws(), {'keep_pattern': 'counter', 'confirm': True})
        self.assertEqual(seen, [OWNER])

    def test_missing_owner_fails_loudly(self):
        env = _Env()
        workspace = _ws()
        workspace.pop('owner_id')
        with _patch(env):
            plan, removed = server._workspace_delete(workspace, {'keep_pattern': 'counter', 'confirm': True})
        self.assertEqual(removed['apks'], [])
        self.assertTrue(removed['errors'])


class GateTests(unittest.TestCase):
    def test_delete_tool_is_offered_without_an_open_project(self):
        names = server._gate_for_test(_ws(project=''))
        self.assertIn('workspace_delete_files', names)

    def test_delete_tool_without_any_workspace_is_hidden(self):
        self.assertEqual(server._gate_for_test(None), [])


if __name__ == '__main__':
    unittest.main()
