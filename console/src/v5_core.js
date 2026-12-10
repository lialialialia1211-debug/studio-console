
// ======================= v5：共用元件、設定、連線、鍵盤、其他專案的紅點 =======================
const CFG=Object.assign({snd:true,vol:0.6,fs:'s',send:'enter',home:''},(()=>{try{return JSON.parse(localStorage.getItem('console:cfg')||'{}')}catch(e){return {}}})());
function cfgSave(){try{localStorage.setItem('console:cfg',JSON.stringify(CFG))}catch(e){}cfgApply()}
function cfgApply(){
  document.documentElement.style.setProperty('--k',{s:1,m:1.12,l:1.25}[CFG.fs]||1);
  sndOn=!!CFG.snd;
  const h=document.querySelector('.hint');if(h)h.textContent=CFG.send==='ctrl'?'Ctrl+Enter 送出，Enter 換行':'Enter 送出，Shift+Enter 換行';
}
if(CFG.home)try{if(!/[#&]p=/.test(location.hash))localStorage.setItem('console:proj',CFG.home)}catch(e){}
function whoTxt(w){return w?'（'+(w==='local'?'本機':w)+'）':''}
function copyText(t,msg){
  const done=()=>toast(msg||'已複製',true);
  if(navigator.clipboard&&window.isSecureContext)navigator.clipboard.writeText(t).then(done,()=>toast('複製失敗，請手動選取'));
  else{const a=el('textarea');a.value=t;a.style.cssText='position:fixed;opacity:0';document.body.appendChild(a);a.select();try{document.execCommand('copy');done()}catch(e){toast('複製失敗，請手動選取')}a.remove()}
}
function beep(){
  if(!CFG.snd||!actx||actx.state!=='running')return;
  try{const o=actx.createOscillator(),g=actx.createGain(),t=actx.currentTime,v=Math.max(0.01,CFG.vol*0.3);
    o.type='sine';o.frequency.setValueAtTime(880,t);o.frequency.setValueAtTime(1175,t+0.09);
    g.gain.setValueAtTime(0.0001,t);g.gain.exponentialRampToValueAtTime(v,t+0.02);g.gain.exponentialRampToValueAtTime(0.0001,t+0.22);
    o.connect(g);g.connect(actx.destination);o.start(t);o.stop(t+0.24)}catch(e){}
}

// ---------- 視窗：表單、確認（不用瀏覽器的 alert／confirm／prompt） ----------
let modalN=0;
function modal(title,wide){
  const m=el('div','modal'),box=el('div','mbox'),body=el('div','mbody'),foot=el('div','mfoot');
  if(wide)box.style.width='min(760px,100%)';
  box.setAttribute('role','dialog');box.setAttribute('aria-modal','true');box.setAttribute('aria-label',title);
  box.appendChild(el('h3','',title));box.appendChild(body);box.appendChild(foot);m.appendChild(box);document.body.appendChild(m);modalN++;
  const prev=document.activeElement;
  const api={m,body,foot,onclose:null,close(v){if(!m.isConnected)return;m.remove();modalN--;document.removeEventListener('keydown',key,true);if(prev&&prev.focus)try{prev.focus()}catch(e){}if(api.onclose)api.onclose(v)}};
  const key=e=>{if(e.key==='Escape'&&!document.querySelector('.ddmenu')){e.stopPropagation();e.preventDefault();api.close(null)}};
  document.addEventListener('keydown',key,true);
  m.addEventListener('mousedown',e=>{if(e.target===m)api.close(null)});
  return api;
}
function confirmBox(title,msg,okText,danger){
  return new Promise(res=>{
    const d=modal(title);d.onclose=v=>res(!!v);
    d.body.appendChild(el('p','',msg));
    const no=el('button','btn','取消'),ok=el('button','btn '+(danger?'danger':'primary'),okText||'確定');
    no.onclick=()=>d.close(false);ok.onclick=()=>d.close(true);d.foot.appendChild(no);d.foot.appendChild(ok);ok.focus();
  });
}
// fields: [{k,label,type:'text'|'area'|'cat'|'file'|'info',value,ph,required,cats}] -> Promise<{k:value}|null>
function askForm(title,fields,okText,danger){
  return new Promise(res=>{
    const d=modal(title);d.onclose=v=>res(v||null);
    const get={};let first=null;
    for(const f of fields){
      if(f.type==='info'){d.body.appendChild(el('p','',f.label));continue}
      const lab=el('label','',f.label+(f.required?'（必填）':''));
      if(f.type==='file'){
        let file=null;const inp=el('input');inp.type='file';inp.accept='image/png,image/jpeg,image/webp,image/gif';inp.hidden=true;
        const dz=el('div','drop'),tip=el('span','','把圖拖到這裡，或點一下選檔（png／jpg／webp／gif，15MB 內）');dz.tabIndex=0;dz.setAttribute('role','button');dz.appendChild(tip);
        const set=fl=>{const bad=imgBad(fl);if(bad){toast(bad);return}file=fl;dz.textContent='';const im=el('img');im.src=URL.createObjectURL(fl);im.alt='';dz.appendChild(im);dz.appendChild(el('span','',fl.name+'（點一下換一張）'));
          const t=d.body.querySelector('[data-k=title]');if(t&&!t.value)t.value=fl.name.replace(/\.[^.]+$/,'')};
        dz.onclick=()=>inp.click();dz.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();inp.click()}};
        inp.onchange=()=>{if(inp.files[0])set(inp.files[0])};
        dz.ondragover=e=>{e.preventDefault();dz.classList.add('over')};dz.ondragleave=()=>dz.classList.remove('over');
        dz.ondrop=e=>{e.preventDefault();dz.classList.remove('over');const fl=[...e.dataTransfer.files].find(x=>x.type.startsWith('image/'));if(fl)set(fl)};
        if(f.value)setTimeout(()=>set(f.value),0);   // 等其他欄位都建好，才能順手帶入名稱
        lab.appendChild(dz);lab.appendChild(inp);get[f.k]=()=>file;
      }else{
        const inp=el(f.type==='area'?'textarea':'input');if(f.type==='area')inp.rows=3;else inp.type='text';
        inp.value=f.value||'';inp.placeholder=f.ph||'';inp.dataset.k=f.k;lab.appendChild(inp);get[f.k]=()=>inp.value.trim();
        if(f.type==='cat'&&f.cats&&f.cats.length){
          const sg=el('div','sugg');
          let typed=false;inp.addEventListener('input',()=>{typed=true});
          const draw=()=>{sg.textContent='';const q=typed?inp.value.trim():'';f.cats.filter(c=>!q||c.includes(q)).slice(0,14).forEach(c=>{const b=el('button','',c);b.type='button';b.onclick=()=>{inp.value=c;draw();inp.focus()};sg.appendChild(b)})};
          inp.addEventListener('input',draw);draw();lab.appendChild(sg);
        }
        if(f.type!=='area')inp.onkeydown=e=>{if(e.key==='Enter'&&!e.isComposing&&e.keyCode!==229){e.preventDefault();ok.click()}};
        if(!first)first=inp;
      }
      d.body.appendChild(lab);
    }
    const err=el('div','err');d.body.appendChild(err);
    const no=el('button','btn','取消'),ok=el('button','btn '+(danger?'danger':'primary'),okText||'確定');
    no.onclick=()=>d.close(null);
    ok.onclick=()=>{const out={};for(const f of fields){if(f.type==='info')continue;out[f.k]=get[f.k]();if(f.required&&!out[f.k]){err.textContent='還沒填：'+f.label;return}}d.close(out)};
    d.foot.appendChild(no);d.foot.appendChild(ok);if(first)first.focus();else ok.focus();
  });
}
// 12-05 本人回報手機傳不了影片：對話可附 mp4／mov／webm，每支上限 90MB（經過 Cloudflare，單次上傳不能超過 100MB）
const VID_MAX=90*1024*1024,isVidUrl=u=>/\.(mp4|mov|webm)$/i.test(String(u||'').split(/[?#]/)[0]);
function isVidFile(f){return /^video\/(mp4|quicktime|webm)$/.test(f.type)||(!f.type||f.type.startsWith('video/'))&&isVidUrl(f.name)}
function chatFileBad(f){if(isVidFile(f))return f.size>VID_MAX?'這支影片 '+Math.round(f.size/1048576)+'MB，超過上限 90MB（經過 Cloudflare 的單次上傳不能超過 100MB）。請剪短或用較低畫質重新匯出後再試':'';
  if(f.type.startsWith('video/'))return '這種影片格式不收，請用 mp4、mov 或 webm';
  return imgBad(f).replace('只能放圖片（png／jpg／webp／gif）','只能放圖片（png／jpg／webp／gif）或影片（mp4／mov／webm）')}
function imgBad(f){return !/^image\/(png|jpeg|webp|gif)$/.test(f.type)?'只能放圖片（png／jpg／webp／gif）':f.size>15*1024*1024?'這張圖超過 15MB，請縮小後再試':''}
async function uploadImg(file,kind,proj){
  try{
    const r=await fetch('/__console/'+enc(proj||S.p)+'/upload?kind='+kind+'&name='+encodeURIComponent(file.name||'image'),{method:'POST',body:file});
    const j=await r.json().catch(()=>({}));
    const what=isVidFile(file)?'影片':'圖';
    if(!r.ok){toast(what+'沒傳上去：'+(j.error||(r.status===413?'檔案太大（超過上傳上限）':'錯誤 '+r.status)));return null}
    return j;
  }catch(e){toast((isVidFile(file)?'影片':'圖')+'沒傳上去：連不上伺服器（檔案大的話也可能是網路中斷，請再試一次）');return null}
}

// ---------- 自己畫的下拉選單：接手頁面上所有 <select> ----------
function openMenu(anchor,opts,cur,pick){
  document.querySelectorAll('.ddmenu').forEach(x=>x.remove());
  const m=el('div','ddmenu');m.setAttribute('role','listbox');
  let k=Math.max(0,opts.findIndex(o=>o.v===cur));
  const bs=opts.map((o,i)=>{const b=el('button',o.v===cur?'on':'',o.t);b.type='button';b.setAttribute('role','option');b.onclick=()=>{close();pick(o.v)};m.appendChild(b);return b});
  document.body.appendChild(m);
  const r=anchor.getBoundingClientRect();
  m.style.minWidth=r.width+'px';
  m.style.left=Math.max(8,Math.min(r.left,innerWidth-m.offsetWidth-8))+'px';
  m.style.top=(r.bottom+m.offsetHeight+8>innerHeight&&r.top>m.offsetHeight?r.top-m.offsetHeight-4:r.bottom+4)+'px';
  const hi=()=>{bs.forEach((b,i)=>b.classList.toggle('kb',i===k));if(bs[k])bs[k].scrollIntoView({block:'nearest'})};
  function close(){m.remove();document.removeEventListener('mousedown',out,true);document.removeEventListener('keydown',key,true)}
  const out=e=>{if(!m.contains(e.target))close()};
  const key=e=>{if(e.key==='Escape'){e.preventDefault();e.stopPropagation();close();anchor.focus()}
    else if(e.key==='ArrowDown'||e.key==='ArrowUp'){e.preventDefault();e.stopPropagation();k=(k+(e.key==='ArrowDown'?1:bs.length-1))%bs.length;hi()}
    else if(e.key==='Enter'){e.preventDefault();e.stopPropagation();if(bs[k])bs[k].click()}};
  setTimeout(()=>{document.addEventListener('mousedown',out,true);document.addEventListener('keydown',key,true)},0);
  hi();
}
const SELV=Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype,'value');
function fancy(sel){
  if(sel._f)return;
  const b=el('button','dd '+sel.className),t=el('span'),ar=el('i');b.type='button';b.appendChild(t);b.appendChild(ar);sel._f=b;
  b.setAttribute('aria-haspopup','listbox');if(sel.getAttribute('aria-label'))b.setAttribute('aria-label',sel.getAttribute('aria-label'));
  sel.classList.add('dd-native');sel.tabIndex=-1;sel.setAttribute('aria-hidden','true');sel.after(b);
  const lab=()=>{const o=sel.options[sel.selectedIndex];t.textContent=o?o.textContent.replace(/^[\s　]+/,''):'';b.hidden=sel.hidden};
  Object.defineProperty(sel,'value',{configurable:true,get(){return SELV.get.call(sel)},set(v){SELV.set.call(sel,v);lab()}});
  new MutationObserver(lab).observe(sel,{childList:true,subtree:true,characterData:true,attributes:true,attributeFilter:['hidden']});
  sel.addEventListener('change',lab);
  b.onclick=()=>openMenu(b,[...sel.options].map(o=>({v:o.value,t:o.textContent})),SELV.get.call(sel),v=>{SELV.set.call(sel,v);lab();sel.dispatchEvent(new Event('change',{bubbles:true}));b.focus()});
  lab();
}
new MutationObserver(ms=>{for(const m of ms)for(const n of m.addedNodes)if(n.nodeType===1){if(n.tagName==='SELECT')fancy(n);else if(n.querySelectorAll)n.querySelectorAll('select').forEach(fancy);
  if(n.tagName==='IFRAME')frameLoad(n);else if(n.querySelectorAll)n.querySelectorAll('iframe').forEach(frameLoad)}}).observe(document.body,{childList:true,subtree:true});
document.querySelectorAll('select').forEach(fancy);
function frameLoad(f){   // 文件載入中先給提示，不要一片空白
  const p=f.parentElement;if(!p||f._fl)return;f._fl=1;p.classList.add('fl','loading');
  const off=()=>p.classList.remove('loading');f.addEventListener('load',off);setTimeout(off,8000);
}

// ---------- 設定（存在這台瀏覽器） ----------
function openSettings(){
  const d=modal('設定');
  const row=(label,node)=>{const r=el('div','srow');r.appendChild(el('span','',label));r.appendChild(node);d.body.appendChild(r)};
  const seg=(opts,cur,set)=>{const s=el('span','seg');opts.forEach(([v,t])=>{const b=el('button',v===cur()?'on':'',t);b.type='button';b.onclick=()=>{set(v);cfgSave();s.querySelectorAll('button').forEach(x=>x.classList.toggle('on',x===b))};s.appendChild(b)});return s};
  row('新訊息提示音與標題閃爍',seg([[true,'開'],[false,'關']],()=>CFG.snd,v=>{CFG.snd=v;if(v){unlock();setTimeout(beep,60)}}));
  const vol=el('input');vol.type='range';vol.min=0;vol.max=1;vol.step=0.05;vol.value=CFG.vol;vol.setAttribute('aria-label','提示音音量');
  vol.onchange=()=>{CFG.vol=+vol.value;cfgSave();unlock();setTimeout(beep,60)};row('提示音音量',vol);
  row('字體大小',seg([['s','標準'],['m','大'],['l','特大']],()=>CFG.fs,v=>{CFG.fs=v}));
  row('聊天送出鍵',seg([['enter','Enter 送出'],['ctrl','Ctrl+Enter 送出']],()=>CFG.send,v=>{CFG.send=v}));
  const home=el('select');home.setAttribute('aria-label','預設進入的專案');
  home.innerHTML='<option value="">上次看的專案</option>'+PROJECTS.map(p=>`<option value="${esc(p.path)}">${esc(p.name||p.path)}</option>`).join('');
  home.value=CFG.home||'';home.onchange=()=>{CFG.home=home.value;cfgSave()};row('打開控制台時先進哪個專案',home);
  if(window.I18N&&document.documentElement.classList.contains('jobsmode')){   // 12-10 OSS 雙語：只有工作頁模式（開源版）有這一列；按了存在這台瀏覽器並重新載入
    const lg=el('span','seg');[['zh','中文'],['en','English']].forEach(([v,t])=>{const b=el('button',v===I18N.lang?'on':'',t);b.type='button';b.onclick=()=>{if(v!==I18N.lang)I18N.set(v)};lg.appendChild(b)});
    const r=el('div','srow');r.setAttribute('data-i18n-skip','');r.appendChild(el('span','','Language／語言'));r.appendChild(lg);d.body.appendChild(r)}
  d.body.appendChild(el('div','err','這些設定只存在這台裝置的瀏覽器，換一台要重新設。'));
  const k=el('button','btn','快捷鍵一覽'),x=el('button','btn primary','完成');k.onclick=()=>{d.close();openHelp()};x.onclick=()=>d.close();d.foot.appendChild(k);d.foot.appendChild(x);
}
function openHelp(){
  const d=modal('快捷鍵一覽'),g=el('div','keys');
  for(const [k,t] of [['?','打開這張表'],['↑ ↓','在「待我處理」清單切換上一項、下一項'],['1 – 9','選第幾個選項（決定題、選圖）'],['Ctrl + Enter','送出目前這一項；游標在聊天輸入框時是送出訊息'],
    ['Enter',CFG.send==='ctrl'?'聊天輸入框換行':'聊天輸入框送出（Shift+Enter 換行）'],['Ctrl + V','在聊天輸入框貼上截圖'],['← →','看大圖時換上一張、下一張'],['滾輪／＋ －','看大圖時放大縮小'],['0／1','看大圖時「符合畫面」／「原始大小 100%」'],['Esc','關閉大圖、視窗、相關項目']]){
    const kk=el('kbd','',k);g.appendChild(kk);g.appendChild(el('span','',t))}
  d.body.appendChild(g);const x=el('button','btn primary','知道了');x.onclick=()=>d.close();d.foot.appendChild(x);x.focus();
}
document.addEventListener('keydown',e=>{
  const t=e.target,typing=t&&(t.tagName==='INPUT'||t.tagName==='TEXTAREA'||t.isContentEditable);
  if(modalN||document.querySelector('.vw')||document.querySelector('.ddmenu'))return;
  if((e.ctrlKey||e.metaKey)&&e.key==='Enter'&&!(t&&t.id==='input')){   // 送出目前這一項
    const b=document.querySelector('#pane-todo.on #tDetail .foot .btn.primary:not([disabled]),#pane-todo.on #tDetail .bsend:not([disabled])');
    if(b){e.preventDefault();if(typing)t.blur();b.click()}
    return;
  }
  if(typing||e.ctrlKey||e.metaKey||e.altKey)return;
  if(e.key==='?'){e.preventDefault();openHelp();return}
  if(S.tab!=='todo'||isMobile())return;
  if(e.key==='ArrowDown'||e.key==='ArrowUp'){
    const bs=[...document.querySelectorAll('#tList .entry')];if(!bs.length)return;
    let i=bs.findIndex(b=>b.classList.contains('on'));i=i<0?0:Math.max(0,Math.min(bs.length-1,i+(e.key==='ArrowDown'?1:-1)));
    e.preventDefault();bs[i].click();const nb=document.querySelectorAll('#tList .entry')[i];if(nb)nb.scrollIntoView({block:'nearest'});
  }else if(/^[1-9]$/.test(e.key)){
    const os=document.querySelectorAll('#tDetail .ocard,#tDetail .opts .opt,#tDetail .pickb');const o=os[+e.key-1];
    if(o){e.preventDefault();o.click()}
  }
});

// ---------- 連線狀態：斷線時頂端明顯提示，自動重連後補上漏掉的訊息 ----------
const banner=el('div','banner');banner.id='banner';banner.hidden=true;banner.setAttribute('role','status');document.querySelector('.top').after(banner);
let wasDown=false,downT=0;
function setConn(st){
  const c=$('conn');c.className='conn '+st;
  const who=S.auth==='local'?'本機':(S.me||'');
  $('connText').textContent=st==='live'||st==='poll'?'已連線'+(who?'・'+who:''):st==='deny'?'沒有權限':'重新連線中';
  c.title=st==='live'?'有新東西會立刻出現'+(S.auth==='local'?'（這台電腦直接連線，沒有登入身分）':''):st==='poll'?'用備援方式連線，一樣會即時更新':st==='deny'?'這個中控台只開放給 '+OWNER+' 本人':'連線中斷，正在自動重連';
  if(st==='down'){if(!downT)downT=setTimeout(()=>{wasDown=true;banner.hidden=false;banner.textContent='連線中斷，正在自動重連…這段時間的訊息連上後會自動補上，打好的字不會不見。'},2500)}
  else{clearTimeout(downT);downT=0;
    if(st==='deny'){banner.hidden=false;banner.textContent='這個中控台只開放給 '+OWNER+' 本人。請確認用 '+OWNER+' 的帳號登入。'}
    else{banner.hidden=true;if(wasDown){wasDown=false;toast('已重新連線，漏掉的訊息已補上',true)}}}
}

// ---------- 其他專案的紅點與數字、分頁標題的總未處理數 ----------
const U={};let SEEN={};try{SEEN=JSON.parse(localStorage.getItem('console:seen')||'{}')||{}}catch(e){}
async function peekAll(){
  await Promise.all(PROJECTS.filter(p=>p.path!==S.p).map(async p=>{try{
    const r=await fetch('/__console/'+enc(p.path)+'/peek?since='+(SEEN[p.path]||0)+'&t='+Date.now(),{cache:'no-store'});
    if(!r.ok)throw new Error(r.status);const j=await r.json();if(SEEN[p.path]===undefined){SEEN[p.path]=j.chat_size;j.new=0}j.at=Date.now();U[p.path]=j}
    catch(e){U[p.path]=Object.assign({new:0,todo:0},U[p.path],{err:true})}}));  // 盤點第 11 件：讀不到不再默默留舊值，標 err（v36_subcount 會寫出來）
  badges();
}
function badges(){
  if(S.p&&S.loaded){SEEN[S.p]=S.chatOff;try{localStorage.setItem('console:seen',JSON.stringify(SEEN))}catch(e){}U[S.p]={new:0,todo:entries().length}}
  let total=0;
  for(const p of PROJECTS){
    const u=U[p.path]||{new:0,todo:0};total+=u.todo||0;
    const b=document.querySelector('.proj[data-p="'+CSS.escape(p.path)+'"]');
    if(b){let s=b.querySelector('.pb');if(!s){s=el('span','pb');b.appendChild(s)}s.textContent='';
      if(u.todo){const x=el('b','',String(u.todo));x.title='待你處理 '+u.todo+' 項';s.appendChild(x)}
      if(u.new){const x=el('i','',String(u.new));x.title='新訊息 '+u.new+' 則';s.appendChild(x)}}
    const o=[...$('projSel').options].find(x=>x.value===p.path);
    if(o){const t=(p.name||p.path)+(u.todo||u.new?'（'+[u.todo?'待 '+u.todo:'',u.new?'新 '+u.new:''].filter(Boolean).join('・')+'）':'');if(o.textContent!==t)o.textContent=t}
  }
  const name=PROJ?(PROJ.name||S.p):'';
  const bt=(total?'('+total+') ':'')+(name?name+'｜':'')+'控制台';
  if(bt!==baseTitle){baseTitle=bt;if(!flashT)document.title=bt}
}
setInterval(()=>{if(PROJECTS.length&&!document.hidden)peekAll()},15000);
document.addEventListener('visibilitychange',()=>{if(!document.hidden&&PROJECTS.length)peekAll()});

// ---------- 接上既有流程 ----------
const apply0=apply;
apply=function(d){const first=!S.loaded;apply0(d);badges();if(first)peekAll()};
const switch0=switchProject;
switchProject=function(path){if(path===S.p)return;switch0(path);cfgApply();badges();chatReset()};
// 頂端：設定鈕取代原本的提示音鈕
{const g=el('button','mini','設定');g.id='cfg';g.title='提示音、字體大小、送出鍵、預設專案';g.onclick=openSettings;$('snd').after(g);$('snd').hidden=true;
 const q=el('button','mini','?');q.id='helpB';q.title='快捷鍵一覽';q.setAttribute('aria-label','快捷鍵一覽');q.onclick=openHelp;g.after(q)}
