"""DRAFT orchestration: not wired to an HTTP route or real Supabase Storage.

Never infer that a timed-out remote write failed. Pending reservations are
retained and require trusted reconciliation. `user_id` MUST be verified by the
calling server's authentication layer and not taken from the request body.
"""
import os, tempfile, time, uuid
from workspace_draft.apk_prototype import filename, uid, USER_LIMIT

class LimitError(ValueError): pass
class PendingError(RuntimeError): pass

def upload_verified_stream(user_id,project_id,name,stream,length,ledger,objects,temp_dir=None):
    owner,project,name=uid(user_id),uid(project_id),filename(name)
    if not isinstance(length,int) or isinstance(length,bool) or length<1 or length>USER_LIMIT:
        raise LimitError('Invalid APK size')
    # Reject unsafe input before creating cloud state. Limit reads to expected+1;
    # the surrounding HTTP handler MUST separately guard connection/body limits.
    tmp=tempfile.NamedTemporaryFile(mode='w+b',dir=temp_dir,delete=False)
    reservation=None
    try:
        remain=length;deadline=time.monotonic()+180
        while remain:
            if time.monotonic()>deadline:raise TimeoutError('Upload timed out')
            part=stream.read(min(1024*1024,remain))
            if not isinstance(part,bytes) or not part: raise ValueError('Incomplete upload')
            if len(part)>remain: raise ValueError('Oversized upload')
            tmp.write(part);remain-=len(part)
        tmp.flush();tmp.close()
        # Ownership and quotas must be checked again atomically by ledger.
        reservation=ledger.reserve(owner,project,name,length)
        if not reservation:raise LimitError('Quota or project access')
        object_id=uid(reservation)
        stage='upload'
        try:
            # Object names are server-generated UUIDs, never user-provided paths.
            # This method must use create-only semantics and must stream from disk.
            objects.upload_new(object_id,tmp.name,length)
            stage='metadata'
            if objects.verified_size(object_id)!=length:raise RuntimeError('Unverified upload')
            stage='ledger'
            if ledger.mark_ready(owner,object_id) is not True:raise RuntimeError('Unverified state')
        except Exception as exc:
            print('apk_error stage='+stage+' type='+type(exc).__name__,flush=True)
            # Even if a deletion or HEAD now says absent, an upload can finish
            # after a timeout. Do not release until reconciled after quiescence.
            raise PendingError('Upload status needs reconciliation') from exc
        return object_id
    finally:
        if not tmp.closed:tmp.close()
        try:os.unlink(tmp.name)
        except FileNotFoundError:pass

def delete_verified(user_id,object_id,ledger,objects):
    owner,obj=uid(user_id),uid(object_id)
    if ledger.mark_deleting(owner,obj) is not True:raise PermissionError('APK not found')
    try:
        # Caller must ensure no upload for this object is still in flight.
        objects.delete(obj)
        if objects.exists(obj) is not False:raise RuntimeError('Absence unverified')
        if ledger.release_deleted(owner,obj) is not True:raise RuntimeError('Release unverified')
    except Exception as exc:raise PendingError('Deletion needs reconciliation') from exc
