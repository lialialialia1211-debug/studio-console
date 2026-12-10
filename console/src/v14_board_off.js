// v14（12-03 本人：有審圖台的專案，待處理把所有審圖拿掉，美術同事的部分照原流程走審圖台）
// projects.json 裡該專案設 "board_in_todo": false，審圖台待審項目就不列進「待我處理」、也不算進數字。
// 「完整審圖台」按鈕：12-08 起 board_in_todo 是 false 的專案也不放（見下）；審圖台本身不受影響。
(function(){
  const _bp=boardPending;
  boardPending=function(){return (PROJ&&PROJ.board_in_todo===false)?[]:_bp()};
  // 12-08 總監（本人 00:16 問某專案待我處理為什麼有整塊審圖台）：board_in_todo 是 false 的專案，
  // 待我處理也不放「完整審圖台」按鈕；之前點過而停在整頁審圖台（S.sel='full'）的，回到預設選項。審圖台本身不動。
  const _rt=renderTodo;
  renderTodo=function(){
    const off=PROJ&&PROJ.board_in_todo===false;
    if(off&&S.sel==='full'){S.sel=null;S.mOpen=false}
    _rt.apply(this,arguments);
    if(off){const lh=document.querySelector('#tList .lh');if(lh)for(const b of lh.querySelectorAll('button'))if(b.textContent==='完整審圖台')b.remove()}
  };
})();
