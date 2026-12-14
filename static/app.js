const $=s=>document.querySelector(s),pw=$('#password'),form=$('#chat'),msgs=$('#messages'),send=$('#send');let client=null,session=null,config=null,conversation=localStorage.getItem('agentConversation')||'legacy',chatBusy=false;

const bottomButton=$('#scroll-bottom');
function nearBottom(){return document.documentElement.scrollHeight-(window.scrollY+window.innerHeight)<140}
function scrollBottom(){window.scrollTo({top:document.documentElement.scrollHeight,behavior:'auto'})}
function updateScrollButton(){bottomButton.hidden=nearBottom()}
window.addEventListener('scroll',updateScrollButton,{passive:true});
bottomButton.onclick=()=>{window.scrollTo({top:document.documentElement.scrollHeight,behavior:'smooth'})};
function sidebar(open){$('#sidebar').hidden=!open;$('#sidebar-backdrop').hidden=!open;$('#sidebar-toggle').setAttribute('aria-expanded',String(open))}
$('#sidebar-toggle').onclick=()=>sidebar($('#sidebar').hidden);$('#sidebar-close').onclick=()=>sidebar(false);$('#sidebar-backdrop').onclick=()=>sidebar(false);
$('#project-icons').append($('#ws-create-project'),$('#ws-delete-project'));$('#file-icons').append($('#ws-create-file'),$('#ws-delete-file'));

pw.value=sessionStorage.getItem('access')||'';$('#forget').onclick=()=>{pw.value='';sessionStorage.removeItem('access')};
function add(text,cls){let d=document.createElement('div');d.className='bubble '+cls;
 if(cls==='agent'&&/```/.test(text)){renderRich(d,text)}else{d.textContent=text}
 let follow=nearBottom();msgs.append(d);if(follow)scrollBottom();updateScrollButton();return d}
// Fenced blocks get a proper code card; plain text keeps its line breaks.
function renderRich(box,text){
 let parts=text.split(/```/);
 parts.forEach((part,i)=>{
  if(i%2===0){if(!part.trim())return;let p=document.createElement('div');p.className='prose';p.textContent=part.trim();box.append(p);return}
  let lines=part.replace(/^\n/,'').split('\n');let lang='',head='';
  let m=lines[0].match(/^([a-z0-9+#]+)$/i);if(m){lang=m[1].toLowerCase();lines.shift()}
  let code=lines.join('\n').replace(/\s+$/,'');
  if(!code)return;
  let card=document.createElement('div');card.className='code';
  let bar=document.createElement('div');bar.className='code-bar';
  let name=document.createElement('span');name.textContent=lang||'code';
  let copy=document.createElement('button');copy.type='button';copy.className='ghost small';copy.textContent='Copy';
  copy.onclick=async()=>{try{await navigator.clipboard.writeText(code);copy.textContent='Copied';setTimeout(()=>copy.textContent='Copy',1200)}catch(e){copy.textContent='Copy fail'}};
  bar.append(name,copy);
  let pre=document.createElement('pre');pre.textContent=code;
  card.append(bar,pre);box.append(card);
 });
}
function offerPythonRun(bubble,text){let blocks=[...text.matchAll(/```(python|javascript|js|cpp|c\+\+|java)[ \t]*\n([\s\S]*?)```/gi)];for(let block of blocks.slice(0,3)){let lang=block[1].toLowerCase();lang=lang==='js'?'javascript':lang==='c++'?'cpp':lang;let code=block[2];if(!code.trim())continue;let btn=document.createElement('button');btn.type='button';btn.textContent='Yeh '+({'python':'Python','javascript':'JavaScript','cpp':'C++','java':'Java'}[lang])+' code chalayein';btn.onclick=async()=>{if(!session){add('Pehle Google se login karein.','error');return}if(!confirm('Is code ko alag sandbox mein chalaya jaye? Free credit istemal ho sakta hai.'))return;btn.disabled=true;try{let token=await currentToken();let r=await fetch('/api/code-run',{method:'POST',headers:{Authorization:'Bearer '+token,'Content-Type':'application/json'},body:JSON.stringify({language:lang,code})});let j=await r.json();if(!r.ok)throw Error(j.error||'Code nahin chala');add('Result (exit '+j.result.exit_code+'):\n'+(j.result.output||'(koi output nahin)')+'\nSandbox delete ho gaya.','agent')}catch(e){add(e.message,'error')}finally{btn.disabled=false}};bubble.append(document.createElement('br'),btn)}}
function base64(f){return new Promise((resolve,reject)=>{let r=new FileReader();r.onload=()=>resolve(r.result.split(',')[1]);r.onerror=reject;r.readAsDataURL(f)})}
async function currentToken(){if(client){let {data,error}=await client.auth.getSession();if(error)throw Error('Google session check nahin hui.');session=data.session;if(session)return session.access_token}return pw.value}
async function refreshChatList(){if(!session)return;try{let token=await currentToken(),r=await fetch('/api/conversations',{headers:{Authorization:'Bearer '+token}});if(!r.ok)throw Error();let j=await r.json(),list=$('#chat-list'),items=$('#chat-items');list.replaceChildren();items.replaceChildren();let chats=j.conversations||[];if(!chats.some(c=>c.id===conversation))chats.unshift({id:conversation,updated:null});for(let c of chats){let o=document.createElement('option'),b=document.createElement('button');o.value=c.id;o.textContent='Nayi chat';list.append(o);b.type='button';b.dataset.conversation=c.id;b.className='chat-item'+(c.id===conversation?' active':'');b.textContent='Nayi chat';b.onclick=()=>{if(chatBusy)return;list.value=c.id;list.dispatchEvent(new Event('change'));sidebar(false)};items.append(b);if(c.updated){fetch('/api/history?conversation='+encodeURIComponent(c.id),{headers:{Authorization:'Bearer '+token}}).then(r=>r.ok?r.json():null).then(data=>{let text=(data?.messages||[]).find(m=>m.role==='user')?.content||'';text=text.replace(/```[\s\S]*?```/g,' ').replace(/\s+/g,' ').trim();let title=text?text.slice(0,55)+(text.length>55?'…':''):'Chat';o.textContent=title;b.textContent=title;b.title=title}).catch(()=>{b.textContent='Chat';o.textContent='Chat'})}}list.value=conversation}catch(e){add('Chats ki list nahin mili.','error')}}
async function showHistory(){let token=await currentToken();if(!session||!token)return;try{let r=await fetch('/api/history?conversation='+encodeURIComponent(conversation),{headers:{Authorization:'Bearer '+token}});if(!r.ok){add('Saved history nahin mili ya is account ko ijazat nahin.','error');return}let data=await r.json();for(let m of data.messages||[])add(m.content,m.role==='user'?'user':'agent')}catch(e){add('Saved history load nahin hui.','error')}}
$('#new-chat').onclick=async()=>{if(chatBusy||!session)return;conversation=crypto.randomUUID();localStorage.setItem('agentConversation',conversation);msgs.replaceChildren();await refreshChatList();sidebar(false)};
$('#chat-list').onchange=async e=>{if(chatBusy||!session)return;conversation=e.target.value;document.querySelectorAll('.chat-item').forEach(b=>b.classList.toggle('active',b.dataset.conversation===conversation));localStorage.setItem('agentConversation',conversation);msgs.replaceChildren();await showHistory()};

// Workspace is intentionally separate from chat and never sends files to the model.
let wsProject='',wsFile='',wsSaved='',wsRevision=null,wsDirty=false,wsWorking=false,wsFiles=[];
function wsStatus(text){$('#ws-status').textContent=text}
function wsCanLeave(){return !wsDirty||confirm('File mein unsaved changes hain. Unhein chhorna chahte hain?')}
async function wsRequest(path,body){let token=await currentToken();if(!session||!token)throw Error('Google login zaroori hai.');let opts={headers:{Authorization:'Bearer '+token}};if(body!==undefined){opts.method='POST';opts.headers['Content-Type']='application/json';opts.body=JSON.stringify(body)}let r=await fetch(path,opts),data=await r.json();if(!r.ok)throw Error((data.error||'Workspace mein masla hai.')+(data.detail?('\n\n'+String(data.detail).slice(0,1200)):''));return data}
function wsOptions(el,items,value,label){el.replaceChildren();if(!items.length){let o=document.createElement('option');o.value='';o.textContent=label;el.append(o)}for(let item of items){let o=document.createElement('option');o.value=item.id;o.textContent=item.label;el.append(o)}el.value=value}
async function wsLoadProjects(){let data=await wsRequest('/api/workspace/projects');let items=(data.projects||[]).map(p=>({id:p.id,label:p.title}));if(!items.some(p=>p.id===wsProject))wsProject=items[0]?.id||'';wsOptions($('#ws-project'),items,wsProject,'Koi project nahin');await wsLoadFiles();await apkLoad()}
async function wsLoadFiles(){wsFile='';wsSaved='';wsRevision=null;wsDirty=false;wsFiles=[];$('#ws-editor').value='';if(wsProject){let data=await wsRequest('/api/workspace/files?project='+encodeURIComponent(wsProject));wsFiles=data.files||[]}wsOptions($('#ws-file'),wsFiles.map(f=>({id:f.path,label:f.path})),wsFile,'Koi file nahin');if(wsFiles.length){wsFile=wsFiles[0].path;$('#ws-file').value=wsFile;await wsOpenFile()}else{$('#ws-editor').disabled=true;$('#ws-save').disabled=true}}
async function wsOpenFile(){let data=await wsRequest('/api/workspace/file?project='+encodeURIComponent(wsProject)+'&path='+encodeURIComponent(wsFile));if(!data.files||data.files.length!==1)throw Error('File nahin mili.');wsSaved=data.files[0].content;wsRevision=data.files[0].revision;$('#ws-editor').value=wsSaved;wsDirty=false;$('#ws-editor').disabled=false;$('#ws-save').disabled=false}
async function wsRun(fn){if(wsWorking)return;wsWorking=true;try{await fn()}catch(e){wsStatus(e.message)}finally{wsWorking=false}}
$('#ws-toggle').onclick=()=>wsRun(async()=>{if(!$('#ws-panel').hidden){if(!wsCanLeave())return;$('#ws-panel').hidden=true;$('#ws-toggle').setAttribute('aria-expanded','false');return}$('#ws-panel').hidden=false;$('#ws-toggle').setAttribute('aria-expanded','true');wsStatus('Load ho raha hai…');await wsLoadProjects();wsStatus('')});
$('#ws-project').onchange=e=>wsRun(async()=>{let next=e.target.value;if(!wsCanLeave()){e.target.value=wsProject;return}wsProject=next;await wsLoadFiles();await apkLoad();wsStatus('')});
$('#ws-file').onchange=e=>wsRun(async()=>{let next=e.target.value;if(!wsCanLeave()){e.target.value=wsFile;return}wsFile=next;await wsOpenFile();wsStatus('')});
$('#ws-editor').oninput=()=>{wsDirty=$('#ws-editor').value!==wsSaved;wsStatus(wsDirty?'Save nahin hua.':'')};
$('#ws-create-project').onclick=()=>wsRun(async()=>{if(!wsCanLeave())return;let title=prompt('Naye project ka naam:');if(title===null)return;let data=await wsRequest('/api/workspace/projects',{title});wsProject=data.id;await wsLoadProjects();wsStatus('Project ban gaya.')});
$('#ws-create-file').onclick=()=>wsRun(async()=>{if(!wsProject)throw Error('Pehle project banayen.');if(!wsCanLeave())return;let path=prompt('Nayi file ka naam, jaise src/main.py:');if(path===null)return;if(wsFiles.some(f=>f.path===path))throw Error('Is naam ki file pehle se hai.');await wsRequest('/api/workspace/files',{project:wsProject,path,content:'',expected:null});await wsLoadFiles();wsFile=path;$('#ws-file').value=path;await wsOpenFile();wsStatus('File ban gayi.')});
$('#ws-save').onclick=()=>wsRun(async()=>{if(!wsFile)return;let content=$('#ws-editor').value;let saved=await wsRequest('/api/workspace/files',{project:wsProject,path:wsFile,content,expected:wsRevision});if(!saved.revision)throw Error('Save ki tasdeeq nahin hui; file dobara kholen.');wsRevision=saved.revision;wsSaved=content;wsDirty=$('#ws-editor').value!==wsSaved;wsStatus(wsDirty?'Save hua; nayi tabdeeli save nahin hui.':'Save ho gaya.')});
$('#ws-sign-create').onclick=()=>wsRun(async()=>{if(!wsProject)throw Error('Pehle project chunain.');let p1=$('#ws-sign-pass').value,p2=$('#ws-sign-pass2').value;if(p1.length<12||p1!==p2)throw Error('Password kam az kam 12 characters ka ho aur dono barabar hon.');if(!confirm('Signing key sirf ek dafa banti hai. Iska password kahin mehfooz likh lein — gum ho gaya to us key se sign kiya hua app update nahin ho sakega.'))return;let r=await wsRequest('/api/workspace/signing-key',{project:wsProject,password:p1,confirm:p2});$('#ws-sign-pass').value='';$('#ws-sign-pass2').value='';$('#ws-sign-status').textContent='Key ban gayi. SHA-256: '+r.fingerprint;wsStatus('Signing key set ho gayi. Ab APK signed banegi.')});
$('#ws-apk-check').onclick=()=>wsRun(async()=>{let box=$('#ws-run-result');box.hidden=false;box.textContent='Setup check chal raha hai…';let r=await wsRequest('/api/workspace/apk-check',{});let p=r.report||{};box.textContent='Snapshot: '+p.snapshot+'\nSandbox bana: '+(p.sandbox?'haan':'nahin')+'\naapt2 (build tools): '+(p.aapt2?'OK':'NAHIN')+'\njavac (JDK): '+(p.java?'OK':'NAHIN')+'\n\n'+((p.details||'').slice(0,800));wsStatus(r.ok?'Setup bilkul theek hai.':'Setup mein masla hai — upar dekhein.')});
$('#ws-build-apk').onclick=()=>wsRun(async()=>{if(!wsProject)throw Error('Pehle project chunain.');if(wsDirty&&!confirm('Is file mein unsaved tabdeeli hai; woh build mein nahin jayegi. Jari rakhein?'))return;let box=$('#ws-run-result');box.hidden=false;box.textContent='Android APK ban rahi hai… (30-60 second)';let r;try{r=await wsRequest('/api/workspace/build-apk',{project:wsProject})}catch(e){box.textContent='APK nahin bani.\n\nWajah: '+e.message;throw e}box.textContent='APK ban gayi: '+(r.name||'app.apk')+' · '+(r.bytes/1024).toFixed(1)+' KB\n'+(r.signing==='signed'?'Signed hai — phone par install ho jayegi.':'Unsigned hai ('+r.signing+') — signing key banayein taake install ho sake.')+'\nAPK files list mein Download button se lein.';await apkLoad();wsStatus('APK ban kar save ho gayi.')});
$('#ws-run-project').onclick=()=>wsRun(async()=>{if(!wsProject||!wsFile)throw Error('Pehle project aur entry file chunain.');if(wsDirty)throw Error('Pehle apni tabdeeli save karein, phir chalao.');let box=$('#ws-run-result');box.hidden=false;box.textContent='Project sandbox mein ja raha hai…';let r=await wsRequest('/api/workspace/run',{project:wsProject,path:wsFile,scope:'project'});let out=(r.result&&r.result.output)||'';let code=r.result&&r.result.exit_code;let n=(r.result&&r.result.files)||0;box.textContent='[poora project · '+n+' files · '+r.language+' · exit '+code+']\n'+out+(r.deleted?'\n\nSandbox delete ho gaya.':'');wsStatus('Project chal gaya.')});
$('#ws-run').onclick=()=>wsRun(async()=>{if(!wsProject||!wsFile)throw Error('Pehle project aur file chunain.');if(wsDirty)throw Error('Pehle apni tabdeeli save karein, phir chalao.');let box=$('#ws-run-result');box.hidden=false;box.textContent='Sandbox ban raha hai…';let r=await wsRequest('/api/workspace/run',{project:wsProject,path:wsFile});let out=(r.result&&r.result.output)||'';let code=r.result&&r.result.exit_code;box.textContent='['+r.language+' · exit '+code+']\n'+out+(r.deleted?'\n\nSandbox delete ho gaya.':'');wsStatus('File chal gayi.')});
$('#ws-history').onclick=()=>wsRun(async()=>{if(!wsFile)throw Error('Pehle file chunain.');let box=$('#ws-history-list');box.replaceChildren();let data=await wsRequest('/api/workspace/history?project='+encodeURIComponent(wsProject)+'&path='+encodeURIComponent(wsFile));let rows=(data.history||[]).slice(0,10);if(!rows.length){box.hidden=false;box.textContent='Koi purana version mojood nahin.';return}for(let h of rows){let row=document.createElement('div'),label=document.createElement('span'),back=document.createElement('button');row.className='apk-row';label.textContent=new Date(h.saved_at).toLocaleString()+' · '+h.bytes+' bytes';back.type='button';back.textContent='Wapas lao';back.onclick=()=>wsRun(async()=>{if(!confirm('File ko is purane version par wapas le aayein?'))return;let r=await wsRequest('/api/workspace/restore',{project:wsProject,path:wsFile,expected:wsRevision,restore:h.revision});if(!r.revision)throw Error('Restore ki tasdeeq nahin hui; file dobara kholen.');await wsOpenFile();box.hidden=true;box.replaceChildren();wsStatus('Purana version wapas aa gaya.')});row.append(label,back);box.append(row)}box.hidden=false});
$('#ws-delete-file').onclick=()=>wsRun(async()=>{if(!wsFile)throw Error('Pehle file chunain.');if(!wsCanLeave())return;if(!confirm('File aur uska sara matn hamesha ke liye delete karein?'))return;await wsRequest('/api/workspace/delete-file',{project:wsProject,path:wsFile,expected:wsRevision});await wsLoadFiles();wsStatus('File delete ho gayi.')});
$('#ws-delete-project').onclick=()=>wsRun(async()=>{if(!wsProject)throw Error('Pehle project chunain.');if(!wsCanLeave())return;if(!confirm('Is project ki SAARI files hamesha ke liye delete ho jayengi. Kya aap sure hain?'))return;await wsRequest('/api/workspace/delete-project',{project:wsProject});wsProject='';await wsLoadProjects();wsStatus('Project aur files delete ho gaye.')});
function apkStatus(text){$('#ws-apk-status').textContent=text}
// Two views of one APK: the code that was written, and the real bytes inside it.
async function apkOpenPanel(panel,file){
 let token=await currentToken();
 let head=document.createElement('div');head.className='apk-tabs';
 let tabCode=document.createElement('button'),tabRaw=document.createElement('button');
 tabCode.type=tabRaw.type='button';tabCode.className='ghost small';tabRaw.className='ghost small';
 tabCode.textContent='Code';tabRaw.textContent='Raw (hex)';head.append(tabCode,tabRaw);
 let body=document.createElement('div');body.className='apk-body';
 panel.replaceChildren(head,body);panel.dataset.loaded='1';

 async function showCode(){
  tabCode.classList.add('on');tabRaw.classList.remove('on');
  body.textContent='Code load ho raha hai…';
  let r=await fetch('/api/workspace/apk-source?id='+encodeURIComponent(file.id),{headers:{Authorization:'Bearer '+token}});
  let j=await r.json();
  if(!r.ok){body.textContent=j.error||'Code nahin mila.';return}
  let bar=document.createElement('div');bar.className='code-bar';
  let name=document.createElement('span');name.textContent=j.filename+' · '+j.source.split('\n').length+' lines';
  let copy=document.createElement('button');copy.type='button';copy.className='ghost small';copy.textContent='Copy';
  copy.onclick=async()=>{try{await navigator.clipboard.writeText(j.source);copy.textContent='Copied';setTimeout(()=>copy.textContent='Copy',1200)}catch(e){}};
  let pre=document.createElement('pre');pre.textContent=j.source;
  let note=document.createElement('div');note.className='code-bar';note.textContent=j.notice||'';
  bar.append(name,copy);body.replaceChildren(bar,note,pre);
 }

 async function showRaw(member){
  tabRaw.classList.add('on');tabCode.classList.remove('on');
  body.textContent='APK khol rahe hain…';
  let url='/api/workspace/apk-raw?id='+encodeURIComponent(file.id)+(member?'&member='+encodeURIComponent(member):'');
  let r=await fetch(url,{headers:{Authorization:'Bearer '+token}});
  let j=await r.json();
  if(!r.ok){body.textContent=j.error||'APK nahin khuli.';return}
  if(!member){
   // The listing: every real file inside the APK.
   let title=document.createElement('div');title.className='code-bar';
   let n=document.createElement('span');n.textContent=j.filename+' · '+(j.bytes/1024).toFixed(1)+' KB · '+(j.entries||[]).length+' files';
   title.append(n);
   let list=document.createElement('div');list.className='raw-list';
   for(let e of j.entries||[]){let row=document.createElement('button');row.type='button';row.className='raw-item';row.textContent=e.name;let sz=document.createElement('span');sz.textContent=(e.bytes/1024).toFixed(1)+' KB';row.append(sz);row.onclick=()=>showRaw(e.name);list.append(row)}
   body.replaceChildren(title,list);return;
  }
  let raw=j.raw||{},bar=document.createElement('div');bar.className='code-bar';
  let back=document.createElement('button');back.type='button';back.className='ghost small';back.textContent='← sab files';back.onclick=()=>showRaw('');
  let n=document.createElement('span');n.textContent=raw.member+' · '+(raw.bytes/1024).toFixed(1)+' KB · '+(raw.mode==='hex'?'raw bytes':raw.mode);
  let copy=document.createElement('button');copy.type='button';copy.className='ghost small';copy.textContent='Copy';
  let textOut=raw.mode==='hex'?(raw.lines||[]).join('\n'):(raw.content||raw.note||'');
  copy.onclick=async()=>{try{await navigator.clipboard.writeText(textOut);copy.textContent='Copied';setTimeout(()=>copy.textContent='Copy',1200)}catch(e){}};
  bar.append(back,n,copy);
  let pre=document.createElement('pre');pre.textContent=textOut;
  if(raw.mode==='hex'){
   let mode=document.createElement('div');mode.className='apk-tabs';
   let asHex=document.createElement('button'),asText=document.createElement('button');
   asHex.type=asText.type='button';asHex.className='ghost small on';asText.className='ghost small';
   asHex.textContent='Bytes';asText.textContent='Text';
   asHex.onclick=async()=>{let r2=await fetch('/api/workspace/apk-raw?id='+encodeURIComponent(file.id)+'&member='+encodeURIComponent(raw.member)+'&mode=text',{headers:{Authorization:'Bearer '+token}});let j2=await r2.json();if(r2.ok&&j2.raw){pre.textContent=j2.raw.mode==='text'?j2.raw.content:(j2.raw.note||'')}else{pre.textContent=(j2.error||'Text nahin khula.')}};
   asText.onclick=async()=>{await showRaw(member)};
   mode.append(asHex,asText);body.replaceChildren(bar,mode,pre);return;
  }
  body.replaceChildren(bar,pre);
 }

 tabCode.onclick=()=>wsRun(showCode);
 tabRaw.onclick=()=>wsRun(()=>showRaw(''));
 await showCode();
}

async function apkLoad(){let list=$('#ws-apk-list');list.replaceChildren();if(!config?.apkStorageEnabled||!wsProject)return;try{let data=await wsRequest('/api/workspace/apks?project='+encodeURIComponent(wsProject));for(let file of data.apks||[]){let row=document.createElement('div'),label=document.createElement('span'),download=document.createElement('button'),remove=document.createElement('button');row.className='apk-row';label.textContent=file.filename+' · '+(file.bytes/1000000).toFixed(2)+' MB'+(file.version_code?(' · v'+file.version_code+(file.version_name?' ('+file.version_name+')':'')):'');download.textContent='Download';download.type='button';remove.textContent='Delete';remove.type='button';download.onclick=()=>wsRun(async()=>{apkStatus('Download ho raha hai…');let token=await currentToken();let r=await fetch('/api/workspace/apk-download?id='+encodeURIComponent(file.id),{headers:{Authorization:'Bearer '+token}});if(!r.ok)throw Error('APK download nahin hui.');let blob=await r.blob(),url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download=file.filename;a.click();setTimeout(()=>URL.revokeObjectURL(url),60000);apkStatus('Download shuru ho gaya.')});remove.onclick=()=>wsRun(async()=>{if(!confirm('Ye APK hamesha ke liye delete karein?'))return;await wsRequest('/api/workspace/apk-delete',{id:file.id});await apkLoad();apkStatus('APK delete ho gayi.')});let code=document.createElement('button');code.type='button';code.className='code-btn';code.title='APK ka code dekhein';code.setAttribute('aria-label','APK ka code dekhein');code.innerHTML='<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M9 18l-6-6 6-6M15 6l6 6-6 6"/></svg>';let panel=document.createElement('div');panel.className='apk-code';panel.hidden=true;code.onclick=()=>wsRun(async()=>{if(!panel.hidden){panel.hidden=true;return}if(!panel.dataset.loaded){await apkOpenPanel(panel,file)}panel.hidden=false});row.append(label,download,code,remove);list.append(row,panel)}}catch(e){apkStatus(e.message)}}
$('#ws-apk-upload').onclick=()=>wsRun(async()=>{let file=$('#ws-apk-file').files[0];if(!wsProject)throw Error('Pehle project banayen.');if(!file||!file.name.toLowerCase().endsWith('.apk')||file.size<1||file.size>50000000)throw Error('APK file 50 MB tak chunain.');apkStatus('APK upload ho rahi hai…');let token=await currentToken();let r=await fetch('/api/workspace/apk-upload?project='+encodeURIComponent(wsProject)+'&name='+encodeURIComponent(file.name),{method:'POST',headers:{Authorization:'Bearer '+token,'Content-Type':'application/vnd.android.package-archive'},body:file});let data=await r.json();if(!r.ok)throw Error(data.error||'APK upload nahin hui.');$('#ws-apk-file').value='';await apkLoad();apkStatus('APK save ho gayi.')});
window.addEventListener('beforeunload',e=>{if(wsDirty){e.preventDefault();e.returnValue=''}});

function fileLabel(){let f=$('#file').files[0], el=$('#file-selected');el.hidden=!f;el.textContent=f?'Selected: '+f.name+' (message ke saath bhejein)':''}
$('#file').addEventListener('change',fileLabel);
// APK builds use short status requests so a long build does not hold one mobile connection.
function jobUncertain(text){let e=new Error(text);e.noResend=true;return e}
async function pollApkJob(jobId){
 let errors=0,deadline=Date.now()+10*60*1000;
 while(Date.now()<deadline){
  await new Promise(resolve=>setTimeout(resolve,2000));
  try{
   let controller=new AbortController(), timer=setTimeout(()=>controller.abort(),15000),r;
   try{r=await fetch('/api/apk-job?id='+encodeURIComponent(jobId),{headers:{Authorization:'Bearer '+await currentToken()},signal:controller.signal})}finally{clearTimeout(timer)}
   if(r.status===404){sessionStorage.removeItem('pendingApkJob');throw jobUncertain('Build status nahi mila. Server restart hua ho sakta hai. APK list check karein; build ka result unknown hai.')}
   if(!r.ok)throw new Error('Status '+r.status);
   let status=await r.json();errors=0;
   if(status.state==='done' && status.result){sessionStorage.removeItem('pendingApkJob');return status.result}
  }catch(e){if(e.noResend)throw e;if(++errors>=5)throw jobUncertain('Build status se connection nahi ban raha. APK list check karein ya isi tab ko reload karke status dekhein.')}
 }
 throw jobUncertain('Build ka status abhi confirm nahi. APK list check karein ya isi tab ko reload karein.');
}
async function resumePendingBuild(){
 let id=sessionStorage.getItem('pendingApkJob');if(!id||!session)return;
 send.disabled=true;chatBusy=true;add('Pehli APK build ka status check ho raha hai…','notice');
 try{let result=await pollApkJob(id);add(result.reply,'agent');if(result.workspace_project){wsProject=result.workspace_project;await wsLoadProjects()}if(result.apks?.length)await apkLoad()}
 catch(e){add(e.message,'error')}
 finally{send.disabled=false;chatBusy=false}
}
async function setup(){try{let r=await fetch('/api/config');config=await r.json();$('#passwordbox').hidden=config.authMode==='google';if(config.supabaseUrl&&config.publishableKey&&config.authMode!=='password'){client=window.createSupabaseClient(config.supabaseUrl,config.publishableKey,{auth:{flowType:'pkce',persistSession:true,autoRefreshToken:true,detectSessionInUrl:true}});$('#googlebox').hidden=false;let {data}=await client.auth.getSession();session=data.session;$('#googlelogin').hidden=!!session;$('#logout').hidden=!session;$('#loginstate').textContent=session?'Google account se sign in hai.':'Google se login karein.';if(session){let ownerCheck=await fetch('/api/conversations',{headers:{Authorization:'Bearer '+session.access_token}});if(ownerCheck.status===401||ownerCheck.status===403){$('#loginstate').textContent='Is Google account ko agent ki ijazat nahin hai. Sign out karke owner account se login karein.';return}if(!ownerCheck.ok){$('#loginstate').textContent='Account access verify nahin hui. Baad mein dobara koshish karein.';return}$('#chat-controls').hidden=false;$('#workspace').hidden=!config.workspaceEnabled;$('#ws-apks').hidden=!config.apkStorageEnabled;$('#sandbox-test').hidden=false;$('#clear-history').hidden=false;await refreshChatList();await showHistory()}}}catch(e){add('Login settings load nahin hui.','error')}}
$('#googlelogin').onclick=async()=>{try{if(!client)throw Error('Google login abhi configure nahin hua.');let {error}=await client.auth.signInWithOAuth({provider:'google',options:{redirectTo:location.origin+'/'}});if(error)throw error}catch(e){add('Google login shuru nahin ho saka. Settings ya connection check karein.','error')}};
$('#logout').onclick=async()=>{if(client)await client.auth.signOut();session=null;location.href='/'};
$('#sandbox-test').onclick=async()=>{if(!session||!confirm('Ek chhota sandbox test chalaya jaye? Is se Daytona free credit ka kuch hissa istemal ho sakta hai.'))return;let b=$('#sandbox-test');b.disabled=true;try{let token=await currentToken();let r=await fetch('/api/sandbox-test',{method:'POST',headers:{Authorization:'Bearer '+token}});let j=await r.json();if(!r.ok)throw Error(j.error||'Test nahin hua');add(j.result+' — sandbox delete hone ki tasdeeq ho gai.','agent')}catch(e){add(e.message,'error')}finally{b.disabled=false}};
$('#clear-history').onclick=async()=>{if(!session||!confirm('Kya aap apni saari saved chat history delete karna chahte hain?'))return;try{let token=await currentToken();let r=await fetch('/api/history',{method:'DELETE',headers:{Authorization:'Bearer '+token}});if(!r.ok)throw Error();msgs.replaceChildren();conversation='legacy';localStorage.setItem('agentConversation',conversation);await refreshChatList();add('Saari saved chats delete kar di gai hain.','agent')}catch(e){add('History delete nahin hui.','error')}};
form.onsubmit=async e=>{e.preventDefault();let text=$('#message').value.trim(),f=$('#file').files[0];let token=await currentToken();if(!token||!text){add('Pehle login aur message likhein.','error');return}if(f&&f.size>2000000){add('File 2 MB se bari hai.','error');return}if(!session)sessionStorage.setItem('access',pw.value);$('#message').value='';autoGrow($('#message'));$('#file').disabled=true;add(text+(f?'\nFile: '+f.name:''),'user');send.disabled=true;chatBusy=true;$('#new-chat').disabled=true;$('#chat-list').disabled=true;send.setAttribute('aria-label','Soch raha hai…');send.disabled=true;try{let body={message:text,conversation};if(config.workspaceEnabled&&wsProject)body.workspace_project=wsProject;if(f)body.file={name:f.name,base64:await base64(f)};let r=await fetch('/api/chat',{method:'POST',headers:{'Content-Type':'application/json','Authorization':'Bearer '+token},body:JSON.stringify(body)});let j=await r.json();if(!r.ok)throw Error(j.error||'Error');if(j.job_id){sessionStorage.setItem('pendingApkJob',j.job_id);add('APK build request mil gayi hai; status check ho raha hai…','notice');j=await pollApkJob(j.job_id)}let d=add(j.reply,'agent');offerPythonRun(d,j.reply);for(let f of j.files||[]){let bytes=Uint8Array.from(atob(f.base64),c=>c.charCodeAt(0));let a=document.createElement('a');a.className='download';a.href=URL.createObjectURL(new Blob([bytes],{type:f.mime}));a.download=f.filename;a.textContent='Download '+f.filename;d.append(document.createElement('br'),a)}if(Array.isArray(j.apks)&&j.apks.length){for(let a of j.apks)add('APK ban gayi: '+a.name+' · '+(a.bytes/1024).toFixed(1)+' KB'+(a.signing==='signed'?' · signed':' · unsigned'),'notice');try{await apkLoad()}catch(e){}}
if(j.apk_source&&Array.isArray(j.apk_source.files)&&j.apk_source.files.length){let src=j.apk_source.files.map(f=>'// ===== '+f.path+' =====\n'+f.content).join('\n\n');let a=document.createElement('a');a.className='download';a.href=URL.createObjectURL(new Blob([src],{type:'text/plain;charset=utf-8'}));a.download='apk-source.txt';a.textContent='APK ka code download (.txt)';let follow=nearBottom();msgs.append(a);if(follow)scrollBottom();updateScrollButton()}if(Array.isArray(j.edits)&&j.edits.length){for(let e of j.edits){add('File save ho gayi: '+e.path,'notice');if(!wsDirty&&e.project===wsProject){wsFile=e.path;$('#ws-file').value=e.path;await wsOpenFile()}}}if(j.workspace_project&&j.workspace_project!==wsProject){wsProject=j.workspace_project;try{await wsLoadProjects();wsStatus('Agent ne project khol liya.')}catch(e){}}
if(j.saved===false)add('Jawab aa gaya, lekin chat history save nahin hui.','error');if(j.memory_status==='unavailable')add('Purani chat is jawab ke liye load nahin hui.','error');if(session&&j.saved)await refreshChatList();$('#file').value='';fileLabel()}catch(e){if(!e.noResend&&!$('#message').value){$('#message').value=text;autoGrow($('#message'))}add(e instanceof TypeError?'Connection toot gaya. Request server tak pohanchi ya nahin, confirm nahin; dobara bhejne se pehle APK list check karein.':'Message/file par error: '+(e.message||'Connection check karein.'),'error')}finally{$('#file').disabled=false;send.disabled=false;chatBusy=false;$('#new-chat').disabled=false;$('#chat-list').disabled=false;send.setAttribute('aria-label','Bhejein')}};
// Composer niceties: Enter sends, Shift+Enter is a new line, and the box grows.
function autoGrow(el){el.style.height='auto';el.style.height=Math.min(el.scrollHeight,180)+'px'}
$('#message').addEventListener('input',e=>autoGrow(e.target));
$('#message').addEventListener('keydown',e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();form.requestSubmit()}});
setup().then(()=>resumePendingBuild());
