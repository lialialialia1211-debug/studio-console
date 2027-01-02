// ======================= v60（12-25）：試玩時回報「正在玩」 =======================
// 遊戲開著、看得到：每 30 秒說一次「在玩」；切走、關掉說「停了」。畫圖和背景測試會先停，把電腦讓給遊戲（本人 12-24 12:19：玩起來不要卡）。
// 送不出去就算了，伺服器那邊 90 秒沒聽到會自己放行。12-24 22:37 換回這一頁時漏接，補回來；畫面不變。
let PB60={n:'',at:0};
function playBeat(off){
  const f=document.querySelector('#v8frame iframe'),n=!off&&f&&f.dataset.u&&playSeen()&&PROJ?String(PROJ.name||PROJ.path):'';
  if(n?n===PB60.n&&Date.now()-PB60.at<29500:!PB60.n)return;   // 換另一款直接報新的那款，不先說停
  const game=n||PB60.n;PB60={n,at:Date.now()};
  fetch('/__play/beat',{method:'POST',headers:{'Content-Type':'application/json'},keepalive:true,body:JSON.stringify({game,on:!!n})}).catch(()=>{})}
setInterval(()=>playBeat(),1000);document.addEventListener('visibilitychange',()=>playBeat());addEventListener('pagehide',()=>playBeat(true));
