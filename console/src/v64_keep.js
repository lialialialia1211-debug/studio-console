// ======================= v64（12-26，本人 01:17「切換分頁還是會有讀取的狀況」；總監派）：換專案不清空 =======================
// 看過的專案，離開時把手上的資料（卡片、對話、文件清單、資產清單）留在這個分頁的記憶體；切回來先畫上次的，連線只向伺服器要新的部分。
// 只放記憶體，不寫 localStorage 之類會留在硬碟的地方；重新整理就沒了。伺服器說沒有權限（403）就把那一案留著的全部清掉。
// 模組分頁的內嵌頁也留著（v27_mods.js 的 mdShow），切回來時叫它自己的 load() 在背景重讀。文件的內嵌頁見下面第三段。
const KP={m:new Map(),on:'',hold:false,park:null};
const KP_S=['chatOff','feedOff','sig','v','iv','items','pinned','read','reviewDone','hasNotes','hasBoard','me','auth','itemsPartial','itemsOld','oldLoaded',
  'assets','assetsV','docs','docsV','docUrl','docOpen','catsV','hist','sel','mOpen','doneSel','doneOpen'];
const KP_SP=['off','sig','v','st','dv','alive','deaf','read'];
// ---- 一、離開時留、回來時放回去 ----
function kpSave(){
  if(!S.p||!S.loaded)return;
  const s={};for(const k of KP_S)if(k in S)s[k]=S[k];
  s.items=(S.items||[]).filter(i=>!i._spl);   // 下窗的卡由下窗自己留
  const r={s,chat:CH.lines.slice(),status:ST_LAST,cats:CATS,scroll:{}};
  for(const [k,q] of [['list','#tList'],['det','#tDetail'],['doc','#dBody'],['nav','#dBody .spnav'],['grid','#amGrid'],['tasks','#pane-tasks'],['log','#lgBody']]){const e=document.querySelector(q);if(e&&e.scrollTop)r.scroll[k]=[q,e.scrollTop]}
  r.tab=S.tab;
  if(PLAY.latest)r.play={latest:PLAY.latest,list:PLAY.list,cur:PLAY.cur};
  if(SP.q&&SP.loaded){r.sp={path:SP.q.path,lines:SP.lines.slice(),items:SP.items.slice(),pin:SP.pin};for(const k of KP_SP)r.sp[k]=SP[k]}
  KP.m.set(S.p,r)}
const fresh64=fresh;
fresh=function(p){const s=fresh64(p),r=KP.on===p&&KP.m.get(p);return r?Object.assign(s,r.s,{loaded:true}):s};
const connect64=connect;
connect=function(){if(KP.hold)return;connect64();
  if(es)es.addEventListener('ping',()=>{KP.wait=''})};   // 內容沒變時伺服器只回 ping，也算對過了
const spConnect64=spConnect;spConnect=function(){if(!KP.hold)return spConnect64()};
const switch64=switchProject;
switchProject=function(path){
  if(path===S.p)return switch64(path);
  kpSave();kpPark();
  const r=KP.m.get(path);if(!r)return switch64(path);
  KP.on=path;KP.hold=true;
  try{
    switch64(path);
    if(S.p!==path)return;
    S.loaded=false;if(r.chat.length)addChat(r.chat);S.loaded=true;   // 畫上次的對話；不當成新訊息（不響、不閃）
    S.hist=r.s.hist||null;
    setStatus(r.status);receipts();CATS=r.cats;
    if(r.sp&&SP.q&&SP.q.path===r.sp.path){
      const x=r.sp;for(const k of KP_SP)SP[k]=x[k];
      spApply({chat_next:x.off,items:x.items,pinned:x.pin,sig:x.sig,status:x.st,read:x.read,chat:x.lines})}
    if(r.play){PLAY.latest=r.play.latest;PLAY.list=r.play.list;PLAY.cur=r.play.cur;KP.pk=PLAY.cur&&PLAY.cur.latest?PLAY.cur:null;if(S.tab==='play')playDraw()}
    if(S.tab==='data')renderData();
    const m=$('msgs');m.scrollTop=m.scrollHeight;
    if(r.tab===S.tab)for(const k in r.scroll){const e=document.querySelector(r.scroll[k][0]);if(e)e.scrollTop=r.scroll[k][1]}
    badges();KP.wait=path}
  finally{KP.on='';KP.hold=false}
  connect();if(SP.q)spConnect();
  loadDocs()};
const apply64=apply;
apply=function(d){
  KP.wait='';const old=S.assets,r=apply64(d);
  if(old&&!S.assets){if(!(S.tab==='data'&&S.dataMode==='assets'))loadAssets();S.assets=old}   // 資產清單有新的：先留著舊的看，新的抓到再換
  return r};
// 試玩：先寫上次的版本資料；重讀到的最新版（playLoad 會換掉 PLAY.latest）一到就換成新的。遊戲本身照舊重開（離開會停，不然聲音還在）
const playDraw64=playDraw;playDraw=function(l){if(KP.pk&&PLAY.latest!==KP.pk){if(PLAY.cur===KP.pk){PLAY.cur=PLAY.latest;l=false}KP.pk=null}return playDraw64(l)};
// ---- 二、沒有權限就清掉 ----
function kpDrop(p){
  KP.m.delete(p);for(const f of document.querySelectorAll('iframe.v27mod'))if(f.dataset.p===p)f.remove();
  if(KP.park)KP.park.textContent='';for(const f of document.querySelectorAll('.kpcover'))f.remove();
  if(S.p!==p)return;
  const t=S.tab;S=Object.assign(fresh64(p),{tab:t,dataMode:S.dataMode,logMode:S.logMode});
  CH.lines=[];$('msgs').textContent='';if(SP.q){spStop();SP.lines=[];SP.items=[];$('splMsgs').textContent=''}
  setStatus(null);for(const id of PANES){const e=$('pane-'+id);e.textContent='';e.dataset.built=''}
  setTab(t,true)}
const setConn64=setConn;
setConn=function(st){const r=setConn64(st);if(st==='deny'&&S.p&&(S.loaded||KP.m.has(S.p)))kpDrop(S.p);return r};
const retry64=retry;
retry=function(g){   // 剛切回來、第一次連線就斷：可能是權限沒了，馬上問一次，不等三次重試
  const p=S.p;if(KP.wait===p&&g===gen)fetch(api('state')+qs(),{cache:'no-store'}).then(r=>{if(r.status===403&&S.p===p&&g===gen){gen++;stop();setConn('deny')}}).catch(()=>{});
  return retry64(g)};
// ---- 三、文件的內嵌頁：先蓋上次那一頁，新的在底下載好再換（不閃、停在原來的捲動位置） ----
// 內嵌頁一離開畫面結構就會重載，只有 moveBefore 搬得動（Chrome 133 起）；沒有的瀏覽器照原本重載
const kpFrames=q=>[...document.querySelectorAll(q||'#tDetail .docwrap>iframe,#dBody iframe')].filter(f=>f.src&&!f.hidden&&!f.classList.contains('kpcover'));
function kpPark(q){
  if(!Element.prototype.moveBefore||!S.p)return;
  if(!KP.park){KP.park=el('div');KP.park.id='kpPark';KP.park.setAttribute('aria-hidden','true');KP.park.inert=true;document.body.appendChild(KP.park)}
  const good=f=>{let d=null;try{d=f&&f.contentDocument}catch(e){}return !!d&&d.readyState==='complete'&&!!d.body&&!!d.body.childElementCount&&!d.querySelector('video,audio,canvas,iframe')};   // 會動、會出聲的不留
  for(const now of kpFrames(q)){
    const f=good(now)?now:now.parentElement.querySelector(':scope>.kpcover');if(!good(f))continue;   // 新的還沒載好就又離開：留蓋著的那一頁
    f.classList.remove('kpcover');for(const x of [...KP.park.children])if(x.dataset.kp===S.p&&x.src===f.src)x.remove();
    const w=f.offsetWidth||900,h=f.offsetHeight||700;f._fl=1;f.dataset.kp=S.p;f.style.width=w+'px';f.style.height=h+'px';
    try{KP.park.moveBefore(f,null)}catch(e){f.remove()}}
  while(KP.park.children.length>6)KP.park.firstElementChild.remove()}
const kpSc=f=>{try{const d=f.contentDocument;return d.scrollingElement||d.documentElement}catch(e){return null}};
const renderData64=renderData;
renderData=function(){if(S.dataMode!=='docs')kpPark('#dBody iframe');return renderData64.apply(this,arguments)};   // 規格書和美術資產共用一塊地方：換過去之前先把文件收好
const KP_SEEN=new Set(),frameLoad64=frameLoad;
frameLoad=function(f){   // 每個新的內嵌頁放進畫面時都會走到這裡（v5 的觀察器，在畫出來之前）
  if(f._fl)return;
  const p=f.parentElement,doc=p&&f.src&&f.closest('#tDetail .docwrap,#dBody,#pane-play'),k=S.p+'|'+f.src;
  if(!doc||!KP_SEEN.has(k)){if(doc)KP_SEEN.add(k);return frameLoad64(f)}
  f._fl=1;p.classList.add('fl');   // 看過的不出「載入中」；真的超過 1.5 秒才出
  const t=setTimeout(()=>p.classList.add('loading'),1500);f.addEventListener('load',()=>{clearTimeout(t);p.classList.remove('loading')});
  const o=KP.park&&[...KP.park.children].find(x=>x.dataset.kp===S.p&&x.src===f.src);if(!o||f.offsetWidth<3)return;
  o.classList.add('kpcover');o.style.cssText='left:'+f.offsetLeft+'px;top:'+f.offsetTop+'px;width:'+f.offsetWidth+'px;height:'+f.offsetHeight+'px';
  try{p.moveBefore(o,null)}catch(e){o.remove();return}
  clearTimeout(t);
  const end=()=>{if(o.parentElement!==p)return;const a=kpSc(o),b=kpSc(f);if(a&&b)b.scrollTop=a.scrollTop;setTimeout(()=>{if(o.parentElement===p)o.remove()},200)};
  f.addEventListener('load',()=>setTimeout(end,60),{once:true});setTimeout(()=>{if(o.parentElement===p)o.remove()},8000)};
// ---- 四、按到已經撤回或回過的舊卡：只講原因，不叫人「再試一次」 ----
const zhErr64=zhErr;zhErr=function(e){return /^這張卡已經撤回|^已經回過了/.test(String(e||''))?String(e):zhErr64(e)};
