// ======================= v35（12-05，本人 01:52 iPhone 回報、總監派）：手機試玩的高度與放大、畫面診斷 =======================
// 1. 試玩框的高度照遊戲的長寬比：遊戲頁有 <canvas> 就照它的寬高；遊戲頁可用 <meta name="console-play-aspect" content="9/16"> 宣告；
//    都沒有就照舊 56vw（v35 之前的高度；遊戲標題畫面常是一般網頁元素、沒有 canvas，之前當直式 9:16 會整框黑一大片）。
//    最高到可視區扣 60（底下的回饋區往下捲就看得到）。只在手機寬度。
// 2. 「全螢幕」：有原生全螢幕（電腦、Android）照舊；iPhone 沒有 iframe 全螢幕，改成頁面內放大：蓋滿可視區、上面一條「縮回」，
//    按縮回、按返回鍵、在那一條往下滑都會縮回。
// 3. 設定裡一行「畫面診斷」（只在手機）：點了顯示可視區與畫面的位置數字，不含任何內容、不上報；本人截圖給我們對真機。
const PFS={on:false,aspect:0};
function pfsMobile(){return window.matchMedia('(max-width:899px)').matches}
function pfsAspect(f){
  try{const d=f.contentDocument;if(!d)return 0;
    const m=d.querySelector('meta[name="console-play-aspect"]');
    if(m){const [a,b]=String(m.content).split('/').map(Number);if(a>0&&b>0)return a/b}
    let best=null;for(const c of d.querySelectorAll('canvas')){const s=c.width*c.height;if(c.width>0&&c.height>0&&(!best||s>best.width*best.height))best=c}
    if(best)return best.width/best.height}catch(e){}
  return 0}
function pfsSize(){
  const box=$('v8frame');if(!box)return;
  if(!pfsMobile()){box.style.removeProperty('--pfh');return}
  const f=box.querySelector('iframe'),a=(f&&pfsAspect(f))||PFS.aspect,w=box.clientWidth||innerWidth;
  if(!a){box.style.removeProperty('--pfh');return}   // 量不到就照舊 56vw（v35 之前的高度）
  const vh=(typeof VV==='object'&&VV.h)||innerHeight;
  box.style.setProperty('--pfh',Math.round(Math.max(210,Math.min(w/a,vh-60)))+'px')}
function pfsSet(on,fromPop){
  const box=$('v8frame');if(!box)return;
  if(on===PFS.on)return;PFS.on=on;
  box.classList.toggle('pfs',on);document.body.classList.toggle('pfson',on);
  let bar=box.querySelector('.pfsbar');
  if(on&&!bar){bar=el('div','pfsbar');const h=el('span','pfsh','往下滑或按右邊縮回');const x=el('button','pfsx','縮回');x.type='button';x.onclick=()=>pfsSet(false);
    bar.appendChild(h);bar.appendChild(x);box.insertBefore(bar,box.firstChild);
    let y0=null;bar.addEventListener('touchstart',e=>{y0=e.touches[0].clientY},{passive:true});
    bar.addEventListener('touchend',e=>{if(y0!==null&&e.changedTouches[0].clientY-y0>60)pfsSet(false);y0=null})}
  if(on){try{history.pushState(Object.assign({},history.state||{},{pfs:1}),'')}catch(e){}}
  else if(!fromPop&&history.state&&history.state.pfs){try{history.back()}catch(e){}}
}
addEventListener('popstate',()=>{if(PFS.on)pfsSet(false,true)});
addEventListener('keydown',e=>{if(e.key==='Escape'&&PFS.on)pfsSet(false)});
function pfsFull(){
  const f=document.querySelector('#v8frame iframe');if(!f)return;
  const nat=f.requestFullscreen||f.webkitRequestFullscreen;
  if(nat){try{const r=nat.call(f);if(r&&r.catch)r.catch(()=>pfsSet(true));return}catch(e){}}
  pfsSet(true)}
const playDraw35=playDraw;
playDraw=function(listOnly){
  playDraw35(listOnly);
  const ver=$('v8ver');if(ver)for(const b of ver.querySelectorAll('button.ghost'))if(b.textContent==='全螢幕'){b.onclick=pfsFull}
  pfsSize();if(typeof playSeen==='function'&&!playSeen())playUnload()};
const playFrame35=playFrame;
playFrame=function(force){
  if(typeof playSeen==='function'&&!playSeen())return;
  playFrame35(force);
  const f=document.querySelector('#v8frame iframe');if(f&&!f.dataset.pfs){f.dataset.pfs='1';
    // 遊戲常在載入後幾秒才建 canvas：每半秒量一次，量到長寬比或滿 10 秒就停（實測過的遊戲 load 當下還沒有 canvas）
    f.addEventListener('load',()=>{let n=0;const t=setInterval(()=>{pfsSize();if(pfsAspect(f)||++n>=20)clearInterval(t)},500)})}};
addEventListener('vvsync',()=>{if(!PFS.on)pfsSize()});
// 鍵盤彈出、對話框在打字時：可視區變矮後對話捲到最底，輸入框上面看得到最新幾則（之前停在舊的捲動位置，最新一則被輸入列蓋掉）
addEventListener('vvsync',()=>{const b=$('msgs');if(b&&document.activeElement===input&&pfsMobile())b.scrollTop=b.scrollHeight});
const setTab35=setTab;
setTab=function(t,k){if(PFS.on&&t!=='play')pfsSet(false);setTab35(t,k);playSync()};
// 4. 試玩不在眼前就卸掉 iframe：離開試玩分頁、換專案、手機切到「對話」、瀏覽器分頁隱藏（手機切到別的 App）。
//    先把 src 換成 about:blank 再移除，遊戲的音效、動畫、計時都停；回到眼前再照目前版本重新載入（存檔在遊戲自己的 localStorage）。
//    頁面內放大時切到背景：放大的框留著，回來 iframe 重新放進框裡，仍是放大。（12-05 主企劃回報切走後還在放音效，總監派）
function playSeen(){return S.tab==='play'&&!document.hidden&&!(isMobile()&&$('app').dataset.m==='chat')}
function playUnload(){const p=$('pane-play');if(!p)return;for(const f of p.querySelectorAll('iframe')){try{f.src='about:blank'}catch(e){}f.remove()}}
function playSync(){
  if(!playSeen()){playUnload();return}
  const box=$('v8frame');if(box&&PLAY.cur&&!box.querySelector('iframe'))playDraw()}
document.addEventListener('visibilitychange',playSync);
addEventListener('pagehide',playUnload);
{const sm=setMode;setMode=function(m){sm(m);playSync()}}
{const sp=switchProject;switchProject=function(p){playUnload();sp(p);playSync()}}
// 畫面診斷（設定裡一行，只在手機；12-05 總監：真機數字要自己拿得到，不靠截圖）
// 開了（記在這台的 localStorage）：畫面最上面一小條即時顯示可視區數字與判定結果；
// 打字時（焦點進出、可視區變化、停下來 0.7 秒後）把同樣的數字送一行到伺服器紀錄（/__mods/_viewport）。只有數字，不含任何輸入內容。
const DG={on:(()=>{try{return localStorage.getItem('console:diag')==='1'}catch(e){return false}})(),bar:null,n:0,timer:0,settle:0,last:0,pend:null};
function dgNums(){
  const v=window.visualViewport,a=document.querySelector('.app').getBoundingClientRect(),bot=document.querySelector('.bottom'),dk=$('dock15');
  const bs=!!bot&&getComputedStyle(bot).display!=='none'&&bot.offsetHeight>0;
  return {vh:v?Math.round(v.height):-1,vt:v?Math.round(v.offsetTop):-1,ih:innerHeight,ch:document.documentElement.clientHeight,iw:innerWidth,sy:Math.round(scrollY),base:Math.round(VV.base||0),
    kb:VV.kb?1:0,focus:VV.focus?1:0,top:Math.round(VV.top),at:Math.round(a.top),ab:Math.round(a.bottom),bot:bs?1:0,
    dk:dk&&!dk.hidden?Math.round(dk.getBoundingClientRect().bottom):-1}}
function dgText(n){return '可視高 '+n.vh+'｜上移 '+n.vt+'｜inner '+n.ih+'｜捲 '+n.sy+'｜鍵盤 '+(n.kb?'開':'關')+(n.focus?'(焦點)':'')+'｜畫面 '+n.at+'–'+n.ab+'｜底列 '+(n.bot?'在':'收')+'｜輸入列底 '+n.dk}
function dgPaint(){
  if(!DG.on||!pfsMobile()){if(DG.bar)DG.bar.hidden=true;return}
  if(!DG.bar){DG.bar=el('div','v35bar');DG.bar.setAttribute('aria-hidden','true');document.body.appendChild(DG.bar)}
  const n=dgNums(),v=window.visualViewport;DG.bar.hidden=false;DG.bar.style.top=(v?Math.max(0,v.offsetTop):0)+'px';DG.bar.textContent=dgText(n)}
function dgSend(n){try{fetch('/__mods/_viewport',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(n),keepalive:true}).catch(()=>{})}catch(e){}}
function dgLog(why){
  if(!DG.on||!pfsMobile()||DG.n>=40)return;
  const n=dgNums();n.why=why;n.dpr=devicePixelRatio;n.sh=screen.height;DG.pend=n;
  const go=()=>{DG.timer=0;if(!DG.pend||DG.n>=40)return;DG.n++;DG.last=Date.now();dgSend(DG.pend);DG.pend=null};
  if(why!=='resize'){if(DG.timer){clearTimeout(DG.timer)}go()}
  else if(!DG.timer)DG.timer=setTimeout(go,Math.max(0,120-(Date.now()-DG.last)))}
addEventListener('vvsync',()=>{dgPaint();if(DG.on&&(VV.focus||VV.kb)){dgLog('resize');clearTimeout(DG.settle);DG.settle=setTimeout(()=>dgLog('settled'),700)}});
document.addEventListener('focusin',e=>{if(!DG.on||!vvEditable(e.target))return;DG.n=0;setTimeout(()=>dgLog('focus'),0)});
document.addEventListener('focusout',e=>{if(!DG.on||!vvEditable(e.target))return;setTimeout(()=>dgLog('blur'),80);setTimeout(()=>dgLog('after'),800)});
const openSettings35=openSettings;
openSettings=function(){
  openSettings35();
  if(!pfsMobile())return;
  const rows=[...document.querySelectorAll('.srow')],last=rows[rows.length-1];if(!last)return;
  const r=el('div','srow');r.appendChild(el('span','','畫面診斷'));
  const b=el('button','btn',DG.on?'關閉':'開啟');b.type='button';r.appendChild(b);last.after(r);
  const out=el('div','v35diag','開了之後，畫面最上面會有一條數字；點輸入框打字時，這些數字（不含打的字）會記到伺服器，我們用來對真機。');r.after(out);
  b.onclick=()=>{DG.on=!DG.on;try{localStorage.setItem('console:diag',DG.on?'1':'0')}catch(e){}b.textContent=DG.on?'關閉':'開啟';dgPaint()};
};
dgPaint();
{const g=$('cfg');if(g)g.onclick=openSettings}
// 5. 蘋果風頂端專案列可左右滑：目前專案自動捲到看得到（專案列重畫或換專案時）
{const pj=$('projs');if(pj){const show=()=>{const a=pj.querySelector('.proj.on');if(a&&pj.scrollWidth>pj.clientWidth){const ar=a.getBoundingClientRect(),pr=pj.getBoundingClientRect(),l=ar.left-pr.left+pj.scrollLeft,w=ar.width;if(ar.left<pr.left||ar.right>pr.right)pj.scrollLeft=Math.max(0,w>=pj.clientWidth?l:l-(pj.clientWidth-w)/2)}};
  new MutationObserver(()=>requestAnimationFrame(show)).observe(pj,{childList:true,subtree:true,attributes:true,attributeFilter:['class']});addEventListener('resize',show)}}
