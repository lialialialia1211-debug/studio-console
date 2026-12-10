
// ======================= v12：一秒決定（開工清單 A5）——手機回完自動跳下一件、用說的回覆 =======================
// 1. 手機上處理完一件，直接打開下一件，不回清單
const renderTodo12=renderTodo;
renderTodo=function(){
  const before=S.sel,had=before&&before!=='full'&&S.mOpen;
  renderTodo12();
  if(!had||!isMobile()||!S.loaded)return;
  const es=todoView(entries());
  if(es.some(e=>e.key===before)||!es.length)return;   // 還在，或全部處理完了
  S.sel=es[0].key;S.mOpen=true;renderTodo12();
  const pv=$('toast'),keep=pv.classList.contains('on')&&pv.textContent.startsWith('已留言')?pv.textContent.split('；')[0]+'。':'';  // 12-05：只留言送出的確認不要被「下一件」蓋掉
  toast(keep+'下一件（還有 '+es.length+' 件）',true);
};
// 2. 用說的：每個留言格旁邊一顆麥克風（瀏覽器內建的語音轉文字，不另外花錢；不支援的瀏覽器不顯示）
const SR=window.SpeechRecognition||window.webkitSpeechRecognition;
let srNow=null;
function micFor(field){
  if(!SR||field.dataset.mic||field.type==='file'||field.type==='checkbox'||field.type==='radio')return;
  field.dataset.mic='1';
  const b=el('button','mic12','說');b.type='button';b.title='按一下開始說，再按一下結束';b.setAttribute('aria-label','用說的輸入');
  b.onclick=()=>{
    if(srNow){srNow.stop();return}
    const r=new SR();r.lang='zh-TW';r.interimResults=true;r.continuous=true;
    const base=field.value?field.value.replace(/\s+$/,'')+' ':'';let fin='';
    r.onresult=e=>{let tmp='';for(let i=e.resultIndex;i<e.results.length;i++){const t=e.results[i][0].transcript;if(e.results[i].isFinal)fin+=t;else tmp+=t}
      field.value=base+fin+tmp;field.dispatchEvent(new Event('input',{bubbles:true}))};
    r.onerror=e=>{toast(e.error==='not-allowed'?'瀏覽器沒有允許使用麥克風':'這次沒聽到，請再按一次')};
    r.onend=()=>{srNow=null;b.classList.remove('on');b.textContent='說'};
    try{r.start();srNow=r;b.classList.add('on');b.textContent='停'}catch(e){toast('麥克風開不起來')}
  };
  field.insertAdjacentElement('afterend',b);
}
function micScan(root){if(!SR)return;(root||document).querySelectorAll('#tDetail textarea,#tDetail input[type=text],#tDetail input:not([type]),#v8qat').forEach(micFor)}
if(SR){new MutationObserver(()=>micScan()).observe(document.body,{childList:true,subtree:true});micScan()}

// ======================= v12：兩版並排比（開工清單 A6） =======================
// 每一版本來就留在 試玩\版本\ 底下可以玩；這裡加「並排比」：左邊是上面選的版本，右邊另外選一版
const playDraw12=playDraw;
playDraw=function(listOnly){
  playDraw12(listOnly);
  const ver=$('v8ver'),box=$('v8frame');if(!ver||!box||!PLAY.cur)return;
  const all=[PLAY.latest].concat(PLAY.list||[]).filter(Boolean);
  let bt=$('v12cmp');
  if(!bt){bt=el('button','ghost','並排比');bt.id='v12cmp';bt.type='button';bt.title='右邊再開一個版本，兩版一起看';
    bt.onclick=()=>{if(PLAY.cmp)PLAY.cmp=null;else{PLAY.cmp=all.find(v=>v.url!==PLAY.cur.url)||null;if(!PLAY.cmp)toast('目前只有一個版本，沒有東西可以比')}playDraw()};ver.appendChild(bt)}
  bt.textContent=PLAY.cmp?'關掉並排':'並排比';
  let sel=$('v12csel'),f2=box.querySelector('iframe.cmp12');
  if(!PLAY.cmp){box.classList.remove('two');if(sel)sel.remove();if(f2)f2.remove();return}
  box.classList.add('two');
  if(!sel){sel=el('select');sel.id='v12csel';sel.setAttribute('aria-label','右邊的版本');ver.insertBefore(sel,bt.nextSibling)}
  sel.innerHTML='';for(const v of all){const o=el('option','','右邊：'+(v.latest?'最新版 ':'')+(v.commit||'')+(v.time?'（'+v.time.slice(5)+'）':''));o.value=v.url;sel.appendChild(o)}
  sel.value=PLAY.cmp.url;sel.onchange=()=>{const v=all.find(x=>x.url===sel.value);if(v){PLAY.cmp=v;playDraw()}};
  if(!f2){f2=el('iframe','cmp12');f2.title='對照版本';f2.allow='fullscreen; autoplay';box.appendChild(f2)}
  const want=urlOf(PLAY.cmp.url);if(f2.dataset.u!==want){f2.dataset.u=want;f2.src=want}
};
// 3. 手機：視窗狀態列預設只有一行，點一下才展開各格
document.addEventListener('click',e=>{const w=e.target.closest&&e.target.closest('#v10pn');if(w&&isMobile())w.classList.toggle('exp12')});
// 4. 規格書換文件時不閃白（本人12-03）：新文件載入完成前先藏起來，露出底色，載好才淡入
new MutationObserver(ms=>{for(const m of ms){const f=m.target;if(f.tagName!=='IFRAME'||!f.closest('.docs'))continue;
  f.style.opacity='0';const show=()=>{f.style.opacity='1'};f.addEventListener('load',show,{once:true});setTimeout(show,1500)}
}).observe(document.body,{subtree:true,attributes:true,attributeFilter:['src']});
// 12-03 18:15 手機：文件審閱那一格不可以被瀏覽器自己捲走（點留言格時整個畫面跳掉的原因）
document.addEventListener('scroll',function(e){var t=e.target;if(t&&t.classList&&t.classList.contains('flush')&&t.classList.contains('tdetail')&&t.querySelector(':scope>.docwrap')&&t.scrollTop)t.scrollTop=0},true);
// 12-03 18:25 待處理裡的文件載完才顯示（load 不會往上傳，用 capture 接）
document.addEventListener('load',function(e){var t=e.target;if(t&&t.tagName==='IFRAME'&&t.closest&&t.closest('.docwrap'))t.classList.add('ld')},true);
// 12-03 18:40（本人：回饋附的截圖要拍整個遊戲畫面，不是只有戰場那塊 canvas）
// 做法：把遊戲那一頁整頁複製一份，圖片、樣式裡的圖、canvas 全部換成內嵌資料，包進 SVG 畫到 canvas。
// 只在同網域能用；失敗就回 null，呼叫的人退回只拍 canvas 的舊做法。
async function shotFull(doc,win){
  const W=win.innerWidth,H=win.innerHeight;if(!W||!H)return null;
  const cache=new Map();
  const toData=async u=>{
    if(!u||u.startsWith('data:'))return u;
    if(cache.has(u))return cache.get(u);
    const p=(async()=>{try{const r=await win.fetch(u,{cache:'force-cache'});if(!r.ok)return '';const b=await r.blob();
      return await new Promise(res=>{const fr=new FileReader();fr.onload=()=>res(fr.result);fr.onerror=()=>res('');fr.readAsDataURL(b)})}catch(e){return ''}})();
    cache.set(u,p);return p};
  const URLRE=/url\(\s*(['"]?)([^'")]+)\1\s*\)/g;
  const fixCss=async(text,base)=>{
    const jobs=[];text.replace(URLRE,(m,q,u)=>{if(!u.startsWith('data:')&&!u.startsWith('#')){let abs;try{abs=new URL(u,base).href}catch(e){abs=''}jobs.push([m,abs])}return m});
    for(const [m,abs] of jobs){const d=abs?await toData(abs):'';text=text.split(m).join(d?'url("'+d+'")':'none')}
    return text};
  // 1. 樣式表：只留畫面上用得到的規則，裡面的圖換成內嵌
  let css='';
  const used=sel=>{try{return !!doc.querySelector(sel.replace(/::?(before|after|placeholder|selection|marker|first-line|first-letter|hover|active|focus|focus-visible|focus-within)\b/g,''))}catch(e){return true}};
  const walk=async(rules,base)=>{
    for(const r of rules){
      if(r.type===1){if(used(r.selectorText))css+=await fixCss(r.cssText,base)+'\n'}
      else if(r.type===4||r.type===12){let inner='';const keep=css;css='';await walk(r.cssRules,base);inner=css;css=keep;if(inner)css+=(r.type===4?'@media '+r.conditionText:'@supports '+r.conditionText)+'{'+inner+'}\n'}
      else if(r.type===3){try{if(r.styleSheet)await walk(r.styleSheet.cssRules,r.styleSheet.href||base)}catch(e){}}
      else if(r.type===5){const fam=(r.style.getPropertyValue('font-family')||'').replace(/['"]/g,'').trim();
        let need=false;try{need=[...doc.fonts].some(f=>f.status==='loaded'&&f.family.replace(/['"]/g,'').trim()===fam)}catch(e){need=true}
        if(need)css+=await fixCss(r.cssText,base)+'\n'}
      else if(r.type===7){css+=r.cssText+'\n'}
      else if(r.cssText&&r.type!==2){css+=r.cssText+'\n'}
    }};
  for(const sh of doc.styleSheets){let rules;try{rules=sh.cssRules}catch(e){continue}await walk(rules,sh.href||doc.baseURI)}
  // 2. 複製整頁；逐個元素對照原本的，把會被動畫改掉的幾個值寫死、canvas 換成圖、圖片換成內嵌
  const clone=doc.documentElement.cloneNode(true);
  const A=[doc.documentElement,...doc.documentElement.querySelectorAll('*')],B=[clone,...clone.querySelectorAll('*')];
  if(A.length!==B.length)return null;
  const drop=[];
  for(let i=0;i<A.length;i++){
    const a=A[i],b=B[i],tag=a.tagName;
    if(tag==='SCRIPT'||tag==='LINK'||tag==='STYLE'||tag==='NOSCRIPT'||tag==='IFRAME'||tag==='VIDEO'||tag==='AUDIO'){drop.push(b);continue}
    if(tag==='HEAD'||tag==='META'||tag==='TITLE'||tag==='BASE')continue;
    const cs=win.getComputedStyle(a);
    if(cs.display==='none'){drop.push(b);continue}
    let st=b.getAttribute('style')||'';
    if(st&&st.indexOf('url(')>=0)st=await fixCss(st,doc.baseURI);
    st+=';animation:none!important;transition:none!important;opacity:'+cs.opacity+';transform:'+cs.transform+';visibility:'+cs.visibility+';filter:'+cs.filter+';';
    if(tag==='CANVAS'){
      let d='';try{d=a.toDataURL('image/png')}catch(e){}
      const im=doc.createElement('img');for(const at of a.attributes)if(at.name!=='width'&&at.name!=='height'&&at.name!=='style')im.setAttribute(at.name,at.value);
      const r=a.getBoundingClientRect();
      im.setAttribute('style',st+'width:'+a.offsetWidth+'px;height:'+a.offsetHeight+'px;display:'+(cs.display==='inline'?'inline-block':cs.display)+';');
      if(d)im.setAttribute('src',d);b.replaceWith(im);continue}
    if(tag==='IMG'){const u=a.currentSrc||a.src;const d=u?await toData(u):'';if(d)b.setAttribute('src',d);else b.removeAttribute('src');b.removeAttribute('srcset');b.removeAttribute('loading')}
    if(tag==='INPUT'||tag==='TEXTAREA'){if(tag==='INPUT')b.setAttribute('value',a.value);else b.textContent=a.value}
    if(a.scrollTop||a.scrollLeft)b.setAttribute('data-sc',a.scrollTop+','+a.scrollLeft);
    b.setAttribute('style',st);
  }
  for(const b of drop)b.remove();
  const head=clone.querySelector('head')||clone.insertBefore(doc.createElement('head'),clone.firstChild);
  const se=doc.createElement('style');se.textContent=css;head.appendChild(se);
  clone.setAttribute('xmlns','http://www.w3.org/1999/xhtml');
  clone.setAttribute('style',(clone.getAttribute('style')||'')+';width:'+W+'px;height:'+H+'px;overflow:hidden;');
  const xml=new XMLSerializer().serializeToString(clone);
  const svg='<svg xmlns="http://www.w3.org/2000/svg" width="'+W+'" height="'+H+'"><foreignObject x="0" y="0" width="'+W+'" height="'+H+'">'+xml+'</foreignObject></svg>';
  const img=new Image();
  const ok=await new Promise(res=>{img.onload=()=>res(true);img.onerror=()=>res(false);img.src='data:image/svg+xml;charset=utf-8,'+encodeURIComponent(svg)});
  if(!ok)return null;
  try{if(img.decode)await img.decode()}catch(e){}
  const k=Math.min(2,Math.max(1,win.devicePixelRatio||1));
  const out=document.createElement('canvas');out.width=Math.round(W*k);out.height=Math.round(H*k);
  const x=out.getContext('2d');x.fillStyle=win.getComputedStyle(doc.body).backgroundColor||'#000';x.fillRect(0,0,out.width,out.height);
  x.drawImage(img,0,0,out.width,out.height);
  try{x.getImageData(0,0,1,1)}catch(e){return null}
  return out;
}
