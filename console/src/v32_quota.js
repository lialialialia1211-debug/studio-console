// ======================= v32（12-05 總監派；本人 00:08「額度滿了應該要顯示……我根本無法辨識」）：每一格的額度看得見 =======================
// 資料：home.json 的 quota（home_status.py 每分鐘寫：帳號用量來自各帳號的狀態列，格子的「撞上限」來自該格對話紀錄最後一段）。
// 每格顯示：帳號、這一輪（5 小時，帳號沒回報就用本週）用量、幾點重置；額度用完的格子標「額度用完，幾點恢復」並排到最前面，
// 同帳號的格子一起標。讀不到就寫「讀不到」，資料超過 15 分鐘沒更新就寫是幾點的資料，不拿舊數字當現況。
// 首頁專案卡、專案頁上方的格子列、總監頁「AI 視窗」三處都用同一份判斷（qtPane）。
const QT={d:null,at:'',busy:false};
async function qtLoad(){
  if(QT.busy)return;QT.busy=true;
  try{const r=await fetch('home.json?t='+Date.now(),{cache:'no-store'});if(r.ok){const d=await r.json();QT.d=d&&d.quota||null;QT.u=d&&d.usage||null;QT.at=d&&d.generated_at||''}}
  catch(e){/* 留著上一份；qtPane 會照資料時間標舊 */}
  finally{QT.busy=false}
  qtRepaint();
}
function qtRepaint(){try{pnPaint()}catch(e){}if(S.tab==='home'&&typeof homeRender==='function')homeRender();if(S.tab==='aiwin'&&typeof awRender==='function'&&AW.d)awRender()}
const qtNow=()=>Date.now()/1000;
const qtHM=t=>{const d=new Date(t),n=new Date(),p=v=>String(v).padStart(2,'0');return (d.toDateString()===n.toDateString()?'':(d.getMonth()+1)+'/'+d.getDate()+' ')+p(d.getHours())+':'+p(d.getMinutes())};
const qtStr=s=>s?Date.parse(String(s).replace(' ','T')):NaN;
// 一格的額度狀態：{out:bool, unread:bool, text:畫面上的一句, tip:滑過去看的說明}
function qtPane(pane,account){
  const Q=QT.d;
  if(!Q||!Q.ok)return {unread:true,text:'額度讀不到',tip:'首頁資料裡沒有額度這一塊（home_status 沒在跑或還是舊版）'};
  const P=(Q.panes||{})[pane]||null,accName=(P&&P.account)||account||'';
  const A=Q.accounts&&accName?Q.accounts[accName]:null,now=qtNow(),tip=[];
  const ageMin=Q.at?Math.round((Date.now()-Date.parse(Q.at))/60000):null;
  const stale=ageMin!=null&&ageMin>15?'（'+qtHM(Date.parse(Q.at))+' 的資料）':'';
  // 格子自己的撞上限（含只限某個模型的上限）
  const L=P&&P.limit,Lu=L&&qtStr(L.until);
  if(L&&L.active&&(!Lu||Lu>Date.now()))return {out:true,until:Lu||0,text:'額度用完，'+(Lu?qtHM(Lu)+' 恢復':'恢復時間讀不到')+stale,tip:(L.kind?L.kind+'額度，':'')+qtHM(qtStr(L.at))+' 撞上限（這一格的對話紀錄）'};
  // 帳號用完：同帳號的格子一起標
  const aOld=A&&(!A.updated||now-A.updated>15*60)?'（帳號資料 '+(A.updated?qtHM(A.updated*1000):'時間不明')+'）':'';  // 盤點第 4 件：帳號這條路也看 updated
  if(A&&A.limited&&A.until>now)return {out:true,until:A.until*1000,text:'額度用完，'+qtHM(A.until*1000)+' 恢復'+(stale||aOld),tip:accName+' 的'+A.kind+'額度到 100%（帳號用量，'+qtHM((A.updated||0)*1000)+' 的資料）'};
  let text;
  if(!Q.accounts)text='帳號用量讀不到';
  else if(!A)text=accName?accName+' 用量讀不到':'沒登記帳號';
  else{const five=typeof A.five_pct==='number'&&A.five_resets_at>now,week=typeof A.week_pct==='number'&&A.resets_at>now;
    const old=A.updated&&now-A.updated>15*60?'（'+qtHM(A.updated*1000)+' 的資料）':'';
    text=five?accName+' '+A.five_pct+'%・'+qtHM(A.five_resets_at*1000)+' 重置'+old:week?accName+' 本週 '+A.week_pct+'%・'+qtHM(A.resets_at*1000)+' 重置'+old:accName+' 用量讀不到';
    if(five&&week)tip.push('本週 '+A.week_pct+'%・'+qtHM(A.resets_at*1000)+' 重置')}
  if(P&&!P.read)tip.push('這一格的對話紀錄讀不到：'+(P.why||''));
  if(L&&!L.active||(L&&Lu&&Lu<=Date.now()))return {text:text+stale,was:qtHM(qtStr(L.at))+' 曾額度用完，'+(Lu?qtHM(Lu)+' 已恢復':'已恢復'),tip:tip.join('；')};
  if(P&&!P.read)text+='・這格紀錄讀不到';
  return {text:text+stale,unread:!!(P&&!P.read),tip:tip.join('；')};
}
function qtChip(q,small){const s=el(small?'small':'span','v32q'+(q.out?' out':q.unread?' unread':''),q.text);if(q.tip)s.title=q.tip;return s}
function qtWas(q){return q.was?el('small','v32q was',q.was):null}
// ---- 專案頁上方的格子列（v10）----
// 12-05 本人 00:37「原本這邊就應該縮到最小，就是只顯示一排，點開的時候會顯示更多」：
// 格子列與首頁專案卡預設只有一排摘要（帳號用量；有格子額度用完就紅字寫幾格、幾點恢復），點一下才展開每格明細。
// 展開與否記在這台裝置（console:v32open），預設收起；AI 視窗本來就是明細頁，不摺。
QT.open=(()=>{try{return localStorage.getItem('console:v32open')==='1'}catch(e){return false}})();
function qtToggle(){QT.open=!QT.open;try{localStorage.setItem('console:v32open',QT.open?'1':'0')}catch(e){}qtRepaint()}
// 一排摘要：list＝[{pane,account}]
function qtSum(list,cls){
  const Q=QT.d,box=el('span',cls||'v32sum');
  if(!Q||!Q.ok){box.appendChild(el('span','v32q unread','額度讀不到'));return box}
  const qs=list.map(x=>qtPane(x.pane,x.account)),outs=qs.filter(q=>q.out);
  if(outs.length){const u=outs.map(q=>q.until).filter(Boolean).sort((a,b)=>a-b)[0];
    box.appendChild(el('span','v32q out','額度用完 '+outs.length+' 格'+(u?'，'+qtHM(u)+' 起恢復':'')))}
  const accs=[];for(const x of list){const a=((Q.panes||{})[x.pane]||{}).account||x.account;if(a&&!accs.includes(a))accs.push(a)}
  const now=qtNow(),parts=[];
  for(const a of accs){const A=Q.accounts&&Q.accounts[a];
    if(!A){parts.push(a+' 讀不到');continue}
    const five=typeof A.five_pct==='number'&&A.five_resets_at>now,week=typeof A.week_pct==='number'&&A.resets_at>now;
    const aOld=!A.updated||now-A.updated>15*60?'（'+(A.updated?qtHM(A.updated*1000):'時間不明')+'）':'';
    parts.push(a+' '+(five?A.five_pct+'%'+aOld:week?'本週 '+A.week_pct+'%'+aOld:'讀不到'))}
  if(!Q.accounts)parts.splice(0,parts.length,'帳號用量讀不到');
  if(parts.length)box.appendChild(el('span','v32q',(outs.length?'・':'')+parts.join('・')));
  const ageMin=Q.at?Math.round((Date.now()-Date.parse(Q.at))/60000):null;
  if(ageMin!=null&&ageMin>15)box.appendChild(el('span','v32q unread','（'+qtHM(Date.parse(Q.at))+' 的資料）'));
  box.title=qs.map((q,i)=>list[i].pane+'：'+q.text).join('\n');
  return box}
function qtTg(){const b=el('button','v32tg',QT.open?'收起':'展開各格');b.type='button';b.setAttribute('aria-expanded',String(QT.open));return b}
// 手機上整條都能點（v12 原本的做法）；電腦上點摘要或按鈕。捕獲階段先處理，免得 v12 再切一次
document.addEventListener('click',e=>{const w=e.target.closest&&e.target.closest('#v10pn');if(!w||!w.classList.contains('v32s'))return;
  if(window.matchMedia('(max-width:899px)').matches||e.target.closest('.lb,.v32sum,.v32tg')){e.stopPropagation();qtToggle()}},true);
const pnPaint32=pnPaint;
pnPaint=function(){PN.open=QT.open;pnPaint32();const w=$('v10pn');if(!w||w.hidden)return;const row=w.querySelector('.row');if(!row)return;
  const list=(PN.d&&PN.d.by_project&&PN.d.by_project[S.p])||[],outs=[];
  w.classList.add('v32s');w.classList.toggle('v32c',!QT.open);w.classList.toggle('exp12',QT.open);
  const lb=w.querySelector('.lb');if(lb&&list.length){lb.after(qtSum(list));w.appendChild(qtTg())}
  for(const c of [...row.children]){const pane=(c.title||'').split('：')[0],x=list.find(v=>v.pane===pane);if(!x)continue;
    const q=qtPane(pane,x.account);if(QT.open){c.appendChild(qtChip(q,true));const w2=qtWas(q);if(w2)c.appendChild(w2)}if(q.out){c.classList.add('v32out');outs.push(c)}}
  for(const c of outs.reverse())row.prepend(c)};
// ---- 首頁專案卡（v8）＋最上面一條「額度用完」----
const homeRender32=homeRender;
homeRender=function(){homeRender32();const root=document.querySelector('#pane-home .v8home');if(!root||!HOME.d)return;
  if(HOME.d.quota)QT.d=HOME.d.quota;   // 首頁資料比較新就用首頁的
  const outs=[];
  for(const card of root.querySelectorAll('.v8pcard')){const ps=card.querySelector('.panes');if(!ps)continue;
    const items=(HOME.d.projects&&HOME.d.projects.items||[]).find(p=>p.name===(card.querySelector('.nm span')||{}).textContent);
    const cl=[];
    for(const s of [...ps.children]){const pane=(s.title||'').split('：')[0];if(!pane||!s.title)continue;
      const x=items&&(items.panes||[]).find(v=>v.pane===pane);const q=qtPane(pane,x&&x.account);cl.push({pane,account:x&&x.account});
      if(QT.open){s.appendChild(qtChip(q,true));const w2=qtWas(q);if(w2)s.appendChild(w2)}
      if(q.out){s.classList.add('v32out');ps.prepend(s)}}
    if(cl.length){const r=el('div','v32cs');r.appendChild(qtSum(cl));const t=qtTg();r.appendChild(t);
      r.onclick=e=>{e.stopPropagation();qtToggle()};ps.after(r)}}
  // 最上面一條：所有開著的格子（含總監、產圖工作室這些不在專案卡上的）裡額度用完的
  const BP=HOME.d.panes&&HOME.d.panes.by_project||{};
  for(const [proj,list] of Object.entries(BP))for(const x of list||[]){const q=qtPane(x.pane,x.account);if(q.out)outs.push({pane:x.pane,label:x.label,acc:x.account,q,proj})}
  if(outs.length){const b=el('div','v32top'+(QT.open?'':' v32c'));const u=outs.map(o=>o.q.until).filter(Boolean).sort((x,y)=>x-y)[0];
    const hd=el('div','hd');hd.appendChild(el('b','','額度用完 '+outs.length+' 格'+(u?'，'+qtHM(u)+' 起恢復':'')));hd.appendChild(qtTg());hd.onclick=()=>qtToggle();b.appendChild(hd);
    if(QT.open)for(const o of outs){const r=el('div','r');r.appendChild(el('span','who',(o.proj?o.proj+' ':'')+o.label));r.appendChild(el('span','faint',o.pane+(o.acc?'・'+o.acc:'')));r.appendChild(qtChip(o.q));b.appendChild(r)}
    const h=root.querySelector('.v8hhead');if(h)h.after(b);else root.prepend(b)}};
// ---- 總監頁「AI 視窗」（v22）：每列帳號下面加用量；額度用完的格子排到最上面 ----
const awRender32=awRender;
awRender=function(){awRender32();const r=document.querySelector('.v22aw');if(!r||!AW.d)return;
  const outs=[];
  for(const row of r.querySelectorAll('.row[data-pane]')){const x=AW.d.panes.find(p=>p.pane===row.dataset.pane);if(!x)continue;
    const q=qtPane(x.pane,x.account),acc=row.querySelector('.acc');if(!acc)continue;
    const box=el('div','v32acc');acc.replaceWith(box);box.appendChild(acc);box.appendChild(qtChip(q,true));const w2=qtWas(q);if(w2)box.appendChild(w2);
    if(q.out){row.classList.add('v32out');outs.push(row)}}
  if(outs.length){const hd=r.querySelector('.hd');const g=el('div','grp v32grp','額度用完 '+outs.length+' 格（恢復前派給它的工作不會動）');
    if(hd){hd.after(g);let at=g;for(const row of outs){at.after(row);at=row}}}
  const t=el('div','v32at',QT.d&&QT.d.at?'額度資料 '+qtHM(Date.parse(QT.d.at))+'（每分鐘更新）':'額度讀不到');const sum=r.querySelector('.sum');if(sum)sum.after(t)};
qtLoad();setInterval(()=>{if(!document.hidden)qtLoad()},60000);
document.addEventListener('visibilitychange',()=>{if(!document.hidden)qtLoad()});

// ---- 12-05 盤點第 1 件：對話欄看得到「主企劃那一格額度用完」 ----
// 本人在對話欄送話時，以前只看得到「主企劃視窗在線」「企劃已讀」，那兩個只代表監看程式活著、讀到了，不代表那一格的 AI 能做事。
// 主企劃是哪一格：alive.json 的 pane（console_watch 寫，它就跑在那一格裡）；舊版監看沒寫就從格子列找名字有「主企劃」「主開發」的格（總監專案找「總監」）。
function qtLead(p){
  const d=typeof MON!=='undefined'&&MON.d&&MON.d[p];
  const list=(typeof PN!=='undefined'&&PN.d&&PN.d.by_project&&PN.d.by_project[p])||[];
  const pane=d&&d.alivePane||((list.find(v=>/主企劃|主開發/.test(v.label||''))||(p==='總監'?list.find(v=>v.label==='總監'):null)||{}).pane);
  if(!pane)return null;
  const x=list.find(v=>v.pane===pane)||{};
  return {pane,label:x.label||pane,q:qtPane(pane,x.account)};
}
const v8Paint32=v8Paint;
v8Paint=function(){v8Paint32();const st=$('v8st');if(!st||st.hidden||!S.p)return;
  st.classList.remove('v32o');const L=qtLead(S.p);if(!L)return;
  if(L.q.out){st.classList.add('v32o');st.title=L.pane+'：'+(L.q.tip||'');st.appendChild(document.createTextNode('・但'+L.q.text.replace(/^額度用完/,'額度用完')))}
  else if(L.q.unread&&(!QT.d||!QT.d.ok))st.appendChild(document.createTextNode('・額度讀不到'))};
const receipts32=receipts;
receipts=function(){receipts32();const L=S.p&&qtLead(S.p);if(!L||!L.q.out)return;
  for(const n of S.bossNodes||[])if(n.el.classList.contains('read')){n.el.textContent='企劃已讀，但那格'+L.q.text;n.el.classList.add('v32o')}};
// v17_signals.js:25 換掉 monPaint 時沒有接上 v8_skin.js:26 掛的 v8Paint，對話欄頂端「主企劃視窗在線／離線」載入後就不再更新（多半一直藏著）；這裡接回來
const monPaint32=monPaint;
monPaint=function(){monPaint32();try{v8Paint()}catch(e){}try{qtMonBtn()}catch(e){}};
// ---- 12-05 盤點第 2 件：任務監控看負責那一格的額度；讀不到任務清單不說「無任務」 ----
// 每件執行中／卡住的工作，用 monPaneOf 對到負責的格子（對不到就當主企劃那格），那格額度用完就在卡片上紅字寫出來；頂端按鈕也算進去。
function qtTaskPane(s,t){const pn=typeof monPaneOf==='function'?monPaneOf(s.p.path,t.owner):null;
  if(pn)return {pane:pn.pane,label:pn.label,q:qtPane(pn.pane,pn.account)};
  const L=qtLead(s.p.path);return L&&(!t.owner||/主企劃|主開發/.test(t.owner))?L:null}
const monCard32=monCard;
monCard=function(s,t){const c=monCard32(s,t);
  if(t&&['doing','replied','blocked'].includes(t.state)){const x=qtTaskPane(s,t);
    if(x&&x.q.out){c.classList.add('late');const n=el('div','monnote v32mq',x.label+' '+x.q.text+'；恢復前這件不會動');n.title=x.pane+'：'+(x.q.tip||'');c.insertBefore(n,c.querySelector(':scope>.monfoot2'))}}
  return c};
function qtMonBtn(){const b=$('monBtn');if(!b||typeof monAll!=='function')return;const {list}=monAll();
  let outs=0,errs=0;for(const s of list){if(s.err)errs++;for(const t of s.doing.concat(s.blocked)){const x=qtTaskPane(s,t);if(x&&x.q.out)outs++}}
  if(!outs&&!errs)return;
  const sp=b.querySelector('span');if(!sp)return;
  const add=[outs?outs+' 件的負責格額度用完':'',errs?errs+' 案任務讀不到':''].filter(Boolean).join('・');
  const idle=b.classList.contains('idle');
  if(idle){b.classList.remove('idle');b.classList.add('warn');sp.textContent='';sp.appendChild(el('span','mfull',add));sp.appendChild(el('span','mshort',outs?'額度用完 '+outs:'讀不到'))}
  else{const f=sp.querySelector('.mfull');if(f)f.textContent+='・'+add}
  b.title+=(b.title?'\n':'')+add}

const qtRepaint32b=qtRepaint;
qtRepaint=function(){qtRepaint32b();try{v8Paint();receipts()}catch(e){}};
