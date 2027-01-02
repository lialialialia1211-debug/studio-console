
// ======================= v57（12-22，本人 15:47「為什麼卡片我沒辦法選擇」，總監派）：撤回、回答過的卡看得出來不能再選 =======================
// 一、對話裡「請看／請決定」那一條跟著卡片現況走：撤回寫「已撤回」、答過寫「已回答：選了什麼」，都變灰（以前停在送出當下的樣子，一直是橘色「點這裡看」）。
// 二、點進去最上面一條明顯的字：撤回寫不用選、附原因，有新的一張就給鈕過去；答過寫選了什麼。選項改成純列表，不再長得像按鈕。
// 手上沒有的卡：伺服器一定會給還沒回的，所以「沒有」就是處理過了，寫「已處理」。
const csCut=(s,n)=>{s=String(s||'').replace(/\s+/g,' ').trim();return s.length>n?s.slice(0,n)+'…':s};
function csAns(it){   // 一句話講本人回了什麼
  if(it.type==='bridge')return it.choice_text?'按了「'+it.choice_text+'」':'已處理';
  if(it.type==='multi'){const n=(it.answers||[]).filter(a=>a&&(a.choice!=null||a.text)).length;return '答了 '+n+'／'+it.questions.length+' 題'}
  if(it.type==='pick')return (it.choice_labels||[]).length?'選了 '+it.choice_labels.join('、'):'都不選';
  if(it.type==='images'){const c=v=>it.images.filter(x=>x.ok===v).length;return '可以 '+c(true)+' 張、不行 '+c(false)+' 張'}
  if(it.note_only)return '只留言，沒有選';
  if(it.choice_text)return '選了「'+it.choice_text+'」';
  return it.verdict==='pass'?'通過':it.verdict==='revise'?'要改':'看完了'}
const csReady=box=>box&&box.id==='splMsgs'?SP.loaded:S.loaded;
function csRow(n,box){
  const id=n.dataset.item,b=n.querySelector('.bubble'),em=b&&b.querySelector('em');if(!id||!em)return;
  const it=byId(id);if(!it&&!csReady(box))return;
  const off=!it||!isOpen(it),t=!off?'點這裡看 →':!it?'已處理':it.status==='closed'?'已撤回':'已回答：'+csAns(it);
  n.classList.toggle('csoff',off);if(em.textContent!==t){em.textContent=t;em.title=off&&it?(it.status==='closed'?'已撤回'+(it.closed_note?'：'+it.closed_note:''):t):''}}
function csPaint(){for(const box of [$('msgs'),$('splMsgs')])if(box)for(const n of box.querySelectorAll('.msg.pin[data-item]'))csRow(n,box)
  if(S.tab==='log'&&S.logMode==='done'&&$('dDetail')&&csDoneNext()!==$('dDetail').dataset.csn)drawDone()}
// 紀錄裡正看著一張撤回的卡、這時同標題的新卡來了：重畫一次，「看新的這張」才會出現
function csDoneNext(){const it=S.doneSel&&S.doneSel.startsWith('i:')?byId(S.doneSel.slice(2)):null;return it&&it.status==='closed'?it.id+'>'+((csNext(it)||{}).id||''):''}
const drawDone57=drawDone;
drawDone=function(){const d=$('dDetail');if(d&&d.dataset.csn!==csDoneNext())d.dataset.id='';const r=drawDone57.apply(this,arguments);if($('dDetail'))$('dDetail').dataset.csn=csDoneNext();return r};
const msgNode57=msgNode;
msgNode=function(m){const n=msgNode57(m);if((m.kind==='pin'||m.kind==='item')&&m.item)n.dataset.item=m.item;return n};
const chatDraw57=chatDraw;
chatDraw=function(lines,box){const r=chatDraw57(lines,box);
  for(const n of box.querySelectorAll('.msg.pin[data-item]:not([data-cs])')){n.dataset.cs='1';csRow(n,box.id?box:null)}return r};
// 三、正開著的那一張被撤回：停在原地寫「已經撤回」，不自動換成另一張（以前會直接跳下一張，選項位置差不多，很容易按錯題）。
//   自己點別張、點「看新的這張」、按回清單才換。被 --ref 新版取代的照舊直接換成新版（那是同一題）。
const CS={was:'',gone:''};
const csStay=()=>{const it=CS.gone&&byId(CS.gone);return it&&it.status==='closed'?it:null};
function csHold(it){
  const host=$('tDetail'),sp=$('tSplit');if(!host||!sp)return;
  host.dataset.id='gone:'+it.id;host.textContent='';host.className='tdetail';
  host.appendChild(mBack(()=>{CS.gone='';S.sel=null;S.mOpen=false;renderTodo()}));const w=el('div','');host.appendChild(w);roItem(w,it);
  sp.classList.add('open');for(const b of $('tList').querySelectorAll('.entry.on'))b.classList.remove('on')}
const renderTodo57=renderTodo;
renderTodo=function(){
  const b=CS.was&&byId(CS.was);
  if(b&&b.status==='closed'&&CS.gone!==b.id){const n=b.replaced_by&&byId(b.replaced_by);
    if(!(n&&isOpen(n))){CS.gone=b.id;S.sel=null;S.mOpen=false;if(!(typeof TK==='object'&&TK.mine[b.id]))toast('你剛才開著的「'+csCut(b.title,24)+'」撤回了，不用選')}}
  const r=renderTodo57.apply(this,arguments),g=csStay();
  if(g){CS.was='';csHold(g)}
  else{CS.gone='';const k=S.sel||'',it=k.startsWith('i:')&&(!isMobile()||S.mOpen)?byId(k.slice(2)):null;CS.was=it&&isOpen(it)?it.id:''}
  csPaint();return r};
document.addEventListener('click',e=>{if(CS.gone&&e.target.closest&&e.target.closest('#tList .entry,.tab,#bottom button'))CS.gone=''},true);
const openItem57=openItem;
openItem=function(id){CS.gone='';return openItem57(id)};
const switch57=switchProject;
switchProject=function(path){if(path!==S.p){CS.gone='';CS.was=''}switch57(path)};
// 新的那一張：先看它自己記的「被哪一張取代」，沒有就找同一窗、後來送的、同標題、沒撤回的
function csNext(it){
  const seen=new Set([it.id]);let r=it;
  while(r&&r.replaced_by&&!seen.has(r.replaced_by)){seen.add(r.replaced_by);r=byId(r.replaced_by)}
  if(r&&r!==it&&r.status!=='closed')return r;
  const t=csCut(it.title,200);
  return S.items.filter(x=>x.id!==it.id&&!!x._spl===!!it._spl&&x.status!=='closed'&&csCut(x.title,200)===t&&String(x.created)>String(it.created)).sort((a,b)=>String(b.created).localeCompare(String(a.created)))[0]||null}
const roItem57=roItem;
roItem=function(w,it,noHead){
  roItem57(w,it,noHead);
  if(!it||isOpen(it))return;
  const closed=it.status==='closed',b=el('div','csban'+(closed?' x':' ok')),sel=['ask','multi','pick'].includes(it.type)||(it.type==='doc'&&(it.options||[]).length);
  b.appendChild(el('b','',closed?'這張已經撤回，不用'+(sel?'選':'回'):'這張你已經回答了：'+csAns(it)));
  if(closed)b.appendChild(el('span','','原因：'+(String(it.closed_note||'').replace(/（i\d{8}_\d{6}_\d{3}）$/,'')||'送卡的那一格沒有寫')+(it.closed_after_answer?'（你回過之後才撤的）':'')));
  else b.appendChild(el('span','',md(it.answered_at)+' '+hm(it.answered_at)+' 回的。要換答案，在對話講一句'));
  const nx=closed?csNext(it):null;
  if(nx){const g=el('button','btn primary','看新的這張');g.type='button';g.onclick=()=>openItem(nx.id);b.appendChild(g)}
  w.prepend(b);w.classList.add(closed?'csx':'csok');
  const o=w.querySelector('.opts');if(o&&closed)o.before(el('p','kv','當時的選項（不能再選）'))};
