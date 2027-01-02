// ======================= v90（01-02，只有開源最小版有）：沒收「交辦」「分頁順序」兩個模組，靠它們的按鈕一律不出現 =======================
// 不改 v48、v61 原本的程式，只在這裡把畫按鈕的那幾支換掉；之後這一版收了模組，拿掉這支就全部回來。
tkBossBar=()=>document.createDocumentFragment();          // 我做完了、這件不用了
tkTick=(p,t)=>tkChips(t);                                 // 打勾、退回：只留交回的東西
tkSkips=()=>null;                                         // 這句要做
tkSync=async()=>{};tkAsks=async()=>{};tkPrivLoad=async()=>{};tkArchLoad=async()=>{};
tkArchView=multi=>{   // 今天完成：列手上有的，沒有歸檔可搜尋
  const now=Date.now(),L=el('div','v48list'),a=tkGroups(now).done;for(const x of a)L.append(tkCard(x,now,multi));
  return a.length?L:el('div','v48none','沒有。')};
{const ask=tkAskLine;tkAskLine=(p,t)=>{const d=ask(p,t);
  for(const n of d.childNodes)if(n.nodeType===3&&n.nodeValue.includes('問一下進度'))n.nodeValue='（沒有寫在等什麼）';
  if(!tkCardOf(p,t))d.append(el('div','','要回覆的話，請在對話告訴主企劃。'));return d}}
{const sh=tkSheet;tkSheet=(x,now,multi)=>{const s=sh(x,now,multi);s.querySelectorAll('.v48btns>button:not(.v48wi)').forEach(b=>b.remove());return s}}   // 問一下進度
odStart=odMove=()=>{};odSave=odLoad=async()=>{};   // 拖曳或 Alt 加左右鍵換順序（odNew 是常數不能換，起手後 odStart 不做事就不會拖）
{const W=[['沒人接的和等你打勾的','沒人接的和等你的'],['等你打勾','等你'],['可以按「問一下進度」','可以在對話問'],['你打勾','你確認']];   // 這一版沒有打勾，畫面上就不寫打勾
 const fix=()=>{const p=$('pane-tasks');if(!p)return;const w=document.createTreeWalker(p,NodeFilter.SHOW_TEXT);let n;
   while((n=w.nextNode())){if(n.parentElement.closest('.v48ttl,.v48tl,.v48skq'))continue;
     if(n.parentElement.closest('.v48lead,.v48c,.v48grp>summary,.v48steps'))for(const [a,b] of W)if(n.nodeValue.includes(a)){n.nodeValue=n.nodeValue.replace(a,b);break}}};
 const re=tkRender;tkRender=function(){const r=re.apply(this,arguments);fix();return r}}
