// ======================= v58（12-24）：文件放中間、聊天在右邊（本人 22:59 選的「做法二」） =======================
// 版面在 v58_docmid.css。這裡兩件事：文件卡的內文放大放寬、聊天欄寬度變了之後重新貼底。只有電腦版。
// 文件內文的規則（文件沒有共同的範本，看它自己怎麼排，不看檔名）：
//   文章型：內文放在一條置中、寬度 480～1130 的欄裡，而且這些欄佔整份六成以上的高度。
//           看得見的字裡用最多的那個字級（收合起來的不算）放大到約 20（倍率 1～1.35），內文欄放寬到 1030；欄裡另外限寬的段落一起放開。
//   整頁型：可以按的示意（interactive、裡面有 iframe 或 canvas）、欄寬超過 1130、找不到這種欄 → 一個字都不動。
//   倍率不超過「文件畫面寬 ÷ 文件自己的欄寬」：視窗窄的時候不會為了放大字把版面擠得比它原本設計的還窄。
const D58={col:1030,font:20.4,max:1.35,lo:480,hi:1130};
const desk58=()=>matchMedia('(min-width:900px)').matches;
function v58Look(d){   // 看一次原本的排法；整頁型回傳 null
  const w=d.defaultView,b=d.body;
  if(!b||d.querySelector('iframe,canvas,frameset'))return null;
  const px=v=>/px$/.test(v)?parseFloat(v):0,skip=/^(IMG|VIDEO|DIALOG|BUTTON|TABLE|SVG|INPUT|TEXTAREA|SCRIPT|STYLE)$/i,cols=[];
  (function walk(e,left,right,dep){
    if(skip.test(e.tagName))return;
    const cs=w.getComputedStyle(e);if(cs.display==='none'||cs.position==='fixed'||cs.position==='absolute')return;
    const r=e.getBoundingClientRect(),mw=px(cs.maxWidth);
    if(mw&&Math.abs((r.left-left)-(right-r.right))<=3){
      if(mw>D58.hi)return;
      if(mw>=D58.lo){cols.push({e,own:mw,pad:cs.boxSizing==='border-box'?px(cs.paddingLeft)+px(cs.paddingRight)+px(cs.borderLeftWidth)+px(cs.borderRightWidth):0,h:r.height});return}
    }
    if(dep<4)for(const c of e.children)walk(c,r.left+px(cs.paddingLeft),r.right-px(cs.paddingRight),dep+1);
  })(b,0,d.documentElement.clientWidth,0);
  if(!cols.length||cols.reduce((n,c)=>n+c.h,0)<b.scrollHeight*.6)return null;
  const inner=[],size=new Map();
  for(const c of cols){
    for(const e of c.e.querySelectorAll('p,h1,h2,h3,h4,ul,ol,li,dl,blockquote,div,section,article,header'))if(px(w.getComputedStyle(e).maxWidth)>=D58.lo)inner.push(e);
    const t=d.createTreeWalker(c.e,4);let n,i=0;
    while((n=t.nextNode())&&i++<4000){const s=n.data.trim();if(s&&n.parentElement&&n.parentElement.checkVisibility()){const f=px(w.getComputedStyle(n.parentElement).fontSize);size.set(f,(size.get(f)||0)+s.length)}}
  }
  const top=[...size].sort((a,b)=>b[1]-a[1])[0];
  return {cols,inner,font:top?top[0]:17,own:Math.max(...cols.map(c=>c.own))};
}
function v58Fit(f){
  let d;try{d=f.contentDocument}catch(e){return}   // 別的網站的頁讀不到，照原本
  if(!d||!d.body||!f.clientWidth)return;
  const on=desk58();
  if(d.__v58===undefined){if(!on)return;d.__v58=v58Look(d)}
  const k=d.__v58;if(!k)return;
  const se=d.scrollingElement||d.documentElement,at=se.scrollHeight>se.clientHeight?se.scrollTop/se.scrollHeight:0;
  const z=on?Math.max(1,Math.min(D58.font/k.font,D58.max,f.clientWidth/k.own)):1;
  for(const c of k.cols){c.e.style.zoom=on?z:'';c.e.style.maxWidth=on?(D58.col/z+c.pad)+'px':''}
  for(const e of k.inner)e.style.maxWidth=on?'none':'';
  if(at)se.scrollTop=at*se.scrollHeight;
}
const buildDoc58=buildDoc;
buildDoc=function(host,it,back){
  const r=buildDoc58(host,it,back);
  const f=host.querySelector(':scope>.docwrap>iframe');
  if(f&&!it.interactive){
    const fit=()=>{try{v58Fit(f)}catch(e){console.warn('v58',e)}};
    f.addEventListener('load',fit);
    let w=0;new ResizeObserver(()=>{if(f.clientWidth!==w){w=f.clientWidth;fit()}}).observe(f);
  }
  return r;
};
// 聊天欄寬度或高度變了，文字重新折行：原本停在最底的，變完還是停在最底
for(const id of ['msgs','splMsgs']){
  const b=$(id);if(!b)continue;
  let end=true;
  b.addEventListener('scroll',()=>{end=b.scrollHeight-b.scrollTop-b.clientHeight<60},{passive:true});
  const pin=()=>{if(end&&desk58())b.scrollTop=b.scrollHeight};
  new ResizeObserver(pin).observe(b);
  new MutationObserver(()=>requestAnimationFrame(pin)).observe(b,{childList:true});
}
