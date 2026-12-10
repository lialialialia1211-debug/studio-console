// ======================= v49（12-08 本人 11:45 兩張示意都選「可以」，總監派）：總覽只留兩樣、分頁收成常駐幾個加一個選單 =======================
// 總覽：最上面「要你處理」（件數＋最該先處理的三件），接著每個專案一行；其餘每一塊整塊搬進可展開的一行（原本的按鈕與功能照舊）。
//       檔案整理整塊搬到「備份」分頁（12-09 起放在備份區下面），總覽留一行件數。原本的區塊是其他模組畫的，這裡只搬位置、不重寫內容。
// 分頁列：常駐 總覽、待我處理、交辦、試玩、規格書、美術資產、每日工作、內容日曆（各專案本來有的才出現），其餘收進最右邊的選單
//       （總監頁叫「系統」、其他專案頁叫「更多」）；選單裡有東西要看時旁邊亮數字。分頁代號不變，舊網址 #t=… 照樣開到原本的地方。
//       便利貼不在選單（頂列有按鈕）；開發者待辦併進交辦，交辦上面切「本人交代的／我們自己記的」。
// 手機（第二步）：頂上那排分頁收掉，最下面一排照 iPhone 分頁列：對話（12-05 定在最左）、總覽、待我處理、交辦、更多；
//       「舞台」那顆鈕留著當第一個常駐分頁（舊測試與習慣按它都還能進分頁），其他分頁放「更多」拉起來的清單。
const V49={open:new Set(),menu:false,dt:0,dtAt:0,dtBusy:false,top:null,topAt:0,topBusy:false};
const V49_KEEP=['home','todo','tasks','play','docs','assets','out','mod_calendar'];
const V49_SKIP=['mod_sticky','mod_devtodo','v8wide'];   // 不進選單：便利貼（頂列有）、開發者待辦（在交辦裡）
const v49Wide=()=>!isMobile();
const V49_MOB=['home','todo','tasks','play','docs','out'];   // 手機最下面一排的候選：照順序取這個專案有的前三個

// ---------------- 分頁列 ----------------
{const tabs=$('tabs');
 const sp=el('span','v49sp');tabs.appendChild(sp);
 const b=el('button','v49sys');b.id='v49sys';b.type='button';b.setAttribute('aria-haspopup','menu');b.setAttribute('aria-expanded','false');
 b.onclick=e=>{e.stopPropagation();v49Menu(!V49.menu)};tabs.appendChild(b);
 const m=el('div','v49menu');m.id='v49menu';m.hidden=true;m.setAttribute('role','menu');document.body.appendChild(m);
 document.addEventListener('pointerdown',e=>{if(V49.menu&&!e.target.closest('#v49menu,#v49sys,#v49more'))v49Menu(false)});
 document.addEventListener('keydown',e=>{if(e.key==='Escape'&&V49.menu){v49Menu(false);$('v49sys').focus()}});
 let lw=v49Wide();addEventListener('resize',()=>{if(V49.menu&&v49Wide()!==lw)v49Menu(false);lw=v49Wide()})}
// ---------------- 手機最下面一排 ----------------
// 原本 v8 的兩顆（舞台、對話）留著：對話挪到最左；舞台變成第一個常駐分頁。另加兩個常駐分頁與「更多」。
const V49_ICON={chat:'M4 5h16v11H9l-5 4z',home:'M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z',todo:'M5 12l4 4L19 6',tasks:'M8 6h12M8 12h12M8 18h12M4 6h.01M4 12h.01M4 18h.01',play:'M7 5l12 7-12 7z',docs:'M6 3h9l4 4v14H6zM14 3v5h5',out:'M4 12h12M12 6l6 6-6 6',more:'M5 12h.01M12 12h.01M19 12h.01'};
function v49Ico(k){const ns='http://www.w3.org/2000/svg',s=document.createElementNS(ns,'svg');s.setAttribute('viewBox','0 0 24 24');s.setAttribute('aria-hidden','true');s.classList.add('v49ic');
  const p=document.createElementNS(ns,'path');p.setAttribute('d',V49_ICON[k]||V49_ICON.more);s.appendChild(p);return s}
{const bot=$('bottom'),ch=bot.querySelector('.v8b[data-v8="chat"]'),st=bot.querySelector('.v8b[data-v8="stage"]');
 const mk=(k)=>{const b=el('button','v8b v49b');b.type='button';b.dataset.v8=k;const t=el('span','lb');b.appendChild(t);bot.appendChild(b);return b};
 const pk=el('span','');pk.id='v49park';pk.hidden=true;bot.appendChild(pk);
 const t2=mk('v49t2'),t3=mk('v49t3'),mo=mk('more');mo.id='v49more';mo.setAttribute('aria-haspopup','menu');mo.setAttribute('aria-expanded','false');
 mo.querySelector('.lb').textContent='更多';mo.prepend(v49Ico('more'));
 mo.onclick=e=>{e.stopPropagation();v49Menu(!V49.menu)};
 if(ch){ch.classList.add('v49b');const n=$('mChatN');ch.textContent='';ch.appendChild(v49Ico('chat'));ch.appendChild(el('span','lb','對話'));if(n)ch.appendChild(n)}
 if(st){st.classList.add('v49b');const n=$('mTodoN');if(n)pk.appendChild(n);st.textContent='';st.appendChild(el('span','lb','總覽'))}
 const go=b=>{const k=b.dataset.k;if(!k)return;V49.menu&&v49Menu(false);setMode(k)};
 if(st)st.addEventListener('click',e=>{if(document.body.classList.contains('v49mob')&&st.dataset.k){e.stopImmediatePropagation();go(st)}},true);
 t2.onclick=()=>go(t2);t3.onclick=()=>go(t3)}
function v49BotPaint(items,n){
  const bot=$('bottom');if(!bot||v49Wide())return;
  const park=$('v49park'),tn=$('mTodoN');   // 待我處理的數字元素（別的模組用 id 寫它）換按鈕時先停在這裡，不能掉出畫面
  const st=bot.querySelector('.v8b[data-v8="stage"]'),t2=bot.querySelector('.v49b[data-v8="v49t2"]'),t3=bot.querySelector('.v49b[data-v8="v49t3"]'),mo=$('v49more');
  const ks=v49Bot(),m=$('app').dataset.m,lab=k=>{const b=document.querySelector('#tabs .tab[data-tab="'+k+'"]');return b?v49Label(b):k};
  const cnt=k=>{if(k==='todo')return ($('mTodoN')||{}).textContent||'';const b=document.querySelector('#tabs .tab[data-tab="'+k+'"] .n');return b?b.textContent.trim():''};
  [st,t2,t3].forEach((b,i)=>{if(!b)return;const k=ks[i]||'';b.hidden=!k;
    if(b.dataset.k!==k){b.dataset.k=k;if(tn&&park&&b.contains(tn))park.appendChild(tn);b.textContent='';if(k){b.appendChild(v49Ico(k));b.appendChild(el('span','lb',lab(k)));if(k==='todo'&&$('mTodoN'))b.appendChild($('mTodoN'));else b.appendChild(el('span','n'))}}
    if(k&&k!=='todo'){const x=b.querySelector('.n');if(x){const c=cnt(k);x.textContent=/^\d+$/.test(c)?c:''}}
    const on=!!k&&m!=='chat'&&(viewNow()===k||(k==='tasks'&&S.tab==='mod_devtodo'));b.classList.toggle('v8on',on);b.setAttribute('aria-current',on?'page':'false')});
  if(mo){const cur=m!=='chat'&&!ks.includes(viewNow())&&!(ks.includes('tasks')&&S.tab==='mod_devtodo');mo.classList.toggle('cur',cur);mo.classList.toggle('v8on',cur||V49.menu);
    mo.hidden=!items.length;let x=mo.querySelector('.n');if(!x){x=el('span','n');mo.appendChild(x)}x.textContent=n?String(n):'';
    mo.setAttribute('aria-label','更多'+(n?'，有 '+n+' 件要你看':''))}
  const ch=bot.querySelector('.v8b[data-v8="chat"]');if(ch)ch.classList.toggle('v8on',m==='chat');
}
new MutationObserver(()=>v49Paint()).observe($('app'),{attributes:true,attributeFilter:['data-m']});
function v49Tabs(){return [...document.querySelectorAll('#tabs .tab[data-tab]')]}
function v49InMenu(b){if(!v49Wide())return !V49_SKIP.includes(b.dataset.tab)&&!v49Bot().includes(b.dataset.tab);return !V49_KEEP.includes(b.dataset.tab)&&!V49_SKIP.includes(b.dataset.tab)}
function v49Bot(){const has=k=>!!document.querySelector('#tabs .tab[data-tab="'+k+'"]:not([hidden])');return V49_MOB.filter(has).slice(0,3)}
function v49Count(k){   // 選單裡這一項要你看的數字：分頁本身的數字，備份另外加檔案整理的件數
  const b=document.querySelector('#tabs .tab[data-tab="'+k+'"]');let n=0;
  const s=b&&b.querySelector('.n');if(s&&/^\d+$/.test(s.textContent.trim()))n+=+s.textContent.trim();
  if(k==='backup')n+=v49TidyN();
  return n}
function v49TidyN(){const T=HOME.d&&HOME.d.tidy;if(!T||!T.ok||!hasHome())return 0;return (T.count||0)}
function v49Paint(){
  const wide=v49Wide();document.body.classList.toggle('v49on',wide);document.body.classList.toggle('v49mob',!wide);
  // 手機一開是對話，分頁的顯示與否還沒照這個專案畫過（電腦版在切分頁時畫）；先補畫一次，都是各模組自己的畫法
  if(!wide)for(const f of ['v8TabsPaint','outPaintTab','bkPaintTab','awPaintTab','mdPaintTabs'])if(typeof window[f]==='function')try{window[f]()}catch(e){}
  // 總監頁：總覽分頁不顯示頂端里程碑條與開格那行（總覽裡有同樣資訊）；手機上其他分頁也收掉，內容從上面就開始（總監 12-08）。電腦版其他分頁照舊
  document.body.classList.toggle('v49home',hasHome()&&(S.tab==='home'||!wide));
  const sys=$('v49sys');if(!sys)return;
  const items=v49Tabs().filter(b=>!b.hidden&&v49InMenu(b));
  for(const b of v49Tabs())b.classList.toggle('v49off',wide&&(v49InMenu(b)||V49_SKIP.includes(b.dataset.tab)));
  // 開發者待辦開著時，「交辦」亮著（它現在是交辦的一個篩選）
  const tk=document.querySelector('#tabs .tab[data-tab="tasks"]');if(tk&&S.tab==='mod_devtodo'){tk.classList.add('on');tk.setAttribute('aria-selected','true')}
  sys.hidden=!wide||!items.length;
  const cur=items.find(b=>b.dataset.tab===S.tab),n=items.reduce((a,b)=>a+v49Count(b.dataset.tab),0);
  sys.textContent='';sys.classList.toggle('on',!!cur);
  sys.appendChild(document.createTextNode((hasHome()?'系統':'更多')+(cur?'：'+v49Label(cur):'')+' ▾'));
  if(n){const x=el('span','n',String(n));x.title='選單裡有 '+n+' 件要你看';sys.appendChild(x)}
  sys.setAttribute('aria-label',(hasHome()?'系統':'更多')+'選單'+(n?'，有 '+n+' 件要你看':''));
  v49TkCount();v49BotPaint(items,n);
  if(S.tab==='home'){const dr=document.querySelector('#pane-home .v49doing');if(dr)v49DoingPaint(dr)}
  if(V49.menu)v49MenuFill();
}
const v49Label=b=>[...b.childNodes].filter(x=>x.nodeType===3).map(x=>x.textContent).join('').trim()||b.textContent.trim();
function v49Menu(on){
  V49.menu=!!on;const m=$('v49menu'),b=$('v49sys');if(!m||!b)return;
  b.setAttribute('aria-expanded',String(V49.menu));b.classList.toggle('open',V49.menu);
  const mb=$('v49more');if(mb){mb.setAttribute('aria-expanded',String(V49.menu));mb.classList.toggle('v8on',V49.menu||mb.classList.contains('cur'))}
  if(!V49.menu){m.hidden=true;m.classList.remove('sheet');return}
  v49MenuFill();m.hidden=false;
  if(!v49Wide()){m.classList.add('sheet');m.style.top='';m.style.right='';const f=m.querySelector('button');if(f)f.focus({preventScroll:true});return}
  m.classList.remove('sheet');
  const r=b.getBoundingClientRect();m.style.top=(r.bottom+6)+'px';m.style.right=Math.max(8,innerWidth-r.right)+'px';
  const f=m.querySelector('button');if(f)f.focus({preventScroll:true})}
function v49MenuFill(){
  const m=$('v49menu');m.textContent='';
  m.appendChild(el('div','q',v49Wide()?'不常用的收在這裡；有東西要你看時，'+(hasHome()?'「系統」':'「更多」')+'旁邊會有數字':'更多'));
  for(const b of v49Tabs().filter(b=>!b.hidden&&v49InMenu(b))){
    const k=b.dataset.tab,n=v49Count(k),it=el('button','it'+(S.tab===k?' on':''));it.type='button';it.setAttribute('role','menuitem');
    const d=el('span','d',v49Label(b));if(k==='backup'&&hasHome())d.appendChild(el('small','','含從總覽搬來的檔案整理建議'));it.appendChild(d);
    if(n)it.appendChild(el('span','n',String(n)));
    it.onclick=()=>{v49Menu(false);if(v49Wide())setTab(k);else setMode(k)};m.appendChild(it)}
  const note=[];
  if(v49Wide()&&document.querySelector('#tabs .tab[data-tab="mod_sticky"]:not([hidden])'))note.push('便利貼：用頂列的「便利貼」按鈕');
  if(document.querySelector('#tabs .tab[data-tab="mod_devtodo"]:not([hidden])'))note.push('開發者待辦：在「交辦」裡切「我們自己記的」');
  if(note.length){m.appendChild(el('hr'));const q=el('div','q');note.forEach((t,i)=>{if(i)q.appendChild(el('br'));q.appendChild(document.createTextNode(t))});m.appendChild(q)}
  m.addEventListener('keydown',v49MenuKeys);
}
function v49MenuKeys(e){const bs=[...$('v49menu').querySelectorAll('button')],i=bs.indexOf(document.activeElement);if(!bs.length)return;
  if(e.key==='ArrowDown'){e.preventDefault();bs[(i+1)%bs.length].focus()}else if(e.key==='ArrowUp'){e.preventDefault();bs[(i-1+bs.length)%bs.length].focus()}
  else if(e.key==='Tab'){v49Menu(false)}}
{const a=setTab;setTab=function(t,k){a(t,k);v49Paint();v49TkBar();if(t==='backup')v49TidyFill()}}
// 直接開備份（舊網址、手機從「更多」進來）時總覽還沒畫過，檔案整理那塊還不存在：先在背景畫一次總覽再搬
function v49TidyFill(){if(!hasHome()||!HOME.d)return;if(!document.querySelector('#pane-home .v13tidy, #pane-backup .v49tidy .v13tidy')&&v49TidyN()){try{homeRender()}catch(e){}}else v49TidyMove()}
setInterval(()=>{if(S.tab==='backup')v49TidyFill()},2000);
{const a=switchProject;switchProject=function(p){a(p);V49.menu=false;const m=$('v49menu');if(m)m.hidden=true;v49Paint()}}
addEventListener('resize',()=>v49Paint());
setInterval(v49Paint,2000);   // 各分頁的數字是別的模組非同步寫的；兩秒對一次選單上的數字

// ---------------- 交辦：本人交代的／我們自己記的 ----------------
function v49DtN(){   // 我們自己記的＝開發者待辦頁列的那些：tasks.json 裡有 dev_todo 標記、還沒結案的（含已交辦執行中）。
  // 任務監控那份資料把未交辦（state todo）濾掉了，所以這裡自己讀開了開發者待辦的專案的 tasks.json（每 30 秒）
  if(Date.now()-V49.dtAt>30000)v49DtLoad();return V49.dt}
async function v49DtLoad(){
  if(V49.dtBusy)return;V49.dtBusy=true;V49.dtAt=Date.now();
  try{const m=(typeof MD==='object'&&MD.list||[]).find(x=>x.name==='devtodo');if(!m){V49.dt=0;return}
    const ps=PROJECTS.filter(p=>m.projects.indexOf('*')>=0||m.projects.indexOf(p.path)>=0);let n=0;
    for(const p of ps){try{const r=await fetch('/'+enc(p.path)+'/'+enc(CONSOLE)+'/data/tasks.json?t='+Date.now(),{cache:'no-store'});if(!r.ok)continue;
      const a=await r.json();if(Array.isArray(a))for(const t of a)if(t&&t.dev_todo&&t.state!=='done')n++}catch(e){}}
    const ch=n!==V49.dt;V49.dt=n;if(ch)v49TkCount()}
  finally{V49.dtBusy=false}}
function v49DtOn(){return !!document.querySelector('#tabs .tab[data-tab="mod_devtodo"]:not([hidden])')}
function v49TkAll(){   // 本人交代的＝交辦清單裡還沒結案、不是開發者待辦記下來的
  let n=0;if(typeof tkScope!=='function')return 0;for(const p of tkScope()){const d=MON.d&&MON.d[p.path];if(d&&Array.isArray(d.tasks))for(const t of d.tasks)if(t&&!t.dev_todo&&t.state!=='done'&&t.state!=='todo')n++}return n}
function v49TkCount(){   // 交辦分頁的數字照交辦模組自己的算法（本人 12-08 通過的交辦徽章規則），開發者待辦不加進去；兩個來源的件數寫在交辦最上面那列
  for(const c of document.querySelectorAll('.v49src [data-src]')){const i=c.querySelector('i');if(i)i.textContent=String(c.dataset.src==='dt'?v49DtN():v49TkAll())}
  const sm=document.querySelector('.v49src small');if(sm)sm.textContent='合計 '+(v49TkAll()+v49DtN())+' 件'}
function v49TkBar(){
  if(!v49DtOn()){document.querySelectorAll('.v49src').forEach(x=>x.remove());return}
  const mk=()=>{const w=el('div','v49src');w.setAttribute('role','tablist');w.setAttribute('aria-label','交辦的來源');
    for(const [k,lb,t] of [['tk','本人交代的','tasks'],['dt','我們自己記的','mod_devtodo']]){
      const b=el('button',S.tab===t?'on':'',lb);b.type='button';b.dataset.src=k;b.setAttribute('role','tab');b.setAttribute('aria-selected',String(S.tab===t));
      b.appendChild(el('i','',String(k==='dt'?v49DtN():v49TkAll())));b.onclick=()=>setTab(t);w.appendChild(b)}
    const n=el('small','','合計 '+(v49TkAll()+v49DtN())+' 件');n.title='開發者待辦記下的事交辦出去之後，只算在「我們自己記的」（交辦清單裡也看得到那幾張卡）';w.appendChild(n);return w};
  for(const id of ['pane-tasks','pane-mod_devtodo']){const p=$(id);if(!p)continue;
    const old=p.querySelector(':scope > .v49src');const w=mk();if(old)old.replaceWith(w);else p.prepend(w)}
}
{const a=mdShow;mdShow=function(t){a(t);if(t==='mod_devtodo')v49TkBar()}}
{const a=tkRender;tkRender=function(){a.apply(this,arguments);const p=$('pane-tasks'),r=p&&p.querySelector(':scope > .v48');if(p&&r&&!p.querySelector(':scope > .v49src'))v49TkBar()}}
setInterval(()=>{if(S.tab==='tasks'||S.tab==='mod_devtodo')v49TkBar()},5000);

// ---------------- 檔案整理：搬到備份分頁，放在備份區下面（12-09 總監派：本人手機進備份只看到整理八項，找不到備份） ----------------
function v49TidyMove(){
  const pane=$('pane-backup');if(!pane||!hasHome())return;
  let box=pane.querySelector(':scope > .v49tidy');
  const src=document.querySelector('#pane-home .v13tidy');
  if(!src){if(box&&!v49TidyN())box.remove();return}
  if(!box){box=el('div','v49tidy');if(!pane.querySelector('.v20bk')&&typeof bkPane==='function')bkPane();pane.appendChild(box)}
  box.replaceChildren(src)}

// ---------------- 總覽 ----------------
function v49Det(key,k,sum,warn,nodes,moved){   // 一行，點開是原本那一塊
  const d=el('details','v49row');d.dataset.k=key;d.open=V49.open.has(key);d.ontoggle=()=>{d.open?V49.open.add(key):V49.open.delete(key)};
  const s=el('summary','');s.appendChild(el('span','k',k));s.appendChild(el('span','t',sum));
  if(warn)s.appendChild(el('span','w',warn));if(moved)s.appendChild(el('span','mv',moved));s.appendChild(el('span','chev','›'));d.appendChild(s);
  const b=el('div','v49in');for(const n of nodes)if(n)b.appendChild(n);d.appendChild(b);return d}
function v49Link(k,sum,moved,go){const r=el('button','v49row v49go');r.type='button';r.onclick=go;
  r.appendChild(el('span','k',k));r.appendChild(el('span','t',sum));if(moved)r.appendChild(el('span','mv',moved));r.appendChild(el('span','chev','›'));return r}
const v49H3=(root,re)=>[...root.querySelectorAll('section')].find(s=>{const h=s.querySelector(':scope > h3');return h&&re.test(h.textContent)});
// 「要你處理」的三件：各專案待我處理裡還開著的，決定題優先、等最久的在前（每分鐘讀一次各專案的清單）
async function v49TopLoad(){
  if(V49.topBusy)return;V49.topBusy=true;
  try{const list=[];
    await Promise.all(PROJECTS.filter(p=>!p.readonly).map(async p=>{
      let items=null;
      if(p.path===S.p&&S.loaded)items=S.items;
      else{const u=U[p.path];if(u&&!u.err&&!u.todo)return;
        try{const r=await fetch('/__console/'+enc(p.path)+'/state?chat=999999999&feed=999999999&t='+Date.now(),{cache:'no-store'});if(r.ok){const j=await r.json();items=j.items||null}}catch(e){}}
      for(const i of items||[])if(i&&isOpen(i))list.push({p,i})}));
    const rank=x=>x.i.type==='ask'?0:1;
    list.sort((a,b)=>(rank(a)-rank(b))||String(a.i.created).localeCompare(String(b.i.created)));
    V49.top=list;V49.topAt=Date.now()}
  finally{V49.topBusy=false}
  if(S.tab==='home')homeRender()}
function v49Ago(s){const t=Date.parse(s||'');if(!isFinite(t))return '';const m=(Date.now()-t)/60000;if(m<60)return '等 '+Math.max(1,Math.round(m))+' 分';if(m<1440)return '等 '+Math.round(m/60)+' 小時';return '等 '+Math.floor(m/1440)+' 天'}
function v49TodoSec(){
  const sec=el('section','v49sec v49todo');
  const per=PROJECTS.filter(p=>!p.readonly&&!p.parent).map(p=>({p,n:(U[p.path]&&U[p.path].todo)||0})).filter(x=>x.n);
  const kids=PROJECTS.filter(p=>p.parent).reduce((a,p)=>a+((U[p.path]&&U[p.path].todo)||0),0);
  const tot=per.reduce((a,x)=>a+x.n,0)+kids,err=PROJECTS.some(p=>U[p.path]&&U[p.path].err);
  const hd=el('div','hd');hd.appendChild(el('span','big',String(tot)));hd.appendChild(el('h2','',tot?'件要你處理':'件要你處理，目前都清空了'));
  hd.appendChild(el('span','sub','決定題優先，等最久的在前'));
  const go=el('button','go','待我處理 ›');go.type='button';go.onclick=()=>{const x=per[0];if(x&&x.p.path!==S.p){if(typeof jpProj==='function')jpProj(x.p.path);else switchProject(x.p.path)}else setTab('todo')};hd.appendChild(go);
  sec.appendChild(hd);
  if(per.length>1||kids){const c=el('div','chips');for(const x of per){const b=el('button','chip');b.type='button';b.appendChild(document.createTextNode(x.p.name||x.p.path));b.appendChild(el('b','',String(x.n)));
      b.onclick=()=>{if(x.p.path===S.p)setTab('todo');else if(typeof jpProj==='function')jpProj(x.p.path);else switchProject(x.p.path)};c.appendChild(b)}
    if(kids){const k=el('span','chip','子對話');k.appendChild(el('b','',String(kids)));c.appendChild(k)}
    sec.appendChild(c)}
  if(err)sec.appendChild(el('div','v49warn','有專案的件數這次讀不到，上面可能不是全部'));
  const top=(V49.top||[]).slice(0,3);
  for(const {p,i} of top){const r=el('button','v49it');r.type='button';
    r.appendChild(el('span','tag '+(i.type==='ask'?'':'doc'),TYPE[i.type]||i.type));r.appendChild(el('span','t',i.title||'（沒有標題）'));
    r.appendChild(el('span','m pj',p.name||p.path));r.appendChild(el('span','m',v49Ago(i.created)));r.appendChild(el('span','chev','›'));
    r.onclick=()=>{if(typeof jpGo==='function')jpGo({p:p.path,i:i.id});else{switchProject(p.path);openItem(i.id)}};sec.appendChild(r)}
  if(tot&&!top.length)sec.appendChild(el('div','v49none',V49.top?'這幾件在審圖台（要到那個專案的待我處理看）':'讀取中…'));
  if(Date.now()-V49.topAt>60000)v49TopLoad();
  return sec}
function v49ProjSec(d,root){
  const sec=el('section','v49sec v49proj');const hd=el('div','hd');hd.appendChild(el('h2','','專案現況'));hd.appendChild(el('span','sub','點一行進那一案'));sec.appendChild(hd);
  const P=d&&d.projects,items=(P&&P.ok&&Array.isArray(P.items))?P.items:null;
  const BP=(typeof PN==='object'&&PN.d&&PN.d.by_project)||{};
  const since=root.querySelector('.v12since');
  const row=(o)=>{const r=el('button','v49p'+(o.dim?' dim':''));r.type='button';
    const n=el('span','nm');n.appendChild(el('i','md'+(o.busy?'':' off')));n.appendChild(el('b','',o.name));if(o.role)n.appendChild(el('small','',o.role));r.appendChild(n);
    const ms=el('span','ms');ms.appendChild(el('span','l',o.ms||''));const bar=el('span','bar'),i=el('i');i.style.width=Math.max(0,Math.min(100,o.pct||0))+'%';bar.appendChild(i);if(o.ms)ms.appendChild(bar);r.appendChild(ms);
    r.appendChild(el('span','wait'+(o.wait?'':' z'),o.wait==null?'—':'等你 '+o.wait));
    r.appendChild(el('span','who',o.who||''));
    if(o.extra)r.appendChild(el('span','ex',o.extra));
    r.onclick=o.go;return r};
  const paneTxt=list=>{if(!list||!list.length)return '沒有開著的格子';const b=list.filter(x=>x.state==='busy').length;return '開 '+list.length+' 格，'+(b?b+' 格在做':'沒有在做')};
  const msOf=m=>m&&typeof m.name==='string'?{ms:m.name+(m.total?' '+m.done+'/'+m.total:' '+(m.pct||0)+'%'),pct:m.pct||0}:{};
  const go=path=>()=>{if(typeof jpProj==='function')jpProj(path);else switchProject(path)};
  // 總監自己（總覽所在的專案）
  const me=PROJECTS.find(p=>p.home);
  if(me){let m=null;const c=typeof MS==='object'&&MS.cache&&MS.cache[me.path];if(c&&c.d&&Array.isArray(c.d.milestones)){const x=msCur(c.d.milestones),k=msCalc(x);m={name:x.name,done:k.has?k.n:0,total:k.has?k.t:0,pct:k.pct}}
    const list=BP[me.path]||[];
    sec.appendChild(row(Object.assign({name:me.name||me.path,role:'中控台與營運',wait:(U[me.path]&&U[me.path].todo)||0,busy:list.some(x=>x.state==='busy'),who:paneTxt(list),go:()=>setTab('todo')},msOf(m))))}
  if(!items){sec.appendChild(el('div','v49none','專案清單讀不到（'+lastTxt(P)+'）'));return sec}
  const cards=[...root.querySelectorAll('.v8pcard')];
  items.forEach((p,idx)=>{const t=PROJECTS.find(x=>x.path===p.console);
    const list=p.panes||[],sn=since&&[...since.querySelectorAll('.row')].find(r=>{const b=r.querySelector('b');return b&&b.textContent===p.name});
    const ex=sn?[...sn.querySelectorAll('.bits em:not(.w)')].map(e=>e.textContent).join('・'):'';
    const gate=cards[idx]&&cards[idx].querySelector('.v37gate');
    sec.appendChild(row(Object.assign({name:p.name||p.key,role:p.role,wait:t?((U[t.path]&&U[t.path].todo)??p.waiting):p.waiting,busy:list.some(x=>x.state==='busy'),
      who:paneTxt(list)+(list.length?'：'+list.slice(0,2).map(x=>x.label).join('、')+(list.length>2?'等':''):''),extra:[gate?gate.textContent:'',ex].filter(Boolean).join('・'),go:t?go(t.path):()=>{}},msOf(p.milestone))))});
  for(const q of PROJECTS.filter(x=>x.readonly&&!items.some(p=>p.console===x.path)))
    sec.appendChild(row({name:q.name||q.path,role:'唯讀',dim:true,wait:null,who:'沒有開著的格子',go:go(q.path)}));
  return sec}
// 「總監正在做」那一行：交辦清單的件數。交辦資料比總覽晚到時件數會變，所以跟選單數字一起每兩秒重寫
function v49DoingPaint(r){let g=null;try{g=tkGroups(Date.now())}catch(e){}if(!r||!g)return;
  const late=g.doing.filter(x=>typeof tkLate==='function'&&tkLate(x.t,Date.now())).length;
  r.querySelector('.t').textContent='交辦進行中 '+(g.doing.length+g.sched.length)+' 件・等你決定 '+g.wait.length+' 件'+(g.stuck.length?'・卡住 '+g.stuck.length+' 件':'');
  let w=r.querySelector(':scope > .w');if(late){if(!w){w=el('span','w');r.insertBefore(w,r.querySelector('.mv'))}w.textContent=late+' 件太久沒更新'}else if(w)w.remove()}
function v49Rest(d,root,pick){
  const sec=el('section','v49sec v49rest');
  // 先把夾在別的區塊裡的幾塊拿出來（每日工作卡、總監正在做、備份那一行），免得跟著外層一起被收進別的行
  const outC=root.querySelector('.v13card'),grows=[...root.querySelectorAll('.v9grow')],bkLine=root.querySelector('.v13bk'),rj=root.querySelector('.v13rj');
  for(const n of [outC,...grows,bkLine,rj])if(n)n.remove();
  // 協作
  const co=pick(root.querySelector('.v46top'));
  if(co){const h=co.querySelector('.hd b, h3, h2'),s=h?h.textContent.replace(/^協作：工單與 PR・?/,'').trim():'';sec.appendChild(v49Det('collab','協作',s||'工單與 PR',null,[co],'完整清單收起來'))}
  // 檔案整理 → 備份分頁
  const T=d&&d.tidy,tn=v49TidyN();
  if(T&&T.ok&&(tn||(T.baks||[]).length)){const bk=(T.baks||[]).length;
    sec.appendChild(v49Link('檔案整理',(tn?'有 '+tn+' 項整理建議':'')+(bk?(tn?'・':'')+'散落的備份檔 '+bk+' 組':''),'在「備份」分頁',()=>setTab('backup')))}
  // 帳號用量（＋今天各專案）
  const us=pick(v49H3(root,/^USAGE/)),tp=pick(v49H3(root,/^TODAY BY PROJECT/));
  if(us||tp){const U2=d&&d.usage,acc=U2&&U2.ok&&Array.isArray(U2.accounts)?U2.accounts:[];
    // 跟頂端那排同一個說法（總監 12-08）：頂端寫的是「這一輪（5 小時）」，帳號沒回報 5 小時才寫本週；這一行兩種都寫、標明是哪一種
    const five=acc.filter(a=>typeof a.five_pct==='number'),week=acc.filter(a=>typeof a.week_pct==='number');
    const s=!acc.length?'沒有資料':[five.length?'這一輪（5 小時）'+five.map(a=>a.name+' '+a.five_pct+'%').join('・'):'',week.length?'本週 '+week.map(a=>a.name+' '+a.week_pct+'%').join('・'):''].filter(Boolean).join('；');
    const hot=acc.find(a=>typeof a.week_pct==='number'&&a.week_pct>=90);
    sec.appendChild(v49Det('usage','帳號用量',s,hot?hot.name+' 快用完':null,[us,tp]))}
  // 每日工作（12-08 前叫「對外工作」）
  const oc=pick(outC);
  if(oc){const e=oc.querySelector('em'),sm=oc.querySelector('small');
    sec.appendChild(v49Det('out','每日工作',(e?e.textContent:'')+(sm&&/下一項/.test(sm.textContent)?'・'+sm.textContent.split('下一項：')[1]:''),oc.classList.contains('late')?'有逾時':null,[oc]))}
  // 總監正在做／網站與社群
  // 總監正在做：原本是總監手寫的 home_duty.json，12-03 之後沒更新（總監 12-08：接上真資料或拿掉）→ 改成交辦清單的真資料，點了到交辦
  if(hasHome()&&typeof tkGroups==='function'){let g=null;try{g=tkGroups(Date.now())}catch(e){}
    if(g){const r=v49Link('總監正在做','','在「交辦」分頁',()=>setTab('tasks'));r.classList.add('v49doing');sec.appendChild(r);v49DoingPaint(r)}}
  for(const g of grows){pick(g);const dg=g.querySelector('.v9doing');if(dg)dg.remove();   // 手寫的那一塊不再顯示
    const h=g.querySelector('h3, h4');if(!h||!g.textContent.replace(h.textContent,'').trim())continue;
    const name=h.textContent.trim(),first=g.querySelector('div:not(.v8foot)');
    sec.appendChild(v49Det('grow|'+name,name,(first?[...first.childNodes].map(x=>x.textContent).join(' '):'').slice(0,60)||'點開看',null,[g]))}
  const duty=pick(root.querySelector('.v8duty'));if(duty)sec.appendChild(v49Det('duty','總監的事','點開看',null,[duty]));
  // 電腦與備份（本機、顯卡、備份、落選區）
  const pc=pick(v49H3(root,/^THIS PC/)),gp=pick(v49H3(root,/台 |張顯卡|^顯卡/));
  if(pc||gp){const M=d&&d.machine,G=d&&d.gpus;const bits=[];
    if(G&&G.ok&&Array.isArray(G.items)){const on=G.items.filter(g=>g.online).length,q=G.items.reduce((a,g)=>a+(g.pending_total||0),0);bits.push(v8GpuTitle(G)+(on===G.items.length?' 都在線':' '+on+'/'+G.items.length+' 在線')+(q?'・排隊 '+q+' 筆':'・沒排隊'))}
    if(bkLine)bits.push(bkLine.textContent.split('，')[0]);
    const warn=M&&M.ok&&M.kernel_gb>=8?'本機該重開機':null;
    sec.appendChild(v49Det('pc','電腦與備份',bits.join('・')||'點開看',warn,[pc,bkLine,rj,gp]))}
  // 封存
  const A=d&&d.archive,ah=[...root.querySelectorAll('.v8hmain > h3')].find(h=>/^封存專案/.test(h.textContent)),aw=root.querySelector('.v8arch');
  if(ah||aw){pick(ah);pick(aw);sec.appendChild(v49Det('arch','封存專案',A&&A.ok&&A.items?A.items.length+' 個':'點開看',null,[aw||el('div','v8none','沒有資料')]))}
  return sec}
{const a=homeRender;homeRender=function(){
  a.apply(this,arguments);
  const root=document.querySelector('#pane-home .v8home');if(!root)return;
  v49TidyMove();
  const d=HOME.d,sc=root.scrollTop,used=new Set(),pick=n=>{if(n)used.add(n);return n};
  const head=pick(root.querySelector('.v8hhead')),hero=pick(root.querySelector('.v28hero'));
  const box=el('div','v49box');
  box.appendChild(v49TodoSec());
  box.appendChild(v49ProjSec(d,root));
  const rest=v49Rest(d,root,pick);
  // 原本的專案卡、從你上次離開到現在：內容已經併進上面兩塊；整塊留在「原本的專案卡」裡，找得到
  const since=pick(root.querySelector('.v12since')),cards=[...root.querySelectorAll('.v8hmain .v8pcard')].map(pick),ph=pick([...root.querySelectorAll('.v8hmain > h3')].find(h=>/^進行中的專案/.test(h.textContent))),pf=pick(root.querySelector('.v8hmain > .v8foot'));
  if(cards.length||since)rest.appendChild(v49Det('cards','原本的專案卡','各格狀態、新版與新圖',null,[since,...cards,pf]));
  // 其他沒認出來的區塊：不丟，全部放「其他」
  const left=[...root.querySelectorAll('.v8hmain > *, .v8hside > *')].filter(n=>!used.has(n)&&!n.closest('.v49box')&&n.textContent.trim());
  if(left.length)rest.appendChild(v49Det('other','其他','還有 '+left.length+' 塊',null,left));
  box.appendChild(rest);
  if(head){head.classList.add('v49foot');box.appendChild(head)}
  root.replaceChildren(box);if(hero)hero.remove();
  root.classList.add('v49');root.scrollTop=sc;
}}
// 首頁專案之外的件數變了（每 15 秒 peekAll）也重畫總覽的數字
{const a=badges;badges=function(){a.apply(this,arguments);if(S.tab==='home'&&hasHome()){const r=document.querySelector('#pane-home .v49todo');if(r){const n=v49TodoSec();r.replaceWith(n)}const q=document.querySelector('#pane-home .v49proj');if(q&&HOME.d){const n=v49ProjSec(HOME.d,document.querySelector('#pane-home .v8home'));q.replaceWith(n)}const dr=document.querySelector('#pane-home .v49doing');if(dr)v49DoingPaint(dr)}}}
v49Paint();
