// ======================= v34（12-05 本人 00:52 同意）：開發者待辦——每一頁頂端「＋記一筆」 =======================
// 開發者待辦模組（mods\devtodo）啟用時才出現；沒啟用時畫面不變。記在模組開給的那個專案（通常是總監）的 tasks.json，
// 狀態「未交辦」，不選專案；交辦與清單在那個專案的「開發者待辦」分頁。手機上照 v15 的規矩，打字與「說」用最下面那條輸入列。
const DT={proj:'',busy:false};
function dtPanel(){
  let P=$('dtP');if(P)return P;
  P=el('div','dtp');P.id='dtP';P.hidden=true;P.setAttribute('role','dialog');P.setAttribute('aria-label','記一筆到開發者待辦');
  P.appendChild(el('div','dth','記一件事（不用選專案，之後在「開發者待辦」交辦）'));
  const row=el('div','dtr'),inp=el('input');inp.id='dtIn';inp.maxLength=300;inp.setAttribute('aria-label','記一件事');inp.placeholder='記一件事，按 Enter 就存';inp.setAttribute('enterkeyhint','done');
  const save=el('button','btn primary dts','存');save.type='button';save.onclick=()=>dtSave();
  inp.addEventListener('keydown',e=>{if(e.key==='Enter'&&!e.isComposing){e.preventDefault();dtSave()}else if(e.key==='Escape')dtOpen(false)});
  row.appendChild(inp);row.appendChild(save);P.appendChild(row);
  const m=el('div','dtm');m.id='dtMsg';m.setAttribute('aria-live','polite');P.appendChild(m);
  document.body.appendChild(P);if(typeof micFor==='function')micFor(inp);
  return P}
function dtOpen(on){
  const P=dtPanel(),b=$('dtNote');P.hidden=!on;if(b)b.setAttribute('aria-expanded',String(!!on));
  if(!on)return;const top=document.querySelector('.top');P.style.top=((top?top.getBoundingClientRect().bottom:48)+6)+'px';
  $('dtMsg').textContent='';const inp=$('dtIn');
  if(window.matchMedia('(max-width:899px)').matches)inp.dispatchEvent(new FocusEvent('focusin',{bubbles:true}));else inp.focus()}
async function dtSave(){
  const inp=$('dtIn'),m=$('dtMsg'),t=inp.value.trim();if(!t){m.textContent='內容是空的';return}
  if(DT.busy)return;DT.busy=true;m.textContent='存檔中…';
  try{const r=await fetch('/__mods/devtodo/api/note?project='+encodeURIComponent(DT.proj||S.p),{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({text:t})});
    const j=await r.json().catch(()=>({}));
    if(!r.ok){m.textContent='沒存到：'+(j.error||r.status);return}
    inp.value='';inp.dispatchEvent(new Event('input',{bubbles:true}));dtOpen(false);toast('已記進開發者待辦（未交辦）',true);
    if(typeof MD==='object'&&MD.proj){delete MD.proj['mod_devtodo'];if(S.tab==='mod_devtodo'&&typeof mdShow==='function')mdShow(S.tab)}
  }catch(e){m.textContent='沒存到：連不上伺服器，請再按一次'}finally{DT.busy=false}}
(async()=>{try{const r=await fetch('/__mods/list',{cache:'no-store'});if(!r.ok)return;const l=await r.json();
  const m=Array.isArray(l)&&l.find(x=>x&&x.name==='devtodo');if(!m)return;
  DT.proj=(m.projects||[]).find(x=>x!=='*')||'';
  const b=el('button','mini dtnote','＋記一筆');b.id='dtNote';b.type='button';b.title='記一件事進開發者待辦（不用選專案）';b.setAttribute('aria-haspopup','dialog');b.setAttribute('aria-expanded','false');
  b.onclick=e=>{e.stopPropagation();dtOpen(dtPanel().hidden)};
  const mon=$('monBtn');if(mon)mon.after(b);else{const t=document.querySelector('.top');if(t)t.appendChild(b)}
  document.addEventListener('pointerdown',e=>{const P=$('dtP');if(P&&!P.hidden&&!e.target.closest('#dtP,#dtNote,#dock15'))dtOpen(false)});
}catch(e){}})();
