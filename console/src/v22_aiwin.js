// ======================= v22（12-04 工作單 17，本人16:02 通過 C12 第二版示意）：總監頁「AI 視窗」分頁 =======================
// 資料：GET /__console/總監/panes（開著的格、帳號、模型、今天點數、現在狀態）。只看不換：12-25 拿掉換模型，那一段在 v22b_model.js（--bridge 才組）。
PANES.push('aiwin');
{const tabs=$('tabs'),stage=document.querySelector('.stage');
 const b=el('button','tab','AI 視窗');b.dataset.tab='aiwin';b.setAttribute('role','tab');b.hidden=true;b.onclick=()=>setTab('aiwin');
 const a=tabs.querySelector('[data-tab="backup"]')||tabs.querySelector('[data-tab="log"]')||tabs.querySelector('[data-tab="todo"]');a.before(b);
 const p=el('div','pane flush');p.id='pane-aiwin';stage.appendChild(p)}
const AW={d:null,err:'',timer:0,seq:0};
const AW_STATE={busy:['busy','工作中'],idle:['idle','閒著'],waiting:['waiting','等指示'],shell:['shell','待命']};
// 清單外的型號（例如剛換的新版）也從字串算名稱，跟 console_config.model_label 同一條規則（12-22 總監）
const awName=m=>{const r=/^claude-([a-z]+)-(\d{1,2})(?:-(\d{1,2}))?(?!\d)/.exec(m||'');return r?r[1][0].toUpperCase()+r[1].slice(1)+' '+r[2]+(r[3]?'.'+r[3]:''):''};
const awShort=m=>(AW.d&&AW.d.models&&AW.d.models[m])||awName(m)||m||'沒指定';
function awPaintTab(){const t=document.querySelector('.tab[data-tab="aiwin"]');if(t)t.hidden=!hasHome()}
function awRoot(){const pane=$('pane-aiwin');if(!pane)return null;let r=pane.querySelector('.v22aw');if(!r){r=el('div','v22aw');pane.replaceChildren(r)}return r}
async function awLoad(){
  clearTimeout(AW.timer);const my=++AW.seq;
  try{const r=await fetch(api('panes'),{cache:'no-store'});const j=await r.json().catch(()=>({}));
    if(!r.ok)throw new Error(r.status===404?'AI 視窗資料要等網站伺服器重開一次後才讀得到':(j.error||('HTTP '+r.status)));
    if(my!==AW.seq)return;AW.d=j;AW.err=''}
  catch(e){if(my!==AW.seq)return;AW.err=e.message}
  const ae=document.activeElement;if(!(ae&&(ae.tagName==='SELECT'||ae.tagName==='INPUT')&&ae.closest('.v22aw')))awRender(); // 正在選模型時不重畫，下拉選單才不會被關掉
  const job=AW.d&&AW.d.job,run=job&&job.state==='running';
  if(S.tab==='aiwin')AW.timer=setTimeout(()=>{if(S.tab==='aiwin')awLoad()},run||(AW.d&&AW.d.points_busy)?1000:8000)}
function awRender(){
  const r=awRoot();if(!r)return;const sc=r.scrollTop,f=document.createDocumentFragment(),D=AW.d;
  f.append(el('h1','','AI 視窗'));
  f.append(el('p','lead','現在開著的每一格 AI 視窗：負責什麼、用哪個帳號、哪個模型、今天花了多少、現在在做什麼。要換模型，跟總監講一句。'));
  if(AW.err&&!D){f.append(el('div','empty',AW.err));r.replaceChildren(f);return}
  if(!D){f.append(el('div','empty','讀取中…'));r.replaceChildren(f);return}
  // 盤點第 6 件（總監 12-05）：讀不到最新的就明講，下面標成那時候的資料，不當現況
  r.classList.toggle('v36old',!!AW.err);
  if(AW.err)f.append(el('div','hold v36stale','現在讀不到最新狀態（'+AW.err+'）。下面是 '+(D.at?fmtT(D.at):'時間不明')+' 的資料，各格狀態可能已經變了。'));
  const sum=el('div','sum'),n=D.panes.length,pts=D.panes.reduce((a,x)=>a+(x.points||0),0);
  sum.append('開著 ',el('b','',String(n)),' 格・今天合計 ',el('b','',pts.toFixed(0)),' 點'+(D.points_busy?'（今天點數計算中…）':'')+'・點數是估計值（跟「今天各專案」同一套算法），不是帳單'+(D.at?'・資料時間 '+fmtT(D.at):''));f.append(sum);
  const hd=el('div','hd');for(const t of ['格','負責什麼','帳號','模型','今天花多少','現在'])hd.append(el('span','',t));f.append(hd);
  const max=Math.max(1,...D.panes.map(x=>x.points||0));let grp='';
  for(const x of D.panes){if(x.project!==grp){grp=x.project;f.append(el('div','grp',grp||'沒登記專案'))}f.append(awRow(x,max))}
  r.replaceChildren(f);r.scrollTop=sc}
// 帳號顏色：本人的帳號 a0；其他帳號照名字排序給 a1、a2（工作單 19：程式不寫帳號名）
function awAccCls(a){if(!a)return '';if(a===OWNER)return 'a0';
  const o=[...new Set(((AW.d&&AW.d.panes)||[]).map(p=>p.account).filter(v=>v&&v!==OWNER))].sort(),i=o.indexOf(a);return i>=0&&i<2?'a'+(i+1):''}
function awRow(x,max){
  const row=el('div','row');row.dataset.pane=x.pane;
  const nm=el('div','nm');nm.append(el('b','',x.label),el('small','',(x.lead?'帶頭的格・':'')+x.pane));   // 12-08：每組第一格是帶頭的格（pane_model.lead_sort）
  const acc=el('span','acc '+awAccCls(x.account),x.account||'沒登記');
  const sw=el('div','sel');sw.append(el('span','mdl',awShort(x.model)),el('small','eff','思考程度：'+(x.effort||'—')));   // 12-09：對話紀錄最後一筆回覆實際用的（讀不到是「—」）
  const c=el('div','cost');c.append(x.points==null?el('span','faint','計算中'):String(Math.round(x.points))+' 點');
  const bar=el('div','bar'),i=el('i');i.style.width=Math.round(100*(x.points||0)/max)+'%';bar.append(i);c.append(bar);
  const s=AW_STATE[x.state]||['shell',x.state];
  row.append(nm,el('div','job',x.identity),acc,sw,c,el('span','stt '+s[0],s[1]));return row}
const setTab22=setTab;
setTab=function(t,k){if(t==='aiwin'&&!hasHome())t='todo';setTab22(t,k);awPaintTab();if(t==='aiwin')awLoad();else clearTimeout(AW.timer)};
const switch22=switchProject;
switchProject=function(path){switch22(path);awPaintTab();if(S.tab==='aiwin'&&!hasHome())setTab('todo')};
awPaintTab();
