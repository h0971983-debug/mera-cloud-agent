"""Size-bounded, non-executing text checks for agent use."""
import hashlib,json

def check_json(text):
    if not isinstance(text,str) or not text.strip():return {'ok':False,'error':'JSON khali hai.'}
    if len(text.encode('utf-8'))>12000:return {'ok':False,'error':'JSON 12000 bytes se bara hai.'}
    try:
        def reject_nonstandard(value):raise ValueError('JSON mein NaN aur Infinity valid nahin hain.')
        data=json.loads(text,parse_constant=reject_nonstandard)
    except json.JSONDecodeError as e:return {'ok':False,'error':e.msg,'line':e.lineno,'column':e.colno}
    except (ValueError,RecursionError):return {'ok':False,'error':'JSON standard ke mutabiq nahin ya bohat gehra hai.'}
    kind=('null' if data is None else 'boolean' if isinstance(data,bool) else 'object' if isinstance(data,dict) else 'array' if isinstance(data,list) else 'string' if isinstance(data,str) else 'number')
    return {'ok':True,'type':kind,'message':'JSON syntax valid hai; data ki sachai ya application schema check nahin hua.'}

def text_sha256(text):
    if not isinstance(text,str):return {'error':'Text hona zaroori hai.'}
    raw=text.encode('utf-8')
    if len(raw)>12000:return {'error':'Text 12000 bytes se bara hai.'}
    return {'algorithm':'SHA-256','encoding':'UTF-8','sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw),'note':'Exact text aur whitespace ka hash hai; original file bytes ka nahin.'}
