// ======================= v48：交辦清單（12-07 本人 03:33 同意示意，總監派）=======================
// 「交辦」分頁＝「你交辦的事」（01-02 本人 01:07 通過示意 /總監/文件/交辦進度示意_0102/）：整體進度條、可點的數字，
//   固定順序 沒人接／等你打勾／做中／停著／今天完成；每列用他的原話當標題、可展開；「進度紀錄」開右側 sheet（手機從下面拉起）。
// 資料：讀的跟任務監控同一份（v7_monitor 的 MON.d，每 30 秒；總監頁看所有專案，其他專案頁只看自己）；
//       已完成的歸檔與寫入走 /__mods/tasks/api/（問一下進度、我做完了、這件不用了；身分照中控台規則）。12-25 拿掉驗收勾、改成等你、移到別案、填結果標完成（AI 用指令列照做）。
// 「看原話」只在那件工作自己的專案對話裡找那一則（別的專案的工作先切到那個專案，不在這裡顯示別的專案的對話）。
// 頂列任務鈕改回只講主企劃在不在線，點了到這個分頁（總監 12-07 第 6 點）。
PANES.push('tasks');
{const tabs=$('tabs'),stage=document.querySelector('.stage');
 const b=el('button','tab','交辦');b.dataset.tab='tasks';b.setAttribute('role','tab');b.appendChild(el('span','n','')).id='tkN';b.onclick=()=>setTab('tasks');
 const todo=tabs.querySelector('[data-tab="todo"]');todo.after(b);
 const p=el('div','pane flush');p.id='pane-tasks';stage.appendChild(p)}
const TK={priv:null,seg:'',sel:null,open:{},said:{},rej:{},mine:{},asks:null,arch:{q:'',proj:'',from:'',to:'',mine:false,items:null,err:'',busy:false,seq:0,none:false},posting:false};
const TK_ST={unclaimed:['none','還沒人接'],hold:['hold','停著'],doing:['doing','進行中'],replied:['doing','你回了，等它接手'],waiting_zhi:['wait','等你'],blocked:['stuck','卡住'],scheduled:['sched','排定'],done:['done','已完成']};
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
// 01-02：五組，順序固定。卡住的算在做中（標「卡住」，排前面）；排定還沒開始的算停著（寫什麼時候開始）。
//   分頁旁的數字＝沒人接＋等你打勾；有沒人接的就用紅色（總監 01-02）。
const TK_GRP=['none','wait','doing','hold','done'];
const TK_NONE_RED=10*60000;
// before＝上線前他講的、自動補進來的（總監 01-02）：另收一段，不算沒人接、不標紅、不寫放了多久
// 別案不外顯的只拿得到摘要，摘要沒帶 before（quote_gate.py）：各案都是 01-02 02:06:10 開始自動列入，沒人接而且比這更早講的就是上線前的
const TK_LIVE=Date.parse('2027-01-02T02:06:10+08:00');
const tkBefore=t=>t.state==='unclaimed'&&(!!t.before||(!!t.private&&monT(t.opened_at)<TK_LIVE));
const tkG=t=>tkBefore(t)?'before':({unclaimed:'none',waiting_zhi:'wait',hold:'hold',scheduled:'hold',done:'done'})[t.state]||'doing';
const tkSaidAt=t=>monT(t.opened_at)||monT(t.said&&t.said.at);
const tkNoneLate=(t,now)=>t.state==='unclaimed'&&!tkBefore(t)&&now-tkSaidAt(t)>TK_NONE_RED;
const tkToday=(s,now)=>{const d=monT(s);return !!d&&new Date(d).toDateString()===new Date(now).toDateString()};
function tkGroups(now){
  const g={none:[],wait:[],doing:[],hold:[],done:[],before:[]};
  for(const x of tkAll()){const k=tkG(x.t);if(k!=='done'||(!x.t.skip&&tkToday(x.t.closed_at||x.t.updated_at,now)))g[k].push(x)}
  const up=x=>monT(x.t.updated_at)||monT(x.t.opened_at),bad=x=>(tkLate(x.t,now)?2:0)+(x.t.state==='blocked'?1:0);
  g.before.sort((a,b)=>tkSaidAt(b.t)-tkSaidAt(a.t));g.none.sort((a,b)=>tkSaidAt(a.t)-tkSaidAt(b.t));g.wait.sort((a,b)=>up(a)-up(b));
  g.doing.sort((a,b)=>bad(b)-bad(a)||up(b)-up(a));   // 標紅、卡住的在前，再來最近更新的
  g.hold.sort((a,b)=>((a.t.state==='scheduled')-(b.t.state==='scheduled'))||(a.t.state==='scheduled'?(monT(a.t.start_at)||9e15)-(monT(b.t.start_at)||9e15):up(b)-up(a)));
  g.done.sort((a,b)=>monT(b.t.closed_at)-monT(a.t.closed_at));
  g.badge=g.none.concat(g.wait);g.red=g.none.length>0;
  return g}

// ---- 頂列與分頁數字 ----
{const mp48=monPaint;   // 接在原本的後面（頂列收放還掛在它上面），寫頂列鈕的字
monPaint=function(){mp48();
  const {t}=monAll(),b=$('monBtn');
  if(b){let cls,txt,short;
    if(!t.n){cls='idle';txt=short='主企劃'}
    else if(t.off){cls='warn';txt=t.off===t.n&&t.n>1?'主企劃都離線':t.n>1?t.off+' 個專案離線':'主企劃離線';short=t.n>1?t.off+' 個離線':'離線'}
    else{cls='ok';txt=t.n>1?'主企劃都在線':'主企劃在線';short='在線'}
    b.className='mini mon '+cls;b.title='主企劃視窗在不在線；點了到「交辦」看每件事的進度';
    const sp=b.querySelector('span');sp.textContent='';sp.appendChild(el('span','mfull',txt));sp.appendChild(el('span','mshort',short))}
  tkPaint()};}
{const b=$('monBtn');if(b){b.onclick=()=>tkGo()}}
// 工單（sheet，role=dialog）按 Esc 關掉，焦點回到那張卡（52842c0 重測退回）；有別的對話框或選單開著時不搶
document.addEventListener('keydown',e=>{
  if(e.key!=='Escape'||!TK.sel||(typeof modalN==='number'&&modalN)||document.querySelector('.modal,.ddmenu,.vw'))return;
  const s=document.querySelector('#pane-tasks .v48sheet');if(!s||!s.getClientRects().length)return;
  e.preventDefault();e.stopPropagation();const k=TK.sel;TK.sel=null;tkRender();
  const c=[...document.querySelectorAll('#pane-tasks .v48card')].find(x=>x.dataset.k===k),b=c&&c.querySelector('.v48open');if(b)b.focus({preventScroll:true})},true);
function tkGo(){if(isMobile())setMode('tasks');else setTab('tasks')}
function tkPaint(){
  const now=Date.now(),g=tkGroups(now),n=g.badge.length,late=g.red,N=$('tkN');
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
// 停著的固定寫為什麼停：他那句話＋時間（總監 01-02）。hold.at 是格子標停著的時間，不是他講話的時間；有 said_at 才寫「你幾點說」
function tkHold(p,t){
  const h=t.hold&&typeof t.hold==='object'?t.hold:{},q=String(h.quote||'');
  if(tkPriv(p))return el('div','v48now hold','為什麼停著，到'+tkName(p)+'頁看');
  const a=tkMDHM(h.said_at),b=tkMDHM(h.at);
  return el('div','v48now hold',(q?(a?'你 '+a+' 說：':'你說：')+(/^（.*這裡不抄）$/.test(q)?q:'「'+tkCut(q,120)+'」'):'沒記是你哪一句話')+(b?' · '+b+' 起停著':''))}
function tkNow(t){const n=Array.isArray(t.notes)&&t.notes[0];return n&&n.text?(hm(n.at)?hm(n.at)+' ':'')+n.text:(t.note||'')}
function tkWho(t){
  const name=String(t.owner||'主企劃'),row=tkPaneRow(t.pane),w=el('span','v48who'+(row===null?' off':row?'':' unk'));
  w.append(el('i','d'));w.append(name+(t.pane?' · '+t.pane:'')+(row===null?' · 離線':''));return w}
function tkAge(t,now){
  const a=el('div','v48age');
  if(t.state==='unclaimed'){const d=tkSaidAt(t);a.append(d?tkMDHM(t.opened_at||t.said&&t.said.at)+' 講的':'');return a}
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
  const c=el('div','v48ck '+st+(t.state==='done'?(v?' ok':tkRep(t)?' grey rep':' grey'):'')),lbl=t.state==='done'?(t.boss_closed?'你按了「'+(TK_BOSS[t.boss_closed]||'')+'」':v?'已完成，'+t.verified.by+' 確認過':tkTicked(t)?'已完成，'+tkTicked(t):tkRep(t)?'已完成，'+tkRep(t):!tkHasRes(t)?'已完成，沒有填結果':'已完成'):(TK_ST[t.state]||TK_ST.doing)[1];
  c.setAttribute('aria-label',lbl);c.title=lbl;if(t.state==='done'&&(v||tkTicked(t)))c.textContent='✓';return c}   // ✓ 只給他打過勾、他確認過、他自己按「我做完了」的
// 最後一步是他打勾結案的：只寫幾點打勾，不算「確認過」、不給綠勾（總監 01-02）
function tkTicked(t){const a=t.state==='done'&&Array.isArray(t.steps)?t.steps:[],x=a[a.length-1];return x&&x.boss&&tkOk(x)?'你 '+hm(x.tick.at)+' 打勾':''}
// 綠勾＝已結案＋有結果＋有人確認（重測退回一；後端 console_task.is_green 同一個判斷，確認時後端也擋）
function tkHasRes(t){return Array.isArray(t.results)&&t.results.some(r=>r&&r.value)}
function tkGreen(t){return t.state==='done'&&!!(t.verified&&t.verified.by===OWNER)&&tkHasRes(t)}
// 誰結案的：只寫資料裡記的那一個，格子自己報的標「自稱」；不拿負責人代替（負責人可能寫的就是本人）
function tkCloser(t){const c=!!t.done_by_claimed;return t.done_by===OWNER&&!c?'你':t.done_by?t.done_by+(c?'（自稱）':''):'沒記是誰'}
// 指令列「回報已驗」（總監 12-07）：灰色空心勾＋這一句；不是綠勾、不算驗收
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
// 標題＝他的原話；沒記到原話、或原話不能在這一頁顯示的，用格子寫的標題。展開看全文與時間
function tkSaidTitle(p,t){
  const s=t.said&&typeof t.said==='object'?t.said:null;
  return s&&s.quote&&s.by===OWNER&&!tkPriv(p)?String(s.frag||(tkParts(p,t)?'':s.quote)):''}
// 同一則話拆成幾件（同一個 msg，不算「這句不用做」的）：回 [第幾件, 共幾件, 還有幾件沒人接]；只有一件回 null
function tkParts(p,t){
  if(!t.msg||t.skip)return null;
  const a=((MON.d[p]||{}).tasks||[]).filter(x=>x.msg===t.msg&&!x.skip);if(a.length<2)return null;
  a.sort((x,y)=>(x.part||99)-(y.part||99)||monT(x.opened_at)-monT(y.opened_at)||(x.id<y.id?-1:1));
  const n=a.filter(x=>x.state==='unclaimed').length;return [a.findIndex(x=>x.id===t.id)+1,a.length,n<a.length?n:0]}
function tkSrc(s){const c=s.src||{},n=c.title?'「'+c.title+'」':'';return c.kind==='doc'?'你在'+n+'那份文件上回的':c.kind==='decide'?'你在卡片'+n+'上留的話':c.kind==='chat'?'你在對話裡說':'你說'}
function tkTitle(p,t){
  const k=tkKey(p,t),s=t.said,mine=!!(s&&s.quote&&s.by===OWNER&&!tkPriv(p)),said=tkSaidTitle(p,t);
  if(!mine){const w=el('div','v48tt');w.append(el('div','v48t',t.title||'（沒有標題）'));const sd=tkSaidLine(p,t);if(sd)w.append(sd);return w}
  const d=el('details','v48tt');d.open=!!TK.said[k];d.ontoggle=()=>{if(d.open)TK.said[k]=1;else delete TK.said[k]};
  const m=el('summary','');m.append(el('span','v48t',said?'「'+said+'」':t.title||'（沒有標題）'),el('span','v48more','看原話'));d.append(m);
  m.onclick=()=>{if(d.open)delete TK.said[k];else TK.said[k]=1};   // 按下去當場記：toggle 晚一步才來，中間碰上自動更新會收起來（總監 01-02）
  const q=el('div','v48quote');q.append(el('small','',tkMDHM(s.at)+'　'+tkSrc(s)));q.append(s.text||s.quote);if(s.images)q.append(el('small','','（還貼了 '+s.images+' 張圖）'));
  if(s.chat_id){const a=el('a','',' 到對話裡看這一句 ›');a.href='#';a.onclick=e=>{e.preventDefault();tkJump(p,s.chat_id)};q.append(a)}
  d.append(q);
  const w=el('div','');w.append(d);
  const tt=String(t.title||'').trim();if(tt&&said&&tkCut(tt,40)!==tkCut(s.quote,40)&&tt!==said)w.append(el('div','v48job','這件：'+tt));
  return w}
function tkCard(x,now,multi){
  const {p,t}=x,g=tkG(t),st=TK_ST[t.state]||TK_ST.doing,c=el('div','v48card'+(t.state==='done'?' isdone':'')+(TK.sel===tkKey(p,t)?' sel':''));
  c.dataset.k=tkKey(p,t);c.dataset.g=g;
  c.append(tkCk(t));
  const m=el('div','v48mid');m.append(tkTitle(p,t));
  const meta=el('div','v48meta');
  if(t.state==='unclaimed'){const d=tkSaidAt(t),late=tkNoneLate(t,now);
    meta.append(t.before?el('span','v48tag','上線前講的'):el('span','v48who nobody','還沒人接'));if(d&&!t.before)meta.append(el('span',late?'v48late':'',now-d<60000?'剛剛講的':'已經放了 '+fmtDur(now-d)));if(t.claim_nudged_at)meta.append(el('span','',hm(t.claim_nudged_at)+' 催過主企劃'))}
  else meta.append(tkWho(t));
  if(multi)meta.append(el('span','',tkName(p)));
  if(t.state==='blocked')meta.append(el('span','v48st stuck','卡住'));
  if(t.state==='replied')meta.append(el('span','','你回了，等它接手'));
  if(t.state!=='done'){const d=monDue(t);
    if(d)meta.append(el('span',d<now&&g==='doing'?'v48due late':'v48due','期限 '+tkMDHM(t.due)+(t.due_guess?'（從預計猜的）':'')));
    else if(t.eta)meta.append(el('span','','預計 '+t.eta))}
  if(t.state==='done'&&t.boss_closed)meta.append(el('span','',(hm(t.closed_at)?hm(t.closed_at)+' ':'')+(t.done_by||'你')+' 按了「'+(TK_BOSS[t.boss_closed]||'')+'」'));
  else if(t.state==='done'){const v=tkGreen(t);meta.append(el('span','',(tkTicked(t)?'已結案':tkCloser(t)+' '+(hm(t.closed_at)||'')+' 結案')+(v?' · '+t.verified.by+' 確認':tkTicked(t)?' · '+tkTicked(t):tkRep(t)?' · '+tkRep(t):'')))}
  const pt=tkParts(p,t);if(pt)meta.append(el('span','v48tag','同一則話 '+pt[1]+' 件之 '+pt[0]+(pt[2]&&t.state!=='unclaimed'?'，還有 '+pt[2]+' 件沒人接':'')));
  m.append(meta);
  if(t.state==='waiting_zhi')m.append(tkAskLine(p,t));
  else if(t.state!=='unclaimed'){if(t.state==='hold')m.append(tkHold(p,t));const nw=tkNow(t);if(nw&&!(t.state==='hold'&&/停著：「/.test(nw)))m.append(el('div','v48now',(t.state==='blocked'?'卡在：':'')+tkCut(nw,160)))}
  m.append(tkSteps(t,now));
  if(t.state==='done'||(!tkStepWait(t)&&Array.isArray(t.results)&&t.results.length))m.append(tkChips(t));
  const qo=tkQuota(p,t);if(qo)m.append(qo);
  if(tkStepWait(t))m.append(tkTick(p,t));else if(t.state==='waiting_zhi')m.append(tkBossBar(p,t));
  const row=el('div','v48lk');
  if(t.state==='unclaimed'){const b=el('button','btn v48poke',t.claim_nudged_at&&now-monT(t.claim_nudged_at)<600000?'已經催主企劃了':'現在就催主企劃');b.type='button';b.disabled=TK.posting||b.textContent[0]==='已';b.onclick=()=>tkPost('poke',p,{id:t.id},'已經催主企劃了');row.append(b)}
  const b=el('button','v48open','進度紀錄 ›');b.type='button';b.onclick=()=>tkSelect(x);row.append(b);m.append(row);
  c.append(m);c.append(tkAge(t,now));return c}
// ---- 12-08 本人一下按掉「等你」（總監派；本人 15:11「我要怎麼樣讓它確定完成…我怎麼會知道我要填什麼值」）----
// 每件等你：第一行一句「在等你：…」（最新一筆進度），有卡的給「去回答 ›」；底下兩顆：我做完了／這件不用了。
// 不用填結果；後端只收本人登入、簽章驗過的（POST close），按掉後撤那張卡、該專案對話留一行。
const TK_BOSS={done:'我做完了',drop:'這件不用了'};
// 12-31（巡檢抓到）：「去回答」只連還開著的卡。卡被換成新的（replaced_by）就連到最後那一張；答過或收掉、又沒有新的，不顯示。
//   各案的卡這一頁手上不一定有，向伺服器問那幾張（GET items?ids=），記 30 秒；第一次還沒問到先不顯示，讀不到就照舊連原來那張。
const TKC={d:{},busy:{}};
function tkCardOf(p,t){   // 回要開的那張卡的 id；空字串＝不顯示
  const id=t.waiting_item;if(!id||typeof jpGo!=='function')return '';
  const c=TKC.d[p+'|'+id];if((!c||Date.now()-c.at>30000)&&!TKC.busy[p])TKC.busy[p]=setTimeout(()=>tkCardLoad(p),0);
  return c?c.to:''}
async function tkCardLoad(p){
  const ids=[...new Set(tkAll().filter(x=>x.p===p&&x.t.state==='waiting_zhi'&&x.t.waiting_item).map(x=>x.t.waiting_item))],m=new Map();let err=false;
  try{let ask=ids;for(let n=0;ask.length&&n<10;n++){
    const r=await fetch('/__console/'+enc(p)+'/items?ids='+encodeURIComponent(ask.join(','))+'&t='+Date.now(),{cache:'no-store'});if(!r.ok)throw 0;
    const L=(await r.json()).items||[];for(const it of L)m.set(it.id,it);
    ask=[...new Set(L.map(it=>it.replaced_by).filter(x=>x&&!m.has(x)))]}}catch(e){err=true}
  let ch=false;
  for(const id of ids){let it=m.get(id),bad=err||!it;const seen=new Set();
    while(!bad&&it&&!isOpen(it)&&it.replaced_by&&!seen.has(it.id)){seen.add(it.id);it=m.get(it.replaced_by);if(!it)bad=true}
    const k=p+'|'+id,old=TKC.d[k],to=bad?(old?old.to:id):isOpen(it)?it.id:'';
    if(!old||old.to!==to)ch=true;TKC.d[k]={at:Date.now(),to}}
  delete TKC.busy[p];
  if(ch&&S.tab==='tasks'){const a=document.activeElement;if(!(a&&a.closest&&a.closest('#pane-tasks')&&/^(INPUT|SELECT|TEXTAREA)$/.test(a.tagName)))tkRender()}}
function tkAskLine(p,t){
  // 最新一筆進度；跳過系統自己寫的「某某 改成等你」（那句不是在等什麼）
  const ns=(Array.isArray(t.notes)?t.notes:[]).map(x=>x&&String(x.text||'')).filter(x=>x&&!/ 改成等你$/.test(x));
  const n=ns[0]||(/ 改成等你$/.test(String(t.note||''))?'':(t.note||''));
  const d=el('div','v48now v48ask');d.append(el('b','','在等你：'));d.append(n?tkCut(n,120):'（格子沒寫在等什麼，可以按「問一下進度」）');
  const go=tkCardOf(p,t);if(go){const a=el('a','',' 去回答 ›');a.href='#';a.onclick=e=>{e.preventDefault();e.stopPropagation();jpGo({p,i:go})};d.append(a)}
  return d}
// ---- 01-02 第二段：步驟條。有步驟的照資料畫；沒有步驟的只畫走到哪裡。
// 總監 01-02 02:3x：只有資料裡真的有他的打勾紀錄（tick.at）才畫成打過勾；不是他的話來的工作（沒有 ask）不畫「你打勾」那一格 ----
const tkOk=x=>x.state==='ok'&&(!x.boss||!!(x.tick&&x.tick.at));
function tkSteps(t,now){
  const o=el('ol','v48steps'),put=(c,n,you)=>{const li=el('li',c+(you?' you':''));li.append(el('i'),el('span','',n));if(c==='tick'||c==='doing'||c==='miss'||c==='stop')li.setAttribute('aria-current','step');o.append(li)};
  const g=tkG(t),bad=tkLate(t,now)||t.state==='blocked';
  if(Array.isArray(t.steps)&&t.steps.length){
    const cur=t.steps.findIndex(x=>x.state!=='ok');
    t.steps.forEach((x,i)=>put(x.state==='ok'?(tkOk(x)?'ok':'lock'):i!==cur||g==='done'||g==='before'?'lock':g==='none'?'miss':g==='hold'?'stop':x.boss?'tick':bad?'miss':'doing',
      String(x.name||'')+(x.redo?'（重做）':'')+(x.state==='ok'&&!tkOk(x)?'（沒有打勾紀錄）':''),!!x.boss));return o}
  const at={none:1,before:1,hold:1,doing:2,wait:2,done:9}[g],c={none:'miss',before:'lock',hold:'stop',wait:'tick'}[g]||(bad?'miss':'doing');
  const N=['收到',g==='hold'?(t.state==='scheduled'?'排定':'停著'):'派出去',g==='wait'?'等你回覆':t.ask?'做':'做中'];if(!t.ask)N.push('結案');else if(g!=='done')N.push('你打勾');
  N.forEach((n,i)=>put(i<at?'ok':i===at?c:'lock',n,!!t.ask&&i===3));return o}
// 打勾、退回：有 step_wait 就出現（他在卡上回了、但不算打勾也不算退回的，狀態是 replied，照樣能按）；停著的不出現；伺服器只收本人登入、簽章驗過的
const tkStepWait=t=>Number.isInteger(t.step_wait)&&!['hold','done','unclaimed'].includes(t.state);
function tkTick(p,t){
  const cur=(t.steps||[])[t.step_wait]||{};   // at＝畫面上看到的那一步的時間：別的裝置按過、或退回重做過，伺服器就不收
  // 手機底部輸入列（v15）靠格子的名字認是哪一格、草稿也跟著名字走：名字要寫明哪一件、第幾步、第幾次，才不會寫到別件、也不會帶出上次的原因
  const nb=(t.steps||[]).reduce((n,x)=>n+(Array.isArray(x.backs)?x.backs.length:0),0);
  const rk=tkKey(p,t)+'|'+t.step_wait+'|'+nb,w=el('div','v48act'),rs=Array.isArray(t.results)?t.results:[];
  if(rs.length){const b=el('div','v48back','交回的東西：');b.append(tkChips(t));w.append(b)}
  const B=el('div','v48btns'),go=el('button','btn v48tick',t.step_wait===(t.steps||[]).length-1?'打勾，結案':'打勾，往下一步'),rj=el('button','btn','退回');go.type=rj.type='button';go.disabled=rj.disabled=TK.posting;B.append(go,rj);w.append(B);
  const f=el('form','v48rej'),i=el('input');i.type='text';i.maxLength=500;i.placeholder='退回的原因，一句話';i.setAttribute('aria-label','退回「'+tkCut(t.title,24)+'」第 '+(t.step_wait+1)+' 步的原因'+(nb?'（第 '+(nb+1)+' 次）':''));i.value=TK.rej[rk]||'';f.hidden=!(rk in TK.rej);
  const sb=el('button','btn','送出退回');sb.type='submit';sb.disabled=TK.posting;f.append(i,sb);w.append(f);
  // 他在這裡按了，那張卡會跟著結掉：先記下來，卡片那邊就不跳「撤回了，不用選」（v57）；沒成功就拿掉
  const mine=q=>{const c=cur.item;if(c){TK.mine[c]=1;q.then(v=>{if(!v)delete TK.mine[c]})}};
  i.oninput=()=>{TK.rej[rk]=i.value};   // 只放這個分頁的記憶體：自動更新時打到一半的字還在
  rj.onclick=()=>{f.hidden=!f.hidden;if(f.hidden)delete TK.rej[rk];else{TK.rej[rk]=i.value;i.focus()}};
  go.onclick=()=>mine(tkPost('tick',p,{id:t.id,step:t.step_wait,at:cur.at},'打勾了，往下一步',()=>{delete TK.rej[rk]}));
  f.onsubmit=e=>{e.preventDefault();mine(tkPost('reject',p,{id:t.id,step:t.step_wait,at:cur.at,why:i.value.trim()},'退回了',()=>{delete TK.rej[rk]}))};
  if(cur.item)w.append(el('p','v48same','這一格就是「待我處理」裡的那張卡，在哪一邊按都算。'));
  return w}
// ---- 主企劃標成「這句不用做」的（結案後 24 小時內看得到，可以改回要做） ----
function tkSkips(multi){
  const a=tkAll().filter(x=>x.t.state==='done'&&x.t.skip).sort((a,b)=>monT(b.t.skip.at)-monT(a.t.skip.at));if(!a.length)return null;
  const d=el('details','v48skip'),s=el('summary','','主企劃標成「這句不用做」的 ');s.append(el('b','',String(a.length)),' 句');d.append(s);d.open=!!TK.open.skip;d.ontoggle=()=>{TK.open.skip=d.open};
  const L=el('div','v48list'),hid={};
  for(const {p,t} of a){if(multi&&tkPriv(p)){hid[p]=(hid[p]||0)+1;continue}
    const sd=t.said||{},mine=!!(sd.by&&sd.by===OWNER&&sd.quote),r=el('div','v48sk'),q=el('div','v48skq');r.dataset.k=tkKey(p,t);
    q.append(el('small','',tkMDHM(sd.at||t.opened_at)+'　'+(mine?tkSrc(sd):sd.by&&sd.by!==OWNER?sd.by+' 派（不是你直接交代的）':'對不到是誰說的')+(multi?'　'+tkName(p):'')),mine?'「'+(sd.text||sd.quote)+'」':String(t.title||'（沒有標題）'),el('small','','主企劃寫的原因：'+(t.skip.why||'沒有寫')));
    const b=el('button','btn','這句要做');b.type='button';b.disabled=TK.posting;b.onclick=()=>tkPost('redo',p,{id:t.id},'改成要做了，排到最上面等人接');r.append(q,b);L.append(r)}
  for(const p of Object.keys(hid))L.append(el('div','v48none v48priv',tkName(p)+' '+hid[p]+' 句（內容只在'+tkName(p)+'的頁面）'));
  d.append(L);return d}
// ---- 總監頁：每個專案一行，只有數字；點了進那個專案 ----
async function tkAsks(){
  if(!tkMulti())return;
  try{const r=await fetch('/__mods/tasks/api/asks?project='+enc(S.p),{cache:'no-store'});if(!r.ok)return;const j=await r.json(),n=JSON.stringify(j.n||{});if(n!==JSON.stringify(TK.asks)){TK.asks=j.n||{};if(S.tab==='tasks')tkPaint()}}catch(e){}}
function tkOverview(){
  if(!TK.asks)return null;const ks=Object.keys(TK.asks).filter(p=>p!==S.p);if(!ks.length)return null;
  const v=p=>TK.asks[p]||{},d=el('details','v48ovr');d.open=TK.open.ovr!==false;d.ontoggle=()=>{TK.open.ovr=d.open};
  d.append(el('summary','','各專案'));
  ks.sort((a,b)=>(v(b).none||0)-(v(a).none||0)||(v(b).wait||0)-(v(a).wait||0));
  for(const p of ks){const b=el('button','v48or'),x=(typeof PROJECTS!=='undefined'?PROJECTS:[]).find(q=>q.path===p),c=el('i');b.type='button';b.dataset.p=p;if(x&&x.color)c.style.background=x.color;
    b.append(c,el('b','',tkName(p)),el('span','v48n'+(v(p).none?' none':''),'沒人接 '+(v(p).none||0)),el('span','v48n'+(v(p).wait?' wait':''),'等你打勾 '+(v(p).wait||0)),el('em','','›'));
    b.onclick=()=>{switchProject(p);setTab('tasks')};d.append(b)}
  return d}
function tkBossBar(p,t){
  const w=el('div','v48boss');w.onclick=e=>e.stopPropagation();w.onkeydown=e=>e.stopPropagation();
  const mk=(txt,cls,fn)=>{const b=el('button','btn '+(cls||''),txt);b.type='button';b.disabled=TK.posting;b.onclick=fn;w.append(b);return b};
  mk(TK_BOSS.done,'v48go',()=>tkPost('close',p,{id:t.id,how:'done'},'已結案：'+tkCut(t.title,20)));
  mk(TK_BOSS.drop,'',()=>tkPost('close',p,{id:t.id,how:'drop'},'已結案（不用了）：'+tkCut(t.title,20)));
  return w}
// 負責的那格額度用完就寫在卡片上（v32 的 qtTaskPane，沒有 v32 時不寫）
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
  const hd=el('div','v48hd');hd.append(el('h2','','你交辦的事'));if(!multi&&PROJ)hd.append(el('span','v48proj',tkName(S.p)));main.append(hd);
  main.append(el('p','v48lead',multi?'你在各專案講過、要人去做的事。沒人接的和等你打勾的排最上面。':'你在這一頁講過、要人去做的事。沒人接的和等你打勾的排最上面。'));
  const all=TK_GRP.reduce((n,k)=>n+g[k].length,0),bar=el('div','v48all');bar.setAttribute('aria-hidden','true');
  for(const k of TK_GRP)if(g[k].length){const i=el('i',k);i.style.flexGrow=g[k].length;bar.append(i)}
  const seg=el('div','v48chips');
  for(const [k,lb,n] of [['','全部',all],['none','沒人接',g.none.length],['wait','等你打勾',g.wait.length],['doing','做中',g.doing.length],['hold','排定或停著',g.hold.length],['done','今天完成',g.done.length]]){
    const b=el('button','v48c '+k+(TK.seg===k?' on':''),lb);b.type='button';b.setAttribute('aria-pressed',TK.seg===k);b.dataset.f=k;b.append(el('b',n?'':'z',String(n)));
    b.onclick=()=>{TK.seg=TK.seg===k?'':k;TK.sel=null;tkRender();if(TK.seg==='done')tkArchLoad()};seg.append(b)}
  main.append(bar,seg);
  if(!TK.seg){const ov=multi&&tkOverview();if(ov)main.append(ov)}
  const loading=!tkScope().some(p=>MON.d[p.path]),ro=!!(PROJ&&PROJ.readonly);
  if(loading&&ro&&TK.ro!==S.p){const p=PROJ;TK.ro=p.path;monLoad(p).then(d=>{MON.d[p.path]=d}).catch(()=>{}).finally(()=>{TK.ro='';if(S.p===p.path&&S.tab==='tasks')tkRender()})}   // 唯讀專案平常不讀，第一次打開時自己讀一次
  // 頂列「離線提醒」與「看是哪個」都到這裡（總監 12-07）：最上面寫哪幾個專案的主企劃離線
  // 範圍跟頂列「離線提醒」一樣是全部專案（monAll），不只這一頁看得到的工作
  {const off=monAll().list.filter(s=>!s.online).map(s=>s.p.name||s.p.path);
   if(off.length)main.append(el('div','v48off','主企劃離線：'+off.join('、')+'（交給他們的工作，回來前不會動）'))}
  if(TK.seg==='done')main.append(tkArchView(multi));
  else if(loading)main.append(el('div','v48none','讀取中…'));
  else{
    const SUB={none:'你講了，還沒有人去做。滿 10 分鐘標紅',wait:'做到這裡停下來了，等你',doing:'有人在做。沒期限的 3 小時沒更新標紅，有期限的過了才標紅',hold:'排定的時間還沒到，或你說先等等的',done:'全部的點上面「今天完成」，可以搜尋',before:'這一塊上線以前的話，補進來給你看，還沒有人認'};
    const NAME={none:'沒人接',wait:'等你打勾',doing:'做中',hold:'排定或停著',done:'今天完成',before:'上線前講的'};
    for(const k of TK_GRP.concat('before')){const list=g[k];if(TK.seg&&TK.seg!==k)continue;if(!list.length&&TK.seg!==k)continue;
      const d=el('details','v48grp g-'+k);d.open=TK.seg===k||(k in TK.open?TK.open[k]:k!=='done'&&k!=='before');d.ontoggle=()=>{if(!TK.seg)TK.open[k]=d.open};
      const s=el('summary','');s.append(el('i','dot'),NAME[k]+' ',el('b','',String(list.length)),el('span','',SUB[k]));d.append(s);
      if(!list.length)d.append(el('div','v48none','沒有。'));
      else{   // 不外顯的專案（本人直接對接）在別的頁面只出件數，不出卡片（總監 12-08 驗收第二條）
        const L=el('div','v48list'),hid={};
        for(const x of list){if(multi&&tkPriv(x.p))hid[x.p]=(hid[x.p]||0)+1;else L.append(tkCard(x,now,multi))}
        for(const p of Object.keys(hid))L.append(el('div','v48none v48priv',tkName(p)+' '+hid[p]+' 件（內容只在'+tkName(p)+'的頁面）'));
        d.append(L)}
      main.append(d)}
    if(!all&&!g.before.length&&!TK.seg)main.append(el('div','v48none','目前沒有交辦。'));
    if(!TK.seg){const sk=tkSkips(multi);if(sk)main.append(sk)}
    const errs=tkScope().filter(p=>MON.d[p.path]&&MON.d[p.path].err);
    if(errs.length)main.append(el('div','v48none v48err','有 '+errs.length+' 個專案的工作清單這次讀不到，上面可能不是全部；30 秒後再讀。'))}
  body.append(main);
  const x=TK.sel&&tkFind(TK.sel);
  if(x){const bk=el('div','v48bk');bk.onclick=()=>{TK.sel=null;tkRender()};body.append(bk,tkSheet(x,now,multi))}else TK.sel=null;   // 手機：sheet 後面一層暗底，點外面收起
  body.classList.toggle('has',!!x);
  r.replaceChildren(body);main.scrollTop=sc}
function tkFind(k){
  const i=k.indexOf('|'),p=k.slice(0,i),id=k.slice(i+1),d=MON.d[p];
  const t=d&&d.tasks.find(t=>t.id===id);if(t)return {p,t};
  const a=(TK.arch.items||[]).find(x=>x.p===p&&x.t.id===id);return a||null}
function tkSelect(x){TK.sel=tkKey(x.p,x.t);tkRender();const s=document.querySelector('#pane-tasks .v48sheet');if(s){s.scrollTop=0;const h=s.querySelector('h3');if(h)h.focus({preventScroll:true})}}

// ---- sheet ----
function tkSheet(x,now,multi){
  const {p,t}=x,st=TK_ST[t.state]||TK_ST.doing,s=el('div','v48sheet');s.setAttribute('role','dialog');s.setAttribute('aria-label','工單：'+(t.title||''));
  const top=el('div','v48sh');top.append(el('div','v48gr'));const cx=el('button','mini','關閉');cx.type='button';cx.onclick=()=>{TK.sel=null;tkRender()};top.append(cx);s.append(top);
  const h=el('h3','',t.title||'（沒有標題）');h.tabIndex=-1;s.append(h);
  const b=el('div','v48hb');b.append(el('span','v48st '+st[0],st[1]));if(t.state==='done'&&(tkGreen(t)||tkRep(t)))b.append(el('span','v48st '+(tkGreen(t)?'done':'grey'),tkGreen(t)?t.verified.by+' 確認過':tkRep(t)));s.append(b);
  const sd=t.said&&typeof t.said==='object'?t.said:null;
  if(sd&&(sd.quote||sd.at)){const q=el('div','v48quote');
    q.append(el('small','',(sd.by&&sd.by!==OWNER?sd.by+' '+tkMDHM(sd.at)+' 派':!sd.by?'交代時間 '+tkMDHM(sd.at)+(sd.chat_id?'（那一則沒驗過登入，不標誰說的）':'（對不到原話，不標誰說的）'):'你 '+tkMDHM(sd.at)+' 在'+tkName(p)+'對話裡說')+(sd.from_title?'（時間從舊標題抽出）':'')));
    if(sd.quote&&tkPriv(p))q.append(el('div','v48faint','原話在'+tkName(p)+'頁（不在這裡顯示內文）'));
    else if(sd.quote)q.append('「'+(sd.text||sd.quote)+'」');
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
  if(t.state==='done'){put('完成',tkMDHM(t.closed_at)+(t.done_by?' · '+t.done_by+(t.done_by_claimed?'（自稱）':'')+' 標的':''));if(tkGreen(t))put('確認',t.verified.by+' · '+tkMDHM(t.verified.at));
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
  s.append(el('div','v48sub','結果在哪'));s.append(tkChips(t));
  const btns=el('div','v48btns');
  const open=['doing','replied','waiting_zhi','blocked','scheduled'].includes(t.state);
  const mk=(txt,cls,fn)=>{const b=el('button','btn '+(cls||''),txt);b.type='button';b.disabled=TK.posting;b.onclick=fn;btns.append(b);return b};
  // 舊面板 v39：等你決定的工作有 waiting_item（console_show.py --task 寫）時，一鍵開到那張待我處理卡
  const go=t.state==='waiting_zhi'?tkCardOf(p,t):'';if(go)mk('去回答 ›','v48wi',()=>jpGo({p,i:go}));
  if(open){
    mk('問一下進度','',()=>tkPost('ask',p,{id:t.id},'已送出：問'+(t.pane||'主企劃')+'進度'))}
  s.append(btns);
  if(t.state==='waiting_zhi'){s.append(tkAskLine(p,t));s.append(tkBossBar(p,t))}
  return s}
async function tkPost(op,p,body,okMsg,after){
  if(TK.posting)return;TK.posting=true;tkRender();
  try{const r=await fetch('/__mods/tasks/api/'+op+'?project='+encodeURIComponent(p),{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
    const j=await r.json().catch(()=>({}));
    if(r.status===409&&(op==='tick'||op==='reject')){toast('這一步有變動，請再看一次');return}
    if(!r.ok){if(r.status===403&&['close','tick','reject','redo'].includes(op)){toast(j.error||'只收你登入後按的');return}toast(r.status===404&&!j.error?'這台的中控台還沒有交辦模組':(j.error||('沒成功（HTTP '+r.status+'）')));return}
    if(op==='ask'&&j.sent===false){toast('沒送進 '+(j.to||'那一格')+'：'+(j.why||'原因不明'));return}
    if(op==='tick'&&j.state==='done')okMsg='你打勾了，已結案';
    toast(okMsg+(op==='ask'&&j.to==='對話'?'（這件沒有格號，寫進對話給主企劃）':''),true);if(after)after();
    if(TK.seg==='done')tkArchLoad();return true;
  }catch(e){toast('連不到伺服器，沒有送出')}
  finally{TK.posting=false;await monRefresh();tkRender()}}

// ---- 看原話：只在那件工作自己的專案對話裡找 ----
function tkJump(p,id){
  const t=((MON.d[p]||{}).tasks||[]).find(x=>x.win&&x.said&&x.said.chat_id===id),no=t?'這一句是在下窗講的，請到下窗的對話看':'那一則在更早的訊息裡，請到「紀錄」搜尋（原話已記在工單裡）';
  const go=()=>{const box=$('msgs'),m=box&&box.querySelector('.msg[data-id="'+CSS.escape(id)+'"]');if(!m)return false;
    if(isMobile())setMode('chat');m.scrollIntoView({block:'center'});m.classList.add('flash');setTimeout(()=>m.classList.remove('flash'),1600);return true};
  if(p!==S.p){switchProject(p);let n=0;const iv=setInterval(()=>{if(go())clearInterval(iv);else if(++n>30){clearInterval(iv);toast(no)}},200);return}
  if(!go())toast(no)}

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
{const st48=setTab;setTab=function(t,k){st48(t,k);if(t==='tasks'){tkRender();monRefresh();tkAsks();if(TK.seg==='done')tkArchLoad()}}}
{const sw48=switchProject;switchProject=function(path){sw48(path);TK.sel=null;TK.arch.items=null;TK.arch.proj='';if(S.tab==='tasks'){tkRender();if(TK.seg==='done')tkArchLoad()}}}
// ---- 他按送出（對話或回卡）成功後，請後台馬上把那句話列進來；沒成功也沒關係，每分鐘那一輪會補（程式格二 01-02 約定第三節） ----
{const po48=post;post=async function(action,body){const p=S.p,r=await po48(action,body);if(r&&(action==='say'||action==='reply'))tkSync(p);return r}}
async function tkSync(p){try{const r=await fetch('/__mods/tasks/api/sync?project='+enc(p),{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});if(r.ok)await monRefresh()}catch(e){}}
setInterval(()=>{if(!document.hidden&&S.tab==='tasks')tkAsks()},30000);
