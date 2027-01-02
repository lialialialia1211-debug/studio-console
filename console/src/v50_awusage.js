// ======================= v50（12-10 總監派；本人 16:23「之前有顯示各帳號的用量 為什麼我去AI視窗看不到了」）：AI 視窗上方放回各帳號用量 =======================
// 原本每個帳號 5h、7d 各一條的那塊在總覽右側，12-08 總覽瘦身後收進「帳號用量」摺疊列；AI 視窗每格只有一個數字（有 5 小時就只顯示 5 小時）。
// 這裡在 AI 視窗「額度資料」那行下面畫同一套樣式（v11u）。資料：home.json 的 usage（qtLoad 每分鐘讀，存在 QT.u）。
function awUsageBox(){
  const U=QT.u,sec=el('div','v50au');sec.appendChild(el('div','v50h','各帳號用量'));
  if(!U||!U.ok||!Array.isArray(U.accounts)||!U.accounts.length){sec.appendChild(el('div','v50none','帳號用量讀不到'));return sec}
  const now=Date.now()/1000;
  const short=s=>{if(!(s>0))return '';const m=Math.round(s/60);if(m<60)return m+'m';const h=Math.floor(m/60);if(h<48)return h+'h '+(m%60)+'m';return Math.floor(h/24)+'d '+(h%24)+'h'};
  const grid=el('div','v50g');
  for(const a of U.accounts){
    const tb=el('div','v11u v50a');const head=el('div','h');head.appendChild(el('b','',a.name));
    const n=Array.isArray(a.panes)?a.panes.length:0;const pc=el('span','',n+' 格');pc.title=n?a.panes.map(x=>x.pane+' '+x.label).join('\n'):'';head.appendChild(pc);tb.appendChild(head);
    const age=a.updated?now-a.updated:null,stale=age==null||age>15*60;
    if(stale)tb.appendChild(el('div','v35old',a.updated?fmtSec(a.updated)+' 的資料，之後沒更新':'這個帳號沒有資料時間'));
    const row=(label,pct,reset)=>{
      const has=typeof pct==='number',old=has&&reset&&reset<now,r=el('div','r'+(stale?' v35s':''));
      r.appendChild(el('span','k',label));
      const bar=el('div','bar'),i=el('i');const v=has&&!old?Math.max(0,Math.min(100,pct)):0;i.style.width=v+'%';if(v>=75)i.classList.add('hot');else if(v>=50)i.classList.add('warm');bar.appendChild(i);r.appendChild(bar);
      r.appendChild(el('b','',!has?'n/a':old?'—':pct+'%'));
      r.appendChild(el('small','',!has?'':old?'已重置':'↻ '+short(reset-now)));
      r.title=!has?'這個帳號的系統沒有回報這一項':old?'重置時間已過，之後還沒有新的用量資料（不是 0%，是不知道）':label+' '+pct+'%・'+qtHM(reset*1000)+' 重置';
      return r};
    tb.appendChild(row('5h',a.five_pct,a.five_resets_at));
    tb.appendChild(row('7d',a.week_pct,a.resets_at));
    grid.appendChild(tb)}
  sec.appendChild(grid);
  // 12-25：總覽那一行「帳號用量」拿掉，裡面的「今天各專案」佔比搬到這裡
  const C=HOME.d&&HOME.d.cost;if(C&&C.ok&&Array.isArray(C.items)&&C.items.length){const nm=k=>{const p=PROJECTS.find(x=>x.path===k);const t=p?(p.name||k):k;return typeof plOf==='function'?plOf(t):t};
    sec.appendChild(el('div','v50pj','今天各專案（估計）：'+C.items.map(x=>nm(x.project)+' '+x.pct+'%').join('・')))}
  return sec}
const awRender50=awRender;
awRender=function(){awRender50();const r=document.querySelector('.v22aw');if(!r||!AW.d)return;
  const old=r.querySelector('.v50au');if(old)old.remove();
  const at=r.querySelector('.v32at')||r.querySelector('.sum');if(at)at.after(awUsageBox())};
