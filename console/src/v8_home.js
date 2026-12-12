
// ======================= v8 第二階段（12-01）：「總監」首頁＋總覽分頁、各專案的試玩分頁 =======================
// 專案清單改讀 控制台/projects.json（正式頁仍讀 projects.json）。欄位：home（總監首頁）、color、play（試玩網址）。
// 總覽資料只讀靜態檔 控制台/home.json（home_status.py 產生），每 30 秒重抓；抓不到或某一塊沒有就寫「沒有資料」。
// 試玩回饋沿用聊天的送出（POST say）與貼圖上傳，所以主企劃的監看不用改。
const HOME={d:null,okAt:0,err:'',t:0,busy:false};
const PLAY={cur:null,latest:null,list:null,sending:false,note:'',newer:null};

async function boot(){   // 與第四版相同，只是讀 projects.json、沒指定專案時預設進首頁
  sndPaint();
  try{const r=await fetch('projects.json?t='+Date.now(),{cache:'no-store'});PROJECTS=(await r.json()).filter(p=>p&&p.path)}catch(e){PROJECTS=[]}
  if(!PROJECTS.length){document.querySelector('.chat').appendChild(emptyBox('還沒有設定專案','請在 控制台/projects.json 加上專案。'));return}
  try{const r=await fetch('/__console/'+enc(PROJECTS[0].path)+'/owner',{cache:'no-store'});if(r.ok){const o=await r.json();if(o&&o.owner)OWNER=String(o.owner)}}catch(e){}  // 工作單 19：本人的顯示名
  PROJECTS.sort((a,b)=>(!!b.home)-(!!a.home));
  const bar=$('projs'),sel=$('projSel');
  for(const p of PROJECTS){
    const b=el('button','proj',p.name||p.path);b.dataset.p=p.path;b.onclick=()=>switchProject(p.path);bar.appendChild(b);
    const o=el('option','',p.name||p.path);o.value=p.path;sel.appendChild(o);
  }
  if(sel._f&&sel._f.refresh)try{sel._f.refresh()}catch(e){}
  sel.onchange=()=>switchProject(sel.value);
  const h=/[#&]p=([^&]*)/.exec(location.hash),want=h?decodeURIComponent(h[1]):'';
  const home=PROJECTS.find(p=>p.home)||PROJECTS[0];
  switchProject(PROJECTS.some(p=>p.path===want)?want:home.path);
  addEventListener('hashchange',()=>{const m=/[#&]p=([^&]*)/.exec(location.hash);const w=m&&decodeURIComponent(m[1]);if(w&&w!==S.p&&PROJECTS.some(p=>p.path===w))switchProject(w)});
}

// ---- 分頁：總覽（只有首頁專案）、試玩（有 play 的專案） ----
PANES.push('home','play');
{const tabs=$('tabs'),stage=document.querySelector('.stage');
 const mk=(k,t)=>{const b=el('button','tab',t);b.dataset.tab=k;b.setAttribute('role','tab');b.hidden=true;b.onclick=()=>setTab(k);return b};
 const th=mk('home','總覽'),tp=mk('play','試玩');tabs.insertBefore(th,tabs.firstChild);tabs.querySelector('[data-tab="todo"]').after(tp);
 const w=el('button','mini v8wide','放大遊戲');w.id='v8wide';w.type='button';w.hidden=true;w.title='把左邊的對話收起來，遊戲畫面變大';
 w.onclick=()=>v8Wide(!$('app').classList.contains('v8w'));tabs.appendChild(w);
 for(const k of ['home','play']){const p=el('div','pane flush');p.id='pane-'+k;stage.appendChild(p)}}
const hasHome=()=>!!(PROJ&&PROJ.home),hasPlay=()=>!!(PROJ&&PROJ.play);
function v8Wide(on){$('app').classList.toggle('v8w',!!on);$('v8wide').textContent=on?'顯示對話':'放大遊戲'}
function v8TabsPaint(){
  const th=document.querySelector('.tab[data-tab="home"]'),tp=document.querySelector('.tab[data-tab="play"]');
  if(th)th.hidden=!hasHome();if(tp)tp.hidden=!hasPlay();
  const w=$('v8wide');if(w)w.hidden=true; // 12-03 本人：跟試玩列的「全螢幕」、聊天欄的「收合聊天」功能重疊，拿掉
  if(S.tab!=='play')v8Wide(false);
}
const setTab8=setTab;
setTab=function(t,k){
  if((t==='home'&&!hasHome())||(t==='play'&&!hasPlay()))t='todo';
  setTab8(t,k);v8TabsPaint();
  if(t==='home')homeRender();
  if(t==='play')playRender();
};
const switch8b=switchProject;
switchProject=function(path){
  if(path===S.p)return;
  PLAY.cur=null;PLAY.latest=null;PLAY.list=null;PLAY.note='';PLAY.newer=null;
  switch8b(path);
  if(hasHome()&&S.tab!=='home')setTab('home');else v8TabsPaint();
  $('input').placeholder=hasHome()?'跟總監說…':'跟主企劃說…';
};
// 任務監控：總監首頁沒有人掛 console_watch 時（alive.json 從沒寫過）不算「主企劃離線」；一旦有存活訊號就照常列出
const monSum8=monSum;
monSum=function(p){const d=MON.d[p.path];if(p.home&&d&&!d.alive)return null;return monSum8(p)};
const v8Paint0=v8Paint;
v8Paint=function(){v8Paint0();if(hasHome()&&$('v8nm'))$('v8nm').textContent='企劃總監'};

// ---- 總覽 ----
const fmtT=s=>{const t=Date.parse(s||'');if(!isFinite(t))return '';const d=new Date(t),p=n=>String(n).padStart(2,'0');return (d.getMonth()+1)+'/'+d.getDate()+' '+p(d.getHours())+':'+p(d.getMinutes())};
const fmtSec=sec=>sec?fmtT(new Date(sec*1000).toISOString()):'';
// 上次離開的時間：存在這台裝置的瀏覽器裡；離開頁面時更新
const SINCE=(()=>{let v=0;try{v=+localStorage.getItem('v12seen')||0}catch(e){}const first=!v;return {from:first?Date.now()-86400000:v,first}})();
{const mark=()=>{try{localStorage.setItem('v12seen',String(Date.now()))}catch(e){}};addEventListener('pagehide',mark);document.addEventListener('visibilitychange',()=>{if(document.hidden)mark()})}
async function homeLoad(){
  if(HOME.busy)return;HOME.busy=true;
  try{const r=await fetch('home.json?t='+Date.now(),{cache:'no-store'});if(!r.ok)throw new Error('http '+r.status);
    const d=await r.json();if(!d||typeof d!=='object')throw new Error('bad');HOME.d=d;HOME.okAt=Date.now();HOME.err=''}
  catch(e){HOME.err=String(e&&e.message||e)}
  finally{HOME.busy=false}
  if(S.tab==='home')homeRender();
}
function noData(box,when){const n=el('div','v8none','沒有資料');if(when)n.appendChild(el('small','',when));box.appendChild(n)}
function lastTxt(sec){const at=sec&&sec.at||(HOME.d&&HOME.d.generated_at);return at?'上次更新 '+fmtT(at):HOME.warming?'首頁資料準備中（啟動後約一分鐘）':'還沒有取得過資料'}
function homeRender(){
  const pane=$('pane-home');if(!pane||!hasHome())return;
  const sc=pane.querySelector('.v8home')?pane.querySelector('.v8home').scrollTop:0;
  pane.textContent='';const root=el('div','v8home');pane.appendChild(root);
  const d=HOME.d;
  // 頂端一行：資料時間；抓不到或太舊就講清楚
  const head=el('div','v8hhead');
  if(!d){head.appendChild(HOME.warming?el('span','v36warm','首頁資料準備中（啟動後約一分鐘），讀到就會出現'):el('span','v8bad',HOME.err?'總覽資料抓不到（home.json）':'讀取中…'))}
  else{
    const age=Date.now()-Date.parse(d.generated_at||'');
    head.appendChild(el('span','','資料時間 '+fmtT(d.generated_at)+'（每 30 秒重抓一次）'));
    if(HOME.err)head.appendChild(el('span','v8bad','這次沒抓到，下面是上次的資料'));
    else if(isFinite(age)&&age>5*60000)head.appendChild(el('span','v8bad','資料已 '+fmtDur(age)+'沒有更新（home_status.py 沒在跑）'));
  }
  root.appendChild(head);
  const main=el('div','v8hmain'),side=el('div','v8hside');root.appendChild(main);root.appendChild(side);
  // 從你離開到現在（開工清單 A3）：跟上次開著這一頁的時間比，純程式整理
  const SN=d&&d.since;
  if(SN&&SN.ok&&Array.isArray(SN.items)){
    const since=SINCE.from/1000,box=el('section','v12since');
    box.appendChild(el('h3','v8h3','從你上次離開到現在'+(SINCE.first?'（第一次用，先看最近 24 小時）':'（'+fmtT(new Date(SINCE.from).toISOString())+' 之後）')));
    let any=false;
    for(const p of SN.items){
      const b=(p.builds||[]).filter(x=>x.t>since),a=(p.assets||[]).filter(x=>x.t>since),c=(p.commits||[]).filter(t=>t>since);
      const pj=(d.projects&&d.projects.items||[]).find(x=>x.key===p.key),w=pj&&pj.waiting||0;
      if(!b.length&&!a.length&&!c.length&&!w)continue;any=true;
      const target=PROJECTS.find(x=>x.path===p.console),row=el('div','row'+(target?' go':''));
      if(target){row.tabIndex=0;row.setAttribute('role','button');row.onclick=e=>{if(e.target.tagName!=='A')switchProject(target.path)}}
      row.appendChild(el('b','',p.name));
      const bits=el('span','bits');
      if(w)bits.appendChild(el('em','w',w+' 件等你'));
      if(b.length)bits.appendChild(el('em','',b.length+' 個新版可以玩'));
      if(a.length)bits.appendChild(el('em','',a.length+' 張新圖'));
      if(c.length)bits.appendChild(el('em','dim',c.length+' 筆修改'));
      row.appendChild(bits);
      if(b.length){const last=b[b.length-1],l=el('div','note');const lk=el('a','','玩最新這一版');lk.href=last.url;lk.target='_blank';lk.rel='noopener';l.appendChild(lk);if(last.note)l.appendChild(document.createTextNode('　'+last.note));row.appendChild(l)}
      box.appendChild(row);
    }
    // 12-05 盤點第 3 件：專案清單讀不到時，等你件數是「不知道」，不是 0；不可以寫「沒有事情等你」
    const PW=d&&d.projects,pwOk=!!(PW&&PW.ok&&Array.isArray(PW.items));
    if(!pwOk)box.appendChild(el('div','none','等你處理的件數讀不到（'+lastTxt(PW)+'），先到各專案的待我處理看'));
    else if(!any)box.appendChild(el('div','none','沒有新東西，也沒有事情等你'));
    main.appendChild(box);
  }
  // 進行中的專案
  const P=d&&d.projects;
  main.appendChild(el('h3','v8h3','進行中的專案（點進去就是那一案的頁面）'));
  if(!P||!P.ok||!Array.isArray(P.items))noData(main,lastTxt(P));
  else if(P.panes_error){const n=el('div','v8none','各格狀態讀不到，等你件數照常');n.appendChild(el('small','',P.panes_error+'・'+lastTxt(P)));main.appendChild(n)}
  else for(const p of P.items){
    const target=PROJECTS.find(x=>x.path===p.console);
    const c=el('div','v8pcard'+(target?' go':''));c.style.setProperty('--c',p.color||'#737d8d');
    if(target){c.tabIndex=0;c.setAttribute('role','button');c.onkeydown=e=>{if(e.key==='Enter')switchProject(target.path)}}
    const nm=el('div','nm');nm.appendChild(el('i'));nm.appendChild(el('span','',p.name||p.key));if(p.role)nm.appendChild(el('small','',p.role));c.appendChild(nm);
    c.appendChild(el('div','st',p.status||(p.console?'':'沒有接中控台')));
    const go=el('div','gol');
    if(p.waiting!=null){const n=el('em','n v8n',String(p.waiting));n.title='等你處理 '+p.waiting+' 件';if(!p.waiting)n.classList.add('zero');go.appendChild(n)}
    if(target)go.appendChild(el('span','','進入 →'));c.appendChild(go);
    const ps=el('div','panes');
    if(!p.panes||!p.panes.length)ps.appendChild(el('span','v8faint','沒有開著的格子'));
    for(const x of p.panes||[]){const s=el('span');s.title=x.pane+'：'+({busy:'工作中',idle:'閒著',shell:'待命，掛著背景程式',waiting:'等指示（等本人回覆或核准，那格停著）',error:'上一輪沒正常結束'}[x.state]||x.state)+(x.idle_min!=null?'；'+x.idle_min+' 分鐘沒動':'')+(x.reported_at?'；最後回報 '+Math.max(0,Math.round((Date.now()/1000-x.reported_at)/60))+' 分鐘前':'')+(x.account?'；帳號 '+x.account:'')+(x.model?'；'+x.model:'');
      s.appendChild(el('i','d '+(x.state==='busy'?'busy':x.state==='shell'?'sh':x.state==='waiting'?'wait':'')));s.appendChild(document.createTextNode(x.label));ps.appendChild(s)}
    c.appendChild(ps);
    if(target)c.onclick=()=>switchProject(target.path);
    main.appendChild(c);
  }
  if(P&&P.ok){const n=(P.items||[]).reduce((a,p)=>a+(p.panes||[]).length,0);main.appendChild(el('div','v8foot',P.backend==='jobs'?'開著的工作 '+n+' 件。':'卡片上共 '+n+' 格開著；全部開著的格子 '+(P.running_total??'?')+' 格（含產圖工作室、總監'+((P.unlisted||[]).length?'、沒登記專案的格子':'')+'）。'))}  // 工作單 20：jobs 模式不寫這台 Herdr 的格子組成
  // GitHub 與 Linear 的狀態（開工清單 B6，只讀）
  const X=d&&d.external;
  if(X&&X.ok&&Array.isArray(X.items))for(const it of X.items){
    const pj=(d.projects&&d.projects.items||[]).find(x=>x.key===it.key),box=el('section','v12ext');
    const prs=it.prs||[],iss=it.issues||[],doing=iss.filter(x=>x.started);
    box.appendChild(el('h3','v8h3',(pj?pj.name:it.key)+'：'+prs.length+' 個 PR 開著・'+doing.length+' 張工單進行中・'+(iss.length-doing.length)+' 張待辦'));
    for(const e of it.errors||[])box.appendChild(el('div','v8bad',e));
    const list=el('div','list');
    // 本人12-04 12:32：每一列寫出時間、建立的人、有沒有指定人；點一下展開內容，再點收起來（展開狀態在重畫時保留）
    window.V13X=window.V13X||new Set();
    const line=(tag,title,state,x,isPR)=>{
      const id=it.key+'|'+tag,to=isPR?[...(x.to||[]),...(x.reviewers||[]).map(r=>r+'（審查）')].filter(Boolean):(x.who?[x.who]:[]);
      const w=el('div','v13x'+(V13X.has(id)?' open':''));
      const a=el('button','row');a.type='button';a.setAttribute('aria-expanded',String(V13X.has(id)));
      a.appendChild(el('i','',tag));a.appendChild(el('span','t',title));a.appendChild(el('em','',state));
      const meta=el('small','');meta.appendChild(document.createTextNode((x.by||'不明')+' → '));meta.appendChild(el('b',to.length?'':'none',to.length?'@'+to.join('、@'):'沒指定人'));
      meta.appendChild(document.createTextNode('・'+fmtT(x.updated)));a.appendChild(meta);w.appendChild(a);
      const dt=el('div','v13xd');
      const facts=[['建立',(x.by||'不明')+'，'+fmtT(x.created)],['最後更新',fmtT(x.updated)],[isPR?'指定與審查':'指定給',to.length?to.join('、'):'沒指定人']];
      if(x.priority&&x.priority!=='No priority')facts.push(['優先',x.priority]);if((x.labels||[]).length)facts.push(['標籤',x.labels.join('、')]);
      const fl=el('div','f');for(const [k,v] of facts){const s=el('span');s.appendChild(el('u','',k));s.appendChild(document.createTextNode(v));fl.appendChild(s)}dt.appendChild(fl);
      dt.appendChild(el('pre','',x.desc?(x.desc+(x.desc.length>=2500?'\n……（內容太長，其餘請到原站看）':'')):'（沒有寫內容）'));
      const lk=el('a','',isPR?'到 GitHub 看這個 PR':'到 Linear 看這張工單');lk.href=x.url;lk.target='_blank';lk.rel='noopener';dt.appendChild(lk);
      w.appendChild(dt);
      a.onclick=()=>{const o=!V13X.has(id);o?V13X.add(id):V13X.delete(id);w.classList.toggle('open',o);a.setAttribute('aria-expanded',String(o))};
      list.appendChild(w)};
    for(const x of prs)line('PR #'+x.n,x.title,x.state,x,true);
    for(const x of doing.slice(0,8))line(x.id,x.title,x.state,x,false);
    if(list.childElementCount)box.appendChild(list);
    if(doing.length>8)box.appendChild(el('small','v8faint','還有 '+(doing.length-8)+' 張進行中的工單沒列出'));
    main.appendChild(box)}
  // 封存
  const A=d&&d.archive,off=X=>!!X&&X.configured===false;   // 12-09：這台沒設定的區塊整區不顯示（別人的電腦不出現我們這台的東西）
  if(!off(A)){main.appendChild(el('h3','v8h3 gap','封存專案'+(A&&A.ok&&A.items?'（'+A.items.length+' 個）':'')));
  if(!A||!A.ok||!Array.isArray(A.items)||!A.items.length)noData(main,lastTxt(A));
  else{const w=el('div','v8arch');for(const a of A.items)w.appendChild(el('span',a.key?'key':'',a.name));main.appendChild(w)}}
  // 額度
  const U=d&&d.usage,sq=el('section');sq.appendChild(el('h3','v8h3','USAGE'));if(!off(U))side.appendChild(sq);
  if(off(U)){}else if(!U||!U.ok||!Array.isArray(U.accounts)||!U.accounts.length)noData(sq,lastTxt(U));
  else{const now=Date.now()/1000;
    // 12-03 本人：簡單的用量監控，5h 與 7d 永遠各一列，字越少越好
    const short=s=>{if(!(s>0))return '';const m=Math.round(s/60);if(m<60)return m+'m';const h=Math.floor(m/60);if(h<48)return h+'h '+(m%60)+'m';return Math.floor(h/24)+'d '+(h%24)+'h'};
    const tb=el('div','v11u');
    for(const a of U.accounts){
      const head=el('div','h');head.appendChild(el('b','',a.name));
      const n=Array.isArray(a.panes)?a.panes.length:0;const pc=el('span','',n+' panes');
      pc.title=n?a.panes.map(x=>x.label+(x.model?' · '+x.model:'')).join('\n'):'';head.appendChild(pc);tb.appendChild(head);
      // 盤點第 4 件（總監 12-05）：每個帳號標自己的資料時間；超過 15 分鐘沒更新就寫出來、條變淡，不把舊的 % 當現況
      const age=a.updated?now-a.updated:null,stale=age==null||age>15*60;
      if(stale){const w=el('div','v35old',a.updated?fmtSec(a.updated)+' 的資料，之後沒更新':'這個帳號沒有資料時間');w.title='usage.json 裡這個帳號要它的狀態列重畫才會更新（例如格子都停了就不會更新）；數字是那時候的';tb.appendChild(w)}
      const row=(label,pct,reset)=>{
        const has=typeof pct==='number',old=has&&reset&&reset<now,r=el('div','r'+(stale?' v35s':''));
        r.appendChild(el('span','k',label));
        const bar=el('div','bar'),i=el('i');const v=has&&!old?Math.max(0,Math.min(100,pct)):0;i.style.width=v+'%';if(v>=75)i.classList.add('hot');else if(v>=50)i.classList.add('warm');bar.appendChild(i);r.appendChild(bar);
        r.appendChild(el('b','',!has?'n/a':old?'—':pct+'%'));
        r.appendChild(el('small','',!has?'':old?'已重置':'↻ '+short(reset-now)));
        if(!has)r.title='這個帳號的系統沒有回報這一項';else if(old)r.title='重置時間已過，之後還沒有新的用量資料（不是 0%，是不知道）';
        return r};
      tb.appendChild(row('5h',a.five_pct,a.five_resets_at));
      tb.appendChild(row('7d',a.week_pct,a.resets_at));
    }
    sq.appendChild(tb);
    const newest=Math.max(0,...U.accounts.map(a=>a.updated||0));if(newest)sq.appendChild(el('small','v8faint','updated '+fmtSec(newest)));
    if(Array.isArray(U.unassigned)&&U.unassigned.length){const w=el('small','v8faint','沒登記帳號的格子：'+U.unassigned.map(x=>x.pane).join('、'));w.style.display='block';sq.appendChild(w)}}
  // 今天各專案用了多少（開工清單 A7）：占比是估計值
  const C=d&&d.cost;
  if(C&&C.ok&&Array.isArray(C.items)&&C.items.length){const sc2=el('section');sc2.appendChild(el('h3','v8h3','TODAY BY PROJECT'));side.appendChild(sc2);
    const tb=el('div','v11u v11pj');
    for(const x of C.items.filter(x=>x.pct>=1).slice(0,7)){const r=el('div','r');const k=el('span','k',x.project);k.title=x.project;r.appendChild(k);
      const bar=el('div','bar'),i=el('i');i.style.width=x.pct+'%';bar.appendChild(i);r.appendChild(bar);r.appendChild(el('b','',x.pct+'%'));tb.appendChild(r)}
    sc2.appendChild(tb);const n=el('small','v8faint','estimate, all accounts');n.title='從各格對話紀錄的用量算出來的估計占比：輸出與高階模型加權。不是帳單金額';n.style.display='block';sc2.appendChild(n)}
  // 本機狀態（本人12-03）：沿用 USAGE 的列樣式
  const M=d&&d.machine,sm=el('section');sm.appendChild(el('h3','v8h3','THIS PC'));side.appendChild(sm);
  if(!M||!M.ok)noData(sm,lastTxt(M));
  else{const tb=el('div','v11u v11pc');
    const row=(label,used,total,unit,note)=>{const r=el('div','r');r.appendChild(el('span','k',label));
      const v=total>0?Math.max(0,Math.min(100,Math.round(100*used/total))):0;const bar=el('div','bar'),i=el('i');i.style.width=v+'%';if(v>=85)i.classList.add('hot');else if(v>=70)i.classList.add('warm');bar.appendChild(i);r.appendChild(bar);
      r.appendChild(el('b','',v+'%'));r.appendChild(el('small','',note||(used+'/'+total+unit)));return r};
    if(M.ram_total_gb)tb.appendChild(row('RAM',M.ram_used_gb,M.ram_total_gb,' GB'));
    if(M.gpu)tb.appendChild(row('VRAM',M.gpu.vram_used_gb,M.gpu.vram_total_gb,' GB'));
    if(typeof M.cpu_pct==='number')tb.appendChild(row('CPU',M.cpu_pct,100,'',' '));
    if(M.gpu)tb.appendChild(row('GPU',M.gpu.util_pct,100,'',M.gpu.temp_c+'°C'));
    sm.appendChild(tb);
    if(M.kernel_gb>=8){const k=el('small','v8faint','kernel '+M.kernel_gb+' GB，該重開機了');k.style.display='block';sm.appendChild(k)}
    sm.appendChild(el('small','v8faint','updated '+fmtT(M.at)))}
  // 5090
  const G=d&&d.gpus,sg=el('section');sg.appendChild(el('h3','v8h3',v8GpuTitle(G)));if(!off(G))side.appendChild(sg);
  if(off(G)){}else if(!G||!G.ok||!Array.isArray(G.items))noData(sg,lastTxt(G));
  else for(const g of G.items){
    const c=el('div','v8gpu');const h=el('div','gh');h.appendChild(el('b','',g.name));h.appendChild(el('span',g.online?'on':'off',g.online?'● 在線':'● 離線'));c.appendChild(h);
    if(!g.online)c.appendChild(el('div','',g.error||'連不上'));
    else{
      c.appendChild(el('div','','正在跑：'+(g.running&&g.running.length?g.running.join('、'):'沒有')));
      // B4：有照順序的排隊資料就照順序列（誰先誰後、大約多久後輪到）；沒有就退回只列各專案幾筆
      if(Array.isArray(g.queue)&&g.queue.length){
        const mins=v=>v<1?'馬上':v<90?'約 '+Math.round(v)+' 分後':'約 '+(Math.round(v/6)/10)+' 小時後';
        c.appendChild(el('div','','排隊 '+g.pending_total+' 筆，照順序：'));
        const ol=el('ol','v13q');
        g.queue.forEach(s=>{const li=el('li');li.appendChild(el('b','',s.project));li.appendChild(document.createTextNode(' '+s.n+' 筆'+(typeof s.wait_min==='number'?'，'+mins(s.wait_min)+'輪到':'')));ol.appendChild(li)});
        c.appendChild(ol);
        if(typeof g.all_done_min==='number')c.appendChild(el('small','v8faint','全部跑完'+mins(g.all_done_min).replace(/後$/,'')+'（照最近每筆約 '+(g.avg_sec>=90?Math.round(g.avg_sec/60)+' 分':g.avg_sec+' 秒')+'估）'));
      }else c.appendChild(el('div','','排隊：'+(g.pending&&g.pending.length?g.pending.map(x=>x.project+' '+x.n+' 筆').join('、'):'0 筆')));
      const m=[];if(g.vram_total_gb)m.push('顯存可用 '+g.vram_free_gb+'／'+g.vram_total_gb+' GB');if(g.ram_total_gb)m.push('記憶體可用 '+g.ram_free_gb+'／'+g.ram_total_gb+' GB');
      c.appendChild(el('div','',m.length?m.join('・'):'記憶體：沒有資料'));
    }
    sg.appendChild(c);
  }
  if(G&&G.ok)sg.appendChild(el('div','v8foot','查詢於 '+fmtT(G.at)));
  // 總監的事
  const D=d&&d.duty,sd=el('section','v8duty');sd.appendChild(el('h3','v8h3','總監的事'));side.appendChild(sd);
  if(!D||!D.ok||!Array.isArray(D.items)||!D.items.length)noData(sd,D&&D.ok&&D.updated?'上次更新 '+D.updated:lastTxt(D));
  else{for(const x of D.items){const r=el('div');r.appendChild(el('b','',x.label));r.appendChild(document.createTextNode(x.text));sd.appendChild(r)}
    if(D.updated)sd.appendChild(el('div','v8foot','總監更新於 '+D.updated))}
  root.scrollTop=sc;
}
setInterval(()=>{if(PROJECTS.length&&!document.hidden)homeLoad()},30000);
{const w=setInterval(()=>{if(PROJECTS.length){clearInterval(w);homeLoad()}},300);}
document.addEventListener('visibilitychange',()=>{if(!document.hidden&&PROJECTS.length&&Date.now()-HOME.okAt>30000)homeLoad()});

// ---- 試玩 ----
const playBase=()=>{const u=String(PROJ.play);return u.endsWith('/')?u:u+'/'};
const playVerDir=()=>playBase().replace(/[^/]+\/$/,'版本/');
async function jget(u){try{const r=await fetch(urlOf(u)+(u.includes('?')?'&':'?')+'t='+Date.now(),{cache:'no-store'});return r.ok?await r.json():null}catch(e){return null}}
async function playLoad(){
  const g=gen,base=playBase();
  const v=await jget(base+'version.json');if(g!==gen)return;
  PLAY.latest={commit:(v&&v.commit)||'',time:(v&&v['時間'])||'',changes:(v&&Array.isArray(v['這版改了什麼']))?v['這版改了什麼']:[],url:base,latest:true,ok:!!v};
  if(!PLAY.cur)PLAY.cur=PLAY.latest;
  playDraw();
  // 版本資料夾：列得出來才放進下拉
  let names=[];
  try{const r=await fetch(urlOf(playVerDir())+'?t='+Date.now(),{cache:'no-store'});
    if(r.ok&&/text\/html/.test(r.headers.get('content-type')||'')){const t=await r.text();names=[...t.matchAll(/href="([^"?#/]+)\/"/g)].map(m=>decodeURIComponent(m[1])).filter(n=>/^[0-9a-f]{6,40}$/i.test(n))}}catch(e){}
  if(g!==gen)return;
  const list=[];
  for(const n of names.slice(-30)){if(n===PLAY.latest.commit)continue;const j=await jget(playVerDir()+n+'/version.json');if(g!==gen)return;
    list.push({commit:(j&&j.commit)||n,time:(j&&j['時間'])||'',changes:(j&&Array.isArray(j['這版改了什麼']))?j['這版改了什麼']:[],url:playVerDir()+n+'/'})}
  list.sort((a,b)=>String(b.time).localeCompare(String(a.time)));
  PLAY.list=list;playDraw(true);
}
function playRender(){
  const pane=$('pane-play');if(!pane||!hasPlay())return;
  if(!pane.dataset.built){pane.dataset.built='1';
    pane.innerHTML='<div class="v8play"><div class="game"><div class="ver" id="v8ver"></div><div class="frame" id="v8frame"></div></div>'+
      '<aside class="qa"><h3 class="v8h3">試玩回饋（直接送給主企劃）</h3><textarea id="v8qat" placeholder="玩到哪裡、看到什麼問題，或是哪裡感覺不對"></textarea>'+
      '<label class="ck"><input type="checkbox" id="v8qshot" checked> 附上遊戲現在的畫面</label>'+
      '<div class="qb"><button type="button" class="bad" data-k="有問題">有問題，送出</button><button type="button" class="good" data-k="這版沒問題">這版沒問題</button></div>'+
      '<div class="v8qmsg" id="v8qmsg" hidden></div><h3 class="v8h3 gap">回饋追蹤</h3><div id="v8qal"></div></aside></div>';
    pane.querySelectorAll('.qb button').forEach(b=>b.onclick=()=>playSend(b.dataset.k));
    playLoad();
  }
  playDraw();
}
function playDraw(listOnly){
  const ver=$('v8ver');if(!ver)return;
  const c=PLAY.cur;
  if(!listOnly||!ver.childElementCount){
    ver.textContent='';
    if(!c){ver.appendChild(el('span','','讀取版本資料中…'))}
    else{
      ver.appendChild(el('b','',(c.latest?(PLAY.newer?'目前開著的 ':'最新版 '):'舊版 ')+(c.commit||'（沒有版本號）')));
      ver.appendChild(el('span','vt',c.ok===false?'沒有讀到 version.json':[c.time,(c.changes||[]).join('、')].filter(Boolean).join('・')||'這版沒有寫改了什麼'));
      if(PLAY.newer){const n=PLAY.newer,w=el('span','v36new','有新版 '+n.commit+(n.time?'（'+n.time+'）':'')+(n.changes.length?'：'+n.changes.join('、'):''));
        const b=el('button','','換成新版');b.type='button';b.onclick=playToNewer;w.appendChild(b);ver.appendChild(w)}
    }
    ver.appendChild(el('span','sp'));
    const sel=el('select');sel.id='v8vsel';sel.setAttribute('aria-label','選版本');ver.appendChild(sel);
    const rl=el('button','ghost','重新載入');rl.type='button';rl.onclick=()=>playFrame(true);ver.appendChild(rl);
    const fs=el('button','ghost','全螢幕');fs.type='button';fs.onclick=()=>{const f=$('v8frame');if(f&&f.requestFullscreen)f.requestFullscreen().catch(()=>toast('這個瀏覽器不讓這裡開全螢幕'))};ver.appendChild(fs);
  }
  const sel=$('v8vsel');
  if(sel){const opts=[];if(PLAY.latest)opts.push(PLAY.latest);for(const v of PLAY.list||[])opts.push(v);
    sel.innerHTML='';for(const v of opts){const o=el('option','',v.latest?'最新版 '+(v.commit||''):(v.commit+(v.time?'（'+v.time.slice(5)+'）':'')));o.value=v.url;sel.appendChild(o)}
    if(c)sel.value=c.url;
    sel.onchange=()=>{const v=opts.find(x=>x.url===sel.value);if(v){PLAY.cur=v;PLAY.note='';playDraw();playFrame(true)}}}
  playFrame(false);qaList();qaMsg();
}
// 盤點第 9 件（總監 12-05）：試玩分頁開著時每分鐘重讀 version.json；有新版只出提示、不自動重載（不打斷正在玩的）
async function playCheckNew(){
  if(S.tab!=='play'||document.hidden||!PLAY.latest||!hasPlay())return;
  const g=gen,v=await jget(playBase()+'version.json');if(g!==gen||!v||!v.commit)return;
  if(v.commit===PLAY.latest.commit||(PLAY.newer&&PLAY.newer.commit===v.commit))return;
  PLAY.newer={commit:v.commit,time:v['時間']||'',changes:Array.isArray(v['這版改了什麼'])?v['這版改了什麼']:[]};
  playDraw();
}
async function playToNewer(){PLAY.newer=null;PLAY.cur=null;PLAY.latest=null;PLAY.list=null;PLAY.note='';await playLoad();playFrame(true)}
setInterval(playCheckNew,60000);
document.addEventListener('visibilitychange',()=>{if(!document.hidden)playCheckNew()});
function playFrame(force){
  const box=$('v8frame'),c=PLAY.cur;if(!box||!c)return;
  let f=box.querySelector('iframe');
  if(!f){f=el('iframe');f.title='試玩';f.allow='fullscreen; autoplay';box.appendChild(f)}
  const want=urlOf(c.url);
  if(force||f.dataset.u!==want){f.dataset.u=want;f.src=want+(force?'?r='+Date.now():'')}
}
function qaMsg(){const m=$('v8qmsg');if(!m)return;m.hidden=!PLAY.note;m.textContent=PLAY.note}
// 回饋追蹤（開工清單 A4）：每則回饋一張卡，狀態由 console_feedback.py 每分鐘更新
const FB={items:null,at:0,busy:false};
async function fbLoad(){if(FB.busy||!hasPlay())return;FB.busy=true;const g=gen;
  const d=await jget(playBase().replace(/[^/]+\/$/,'回饋追蹤.json'));FB.busy=false;if(g!==gen)return;
  const next=d&&Array.isArray(d.items)?d.items:[];const ch=JSON.stringify(next)!==JSON.stringify(FB.items);FB.items=next;FB.at=Date.now();if(ch)qaList()}
function fbPlay(build){const hit=[PLAY.latest].concat(PLAY.list||[]).find(v=>v&&v.commit&&(v.commit.startsWith(build)||build.startsWith(v.commit)));
  PLAY.cur=hit||{commit:build,time:'',changes:[],url:playVerDir()+build+'/'};PLAY.note='';playDraw();playFrame(true)}
function qaList(){
  const box=$('v8qal');if(!box)return;box.textContent='';
  if(FB.items===null||Date.now()-FB.at>20000)fbLoad();
  const c=PLAY.cur,key=c&&c.commit?'版本 '+c.commit+'：':'',off=(S.read&&S.read.offset)||0;
  const tracked=new Set((FB.items||[]).map(x=>x.chat_id));
  // 剛送出、追蹤程式還沒收進去的（最多等一分鐘）
  const fresh=CH.lines.filter(m=>m.from==='boss'&&typeof m.text==='string'&&m.text.startsWith('〔試玩回饋')&&!tracked.has(m.id)).slice(-5).reverse();
  for(const m of fresh){const r=el('div','fb');r.appendChild(el('b','wait','已送出'));
    r.appendChild(document.createTextNode(' '+md(m.at)+' '+hm(m.at)+'　'+m.text.replace(/^〔試玩回饋・.+?〕版本 \S+：/,'')));
    r.appendChild(el('span','',(m._o&&m._o<=off?'主企劃已讀':'已送出')+'・編號稍後出現'));box.appendChild(r)}
  const items=(FB.items||[]).slice().reverse();
  if(!items.length&&!fresh.length){box.appendChild(el('div','v8faint','還沒有留過回饋。留了之後每一則都會有編號，這裡看得到誰在做、哪一版修好'));return}
  const cls={'已收到':'wait','處理中':'doing','已修好':'doing','已進版':'good','不處理':'skip','不用處理':'good'};
  for(const x of items){const r=el('div','fb fbt'+(x.status==='已進版'?' ready':''));
    const h=el('div','h');h.appendChild(el('i','',x.id));h.appendChild(el('b',cls[x.status]||'wait',x.kind==='這版沒問題'?'這版沒問題':x.status));
    h.appendChild(el('small','',md(x.at)+' '+hm(x.at)+'・版本 '+x.version));r.appendChild(h);
    if(x.kind!=='這版沒問題')r.appendChild(el('div','t',x.text));
    const line=[];if(x.owner)line.push(x.owner+' 在做');if(x.commit&&x.status!=='已進版')line.push('已修好，等下一版打包');if(x.note)line.push(x.note);
    if(line.length)r.appendChild(el('span','',line.join('・')));
    if(x.status==='已進版'&&x.build){const go=el('button','ghost','玩修好的這一版（'+x.build+'）');go.type='button';go.onclick=()=>fbPlay(x.build);r.appendChild(go)}
    box.appendChild(r)}
}
setInterval(()=>{if(S.tab==='play'&&!document.hidden)fbLoad()},30000);
async function grabShot(){   // 同網域 iframe 裡最大的 canvas；WebGL 沒保留畫面時讀到的是空的，就回報沒附到
  const f=$('v8frame')&&$('v8frame').querySelector('iframe');let doc,win;
  try{doc=f&&f.contentDocument;win=f&&f.contentWindow}catch(e){return {err:'遊戲畫面讀不到（不同網域）'}}
  if(!doc)return {err:'遊戲還沒載入'};
  // 12-03 本人：要拍整個遊戲畫面（介面、技能欄都要在），不是只有戰場那塊；整頁拍不成才退回只拍 canvas
  try{const full=await shotFull(doc,win);if(full){const fb=await new Promise(r=>full.toBlob(r,'image/png'));if(fb)return {file:new File([fb],'試玩畫面_'+(PLAY.cur&&PLAY.cur.commit||'')+'_'+Date.now()+'.png',{type:'image/png'})}}}catch(e){}
  const cs=[...doc.querySelectorAll('canvas')].filter(c=>c.width>0&&c.height>0).sort((a,b)=>b.width*b.height-a.width*a.height);
  if(!cs.length)return {err:'遊戲畫面裡沒有 canvas'};
  const src=cs[0];
  const draw=()=>{const o=document.createElement('canvas');o.width=src.width;o.height=src.height;o.getContext('2d').drawImage(src,0,0);return o};
  let out;
  try{out=await new Promise((res,rej)=>{const t=setTimeout(()=>{try{res(draw())}catch(e){rej(e)}},400);(win.requestAnimationFrame||setTimeout)(()=>{clearTimeout(t);try{res(draw())}catch(e){rej(e)}})})}
  catch(e){return {err:'畫面不能讀取（'+(e&&e.name||'錯誤')+'）'}}
  // 空白判斷：縮成 32x32 看是不是全透明或全同一色
  const s=document.createElement('canvas');s.width=s.height=32;const x=s.getContext('2d');x.drawImage(out,0,0,32,32);
  const px=x.getImageData(0,0,32,32).data;let alpha=0,diff=false;
  for(let i=0;i<px.length;i+=4){alpha+=px[i+3];if(!diff&&(px[i]!==px[0]||px[i+1]!==px[1]||px[i+2]!==px[2]))diff=true}
  if(!alpha||!diff)return {err:'讀到的畫面是空白的（WebGL 畫面沒有保留）'};
  const blob=await new Promise(r=>out.toBlob(r,'image/png'));
  if(!blob)return {err:'畫面轉不成圖片'};
  return {file:new File([blob],'試玩畫面_'+(PLAY.cur&&PLAY.cur.commit||'')+'_'+Date.now()+'.png',{type:'image/png'})};
}
async function playSend(kind){
  const c=PLAY.cur,t=$('v8qat');if(!c||!c.commit){toast('還沒讀到版本號，請稍等或按重新載入');return}
  if(PLAY.sending)return;
  const txt=t.value.trim();
  if(kind==='有問題'&&!txt){toast('請先寫一下哪裡有問題');t.focus();return}
  PLAY.sending=true;const bs=document.querySelectorAll('#pane-play .qb button');bs.forEach(b=>b.disabled=true);
  PLAY.note='';qaMsg();
  const images=[];let note='';
  if($('v8qshot').checked){
    const g=await grabShot();
    if(g.file){const r=await uploadImg(g.file,'chat');if(r&&r.url)images.push(r.url);else note='這次沒附到畫面（圖沒傳上去），文字照常送出。'}
    else note='這次沒附到畫面：'+g.err+'。文字照常送出。';
  }
  const text='〔試玩回饋・'+kind+'〕版本 '+c.commit+'：'+(txt||'（沒有留言）');
  const r=await post('say',images.length?{text,images}:{text});
  PLAY.sending=false;bs.forEach(b=>b.disabled=false);
  if(r){t.value='';PLAY.note=note||(images.length?'已送出，附了 1 張畫面。':'已送出。');toast('試玩回饋已送給主企劃',true)}
  else PLAY.note='沒送出去，打好的字還在，請再按一次。'+(note?' '+note:'');
  qaMsg();
}
const addChat8b=addChat;
addChat=function(lines){addChat8b(lines);if(S.tab==='play'&&lines.some(m=>m.from==='boss'))qaList()};
const receipts8=receipts;
receipts=function(){receipts8();if(S.tab==='play')qaList()};

// 工作單 20：顯卡區塊標題照資料寫（名字最後的型號都一樣時寫「兩台 5090」這種，否則「N 張顯卡」，沒有就「顯卡」）
function v8GpuTitle(G){const it=(G&&Array.isArray(G.items))?G.items:[];if(!it.length)return '顯卡';
  const tok=it.map(g=>((String(g.name||'').match(/[A-Za-z0-9]+$/)||[''])[0]).replace(/^[A-Za-z]+(?=\d)/,''));
  const zh=['','一','兩','三','四','五','六','七','八','九'][it.length]||String(it.length);
  return tok[0]&&tok.every(t=>t===tok[0])?zh+'台 '+tok[0]:it.length+' 張顯卡'}
