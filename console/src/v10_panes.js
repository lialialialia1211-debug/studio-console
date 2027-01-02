
// ======================= v10（12-02）：各專案頁的「這個專案開著幾格、各自狀態」 =======================
// 資料：home.json 的 panes.by_project（home_status.py 每分鐘寫；鍵是專案資料夾名：Herdr 模式來自 roles.json 的 project，jobs 模式是 projects.json 的 path）。
// 頁面只讀。沒有資料或這個專案沒有開著的格子時，顯示一行說明，不留白。
const PN={d:null,at:0,gen:'',busy:false,open:false};
// 盤點第 7 件（總監 12-05）：「等指示」給獨立顏色（紫），不再跟閒著一樣
const PN_ST={busy:['工作中','busy'],idle:['閒著',''],shell:['待命，掛著背景程式','sh'],waiting:['等指示','wait']};
{const w=el('div','v10pn');w.id='v10pn';w.hidden=true;const a=$('v9ms')||$('tabs');a.after(w);}
async function pnLoad(){
  if(PN.busy)return;PN.busy=true;
  try{const d=await homeGet();if(d&&d.panes){PN.d=d.panes;PN.at=Date.now();PN.gen=d.generated_at||''}}   // 12-14：三處共用一次讀取（v52_netslim.js）
  catch(e){/* keep the last copy */}
  finally{PN.busy=false}
  pnPaint();
}
function pnPaint(){
  const w=$('v10pn');if(!w)return;
  w.textContent='';
  if(!S.p){w.hidden=true;return}
  w.hidden=false;
  const P=PN.d;
  if(!P||!P.ok||!P.by_project){w.appendChild(el('span','lb','視窗狀態：沒有資料'));return}
  const list=P.by_project[S.p]||[];
  const n=list.length,b=list.filter(x=>x.state==='busy').length;
  const lb=el('span','lb','這個專案開著 '+n+' 格'+(n?'，'+b+' 格工作中':''));
  // 盤點第 7 件：格子列標資料時間；超過 3 分鐘沒更新就寫出來（忙閒停在舊值時看得出來）
  const gt=Date.parse(PN.gen||'');if(isFinite(gt)){lb.title='資料時間 '+fmtT(PN.gen);if(Date.now()-gt>180000)lb.appendChild(el('span','v36pold','（'+fmtT(PN.gen)+' 的資料，之後沒更新）'))}
  w.appendChild(lb);
  const row=el('span','row');
  const order={waiting:0,busy:1,shell:2,idle:3};
  for(const x of list.slice().sort((p,q)=>(order[p.state]??3)-(order[q.state]??3))){
    const st=PN_ST[x.state]||[x.state,''];
    const c=el('span','c');c.title=x.pane+'：'+(x.state==='waiting'?'等指示（等本人回覆或核准，那格停著）':st[0])+(x.account?'；帳號 '+x.account:'')+(x.model?'；'+x.model:'');
    c.appendChild(el('i','d '+st[1]));c.appendChild(el('b','',x.label));
    c.appendChild(el('small','',st[0]+(PN.open&&(x.account||x.model)?'・'+[x.account,x.model].filter(Boolean).join('・'):'')));
    row.appendChild(c);
  }
  w.appendChild(row);
  if(n){const t=el('button','tg',PN.open?'收起帳號與模型':'顯示帳號與模型');t.type='button';t.onclick=()=>{PN.open=!PN.open;pnPaint()};w.appendChild(t)}
}
const switch10=switchProject;
switchProject=function(path){switch10(path);pnPaint();if(Date.now()-PN.at>30000)pnLoad()};
setInterval(()=>{if(S.p&&!document.hidden)pnLoad()},60000);
document.addEventListener('visibilitychange',()=>{if(!document.hidden&&S.p)pnLoad()});
pnLoad();

// ---- v10b（12-02）：專案清單或頁面本身更新時自己跟上，不用 本人手動重新整理 ----
// 每 60 秒比對 projects.json 的內容與 index.html 的 Last-Modified；有變就換成新版（12-25：原本 v10、v16 兩套併成這一套）。
// 看得見的時候絕對不自己換（本人 12-02、12-24），只在最上面出一條；切到背景 3 秒後才自己換，
// 而且要沒有打到一半的字、沒有開著的文件、沒有勾到一半還沒送出的卡、沒有還沒送出的附件。
const UP={list:null,page:null,pending:false};
function upTyping(){return Array.from(document.querySelectorAll('textarea,input[type=text],input:not([type])')).some(x=>x.value&&x.value.trim()&&x.value.trim()!==(x.dataset.saved||''))}
function upReading(){return !$('drawer').hidden||[...document.querySelectorAll('iframe')].some(f=>f.title==='文件'&&f.offsetParent)}   // 文件開著（12-24）：重載會關掉，切到背景也先不換
function upBusy(){return upTyping()||upReading()||Object.keys(T.dirty).length>0||CH.files.length>0}
function upBanner(){
  if($('v10up'))return;
  const b=el('button','v10up','中控台有新版，按這裡更新（還沒送出的字和勾選，請先送出）');b.id='v10up';b.type='button';
  b.onclick=()=>location.reload();document.body.appendChild(b);
}
function upGo(){if(!UP.pending)return;if(document.hidden&&!upBusy())location.reload();else upBanner()}
async function upCheck(){
  try{
    const r=await fetch('projects.json?t='+Date.now(),{cache:'no-store'});const t=r.ok?await r.text():null;
    const h=await fetch(location.pathname+'?t='+Date.now(),{method:'HEAD',cache:'no-store'});const m=h.ok?h.headers.get('Last-Modified'):null;
    if(UP.list===null&&UP.page===null){UP.list=t;UP.page=m;return}
    if(UP.list===null)UP.list=t;if(UP.page===null)UP.page=m;
    if((t!==null&&t!==UP.list)||(m&&UP.page&&m!==UP.page))UP.pending=true;
  }catch(e){/* offline: try again next round */}
  upGo();
}
upCheck();setInterval(upCheck,60000);
document.addEventListener('visibilitychange',()=>{if(!document.hidden)upCheck();else setTimeout(()=>{if(document.hidden)upGo()},3000)});

// ---- v10c（12-02）：唯讀作品頁（projects.json 的 readonly:true）：已完結的作品，只看文件、資產、試玩，沒有對話與 AI 格 ----
function roPaint(){
  const p=PROJECTS.find(x=>x.path===S.p),ro=!!(p&&p.readonly);
  document.body.classList.toggle('v10ro',ro);
  let n=$('v10ronote');
  if(ro&&!n){n=el('div','v10ronote','這是已經完結的作品，這一頁只供查看：右邊可以看文件、美術資產與商店連結。沒有開 AI 格，所以不能在這裡對話。');n.id='v10ronote';const c=document.querySelector('.composer');if(c)c.before(n)}
  if(n)n.hidden=!ro;
  const w=$('v10pn');if(w&&ro){w.textContent='';w.appendChild(el('span','lb','已完結的作品，沒有開著的格子'))}
  // 完結的作品不該有「等你處理」：藏掉那個分頁與數字（審圖台的舊待審項目不算），預設看規格書
  const tabs=Array.from(document.querySelectorAll('[role=tab]'));
  const todo=tabs.find(t=>t.textContent.trim().startsWith('待我處理')),docs=tabs.find(t=>t.textContent.trim().startsWith('規格書'));
  if(todo)todo.hidden=ro;
  if(ro&&docs&&todo&&todo.classList.contains('on'))docs.click();
  for(const q of PROJECTS.filter(x=>x.readonly)){const b=document.querySelector('.proj[data-p="'+q.path+'"]');if(b)b.classList.add('v10nobadge')}
}
const switch10c=switchProject;
switchProject=function(path){switch10c(path);roPaint()};
{const t=setInterval(()=>{if(PROJECTS.length&&S.p){clearInterval(t);roPaint()}},300);}

// ---- v10d（12-03）：一般的讀取加 20 秒逾時 ----
// 伺服器重開（例如重開機）當下正在送出的讀取會永遠等不到回應，總覽就卡在「抓不到資料」直到手動重新整理。
// 只對沒有自帶中止訊號的 GET／HEAD 加逾時；對話的長輪詢自帶訊號、上傳是 POST，都不受影響。
{const f0=window.fetch.bind(window);
 window.fetch=function(u,o){o=o||{};const m=String(o.method||'GET').toUpperCase();
  if(!o.signal&&(m==='GET'||m==='HEAD')&&typeof AbortSignal!=='undefined'&&AbortSignal.timeout)o=Object.assign({},o,{signal:AbortSignal.timeout(20000)});
  return f0(u,o)};}
