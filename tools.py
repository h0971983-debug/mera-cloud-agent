"""Limited web and document tools. No shell or executable uploads."""
import base64,io,json,os,re,urllib.parse,urllib.request,urllib.error,zipfile

def web_post(endpoint,payload):
 key=os.environ.get('TAVILY_API_KEY','')
 if not key: return {'error':'Web tool ke liye Render mein TAVILY_API_KEY set nahin hai.'}
 req=urllib.request.Request('https://api.tavily.com/'+endpoint,data=json.dumps(payload).encode(),headers={'Content-Type':'application/json','Authorization':'Bearer '+key},method='POST')
 try:
  with urllib.request.urlopen(req,timeout=25) as r: data=json.loads(r.read(1000000))
  if endpoint=='search': return {'sources':[{'title':str(x.get('title',''))[:250],'url':str(x.get('url',''))[:1000],'content':str(x.get('content',''))[:1800]} for x in data.get('results',[])[:5]]}
  results=data.get('results',[])
  return {'sources':[{'url':str(x.get('url',''))[:1000],'content':str(x.get('raw_content',''))[:16000]} for x in results[:1]],'failed':len(data.get('failed_results',[]))}
 except (urllib.error.URLError,TimeoutError,ValueError): return {'error':'Web service se nateeja nahin mila; key, quota ya network check karein.'}
def search(query):
 if not isinstance(query,str) or not 1<=len(query)<=400: return {'error':'Search query ghalat hai.'}
 return web_post('search',{'query':query,'search_depth':'basic','max_results':5,'auto_parameters':False})
def read_page(url,message):
 # Only links actually supplied by the user are allowed; no browsing private URLs or credential-bearing URLs.
 if not isinstance(url,str) or len(url)>1500 or url not in message: return {'error':'Sirf user ke message mein maujood public link khola ja sakta hai.'}
 p=urllib.parse.urlsplit(url)
 if p.scheme not in ('http','https') or not p.hostname or p.username or p.password or p.port not in (None,80,443): return {'error':'Sirf aam public website ka link dein.'}
 if p.hostname.lower() in ('localhost','metadata.google.internal') or re.fullmatch(r'[\d.:a-fA-F]+',p.hostname): return {'error':'Private address allow nahin.'}
 return web_post('extract',{'urls':[url],'extract_depth':'basic'})
def upload_text(filename,data):
 if len(data)>2_000_000:raise ValueError('File 2 MB se bari hai.')
 ext=os.path.splitext(filename.lower())[1]
 if ext in ('.txt','.md','.csv','.html','.htm'):
  text=data.decode('utf-8-sig',errors='replace')
 elif ext=='.pdf':
  from pypdf import PdfReader
  reader=PdfReader(io.BytesIO(data),strict=False)
  if reader.is_encrypted: raise ValueError('Password wali PDF supported nahin.')
  if len(reader.pages)>30:raise ValueError('PDF 30 pages se zyada hai.')
  text='\n'.join((page.extract_text() or '')[:16000] for page in reader.pages)
 elif ext=='.xlsx':
  from openpyxl import load_workbook
  with zipfile.ZipFile(io.BytesIO(data)) as z:
   entries=z.infolist()
   if len(entries)>2000 or sum(i.file_size for i in entries)>20_000_000:raise ValueError('Excel file expand hone par bohat bari hai.')
  wb=load_workbook(io.BytesIO(data),read_only=True,data_only=True,keep_links=False)
  lines=[]
  try:
   for sh in wb.worksheets[:3]:
    lines.append('Sheet: '+sh.title)
    for row in sh.iter_rows(min_row=1,max_row=200,max_col=20,values_only=True): lines.append('\t'.join(str(v)[:300] if v is not None else '' for v in row))
  finally:wb.close()
  text='\n'.join(lines)
 else:raise ValueError('Sirf HTML, HTM, TXT, MD, CSV, text PDF aur XLSX supported hain. Android project ki ZIP ya APK se build abhi supported nahin.')
 return text[:30000],len(text)>30000

def create_file(kind,title,content):
 if kind not in ('txt','pdf','xlsx') or not isinstance(content,str) or not content.strip() or len(content)>20000:raise ValueError('File type ya text ghalat hai.')
 name=re.sub(r'[^A-Za-z0-9_-]+','-',str(title)[:60]).strip('-') or 'report';out=io.BytesIO()
 if kind=='txt':out.write(content.encode('utf-8')); mime='text/plain; charset=utf-8'
 elif kind=='pdf':
  from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer
  from reportlab.lib.styles import getSampleStyleSheet
  from xml.sax.saxutils import escape
  doc=SimpleDocTemplate(out);styles=getSampleStyleSheet();story=[]
  for line in content.splitlines()[:500]:story.extend([Paragraph(escape(line or ' '),styles['BodyText']),Spacer(1,6)])
  doc.build(story);mime='application/pdf'
 else:
  from openpyxl import Workbook
  wb=Workbook();ws=wb.active;ws.title='Report'
  for line in content.splitlines()[:500]:
   # Untrusted cells must not become executable spreadsheet formulas.
   cells=[c[:1000] for c in line.split('\t')[:20]]
   ws.append(["'"+c if c.lstrip().startswith(('=','+','-','@')) else c for c in cells])
  wb.save(out);mime='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
 return {'filename':name+'.'+kind,'mime':mime,'base64':base64.b64encode(out.getvalue()).decode('ascii')}
