// ======================= v43（12-06，總監派）：登入憑證驗證的設定警告 =======================
// console_config.json 的 cf_access 讀不懂、mode 打錯、設定檔不見而照上次有效的模式 enforce 繼續擋時，伺服器在 state 回應帶 cf_warn。
// 這裡顯示在頁面最上方，不只印在伺服器的 stderr。沒事時（cf_warn 是空的）不顯示，畫面不變。
const apply43=apply;
apply=function(d){
  let b=document.getElementById('cfwarn');
  const w=d&&typeof d.cf_warn==='string'?d.cf_warn:'';
  if(w&&!b){b=el('div','cfwarn');b.id='cfwarn';b.setAttribute('role','alert');document.body.insertBefore(b,document.body.firstChild)}
  if(b){b.hidden=!w;b.textContent=w?'登入憑證驗證：'+w:''}
  return apply43(d)};
