"""Server-only quota client. Missing secret or any failure denies the request."""
import json,os,urllib.error,urllib.request,uuid

def reserve(url,user_id,kind):
    secret=os.environ.get('QUOTA_SUPABASE_SECRET_KEY','')
    if kind not in ('chat','sandbox') or not isinstance(url,str) or not url or not secret.startswith('sb_secret_'):
        return False
    try:
        user_id=str(uuid.UUID(user_id))
    except (ValueError,TypeError,AttributeError):
        return False
    req=urllib.request.Request(url.rstrip('/')+'/rest/v1/rpc/reserve_agent_usage',
        data=json.dumps({'p_kind':kind,'p_user_id':user_id}).encode(),method='POST',
        headers={'apikey':secret,'Content-Type':'application/json'})
    try:
        with urllib.request.urlopen(req,timeout=8) as response:
            return json.loads(response.read(1024)) is True
    except (urllib.error.URLError,TimeoutError,ValueError,UnicodeError):
        return False
