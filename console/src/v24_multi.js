// ======================= v24（12-04 工作單 15，本人16:49 通過「沒文件」版示意）：一張卡好幾題 =======================
// 主企劃用 console_show.py --questions 題目.json 送來：一件事拆成幾題，每題選項＋補一句，答完按一次「全部送出」。
// 答到一半的答案存在這台瀏覽器（localStorage），離開再回來還在；送出後清掉。
TYPE.multi='決定題';TKIND.ask.push('multi');
const MQ_KEY=id=>'console:mq:'+S.p+':'+id;
function mqLoad(it){try{const a=JSON.parse(localStorage.getItem(MQ_KEY(it.id))||'null');if(Array.isArray(a)&&a.length===it.questions.length)return a}catch(e){}
  const old=Array.isArray(it.answers)&&it.answers.length===it.questions.length?it.answers:null;  // 更正：帶出上次送的答案
  return it.questions.map((q,i)=>({choice:old?old[i].choice??null:null,text:old?old[i].text||'':''}))}
const mqDone=a=>a.choice!=null||!!(a.text||'').trim();
function buildMulti(host,it,back){
  const wrap=el('div','ask mq');host.appendChild(wrap);
  wrap.appendChild(mBack(back));wrap.appendChild(head(it));
  if(it.note)wrap.appendChild(el('p','item-note',it.note));
  const A=mqLoad(it),N=it.questions.length,save=()=>{try{localStorage.setItem(MQ_KEY(it.id),JSON.stringify(A))}catch(e){}};
  const cards=it.questions.map((q,i)=>{
    const c=el('div','mqc');c.id='mq_'+it.id+'_'+i;
    const hd=el('div','mqh');c.appendChild(hd);c.appendChild(el('div','mqt',q.q));
    if(q.detail)c.appendChild(el('div','mqd',q.detail));  // 每題自己的說明（選填，純文字、保留換行；本人 12-04 23:45）
    const opts=el('div','opts');
    const bs=q.options.map((o,j)=>{const b=el('button','opt');b.type='button';b.appendChild(el('span','',o));if(o===q.suggest)b.appendChild(el('span','mqs','建議'));
      b.onclick=()=>{A[i].choice=A[i].choice===j?null:j;save();paint()};opts.appendChild(b);return b});
    c.appendChild(opts);
    const ta=el('textarea','field');ta.rows=2;ta.placeholder='補一句（可不填；不選選項、只打字也算答了）';ta.value=A[i].text||'';ta.setAttribute('aria-label','第 '+(i+1)+' 題補一句');
    ta.oninput=()=>{A[i].text=ta.value;save();paint()};c.appendChild(ta);
    wrap.appendChild(c);return {c,hd,bs};
  });
  const foot=el('div','foot mqf'),pr=el('div','mqp'),pt=el('b'),pb=el('div','mqpb'),pi=el('i');pb.appendChild(pi);pr.appendChild(pt);pr.appendChild(pb);
  const nx=el('button','btn','下一題 ↓'),sb=el('button','btn primary','全部送出');nx.type=sb.type='button';
  nx.onclick=()=>{const i=A.findIndex(a=>!mqDone(a));cards[i<0?0:i].c.scrollIntoView({behavior:'smooth',block:'center'})};
  sb.onclick=async()=>{const n=A.filter(mqDone).length;
    if(!n){toast('還沒有答任何一題');return}
    if(n<N&&!confirm('還有 '+(N-n)+' 題沒答，先送出答了的？'))return;
    sb.disabled=true;const r=await post('reply',{item:it.id,action:'submit',answers:A.map(a=>({choice:a.choice,text:(a.text||'').trim()}))});sb.disabled=false;
    if(r){try{localStorage.removeItem(MQ_KEY(it.id))}catch(e){}toast('已送出，這一項移到「紀錄」的已處理',true)}};
  foot.appendChild(pr);foot.appendChild(nx);foot.appendChild(sb);wrap.appendChild(foot);
  function paint(){const n=A.filter(mqDone).length;pt.textContent='已答 '+n+'／'+N;pi.style.width=(n/N*100)+'%';
    cards.forEach((x,i)=>{const d=mqDone(A[i]);x.c.classList.toggle('done',d);x.hd.textContent='第 '+(i+1)+' 題，共 '+N+' 題　'+(d?'已答':'要你回');
      x.bs.forEach((b,j)=>b.classList.toggle('on',A[i].choice===j))})}
  paint();
  return ()=>{};
}
const build24=build;
build=function(host,it,back){return it.type==='multi'?buildMulti(host,it,back):build24(host,it,back)};
const roItem24=roItem;
roItem=function(w,it,noHead){
  if(it.type!=='multi')return roItem24(w,it,noHead);
  if(!noHead){w.classList.add('ro');const h=el('div','item-head');h.appendChild(el('span','tag ask','決定題'));h.appendChild(el('h2','',it.title));w.appendChild(h)}
  const done=it.status==='answered',ans=Array.isArray(it.answers)?it.answers:[];
  w.appendChild(el('p','kv',md(it.created)+' '+hm(it.created)+' '+byOf(it)+'送來　'+(it.status==='closed'?'企劃撤回':done?md(it.answered_at)+' '+hm(it.answered_at)+' 回覆':'還沒回覆')));
  if(it.context)w.appendChild(el('p','ctx',it.context));
  it.questions.forEach((q,i)=>{const a=ans[i]||{},c=el('div','mqc ro'+(done&&mqDone(a)?' done':''));
    c.appendChild(el('div','mqh','第 '+(i+1)+' 題'));c.appendChild(el('div','mqt',q.q));if(q.detail)c.appendChild(el('div','mqd',q.detail));
    const opts=el('div','opts');q.options.forEach((o,j)=>{const b=el('div','opt'+(a.choice===j?' on':''));b.appendChild(el('span','',o));if(a.choice===j)b.appendChild(el('span','mark','你選了這個'));opts.appendChild(b)});
    c.appendChild(opts);if(done)c.appendChild(el('p','kv','補一句：'+(a.text||'（無）')));w.appendChild(c)})};
const unsent24=unsent;
unsent=function(e){if(e.kind!=='multi')return unsent24(e);
  try{const a=JSON.parse(localStorage.getItem(MQ_KEY(e.item.id))||'null');return Array.isArray(a)&&a.some(mqDone)}catch(x){return false}};
const ansText24=ansText;
ansText=function(it,h){if(it.type!=='multi')return ansText24(it,h);
  return (h.answers||[]).map((a,i)=>{const s=(a.choice!=null?(it.questions[i].options[a.choice]||''):'')+(a.text?'（'+a.text+'）':'');return (i+1)+'. '+(s||'（沒答）')}).join('　')};
