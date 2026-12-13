"""LOCAL TEST ONLY: atomic SQLite blob quotas. Not production object storage.

Do not deploy or use for real APKs: Supabase object storage requires separate
reservation, actual-byte verification and recovery of interrupted uploads.
"""
import re,sqlite3,uuid
USER_LIMIT=50_000_000
GLOBAL_LIMIT=500_000_000

def uid(value):
 try:return str(uuid.UUID(value))
 except (ValueError,TypeError,AttributeError):raise ValueError('Invalid owner') from None

def filename(name):
 if not isinstance(name,str) or not re.fullmatch(r'[A-Za-z0-9_-][A-Za-z0-9_.-]{0,115}\.apk',name,re.I) or '..' in name:
  raise ValueError('Invalid APK name')
 return name

class APKStore:
 def __init__(self,db,per_user=USER_LIMIT,shared=GLOBAL_LIMIT):
  self.conn=sqlite3.connect(db,timeout=15,isolation_level=None);self.per_user=per_user;self.shared=shared
  self.conn.execute('CREATE TABLE IF NOT EXISTS apk_files(owner TEXT NOT NULL,name TEXT NOT NULL,body BLOB NOT NULL, PRIMARY KEY(owner,name))')
 def close(self):self.conn.close()
 def put(self,owner,name,body):
  owner,name=uid(owner),filename(name)
  if not isinstance(body,bytes) or not body:raise ValueError('Invalid APK bytes')
  self.conn.execute('BEGIN IMMEDIATE')
  try:
   old=self.conn.execute('SELECT length(body) FROM apk_files WHERE owner=? AND name=?',(owner,name)).fetchone()
   prior=old[0] if old else 0
   user=self.conn.execute('SELECT coalesce(sum(length(body)),0) FROM apk_files WHERE owner=?',(owner,)).fetchone()[0]
   total=self.conn.execute('SELECT coalesce(sum(length(body)),0) FROM apk_files').fetchone()[0]
   if user-prior+len(body)>self.per_user or total-prior+len(body)>self.shared:raise ValueError('Storage limit reached')
   self.conn.execute('INSERT INTO apk_files VALUES(?,?,?) ON CONFLICT(owner,name) DO UPDATE SET body=excluded.body',(owner,name,body));self.conn.commit()
  except BaseException:self.conn.rollback();raise
 def get(self,owner,name):
  row=self.conn.execute('SELECT body FROM apk_files WHERE owner=? AND name=?',(uid(owner),filename(name))).fetchone()
  if row is None:raise FileNotFoundError('APK not found')
  return row[0]
 def delete(self,owner,name):
  cur=self.conn.execute('DELETE FROM apk_files WHERE owner=? AND name=?',(uid(owner),filename(name)))
  return cur.rowcount==1
