// ======================= v62（12-25 本人 13:37 通過）：選圖卡、審圖卡看大圖時「圈一下重畫」（從產圖分頁搬過來，那個分頁收掉） =======================
// 圈起來（或塗滿）→ 說一句要怎麼改 → 送進對話：附上畫了紅圈的圖、原圖位置、圈的範圍。卡片本身不動，照樣要選要回。
// 範圍的算法跟 mods/gen/flow.py 的 _draw_region 同一套（筆畫加粗、往外擴、首尾相近就填滿），讓人先看到會重畫哪裡。
const CI={on:false,path:null,small:false,busy:false};
const CIK={stroke:.06,grow:.03,close:.12,min:.01,start:'把要改的地方圈起來或塗滿',ok:'紅色是會重畫的範圍；不對就再畫一次',small:'範圍太小，請把要改的地方圈起來或塗滿'};
const ciShot=()=>{const s=V.root&&V.cmp<0&&V.list[V.i];return s&&s.card&&!s.video?s:null};
function ciRegion(path,W,H){
  const c=document.createElement('canvas');c.width=W;c.height=H;const g=c.getContext('2d',{willReadFrequently:true}),s=Math.min(W,H),p=path.map(a=>[a[0]*W,a[1]*H]);
  g.fillStyle=g.strokeStyle='#ff3b30';g.lineWidth=Math.max(1,s*(CIK.stroke+2*CIK.grow));g.lineCap=g.lineJoin='round';
  g.beginPath();p.forEach((q,k)=>k?g.lineTo(q[0],q[1]):g.moveTo(q[0],q[1]));
  if(p.length>=3&&Math.hypot(p[0][0]-p[p.length-1][0],p[0][1]-p[p.length-1][1])<=s*CIK.close){g.closePath();g.fill()}g.stroke();
  const d=g.getImageData(0,0,W,H).data;let n=0,l=W,t=H,r=0,b=0;
  for(let y=0;y<H;y++)for(let x=0;x<W;x++)if(d[(y*W+x)*4+3]>127){n++;if(x<l)l=x;if(x>r)r=x;if(y<t)t=y;if(y>b)b=y}
  return {c,ratio:n/(W*H),box:n?[l/W,t/H,(r+1-l)/W,(b+1-t)/H]:null}}
function ciLine(g,path,W,H){g.strokeStyle='#ff3b30';g.lineWidth=Math.max(3,Math.min(W,H)*.008);g.lineCap=g.lineJoin='round';g.beginPath();path.forEach((a,k)=>k?g.lineTo(a[0]*W,a[1]*H):g.moveTo(a[0]*W,a[1]*H));g.stroke()}
function ciPaint(live){   // 畫布蓋在圖上，跟著圖的位置和大小
  const cv=V.root&&V.root.querySelector('.ci-ink');if(!cv||!V.nw)return;
  const w=Math.max(1,Math.round(V.nw*V.s)),h=Math.max(1,Math.round(V.nh*V.s));
  if(cv.width!==w)cv.width=w;if(cv.height!==h)cv.height=h;cv.style.left=V.x+'px';cv.style.top=V.y+'px';
  const g=cv.getContext('2d');g.clearRect(0,0,w,h);const p=live||CI.path;
  if(!live&&p){const k=Math.min(1,240/Math.max(V.nw,V.nh)),R=ciRegion(p,Math.max(8,Math.round(V.nw*k)),Math.max(8,Math.round(V.nh*k)));
    CI.small=R.ratio<CIK.min;CI.box=R.box;g.globalAlpha=.35;g.drawImage(R.c,0,0,w,h);g.globalAlpha=1}
  if(p)ciLine(g,p,w,h);
  const t=V.root.querySelector('.ci-tip');if(t)t.textContent=CI.msg||(!CI.path?CIK.start:CI.small?CIK.small:CIK.ok)}   // CI.msg：按送出被擋的原因，重畫時不蓋掉，等他再畫或打字才清
function ciStart(){
  if(!ciShot()||!V.nw)return;CI.on=true;CI.path=null;CI.small=false;CI.msg='';vwFit();
  const pane=V.root.querySelector('.vw-pane'),cv=el('canvas','ci-ink');let pts=null;
  const at=e=>{const r=cv.getBoundingClientRect(),q=v=>Math.max(0,Math.min(1,v));return [q((e.clientX-r.left)/r.width),q((e.clientY-r.top)/r.height)]};
  cv.onpointerdown=e=>{e.preventDefault();e.stopPropagation();if(CI.busy||pts)return;try{cv.setPointerCapture(e.pointerId)}catch(x){}CI.path=null;CI.msg='';pts=[at(e)];ciPaint(pts)};
  cv.onpointermove=e=>{e.stopPropagation();if(pts){pts.push(at(e));ciPaint(pts)}};
  cv.onpointerup=cv.onpointercancel=e=>{e.stopPropagation();if(!pts)return;CI.path=pts.length>2?pts:null;pts=null;ciPaint();if(CI.path&&!CI.small&&!isMobile())V.root.querySelector('.ci-bar input').focus()};
  cv.ondblclick=e=>e.stopPropagation();pane.appendChild(cv);
  const bar=el('div','ci-bar'),inp=el('input'),no=el('button','btn','算了'),clr=el('button','btn','清掉'),go=el('button','btn primary','送出');
  inp.placeholder='圈的地方要怎麼改';inp.setAttribute('aria-label',inp.placeholder);inp.maxLength=500;for(const b of [no,clr,go])b.type='button';
  inp.addEventListener('keydown',e=>{if(e.key==='Escape')return;e.stopPropagation();if(e.key==='Enter'&&!e.isComposing&&e.keyCode!==229){e.preventDefault();ciSend(inp,go)}});
  no.onclick=ciEnd;clr.onclick=()=>{CI.path=null;CI.msg='';ciPaint()};inp.addEventListener('input',()=>{if(CI.msg){CI.msg='';ciPaint()}});go.onclick=()=>ciSend(inp,go);
  const row=el('div','ci-row');row.append(no,clr,inp);if(window.v15Mic)row.appendChild(v15Mic(()=>inp,'mic15'));row.appendChild(go);bar.append(el('div','ci-tip',CIK.start),row);V.root.appendChild(bar);V.root.classList.add('ci');
  vwFit();ciPaint()}
function ciEnd(){CI.on=false;CI.path=null;if(!V.root)return;V.root.classList.remove('ci');V.root.querySelectorAll('.ci-ink,.ci-bar').forEach(x=>x.remove());vwFit();ciBtn()}
async function ciSend(inp,go){
  const s=ciShot(),t=inp.value.trim(),tip=V.root.querySelector('.ci-tip');if(CI.busy||!s)return;
  if(!CI.path){tip.textContent=CI.msg='先在圖上圈一下';return}if(CI.small){tip.textContent=CIK.small;return}if(!t){tip.textContent=CI.msg='說一句要怎麼改';inp.focus();return}
  const root=V.root,g0=gen;CI.busy=true;go.disabled=true;go.textContent='送出中…';let done=false;
  try{
    const im=root.querySelector('.vw-pane img'),c=document.createElement('canvas');c.width=V.nw;c.height=V.nh;const g=c.getContext('2d');g.drawImage(im,0,0);ciLine(g,CI.path,V.nw,V.nh);
    const big=V.nw*V.nh>2.5e6;if(big){g.globalCompositeOperation='destination-over';g.fillStyle='#fff';g.fillRect(0,0,V.nw,V.nh)}
    const b=await new Promise(r=>c.toBlob(r,big?'image/jpeg':'image/png',.92));
    const sub=typeof spOwn==='function'&&spOwn(s.cid)?SP.q.path:'';   // 下窗（例：美術）送的卡，就送進下窗
    const u=b&&await uploadImg(new File([b],'圈一下_'+Date.now()+(big?'.jpg':'.png'),{type:b.type}),'chat',sub||undefined);
    if(u&&g0===gen){const p=v=>Math.round(v*100)+'%',x=CI.box;let raw=s.src;try{raw=decodeURIComponent(new URL(s.src,location.origin).pathname)}catch(e){}
      const body={text:'〔圈一下重畫〕'+s.card+'：'+t+'\n圈的範圍：左 '+p(x[0])+'、上 '+p(x[1])+'、寬 '+p(x[2])+'、高 '+p(x[3])+'\n原圖：'+raw,images:[u.url]};
      done=sub?(await fetch('/__console/'+enc(sub)+'/say',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})).ok:!!await post('say',body)}
  }catch(e){}
  CI.busy=false;
  if(done){toast('已送進對話，這張卡還留著等你回',true);if(V.root===root)ciEnd()}
  else{toast('沒送出去，圈的和寫的都還在，請再按一次');go.disabled=false;go.textContent='送出'}}
function ciBtn(){const bar=V.root&&V.root.querySelector('.vw-bar');if(!bar)return;let b=bar.querySelector('.ci-go');
  if(!b){b=el('button','mini ci-go','圈一下重畫');b.type='button';b.onclick=()=>{if(CI.busy)return;CI.on?ciEnd():ciStart()};bar.insertBefore(b,bar.querySelector('[data-a=out]'))}
  b.hidden=!ciShot()}
{const a=lbShow;lbShow=function(){CI.on=false;CI.path=null;if(V.root){V.root.classList.remove('ci');V.root.querySelectorAll('.ci-bar').forEach(x=>x.remove())}a();ciBtn()};
 const b=vwPaint;vwPaint=function(){b();if(CI.on)ciPaint()};
 const s=lbStep;lbStep=function(d){if(!CI.on)s(d)};
 const c=lbClose;lbClose=function(){CI.on=false;CI.path=null;c()};
 // 圈到一半按 Esc 或「關閉」：先退出圈選，圖還開著；換專案那種整個關掉的照舊直接關
 document.addEventListener('keydown',e=>{if(e.key==='Escape'&&CI.on&&V.root&&!modalN){e.preventDefault();e.stopImmediatePropagation();if(!CI.busy)ciEnd()}},true);
 document.addEventListener('click',e=>{if(CI.on&&V.root&&e.target.closest&&e.target.closest('.vw-bar [data-a=x]')){e.preventDefault();e.stopPropagation();if(!CI.busy)ciEnd()}},true)}
