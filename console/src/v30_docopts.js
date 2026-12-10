// ======================= v30（12-04）：文件卡自帶選項（本人 19:42：同一件事不要拆兩張卡） =======================
// console_show.py --doc … --options 甲 乙 丙：項目帶 options。文件下方的「通過／要改／只送留言」換成這些選項，留言欄照舊；
// 按一個選項＝送出（伺服器 reply action=choose）。沒有 options 的文件卡一切照舊。
const buildDoc30=buildDoc;
buildDoc=function(host,it,back){
  const r=buildDoc30(host,it,back);
  const opts=Array.isArray(it.options)?it.options:[];
  const foot=opts.length?host.querySelector(':scope>.docwrap>.docfoot'):null;
  if(!foot)return r;
  const note=foot.querySelector('input');
  [...foot.querySelectorAll('.btn')].filter(b=>!b.classList.contains('v29rest')).forEach(b=>b.remove());
  opts.forEach((o,i)=>{
    const b=el('button','btn v30opt',o);b.type='button';
    b.onclick=async()=>{const r2=await post('reply',{item:it.id,action:'choose',option:i,note:note?note.value.trim():''});
      if(r2)toast('已回覆：選「'+o+'」，這一項移到「紀錄」的已處理',true)};
    foot.appendChild(b)});
  return r;
};
const isOptDoc30=it=>it&&it.type==='doc'&&Array.isArray(it.options)&&it.options.length>0;
// 已處理的紀錄：顯示選了哪一個（原本文件卡只會寫通過／要改／看完了）
const ansText30=ansText;
ansText=function(it,h){return isOptDoc30(it)?'選了：'+(h.choice_text||'（沒選）')+'　留言：'+(h.comment||'（無）'):ansText30(it,h)};
const roItem30=roItem;
roItem=function(w,it,noHead){
  roItem30(w,it,noHead);
  if(!isOptDoc30(it))return;
  const v=w.querySelector('.verdict');if(!v)return;
  if(it.status==='answered'&&it.choice_text){v.textContent='選了：'+it.choice_text;v.className='verdict ok'}
  else if(it.status!=='answered')v.textContent='還沒回覆（選項：'+it.options.join('／')+'）';
};
