// ======================= v27（12-04 總監派）：中控台模組的分頁（掛法見 console\mods\README.md） =======================
// 開頁時問一次 /__mods/list；清單是空的或拿不到就什麼都不做（enabled.json 空著時畫面與行為不變）。
// 每個模組一個分頁（data-tab="mod_<名>"），內容是內嵌的 /__mods/<名>/page.html?project=<專案>；mod.json 的 projects 決定哪些專案看得到。
// 12-25：聲音、程式、開新案、產圖不再有分頁；內容日曆放在每日工作裡（v13_out.js）。這裡只是不畫，資料與給 AI 用的介面照舊
const MD_OFF=['audio','code','newproj','calendar','gen'];   // gen：圈一下搬到選圖卡、審圖卡（v62）
const MD={list:[],off:[]};
const mdOn=m=>m.projects.indexOf('*')>=0||m.projects.indexOf(S.p)>=0;
function mdPaintTabs(){for(const m of MD.list){const b=document.querySelector('.tab[data-tab="mod_'+m.name+'"]');if(b)b.hidden=!mdOn(m)}}
// 12-26：每個專案各留一頁，換專案只是藏起來，切回來馬上看得到；一共最多留 12 頁，最久沒看的先丟
function mdShow(t){const m=MD.list.find(x=>'mod_'+x.name===t),p=$('pane-'+t);if(!m||!p)return;
  const all=[...p.querySelectorAll(':scope>iframe.v27mod')],now=all.find(x=>!x.hidden);let f=all.find(x=>x.dataset.p===S.p);
  for(const x of all)x.hidden=x!==f;
  if(f){f._used=Date.now();if(now!==f)mdFresh(f,m.name);return}
  f=document.createElement('iframe');f.className='v27mod';f.title=m.title;f.dataset.p=S.p;f._used=Date.now();
  f.src='/__mods/'+encodeURIComponent(m.name)+'/page.html?project='+encodeURIComponent(S.p)+'&cp='+encodeURIComponent(S.p);p.appendChild(f);
  const old=[...document.querySelectorAll('iframe.v27mod[data-p]')].sort((a,b)=>a._used-b._used);while(old.length>12)old.shift().remove()}
// 切回來的那一頁在背景重讀：叫頁面自己的 load()，它拿到資料才重畫。打了字還沒存的不動
function mdFresh(f,name){let w,d;try{w=f.contentWindow;d=f.contentDocument}catch(e){return}
  if(!d||d.readyState!=='complete'||typeof w.load!=='function'||(name==='numbers'&&!d.querySelector('table')))return;
  if([...d.querySelectorAll('textarea,input:not([type=checkbox]):not([type=radio]):not([type=file])')].some(x=>x.value!==x.defaultValue))return;
  const e=d.scrollingElement||d.documentElement,at=e.scrollTop;
  try{Promise.resolve(w.load(name==='numbers'?true:undefined)).then(()=>{if(at&&Math.abs(e.scrollTop-at)>1)e.scrollTop=at}).catch(()=>{})}catch(x){}}
const setTab27=setTab;
setTab=function(t,k){if(String(t).startsWith('mod_')){const m=MD.list.find(x=>'mod_'+x.name===t);if(!m||!mdOn(m))t='todo'}
  setTab27(t,k);if(String(S.tab).startsWith('mod_'))mdShow(S.tab)};
const switch27=switchProject;
switchProject=function(path){switch27(path);mdPaintTabs();if(String(S.tab).startsWith('mod_'))setTab(S.tab)};
(async()=>{try{const r=await fetch('/__mods/list',{cache:'no-store'});if(!r.ok)return;const l=await r.json();if(!Array.isArray(l)||!l.length)return;
  MD.off=l.filter(m=>MD_OFF.includes(m.name));MD.list=l.filter(m=>!MD_OFF.includes(m.name));const tabs=$('tabs'),stage=document.querySelector('.stage');if(!tabs||!stage)return;
  const a=tabs.querySelector('[data-tab="backup"]')||tabs.querySelector('[data-tab="log"]');
  for(const m of MD.list){const id='mod_'+m.name;PANES.push(id);
    const b=el('button','tab',m.tab);b.dataset.tab=id;b.setAttribute('role','tab');b.hidden=true;b.onclick=()=>setTab(id);if(a)a.before(b);else tabs.appendChild(b);
    const p=el('div','pane flush');p.id='pane-'+id;stage.appendChild(p)}
  mdPaintTabs();if(S.tab==='out')outView()}catch(e){}})();
