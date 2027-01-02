
// ======================= v56（12-22，總監派）：對話欄切成上下兩窗（設定開關，預設沒有） =======================
// 開關：projects.json 有一筆 {"path":"<專案>/<子資料夾>","parent":"<專案>","split":true,"name":"美術","lead":"美術格","quote_private":true}
//   （用 console_split.py on／off 開關）。沒有這種設定的專案，這一段什麼都不做，畫面跟以前一樣。
// 上窗＝原本那一套（主企劃），一行都沒改；下窗是獨立的一份：自己的對話檔、連線、輸入框、貼圖、已讀、在線燈，
//   資料在 <專案>/<子資料夾>/控制台/data，所以上窗的監看讀不到下窗的話，反過來也一樣。
// 卡片（12-22 本人：「按了之後應該是要回到當初給我卡片的這個視窗」）：下窗那一格送的卡存在它自己的資料夾（console_show.py 看格號決定），
//   這裡併進同一份「待我處理」、標是哪一窗送的；按的時候送回那張卡自己那一窗，所以回覆只進那一窗的對話與監看。
// 這種子項在 boot 就從 PROJECTS 拿掉（放進 SPLITS）：專案列、首頁、任務監控、資產庫都不會多一個專案。
// 手機上下各一半太窄：改成對話上方兩顆切換鈕，一次看一窗。
const SP={q:null,g:0,es:null,t:0,ab:null,fails:0,poll:0,last:0,off:0,sig:'',v:'',lines:[],limit:150,boss:[],day:'',prev:null,read:null,st:null,dv:{},dvAt:0,
  alive:undefined,files:[],reply:null,busy:false,loaded:false,draft:{},side:'top',news:0,items:[],pin:'',ext:[]};
const SPN={};   // 沒開著的那幾窗有幾則新訊息、幾張卡在等（算進上層專案的數字）
const spUrl=a=>'/__console/'+enc(SP.q.path)+'/'+a;
const spName=()=>(SP.q&&SP.q.name)||'第二窗';
const spTop=()=>(PROJ&&PROJ.lead)||'主企劃';   // 上窗那一格的稱呼（projects.json 的 lead；沒寫就是主企劃）
const spWide=()=>!isMobile();
const spSeen=()=>!!SP.q&&!document.hidden&&(spWide()||(SP.side==='bottom'&&$('app').dataset.m==='chat'));
{const chat=document.querySelector('.chat');
 const tabs=el('div','spltabs');tabs.id='splTabs';tabs.setAttribute('role','tablist');tabs.setAttribute('aria-label','跟誰說話');
 for(const k of ['top','bottom']){const b=el('button','spltab');b.type='button';b.dataset.side=k;b.setAttribute('role','tab');b.appendChild(el('span','',''));b.appendChild(el('i'));b.onclick=()=>spSide(k);tabs.appendChild(b)}
 chat.insertBefore(tabs,chat.firstChild);
 const box=el('section','splbox');box.id='splBox';
 const w=el('div','v8who');w.id='splWho';w.appendChild(el('span','av'));const t=el('div','t');t.appendChild(el('b'));t.appendChild(el('span'));w.appendChild(t);box.appendChild(w);
 const m=el('div','msgs');m.id='splMsgs';m.setAttribute('aria-live','polite');box.appendChild(m);
 const ex=el('div','cextra');ex.id='splExtra';box.appendChild(ex);
 const c=el('div','composer'),ta=el('textarea');ta.id='splIn';ta.rows=1;
 const f=el('input');f.type='file';f.accept=fileIn.accept;f.multiple=true;f.hidden=true;f.id='splFile';f.onchange=()=>{spFiles([...f.files]);f.value=''};
 const at=el('button','btn attach','＋');at.type='button';at.title=$('attach').title;at.onclick=()=>f.click();at.id='splAttach';
 const go=el('button','btn primary','送出');go.type='button';go.id='splSend';go.onclick=()=>spSend();
 c.append(at,ta);if(window.v15Mic)c.appendChild(window.v15Mic(()=>ta,'mic15'));c.append(go,f);box.appendChild(c);chat.appendChild(box);
 ta.addEventListener('input',spFit);
 ta.addEventListener('focus',()=>setTimeout(()=>{m.scrollTop=m.scrollHeight},250));
 ta.addEventListener('keydown',e=>{   // 送出鍵跟上窗同一個設定
   if(e.key!=='Enter'||e.isComposing||e.keyCode===229)return;const ctrl=e.ctrlKey||e.metaKey;
   if(isMobile()&&!ctrl)return;if(CFG.send==='ctrl'?ctrl:!e.shiftKey){e.preventDefault();spSend()}});
 ta.addEventListener('paste',e=>{const fs=[...(e.clipboardData&&e.clipboardData.items||[])].filter(i=>i.kind==='file'&&i.type.startsWith('image/')).map(i=>i.getAsFile()).filter(Boolean);
   if(fs.length){e.preventDefault();spFiles(fs.map((x,i)=>new File([x],x.name&&x.name!=='image.png'?x.name:'截圖_'+Date.now()+'_'+i+'.png',{type:x.type})))}});
 // 拖進下窗的檔案只給下窗：不讓外層（上窗）的拖放也收到
 let n=0;const has=e=>e.dataTransfer&&[...e.dataTransfer.types].includes('Files');
 box.addEventListener('dragenter',e=>{if(has(e)){e.stopPropagation();n++;box.classList.add('over')}});
 box.addEventListener('dragleave',e=>{if(has(e)){e.stopPropagation();if(--n<=0){n=0;box.classList.remove('over')}}});
 box.addEventListener('dragover',e=>{if(has(e)){e.preventDefault();e.stopPropagation()}});
 box.addEventListener('drop',e=>{if(!has(e))return;e.preventDefault();e.stopPropagation();n=0;box.classList.remove('over');spFiles([...e.dataTransfer.files])});
}
function spFit(){const t=$('splIn');t.style.height='auto';t.style.height=Math.min(120,t.scrollHeight+2)+'px'}
function spFiles(fs){for(const f of fs){const bad=chatFileBad(f);if(bad){toast(bad);continue}if(SP.files.length>=12){toast('一次最多附 12 個檔案');break}SP.files.push(f)}spExtra()}
function spExtra(){
  const x=$('splExtra');x.textContent='';
  if(SP.reply){const r=el('div','creply');r.appendChild(el('b','','回覆 '+SP.reply.who+'：'));r.appendChild(el('span','',SP.reply.text));
    const c=el('button','mini','取消回覆');c.type='button';c.onclick=()=>{SP.reply=null;spExtra()};r.appendChild(c);x.appendChild(r)}
  if(SP.files.length){const g=el('div','cfiles');
    SP.files.forEach((f,i)=>{const v=isVidFile(f),c=el('div','cfile'+(v?' vid':'')),im=el(v?'video':'img');im.src=URL.createObjectURL(f);if(v){im.muted=true;im.playsInline=true;im.preload='metadata';im.title=f.name}else im.alt=f.name;c.appendChild(im);
      const d=el('button','','×');d.type='button';d.setAttribute('aria-label','拿掉 '+f.name);d.onclick=()=>{SP.files.splice(i,1);spExtra()};c.appendChild(d);g.appendChild(c)});
    x.appendChild(g)}}
async function spSend(){
  const ta=$('splIn'),text=ta.value.trim(),q=SP.q,g=SP.g;
  if(!q||(!text&&!SP.files.length)||SP.busy)return;
  SP.busy=true;const b=$('splSend');b.disabled=true;b.textContent='送出中…';
  // 網址在按下的當下就定好：送到一半切走專案，也只會送到原本這一窗
  const url=spUrl('say'),files=SP.files.slice(),reply=SP.reply,urls=[];let ok=true;
  for(const f of files){const r=await uploadImg(f,'chat',q.path);if(!r){ok=false;break}urls.push(r.url)}
  if(ok)try{const r=await fetch(url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({text,images:urls,reply})});
    if(!r.ok){ok=false;const j=await r.json().catch(()=>({}));toast('沒送給'+(q.name||'')+'：'+(j.error||('錯誤 '+r.status)))}}
  catch(e){ok=false;toast('沒送出去。打好的字和附件都還在，請再按一次「送出」。')}
  SP.busy=false;b.disabled=false;b.textContent='送出';
  if(ok){if(SP.draft[q.path]===text)delete SP.draft[q.path];
    if(g===SP.g){if(ta.value.trim()===text)ta.value='';spFit();SP.files=SP.files.filter(f=>!files.includes(f));if(SP.reply===reply)SP.reply=null;spExtra();ta.focus()}
    else delete SP.draft[q.path]}
}
// ---- 收：跟上窗同一個伺服器介面，另開一條連線；連不上三次改用長輪詢 ----
function spStop(){SP.g++;if(SP.es){SP.es.close();SP.es=null}clearTimeout(SP.t);if(SP.ab){SP.ab.abort();SP.ab=null}}
const spQs=()=>'?chat='+SP.off+'&feed=999999999&sig='+SP.sig+'&t='+Date.now();   // 不帶 lite：卡片一有變就拿整份（這一窗的卡少）
function spConnect(){
  if(SP.es){SP.es.close();SP.es=null}clearTimeout(SP.t);if(!SP.q)return;const g=SP.g;
  if(NOSSE||!window.EventSource||Date.now()<SP.poll){spPoll(g);return}
  const e=new EventSource(spUrl('events')+spQs());SP.es=e;SP.last=Date.now();
  e.onmessage=ev=>{if(g!==SP.g)return;SP.last=Date.now();SP.fails=0;try{spApply(JSON.parse(ev.data))}catch(x){console.error(x)}};
  e.addEventListener('ping',()=>{SP.last=Date.now();SP.fails=0});
  e.addEventListener('bye',()=>{if(g===SP.g)spConnect()});
  e.onerror=()=>{if(SP.es!==e)return;e.close();SP.es=null;spRetry(g)};
}
function spRetry(g){if(g!==SP.g)return;if(++SP.fails>=3)SP.poll=Date.now()+60000;SP.t=setTimeout(()=>{if(g===SP.g)spConnect()},Math.min(15000,1000*SP.fails))}
async function spPoll(g){
  let wait=150;
  try{SP.ab=new AbortController();const r=await fetch(spUrl('state')+spQs()+'&wait=25',{cache:'no-store',signal:SP.ab.signal});
    if(!r.ok)throw new Error(r.status);const d=await r.json();if(g!==SP.g)return;SP.fails=0;spApply(d)}
  catch(e){if(g!==SP.g)return;SP.fails++;wait=Math.min(30000,2000*SP.fails);spHead()}
  if(g===SP.g)SP.t=setTimeout(()=>{if(g===SP.g)spConnect()},wait)}
setInterval(()=>{if(SP.es&&Date.now()-SP.last>12000){const e=SP.es;SP.es=null;e.close();spRetry(SP.g)}},3000);
function spApply(d){
  if(d.chat_reset){SP.lines=[];SP.day='';SP.prev=null;SP.boss=[];$('splMsgs').textContent=''}
  SP.off=d.chat_next;if(d.items)spItems(d);SP.st=d.status||null;SP.read=d.read||null;
  if(d.chat&&d.chat.length)spAdd(d.chat);else if(!SP.lines.length&&!SP.ext.length)spEmpty();
  SP.loaded=true;spReceipts();spMark();spHead()}
function spEmpty(){const b=$('splMsgs');if(!b.firstChild)b.appendChild(el('div','splempty','還沒有對話。打在這裡的話只送給'+spName()+'。'))}
// 畫訊息用上窗同一支（樣式、連結、放大圖、收合都一樣）；它記狀態的三個變數先換成下窗自己的，畫完換回去
function spDraw(lines,box){
  const a=S.bossNodes,b=S.lastDay,c=chPrev;S.bossNodes=SP.boss;S.lastDay=SP.day;chPrev=SP.prev;
  try{chatDraw(lines.map(m=>m.from!=='boss'&&!m.who?Object.assign({},m,{who:SP.q.lead||spName()}):m),box)}
  finally{SP.boss=S.bossNodes;SP.day=S.lastDay;SP.prev=chPrev;S.bossNodes=a;S.lastDay=b;chPrev=c}
  // 回覆、跳到被回覆的那一則：改接下窗的
  for(const n of box.querySelectorAll('.msg:not([data-spl])')){n.dataset.spl='1';const m=lines.find(x=>x.id&&x.id===n.dataset.id);if(!m)continue;
    const sm=n.querySelector('.ldetail summary');if(sm)sm.textContent=sm.textContent.replace('主企劃',spName());
    if(m._ext){const c=n.querySelector('.rc');if(c)c.remove()}   // 這一則寫在上窗的對話檔，已讀的位置對不上，不標
    const r=n.querySelector('.rp'),q=n.querySelector('.quote'),who=n.querySelector('.meta b');
    if(r)r.onclick=()=>{SP.reply={id:m.id,who:who?who.textContent:'',text:(m.text||'（圖片）').replace(/\s+/g,' ').slice(0,120)};spExtra();$('splIn').focus()};
    if(q)q.onclick=()=>{const t=box.querySelector('.msg[data-id="'+CSS.escape(m.reply.id)+'"]');if(t){t.scrollIntoView({block:'center'});t.classList.add('flash');setTimeout(()=>t.classList.remove('flash'),1600)}else toast('那一則在更早的訊息裡，請按上面的「顯示更早的」')}}}
function spRedraw(){
  const box=$('splMsgs');box.textContent='';SP.day='';SP.prev=null;SP.boss=[];
  const all=SP.ext.length?SP.lines.concat(SP.ext).sort((a,b)=>(Date.parse(a.at)||0)-(Date.parse(b.at)||0)):SP.lines;
  const from=Math.max(0,all.length-SP.limit);
  if(from>0){const o=el('button','older','顯示更早的 '+Math.min(300,from)+' 則（還有 '+from+' 則）');o.type='button';
    o.onclick=()=>{const h=box.scrollHeight;SP.limit+=300;spRedraw();box.scrollTop=box.scrollHeight-h};box.appendChild(o)}
  spDraw(all.slice(from),box);if(!all.length)spEmpty();spReceipts()}
function spAdd(lines){
  const box=$('splMsgs'),near=box.scrollHeight-box.scrollTop-box.clientHeight<160,first=!SP.lines.length;
  SP.lines.push(...lines);const mine=lines.some(m=>m.from==='boss'),other=lines.filter(m=>m.from!=='boss'&&m.from!=='system').length;
  if(first)spRedraw();else spDraw(lines,box);
  if(near||mine||first)box.scrollTop=box.scrollHeight;
  if(SP.loaded&&other){notify();if(!spSeen()){SP.news+=other;if(isMobile()&&$('app').dataset.m!=='chat')$('mChatN').textContent='新'}}
  spTabs()}
function spReceipts(){   // 已送出 → 已讀（那一格的監看讀到）；監看斷了由中控台直接送的，照送達紀錄寫
  const off=(SP.read&&SP.read.offset)||0,nm=spName();
  for(const n of SP.boss){const x=SP.dv[String(n.o)],r=n.o&&n.o<=off;n.el.classList.toggle('read',!!r);n.el.classList.remove('dvf');n.el.title='';
    if(r&&!(x&&x.wake))n.el.textContent=nm+'已讀';   // 監看讀到了、但一分鐘沒人收而直接叫醒的，照送達紀錄寫
    else if(x&&x.state==='sent'){n.el.textContent='已送達・'+dvShort(x.via);n.el.classList.add('read')}
    else if(x&&x.state==='sending')n.el.textContent='投遞中…';
    else if(x&&(x.state==='failed'||x.state==='unsure')){n.el.textContent=(x.state==='unsure'?'不確定有沒有送到：':'送不到：')+(x.why||'原因不明');n.el.classList.add('dvf')}
    else n.el.textContent='已送出'}}
// ---- 在線燈：看那一窗自己的 alive.json ----
async function spAlive(){
  const q=SP.q,g=SP.g;if(!q||document.hidden)return;const d='/'+enc(q.path)+'/'+enc(CONSOLE)+'/data/';
  try{const r=await fetch(d+'alive.json?t='+Date.now(),{cache:'no-store'});const j=r.ok?await r.json():null;if(g!==SP.g)return;SP.alive=j&&j.at?Date.parse(j.at):null;
    const l=await fetch(d+'listen.json?t='+Date.now(),{cache:'no-store'});const k=l.ok?await l.json():null;if(g!==SP.g)return;SP.deaf=!!k&&k.on===false}
  catch(e){if(g!==SP.g)return}
  if(SP.boss.length)try{const r=await fetch(d+'deliver.json?t='+Date.now(),{cache:'no-store'});if(g!==SP.g)return;if(r.ok)SP.dv=(await r.json()).items||{}}catch(e){}
  if(g!==SP.g)return;spReceipts();spHead()}
const spLive=()=>!!SP.alive&&Date.now()-SP.alive<MON_DEAD,spOn=()=>spLive()&&!SP.deaf;   // 12-22：監看活著但沒人在聽，不算在線
setInterval(spAlive,15000);document.addEventListener('visibilitychange',()=>{if(!document.hidden){spAlive();spMark();spTabs()}});
function spHead(){
  if(!SP.q)return;const w=$('splWho'),nm=spName(),on=spOn(),s=w.querySelector('.t span');
  w.style.setProperty('--c',SP.q.color||v8Color(PROJ));w.querySelector('.av').textContent=nm.slice(0,1);w.querySelector('.t b').textContent=((PROJ&&PROJ.name)||S.p)+' '+nm;
  const st=SP.st&&SP.st.text&&on?'・正在'+SP.st.text:'';
  s.className=on?'on':'off';s.textContent='';s.appendChild(el('i'));
  s.appendChild(document.createTextNode(SP.fails>=2?'連線中斷，正在重連':SP.alive===undefined?'讀取中':on?nm+'視窗在線'+st:spLive()?nm+'視窗'+DEAF_TXT:SP.alive===null?'沒有人在看：'+nm+'那一格還沒掛監看':nm+'視窗離線・已 '+fmtDur(Date.now()-SP.alive)+'沒有回應'));spTabs()}
function spTabs(){
  const [a,b]=document.querySelectorAll('#splTabs .spltab');if(!a||!SP.q)return;
  a.firstChild.textContent=spTop();b.firstChild.textContent=spName();
  for(const x of [a,b]){const on=x.dataset.side===SP.side;x.classList.toggle('on',on);x.setAttribute('aria-selected',String(on))}
  if(SP.side==='bottom'&&spSeen())SP.news=0;
  b.classList.toggle('new',SP.news>0&&SP.side!=='bottom');b.classList.toggle('dead',SP.alive!==undefined&&!spOn());
  if(SP.side==='top')a.classList.remove('new')}
function spSide(k){SP.side=k;document.querySelector('.chat').dataset.spl=k;spTabs();spMark();const m=$(k==='top'?'msgs':'splMsgs');m.scrollTop=m.scrollHeight}
function spMark(){if(!SP.q||!SP.loaded||!spSeen())return;SP.news=0;delete SPN[SP.q.path];if(SEEN[SP.q.path]!==SP.off){SEEN[SP.q.path]=SP.off;try{localStorage.setItem('console:seen',JSON.stringify(SEEN))}catch(e){}}}
// ---- 開與關：跟著目前專案 ----
function spPaint(){
  const q=SPLITS.find(x=>x.parent===S.p)||null;if(q===SP.q)return;
  const ta=$('splIn');if(SP.q){if(ta.value.trim())SP.draft[SP.q.path]=ta.value.trim();else delete SP.draft[SP.q.path]}
  spStop();Object.assign(SP,{q,off:0,sig:'',v:'',lines:[],limit:150,boss:[],day:'',prev:null,read:null,st:null,dv:{},alive:undefined,deaf:false,files:[],reply:null,loaded:false,fails:0,poll:0,news:0,items:[],pin:'',ext:[]});
  document.querySelector('.chat').classList.toggle('spl',!!q);$('splMsgs').textContent='';spExtra();
  if(!q)return;
  $('splBox').setAttribute('aria-label','與'+spName()+'的對話');ta.placeholder='跟'+spName()+'說…';ta.setAttribute('aria-label','輸入給'+spName()+'的訊息');ta.value=SP.draft[q.path]||'';spFit();
  $('input').placeholder='跟'+spTop()+'說…';spSide('top');spHead();spConnect();spAlive()}
const switch56=switchProject;
switchProject=function(path){switch56(path);spPaint()};
// 上窗在手機被切到下窗時有新訊息：上窗那顆鈕亮點
const addChat56=addChat;
addChat=function(lines){const was=S.loaded;addChat56(lines);if(SP.items.length&&lines.some(m=>m.item))spLines();if(was&&SP.q&&isMobile()&&SP.side==='bottom'&&lines.some(m=>m.from!=='boss'))document.querySelector('#splTabs .spltab').classList.add('new')};
const setMode56=setMode;
setMode=function(m){setMode56(m);if(SP.q&&m==='chat'){spMark();spTabs();const b=$('splMsgs');b.scrollTop=b.scrollHeight}};
// 在別的專案時：下窗的新訊息算進它上層專案的「新」數字（只問數字，不拿內容）
const peek56=peekAll;
peekAll=async function(){
  const r=await peek56.apply(this,arguments);
  if(SPLITS.length){await Promise.all(SPLITS.filter(q=>q.parent!==S.p).map(async q=>{try{
    const x=await fetch('/__console/'+enc(q.path)+'/peek?since='+(SEEN[q.path]||0)+'&t='+Date.now(),{cache:'no-store'});if(!x.ok)return;const j=await x.json();
    if(SEEN[q.path]===undefined){SEEN[q.path]=j.chat_size;j.new=0}SPN[q.path]={new:j.new||0,todo:j.todo||0}}catch(e){}finally{if(!SPN[q.path])SPN[q.path]={new:0,todo:0,err:true}}}));badges()}
  return r};
const badges56=badges;
let SP_ADD=false;
// 12-25：badges 期間 U 裡暫時加了下窗的數字、結束就減掉；別的時候自己畫的（總覽）用這個問，兩種時候都是含下窗的同一個數字
const todoOf=path=>{const u=U[path];if(!u)return null;return (u.todo||0)+(SP_ADD?0:SPLITS.filter(q=>q.parent===path&&path!==S.p&&SPN[q.path]).reduce((a,q)=>a+SPN[q.path].todo,0))};
const todoReady=()=>PROJECTS.every(p=>p.readonly||U[p.path])&&SPLITS.every(q=>q.parent===S.p||SPN[q.path]);   // 每一案都問到了（問不到的也算問過）
badges=function(){
  const add=SPLITS.filter(q=>q.parent!==S.p&&SPN[q.path]&&U[q.parent]).map(q=>[U[q.parent],SPN[q.path]]);
  for(const [u,n] of add){u.new=(u.new||0)+n.new;u.todo=(u.todo||0)+n.todo}
  SP_ADD=true;try{return badges56.apply(this,arguments)}finally{SP_ADD=false;for(const [u,n] of add){u.new-=n.new;u.todo-=n.todo}}};
// ---- 卡片：兩窗的併成一份「待我處理」，回覆送回卡片自己那一窗 ----
const spOwn=id=>!!SP.q&&SP.items.some(i=>i.id===id);
const spMix=L=>{const mine=new Set(SP.items.map(i=>i.id));return L.filter(i=>!i._spl&&!mine.has(i.id)).concat(SP.items)};
function spItems(d){
  const first=!SP.loaded,was=SP.pin;SP.sig=d.sig;SP.pin=d.pinned||'';
  SP.items=d.items.map(i=>Object.assign({},i,{_spl:true}));
  spLines();
  if(!S.loaded)return;   // 上窗還沒載入：它載入時會一起併（下面的 apply）
  S.items=spMix(S.items);
  const pin=SP.items.find(i=>i.id===SP.pin);
  if(!first&&pin&&isOpen(pin)&&SP.pin!==was){   // 下窗送來新卡：跟上窗同一個規矩，手上正開著一張就不換走，只提示
    if(!(S.sel&&S.sel!=='i:'+pin.id&&entries().some(e=>e.key===S.sel)))S.sel='i:'+pin.id;
    toast('新的待處理（'+spName()+'）：'+String(pin.title||'').slice(0,40),true)}
  renderTodo();if(S.tab==='log')renderLog();badges()}
const apply56=apply;
apply=function(d){
  if(SP.q&&SP.q.parent===S.p&&d){
    if(d.items)d=Object.assign({},d,{items:spMix(d.items)});
    else if(d.items_delta&&(d.items_delta.gone||[]).some(spOwn))   // 卡從上窗換到下窗：上窗說「沒了」，下窗那張要留著
      d=Object.assign({},d,{items_delta:Object.assign({},d.items_delta,{gone:d.items_delta.gone.filter(id=>!spOwn(id))})})}
  return apply56(d)};
// 開窗以前，下窗那一格的卡是寫在上窗的對話檔裡：檔案不改（那是原始紀錄，監看也照位置讀），
// 畫的時候把「屬於下窗那些卡」的列（請看、撤回、本人的回覆）改畫在下窗，上窗不畫
const chatDraw56=chatDraw;
chatDraw=function(lines,box){return chatDraw56(SP.q&&box.id!=='splMsgs'?lines.filter(m=>!(m.item&&spOwn(m.item))):lines,box)};
function spLines(){
  const key=L=>L.map(m=>m.id).join(),was=key(SP.ext);
  SP.ext=SP.q&&SP.q.parent===S.p?CH.lines.filter(m=>m.item&&spOwn(m.item)).map(m=>Object.assign({},m,{_ext:true,_o:0})):[];
  if(key(SP.ext)===was)return;
  const up=$('msgs'),lo=$('splMsgs'),ub=up.scrollHeight-up.scrollTop-up.clientHeight,lb=lo.scrollHeight-lo.scrollTop-lo.clientHeight;
  chatRedraw();up.scrollTop=up.scrollHeight-up.clientHeight-ub;spRedraw();lo.scrollTop=lo.scrollHeight-lo.clientHeight-(lb<160?0:lb)}
// 上窗的狀態字也換成它的稱呼（名字本身在 v8_skin.js 就固定了）
const v8Paint56=v8Paint;
v8Paint=function(){const r=v8Paint56();spWord($('v8st'));return r};
// 上窗不叫主企劃時（例如主程式）：寫死的「主企劃」換成它的稱呼。只換頁面自己的字，不碰對話與卡片內容
function spWord(box){if(!SP.q||spTop()==='主企劃'||!box)return;const w=document.createTreeWalker(box,NodeFilter.SHOW_TEXT);let n;while((n=w.nextNode()))if(n.data.includes('主企劃'))n.data=n.data.replaceAll('主企劃',spTop())}
const receipts56=receipts;
receipts=function(){receipts56();if(SP.q&&spTop()!=='主企劃')for(const n of S.bossNodes||[])if(n.el.textContent.startsWith('企劃已讀'))n.el.textContent=n.el.textContent.replace('企劃已讀',spTop()+'已讀')};
const toast56=toast;
toast=function(m,g){return toast56(SP.q&&spTop()!=='主企劃'?String(m).replaceAll('主企劃',spTop()):m,g)};
const post56=post;
post=async function(action,body){
  if(action!=='reply'||!body||!spOwn(body.item))return post56(action,body);
  try{const r=await fetch(spUrl('reply'),{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
    const j=await r.json().catch(()=>({}));if(!r.ok){toast('沒送出去：'+(j.error||('錯誤 '+r.status)));return null}return j}
  catch(e){toast('沒送出去：連不上伺服器，請再試一次');return null}};
// 標是哪一窗送的（只有開了第二窗的專案才標）
const spTag=it=>el('span','tag spw'+(it._spl?' b':''),it._spl?spName():spTop());
const entryBtn56=entryBtn;
entryBtn=function(e,on,click,extra){const b=entryBtn56(e,on,click,extra);
  if(SP.q&&e&&e.item){const l=b.querySelector('.l1');if(l)l.insertBefore(spTag(e.item),l.firstChild)}return b};
const head56=head;
head=function(it){const w=head56(it);if(SP.q&&it){const h=w.querySelector('.item-head h2');if(h)h.before(spTag(it))}return w};
const buildDoc56=buildDoc;   // 文件卡的標題列是自己畫的，不走 head
buildDoc=function(host,it,back){const r=buildDoc56(host,it,back);
  if(SP.q&&it){const h=host.querySelector('.docwrap>.doctop h2');if(h)h.before(spTag(it))}return r};
const build56=build;   // 下窗送的卡：畫面上「給主企劃」的說明改成那一窗的名字
build=function(host,it,back){const r=build56(host,it,back);
  if(it&&SP.q){const nm=it._spl?spName():spTop();for(const x of host.querySelectorAll('.state'))x.textContent=x.textContent.replace('主企劃',nm);
    for(const x of host.querySelectorAll('input,textarea'))x.placeholder=x.placeholder.replace('主企劃',nm)}
  return r};
// 資產庫歸下窗管的專案（takes 有 asset）：頁面上「主企劃會收到」改成真的會收到的那一窗
const spTakes=t=>!!SP.q&&Array.isArray(SP.q.takes)&&SP.q.takes.includes(t);
const aPost56=aPost;
aPost=async function(){if(!spTakes('asset'))return aPost56.apply(this,arguments);const t0=toast;toast=(m,g)=>t0(String(m).replace('主企劃會收到',spName()+'會收到'),g);try{return await aPost56.apply(this,arguments)}finally{toast=t0}};
const aDetail56=aDetail;
aDetail=function(){const r=aDetail56.apply(this,arguments);if(spTakes('asset'))for(const x of $('amDetail').querySelectorAll('textarea,input'))x.placeholder=x.placeholder.replace('主企劃',spName());return r};
