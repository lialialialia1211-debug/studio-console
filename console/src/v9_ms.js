
// ======================= v9（12-01 測試）：里程碑列、首頁專案卡的里程碑條、總覽「網站與社群」 =======================
// 里程碑：<專案>/控制台/data/milestones.json（console_milestone.py 寫）；沒有這個檔整條不顯示。頁面只讀、不新增伺服器端點。
// 總覽：網址帶 ?home=xxx.json 時改讀那份（測試用），沒帶就讀 home.json。growth＝home_growth.json 原樣；沒有就寫「沒有資料」。
// 12-05 修「里程碑有時候會不見」：以前讀一次失敗（伺服器重開、手機切回來網路還沒好、檔案正在被換掉時伺服器回 404）就把整條藏起來。
// 現在每個專案記住最後一份讀到的；讀不到新的就照舊顯示並標「HH:MM 的資料，現在讀不到」，只有讀到的檔案本身說沒有里程碑才收起來。
const MS={d:null,p:'',open:false,busy:false,cache:{},err:''};
const MS_ST={doing:'進行中',todo:'還沒開始',done:'完成'};
const msDay=s=>{const m=/^\d{4}-(\d{2})-(\d{2})$/.exec(s||'');return m?(+m[1])+'/'+(+m[2]):''};
function msCalc(m){
  const it=Array.isArray(m.items)?m.items.filter(x=>x&&typeof x.t==='string'):[];
  if(!it.length)return {n:m.state==='done'?1:0,t:1,has:false,pct:m.state==='done'?100:0};
  const n=it.filter(x=>x.done===true).length;return {n,t:it.length,has:true,pct:Math.round(100*n/it.length)};
}
function msCur(ms){return ms.find(m=>m.state==='doing')||ms.find(m=>m.state==='todo')||ms[ms.length-1]}
function msOk(d){return !!(d&&typeof d==='object'&&Array.isArray(d.milestones)&&d.milestones.length&&d.milestones.every(m=>m&&typeof m==='object'&&typeof m.name==='string'&&m.name.trim()))}
function msBar(pct){const b=el('span','v9bar');const i=el('i');i.style.width=Math.max(0,Math.min(100,pct))+'%';b.appendChild(i);return b}
{const w=el('div','v9ms');w.id='v9ms';w.hidden=true;$('tabs').after(w);
 document.addEventListener('mousedown',e=>{if(MS.open&&!w.contains(e.target)){MS.open=false;msPaint()}});
 document.addEventListener('keydown',e=>{if(e.key==='Escape'&&MS.open){MS.open=false;msPaint()}});}
// 12-05 總監（新電腦主控台 0 紅字）：home.json 的 data_files 寫了每個專案 milestones.json／links.json 在不在。
// 寫「不在」就不去讀（不會 404）；home.json 第一次還沒讀完就先等、讀完再補；讀不到 home.json（沒跑首頁狀態）或舊版沒有這欄就照舊直接讀。
// 回 true／false；null＝不知道（照舊直接讀）；undefined＝home.json 第一次還沒讀完（先等）
// home.json 超過兩輪（150 秒，首頁狀態每 60 秒寫一次）沒更新＝首頁狀態停了，之後新建的檔它不會知道：退回直接讀（寧可多一個 404）
const DATA_STALE_SEC=150;
function dataHas(p,k){if(!HOME.d)return HOME.err?null:undefined;const f=HOME.d.data_files;if(!f||!f.ok||!f.items)return null;
  const ts=+HOME.d.generated_ts||0;if(!ts||Date.now()/1000-ts>DATA_STALE_SEC)return null;
  const x=f.items[p];return x&&k in x?!!x[k]:null}
async function msLoad(){
  const p=S.p;if(!p||MS.busy)return;
  const has=dataHas(p,'milestones');
  if(has===undefined){MS.wait=true;return}   // home.json 還沒讀到：讀到後 homeLoad 會再叫一次
  if(has===false){MS.cache[p]=null;MS.err='';MS.d=null;MS.p=p;msPaint();return}   // 這個專案沒有里程碑檔：跟讀到「沒有」一樣收起來
  MS.busy=true;let d=null;
  let err='';
  try{const r=await fetch('/'+enc(p)+'/'+enc(CONSOLE)+'/data/milestones.json?t='+Date.now(),{cache:'no-store'});if(r.ok)d=await r.json();else err='http '+r.status}catch(e){err=String(e&&e.message||e)}
  finally{MS.busy=false}
  if(p!==S.p)return;
  if(!err){MS.cache[p]=msOk(d)?{d,at:Date.now()}:null;MS.err=''}
  else MS.err=err;
  const c=MS.cache[p];MS.d=c?c.d:null;MS.p=p;msPaint();
}
function msPaint(){
  const w=$('v9ms');if(!w)return;
  const d=MS.d;w.textContent='';
  if(!d||MS.p!==S.p){w.hidden=true;return}
  w.hidden=false;
  const ms=d.milestones,cur=msCur(ms),c=msCalc(cur),allDone=ms.every(m=>m.state==='done');
  const h=el('button','v9msh');h.type='button';h.setAttribute('aria-expanded',String(MS.open));h.title='點開看全部里程碑';
  h.appendChild(el('span','lb',allDone?'里程碑全部完成':cur.state==='doing'?'進行中的里程碑':'下一個里程碑'));
  h.appendChild(el('span','nm',cur.name));
  h.appendChild(el('span','fr',c.has?c.n+'/'+c.t:MS_ST[cur.state]||''));
  h.appendChild(msBar(c.pct));
  h.appendChild(el('span','pc',c.pct+'%'));
  if(cur.target)h.appendChild(el('span','tg','目標 '+msDay(cur.target)));
  const cc=MS.cache[S.p];
  if(MS.err&&cc){const t=new Date(cc.at),z=v=>String(v).padStart(2,'0');const o=el('span','tg',z(t.getHours())+':'+z(t.getMinutes())+' 的資料，現在讀不到');o.title=MS.err;h.appendChild(o)}
  h.appendChild(el('span','cv',MS.open?'▴':'▾'));
  h.onclick=()=>{MS.open=!MS.open;msPaint()};
  w.appendChild(h);
  if(!MS.open)return;
  const P=el('div','v9msp');
  for(const m of ms){
    const k=msCalc(m),s=el('section','v9mss'+(m===cur?' cur':''));
    const t=el('div','mt');t.appendChild(el('b','st '+(MS_ST[m.state]?m.state:''),MS_ST[m.state]||'?'));t.appendChild(el('span','mn',m.name));
    t.appendChild(el('span','mp',(k.has?k.n+'/'+k.t+'・':'')+k.pct+'%'+(m.target?'・目標 '+msDay(m.target):'')));s.appendChild(t);
    s.appendChild(msBar(k.pct));
    const it=Array.isArray(m.items)?m.items.filter(x=>x&&typeof x.t==='string'):[];
    if(it.length){const ul=el('ul');for(const x of it){const li=el('li',x.done===true?'ok':'');li.appendChild(el('i','',x.done===true?'✓':''));li.appendChild(document.createTextNode(x.t));ul.appendChild(li)}s.appendChild(ul)}
    else s.appendChild(el('div','v9faint','沒有列項目（'+(m.state==='done'?'完成算 100%':'還沒完成算 0%')+'）'));
    P.appendChild(s);
  }
  P.appendChild(el('div','v9faint','完成 '+ms.filter(m=>m.state==='done').length+'／'+ms.length+' 個里程碑'+(d.updated?'・更新於 '+d.updated:'')));
  w.appendChild(P);
}
const switch9=switchProject;
switchProject=function(path){if(path===S.p)return;const c=MS.cache[path];MS.d=c?c.d:null;MS.p=path;MS.err='';MS.open=false;switch9(path);msPaint();msLoad()};
setInterval(()=>{if(S.p&&!document.hidden&&!MS.open)msLoad()},30000);
document.addEventListener('visibilitychange',()=>{if(!document.hidden&&S.p)msLoad()});

// ---- 總覽：資料來源（?home=）、專案卡的里程碑條、右欄「網站與社群」 ----
const HOME_SRC=(()=>{try{const q=new URLSearchParams(location.search).get('home');return q&&/^[\w.-]+\.json$/.test(q)?q:'home.json'}catch(e){return 'home.json'}})();
homeLoad=async function(){
  if(HOME.busy)return;HOME.busy=true;
  // 12-05 新裝（架構格回報、總監派）：剛啟動半分鐘內 home.json 還沒產生（404）。這次載入後從沒讀到過時算「準備中」：
  // 不出紅條、首頁寫中性的一句、每 5 秒重試；曾經讀到過之後才失敗，照舊是真的斷線（紅條＋資料時間）
  let st=0;
  try{const r=await fetch(HOME_SRC+'?t='+Date.now(),{cache:'no-store'});st=r.status;if(!r.ok)throw new Error('http '+r.status);
    const d=await r.json();if(!d||typeof d!=='object')throw new Error('bad');HOME.d=d;HOME.okAt=Date.now();HOME.err='';HOME.warming=false}
  catch(e){HOME.err=String(e&&e.message||e);HOME.warming=!HOME.d&&st===404}
  finally{HOME.busy=false}
  if(MS.wait){MS.wait=false;msLoad()}   // 等 home.json 的里程碑與 links.json（讀到或確定讀不到都補一次）
  if(typeof lkRetry==='function')lkRetry();
  if(HOME.warming){clearTimeout(HOME.warmT);HOME.warmT=setTimeout(()=>{if(HOME.warming)homeLoad()},5000)}
  memWarn();
  if(S.tab==='home')homeRender();
};
// 開工清單 B13：一般記憶體快滿時，不管在哪一頁，分頁列下面都亮一條。
// 盤點第 5 件（總監 12-05）：資料舊於三分鐘不再整條收掉（監看一停，正在亮的警示反而消失）；改寫「監看停了，HH:MM 起沒更新」，
// 停之前已經在亮的警示照樣列出、前面標「停之前」，不當成現況。
{const w=el('div','v13mem');w.id='v13mem';w.hidden=true;w.setAttribute('role','alert');$('tabs').after(w)}
function memWarn(){
  const w=$('v13mem');if(!w)return;const M=HOME.d&&HOME.d.machine,B=HOME.d&&HOME.d.backup;
  const fresh=x=>x&&x.at&&Date.now()-new Date(x.at).getTime()<180000;
  const gen=HOME.d&&(HOME.d.generated_at||(M&&M.at)||(B&&B.at));
  const stale=HOME.d?!fresh({at:gen}):!!HOME.err&&!HOME.warming;  // 新裝剛啟動、還沒產生 home.json：準備中，不是斷線（12-05）
  const lines=[];
  if(M&&M.ok&&M.ram_alert){
    const top=Array.isArray(M.ram_top)?M.ram_top.map(x=>x.name+' '+x.gb+' GB'+(x.count>1?'（'+x.count+' 個）':'')).join('、'):'';
    lines.push('這台電腦的記憶體快滿了：用了 '+M.ram_used_gb+'／'+M.ram_total_gb+' GB（'+M.ram_pct+'%）'+(top?'。佔最多的是 '+top:''))}
  // 工作單 02 甲：超過 36 小時沒有成功的備份，或上次失敗，同一條再加一行
  if(B&&B.ok){
    if('run_alert' in B?B.run_alert:B.alert){
      const err=B.last_failed&&B.last_error?'。上次錯誤：'+String(B.last_error).slice(0,80):'';
      lines.push((typeof B.hours==='number'?'已經 '+Math.floor(B.hours)+' 小時沒有成功的備份':'還沒有成功的備份')+err)}
    // 工作單 04：快照總佔用超過上限，或 D 槽剩餘太少
    if(B.space_alert)lines.push('備份空間：'+String(B.space_alert).slice(0,120))}
  // 12-07 總監（網站入口切換補件三）：數值表的試玩版本檔（numbers_apply.live_version）不合規定會被當作沒設定；
  // 以前只在數值表頁、自動模式才看得到，現在不管在哪一頁都亮一行
  const NL=HOME.d&&HOME.d.numbers_live;
  if(NL&&NL.ok&&Array.isArray(NL.bad))for(const b of NL.bad.slice(0,5))
    lines.push('數值表「'+String(b.project||'').slice(0,30)+'」的試玩版本檔設定沒有作用：'+String(b.why||'').slice(0,140));
  if(stale){
    for(let i=0;i<lines.length;i++)lines[i]='停之前：'+lines[i];
    lines.unshift(gen?'監看停了，'+fmtT(gen)+' 起沒更新（記憶體、備份的警示不會再變）':'首頁資料讀不到（'+String(HOME.err||'').slice(0,60)+'），記憶體、備份的警示看不到')}
  // 總監 12-04 裁決：手機上只顯示一行、點一下展開；有警示時手機底部「舞台」鈕亮紅點（對話畫面也看得到有事）
  const more=el('span','v13more',lines.length>1?'共 '+lines.length+' 條・展開':'展開');
  w.replaceChildren(...lines.map(t=>el('div','',t)),more);
  w.hidden=!lines.length;
  if(!w.dataset.v13tap){w.dataset.v13tap='1';w.addEventListener('click',()=>w.classList.toggle('open'))}
  if(lines.length)requestAnimationFrame(()=>{const f=w.firstElementChild;more.hidden=!(lines.length>1||(f&&f.scrollWidth>f.clientWidth+1))});
  const st=document.querySelector('#bottom .v8b[data-v8="stage"]');if(st)st.classList.toggle('v13dot',lines.length>0);
}
const homeRender8=homeRender;
homeRender=function(){
  const old=document.querySelector('#pane-home .v8home'),sc=old?old.scrollTop:0;
  homeRender8();
  const root=document.querySelector('#pane-home .v8home');if(!root)return;
  const d=HOME.d,P=d&&d.projects;
  // 整理（開工清單 P1 第一小步）：放錯位置的東西只列出來，沒有按鈕；沒東西整塊不出現
  {const T=d&&d.tidy,side=root.querySelector('.v8hside');
   if(side&&T&&T.ok&&(T.count>0||(T.baks||[]).length||(T.baks_warn||[]).length)){
    // 標題旁的數字只算放錯位置的東西；散落的備份檔在自己那一段寫組數（總監 12-04 13:05）
    const sec=el('section','v13tidy');const h=el('h3','v8h3','整理：檔案放錯位置、或放太久的存檔副本，你按「同意」才會搬');/* 12-08 本人問這是什麼：標題一句講清楚 */if(T.count>0)h.appendChild(el('span','v13n',String(T.count)));sec.appendChild(h);
    // 12-05 寫死字樣掃描第 9 條：縮寫規則用 home.json 的 projects_dir／archive_dir（設定檔），沒帶就照原樣顯示完整路徑
    const rx=s=>String(s).replace(/[\\/]+$/,'').replace(/[.*+?^${}()|[\]\\]/g,'\\$&');
    const short=p=>{let s=String(p||'');
      if(T.projects_dir)s=s.replace(new RegExp('^'+rx(T.projects_dir)+'\\\\(\\w+)\\\\work$','i'),'$1 的工作資料夾');
      if(T.archive_dir)s=s.replace(new RegExp('^'+rx(T.archive_dir)+'$','i'),'封存區');
      return s};
    const PJ=T.dir_names||{};  // 專案代號→名稱：本機 tidy_rules.json 的 dir_names（工作單 19）
    const dest=p=>short(p).replace(/^(\w+) 的工作資料夾$/,(m,c)=>(PJ[c]||c)+' 的工作資料夾');
    // 第二小步：兩顆按鈕。按了就在總監對話送出一句（總監收到後動手搬，或把它記成私人不再列），這台裝置記住已送出
    let sent={};try{sent=JSON.parse(localStorage.getItem('v13tidySent')||'{}')}catch(e){}
    const btns=(c,key,what,okLabel,okText)=>{
      const row=el('div','v13b');
      if(sent[key]){row.appendChild(el('small','v8faint',(sent[key].k==='ok'?'已送出同意':'已標成私人')+'，等總監處理・'+fmtT(sent[key].at)));c.appendChild(row);return}
      const go=async(k,text)=>{for(const b of row.querySelectorAll('button'))b.disabled=true;
        let ok=false;try{const r=await fetch('/__console/'+enc('總監')+'/say',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({text,images:[],reply:null})});ok=r.ok}catch(e){}
        if(!ok){toast('沒送出去，請再按一次');for(const b of row.querySelectorAll('button'))b.disabled=false;return}
        sent[key]={k,at:new Date().toISOString()};try{localStorage.setItem('v13tidySent',JSON.stringify(sent))}catch(e){}
        toast(k==='ok'?'已告訴總監，搬完會在對話回報':'已告訴總監，之後不再列',true);homeRender()};
      const a=el('button','mini',okLabel||'同意，搬過去');a.type='button';a.onclick=()=>go('ok',okText||('〔整理〕同意搬：'+what));row.appendChild(a);
      if(!okLabel){const b=el('button','mini','這是我私人的');b.type='button';b.onclick=()=>go('mine','〔整理〕這是我私人的，以後不要列：'+what);row.appendChild(b)}
      c.appendChild(row)};
    for(const x of T.retired||[]){const c=el('div','v13t hot');c.appendChild(el('b','','寫到已停用的位置'));
      c.appendChild(el('div','',x.path+(x.files?'（'+x.files+' 個檔）':'（沒有檔案，只有資料夾）')));
      c.appendChild(el('small','v8faint','正確位置：'+x.now+'・最新 '+fmtT(x.newest)));
      btns(c,'r|'+x.path+'|'+x.newest,x.path+' → '+x.now,'請總監處理');sec.appendChild(c)}
    // 資料夾名是外來資料：伺服器已清過（clean_name），送出的句子再用「」包起來標成資料
    const by={};for(const f of T.folders||[]){(by[f.project+'|'+f.where+'|'+f.to]=by[f.project+'|'+f.where+'|'+f.to]||[]).push(f)}
    for(const k in by){const a=by[k],f0=a[0];const c=el('div','v13t');c.appendChild(el('b','',f0.project+'：'+a.length+' 個資料夾在'+f0.where));
      const ul=el('ul');a.forEach(f=>ul.appendChild(el('li','',f.name)));c.appendChild(ul);c.appendChild(el('small','v8faint','建議搬到 '+dest(f0.to)));
      btns(c,'f|'+k+'|'+a.map(f=>f.name).join(','),f0.where+'的資料夾 '+a.map(f=>'「'+f.name+'」').join('、')+' → '+f0.to);sec.appendChild(c)}
    for(const g of T.loose||[]){const c=el('div','v13t');c.appendChild(el('b','',g.project+'：'+g.n+' 個散檔在'+g.where+'（'+g.mb+' MB）'));
      c.appendChild(el('div','v13s','例如 '+g.sample.join('、')));c.appendChild(el('small','v8faint','建議搬到 '+dest(g.to)));
      btns(c,'l|'+g.where+'|'+g.project+'|'+g.n,g.where+'裡名字屬於「'+g.project+'」的 '+g.n+' 個散檔 → '+g.to);sec.appendChild(c)}
    // 工作單 02 乙：散落的備份檔（超過 7 天）。最上面一顆全部同意；只列佔空間最大的 5 組，各有自己的按鈕；其餘一行帶過
    // 資料夾名是外來資料：伺服器已去掉控制字元並限長（label），送出的句子再用「」包起來
    // 12-07 重測：設定的掃描範圍被整份不採用（或有幾個被擋）時，這裡寫一句看得到的提示（文字是伺服器清過的）
    for(const w of T.baks_warn||[]){const c=el('div','v13t hot');c.appendChild(el('b','','散落備份的掃描範圍有問題'));c.appendChild(el('div','',w));sec.appendChild(c)}
    if((T.baks||[]).length){const B=T.baks,tot=T.baks_total||{groups:B.length,n:B.reduce((s,g)=>s+g.n,0),mb:Math.round(B.reduce((s,g)=>s+g.mb,0)*10)/10};
      sec.appendChild(el('div','v13sub','散落的備份檔：'+tot.groups+' 組、'+tot.n+' 個、'+tot.mb+' MB（超過 7 天沒動）'));
      sec.appendChild(el('div','v13s','這些是 AI 改檔前自動留的舊副本，超過 7 天沒動；同意＝搬進備份區，不是刪除'));
      const all=el('div','v13t');btns(all,'b|全部|'+tot.groups+'|'+tot.n,'全部','全部同意，收進備份區','〔整理〕同意收備份檔：全部（'+tot.groups+' 組，'+tot.n+' 個，'+tot.mb+' MB）');sec.appendChild(all);
      const top=B.slice().sort((a,b)=>b.mb-a.mb).slice(0,5);
      // 12-05 本人看不懂原本「N 個在 完整路徑（0.1 MB）」：先講是什麼、再講在哪；完整路徑與檔名例子收在點開後
      const md=s=>{const t=Date.parse(s||'');if(!isFinite(t))return '';const d=new Date(t);return (d.getMonth()+1)+'-'+String(d.getDate()).padStart(2,'0')};
      const size=g=>g.kb!=null?(g.kb>=1024?(Math.round(g.kb/102.4)/10)+' MB':g.kb+' KB'):(g.mb>0?g.mb+' MB':'不到 0.1 MB');
      for(const g of top){const lb=g.label||g.dir;const c=el('div','v13t');
        const who=g.code?(PJ[g.code]||g.code):(g.place||'');const kinds=(g.kinds&&g.kinds.length?g.kinds:['.bak']).join('、');
        const a=md(g.oldest),z=md(g.newest||g.oldest),when=a?(z&&z!==a?a+' 到 '+z:a)+' 留下的':'';
        const where=g.rel?'在 '+(g.code?'':(g.place?g.place+'的 ':''))+g.rel+' 資料夾':(g.place?'在'+g.place+'最上層':'在 '+lb);
        c.appendChild(el('b','',(who?who+'：':'')+g.n+' 個舊的存檔副本（檔名帶 '+kinds+(when?'，'+when:'')+'），'+where+'，共 '+size(g)));
        const dt=el('details','v13s');dt.appendChild(el('summary','','完整位置與檔名'));dt.appendChild(el('div','',lb));
        dt.appendChild(el('div','','例如 '+(g.sample||[]).join('、')));c.appendChild(dt);
        btns(c,'b|'+g.dir+'|'+g.n,lb,'同意，收進備份區','〔整理〕同意收備份檔：「'+lb+'」（'+g.n+' 個）');sec.appendChild(c)}
      if(B.length>5){const rest=B.filter(g=>!top.includes(g));sec.appendChild(el('div','v13s','另外 '+rest.length+' 組，共 '+Math.round(rest.reduce((s,g)=>s+g.mb,0)*10)/10+' MB'))}}
    // 12-06 總監：工作室最上層多出來的，每一項寫是什麼、建議去處，和一顆「同意，搬過去」（送一句給總監，由總監動手搬；沒有刪除）
    // 說明一樣的併成一張（例如十幾個公開包報告）；舊版 home.json 沒有 studio_extra_info 時照舊只列名字
    if((T.studio_extra||[]).length){
      const info=Array.isArray(T.studio_extra_info)&&T.studio_extra_info.length?T.studio_extra_info:null;
      if(!info){const c=el('div','v13t');c.appendChild(el('b','','工作室資料夾最上層多出來的'));c.appendChild(el('div','',T.studio_extra.join('、')));sec.appendChild(c)}
      else{sec.appendChild(el('div','v13sub','工作室資料夾最上層多出來的：'+info.length+' 項'));
        const gx={};for(const x of info){(gx[x.what+'|'+x.to]=gx[x.what+'|'+x.to]||[]).push(x)}
        for(const k in gx){const a=gx[k],x0=a[0],c=el('div','v13t');
          c.appendChild(el('b','',x0.what+(a.length>1?'（'+a.length+' 項）':'')));
          const ul=el('ul');a.slice(0,5).forEach(x=>ul.appendChild(el('li','',x.name+(x.dir?'（資料夾）':''))));if(a.length>5)ul.appendChild(el('li','v8faint','另外 '+(a.length-5)+' 項'));c.appendChild(ul);
          c.appendChild(el('small','v8faint','建議搬到 '+dest(x0.to)));
          // 總監 12-06：照名字動手，名字全列；超過 20 項列前 20 個＋「另有 N 項，清單在 <檔>」（完整清單由 home_status 寫成檔）
          const cap=20,nm=(T.studio_extra_list&&a.length>cap?a.slice(0,cap):a).map(x=>'「'+x.name+'」').join('、')+(T.studio_extra_list&&a.length>cap?'，另有 '+(a.length-cap)+' 項，清單在 '+T.studio_extra_list:'');
          btns(c,'s|'+k+'|'+a.map(x=>x.name).join(','),'','同意，搬過去','〔整理〕同意搬：工作室資料夾最上層的 '+nm+' → '+x0.to+'（搬，不刪）');sec.appendChild(c)}}}
    sec.appendChild(el('div','v8foot','它不會自己搬或刪；按同意後由總監動手・檢查於 '+fmtT(T.at)));
    side.insertBefore(sec,side.firstChild);
   }}
  // 工作單 02 甲：總覽右欄 THIS PC 底下一行「備份：今天 04:30，共 N 份」
  {const B=d&&d.backup,pc=root.querySelector('.v8hside .v11pc');
   if(B&&B.ok&&pc){const p=n=>String(n).padStart(2,'0'),t=B.last_ok?new Date(B.last_ok):null;
    let when='還沒有成功的';
    if(t&&isFinite(t)){const today=new Date();today.setHours(0,0,0,0);const days=Math.round((today-new Date(t.getFullYear(),t.getMonth(),t.getDate()))/86400000);
      when=(days===0?'今天':days===1?'昨天':(t.getMonth()+1)+'/'+t.getDate())+' '+p(t.getHours())+':'+p(t.getMinutes())}
    const s=el('small','v8faint v13bk','備份：'+when+'，共 '+B.count+' 份'+(B.used_gb?'，佔 '+B.used_gb+' GB':'')+(B.running?'・正在備份':''));
    s.style.display='block';if(B.alert)s.style.color='var(--red,#e0625a)';pc.parentNode.appendChild(s)}}
  // 工作單 05：落選區一行「落選區：N 批，X GB，下次 M/1 清 K 批」，點開列各專案與下次會清的批次；空的就寫「落選區：空的」。這裡沒有清除按鈕
  {const R=d&&d.rejected,pc=root.querySelector('.v8hside .v11pc');
   if(R&&R.ok&&pc){const sz=b=>b>=107374182?(Math.round(b/107374182.4)/10)+' GB':(Math.round(b/104857.6)/10)+' MB';
    if(!R.batches){const s=el('small','v8faint v13rj','落選區：空的');s.style.display='block';pc.parentNode.appendChild(s)}
    else{const nx=new Date(R.next+'T00:00'),md=(nx.getMonth()+1)+'/'+nx.getDate();
     const det=el('details','v13rj'),sum=el('summary','','落選區：'+R.batches+' 批，'+sz(R.bytes)+'，下次 '+md+' 清 '+R.next_count+' 批');det.appendChild(sum);
     const ul=el('ul');for(const p of R.projects||[])ul.appendChild(el('li','',p.name+'：'+p.batches+' 批、'+p.files+' 個檔、'+sz(p.bytes)));det.appendChild(ul);
     det.appendChild(el('div','v13s',R.next_count?md+' 會清掉：'+R.next_batches.map(b=>b.project+'/'+b.batch+'（'+b.files+' 個）').join('、'):md+' 沒有滿 30 天的批次'));
     pc.parentNode.appendChild(det)}}}
  // 專案卡：有 milestone 才加一條
  if(P&&P.ok&&Array.isArray(P.items)){
    const cards=root.querySelectorAll('.v8hmain .v8pcard');
    P.items.forEach((p,i)=>{const c=cards[i],m=p&&p.milestone;if(!c||!m||typeof m.name!=='string')return;
      const pct=typeof m.pct==='number'?m.pct:0,b=el('div','v9pms');
      const t=el('div','t');t.appendChild(el('span','lb',m.state==='doing'?'里程碑':m.state==='todo'?'下一個里程碑':'里程碑'));t.appendChild(el('span','nm',m.name));
      t.appendChild(el('span','pc',(m.total?m.done+'/'+m.total+'・':'')+pct+'%'+(m.target?'・目標 '+msDay(m.target):'')+(typeof m.stale_since==='string'?'・'+m.stale_since.slice(11)+' 的資料，現在讀不到':'')));b.appendChild(t);b.appendChild(msBar(pct));
      const ps=c.querySelector('.panes');c.insertBefore(b,ps||null)});
  }
  // 右欄：「總監的事」換成「網站與社群」，總監正在做接在下面
  const sd=root.querySelector('.v8duty');
  const sec=el('section','v9grow');sec.appendChild(el('h3','v8h3','網站與社群'));
  const G=d&&d.growth;
  if(!G||!G.ok||!Array.isArray(G.sections)||!G.sections.some(s=>s&&Array.isArray(s.rows)&&s.rows.length))noData(sec,G&&G.ok&&G.updated?'上次更新 '+G.updated:lastTxt(G));
  else{
    for(const s of G.sections){if(!s||!Array.isArray(s.rows)||!s.rows.length)continue;
      sec.appendChild(el('h4','v9gh',String(s.title||'')));
      for(const r of s.rows){if(!r||typeof r!=='object')continue;
        const row=el('div','v9gr'),top=el('div','a');top.appendChild(el('span','l',String(r.label||'')));
        const v=String(r.value==null?'':r.value).trim();top.appendChild(el('b',v?'':'none',v||'沒有資料'));
        const tr={up:['▲','up','上升'],down:['▼','down','下降'],flat:['－','flat','持平']}[r.trend];
        if(tr){const a=el('span','tr '+tr[1],tr[0]);a.title=tr[2];a.setAttribute('aria-label',tr[2]);top.appendChild(a)}
        row.appendChild(top);if(r.note)row.appendChild(el('div','nt',String(r.note)));sec.appendChild(row)}}
    const ns=Array.isArray(G.notes)?G.notes.filter(x=>typeof x==='string'&&x.trim()):[];
    if(ns.length){const ul=el('ul','v9gn');for(const x of ns)ul.appendChild(el('li','',x));sec.appendChild(ul)}
    sec.appendChild(el('div','v8foot',G.updated?'數字讀取於 '+G.updated+'（總監手動更新）':'沒有寫資料時間'));
  }
  const D=d&&d.duty;
  if(D&&D.ok&&Array.isArray(D.items)&&D.items.length){
    const dd=el('div','v8duty v9doing');dd.appendChild(el('h4','v9gh','總監正在做'));
    for(const x of D.items){const r=el('div');r.appendChild(el('b','',x.label));r.appendChild(document.createTextNode(x.text));dd.appendChild(r)}
    if(D.updated)dd.appendChild(el('div','v8foot','總監更新於 '+D.updated));sec.appendChild(dd);
  }
  if(sd)sd.replaceWith(sec);else{const side=root.querySelector('.v8hside');if(side)side.appendChild(sec)}
  {const pj=root.querySelector('.v8hside .v11pj');if(pj)pj.after(sec)}
  // 12-03：總監今天的固定工作（清單與紀錄在對話之外，逾時標紅）
  {const R=d&&d.routine;if(R&&R.ok&&Array.isArray(R.items)&&R.items.length){
    const rs=el('section','v12rt');rs.appendChild(el('h3','v8h3','總監今天的固定工作'));
    const lb={done:'已做',skip:'不用做',wait:'還沒到',due:'到點了',late:'逾時'};
    for(const x of R.items){const r=el('div','r '+x.status);r.appendChild(el('span','t',x.slot));r.appendChild(el('span','n',x.name));r.appendChild(el('b','',lb[x.status]||x.status));
      if(x.note){const nt=el('div','nt',x.note);r.appendChild(nt)}rs.appendChild(r)}
    sec.before(rs)}}   // 12-03：往上移到各專案用量下面，不要沉在最底
  root.scrollTop=sc;
};
