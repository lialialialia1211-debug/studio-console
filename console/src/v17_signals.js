// ======================= v17：紅色只留給「真的有事」（本人12-03 22:35） =======================
// 本人的回報：專案上冒紅點、上面冒「逾時」，點過去卻沒有新的待處理。
// 查到的原因：
//   1. 專案名旁邊的紅色數字是「主企劃有新訊息」，不是待處理；顏色與待處理數字太像，點過去手機又停在舞台看不到對話。
// 改法：新訊息改成藍色的「訊 N」；切到有新訊息的專案時，手機直接打開對話。（頂列任務鈕的字 12-07 起由 v48 寫）
(function(){
  // ---- 1. 新訊息徽章 ----
  const badges17=badges;
  badges=function(){
    badges17();
    document.querySelectorAll('.pb i').forEach(x=>{if(!x.dataset.v17){x.dataset.v17='1';x.classList.add('msg17');x.textContent='訊 '+x.textContent;x.title=x.title+'（不是待處理；點過去看對話）'}});
  };
  const switch17=switchProject;
  switchProject=function(path){
    const had=(typeof U==='object'&&U[path]&&U[path].new)||0,same=path===S.p;
    switch17(path);
    if(!same&&had&&isMobile()&&typeof setMode==='function')setTimeout(()=>setMode('chat'),0);
  };
  try{badges();monPaint()}catch(e){}
})();
