// ======================= v33（12-05）：版面二選一「原本的／蘋果風」（本人 00:21 卡片選「方向對，照這個做」；總監派，小步走） =======================
// 第一小步：頂端導覽（每一頁共用）＋總覽分頁。其他分頁在蘋果風下維持現有版面，只吃同一套頂端導覽。
// 設定記在這台裝置（CFG.layout，預設 orig）。選「原本的」時根節點不掛 data-layout，v33_apple.css 一條都不生效、這裡加的元素都藏著。
// 蘋果風一定配深色或淺色：外觀選「原本的」時用深色；深淺與跟隨系統照 v28。資料只讀 home.json（跟原本的總覽同一份），不加示範資料。
function layoutWant(){return CFG.layout==='apple'?'apple':'orig'}
function layoutAttr(){const r=document.documentElement;if(layoutWant()==='apple'){if(r.dataset.layout!=='apple')r.dataset.layout='apple'}else if(r.dataset.layout)delete r.dataset.layout}
layoutAttr();  // 一載入就掛上，頂端導覽第一次畫出來就是對的版面
const themeWant33=themeWant;
themeWant=function(){const t=themeWant33();return layoutWant()==='apple'&&t==='orig'?'dark':t};
const cfgApply33=cfgApply;
cfgApply=function(){const was=document.documentElement.dataset.layout||'';layoutAttr();cfgApply33();
  if((document.documentElement.dataset.layout||'')!==was){alMenu(false);if(S.tab==='home'&&typeof homeRender==='function')homeRender()}};

// ---- 手機頂端：說明、設定、外觀、連線收進「⋯」選單；離線數留在外面 ----
{const top=document.querySelector('.top'),cfgB=$('cfg');
 if(top&&cfgB){const b=el('button','mini','⋯');b.id='alMenu';b.type='button';b.setAttribute('aria-label','選單：說明、設定、連線狀態');b.setAttribute('aria-expanded','false');
   b.onclick=e=>{e.stopPropagation();alMenu(!top.classList.contains('alopen'))};top.appendChild(b);
   document.addEventListener('click',e=>{if(top.classList.contains('alopen')&&!e.target.closest('#helpLink,#cfg,#conn,#alMenu'))alMenu(false)});
   for(const id of ['helpLink','cfg'])($(id)||{}).addEventListener&&$(id).addEventListener('click',()=>alMenu(false))}}
function alMenu(on){const top=document.querySelector('.top'),b=$('alMenu');if(!top||!b)return;top.classList.toggle('alopen',!!on);b.setAttribute('aria-expanded',String(!!on))}

// ---- 設定視窗：在「外觀」那一列後面加「版面」 ----
const openSettings33=openSettings;
openSettings=function(){
  openSettings33();
  const th=[...document.querySelectorAll('.srow')].find(r=>r.firstChild&&r.firstChild.textContent==='外觀');if(!th)return;
  const r=el('div','srow');r.appendChild(el('span','','版面'));
  const s=el('span','seg'),cur=layoutWant();
  for(const [v,t] of [['orig','原本的'],['apple','蘋果風']]){
    const b=el('button',v===cur?'on':'',t);b.type='button';
    b.onclick=()=>{CFG.layout=v;cfgSave();s.querySelectorAll('button').forEach(x=>x.classList.toggle('on',x===b))};s.appendChild(b)}
  r.appendChild(s);
  const anchor=th.nextElementSibling&&th.nextElementSibling.classList.contains('v28note')?th.nextElementSibling:th;anchor.after(r);
  r.after(el('div','v28note','蘋果風目前換了頂端導覽和總覽，其他分頁先維持原本的版面。蘋果風搭配深色、淺色或跟隨系統；外觀選「原本的」時用深色。'));
};
{const g=$('cfg');if(g)g.onclick=openSettings}

// ---- 總覽：蘋果風多兩塊（等你決定的各案小卡、各格狀態表）；原本各塊全部保留，只換樣式 ----
const AL_ST={busy:['工作中','ok'],idle:['閒著',''],shell:['待命','blue'],waiting:['等指示','wait'],error:['上一輪沒正常結束','no']};  // 盤點第 7 件：等指示獨立顏色
const homeRender33=homeRender;
homeRender=function(){
  homeRender33();
  if(layoutWant()!=='apple')return;
  const root=document.querySelector('#pane-home .v8home'),d=HOME.d;if(!root||!d)return;  // 讀不到 home.json 時只留原本那行「總覽資料抓不到」
  const items=(d.projects&&d.projects.ok&&d.projects.items)||[];
  // 一、等你決定：每個有待處理的專案一張小卡（件數與狀態都來自 home.json）
  const hero=root.querySelector('.v28hero');
  if(hero){const wait=items.filter(p=>p.waiting>0);
    if(wait.length){const q=el('div','alq');
      for(const p of wait){const t=PROJECTS.find(x=>x.path===p.console),c=el('button','alqc');c.type='button';c.style.setProperty('--c',p.color||'#737d8d');
        const k=el('span','k');k.appendChild(el('i'));k.appendChild(el('b','',p.name||p.key));k.appendChild(el('em','',p.waiting+' 件等你'));c.appendChild(k);
        if(p.status)c.appendChild(el('span','s',p.status));
        if(t)c.onclick=()=>v28OpenFirst(t.path);else c.disabled=true;
        q.appendChild(c)}
      hero.appendChild(q)}}
  // 二、各格狀態：home.json 的 panes.by_project，全部格子一張表
  const P=d.panes,main=root.querySelector('.v8hmain');if(!main)return;
  const sec=el('section','alpanes');
  const all=[];if(P&&P.ok&&P.by_project)for(const [k,list] of Object.entries(P.by_project))for(const x of list||[])all.push(Object.assign({proj:k},x));
  const cnt=s=>all.filter(x=>x.state===s).length;
  sec.appendChild(el('h3','v8h3','各格狀態'));
  if(!all.length){noData(sec,lastTxt(P))}
  else{
    sec.appendChild(el('p','lead','共 '+all.length+' 格：工作中 '+cnt('busy')+'・待命 '+cnt('shell')+'・閒著 '+cnt('idle')+(cnt('waiting')?'・等指示 '+cnt('waiting'):'')+(cnt('error')?'・沒正常結束 '+cnt('error'):'')+'。上次更新 '+fmtT(P.at)));
    // 12-05 合併時接上 v32 額度（本人 00:37「只顯示一排，點開顯示更多」）：預設一排摘要，展開才有整張表，表多一欄「額度」，用完的排最前面
    const QQ=typeof qtPane==='function';
    if(QQ){const r=el('div','alqsum');r.appendChild(qtSum(all.map(x=>({pane:x.pane,account:x.account}))));r.appendChild(qtTg());r.onclick=()=>qtToggle();sec.appendChild(r)}
    if(QQ&&!QT.open){const foot=main.querySelector('.v8foot');if(foot)foot.after(sec);else main.appendChild(sec);return}
    const tb=el('table','altb'),hd=el('tr');for(const h of ['格子','專案','狀態','帳號・模型'].concat(QQ?['額度']:[]))hd.appendChild(el('th','',h));const th=el('thead');th.appendChild(hd);tb.appendChild(th);
    const body=el('tbody'),ord={waiting:0,busy:1,error:2,shell:3,idle:4};  // 盤點第 7 件：等指示排最前
    const nm=k=>{const p=items.find(x=>x.key===k||x.console===k);return p?(p.name||p.key):k};
    const qo=x=>QQ&&qtPane(x.pane,x.account).out?0:1;
    all.sort((a,b)=>qo(a)-qo(b)||(ord[a.state]??9)-(ord[b.state]??9));
    for(const x of all){const tr=el('tr'),st=AL_ST[x.state]||[x.state||'不明',''];
      tr.appendChild(el('td','l',x.label||x.pane));tr.appendChild(el('td','p',nm(x.proj)));
      const c=el('td','s');c.appendChild(el('span','alchip '+st[1],st[0]+(x.idle_min!=null&&x.state!=='busy'?'・'+x.idle_min+' 分':'')));tr.appendChild(c);
      tr.appendChild(el('td','a',[x.account,x.model,x.reported_at?'回報 '+Math.max(0,Math.round((Date.now()/1000-x.reported_at)/60))+' 分前':''].filter(Boolean).join('・')||'—'));  // 12-05 C8：橋樑模式才有 reported_at（最後傳話或狀態檔更新）
      if(QQ){const q=qtPane(x.pane,x.account),td=el('td','q');td.appendChild(qtChip(q,true));const w2=qtWas(q);if(w2)td.appendChild(w2);tr.appendChild(td);if(q.out)tr.classList.add('v32out')}
      body.appendChild(tr)}
    tb.appendChild(body);const w=el('div','alcard');w.appendChild(tb);sec.appendChild(w)}
  // 放在「進行中的專案」那一塊後面（v8foot 是那一塊的結尾；沒有就放最後）
  const foot=main.querySelector('.v8foot');if(foot)foot.after(sec);else main.appendChild(sec);
};
