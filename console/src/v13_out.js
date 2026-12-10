
// ======================= v13（12-03 本人通過示意）：總監頁「對外」分頁＋總覽右欄小卡 =======================
// 資料都來自 home.json：routine（今天的固定工作）、growth（各平台，一個 section 一個平台，照重要程度排）
PANES.push('out');
{const tabs=$('tabs'),stage=document.querySelector('.stage');
 const b=el('button','tab','每日工作');   // 12-08 本人 15:35：分頁名「對外」改「每日工作」；代號 out 不變，舊網址 #t=out 照樣開
 b.dataset.tab='out';b.setAttribute('role','tab');b.hidden=true;b.onclick=()=>setTab('out');
 const a=tabs.querySelector('[data-tab="log"]')||tabs.querySelector('[data-tab="todo"]');a.before(b);
 const p=el('div','pane flush');p.id='pane-out';stage.appendChild(p)}
const OUT_LB={done:'已做',skip:'不用做',wait:'還沒到',due:'到點了',late:'逾時'};
// 盤點第 10 件（總監 12-05）：狀態照「頁面現在的時間」重算（home_status 停了，還沒到也會變到點了／逾時），並標資料時間。
// 已做／不用做是記錄，不重算；資料不是今天的就不重算，直接寫是哪一天的。
function outItems(R){
  const it=R&&R.ok&&Array.isArray(R.items)?R.items:[];
  const now=new Date(),td=now.getFullYear()+'-'+String(now.getMonth()+1).padStart(2,'0')+'-'+String(now.getDate()).padStart(2,'0');
  if(!R||R.day!==td)return it;
  return it.map(x=>{if(x.status!=='wait'&&x.status!=='due'&&x.status!=='late')return x;
    const m=/^(\d{1,2}):(\d{2})$/.exec(x.slot||'');if(!m)return x;
    const at=new Date(now.getFullYear(),now.getMonth(),now.getDate(),+m[1],+m[2]).getTime(),g=(+x.grace>=0?+x.grace:45)*60000;
    const st=Date.now()<at?'wait':Date.now()<at+g?'due':'late';return st===x.status?x:Object.assign({},x,{status:st})})
}
function outAge(R){  // 回 {txt, old}：資料時間；超過 3 分鐘（狀態迴圈每分鐘寫一次）算停了
  const at=(R&&R.at)||(HOME.d&&HOME.d.generated_at),t=Date.parse(at||'');if(!isFinite(t))return null;
  const now=new Date(),td=now.getFullYear()+'-'+String(now.getMonth()+1).padStart(2,'0')+'-'+String(now.getDate()).padStart(2,'0');
  const other=R&&R.day&&R.day!==td,old=Date.now()-t>180000;
  return {old:old||other,txt:other?'這是 '+R.day.slice(5)+' 的排程，資料停在 '+fmtT(at)+'，今天的還沒讀到':old?'資料時間 '+fmtT(at)+'，之後沒更新；還沒做的照現在時間重算':'資料時間 '+fmtT(at)}
}
function outPaintTab(){const t=document.querySelector('.tab[data-tab="out"]');if(t)t.hidden=!hasHome()}
function outRender(){
  const pane=$('pane-out');if(!pane)return;
  const old=pane.querySelector('.v13out'),sc=old?old.scrollTop:0;
  const root=el('div','v13out'),d=HOME.d,R=d&&d.routine,G=d&&d.growth;
  const c1=el('section','v13col'),c2=el('section','v13col');
  c1.appendChild(el('h3','v8h3','今天的排程'));
  if(R&&R.ok&&Array.isArray(R.items)&&R.items.length){
    const ag=outAge(R);if(ag)c1.appendChild(el('div','v36age'+(ag.old?' old':''),ag.txt));
    for(const x of outItems(R)){const r=el('div','v13r '+x.status);r.appendChild(el('span','t',x.slot));r.appendChild(el('span','ti',x.name));r.appendChild(el('b','',OUT_LB[x.status]||x.status));
      if(x.note)r.appendChild(el('div','nt',x.note));c1.appendChild(r)}
    c1.appendChild(el('div','v8foot','電腦排程到點自動交給社群小格做；45 分鐘沒做完會在對話裡通知'));
  }else noData(c1,R&&R.ok===false?'讀不到排程（'+(R.error||'原因不明')+'），'+lastTxt(R):lastTxt(R));
  const ex=G&&Array.isArray(G.experiments)?G.experiments.filter(x=>x&&typeof x==='object'):[];
  if(ex.length){c1.appendChild(el('h3','v8h3 v13gap','短影片實驗'));
    for(const x of ex){const r=el('div','v13r v13x');/* v13x：手機上結果放到標題下一行（12-05，長結果把標題擠成一字一行） */r.appendChild(el('span','t',String(x.date||'')));r.appendChild(el('span','ti',String(x.bet||'')));r.appendChild(el('b','',String(x.result||'等數字')));
      if(x.note)r.appendChild(el('div','nt',String(x.note)));c1.appendChild(r)}}
  c2.appendChild(el('h3','v8h3','各平台'));
  if(G&&G.ok&&Array.isArray(G.sections)&&G.sections.length){
    G.sections.forEach((s,i)=>{if(!s||typeof s!=='object')return;
      const dt=el('details','v13pf'),sm=el('summary');if(i===0&&innerWidth>720)dt.open=true;
      sm.appendChild(el('span','nm',String(s.title||'')));if(s.value)sm.appendChild(el('b','',String(s.value)));
      if(s.sub)sm.appendChild(el('small','',String(s.sub)));dt.appendChild(sm);
      const bd=el('div','bd');
      for(const r of (Array.isArray(s.rows)?s.rows:[])){if(!r||typeof r!=='object')continue;
        const row=el('div','v9gr'),top=el('div','a');top.appendChild(el('span','l',String(r.label||'')));
        const v=String(r.value==null?'':r.value).trim();top.appendChild(el('b',v?'':'none',v||'沒有資料'));
        const tr={up:['▲','up','上升'],down:['▼','down','下降'],flat:['－','flat','持平']}[r.trend];
        if(tr){const a=el('span','tr '+tr[1],tr[0]);a.title=tr[2];top.appendChild(a)}
        row.appendChild(top);if(r.note)row.appendChild(el('div','nt',String(r.note)));bd.appendChild(row)}
      if(!bd.children.length)bd.appendChild(el('div','v8foot','沒有更細的資料'));
      dt.appendChild(bd);c2.appendChild(dt)});
    const ns=Array.isArray(G.notes)?G.notes.filter(x=>typeof x==='string'&&x.trim()):[];
    if(ns.length){const ul=el('ul','v9gn');for(const x of ns)ul.appendChild(el('li','',x));c2.appendChild(ul)}
    c2.appendChild(el('div','v8foot',G.updated?'數字讀取於 '+G.updated:'沒有寫資料時間'));
  }else noData(c2,lastTxt(G));
  root.appendChild(c1);root.appendChild(c2);pane.replaceChildren(root);root.scrollTop=sc;
}
const setTab13=setTab;
setTab=function(t,k){if(t==='out'&&!hasHome())t='todo';setTab13(t,k);outPaintTab();if(t==='out')outRender()};
const switch13=switchProject;
switchProject=function(path){switch13(path);outPaintTab();if(S.tab==='out'&&!hasHome())setTab('todo')};
// 總覽右欄：固定工作八列＋網站與社群九列 → 一張小卡（點了進「每日工作」）；「總監正在做」留在右欄
const homeRender13=homeRender;
homeRender=function(){
  homeRender13();outPaintTab();
  const root=document.querySelector('#pane-home .v8home');if(!root)return;
  const sc=root.scrollTop,d=HOME.d,R=d&&d.routine,rt=root.querySelector('.v12rt'),gw=root.querySelector('.v9grow');
  const card=el('button','v13card');card.type='button';card.onclick=()=>setTab('out');
  const it=outItems(R);
  const n=k=>it.filter(x=>x.status===k).length,late=n('late'),due=n('due');
  card.appendChild(el('b','','每日工作'));
  card.appendChild(el('em',late?'bad':'',it.length?('今天 '+it.length+' 項，已做 '+n('done')+(due?'，進行中 '+due:'')+'，逾時 '+late):R&&R.ok===false?'讀不到排程（'+(R.error||'原因不明')+'）':'沒有排程資料'));
  const last=it.filter(x=>x.status==='done').pop(),next=it.find(x=>x.status==='wait'||x.status==='due');
  card.appendChild(el('small','',(last?'最近：'+last.slot+' '+last.name:'今天還沒有做完的項目')+(next?'　下一項：'+next.slot+' '+next.name:'')));
  const dots=el('div','dots');for(const x of it){const u=el('u',x.status);u.title=x.slot+' '+x.name+'：'+(OUT_LB[x.status]||x.status);dots.appendChild(u)}card.appendChild(dots);
  if(late)card.classList.add('late');
  {const ag=outAge(R);if(ag){const s=el('small','v36age'+(ag.old?' old':''),ag.txt);card.appendChild(s)}}
  const doing=gw&&gw.querySelector('.v9doing');
  const anchor=rt||gw;if(anchor)anchor.before(card);else{const side=root.querySelector('.v8hside');if(side)side.appendChild(card)}
  if(doing){const s=el('section','v9grow');s.appendChild(doing);card.after(s)}
  if(rt)rt.remove();if(gw)gw.remove();
  root.scrollTop=sc;
};
const homeLoad13=homeLoad;
homeLoad=async function(){await homeLoad13();if(S.tab==='out')outRender()};
outPaintTab();
// 12-04 工作單 06（本人14:51「總監這格不需要美術資產 可以拿掉」）：總監頁（有總覽的專案）不顯示美術資產分頁，功能不刪，其他專案照舊；要切過去時改回總覽
// 12-04 15:11 本人「那邊也不需要美術資產」：總監底下的子對話（projects.json 有 parent）也不顯示；沒有總覽的頁面改回待我處理
const noAssets=()=>!!(PROJ&&(PROJ.home||PROJ.parent));
function assetsPaintTab(){const off=noAssets();document.querySelectorAll('.tab[data-tab="assets"],#bottom button[data-m="assets"]').forEach(b=>b.hidden=off)}
const setTab06=setTab;
setTab=function(t,k){if(noAssets()&&(t==='assets'||(t==='data'&&S.dataMode==='assets')))t=hasHome()?'home':'todo';setTab06(t,k);assetsPaintTab()};
const switch06=switchProject;
switchProject=function(path){switch06(path);assetsPaintTab();if(noAssets()&&S.tab==='data'&&S.dataMode==='assets')setTab(hasHome()?'home':'todo')};
assetsPaintTab();
