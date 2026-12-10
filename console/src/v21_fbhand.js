// ======================= v21（12-04 工作單 14，P7 第一步；本人 15:41 通過示意並說「單人專案可以省略很多步驟」） =======================
// 試玩頁回饋卡：一個人做的專案（projects.json 沒標 collab: "team"）只有一顆「交給主企劃」，按一下就成立：
// 伺服器開一筆工作（標題取回饋第一句，原文、畫面、版本、FB 編號自動帶），回饋卡變「處理中」，主企劃那格收到一則交辦。
// 想補一句話：點卡上的「補一句」或長按按鈕，才展開輸入框。按完一分鐘內可以「收回」。
// 多人協作（collab: team）的完整流程是之後的步驟，這裡不顯示按鈕。
const FBH={notes:{},open:{},focus:'',busy:'',timer:0};
const fbSolo=()=>!!(PROJ&&PROJ.collab!=='team');
const fbLead=()=>(PROJ&&PROJ.lead)||'主企劃';
const FBH_STATE={doing:'在做',waiting_zhi:'等你決定',blocked:'卡住了',done:'做完了',replied:'你已回覆，等它接手'};
function fbLeft(x){const t=Date.parse(x.handed_at||'');return isNaN(t)?0:Math.max(0,Math.ceil(60-(Date.now()-t)/1000))}
async function fbHand(id,op){
  if(FBH.busy)return;FBH.busy=id;qaList();
  const body={op,fid:id};if(op==='hand'){const n=(FBH.notes[id]||'').trim();if(n)body.note=n}
  let j=null;
  try{const r=await fetch(api('fb'),{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
    j=await r.json().catch(()=>({}));if(!r.ok){toast('沒成功：'+(j.error||('錯誤 '+r.status)));j=null}}
  catch(e){toast('沒成功：連不上伺服器，請再試一次')}
  FBH.busy='';
  if(j&&j.item&&Array.isArray(FB.items)){const k=FB.items.findIndex(x=>x.id===id);if(k>=0)FB.items[k]=j.item;
    if(op==='hand'){delete FBH.notes[id];delete FBH.open[id];toast('已交給'+fbLead(),true)}else toast('收回了，'+fbLead()+'不用做')}
  qaList();
}
function fbNoteBox(card,id){
  const t=el('textarea','fbhn');t.placeholder='想補一句再交出去（可不填）';t.value=FBH.notes[id]||'';
  t.oninput=()=>{FBH.notes[id]=t.value};t.onfocus=()=>{FBH.focus=id};t.onblur=()=>{if(FBH.focus===id)FBH.focus=''};
  card.appendChild(t);
  if(FBH.focus===id)setTimeout(()=>{t.focus();t.selectionStart=t.selectionEnd=t.value.length},0);
}
function fbDecorate(){
  const box=$('v8qal');if(!box||!Array.isArray(FB.items))return;
  let ticking=false;
  for(const card of box.querySelectorAll('.fb.fbt')){
    const id=(card.querySelector('.h i')||{}).textContent,x=FB.items.find(i=>i.id===id);if(!x)continue;
    const b=card.querySelector('.h b');if(b&&x.status==='已處理')b.className='good';
    if(!fbSolo())continue;
    if(x.status==='已收到'&&x.kind!=='這版沒問題'&&!x.task){
      if(FBH.open[id])fbNoteBox(card,id);
      const row=el('div','fbh'),go=el('button','fbgo',FBH.busy===id?'交出中…':'交給'+fbLead());go.type='button';go.disabled=!!FBH.busy;
      let held=false,tm=0;
      go.onpointerdown=()=>{held=false;tm=setTimeout(()=>{held=true;FBH.open[id]=true;FBH.focus=id;qaList()},600)};
      go.onpointerup=go.onpointerleave=()=>clearTimeout(tm);
      go.oncontextmenu=e=>e.preventDefault();
      go.onclick=()=>{if(held){held=false;return}fbHand(id,'hand')};
      row.appendChild(go);
      if(!FBH.open[id]){const add=el('button','fbadd','補一句');add.type='button';add.onclick=()=>{FBH.open[id]=true;FBH.focus=id;qaList()};row.appendChild(add)}
      row.appendChild(el('small','','標題、原文、畫面、版本會自動帶過去'));
      card.appendChild(row);continue}
    if(x.task){
      card.querySelectorAll(':scope>span').forEach(s=>s.remove()); // 原本的「主企劃 在做」由下面這行取代
      const ln=[x.status==='已處理'?fbLead()+'處理完了':'已交給'+fbLead()+(FBH_STATE[x.task_state]?'・'+FBH_STATE[x.task_state]:'')];
      if(x.task_kind)ln.push(fbLead()+'判斷：'+x.task_kind);
      if(x.status==='已處理'&&x.task_note)ln.push(x.task_note);
      if(x.hand_note)ln.push('你補的：'+x.hand_note);
      const s=el('span','fbhs',ln.join('・'));card.appendChild(s);
      const left=x.status==='處理中'?fbLeft(x):0;
      if(left>0){ticking=true;const u=el('button','fbadd',FBH.busy===id?'收回中…':'收回（'+left+' 秒內）');u.type='button';u.disabled=!!FBH.busy;u.onclick=()=>fbHand(id,'undo');card.appendChild(u)}
    }
  }
  clearTimeout(FBH.timer);
  if(ticking)FBH.timer=setTimeout(()=>{if(S.tab==='play'&&!FBH.focus)qaList()},1000);
}
const qaList21=qaList;
qaList=function(){qaList21();fbDecorate()};
// 12-05（P7 驗收補件）：任務監控裡從回饋交辦出來的工作，多一個「回饋原文、畫面、版本」可以點開。
// 讀工作紀錄本身的 fb_text／fb_images／fb_version（console_feedback.hand 寫入）；舊工作沒有 fb_text 就照舊不加。其他工作不變。
function fbTaskBox(t,pj){
  const d=el('details','monfb');d.appendChild(el('summary','','回饋原文、畫面、版本（'+t.fb+'）'));
  if(t.fb_kind||t.fb_at)d.appendChild(el('div','monmeta',[t.fb_kind,t.fb_at?String(t.fb_at).replace('T',' ').slice(0,16)+' 留的':''].filter(Boolean).join('・')));
  d.appendChild(el('div','monnote monfbt',t.fb_text||'（沒有文字）'));
  const ims=(Array.isArray(t.fb_images)?t.fb_images:[]).filter(u=>typeof u==='string'&&u.startsWith('/')&&!u.startsWith('//'));
  if(ims.length){const g=el('div','monfbi');for(const u of ims){const a=el('a');a.href=u;a.target='_blank';a.rel='noopener';const im=el('img');im.src=u;im.alt='回饋畫面';im.loading='lazy';a.appendChild(im);g.appendChild(a)}d.appendChild(g)}
  if(t.fb_version){const v=el('div','monmeta');v.appendChild(el('span','','試玩版本 '+t.fb_version));
    if(pj&&/^[0-9a-fA-F]{4,40}$/.test(t.fb_version)){const a=el('a','monfbv','玩這一版');a.href='/'+enc(pj)+'/'+enc('試玩')+'/'+enc('版本')+'/'+t.fb_version+'/';a.target='_blank';a.rel='noopener';v.appendChild(a)}
    d.appendChild(v)}
  return d}
const monCard21=monCard;
monCard=function(s,t){const c=monCard21(s,t);if(t&&t.fb&&typeof t.fb_text==='string'){const d=fbTaskBox(t,s&&s.p&&s.p.path||'');const b=c.querySelector(':scope>.monfoot2');c.insertBefore(d,b||null)}return c};
