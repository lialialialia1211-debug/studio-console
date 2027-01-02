// ======================= v7：各專案的任務與在線狀態（交辦、頂列、手機抽屜共用；12-25 拿掉舊面板與「使用說明」連結） =======================
// 資料（唯讀，不經伺服器端點）：<專案>/控制台/data/tasks.json、alive.json、chat.jsonl（只讀尾巴）
const MON={d:{},at:0,done:{},busy:false};
const MON_STALE=3*3600000,MON_NOREPLY=3*60000,MON_DEAD=120000,MON_STATES=['doing','waiting_zhi','blocked','done','replied','scheduled','unclaimed','hold'];   // scheduled：排定（12-07 交辦清單），開始前不算進行中、不標紅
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
  const [rt,ra,rl,rc]=await Promise.all([get('tasks.json'),get('alive.json'),get('listen.json'),get('chat.jsonl',{Range:tl?'bytes='+tl.size+'-':'bytes=-131072'})]);
  // 12-05 盤點第 2 件：tasks.json 讀失敗（不是 404＝沒有這個檔）要標 err，不能當成「沒有任務」
  if(rt&&rt.ok){try{const a=await rt.json();if(Array.isArray(a))o.tasks=a.filter(t=>t&&typeof t==='object'&&t.title&&t.state!=='todo').map(t=>Object.assign({},t,{state:MON_STATES.includes(t.state)?t.state:'doing'}));else o.err=true}catch(e){o.err=true}}
  else if(rt&&rt.status!==404)o.err=true;
  if(o.tasks.some(t=>t.private))o.priv=true;
  if(ra&&ra.ok){try{const j=await ra.json();if(j&&j.at)o.alive=monT(j.at);if(j&&typeof j.pane==='string')o.alivePane=j.pane;if(j&&j.watchdog&&j.watchdog.gave_up)o.gaveUp=j.watchdog}catch(e){}}   // 12-05：看門程式提醒滿三次會在 alive.json 加 watchdog 欄
  if(rl&&rl.ok){try{const j=await rl.json();o.deaf=!!j&&j.on===false}catch(e){}}   // 12-22：監看活著但沒人在聽（console_unheard.py 寫），不算在線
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
    const L=PROJECTS.filter(p=>!p.readonly||p.path===S.p);   // 唯讀作品頁沒有 AI 格，不列入在線與任務監控（monAll 會略過）；正開著的那一頁還是要讀，交辦分頁才不會一直等（12-25）
    const res=await Promise.all(L.map(p=>monLoad(p)));
    L.forEach((p,i)=>{MON.d[p.path]=res[i]});MON.at=Date.now();
  }finally{MON.busy=false}
  monPaint();
}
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
    priv:!!d.priv,online:!!d.alive&&now-d.alive<=MON_DEAD&&!d.deaf,deaf:!!d.deaf&&!!d.alive&&now-d.alive<=MON_DEAD,aliveAgo:d.alive?now-d.alive:null,err:d.err,last:d.last||null,gaveUp:d.gaveUp||null};
}
function monAll(){
  const cur=PROJECTS.filter(p=>!p.readonly).sort((a,b)=>(b.path===S.p)-(a.path===S.p));   // 目前專案排最前
  const list=cur.map(monSum).filter(Boolean);
  const t={open:0,late:0,off:0,n:list.length};
  for(const s of list){t.open+=s.doing.length+s.blocked.length+s.waiting.length;t.late+=s.doing.filter(s.stale).length+s.unans.length;if(!s.online)t.off++}
  return {list,t};
}

// ---- 頂列：主企劃在不在線（字由 v48 寫，點了到交辦） ----
{const b=el('button','mini mon idle');b.id='monBtn';b.type='button';b.appendChild(el('i','mdot'));b.appendChild(el('span','','主企劃'));
 ($('projSel')._f||$('projSel')).after(b)}
function monPaint(){}
const GAVEUP_TXT='監看沒掛，已提醒三次';
const DEAF_TXT='沒在聽・送話滿一分鐘會直接叫醒';
const monIsOwner=o=>String(o||'').trim().toLowerCase()===OWNER.toLowerCase();
function monPaneOf(path,owner){ // 用首頁資料（home.json 的各專案格子）把負責人對到格子；對不到回 null
  const H=(typeof PN==='object'&&PN.d)||null,list=H&&H.by_project&&H.by_project[path]||[],o=String(owner||'主企劃').trim();
  return list.find(x=>x.pane===o)||list.find(x=>x.label&&(x.label.includes(o)||o.includes(x.label)))||null}
// ---- 更新節奏：頁面開著每 30 秒；切回來時馬上一次 ----
{const w=setInterval(()=>{if(PROJECTS.length){clearInterval(w);monRefresh()}},300);
 setInterval(()=>{if(!document.hidden)monRefresh()},30000);
 document.addEventListener('visibilitychange',()=>{if(!document.hidden)monRefresh()});}
const switchMon=switchProject;
switchProject=function(path){switchMon(path);monPaint()};
