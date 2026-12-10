
// ======================= v5.1：圖片載入失敗自動重試（經通道偶爾會掉一張），仍失敗才顯示自己的佔位 =======================
const IMG_WAIT=[500,1500,3000];
function imgBase(im){return im.dataset.src0||(im.dataset.src0=im.getAttribute('src')||'')}
function imgBust(u){return u.replace(/([?&])r=\d+(&|$)/,'$1').replace(/[?&]$/,'')+(u.includes('?')?'&':'?')+'r='+Date.now()}
function imgRetry(im){
  const base=imgBase(im);if(!base||/^(blob:|data:)/.test(base))return;
  const n=+(im.dataset.retry||0);
  if(n>=IMG_WAIT.length){imgFail(im);return}
  im.dataset.retry=n+1;im.classList.add('retrying');
  setTimeout(()=>{if(im.isConnected&&imgBase(im)===base)im.src=imgBust(base)},IMG_WAIT[n]);
}
function imgFail(im){   // 三次都沒載到：不要露出瀏覽器的破圖與替代文字
  im.classList.remove('retrying');im.classList.add('imgfail');
  if(im.nextElementSibling&&im.nextElementSibling.classList.contains('imgph'))return;
  const ph=el('span','imgph','圖片沒載到，點一下重試');ph.setAttribute('role','button');ph.tabIndex=0;
  const again=e=>{e.preventDefault();e.stopPropagation();ph.remove();im.classList.remove('imgfail');im.dataset.retry=0;im.classList.add('retrying');im.src=imgBust(imgBase(im))};
  ph.addEventListener('click',again);ph.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' ')again(e)});
  im.after(ph);
}
document.addEventListener('error',e=>{const im=e.target;if(im&&im.tagName==='IMG')imgRetry(im)},true);
document.addEventListener('load',e=>{const im=e.target;if(!im||im.tagName!=='IMG')return;
  im.classList.remove('retrying','imgfail');if(im.nextElementSibling&&im.nextElementSibling.classList.contains('imgph'))im.nextElementSibling.remove()},true);
// 換了圖（同一個 img 改 src）就重新計次
new MutationObserver(ms=>{for(const m of ms){const im=m.target;if(im.tagName!=='IMG')continue;const s=im.getAttribute('src')||'';
  if(im.dataset.src0&&s&&s.split(/[?&]r=\d+/)[0]!==im.dataset.src0.split(/[?&]r=\d+/)[0]){im.dataset.src0=s;im.dataset.retry=0;im.classList.remove('imgfail')}}})
  .observe(document.body,{subtree:true,attributes:true,attributeFilter:['src']});
