// ======================= v46（12-06，本人 23:02 選示意版本 A、總監派）：手機頂列收放 =======================
// 手機寬度＋蘋果風版面時，頂列右邊「N 個離線」「便利貼」（沒掛便利貼模組時是「＋記一筆」）「⋯」（和「＋ 開新案」）收成一顆「⋯」，整排給專案。
// 「⋯」上的紅色數字＝主企劃離線的專案數；變多時那顆閃三下、頂列下面滑出一行字，4 秒自己收。
// 點「⋯」從下面滑出抽屜：離線提醒（點了開原本的任務監控面板）→ 便利貼（或記一筆）→ 原本「⋯」裡的使用說明、設定、連線狀態 → 開新案。
// 抽屜裡的每一列都是呼叫原本那顆按鈕的功能，原本的按鈕還在頁面上（只是手機藏起來），電腦寬度與「原本的」版面完全不變。
const TF={off:null,pop:false,backing:false,len:0};
const tfOn=()=>isMobile()&&document.documentElement.dataset.layout==='apple';
{const top=document.querySelector('.top');
 if(top){
  const b=el('button');b.id='tfBtn';b.type='button';b.setAttribute('aria-haspopup','dialog');b.setAttribute('aria-expanded','false');b.setAttribute('aria-controls','tfSheet');
  b.appendChild(el('span','tfd','⋯'));const n=el('span','tfb');n.id='tfBadge';n.hidden=true;b.appendChild(n);
  b.onclick=e=>{e.stopPropagation();tfOpen(!document.body.classList.contains('tfopen'))};
  b.addEventListener('animationend',()=>b.classList.remove('tfpulse'));
  top.appendChild(b);
  const sc=el('div');sc.id='tfScrim';sc.onclick=()=>tfOpen(false);document.body.appendChild(sc);
  const sh=el('section');sh.id='tfSheet';sh.setAttribute('role','dialog');sh.setAttribute('aria-modal','true');sh.setAttribute('aria-label','更多');document.body.appendChild(sh);
  const tip=el('div');tip.id='tfTip';tip.setAttribute('role','status');tip.appendChild(el('span','tft',''));
  const go=el('button','','看是哪個');go.type='button';go.onclick=()=>{tip.classList.remove('on');tfOpen(false);tfMonGo()};tip.appendChild(go);document.body.appendChild(tip);
  document.addEventListener('keydown',e=>{if(e.key==='Escape'&&document.body.classList.contains('tfopen')){e.stopPropagation();tfOpen(false)}},true);
  matchMedia('(max-width:899px)').addEventListener('change',()=>{if(!tfOn())tfOpen(false)});
  const ct=$('connText');if(ct)new MutationObserver(()=>{if(document.body.classList.contains('tfopen'))tfDraw()}).observe(ct,{childList:true,characterData:true,subtree:true});
 }}
function tfOpen(on){
  const b=$('tfBtn'),sh=$('tfSheet');if(!b||!sh)return;
  on=!!on&&tfOn();
  const was=document.body.classList.contains('tfopen');
  if(on){
    if(document.activeElement&&document.activeElement!==document.body&&!sh.contains(document.activeElement))document.activeElement.blur();  // 鍵盤開著就先收起
    if($('monP')&&!$('monP').hidden)monClose();
    if($('dtP')&&!$('dtP').hidden&&typeof dtOpen==='function')dtOpen(false);
    if($('stP')&&!$('stP').hidden&&typeof stOpen==='function')stOpen(false);
    tfDraw()}
  document.body.classList.toggle('tfopen',on);b.setAttribute('aria-expanded',String(on));sh.setAttribute('aria-hidden',String(!on));
  if(on&&!was){const f=sh.querySelector('.tfr:not(.ro)');if(f)f.focus({preventScroll:true})}
  if(!on&&was&&sh.contains(document.activeElement))b.focus({preventScroll:true});
  // 12-07：手機返回鍵先收抽屜（跟全螢幕試玩同一招：開時多一筆上一頁，自己收時把那一筆退掉）
  if(on&&!was){try{history.pushState(Object.assign({},history.state||{},{tf:1}),'');TF.len=history.length}catch(e){}}
  if(!on&&was&&!TF.pop&&history.state&&history.state.tf){TF.backing=true;try{history.back()}catch(e){TF.backing=false}}
}
// 退回上一筆後，網址的專案要跟現在的一樣（抽屜開著時換過專案，上一筆記的還是舊的，不能被它拉回去）
function tfKeepHash(){
  if(typeof S!=='object'||!S||!S.p)return;
  const m=/[#&]p=([^&]*)/.exec(location.hash);let w='';try{w=m?decodeURIComponent(m[1]):''}catch(e){}
  if(w!==S.p){try{history.replaceState(history.state,'','#p='+encodeURIComponent(S.p))}catch(e){}if(typeof jpHash==='function')jpHash()}}
addEventListener('popstate',()=>{
  if(TF.backing){TF.backing=false;tfKeepHash();return}   // 自己收抽屜時退的那一筆
  if(!document.body.classList.contains('tfopen'))return;
  if(history.length>TF.len){TF.len=history.length;return}   // 改網址（切專案）也會觸發 popstate，但那是往前多一筆，不是返回：抽屜照開
  TF.pop=true;try{tfOpen(false)}finally{TF.pop=false}tfKeepHash()});
// 12-07：抽屜、手機的任務監控面板開著時，Tab／Shift+Tab 只在裡面轉，不跑到後面的頁面
function tfFocusables(box){
  return [...box.querySelectorAll('a[href],button:not([disabled]),input:not([disabled]):not([type=hidden]),select:not([disabled]),textarea:not([disabled]),[tabindex]:not([tabindex="-1"])')]
    .filter(x=>x.getClientRects().length&&getComputedStyle(x).visibility!=='hidden')}
document.addEventListener('keydown',e=>{
  if(e.key!=='Tab'||e.altKey||e.ctrlKey||e.metaKey||(typeof modalN==='number'&&modalN))return;
  const P=$('monP');
  const box=document.body.classList.contains('tfopen')?$('tfSheet'):(P&&!P.hidden&&isMobile())?P:null;
  if(!box)return;
  const f=tfFocusables(box);if(!f.length){e.preventDefault();return}
  const i=f.indexOf(document.activeElement);
  if(e.shiftKey&&i<=0){e.preventDefault();f[f.length-1].focus()}
  else if(!e.shiftKey&&(i<0||i===f.length-1)){e.preventDefault();f[0].focus()}
},true);
// 手機的任務監控面板是整頁蓋上去的：打開時焦點進面板（關閉鈕），關掉時回到打開它的那顆（頂列收起時是「⋯」）
{const o=monOpen,c=monClose;
 monOpen=function(){o.apply(this,arguments);const P=$('monP');if(!P)return;
   if(isMobile()){P.setAttribute('aria-modal','true');const x=$('monX');if(x&&!P.contains(document.activeElement))x.focus({preventScroll:true})}
   else P.removeAttribute('aria-modal')};
 monClose=function(){const P=$('monP'),had=P&&!P.hidden&&P.contains(document.activeElement);c.apply(this,arguments);
   if(had){const b=$('monBtn'),t=$('tfBtn');const to=b&&b.getClientRects().length?b:(t&&t.getClientRects().length?t:null);if(to)to.focus({preventScroll:true})}}}
// 12-07 總監：離線提醒那一列與提示的「看是哪個」跟頂列鈕同一個去處＝交辦分頁（v48，最上面寫哪幾個主企劃離線）；舊的監控面板留著，只是不再當入口。沒有 v48 時照舊開面板
function tfMonGo(){if(typeof tkGo==='function')tkGo();else monOpen()}
function tfRow(ic,icCls,title,sub,act,tag){
  const r=el(tag||(act?'button':'div'),'tfr'+(act?'':' ro'));if(r.tagName==='BUTTON')r.type='button';
  r.appendChild(el('span','tfic '+icCls,ic));
  const tx=el('span','tftx');tx.appendChild(el('span','',title));if(sub)tx.appendChild(el('small','',sub));r.appendChild(tx);
  if(act)r.addEventListener('click',e=>{tfOpen(false);act(e)});
  return r}
function tfOffList(){
  if(typeof monAll!=='function'||!MON.at)return {names:[],t:{off:0,n:0}};
  const {list,t}=monAll();return {names:list.filter(s=>!s.online).map(s=>s.p.name||s.p.path),t}}
function tfDraw(){
  const sh=$('tfSheet');if(!sh)return;
  const fi=[...sh.querySelectorAll('.tfr,.tfx')].indexOf(document.activeElement);
  sh.textContent='';sh.appendChild(el('div','tfg'));sh.appendChild(el('h2','','更多'));
  // 一、離線提醒（＝原本頂列的任務監控鈕，點了開同一個面板）
  const {names}=tfOffList(),mb=$('monBtn'),mt=mb&&mb.querySelector('.mfull')?mb.querySelector('.mfull').textContent:'';
  const g1=el('div','tfgrp');
  let sub=names.length?names.join('、')+' 主企劃離線':'各專案主企劃都在線';
  if(mb&&!mb.classList.contains('warn')&&!mb.classList.contains('idle')&&!mb.classList.contains('ok')&&mt)sub+='・'+mt;   // ok：頂列鈕只講在不在線（v48），不重複
  else if(mb&&mb.classList.contains('idle')&&mt&&!names.length)sub+='・'+mt;
  const r1=tfRow(names.length?'!':'✓',names.length?'red':'ok','離線提醒',sub,()=>tfMonGo());r1.id='tfMon';
  if(names.length){const k=el('span','tfnum',String(names.length));k.setAttribute('aria-label',names.length+' 個專案離線');r1.appendChild(k)}
  r1.appendChild(el('span','tfch','›'));g1.appendChild(r1);sh.appendChild(g1);
  // 二、便利貼（便利貼模組有開時；沒開時是開發者待辦的「記一筆」，兩個都沒開就沒有這一列）
  if($('stNote')&&typeof stOpen==='function'){const g=el('div','tfgrp'),r=tfRow('✎','org','便利貼','想法、連結、截圖先丟上來',()=>stOpen(true));r.id='tfNote';r.appendChild(el('span','tfch','›'));g.appendChild(r);sh.appendChild(g)}
  else if($('dtNote')){const g=el('div','tfgrp'),r=tfRow('＋','org','記一筆','記一件事進開發者待辦（不用選專案）',()=>dtOpen(true));r.id='tfNote';r.appendChild(el('span','tfch','›'));g.appendChild(r);sh.appendChild(g)}
  // 三、原本「⋯」裡的：使用說明、設定、連線狀態
  const g3=el('div','tfgrp'),h=$('helpLink');
  if(h){const r=tfRow('?','','使用說明','這個中控台怎麼用（新分頁打開）',()=>{},'a');r.id='tfHelp';r.href=h.href;r.target='_blank';r.rel='noopener';r.appendChild(el('span','tfch','›'));g3.appendChild(r)}
  if($('cfg')){const r=tfRow('⚙','','設定','提示音、字體大小、外觀、版面',()=>$('cfg').click());r.id='tfCfg';r.appendChild(el('span','tfch','›'));g3.appendChild(r)}
  if($('conn')){const ok=/(live|poll|ok)/.test($('conn').className)||/已連線|即時/.test(($('connText')||{}).textContent||'');
    const r=tfRow('●',ok?'ok':'red','連線狀態',($('connText')||{}).textContent||'');r.id='tfConn';g3.appendChild(r)}
  if(g3.children.length)sh.appendChild(g3);
  // 四、開新案（開新案模組有開才有；原本在頂列右邊）
  if($('newProj')){const g=el('div','tfgrp'),r=tfRow('＋','blue','開新案','用一句話開新專案：先看會做哪些事，按了才建',()=>$('newProj').click());r.id='tfNew';r.appendChild(el('span','tfch','›'));g.appendChild(r);sh.appendChild(g)}
  const x=el('button','tfx','完成');x.type='button';x.onclick=()=>tfOpen(false);sh.appendChild(x);
  if(fi>=0){const all=[...sh.querySelectorAll('.tfr,.tfx')];if(all[fi])all[fi].focus({preventScroll:true})}
}
function tfPaint(){
  const b=$('tfBtn'),n=$('tfBadge');if(!b||!n)return;
  const {names,t}=tfOffList(),off=names.length;
  n.hidden=!off;n.textContent=off?String(off):'';
  b.setAttribute('aria-label','更多：離線提醒、'+($('stNote')?'便利貼':'記一筆')+'、說明、設定'+(off?'（'+off+' 個專案主企劃離線）':''));
  if(MON.at){
    if(TF.off!==null&&off>TF.off&&tfOn()){
      b.classList.remove('tfpulse');void b.offsetWidth;b.classList.add('tfpulse');
      const tip=$('tfTip');tip.querySelector('.tft').textContent='又有 '+(off-TF.off)+' 個專案離線（共 '+off+' 個）';tip.classList.add('on');
      clearTimeout(TF.tipT);TF.tipT=setTimeout(()=>tip.classList.remove('on'),4000)}
    TF.off=off}
  tfPills();
  if(document.body.classList.contains('tfopen'))tfDraw();
}
// 專案膠囊：名稱包一層好截斷、狀態點照主企劃在不在線
function tfPills(){
  for(const b of document.querySelectorAll('#projs .proj')){
    if(!b.querySelector('.tfn')){const tn=[...b.childNodes].find(x=>x.nodeType===3&&x.textContent.trim());
      if(tn){const s=el('span','tfn',tn.textContent);tn.replaceWith(s);if(!b.title)b.title=s.textContent}}
    const p=PROJECTS.find(x=>x.path===b.dataset.p);let st='none';
    if(p&&!p.readonly&&MON.at&&MON.d[p.path]&&typeof monSum==='function'){const s=monSum(p);if(s)st=!s.online?'off':(s.doing.length+s.blocked.length)?'busy':'ok'}
    if(b.dataset.tfst!==st)b.dataset.tfst=st}}
// 目前專案不在看得到的範圍（含右緣漸淡那一段）時捲過去
function tfShow(){
  const pj=$('projs');if(!pj||!tfOn())return;const a=pj.querySelector('.proj.on');if(!a||pj.scrollWidth<=pj.clientWidth)return;
  const ar=a.getBoundingClientRect(),pr=pj.getBoundingClientRect(),fade=28;
  if(ar.left<pr.left||ar.right>pr.right-fade){const l=ar.left-pr.left+pj.scrollLeft;pj.scrollLeft=Math.max(0,ar.width>=pj.clientWidth-fade?l:l-(pj.clientWidth-fade-ar.width)/2)}}
{const pj=$('projs');if(pj){
  new MutationObserver(()=>requestAnimationFrame(()=>{tfPills();tfShow()})).observe(pj,{childList:true});
  new MutationObserver(()=>requestAnimationFrame(tfShow)).observe(pj,{subtree:true,attributes:true,attributeFilter:['class']});
  addEventListener('resize',()=>requestAnimationFrame(tfShow))}}
const monPaint46=monPaint;
monPaint=function(){monPaint46();try{tfPaint()}catch(e){}};
const badges46=badges;
badges=function(){badges46();try{tfPills()}catch(e){}};
const cfgApply46=cfgApply;
cfgApply=function(){cfgApply46();if(!tfOn())tfOpen(false);requestAnimationFrame(tfShow)};
