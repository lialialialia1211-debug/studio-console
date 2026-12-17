// v51 (1213)：專案名前面加兩個英文字母代號（本人 12-11 02:26「英文都只要2個字母 然後把這兩個英文字母放在中文前面」、
// 12-13 08:31「視窗最上面還是只有中文」；總監派）。只改畫面上的字：專案鍵（path）、name、送卡與存檔用的名稱都不動。
// 對照表只有一個地方：控制台/project_labels.json，{"name 或資料夾名或舊名": "AB 中文名"}；新專案加一行，下次重新整理就生效。
// 沒登記的專案照原名。只換已知的專案名位置（頂列頁籤、下拉、卡片與任務上的專案標籤、首頁專案卡、監看、AI 視窗分組、分頁標題），
// 不掃全頁文字（「總監」也是角色名，不能一律換）。
const PL={m:{},rev:{},ok:false};
function plOf(s){return (s&&PL.m[s])||s}
function plRaw(s){return (s&&PL.rev[s])||s}   // 顯示名→原名：給用畫面文字比對 home.json 的舊程式
async function plLoad(){
  let j=null;
  try{const r=await fetch('project_labels.json?t='+Date.now(),{cache:'no-store'});if(r.ok)j=await r.json()}catch(e){}
  const src={};
  if(j&&typeof j==='object'&&!Array.isArray(j))for(const [k,v] of Object.entries(j))if(k&&k[0]!=='_'&&typeof v==='string'&&v.trim())src[k]=v.trim();
  const m=Object.assign({},src);
  for(const p of (typeof PROJECTS!=='undefined'&&PROJECTS)||[]){   // 同一個專案的 name、path、舊名都對到同一個顯示名
    const keys=[p.name,p.path].concat(Array.isArray(p.old_names)?p.old_names:[]).filter(Boolean);
    const lab=keys.map(k=>src[k]).find(Boolean);if(lab)for(const k of keys)m[k]=lab}
  const rev={};for(const [k,v] of Object.entries(m))rev[v]=rev[v]||k;
  for(const p of (typeof PROJECTS!=='undefined'&&PROJECTS)||[]){const lab=m[p.name]||m[p.path];if(lab)rev[lab]=p.name||p.path}
  PL.m=m;PL.rev=rev;PL.ok=true;plPaint()}
const PL_SEL='#projs .proj,#projs .proj>.tfn,select option,.tag.proj,#v8nm,.monpn,.monsx>b,.chips>.chip,.m.pj,#pane-aiwin .grp,.v19go,.v49p .nm>b';
function plText(t){
  const s=t.trim();if(!s)return null;
  if(PL.m[s]&&PL.m[s]!==s)return t.replace(s,PL.m[s]);
  // 「名字 後綴」或「名字（待 3）」：只換開頭的專案名
  for(const k of Object.keys(PL.m)){const v=PL.m[k];if(v===k||s.startsWith(v))continue;
    if(s.startsWith(k)&&/^[ （(・｜:：]/.test(s.slice(k.length)))return t.replace(k,v)}
  return null}
function plPaint(){
  if(!PL.ok||!Object.keys(PL.m).length)return;
  for(const e of document.querySelectorAll(PL_SEL)){
    if(e.tagName==='OPTION'&&!(typeof PROJECTS!=='undefined'&&PROJECTS.some(p=>p.path===e.value))&&!PL.m[e.textContent.trim()])continue;
    for(const n of e.childNodes)if(n.nodeType===3){const t=plText(n.nodeValue);if(t!==null&&t!==n.nodeValue)n.nodeValue=t}}
  plTitle()}
// 分頁標題「(2) 總監｜控制台」：badges() 每次照原名重寫，寫完再換一次
function plTitle(){
  if(typeof baseTitle!=='string'||!PL.ok)return;let t=baseTitle;
  for(const k of Object.keys(PL.m)){const v=PL.m[k];if(v!==k&&!t.includes(v+'｜')){const r=t.replace(new RegExp('(^|\\) )'+k.replace(/[.*+?^${}()|[\]\\]/g,'\\$&')+'｜'),'$1'+v+'｜');if(r!==t){t=r;break}}}
  if(t!==baseTitle){baseTitle=t;if(!flashT)document.title=t}}
if(typeof badges==='function'){const bg51=badges;badges=function(){const r=bg51.apply(this,arguments);plTitle();return r}}
{let q=0;const mo=new MutationObserver(()=>{if(q)return;q=requestAnimationFrame(()=>{q=0;plPaint()})});
  const go=()=>{mo.observe(document.body,{childList:true,subtree:true});plLoad()};
  if(document.body)go();else document.addEventListener('DOMContentLoaded',go)}
// 專案清單（projects.json）晚一點才載入：載入後再對一次 name／path／舊名
{let n=0;const t=setInterval(()=>{n++;if(typeof PROJECTS!=='undefined'&&PROJECTS.length){clearInterval(t);plLoad()}else if(n>60)clearInterval(t)},500)}
