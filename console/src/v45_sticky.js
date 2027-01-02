// ======================= v45（12-06 本人 20:15 通過示意、總監派）：頂列「便利貼」 =======================
// 有掛「便利貼」模組（/__mods/list 有 sticky）才出現。
// 按「便利貼」：電腦從頂列右邊掉下一個框、手機從下面滑出（跟著鍵盤往上）。可以打字、貼連結、附截圖（先在頁面縮到 650KB 內），
// 按「存」（或 Ctrl／⌘＋Enter）存進模組開放的那個專案（通常是總監）；存完框收起來，還停在原本那一頁。
// 網址帶 ?sticky=<網址>（給 iPhone 捷徑用）：只收 http／https 網址、2000 字內，只預填進輸入框、不自動存；讀完就從網址列拿掉。
// 12-07：一張便利貼可以附多張截圖（一次選多張、分次加、貼上剪貼簿的圖、拖進來；存之前看縮圖、可以個別拿掉）。
//   ?sticky= 可以一次帶多個網址（捷徑分享多個項目時用空白或換行隔開），每個都要合格，最多 9 個；有一個不合格就整個不收。
const ST={proj:'',busy:false,shots:[]},ST_MAX=9,ST_KB=650,ST_RAWMB=40;
function stUrlParam(){
  let v='';try{v=new URLSearchParams(location.search).get('sticky')||''}catch(e){return ''}
  v=v.trim();if(!v||v.length>2000)return '';
  const parts=v.split(/\s+/).filter(Boolean);if(!parts.length||parts.length>ST_MAX)return '';
  for(const x of parts){if(!/^https?:\/\/[^\s<>"'`\\]+$/i.test(x))return '';
    try{const u=new URL(x);if(u.protocol!=='http:'&&u.protocol!=='https:')return ''}catch(e){return ''}}
  return parts.join('\n')}
function stDropParam(){try{const u=new URL(location.href);if(!u.searchParams.has('sticky'))return;u.searchParams.delete('sticky');history.replaceState(history.state,'',u.pathname+(u.search||'')+u.hash)}catch(e){}}
function stShrink(file){return new Promise((ok,no)=>{const u=URL.createObjectURL(file),im=new Image();
  im.onload=()=>{let w=im.naturalWidth,h=im.naturalHeight,s=Math.min(1,1800/Math.max(w,h)),q=.85,out='';
    for(let i=0;i<7;i++){const c=document.createElement('canvas');c.width=Math.max(1,Math.round(w*s));c.height=Math.max(1,Math.round(h*s));c.getContext('2d').drawImage(im,0,0,c.width,c.height);
      out=c.toDataURL('image/jpeg',q);if(out.length*.75<ST_KB*1024)break;if(q>.6)q-=.1;else s*=.85}
    URL.revokeObjectURL(u);out.length*.75<ST_KB*1024?ok(out):no(new Error('big'))};
  im.onerror=()=>{URL.revokeObjectURL(u);no(new Error('notimg'))};im.src=u})}
function stFiles(dt){if(!dt)return[];const fs=Array.from(dt.files||[]);if(fs.length)return fs;
  return Array.from(dt.items||[]).filter(i=>i.kind==='file').map(i=>i.getAsFile()).filter(Boolean)}
function stLim(){return '截圖最多 '+ST_MAX+' 張'+(ST.shots.length?'（已選 '+ST.shots.length+' 張）':'')+'，每張自動縮到 '+ST_KB+'KB 內；可以一次選多張、貼上或拖進來。'}
function stTray(){const T=$('stTray');if(!T)return;T.innerHTML='';
  ST.shots.forEach((d,i)=>{const b=el('div','stth'),im=el('img'),x=el('button','strm','×');im.src=d;im.alt='要附的第 '+(i+1)+' 張';x.type='button';x.title='拿掉這張';x.setAttribute('aria-label','拿掉第 '+(i+1)+' 張');
    x.onclick=()=>{ST.shots.splice(i,1);$('stMsg').textContent='';stTray()};b.appendChild(im);b.appendChild(x);T.appendChild(b)});
  $('stLim').textContent=stLim();$('stShot').textContent=ST.shots.length?'＋ 再加截圖':'＋ 附截圖'}
async function stAdd(files){const m=$('stMsg'),L=Array.from(files||[]);let notimg=0,big=0,raw=0,over=0,n=0;m.textContent='處理截圖中…';
  for(const f of L){if(!f||!/^image\//.test(f.type||'')){notimg++;continue}
    if(ST.shots.length>=ST_MAX){over++;continue}
    if(f.size>ST_RAWMB*1024*1024){raw++;continue}
    try{ST.shots.push(await stShrink(f));n++}catch(e){e.message==='big'?big++:notimg++}}
  const w=[];if(n)w.push('加了 '+n+' 張');if(over)w.push('最多 '+ST_MAX+' 張，多的 '+over+' 張沒加');if(notimg)w.push(notimg+' 個不是圖片（或打不開），沒加');
  if(raw)w.push(raw+' 張檔案超過 '+ST_RAWMB+'MB，沒加');if(big)w.push(big+' 張縮到 '+ST_KB+'KB 內還是太大，沒加');
  m.textContent=w.join('；');stTray()}
function stPanel(){
  let P=$('stP');if(P)return P;
  const D=el('div','stdim');D.id='stDim';D.hidden=true;D.onclick=()=>stOpen(false);document.body.appendChild(D);
  P=el('div','stp');P.id='stP';P.hidden=true;P.setAttribute('role','dialog');P.setAttribute('aria-label','便利貼');
  const hd=el('div','sth'),c=el('button','stc','取消'),t=el('b','','便利貼'),sv=el('button','sts','存');c.type=sv.type='button';sv.id='stSave';
  c.onclick=()=>stOpen(false);sv.onclick=()=>stSave();hd.appendChild(c);hd.appendChild(t);hd.appendChild(sv);P.appendChild(hd);
  const ta=el('textarea','sta');ta.id='stIn';ta.maxLength=2000;ta.placeholder='想到什麼先丟上來：一句話、一個連結都可以';ta.setAttribute('aria-label','便利貼內容');
  ta.addEventListener('keydown',e=>{if(e.key==='Enter'&&(e.ctrlKey||e.metaKey)&&!e.isComposing){e.preventDefault();stSave()}else if(e.key==='Escape')stOpen(false)});
  P.appendChild(ta);
  ta.addEventListener('paste',e=>{const fs=stFiles(e.clipboardData).filter(f=>/^image\//.test(f.type||''));if(!fs.length)return;
    if(!(e.clipboardData.getData('text/plain')||'').trim())e.preventDefault();stAdd(fs)});
  const tr=el('div','sttray');tr.id='stTray';P.appendChild(tr);
  const at=el('div','stat'),fb=el('button','stb','＋ 附截圖'),fi=el('input');fb.type='button';fb.id='stShot';fi.type='file';fi.accept='image/*';fi.multiple=true;fi.hidden=true;fi.id='stFile';
  fb.onclick=()=>fi.click();
  fi.onchange=async()=>{const fs=Array.from(fi.files||[]);fi.value='';if(fs.length)await stAdd(fs)};
  at.appendChild(fb);at.appendChild(fi);
  let dn=0;const isF=e=>e.dataTransfer&&Array.from(e.dataTransfer.types||[]).includes('Files');
  P.addEventListener('dragenter',e=>{if(!isF(e))return;e.preventDefault();dn++;P.classList.add('stdrop')});
  P.addEventListener('dragover',e=>{if(isF(e)){e.preventDefault();e.dataTransfer.dropEffect='copy'}});
  P.addEventListener('dragleave',()=>{if(--dn<=0){dn=0;P.classList.remove('stdrop')}});
  P.addEventListener('drop',e=>{const fs=stFiles(e.dataTransfer);dn=0;P.classList.remove('stdrop');if(!fs.length)return;e.preventDefault();stAdd(fs)});
  if(navigator.clipboard&&navigator.clipboard.readText){const pb=el('button','stb','貼上連結');pb.type='button';pb.id='stPaste';
    pb.onclick=async()=>{try{const v=(await navigator.clipboard.readText()||'').trim();if(v){ta.value=(ta.value?ta.value+'\n':'')+v.slice(0,2000);ta.focus()}}catch(e){$('stMsg').textContent='讀不到剪貼簿，請長按輸入框貼上'}};at.appendChild(pb)}
  P.appendChild(at);
  const lm=el('div','stlim',stLim());lm.id='stLim';P.appendChild(lm);
  const m=el('div','stm');m.id='stMsg';m.setAttribute('aria-live','polite');P.appendChild(m);
  P.appendChild(el('div','sthint','有連結：存完 AI 會自動讀一次那一頁，留下「AI 實際看到的」讓你對照。沒有連結但有截圖：AI 會看前 4 張寫三行摘要。'));
  document.body.appendChild(P);
  if(window.visualViewport)visualViewport.addEventListener('resize',stPlace);
  {const dk=$('dock15');if(dk)new MutationObserver(stPlace).observe(dk,{attributes:true,attributeFilter:['style','hidden']})}   // 輸入列出現、收起、變高、跟著鍵盤移動時，框跟著讓
  return P}
function stPlace(){const P=$('stP');if(!P||P.hidden)return;
  // 12-22：手機打字一律走最下面那條輸入列（v15）。以前框貼到底、把它整條蓋住：字打得進去但看不到自己在打什麼、也按不到「說」。
  // 現在框讓到輸入列上面；鍵盤開著、位置不夠高時，框自己縮短、裡面可以捲
  if(isMobile()){const v=window.visualViewport,dk=$('dock15'),r=dk&&!dk.hidden?dk.getBoundingClientRect():null,up=v?v.offsetTop:0;
    P.style.top='';P.style.bottom=(r?Math.max(0,innerHeight-r.top):v?Math.max(0,innerHeight-v.height-up):0)+'px';
    P.style.maxHeight=Math.max(140,(r?r.top:v?up+v.height:innerHeight)-up-8)+'px'}
  else{const top=document.querySelector('.top');P.style.bottom='';P.style.maxHeight='';P.style.top=((top?top.getBoundingClientRect().bottom:48)+6)+'px'}}
function stOpen(on,pre){
  const P=stPanel(),b=$('stNote');P.hidden=!on;$('stDim').hidden=!(on&&isMobile());document.body.classList.toggle('stpon',!!on);if(b)b.setAttribute('aria-expanded',String(!!on));
  if(!on)return;stPlace();$('stMsg').textContent='';const ta=$('stIn');if(pre)ta.value=pre;setTimeout(()=>{ta.focus();stPlace()},isMobile()?250:0)}
async function stSave(){
  const ta=$('stIn'),m=$('stMsg'),t=ta.value.trim(),imgs=ST.shots.slice();if(!t&&!imgs.length){m.textContent='內容是空的';return}
  if(ST.busy)return;ST.busy=true;m.textContent=imgs.length>1?'存檔中…（第 1／'+imgs.length+' 張）':'存檔中…';
  // 每次請求上限 1MB，所以截圖一張一張送：第一張跟著便利貼，其他用 shot 補；中間的帶 more，最後一張到了伺服器才排「AI 看截圖」
  const post=async(path,body)=>{const r=await fetch('/__mods/sticky/api/'+path+'?project='+encodeURIComponent(ST.proj||S.p),{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
    const j=await r.json().catch(()=>({}));if(!r.ok)throw new Error(j.error||String(r.status));return j};
  try{let j;try{j=await post('note',{text:t,shot:imgs[0]||null,more:imgs.length>1})}catch(e){m.textContent='沒存到：'+e.message;return}
    ta.value='';ST.shots=[];stTray();const bad=[];
    for(let i=1;i<imgs.length;i++){m.textContent='存檔中…（第 '+(i+1)+'／'+imgs.length+' 張）';
      try{await post('shot',{id:j.note.id,shot:imgs[i],more:i<imgs.length-1})}catch(e){bad.push('第 '+(i+1)+' 張：'+e.message)}}
    if(bad.length){m.textContent='便利貼存好了，但有截圖沒附上（'+bad.join('；')+'），可以到便利貼頁再補'}else stOpen(false);
    toast(bad.length?'存好了，但有截圖沒附上':j.note&&j.note.kind==='learn'?(j.note.read&&j.note.read.state==='wait'?'已存進便利貼（今天自動讀滿了，要讀請按「讓 AI 看」）':'已存進便利貼，AI 去讀那個連結了'):imgs.length?'已存進便利貼（'+imgs.length+' 張截圖）':'已存進便利貼',true);
    document.querySelectorAll('iframe').forEach(f=>{try{f.contentWindow.postMessage({type:'sticky-saved'},location.origin)}catch(e){}});
  }catch(e){m.textContent='沒存到：連不上伺服器，請再按一次'}finally{ST.busy=false}}
(async()=>{try{const r=await fetch('/__mods/list',{cache:'no-store'});if(!r.ok)return;const l=await r.json();
  const m=Array.isArray(l)&&l.find(x=>x&&x.name==='sticky');if(!m){stDropParam();return}
  ST.proj=(m.projects||[]).find(x=>x!=='*')||'';document.documentElement.dataset.sticky='1';
  const b=el('button','mini stnote','便利貼');b.id='stNote';b.type='button';b.title='隨手丟一張便利貼：想法、連結、截圖都可以';b.setAttribute('aria-haspopup','dialog');b.setAttribute('aria-expanded','false');
  b.onclick=e=>{e.stopPropagation();stOpen(stPanel().hidden)};
  const mon=$('monBtn');if(mon)mon.after(b);else{const t=document.querySelector('.top');if(t)t.appendChild(b)}
  document.addEventListener('pointerdown',e=>{const P=$('stP');if(P&&!P.hidden&&!isMobile()&&!e.target.closest('#stP,#stNote'))stOpen(false)});
  const pre=stUrlParam();stDropParam();if(pre)stOpen(true,pre);
}catch(e){}})();
