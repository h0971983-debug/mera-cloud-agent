"""Run a whole saved project inside one disposable, network-blocked sandbox.

Every path and command is built on the server from validated file names:
- relative paths are re-validated segment by segment (no '..', no shell characters)
- the shell command only contains fixed text plus shlex-quoted server-made paths
- the selected editor file is the entry point; the language comes from its suffix
"""
import re, shlex

LIMITS = {'max_files': 24, 'max_total_bytes': 120000, 'max_file_bytes': 32768}
SUFFIXES = {'.py': 'python', '.js': 'javascript', '.cpp': 'cpp', '.cc': 'cpp', '.java': 'java'}
COMPILED = {'python': ('.py',), 'javascript': ('.js',), 'cpp': ('.cpp', '.cc'), 'java': ('.java',)}
ROOT = '/tmp/agent-proj'
OUT = '/tmp/agent-out'


class ProjectError(ValueError):
    pass


def clean_relative(path):
    """Accept only simple relative paths such as src/util.py."""
    if not isinstance(path, str) or not path or len(path) > 160:
        raise ProjectError('File path invalid hai.')
    if '\\' in path or path.startswith('/') or path.endswith('/'):
        raise ProjectError('File path invalid hai.')
    for segment in path.split('/'):
        if segment in ('', '.', '..') or len(segment) > 64:
            raise ProjectError('File path invalid hai.')
        if not all(c.isascii() and (c.isalnum() or c in '_.-') for c in segment):
            raise ProjectError('File path mein sirf letters, numbers, _ . - chalte hain.')
    return path


def entry_language(entry):
    lower = clean_relative(entry).lower()
    for suffix, language in SUFFIXES.items():
        if lower.endswith(suffix):
            return language
    raise ProjectError('Is file ka language support nahin hai (sirf .py, .js, .cpp, .cc, .java).')


IDENT = r'[A-Za-z_$][A-Za-z0-9_$]*'
PUBLIC_CLASS = re.compile(r'\bpublic\s+(?:final\s+|abstract\s+|sealed\s+|static\s+)*(?:class|interface|enum|record)\s+(' + IDENT + r')')
ANY_CLASS = re.compile(r'(?m)^\s*(?:(?:public|final|abstract|sealed|static)\s+)*(?:class|interface|enum|record)\s+(' + IDENT + r')')


def java_public_class(content):
    match = PUBLIC_CLASS.search(content or '')
    return match.group(1) if match else None


def java_first_class(content):
    match = ANY_CLASS.search(content or '')
    return match.group(1) if match else None


def java_layout(entry, files):
    """Map each .java file to the name javac requires, and pick the class to run.

    A public class must live in a file of the same name. Instead of asking the user
    to rename files, the sandbox copy is given the correct name; the stored file is
    never changed. Only safe identifiers are accepted, so no shell text can slip in.
    """
    entry = clean_relative(entry)
    targets = {}
    used = {}
    run_class = None
    for path in sorted(files):
        if not path.lower().endswith('.java'):
            continue
        content = files[path]
        folder = path.rsplit('/', 1)[0] if '/' in path else ''
        public = java_public_class(content)
        if public:
            name = public + '.java'
        else:
            name = path.rsplit('/', 1)[-1]
        target = (folder + '/' + name) if folder else name
        if target in used:
            raise ProjectError('Do files mein ek hi public class "' + name[:-5] + '" hai; naam badlein.')
        used[target] = path
        targets[path] = target
        if path == entry:
            run_class = public or java_first_class(content) or path.rsplit('/', 1)[-1][:-5]
    if entry not in targets:
        raise ProjectError('Entry file .java honi chahiye.')
    if not run_class or not run_class.isidentifier():
        raise ProjectError('Java entry file mein class ka naam nahin mila.')
    return targets, run_class


def plan(language, entry, files):
    """Validate the project and return (uploads, command) without touching a sandbox."""
    entry = clean_relative(entry)
    if not isinstance(files, dict) or not files:
        raise ProjectError('Project mein koi file nahin mili.')
    if len(files) > LIMITS['max_files']:
        raise ProjectError('Ek dafa mein 24 files tak chalti hain.')
    total = 0
    uploads = []
    wanted = COMPILED[language]
    sources = []
    for path in files:
        rel = clean_relative(path)
        content = files[path]
        if not isinstance(content, str):
            raise ProjectError('File ka content sahi nahin hai.')
        size = len(content.encode('utf-8'))
        if size > LIMITS['max_file_bytes']:
            raise ProjectError('Har file 32768 bytes tak honi chahiye.')
        total += size
        if total > LIMITS['max_total_bytes']:
            raise ProjectError('Project 120000 bytes se bara hai; chhota project chunain.')
        uploads.append((rel, content))
        if rel.lower().endswith(wanted):
            sources.append(rel)
    if entry not in files:
        raise ProjectError('Entry file project mein nahin hai.')
    if language == 'java' and files[entry].lstrip().startswith('package '):
        raise ProjectError('Java file mein package declaration abhi support nahin hai; package hata kar try karein.')
    if not sources:
        raise ProjectError('Is language ki koi source file project mein nahin hai.')
    java_targets = None
    java_run_class = None
    if language == 'java':
        java_targets, java_run_class = java_layout(entry, files)
        uploads = [(java_targets[p] if p in java_targets else p, c) for p, c in uploads]
        sources = [java_targets[p] for p in sources if p in java_targets]
        entry_in_sandbox = java_targets[entry]
    else:
        entry_in_sandbox = entry
    uploads.sort()
    quoted = [shlex.quote(ROOT + '/' + p) for p in sources]
    entry_path = shlex.quote(ROOT + '/' + entry_in_sandbox)
    if language == 'python':
        command = 'timeout 20s python3 ' + entry_path
    elif language == 'javascript':
        command = 'command -v node >/dev/null 2>&1 || { echo "Node.js is not installed in this sandbox."; exit 127; }; timeout 20s node ' + entry_path
    elif language == 'cpp':
        command = ('command -v g++ >/dev/null 2>&1 || { echo "C++ compiler g++ is not installed in this sandbox."; exit 127; }; '
                   'timeout 40s g++ -std=c++17 ' + ' '.join(quoted) + ' -o ' + OUT + '/program && timeout 20s ' + OUT + '/program')
    else:
        stem = entry.split('/')[-1][:-len('.java')]
        if not stem.isidentifier():
            raise ProjectError('Java entry file ka naam (class) sahi nahin hai.')
        command = ('command -v javac >/dev/null 2>&1 || { echo "Java compiler is not installed in this sandbox."; exit 127; }; '
                   'timeout 40s javac -d ' + OUT + ' ' + ' '.join(quoted) + ' && timeout 20s java -cp ' + OUT + ' ' + shlex.quote(java_run_class or stem))
    return uploads, command


def run_project(client, params_type, language, entry, files):
    uploads, command = plan(language, entry, files)
    options = {'language': 'python', 'public': False, 'network_block_all': True, 'ttl_minutes': 5,
               'auto_stop_interval': 2, 'auto_delete_interval': 0, 'ephemeral': True,
               'labels': {'purpose': 'agent-project-run'}}
    if language == 'java':
        options['snapshot'] = 'agent-java-17'
    params = params_type(**options)
    sandbox = None
    try:
        sandbox = client.create(params, timeout=60)
        directories = sorted({ROOT + '/' + p.rsplit('/', 1)[0] for p, _ in uploads if '/' in p} | {ROOT})
        sandbox.process.exec('mkdir -p ' + ' '.join(shlex.quote(d) for d in directories), timeout=20)
        for path, content in uploads:
            sandbox.fs.upload_file(content.encode('utf-8'), ROOT + '/' + path, timeout=20)
        result = sandbox.process.exec(command, timeout=70)
        return {'output': str(result.result or '')[:12000], 'exit_code': int(result.exit_code),
                'files': len(uploads)}
    finally:
        if sandbox is not None:
            client.delete(sandbox, timeout=60, wait=True)
