// v44（12-06）：頂列「＋ 開新案」（個人版 C1，本人 12-06 12:56 通過示意）。
// 有掛「開新案」模組（/__mods/list 有 newproj）才出現；按了切到模組開放的那個專案頁（本機設定 mods.newproj.projects 寫總監；
// 沒限定就留在目前的專案）並打開「開新案」分頁。按鈕本身不建任何東西，建東西要在分頁裡看過預覽、按「照這樣做」。
(async()=>{try{const r=await fetch('/__mods/list',{cache:'no-store'});if(!r.ok)return;const l=await r.json();
  const m=Array.isArray(l)&&l.find(x=>x&&x.name==='newproj');if(!m)return;
  const a=$('allAssets'),top=document.querySelector('header.top');if(!top)return;
  const b=el('button','mini','＋ 開新案');b.id='newProj';b.title='用一句話開新專案：先看會做哪些事，按了才建';
  b.onclick=()=>{const want=(m.projects||[]).find(p=>p!=='*')||S.p;
    if(want&&want!==S.p&&PROJECTS.some(p=>p.path===want))switchProject(want);
    setTimeout(()=>{if(typeof isMobile==='function'&&isMobile())setMode('mod_newproj');else setTab('mod_newproj')},0)};
  if(a)a.after(b);else top.appendChild(b)}catch(e){}})();
