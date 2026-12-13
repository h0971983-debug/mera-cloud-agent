"""Ten bounded helpers for small text and data tasks; never execute code."""
import csv,datetime,io,json,urllib.parse
LIMIT=12000
ACTIONS=('count_text','number_lines','deduplicate_lines','sort_lines','find_text','change_case','json_keys','csv_column','date_difference','url_encode')
def run(action,text='',option=''):
 if action not in ACTIONS:return {'error':'Unknown action'}
 if not isinstance(text,str) or not isinstance(option,str):return {'error':'Text aur option text hone chahiye.'}
 if len(text.encode('utf-8'))>LIMIT or len(option.encode('utf-8'))>LIMIT:return {'error':'Text ya option 12000 bytes se bara hai.'}
 if action=='count_text':return {'characters':len(text),'words':len(text.split()),'lines':len(text.splitlines()),'note':'Characters Unicode code points mein gine gaye hain.'}
 if action=='number_lines':
  lines=text.splitlines()
  if len(lines)>400:return {'error':'Maximum 400 lines.'}
  result='\n'.join(f'{i}: {line}' for i,line in enumerate(lines,1))
  return {'result':result[:16000],'truncated':len(result)>16000}
 if action=='deduplicate_lines':
  lines=text.splitlines()
  if len(lines)>400:return {'error':'Maximum 400 lines.'}
  result=list(dict.fromkeys(lines));return {'result':'\n'.join(result),'removed':len(lines)-len(result),'note':'Bilkul same lines compare hoti hain; uppercase alag hai.'}
 if action=='sort_lines':
  lines=text.splitlines()
  if len(lines)>400:return {'error':'Maximum 400 lines.'}
  if option not in ('','asc','desc'):return {'error':'Sort option asc ya desc hona chahiye.'}
  return {'result':'\n'.join(sorted(lines,reverse=option=='desc')),'note':'Unicode ordering; numbers text ki tarah sort hote hain.'}
 if action=='find_text':
  if not option:return {'error':'Search text khali nahin ho sakta.'}
  matches=[i for i,line in enumerate(text.splitlines(),1) if option in line]
  return {'matching_lines':matches[:200],'count':len(matches),'truncated':len(matches)>200,'note':'Case-sensitive; matching lines ki tadaad hai.'}
 if action=='change_case':
  if option=='upper':result=text.upper()
  elif option=='lower':result=text.lower()
  elif option=='title':result=text.title()
  else:return {'error':'Case option upper, lower ya title hona chahiye.'}
  return {'result':result}
 if action=='json_keys':
  try:
   def reject(c):raise ValueError('invalid')
   obj=json.loads(text,parse_constant=reject)
   if not isinstance(obj,dict):return {'error':'Top-level JSON object chahiye.'}
   return {'keys':list(obj.keys())[:200],'count':len(obj),'truncated':len(obj)>200,'note':'Sirf top-level keys.'}
  except (ValueError,RecursionError):return {'error':'JSON valid nahin.'}
 if action=='csv_column':
  if not option:return {'error':'Column header dein.'}
  try:
   rows=list(csv.reader(io.StringIO(text,newline=''),strict=True))
   if not rows or len(rows)>501 or max(map(len,rows))>100:return {'error':'CSV 500 data rows aur 100 columns tak honi chahiye.'}
   if rows[0].count(option)!=1:return {'error':'Column header exactly ek baar hona chahiye.'}
   i=rows[0].index(option);values=[r[i] if i<len(r) else None for r in rows[1:]]
   return {'header':option,'values':values[:100],'row_count':len(values),'truncated':len(values)>100,'note':'Pehli row headers; missing cells null hain.'}
  except csv.Error:return {'error':'CSV invalid hai.'}
 if action=='date_difference':
  try:
   start=datetime.date.fromisoformat(text);end=datetime.date.fromisoformat(option)
   if len(text)!=10 or len(option)!=10:raise ValueError()
   return {'days':(end-start).days,'start':str(start),'end':str(end),'note':'Doosri date minus pehli date; time zones nahin.'}
  except ValueError:return {'error':'Dono dates YYYY-MM-DD format mein dein.'}
 if action=='url_encode':
  if option=='encode':return {'result':urllib.parse.quote(text,safe=''),'note':'UTF-8 percent encoding; encryption nahin.'}
  if option=='decode':
   import re
   if re.search(r'%(?![0-9a-fA-F]{2})',text):return {'error':'Invalid percent encoding.'}
   try:return {'result':urllib.parse.unquote_to_bytes(text).decode('utf-8'),'note':'Plus sign ko space nahin badla gaya.'}
   except UnicodeDecodeError:return {'error':'Decoded bytes valid UTF-8 nahin.'}
  return {'error':'Option encode ya decode chahiye.'}
