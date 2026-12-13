"""Bounded static code/data checks. Never imports or executes submitted code."""
import ast,collections,json,re
MAX=12000
MODES=('imports','outline','complexity','risky_calls','duplicate_defs','test_inventory')
def python_analysis(code,mode):
 if mode not in MODES:return {'error':'Unknown Python analysis.'}
 if not isinstance(code,str) or not code.strip() or len(code.encode('utf-8'))>MAX:return {'error':'Python code 1 se 12000 bytes tak dein.'}
 try: tree=ast.parse(code)
 except SyntaxError as e:return {'error':e.msg,'line':e.lineno}
 except (ValueError,RecursionError):return {'error':'Python code parse nahin hua.'}
 nodes=list(ast.walk(tree))
 if len(nodes)>5000:return {'error':'Code analysis limit se zyada complex hai.'}
 defs=[n for n in nodes if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef))]
 if mode=='imports':
  entries=[]
  for n in nodes:
   if isinstance(n,ast.Import):entries.extend({'module':a.name,'line':n.lineno} for a in n.names)
   elif isinstance(n,ast.ImportFrom):entries.append({'module':'.'*n.level+(n.module or ''),'line':n.lineno})
  entries.sort(key=lambda e:e['line']);return {'imports':entries[:200],'truncated':len(entries)>200,'note':'Imports static hain; packages installed honay ki tasdeeq nahin.'}
 if mode=='outline':
  out=[{'name':n.name,'kind':'class' if isinstance(n,ast.ClassDef) else 'function','line':n.lineno} for n in defs];out.sort(key=lambda e:e['line']);return {'definitions':out[:200],'truncated':len(out)>200}
 if mode=='complexity':
  decisions=sum(isinstance(n,(ast.If,ast.For,ast.AsyncFor,ast.While,ast.ExceptHandler,ast.IfExp,ast.Assert,ast.comprehension)) for n in nodes)+sum(max(0,len(n.values)-1) for n in nodes if isinstance(n,ast.BoolOp))
  return {'decision_points':decisions,'function_count':sum(isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) for n in defs),'class_count':sum(isinstance(n,ast.ClassDef) for n in defs),'note':'Rough whole-file branch count; formal cyclomatic complexity ya quality verdict nahin.'}
 if mode=='risky_calls':
  flagged=[]
  for n in nodes:
   if isinstance(n,ast.Call):
    f=n.func;name=f.id if isinstance(f,ast.Name) else (f.value.id+'.'+f.attr if isinstance(f,ast.Attribute) and isinstance(f.value,ast.Name) else '')
    if name in ('eval','exec','os.system','subprocess.run','subprocess.Popen','pickle.loads','pickle.load'):flagged.append({'call':name,'line':n.lineno})
  return {'potentially_sensitive_calls':sorted(flagged,key=lambda x:x['line'])[:100],'note':'Heuristic only: aliases, context and many risks missed; not a security audit.'}
 if mode=='duplicate_defs':
  found=[]
  for scope in [tree]+[n for n in nodes if isinstance(n,(ast.ClassDef,ast.FunctionDef,ast.AsyncFunctionDef))]:
   groups=collections.defaultdict(list)
   for n in scope.body:
    if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)):groups[n.name].append(n.lineno)
   found.extend({'name':k,'lines':v,'scope':getattr(scope,'name','module')} for k,v in groups.items() if len(v)>1)
  return {'duplicates':found[:100],'note':'Same scope definitions only; intentional overloads/conditional definitions possible.'}
 tests=[{'name':n.name,'line':n.lineno} for n in defs if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) and n.name.startswith('test_')];tests.sort(key=lambda e:e['line'])
 return {'tests':tests[:200],'count':len(tests),'truncated':len(tests)>200,'note':'Name-based inventory; tests run nahin hue.'}

def json_structure_diff(before,after):
 if not all(isinstance(x,str) and len(x.encode('utf-8'))<=MAX for x in (before,after)):return {'error':'Dono JSON texts 12000 bytes tak dein.'}
 def reject(c):raise ValueError('invalid constant')
 try:a=json.loads(before,parse_constant=reject);b=json.loads(after,parse_constant=reject)
 except (ValueError,RecursionError):return {'error':'JSON valid nahin.'}
 if not isinstance(a,dict) or not isinstance(b,dict):return {'error':'Dono top-level JSON objects hone chahiye.'}
 added=sorted(b.keys()-a.keys());removed=sorted(a.keys()-b.keys());changed=sorted(k for k in a.keys()&b.keys() if a[k]!=b[k] or type(a[k])!=type(b[k]))
 return {'added':added[:100],'removed':removed[:100],'changed':changed[:100],'truncated':any(len(x)>100 for x in (added,removed,changed)),'note':'Sirf top-level keys; changed mein nested value badalna shamil hai.'}

def traceback_summary(text):
 if not isinstance(text,str) or len(text.encode('utf-8'))>MAX:return {'error':'Traceback 12000 bytes tak dein.'}
 frames=[]
 for line in text.splitlines():
  m=re.match(r'^\s*File "([^"\n]{1,500})", line (\d{1,8})(?:, in (.{1,200}))?\s*$',line)
  if m:frames.append({'file':m.group(1),'line':int(m.group(2)),'function':m.group(3) or ''})
 lines=[l.strip() for l in text.splitlines() if l.strip()];last=lines[-1] if lines else ''
 return {'frames':frames[-30:],'last_line':last[:500],'note':'Python traceback text parse kiya; error cause ki tasdeeq nahin.'}
