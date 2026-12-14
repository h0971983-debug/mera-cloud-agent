"""LOCAL PROTOTYPE ONLY: SQLite; not connected to the app or cloud storage.

All owner arguments must come from a verified authentication layer when integrated.
Limits here are tentative safety defaults, not a production storage policy.
"""
import re, sqlite3, uuid

MAX_PROJECTS = 20
MAX_FILES = 30
MAX_FILE_BYTES = 32_768


def clean_path(path):
    if not isinstance(path, str) or not 1 <= len(path) <= 160:
        raise ValueError('Invalid path')
    parts = path.split('/')
    if any(not re.fullmatch(r'[A-Za-z0-9_.-]{1,64}', p) or p in ('.', '..') for p in parts):
        raise ValueError('Invalid path')
    return path


def clean_title(title):
    if not isinstance(title, str) or not 1 <= len(title.strip()) <= 80 or any(ord(c) < 32 for c in title):
        raise ValueError('Invalid project title')
    return title.strip()


def clean_uuid(value):
    try:
        return str(uuid.UUID(value))
    except (ValueError, TypeError, AttributeError):
        raise ValueError('Invalid identifier') from None


class Workspace:
    def __init__(self, database):
        self.db = sqlite3.connect(database, timeout=10, isolation_level=None)
        self.db.execute('PRAGMA foreign_keys=ON')
        self.db.executescript('''
        CREATE TABLE IF NOT EXISTS projects (
          id TEXT PRIMARY KEY, owner TEXT NOT NULL, title TEXT NOT NULL,
          UNIQUE (id, owner)
        );
        CREATE TABLE IF NOT EXISTS files (
          project TEXT NOT NULL, owner TEXT NOT NULL, path TEXT NOT NULL, content TEXT NOT NULL,
          PRIMARY KEY (project, path),
          FOREIGN KEY (project, owner) REFERENCES projects (id, owner) ON DELETE CASCADE
        );''')

    def close(self):
        self.db.close()

    def create_project(self, owner, title):
        owner, title = clean_uuid(owner), clean_title(title)
        self.db.execute('BEGIN IMMEDIATE')
        try:
            count = self.db.execute('SELECT COUNT(*) FROM projects WHERE owner=?', (owner,)).fetchone()[0]
            if count >= MAX_PROJECTS:
                raise ValueError('Project limit reached')
            project = str(uuid.uuid4())
            self.db.execute('INSERT INTO projects VALUES (?,?,?)', (project, owner, title))
            self.db.commit()
            return project
        except BaseException:
            self.db.rollback()
            raise

    def projects(self, owner):
        owner = clean_uuid(owner)
        return self.db.execute('SELECT id,title FROM projects WHERE owner=? ORDER BY rowid', (owner,)).fetchall()

    def save_file(self, owner, project, path, content):
        owner, project, path = clean_uuid(owner), clean_uuid(project), clean_path(path)
        if not isinstance(content, str) or '\x00' in content or len(content.encode('utf-8')) > MAX_FILE_BYTES:
            raise ValueError('Invalid file content')
        self.db.execute('BEGIN IMMEDIATE')
        try:
            if not self.db.execute('SELECT 1 FROM projects WHERE id=? AND owner=?', (project,owner)).fetchone():
                raise PermissionError('Project not found')
            exists = self.db.execute('SELECT 1 FROM files WHERE project=? AND owner=? AND path=?', (project,owner,path)).fetchone()
            count = self.db.execute('SELECT COUNT(*) FROM files WHERE project=? AND owner=?', (project,owner)).fetchone()[0]
            if not exists and count >= MAX_FILES:
                raise ValueError('File limit reached')
            self.db.execute('INSERT INTO files (project,owner,path,content) VALUES (?,?,?,?) ON CONFLICT(project,path) DO UPDATE SET content=excluded.content', (project,owner,path,content))
            self.db.commit()
        except BaseException:
            self.db.rollback()
            raise

    def files(self, owner, project):
        owner, project = clean_uuid(owner), clean_uuid(project)
        if not self.db.execute('SELECT 1 FROM projects WHERE id=? AND owner=?', (project,owner)).fetchone():
            raise PermissionError('Project not found')
        return self.db.execute('SELECT path FROM files WHERE owner=? AND project=? ORDER BY path', (owner,project)).fetchall()

    def read_file(self, owner, project, path):
        owner, project, path = clean_uuid(owner), clean_uuid(project), clean_path(path)
        row = self.db.execute('SELECT content FROM files WHERE owner=? AND project=? AND path=?', (owner,project,path)).fetchone()
        if row is None:
            raise FileNotFoundError('File not found')
        return row[0]
