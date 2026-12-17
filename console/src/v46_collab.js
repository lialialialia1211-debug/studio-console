// ======================= v46（12-07 本人 01:12 通過示意，總監派）：PR 與工單意見進中控台 =======================
// 資料只讀靜態檔 控制台/collab.json（console_collab.py 常駐寫；GitHub 每 45 秒、Linear 每 60 秒），這裡每 15 秒重抓。
// 一、總覽最上面「協作」區：有新意見、沒送到主企劃、開著但要求修改或檢查失敗的 PR／工單；跟「等你決定的卡」分開。
// 二、總覽下方各專案的 PR／工單清單改用 collab.json（含最近 7 天合併或關閉、每則留言）；這個專案沒資料時照舊用 home.json。
// 三、該專案「待我處理」最上面：協作通知（不是決定卡），一鍵標已讀、看全文、沒送到的重送。
// 外部內文一律用 textContent 放（不當 HTML）、連結只收 https；按鈕走 /__mods/collab/api/（只寫已讀與重送請求）。
// 第二輪顯示規則（本人 12-07 18:41，總監派）：中控台只顯示與歸納，不提供操作工單的按鈕（標已讀、重送是本機狀態）。
//   專案頁「待我處理」只放明確需要本人動手的（collab.json 的 needme，console_collab.py 判），寫明由主企劃處理；
//   總監總覽協作區：要你動手的（不限日期、排最前）＋台北時間今天新建或有更新的；其餘收進預設收合的「其他工單與 PR（N）」。
//   原本總覽下方各專案的 PR／工單清單拿掉（都在協作區與收納區裡）。
// 第三輪（本人 12-08 00:16，總監派）：needme 只剩模型判「需要」的（console_collab.py 的 judge）。專案頁卡片寫三行：
//   誰要你做什麼、你要做的一件事、對方最後留言時間。判不需要、規則排除的只在總覽，附一句摘要；判讀不了的總覽標「判讀不了」。
//   模型輸出一律當文字（el() 用 textContent），後端已截到 40 字。
// 12-08 總監（LEA-466 第二次）：「要你動手」只用在要本人親自做的（judge.state=need）；要求對我方共用帳號、主企劃能代做的
//   （judge.state=lead、lead_todo）標「主企劃處理中」（送達後）或「待交主企劃」，不算要你動手、不用紅色、不進待我處理。
const COL={d:null,okAt:0,err:'',busy:false,open:new Set(),bots:new Set(),off:new Set(),sig:''};
// 台北時間的日期（台北沒有日光節約，固定 +8）；「今天」＝新建或最後更新落在台北的同一天
const colTpeDay=ms=>new Date(ms+8*3600e3).toISOString().slice(0,10);
function colIsToday(x,now){const d=colTpeDay(now);return [x.created,x.updated].some(s=>{const t=Date.parse(s||'');return isFinite(t)&&colTpeDay(t)===d})}
// 分三堆：needme（明確需要本人動手，不限日期）、today（台北今天新建或有更新）、rest（其他，收納區）；各依最後更新新到舊
function colSplit(items,now){
  const needme=[],today=[],rest=[],by=(a,b)=>(Date.parse(b[0].updated||'')||0)-(Date.parse(a[0].updated||'')||0);
  for(const it of items||[])for(const x of (it.prs||[]).concat(it.issues||[]))(x.needme===true?needme:colIsToday(x,now)?today:rest).push([x,it]);
  needme.sort(by);today.sort(by);rest.sort(by);
  return {needme,today,rest}}
// 12-07 本人 14:57：只送「跟我們有關」的（console_collab.py 判，collab.json 每件帶 ours／ours_why）。無關的灰掉、標「跟我們無關」、收起來，不算新意見。
const colOff=x=>x&&x.ours===false;
const colHttps=u=>typeof u==='string'&&/^https:\/\/[^\s"'<>]+$/.test(u)?u:'';
const colObj=x=>x.n!=null?'gh|'+x.n:'ln|'+x.id;
const colTag=x=>x.n!=null?'PR #'+x.n:x.id;
// 第三輪判讀結果的一句話（總覽、展開細節用）；沒判讀資料回空字串
const colJ=x=>x&&x.judge&&typeof x.judge==='object'?x.judge:null;
function colJudgeLine(x){const j=colJ(x);if(!j)return '';
  if(j.state==='need')return '要你做：'+(j.todo||'')+'（'+(j.from||'對方')+'要你'+(j.ask||'')+'）';
  if(j.state==='lead')return '主企劃要做：'+(j.todo||'')+'（'+(j.from||'對方')+'要'+(j.ask||'')+'；不用你動手）';
  if(j.state==='no')return '不用你動手：'+(j.gist||'');
  if(j.state==='skip')return '不用你動手：'+(j.gist||'');
  if(j.state==='fail')return '判讀不了：'+(j.why||'原因不明')+'（不放專案的待我處理）';
  if(j.state==='wait')return '還沒判讀：'+(j.why||'下一輪判');
  return ''}
const colItems=()=>COL.d&&Array.isArray(COL.d.items)?COL.d.items:[];
const colAge=()=>{const t=Date.parse(COL.d&&COL.d.generated_at||'');return isFinite(t)?Date.now()-t:Infinity};
const colStale=()=>colAge()>3*60000;
function colFailed(x){return (x.send||[]).filter(s=>s.state==='failed')}
// 主企劃代做的：送達（主企劃讀了）才算「處理中」
const colLeadSent=x=>(x.send||[]).some(s=>s.state==='sent');
function colChips(x){
  const out=[];
  if(x.needme===true)out.push(['needme','要你動手']);else if(x.lead_todo===true)out.push(['lead',colLeadSent(x)?'主企劃處理中':'待交主企劃']);else if(x.needme_unknown)out.push(['unk','判斷不了要不要你']);
  else if(colJ(x)&&colJ(x).state==='fail')out.push(['unk','判讀不了']);
  if(colOff(x))out.push(['off','跟我們無關']);
  if(x.ours_mode==='unknown')out.push(['unk','判斷不了']);   // 12-07 總監：資料不齊判不出來的照舊送，不寫跟我們無關
  if(x.n!=null){
    if(x.state==='merged')out.push(['merged','已合併']);else if(x.state==='closed')out.push(['','已關閉']);
    else{if(x.draft)out.push(['','草稿']);if(x.review==='要求修改')out.push(['bad','要求修改']);else if(x.review)out.push(['',x.review]);
      if(x.checks==='fail')out.push(['bad','檢查失敗']);if(!x.draft&&!x.review&&x.checks!=='fail')out.push(['','開著'])}
  }else out.push([x.done?'merged':'',x.state||'']);
  if(x.new)out.push(['new',x.new+' 則新意見']);
  return out}
function colChipEls(x){const s=el('span','v46chips');for(const [c,t] of colChips(x))if(t)s.appendChild(el('em','v46st '+c,t));return s}
function colSendLine(x,it){
  const box=el('span','v46send'),fl=colFailed(x);
  if(fl.length){box.appendChild(el('b','v8bad','沒送到主企劃：'+(fl[fl.length-1].why||'原因不明')));
    const b=el('button','mini','重送');b.type='button';b.onclick=e=>{e.stopPropagation();colPost(it.console,'resend',[colObj(x)],b)};box.appendChild(b);return box}
  const sent=(x.send||[]).filter(s=>s.state==='sent'),wr=(x.send||[]).filter(s=>s.state==='written');
  if(wr.length)box.appendChild(el('span','','已寫進主企劃的對話，等它讀（'+fmtT(wr[wr.length-1].at)+'）'));
  else if(sent.length)box.appendChild(el('span','v46ok','已送主企劃 '+fmtT(sent[sent.length-1].read_at||sent[sent.length-1].at)));
  return box}
async function colPost(project,op,keys,btn){
  if(btn)btn.disabled=true;
  try{const r=await fetch('/__mods/collab/api/'+op+'?project='+encodeURIComponent(project),{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({keys})});
    const j=await r.json().catch(()=>({}));
    if(!r.ok)throw new Error(j.error||('HTTP '+r.status));
    toast(op==='read'?'標好已讀了':(j.resend?'5 秒內重送':'沒有沒送到的'),true);
    setTimeout(colLoad,op==='read'?6000:7000)}   // 常駐程式下一輪（5 秒內）重算後再抓
  catch(e){toast((op==='read'?'標已讀':'重送')+'沒成功：'+(e.message||e));if(btn)btn.disabled=false}}
// 一則留言／審查
function colComment(c){
  const w=el('div','v46cm'+(c.new?' new':''));
  const who=el('div','who');who.appendChild(el('b','',c.who||'不明'));
  who.appendChild(el('span','v46tag',c.role==='team'?'自己人':c.role==='bot'?'機器人':'外部'));
  who.appendChild(el('small','',(c.kind==='review'?'審查'+(c.review?'・'+c.review:''):'留言')+'・'+fmtT(c.at)+(c.new?'・新':'')));
  w.appendChild(who);
  w.appendChild(el('pre','',c.body||(c.kind==='review'?'（沒有寫字）':'（空白）')));
  const u=colHttps(c.url),m=el('div','more');
  if(c.cut)m.appendChild(document.createTextNode('（內文太長，只顯示前 2500 字）'));
  if(u){const a=el('a','',c.cut?'到原站看全文':'到原站看這則');a.href=u;a.target='_blank';a.rel='noopener noreferrer';m.appendChild(a)}
  if(m.childNodes.length)w.appendChild(m);
  return w}
// 12-14：清單用瘦身資料；點開（詳細區、待我處理的展開）時向 detail 要這一件的完整內容（說明、全部留言、網址、作者與審查人），
// 拿到後合併再畫。讀不到（例如別的頁面看本人直接對接的專案，伺服器回 403）就照瘦身資料畫，1 分鐘後才再試
const COL_DET={};
function colFull(x,it){
  const k=it.key+'|'+colObj(x),c=COL_DET[k];
  if(c&&c.x&&c.upd===x.updated)return Object.assign({},x,c.x);
  if(!(c&&(c.busy||(c.err&&Date.now()-c.at<60000)))){
    COL_DET[k]={busy:true,x:c&&c.x,upd:c&&c.upd};
    fetch('/__mods/collab/api/detail?project='+encodeURIComponent(S.p)+'&item='+encodeURIComponent(it.key)+'&obj='+encodeURIComponent(colObj(x)),{cache:'no-store'})
      .then(r=>r.ok?r.json():Promise.reject(r.status)).then(j=>{if(!j||typeof j!=='object'||j.error)throw 'bad';COL_DET[k]={x:j,upd:x.updated};colRerender()})
      .catch(st=>{COL_DET[k]={err:true,priv:st===403,at:Date.now(),x:c&&c.x,upd:c&&c.upd};if(st===403)colRerender()})}
  return c&&c.x?Object.assign({},x,c.x):x}
function colDetail(x,it){
  x=colFull(x,it);
  const d=el('div','v46open'),isPR=x.n!=null;
  if((COL_DET[it.key+'|'+colObj(x)]||{}).priv){   // 本人直接對接的專案：別的頁面只拿得到件數與狀態（伺服器 403）
    const pv=el('div','v8faint','作者、說明與留言原文只在「'+(it.name||it.key)+'」自己的頁面顯示，下面只有件數與狀態。');
    const pj=PROJECTS.find(p=>p.path===it.console);
    if(pj){const a=el('button','mini','到那個專案頁看');a.type='button';a.onclick=e=>{e.stopPropagation();switchProject(pj.path)};pv.appendChild(document.createTextNode(' '));pv.appendChild(a)}
    d.appendChild(pv)}
  const to=isPR?[...(x.to||[]),...(x.reviewers||[]).map(r=>r+'（審查）')].filter(Boolean):(x.who?[x.who]:[]);
  const fl=el('div','f');
  for(const [k,v] of [['建立',(x.by||'不明')+'，'+fmtT(x.created)],['最後更新',fmtT(x.updated)],[isPR?'指定與審查':'指定給',to.length?to.join('、'):'沒指定人'],['跟我們的關係',(colOff(x)?'跟我們無關（不送主企劃、不算新意見）：':x.ours_mode==='unknown'?'判斷不了（照舊送主企劃）：':'有關：')+((x.ours_why||[]).join('、')||'（舊資料，沒有判斷）')],
    ['要不要你動手',x.lead_todo===true?'不用（主企劃處理）：'+colJudgeLine(x):x.needme===true?'要（你本人做）：'+(colJudgeLine(x)?colJudgeLine(x)+'；候選理由：'+(x.needme_why||[]).join('、'):(x.needme_why||[]).join('、')):x.needme_unknown?'判斷不了：'+x.needme_unknown:colJ(x)?colJudgeLine(x):'不用（沒有指定你，也沒有 @ 你，或已經結束）']].concat(x.merged_at?[['合併',fmtT(x.merged_at)]]:x.closed_at?[['結束',fmtT(x.closed_at)]]:[])){
    const s=el('span');s.appendChild(el('u','',k));s.appendChild(document.createTextNode(v));fl.appendChild(s)}
  d.appendChild(fl);
  if(x.desc){const p=el('details','v46desc');p.appendChild(el('summary','',isPR?'PR 說明':'工單說明'));p.appendChild(el('pre','',x.desc));d.appendChild(p)}
  const cms=x.comments||[],bots=cms.filter(c=>c.role==='bot'),id=it.key+'|'+colObj(x);
  if(!cms.length)d.appendChild(el('div','v8faint','還沒有人留言'));
  for(const c of cms)if(c.role!=='bot')d.appendChild(colComment(c));
  if(bots.length){const on=COL.bots.has(id),b=el('button','v46bot',(on?'▾ ':'▸ ')+'機器人留言 '+bots.length+' 則（'+[...new Set(bots.map(c=>c.who))].join('、')+'）'+(on?'':'，預設收起來，點開才看'));
    b.type='button';b.onclick=()=>{on?COL.bots.delete(id):COL.bots.add(id);colRerender()};d.appendChild(b);
    if(on)for(const c of bots)d.appendChild(colComment(c))}
  const act=el('div','act');
  if(x.new){const b=el('button','mini','這個'+(isPR?' PR ':'工單')+'的意見都標已讀');b.type='button';b.onclick=()=>colPost(it.console,'read',[colObj(x)],b);act.appendChild(b)}
  const u=colHttps(x.url);if(u){const a=el('a','',isPR?'到 GitHub 看這個 PR':'到 Linear 看這張工單');a.href=u;a.target='_blank';a.rel='noopener noreferrer';act.appendChild(a)}
  act.appendChild(colSendLine(x,it));
  d.appendChild(act);
  return d}
function colRow(x,it){
  const id=it.key+'|'+colObj(x),open=COL.open.has(id),w=el('div','v13x'+(open?' open':''));
  const a=el('button','row');a.type='button';a.setAttribute('aria-expanded',String(open));
  a.appendChild(el('i','',colTag(x)));a.appendChild(el('span','t',x.title||''));a.appendChild(colChipEls(x));
  a.appendChild(el('small','',fmtT(x.merged_at||x.closed_at||x.updated)));
  a.onclick=()=>{open?COL.open.delete(id):COL.open.add(id);colRerender()};
  w.appendChild(a);if(open)w.appendChild(colDetail(x,it));
  return w}
// 提示：沒設自己人＝全部都送；Linear 問不到本人＝工單照舊全送
function colHints(it){
  const h=[];
  if(!it.team_set)h.push('還沒設定自己人帳號，所以這個專案的 PR／工單全部都送主企劃（作者以外的人都算外部；在 home_config.json 這個專案的 external 加 "team"）');
  else if(it.linear_team&&it.ln_viewer_known===false)h.push('還不知道本人在 Linear 是誰，工單判斷不了，先照舊全送'+(it.ln_viewer_error?'（'+it.ln_viewer_error+'）':''));
  else if(it.linear_team&&it.ln_viewer_saved_at)h.push('這次還沒問到 Linear 本人'+(it.ln_viewer_error?'（'+it.ln_viewer_error+'）':'')+'，沿用 '+fmtT(it.ln_viewer_saved_at)+' 存的本人（'+(it.ln_viewer||'不明')+'）判斷');
  // 12-07 總監：有關的工單編號判不完整時，提到確定不了的編號的 PR／工單標「判斷不了」照舊送；沿用上次存的清單要寫幾點的
  const lr=it.team_set&&it.ln_refs;
  if(lr&&lr.complete===false)h.push('有關的工單編號這一輪判不完整（'+(lr.why||'原因不明')+'），'+(lr.at?'沿用 '+fmtT(lr.at)+' 存的清單':'也沒有存過的清單')+'；提到其他工單編號的標「判斷不了」，照舊送');
  // 12-07 第三輪：Linear 分頁抓完，超過上限不靜默截斷
  const lf=it.ln_fetch;
  if(lf&&lf.truncated)h.push('Linear 工單超過 '+lf.cap+' 張，只抓到前 '+lf.cap+' 張（依更新時間最新的）；更早更新的工單沒有判斷、也不會送');
  if(lf&&lf.bodydata_error)h.push('Linear 補查留言裡的提及沒成功（'+lf.bodydata_error+'），這一輪那幾則只靠內文判斷');
  // 第二輪：判不出來要不要你動手的（沒設 team、問不到 Linear 的你又沒存檔）只放這裡，不放專案頁
  const zu=(it.prs||[]).concat(it.issues||[]).filter(x=>x.needme_unknown);
  if(zu.length)h.push(zu.length+' 件判斷不了要不要你動手（'+[...new Set(zu.map(x=>x.needme_unknown))].join('；')+'），只放在總覽，不放專案的待我處理');
  // 第三輪：模型判讀不了的（逾時、回的不是 JSON）只放總覽
  const jf=(it.prs||[]).concat(it.issues||[]).filter(x=>colJ(x)&&colJ(x).state==='fail');
  if(jf.length)h.push(jf.length+' 件判讀不了要你做什麼（'+jf.map(colTag).join('、')+'），只放在總覽，不放專案的待我處理；過 10 分鐘會再試');
  return h}
// 總覽協作區的一列（要你動手的、今天的、收納區展開後的都用這個）
function colTopRow(x,it,names){
  const id=it.key+'|'+colObj(x),r=el('div','v46row'+(COL.open.has(id)?' open':'')+(colOff(x)?' v46off':'')+(x.needme===true?' needme':''));
  const top=el('button','top');top.type='button';top.setAttribute('aria-expanded',String(COL.open.has(id)));
  top.appendChild(el('span','k',colTag(x)));
  const t=el('span','t'),l1=el('span','l1');l1.appendChild(el('b','',names[it.key]||it.name||it.key));l1.appendChild(document.createTextNode('　'+(x.title||'')));t.appendChild(l1);
  const ext=(x.comments||[]).filter(c=>c.role==='external'),lc=ext[ext.length-1];
  const q=lc?lc.who+(lc.kind==='review'&&lc.review?' 審查：'+lc.review+'。':'：')+'「'+String(lc.body||'').replace(/\s+/g,' ').slice(0,90)+'」':(x.checks==='fail'?'檢查失敗':'');
  if(q)t.appendChild(el('span','q',q));
  top.appendChild(t);top.appendChild(colChipEls(x));
  top.onclick=()=>{COL.open.has(id)?COL.open.delete(id):COL.open.add(id);colRerender()};
  r.appendChild(top);
  const wl=el('div','wait');
  const jl=colJudgeLine(x);
  if(x.needme===true)wl.appendChild(el('span','v46needme','要你本人做・'+(jl||(x.needme_why||[]).join('、'))));
  else if(x.lead_todo===true)wl.appendChild(el('span','v46gist',jl));
  else if(jl)wl.appendChild(el('span',colJ(x).state==='fail'?'v8bad':'v46gist',jl));
  else if(x.waiting)wl.appendChild(el('span','',x.waiting==='us'?'在等：主企劃回覆':'在等：對方回覆'));
  wl.appendChild(colSendLine(x,it));
  wl.appendChild(el('span','v8faint','更新 '+fmtT(x.merged_at||x.closed_at||x.updated)));
  r.appendChild(wl);
  if(COL.open.has(id))r.appendChild(colDetail(x,it));
  return r}
// 12-17 總監大掃除：「程式」分頁（主線、分支、檢查結果）不再佔選單，從這裡的連結進
function colCode(){
  const m=(typeof MD==='object'&&MD.list||[]).find(x=>x.name==='code');if(!m)return null;
  const ps=PROJECTS.filter(p=>!p.readonly&&(m.projects.includes('*')||m.projects.includes(p.path)));if(!ps.length)return null;
  const w=el('div','v46hint v46code','看程式（主線、分支與檢查結果）：');
  ps.forEach((p,i)=>{if(i)w.append('、');const a=el('a','',p.name||p.path);a.href='#p='+encodeURIComponent(p.path)+'&t=mod_code';a.onclick=e=>{if(e.ctrlKey||e.metaKey)return;e.preventDefault();jpGo({p:p.path,t:'mod_code'})};w.appendChild(a)});
  return w}
// 總覽最上面：協作區
function colTop(names){
  const sec=el('section','v46top');sec.setAttribute('aria-label','協作');
  const hd=el('div','hd');
  if(!COL.d){hd.appendChild(el('b','','協作：工單與 PR'));hd.appendChild(el('small','v8bad',COL.err?'協作資料抓不到（collab.json；console_collab.py 沒在跑或還沒寫過）':'讀取中…'));sec.appendChild(hd);return sec}
  const sp=colSplit(colItems(),Date.now());
  hd.appendChild(el('b','','協作：工單與 PR'+(sp.needme.length?'・要你動手 '+sp.needme.length+' 件':'')+'・今天 '+sp.today.length+' 件'));
  const gh=Object.values(COL.d.github||{}),last=Math.max(0,...gh.map(g=>Date.parse(g.checked_at||'')||0),Date.parse(COL.d.linear&&COL.d.linear.checked_at||'')||0);
  const sm=el('small','');
  if(colStale())sm.appendChild(el('span','v8bad','偵測停了（最後一次 '+fmtT(COL.d.generated_at)+'，'+fmtDur(colAge())+'前），下面是那時候的資料'));
  else sm.textContent='上次檢查 '+(last?Math.max(0,Math.round((Date.now()-last)/1000))+' 秒前':'—')+'・GitHub 每 '+((COL.d.every||{}).github||45)+' 秒、Linear 每 '+((COL.d.every||{}).linear||60)+' 秒（沒變不重抓）';
  hd.appendChild(sm);sec.appendChild(hd);
  sec.appendChild(el('div','v46hint','中控台只顯示與歸納；審查、回覆、改狀態由各專案的主企劃處理。'));
  for(const g of gh)if(g.error)sec.appendChild(el('div','v8bad','GitHub 讀不到：'+g.error));
  if(COL.d.linear&&COL.d.linear.error)sec.appendChild(el('div','v8bad','Linear 讀不到：'+COL.d.linear.error));
  const multi=colItems().length>1,pn=it=>multi?(names[it.key]||it.name||it.key)+'：':'';
  for(const it of colItems())for(const e of it.errors||[])sec.appendChild(el('div','v8bad',pn(it)+e));
  if(sp.needme.length){sec.appendChild(el('div','v46sub','要你動手（不限日期；要你本人做）'));for(const [x,it] of sp.needme)sec.appendChild(colTopRow(x,it,names))}
  if(sp.today.length){sec.appendChild(el('div','v46sub','今天新建或有更新（台北時間）'));for(const [x,it] of sp.today)sec.appendChild(colTopRow(x,it,names))}
  if(!sp.needme.length&&!sp.today.length)sec.appendChild(el('div','v46none','今天沒有新的工單或 PR，也沒有要你動手的'));
  // 其餘收進「其他工單與 PR（N）」：預設收合，點開才列
  if(sp.rest.length){const g=el('div','v46offg v46rest'),on=COL.off.has('rest');
    const b=el('button','v46bot',(on?'▾ ':'▸ ')+'其他工單與 PR（'+sp.rest.length+'）'+(on?'':'，點開看'));b.type='button';b.setAttribute('aria-expanded',String(on));
    b.onclick=()=>{on?COL.off.delete('rest'):COL.off.add('rest');colRerender()};g.appendChild(b);
    if(on){const l=el('div','list');for(const [x,it] of sp.rest)l.appendChild(colTopRow(x,it,names));g.appendChild(l)}
    sec.appendChild(g)}
  for(const it of colItems())for(const h of colHints(it))sec.appendChild(el('div','v46hint',pn(it)+h));
  const cl=colCode();if(cl)sec.appendChild(cl);
  return sec}
// 掛到總覽：協作區放最上面；有 collab 資料的專案，下方 home.json 的舊清單不再列（都在協作區與收納區裡）
const homeRender46=homeRender;
homeRender=function(){
  const X=HOME.d&&HOME.d.external,has=new Set(colItems().map(it=>it.key));
  if(X&&Array.isArray(X.items)&&has.size)HOME.d.external=Object.assign({},X,{items:X.items.filter(it=>!has.has(it.key))});
  try{homeRender46()}finally{if(X)HOME.d.external=X}
  const pane=$('pane-home'),main=pane&&pane.querySelector('.v8hmain');if(!main||!hasHome())return;
  const P=HOME.d&&HOME.d.projects,names={};for(const p of (P&&P.items)||[])names[p.key]=p.name;
  if(COL.d||(COL_ON&&COL.err&&COL.err!=='none'))main.insertBefore(colTop(names),main.firstChild)};   // 沒裝、還沒資料：畫面照舊
// 掛到待我處理：這個專案明確需要本人動手的（needme），其餘不進來（第二輪，本人 12-07 18:41）
function colTodo(){
  const list=$('tList');if(!list)return;
  const old=$('colTodo');if(old)old.remove();
  const it=colItems().find(x=>x.console===S.p);if(!it)return;
  const xs=(it.prs||[]).concat(it.issues||[]).filter(x=>x.needme===true);
  if(!xs.length)return;
  // 有要你動手的協作卡時，不再說「目前沒有要你處理的事」（總監 12-08）：清單與右邊空白處的那句都換掉
  //   右邊沒選項目時現行寫「都處理完了」，有卡時也一樣不對，一起換
  const NONE=['目前沒有要你處理的事','都處理完了'],isNone=e=>{const b=e.querySelector('b');return b&&NONE.includes(b.textContent)};
  for(const e of list.querySelectorAll(':scope>.empty'))if(isNone(e))e.remove();
  const dt=$('tDetail');if(dt)for(const e of dt.querySelectorAll(':scope>.empty'))if(isNone(e))e.replaceWith(emptyBox('左邊有要你動手的協作工單或 PR','點左邊那張看要你做什麼。'));
  const box=el('div','v46todo');box.id='colTodo';
  for(const x of xs){
    const c=el('div','v46card'),id='todo|'+it.key+'|'+colObj(x);
    c.appendChild(el('div','ty','需要你本人動手・外部資料'));
    const h=el('div','h');h.appendChild(el('b','',colTag(x)));h.appendChild(document.createTextNode(' '+(x.title||'')));c.appendChild(h);
    const j=colJ(x),ext=(x.comments||[]).filter(k=>k.new);
    if(j&&j.state==='need'){   // 第三輪：三行（誰要你做什麼、你要做的一件事、對方最後留言時間）
      for(const [k,v] of [['誰要你做什麼',(j.from||'對方')+' 要你'+(j.ask||'')],['你要做的一件事',j.todo||''],['對方最後留言',fmtT(j.last_at)||'不明']]){
        const r=el('div','l3');r.appendChild(el('u','',k+'：'));r.appendChild(document.createTextNode(v));c.appendChild(r)}}
    else{c.appendChild(el('div','why',(x.needme_why||[]).join('、')));
      const lc=ext[ext.length-1];
      if(lc)c.appendChild(el('div','q',lc.who+'：「'+String(lc.body||'').replace(/\s+/g,' ').slice(0,80)+'」'))}
    const fl=colFailed(x);if(fl.length)c.appendChild(el('div','v8bad','沒送到主企劃：'+(fl[fl.length-1].why||'')));
    else{const sl=colSendLine(x,it);if(sl.childNodes.length)c.appendChild(sl)}
    const bt=el('div','bt');
    if(x.new){const b=el('button','mini','標已讀');b.type='button';b.onclick=()=>colPost(it.console,'read',[colObj(x)],b);bt.appendChild(b)}
    const v=el('button','mini',COL.open.has(id)?'收起來':'看全文');v.type='button';v.onclick=()=>{COL.open.has(id)?COL.open.delete(id):COL.open.add(id);colTodo()};bt.appendChild(v);
    if(fl.length){const b=el('button','mini','重送');b.type='button';b.onclick=()=>colPost(it.console,'resend',[colObj(x)],b);bt.appendChild(b)}
    c.appendChild(bt);
    if(COL.open.has(id)){const d=el('div','v46open'),fx=colFull(x,it),fe=(fx.comments||[]).filter(k=>k.new);for(const k of fe.length?fe:(fx.comments||[]).filter(k=>k.role!=='bot').slice(-3))d.appendChild(colComment(k));
      const u=colHttps(fx.url);if(u){const a=el('a','',x.n!=null?'到 GitHub 看這個 PR':'到 Linear 看這張工單');a.href=u;a.target='_blank';a.rel='noopener noreferrer';d.appendChild(a)}c.appendChild(d)}
    box.appendChild(c)}
  const lh=list.querySelector('.lh');if(lh&&lh.nextSibling)list.insertBefore(box,lh.nextSibling);else list.appendChild(box)}
const renderTodo46=renderTodo;
renderTodo=function(){renderTodo46.apply(this,arguments);try{colTodo()}catch(e){}};
function colRerender(){if(S.tab==='home')homeRender();if(S.tab==='todo'){const had=!!$('colTodo');colTodo();if(had&&!$('colTodo'))renderTodo()}}   // 12-14：協作卡全消失時整份重畫，「目前沒有要你處理的事」才會寫回
// 資料經 collab 模組的 API 讀（/__mods/collab/api/data）：沒裝模組的電腦一次都不問（/__mods/list?all=1 看有沒有），
// 還沒產生過資料時 API 回 none——頁面不會因為檔案不在而在主控台出紅字。
let COL_ON=null;
// 12-14 效能第一階段（本人 12:24「提升整個中控台的效能」；總監派）：這份資料每次約 800 KB，原本不管在哪都每 15 秒整包抓。
// 改成只在看得到的時候抓：視窗在前景，而且在總覽分頁，或這個專案的待我處理有協作卡；最多 60 秒一次（來源本身 45～60 秒才查一次外部），
// 切專案、切分頁或切回這個視窗時立刻補抓
function colSeen(){
  if(document.hidden||!S.p)return false;
  if(typeof isMobile==='function'&&isMobile()&&$('app')&&$('app').dataset.m==='chat')return false;
  if(S.tab==='home')return true;
  if(S.tab==='todo')return !COL.okAt||colItems().some(x=>x.console===S.p);
  return false}
function colTick(force){
  if(!colSeen())return;
  const age=Date.now()-(COL.tryAt||0);
  if(force){if(COL.busy)COL.again=true;else colLoad();return}   // 切專案、切分頁、切回視窗：立刻補；正在抓的那次可能是舊的，抓完再補一次
  if(age>=60000)colLoad()}
async function colLoad(){
  if(COL.busy||!S.p)return;COL.busy=true;COL.tryAt=Date.now();
  try{
    if(COL_ON===null){const r=await fetch('/__mods/list?all=1',{cache:'no-store'});const l=r.ok?await r.json():[];COL_ON=Array.isArray(l)&&l.some(m=>m&&m.name==='collab')}
    if(!COL_ON)return;
    const r=await fetch('/__mods/collab/api/data?slim=1&project='+encodeURIComponent(S.p),{cache:'no-store'});   // 12-14：瘦身版約 49 KB（原本 822 KB）；點開一件時再用 colFull 補完整內容
    if(r.status===404){COL.d=null;COL.err='none'}   // 這個專案沒開模組（照舊畫面）
    else{if(!r.ok)throw new Error('http '+r.status);const d=await r.json();
      if(d&&d.none){COL.d=null;COL.err='none'}
      else{if(!d||typeof d!=='object'||!Array.isArray(d.items))throw new Error('bad');COL.d=d;COL.okAt=Date.now();COL.err=''}}}
  catch(e){COL.err=String(e&&e.message||e)}
  finally{COL.busy=false;if(COL.again){COL.again=false;setTimeout(colLoad,0)}}
  const sig=JSON.stringify([COL.err,COL.d&&COL.d.items])+(S.tab==='home'?Math.floor(Date.now()/15000):'');
  if(sig!==COL.sig){COL.sig=sig;colRerender()}}
setTimeout(colLoad,300);setInterval(()=>colTick(false),5000);
document.addEventListener('visibilitychange',()=>{if(!document.hidden)colTick(true)});
{let lastTab='';setInterval(()=>{const k=S.tab+'|'+S.p+'|'+(($('app')||{}).dataset||{}).m;if(k!==lastTab){lastTab=k;colTick(true)}},500)}
