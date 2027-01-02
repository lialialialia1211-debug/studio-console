
// ======================= v5：統一的大圖檢視器（圖片組、選圖、圖卡、資產庫、對話貼圖都用這個） =======================
const V={list:[],i:0,cmp:-1,s:1,x:0,y:0,fit:1,nw:0,nh:0,root:null,ptr:new Map(),pd:0,ps:1,moved:false};
function lbOpen(list,i){
  lbClose();
  V.list=list;V.i=Math.max(0,i||0);V.cmp=-1;
  const r=el('div','vw'+(vwBg()==='light'?' light':''));V.root=r;r.setAttribute('role','dialog');r.setAttribute('aria-label','看大圖');
  r.innerHTML='<div class="vw-bar"><span class="vw-cap" id="vwCap"></span><span class="vw-info" id="vwInfo"></span>'
   +'<button class="mini" data-a="out" title="縮小（－）">－</button><button class="mini" data-a="in" title="放大（＋）">＋</button>'
   +'<button class="mini" data-a="one" title="原始大小（1）">100%</button><button class="mini" data-a="fit" title="符合畫面（0）">符合畫面</button>'
   +'<button class="mini" data-a="bg" title="切換深色／淺色底">深／淺底</button><button class="mini" data-a="cmp" id="vwCmp">並排比較</button>'
   +'<a class="mini" id="vwDl" download title="把這張圖或這支影片的原檔存到這台裝置" style="text-decoration:none;display:inline-flex;align-items:center">下載</a>'
   +'<button class="mini" data-a="x" title="關閉（Esc）">關閉</button></div><div class="vw-stage" id="vwStage"></div>';
  r.querySelector('.vw-bar').addEventListener('click',e=>{const a=e.target.closest('button');if(!a)return;const k=a.dataset.a;
    if(k==='x')lbClose();else if(k==='in')vwZoom(1.25);else if(k==='out')vwZoom(0.8);else if(k==='one')vwSet(1);else if(k==='fit')vwFit();
    else if(k==='bg'){const l=!r.classList.contains('light');r.classList.toggle('light',l);try{localStorage.setItem('console:vwbg',l?'light':'dark')}catch(x){}}
    else if(k==='cmp'){if(V.cmp>=0){V.cmp=-1;lbShow()}else openMenu(a,V.list.map((s,j)=>({v:j,t:(j+1)+'　'+(s.cap||'')})).filter(o=>o.v!==V.i),-1,v=>{V.cmp=v;lbShow()})}});
  document.body.appendChild(r);$('lb').classList.add('on');
  lbShow();
}
function vwBg(){try{return localStorage.getItem('console:vwbg')||'dark'}catch(e){return 'dark'}}
function vwPane(s,tag){
  const p=el('div','vw-pane');
  if(tag)p.appendChild(el('span','ptag',tag));
  if(s.video){const v=el('video');v.controls=true;v.playsInline=true;v.src=s.src;p.appendChild(v);return p}
  const im=el('img');im.alt=s.cap||'';im.draggable=false;p.appendChild(im);
  im.onload=()=>{if(p===V.root.querySelector('.vw-pane')){V.nw=im.naturalWidth;V.nh=im.naturalHeight;vwFit()}else vwPaint()};
  im.src=s.src;
  p.addEventListener('wheel',e=>{e.preventDefault();const b=p.getBoundingClientRect();vwZoom(e.deltaY<0?1.15:1/1.15,e.clientX-b.left,e.clientY-b.top)},{passive:false});
  p.addEventListener('pointerdown',e=>{p.setPointerCapture(e.pointerId);V.ptr.set(e.pointerId,[e.clientX,e.clientY]);V.moved=false;p.classList.add('grab');
    if(V.ptr.size===2){const a=[...V.ptr.values()];V.pd=Math.hypot(a[0][0]-a[1][0],a[0][1]-a[1][1]);V.ps=V.s}});
  p.addEventListener('pointermove',e=>{const o=V.ptr.get(e.pointerId);if(!o)return;
    if(V.ptr.size===1){const dx=e.clientX-o[0],dy=e.clientY-o[1];if(Math.abs(dx)+Math.abs(dy)>2)V.moved=true;V.x+=dx;V.y+=dy;V.ptr.set(e.pointerId,[e.clientX,e.clientY]);vwPaint()}
    else if(V.ptr.size===2){V.ptr.set(e.pointerId,[e.clientX,e.clientY]);const a=[...V.ptr.values()],d=Math.hypot(a[0][0]-a[1][0],a[0][1]-a[1][1]),b=p.getBoundingClientRect();
      if(V.pd>0){V.moved=true;vwSet(V.ps*d/V.pd,(a[0][0]+a[1][0])/2-b.left,(a[0][1]+a[1][1])/2-b.top)}}});   // 雙指縮放
  const up=e=>{V.ptr.delete(e.pointerId);if(!V.ptr.size)p.classList.remove('grab');V.pd=0};
  p.addEventListener('pointerup',up);p.addEventListener('pointercancel',up);
  p.addEventListener('dblclick',()=>{if(Math.abs(V.s-V.fit)<0.01)vwSet(1);else vwFit()});
  return p;
}
function lbShow(){
  const st=$('vwStage');if(!st)return;st.textContent='';V.ptr.clear();
  const s=V.list[V.i],two=V.cmp>=0&&V.list[V.cmp];
  st.className='vw-stage'+(two?' two':'');
  st.appendChild(vwPane(s,two?'左：'+(s.cap||''):''));
  if(two)st.appendChild(vwPane(V.list[V.cmp],'右：'+(V.list[V.cmp].cap||'')));
  if(V.list.length>1&&!two){const a=el('button','vw-nav p','‹'),b=el('button','vw-nav n','›');a.setAttribute('aria-label','上一張');b.setAttribute('aria-label','下一張');a.onclick=()=>lbStep(-1);b.onclick=()=>lbStep(1);st.appendChild(a);st.appendChild(b)}
  $('vwCap').textContent=(V.list.length>1?(V.i+1)+'／'+V.list.length+'　':'')+(s.cap||'');
  const c=$('vwCmp');c.hidden=V.list.length<2||!!s.video;c.textContent=two?'結束比較':'並排比較';c.classList.toggle('on',!!two);
  // 下載（本人12-04 11:34 問影片能不能下載）：同一個網站的檔案，瀏覽器會直接存檔；檔名取網址最後一段
  {const dl=$('vwDl');if(dl){const u=String(s.src||'');dl.hidden=!u||/^data:/.test(u);if(u){dl.href=u;let n='';try{n=decodeURIComponent(u.split('?')[0].split('/').pop()||'')}catch(e){}dl.setAttribute('download',n)}}}
  vwPaint();
}
function vwFit(){
  const p=V.root&&V.root.querySelector('.vw-pane');if(!p||!V.nw)return;
  const w=p.clientWidth,h=p.clientHeight;V.fit=Math.min(w/V.nw,h/V.nh,Math.max(1,Math.min(4,Math.floor(Math.min(w/V.nw,h/V.nh)))));
  V.s=V.fit;V.x=(w-V.nw*V.s)/2;V.y=(h-V.nh*V.s)/2;vwPaint();
}
function vwSet(s,cx,cy){
  const p=V.root&&V.root.querySelector('.vw-pane');if(!p)return;
  if(cx==null){cx=p.clientWidth/2;cy=p.clientHeight/2}
  s=Math.max(0.05,Math.min(16,s));
  V.x=cx-(cx-V.x)*s/V.s;V.y=cy-(cy-V.y)*s/V.s;V.s=s;vwPaint();
}
function vwZoom(f,cx,cy){vwSet(V.s*f,cx,cy)}
function vwPaint(){
  if(!V.root)return;
  V.root.querySelectorAll('.vw-pane img').forEach(im=>{im.style.transform='translate('+V.x+'px,'+V.y+'px) scale('+V.s+')';im.classList.toggle('px',V.s>=2)});
  const i=$('vwInfo');if(i)i.textContent=V.nw?'原始尺寸 '+V.nw+' × '+V.nh+'　目前 '+Math.round(V.s*100)+'%':'';
}
function lbStep(d){const n=V.list.length;if(n<2||V.cmp>=0)return;V.i=(V.i+d+n)%n;lbShow()}
function lbClose(){if(V.root){V.root.remove();V.root=null}$('lb').classList.remove('on')}
document.addEventListener('keydown',e=>{
  if(!V.root||modalN||document.querySelector('.ddmenu'))return;
  if(e.key==='+'||e.key==='='){e.preventDefault();vwZoom(1.25)}else if(e.key==='-'){e.preventDefault();vwZoom(0.8)}
  else if(e.key==='0'){e.preventDefault();vwFit()}else if(e.key==='1'){e.preventDefault();vwSet(1)}
});
addEventListener('resize',()=>{if(V.root)vwFit()});
addEventListener('vvsync',()=>{if(V.root&&CI.on)vwFit()});

// ======================= v5：聊天——貼圖與附檔、連結、回覆、長訊息收合、送出鍵 =======================
const CH={files:[],reply:null,limit:300,lines:[]};
function chatReset(){CH.files=[];CH.reply=null;CH.limit=300;CH.lines=[];chatExtra()}
const cextra=el('div','cextra');document.querySelector('.composer').before(cextra);
const fileIn=el('input');fileIn.type='file';fileIn.accept='image/png,image/jpeg,image/webp,image/gif,video/mp4,video/quicktime,video/webm,.mp4,.mov,.webm';fileIn.multiple=true;fileIn.hidden=true;fileIn.id='fileIn';document.body.appendChild(fileIn);
{const b=el('button','btn attach','＋');b.id='attach';b.title='附上圖片或影片（影片每支上限 90MB；也可以直接貼上截圖，或把檔案拖進來）';b.setAttribute('aria-label','附上圖片或影片');b.onclick=()=>fileIn.click();input.before(b)}
fileIn.onchange=()=>{addFiles([...fileIn.files]);fileIn.value=''};
function addFiles(fs){
  for(const f of fs){const bad=chatFileBad(f);if(bad){toast(bad);continue}if(CH.files.length>=12){toast('一次最多附 12 個檔案');break}CH.files.push(f)}
  chatExtra();
}
function chatExtra(){
  cextra.textContent='';
  if(CH.reply){const r=el('div','creply');r.appendChild(el('b','','回覆 '+CH.reply.who+'：'));r.appendChild(el('span','',CH.reply.text));
    const x=el('button','mini','取消回覆');x.onclick=()=>{CH.reply=null;chatExtra()};r.appendChild(x);cextra.appendChild(r)}
  if(CH.files.length){const g=el('div','cfiles');
    CH.files.forEach((f,i)=>{const v=isVidFile(f),c=el('div','cfile'+(v?' vid':'')),im=el(v?'video':'img');im.src=URL.createObjectURL(f);if(v){im.muted=true;im.playsInline=true;im.preload='metadata';im.title=f.name}else im.alt=f.name;c.appendChild(im);
      const x=el('button','','×');x.title=v?'拿掉這支影片':'拿掉這張';x.setAttribute('aria-label','拿掉 '+f.name);x.onclick=()=>{CH.files.splice(i,1);chatExtra()};c.appendChild(x);g.appendChild(c)});
    cextra.appendChild(g)}
}
input.addEventListener('paste',e=>{const fs=[...(e.clipboardData&&e.clipboardData.items||[])].filter(i=>i.kind==='file'&&i.type.startsWith('image/')).map(i=>i.getAsFile()).filter(Boolean);
  if(fs.length){e.preventDefault();addFiles(fs.map((f,i)=>new File([f],f.name&&f.name!=='image.png'?f.name:'截圖_'+Date.now()+'_'+i+'.png',{type:f.type})))}});
{const chat=document.querySelector('.chat');let n=0;
 const has=e=>e.dataTransfer&&[...e.dataTransfer.types].includes('Files');
 chat.addEventListener('dragenter',e=>{if(has(e)){n++;chat.classList.add('over')}});
 chat.addEventListener('dragleave',e=>{if(has(e)&&--n<=0){n=0;chat.classList.remove('over')}});
 chat.addEventListener('dragover',e=>{if(has(e))e.preventDefault()});
 chat.addEventListener('drop',e=>{if(!has(e))return;e.preventDefault();n=0;chat.classList.remove('over');addFiles([...e.dataTransfer.files])})}
input.addEventListener('keydown',e=>{   // 送出鍵照設定；搶在舊的處理前面
  if(e.key!=='Enter'||e.isComposing||e.keyCode===229)return;
  e.stopImmediatePropagation();
  const ctrl=e.ctrlKey||e.metaKey;
  if(isMobile()&&!ctrl)return;
  if(CFG.send==='ctrl'?ctrl:!e.shiftKey){e.preventDefault();send()}
},true);
async function send(){
  const text=input.value.trim();
  if((!text&&!CH.files.length)||sending)return;
  sending=true;const b=$('send');b.disabled=true;b.textContent='送出中…';
  const urls=[];let ok=true;
  for(const f of CH.files){const r=await uploadImg(f,'chat');if(!r){ok=false;break}urls.push(r.url)}
  if(ok){
    const r=await post('say',{text:(typeof playTag==='function'?playTag():'')+text,images:urls,reply:CH.reply});
    if(r){input.value='';fit();CH.files=[];CH.reply=null;chatExtra()}else ok=false;
  }
  if(!ok)toast('沒送出去。打好的字和附件都還在，請再按一次「送出」。');
  sending=false;b.disabled=false;b.textContent='送出';input.focus();
}
function linkify(text){   // 網址變連結（新分頁）；站內的圖與文件點了在頁內看
  const f=document.createDocumentFragment(),re=/(https?:\/\/[^\s<>"'，。）)]+)|(^|[\s：:，。、「（(])(\/[^\s<>"'，。）)]+\.(?:png|jpe?g|webp|gif|html?))/gi;
  let last=0,m;
  while((m=re.exec(text))){
    const raw=m[1]||m[3],at=m[1]?m.index:m.index+m[2].length;
    if(at>last)f.appendChild(document.createTextNode(text.slice(last,at)));
    let u;try{u=new URL(raw,location.origin)}catch(e){u=null}
    if(u&&u.origin===location.origin&&/\.(png|jpe?g|webp|gif)$/i.test(u.pathname)){const b=el('button','inl',decodeURIComponent(raw));b.type='button';b.onclick=()=>lbOpen([{src:u.href,cap:decodeURIComponent(u.pathname.split('/').pop())}],0);f.appendChild(b)}
    else if(u&&u.origin===location.origin&&/\.html?$/i.test(u.pathname)){const b=el('button','inl',decodeURIComponent(raw));b.type='button';b.onclick=()=>docOpen(u.href,decodeURIComponent(u.pathname.split('/').pop()));f.appendChild(b)}
    else if(u){const a=el('a','',raw);a.href=u.href;a.target='_blank';a.rel='noopener noreferrer';f.appendChild(a)}
    else f.appendChild(document.createTextNode(raw));
    last=at+raw.length;
  }
  if(last<text.length)f.appendChild(document.createTextNode(text.slice(last)));
  return f;
}
function docOpen(url,title){   // 站內文件在頁內開（右側面板）
  const b=$('drawerBody');b.textContent='';b.style.padding='0';
  const f=el('iframe');f.src=url;f.title=title;f.style.cssText='width:100%;height:100%;border:0;background:#fff';b.appendChild(f);
  $('drawer').querySelector('.drawer-head b').textContent=title;$('drawer').hidden=false;
}
const drawerOpen0=drawerOpen;
drawerOpen=function(it){$('drawerBody').style.padding='';$('drawer').querySelector('.drawer-head b').textContent='相關項目';drawerOpen0(it)};
function msgNode(m){
  const boss=m.from==='boss',pin=(m.kind==='pin'||m.kind==='item')&&m.item;
  const w=el('div','msg '+(boss?'boss':'lead')+(boss&&m.kind!=='chat'?' act':'')+(pin?' pin':''));if(m.id)w.dataset.id=m.id;
  const meta=el('div','meta'),who=boss?(m.who==='local'?'本機':OWNER):(m.who||'主企劃');
  meta.appendChild(el('b','',who));meta.appendChild(el('span','',hm(m.at)));
  if(boss){
    if(m.auth==='local'&&who!=='本機'){const t=el('span','lt','本機');t.title='這則是從這台電腦直接送出的，沒有登入身分';meta.appendChild(t)}
    const rc=el('span','rc','已送出');meta.appendChild(rc);S.bossNodes.push({o:m._o||0,el:rc});
  }
  if(!pin&&m.id){const rp=el('button','rp','回覆');rp.title='引用這一則來回覆';rp.onclick=()=>{CH.reply={id:m.id,who,text:(m.text||'（圖片）').replace(/\s+/g,' ').slice(0,120)};chatExtra();input.focus()};meta.appendChild(rp)}
  w.appendChild(meta);
  const b=el('div','bubble');
  if(pin){
    b.appendChild(el('span','',m.text));b.appendChild(el('em','','點這裡看 →'));
    b.tabIndex=0;b.setAttribute('role','button');
    const go=()=>openItem(m.item);b.onclick=go;b.onkeydown=e=>{if(e.key==='Enter')go()};
    w.appendChild(b);return w;
  }
  if(m.reply){const q=el('button','quote');q.appendChild(el('span','',(m.reply.who||'')+'：'+(m.reply.text||'')));q.title='跳到被回覆的那一則';
    q.onclick=()=>{const t=$('msgs').querySelector('.msg[data-id="'+CSS.escape(m.reply.id)+'"]');if(t){t.scrollIntoView({block:'center'});t.classList.add('flash');setTimeout(()=>t.classList.remove('flash'),1600)}else toast('那一則在更早的訊息裡，請到「紀錄」搜尋')};b.appendChild(q)}
  if(m.text)b.appendChild(linkify(m.text));
  if(m.data&&m.data.op==='send_to_lead'&&typeof m.data.detail==='string'){  // 模組交辦：完整指令收合，預設不展開（總監 12-05）
    const d=el('details','ldetail'),s=el('summary','','給主企劃的指令');d.appendChild(s);
    const p=el('div','');p.style.cssText='white-space:pre-wrap;overflow-wrap:anywhere;font-size:13px;opacity:.8;margin-top:4px';p.appendChild(linkify(m.data.detail));d.appendChild(p);b.appendChild(d)}
  if(Array.isArray(m.images)&&m.images.length){
    // 12-05：影片在對話裡直接播；圖照舊點了放大（放大只輪圖）
    const pics=m.images.filter(u=>!isVidUrl(u)),shots=pics.map((u,i)=>({src:urlOf(u),cap:who+' '+hm(m.at)+' 的圖 '+(i+1)})),g=el('div','mimgs');
    m.images.filter(isVidUrl).forEach(u=>{const v=el('video','mvid');v.controls=true;v.playsInline=true;v.preload='metadata';v.src=urlOf(u);v.title=who+' '+hm(m.at)+' 的影片';g.appendChild(v)});
    pics.forEach((u,i)=>{const t=el('button');t.title='點一下放大';const im=el('img');im.loading='lazy';im.src=urlOf(u);im.alt='對話裡的圖 '+(i+1);t.appendChild(im);t.onclick=()=>lbOpen(shots,i);g.appendChild(t)});
    b.appendChild(g);
  }
  w.appendChild(b);
  const tx=m.text||'';
  if(tx.length>700||tx.split('\n').length>14){b.classList.add('clamp');const more=el('button','more','展開全文');
    more.onclick=()=>{const c=b.classList.toggle('clamp');more.textContent=c?'展開全文':'收合'};w.appendChild(more)}
  return w;
}
function chatDraw(lines,box){
  for(const m of lines){
    const day=(m.at||'').slice(0,10);
    if(day&&day!==S.lastDay){S.lastDay=day;box.appendChild(el('div','day',md(m.at)))}
    box.appendChild(msgNode(m));
  }
}
function chatRedraw(){   // 整段重畫（第一次載入、或按「顯示更早的」）
  const box=$('msgs');box.textContent='';S.lastDay='';S.bossNodes=[];
  const from=Math.max(0,CH.lines.length-CH.limit);
  if(from>0){const o=el('button','older','顯示更早的 '+Math.min(300,from)+' 則（還有 '+from+' 則）');
    o.onclick=()=>{const h=box.scrollHeight;CH.limit+=300;chatRedraw();box.scrollTop=box.scrollHeight-h};box.appendChild(o)}
  chatDraw(CH.lines.slice(from),box);receipts();
}
function addChat(lines){
  const box=$('msgs'),near=box.scrollHeight-box.scrollTop-box.clientHeight<160;
  if(!box.childElementCount&&CH.lines.length)CH.lines=[];   // 伺服器說對話被清掉重來
  const first=!CH.lines.length;
  CH.lines.push(...lines);
  let mine=false,fromLead=false;for(const m of lines){if(m.from==='boss')mine=true;else fromLead=true}
  if(first)chatRedraw();else chatDraw(lines,box);
  if(near||mine||first)box.scrollTop=box.scrollHeight;
  if(S.loaded&&fromLead){notify();if(isMobile()&&$('app').dataset.m!=='chat')$('mChatN').textContent='新'}
  if(S.hist)S.hist=null;
}
