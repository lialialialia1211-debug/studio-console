// ======================= v61（12-25）：最上面的專案列、每個專案的分頁列可以拖著換順序 =======================
// 本人 12-24 12:19：「4.中控台上之後的分頁要可以讓我任意拖曳排序」。
// 電腦按住左右拖，或選到後按 Alt 加左右鍵；手機長按專案列再拖。順序存伺服器（模組 order，放在首頁專案底下），每台裝置讀同一份。
// 只改畫面上的先後（style.order），不動元素本身的位置，別的模組照原本的找法找得到。沒排過的、之後新開的接在後面。
// 收在「系統／更多」選單裡的、手機最下面一排不在這裡。
const OD={d:{order:[],tabs:{}},busy:0,at:0,g:null,no:0};
const odHome=()=>(PROJECTS.find(p=>p.home)||PROJECTS[0]||{}).path||'';
const odUrl=k=>'/__mods/order/api/'+k+'?project='+encodeURIComponent(odHome())+'&cp='+encodeURIComponent(odHome());
const odItems=box=>[...box.children].filter(x=>x.matches(box.id==='projs'?'.proj':'.tab')&&x.offsetParent).sort((a,b)=>(+a.style.order||0)-(+b.style.order||0));
const odKey=x=>x.dataset.p||x.dataset.tab;
const odSet=(x,v)=>{v=v?String(v):'';if(x.style.order!==v)x.style.order=v};
function odRow(box,L){   // 排過的 1、2、3…，沒排過的 500；分頁列最右邊那幾顆不是分頁的留在最後
  for(const x of box.children){const t=x.matches('.proj,.tab'),i=t?L.indexOf(odKey(x)):-1;
    odSet(x,!L.length?0:!t?900:i>=0?i+1:500)}}
function odPaint(){
  if(OD.g&&OD.g.on||!PROJECTS.length)return;const h=odHome();
  let L=OD.d.order;if(L.length&&!L.includes(h))L=[h,...L];   // 首頁專案沒拖過就照舊在最前面
  odRow($('projs'),L);odRow($('tabs'),OD.d.tabs[S.p]||[]);
  const sel=$('projSel'),at=o=>{const i=L.indexOf(o.value);return i<0?500:i},now=[...sel.options],want=L.length?now.slice().sort((a,b)=>at(a)-at(b)):now;
  if(want.some((o,i)=>o!==now[i])){const v=sel.value;want.forEach(o=>sel.appendChild(o));sel.value=v;if(sel._f&&sel._f.refresh)try{sel._f.refresh()}catch(e){}}}
async function odLoad(){
  if(OD.busy||OD.g||!PROJECTS.length)return;const n=OD.at=Date.now();
  try{const r=await fetch(odUrl('list'),{cache:'no-store'});if(!r.ok)return;const d=await r.json();
    if(OD.busy||OD.g||OD.at!==n)return;OD.d={order:Array.isArray(d.order)?d.order:[],tabs:d.tabs&&typeof d.tabs==='object'?d.tabs:{}};odPaint()}catch(e){}}
async function odSave(box,L){
  const old=OD.d,pj=box.id==='projs',of=S.p;OD.busy++;
  OD.d=pj?{order:[...L,...old.order.filter(x=>!L.includes(x))],tabs:old.tabs}:{order:old.order,tabs:{...old.tabs,[of]:[...L,...(old.tabs[of]||[]).filter(x=>!L.includes(x))]}};odPaint();
  let msg='';
  try{const r=await fetch(odUrl(pj?'list':'tabs'),{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(pj?{order:L}:{of,tabs:L})});
    if(!r.ok)msg=r.status===401||r.status===403?'要登入才能換順序，先放回原來的':'順序沒存成，先放回原來的'}
  catch(e){msg='連不上，順序沒存成，先放回原來的'}
  OD.busy--;if(msg){if(!OD.busy)OD.d=old;odPaint();toast(msg)}}
// ---- 拖 ----
const odHit=t=>{const x=t&&t.closest&&t.closest('#projs>.proj,#tabs>.tab');return x&&(x.dataset.p||x.dataset.tab)?x:null};
function odStart(){
  const g=OD.g;if(!g||g.on)return;const I=odItems(g.box);if(I.length<2||!I.includes(g.el)){OD.g=null;return}
  g.on=true;g.was=[...g.box.children].map(x=>[x,x.style.order]);g.L=I;I.forEach((x,i)=>odSet(x,i+1));for(const x of g.box.children)if(!I.includes(x))odSet(x,900);
  g.el.classList.add('v61drag');document.body.classList.add('v61on');if(g.touch&&navigator.vibrate)navigator.vibrate(8)}
function odMove(x,y){
  const g=OD.g,b=g.box,e=g.el,B=b.getBoundingClientRect();g.x=x;g.y=y;
  if(b.scrollWidth>b.clientWidth+1){if(x<B.left+36)b.scrollLeft-=10;else if(x>B.right-36)b.scrollLeft+=10}
  const put=()=>{e.style.transform='';const r=e.getBoundingClientRect(),l=Math.max(B.left,Math.min(B.right-r.width,x-g.dx)),t=Math.max(B.top,Math.min(B.bottom-r.height,y-g.dy));
    const wrap=g.L.some(q=>Math.abs(q.offsetTop-g.L[0].offsetTop)>10);e.style.transform='translate('+(l-r.left)+'px,'+(wrap?t-r.top:0)+'px)';return {c:x-g.dx+r.width/2,m:wrap?t+r.height/2:r.top+r.height/2}};
  const p=put(),rest=g.L.filter(q=>q!==e);
  const n=rest.filter(q=>{const r=q.getBoundingClientRect();return r.bottom<p.m||(r.top<=p.m&&r.left+r.width/2<p.c)}).length;
  if(rest[n]!==g.L[g.L.indexOf(e)+1]||g.L.indexOf(e)!==n){rest.splice(n,0,e);g.L=rest;rest.forEach((q,i)=>odSet(q,i+1));put()}}
function odEnd(cancel){
  const g=OD.g;if(!g)return;clearTimeout(g.t);clearInterval(g.tick);OD.g=null;if(!g.on)return;
  OD.no=Date.now()+350;g.el.classList.remove('v61drag');document.body.classList.remove('v61on');g.el.style.transform='';
  const L=g.L.map(odKey);for(const [x,o] of g.was)x.style.order=o;
  const before=odItems(g.box).map(odKey);if(!cancel&&g.p===S.p&&before.join('\n')!==L.join('\n'))odSave(g.box,L);else odPaint()}
const odNew=(el,x,y)=>{odEnd(true);const r=el.getBoundingClientRect();OD.g={el,box:el.parentElement,x0:x,y0:y,dx:x-r.left,dy:y-r.top,p:S.p}};
document.addEventListener('pointerdown',e=>{if(e.pointerType!=='mouse'||e.button)return;const el=odHit(e.target);if(el)odNew(el,e.clientX,e.clientY)});
document.addEventListener('pointermove',e=>{const g=OD.g;if(!g||e.pointerType!=='mouse')return;if(!(e.buttons&1))return odEnd(true);
  if(!g.on&&Math.hypot(e.clientX-g.x0,e.clientY-g.y0)>6)odStart();if(OD.g&&OD.g.on)odMove(e.clientX,e.clientY)});
document.addEventListener('pointerup',e=>{if(e.pointerType==='mouse')odEnd()});
$('projs').addEventListener('touchstart',e=>{if(e.touches.length>1)return odEnd(true);const el=odHit(e.target);if(!el)return;   // 只掛在專案列上，別處的捲動不受影響
  const t=e.touches[0];odNew(el,t.clientX,t.clientY);const g=OD.g;g.touch=true;g.t=setTimeout(()=>{odStart();if(g.on)g.tick=setInterval(()=>{if(OD.g===g&&g.x!=null)odMove(g.x,g.y)},40)},380)},{passive:true});
$('projs').addEventListener('touchmove',e=>{const g=OD.g;if(!g||!g.touch)return;const t=e.touches[0];
  if(g.on){e.preventDefault();odMove(t.clientX,t.clientY)}else if(Math.hypot(t.clientX-g.x0,t.clientY-g.y0)>8)odEnd(true)},{passive:false});
$('projs').addEventListener('touchend',e=>{const on=OD.g&&OD.g.on;odEnd();if(on&&e.cancelable)e.preventDefault()},{passive:false});
$('projs').addEventListener('touchcancel',()=>odEnd(true));
document.addEventListener('contextmenu',e=>{if(OD.g&&OD.g.touch)e.preventDefault()});
addEventListener('blur',()=>odEnd(true));
addEventListener('click',e=>{if(Date.now()<OD.no){OD.no=0;if(odHit(e.target)){e.stopImmediatePropagation();e.preventDefault()}}},true);   // 拖完放開那一下不算點
addEventListener('keydown',e=>{
  if(e.key==='Escape'&&OD.g&&OD.g.on){e.stopImmediatePropagation();return odEnd(true)}
  const d=e.altKey&&!e.ctrlKey&&!e.metaKey?{ArrowLeft:-1,ArrowRight:1}[e.key]:0,el=d&&odHit(e.target);if(!el)return;e.preventDefault();e.stopImmediatePropagation();
  const L=odItems(el.parentElement).map(odKey),i=L.indexOf(odKey(el)),t=i+d;if(t<0||t>=L.length)return;L.splice(t,0,L.splice(i,1)[0]);odSave(el.parentElement,L);el.focus()},true);
// ---- 什麼時候讀、什麼時候畫 ----
{const sw=switchProject;switchProject=function(p){odEnd(true);sw(p);odPaint()}}
for(const id of ['projs','tabs'])new MutationObserver(()=>odPaint()).observe($(id),{childList:true});
document.addEventListener('visibilitychange',()=>{if(!document.hidden&&Date.now()-OD.at>10000)odLoad()});
{const w=setInterval(()=>{if(PROJECTS.length){clearInterval(w);odLoad()}},150)}
