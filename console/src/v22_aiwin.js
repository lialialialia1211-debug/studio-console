// ======================= v22（12-04 工作單 17，本人16:02 通過 C12 第二版示意）：總監頁「AI 視窗」分頁 =======================
// 資料：GET /__console/總監/panes（開著的格、帳號、模型、今天點數、現在狀態、換模型進度）。
// 換模型：POST /__console/總監/pane_model {pane, model}（只有 本人本人登入能按；伺服器在背景跑 console/pane_model.py 的五步）。
// 規矩：那格在工作中就等、不強切（沒有「不等了」）；總監那格與中控台程式格不能從這裡換。
PANES.push('aiwin');
{const tabs=$('tabs'),stage=document.querySelector('.stage');
 const b=el('button','tab','AI 視窗');b.dataset.tab='aiwin';b.setAttribute('role','tab');b.hidden=true;b.onclick=()=>setTab('aiwin');
 const a=tabs.querySelector('[data-tab="backup"]')||tabs.querySelector('[data-tab="log"]')||tabs.querySelector('[data-tab="todo"]');a.before(b);
 const p=el('div','pane flush');p.id='pane-aiwin';stage.appendChild(p)}
const AW={d:null,pick:{},ask:null,err:'',timer:0,seq:0,sending:false,shownJob:''};
const AW_STATE={busy:['busy','工作中'],idle:['idle','閒著'],waiting:['waiting','等指示'],shell:['shell','待命']};
const awShort=m=>(AW.d&&AW.d.models&&AW.d.models[m])||m||'沒指定';
function awPaintTab(){const t=document.querySelector('.tab[data-tab="aiwin"]');if(t)t.hidden=!hasHome()}
function awRoot(){const pane=$('pane-aiwin');if(!pane)return null;let r=pane.querySelector('.v22aw');if(!r){r=el('div','v22aw');pane.replaceChildren(r)}return r}
async function awLoad(){
  clearTimeout(AW.timer);const my=++AW.seq;
  try{const r=await fetch(api('panes'),{cache:'no-store'});const j=await r.json().catch(()=>({}));
    if(!r.ok)throw new Error(r.status===404?'AI 視窗資料要等網站伺服器重開一次後才讀得到':(j.error||('HTTP '+r.status)));
    if(my!==AW.seq)return;AW.d=j;AW.err=''}
  catch(e){if(my!==AW.seq)return;AW.err=e.message}
  const ae=document.activeElement;if(!(ae&&(ae.tagName==='SELECT'||ae.tagName==='INPUT')&&ae.closest('.v22aw')))awRender(); // 正在選模型時不重畫，下拉選單才不會被關掉
  const job=AW.d&&AW.d.job,run=job&&job.state==='running';
  if(S.tab==='aiwin')AW.timer=setTimeout(()=>{if(S.tab==='aiwin')awLoad()},run||(AW.d&&AW.d.points_busy)?1000:8000)}
function awRender(){
  const r=awRoot();if(!r)return;const sc=r.scrollTop,f=document.createDocumentFragment(),D=AW.d;
  f.append(el('h1','','AI 視窗'));
  f.append(el('p','lead','現在開著的每一格 AI 視窗：負責什麼、用哪個帳號、哪個模型、今天花了多少、現在在做什麼。換模型用選的，按「換模型」再按「開始換」，系統自己換過去（那格閒著時約 4 秒）。'));
  if(AW.err&&!D){f.append(el('div','empty',AW.err));r.replaceChildren(f);return}
  if(!D){f.append(el('div','empty','讀取中…'));r.replaceChildren(f);return}
  if(!D.can_press)f.append(el('div','hold','只有 '+OWNER+' 本人登入才能換模型（這個畫面現在只能看）。'));
  // 盤點第 6 件（總監 12-05）：讀不到最新的就明講，下面標成那時候的資料，不當現況
  r.classList.toggle('v36old',!!AW.err);
  if(AW.err)f.append(el('div','hold v36stale','現在讀不到最新狀態（'+AW.err+'）。下面是 '+(D.at?fmtT(D.at):'時間不明')+' 的資料，各格狀態可能已經變了，先不要照著換模型。'));
  const job=D.job;if(job&&(job.state==='running'||(job.finished&&awRecent(job))))f.append(awProg(job));
  if(AW.ask)f.append(awAsk());
  const sum=el('div','sum'),n=D.panes.length,pts=D.panes.reduce((a,x)=>a+(x.points||0),0);
  sum.append('開著 ',el('b','',String(n)),' 格・今天合計 ',el('b','',pts.toFixed(0)),' 點'+(D.points_busy?'（今天點數計算中…）':'')+'・點數是估計值（跟首頁「今天各專案」同一套算法），不是帳單'+(D.at?'・資料時間 '+fmtT(D.at):''));f.append(sum);
  const hd=el('div','hd');for(const t of ['格','負責什麼','帳號','模型','今天花多少','現在'])hd.append(el('span','',t));f.append(hd);
  const max=Math.max(1,...D.panes.map(x=>x.points||0));let grp='';
  for(const x of D.panes){if(x.project!==grp){grp=x.project;f.append(el('div','grp',grp||'沒登記專案'))}f.append(awRow(x,max,job))}
  r.replaceChildren(f);r.scrollTop=sc}
function awRecent(job){const t=Date.parse(String(job.finished||'').replace(' ','T'));return !isNaN(t)&&Date.now()-t<10*60*1000}
// 帳號顏色：本人的帳號 a0；其他帳號照名字排序給 a1、a2（工作單 19：程式不寫帳號名）
function awAccCls(a){if(!a)return '';if(a===OWNER)return 'a0';
  const o=[...new Set(((AW.d&&AW.d.panes)||[]).map(p=>p.account).filter(v=>v&&v!==OWNER))].sort(),i=o.indexOf(a);return i>=0&&i<2?'a'+(i+1):''}
function awRow(x,max,job){
  const busyJob=job&&job.state==='running',mine=busyJob&&job.pane===x.pane;
  const want=AW.pick[x.pane]&&AW.pick[x.pane]!==x.model?AW.pick[x.pane]:'';
  const row=el('div','row'+(want?' chg':'')+(mine?' run':''));row.dataset.pane=x.pane;
  const nm=el('div','nm');nm.append(el('b','',x.label),el('small','',(x.lead?'帶頭的格・':'')+x.pane));   // 12-08：每組第一格是帶頭的格（pane_model.lead_sort）
  const acc=el('span','acc '+awAccCls(x.account),x.account||'沒登記');
  const sel=el('select');sel.setAttribute('aria-label',x.label+' 的模型');
  for(const [k,v] of Object.entries(AW.d.models)){const o=el('option','',v);o.value=k;sel.append(o)}
  if(!AW.d.models[x.model]){const o=el('option','',x.model||'沒指定');o.value=x.model;sel.prepend(o)}
  sel.value=want||x.model;sel.disabled=!!x.blocked||mine;
  sel.onchange=()=>{AW.pick[x.pane]=sel.value;awRender()};
  const sw=el('div','sel');sw.append(sel);if(x.blocked)sw.append(el('small','blk',x.blocked));
  sw.append(el('small','eff','思考程度：'+(x.effort||'—')));   // 12-09：對話紀錄最後一筆回覆實際用的（讀不到是「—」）
  const c=el('div','cost');c.append(x.points==null?el('span','faint','計算中'):String(Math.round(x.points))+' 點');
  const bar=el('div','bar'),i=el('i');i.style.width=Math.round(100*(x.points||0)/max)+'%';bar.append(i);c.append(bar);
  const s=AW_STATE[x.state]||['shell',x.state];
  row.append(nm,el('div','job',x.identity),acc,sw,c,el('span','stt '+s[0],mine?'換模型中':s[1]));
  const go=el('div','go');
  if(want){go.append(awShort(x.model)+' → '+awShort(want));
    const cancel=el('button','btn','不換了');cancel.type='button';cancel.onclick=()=>{delete AW.pick[x.pane];if(AW.ask&&AW.ask.pane===x.pane)AW.ask=null;awRender()};
    const b=el('button','btn main','換模型');b.type='button';
    if(!AW.d.can_press){b.disabled=true;b.title='只有 '+OWNER+' 本人登入才能按'}
    else if(busyJob){b.disabled=true;b.title=job.pane+' 正在換，等它換完再換下一格'}
    b.onclick=()=>{AW.ask={pane:x.pane,to:want,err:''};awRender();const a=document.querySelector('.v22aw .box');if(a)a.scrollIntoView({block:'nearest'})};
    go.append(cancel,b)}
  row.append(go);return row}
function awAsk(){
  const A=AW.ask,x=AW.d.panes.find(p=>p.pane===A.pane);if(!x){AW.ask=null;return document.createTextNode('')}
  const box=el('div','box');box.append(el('h3','','把「'+x.label+'」換成 '+awShort(A.to)+'？'));
  const ul=el('ul');ul.append(el('li','','格：'+x.pane+'（'+(x.project||'')+'），帳號 '+(x.account||'沒登記')),el('li','','模型：'+awShort(x.model)+' → '+awShort(A.to)),el('li','','同一段對話接著做，聊過的內容不會不見'));box.append(ul);
  if(x.state==='busy')box.append(el('div','warn','這格現在「工作中」。系統會等它做完手上的事才換，不會中斷它。'));
  box.append(el('div','note','按「開始換」之後不用再做任何事，進度會顯示在上面，換好會在總監對話留一行紀錄。'));
  if(A.err)box.append(el('div','warn',A.err));
  const act=el('div','act'),c=el('button','btn','取消'),go=el('button','btn main',AW.sending?'送出中…':'開始換');c.type=go.type='button';go.disabled=AW.sending;
  c.onclick=()=>{AW.ask=null;awRender()};go.onclick=()=>awStart(A);act.append(c,go);box.append(act);return box}
async function awStart(A){
  AW.sending=true;awRender();
  try{const r=await fetch(api('pane_model'),{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({pane:A.pane,model:A.to})});
    const j=await r.json().catch(()=>({}));if(!r.ok)throw new Error(j.error||('HTTP '+r.status));
    AW.ask=null;delete AW.pick[A.pane];if(AW.d&&j.job)AW.d.job=j.job} // 馬上換成這一次的進度，不會先看到上一次的結果
  catch(e){A.err='沒有開始換：'+e.message}
  AW.sending=false;awLoad()}
function awProg(job){
  const box=el('div','prog'+(job.state==='failed'?' bad':job.state==='ok'?' good':''));
  const head=el('div','ph');
  head.append(el('b','',job.state==='running'?'正在換：':job.state==='ok'?'已換好：':'沒換成：'),(job.label||job.pane)+'（'+job.pane+'）'+(job.from?awShort(job.from)+' → ':'')+awShort(job.to));
  if(job.state==='ok'&&job.total_secs!=null)head.append(el('small','','共 '+job.total_secs+' 秒・'+String(job.finished||'').slice(11,16)));
  box.append(head);
  const steps=job.steps&&job.steps.length?job.steps:['記下新模型（先備份設定）','等這格做完手上的事','結束這格的 AI','用新模型接回原本的對話','確認這格在用新模型'].map((l,i)=>({n:i+1,label:l,state:'wait'}));
  for(const s of steps){const ln=el('div','ln '+s.state);ln.append(el('i','',{ok:'✓',now:'●',fail:'✕',wait:'○'}[s.state]||'○'),s.n+'. '+(s.n===5?'確認這格在用 '+awShort(job.to):s.label));
    ln.append(el('small','',s.state==='ok'?(s.secs<1?'不到 1 秒':s.secs+' 秒'):s.state==='now'?(s.n===2?'工作中就等，閒下來才換':'進行中'):s.state==='fail'?'停在這一步':''));box.append(ln)}
  if(job.state==='failed')box.append(el('div','err',job.error||'沒有寫明原因'));
  if(job.state==='ok')box.append(el('div','okn','首頁 1 分鐘內會跟上新模型；總監對話已留紀錄。'));
  return box}
const setTab22=setTab;
setTab=function(t,k){if(t==='aiwin'&&!hasHome())t='todo';setTab22(t,k);awPaintTab();if(t==='aiwin')awLoad();else clearTimeout(AW.timer)};
const switch22=switchProject;
switchProject=function(path){switch22(path);awPaintTab();if(S.tab==='aiwin'&&!hasHome())setTab('todo')};
awPaintTab();
