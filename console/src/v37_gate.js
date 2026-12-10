// v37（12-05，開工清單 P6）：主線檢查沒過時首頁該專案的卡片亮紅標。不送卡、不進待我處理。
// 資料：控制台\code_gate.json（code_gate.py 在主線提交變了、檢查跑完時寫；各專案只有狀態、提交、時間）。
// home.json 一分鐘才寫一次，等它會超過 45 秒，所以這份另外每 15 秒讀一次；內容變了才重畫首頁。
// 12-05 總監：讀不到（404，例如首頁狀態迴圈還沒寫出來）或出錯時不報錯，5 分鐘後再試；讀到 configured 是空的＝沒有專案設主線檢查，什麼都不顯示。
const GT={d:null,sig:'',next:0};
async function gtLoad(){
  if(!hasHome()||Date.now()<GT.next)return;
  try{const r=await fetch('code_gate.json?t='+Date.now(),{cache:'no-store'});if(!r.ok){GT.next=Date.now()+300000;return}const d=await r.json();GT.next=0;
    const sig=JSON.stringify([d&&d.configured||null,d&&d.items||{}]);if(sig===GT.sig)return;GT.d=d;GT.sig=sig;if(S.tab==='home')homeRender()}catch(e){GT.next=Date.now()+300000}
}
const homeRender37=homeRender;
homeRender=function(){
  homeRender37();
  const it=GT.d&&GT.d.items,d=HOME.d;if(!it||!d||!d.projects||!d.projects.ok||d.projects.panes_error)return;
  const cards=[...document.querySelectorAll('#pane-home .v8pcard')],P=d.projects.items||[];
  const cf=Array.isArray(GT.d.configured)?GT.d.configured:null;   // 舊版檔沒有這欄：照舊看 items
  P.forEach((p,i)=>{const g=p.console&&it[p.console],c=cards[i];if(!g||!c||g.ok!==false||(cf&&!cf.includes(p.console)))return;
    const stt=g.pending?g.prev_state:g.state,cm=g.pending?g.prev_commit:g.commit;  // 檢查中：紅標照上一次沒過的那份，留到新結果出來
    const why=stt==='error'?'跑不起來'+(g.why&&!g.pending?'：'+g.why:''):stt==='timeout'?'逾時':'沒過';
    const m=el('div','v37gate',(g.label||'主線檢查')+why+(cm?'（提交 '+cm.slice(0,7)+(g.at?'・'+fmtT(g.at):'')+'）':'')+(g.pending?'；新的檢查進行中':''));
    m.title='打開這個專案的「程式」分頁看檢查輸出';const st=c.querySelector('.st');if(st)st.after(m);else c.appendChild(m)});
};
setInterval(()=>{if(!document.hidden)gtLoad()},15000);
{const w=setInterval(()=>{if(PROJECTS.length){clearInterval(w);gtLoad()}},300);}
