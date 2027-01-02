// v39（12-05 總監派）：一鍵定位。
// 1. 網址認得專案＋分頁＋卡片：#p=專案&t=分頁&i=卡片id（只有 #p= 的舊連結照舊）。換分頁、開卡片時網址跟著改，重新整理或貼連結回到同一個位置。
//    分頁用頁面裡的代號：todo（待我處理）、log（紀錄）、docs（規格書）、assets（美術資產）、home（總覽）、play（試玩）…；手機在對話時是 chat。
// 2. 專案卡、專案列：那個專案有待處理就停在「待我處理」，沒有就照舊（總監首頁照舊進總覽）。手機同樣。
const JP={want:null};
function jpParse(h){const q=new URLSearchParams(String(h||'').replace(/^#/,''));return {p:q.get('p')||'',t:q.get('t')||'',i:q.get('i')||''}}
function jpTab(t){if(isMobile())setMode(t);else if(t!=='chat')setTab(t)}
function jpGo(w){
  JP.want=Object.assign({at:Date.now(),t0:Date.now()},w);
  if(w.p&&w.p!==S.p&&PROJECTS.some(p=>p.path===w.p))switchProject(w.p);
  jpTick();
}
function jpTick(){
  const w=JP.want;if(!w)return;
  if(Date.now()-w.at>20000){JP.want=null;return}           // 等不到（專案讀不到、模組清單拿不到）就放棄，不卡住
  if(w.p&&w.p!==S.p)return;
  if(!S.loaded)return;
  if(w.i){JP.want=null;const go=ok=>{if(ok)openItem(w.i);else{toast('找不到這張卡（可能已撤回），先開待我處理');jpTab('todo')}};   // 12-14：新格式只先拿近的卡，手上沒有時 itemEnsure 向伺服器要這一張（v54_lite.js）
    if(byId(w.i))go(true);else if(typeof itemEnsure==='function')itemEnsure(w.i).then(go);else go(false);return}
  if(w.pend){JP.want=null;if(entries().length)jpTab('todo');return}
  if(w.t){
    // 12-05 總監：分頁代號可以不帶 mod_（t=keys＝金鑰分頁）；不認得的代號（模組清單到了還是沒有；清單拿不到最多等 4 秒）就退回預設：有待處理停待我處理，否則留在原本的分頁，網址改回實際分頁
    if(w.t==='data')w.t='docs';   // 12-25 以前的網址把規格書、美術資產都寫成 data
    const has=k=>k==='chat'||!!document.querySelector('.tab[data-tab="'+k+'"]');
    if(!has(w.t)&&has('mod_'+w.t))w.t='mod_'+w.t;
    if(!has(w.t)){if(!MD.list.length&&Date.now()-(w.t0||0)<4000)return;   // 模組清單還沒到才等
      JP.want=null;toast('網址裡的分頁「'+w.t+'」不認得，'+(entries().length?'先開待我處理':'留在原本的分頁'));
      if(entries().length)jpTab('todo');else jpHash();return}
    JP.want=null;const b=document.querySelector('.tab[data-tab="'+w.t+'"]');
    if(w.t.startsWith('mod_')&&b&&b.hidden)toast('這個專案沒有開「'+b.textContent+'」分頁，先開待我處理');
    jpTab(w.t);return}
  JP.want=null;
}
setInterval(()=>{if(JP.want)jpTick()},200);
function jpProj(path){   // 專案卡、專案列：有待處理就停在待我處理
  if(path===S.p)return;const p=PROJECTS.find(x=>x.path===path);if(!p)return;
  if(p.home){switchProject(path);return}
  jpGo({p:path,pend:true});
}
// ---- 網址跟著位置走（只用 replaceState，不多一筆上一頁） ----
let jpT=0;
function jpHash(){clearTimeout(jpT);jpT=setTimeout(()=>{
  if(JP.want||!S||!S.p)return;
  const m=$('app').dataset.m,t=(isMobile()&&m==='chat')?'chat':(viewNow()||'');let i='';   // 12-25：規格書、美術資產共用 data 面板，網址要寫各自的代號，重新整理才回得來
  if(t==='todo'&&S.sel&&String(S.sel).startsWith('i:')&&(!isMobile()||S.mOpen))i=S.sel.slice(2);
  if(t==='log'&&S.logMode==='done'&&S.doneOpen&&String(S.doneSel||'').startsWith('i:'))i=S.doneSel.slice(2);
  const h='#p='+encodeURIComponent(S.p)+(t?'&t='+encodeURIComponent(t):'')+(i?'&i='+encodeURIComponent(i):'');
  if(location.hash!==h)history.replaceState(history.state,'',h);
},0)}
{const a=setTab;setTab=function(t,k){a(t,k);jpHash()}}
{const a=setMode;setMode=function(m){a(m);jpHash()}}
{const a=renderTodo;renderTodo=function(){a.apply(this,arguments);jpHash()}}
{const a=renderLog;renderLog=function(){a.apply(this,arguments);jpHash()}}
{const a=switchProject;switchProject=function(p){a(p);jpHash()}}
// 開頁時：網址帶了分頁或卡片，等專案讀好就定位（boot 在這段之後才跑）
{const w=jpParse(location.hash);if(w.t||w.i)JP.want=Object.assign({at:Date.now()+5000,t0:Date.now()+5000},w)}   // 開頁要先讀專案清單，多給 5 秒
addEventListener('hashchange',()=>{const w=jpParse(location.hash);if(w.t||w.i)jpGo(w)});
// ---- 專案列（含手機的下拉）：攔在按鈕之前 ----
{const w=setInterval(()=>{if(!PROJECTS.length)return;clearInterval(w);
  const bar=$('projs');if(bar)bar.addEventListener('click',e=>{const b=e.target.closest('.proj');if(!b||!b.dataset.p||!bar.contains(b))return;e.stopPropagation();jpProj(b.dataset.p)},true);
  const sel=$('projSel');if(sel)sel.onchange=()=>jpProj(sel.value);
},300)}

