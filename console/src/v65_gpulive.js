// ======================= v65（2027-01-01 本人 21:06）：「電腦與顯卡」裡這台電腦那張卡改成即時 =======================
// 資料：gpu_live.py 每 2 秒寫的 gpu_live.json，不經過 ComfyUI；ComfyUI 有開時，原本的「正在跑、排隊」照樣列在下面。
// 超過 10 秒沒有新資料、或檔讀不到：明寫「讀不到」，不留舊數字。沒有這個檔的電腦（沒裝取樣程式）照原本的樣子。
// 只有那張卡真的在眼前時才每 2 秒讀一次；檔的時間跟伺服器的時間比，手機時鐘不準也不會誤判。
const GL={d:null,age:0,got:0,none:false,busy:false};
const glAge=()=>GL.age+(performance.now()-GL.got)/1000;
const glOk=()=>!!(GL.d&&GL.d.ok&&glAge()<=10);
const glMine=n=>!!(GL.d&&GL.d.for&&GL.d.for===n);
async function glLoad(){
  if(GL.busy)return;GL.busy=true;
  const ac=new AbortController(),t=setTimeout(()=>ac.abort(),4000);
  try{const r=await fetch('gpu_live.json?t='+Date.now(),{cache:'no-store',signal:ac.signal});
    GL.none=r.status===404;   // 這台沒有取樣程式：不每 2 秒問，跟著首頁每 30 秒再看一次
    if(r.ok){const d=await r.json(),now=Date.parse(r.headers.get('date')||'')||Date.now();GL.d=d;GL.got=performance.now();GL.age=Math.max(0,now/1000-d.ts)}}
  catch(e){/* 讀不到：舊的那筆過 10 秒就會變成「讀不到」 */}
  finally{clearTimeout(t);GL.busy=false}
}
// 同一區「THIS PC」的 VRAM、GPU 兩條吃同一份即時資料，兩邊數字才對得上（總監 01-01）；RAM、CPU 照舊每分鐘一次
function glRow(k,v,note){
  const r=[...document.querySelectorAll('.v49pc .v11pc .r')].find(x=>x.querySelector('.k').textContent===k);if(!r)return;
  const i=r.querySelector('.bar i');i.style.width=(v===null?0:v)+'%';i.className=v>=85?'hot':v>=70?'warm':'';
  r.querySelector('b').textContent=v===null?'—':v+'%';r.querySelector('small').textContent=note}
function glPaint(){
  if(GL.d&&GL.d.for){const d=GL.d,ok=glOk(),t=typeof d.temp==='number'?Math.round(d.temp)+'°C':'';
    glRow('VRAM',ok?Math.round(100*d.used_gb/d.total_gb):null,ok?d.used_gb+'/'+d.total_gb+' GB':'讀不到');
    glRow('GPU',ok&&typeof d.util==='number'?Math.round(d.util):null,ok?t:'讀不到')}
  const c=[...document.querySelectorAll('.v8gpu')].find(x=>glMine(x.querySelector('.gh b').textContent));if(!c)return;
  let b=c.querySelector(':scope>.v65');
  if(!b){const g=outItems(HOME.d&&HOME.d.gpus).find(x=>glMine(x.name));
    b=el('div','v65');c.querySelector('.gh').after(b);
    if(g&&!g.online){while(b.nextSibling)b.nextSibling.remove();c.appendChild(el('div','','ComfyUI：沒有回應（沒開時是正常的）'))}
    else for(const x of c.children)if(x.textContent.startsWith('顯存可用 '))x.textContent=x.textContent.replace(/^[^・]*・?/,'')}   // 顯存上面已經有即時的，留 ComfyUI 查到的記憶體
  const s=c.querySelector('.gh span'),d=GL.d,ok=glOk();
  s.className=ok?'on':'off';s.textContent=ok?'● 即時 '+new Date(d.ts*1000).toLocaleTimeString('zh-TW',{hour12:false}):'● 讀不到';
  const n=(v,u)=>typeof v==='number'?Math.round(v)+u:'讀不到';
  const L=ok?['使用率 '+n(d.util,'%')+'・'+n(d.temp,'°C')+'・'+n(d.watt,' W'),'顯示記憶體 '+d.used_gb+'／'+d.total_gb+' GB',
    '誰在用：'+(Array.isArray(d.top)?d.top.map(x=>x.name+' '+(x.gb<0.1?'不到 0.1':x.gb)+' GB').join('、')||'沒有':'讀不到')]:['讀不到顯示卡現在的狀況'];
  while(b.childElementCount>L.length)b.lastChild.remove();
  L.forEach((t,i)=>{const x=b.children[i]||b.appendChild(el('div'));if(x.textContent!==t)x.textContent=t});
}
const glSeen=()=>{if(document.hidden||GL.none)return false;const c=document.querySelector('.v8gpu');return !!(c&&c.offsetParent)};
setInterval(async()=>{if(glSeen()){await glLoad();glPaint()}},2000);
const homeRender65=homeRender;
homeRender=function(){homeRender65();glPaint()};
// 總覽的「顯卡離線」：這台的顯示卡讀得到就不算離線（ComfyUI 沒開而已）
const homeLoad65=homeLoad;
homeLoad=async function(){await Promise.race([glLoad(),new Promise(r=>setTimeout(r,1500))]);await homeLoad65()};
const v49Alerts65=v49Alerts;
v49Alerts=function(d){
  const G=d&&d.gpus;if(!GL.d||!GL.d.for||!G||!Array.isArray(G.items))return v49Alerts65(d);
  return v49Alerts65(Object.assign({},d,{gpus:Object.assign({},G,{items:G.items.map(g=>glMine(g.name)?Object.assign({},g,{online:glOk()}):g)})}))};
