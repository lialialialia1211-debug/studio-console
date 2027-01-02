// v38（12-05 喚醒，本人 13:26 問、總監派）：監看斷了也送得到。
// 中控台伺服器裡的 console_deliver.py 會把「25 秒沒被讀、監看又斷了」的本人訊息直接送進那一格（開著用本機傳話，關了用續接一輪），
// 結果寫在 <專案>/控制台/data/deliver.json（鍵＝chat.jsonl 那一行結尾的位元組位置，跟對話欄每則的 m._o 同一個數）。
// 這裡做三件事：每則訊息下面寫實際送到沒有、怎麼送的；送不到寫原因加「叫醒」鈕；頂端的「主企劃視窗離線」改成講得出下一步的字。
const DV={d:null,p:''};
async function dvLoad(){
  if(!S.p)return;const p=S.p;
  try{const r=await fetch('/'+enc(p)+'/'+enc(CONSOLE)+'/data/deliver.json?t='+Date.now(),{cache:'no-store'});
    if(!r.ok)return;const d=await r.json();if(p!==S.p)return;DV.d=d;DV.p=p;receipts();v8Paint()}catch(e){}
}
async function dvWake(btn){
  if(btn){btn.disabled=true;btn.textContent='叫醒中…'}
  try{const r=await fetch(api('wake'),{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});
    const j=await r.json().catch(()=>({}));if(!r.ok&&btn){btn.textContent='叫不醒：'+(j.error||r.status);return}}catch(e){if(btn)btn.textContent='叫不醒：連不上中控台';return}
  setTimeout(dvLoad,3000);setTimeout(dvLoad,15000);
}
function dvItems(){return DV.p===S.p&&DV.d&&DV.d.items||{}}
function dvShort(via){return /直接叫醒/.test(via||'')?'一分鐘沒人收，已直接叫醒那一格':/續接/.test(via||'')?'續接一輪送進那一格（它關著）':'直接送進那一格（監看斷了）'}
const receipts38=receipts;
receipts=function(){receipts38();const it=dvItems();
  for(const n of S.bossNodes||[]){const x=it[String(n.o)];if(!x)continue;
    n.el.classList.remove('dvf');const old=n.el.parentNode&&n.el.parentNode.querySelector('.dvw');if(old)old.remove();
    if(x.state==='sent'){n.el.textContent='已送達・'+dvShort(x.via);n.el.title=x.via||''}
    else if(x.state==='sending'){n.el.textContent=/續接/.test(x.via||'')||x.via==='resume'?'投遞中・那一格關著，續接處理中（最多 10 分鐘）':'投遞中…'}
    else if(x.state==='failed'||x.state==='unsure'){n.el.textContent=(x.state==='unsure'?'不確定有沒有送到：':'送不到：')+(x.why||'原因不明');n.el.classList.add('dvf');
      const b=el('button','dvw','叫醒');b.type='button';b.title='把這個專案送不到或不確定的訊息再送一次（不確定的那一格可能收到兩次）';b.onclick=()=>dvWake(b);n.el.after(b)}}
};
const v8Paint38=v8Paint;
v8Paint=function(){v8Paint38();const st=$('v8st');if(!st||st.hidden||!S.p)return;
  if(!(DV.p===S.p&&DV.d&&DV.d.on===true))return;// 投遞沒開（預設關，總監 12-05）就不說會直接送，維持原本的字
  const s=(typeof monSum==='function'&&typeof PROJ!=='undefined'&&PROJ&&MON.d[S.p])?monSum(PROJ):null;if(!s||s.online||s.deaf)return;
  const it=Object.values(dvItems()),bad=it.filter(x=>x.state==='failed'||x.state==='unsure').length;
  st.textContent='';st.appendChild(el('i'));
  st.appendChild(document.createTextNode(s.aliveAgo==null?'這一格沒有掛監看；你送的話 25 秒沒人讀，中控台會直接送進去':
    '監看 '+fmtDur(s.aliveAgo)+'前停了；你送的話 25 秒沒人讀，中控台會直接送進那一格'+(bad?'・有 '+bad+' 則送不到或不確定':'')));
  if(bad){const b=el('button','dvw','叫醒');b.type='button';b.onclick=()=>dvWake(b);st.appendChild(b)}
};
setInterval(()=>{if(!document.hidden)dvLoad()},10000);
{const w=setInterval(()=>{if(S.p){clearInterval(w);dvLoad()}},300);}
{const sw=switchProject;switchProject=function(path){sw(path);DV.d=null;dvLoad()}}
