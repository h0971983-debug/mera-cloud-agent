"""Draft Supabase Storage REST adapter. Not deployed; requires integration review.
Uses a fixed private bucket and server key. No signed URLs or user-supplied URLs.
"""
import http.client,json,re,uuid
from urllib.parse import urlsplit

class StorageError(RuntimeError):pass
class Storage:
    def __init__(self,url,secret,connection_factory=http.client.HTTPSConnection):
        parsed=urlsplit(url)
        if parsed.scheme!='https' or not re.fullmatch(r'[a-z0-9-]+\.supabase\.co',parsed.netloc) or parsed.path not in ('','/') or parsed.query or parsed.fragment:
            raise ValueError('Invalid storage host')
        if not isinstance(secret,str) or not secret.startswith('sb_secret_'):raise ValueError('Invalid server credential')
        self._host=parsed.netloc;self._secret=secret;self._factory=connection_factory
    @staticmethod
    def _name(obj):
        try:return str(uuid.UUID(obj))+'.apk'
        except (ValueError,TypeError,AttributeError):raise ValueError('Invalid object') from None
    def _request(self,method,path,body=None,content_type='application/json'):
        conn=self._factory(self._host,timeout=60)
        try:
            # New-style sb_secret_ keys are rejected by Storage unless the same key
            # is also sent as a Bearer token; legacy JWT service keys keep working.
            headers={'apikey':self._secret,'Authorization':'Bearer '+self._secret,'Content-Type':content_type}
            if body is not None:headers['Content-Length']=str(len(body))
            conn.request(method,path,body=body,headers=headers)
            response=conn.getresponse();raw=response.read(65536)
            return response.status,raw
        finally:conn.close()
    def upload_new(self,obj,path,length):
        if not isinstance(length,int) or not 0<length<=50_000_000:raise ValueError('Invalid size')
        name=self._name(obj);conn=self._factory(self._host,timeout=120)
        try:
            conn.putrequest('POST','/storage/v1/object/workspace-apks/'+name)
            for key,val in {'apikey':self._secret,'Authorization':'Bearer '+self._secret,'Content-Type':'application/vnd.android.package-archive','Content-Length':str(length),'x-upsert':'false'}.items():conn.putheader(key,val)
            conn.endheaders();remaining=length
            with open(path,'rb') as src:
                while remaining:
                    chunk=src.read(min(1048576,remaining))
                    if not chunk:raise StorageError('Temporary file truncated')
                    conn.send(chunk);remaining-=len(chunk)
                if src.read(1):raise StorageError('Temporary file changed')
            response=conn.getresponse();response.read(65536)
            if not 200<=response.status<300:raise StorageError('Upload failed or uncertain')
        finally:conn.close()
    def verified_size(self,obj):
        status,data=self._request('GET','/storage/v1/object/info/workspace-apks/'+self._name(obj))
        if self._missing(status,data):raise StorageError('Object not found')
        if status!=200:raise StorageError('Object metadata unavailable')
        try:
            size=json.loads(data)['size']  # /object/info returns system size at the top level, not user metadata
            if type(size) is not int or size<0:raise ValueError()
            return size
        except (ValueError,TypeError,KeyError):raise StorageError('Invalid object metadata') from None
    def delete(self,obj):
        body=json.dumps({'prefixes':[self._name(obj)]}).encode()
        status,_=self._request('DELETE','/storage/v1/object/workspace-apks',body)
        if not 200<=status<300:raise StorageError('Delete failed or uncertain')
    @staticmethod
    def _missing(status,raw):
        # Storage answers a missing object with HTTP 400 whose JSON body carries
        # statusCode 404 and code NoSuchKey, so the HTTP status alone is not enough.
        if status==404:return True
        if status!=400:return False
        try:
            body=json.loads(raw)
            return body.get('statusCode')==404 or body.get('code')=='NoSuchKey'
        except (ValueError,AttributeError,TypeError):return False
    def exists(self,obj):
        status,raw=self._request('GET','/storage/v1/object/info/workspace-apks/'+self._name(obj))
        if status==200:return True
        if self._missing(status,raw):return False
        raise StorageError('Object existence uncertain')
    def open_download(self,obj,expected_size):
        if type(expected_size) is not int or not 0<expected_size<=50_000_000:raise ValueError('Invalid size')
        conn=self._factory(self._host,timeout=120)
        try:
            conn.request('GET','/storage/v1/object/workspace-apks/'+self._name(obj),headers={'apikey':self._secret,'Authorization':'Bearer '+self._secret})
            response=conn.getresponse()
            size=response.getheader('Content-Length')
            if response.status!=200 or size is None or not size.isdecimal() or int(size)!=expected_size:raise StorageError('Download unavailable or size mismatch')
            return conn,response
        except BaseException:
            conn.close();raise

    def download(self,obj,expected_size):
        if type(expected_size) is not int or not 0<expected_size<=50_000_000:raise ValueError('Invalid size')
        # Signing needs the whole file, so it is read once and capped by the caller's size.
        conn=self._factory(self._host,timeout=60)
        try:
            headers={'apikey':self._secret,'Authorization':'Bearer '+self._secret}
            conn.request('GET','/storage/v1/object/workspace-apks/'+self._name(obj),headers=headers)
            response=conn.getresponse()
            data=response.read(expected_size+1)
        finally:
            conn.close()
        if response.status!=200 or len(data)!=expected_size:raise StorageError('Download size mismatch')
        return data
