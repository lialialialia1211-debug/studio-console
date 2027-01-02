
// ======================= v8 第二階段（12-01）：「總監」首頁＋總覽分頁、各專案的試玩分頁 =======================
// 專案清單改讀 控制台/projects.json（正式頁仍讀 projects.json）。欄位：home（總監首頁）、color、play（試玩網址）。
// 總覽資料只讀靜態檔 控制台/home.json（home_status.py 產生），每 30 秒重抓；抓不到或某一塊沒有就寫「沒有資料」。
// 試玩回饋沿用聊天的送出（POST say）與貼圖上傳，所以主企劃的監看不用改。
const HOME={d:null,okAt:0,err:'',t:0,busy:false};
const PLAY={cur:null,latest:null,list:null,newer:null};

async function boot(){   // 與第四版相同，只是讀 projects.json、沒指定專案時預設進首頁
  sndPaint();
  try{const r=await fetch('projects.json?t='+Date.now(),{cache:'no-store'});const all=(await r.json()).filter(p=>p&&p.path);SPLITS=all.filter(p=>p.split===true&&p.parent);PROJECTS=all.filter(p=>p.split===undefined&&!p.parent&&p.archived!==true)}catch(e){PROJECTS=[]}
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
  if(t==='play')playRender(); else PCHIP.off='';
  playChip();
};
const switch8b=switchProject;
switchProject=function(path){
  if(path===S.p)return;
  PLAY.cur=null;PLAY.latest=null;PLAY.list=null;PLAY.newer=null;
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
  // 12-14：總覽、格子狀態、帳號用量三處共用一次讀取（v52_netslim.js 的 homeGet）
  try{const d=await homeGet();if(!d||typeof d!=='object')throw new Error('bad');HOME.d=d;HOME.okAt=Date.now();HOME.err=''}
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
  const off=X=>!!X&&X.configured===false;   // 12-09：這台沒設定的區塊整區不顯示（別人的電腦不出現我們這台的東西）
  // 本機狀態（本人12-03）：沿用 USAGE 的列樣式
  const M=d&&d.machine,sm=el('section','v49pc');sm.appendChild(el('h3','v8h3','THIS PC'));side.appendChild(sm);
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
  const G=d&&d.gpus,sg=el('section','v49gpu');sg.appendChild(el('h3','v8h3',v8GpuTitle(G)));if(!off(G))side.appendChild(sg);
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
    pane.innerHTML='<div class="v8play"><div class="game"><div class="ver" id="v8ver"></div><div class="frame" id="v8frame"></div></div></div>';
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
    const sh=el('button','ghost','拍畫面放進對話');sh.type='button';sh.title='把遊戲現在的畫面放進右邊的對話，寫一句再送';sh.onclick=()=>playShot(sh);ver.appendChild(sh);
    const fs=el('button','ghost','全螢幕');fs.type='button';fs.onclick=()=>{const f=$('v8frame');if(f&&f.requestFullscreen)f.requestFullscreen().catch(()=>toast('這個瀏覽器不讓這裡開全螢幕'))};ver.appendChild(fs);
  }
  const sel=$('v8vsel');
  if(sel){const opts=[];if(PLAY.latest)opts.push(PLAY.latest);for(const v of PLAY.list||[])opts.push(v);
    sel.innerHTML='';for(const v of opts){const o=el('option','',v.latest?'最新版 '+(v.commit||''):(v.commit+(v.time?'（'+v.time.slice(5)+'）':'')));o.value=v.url;sel.appendChild(o)}
    if(c)sel.value=c.url;
    sel.onchange=()=>{const v=opts.find(x=>x.url===sel.value);if(v){PLAY.cur=v;playDraw();playFrame(true)}}}
  playFrame(false);playChip();
}
// 盤點第 9 件（總監 12-05）：試玩分頁開著時每分鐘重讀 version.json；有新版只出提示、不自動重載（不打斷正在玩的）
async function playCheckNew(){
  if(S.tab!=='play'||document.hidden||!PLAY.latest||!hasPlay())return;
  const g=gen,v=await jget(playBase()+'version.json');if(g!==gen||!v||!v.commit)return;
  if(v.commit===PLAY.latest.commit||(PLAY.newer&&PLAY.newer.commit===v.commit))return;
  PLAY.newer={commit:v.commit,time:v['時間']||'',changes:Array.isArray(v['這版改了什麼'])?v['這版改了什麼']:[]};
  playDraw();
}
async function playToNewer(){PLAY.newer=null;PLAY.cur=null;PLAY.latest=null;PLAY.list=null;await playLoad();playFrame(true)}
setInterval(playCheckNew,60000);
document.addEventListener('visibilitychange',()=>{if(!document.hidden)playCheckNew()});
function playFrame(force){
  const box=$('v8frame'),c=PLAY.cur;if(!box||!c)return;
  let f=box.querySelector('iframe');
  if(!f){f=el('iframe');f.title='試玩';f.allow='fullscreen; autoplay';box.appendChild(f)}
  const want=urlOf(c.url);
  if(force||f.dataset.u!==want){f.dataset.u=want;f.src=want+(force?'?r='+Date.now():'')}
}
// 12-25（本人 13:37 通過）：試玩回饋併進對話。在試玩分頁說的話，前面自動帶〔試玩版本 xxx〕；不想帶按 ×，換分頁或換版本再回來就又會帶
// 舊的回饋卡與紀錄（回饋追蹤.json、console_feedback.py）照舊留著，只是這裡不再畫
const PCHIP={off:'',el:null,shot:false};
const playVer=()=>S.tab==='play'&&hasPlay()&&PLAY.cur&&PLAY.cur.commit?PLAY.cur.commit:'';
function playTag(){const v=playVer();return v&&PCHIP.off!==v?'〔試玩版本 '+v+'〕':''}
function playChip(){
  if(!PCHIP.el){PCHIP.el=el('div','v8chip');cextra.before(PCHIP.el)}
  const e=PCHIP.el;e.textContent='';e.hidden=!playTag();if(e.hidden)return;
  e.appendChild(el('span','','會帶上試玩版本 '+playVer()));
  const x=el('button','','×');x.type='button';x.title='這次不帶版本';x.setAttribute('aria-label','不帶試玩版本');x.onclick=()=>{PCHIP.off=playVer();playChip()};e.appendChild(x)}
async function playShot(b){
  if(PCHIP.shot)return;PCHIP.shot=true;b.disabled=true;b.textContent='拍畫面中…';const g=gen,r=await grabShot();
  PCHIP.shot=false;b.disabled=false;b.textContent='拍畫面放進對話';if(g!==gen)return;
  if(!r.file){toast('這次沒拍到：'+r.err+'。可以自己截圖貼進對話');return}
  addFiles([r.file]);if(isMobile())setMode('chat');input.focus()}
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

// 工作單 20：顯卡區塊標題照資料寫（名字最後的型號都一樣時寫「兩台 5090」這種，否則「N 張顯卡」，沒有就「顯卡」）
function v8GpuTitle(G){const it=(G&&Array.isArray(G.items))?G.items:[];if(!it.length)return '顯卡';
  const tok=it.map(g=>((String(g.name||'').match(/[A-Za-z0-9]+$/)||[''])[0]).replace(/^[A-Za-z]+(?=\d)/,''));
  const zh=['','一','兩','三','四','五','六','七','八','九'][it.length]||String(it.length);
  return tok[0]&&tok.every(t=>t===tok[0])?zh+'台 '+tok[0]:it.length+' 張顯卡'}
