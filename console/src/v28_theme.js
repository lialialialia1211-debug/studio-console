// ======================= v28（12-04）：外觀三選一（本人 19:17：先備份，原本的原封不動） =======================
// 設定裡選「原本的／深色／淺色／跟隨系統」，記在這台裝置（CFG.theme，預設 orig）。
// 選「原本的」時根節點不掛任何屬性，v28_theme.css 一條都不生效，畫面跟以前完全一樣。
// 新外觀一頁一頁換：還沒換好的頁面列不在 THEME_PAGES 裡，切到那些頁時先維持原本的樣子。
const THEME_PAGES=['home','todo','chat','docs','assets','data','out','aiwin','backup','log','play'];
const THEME_MQ=window.matchMedia?matchMedia('(prefers-color-scheme: dark)'):null;
function themeWant(){const t=CFG.theme||'orig';return t==='auto'?(THEME_MQ&&!THEME_MQ.matches?'light':'dark'):(t==='dark'||t==='light'?t:'orig')}
function themeApply(){
  const r=document.documentElement,t=themeWant(),app=$('app'),chat=isMobile()&&app&&app.dataset.m==='chat';
  const on=t!=='orig'&&(chat?THEME_PAGES.includes('chat'):themePageOK(S.tab));  // 手機的「對話」是整頁，算一頁
  if(on){if(r.dataset.theme!==t){r.dataset.theme=t;r.style.colorScheme=t}}
  else if(r.dataset.theme){delete r.dataset.theme;r.style.removeProperty('color-scheme')}
  themeFrames(on?t:'orig');
}
// 內嵌頁（四個模組 /__mods/<名>/page.html、AI 視窗的 /__jobs/page）：頁面自己宣告 <meta name="console-theme" content="1"> 才算支援，
// 外層就在它的 <html> 掛同一個 data-theme（同網域直接設），另外 postMessage {type:'console-theme',theme} 給它；
// 還沒支援的內嵌頁所在分頁維持原本的外觀，不會外淺內深。
const THEME_FRAMES='iframe.v27mod,iframe.v26work';
function themeFrameReady(f){try{return !!(f.contentDocument&&f.contentDocument.querySelector('meta[name="console-theme"]'))}catch(e){return false}}
function themePageOK(tab){
  tab=String(tab||'');const p=$('pane-'+tab),f=p&&p.querySelector(THEME_FRAMES);
  if(f)return themeFrameReady(f);
  return THEME_PAGES.includes(tab);
}
function themeFrames(t){
  for(const f of document.querySelectorAll(THEME_FRAMES)){
    if(themeFrameReady(f)){const r=f.contentDocument.documentElement;if(t==='orig')delete r.dataset.theme;else r.dataset.theme=t}
    try{f.contentWindow.postMessage({type:'console-theme',theme:t},location.origin)}catch(e){}
  }
}
document.addEventListener('load',e=>{const f=e.target;if(f&&f.matches&&f.matches(THEME_FRAMES))themeApply()},true);
if(THEME_MQ){const f=()=>{if(CFG.theme==='auto')themeApply()};THEME_MQ.addEventListener?THEME_MQ.addEventListener('change',f):THEME_MQ.addListener(f)}
const cfgApply28=cfgApply;
cfgApply=function(){cfgApply28();themeApply()};
const setTab28=setTab;
setTab=function(t,k){setTab28(t,k);themeApply()};
const setMode28=setMode;
setMode=function(m){setMode28(m);themeApply()};
addEventListener('resize',()=>themeApply());

// 設定視窗：在「字體大小」那一列後面加「外觀」（原有的列一條不動）
const openSettings28=openSettings;
openSettings=function(){
  openSettings28();
  const fs=[...document.querySelectorAll('.srow')].find(r=>r.firstChild&&r.firstChild.textContent==='字體大小');if(!fs)return;
  const r=el('div','srow');r.appendChild(el('span','','外觀'));
  const s=el('span','seg'),cur=CFG.theme||'orig';
  for(const [v,t] of [['orig','原本的'],['dark','深色'],['light','淺色'],['auto','跟隨系統']]){
    const b=el('button',v===cur?'on':'',t);b.type='button';
    b.onclick=()=>{CFG.theme=v;cfgSave();s.querySelectorAll('button').forEach(x=>x.classList.toggle('on',x===b))};s.appendChild(b)}
  r.appendChild(s);fs.after(r);
  const n=el('div','v28note','深色、淺色套用到中控台各頁與已支援的模組頁；還沒支援的頁面維持原本的樣子。');r.after(n);
};
{const g=$('cfg');if(g)g.onclick=openSettings}

// 12-05（總監）：「從第一件開始」要直接打開那一件，不是只切到專案的待我處理。
// 換專案後資料是非同步載入的：先記下「要開第一件」，等那個專案的資料載好、待我處理畫出來那一刻選第一件（清單最上面那件）。
// 載好了卻一件都沒有（剛好已經處理掉），就照原本顯示「目前沒有要你處理的事」，不留著等。
const V28F={want:''};
function v28OpenFirst(path){V28F.want=path;if(path!==S.p)switchProject(path);if(isMobile())setMode('todo');else setTab('todo');if(S.loaded&&S.p===path)renderTodo()}
const renderTodo28=renderTodo;
renderTodo=function(){if(V28F.want&&V28F.want===S.p&&S.loaded){const es=entries();V28F.want='';if(es.length){S.sel=es[0].key;S.mOpen=true}}renderTodo28()};
// 總覽最上面的摘要（只有新外觀看得到；原本的外觀用 CSS 藏起來，不佔位置）
const ZH='零一二三四五六七八九十';
const zhN=n=>n<=10?ZH[n]:String(n);
const homeRender28=homeRender;
homeRender=function(){
  homeRender28();
  const root=document.querySelector('#pane-home .v8home'),d=HOME.d;if(!root||!d)return;
  const items=(d.projects&&d.projects.items)||[],wait=items.filter(p=>p.waiting>0),tot=wait.reduce((a,p)=>a+p.waiting,0);
  const h=el('section','v28hero');
  const pok=!!(d.projects&&d.projects.ok);   // 12-05 盤點第 3 件：讀不到就說讀不到，不說「沒有事情等你」
  h.appendChild(el('h1','',!pok?'等你的件數讀不到。':tot?(tot<=10?zhN(tot)+'件事':tot+' 件事')+'，等你決定。':'沒有事情等你。'));
  h.appendChild(el('p','',!pok?'首頁的專案資料這一輪沒算出來（'+lastTxt(d.projects)+'），先到各專案的待我處理看。':tot?'分在 '+wait.length+' 個專案：'+wait.map(p=>(p.name||p.key)+' '+p.waiting).join('、'):'有新東西會列在下面。'));
  if(tot){
    const a=el('div','act'),b=el('button','v28btn','從第一件開始');b.type='button';
    b.onclick=()=>{const p=wait[0],t=PROJECTS.find(x=>x.path===p.console);if(t)v28OpenFirst(t.path)};
    const all=el('button','v28lnk','看全部專案 ›');all.type='button';
    all.onclick=()=>{const c=root.querySelector('.v8pcard');if(c)c.scrollIntoView({behavior:'smooth',block:'start'})};
    a.appendChild(b);a.appendChild(all);h.appendChild(a)}
  const head=root.querySelector('.v8hhead');(head||root.firstChild).after(h);
};
