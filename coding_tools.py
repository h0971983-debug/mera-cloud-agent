"""Small bounded, non-executing coding and data utilities."""
import base64,binascii,csv,difflib,io,json,urllib.parse
MAX=12000

def valid(s):
    return isinstance(s,str) and len(s.encode('utf-8'))<=MAX

def compare_text(before,after):
    if not valid(before) or not valid(after):return {'error':'Dono texts 12000 bytes tak hone chahiye.'}
    a,b=before.splitlines(),after.splitlines()
    if len(a)>400 or len(b)>400:return {'error':'Har text 400 lines tak hona chahiye.'}
    diff=list(difflib.unified_diff(a,b,fromfile='pehle',tofile='baad',lineterm='',n=2))
    result='\n'.join(diff)
    return {'same':before==after,'diff':result[:10000],'truncated':len(result)>10000,'note':'Line comparison; exact newline differences may not be shown.'}

def format_json(text):
    if not valid(text) or not text.strip():return {'error':'JSON khali ya 12000 bytes se bara hai.'}
    def reject(s):raise ValueError('Invalid number')
    try:parsed=json.loads(text,parse_constant=reject);result=json.dumps(parsed,ensure_ascii=False,indent=2,allow_nan=False)
    except (ValueError,RecursionError):return {'error':'JSON valid nahin ya bohat gehra hai.'}
    if len(result.encode('utf-8'))>24000:return {'error':'Formatted JSON bohat bara hai.'}
    return {'formatted':result,'note':'Formatting ke dauran duplicate object keys preserve nahin hotin.'}

def csv_summary(text):
    if not valid(text) or not text.strip():return {'error':'CSV khali ya 12000 bytes se bari hai.'}
    try:
        rows=list(csv.reader(io.StringIO(text,newline=''),strict=True))
        if not rows:return {'error':'CSV khali hai.'}
        if len(rows)>501 or max(map(len,rows))>100:return {'error':'CSV 500 data rows aur 100 columns tak hai.'}
        headers=rows[0];data=rows[1:];width=len(headers)
        return {'headers':headers,'data_rows':len(data),'columns':width,'inconsistent_rows':sum(len(r)!=width for r in data),'sample':data[:3], 'note':'Pehli row ko headers samjha gaya hai.'}
    except csv.Error:return {'error':'CSV ka format samajh nahin aaya.'}

def base64_text(text,operation):
    if not valid(text):return {'error':'Text 12000 bytes tak hona chahiye.'}
    if operation=='encode':return {'result':base64.b64encode(text.encode('utf-8')).decode('ascii'),'encoding':'UTF-8'}
    if operation=='decode':
        try:return {'result':base64.b64decode(text,validate=True).decode('utf-8'),'encoding':'UTF-8'}
        except (ValueError,binascii.Error,UnicodeDecodeError):return {'error':'Valid Base64 UTF-8 text nahin hai.'}
    return {'error':'Operation encode ya decode honi chahiye.'}

def inspect_url(url):
    if not isinstance(url,str) or len(url)>2000 or any(ord(c)<32 for c in url):return {'error':'URL invalid ya bohat lamba hai.'}
    try:
        p=urllib.parse.urlsplit(url)
        if p.scheme.lower() not in ('http','https') or not p.hostname or p.username is not None or p.password is not None:return {'error':'Sirf public-format HTTP ya HTTPS URL bina credentials ke dein.'}
        port=p.port
        return {'scheme':p.scheme.lower(),'host':p.hostname,'port':port,'path':p.path or '/', 'has_query':bool(p.query),'has_fragment':bool(p.fragment),'note':'Sirf address ka format dekha gaya; site open, safety ya existence verify nahin hui.'}
    except ValueError:return {'error':'URL ka format invalid hai.'}
