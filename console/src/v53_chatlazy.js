
// ======================= v53（12-14）：對話先畫最近 50 則，其餘趁空檔每批 50 則往上補（效能第 5 項；本人 12:24「提升整個中控台的效能」，總監派） =======================
// 原本開頁與切專案一口氣畫 300 則，開頁有 144～152 毫秒的長任務、切回總監要 0.6 秒。
// 現在先畫最近 50 則；瀏覽器空閒時每次往上補 50 則，補到 300 則為止（跟原本一樣多），補的時候畫面停在原處不跳。
// 「顯示更早的」按鈕照舊（按了整段重畫、多 300 則）。補到一半換專案或對話被清掉，這一輪就停。
const CH_FIRST=50,CH_STEP=50,CH_GOAL=300;
const chatReset53=chatReset;
chatReset=function(){chatReset53();CH.limit=CH_FIRST;CH.gen=(CH.gen||0)+1};
CH.limit=CH_FIRST;
const chatRedraw53=chatRedraw;
chatRedraw=function(){
  CH.gen=(CH.gen||0)+1;chatRedraw53();
  if(CH.limit<CH_GOAL&&CH.lines.length>CH.limit)chatFillLater(CH.gen)};
function chatFillLater(g){
  const go=()=>{if(g!==CH.gen)return;if(chatPrepend())chatFillLater(g)};
  if(window.requestIdleCallback)requestIdleCallback(go,{timeout:1500});else setTimeout(go,60)}
// 往上補一批；回傳 true 表示還要再補
function chatPrepend(){
  const box=$('msgs');if(!box)return false;
  const from=Math.max(0,CH.lines.length-CH.limit);if(from<=0||CH.limit>=CH_GOAL)return false;
  const n=Math.min(CH_STEP,from,CH_GOAL-CH.limit),start=from-n,L=CH.lines.slice(start,from);
  const btn=box.querySelector(':scope>.older'),head=btn?btn.nextSibling:box.firstChild;
  // 先把較早的這一批畫在旁邊的暫存區（畫的時候日期分隔與「同一人連續」要從這批自己算起），再插到最上面
  const keepDay=S.lastDay,keepPrev=chPrev,tmp=document.createElement('div');
  S.lastDay='';chPrev=null;chatDraw(L,tmp);
  const endDay=S.lastDay,endPrev=chPrev;S.lastDay=keepDay;chPrev=keepPrev;
  // 接縫：原本最上面那一則前面的日期條，如果跟這批最後一天同一天就拿掉；同一人 5 分鐘內連續的要接上
  const m0=CH.lines[from];
  if(head&&head.classList&&head.classList.contains('day')&&m0&&(m0.at||'').slice(0,10)===endDay){
    const nx=head.nextSibling;head.remove();
    const who=m0.from+'|'+(m0.who||''),t=Date.parse(m0.at)||0;
    if(nx&&nx.classList&&!nx.classList.contains('sys')&&!SYS_KINDS[m0.kind]&&endPrev&&!endPrev.sys&&endPrev.who===who&&t-endPrev.t<5*60000)nx.classList.add('cont')}
  const below=box.scrollHeight-box.scrollTop;
  const frag=document.createDocumentFragment();while(tmp.firstChild)frag.appendChild(tmp.firstChild);
  const at=btn?btn.nextSibling:box.firstChild;box.insertBefore(frag,at);
  CH.limit+=n;
  const left=start;
  if(btn){if(left>0)btn.textContent='顯示更早的 '+Math.min(300,left)+' 則（還有 '+left+' 則）';else btn.remove()}
  box.scrollTop=box.scrollHeight-below;
  receipts();
  return CH.limit<CH_GOAL&&left>0}
