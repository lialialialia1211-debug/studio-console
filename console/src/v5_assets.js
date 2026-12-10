
// ======================= v5：資產管理（新增、版本、改名、改分類、拖曳、批次、設計規範、跨專案記錄） =======================
Object.assign(A,{multi:false,picked:new Set(),drag:null,barOpen:false});
const KIND={palette:'色票',font:'字體',text:'說明'};
const ERRZH={'tag already there':'這個標籤已經有了','reason required':'請寫原因','no such asset':'找不到這個資產，可能剛被移除','bad category':'分類名稱不對（最多六層、每層 40 字內）','bad tag':'標籤太長或是空的',
  'name required':'請填名稱','no asset in that category':'這個分類底下沒有資產','file is not one of this project\'s uploads':'圖檔沒有傳成功，請再試一次','empty note':'筆記是空的'};
function zhErr(e){e=String(e||'').replace(/^invalid payload: /,'');return ERRZH[e]||('請再試一次'+(e?'（'+e+'）':''))}
async function post(action,body){
  try{
    const r=await fetch(api(action),{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
    const j=await r.json().catch(()=>({}));
    if(!r.ok){toast(r.status===403?'沒有權限：這個中控台只開放給 '+OWNER+' 本人':'沒送出去，'+zhErr(j.error));return null}
    return j;
  }catch(e){toast('沒送出去：現在連不上，連線恢復後請再按一次');return null}
}
function aNorm(a,p,pn){
  const kind=a.kind||'image';
  const vs=kind!=='image'?[]:(Array.isArray(a.versions)&&a.versions.length)?a.versions:[{v:1,src:a.src,thumb:a.thumb||'',date:a.date||'',note:'',w:a.w,h:a.h,current:true}];
  const cur=vs.find(v=>v.current)||vs[vs.length-1]||null;
  return Object.assign({},a,{kind,_p:p,_pn:pn,_k:p+'|'+a.id,cat:String(a.cat||(kind==='image'?'未分類':'規範/'+KIND[kind])).replace(/／/g,'/'),tags:Array.isArray(a.tags)?a.tags:[],
    status:a.status||'定稿',versions:vs,_cur:cur,boss_notes:Array.isArray(a.boss_notes)?a.boss_notes:[],star:!!a.star,source:a.source||'',used_in:a.used_in||'',note:a.note||'',colors:Array.isArray(a.colors)?a.colors:[]});
}
const aOk=x=>x&&x.id&&(x.src||x.kind);
async function loadAssets(){
  const g=gen;
  if(A.scope==='all'){
    if(!A.all){
      const out=[];
      await Promise.all(PROJECTS.map(async p=>{try{
        const r=await fetch('/'+enc(p.path)+'/'+enc(CONSOLE)+'/data/assets.json?t='+Date.now(),{cache:'no-store'});if(!r.ok)return;
        const a=await r.json();if(Array.isArray(a))for(const x of a)if(aOk(x))out.push(aNorm(x,p.path,p.name||p.path))}catch(e){}}));
      if(g!==gen)return;A.all=out;
    }
  }else if(!S.assets){
    try{
      const r=await fetch(DURL()+'assets.json?t='+Date.now(),{cache:'no-store'});
      const a=r.ok?await r.json():[];
      if(g!==gen)return;
      S.assets=Array.isArray(a)?a.filter(aOk):[];
    }catch(e){if(g!==gen)return;S.assets=[]}
  }
  if(S.tab==='data'&&S.dataMode==='assets')drawAssets();
}
function aAll(){return A.scope==='all'?(A.all||[]):(S.assets||[]).map(a=>aNorm(a,S.p,(PROJ&&PROJ.name)||S.p))}
function aText(a){return [a.title,a.cat,a.tags.join(' '),a.note,a.used_in,a.source,a.status,a.status_reason||'',a.date||'',a._pn,a.boss_notes.map(n=>n.text).join(' '),a.versions.map(v=>v.note||'').join(' '),
  a.colors.map(c=>(c.hex||'')+' '+(c.name||'')).join(' '),a.family||'',a.usage||'',a.text||''].join(' ').toLowerCase()}
function aCats(){return [...new Set(aAll().map(a=>a.cat))].sort((a,b)=>a.localeCompare(b,'zh-Hant'))}
async function aSend(proj,body,quiet){
  try{
    const r=await fetch('/__console/'+enc(proj)+'/asset',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
    const j=await r.json().catch(()=>({}));
    if(!r.ok){toast('沒存成功，'+zhErr(j.error));return null}
    if(!quiet)toast('已記下，主企劃會收到',true);
    if(proj===S.p)S.assets=null;A.all=null;await loadAssets();return j;
  }catch(e){toast('沒存成功：現在連不上，請再試一次');return null}
}
function aPost(a,body){return aSend(a._p,Object.assign({id:a.id},body))}
async function aCreate(file0){
  const v=await askForm('新增資產',[{k:'file',label:'圖檔',type:'file',required:true,value:file0},{k:'title',label:'名稱',type:'text',required:true},
    {k:'cat',label:'分類（用「/」分層，例如 寵物/凍凍；點下面現有的，或直接打新的）',type:'cat',cats:aCats(),value:A.cat||''},
    {k:'tags',label:'標籤（用逗號分開，可不填）',type:'text'},{k:'note',label:'備註（可不填）',type:'area'}],'新增');
  if(!v)return;
  const up=await uploadImg(v.file,'asset');if(!up)return;
  const r=await aSend(S.p,{action:'create',title:v.title,cat:v.cat||'未分類',tags:v.tags.split(/[,，、]+/).map(s=>s.trim()).filter(Boolean),note:v.note,src:up.url});
  if(r&&r.line&&r.line.data){A.sel=S.p+'|'+r.line.data.asset;drawAssets()}
}
async function aBatch(op){
  const ids=[...A.picked].map(k=>k.split('|').slice(1).join('|'));if(!ids.length){toast('先點要一起處理的資產');return}
  let body=null;
  if(op==='tag_add'){const v=await askForm('一次加標籤（'+ids.length+' 項）',[{k:'tag',label:'標籤',type:'text',required:true}],'加上');if(v)body={tag:v.tag}}
  else if(op==='recat'){const v=await askForm('一次改分類（'+ids.length+' 項）',[{k:'cat',label:'搬到哪個分類',type:'cat',cats:aCats(),required:true}],'搬過去');if(v)body={cat:v.cat}}
  else{const st=op==='dead'?'作廢':'要重做';op='status';
    const v=await askForm('一次標成'+st+'（'+ids.length+' 項）',[{k:'reason',label:'原因',type:'text',required:true}],'標成'+st,st==='作廢');if(v)body={status:st,reason:v.reason}}
  if(!body)return;
  if(await aSend(S.p,Object.assign({action:'batch',ids,op},body))){A.picked.clear();A.multi=false;drawAssets()}
}
function aSet(k,v){A[k]=v;if(k==='size'||k==='bg')try{localStorage.setItem('console:a'+k,v)}catch(e){}drawAssets()}
function aScope(sc){A.scope=sc;A.sel=null;A.cat='';A.multi=false;A.picked.clear();if(sc==='all')A.all=null;loadAssets()}
function aThumb(a,box){   // 縮圖格裡的一格：圖、色票、字體、說明
  if(a.kind==='palette'){const s=el('div','swatches');for(const c of a.colors.slice(0,10)){const i=el('i');i.style.background=c.hex;s.appendChild(i)}box.appendChild(s)}
  else if(a.kind==='font'){const s=el('div','fsample',a.sample||'字體 Aa 123');s.style.fontFamily='"'+(a.family||'')+'",sans-serif';box.appendChild(s)}
  else if(a.kind==='text')box.appendChild(el('div','tsample',(a.text||'').slice(0,120)));
  else{const img=el('img');img.loading='lazy';img.decoding='async';img.src=urlOf(a._cur.thumb||a._cur.src);img.alt=a.title;img.draggable=false;box.appendChild(img)}
}
function drawAssets(){
  const body=$('dBody');if(!body||S.dataMode!=='assets')return;
  const ro=A.scope==='all';
  if(!$('amBar')){
    body.className='dbody flush';
    body.innerHTML=`<div class="am" id="am"><div class="am-bar fold" id="amBar">
<input id="amQ" class="keepm" placeholder="搜尋名稱、標籤、備註、筆記" aria-label="搜尋資產">
<button class="btn fbtn keepm" id="amFold">篩選</button>
<button class="btn primary keepm" id="amNew">新增資產</button>
<button class="chipb" data-view="all">全部</button><button class="chipb" data-view="mine">收藏／我的筆記</button>
<button class="chipb" data-scope="proj">本專案</button><button class="chipb" data-scope="all">全部專案</button>
<select id="amProj" aria-label="專案"></select><select id="amCat" class="mcat" aria-label="分類"></select>
<select id="amSt" aria-label="狀態"><option value="">全部狀態</option><option>定稿</option><option>使用中</option><option>候選</option><option>要重做</option><option>作廢</option></select>
<select id="amTag" aria-label="標籤"></select>
<span class="seg" role="group" aria-label="縮圖大小"><button data-size="s">小</button><button data-size="m">中</button><button data-size="l">大</button></span>
<span class="seg" role="group" aria-label="縮圖底色"><button data-bg="dark">深底</button><button data-bg="light">淺底</button></span>
<button class="chipb" id="amMulti">多選</button><span class="rvsum" id="amSum"></span></div>
<div class="batchbar" id="amBatch" hidden><b id="amBn"></b><button class="btn" data-b="all">全選目前顯示的</button><button class="btn" data-b="tag_add">加標籤</button><button class="btn" data-b="recat">改分類</button><button class="btn" data-b="redo">標成要重做</button><button class="btn danger" data-b="dead">標成作廢</button><button class="btn" data-b="x">結束多選</button></div>
<div class="am-main"><aside class="am-tree" id="amTree" aria-label="分類"></aside><div class="am-grid" id="amGrid"></div><aside class="am-detail" id="amDetail" hidden></aside></div></div>`;
    $('amQ').value=A.q;
    $('amBar').addEventListener('click',e=>{const b=e.target.closest('button');if(!b)return;
      if(b.dataset.view)aSet('view',b.dataset.view);else if(b.dataset.scope)aScope(b.dataset.scope);
      else if(b.dataset.size)aSet('size',b.dataset.size);else if(b.dataset.bg)aSet('bg',b.dataset.bg);
      else if(b.id==='amFold'){A.barOpen=!A.barOpen;drawAssets()}else if(b.id==='amNew')aCreate();
      else if(b.id==='amMulti'){A.multi=!A.multi;A.picked.clear();A.sel=null;drawAssets()}});
    $('amBatch').addEventListener('click',e=>{const b=e.target.closest('button');if(!b)return;const k=b.dataset.b;
      if(k==='x'){A.multi=false;A.picked.clear();drawAssets()}else if(k==='all'){aFilter(false).forEach(a=>A.picked.add(a._k));drawAssets()}else aBatch(k)});
    $('amQ').oninput=e=>{A.q=e.target.value;drawAssets()};
    $('amSt').onchange=e=>aSet('status',e.target.value);$('amTag').onchange=e=>aSet('tag',e.target.value);
    $('amCat').onchange=e=>aSet('cat',e.target.value);$('amProj').onchange=e=>aSet('pf',e.target.value);
    const grid=$('amGrid');   // 把圖檔直接拖進來＝新增資產
    grid.addEventListener('dragover',e=>{if([...e.dataTransfer.types].includes('Files'))e.preventDefault()});
    grid.addEventListener('drop',e=>{const f=[...e.dataTransfer.files].find(x=>x.type.startsWith('image/'));if(f&&A.scope==='proj'){e.preventDefault();aCreate(f)}});
  }
  const am=$('am');am.className='am size-'+A.size+(A.bg==='light'?' light':'');
  $('amBar').classList.toggle('fold',!A.barOpen);$('amFold').textContent=A.barOpen?'收起篩選':'篩選';
  $('amBar').querySelectorAll('button').forEach(b=>{
    if(b.dataset.view)b.classList.toggle('on',b.dataset.view===A.view);else if(b.dataset.scope)b.classList.toggle('on',b.dataset.scope===A.scope);
    else if(b.dataset.size)b.classList.toggle('on',b.dataset.size===A.size);else if(b.dataset.bg)b.classList.toggle('on',b.dataset.bg===A.bg)});
  $('amNew').hidden=ro;$('amMulti').hidden=ro;$('amMulti').classList.toggle('on',A.multi);
  $('amBatch').hidden=!A.multi||ro;$('amBn').textContent='已選 '+A.picked.size+' 項';
  const all=aAll(),base=aFilter(true),list=aFilter(false);
  const ps=$('amProj');ps.hidden=!ro;
  if(ro){const k=PROJECTS.map(p=>p.path).join();if(ps.dataset.k!==k){ps.dataset.k=k;ps.innerHTML='<option value="">全部專案</option>'+PROJECTS.map(p=>`<option value="${esc(p.path)}">${esc(p.name||p.path)}</option>`).join('')}ps.value=A.pf}
  const tags=[...new Set(all.flatMap(a=>a.tags))].sort((a,b)=>a.localeCompare(b,'zh-Hant'));
  const ts=$('amTag');if(ts.dataset.k!==tags.join('\u0001')){ts.dataset.k=tags.join('\u0001');ts.innerHTML='<option value="">全部標籤</option>'+tags.map(t=>`<option>${esc(t)}</option>`).join('')}
  if(A.tag&&!tags.includes(A.tag))A.tag='';ts.value=A.tag;$('amSt').value=A.status;
  // 分類樹
  const cnt=new Map();
  for(const a of base){const parts=a.cat.split('/');for(let i=1;i<=parts.length;i++){const k=parts.slice(0,i).join('/');cnt.set(k,(cnt.get(k)||0)+1)}}
  const paths=[...cnt.keys()].sort((a,b)=>a.localeCompare(b,'zh-Hant'));
  if(A.cat&&!cnt.has(A.cat))A.cat='';
  const tree=$('amTree');tree.textContent='';
  const row=(label,path,depth,n,kids)=>{
    const b=el('div','trow'+(A.cat===path?' on':''));b.style.paddingLeft=(8+depth*16)+'px';b.tabIndex=0;b.setAttribute('role','button');
    const c=el('span','caret',kids?(A.closed.has(path)?'▸':'▾'):'');
    if(kids)c.onclick=e=>{e.stopPropagation();A.closed.has(path)?A.closed.delete(path):A.closed.add(path);drawAssets()};
    b.appendChild(c);b.appendChild(el('span','tn',label));
    if(path&&!ro){const rn=el('button','ren','改名');rn.title='把這個分類改名（底下的資產一起改）';
      rn.onclick=async e=>{e.stopPropagation();const v=await askForm('分類改名',[{k:'to',label:'「'+path+'」改成',type:'text',value:path,required:true},{type:'info',label:'這個分類底下的 '+n+' 項資產會一起搬過去。'}],'改名');
        if(v&&v.to!==path){if(await aSend(S.p,{action:'cat_rename',from:path,to:v.to})){A.cat='';drawAssets()}}};b.appendChild(rn)}
    b.appendChild(el('span','tc',String(n)));
    b.onclick=()=>aSet('cat',path);b.onkeydown=e=>{if(e.key==='Enter')aSet('cat',path)};
    if(path&&!ro){   // 把資產拖到分類上＝改分類
      b.addEventListener('dragover',e=>{if(A.drag){e.preventDefault();b.classList.add('dropok')}});
      b.addEventListener('dragleave',()=>b.classList.remove('dropok'));
      b.addEventListener('drop',async e=>{e.preventDefault();b.classList.remove('dropok');const ks=A.drag||[];A.drag=null;if(!ks.length)return;
        const ids=ks.map(k=>k.split('|').slice(1).join('|'));
        if(ids.length===1)await aSend(S.p,{action:'recat',id:ids[0],cat:path});else if(await aSend(S.p,{action:'batch',ids,op:'recat',cat:path})){A.picked.clear();drawAssets()}});
    }
    tree.appendChild(b)};
  row('全部','',0,base.length,false);
  for(const p of paths){
    const parts=p.split('/');let hidden=false;
    for(let i=1;i<parts.length;i++)if(A.closed.has(parts.slice(0,i).join('/')))hidden=true;
    if(!hidden)row(parts[parts.length-1],p,parts.length-1,cnt.get(p),paths.some(x=>x.startsWith(p+'/')));
  }
  const cs=$('amCat'),ck=paths.map(p=>p+':'+cnt.get(p)).join('\u0001')+base.length;
  if(cs.dataset.k!==ck){cs.dataset.k=ck;cs.innerHTML=`<option value="">全部分類（${base.length}）</option>`+paths.map(p=>`<option value="${esc(p)}">${esc('　'.repeat(p.split('/').length-1)+p.split('/').pop())}（${cnt.get(p)}）</option>`).join('')}
  cs.value=A.cat;
  $('amSum').textContent=all.length?'共 '+all.length+' 項'+(list.length!==all.length?'，顯示 '+list.length+' 項':''):'';
  // 縮圖格
  const grid=$('amGrid'),top=grid.scrollTop;grid.textContent='';
  if(A.scope==='all'&&!A.all||A.scope==='proj'&&!S.assets)grid.appendChild(el('div','loading-box','讀取資產中…'));
  else if(!all.length)grid.appendChild(emptyBox('資產庫還是空的',ro?'各專案登錄資產後會列在這裡。':'按上面的「新增資產」，或把圖檔直接拖進來；主企劃定稿時也會登錄。'));
  else if(!list.length)grid.appendChild(emptyBox(A.view==='mine'?'還沒有收藏或寫過筆記的資產':'沒有符合的資產',A.view==='mine'?'在資產詳情按「收藏」或加筆記，就會出現在這裡。':'換個搜尋字，或把篩選條件清掉。'));
  else{
    const frag=document.createDocumentFragment();
    for(const c of [...new Set(list.map(a=>a.cat))]){
      const rows=list.filter(a=>a.cat===c);
      frag.appendChild(el('div','sec',c.replace(/\//g,' ／ ')+'（'+rows.length+'）'));
      const g=el('div','acards');
      for(const a of rows){
        const b=el('button','acard'+(a._k===A.sel?' on':'')+(a.status==='作廢'?' dead':'')+(A.picked.has(a._k)?' pick':''));b.title=a.title;
        const th=el('div','ath');aThumb(a,th);
        if(A.multi)th.appendChild(el('span','ck',A.picked.has(a._k)?'✓':''));
        else if(a.star)th.appendChild(el('span','star','★'));
        if(a.versions.length>1)th.appendChild(el('span','vn','共 '+a.versions.length+' 版'));
        b.appendChild(th);b.appendChild(el('b','',a.title));
        const sm=el('small');
        if(a.kind==='image')sm.appendChild(el('span','verdict '+(ST_CLS[a.status]||''),stTxt(a.status)));else sm.appendChild(el('span','verdict',KIND[a.kind]));
        if(ro)sm.appendChild(document.createTextNode(' '+a._pn));
        if(a.boss_notes.length)sm.appendChild(document.createTextNode(' 筆記 '+a.boss_notes.length));
        b.appendChild(sm);
        b.onclick=()=>{if(A.multi){A.picked.has(a._k)?A.picked.delete(a._k):A.picked.add(a._k)}else{A.sel=a._k;A.ver=null;A.cmp=false}drawAssets()};
        if(!ro&&!isMobile()){b.draggable=true;b.addEventListener('dragstart',e=>{A.drag=A.multi&&A.picked.has(a._k)?[...A.picked]:[a._k];e.dataTransfer.effectAllowed='move';e.dataTransfer.setData('text/plain',a.title)});
          b.addEventListener('dragend',()=>{setTimeout(()=>{A.drag=null},50)})}
        g.appendChild(b);
      }
      frag.appendChild(g);
    }
    grid.appendChild(frag);grid.scrollTop=top;
  }
  aDetail(all,list);
}
function aDetail(all,list){
  const box=$('amDetail'),a=A.multi?null:all.find(x=>x._k===A.sel);
  if(!a){box.hidden=true;box.textContent='';if(!A.multi)A.sel=null;return}
  const keepv={};box.querySelectorAll('[data-keep]').forEach(i=>{if(box.dataset.k===a._k)keepv[i.dataset.keep]=i.value});
  const focus=document.activeElement&&document.activeElement.dataset?document.activeElement.dataset.keep:null,top=box.dataset.k===a._k?box.scrollTop:0;
  box.hidden=false;box.dataset.k=a._k;box.textContent='';
  const ro=A.scope==='all',img=a.kind==='image';
  const i=list.findIndex(x=>x._k===a._k);
  const headr=el('div','adh');
  const prev=el('button','mini','‹ 上一張'),next=el('button','mini','下一張 ›'),x=el('button','mini','關閉');
  prev.disabled=i<=0;next.disabled=i<0||i>=list.length-1;
  const go=k=>()=>{A.sel=list[k]._k;A.ver=null;A.cmp=false;drawAssets()};
  prev.onclick=go(i-1);next.onclick=go(i+1);x.onclick=()=>{A.sel=null;drawAssets()};
  headr.appendChild(prev);headr.appendChild(next);headr.appendChild(el('span','spacer'));headr.appendChild(x);box.appendChild(headr);
  box.appendChild(el('h2','',a.title));
  const sub=el('div','kv');sub.appendChild(el('span','verdict '+(img?(ST_CLS[a.status]||''):''),img?stTxt(a.status):KIND[a.kind]));
  sub.appendChild(document.createTextNode('　'+a.cat.replace(/\//g,' ／ ')+(ro?'　'+a._pn:'')));box.appendChild(sub);
  if(a.status_reason)box.appendChild(el('div','ans',(a.status_who?(a.status_who==='local'?'本機 ':a.status_who+' '):'')+md(a.status_at)+' '+hm(a.status_at)+' 標成'+stTxt(a.status)+'：'+a.status_reason));
  const vs=a.versions,ver=vs.find(v=>v.v===A.ver)||a._cur;
  if(img){
    const shot=v=>({src:urlOf(v.src),cap:a.title+'｜第 '+v.v+' 版'+(v.current?'（現行）':'')+(v.date?'｜'+v.date:'')+(v.note?'｜'+v.note:'')});
    const shots=vs.map(shot);
    const pic=v=>{const p=el('button','abig'),im=el('img');im.src=urlOf(v.src);im.alt=a.title+' 第 '+v.v+' 版';p.title='點一下看大圖（可縮放）';p.appendChild(im);p.onclick=()=>lbOpen(shots,vs.indexOf(v));return p};
    if(A.cmp&&vs.length>1){
      const va=vs.find(v=>v.v===A.cmpA)||vs[vs.length-2],vb=vs.find(v=>v.v===A.cmpB)||vs[vs.length-1];
      const cmp=el('div','acmp');
      for(const [v,key] of [[va,'cmpA'],[vb,'cmpB']]){
        const col=el('div'),sel=el('select');sel.setAttribute('aria-label','要比較的版本');
        for(const o of vs){const op=el('option','','第 '+o.v+' 版'+(o.current?'（現行）':'')+(o.date?' '+o.date:''));op.value=o.v;sel.appendChild(op)}
        sel.value=v.v;sel.onchange=()=>{A[key]=+sel.value;drawAssets()};
        col.appendChild(sel);col.appendChild(pic(v));col.appendChild(el('small','',(v.w?v.w+'×'+v.h+'　':'')+(v.note||'')));cmp.appendChild(col);
      }
      box.appendChild(cmp);
    }else box.appendChild(pic(ver));
    if(vs.length>1){
      const vr=el('div','avers');
      for(const v of vs){const b=el('button','chipb'+(!A.cmp&&v.v===ver.v?' on':''),'第 '+v.v+' 版'+(v.current?'（現行）':''));b.title=(v.date||'')+' '+(v.note||'');b.onclick=()=>{A.ver=v.v;A.cmp=false;drawAssets()};vr.appendChild(b)}
      const c=el('button','chipb'+(A.cmp?' on':''),'兩版並排比較');c.onclick=()=>{A.cmp=!A.cmp;drawAssets()};vr.appendChild(c);
      box.appendChild(vr);
    }
  }else if(a.kind==='palette'){
    const g=el('div','bigsw');
    for(const c of a.colors){const b=el('button');b.title='點一下複製色碼';const sw=el('i');sw.style.background=c.hex;b.appendChild(sw);b.appendChild(el('span','',c.hex));if(c.name)b.appendChild(el('small','',c.name));
      b.onclick=()=>copyText(c.hex,'已複製 '+c.hex);g.appendChild(b)}
    box.appendChild(g);
  }else if(a.kind==='font'){const f=el('div','fbig',a.sample||'字體示例 Aa 123');f.style.fontFamily='"'+(a.family||'')+'",sans-serif';box.appendChild(f)}
  else box.appendChild(el('div','tbig',a.text||''));
  // 動作
  const acts=el('div','aacts');
  const act=(t,fn,cls)=>{const b=el('button','mini'+(cls?' '+cls:''),t);b.onclick=fn;acts.appendChild(b);return b};
  if(img){const d=el('a','mini','下載原圖');d.href=urlOf(ver.src);d.download=a.title+(ver.src.match(/\.[a-z]+$/i)||[''])[0];d.style.cssText='display:inline-flex;align-items:center;text-decoration:none;padding:4px 10px;border:1px solid var(--line2)';acts.appendChild(d)}
  if(a.source)act('複製原始檔路徑',()=>copyText(a.source,'已複製原始檔路徑'));
  if(!ro){
    act('改名稱',async()=>{const v=await askForm('改名稱',[{k:'title',label:'新名稱',type:'text',value:a.title,required:true}],'改名');if(v&&v.title!==a.title)aPost(a,{action:'rename',title:v.title})});
    act('改分類',async()=>{const v=await askForm('改分類',[{k:'cat',label:'搬到哪個分類（用「/」分層；點現有的，或直接打新的）',type:'cat',cats:aCats(),value:a.cat,required:true}],'搬過去');if(v&&v.cat!==a.cat)aPost(a,{action:'recat',cat:v.cat})});
    if(img)act('加新版本',async()=>{const v=await askForm('加新版本：'+a.title,[{k:'file',label:'新版的圖',type:'file',required:true},{k:'note',label:'這版改了什麼（可不填）',type:'text'}],'加上去');
      if(!v)return;const up=await uploadImg(v.file,'asset');if(up){A.ver=null;aPost(a,{action:'new_version',src:up.url,note:v.note})}});
  }
  box.appendChild(acts);
  const tb=el('dl','afields');
  const f=(k,v)=>{if(v==null||v==='')return;tb.appendChild(el('dt','',k));tb.appendChild(el('dd','',v))};
  if(img){f('尺寸',ver.w?ver.w+' × '+ver.h:'');f('這一版',(ver.date||'')+(ver.note?'　'+ver.note:''))}
  if(a.kind==='font'){f('字體',a.family);f('用途',a.usage)}
  f('定稿日',a.date);f('用在哪',a.used_in);f('來源檔',a.source);f('企劃備註',a.note);
  f('登錄',(a.added||'').slice(0,16).replace('T',' ')+(a.added_by?'（'+(a.added_by==='local'?'本機':a.added_by)+' 在頁面新增）':''));
  box.appendChild(tb);
  const tg=el('div','atags');tg.appendChild(el('b','','標籤'));
  for(const tag of a.tags){const c=el('span','atag',tag);const r=el('button','','×');r.title='移除這個標籤';r.setAttribute('aria-label','移除標籤 '+tag);r.onclick=()=>aPost(a,{action:'tag_remove',tag});c.appendChild(r);tg.appendChild(c)}
  if(!a.tags.length)tg.appendChild(el('span','kv','（還沒有）'));
  const ti=el('input');ti.placeholder='加標籤，按 Enter';ti.dataset.keep='tag';ti.setAttribute('aria-label','加標籤');ti.maxLength=40;
  ti.onkeydown=e=>{if(e.key==='Enter'&&!e.isComposing&&e.keyCode!==229&&ti.value.trim()){e.preventDefault();const v=ti.value.trim();ti.value='';aPost(a,{action:'tag_add',tag:v})}};tg.appendChild(ti);
  box.appendChild(tg);
  box.appendChild(el('div','sec','我的筆記'+(a.boss_notes.length?'（'+a.boss_notes.length+'）':'')));
  for(const n of a.boss_notes){const d=el('div','anote');d.appendChild(el('time','',md(n.at)+' '+hm(n.at)));d.appendChild(el('span','',n.text));box.appendChild(d)}
  const nt=el('textarea');nt.rows=2;nt.placeholder='寫一則筆記（主企劃會收到）';nt.dataset.keep='note';nt.setAttribute('aria-label','筆記');box.appendChild(nt);
  const r1=el('div','arow'),star=el('button','btn'+(a.star?' on':''),a.star?'★ 已收藏（按一下取消）':'☆ 收藏'),add=el('button','btn primary','加筆記');
  star.onclick=()=>aPost(a,{action:'star',on:!a.star});
  add.onclick=()=>{const v=nt.value.trim();if(!v){nt.focus();toast('先寫幾個字再按「加筆記」');return}nt.value='';aPost(a,{action:'note',text:v})};
  r1.appendChild(star);r1.appendChild(add);box.appendChild(r1);
  if(ro){const g2=el('button','btn','切到「'+a._pn+'」專案做更多');g2.style.width='100%';g2.onclick=()=>{const k=a._k,p=a._p;A.scope='proj';A.sel=k;A.cat='';if(p===S.p)loadAssets();else{switchProject(p);S.dataMode='assets';setTab('data')}};box.appendChild(g2)}
  else if(img){
    const r2=el('div','arow');
    if(a.status==='作廢'||a.status==='要重做'){
      const back=el('button','btn','改回「'+(a.status_before||'定稿')+'」');
      back.onclick=async()=>{const v=await askForm('把「'+a.title+'」從'+a.status+'改回'+stTxt(a.status_before||'定稿'),[{k:'note',label:'說明一句（可不填）',type:'text'}],'改回去');if(v)aPost(a,{action:'restore',note:v.note})};r2.appendChild(back);
    }else{
      const redo=el('button','btn','標成要重做'),dead=el('button','btn danger','標成作廢');
      const stf=st=>async()=>{const v=await askForm('把「'+a.title+'」標成'+st,[{k:'reason',label:'原因',type:'text',required:true},{type:'info',label:st==='作廢'?'作廢＝這張圖不用了。之後可以在這裡改回來。':'要重做＝請主企劃修這張圖。'}],'標成'+st,st==='作廢');if(v)aPost(a,{action:'status',status:st,reason:v.reason})};
      redo.onclick=stf('要重做');dead.onclick=stf('作廢');r2.appendChild(redo);r2.appendChild(dead);
    }
    box.appendChild(r2);
  }
  const rel=all.filter(o=>o._k!==a._k&&o.kind==='image'&&(o.cat===a.cat||o.tags.some(t=>a.tags.includes(t)))).slice(0,8);
  if(rel.length){box.appendChild(el('div','sec','相關資產（同分類或同標籤）'));const g=el('div','arel');
    for(const o of rel){const b=el('button');b.title=o.title;const im=el('img');im.loading='lazy';im.src=urlOf(o._cur.thumb||o._cur.src);im.alt=o.title;b.appendChild(im);b.onclick=()=>{A.sel=o._k;A.ver=null;A.cmp=false;drawAssets()};g.appendChild(b)}box.appendChild(g)}
  for(const k of Object.keys(keepv)){const e2=box.querySelector('[data-keep="'+k+'"]');if(e2&&!e2.value)e2.value=keepv[k]}
  if(focus){const e2=box.querySelector('[data-keep="'+focus+'"]');if(e2)e2.focus()}
  box.scrollTop=top;
}
