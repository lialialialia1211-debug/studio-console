// ======================= v50（12-10 OSS-5，程式格二派）：工作頁模式收掉主企劃在不在線、總監監看那一行 =======================
// 跟 v26 同一個判斷：開頁時問一次 /__jobs/info，backend 是 jobs 才在 <html> 加 jobsmode（CSS 收掉 #monBtn、#rcBar）。
// 問不到或不是 jobs 就什麼都不做（herdr、橋樑畫面一個像素都不變）。
(async()=>{try{const r=await fetch('/__jobs/info',{cache:'no-store'});if(!r.ok)return;const i=await r.json();
  if(i&&i.backend==='jobs')document.documentElement.classList.add('jobsmode')}catch(e){}})();
