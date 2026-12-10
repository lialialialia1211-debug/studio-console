
// ======================= v36（12-05 盤點第 11 件，總監派）：子對話鈕顯示「待你處理」數 =======================
// 原本子對話（例如總監底下的「成長與商業」）的待處理數只畫在被藏起來的專案鈕上，v19 的鈕只顯示新訊息數，
// 所以子對話有事等本人時，畫面上看不到。這裡在 v19 的鈕上加「待 N」；讀不到（peek 失敗）時鈕上寫明數字停在上次。
// 不改 v19_sub.js：包住 subPaint，畫完再補。
const subPaint36=subPaint;
subPaint=function(){
  subPaint36();
  const bar=$('v19sub');if(!bar||!PROJ||PROJ.parent)return;
  const subs=subOf(S.p),btns=bar.querySelectorAll('.v19go');
  subs.forEach((q,i)=>{const b=btns[i];if(!b)return;
    const u=U[q.path]||{},n=u.todo||0;
    if(n){const t=el('span','n v36todo','待 '+n);b.insertBefore(t,b.querySelector('.n'))}
    b.classList.toggle('v36err',!!u.err);
    b.title='切到「'+(q.name||q.path)+'」的對話'+(n?'（待你處理 '+n+' 項）':'')+(u.new?'（新訊息 '+u.new+' 則）':'')+
      (u.err?'。現在讀不到這個子對話的數字，停在 '+(u.at?new Date(u.at).toTimeString().slice(0,5):'上次')+' 讀到的':'');
  });
};
