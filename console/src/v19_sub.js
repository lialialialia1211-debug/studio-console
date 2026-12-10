
// ======================= v19（12-04 工作單 09）：掛在別的專案底下的子對話（第一個：總監底下的「成長與商業」） =======================
// projects.json 裡有 parent 的專案＝子對話：最上面的專案列不顯示；在 parent 那一頁的對話欄頂端有一顆鈕切過去，子對話那邊有「← 回 parent」。
// 收發完全沿用一般專案那一套（/__console/<path>/…、console_watch、console_say），資料在 <parent>/<子資料夾>/控制台/data。
const subOf=p=>PROJECTS.filter(x=>x.parent===p);
function subPaint(){
  for(const q of PROJECTS.filter(x=>x.parent)){
    document.querySelectorAll('.proj[data-p="'+q.path+'"]').forEach(b=>b.hidden=true);
    document.querySelectorAll('#projSel option[value="'+q.path+'"]').forEach(o=>o.hidden=true);
  }
  if(PROJ&&PROJ.parent)document.querySelectorAll('.proj[data-p="'+PROJ.parent+'"]').forEach(b=>b.classList.add('on'));
  let bar=$('v19sub');const w=$('v8who');if(!w)return;
  if(!bar){bar=el('div','v19sub');bar.id='v19sub';w.appendChild(bar)}
  bar.textContent='';
  if(PROJ&&PROJ.parent){const pp=PROJECTS.find(x=>x.path===PROJ.parent);const b=el('button','mini','← 回'+((pp&&pp.name)||PROJ.parent));b.type='button';b.onclick=()=>switchProject(PROJ.parent);bar.appendChild(b)}
  else for(const q of subOf(S.p)){const n=(U[q.path]||{}).new||0;const b=el('button','mini v19go',q.name||q.path);b.type='button';b.title='切到「'+(q.name||q.path)+'」的對話';
    if(n)b.appendChild(el('span','n',String(n)));b.onclick=()=>switchProject(q.path);bar.appendChild(b)}
  bar.hidden=!bar.firstChild;
}
const v8Paint19=v8Paint;
v8Paint=function(){v8Paint19();if(PROJ&&PROJ.parent&&$('v8nm')){$('v8nm').textContent=PROJ.lead||PROJ.name||S.p;$('v8av').textContent=(PROJ.name||'子').slice(0,1)}subPaint()};
const switch19=switchProject;
switchProject=function(path){switch19(path);subPaint()};
setInterval(()=>{if(PROJECTS.length)subPaint()},5000);
{const t=setInterval(()=>{if(PROJECTS.length&&S.p){clearInterval(t);subPaint()}},300);}
