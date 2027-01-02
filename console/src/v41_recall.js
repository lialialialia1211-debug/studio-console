// v41（12-06）：總監的監看不掉（本人 12-06 01:59「總監的監看盡量不要掉」「從中控台可以呼喚總監回來監控」、總監派）。
// 只在總監頁：對話欄頂端下面一行寫總監的監看現在活著還是斷了、上次活著的時間；旁邊「叫總監回來監看」鈕。
// 資料（唯讀）：data/alive.json（監看每 30 秒寫）、data/recall.json（中控台 console_deliver.py 的 recall_step 寫：
//   state alive／dead、mode normal／flapping、last_nudge_at、last_by、last_result、why、seen）。
// 按鈕送 POST recall：伺服器只收登入的本人；監看活著時什麼都不做；斷了就由中控台送一句寫死的話請總監那格重掛。
const RC={a:null,r:null,p:'',P:'總監'};
async function rcLoad(){
  if(S.p!==RC.P){rcPaint();return}
  const p=S.p,base='/'+enc(p)+'/'+enc(CONSOLE)+'/data/';
  const g=async n=>{try{const r=await fetch(base+n+'?t='+Date.now(),{cache:'no-store'});return r.ok?await r.json():null}catch(e){return null}};
  const [a,r,l]=await Promise.all([g('alive.json'),g('recall.json'),g('listen.json')]);
  if(p!==S.p)return;RC.a=a;RC.r=r;RC.deaf=!!l&&l.on===false;RC.p=p;rcPaint();
}
function rcHm(t){const d=new Date(t);return isNaN(d)?'':d.toLocaleTimeString('zh-TW',{hour12:false,hour:'2-digit',minute:'2-digit'})}
function rcView(){
  // 回 {live:true/false/null, flap, ago, lastAt, why, nudge}
  const a=RC.p===S.p?RC.a:null,r=RC.p===S.p?RC.r:null;
  const at=a&&a.at?Date.parse(a.at):NaN,ago=isNaN(at)?null:Math.max(0,(Date.now()-at)/1000);
  const fresh=r&&r.seen&&(Date.now()-Date.parse(r.seen))<180000;// 中控台 3 分鐘內有顧，照它說的；不然只看心跳
  let live=null;
  if(fresh&&(r.state==='alive'||r.state==='dead'))live=r.state==='alive';
  else if(ago!=null)live=ago<120;
  return {live,flap:!!(fresh&&r.mode==='flapping'),ago,lastAt:isNaN(at)?null:at,why:fresh&&r.why||'',
    nudge:fresh&&r.last_nudge_at?{at:Date.parse(r.last_nudge_at),by:r.last_by||'',res:r.last_result||''}:null,watching:!!fresh,
    restarting:!!(fresh&&r.restarting),pending:!!(fresh&&r.pending_manual)};
}
function rcPaint(){
  let b=$('rcBar');
  if(S.p!==RC.P){if(b)b.hidden=true;return}
  if(!b){const w=$('v8who');if(!w||!w.parentNode)return;b=el('div','rcbar');b.id='rcBar';w.after(b)}
  b.hidden=false;b.textContent='';
  const v=rcView();
  const deaf=!!v.live&&!v.flap&&RC.p===S.p&&RC.deaf;   // 12-22：監看活著但沒人在聽
  b.className='rcbar'+(v.flap?' flap':v.live===false||deaf?' dead':v.live?' live':'');
  b.appendChild(el('i'));
  let t;
  if(v.live==null)t='總監監看：還沒有訊號（這一格還沒掛過監看）';
  else if(v.flap)t='總監監看：一直被系統關掉（記憶體不夠，一掛就被停）・改成每 10 分鐘叫一次'+(v.lastAt?'・上次活著 '+rcHm(v.lastAt):'');
  else if(deaf)t='總監監看：開著但'+DEAF_TXT;
  else if(v.live)t='總監監看：活著・上次訊號 '+rcHm(v.lastAt);
  else t='總監監看：斷了 '+fmtDur(v.ago*1000)+'・上次活著 '+rcHm(v.lastAt)+(v.watching?'・中控台會自動叫它回來':'');
  // 12-08 本人「按了沒反應」：那一格正在重開時只寫一句白話，不同時寫「已排入」與「叫不回來」
  if(v.restarting&&!v.live)t='總監監看：斷了 '+fmtDur(v.ago*1000)+'・那一格正在重開，回來後會自動再叫一次'+(v.pending?'（你剛才按的那次會補送）':'');
  else{
  if(v.nudge&&!v.live)t+='・上次叫回 '+rcHm(v.nudge.at)+'（'+(v.nudge.by||'自動')+'，'+(v.nudge.res==='sent'?'已送到':v.nudge.res==='failed'?'沒送出':v.nudge.res==='unsure'?'不確定有沒有送到':'送出中')+'）';
  if(v.why&&!v.live)t+='・'+v.why;
  }
  const s=el('span','rct',t);s.title=t;b.appendChild(s);
  const btn=el('button','dvw','叫總監回來監看');btn.type='button';btn.id='rcBtn';
  btn.title='監看斷了時，中控台送一句固定的話請總監那格重掛監看；活著時按了什麼都不做、不會多掛一份。只有本人登入才能按。';
  btn.onclick=()=>rcPress(btn);b.appendChild(btn);
  if(RC.msg&&!(v.restarting&&!v.live)){b.appendChild(el('span','rcm',RC.msg))}
}
async function rcPress(btn){
  btn.disabled=true;btn.textContent='叫回中…';RC.msg='';
  try{const r=await fetch(api('recall'),{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});
    const j=await r.json().catch(()=>({}));RC.msg=r.ok?(j.msg||'已排入'):'叫不了：'+(j.error||r.status)}
  catch(e){RC.msg='叫不了：連不上中控台'}
  rcPaint();setTimeout(rcLoad,4000);setTimeout(rcLoad,15000);setTimeout(()=>{RC.msg='';rcPaint()},30000);
}
setInterval(()=>{if(!document.hidden&&S.p===RC.P)rcLoad()},10000);
setInterval(()=>{if(!document.hidden&&S.p===RC.P)rcPaint()},30000);// 「斷了幾分鐘」跟著走
{const w=setInterval(()=>{if(S.p){clearInterval(w);rcLoad()}},300);}
{const sw=switchProject;switchProject=function(path){sw(path);RC.a=RC.r=null;RC.msg='';rcLoad()}}
