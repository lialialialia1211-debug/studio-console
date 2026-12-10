
// ======================= v6：四個分頁、資產只歸各專案、分類順序、聊天整理 =======================
// ---- 分頁：待我處理／規格書／美術資產／紀錄（規格書與美術資產共用原本的資料面板） ----
const setTab0=setTab;
setTab=function(t,k){
  if(t==='docs'||t==='assets'){S.dataMode=t;setTab0('data',k)}else setTab0(t,k);
  paintTabs();
};
function viewNow(){return S.tab==='data'?(S.dataMode||'docs'):S.tab}
function paintTabs(){
  const v=viewNow();
  document.querySelectorAll('.tab').forEach(b=>{const on=b.dataset.tab===v;b.classList.toggle('on',on);b.setAttribute('aria-selected',on)});
  if($('app').dataset.m!=='chat')$('app').dataset.m=v;
  document.querySelectorAll('#bottom button').forEach(b=>b.classList.toggle('on',b.dataset.m===$('app').dataset.m));
}
const setMode0=setMode;
setMode=function(m){setMode0(m);paintTabs()};

// ---- 每個專案的東西只屬於那個專案：換專案時把檢視狀態全部清掉 ----
function viewReset(){
  Object.assign(A,{scope:'proj',view:'all',cat:'',q:'',status:'',tag:'',pf:'',sel:null,ver:null,cmp:false,cmpA:null,cmpB:null,multi:false,all:null,drag:null,dragCat:null});
  A.picked.clear();A.closed.clear();CATS=null;
  T.type='';T.old=false;T.doneType='';T.doneDay='';T.dirty={};T.want=null;histQ='';histDay='';
  lbClose();document.querySelectorAll('.modal,.ddmenu').forEach(e=>e.remove());modalN=0;
}
const switch6=switchProject;
switchProject=function(path){if(path===S.p)return;viewReset();switch6(path);paintTabs()};

// ---- 美術資產的分類順序：照遊戲美術的優先順序，不照筆畫 ----
const DEF_CATS=[{name:'角色',children:['立繪','Q版小人','表情與差分']},{name:'主視覺',children:['標題圖','宣傳圖','商店圖']},{name:'介面',children:['框與面板','按鈕','圖示','小元件','字體']},
  {name:'怪物',children:[]},{name:'寵物與夥伴',children:[]},{name:'場景',children:['地板','背景','場外']},{name:'特效',children:[]},{name:'道具與裝備圖示',children:[]},
  {name:'規範',children:['色票','字體','說明']},{name:'其他',children:[]}];
let CATS=null;
async function loadCats(){
  const g=gen;let c=null;
  if(S.catsV){try{const r=await fetch(DURL()+'asset_categories.json?t='+Date.now(),{cache:'no-store'});if(r.ok){const j=await r.json();const o=Array.isArray(j)?j:j.order;if(Array.isArray(o))c=o.filter(x=>x&&x.name).map(x=>({name:String(x.name),children:Array.isArray(x.children)?x.children.map(String):[]}))}}catch(e){}}
  if(g!==gen)return;
  CATS=c||DEF_CATS.map(x=>({name:x.name,children:x.children.slice()}));
  if(S.tab==='data'&&S.dataMode==='assets')drawAssets();
}
const apply6=apply;
apply=function(d){const v=d.cats_v||0;apply6(d);if(v!==S.catsV||!CATS){S.catsV=v;loadCats()}};
function catNodes(cnt){   // 依設定的順序排出整棵樹：[{path,label,depth,n,kids,known}]；設定檔沒列的排最後
  const cats=CATS||DEF_CATS,paths=[...cnt.keys()],out=[],zh=(a,b)=>a.localeCompare(b,'zh-Hant');
  const kidsOf=p=>paths.filter(x=>x.startsWith(p+'/')&&x.split('/').length===p.split('/').length+1);
  const walk=(p,depth,known,order)=>{
    const ks=kidsOf(p),names=ks.map(k=>k.split('/').pop());
    const sorted=[...(order||[]).filter(n=>names.includes(n)),...names.filter(n=>!(order||[]).includes(n)).sort(zh)];
    out.push({path:p,label:p.split('/').pop(),depth,n:cnt.get(p)||0,kids:ks.length>0,known,order:sorted});
    for(const n of sorted)walk(p+'/'+n,depth+1,known,null);
  };
  for(const c of cats)walk(c.name,0,true,c.children);
  const extra=paths.filter(p=>!p.includes('/')&&!cats.some(c=>c.name===p)).sort(zh);
  for(const p of extra)walk(p,0,false,null);
  return out;
}
async function catMove(path,before){   // 把一個分類拖到另一個同層分類前面
  const nodes=catNodes(new Map(aAll().flatMap(a=>{const ps=a.cat.split('/');return ps.map((_,i)=>[ps.slice(0,i+1).join('/'),1])})));
  const cats=(CATS||DEF_CATS).map(c=>({name:c.name,children:c.children.slice()}));
  for(const n of nodes)if(n.depth===0){let c=cats.find(x=>x.name===n.path);if(!c){c={name:n.path,children:[]};cats.push(c)}for(const k of n.order)if(!c.children.includes(k))c.children.push(k)}
  const pp=path.split('/'),bp=before.split('/');
  if(pp.length!==bp.length||pp.length>2||pp.slice(0,-1).join('/')!==bp.slice(0,-1).join('/')||path===before){toast('分類只能在同一層裡調整順序');return}
  if(pp.length===1){const i=cats.findIndex(c=>c.name===path),it=cats.splice(i,1)[0];cats.splice(cats.findIndex(c=>c.name===before),0,it)}
  else{const c=cats.find(x=>x.name===pp[0]),i=c.children.indexOf(pp[1]);c.children.splice(i,1);c.children.splice(c.children.indexOf(bp[1]),0,pp[1])}
  CATS=cats;drawAssets();
  await aSend(S.p,{action:'cat_order',order:cats,moved:path,before});
}
async function loadAssets(){
  const g=gen;A.scope='proj';
  if(!S.assets){
    try{
      const r=await fetch(DURL()+'assets.json?t='+Date.now(),{cache:'no-store'});
      const a=r.ok?await r.json():[];
      if(g!==gen)return;
      S.assets=Array.isArray(a)?a.filter(aOk):[];
    }catch(e){if(g!==gen)return;S.assets=[]}
  }
  if(!CATS)await loadCats();
  if(g===gen&&S.tab==='data'&&S.dataMode==='assets')drawAssets();
}
function aAll(){return (S.assets||[]).map(a=>aNorm(a,S.p,(PROJ&&PROJ.name)||S.p))}
function drawAssets(){
  const body=$('dBody');if(!body||S.dataMode!=='assets')return;
  if(!$('amBar')){
    body.className='dbody flush';
    body.innerHTML=`<div class="am" id="am"><div class="am-bar fold" id="amBar">
<div class="am-r keepm"><input id="amQ" placeholder="搜尋名稱、標籤、備註、筆記" aria-label="搜尋資產"><button class="btn fbtn" id="amFold">篩選</button><button class="btn primary" id="amNew">新增資產</button><button class="chipb" id="amMulti">多選</button><span class="rvsum" id="amSum"></span></div>
<div class="am-r am-r2"><button class="chipb" data-view="all">全部</button><button class="chipb" data-view="mine">收藏／我的筆記</button>
<select id="amCat" class="mcat" aria-label="分類"></select>
<select id="amSt" aria-label="狀態"><option value="">全部狀態</option><option>定稿</option><option>使用中</option><option>暫時可用</option><option>候選</option><option>要重做</option><option>作廢</option></select>
<select id="amTag" aria-label="標籤"></select>
<span class="seg" role="group" aria-label="縮圖大小"><button data-size="s">小</button><button data-size="m">中</button><button data-size="l">大</button></span>
<span class="seg" role="group" aria-label="縮圖底色"><button data-bg="dark">深底</button><button data-bg="light">淺底</button></span></div></div>
<div class="batchbar" id="amBatch" hidden><b id="amBn"></b><button class="btn" data-b="all">全選目前顯示的</button><button class="btn" data-b="tag_add">加標籤</button><button class="btn" data-b="recat">改分類</button><button class="btn" data-b="redo">標成要重做</button><button class="btn danger" data-b="dead">標成作廢</button><button class="btn" data-b="x">結束多選</button></div>
<div class="am-main"><aside class="am-tree" id="amTree" aria-label="分類"></aside><div class="am-grid" id="amGrid"></div><aside class="am-detail" id="amDetail" hidden></aside></div></div>`;
    $('amQ').value=A.q;
    $('amBar').addEventListener('click',e=>{const b=e.target.closest('button');if(!b)return;
      if(b.dataset.view)aSet('view',b.dataset.view);else if(b.dataset.size)aSet('size',b.dataset.size);else if(b.dataset.bg)aSet('bg',b.dataset.bg);
      else if(b.id==='amFold'){A.barOpen=!A.barOpen;drawAssets()}else if(b.id==='amNew')aCreate();
      else if(b.id==='amMulti'){A.multi=!A.multi;A.picked.clear();A.sel=null;drawAssets()}});
    $('amBatch').addEventListener('click',e=>{const b=e.target.closest('button');if(!b)return;const k=b.dataset.b;
      if(k==='x'){A.multi=false;A.picked.clear();drawAssets()}else if(k==='all'){aFilter(false).forEach(a=>A.picked.add(a._k));drawAssets()}else aBatch(k)});
    $('amQ').oninput=e=>{A.q=e.target.value;drawAssets()};
    $('amSt').onchange=e=>aSet('status',e.target.value);$('amTag').onchange=e=>aSet('tag',e.target.value);$('amCat').onchange=e=>aSet('cat',e.target.value);
    const grid=$('amGrid');
    grid.addEventListener('dragover',e=>{if([...e.dataTransfer.types].includes('Files'))e.preventDefault()});
    grid.addEventListener('drop',e=>{const f=[...e.dataTransfer.files].find(x=>x.type.startsWith('image/'));if(f){e.preventDefault();aCreate(f)}});
  }
  const am=$('am');am.className='am size-'+A.size+(A.bg==='light'?' light':'');
  $('amBar').classList.toggle('fold',!A.barOpen);$('amFold').textContent=A.barOpen?'收起篩選':'篩選';
  $('amBar').querySelectorAll('button').forEach(b=>{
    if(b.dataset.view)b.classList.toggle('on',b.dataset.view===A.view);else if(b.dataset.size)b.classList.toggle('on',b.dataset.size===A.size);else if(b.dataset.bg)b.classList.toggle('on',b.dataset.bg===A.bg)});
  $('amMulti').classList.toggle('on',A.multi);$('amBatch').hidden=!A.multi;$('amBn').textContent='已選 '+A.picked.size+' 項';
  const all=aAll(),base=aFilter(true);
  const tags=[...new Set(all.flatMap(a=>a.tags))].sort((a,b)=>a.localeCompare(b,'zh-Hant'));
  const ts=$('amTag');if(ts.dataset.k!==tags.join('\u0001')){ts.dataset.k=tags.join('\u0001');ts.innerHTML='<option value="">全部標籤</option>'+tags.map(t=>`<option>${esc(t)}</option>`).join('')}
  if(A.tag&&!tags.includes(A.tag))A.tag='';ts.value=A.tag;$('amSt').value=A.status;
  // 分類樹：照設定的順序；空的預設分類也列出來（灰色、0）
  const cnt=new Map();
  for(const a of base){const parts=a.cat.split('/');for(let i=1;i<=parts.length;i++){const k=parts.slice(0,i).join('/');cnt.set(k,(cnt.get(k)||0)+1)}}
  const nodes=catNodes(cnt),order=new Map(nodes.map((n,i)=>[n.path,i]));
  if(A.cat&&!order.has(A.cat))A.cat='';
  const list=aFilter(false).sort((a,b)=>(order.get(a.cat)??1e6)-(order.get(b.cat)??1e6)||String(b.date||'').localeCompare(String(a.date||''))||String(a.title).localeCompare(String(b.title),'zh-Hant'));
  const tree=$('amTree');tree.textContent='';
  const row=(n)=>{
    const path=n?n.path:'',depth=n?n.depth:0,num=n?n.n:base.length;
    const b=el('div','trow'+(A.cat===path?' on':'')+(n&&depth===0?' lv0':'')+(n&&!num?' zero':''));b.style.paddingLeft=(8+depth*16)+'px';b.tabIndex=0;b.setAttribute('role','button');
    const c=el('span','caret',n&&n.kids?(A.closed.has(path)?'▸':'▾'):'');
    if(n&&n.kids)c.onclick=e=>{e.stopPropagation();A.closed.has(path)?A.closed.delete(path):A.closed.add(path);drawAssets()};
    b.appendChild(c);b.appendChild(el('span','tn',n?n.label:'全部'));
    if(n&&num){const rn=el('button','ren','改名');rn.title='把這個分類改名（底下的資產一起改）';
      rn.onclick=async e=>{e.stopPropagation();const v=await askForm('分類改名',[{k:'to',label:'「'+path+'」改成',type:'text',value:path,required:true},{type:'info',label:'這個分類底下的 '+num+' 項資產會一起搬過去。'}],'改名');
        if(v&&v.to!==path){if(await aSend(S.p,{action:'cat_rename',from:path,to:v.to})){A.cat='';drawAssets()}}};b.appendChild(rn)}
    b.appendChild(el('span','tc',String(num)));
    b.onclick=()=>aSet('cat',path);b.onkeydown=e=>{if(e.key==='Enter')aSet('cat',path)};
    if(n){
      if(depth<2&&!isMobile()){b.draggable=true;b.title='拖曳可以調整分類的順序';
        b.addEventListener('dragstart',e=>{A.dragCat=path;A.drag=null;e.dataTransfer.effectAllowed='move';e.dataTransfer.setData('text/plain',path)});
        b.addEventListener('dragend',()=>setTimeout(()=>{A.dragCat=null},50))}
      b.addEventListener('dragover',e=>{if(A.drag){e.preventDefault();b.classList.add('dropok')}else if(A.dragCat&&A.dragCat!==path){e.preventDefault();b.classList.add('dropcat')}});
      b.addEventListener('dragleave',()=>b.classList.remove('dropok','dropcat'));
      b.addEventListener('drop',async e=>{e.preventDefault();b.classList.remove('dropok','dropcat');
        if(A.dragCat){const p=A.dragCat;A.dragCat=null;catMove(p,path);return}
        const ks=A.drag||[];A.drag=null;if(!ks.length)return;
        const ids=ks.map(k=>k.split('|').slice(1).join('|'));
        if(ids.length===1)await aSend(S.p,{action:'recat',id:ids[0],cat:path});else if(await aSend(S.p,{action:'batch',ids,op:'recat',cat:path})){A.picked.clear();drawAssets()}});
    }
    tree.appendChild(b)};
  row(null);
  let sep=false;
  for(const n of nodes){
    const ps=n.path.split('/');let hidden=false;
    for(let i=1;i<ps.length;i++)if(A.closed.has(ps.slice(0,i).join('/')))hidden=true;
    if(hidden)continue;
    if(!n.known&&!sep&&n.depth===0){sep=true;tree.appendChild(el('div','tsep','未分類順序（設定檔沒列到的）'))}
    row(n);
  }
  const cs=$('amCat'),ck=nodes.map(n=>n.path+':'+n.n).join('\u0001')+base.length;
  if(cs.dataset.k!==ck){cs.dataset.k=ck;cs.innerHTML=`<option value="">全部分類（${base.length}）</option>`+nodes.map(n=>`<option value="${esc(n.path)}">${esc('　'.repeat(n.depth)+n.label)}（${n.n}）</option>`).join('')}
  cs.value=A.cat;
  $('amSum').textContent=all.length?'共 '+all.length+' 項'+(list.length!==all.length?'，顯示 '+list.length+' 項':''):'';
  // 縮圖格：分組順序跟分類樹一樣；每個第一層分類一個標題與數量
  const grid=$('amGrid'),top=grid.scrollTop;grid.textContent='';
  if(!S.assets)grid.appendChild(el('div','loading-box','讀取資產中…'));
  else if(!all.length)grid.appendChild(emptyBox('這個專案還沒有登錄美術資產','按上面的「新增資產」，或把圖檔直接拖進來；主企劃定稿時也會登錄。'));
  else if(!list.length)grid.appendChild(emptyBox(A.view==='mine'?'還沒有收藏或寫過筆記的資產':'沒有符合的資產',A.view==='mine'?'在資產詳情按「收藏」或加筆記，就會出現在這裡。':'換個搜尋字，或把篩選條件清掉。'));
  else{
    const frag=document.createDocumentFragment();let lastTop=null;
    for(const c of [...new Set(list.map(a=>a.cat))]){
      const rows=list.filter(a=>a.cat===c),t=c.split('/')[0];
      if(t!==lastTop){lastTop=t;const h=el('div','sec sec0',t);h.appendChild(el('small','',list.filter(a=>a.cat.split('/')[0]===t).length+' 項'));frag.appendChild(h)}
      if(c!==t)frag.appendChild(el('div','sec sub',c.split('/').slice(1).join(' ／ ')+'（'+rows.length+'）'));
      const g=el('div','acards');
      for(const a of rows){
        const b=el('button','acard'+(a._k===A.sel?' on':'')+(a.status==='作廢'?' dead':'')+(A.picked.has(a._k)?' pick':''));b.title=a.title;
        const th=el('div','ath');aThumb(a,th);
        if(A.multi)th.appendChild(el('span','ck',A.picked.has(a._k)?'✓':''));else if(a.star)th.appendChild(el('span','star','★'));
        if(a.versions.length>1)th.appendChild(el('span','vn','共 '+a.versions.length+' 版'));
        b.appendChild(th);b.appendChild(el('b','',a.title));
        const sm=el('small');
        if(a.kind==='image')sm.appendChild(el('span','verdict '+(ST_CLS[a.status]||''),a.status));else sm.appendChild(el('span','verdict',KIND[a.kind]));
        if(a.boss_notes.length)sm.appendChild(document.createTextNode(' 筆記 '+a.boss_notes.length));
        b.appendChild(sm);
        b.onclick=()=>{if(A.multi){A.picked.has(a._k)?A.picked.delete(a._k):A.picked.add(a._k)}else{A.sel=a._k;A.ver=null;A.cmp=false}drawAssets()};
        if(!isMobile()){b.draggable=true;b.addEventListener('dragstart',e=>{A.dragCat=null;A.drag=A.multi&&A.picked.has(a._k)?[...A.picked]:[a._k];e.dataTransfer.effectAllowed='move';e.dataTransfer.setData('text/plain',a.title)});
          b.addEventListener('dragend',()=>{setTimeout(()=>{A.drag=null},50)})}
        g.appendChild(b);
      }
      frag.appendChild(g);
    }
    grid.appendChild(frag);grid.scrollTop=top;
  }
  aDetail(all,list);
}

// ---- 聊天：系統類訊息縮成一行小條、連續同一人合併頭銜、可收合成窄欄 ----
const SYS_KINDS={pin:1,item:1,close:1,review:1,decide:1,doc:1,asset:1};
let chPrev=null;
function chatDraw(lines,box){
  for(const m of lines){
    const day=(m.at||'').slice(0,10);
    if(day&&day!==S.lastDay){S.lastDay=day;box.appendChild(el('div','day',md(m.at)));chPrev=null}
    const n=msgNode(m),sys=!!SYS_KINDS[m.kind],who=m.from+'|'+(m.who||''),t=Date.parse(m.at)||0;
    if(sys){n.classList.add('sys');const b=n.querySelector('.bubble');if(b&&!n.classList.contains('pin')){b.title=m.text||'';b.onclick=()=>n.classList.toggle('open')}}
    else if(chPrev&&!chPrev.sys&&chPrev.who===who&&t-chPrev.t<5*60000)n.classList.add('cont');
    chPrev={sys,who,t};
    box.appendChild(n);
  }
}
const chatRedraw0=chatRedraw;
chatRedraw=function(){chPrev=null;chatRedraw0()};
{const rail=el('button','chatrail','聊天');rail.id='chatRail';rail.title='展開聊天欄';rail.appendChild(el('i'));document.querySelector('.chat').appendChild(rail);
 const b=el('button','mini','收合聊天');b.id='chatMin';b.title='把聊天欄收成窄欄，舞台變寬（螢幕比較小的時候用）';$('projs').before(b);
 const set=on=>{$('app').classList.toggle('chatmin',on);b.textContent=on?'展開聊天':'收合聊天';try{localStorage.setItem('console:chatmin',on?'1':'0')}catch(e){}
   if(!on){rail.classList.remove('new');const x=$('msgs');x.scrollTop=x.scrollHeight}};
 b.onclick=()=>set(!$('app').classList.contains('chatmin'));rail.onclick=()=>set(false);
 try{if(localStorage.getItem('console:chatmin')==='1'&&!isMobile())set(true)}catch(e){}}
const addChat6=addChat;
addChat=function(lines){addChat6(lines);if(S.loaded&&$('app').classList.contains('chatmin')&&lines.some(m=>m.from!=='boss'))$('chatRail').classList.add('new')};
