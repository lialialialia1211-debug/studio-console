// ======================= v27（12-04 總監派）：中控台模組的分頁（掛法見 console\mods\README.md） =======================
// 開頁時問一次 /__mods/list；清單是空的或拿不到就什麼都不做（enabled.json 空著時畫面與行為不變）。
// 每個模組一個分頁（data-tab="mod_<名>"），內容是內嵌的 /__mods/<名>/page.html?project=<專案>；mod.json 的 projects 決定哪些專案看得到。
const MD={list:[],proj:{}};
const mdOn=m=>m.projects.indexOf('*')>=0||m.projects.indexOf(S.p)>=0;
function mdPaintTabs(){for(const m of MD.list){const b=document.querySelector('.tab[data-tab="mod_'+m.name+'"]');if(b)b.hidden=!mdOn(m)}}
function mdShow(t){const m=MD.list.find(x=>'mod_'+x.name===t),p=$('pane-'+t);if(!m||!p||MD.proj[t]===S.p)return;MD.proj[t]=S.p;
  const f=document.createElement('iframe');f.className='v27mod';f.title=m.title;
  f.src='/__mods/'+encodeURIComponent(m.name)+'/page.html?project='+encodeURIComponent(S.p);p.replaceChildren(f)}
const setTab27=setTab;
setTab=function(t,k){if(String(t).startsWith('mod_')){const m=MD.list.find(x=>'mod_'+x.name===t);if(!m||!mdOn(m))t='todo'}
  setTab27(t,k);if(String(S.tab).startsWith('mod_'))mdShow(S.tab)};
const switch27=switchProject;
switchProject=function(path){switch27(path);MD.proj={};mdPaintTabs();if(String(S.tab).startsWith('mod_'))setTab(S.tab)};
(async()=>{try{const r=await fetch('/__mods/list',{cache:'no-store'});if(!r.ok)return;const l=await r.json();if(!Array.isArray(l)||!l.length)return;
  MD.list=l;const tabs=$('tabs'),stage=document.querySelector('.stage');if(!tabs||!stage)return;
  const a=tabs.querySelector('[data-tab="backup"]')||tabs.querySelector('[data-tab="log"]');
  for(const m of l){const id='mod_'+m.name;PANES.push(id);
    const b=el('button','tab',m.tab);b.dataset.tab=id;b.setAttribute('role','tab');b.hidden=true;b.onclick=()=>setTab(id);if(a)a.before(b);else tabs.appendChild(b);
    const p=el('div','pane flush');p.id='pane-'+id;stage.appendChild(p)}
  mdPaintTabs()}catch(e){}})();
