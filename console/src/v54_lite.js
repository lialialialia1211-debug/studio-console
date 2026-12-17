
// ======================= v54（12-14）：待我處理的卡片改成「先拿近的，舊的要用時再拿」（效能第二階段頁面端；總監派，格式與程式格二 12-14 定案） =======================
// 伺服器新格式（state／events 帶 lite=1&iv=上次的 iv）：
//   第一次（或伺服器重開、iv 對不上）回 items＝沒結案的、3 天內新建或更新的、釘選那張，另帶 items_partial:true、items_old、iv；
//   之後卡片有變只回 items_delta:{changed:[完整卡片], gone:[id]} 加新的 iv；沒變照舊什麼都不帶（sig 照舊）。
//   舊卡：GET /__console/<專案>/items?ids=a,b ／ ?old=1 ／ ?q=字（回 {items:[...], more}）。
// 舊伺服器不認 lite，照舊回完整 items、不帶 items_partial——這時下面每一段都不會動到，畫面跟以前一樣。
// 什麼時候補舊卡：打開「紀錄」（含搜尋）時補全部；從對話〔請看〕或網址跳到一張手上沒有的卡時，只補那一張。
const qs54=qs;
qs=function(){return qs54()+'&lite=1&iv='+encodeURIComponent(S.iv||'')};
const apply54=apply;
apply=function(d){
  if(d&&typeof d==='object'){
    if(d.items_delta&&!d.items){   // 只送變動：併進手上的清單（有的換掉、新的接在後面、gone 的拿掉）
      const D=d.items_delta,m=new Map((S.items||[]).map(i=>[i.id,i]));
      for(const id of D.gone||[])m.delete(id);
      for(const it of D.changed||[])if(it&&it.id)m.set(it.id,it);
      d=Object.assign({},d,{items:[...m.values()]})}
    else if(d.items){S.itemsPartial=!!d.items_partial;S.itemsOld=d.items_old||0;if(S.itemsPartial){S.oldLoaded=false}}
    if('iv' in d)S.iv=d.iv}
  return apply54(d)};
// 補舊卡：q 是 'old=1' 或 'ids=a,b'；手上已有的那張不覆蓋（手上的比較新）。回傳 true＝補到了
async function itemsMore(q){
  const p=S.p;
  try{const r=await fetch(api('items')+'?'+q+'&t='+Date.now(),{cache:'no-store'});if(!r.ok||S.p!==p)return false;
    const j=await r.json();if(S.p!==p)return false;
    const L=Array.isArray(j)?j:(j&&Array.isArray(j.items)?j.items:[]);
    const m=new Map((S.items||[]).map(i=>[i.id,i]));for(const it of L)if(it&&it.id&&!m.has(it.id))m.set(it.id,it);
    S.items=[...m.values()];return true}
  catch(e){return false}}
// 確保手上有這張卡（沒有就向伺服器要這一張）；只有新格式（items_partial）時才會去問
async function itemEnsure(id){
  if(byId(id))return true;if(!S.itemsPartial||!id)return false;
  await itemsMore('ids='+encodeURIComponent(id));return !!byId(id)}
const openItem54=openItem;
openItem=function(id){if(byId(id)||!S.itemsPartial)return openItem54(id);itemEnsure(id).then(ok=>{if(ok)openItem54(id)})};
const renderLog54=renderLog;
renderLog=function(){
  const r=renderLog54.apply(this,arguments);
  if(S.itemsPartial&&!S.oldLoaded&&!S.oldBusy&&Date.now()-(S.oldFailAt||0)>60000){
    S.oldBusy=true;const p=S.p;
    itemsMore('old=1').then(ok=>{if(S.p!==p)return;S.oldBusy=false;if(ok){S.oldLoaded=true;if(S.tab==='log')renderLog()}else S.oldFailAt=Date.now()})}
  return r};
