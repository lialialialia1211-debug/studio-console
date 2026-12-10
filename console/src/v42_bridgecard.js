// ======================= v42（12-06 C8，總監派）：橋樑卡進「待我處理」 =======================
// 橋樑模式下三種事（提醒：某格太久沒回報／越權：某格要傳話給權限比較高的格／接回：常駐格掛掉又被接回）由看門程式（bridge_cards.py）開成 type=bridge 的項目。
// 按鈕打 /__bridge/card：伺服器只收本人登入（從登入過的網址開），效果跟在橋樑頁按一樣；這台電腦直接開的中控台按了會被擋並說明。
// Herdr 模式不會有這種項目，畫面不變。
TYPE.bridge='橋樑';TKIND.ask.push('bridge');
const BC_KIND={'提醒':'太久沒回報','越權':'要你核准一句傳話','接回':'掛掉又被接回'};
// 項目檔格子寫得到：標題、格號只用交給橋樑核對的欄位（種類、從誰、傳給誰、格號、內文）組出來；次數不在核對裡，不顯示（程式格二 12-06 重測）
function bcTitle(it){const k=it.bridge_kind,p=it.pane||'?';
  return k==='越權'?'〔請核准〕'+(it.bridge_from||'?')+' 要傳話給 '+(it.bridge_to||'?'):k==='提醒'?'〔提醒〕'+p+' 太久沒回報':k==='接回'?'〔接回〕'+p+' 掛掉又被接回':'〔橋樑〕'+p}
const apply42=apply;
apply=function(d){if(d&&Array.isArray(d.items))for(const it of d.items)if(it&&it.type==='bridge')it.title=bcTitle(it);return apply42(d)};
function bcBody(w,it){
  w.appendChild(el('p','kv','種類：'+(BC_KIND[it.bridge_kind]||it.bridge_kind||'')+(it.pane?'　格：'+it.pane:'')));
  if(it.bridge_kind==='越權')w.appendChild(el('p','ctx','從 '+(it.bridge_from||'?')+' 傳給 '+(it.bridge_to||'?')+'：對方權限比較高，核准了這句才會送進去。按下的效果跟在橋樑頁按一樣。'));
  const t=el('div','bct');t.textContent=it.text||'';w.appendChild(t);
}
function buildBridge(host,it,back){
  const wrap=el('div','ask txt bc');host.appendChild(wrap);
  wrap.appendChild(mBack(back));wrap.appendChild(head(it));bcBody(wrap,it);
  const opts=el('div','opts'),st=el('p','kv bcm',it.bridge_kind==='越權'?'核准了這句才會送進對方那一格；退回就不送。':'按「知道了」，橋樑頁上同一張卡也會一起收掉。');
  const acts=it.bridge_kind==='越權'?[['核准送出',true],['退回',false]]:[['知道了',true]];
  acts.forEach(([label,ok])=>{const b=el('button','opt');b.appendChild(el('span','',label));
    b.onclick=async()=>{if(b.disabled)return;opts.querySelectorAll('button').forEach(x=>x.disabled=true);
      let j={},r=null;try{r=await fetch('/__bridge/card',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({project:S.p,item:it.id,ok})});j=await r.json().catch(()=>({}))}catch(e){}
      opts.querySelectorAll('button').forEach(x=>x.disabled=false);
      if(r&&r.ok){toast('已送到橋樑：'+(j.choice||label)+'；這一項移到「紀錄」的已處理',true);st.textContent='已送出：'+(j.choice||label)}
      else if(r&&r.status===410){toast('這張卡橋樑上已經沒有了（'+(j.error||'')+'），這一項收掉',true);st.textContent=j.error||'卡已不在'}
      else{const m=r?(j.error||('錯誤 '+r.status)):'連不上伺服器，請再試一次';toast('沒送出去：'+m);st.textContent='沒送出去：'+m}};
    opts.appendChild(b)});
  wrap.appendChild(opts);wrap.appendChild(st);
  return ()=>{};
}
const build42=build;
build=function(host,it,back){return it.type==='bridge'?buildBridge(host,it,back):build42(host,it,back)};
const roItem42=roItem;
roItem=function(w,it,noHead){
  if(it.type!=='bridge')return roItem42(w,it,noHead);
  if(!noHead){w.classList.add('ro');const h=el('div','item-head');h.appendChild(el('span','tag ask','橋樑'));h.appendChild(el('h2','',it.title));w.appendChild(h)}
  const closed=it.status==='closed',done=it.status==='answered';
  w.appendChild(el('p','kv',md(it.created)+' '+hm(it.created)+' 橋樑送來　'+(closed?md(it.closed_at)+' '+hm(it.closed_at)+' 收掉'+(it.closed_note?'：'+it.closed_note:''):done?md(it.answered_at)+' '+hm(it.answered_at)+' '+(it.choice_text||'已回覆'):'還沒回覆')));
  bcBody(w,it)};
const ansText42=ansText;
ansText=function(it,h){return it.type==='bridge'?'按了：'+(h.choice_text||it.choice_text||'（沒按）'):ansText42(it,h)};
