// v21：從試玩回饋交辦出來的工作，點得開回饋原文、畫面、版本（12-25 回饋卡與「交給主企劃」拿掉，回饋改在對話講）
// 12-05（P7 驗收補件）：任務監控裡從回饋交辦出來的工作，多一個「回饋原文、畫面、版本」可以點開。
// 讀工作紀錄本身的 fb_text／fb_images／fb_version（console_feedback.hand 寫入）；舊工作沒有 fb_text 就照舊不加。其他工作不變。
function fbTaskBox(t,pj){
  const d=el('details','monfb');d.appendChild(el('summary','','回饋原文、畫面、版本（'+t.fb+'）'));
  if(t.fb_kind||t.fb_at)d.appendChild(el('div','monmeta',[t.fb_kind,t.fb_at?String(t.fb_at).replace('T',' ').slice(0,16)+' 留的':''].filter(Boolean).join('・')));
  d.appendChild(el('div','monnote monfbt',t.fb_text||'（沒有文字）'));
  const ims=(Array.isArray(t.fb_images)?t.fb_images:[]).filter(u=>typeof u==='string'&&u.startsWith('/')&&!u.startsWith('//'));
  if(ims.length){const g=el('div','monfbi');for(const u of ims){const a=el('a');a.href=u;a.target='_blank';a.rel='noopener';const im=el('img');im.src=u;im.alt='回饋畫面';im.loading='lazy';a.appendChild(im);g.appendChild(a)}d.appendChild(g)}
  if(t.fb_version){const v=el('div','monmeta');v.appendChild(el('span','','試玩版本 '+t.fb_version));
    if(pj&&/^[0-9a-fA-F]{4,40}$/.test(t.fb_version)){const a=el('a','monfbv','玩這一版');a.href='/'+enc(pj)+'/'+enc('試玩')+'/'+enc('版本')+'/'+t.fb_version+'/';a.target='_blank';a.rel='noopener';v.appendChild(a)}
    d.appendChild(v)}
  return d}
