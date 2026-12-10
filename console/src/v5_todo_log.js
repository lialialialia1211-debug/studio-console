
// ======================= v5：待我處理——篩選、排序、未送出、改答案、總回覆 =======================
const T={type:'',old:false,dirty:{},want:null,gsync:null,doneType:'',doneDay:''};
const TKIND={review:['images','board'],doc:['doc'],ask:['ask'],pick:['pick']};
function unsent(e){
  if(T.dirty[e.key])return true;
  if(e.kind==='images'){const it=e.item;return !!(it.overall||it.images.some(im=>im.ok!=null||im.note))}
  if(e.kind==='board'){const f=rSrvItem(e.b.id);
    return !!(f.note||Object.values(f.images||{}).some(x=>x.ok||x.note)||Object.keys(R.pend).some(k=>k.startsWith(e.b.id+'\u0001')))}
  return false;
}
function todoView(all){let es=T.type?all.filter(e=>TKIND[T.type].includes(e.kind)):all.slice();if(T.old)es.reverse();return es}
function renderTodo(){
  const pane=$('pane-todo');
  if(!pane.dataset.built){pane.dataset.built='1';pane.innerHTML='<div class="split" id="tSplit"><aside class="tlist" id="tList"></aside><div class="tdetail" id="tDetail"></div></div>';$('tDetail').dataset.id=''}
  const all=entries(),es=todoView(all),list=$('tList'),host=$('tDetail');
  for(const k of Object.keys(T.dirty))if(!all.some(e=>e.key===k))delete T.dirty[k];
  $('todoN').textContent=all.length?all.length:'';$('mTodoN').textContent=all.length?all.length:'';
  if(T.want&&es.some(e=>e.key===T.want)){S.sel=T.want;S.mOpen=true;T.want=null}
  if(S.sel&&S.sel.startsWith('i:')&&!es.some(e=>e.key===S.sel)){   // 12-04：開著的那一項被新版取代時，直接換成它的新版，不跳去別的項目
    const old=byId(S.sel.slice(2)),nk=old&&old.replaced_by?'i:'+old.replaced_by:'';
    if(nk&&es.some(e=>e.key===nk)){S.sel=nk;toast('這一項已更新成新版',true)}
  }
  if(S.sel!=='full'&&!es.some(e=>e.key===S.sel)){S.sel=(!isMobile()&&es[0])?es[0].key:null;if(!S.sel)S.mOpen=false}
  list.textContent='';
  const lh=el('div','lh');lh.appendChild(el('b','','待我處理'+(all.length?'（'+all.length+'）':'')));
  if(R.data){const f=el('button','mini','完整審圖台');f.title='原本的審圖台整頁（含進度矩陣、逐格動畫），在這一頁裡開';f.onclick=()=>{S.sel='full';S.mOpen=true;renderTodo()};lh.appendChild(f)}
  list.appendChild(lh);
  if(!S.loaded){list.appendChild(el('div','loading-box','讀取中…'));host.dataset.id='';host.className='tdetail';host.textContent='';host.appendChild(el('div','loading-box','讀取中…'));return}
  if(all.length>1){
    const tf=el('div','tfilter');
    const cnt=k=>all.filter(e=>TKIND[k].includes(e.kind)).length;
    for(const [k,t] of [['','全部'],['review','審圖'],['doc','文件'],['ask','決定題'],['pick','選圖']]){
      if(k&&!cnt(k))continue;
      const b=el('button','chipb'+(T.type===k?' on':''),t+(k?' '+cnt(k):''));b.onclick=()=>{T.type=k;renderTodo()};tf.appendChild(b)}
    const so=el('button','chipb',T.old?'舊的在上':'新的在上');so.title='按一下切換排序';so.style.marginLeft='auto';so.onclick=()=>{T.old=!T.old;renderTodo()};tf.appendChild(so);
    list.appendChild(tf);
  }
  if(!all.length)list.appendChild(emptyBox('目前沒有要你處理的事','主企劃送東西來時，這裡會自動打開。'));
  else if(!es.length)list.appendChild(emptyBox('這個類型目前沒有','按上面的「全部」看其他類型。'));
  for(const e of es){
    const b=entryBtn(e,e.key===S.sel,()=>{S.sel=e.key;S.mOpen=true;renderTodo()});
    if(unsent(e)){const u=el('span','unsent','未送出');u.title='你已經勾選或寫了東西，但還沒按「送出」';b.querySelector('.l1').appendChild(u)}
    list.appendChild(b);
  }
  $('tSplit').classList.toggle('open',S.mOpen&&!!S.sel);
  const back=()=>{S.mOpen=false;S.sel=isMobile()?null:S.sel;renderTodo()};
  if(!S.sel){
    badges();
    host.dataset.id='';host.className='tdetail';host.textContent='';T.gsync=null;
    host.appendChild(all.length?emptyBox('點左邊的一項開始處理','也可以用鍵盤 ↑ ↓ 切換。'):emptyBox('都處理完了','回過的項目在「紀錄」的已處理裡，可以回去看或改答案。'));
    return;
  }
  const cur=S.sel==='full'?null:es.find(e=>e.key===S.sel);
  if(host.dataset.id!==S.sel){
    host.textContent='';host.dataset.id=S.sel;T.gsync=null;
    host.className='tdetail'+((S.sel==='full'||cur.kind==='doc')?' flush':'');
    if(S.sel==='full')host._ui=buildFull(host,back);
    else if(cur.kind==='board')host._ui=buildBoard(host,cur.b.id,back);
    else host._ui=build(host,cur.item,back);
    host.scrollTop=0;
  }
  host._ui(cur&&(cur.item||cur.b));
  badges();
}
// 已經動過但還沒送出：看目前畫面上有沒有選取或打了字
function dirtyCheck(){
  const host=$('tDetail');if(!host)return;const key=host.dataset.id;if(!key||key==='full'||key.startsWith('b:'))return;
  const d=!!host.querySelector('.card.on,.ocard.on')||[...host.querySelectorAll('input,textarea')].some(i=>i.value.trim()&&i.value.trim()!==(i.dataset.saved||''));
  if(d!==!!T.dirty[key]){if(d)T.dirty[key]=true;else delete T.dirty[key];renderTodo()}
}
document.addEventListener('input',e=>{if(e.target.closest&&e.target.closest('#tDetail'))setTimeout(dirtyCheck,0)});
document.addEventListener('click',e=>{if(e.target.closest&&e.target.closest('#tDetail'))setTimeout(dirtyCheck,0)});
addEventListener('beforeunload',e=>{if(Object.keys(T.dirty).length||input.value.trim()||CH.files.length){e.preventDefault();e.returnValue=''}});
// 圖片組：還有沒表態的就先問一聲（用頁面自己的視窗）
document.addEventListener('click',e=>{
  const b=e.target.closest&&e.target.closest('#tDetail .foot .btn.primary');if(!b||b._ok)return;
  const key=$('tDetail').dataset.id,it=key&&key.startsWith('i:')&&byId(key.slice(2));if(!it||it.type!=='images')return;
  const n=$('tDetail').querySelectorAll('.card:not(.ok):not(.no)').length;if(!n)return;
  e.stopImmediatePropagation();e.preventDefault();
  confirmBox('還有 '+n+' 張沒表態','沒按「可以」或「不行」的圖會記成「未表態」。要直接送出嗎？','直接送出').then(y=>{if(y){b._ok=true;b.click();b._ok=false}});
},true);
// 審圖台項目的處理畫面加「總回覆」
const buildBoard0=buildBoard;
buildBoard=function(host,id,back){
  const ui=buildBoard0(host,id,back),send=host._box.querySelector('.rvsend');
  const lab=el('label','','給主企劃的總回覆（整個審圖台共用的一格，不只這一項）'),ta=el('textarea','gen'),sv=el('span','sv');
  ta.rows=2;ta.placeholder='例如：這一批整體偏暗';ta.setAttribute('aria-label','總回覆');
  const second=send.querySelectorAll('label')[1];send.insertBefore(lab,second);send.insertBefore(ta,second);send.insertBefore(sv,second);
  ta.addEventListener('input',e=>{e.stopPropagation();rQueue({id:'__general__',note:ta.value})});
  const sync=force=>{if(!ta.isConnected)return;const key=RK('__general__',null),v=rItemNote('__general__');
    if(force||(document.activeElement!==ta&&!(R.pend[key]&&'note' in R.pend[key])))if(ta.value!==v)ta.value=v;
    rIndicator(sv,key,rSrvItem('__general__').updated)};
  sync(true);T.gsync=sync;
  return x=>{ui(x);sync()};
};
const refreshBoard0=refreshBoard;
refreshBoard=function(f){refreshBoard0(f);if(T.gsync)T.gsync()};
// 改答案：已處理的項目重新打開，下一次送出會標〔更正〕，前一次的答案留著
const bDone0=bDone;
bDone=function(b){const d=S.reviewDone[b.id];if(d&&d.reopened)return false;return bDone0(b)};
function ansText(it,h){
  if(it.type==='images'){const im=h.images||[];return '可以：'+(im.map((x,i)=>x.ok===true?i+1:0).filter(Boolean).join('、')||'（無）')+'　不行：'+(im.map((x,i)=>x.ok===false?i+1:0).filter(Boolean).join('、')||'（無）')+'　整體留言：'+(h.overall||'（無）')}
  if(it.type==='pick')return '選了：'+((h.choice_labels||[]).join('、')||'都不選')+'　整體留言：'+(h.overall||'（無）');
  if(it.type==='ask'&&h.note_only)return '只留言、沒有選　留言：'+(h.comment||'（無）');
  if(it.type==='ask')return '選了：'+(h.choice_text||'（沒選）')+'　留言：'+(h.choice_note||'（無）');
  return (h.verdict==='pass'?'通過':h.verdict==='revise'?'要改':'看完了')+'　留言：'+(h.comment||'（無）');
}
const viewDone0=viewDone;
viewDone=function(host,e){
  viewDone0(host,e);
  const w=host.querySelector('.ro');if(!w)return;
  const again=fn=>{const b=el('button','btn','改答案');b.title='重新打開這一項；再送出時主企劃會收到一則〔更正〕';b.style.marginTop='14px';
    b.onclick=async()=>{b.classList.add('busy');const r=await fn();b.classList.remove('busy');if(r){toast('已重新打開，回到「待我處理」改完再送出',true);setTab('todo');if(isMobile())setMode('todo')}};w.appendChild(b)};
  if(e.kind==='board'){if(rItem(e.id))again(()=>{T.want='b:'+e.id;return post('board',{id:e.id,action:'reopen'})});return}
  const it=e.item;
  for(const h of (it.history||[]).slice().reverse()){const d=el('div','hist');d.appendChild(el('b','','更正前的答案（'+md(h.answered_at)+' '+hm(h.answered_at)+'）'));d.appendChild(document.createTextNode(ansText(it,h)));w.appendChild(d)}
  if(!e.closed)again(()=>{T.want='i:'+it.id;return post('reply',{item:it.id,action:'reopen'})});
};
// 已處理的項目：依類型與日期篩選
const doneEntries0=doneEntries;
doneEntries=function(){return doneEntries0().filter(e=>!(e.kind==='board'&&e.d&&e.d.reopened)&&(!T.doneType||TKIND[T.doneType].includes(e.kind))&&(!T.doneDay||String(e.at||'').slice(0,10)===T.doneDay))};

// ======================= v5：紀錄——匯出對話、已處理的篩選 =======================
const renderLog0=renderLog;
renderLog=function(){
  renderLog0();
  const tool=$('pane-log').querySelector('.tool');if(!tool)return;
  if(!$('lgExp')){
    const sum=$('lgSum');
    const ty=el('select');ty.id='dnType';ty.setAttribute('aria-label','已處理的類型');ty.innerHTML='<option value="">全部類型</option><option value="review">審圖</option><option value="doc">文件</option><option value="ask">決定題</option><option value="pick">選圖</option>';
    const dy=el('select');dy.id='dnDay';dy.setAttribute('aria-label','已處理的日期');
    ty.onchange=()=>{T.doneType=ty.value;$('dDetail')&&($('dDetail').dataset.id='');drawDone()};dy.onchange=()=>{T.doneDay=dy.value;drawDone()};
    const ex=el('button','btn','匯出對話');ex.id='lgExp';ex.title='把對話存成一個網頁檔';
    ex.onclick=()=>openMenu(ex,[{v:'day',t:histDay?'只匯出 '+histDay:'只匯出今天'},{v:'all',t:'匯出全部'}],'',exportChat);
    tool.insertBefore(ty,sum);tool.insertBefore(dy,sum);tool.insertBefore(ex,sum);
  }
  const done=S.logMode==='done';
  $('dnType').hidden=!done;$('dnDay').hidden=!done;$('lgExp').hidden=S.logMode!=='chat';
  if(done){
    const days=[...new Set(doneEntries0().map(e=>String(e.at||'').slice(0,10)).filter(Boolean))].sort().reverse(),dy=$('dnDay');
    if(dy.dataset.k!==days.join()){dy.dataset.k=days.join();dy.innerHTML='<option value="">全部日期</option>'+days.map(d=>`<option>${esc(d)}</option>`).join('');if(!days.includes(T.doneDay))T.doneDay='';dy.value=T.doneDay}
    $('dnType').value=T.doneType;
  }
};
async function exportChat(scope){
  if(!S.hist)await loadHist();
  const today=isoOf(Date.now()/1000).slice(0,10),day=scope==='day'?(histDay||today):'';
  const lines=(S.hist||[]).filter(m=>!day||(m.at||'').slice(0,10)===day);
  if(!lines.length){toast(day?day+' 沒有對話可以匯出':'還沒有對話可以匯出');return}
  const name=(PROJ&&PROJ.name)||S.p,abs=u=>location.origin+urlOf(u);
  let last='',body='';
  for(const m of lines){
    const d=(m.at||'').slice(0,10);if(d!==last){last=d;body+=`<h2>${esc(d)}</h2>`}
    const boss=m.from==='boss';
    body+=`<div class="m ${boss?'b':'l'}"><div class="h"><b>${esc(boss?(m.who==='local'?'本機':OWNER):(m.who||'主企劃'))}</b> ${esc(hm(m.at))}${m.auth==='local'&&m.who!=='local'?' <i>本機</i>':''}</div>`
      +(m.reply?`<blockquote>${esc(m.reply.who||'')}：${esc(m.reply.text||'')}</blockquote>`:'')
      +`<div class="t">${esc(m.text||'')}</div>`+(m.images||[]).map(u=>isVidUrl(u)?`<a href="${esc(abs(u))}">（影片）${esc(String(u).split('/').pop())}</a>`:`<a href="${esc(abs(u))}"><img src="${esc(abs(u))}" alt=""></a>`).join('')+'</div>';
  }
  const html=`<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>${esc(name)} 對話紀錄${day?' '+day:''}</title>
<style>body{font:16px/1.7 "Microsoft JhengHei UI","Noto Sans TC",system-ui,sans-serif;max-width:820px;margin:24px auto;padding:0 16px;color:#222;background:#faf9f6}h1{font-size:22px}h2{font-size:15px;color:#777;border-bottom:1px solid #ddd;margin-top:28px}
.m{margin:10px 0;padding:8px 12px;border-radius:10px;background:#fff;border:1px solid #e3e0d8}.m.b{background:#fff6e3;border-color:#ecd9a8;margin-left:10%}.m.l{margin-right:10%}.h{font-size:13px;color:#777}.h b{color:#333}.h i{font-style:normal;border:1px solid #ccc;border-radius:4px;padding:0 4px;font-size:12px}
.t{white-space:pre-wrap;overflow-wrap:anywhere}blockquote{margin:4px 0;padding:2px 8px;border-left:3px solid #ccc;color:#777;font-size:14px}img{max-width:260px;max-height:200px;margin:6px 6px 0 0;border-radius:6px;border:1px solid #ddd}</style></head><body>
<h1>${esc(name)}　對話紀錄${day?'（'+esc(day)+'）':'（全部）'}</h1><p style="color:#777">共 ${lines.length} 則，${esc(isoOf(Date.now()/1000).replace('T',' ').slice(0,16))} 匯出。圖片要連得到控制台才看得到。</p>${body}</body></html>`;
  const a=el('a');a.href=URL.createObjectURL(new Blob([html],{type:'text/html'}));a.download='對話_'+name+'_'+(day||'全部')+'.html';document.body.appendChild(a);a.click();a.remove();
  setTimeout(()=>URL.revokeObjectURL(a.href),5000);
  toast('已匯出 '+lines.length+' 則，檔案在下載資料夾',true);
}
