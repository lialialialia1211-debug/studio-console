// ======================= v7：頂端「使用說明」連結、任務監控 =======================
// 資料（唯讀，不經伺服器端點）：<專案>/控制台/data/tasks.json、alive.json、chat.jsonl（只讀尾巴）
const MON={d:{},at:0,done:{},busy:false};
const MON_STALE=3*3600000,MON_NOREPLY=3*60000,MON_DEAD=120000,MON_STATES=['doing','waiting_zhi','blocked','done','replied','scheduled'];   // scheduled：排定（12-07 交辦清單），開始前不算進行中、不標紅
// 12-08 交辦徽章（本人 11:54 通過示意，總監定門檻）：有期限（due）的只看期限，過了才算晚；沒期限的才看沒更新的時間（3 小時，後端 console_nudge 的 RED_MIN 一致）
function monDue(t){const d=t&&t.due?Date.parse(t.due):NaN;return Number.isFinite(d)?d:0}
function monLate(t,now){if(!(t.state==='doing'||t.state==='replied')||monIsOwner(t.owner))return false;const d=monDue(t);
  return d?now>d:now-(monT(t.updated_at)||monT(t.opened_at))>MON_STALE}
const monT=s=>{const t=Date.parse(s||'');return isFinite(t)?t:0};
function fmtDur(ms){   // 3 分鐘、1 小時 20 分、2 天 3 小時
  const m=Math.floor(Math.max(0,ms)/60000);
  if(m<1)return '不到 1 分鐘';
  if(m<60)return m+' 分鐘';
  const h=Math.floor(m/60),r=m%60;
  if(h<24)return h+' 小時'+(r?' '+r+' 分':'');
  const d=Math.floor(h/24),hh=h%24;return d+' 天'+(hh?' '+hh+' 小時':'');
}
const fmtAgo=ms=>ms<60000?'剛剛':fmtDur(ms)+'前';
// 12-05 總監：系統代寫、以本人身分記下的訊息（模組送主企劃、開發者待辦交辦）不算「本人說了話沒人回」。
// 它們一定開了一件工作，沒人處理會在任務裡算「久沒更新」，不會被藏掉。新的帶 auto:true，舊的認 data.op＋data.task。
const MON_AUTO_OPS=['send_to_lead','dev_todo_assign'];
// 12-07 總監：本人直接對接的專案在別的頁面只拿得到摘要（伺服器 quote_gate.py：標題換固定字、對話沒有內文，每筆帶 private）；
// 這裡照樣算件數、狀態與時間，內文改寫這句，另給一個「到該專案頁看」的連結
const MON_PRIV='原話只在該專案的頁面';
const monAuto=m=>m.auto===true||!!(m.data&&typeof m.data==='object'&&m.data.task&&MON_AUTO_OPS.includes(m.data.op));

async function monLoad(p){
  const base='/'+enc(p.path)+'/'+enc(CONSOLE)+'/data/',o={tasks:[],alive:null,unans:[],err:false};
  const get=async(n,h)=>{try{return await fetch(base+n+'?t='+Date.now(),{cache:'no-store',headers:h||{}})}catch(e){o.err=true;return null}};
  // 12-14 效能第一階段：對話原本每 30 秒重抓每個專案最後 128 KB，改成只接著上次讀到的位置往後讀（沒新東西時伺服器回 416、0 位元組）。
  // 第一次、或檔案變短（被改寫）時才照舊讀最後 128 KB。tasks.json、alive.json 改成「沒變就不重抓」，見 v52_netslim.js
  const T=MON.tail||(MON.tail={}),tl=T[p.path];
  const [rt,ra,rc]=await Promise.all([get('tasks.json'),get('alive.json'),get('chat.jsonl',{Range:tl?'bytes='+tl.size+'-':'bytes=-131072'})]);
  // 12-05 盤點第 2 件：tasks.json 讀失敗（不是 404＝沒有這個檔）要標 err，不能當成「沒有任務」
  if(rt&&rt.ok){try{const a=await rt.json();if(Array.isArray(a))o.tasks=a.filter(t=>t&&typeof t==='object'&&t.title&&t.state!=='todo').map(t=>Object.assign({},t,{state:MON_STATES.includes(t.state)?t.state:'doing'}));else o.err=true}catch(e){o.err=true}}
  else if(rt&&rt.status!==404)o.err=true;
  if(o.tasks.some(t=>t.private))o.priv=true;
  if(ra&&ra.ok){try{const j=await ra.json();if(j&&j.at)o.alive=monT(j.at);if(j&&typeof j.pane==='string')o.alivePane=j.pane;if(j&&j.watchdog&&j.watchdog.gave_up)o.gaveUp=j.watchdog}catch(e){}}   // 12-05：看門程式提醒滿三次會在 alive.json 加 watchdog 欄
  const total=r=>{const m=/\/(\d+)\s*$/.exec((r&&r.headers.get('Content-Range'))||'');return m?+m[1]:null};
  if(rc&&rc.status===416&&tl){const n=total(rc);
    if(n===tl.size){o.last=tl.last;o.unans=tl.pend.slice()}   // 沒有新的一則：沿用上次整理好的
    else{delete T[p.path];return monLoad(p)}}                   // 檔案變短或讀不出長度：從尾巴重讀
  else if(rc&&rc.ok){try{
    const buf=new Uint8Array(await rc.arrayBuffer());
    const cont=!!(tl&&rc.status===206&&/^bytes\s+(\d+)-/.exec(rc.headers.get('Content-Range')||'')&&+(/^bytes\s+(\d+)-/.exec(rc.headers.get('Content-Range'))[1])===tl.size);
    let cut=buf.lastIndexOf(10);if(cut<0)cut=cont?-1:buf.length-1;   // 只吃到最後一個換行，寫到一半的那行下次再讀
    let txt=new TextDecoder('utf-8').decode(buf.subarray(0,cut+1));
    const start=rc.status===206?+((/^bytes\s+(\d+)-/.exec(rc.headers.get('Content-Range')||'')||[0,NaN])[1]):0;
    if(start!==0&&!cont){const i=txt.indexOf('\n');txt=i<0?'':txt.slice(i+1)}   // 尾巴的第一行可能是斷的；從檔頭讀起（檔案不到 128 KB）時第一行是完整的，不丟（12-16：新專案第一則沒算進監看）
    let pend=cont?tl.pend.slice():[],last=cont?tl.last:undefined;
    for(const ln of txt.split('\n')){if(!ln.trim())continue;let m;try{m=JSON.parse(ln)}catch(e){continue}
      if(m.from==='lead'){pend=[];last=m}else if(m.from==='boss'&&!monAuto(m))pend.push(m)}
    o.last=last;o.unans=pend;
    if(isFinite(start))T[p.path]={size:start+cut+1,last,pend:pend.slice()};else delete T[p.path];
  }catch(e){delete T[p.path]}}
  if(o.last&&o.last.private||o.unans.some(m=>m.private))o.priv=true;
  return o;
}
async function monRefresh(){
  if(MON.busy||!PROJECTS.length)return;MON.busy=true;
  try{
    const L=PROJECTS.filter(p=>!p.readonly);   // 唯讀作品頁沒有 AI 格，不列入在線與任務監控
    const res=await Promise.all(L.map(p=>monLoad(p)));
    L.forEach((p,i)=>{MON.d[p.path]=res[i]});MON.at=Date.now();
  }finally{MON.busy=false}
  monPaint();
}
const GAVEUP_TXT='監看沒掛，已提醒三次';
function monSum(p){   // 一個專案的整理結果（時間全部用現在算，所以每次畫面更新都重算）
  const d=MON.d[p.path];if(!d)return null;
  const now=Date.now(),tasks=d.tasks;
  // 工作單 16：負責人是 本人的不算久沒更新（等 本人決定的本來就不在 doing 裡）
  const doing=tasks.filter(t=>t.state==='doing'||t.state==='replied'),stale=t=>monLate(t,now);
  doing.sort((a,b)=>(stale(b)-stale(a))||(monT(a.opened_at)-monT(b.opened_at)));
  return {p,now,doing,stale,
    blocked:tasks.filter(t=>t.state==='blocked'),waiting:tasks.filter(t=>t.state==='waiting_zhi'),
    done:tasks.filter(t=>t.state==='done'&&now-(monT(t.closed_at)||monT(t.updated_at))<24*3600000).sort((a,b)=>monT(b.closed_at)-monT(a.closed_at)),
    unans:d.unans.filter(m=>now-monT(m.at)>MON_NOREPLY),
    priv:!!d.priv,online:!!d.alive&&now-d.alive<=MON_DEAD,aliveAgo:d.alive?now-d.alive:null,err:d.err,last:d.last||null,gaveUp:d.gaveUp||null};
}
function monAll(){
  const cur=PROJECTS.filter(p=>!p.readonly).sort((a,b)=>(b.path===S.p)-(a.path===S.p));   // 目前專案排最前
  const list=cur.map(monSum).filter(Boolean);
  const t={open:0,late:0,off:0,n:list.length};
  for(const s of list){t.open+=s.doing.length+s.blocked.length+s.waiting.length;t.late+=s.doing.filter(s.stale).length+s.unans.length;if(!s.online)t.off++}
  return {list,t};
}

// ---- 頂端：使用說明連結、任務指示 ----
{
  const a=el('a','mini helplink');a.appendChild(el('span','mfull','使用說明'));a.appendChild(el('span','mshort','說明'));a.setAttribute('aria-label','使用說明');a.id='helpLink';a.href=encodeURI('/'+CONSOLE+'/使用說明.html');a.target='_blank';a.rel='noopener';a.title='這個中控台怎麼用（新分頁打開）';
  const b=el('button','mini mon idle');b.id='monBtn';b.type='button';b.setAttribute('aria-haspopup','dialog');b.setAttribute('aria-expanded','false');b.title='任務監控：還沒給你答案的事是不是還在做';
  b.appendChild(el('i','mdot'));b.appendChild(el('span','','任務監控'));b.onclick=()=>monToggle();
  ($('projSel')._f||$('projSel')).after(a,b);
  const P=el('div','monp');P.id='monP';P.hidden=true;P.setAttribute('role','dialog');P.setAttribute('aria-label','任務監控');
  const h=el('div','monh');h.appendChild(el('b','','任務監控'));h.appendChild(el('span','monsub','每 30 秒自動更新'));
  const x=el('button','mini','關閉');x.type='button';x.id='monX';x.onclick=()=>monClose();h.appendChild(x);
  P.appendChild(h);const body=el('div','monb');body.id='monB';P.appendChild(body);document.body.appendChild(P);
  document.addEventListener('mousedown',e=>{if(!P.hidden&&!isMobile()&&!P.contains(e.target)&&!b.contains(e.target)&&!document.querySelector('.modal'))monClose()});
  document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!P.hidden&&!modalN&&!document.querySelector('.ddmenu,.vw')){monClose();b.focus()}},true);
}
function monToggle(){$('monP').hidden?monOpen():monClose()}
function monOpen(){
  const P=$('monP'),b=$('monBtn');P.hidden=false;b.setAttribute('aria-expanded','true');
  if(isMobile()){P.style.left=P.style.top='';P.style.width=''}
  else{const r=b.getBoundingClientRect(),w=Math.min(520,innerWidth-16);P.style.width=w+'px';P.style.left=Math.max(8,Math.min(r.left,innerWidth-w-8))+'px';P.style.top=(r.bottom+6)+'px'}
  monPaint();monRefresh();
}
function monClose(){$('monP').hidden=true;$('monBtn').setAttribute('aria-expanded','false')}

function monPaint(){
  const {list,t}=monAll(),b=$('monBtn');if(!b)return;
  let cls,txt,short;
  if(!t.n){cls='idle';txt=short='任務監控'}
  else if(t.late){cls='alert';txt=short=t.late+' 件逾時'}
  else if(t.off){cls='warn';txt=t.off===t.n&&t.n>1?'主企劃都離線':t.n>1?t.off+' 個專案離線':'主企劃離線';short=t.n>1?t.off+' 個離線':'離線'}
  else if(t.open){cls='busy';txt=short='進行中 '+t.open}
  else{cls='idle';txt='沒有進行中的任務';short='無任務'}
  b.className='mini mon '+cls;
  const sp=b.querySelector('span');sp.textContent='';sp.appendChild(el('span','mfull',txt));sp.appendChild(el('span','mshort',short));
  if(!$('monP').hidden)monDraw(list);
}

// ---- 面板 ----
function monDraw(list){
  const box=$('monB'),top=box.scrollTop;box.textContent='';
  // 上方：各專案主企劃視窗在線狀態
  const st=el('div','monst');
  for(const s of list){
    const r=el('div','monsr'+(s.online?' on':' off'));r.appendChild(el('i','mdot'));
    const x=el('div','monsx');x.appendChild(el('b','',s.p.name||s.p.path));
    x.appendChild(el('span','',s.online?'主企劃視窗在線':(s.aliveAgo==null?'主企劃視窗離線：沒有收到過監看訊號':'主企劃視窗離線：已 '+fmtDur(s.aliveAgo)+'沒有回應'+(s.gaveUp?'・'+GAVEUP_TXT:''))));r.appendChild(x);
    st.appendChild(r);
  }
  box.appendChild(st);
  if(!list.length)box.appendChild(el('div','monnone','資料讀取中…'));
  for(const s of list)box.appendChild(monProject(s,list.length>1));
  const note=el('div','monfoot','「還沒回應」是自動算的（你說的話超過 3 分鐘沒有任何回覆）；其他是主企劃自己登記的。');box.appendChild(note);
  box.scrollTop=top;
}
function monSec(title,n,cls){const h=el('h4','monsec'+(cls?' '+cls:''),title);if(n!=null)h.appendChild(el('small','',' '+n+' 件'));return h}
function monProject(s,multi){
  const w=el('section','monproj'),now=s.now;
  if(multi){const h=el('h3','monpn',s.p.name||s.p.path);if(s.p.path===S.p)h.appendChild(el('small','',' 目前專案'));w.appendChild(h)}
  const nothing=!s.unans.length&&!s.doing.length&&!s.blocked.length&&!s.waiting.length;
  if(s.unans.length){
    w.appendChild(monSec('還沒回應',s.unans.length,'no'));
    for(const m of s.unans.slice(0,5)){
      const c=el('div','moncard late'),tx=String(m.text||'（只有圖）').replace(/\s+/g,' ');
      c.appendChild(el('div','monti',m.private?MON_PRIV:'「'+(tx.length>40?tx.slice(0,40)+'…':tx)+'」'));
      c.appendChild(el('div','monmeta','你說了已經 '+fmtDur(now-monT(m.at))+'，主企劃還沒有回覆'));
      w.appendChild(c);
    }
    if(s.unans.length>5)w.appendChild(el('div','monnone','還有 '+(s.unans.length-5)+' 則更早的'));
  }
  if(s.doing.length){
    w.appendChild(monSec('執行中',s.doing.length));
    for(const t of s.doing)w.appendChild(monCard(s,t));
  }
  if(s.blocked.length){w.appendChild(monSec('卡住',s.blocked.length,'no'));for(const t of s.blocked)w.appendChild(monCard(s,t))}
  if(s.waiting.length){w.appendChild(monSec('等你',s.waiting.length,'wait'));for(const t of s.waiting)w.appendChild(monCard(s,t))}
  if(s.err)w.appendChild(el('div','monnone monerr','任務清單讀不到（tasks.json），上面列的可能不是全部；過 30 秒會再讀一次。'));
  else if(nothing)w.appendChild(el('div','monnone','這個專案目前沒有未結案的事。'));
  if(s.priv){const a=el('a','monlink','到'+(s.p.name||s.p.path)+'頁看內容 ›');a.href='#p='+encodeURIComponent(s.p.path);w.appendChild(a)}
  const open=!!MON.done[s.p.path];
  const dt=el('details','mondone');dt.open=open;dt.ontoggle=()=>{MON.done[s.p.path]=dt.open};
  dt.appendChild(el('summary','','今天完成（最近 24 小時）'+s.done.length+' 件'));
  if(!s.done.length)dt.appendChild(el('div','monnone','還沒有。'));
  for(const t of s.done){
    const c=el('div','moncard done');c.appendChild(el('div','monti',t.title));
    c.appendChild(el('div','monmeta',(t.owner?t.owner+'・':'')+fmtAgo(now-(monT(t.closed_at)||monT(t.updated_at)))+'完成'));
    if(t.note)c.appendChild(el('div','monnote',t.note));dt.appendChild(c);
  }
  w.appendChild(dt);
  return w;
}
const monIsOwner=o=>String(o||'').trim().toLowerCase()===OWNER.toLowerCase();
function monPaneOf(path,owner){ // 用首頁資料（home.json 的各專案格子）把負責人對到格子；對不到回 null
  const H=(typeof PN==='object'&&PN.d)||null,list=H&&H.by_project&&H.by_project[path]||[],o=String(owner||'主企劃').trim();
  return list.find(x=>x.pane===o)||list.find(x=>x.label&&(x.label.includes(o)||o.includes(x.label)))||null}
function monCard(s,t){
  const now=s.now,late=(t.state==='doing'||t.state==='replied')&&s.stale(t),c=el('div','moncard'+(late?' late':t.state==='blocked'?' late':t.state==='waiting_zhi'?' wait':''));
  const head=el('div','monti',t.title);
  if(t.state==='blocked')head.appendChild(el('span','mbadge no','卡住'));
  else if(t.state==='waiting_zhi')head.appendChild(el('span','mbadge wait','等你決定'));
  else if(t.state==='replied')head.appendChild(el('span','mbadge','你已回覆，等這格接手'));
  c.appendChild(head);
  const bits=[];
  if(t.owner)bits.push(t.owner+' 在做');
  const o=monT(t.opened_at);if(o)bits.push('交代後已過 '+fmtDur(now-o));
  if(t.eta)bits.push('預計 '+t.eta);
  if(bits.length){const m=el('div','monmeta');bits.forEach(x=>m.appendChild(el('span','',x)));c.appendChild(m)}
  if(t.note)c.appendChild(el('div','monnote',t.note));
  const u=monT(t.updated_at),f=el('div','monfoot2');
  f.appendChild(el('span','monup',u?'更新於 '+fmtAgo(now-u):'沒有更新紀錄'));
  if(late)f.appendChild(el('span','mbadge no',monDue(t)?'過了期限':'超過 3 小時沒更新'));
  c.appendChild(f);
  if(late){ // 工作單 16：點紅條要看得出是哪一格、多久沒動、最後一筆紀錄
    const pn=monPaneOf(s.p.path,t.owner),w=el('div','monwho');
    w.appendChild(el('div','',(pn?pn.label+'（'+pn.pane+'）':(t.owner||'主企劃')+'（對不到是哪一格）')+'負責，已 '+fmtDur(now-(u||o))+'沒有更新這件工作'));
    w.appendChild(el('div','',t.note?'這件工作最後的備註：'+t.note:'這件工作沒有寫過備註'));
    const L=s.last;if(L){const tx=String(L.text||'').replace(/\s+/g,' ');w.appendChild(el('div','','主企劃在對話最後一句是 '+fmtAgo(now-monT(L.at))+(L.private?'（'+MON_PRIV+'）':'：「'+(tx.length>50?tx.slice(0,50)+'…':tx)+'」')))}
    c.appendChild(w)}
  if(t.nudged_at&&!late&&t.nudged_for===(t.updated_at||t.opened_at))f.appendChild(el('span','monup','系統已提醒這格（'+fmtAgo(now-monT(t.nudged_at))+'）'));
  if(t.state==='doing'||t.state==='replied'){
    const cur=s.p.path===S.p,btn=el('button','btn monask',cur?'問一下進度':'切到該專案');btn.type='button';
    btn.onclick=()=>monAsk(s.p,t,btn);c.appendChild(btn);
  }
  return c;
}
async function monAsk(p,t,btn){   // 沿用聊天的送出（POST say）；別的專案不能直接送，改成切過去
  if(p.path!==S.p){monClose();switchProject(p.path);return}
  btn.disabled=true;
  const r=await post('say',{text:'〔追問〕'+t.title+'：現在進度如何？'});
  if(r)toast('已問主企劃：'+t.title,true);
  setTimeout(()=>{btn.disabled=false},4000);
}

// ---- 更新節奏：頁面開著每 30 秒；切回來時馬上一次 ----
{const w=setInterval(()=>{if(PROJECTS.length){clearInterval(w);monRefresh()}},300);
 setInterval(()=>{if(!document.hidden)monRefresh()},30000);
 document.addEventListener('visibilitychange',()=>{if(!document.hidden)monRefresh()});}
const switchMon=switchProject;
switchProject=function(path){switchMon(path);monPaint()};
