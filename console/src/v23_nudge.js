// ======================= v23（12-04 工作單 16，本人16:00）：系統提醒 =======================
// 進行中的工作 25 分鐘沒更新時，home_status 每分鐘會在該專案對話寫一行 from=system、kind=nudge 的提醒給負責的那一格。
// 這不是 本人說的話，也不是主企劃的回覆：畫成灰色一行小字、標「系統提醒」，不響通知、不算新訊息（伺服器的「新」本來只算主企劃）。
SYS_KINDS.nudge=1;
const msgNode23=msgNode;
msgNode=function(m){
  const n=msgNode23(m);
  if(m.from==='system'){n.classList.add('nudge');const b=n.querySelector('.meta b');if(b)b.textContent='系統提醒';
    const rp=n.querySelector('.meta .rp');if(rp)rp.remove();n.title='系統自動寫給負責那一格的提醒，不是 '+OWNER+' 說的話、也不是主企劃的回覆'}
  return n};
const addChat23=addChat;
addChat=function(lines){
  if(!lines.length||!lines.every(m=>m.from==='system'))return addChat23(lines);
  const nt=notify;notify=function(){};try{return addChat23(lines)}finally{notify=nt}};
