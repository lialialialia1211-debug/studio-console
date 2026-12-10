// ======================= v29（12-04）：手機上的文件項目用滿高度（本人 19:37、19:39；總監派） =======================
// 標題與說明收成一行（按「說明」展開）；「放到最大」讓文件框蓋滿整個畫面，回覆鈕與留言欄收在底部，按頂端細列的「還原」回來。
// 只加元素與 class，原本的 buildDoc 不動；電腦版這三顆鈕不顯示（v29_docfit.css）。
const buildDoc29=buildDoc;
// 切換後發一次 resize，讓手機共用輸入列（v15）重算位置：底部分頁列藏起來時它要貼到最底
function v29full(wrap,on){wrap.classList.toggle('v29full',on);dispatchEvent(new Event('resize'))}
buildDoc=function(host,it,back){
  const r=buildDoc29(host,it,back);
  const wrap=host.querySelector(':scope>.docwrap'),top=wrap&&wrap.querySelector(':scope>.doctop'),foot=wrap&&wrap.querySelector(':scope>.docfoot');
  if(!top||!foot)return r;
  wrap.classList.add('v29');
  const more=el('button','v29more','說明');more.type='button';more.setAttribute('aria-expanded','false');
  more.onclick=()=>more.setAttribute('aria-expanded',String(wrap.classList.toggle('v29open')));
  const mx=el('button','v29max','放到最大');mx.type='button';mx.onclick=()=>v29full(wrap,true);
  top.appendChild(more);top.appendChild(mx);
  const rs=el('button','btn v29rest','還原');rs.type='button';rs.onclick=()=>v29full(wrap,false);
  const bar=el('div','v29bar');bar.appendChild(rs);bar.appendChild(el('span','t',it.title||''));
  wrap.insertBefore(bar,wrap.querySelector(':scope>iframe'));
  // 互動文件（console_show.py --doc … --fullscreen → interactive）：手機上一打開就是放到最大
  if(it.interactive&&isMobile()&&!wrap.classList.contains('doclazy'))v29full(wrap,true);   // 12-09：手機先不載，按「開啟文件」才放到最大
  return r;
};
