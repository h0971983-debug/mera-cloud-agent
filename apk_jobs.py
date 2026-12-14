"""Bounded, process-local APK jobs. Results must also be saved in durable storage.

A process restart loses this registry; callers must treat missing status as unknown,
not as a failed or cancelled build. Jobs are owned by authenticated user IDs.
"""
import threading,time,uuid

class JobBusy(Exception): pass
class ApkJobs:
 def __init__(self,ttl=3600,max_jobs=50):
  self.ttl=ttl;self.max_jobs=max_jobs;self.lock=threading.Lock();self.jobs={}
 def start(self,owner,run):
  if not isinstance(owner,str) or not owner:raise ValueError('owner required')
  with self.lock:
   now=time.monotonic()
   for key in list(self.jobs):
    j=self.jobs[key]
    if j['state']!='running' and now-j['updated']>self.ttl:del self.jobs[key]
   if any(j['owner']==owner and j['state']=='running' for j in self.jobs.values()):
    raise JobBusy('Aapki pehli APK build abhi chal rahi hai. APK list check karein.')
   if len(self.jobs)>=self.max_jobs:raise JobBusy('Build queue busy hai; baad mein koshish karein.')
   job_id=str(uuid.uuid4())
   self.jobs[job_id]={'owner':owner,'state':'running','updated':now,'result':None}
  def work():
   try:
    result=run()
    if not isinstance(result,dict):raise ValueError('invalid result')
   except Exception as exc:
    print('apk_job_error type='+type(exc).__name__,flush=True)
    result={'reply':'Build ka result nahin mila. APK list check karein; dobara bhejne se pehle logs dekhein.', 'apks':[], 'files':[], 'edits':[], 'tools':['build_apk_from_chat']}
   with self.lock:
    job=self.jobs[job_id];job.update(state='done',result=result,updated=time.monotonic())
   print('apk_job_stage=finished',flush=True)
  try:
   threading.Thread(target=work,daemon=True,name='apk-build').start()
  except Exception:
   with self.lock:self.jobs.pop(job_id,None)
   raise
  return job_id
 def get(self,owner,job_id):
  with self.lock:
   job=self.jobs.get(job_id)
   if not job or job['owner']!=owner:return None
   return {'state':job['state'],'result':job['result']}
