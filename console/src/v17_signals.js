// ======================= v17：紅色只留給「真的有事」（本人12-03 22:35） =======================
// 本人的回報：專案上冒紅點、上面冒「逾時」，點過去卻沒有新的待處理。
// 查到的原因：
//   1. 專案名旁邊的紅色數字是「主企劃有新訊息」，不是待處理；顏色與待處理數字太像，點過去手機又停在舞台看不到對話。
//   2.「N 件逾時」把「你說完話 3 分鐘內 AI 還沒回」也算進去，AI 正在做事時就會亮紅、回了就消失，所以忽有忽無。
// 改法：
//   1. 新訊息改成藍色的「訊 N」；切到有新訊息的專案時，手機直接打開對話。
//   2. 紅色「沒回應」只在你說的話超過 15 分鐘沒人回、或登記的工作超過 30 分鐘沒更新時才出現；
//      3 到 15 分鐘之間顯示成一般的「回覆中 N」，不亮紅。
(function(){
  const HARD=15*60000;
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
  // ---- 2. 任務監控的按鈕 ----
  monPaint=function(){
    const {list,t}=monAll(),b=$('monBtn');if(!b)return;
    let hard=0,soft=0;
    for(const s of list){
      hard+=s.doing.filter(s.stale).length;
      for(const m of s.unans){if(s.now-monT(m.at)>HARD)hard++;else soft++}
    }
    let cls,txt,short;
    if(!t.n){cls='idle';txt=short='任務監控'}
    else if(hard){cls='alert';txt=hard+' 件沒回應或久沒更新';short=hard+' 件沒回應'}
    else if(t.off){cls='warn';txt=t.off===t.n&&t.n>1?'主企劃都離線':t.n>1?t.off+' 個專案離線':'主企劃離線';short=t.n>1?t.off+' 個離線':'離線'}
    else if(soft){cls='busy';txt=short='回覆中 '+soft}
    else if(t.open){cls='busy';txt=short='進行中 '+t.open}
    else{cls='idle';txt='沒有進行中的任務';short='無任務'}
    b.className='mini mon '+cls;
    b.title=hard?'你說的話超過 15 分鐘沒有人回，或登記的工作過了期限（沒期限的是超過 3 小時沒更新；系統已先提醒那一格）；點開看是哪一件':'任務監控：還沒給你答案的事是不是還在做';
    const sp=b.querySelector('span');sp.textContent='';sp.appendChild(el('span','mfull',txt));sp.appendChild(el('span','mshort',short));
    if(!$('monP').hidden)monDraw(list);
  };
  try{badges();monPaint()}catch(e){}
})();
