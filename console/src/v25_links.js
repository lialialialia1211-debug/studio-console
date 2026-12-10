// ======================= v25（12-04 工作單 10；本人 17:35 選「照這個做」）：資產庫、規格書連到遊戲程式 =======================
// 資料：專案的 控制台/data/links.json（console_links.py 產生，程式格二）。這裡只讀、只顯示，不改資產庫與規格書。
// 預設只顯示白話一行；檔案路徑、行號、提交編號收在「細節」裡（總監 12-04：本人不讀程式）。沒有 links.json 的專案什麼都不顯示。
const LK={d:{},busy:{},f:''};
const LK_HOW={'雜湊':'跟遊戲裡的檔一模一樣','指紋':'縮圖幾乎一樣','寫明路徑':'程式裡寫了這個檔','資料夾載入':'程式整個資料夾一起載入',
  '編號在提交說明':'提交說明寫了這條編號','編號第一次出現在程式碼':'程式裡第一次出現這條編號（可能是搬動程式時才寫進去）','提交說明寫了文件檔名':'提交說明寫了這份文件',
  '專案對照規則':'主企劃寫的對照規則','規則指定的程式寫了檔名':'規則指定的程式裡寫了這個檔名'};
const LK_RANK={'確定':3,'高':2,'中':1};
function lkGet(){   // 這個專案的 links.json（第一次要用時才讀；讀完重畫）
  const p=S.p;if(p in LK.d)return LK.d[p];
  const has=dataHas(p,'links');   // 12-05：home.json 說這個專案沒有 links.json 就不去讀（不會 404）；還不知道就下次再看
  if(has===false){LK.d[p]=null;return null}
  if(has===undefined){LK.want=true;return null}   // home.json 讀到後 lkRetry 再讀
  if(!LK.busy[p]){LK.busy[p]=true;
    fetch(DURL()+'links.json?t='+Date.now(),{cache:'no-store'}).then(r=>r.ok?r.json():null).catch(()=>null).then(d=>{
      if(d&&d.assets){d._kind={};for(const id in d.assets)d._kind[id]='linked';
        for(const [k,arr] of [['unmatched',d.unmatched_assets],['shop',d.shop_assets],['missing',d.missing_file],['unused',d.unused_assets],['notgame',d.not_in_game_assets]])for(const x of arr||[])if(x&&x.id)d._kind[x.id]=k;
        d._list={unmatched:d.unmatched_assets||[],shop:d.shop_assets||[],missing:d.missing_file||[],unused:d.unused_assets||[],notgame:d.not_in_game_assets||[]};for(const k in d._list){const m={};d._list[k].forEach(x=>m[x.id]=x);d._list[k]=m}}
      LK.d[p]=d&&d.assets?d:null;LK.busy[p]=false;
      if(p!==S.p||!LK.d[p])return;
      if(S.dataMode==='assets')drawAssets();
      if(S.dataMode==='docs')lkDocs();
    })}
  return null;
}
function lkRetry(){if(LK.want&&S.p&&!(S.p in LK.d)){LK.want=false;lkGet()}}
const lkWhen=d=>String(d.generated||'').slice(5,16).replace('T',' ');
function lkDetails(fill){const dt=el('details','lkdt');dt.appendChild(el('summary','','細節'));fill(dt);return dt}
// ---- 美術資產：右欄「用在遊戲哪裡」 ----
function lkAssetBlock(d,a){
  const k=d._kind[a.id];if(!k)return null;
  const box=el('div','lk25');box.appendChild(el('div','lkh','用在遊戲哪裡'));
  const L=k==='linked'?d.assets[a.id]:d._list[k][a.id];
  let plain;
  if(k==='linked'){const best=(L.matches||[]).reduce((m,x)=>(LK_RANK[x.conf]||0)>(LK_RANK[m]||0)?x.conf:m,'');plain='遊戲裡有用到，把握'+(best||'中')}
  else plain={unmatched:L.low_conf?'遊戲裡找不到（把握度低，等確認）':'遊戲裡找不到',shop:'商店素材，不比對',missing:'圖檔不在，沒辦法比對',unused:'尚未使用',notgame:'不進遊戲'}[k];
  box.appendChild(el('div','lkp p-'+k,plain));
  box.appendChild(lkDetails(dt=>{
    const row=(cls,parts)=>{const r=el('div','lkr'+(cls?' '+cls:''));parts.forEach(x=>r.appendChild(x));dt.appendChild(r)};
    const conf=(c,t)=>el('span','lkc c'+(LK_RANK[c]||0),t);
    if(k==='linked'){
      for(const m of L.matches||[]){
        row('',[el('span','lkk','遊戲裡的圖'),el('code','',m.game_file),conf(m.conf,(LK_HOW[m.how]||m.how)+'・把握'+m.conf)]);
        for(const r of m.refs||[])row('sub',[el('span','lkk','載入它的程式'),el('code','',r.file),document.createTextNode(' 第 '+r.line+' 行'),conf(r.conf,LK_HOW[r.how]||r.how)]);
        if(!(m.refs||[]).length)row('sub dim',[document.createTextNode('找到遊戲裡的圖，但沒找到載入它的程式')]);
      }
      if(L.rule_note)row('dim',[document.createTextNode(L.rule_note)]);
    }else{if(L.why)row('dim',[document.createTextNode(L.why)]);if(L.used_in)row('dim',[document.createTextNode('資產庫寫的用途：'+L.used_in)])}
    dt.appendChild(el('div','lkf',lkWhen(d)+' 算的'+(d.repo_head?'・遊戲版本 '+String(d.repo_head).slice(0,7):'')));
  }));
  return box;
}
const aDetail25=aDetail;
aDetail=function(all,list){
  aDetail25(all,list);
  const box=$('amDetail');if(!box||box.hidden||A.scope==='all')return;
  const a=all.find(x=>x._k===A.sel),d=lkGet();if(!a||!d)return;
  const b=lkAssetBlock(d,a);if(!b)return;
  const acts=box.querySelector('.aacts');if(acts)acts.after(b);else box.appendChild(b);
};
// 清單上方一行統計；點一類只看那一類
const aAll25=aAll;
aAll=function(){const r=aAll25();const d=LK.f&&A.scope!=='all'?LK.d[S.p]:null;return d?r.filter(a=>d._kind[a.id]===LK.f):r};
const drawAssets25=drawAssets;
drawAssets=function(){
  drawAssets25.apply(this,arguments);
  const bar=$('amBar');if(!bar||S.dataMode!=='assets')return;
  let s=$('lkSum');const d=A.scope==='all'?null:lkGet();
  if(!d){if(s)s.remove();return}
  if(!s){s=el('div','lksum');s.id='lkSum';bar.after(s)}
  s.textContent='';s.appendChild(el('span','lkk','遊戲裡：'));
  const n={linked:0,unmatched:0,shop:0,missing:0,unused:0,notgame:0};for(const id in d._kind)n[d._kind[id]]++;
  for(const [k,t] of [['linked','張有用到'],['unused','張尚未使用'],['notgame','張不進遊戲'],['unmatched','張找不到'],['shop','張商店素材'],['missing','張圖檔不在']]){
    if(!n[k])continue;const b=el('button','chipb'+(LK.f===k?' on':''),n[k]+' '+t);b.type='button';
    b.title=LK.f===k?'再按一次看全部':'只看這一類';b.onclick=()=>{LK.f=LK.f===k?'':k;drawAssets()};s.appendChild(b)}
  s.appendChild(el('small','lkf',lkWhen(d)+' 算的'));
};
// ---- 規格書：清單每份一行、打開的文件上方「這份規格的實作」 ----
function lkSpecOf(d,doc){return (d.specs||[]).find(s=>s.url===doc.url)||(d.specs||[]).find(s=>s.title===doc.title)||null}
function lkLast(d,s){let m='';for(const b of s.by_id||[])for(const c of b.commits||[]){const x=(d.commits[c.commit]||{}).date||'';if(x>m)m=x}
  for(const c of s.by_doc_name||[]){const x=(d.commits[c.commit]||{}).date||'';if(x>m)m=x}return m}
function lkSpecBlock(d,s){
  const box=el('div','lk25 lkspec');box.appendChild(el('div','lkh','這份規格的實作'));
  if(!s.ids_total){box.appendChild(el('div','lkp p-unmatched',s.state||'不適用'));return box}
  const last=lkLast(d,s);
  box.appendChild(el('div','lkp p-linked',s.ids_total+' 條裡 '+s.ids_linked+' 條已做進遊戲'+(last?'，最近一次 '+last.slice(5):'')));
  box.appendChild(lkDetails(dt=>{
    const cm=(c)=>{const i=d.commits[c.commit]||{},r=el('div','lkr sub');r.appendChild(el('code','',c.commit));r.appendChild(document.createTextNode(' '+(i.date||'').slice(5)+'　'+(i.subject||'')));
      r.appendChild(el('span','lkc c'+(LK_RANK[c.conf]||0),LK_HOW[c.how]||c.how));return r};
    for(const c of s.by_doc_name||[])dt.appendChild(cm(c));
    for(const b of s.by_id||[]){const h=el('div','lkid');h.appendChild(el('b','',b.id));h.appendChild(el('span','lkk',(b.commits||[]).length+' 個提交'));dt.appendChild(h);(b.commits||[]).forEach(c=>dt.appendChild(cm(c)))}
    const un=s.unlinked_ids||[];if(un.length)dt.appendChild(el('div','lkr dim','還沒連到提交的 '+un.length+' 條：'+un.join('、')));
    dt.appendChild(el('div','lkf',lkWhen(d)+' 算的'));
  }));
  return box;
}
function lkDocs(){
  const body=$('dBody');if(!body||S.dataMode!=='docs')return;
  const wrap=body.querySelector('.docs.sp');if(!wrap)return;
  const d=lkGet();if(!d)return;
  const nav=wrap.querySelector('.spnav'),view=wrap.querySelector('.view');
  if(nav&&!nav.dataset.lk){nav.dataset.lk='1';
    let tot=0,ok=0,n=0;for(const s of d.specs||[])if(s.ids_total){n++;tot+=s.ids_total;ok+=s.ids_linked}
    if(n){const sum=el('div','lksum lkdsum');sum.append(el('span','',n+' 份規格共 '+tot+' 條，'+ok+' 條已做進遊戲'),el('small','lkf',lkWhen(d)+' 算的'));nav.prepend(sum)}
    nav.querySelectorAll('.spdoc').forEach(b=>{const t=(b.querySelector('.spt')||{}).textContent,doc=S.docs.find(x=>x.title===t),s=doc&&lkSpecOf(d,doc);if(!s)return;
      b.appendChild(el('small','lkln'+(s.ids_total?'':' dim'),s.ids_total?s.ids_total+' 條裡 '+s.ids_linked+' 條已做進遊戲':(s.state||'')))});
    nav.addEventListener('click',e=>{if(e.target.closest('.spdoc'))setTimeout(lkDocs,0)});
  }
  const doc=S.docs.find(x=>x.url===S.docUrl),s=doc&&lkSpecOf(d,doc);
  let blk=view&&view.querySelector('.lkspec');
  if(blk&&blk.dataset.url===S.docUrl)return;
  if(blk)blk.remove();
  if(!s||!view)return;
  blk=lkSpecBlock(d,s);blk.dataset.url=S.docUrl;
  const bar=view.querySelector('.spbar');if(bar)bar.after(blk);else view.prepend(blk);
}
const drawDocs25=drawDocs;
drawDocs=function(){drawDocs25.apply(this,arguments);lkDocs()};
