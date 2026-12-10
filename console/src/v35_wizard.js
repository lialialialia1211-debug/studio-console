// ======================= v35（12-05）：設定視窗加「服務與權限」→ 首次啟動精靈（/__setup/wizard） =======================
// 只有格子後端是 bridge 時才加這一列（精靈在這個模式才能寫入）；其他模式（這台的 herdr）設定視窗原樣不動。
// 精靈第一步的服務清單（含略過的選用項）、專案資料夾、角色權限，之後都從這裡回去改。
const openSettings35w=openSettings;
openSettings=function(){
  openSettings35w();
  fetch('/__jobs/info',{cache:'no-store'}).then(r=>r.ok?r.json():null).then(i=>{
    if(!i||i.backend!=='bridge'||document.querySelector('.srow.v35'))return;
    const rows=[...document.querySelectorAll('.srow')];if(!rows.length)return;
    const r=el('div','srow v35');r.appendChild(el('span','','服務與權限'));
    const a=el('a','','打開首次啟動精靈');a.href='/__setup/wizard';a.target='_blank';a.rel='noopener';r.appendChild(a);
    rows[rows.length-1].after(r);
    r.after(el('div','v28note','服務清單（含略過的選用項目）、專案資料夾、每個角色的權限，都在這裡改。'));
  }).catch(()=>{});
};
{const g=$('cfg');if(g)g.onclick=openSettings}
