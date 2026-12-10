// ======================= v26（12-04 工作單 20，C8）：pane_backend.kind=jobs 時「AI 視窗」分頁改成每個專案的工作頁 =======================
// 開頁時問一次 /__jobs/info；失敗或 backend 不是 jobs 就什麼都不做，setTab、switchProject 原樣交給 v22（這台 herdr 模式畫面與行為不變）。
// jobs 模式：每個專案頁都有「AI 視窗」，內容是內嵌的 /__jobs/page?project=<專案>，標題列有「第一次設定」連到 /__setup/page。
const WK={on:false,proj:''};
function wkShow(){const p=$('pane-aiwin');if(!p||!S.p)return;if(WK.proj===S.p&&p.querySelector('iframe.v26work'))return;WK.proj=S.p;
  const bar=el('div','v26bar'),a=el('a','','第一次設定');a.href='/__setup/page';a.target='_blank';a.rel='noopener';
  bar.append(el('b','','AI 工作・'+((PROJ&&PROJ.name)||S.p)),a);
  const f=document.createElement('iframe');f.className='v26work';f.title='AI 工作';f.src='/__jobs/page?project='+encodeURIComponent(S.p);p.replaceChildren(bar,f)}
const setTab26=setTab;
setTab=function(t,k){if(!WK.on||t!=='aiwin')return setTab26(t,k);clearTimeout(AW.timer);setTab22(t,k);awPaintTab();wkShow()};
const switch26=switchProject;
switchProject=function(path){if(!WK.on)return switch26(path);WK.proj='';switch22(path);awPaintTab();if(S.tab==='aiwin')wkShow()};
(async()=>{try{const r=await fetch('/__jobs/info',{cache:'no-store'});if(!r.ok)return;const i=await r.json();if(!i||i.backend!=='jobs')return;
  WK.on=true;clearTimeout(AW.timer);document.body.classList.add('v26on');// 總監 12-04：jobs 模式不顯示 v10 視窗狀態列（那是 Herdr 格子的狀態）
  awPaintTab=function(){const t=document.querySelector('.tab[data-tab="aiwin"]');if(t)t.hidden=false};
  awPaintTab();if(S.tab==='aiwin')wkShow()}catch(e){}})();

// ======================= v33（12-05 C8 總監派）：bridge 模式的 AI 視窗「看畫面、送一句話」 =======================
// 只在 /__console/總監/panes 回 backend=bridge 時出現；只限這台電腦直接開中控台（伺服器 bridge_api.py 擋外部連線）。herdr 模式畫面不變。
const AWV={pane:'',el:null,timer:0,err:'',screen:'',state:'',sending:false,msg:'',ok:''};
const awRow22=awRow;
awRow=function(x,max,job){const row=awRow22(x,max,job);if(!(AW.d&&AW.d.backend==='bridge'))return row;row.classList.add('awb');
  const go=row.querySelector('.go'),b=el('button','btn',AWV.pane===x.pane?'收起畫面':'看畫面');b.type='button';
  b.onclick=()=>{AWV.pane=AWV.pane===x.pane?'':x.pane;AWV.el=null;AWV.screen='';AWV.err='';AWV.ok='';awRender();if(AWV.pane)awvLoad()};
  if(go)go.append(b);
  if(AWV.pane!==x.pane)return row;
  const f=document.createDocumentFragment();f.append(row,awvPanel(x));return f};
function awvPanel(x){
  if(AWV.el&&AWV.el.dataset.pane===x.pane){awvPaint();return AWV.el}
  const w=el('div','awv');w.dataset.pane=x.pane;
  const h=el('div','awh');h.append(el('b','',x.label+' 的畫面'),el('small','','每 2 秒更新・'+x.pane));
  const pre=el('pre','scr','讀取中…');
  const fm=el('form'),inp=el('input');inp.maxLength=2000;inp.placeholder='送一句話給這一格（Enter 送出）';inp.setAttribute('aria-label','送給 '+x.label+' 的一句話');
  const sb=el('button','btn main','送出');sb.type='submit';fm.append(inp,sb);
  fm.onsubmit=e=>{e.preventDefault();awvSend(x.pane,inp,sb)};
  const st=el('div','awst');
  w.append(h,pre,fm,st,el('div','awn','只限這台電腦直接開中控台時能用。送進 AI 格的字前面會標「〔本機中控台〕」；對方停在選單或確認框時不會送，要到橋樑頁處理。'));
  AWV.el=w;awvPaint();return w}
function awvPaint(){const w=AWV.el;if(!w)return;const pre=w.querySelector('pre'),st=w.querySelector('.awst');
  if(AWV.err){pre.textContent=AWV.err}else if(AWV.screen!=='')pre.textContent=AWV.screen||'（畫面是空的）';
  st.className='awst '+(AWV.msg?'awe':AWV.ok?'awok':'');st.textContent=AWV.msg||AWV.ok||''}
async function awvLoad(){clearTimeout(AWV.timer);const id=AWV.pane;if(!id||S.tab!=='aiwin')return;
  try{const r=await fetch('/__bridge/read?pane='+encodeURIComponent(id),{cache:'no-store'});const j=await r.json().catch(()=>({}));
    if(id!==AWV.pane)return;if(!r.ok){AWV.err=j.error||('HTTP '+r.status)}else{AWV.err='';AWV.screen=j.screen||'';AWV.state=j.state||''}}
  catch(e){AWV.err='讀不到：'+e.message}
  awvPaint();if(AWV.pane===id)AWV.timer=setTimeout(awvLoad,2000)}
async function awvSend(id,inp,sb){const t=inp.value.trim();if(!t||AWV.sending)return;AWV.sending=true;sb.disabled=true;AWV.msg='';AWV.ok='';
  try{const r=await fetch('/__bridge/say',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({pane:id,text:t})});
    const j=await r.json().catch(()=>({}));if(!r.ok)throw new Error(j.error||('HTTP '+r.status));inp.value='';AWV.ok='已送出'}
  catch(e){AWV.msg='沒送出：'+e.message}
  AWV.sending=false;sb.disabled=false;awvPaint();clearTimeout(AWV.timer);AWV.timer=setTimeout(awvLoad,600)}

// v33b（12-05 C8）：bridge 模式換模型改打 /__bridge/model（只限本機直連，伺服器擋外部）；本機開的頁面才能按
const awRender22=awRender;
awRender=function(){if(AW.d&&AW.d.backend==='bridge')AW.d.can_press=['127.0.0.1','localhost','[::1]'].includes(location.hostname);return awRender22.apply(this,arguments)};
const awProg22=awProg;
awProg=function(job){const box=awProg22(job);if(AW.d&&AW.d.backend==='bridge'){const o=box.querySelector('.okn');if(o)o.textContent='首頁 1 分鐘內會跟上新模型。紀錄在橋樑的事件清單與中控台的 bridge_say_log.jsonl。'}return box};
const awStart22=awStart;
awStart=async function(A){if(!(AW.d&&AW.d.backend==='bridge'))return awStart22(A);
  AW.sending=true;awRender();
  try{const r=await fetch('/__bridge/model',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({pane:A.pane,model:A.to})});
    const j=await r.json().catch(()=>({}));if(!r.ok)throw new Error(j.error||('HTTP '+r.status));
    AW.ask=null;delete AW.pick[A.pane];if(AW.d&&j.job)AW.d.job=j.job}
  catch(e){A.err='沒有開始換：'+e.message}
  AW.sending=false;awLoad()};

// v44（12-06 C8 第一段「看」）：bridge 模式在 AI 視窗上方放「格子畫面」入口（/__bridge/page：格子清單＋單格畫面，手機也能用；
// 外部要這次的 Cloudflare 憑證驗過（observe、enforce 都算，本人 12-06 決定）、本人在這台電腦開了「外部看畫面」才看得到畫面，伺服器先遮字）。herdr／jobs 模式不出現。
const awRender44=awRender;
awRender=function(){const r=awRender44.apply(this,arguments);if(!(AW.d&&AW.d.backend==='bridge'))return r;
  const root=awRoot(),lead=root&&root.querySelector('p.lead');if(lead&&!root.querySelector('.v44go')){
    const a=el('a','btn main v44go','格子畫面：看各格終端 ›');a.href='/__bridge/page';lead.after(a)}return r};
