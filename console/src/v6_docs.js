
// ======================= 規格書分頁：八層目錄＋其他文件 =======================
// docs.json 每筆：{title,url,note, layer:0..7|"other", status:定案|草稿|待決定|不一致待確認, order:數字, updated:"YYYY-MM-DD"}
// 沒有 layer 的舊資料一律當 "other"
const DOC_LAYERS=['總覽','底層規則','系統','內容資料','介面與流程','美術與音效規範','技術','決策紀錄'];
const DOC_STATUS={'定案':'ok','草稿':'draft','待決定':'ask','不一致待確認':'diff'};
function docLayerOf(d){const n=Number(d.layer);return d.layer!=null&&d.layer!==''&&d.layer!=='other'&&Number.isInteger(n)&&n>=0&&n<=7?n:'other'}
async function loadDocs(){
  const g=gen,out=[];
  try{const r=await fetch(DURL()+'docs.json?t='+Date.now(),{cache:'no-store'});if(r.ok){const a=await r.json();if(Array.isArray(a))for(const d of a)if(d&&d.url){
    const o=Number(d.order);
    out.push({title:d.title||d.url,url:d.url,note:d.note||'',layer:docLayerOf(d),status:DOC_STATUS[d.status]?d.status:'',order:(d.order==null||d.order===''||!Number.isFinite(o))?null:o,updated:d.updated?String(d.updated):''})}}}catch(e){}
  if(S.hasNotes)try{const r=await fetch(PURL()+'_notes.json?t='+Date.now(),{cache:'no-store'});if(r.ok){const o=await r.json();for(const k of Object.keys(o||{}))if(!out.some(d=>d.url===k))out.push({title:k,url:k,note:String(o[k]||''),layer:'other',status:'',order:null,updated:''})}}catch(e){}
  if(g!==gen)return;
  if(JSON.stringify(out)!==JSON.stringify(S.docs)){S.docs=out;S.docsDrawn=false;if(S.tab==='data'&&S.dataMode==='docs')renderData()}
}
function drawDocs(){
  const body=$('dBody');
  if(S.docsDrawn)return;
  S.docsDrawn=true;body.textContent='';body.className='dbody flush';
  if(!S.docs.length){body.className='dbody';body.appendChild(emptyBox('還沒有固定文件','來源：專案的 _notes.json 與 控制台/data/docs.json。'));return}
  const wrap=el('div','docs sp'),nav=el('nav','spnav'),view=el('div','view');
  const f=el('iframe');f.title='文件';
  const bar=el('button','spbar');bar.type='button';bar.setAttribute('aria-expanded','false');
  const barTxt=el('span','','目錄'),barChev=el('span','chev','▾');bar.appendChild(barTxt);bar.appendChild(barChev);
  view.appendChild(bar);view.appendChild(f);
  const rows=[];
  const groups=[];
  for(let i=0;i<8;i++)groups.push({key:i,name:i+'　'+DOC_LAYERS[i],docs:[]});
  groups.push({key:'other',name:'其他文件',docs:[]});
  S.docs.forEach((d,i)=>{const gk=docLayerOf(d);groups[gk==='other'?8:gk].docs.push(Object.assign({_i:i},d))});
  for(const g of groups)g.docs.sort((a,b)=>(a.order==null?1e9:a.order)-(b.order==null?1e9:b.order)||a._i-b._i);
  const isMobile=()=>window.matchMedia('(max-width:899px)').matches;
  const open=(d,b,fromClick)=>{
    S.docUrl=d.url;rows.forEach(r=>r.b.classList.toggle('on',r.b===b));f.src=docHref(d.url);
    barTxt.textContent='目錄　'+d.title;
    if(isMobile()){wrap.classList.add('navshut');bar.setAttribute('aria-expanded','false')}
  };
  const ordered=groups.flatMap(g=>g.docs);
  const sel=ordered.find(d=>d.url===S.docUrl)||null;
  for(const g of groups){
    const sec=el('section','splayer'+(g.docs.length?'':' empty0'));
    const head=el('button','sphead');head.type='button';
    head.appendChild(el('span','chev','▾'));head.appendChild(el('b','',g.name));head.appendChild(el('span','spn',g.key==='other'?g.docs.length+' 份':g.docs.length+' 章'));
    const list=el('div','splist');
    if(!g.docs.length)list.appendChild(el('div','spnone',g.key==='other'?'沒有其他文件':'尚未建立'));
    for(const d of g.docs){
      const b=el('button','spdoc');b.type='button';
      b.appendChild(el('span','spt',d.title));
      if(d.status||d.updated){
        const meta=el('span','spm');
        if(d.status){const sp=el('span','spst s-'+DOC_STATUS[d.status]);sp.appendChild(el('i'));sp.appendChild(document.createTextNode(d.status));meta.appendChild(sp)}
        if(d.updated)meta.appendChild(el('span','spd','更新 '+d.updated));
        b.appendChild(meta);
      }
      if(d.note)b.appendChild(el('small','',d.note));
      b.onclick=()=>open(d,b);list.appendChild(b);rows.push({d,b});
    }
    const key=String(g.key);
    if(!S.docOpen)S.docOpen={};
    if(S.docOpen[key]==null)S.docOpen[key]=key!=='other';
    if(sel&&g.docs.includes(sel))S.docOpen[key]=true;
    const apply=()=>{const o=S.docOpen[key];sec.classList.toggle('shut',!o);head.setAttribute('aria-expanded',String(o))};
    head.onclick=()=>{S.docOpen[key]=!S.docOpen[key];apply()};apply();
    sec.appendChild(head);sec.appendChild(list);nav.appendChild(sec);
  }
  bar.onclick=()=>{const shut=wrap.classList.toggle('navshut');bar.setAttribute('aria-expanded',String(!shut))};
  wrap.appendChild(nav);wrap.appendChild(view);body.appendChild(wrap);
  const pick=sel||ordered[0]||null;
  if(pick){const r=rows.find(r=>r.d.url===pick.url);if(r)open(pick,r.b)}
}
