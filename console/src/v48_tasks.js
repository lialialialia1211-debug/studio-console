// ======================= v48：交辦清單（12-07 本人 03:33 同意示意，總監派）=======================
// 「交辦」分頁（待我處理右邊、帶數字）：等你／進行中（含排定）／卡住／今天完成；點一張開右側 sheet（手機從下面拉起）。
// 資料：讀的跟任務監控同一份（v7_monitor 的 MON.d，每 30 秒；總監頁看所有專案，其他專案頁只看自己）；
//       已完成的歸檔與寫入走 /__mods/tasks/api/（標完成、確認、問一下進度、改成等你；身分照中控台規則：本人／本機）。
// 「看原話」只在那件工作自己的專案對話裡找那一則（別的專案的工作先切到那個專案，不在這裡顯示別的專案的對話）。
// 頂列任務鈕改回只講主企劃在不在線，點了到這個分頁（總監 12-07 第 6 點）。
PANES.push('tasks');
{const tabs=$('tabs'),stage=document.querySelector('.stage');
 const b=el('button','tab','交辦');b.dataset.tab='tasks';b.setAttribute('role','tab');b.appendChild(el('span','n','')).id='tkN';b.onclick=()=>setTab('tasks');
 const todo=tabs.querySelector('[data-tab="todo"]');todo.after(b);
 const p=el('div','pane flush');p.id='pane-tasks';stage.appendChild(p)}
const TK={priv:null,seg:'',sel:null,form:null,mv:null,open:{},arch:{q:'',proj:'',from:'',to:'',mine:false,items:null,err:'',busy:false,seq:0,none:false},posting:false};
const TK_KINDS=['提交','合併','檔案','網址','截圖'];
const TK_ST={doing:['doing','進行中'],replied:['doing','你已回覆，等接手'],waiting_zhi:['wait','等你'],blocked:['stuck','卡住'],scheduled:['sched','排定'],done:['done','已完成']};
const tkMulti=()=>typeof hasHome==='function'&&hasHome();
function tkScope(){return (tkMulti()?PROJECTS.filter(p=>!p.readonly):PROJECTS.filter(p=>p.path===S.p))}
const tkName=path=>{const p=PROJECTS.find(x=>x.path===path),n=(p&&(p.name||p.path))||path;return typeof plOf==='function'?plOf(n):n};   // v51：顯示名加代號
const tkMDHM=s=>{const m=/^\d{4}-(\d\d)-(\d\d)T(\d\d:\d\d)/.exec(String(s||''));return m?m[1]+'-'+m[2]+' '+m[3]:''};
const tkCut=(s,n)=>{s=String(s||'').replace(/\s+/g,' ').trim();return s.length>n?s.slice(0,n)+'…':s};
const tkKey=(p,t)=>p+'|'+t.id;
function tkPaneRow(pane){   // 首頁資料（home.json）裡的那一格；沒有首頁資料回 undefined，有資料但找不到回 null
  const H=(typeof PN==='object'&&PN.d)||null;if(!pane||!H||!H.ok||!H.by_project)return undefined;
  for(const list of Object.values(H.by_project))for(const x of list||[])if(x&&x.pane===pane)return x;return null}
function tkAll(){   // [{p,t}]，只含這一頁看得到的專案
  const out=[];for(const p of tkScope()){const d=MON.d[p.path];if(!d)continue;for(const t of d.tasks)out.push({p:p.path,t})}return out}
const tkLate=(t,now)=>monLate(t,now);   // 12-08：有期限的過了期限才算晚，沒期限的 3 小時沒更新（v7_monitor 的 monLate）
// 12-08 交辦徽章（本人 11:54 通過示意 /總監/文件/交辦徽章_示意_1208.html）：
//   等你的分「今天要你做」（期限今天或已過，或等滿 7 天浮上來的 24 小時內）與「有空再說」（預設收起）；
//   不是等你的分「今天到期」（期限今天或已過）與「進行中、還沒到期」（預設收起）。分頁旁的數字只算「不是等你、而且逾期或今天到期」。
const TK_RESURF=24*3600000;
function tkEndToday(now){const d=new Date(now);d.setHours(23,59,59,999);return d.getTime()}
function tkDueBy(t,end){const d=monDue(t);return !!d&&d<=end}
function tkResurf(t,now){const r=monT(t.resurfaced_at);return !!r&&now-r<TK_RESURF}
function tkGroups(now){
  const g={wait:[],wtoday:[],wlater:[],due:[],doing:[],sched:[],stuck:[],done:[]},end=tkEndToday(now);
  for(const x of tkAll()){const s=x.t.state;
    if(s==='waiting_zhi'){g.wait.push(x);(tkDueBy(x.t,end)||tkResurf(x.t,now)?g.wtoday:g.wlater).push(x)}
    else if(s==='doing'||s==='replied')(tkDueBy(x.t,end)?g.due:g.doing).push(x);else if(s==='scheduled')g.sched.push(x);
    else if(s==='blocked')g.stuck.push(x);else if(s==='done'&&now-(monT(x.t.closed_at)||monT(x.t.updated_at))<24*3600000)g.done.push(x)}
  const up=x=>monT(x.t.updated_at)||monT(x.t.opened_at);
  g.doing.sort((a,b)=>(tkLate(b.t,now)-tkLate(a.t,now))||(up(a)-up(b)));
  g.wait.sort((a,b)=>up(a)-up(b));g.stuck.sort((a,b)=>up(a)-up(b));
  const du=x=>monDue(x.t)||9e15,ws=x=>monT(x.t.waiting_since)||monT(x.t.opened_at);
  g.due.sort((a,b)=>du(a)-du(b));g.wtoday.sort((a,b)=>du(a)-du(b));g.wlater.sort((a,b)=>ws(a)-ws(b));
  g.badge=g.due.concat(g.stuck.filter(x=>tkDueBy(x.t,end)));g.overdue=g.badge.some(x=>monDue(x.t)<now);
  g.sched.sort((a,b)=>(monT(a.t.start_at)||9e15)-(monT(b.t.start_at)||9e15));
  g.done.sort((a,b)=>monT(b.t.closed_at)-monT(a.t.closed_at));
  return g}

// ---- 頂列與分頁數字 ----
{const mp48=monPaint;   // 接在原本的後面（頂列收放、舊的監控面板都還掛在它上面），只把頂列鈕的字改成在不在線
monPaint=function(){mp48();
  const {t}=monAll(),b=$('monBtn');
  if(b){let cls,txt,short;
    if(!t.n){cls='idle';txt=short='主企劃'}
    else if(t.off){cls='warn';txt=t.off===t.n&&t.n>1?'主企劃都離線':t.n>1?t.off+' 個專案離線':'主企劃離線';short=t.n>1?t.off+' 個離線':'離線'}
    else{cls='ok';txt=t.n>1?'主企劃都在線':'主企劃在線';short='在線'}
    b.className='mini mon '+cls;b.title='主企劃視窗在不在線；點了到「交辦」看每件事的進度';
    const sp=b.querySelector('span');sp.textContent='';sp.appendChild(el('span','mfull',txt));sp.appendChild(el('span','mshort',short))}
  tkPaint()};}
{const b=$('monBtn');if(b){b.onclick=()=>tkGo();b.removeAttribute('aria-haspopup');b.removeAttribute('aria-expanded')}}
// 頂列鈕已經不開舊面板：舊面板若被別的路徑打開或關上（monOpen／monClose 會設 aria-expanded），頂列鈕不跟著標成展開（52842c0 重測退回）
{const o=monOpen,c=monClose,fix=()=>{const b=$('monBtn');if(b)b.removeAttribute('aria-expanded')};
 monOpen=function(){const r=o.apply(this,arguments);fix();return r};
 monClose=function(){const r=c.apply(this,arguments);fix();return r}}
// 工單（sheet，role=dialog）按 Esc 關掉，焦點回到那張卡（52842c0 重測退回）；有別的對話框或選單開著時不搶
document.addEventListener('keydown',e=>{
  if(e.key!=='Escape'||!TK.sel||(typeof modalN==='number'&&modalN)||document.querySelector('.modal,.ddmenu,.vw'))return;
  const s=document.querySelector('#pane-tasks .v48sheet');if(!s||!s.getClientRects().length)return;
  e.preventDefault();e.stopPropagation();const k=TK.sel;TK.sel=null;TK.form=null;tkRender();
  const c=[...document.querySelectorAll('#pane-tasks .v48card')].find(x=>x.dataset.k===k);if(c)c.focus({preventScroll:true})},true);
function tkGo(){if(isMobile())setMode('tasks');else setTab('tasks')}
function tkPaint(){
  const now=Date.now(),g=tkGroups(now),n=g.badge.length,late=g.overdue,N=$('tkN');   // 12-08：只算不是等你、逾期或今天到期；有逾期標紅
  if(N){N.textContent=n?String(n):'';N.classList.toggle('late',late)}
  if(S.tab==='tasks'){const a=document.activeElement;if(!(a&&a.closest&&a.closest('#pane-tasks')&&(a.tagName==='INPUT'||a.tagName==='SELECT'||a.tagName==='TEXTAREA')))tkRender()}}

// ---- 卡片 ----
function tkSaidLine(p,t){
  const s=t.said&&typeof t.said==='object'?t.said:null;if(!s&&!t.msg)return null;
  const d=el('div','v48said');
  if(s&&s.by&&s.by!==OWNER){d.append((s.by+' '+tkMDHM(s.at)+' 派（不是你直接交代的）').replace(/\s+/g,' '))}
  else if(s&&!s.by)d.append('交代時間 '+tkMDHM(s.at)+(s.chat_id?'（那一則沒驗過登入，不標誰說的）':'（對不到原話，不標誰說的）'));
  else if(s){d.append('你 '+tkMDHM(s.at)+(s.quote&&!tkPriv(p)?'：「'+tkCut(s.quote,60)+'」':s.quote?'（原話在'+tkName(p)+'頁）':''))}
  else d.append('有對話編號');
  const cid=s?s.chat_id:t.msg;
  if(cid){const a=el('a','',p===S.p?' 看原話 ›':' 到'+tkName(p)+'看原話 ›');a.href='#';a.onclick=e=>{e.preventDefault();e.stopPropagation();tkJump(p,cid)};d.append(a)}
  return d}
function tkNow(t){const n=Array.isArray(t.notes)&&t.notes[0];return n&&n.text?(hm(n.at)?hm(n.at)+' ':'')+n.text:(t.note||'')}
function tkWho(t){
  const name=String(t.owner||'主企劃'),row=tkPaneRow(t.pane),w=el('span','v48who'+(row===null?' off':row?'':' unk'));
  w.append(el('i','d'));w.append(name+(t.pane?' · '+t.pane:'')+(row===null?' · 離線':''));return w}
function tkAge(t,now){
  const a=el('div','v48age');
  if(t.state==='done'){a.append(hm(t.closed_at)||'');return a}
  if(t.state==='scheduled'){const s=monT(t.start_at);a.append(s?'排定 '+tkMDHM(t.start_at)+' 開始':'等前一件做完');return a}
  const u=monT(t.updated_at)||monT(t.opened_at);
  if(tkLate(t,now)){a.classList.add('late');const d=monDue(t);
    if(d){a.append('過了期限 '+fmtDur(now-d));a.append(el('small','','期限 '+tkMDHM(t.due)))}
    else{a.append(fmtDur(now-u)+'沒更新');a.append(el('small','','沒期限的超過 3 小時標紅'))}}
  else{   // 12-08 總監派：每件寫「最後更新多久前」，超過 24 小時沒動的標出來（不管哪個狀態）
    if(tkStale(t,now)){a.classList.add('stale');a.append('更新於 '+fmtAgo(now-u));a.append(el('small','','超過 24 小時沒動'))}
    else{a.append(u?'更新於 '+fmtAgo(now-u):'');const o=monT(t.opened_at);if(o&&t.state!=='waiting_zhi')a.append(el('small','','開單 '+fmtDur(now-o)))}}
  return a}
const TK_STALE=24*3600000;
function tkStale(t,now){if(t.state==='done'||t.state==='scheduled')return false;const u=monT(t.updated_at)||monT(t.opened_at);return !!u&&now-u>TK_STALE}
function tkChips(t){
  const r=el('div','v48res');const rs=Array.isArray(t.results)?t.results:[];
  for(const x of rs){if(!x||typeof x!=='object')continue;const c=el('span','v48chip');c.append(el('em','',String(x.kind||'')));c.append(el('code','',String(x.label||x.value||'')));c.title=String(x.value||'');r.append(c)}
  if(!rs.length&&t.state==='done'&&!t.boss_closed)r.append(el('span','v48chip none','沒填結果'));
  return r}
function tkCk(t){
  const st=(TK_ST[t.state]||TK_ST.doing)[0],v=tkGreen(t)||t.boss_closed==='done';
  const c=el('div','v48ck '+st+(t.state==='done'?(v?' ok':tkRep(t)?' grey rep':' grey'):'')),lbl=t.state==='done'?(t.boss_closed?'你按了「'+(TK_BOSS[t.boss_closed]||'')+'」':v?'已完成，'+t.verified.by+' 確認過':tkRep(t)?'已完成，'+tkRep(t):!tkHasRes(t)?'已完成，還沒填結果':'已完成，還沒有人確認'):(TK_ST[t.state]||TK_ST.doing)[1];
  c.setAttribute('aria-label',lbl);c.title=lbl;if(t.state==='done')c.textContent='✓';return c}
// 綠勾＝已結案＋有結果＋有人確認（重測退回一；後端 console_task.is_green 同一個判斷，確認時後端也擋）
function tkHasRes(t){return Array.isArray(t.results)&&t.results.some(r=>r&&r.value)}
function tkGreen(t){return t.state==='done'&&!!(t.verified&&t.verified.by)&&tkHasRes(t)}
// 指令列「回報已驗」（總監 12-07）：灰色空心勾＋這一句；不是綠勾、不算驗收，確認鈕照樣在
function tkRep(t){const r=t.state==='done'&&!tkGreen(t)&&t.reported&&typeof t.reported==='object'?t.reported:null;if(!r||!r.by)return '';
  return String(r.by)+(r.claimed?'（自稱）':'')+' 回報已驗，未經本人確認'+(r.same?'（就是標完成的那一格）':'')}
// 原話只留在自己專案的頁面：本人直接對接的專案（總監 12-07：後端照角色表的上級鏈判斷，GET private；projects.json 的 quote_private 也算），
// 在別的頁面不顯示原話內文，只給連到那一則的連結。名單還沒讀到（或讀不到）時，別的專案一律當不外顯
function tkPriv(p){if(p===S.p)return false;const x=(typeof PROJECTS!=='undefined'?PROJECTS:[]).find(q=>q.path===p);if(x&&x.quote_private)return true;
  return !Array.isArray(TK.priv)||TK.priv.includes(p)}
async function tkPrivLoad(){if(TK.privBusy||!S.p)return;TK.privBusy=true;
  try{const r=await fetch('/__mods/tasks/api/private?project='+encodeURIComponent(S.p),{cache:'no-store'});const j=await r.json().catch(()=>({}));
    if(r.ok&&Array.isArray(j.projects)){const ch=JSON.stringify(j.projects)!==JSON.stringify(TK.priv);TK.priv=j.projects;TK.privAt=Date.now();if(ch&&S.tab==='tasks')tkRender()}}
  catch(e){}finally{TK.privBusy=false}}
// 畫交辦分頁時讀（頁面剛載入時還不知道是哪個專案）；讀過的 5 分鐘內不重讀
function tkPrivTouch(){if(!Array.isArray(TK.priv)||Date.now()-(TK.privAt||0)>300000)tkPrivLoad()}
function tkCard(x,now,multi){
  const {p,t}=x,st=TK_ST[t.state]||TK_ST.doing,c=el('div','v48card'+(t.state==='done'?' isdone':'')+(TK.sel===tkKey(p,t)?' sel':''));
  c.tabIndex=0;c.setAttribute('role','button');c.dataset.k=tkKey(p,t);
  c.onclick=()=>tkSelect(x);c.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();tkSelect(x)}};
  c.append(tkCk(t));
  const m=el('div','v48mid');m.append(el('div','v48t',t.title||'（沒有標題）'));
  const sd=tkSaidLine(p,t);if(sd)m.append(sd);
  if(t.state==='waiting_zhi')m.append(tkAskLine(p,t));
  else{const nw=tkNow(t);if(nw&&t.state!=='done')m.append(el('div','v48now',(t.state==='blocked'?'卡在：':'')+nw))}
  const meta=el('div','v48meta');meta.append(tkWho(t));
  if(multi)meta.append(el('span','',tkName(p)));
  if(t.state!=='done'){const d=monDue(t);
    if(d)meta.append(el('span',d<now&&t.state!=='waiting_zhi'?'v48due late':'v48due','期限 '+tkMDHM(t.due)+(t.due_guess?'（從預計猜的）':'')));
    else if(t.eta)meta.append(el('span','','預計 '+t.eta))}
  if(t.state==='done'&&t.boss_closed)meta.append(el('span','',(hm(t.closed_at)?hm(t.closed_at)+' ':'')+(t.done_by||'你')+' 按了「'+(TK_BOSS[t.boss_closed]||'')+'」'));
  else if(t.state==='done'){const v=tkGreen(t);meta.append(el('span','',(hm(t.closed_at)?hm(t.closed_at)+' 完成':'已完成')+(v?' · '+t.verified.by+' 確認':tkRep(t)?' · '+tkRep(t):' · 還沒確認')))}
  meta.append(el('span','v48st '+st[0],st[1]));m.append(meta);
  if(t.state==='done'||(Array.isArray(t.results)&&t.results.length))m.append(tkChips(t));
  const qo=tkQuota(p,t);if(qo)m.append(qo);
  if(t.state==='waiting_zhi')m.append(tkBossBar(p,t));
  c.append(m);c.append(tkAge(t,now));return c}
// ---- 12-08 本人一下按掉「等你」（總監派；本人 15:11「我要怎麼樣讓它確定完成…我怎麼會知道我要填什麼值」）----
// 每件等你：第一行一句「在等你：…」（最新一筆進度），有卡的給「去回答 ›」；底下三顆：我做完了／這件不用了／移到別的專案。
// 不用填結果；後端只收本人登入、簽章驗過的（POST close／move），按掉後撤那張卡、該專案對話留一行。
const TK_BOSS={done:'我做完了',drop:'這件不用了'};
function tkAskLine(p,t){
  // 最新一筆進度；跳過系統自己寫的「某某 改成等你」（那句不是在等什麼）
  const ns=(Array.isArray(t.notes)?t.notes:[]).map(x=>x&&String(x.text||'')).filter(x=>x&&!/ 改成等你$/.test(x));
  const n=ns[0]||(/ 改成等你$/.test(String(t.note||''))?'':(t.note||''));
  const d=el('div','v48now v48ask');d.append(el('b','','在等你：'));d.append(n?tkCut(n,120):'（格子沒寫在等什麼，可以按「問一下進度」）');
  if(t.waiting_item&&typeof jpGo==='function'){const a=el('a','',' 去回答 ›');a.href='#';a.onclick=e=>{e.preventDefault();e.stopPropagation();jpGo({p,i:t.waiting_item})};d.append(a)}
  return d}
function tkBossBar(p,t){
  const w=el('div','v48boss'),k=tkKey(p,t);w.onclick=e=>e.stopPropagation();w.onkeydown=e=>e.stopPropagation();
  const mk=(txt,cls,fn)=>{const b=el('button','btn '+(cls||''),txt);b.type='button';b.disabled=TK.posting;b.onclick=fn;w.append(b);return b};
  mk(TK_BOSS.done,'v48go',()=>tkPost('close',p,{id:t.id,how:'done'},'已結案：'+tkCut(t.title,20)));
  mk(TK_BOSS.drop,'',()=>tkPost('close',p,{id:t.id,how:'drop'},'已結案（不用了）：'+tkCut(t.title,20)));
  const others=(typeof PROJECTS!=='undefined'?PROJECTS:[]).filter(x=>!x.readonly&&x.path!==p);
  if(TK.mv===k&&others.length){
    const s=el('select');s.setAttribute('aria-label','移到哪個專案');const o0=el('option','','選專案…');o0.value='';s.append(o0);
    for(const x of others){const o=el('option','',x.name||x.path);o.value=x.path;s.append(o)}
    const go=el('button','btn v48go','移過去');go.type='button';go.disabled=TK.posting;
    go.onclick=()=>{if(!s.value){toast('先選專案');return}const to=s.value;tkPost('move',p,{id:t.id,to},'已移到'+tkName(to),()=>{TK.mv=null;if(TK.sel===k)TK.sel=null})};
    const no=el('button','btn','取消');no.type='button';no.onclick=()=>{TK.mv=null;tkRender()};
    w.append(s,go,no)}
  else if(others.length)mk('移到別的專案','',()=>{TK.mv=k;tkRender()});
  return w}
// 舊面板 v32 在卡片上寫「負責格額度用完」：新分頁照樣寫（同一支 qtTaskPane，沒有 v32 時不寫）
function tkQuota(p,t){
  if(!['doing','replied','blocked'].includes(t.state)||typeof qtTaskPane!=='function')return null;
  let x=null;try{x=qtTaskPane({p:{path:p}},t)}catch(e){return null}
  if(!x||!x.q||!x.q.out)return null;
  const n=el('div','v48now v48err v48qo',x.label+' '+x.q.text+'；恢復前這件不會動');n.title=x.pane+'：'+(x.q.tip||'');return n}

// ---- 分頁本體 ----
function tkRoot(){const pane=$('pane-tasks');let r=pane.querySelector('.v48');if(!r){r=el('div','v48');pane.replaceChildren(r)}return r}
function tkRender(){
  tkPrivTouch();
  const r=tkRoot(),main0=r.querySelector('.v48main'),sc=main0?main0.scrollTop:0,now=Date.now(),g=tkGroups(now),multi=tkScope().length>1;
  const body=el('div','v48body'+(TK.sel?' has':'')),main=el('div','v48main');
  const seg=el('div','v48seg');seg.setAttribute('role','tablist');
  for(const [k,lb,n] of [['wait','等你',g.wait.length],['doing','進行中',g.due.length+g.doing.length+g.sched.length],['stuck','卡住',g.stuck.length],['done','已完成',g.done.length]]){
    const b=el('button',TK.seg===k?'on':'',lb);b.type='button';b.setAttribute('role','tab');b.setAttribute('aria-selected',TK.seg===k);
    b.append(el('i','',k==='done'?'今天 '+n:String(n)));b.onclick=()=>{TK.seg=TK.seg===k?'':k;TK.sel=null;TK.form=null;tkRender();if(TK.seg==='done')tkArchLoad()};seg.append(b)}
  main.append(seg);
  const loading=!tkScope().some(p=>MON.d[p.path]);
  // 頂列「離線提醒」與「看是哪個」都到這裡（總監 12-07）：最上面寫哪幾個專案的主企劃離線
  // 範圍跟頂列「離線提醒」一樣是全部專案（monAll），不只這一頁看得到的工作
  {const off=monAll().list.filter(s=>!s.online).map(s=>s.p.name||s.p.path);
   if(off.length)main.append(el('div','v48off','主企劃離線：'+off.join('、')+'（交給他們的工作，回來前不會動）'))}
  if(TK.seg==='done')main.append(tkArchView(multi));
  else if(loading)main.append(el('div','v48none','讀取中…'));
  else{
    const mob=isMobile(),show=k=>!TK.seg||TK.seg===k;
    // 12-08：預設展開今天要你做、今天到期、卡住（電腦另外展開今天完成）；進行中還沒到期、排定、有空再說預設收起
    const SHUT=['doing','wlater','sched'].concat(mob?['done']:[]);   // 手機的今天完成照舊收起
    const grp=(k,title,list,sub,seg)=>{if(!list.length&&!(TK.seg===seg&&(k==='wtoday'||k==='due'||k==='stuck')))return;
      const open=k in TK.open?TK.open[k]:!SHUT.includes(k);
      const d=el('details','v48grp g-'+k);d.open=open;d.ontoggle=()=>{TK.open[k]=d.open};
      const s=el('summary','');s.append(el('b','',title));s.append(' '+list.length+' 件'+(sub?' · '+sub:''));d.append(s);
      if(!list.length)d.append(el('div','v48none','沒有。'));
      else{   // 不外顯的專案（本人直接對接）在別的頁面只出件數，不出卡片（總監 12-08 驗收第二條）
        const L=el('div','v48list'),hid={};
        for(const x of list){if(multi&&tkPriv(x.p))hid[x.p]=(hid[x.p]||0)+1;else L.append(tkCard(x,now,multi))}
        for(const p of Object.keys(hid))L.append(el('div','v48none v48priv',tkName(p)+' '+hid[p]+' 件（內容只在'+tkName(p)+'的頁面）'));
        d.append(L)}
      main.append(d)};
    if(show('wait'))grp('wtoday','今天要你做',g.wtoday,'期限今天或已過，或放滿 7 天的','wait');
    if(show('doing'))grp('due','今天到期、各格在做',g.due,'分頁旁的數字就是這組加上卡住裡今天到期的','doing');
    if(show('doing'))grp('doing','進行中、還沒到期',g.doing,'有期限的過了才標紅，沒期限的 3 小時沒更新標紅','doing');
    if(show('doing'))grp('sched','排定',g.sched,'開始前不提醒、不標紅','doing');
    if(show('stuck'))grp('stuck','卡住',g.stuck,'','stuck');
    if(show('wait'))grp('wlater','有空再說',g.wlater,'等你但不急；放滿 7 天會浮上來一次','wait');
    if(!TK.seg)grp('done','今天完成',g.done,'全部的在「已完成」','done');
    if(!g.wait.length&&!g.due.length&&!g.doing.length&&!g.sched.length&&!g.stuck.length&&!g.done.length)main.append(el('div','v48none','目前沒有交辦。各格用 console_task.py open 開單後會出現在這裡。'));
    const errs=tkScope().filter(p=>MON.d[p.path]&&MON.d[p.path].err);
    if(errs.length)main.append(el('div','v48none v48err','有 '+errs.length+' 個專案的工作清單這次讀不到，上面可能不是全部；30 秒後再讀。'))}
  body.append(main);
  const x=TK.sel&&tkFind(TK.sel);
  if(x){const bk=el('div','v48bk');bk.onclick=()=>{TK.sel=null;TK.form=null;tkRender()};body.append(bk,tkSheet(x,now,multi))}else TK.sel=null;   // 手機：sheet 後面一層暗底，點外面收起
  body.classList.toggle('has',!!x);
  r.replaceChildren(body);main.scrollTop=sc}
function tkFind(k){
  const i=k.indexOf('|'),p=k.slice(0,i),id=k.slice(i+1),d=MON.d[p];
  const t=d&&d.tasks.find(t=>t.id===id);if(t)return {p,t};
  const a=(TK.arch.items||[]).find(x=>x.p===p&&x.t.id===id);return a||null}
function tkSelect(x){TK.sel=tkKey(x.p,x.t);TK.form=null;tkRender();const s=document.querySelector('#pane-tasks .v48sheet');if(s){s.scrollTop=0;const h=s.querySelector('h3');if(h)h.focus({preventScroll:true})}}

// ---- sheet ----
function tkSheet(x,now,multi){
  const {p,t}=x,st=TK_ST[t.state]||TK_ST.doing,s=el('div','v48sheet');s.setAttribute('role','dialog');s.setAttribute('aria-label','工單：'+(t.title||''));
  const top=el('div','v48sh');top.append(el('div','v48gr'));const cx=el('button','mini','關閉');cx.type='button';cx.onclick=()=>{TK.sel=null;TK.form=null;tkRender()};top.append(cx);s.append(top);
  const h=el('h3','',t.title||'（沒有標題）');h.tabIndex=-1;s.append(h);
  const b=el('div','v48hb');b.append(el('span','v48st '+st[0],st[1]));if(t.state==='done')b.append(el('span','v48st '+(tkGreen(t)?'done':'grey'),tkGreen(t)?t.verified.by+' 確認過':tkRep(t)?tkRep(t):!tkHasRes(t)?'還沒填結果，不能確認':'還沒確認'));s.append(b);
  const sd=t.said&&typeof t.said==='object'?t.said:null;
  if(sd&&(sd.quote||sd.at)){const q=el('div','v48quote');
    q.append(el('small','',(sd.by&&sd.by!==OWNER?sd.by+' '+tkMDHM(sd.at)+' 派':!sd.by?'交代時間 '+tkMDHM(sd.at)+(sd.chat_id?'（那一則沒驗過登入，不標誰說的）':'（對不到原話，不標誰說的）'):'你 '+tkMDHM(sd.at)+' 在'+tkName(p)+'對話裡說')+(sd.from_title?'（時間從舊標題抽出）':'')));
    if(sd.quote&&tkPriv(p))q.append(el('div','v48faint','原話在'+tkName(p)+'頁（不在這裡顯示內文）'));
    else if(sd.quote)q.append('「'+sd.quote+'」');
    if(sd.chat_id){const a=el('a','',p===S.p?'跳到對話裡這一句 ›':'到'+tkName(p)+'對話裡看這一句 ›');a.href='#';a.onclick=e=>{e.preventDefault();tkJump(p,sd.chat_id)};q.append(el('br'));q.append(a)}
    else if(sd.at)q.append(el('div','v48faint','（對話裡對不到唯一一則，只記時間）'));
    s.append(q)}
  const kv=el('div','v48kv'),row=tkPaneRow(t.pane);
  const put=(k,v)=>{if(v){kv.append(el('span','',k));kv.append(el('b','',v))}};
  put('誰在做',String(t.owner||'主企劃')+(t.pane?'（'+t.pane+'）':'')+(row===null?' · 離線':row?' · 在線':''));
  if(multi||p!==S.p)put('專案',tkName(p));
  put('開單',tkMDHM(t.opened_at));put('預計',t.eta);if(t.due)put('期限',tkMDHM(t.due)+(t.due_guess?'（從預計猜的，格子更新時會改成正式期限）':''));
  if(t.state==='scheduled')put('開始',t.start_at?tkMDHM(t.start_at):(t.after?'等 '+t.after+' 做完':''));
  if(t.state!=='done'){const u=monT(t.updated_at)||monT(t.opened_at);put('上次更新',u?fmtAgo(now-u):'')}
  if(t.state==='done'){put('完成',tkMDHM(t.closed_at)+(t.done_by?' · '+t.done_by+(t.done_by_claimed?'（自稱）':'')+' 標的':''));put('確認',tkGreen(t)?t.verified.by+' · '+tkMDHM(t.verified.at):'還沒有（只收你登入後按的確認）')
    const rp=tkRep(t);if(rp){const r=t.reported;put('回報已驗',rp+' · '+tkMDHM(r.at));put('驗了什麼',String(r.note||''));put('證據',String(r.evidence||''))}}
  if(t.nudged_at)put('系統提醒',tkMDHM(t.nudged_at)+(t.nudged_to?' 送進 '+t.nudged_to:''));
  s.append(kv);
  {const qo=tkQuota(p,t);if(qo)s.append(qo)}
  s.append(el('div','v48sub','進度（最新在上，每次更新留一行）'));
  const tl=el('ul','v48tl'),notes=Array.isArray(t.notes)&&t.notes.length?t.notes:(t.note?[{at:t.updated_at,text:t.note}]:[]);
  for(const n of notes.slice(0,50)){const li=el('li');li.append(el('small','',tkMDHM(n.at)));li.append(String(n.text||''));tl.append(li)}
  {const li=el('li');li.append(el('small','',tkMDHM(t.opened_at)));li.append('開單'+(t.owner?'，交給 '+t.owner:''));tl.append(li)}
  s.append(tl);
  if(t.fb&&typeof t.fb_text==='string'&&typeof fbTaskBox==='function'&&!tkPriv(p))s.append(fbTaskBox(t,p));   // 試玩回饋交辦的：回饋原文、畫面、版本（v21）
  s.append(el('div','v48sub','結果在哪（標完成時至少一項）'));s.append(tkChips(t));
  const btns=el('div','v48btns');
  const open=['doing','replied','waiting_zhi','blocked','scheduled'].includes(t.state);
  const mk=(txt,cls,fn)=>{const b=el('button','btn '+(cls||''),txt);b.type='button';b.disabled=TK.posting;b.onclick=fn;btns.append(b);return b};
  // 舊面板 v39：等你決定的工作有 waiting_item（console_show.py --task 寫）時，一鍵開到那張待我處理卡
  if(t.state==='waiting_zhi'&&t.waiting_item&&typeof jpGo==='function')mk('去回答 ›','v48wi',()=>jpGo({p,i:t.waiting_item}));
  if(open){
    if(t.state!=='waiting_zhi')mk('✓ 標完成','v48go',()=>{TK.form=TK.form||{rows:[{kind:'提交',value:'',label:''}]};tkRender()});
    mk('問一下進度','',()=>tkPost('ask',p,{id:t.id},'已送出：問'+(t.pane||'主企劃')+'進度'));
    if(t.state!=='waiting_zhi')mk('改成等你','',()=>tkPost('wait',p,{id:t.id},'已改成等你'))}
  if(t.state==='done'&&!t.boss_closed&&!tkGreen(t)&&tkHasRes(t)&&!(t.verified&&t.verified.by))mk('確認（驗收過了）','v48go',()=>tkPost('verify',p,{id:t.id},'已確認'));
  s.append(btns);
  if(t.state==='waiting_zhi'){s.append(tkAskLine(p,t));s.append(tkBossBar(p,t))}
  if(open&&TK.form&&t.state!=='waiting_zhi')s.append(tkForm(p,t));
  s.append(el('div','v48foot','誰能打勾：做的格子交件時填「結果在哪」並標完成＝灰勾；你登入後按「確認」＝綠勾（別人只能回報已驗，是灰色空心勾）。綠勾之後再補結果會退回未確認，要你重新確認。'));
  return s}
function tkForm(p,t){
  const f=el('div','v48form'),F=TK.form;
  f.append(el('div','v48sub','填結果（種類、值、說明可空）'));
  F.rows.forEach((r,i)=>{const w=el('div','v48fr');
    const k=el('select');k.setAttribute('aria-label','結果種類');for(const x of TK_KINDS){const o=el('option','',x);o.value=x;k.append(o)}k.value=r.kind;k.onchange=()=>{r.kind=k.value};
    const v=el('input');v.placeholder=r.kind==='提交'||r.kind==='合併'?'例：856eaac':'路徑或網址';v.value=r.value;v.setAttribute('aria-label','結果的值');v.oninput=()=>{r.value=v.value};
    const l=el('input');l.placeholder='說明（可空）';l.value=r.label;l.setAttribute('aria-label','結果說明');l.oninput=()=>{r.label=l.value};
    const x=el('button','mini','拿掉');x.type='button';x.onclick=()=>{F.rows.splice(i,1);if(!F.rows.length)F.rows.push({kind:'提交',value:'',label:''});tkRender()};
    w.append(k,v,l,x);f.append(w)});
  const bt=el('div','v48btns');
  const add=el('button','btn','再加一項');add.type='button';add.onclick=()=>{F.rows.push({kind:'檔案',value:'',label:''});tkRender()};
  const go=el('button','btn v48go','送出，標完成');go.type='button';go.disabled=TK.posting;
  go.onclick=()=>{const rs=F.rows.filter(r=>r.value.trim()).map(r=>({kind:r.kind,value:r.value.trim(),label:r.label.trim()}));
    if(!rs.length&&!(Array.isArray(t.results)&&t.results.length)){toast('至少填一項「結果在哪」');return}
    tkPost('done',p,{id:t.id,results:rs},'已標完成',()=>{TK.form=null})};
  const no=el('button','btn','取消');no.type='button';no.onclick=()=>{TK.form=null;tkRender()};
  bt.append(add,go,no);f.append(bt);return f}
async function tkPost(op,p,body,okMsg,after){
  if(TK.posting)return;TK.posting=true;tkRender();
  try{const r=await fetch('/__mods/tasks/api/'+op+'?project='+encodeURIComponent(p),{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
    const j=await r.json().catch(()=>({}));
    if(!r.ok){if(r.status===403&&(op==='close'||op==='move')){toast(j.error||'只收你登入後按的');return}toast(r.status===404&&!j.error?'這台的中控台還沒有交辦模組':(j.error||('沒成功（HTTP '+r.status+'）')));return}
    if(op==='ask'&&j.sent===false){toast('沒送進 '+(j.to||'那一格')+'：'+(j.why||'原因不明'));return}
    toast(okMsg+(op==='ask'&&j.to==='對話'?'（這件沒有格號，寫進對話給主企劃）':''),true);if(after)after();
    if(TK.seg==='done')tkArchLoad();
  }catch(e){toast('連不到伺服器，沒有送出')}
  finally{TK.posting=false;await monRefresh();tkRender()}}

// ---- 看原話：只在那件工作自己的專案對話裡找 ----
function tkJump(p,id){
  const go=()=>{const box=$('msgs'),m=box&&box.querySelector('.msg[data-id="'+CSS.escape(id)+'"]');if(!m)return false;
    if(isMobile())setMode('chat');m.scrollIntoView({block:'center'});m.classList.add('flash');setTimeout(()=>m.classList.remove('flash'),1600);return true};
  if(p!==S.p){switchProject(p);let n=0;const iv=setInterval(()=>{if(go())clearInterval(iv);else if(++n>30){clearInterval(iv);toast('那一則在更早的訊息裡，請到「紀錄」搜尋（原話已記在工單裡）')}},200);return}
  if(!go())toast('那一則在更早的訊息裡，請到「紀錄」搜尋（原話已記在工單裡）')}

// ---- 已完成（歸檔）----
function tkDay(d){const p=n=>String(n).padStart(2,'0');return d.getFullYear()+'-'+p(d.getMonth()+1)+'-'+p(d.getDate())}
function tkArchView(multi){
  const A=TK.arch,w=el('div','v48arch'),bar=el('div','v48bar');
  if(!A.from){const d=new Date();A.to=tkDay(d);d.setDate(d.getDate()-6);A.from=tkDay(d)}
  const q=el('input','v48search');q.type='search';q.placeholder='搜尋標題、原話、結果（例：快速戰鬥、856eaac）';q.value=A.q;q.setAttribute('aria-label','搜尋已完成');
  let qt=0;q.oninput=()=>{A.q=q.value;clearTimeout(qt);qt=setTimeout(tkArchLoad,350)};bar.append(q);
  if(multi){const s=el('select');s.setAttribute('aria-label','專案');const o0=el('option','','全部專案');o0.value='';s.append(o0);
    for(const p of tkScope()){const o=el('option','',p.name||p.path);o.value=p.path;s.append(o)}s.value=A.proj;s.onchange=()=>{A.proj=s.value;tkArchLoad()};bar.append(s)}
  const f=el('input');f.type='date';f.value=A.from;f.setAttribute('aria-label','從哪天');f.onchange=()=>{A.from=f.value;tkArchLoad()};
  const t=el('input');t.type='date';t.value=A.to;t.setAttribute('aria-label','到哪天');t.onchange=()=>{A.to=t.value;tkArchLoad()};
  const lb=el('label','v48mine'),cb=el('input');cb.type='checkbox';cb.checked=A.mine;cb.onchange=()=>{A.mine=cb.checked;tkArchLoad()};lb.append(cb,' 只看你交代的');
  bar.append(f,el('span','v48faint','～'),t,lb);w.append(bar);
  if(A.none){w.append(el('div','v48none','這台的中控台還沒有交辦模組，已完成只能看最近 24 小時（切回上面的分段）。'));return w}
  if(A.err)w.append(el('div','v48none v48err',A.err));
  if(!A.items){w.append(el('div','v48none',A.busy?'讀取中…':''));return w}
  const now=Date.now(),today=tkDay(new Date());
  w.append(el('div','v48cnt','共 '+A.items.length+' 件'+(A.more?'（每個專案最多列 500 件，請縮小日期或加搜尋）':'')));
  if(!A.items.length){w.append(el('div','v48none','這段時間沒有符合的。'));return w}
  let day='',L=null;
  for(const x of A.items){const d=String(x.t.closed_at||x.t.updated_at||'').slice(0,10);
    if(d!==day){day=d;const n=A.items.filter(y=>String(y.t.closed_at||y.t.updated_at||'').slice(0,10)===d).length;
      w.append(el('div','v48day',d.slice(5)+(d===today?'（今天）':'')+' · '+n+' 件'));L=el('div','v48list');w.append(L)}
    L.append(tkCard(x,now,multi))}
  return w}
async function tkArchLoad(){
  const A=TK.arch,my=++A.seq;A.busy=true;A.err='';
  const list=tkScope().filter(p=>!A.proj||p.path===A.proj),qs='&q='+encodeURIComponent(A.q||'')+'&from='+encodeURIComponent(A.from||'')+'&to='+encodeURIComponent(A.to||'')+(A.mine?'&mine=1':'');
  const res=await Promise.all(list.map(async p=>{try{const r=await fetch('/__mods/tasks/api/archive?project='+encodeURIComponent(p.path)+qs,{cache:'no-store'});
    if(r.status===404)return {p:p.path,none:true};const j=await r.json().catch(()=>({}));if(!r.ok)return {p:p.path,err:j.error||('HTTP '+r.status)};return {p:p.path,j}}
    catch(e){return {p:p.path,err:'連不到伺服器'}}}));
  if(my!==A.seq)return;
  A.busy=false;A.none=res.length>0&&res.every(x=>x.none);
  const bad=res.filter(x=>x.err);A.err=bad.length?bad.map(x=>tkName(x.p)+'：'+x.err).join('；'):'';
  const items=[];let more=false;
  for(const x of res)if(x.j&&Array.isArray(x.j.items)){for(const t of x.j.items)if(t&&t.id)items.push({p:x.p,t});if(x.j.total>x.j.items.length)more=true}
  items.sort((a,b)=>String(b.t.closed_at||b.t.updated_at||'').localeCompare(String(a.t.closed_at||a.t.updated_at||'')));
  A.items=items;A.more=more;if(S.tab==='tasks'&&TK.seg==='done'){const a=document.activeElement,keep=a&&a.classList&&a.classList.contains('v48search');tkRender();if(keep){const q=document.querySelector('#pane-tasks .v48search');if(q){q.focus();q.setSelectionRange(q.value.length,q.value.length)}}}}

// ---- AI 視窗：每一格底下列它手上的工單 ----
if(typeof awRender==='function'){
  const aw0=awRender;
  awRender=function(){aw0();
    const r=document.querySelector('#pane-aiwin .v22aw');if(!r)return;const now=Date.now(),all=[];
    for(const p of PROJECTS.filter(p=>!p.readonly)){const d=MON.d[p.path];if(d)for(const t of d.tasks)if(t.pane&&t.state!=='done')all.push({p:p.path,t})}
    r.querySelectorAll('.row[data-pane]').forEach(row=>{const pane=row.dataset.pane,mine=all.filter(x=>x.t.pane===pane);
      const w=el('div','v48aw');
      if(!mine.length)w.append(el('div','v48none','手上沒有進行中的工單'));
      for(const x of mine){const it=el('div','v48pt'),t=x.t,st=TK_ST[t.state]||TK_ST.doing;
        const h=el('div','v48t');if(t.state!=='doing')h.append(el('span','v48st '+st[0],st[1]),' ');h.append(t.title||'');it.append(h);
        const bits=[];const nw=tkNow(t);if(nw)bits.push(tkCut(nw,60));
        const u=monT(t.updated_at)||monT(t.opened_at),n=el('div','v48now');
        n.append(bits.join(''));if(u&&t.state!=='scheduled'){const a=el('span',tkLate(t,now)?'late':'',(bits.length?' · ':'')+(tkLate(t,now)?fmtDur(now-u)+'沒更新':fmtAgo(now-u)));n.append(a)}
        if(t.eta)n.append(' · 預計 '+t.eta);it.append(n);
        it.onclick=()=>{TK.seg='';tkGo();tkSelect(x)};it.tabIndex=0;it.setAttribute('role','button');
        it.onkeydown=e=>{if(e.key==='Enter'){TK.seg='';tkGo();tkSelect(x)}};
        w.append(it)}
      row.after(w)})}}

// ---- 分頁切換、換專案 ----
{const st48=setTab;setTab=function(t,k){st48(t,k);if(t==='tasks'){tkRender();monRefresh();if(TK.seg==='done')tkArchLoad()}}}
{const sw48=switchProject;switchProject=function(path){sw48(path);TK.sel=null;TK.form=null;TK.arch.items=null;TK.arch.proj='';if(S.tab==='tasks'){tkRender();if(TK.seg==='done')tkArchLoad()}}}
