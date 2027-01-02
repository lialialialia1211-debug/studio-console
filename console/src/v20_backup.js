// ======================= v20（12-04，本人14:59 通過示意 mock/backup_mock_template.html）：總監頁「備份」分頁 =======================
// 資料：GET /__console/總監/backup（快照清單）與 backup_diff（某份快照跟現在比；伺服器在背景算，算好前回 pending）。
// 唯讀：差異清單每組點開才載、一次 100 個。
// 12-06 總監：「拿回來」不開任何寫入端點——本人（Cloudflare 登入）按了、確認一次後，在總監對話送一句「〔拿回備份 #編號〕」
// 寫明哪份快照、哪些完整路徑、拿回到哪、照抄就能跑的 backup_restore.py 指令；總監跑完用 console_say.py 回「〔拿回結果 #編號〕…」，
// 那一列從「已請總監拿回，等結果」換成總監回的那句。這台裝置記住送過哪些（localStorage v20req）。
PANES.push('backup');
{const tabs=$('tabs'),stage=document.querySelector('.stage');
 const b=el('button','tab','備份');b.dataset.tab='backup';b.setAttribute('role','tab');b.hidden=true;b.onclick=()=>setTab('backup');
 const a=tabs.querySelector('[data-tab="log"]')||tabs.querySelector('[data-tab="todo"]');a.before(b);
 const p=el('div','pane flush');p.id='pane-backup';stage.appendChild(p)}
const BK={ov:null,snap:null,pj:null,diff:null,seq:0,timer:0,err:''};
const BK_LOGIN='要用本人登入（Cloudflare）才能按；這台電腦直接連線或別的帳號不行';
const BK_MAXN=100,BK_MAXC=40000;   // 一次最多 100 個檔、整句最多 4 萬字（說話上限 5 萬字；每個路徑在清單與指令各出現一次）：超過請點開分批按
const bkCan=()=>S.auth==='cf'&&!!S.me&&S.me===OWNER;
let BK_REQ={};try{BK_REQ=JSON.parse(localStorage.getItem('v20req')||'{}')||{}}catch(e){}
const bkSave=()=>{try{localStorage.setItem('v20req',JSON.stringify(BK_REQ))}catch(e){}};
function bkResult(id){   // 總監回的「〔拿回結果 #編號〕…」：只認企劃那一方（console_say.py）寫的
  const tag='〔拿回結果 #'+id+'〕',L=(typeof CH!=='undefined'&&CH.lines)||[];
  for(let i=L.length-1;i>=0;i--){const m=L[i];if(m&&m.from==='lead'&&typeof m.text==='string'&&m.text.includes(tag))return m.text.slice(m.text.indexOf(tag)+tag.length).trim().slice(0,200)||'（做完了，沒有寫內容）'}
  return null}
function bkPaths(rels){const pd=BK.diff&&BK.diff.projects_dir?String(BK.diff.projects_dir).replace(/[\\/]+$/,''):'';return rels.map(r=>((pd?pd+'/':'')+BK.pj+'/'+r).replace(/\//g,'\\'))}
async function bkGroupRels(g){   // 整組：把這組的檔名全部讀回來（伺服器一次最多 500 個）
  const out=[];while(out.length<g.n){const j=await bkJson(api('backup_diff')+'?snap='+encodeURIComponent(BK.snap)+'&project='+encodeURIComponent(BK.pj)+'&kind='+g.kind+'&folder='+encodeURIComponent(g.folder)+'&offset='+out.length+'&limit=500');
    if(j.pending)throw new Error('正在重新比對，等一下再按');const fs=j.files||[];if(!fs.length)break;out.push(...fs.map(f=>f.rel))}
  return out}
function bkAsk(box,key,spec){   // spec：{label, kind, n, what, rels()（非同步，回專案內的相對路徑）}
  const q=BK_REQ[key];
  if(q){const res=bkResult(q.id);const st=el('small','bkst'+(res?' done':''),res?'總監回報：'+res:'已請總監拿回，等結果・'+fmtT(q.at));st.title='編號 #'+q.id;box.append(st);return}
  const bt=el('button','btn',spec.label);bt.type='button';
  if(!bkCan()){bt.disabled=true;bt.title=BK_LOGIN}
  else if(spec.n>BK_MAXN){bt.disabled=true;bt.title='一次超過 '+BK_MAXN+' 個檔：點開分批按，或在對話跟總監說'}
  bt.onclick=async e=>{e.preventDefault();e.stopPropagation();if(!bkCan())return;
    const snap=(BK.ov.snapshots||[]).find(s=>s.name===BK.snap),when=snap?bkDay(snap.at):BK.snap,pjn=((BK.ov.projects||[]).find(p=>p.code===BK.pj)||{}).name||BK.pj;
    const v=await askForm(spec.kind==='missing'?'從備份拿回來':'換回備份裡的那一版',[
      {type:'info',label:(spec.kind==='missing'?'會把 '+when+' 備份裡的 '+spec.what+' 放回原位置。':'會把現在的檔換成 '+when+' 備份裡的那一版（'+spec.what+'）。')+'現在的檔會先留一份（改名成「原檔名.還原前_時間」），跟備份一樣的不動。'},
      {type:'info',label:'按了不會馬上換：會送一句話給總監，由總監跑還原程式，做完這裡會顯示結果。'}],'送給總監');
    if(!v)return;bt.disabled=true;
    let rels;try{rels=await spec.rels()}catch(err){toast('讀不到這組的檔名：'+err.message);bt.disabled=false;return}
    if(!rels.length){toast('這組現在沒有要拿回的檔（可能剛比對過），重新整理再看');bt.disabled=false;return}
    const id=Math.random().toString(36).slice(2,8),P=bkPaths(rels),q=s=>"'"+s.replace(/['‘’‚‛]/g,m=>m+m)+"'";   // PowerShell 單引號：$ 與反引號不會被展開；PowerShell 也把彎引號 ‘ ’ ‚ ‛ 當單引號，一樣寫兩個（程式格二 12-06）
    const text='〔拿回備份 #'+id+'〕請總監從備份拿回（本人在備份分頁按的）\n'
      +'快照：'+BK.snap+'（'+when+' 的備份）\n'
      +'拿回什麼：「'+pjn+'」'+(spec.kind==='missing'?'現在沒有的 ':'內容跟備份不一樣的 ')+P.length+' 個檔：\n'+P.map(p=>'  '+p).join('\n')+'\n'
      +'拿回到：原位置（上面同一個路徑）。現在那份跟備份不一樣的，先改名成「原檔名.還原前_時間」留著；一樣的略過。\n'
      +'指令（用 PowerShell 在中控台資料夾跑）：\npython backup_restore.py '+BK.snap+' '+P.map(q).join(' ')+'\n'
      +'做完請回（頁面會顯示這句）：python console_say.py 總監 "〔拿回結果 #'+id+'〕成功：拿回 N 個、略過 M 個"（沒成功就寫「沒成功：原因」）';
    if(P.length>BK_MAXN||text.length>BK_MAXC){toast('這組 '+P.length+' 個檔，整句太長（'+text.length+' 字）送不出去：請點開分批按，或在對話跟總監說');bt.disabled=false;return}
    let ok=false;try{const r=await fetch('/__console/'+enc('總監')+'/say',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({text,images:[],reply:null})});ok=r.ok}catch(err){}
    if(!ok){toast('沒送出去，請再按一次');bt.disabled=false;return}
    BK_REQ[key]={id,at:new Date().toISOString()};bkSave();toast('已請總監拿回，做完會在這裡顯示結果',true);bkRender()};
  box.append(bt)}
setInterval(()=>{if(S.tab!=='backup')return;if(Object.values(BK_REQ).some(q=>q&&!q.shown&&bkResult(q.id))){for(const q of Object.values(BK_REQ))if(q&&bkResult(q.id))q.shown=1;bkSave();bkRender()}},4000);   // 總監回了就換成結果
const bkSz=b=>b>=1073741824?(b/1073741824).toFixed(1)+' GB':b>=1048576?(b/1048576).toFixed(1)+' MB':Math.max(1,Math.round(b/1024))+' KB';
function bkDay(at){ // "2026-12-04 13:02" → 今天 13:02／昨天 04:30／12-02 04:30
  const d=new Date(),p=n=>String(n).padStart(2,'0'),iso=x=>x.getFullYear()+'-'+p(x.getMonth()+1)+'-'+p(x.getDate());
  const y=new Date(d);y.setDate(d.getDate()-1);const day=String(at||'').slice(0,10),hm=String(at||'').slice(11,16);
  return (day===iso(d)?'今天':day===iso(y)?'昨天':day.slice(5))+' '+hm}
function bkPaintTab(){const t=document.querySelector('.tab[data-tab="backup"]');if(t)t.hidden=!hasHome()}
function bkPane(){const pane=$('pane-backup');if(!pane)return null;let r=pane.querySelector('.v20bk');if(!r){r=el('div','v20bk');pane.replaceChildren(r)}return r}
function bkMsg(t,cls){const r=bkPane();if(!r)return;r.replaceChildren(el('h1','','備份'),el('div',cls||'wait',t))}
async function bkJson(url){const r=await fetch(url,{cache:'no-store'});const j=await r.json().catch(()=>({}));if(!r.ok)throw new Error(j.error||('HTTP '+r.status));return j}
// 12-17 總監：每日快照停用、備份改放 GitHub：只顯示最後推送與大檔打包時間，不列快照、不出現「拿回來」。
// 資料問備份 API（被問到時當場讀，不靠 home_status 重開）；API 還是舊的就看 home.json 的 backup.mode
const BKG={d:null,at:0};
const bkGh=()=>{const B=HOME.d&&HOME.d.backup;return BKG.d||(B&&B.ok&&B.mode==='github'?B:null)};
async function bkGhLoad(){   // 總覽與備份分頁開著時每 5 分鐘問一次；快照還在用的電腦（home.json 的 backup 正常）不問
  const B=HOME.d&&HOME.d.backup;if(!hasHome()||!B||(B.ok&&B.mode!=='github')||Date.now()-BKG.at<300000)return;
  BKG.at=Date.now();let j;try{j=await bkJson(api('backup'))}catch(e){j=null}
  // 伺服器還載著舊的備份程式（沒重開過）：改讀 backup_api.py --write 寫的狀態檔（每次推送後寫）
  if(!(j&&j.mode)&&(!j||(j.last_ok&&!j.count)))try{const r=await fetch('/'+enc('總監')+'/'+enc(CONSOLE)+'/data/github_backup.json',{cache:'no-cache'});if(r.ok)j=await r.json()}catch(e){}
  const old=JSON.stringify(BKG.d);BKG.d=j&&j.mode==='github'?j:null;if(JSON.stringify(BKG.d)!==old&&hasHome()){try{homeRender()}catch(e){}}}
setInterval(()=>{if(S.tab==='home'||S.tab==='backup')bkGhLoad()},2000);
const bkIso=s=>{const t=new Date(s||'');if(!s||!isFinite(t))return '';const p=n=>String(n).padStart(2,'0');return bkDay(t.getFullYear()+'-'+p(t.getMonth()+1)+'-'+p(t.getDate())+' '+p(t.getHours())+':'+p(t.getMinutes()))};
let bkGhKey='';const bkGhSig=B=>[B.pushed_at,B.packed_at,B.auto,B.auto_ok,B.pack_ok].join('|');
const bkGhHow=B=>B.auto?'每天自動推送'+(B.auto_ok===false?'（上次自動跑沒成功）':'')+(B.pack_ok===false?'（每週大檔上次沒傳完）':''):'目前手動';
function bkGhRender(B){
  const r=bkPane();if(!r)return;clearTimeout(BK.timer);BK.seq++;bkGhKey=bkGhSig(B);
  const line=(k,v)=>{const d=el('div','sum');d.append(k,el('b','',v));return d};
  r.replaceChildren(el('h1','','備份'),line('備份在 ','GitHub 私人倉庫'),line(bkGhHow(B)+'，最後推送時間 ',bkIso(B.pushed_at)||'讀不到'),line('大檔最後打包 ',bkIso(B.packed_at)||'讀不到'),
    el('div','empty','要找回舊檔，到 GitHub 那份備份裡找。'))}
setInterval(()=>{if(S.tab!=='backup'||!hasHome())return;const B=bkGh();if(B&&bkGhKey!==bkGhSig(B))bkGhRender(B)},3000);
async function bkOpen(){
  if(!hasHome())return;
  for(let i=0;i<20&&!HOME.d&&!HOME.err;i++){if(!i)bkMsg('讀取備份狀態…');await new Promise(r=>setTimeout(r,250));if(S.tab!=='backup'||!hasHome())return}   // 直接開這一頁時首頁資料還沒到
  await bkGhLoad();if(S.tab!=='backup'||!hasHome())return;
  {const B=bkGh();if(B){bkGhRender(B);return}}
  if(!BK.ov){bkMsg('讀取快照清單…');
    try{BK.ov=await bkJson(api('backup'))}catch(e){bkMsg(/not a project console/.test(e.message)?'備份資料要等網站伺服器重開一次後才讀得到。':'讀不到備份資料：'+e.message,'empty');return}
    const s=BK.ov.snapshots||[];BK.snap=s.length?s[s.length-1].name:null}
  if(!BK.snap&&BK.ov.last_ok){bkMsg('目前沒有任何快照（可能被清掉或搬走了），這裡沒有東西可以拿回。','empty');return}   // 以前備份過、現在一份都不剩
  bkDiff()}
async function bkDiff(){ // 每次切日期或重新整理都換一個序號；舊的回應晚到就丟掉，頁面不會被舊結果蓋過或卡住
  clearTimeout(BK.timer);const my=++BK.seq;
  if(!BK.snap){bkRender();return}
  if(BK.diff&&BK.diff.snap!==BK.snap)BK.diff=null;
  if(!BK.diff||!BK.diff.groups)bkRender();
  let j;try{j=await bkJson(api('backup_diff')+'?snap='+encodeURIComponent(BK.snap)+'&project='+encodeURIComponent(BK.pj||''))}
  catch(e){if(my===BK.seq){BK.err=e.message;bkRender()}return}
  if(my!==BK.seq)return;BK.err='';
  if(j.pending){BK.timer=setTimeout(()=>{if(S.tab==='backup'&&my===BK.seq)bkDiff()},1500);bkRender();return}
  if(!BK.pj){const c=j.counts||{},ps=BK.ov.projects||[];
    const best=ps.map(p=>[p.code,((c[p.code]||{}).missing||0)+((c[p.code]||{}).changed||0)]).sort((a,b)=>b[1]-a[1])[0];
    BK.pj=best?best[0]:(ps[0]||{}).code;BK.diff=null;bkDiff();return}
  BK.diff=j;bkRender()}
function bkPick(k,v){if(BK[k]===v)return;BK[k]=v;if(k==='snap')BK.diff=null;else if(BK.diff)BK.diff.groups=null;bkDiff()}
function bkRender(){
  if(bkGh())return;
  const r=bkPane();if(!r||!BK.ov)return;const sc=r.scrollTop,O=BK.ov,D=BK.diff,rt=O.retention||{};
  const f=document.createDocumentFragment();f.append(el('h1','','備份'));
  const sum=el('div','sum'),add=(t,b)=>{const s=el('span');s.append(t);if(b!=null)s.append(el('b','',b));sum.append(s)};
  add('上次備份 ',O.last_ok?bkDay(O.last_ok):'還沒有');add('・共 ',O.count+' 份');add('・佔 ',O.used_gb+' GB');
  add('・每天的快照留 '+(rt.daily_days||14)+' 天，再往前每週留一份、留 '+(rt.weekly_weeks||8)+' 週（每 7 天清一次）');f.append(sum);
  f.append(el('div','hold',bkCan()?'按「拿回來」或「換回這份」會先確認一次，再送一句話給總監，由總監跑還原程式；現在的檔會先留一份，不會刪。':'「拿回來」要用本人登入（Cloudflare）才能按；這台電腦直接連線只能看。'));
  const pr=el('div','row');pr.append(el('span','lb','專案'));const cnt=(D&&D.counts)||{};
  for(const p of O.projects||[]){const c=cnt[p.code]||{},n=(c.missing||0)+(c.changed||0),b=el('button','pill'+(p.code===BK.pj?' on':''),p.name);
    b.type='button';if(n)b.append(el('i','',String(n)));b.onclick=()=>bkPick('pj',p.code);pr.append(b)}
  f.append(pr);
  const sr=el('div','row');sr.append(el('span','lb','快照'));
  for(const s of O.snapshots.slice().reverse()){const b=el('button','pill'+(s.name===BK.snap?' on':''),bkDay(s.at));b.type='button';b.onclick=()=>bkPick('snap',s.name);sr.append(b)}
  const cur=O.snapshots.find(s=>s.name===BK.snap);if(cur&&cur.keep_until)sr.append(el('span','keep','這份至少留到 '+cur.keep_until));
  f.append(sr);
  // 12-05 開工清單 P2（總監）：選中的這份有多少檔、多大、含哪些專案（「實際多佔」不顯示：硬連結共用，單份數字會誤導）
  if(cur&&(cur.files!=null||cur.projects)){const nm=c=>{const p=(O.projects||[]).find(x=>x.code===c);return p?p.name:c};
    const parts=[];if(cur.files!=null)parts.push(Number(cur.files).toLocaleString()+' 個檔');if(cur.size_gb!=null)parts.push('內容 '+cur.size_gb+' GB');
    if(cur.errors)parts.push(cur.errors+' 個檔讀不到');
    const m=el('div','snapmeta','這份：'+parts.join('、'));
    m.append(el('div','',cur.projects===null?'含哪些專案：讀不到這份的檔案清單':'含專案：'+(cur.projects.length?cur.projects.map(nm).join('、'):'（沒有專案資料夾）')));
    f.append(m)}
  const list=el('div');f.append(list);
  if(!O.snapshots.length)list.append(el('div','empty','還沒有快照。'));
  else if(BK.err)list.append(el('div','empty','比對失敗：'+BK.err));
  else if(!D||!D.groups)list.append(el('div','wait','正在比對這份快照跟現在的檔案（第一次約 10 秒，之後 10 分鐘內直接顯示）…'));
  else{const G=D.groups,norm=G.filter(g=>!g.packed),packed=G.filter(g=>g.packed),cur2=cur;
    bkSection(list,'missing','現在沒有','那份快照有、現在找不到的檔',norm.filter(g=>g.kind==='missing'),cur2);
    bkSection(list,'changed','內容不一樣','現在這份跟快照裡的不同（多半是之後改過）',norm.filter(g=>g.kind==='changed'),cur2);
    if(packed.length){const n=packed.reduce((a,g)=>a+g.n,0),d=el('details','packed'),s=el('summary');
      s.textContent='打包或工具產生的資料夾（'+packed.length+' 組・'+n+' 個；例如 _work、desktop、試玩/版本，通常不用拿回來）';d.append(s);
      for(const g of packed)d.append(bkGroup(g,cur2,true));list.append(d)}
    list.append(el('div','sum','比對時間 '+D.at+(D.refreshing?'（正在重新比對，等一下再進來會更新）':'')))}
  r.replaceChildren(f);r.scrollTop=sc}
function bkSection(list,kind,title,hint,groups,snap){
  const total=groups.reduce((a,g)=>a+g.n,0),h=el('h2','',title);h.append(el('small','',total?total+' 個・'+hint:'沒有'));list.append(h);
  if(!total){list.append(el('div','empty',kind==='missing'?'這份快照裡有的檔，現在都還在。':'沒有內容跟這份快照不一樣的檔。'));return}
  const openAll=groups.length<=3;for(const g of groups){const d=bkGroup(g,snap,false);list.append(d);if(openAll)d.open=true}}
function bkGroup(g,snap,showKind){
  const d=el('details','g'),s=el('summary');
  s.append(el('span','bkar','▸'),el('span','bkf',g.folder));if(showKind)s.append(el('span','bkk',g.kind==='missing'?'現在沒有':'內容不一樣'));
  s.append(el('span','bkn',g.n+' 個・'+bkSz(g.bytes)));
  bkAsk(s,'g|'+BK.snap+'|'+BK.pj+'|'+g.kind+'|'+g.folder,{label:g.kind==='missing'?'整組拿回來':'整組換回這份',kind:g.kind,n:g.n,what:'「'+g.folder+'」這組 '+g.n+' 個檔',rels:()=>bkGroupRels(g)});d.append(s);
  d.addEventListener('toggle',()=>{if(d.open&&!d.dataset.loaded){d.dataset.loaded='1';bkMore(d,g,snap,0)}});return d}
async function bkMore(d,g,snap,offset){
  const my=BK.seq,wait=el('div','more','讀取中…');d.append(wait);let j;
  try{j=await bkJson(api('backup_diff')+'?snap='+encodeURIComponent(BK.snap)+'&project='+encodeURIComponent(BK.pj)+'&kind='+g.kind+'&folder='+encodeURIComponent(g.folder)+'&offset='+offset+'&limit=100')}
  catch(e){wait.textContent='讀不到：'+e.message;return}
  if(my!==BK.seq||!d.isConnected)return;wait.remove();
  if(j.pending){wait.textContent='正在重新比對，等一下再點開';d.append(wait);d.dataset.loaded='';return}
  const lbl=snap?bkDay(snap.at):'';
  for(const f of j.files||[]){const r=el('div','it'),p=el('div','p'),nm=f.rel.split('/').pop();p.append(el('b','',nm));
    p.append(el('small','',(g.kind==='missing'?'現在沒有這個檔（'+lbl+' 的快照裡還在）':'快照裡是 '+f.snap_t+' 的版本，現在這份是 '+f.now_t+' 改的')+'・'+bkSz(f.size)));
    p.append(el('small','',((j.projects_dir?String(j.projects_dir).replace(/[\\/]+$/,'')+'/':'')+BK.pj+'/'+f.rel).replace(/\//g,'\\')));  // 12-05：原位置用伺服器的 projects_dir（舊伺服器沒回就只寫專案內的相對位置）
    r.append(p);bkAsk(r,'f|'+BK.snap+'|'+BK.pj+'|'+f.rel,{label:g.kind==='missing'?'拿回來':'換回這份',kind:g.kind,n:1,what:nm,rels:async()=>[f.rel]});d.append(r)}
  const shown=offset+(j.files||[]).length;
  if(shown<j.total){const m=el('div','more');m.append('還有 '+(j.total-shown)+' 個');const b=el('button','btn','再列 100 個');b.type='button';
    b.onclick=()=>{m.remove();bkMore(d,g,snap,shown)};m.append(b);d.append(m)}}
const setTab20=setTab;
setTab=function(t,k){if(t==='backup'&&!hasHome())t='todo';setTab20(t,k);bkPaintTab();if(t==='backup')bkOpen()};
const switch20=switchProject;
switchProject=function(path){switch20(path);bkPaintTab();if(S.tab==='backup'&&!hasHome())setTab('todo')};
bkPaintTab();
