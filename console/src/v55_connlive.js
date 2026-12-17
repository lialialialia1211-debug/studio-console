
// ======================= v55（12-14）：即時連線接上就算「已連線」（本人 14:4x「我看中控台斷線」；總監急件） =======================
// 原本只有收到一筆資料（onmessage）才把連線燈改回「已連線」。12-14 伺服器改成重連時資料沒變就不送開頭那一份、只送 ping，
// 經過 Cloudflare 隧道時連線常被取消重連，重連後沒有新資料，燈就一直停在「重新連線中」（實際上已經接回、資料也是新的）。
// 改成：連線打開（open）或收到 ping 也算接上；斷線判斷（12 秒沒消息就重連）照舊。
const connect55=connect;
connect=function(){
  connect55.apply(this,arguments);
  const e=es,g=gen;if(!e)return;
  const up=()=>{if(es!==e||g!==gen)return;lastEvt=Date.now();fails=0;setConn('live')};
  e.addEventListener('open',up);e.addEventListener('ping',up)};
