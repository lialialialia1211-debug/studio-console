
// ======================= v52（12-14）：閒置時少抓資料（效能第一階段，本人 12:24「提升整個中控台的效能」；總監派） =======================
// 一、各專案 控制台/data/ 底下的靜態 JSON（tasks.json、alive.json、deliver.json、recall.json、docs.json、milestones.json）
//     與 控制台/ 底下的 home.json、projects.json、code_gate.json：原本每次加時間參數、不准快取，整份重抓。
//     伺服器對這些檔案本來就回 Last-Modified（實測：同一份再問會回 304、0 位元組），所以改成「每次都問伺服器，但沒變就不重抓」：
//     拿掉時間參數，用瀏覽器的 no-cache（一定回伺服器確認，不會讀到舊的）。只動同站、GET、沒帶 Range、原本就是 no-store 的 .json 讀取；
//     /__console/、/__mods/ 這類動態端點不動。
//     12-16 修：Last-Modified 只到秒，同一秒內寫第二次時伺服器會回「沒變」，頁面就停在中間那一版直到下次有人寫。
//     讀到的檔是 2 秒內才寫的，下一次就整份重抓（reload），直到它離寫入超過 2 秒；時間都用伺服器自己的 Date，不看這台的鐘。
// 二、home.json：總覽、格子狀態、帳號用量三處原本各抓各的（同一輪抓 2～3 次）。改由 homeGet() 一處抓，29 秒內的再讀用同一份。
{const f0=window.fetch.bind(window),hot=new Set();
 window.fetch=function(u,o){
  try{
    if(typeof u==='string'&&o&&o.cache==='no-store'&&String(o.method||'GET').toUpperCase()==='GET'){
      const h=o.headers;const ranged=h&&(h instanceof Headers?h.has('Range'):Object.keys(h).some(k=>k.toLowerCase()==='range'));
      if(!ranged){const x=new URL(u,location.href);const p=decodeURIComponent(x.pathname);
        if(x.origin===location.origin&&p.endsWith('.json')&&!p.startsWith('/__')){
          x.searchParams.delete('t');x.searchParams.delete('fresh');
          u=x.pathname+x.search+x.hash;const k=x.pathname+x.search;
          return f0(u,Object.assign({},o,{cache:hot.has(k)?'reload':'no-cache'})).then(r=>{
            const lm=Date.parse(r.headers.get('Last-Modified')||''),at=Date.parse(r.headers.get('Date')||'');
            if(r.ok&&lm&&at&&at-lm<2000)hot.add(k);else if(r.ok)hot.delete(k);
            return r})}}}
  }catch(e){}
  return f0(u,o)};}
// 三個模組共用：回傳 home.json 的內容（物件）；讀不到就丟錯誤（三處本來就有 catch）。29 秒內再叫，回同一份（含還在讀的那一次）
function homeGet(){
  const st=homeGet.st||(homeGet.st={p:null,at:0});
  if(st.p&&Date.now()-st.at<29000)return st.p;
  st.at=Date.now();
  st.p=fetch('home.json?t='+Date.now(),{cache:'no-store'}).then(r=>{if(!r.ok)throw new Error('http '+r.status);return r.json()})
    .catch(e=>{st.at=0;throw e});
  return st.p}
