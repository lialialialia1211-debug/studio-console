// ======================= v16：中控台改版後，開著的頁面自己換成新版（本人12-03 21:48） =======================
// 之前改版後要手動重新整理，手機上常常還在跑舊版（例如已經拿掉的審圖項目還在）。
// 做法：記下載入時 index.html 的版本標記；每 2 分鐘與每次切回這一頁時再問一次，變了就更新。
// 正在打字（任何輸入框有游標）時不打斷，改成上方出現一條「有新版，點一下更新」。
(function(){
  let mine=null,asked=0,bar=null;
  const tagOf=async()=>{try{const r=await fetch(location.pathname+'?fresh='+Date.now(),{method:'HEAD',cache:'no-store'});
    return r.ok?(r.headers.get('etag')||'')+'|'+(r.headers.get('last-modified')||'')+'|'+(r.headers.get('content-length')||''):null}catch(e){return null}};
  const typing=()=>{const a=document.activeElement;return !!(a&&(a.tagName==='TEXTAREA'||a.tagName==='INPUT'))||[...document.querySelectorAll('textarea')].some(t=>t.value&&t.value.trim()&&t.offsetParent)};
  function offer(){
    if(bar)return;bar=el('button','fresh16','中控台有新版，點一下更新');bar.type='button';bar.onclick=()=>location.reload();document.body.appendChild(bar);
  }
  async function check(){
    if(Date.now()-asked<20000)return;asked=Date.now();
    const t=await tagOf();if(!t||t==='||')return;
    if(mine===null){mine=t;return}
    if(t===mine)return;
    if(typing())offer();else location.reload();
  }
  check();setInterval(check,120000);
  document.addEventListener('visibilitychange',()=>{if(!document.hidden)check()});
})();
