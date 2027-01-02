// ======================= v63（12-25 本人 18:18 通過示意並留四點）：美術資產分頁直接看遊戲現在用的圖和聲音 =======================
// 清單讀專案的 控制台/data/asset_live.json（asset_live.py 掃的；沒有這個檔的專案照原本的畫面）。縮圖、放大圖走 /__mods/assetlive/api/，捲到才讀、一律不快取。
// 遊戲裡在用的就是定稿，縮圖下面只標例外：共用、借用、還沒命名、買來的、作廢、要重做、暫時可用。
// 庫裡登記的（新增、多選、收藏、標籤、筆記、改名、改分類）照舊：掛在對到的那張圖上；分類和名字只要他改過，就以他改的為準。
const AL={d:{},busy:{},lm:{},p:'',mk:'',th:new Map(),want:new Set(),run:0,io:null,memo:null};
const AL_MK={bad:'用不到',nn:'還沒命名',share:'共用',lend:'借用',buy:'買來的'};
const alNum=n=>Number(n||0).toLocaleString('en-US'),alTop=c=>c.split('/')[0],alOn=()=>S.dataMode==='assets'&&!!AL.d[S.p];
async function alFetch(p){
  if(!p||AL.busy[p])return;
  if(dataHas(p,'live')===false){AL.d[p]=null;return}
  AL.busy[p]=true;let d=AL.d[p]||null,chg=!(p in AL.d);
  try{const r=await fetch('/'+enc(p)+'/'+enc(CONSOLE)+'/data/asset_live.json?t='+Date.now(),{cache:'no-store'});
    if(r.ok){const lm=r.headers.get('Last-Modified')||'';if(!d||!lm||lm!==AL.lm[p]){const j=await r.json();if(j&&Array.isArray(j.items)){d=j;chg=true;AL.lm[p]=lm}}}
    else if(r.status===404)d=null}catch(e){}
  AL.d[p]=d;AL.busy[p]=false;
  if(chg&&p===S.p&&S.tab==='data'&&S.dataMode==='assets')drawAssets();
}
// 掃描清單＋庫裡現在的內容 → 畫面上的每一格
function alItems(){
  const d=AL.d[S.p];if(AL.memo&&AL.memo.d===d&&AL.memo.a===S.assets)return AL.memo.items;
  const lib=new Map((S.assets||[]).map(a=>[a.id,aNorm(a,S.p,(PROJ&&PROJ.name)||S.p)])),seen=new Set(),base=d.base||{};
  const items=d.items.map((x,n)=>{
    const L=(x.lib||[]).map(i=>lib.get(i)).filter(Boolean);L.forEach(a=>seen.add(a.id));
    const o=Object.assign({},x,{_k:S.p+'|#'+n,libs:L});
    for(const a of L){const b=base[a.id];if(b&&a.cat!==b[0]){o.c=a.cat;o.mv=1}if(b&&a.title!==b[1]&&L.length===1){o.t=a.title;delete o.nn}}
    return o});
  (S.assets||[]).forEach(a0=>{if(seen.has(a0.id)||base[a0.id])return;const a=lib.get(a0.id);   // 掃過之後才新增的，等下一次掃描才知道遊戲有沒有用到
    items.push({i:'',t:a.title,c:'還沒輪到/剛登記',k:a.kind==='image'?'圖':KIND[a.kind],n:1,d:a.date||'',off:1,was:a.cat,why:'剛登記，下次掃描才知道遊戲有沒有用到',fs:[],libs:[a],_k:S.p+'|+'+a.id})});
  for(const o of items){
    o.mks=[];if(o.also)o.mks.push('share');if(o.lend)o.mks.push('lend');if(o.nn)o.mks.push('nn');if(o.buy)o.mks.push('buy');if(o.off&&alTop(o.c)===d.bad)o.mks.push('bad');
    o.s=[o.t,o.c,o.was||'',o.why||'',o.lend||'',(o.also||[]).join(' '),(o.af||[]).join(' '),o.fs.map(f=>f[1]).join(' '),o.libs.map(aText).join(' ')].join(' ').toLowerCase()}
  AL.memo={d,a:S.assets,items};return items;
}
function alList(skipCat){
  const q=A.q.trim().toLowerCase();
  return alItems().filter(o=>(!AL.mk||o.mks.includes(AL.mk))&&(A.view!=='mine'||o.libs.some(a=>a.star||a.boss_notes.length))&&(!A.tag||o.libs.some(a=>a.tags.includes(A.tag)))
    &&(skipCat||!A.cat||o.c===A.cat||o.c.startsWith(A.cat+'/'))&&(!q||o.s.includes(q)));
}
const alCnt=L=>L.reduce((s,o)=>s+(o.n||(AL.mk==='lend'?1:0)),0);
// ---- 縮圖：看得到才讀，一次一批 ----
const alUrl=(w,q)=>'/__mods/assetlive/api/'+w+'?project='+encodeURIComponent(S.p)+'&cp='+encodeURIComponent(S.p)+'&'+q;
function alPut(im,src){const box=im.parentNode;if(src)im.src=src;else if(box){im.remove();box.prepend(el('span','snd63',AL.no?'登入後才看得到':'沒有縮圖'))}}
async function alPump(){
  if(AL.run>=3||!AL.want.size)return;
  const p=S.p,ids=[...AL.want].slice(0,40);ids.forEach(i=>AL.want.delete(i));AL.run++;
  try{const r=await fetch(alUrl('thumbs','ids='+ids.join(',')),{cache:'no-store'}),j=r.ok?await r.json():{items:{}};AL.no=r.status===403;
    if(p===S.p)for(const i of ids){const s=(j.items||{})[i]||'';AL.th.set(i,s);document.querySelectorAll('#amGrid img[data-t63="'+i+'"]').forEach(im=>alPut(im,s))}
  }catch(e){}
  AL.run--;if(AL.want.size)alPump();
}
function alWatch(grid){
  if(AL.io)AL.io.disconnect();
  AL.io=new IntersectionObserver(es=>{for(const e of es)if(e.isIntersecting){const i=e.target.dataset.t63;AL.io.unobserve(e.target);if(AL.th.has(i))alPut(e.target,AL.th.get(i));else AL.want.add(i)}
    if(AL.want.size)setTimeout(()=>{alPump();alPump();alPump()},30)},{root:grid,rootMargin:'500px 0px'});
  grid.querySelectorAll('img[data-t63]').forEach(im=>AL.io.observe(im));
}
// ---- 放大：用原本的檢視器，先放縮圖、讀到大的再換 ----
function alOpen(o,n){
  const list=o.fs.map(f=>({src:AL.th.get(f[0])||'',cap:o.t+'　'+f[1].split('/').pop(),_al:o,_id:f[0],_kd:f[2]}));
  if(list.length)lbOpen(list,n||0);else if(o.libs.length){const a=o.libs[0];if(a.kind==='image'&&a._cur)lbOpen([{src:urlOf(a._cur.src),cap:a.title,_al:o,_full:1}],0);else alPick(a)}
}
function alPick(a){lbClose();A.sel=S.p+'|'+a.id;A.ver=null;A.cmp=false;drawAssets()}
async function alFull(s){
  s._full=1;const p=S.p;let j={};
  if(s._id)try{const r=await fetch(alUrl('file','id='+s._id),{cache:'no-store'});if(r.ok)j=await r.json()}catch(e){}
  if(j.src){s.src=j.src;if(!j.small){if(s._kd==='影片')s.video=true;if(s._kd==='聲音')s.audio=true}}else if(!s.src||s._kd!=='圖')s.none=true;
  if(p===S.p&&V.root&&V.list[V.i]===s)lbShow();
}
const vwPane63=vwPane;
vwPane=function(s,tag){
  if(s._al&&(s.audio||s.none||!s.src)){const p=el('div','vw-pane');
    if(s.audio){const a=el('audio');a.controls=true;a.src=s.src;p.appendChild(a)}else p.appendChild(el('div','loading-box',s.none?(s._kd==='模型'?'3D 模型，還沒有縮圖':'這一個沒有圖可以看'):'讀取中…'));return p}
  return vwPane63(s,tag)};
const lbShow63=lbShow;
lbShow=function(){
  lbShow63();const s=V.root&&V.list[V.i];if(!V.root)return;
  let b=V.root.querySelector('.vw-note63');if(!s||!s._al){if(b)b.remove();return}
  if(!s._full)alFull(s);
  if(!b){b=el('div','vw-note63');V.root.querySelector('.vw-bar').after(b)}
  const o=s._al;b.textContent='';const line=(k,v)=>{if(v){const r=el('div');r.append(el('b','',k),document.createTextNode(v));b.appendChild(r)}};
  line('分類',o.c.replace(/\//g,' ／ ')+(o.was&&o.was!==o.c?'（原本是 '+o.was.replace(/\//g,' ／ ')+'）':''));
  line('說明',o.why);line('借用',o.lend?'還沒有自己的圖，先用「'+o.lend+'」那張':'');
  line('用在',o.also?o.also.join('、'):'');line('買來的',o.buy?'只放縮圖，不放原檔':'');line('最後換',o.d);
  if(o.libs.length){const r=el('div');for(const a of o.libs.slice(0,4)){const x=el('button','mini','收藏、標籤、改分類'+(o.libs.length>1?'：'+a.title:''));x.onclick=()=>alPick(a);r.appendChild(x)}b.appendChild(r)}
};
// ---- 最上面的狀況 ----
function alHead(d,items){
  let s=$('ast63');if(!s){s=el('div','ast63');s.id='ast63';$('am').prepend(s)}
  s.textContent='';
  const use=items.filter(o=>!o.off),k={};use.forEach(o=>o.fs.slice(0,o.n).forEach(f=>k[f[2]]=(k[f[2]]||0)+1));
  const last=use.reduce((m,o)=>o.d>m?o.d:m,''),unit={'圖':'張','影片':'段','聲音':'個','模型':'個'};
  s.appendChild(el('p','','遊戲現在用 '+alNum(alCnt(use))+' 個檔，都算定稿：'+['圖','影片','聲音','模型'].filter(x=>k[x]).map(x=>(x==='模型'?'3D 模型':x)+' '+alNum(k[x])+' '+unit[x]).join('、')
    +'。正式版 '+d.built.slice(5)+' 出的，最後一次換素材是 '+last.slice(5)+'。'));
  if(d.at)s.lastChild.appendChild(el('span','ast63n at63',' '+d.at.slice(5,16).replace('T',' ')+' 掃的'));
  const bad=items.filter(o=>o.mks.includes('bad')),sub={};bad.forEach(o=>{const c=o.c.split('/')[1]||'';sub[c]=(sub[c]||0)+o.n});
  const row=el('div','ast63r'),chip=(m,t,n,warn,u)=>{const b=el('button','chipb'+(AL.mk===m?' on':'')+(warn&&n?' w63':''),t+' '+alNum(n)+(u||''));b.type='button';b.dataset.mk=m;b.title=AL.mk===m?'再按一次看全部':'只看這些';
    b.onclick=()=>{AL.mk=AL.mk===m?'':m;A.cat='';drawAssets()};row.appendChild(b)};
  chip('bad','做了但用不到',alCnt(bad),true);
  const sure=d.sure||[],part=(t,y)=>{const K=Object.keys(sub).filter(c=>sure.includes(c)===y),n=K.reduce((a,c)=>a+sub[c],0);return n?t+' '+alNum(n)+'（'+K.map(c=>c+' '+alNum(sub[c])).join('、')+'）':''};
  row.appendChild(el('span','ast63n',['目標 0',part('確定用不到',true),part('還要確認',false)].filter(Boolean).join('；')));
  for(const [m,t] of [['nn','還沒命名'],['share','共用'],['lend','借用別件的圖'],['buy','買來的']]){const L=items.filter(o=>o.mks.includes(m));if(L.length||m==='nn')chip(m,t,m==='share'?L.length:L.reduce((a,o)=>a+(o.n||1),0),m==='nn',m==='share'?' 格':'')}
  s.appendChild(row);
  const tops=alTops(d,items),w=el('div','tw'),t=el('table'),h=el('tr'),r1=el('tr'),r2=el('tr'),r3=el('tr');
  h.appendChild(el('th'));r1.appendChild(el('th','','個數'));r2.appendChild(el('th','','還沒命名'));r3.appendChild(el('th','','最後換'));
  for(const c of tops){const L=items.filter(o=>alTop(o.c)===c),x=el('th',alTop(A.cat)===c?'on':'',c.replace(/^資料夾 /,''));x.tabIndex=0;x.onclick=()=>{A.cat=A.cat===c?'':c;drawAssets()};x.onkeydown=e=>{if(e.key==='Enter')x.onclick()};h.appendChild(x);
    const nn=L.filter(o=>o.nn).reduce((a,o)=>a+(o.n||1),0),td=(tr,v)=>tr.appendChild(el('td',v==='0'||v==='—'?'dim':'',v));
    td(r1,alNum(L.reduce((a,o)=>a+o.n,0)));td(r2,alNum(nn));td(r3,L.reduce((m,o)=>o.d>m?o.d:m,'').slice(5,10)||'—')}
  const th=el('thead'),tb=el('tbody');th.appendChild(h);tb.append(r1,r2,r3);t.append(th,tb);t.style.minWidth=(150+tops.length*82)+'px';w.appendChild(t);s.appendChild(w);
  const nt=[];if((d.nofold||[]).length)nt.push('有些分類先顯示資料夾名，等主企劃給中文對照。');if(d.note)nt.push(d.note);if(nt.length)s.appendChild(el('p','nt',nt.join('')));
}
function alTops(d,items){const has=[...new Set(items.map(o=>alTop(o.c)))],off=d.off||[],known=(d.order||[]).filter(c=>has.includes(c)),more=has.filter(c=>!known.includes(c));
  return known.filter(c=>!off.includes(c)).concat(more.filter(c=>!off.includes(c)),off.filter(c=>has.includes(c)))}
// ---- 畫面 ----
function alClear(){const s=$('ast63');if(s)s.remove();const m=$('am');if(m)m.classList.remove('live63');if(AL.io){AL.io.disconnect();AL.io=null}}
const drawAssets62=drawAssets;
drawAssets=function(){
  const body=$('dBody');if(!body||S.dataMode!=='assets')return;
  if(AL.p!==S.p){AL.p=S.p;AL.mk='';AL.th.clear();AL.want.clear();AL.memo=null}
  const d=AL.d[S.p];
  if(!d&&S.p in AL.d){alClear();return drawAssets62.apply(this,arguments)}
  if(!$('amBar')||!d||!S.assets){const a=S.assets;S.assets=null;try{drawAssets25()}finally{S.assets=a}   // 只搭外殼，寫「讀取資產中」
    $('amTree').textContent='';if(!d){alFetch(S.p);return}if(!S.assets)return}
  const items=alItems(),base=alList(true),grid=$('amGrid'),top=grid.scrollTop,tops=alTops(d,items),lk=$('lkSum');if(lk)lk.remove();
  const am=$('am');am.className='am live63 size-'+A.size+(A.bg==='light'?' light':'');
  $('amQ').placeholder='搜尋名稱、檔名、標籤、備註、筆記';
  $('amBar').classList.toggle('fold',!A.barOpen);$('amFold').textContent=A.barOpen?'收起篩選':'篩選';
  $('amBar').querySelectorAll('button').forEach(b=>{const x=b.dataset;if(x.view)b.classList.toggle('on',x.view===A.view);else if(x.size)b.classList.toggle('on',x.size===A.size);else if(x.bg)b.classList.toggle('on',x.bg===A.bg)});
  $('amMulti').classList.toggle('on',A.multi);$('amBatch').hidden=!A.multi;$('amBn').textContent='已選 '+A.picked.size+' 格';
  const tags=[...new Set(items.flatMap(o=>o.libs.flatMap(a=>a.tags)))].sort((a,b)=>a.localeCompare(b,'zh-Hant')),ts=$('amTag');
  if(ts.dataset.k!==tags.join('\u0001')){ts.dataset.k=tags.join('\u0001');ts.innerHTML='<option value="">全部標籤</option>'+tags.map(t=>`<option>${esc(t)}</option>`).join('')}
  if(A.tag&&!tags.includes(A.tag))A.tag='';ts.value=A.tag;
  alHead(d,items);
  // 分類樹
  const nodes=[];for(const c of tops){const B=base.filter(o=>alTop(o.c)===c);if(!B.length&&A.cat!==c)continue;const sub=[...new Set(B.map(o=>o.c))].filter(x=>x!==c);nodes.push([c,0,B,sub.length]);for(const x of sub)nodes.push([x,1,B.filter(o=>o.c===x),0])}
  if(A.cat&&!nodes.some(n=>n[0]===A.cat))A.cat='';
  const tree=$('amTree');tree.textContent='';
  const row=(c,dep,L,kids)=>{const b=el('div','trow'+(A.cat===c?' on':'')+(c&&!dep?' lv0':''));b.style.paddingLeft=(8+dep*16)+'px';b.tabIndex=0;b.setAttribute('role','button');
    const r=el('span','caret',kids?(A.closed.has(c)?'▸':'▾'):'');if(kids)r.onclick=e=>{e.stopPropagation();A.closed.has(c)?A.closed.delete(c):A.closed.add(c);drawAssets()};
    b.append(r,el('span','tn',c?c.split('/').slice(dep).join(' ／ ').replace(/^資料夾 /,''):'全部'),el('span','tc',alNum(alCnt(L))));
    b.onclick=()=>aSet('cat',c);b.onkeydown=e=>{if(e.key==='Enter')aSet('cat',c)};
    if(c&&!(d.off||[]).includes(alTop(c))){b.addEventListener('dragover',e=>{if(A.drag){e.preventDefault();b.classList.add('dropok')}});b.addEventListener('dragleave',()=>b.classList.remove('dropok'));
      b.addEventListener('drop',async e=>{e.preventDefault();b.classList.remove('dropok');const ids=alLib(A.drag||[]);A.drag=null;if(ids.length&&await aSend(S.p,{action:'batch',ids,op:'recat',cat:c})){A.picked.clear();drawAssets()}})}
    tree.appendChild(b)};
  row('',0,base,0);for(const n of nodes)if(!n[1]||!A.closed.has(alTop(n[0])))row(...n);
  const cs=$('amCat');cs.innerHTML='<option value="">全部分類（'+alNum(alCnt(base))+'）</option>'+nodes.map(n=>`<option value="${esc(n[0])}">${n[1]?'　':''}${esc(n[1]?n[0].split('/').slice(1).join('／'):n[0])}（${alNum(alCnt(n[2]))}）</option>`).join('');cs.value=A.cat;
  // 縮圖格
  const list=alList(false),all=alCnt(items),now=alCnt(list);$('amSum').textContent='共 '+alNum(all)+' 個'+(list.length!==items.length?'，顯示 '+alNum(now)+' 個':'');
  grid.textContent='';const frag=document.createDocumentFragment();
  if(!list.length)frag.appendChild(emptyBox(AL.mk==='bad'?'沒有做了但用不到的':'沒有符合的資產',AL.mk==='bad'?'專案裡每個檔遊戲都有在用。':'換個搜尋字，或把篩選條件清掉。'));
  for(const c of tops){const C=list.filter(o=>alTop(o.c)===c);if(!C.length)continue;
    const h=el('div','sec sec0',c.replace(/^資料夾 /,''));h.appendChild(el('small','',alNum(alCnt(C))+' 個'));frag.appendChild(h);
    for(const x of [...new Set(C.map(o=>o.c))]){const X=C.filter(o=>o.c===x).sort((a,b)=>(a.k!=='圖')-(b.k!=='圖')||String(b.d).localeCompare(String(a.d)));
      if(x!==c)frag.appendChild(el('div','sec sub',x.split('/').slice(1).join(' ／ ')+'（'+alNum(alCnt(X))+'）'));
      const g=el('div','acards');for(const o of X)g.appendChild(alCard(o));frag.appendChild(g)}}
  grid.appendChild(frag);grid.scrollTop=top;alWatch(grid);
  const L=[...new Map(list.flatMap(o=>o.libs).map(a=>[a._k,a])).values()];aDetail(aAll(),L);
};
function alCard(o){
  const b=el('button','acard'+(o.libs.some(a=>a._k===A.sel)?' on':'')+(A.picked.has(o._k)?' pick':''));b.dataset.k63=o._k;
  b.title=[o.t,o.fs.map(f=>f[1].split('/').pop()).slice(0,6).join('、'),o.also?'用在：'+o.also.join('、'):'',o.lend?'先用「'+o.lend+'」的圖':'',o.why||''].filter(Boolean).join('\n');
  const th=el('div','ath'),i=o.fs.length?o.fs[0][0]:'',a=o.libs[0];
  if(i&&(o.k==='圖'||o.k==='影片')){const im=el('img');im.alt='';im.draggable=false;im.dataset.t63=i;const s=AL.th.get(i);if(s)im.src=s;th.appendChild(im)}
  else if(a&&!o.fs.length)aThumb(a,th);else th.appendChild(el('span','snd63',o.k==='模型'?'3D 模型':o.k||'沒有圖檔'));
  if(A.multi&&o.libs.length)th.appendChild(el('span','ck',A.picked.has(o._k)?'✓':''));else if(o.libs.some(x=>x.star))th.appendChild(el('span','star','★'));
  if(o.n>1)th.appendChild(el('span','vn','共 '+o.n+(o.k==='圖'?' 張':' 個')));
  const sm=el('small');for(const m of o.mks)if(m!=='bad')sm.appendChild(el('span','verdict m63 m-'+m,AL_MK[m]));
  for(const x of o.libs)if(['作廢','要重做','暫時可用'].includes(x.status)){sm.appendChild(el('span','verdict m63 '+(ST_CLS[x.status]||''),x.status));break}
  sm.appendChild(document.createTextNode(String(o.d||'').slice(5,10)));const nt=o.libs.reduce((s,x)=>s+x.boss_notes.length,0);if(nt)sm.appendChild(document.createTextNode(' 筆記 '+nt));
  b.append(th,el('b','',o.t),sm);
  b.onclick=()=>{if(!A.multi)return alOpen(o,0);if(!o.libs.length){toast('這一格還沒登記在庫裡，不能一起改');return}A.picked.has(o._k)?A.picked.delete(o._k):A.picked.add(o._k);drawAssets()};
  if(o.libs.length&&!isMobile()){b.draggable=true;b.addEventListener('dragstart',e=>{A.dragCat=null;A.drag=A.multi&&A.picked.has(o._k)?[...A.picked]:[o._k];e.dataTransfer.effectAllowed='move';e.dataTransfer.setData('text/plain',o.t)});b.addEventListener('dragend',()=>setTimeout(()=>{A.drag=null},50))}
  return b;
}
function alLib(ks){const m=new Map(alItems().map(o=>[o._k,o]));return [...new Set(ks.flatMap(k=>m.has(k)?m.get(k).libs.map(a=>a.id):[]))]}
// ---- 跟原本的功能接起來 ----
const loadAssets62=loadAssets;loadAssets=async function(){alFetch(S.p);return loadAssets62.apply(this,arguments)};
const aFilter62=aFilter;aFilter=function(k){return alOn()?alList(k).filter(o=>o.libs.length):aFilter62(k)};   // 「全選目前顯示的」用
const aCats62=aCats;aCats=function(){return alOn()?[...new Set(alItems().filter(o=>!o.off).map(o=>o.c).concat(aCats62()))]:aCats62()};
const aBatch62=aBatch;
aBatch=async function(op){
  if(!alOn())return aBatch62(op);
  const keep=A.picked,ids=alLib([...keep]);A.picked=new Set(ids.map(i=>S.p+'|'+i));
  try{return await aBatch62(op)}finally{if(A.multi){A.picked=keep;drawAssets()}}
};
