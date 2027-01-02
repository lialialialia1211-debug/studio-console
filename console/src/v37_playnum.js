// ======================= v37（12-05 本人選定「試玩和數值合在一起」）：試玩旁邊直接改數值 =======================
// 這個專案有數值表（/__mods/numbers/api/tables 讀得到）才出現；沒有的專案畫面一點都不變。
// 電腦：試玩右側一欄（可收起，記在這台）；手機：遊戲下方一塊（可收起）。內容是數值頁的精簡模式（page.html?compact=1）：
// 選表、改格子（改過的標「舊→新」）、按「套用到試玩」→ 本機常駐的套用程式跑完、回寫版本號 → 精簡頁通知這裡 →
// 人還在試玩分頁就重新載入成新版；不在就等回到試玩分頁時再換（v35 的卸載規則：不在眼前不載入）。左上角顯示目前試玩的版本號。
const V37={on:{},reload:false};
function v37Fold(){try{return localStorage.getItem('console:v37fold')==='1'}catch(e){return false}}
async function v37Check(p){
  if(!p)return false;if(p in V37.on)return V37.on[p];V37.on[p]=false;
  // 12-06 後續小項五：先問這個專案有沒有開數值模組（/__mods/list?project= 只列開給它的），沒開就不去探 api（不再出 404 紅字）
  try{const l=await (await fetch('/__mods/list?project='+encodeURIComponent(p),{cache:'no-store'})).json();if(!Array.isArray(l)||!l.some(m=>m&&m.name==='numbers'))return false}catch(e){return false}
  try{const r=await fetch('/__mods/numbers/api/tables?project='+encodeURIComponent(p),{cache:'no-store'});V37.on[p]=r.ok&&(await r.json().catch(()=>({}))).configured!==false}catch(e){}  // 12-05：沒設定回 200 加 configured=false
  return V37.on[p]}
function v37Theme(f){try{const r=f.contentDocument&&f.contentDocument.documentElement,t=document.documentElement.dataset.theme;if(!r)return;if(t)r.dataset.theme=t;else delete r.dataset.theme}catch(e){}}
function v37Ensure(){
  const box=$('v8frame');if(!box)return;
  const on=!!V37.on[S.p],row=box.parentElement&&box.parentElement.classList.contains('v37row')?box.parentElement:null;
  if(!on){if(row){row.before(box);row.remove()}return}
  let r=row;
  if(!r){r=el('div','v37row');box.before(r);r.appendChild(box);
    const ver=el('span','v37ver');r.appendChild(ver);
    const p=el('aside','v37p');p.setAttribute('aria-label','數值');
    const h=el('button','v37h');h.type='button';h.onclick=()=>{const f=!p.classList.contains('fold');p.classList.toggle('fold',f);try{localStorage.setItem('console:v37fold',f?'1':'0')}catch(e){}v37Head(p)};
    p.appendChild(h);r.appendChild(p);p.classList.toggle('fold',v37Fold());v37Head(p)}
  const p=r.querySelector('.v37p');
  r.querySelector('.v37ver').textContent=PLAY.cur&&PLAY.cur.commit?'試玩 '+PLAY.cur.commit:'';
  if(!p.querySelector('iframe')&&playSeen()){
    const f=el('iframe','v37f');f.title='數值';f.src='/__mods/numbers/page.html?project='+encodeURIComponent(S.p)+'&cp='+encodeURIComponent(S.p)+'&compact=1';
    f.addEventListener('load',()=>v37Theme(f));p.appendChild(f)}}
function v37Head(p){const f=p.classList.contains('fold'),m=isMobile();
  p.querySelector('.v37h').textContent=m?(f?'數值 ▴ 點開':'數值 ▾ 收起'):(f?'‹ 數值':'數值　收起 ›')}
async function v37Reload(){
  if(!playSeen()){V37.reload=true;return}
  // 跟「換成新版」同一套：清掉舊的版本資訊（含每分鐘檢查留下的「有新版」提示）再讀一次；版本換了才重載遊戲
  V37.reload=false;const before=PLAY.cur&&PLAY.cur.commit;
  PLAY.newer=null;PLAY.cur=null;PLAY.latest=null;PLAY.list=null;await playLoad();
  if(!PLAY.cur||PLAY.cur.commit!==before)playFrame(true);
  v37Ensure()}
addEventListener('message',e=>{
  if(e.origin!==location.origin||!e.data||e.data.type!=='numbers-applied'||e.data.project!==S.p)return;
  const f=document.querySelector('.v37p iframe');if(!f||e.source!==f.contentWindow)return;
  v37Reload()});
new MutationObserver(()=>{const f=document.querySelector('.v37p iframe');if(f)v37Theme(f)}).observe(document.documentElement,{attributes:true,attributeFilter:['data-theme']});
const playDraw37=playDraw;
playDraw=function(listOnly){
  playDraw37(listOnly);
  const p=S.p;
  if(p in V37.on)v37Ensure();else v37Check(p).then(()=>{if(S.p===p)v37Ensure()})};
const playSync37=playSync;
playSync=function(){
  playSync37();
  if(!V37.on[S.p]||!playSeen())return;
  if(V37.reload)v37Reload();else v37Ensure()};
// 卸掉時精簡頁也一起卸掉，期間套用好的通知收不到：記一下，回到眼前時重讀一次版本，換了就載新版
const playUnload37=playUnload;
playUnload=function(){
  const p=$('pane-play');if(p&&p.querySelector('iframe'))V37.reload=true;
  playUnload37()};
addEventListener('resize',()=>{const p=document.querySelector('.v37p');if(p)v37Head(p)});
