// ======================= v31（12-04 23:3x 總監派）：模組頁可宣告「用滿高度」（第一個用的是特效試驗場 mods\fx） =======================
// 模組的 page.html 放 <meta name="console-fill" content="1"> → 這個分頁的內容撐滿可視高度（電腦滿版）；
// 手機上頂端多一條 36 高的細列：平常放標題與「放到最大」，放到最大時放「還原」與標題（跟互動文件 v29 同一套）。
// 沒宣告的模組頁一切照舊。
// content="max"（特效試驗場；總監 12-05 00:0x，主企劃 8001 實開滑桿被切）：手機一進分頁就放到最大；按「還原」後，這次開著頁面期間不再自動放大。
function v31auto(p){if(p.dataset.v31auto&&!p.v31no&&isMobile()&&p.classList.contains('on'))v31full(p,true)}
function v31full(p,on){p.classList.toggle('v31max',on);const b=p.querySelector(':scope>.v31bar');
  if(b){b.querySelector('.v31go').hidden=on;b.querySelector('.v29rest').hidden=!on}dispatchEvent(new Event('resize'))}
function v31fit(f){
  let d=null;try{d=f.contentDocument}catch(e){}
  const p=f.closest('.pane');if(!p||!d)return;
  const mt=d.querySelector('meta[name="console-fill"]'),on=!!mt;
  p.dataset.v31auto=on&&mt.content==='max'?'1':'';
  p.classList.toggle('v31fill',on);
  if(!on){v31full(p,false);const b=p.querySelector(':scope>.v31bar');if(b)b.remove();return}
  if(p.querySelector(':scope>.v31bar'))return;
  const bar=el('div','v31bar');
  const rs=el('button','btn v29rest','還原');rs.type='button';rs.hidden=true;rs.onclick=()=>{p.v31no=true;v31full(p,false)};
  const go=el('button','v29max v31go','放到最大');go.type='button';go.onclick=()=>v31full(p,true);
  bar.appendChild(rs);bar.appendChild(el('span','t',f.title||''));bar.appendChild(go);
  p.insertBefore(bar,f);v31full(p,p.classList.contains('v31max'));v31auto(p);
}
// 模組頁載完才看得到它有沒有宣告（load 不會往上傳，用 capture 接）；換專案時 v27 會換掉 iframe，細列跟著重建
document.addEventListener('load',function(e){const t=e.target;if(t&&t.tagName==='IFRAME'&&t.classList.contains('v27mod'))v31fit(t)},true);
const setTab31=setTab;
// 離開分頁就收起放到最大（不然蓋住別的分頁）
setTab=function(t,k){document.querySelectorAll('.pane.v31max').forEach(p=>{if(p.id!=='pane-'+t)v31full(p,false)});setTab31(t,k);
  const p=document.getElementById('pane-'+S.tab);if(p&&p.classList.contains('v31fill'))v31auto(p)};
