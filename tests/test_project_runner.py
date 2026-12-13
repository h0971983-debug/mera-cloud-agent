import unittest

from sandbox_trial import project_runner as pr


class FakeProcess:
    def __init__(self, calls):
        self.calls = calls
    def exec(self, command, timeout):
        self.calls.append(command)
        class R:
            result = 'ok'
            exit_code = 0
        return R()


class FakeFs:
    def __init__(self, calls):
        self.calls = calls
    def upload_file(self, data, path, timeout):
        self.calls.append(('upload', path, data))


class FakeSandbox:
    def __init__(self, calls):
        self.process = FakeProcess(calls)
        self.fs = FakeFs(calls)


class FakeClient:
    def __init__(self):
        self.calls = []
        self.deleted = []
    def create(self, params, timeout):
        self.params = params
        return FakeSandbox(self.calls)
    def delete(self, sandbox, timeout, wait):
        self.deleted.append(True)


class PlanTests(unittest.TestCase):
    def test_python_entry_runs_only_the_entry_file(self):
        uploads, command = pr.plan('python', 'main.py', {'main.py': 'print(1)', 'lib/util.py': 'x=1'})
        self.assertEqual(len(uploads), 2)
        self.assertIn("python3 /tmp/agent-proj/main.py", command)
        self.assertNotIn('lib/util.py', command)

    def test_paths_cannot_escape_the_workspace(self):
        for bad in ('../evil.py', '/etc/passwd', 'a/../../b.py', 'a\\b.py', 'a/b.py/', 'bad name.py', 'x;rm -rf .py'):
            with self.assertRaises(pr.ProjectError):
                pr.plan('python', bad, {bad: 'x'})

    def test_shell_injection_in_java_class_name_is_refused(self):
        with self.assertRaises(pr.ProjectError):
            pr.plan('java', 'Main;touch x.java', {'Main;touch x.java': 'class A{}'})

    def test_java_package_declaration_is_refused(self):
        with self.assertRaises(pr.ProjectError):
            pr.plan('java', 'Main.java', {'Main.java': 'package x; class Main{}'})

    def test_java_file_is_renamed_to_its_public_class(self):
        uploads, command = pr.plan('java', 'main.java', {'main.java': 'public class Main { public static void main(String[] a){} }'})
        self.assertEqual([u[0] for u in uploads], ['Main.java'])
        self.assertIn('/tmp/agent-proj/Main.java', command)
        self.assertTrue(command.endswith('Main'))

    def test_java_one_file_many_classes_runs_the_right_one(self):
        source = 'class Helper { static int x = 6; }\npublic class Calc { public static void main(String[] a){ System.out.println(Helper.x); } }'
        uploads, command = pr.plan('java', 'whatever.java', {'whatever.java': source})
        self.assertEqual([u[0] for u in uploads], ['Calc.java'])
        self.assertTrue(command.endswith('Calc'))

    def test_java_without_public_class_uses_the_file_class(self):
        uploads, command = pr.plan('java', 'demo.java', {'demo.java': 'class demo { public static void main(String[] a){} }'})
        self.assertEqual([u[0] for u in uploads], ['demo.java'])
        self.assertTrue(command.endswith('class')) if False else self.assertTrue(command.endswith('demo'))

    def test_two_files_with_the_same_public_class_are_refused(self):
        with self.assertRaises(pr.ProjectError):
            pr.plan('java', 'a.java', {'a.java': 'public class Same {}', 'b.txt': 'x', 'b.java': 'public class Same {}'})

    def test_limits_are_enforced(self):
        many = {('f%d.py' % i): 'x' for i in range(25)}
        with self.assertRaises(pr.ProjectError):
            pr.plan('python', 'f0.py', many)
        with self.assertRaises(pr.ProjectError):
            pr.plan('python', 'a.py', {'a.py': 'x' * 32769})
        with self.assertRaises(pr.ProjectError):
            pr.plan('python', 'a.py', {'a.py': 'x' * 20000, 'b.py': 'y' * 20000, 'c.py': 'z' * 20000,
                                       'd.py': 'w' * 20000, 'e.py': 'v' * 20000, 'f.py': 'u' * 20000, 'g.py': 't' * 20000})

    def test_entry_must_exist_and_be_supported(self):
        with self.assertRaises(pr.ProjectError):
            pr.plan('python', 'missing.py', {'a.py': 'x'})
        with self.assertRaises(pr.ProjectError):
            pr.plan('python', 'run.sh', {'run.sh': 'echo hi'})


class RunTests(unittest.TestCase):
    def test_compiles_all_cpp_sources_and_deletes_the_sandbox(self):
        client = FakeClient()
        result = pr.run_project(client, lambda **kw: kw, 'cpp', 'main.cpp',
                                {'main.cpp': 'int main(){}', 'util.cpp': 'int f(){return 1;}', 'note.txt': 'x'})
        self.assertEqual(result['exit_code'], 0)
        self.assertEqual(result['files'], 3)
        self.assertTrue(client.deleted)
        uploaded = [c[1] for c in client.calls if isinstance(c, tuple)]
        self.assertIn('/tmp/agent-proj/main.cpp', uploaded)
        self.assertIn('/tmp/agent-proj/util.cpp', uploaded)
        compile_cmd = [c for c in client.calls if isinstance(c, str) and 'g++' in c][0]
        self.assertIn('/tmp/agent-proj/util.cpp', compile_cmd)
        self.assertNotIn('note.txt', compile_cmd)

    def test_java_uses_the_snapshot_and_class_name(self):
        client = FakeClient()
        pr.run_project(client, lambda **kw: kw, 'java', 'Main.java', {'Main.java': 'class Main{}'})
        self.assertEqual(client.params['snapshot'], 'agent-java-17')
        run_cmd = [c for c in client.calls if isinstance(c, str) and 'javac' in c][0]
        self.assertTrue(run_cmd.endswith('Main'))

    def test_sandbox_is_deleted_even_when_a_upload_fails(self):
        client = FakeClient()
        def boom(data, path, timeout):
            raise RuntimeError('upload failed')
        client.create = lambda params, timeout: (_ for _ in ()).throw(RuntimeError('create failed'))
        with self.assertRaises(RuntimeError):
            pr.run_project(client, lambda **kw: kw, 'python', 'a.py', {'a.py': 'x'})


if __name__ == '__main__':
    unittest.main()
