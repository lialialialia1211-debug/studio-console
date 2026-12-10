
// ======================= v18（12-04 工作單 07）：資產庫的影片與「暫時可用」 =======================
// 影片（mp4、webm）：縮圖格用第一格縮圖＋「▶ 秒數」；沒有縮圖就放靜音、不自動播的 video。詳情裡是有播放鍵的 video，按了才播。
// 暫時可用（本人12-04 14:55）：先拿來用、還不是定稿的素材，用另一個顏色標示，可在「狀態」篩選。
ST_CLS['暫時可用']='tmp';
const isVid=u=>/\.(mp4|webm)(\?|#|$)/i.test(String(u||''));
const aThumb17=aThumb;
aThumb=function(a,box){
  const v=a.kind==='image'&&a._cur;
  if(!v||!isVid(v.src))return aThumb17(a,box);
  if(v.thumb&&!isVid(v.thumb)){const img=el('img');img.loading='lazy';img.decoding='async';img.src=urlOf(v.thumb);img.alt=a.title;img.draggable=false;box.appendChild(img)}
  else{const vd=el('video');vd.muted=true;vd.preload='metadata';vd.playsInline=true;vd.src=urlOf(v.src)+'#t=0.1';box.appendChild(vd)}
  box.appendChild(el('span','vplay','▶'+(v.dur?' '+Math.round(v.dur)+' 秒':' 影片')));
};
const aDetail17=aDetail;
aDetail=function(all,list){
  aDetail17(all,list);
  const box=$('amDetail'),a=A.multi?null:all.find(x=>x._k===A.sel);
  if(!box||!a||a.kind!=='image')return;
  box.querySelectorAll('.abig').forEach((b,i)=>{
    const im=b.querySelector('img');if(!im||!isVid(im.getAttribute('src')))return;
    const v=a.versions.find(x=>urlOf(x.src)===im.getAttribute('src'));
    const d=el('div','abig avid'),vd=el('video');vd.controls=true;vd.playsInline=true;vd.preload='metadata';vd.src=im.getAttribute('src');
    if(v&&v.thumb&&!isVid(v.thumb))vd.poster=urlOf(v.thumb);
    d.appendChild(vd);b.replaceWith(d);
  });
  const dl=[...box.querySelectorAll('.aacts a')].find(x=>x.textContent==='下載原圖');
  if(dl&&isVid(dl.getAttribute('href')))dl.textContent='下載影片';
  const ver=a.versions.find(v=>v.v===A.ver)||a._cur;
  if(ver&&ver.dur){const tb=box.querySelector('.afields');if(tb){tb.insertBefore(el('dd','',ver.dur+' 秒'),tb.firstChild);tb.insertBefore(el('dt','','長度'),tb.firstChild)}}
  if(a.status==='暫時可用'){const s=box.querySelector('.kv');if(s)s.after(el('div','ans tmpnote','暫時可用：先拿來用、還不是定稿，之後可能會換掉。'))}
};
