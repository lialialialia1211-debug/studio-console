// ======================= v40（12-05，本人 18:18 選「可以，照這樣做」；任務 t20261205_161635_717）：試玩除錯面板 =======================
// 試玩分頁裡、遊戲旁邊的開發用面板：直接改正在跑的遊戲裡的數值（沒有上下限、不寫進正式數值、重新整理就還原），
// 和遊戲開發面板的現成指令。只有有數值表的專案（v37 的試玩旁數值欄那些）才有開關；其他專案畫面不變。
// 遊戲端介面：試玩 iframe 的 window.__idleDebug（約定第 1 版，同網域直接呼叫）。面板裡的項目全部從 list() 長出來，不手寫。
// 「改過」以遊戲 list({changed:true}) 為準，這裡不另外記。寫回正式數值：exportOverrides() → 數值模組 debug/map 對到正式表
// → 對得上的照現有流程 save → send；對不上的列出原因、不寫。
// 電腦：面板固定 380 寬在遊戲右邊（開著時取代數值欄），遊戲讓出位置不被蓋；手機：底部抽屜，收合一條、拉開停在遊戲畫面下緣。
const V40={open:false,drawer:false,tab:'tune',st:'off',d:null,q:'',grp:{},more:{},err:{},cmdOut:{},busy:false,msg:'',poll:0,scroll:0,show:{},bad:'',runSec:10};
try{V40.open=localStorage.getItem('console:v40open')==='1'}catch(e){}
V40.keys=false;try{V40.keys=localStorage.getItem('console:v40keys')==='1'}catch(e){}   // 12-06 總監：英文鍵名預設收起，開關叫出來
const V40_CJK=/[\u3400-\u9fff\uf900-\ufaff]/;
function v40Cn(it){for(const s of [it.說明,it.名稱]){const t=v40Txt(s,200);if(t&&V40_CJK.test(t))return t}return ''}   // 有中文的說明或名稱；沒有就回空字串
function v40Keys(on){V40.keys=on;try{localStorage.setItem('console:v40keys',on?'1':'0')}catch(e){}v40Draw()}
const V40_VER='1';
// 12-06 總監：面板打開時把全部項目送 debug/map 查一次（一次請求；debug/map 只讀、不寫任何檔，也不碰會自動寫規則草稿的數值頁那條路），
// 每項不可寫回的寫原因、最上面一行寫「共 N 項，可寫 M 項」（數字用查回來的）。查的過程不擋操作；查不到或逾時每項用後備句
const V40_WB_FALLBACK='這一項目前不能從面板寫回，要改請找主企劃';
V40.wbSec=15;V40.wq={d:null,st:'',tok:null,ok:null,why:null,n:0,m:0};
function v40WbQuery(force){
  const d=V40.d;if(!d||V40.st!=='ok'||(!force&&V40.wq.d===d))return;
  const items=v40List({includeNotLive:true});if(V40.st!=='ok')return;
  const tok={};V40.wq={d,st:'run',tok,ok:null,why:null,n:0,m:0};
  const done=data=>{if(V40.wq.tok!==tok)return;   // 試玩重新載入或又查了一次：這個結果不算
    if(!data||!Array.isArray(data.matched)||!Array.isArray(data.unmatched))V40.wq.st='fail';
    else{const W=new Set(),U=new Map();
      for(const x of data.matched)if(x&&typeof x.key==='string')W.add(x.key);
      for(const x of data.unmatched)if(x&&typeof x.key==='string')U.set(x.key,v40Txt(x.why,300)||V40_WB_FALLBACK);
      Object.assign(V40.wq,{st:'ok',ok:W,why:U,n:data.matched.length+data.unmatched.length,m:data.matched.length})}
    v40Draw()};
  let body=null;try{body=JSON.stringify({items:items.map(it=>{const o={key:it.key,value:it.default,default:it.default};let tg,nt;try{tg=it.target;nt=it.note}catch(e){}
    if(tg!==undefined)o.target=tg;if(typeof nt==='string')o.note=nt;return o})})}catch(e){body=null}
  if(!body){Promise.resolve().then(()=>done(null));return}
  v40PostRaw('debug/map',body,V40.wbSec*1000).then(m=>done(m.code===200?m.data:null),()=>done(null))}
// 一項能不能寫回：可寫回 ''；不可寫回回原因；查詢中回 null（先不寫）
function v40WbWhy(it){const q=V40.wq;if(q.d!==V40.d||q.st==='run'||!q.st)return null;
  if(q.st!=='ok')return V40_WB_FALLBACK;
  const k=it.key.slice(0,200);return q.ok.has(k)?'':(q.why.get(k)||V40_WB_FALLBACK)}
function v40WbSum(){
  const q=V40.wq,s=el('div','v40sum'),cur=q.d===V40.d;
  if(cur&&q.st==='ok')s.appendChild(el('b','','共 '+q.n+' 項，可寫 '+q.m+' 項'));
  else if(cur&&q.st==='fail'){s.appendChild(document.createTextNode('查不到哪些項目能寫回，每項先顯示後備句'));
    const b=el('button','ghost v40rq','再查一次');b.type='button';b.onclick=()=>{v40WbQuery(true);v40Draw()};s.appendChild(b)}
  else s.appendChild(document.createTextNode('共幾項、可寫幾項：查詢中…'));
  return s}
// 遊戲端回來的一切都當不可信的輸入：入口先驗形狀、每項驗欄位型別；錯誤一律轉成一句白話，不是字串的另附可展開的原始內容
const V40_FN=['list','set','reset','exportOverrides','commands','run'];
function v40Raw(x){let t;try{t=typeof x==='string'?x:JSON.stringify(x)}catch(e){t=null}if(t==null){try{t=String(x)}catch(e){t='（讀不出來）'}}return v40Clip(t,2000)}
function v40Clip(t,n){t=String(t);return t.length>n?t.slice(0,n)+'…（後面還有 '+(t.length-n)+' 字）':t}
function v40Fail(raw){return {t:'遊戲回報失敗',raw:v40Raw(raw)}}
function v40Thenable(x){try{return !!x&&(typeof x==='object'||typeof x==='function')&&typeof x.then==='function'}catch(e){return false}}
// 遊戲回的 {ok,reason}：成功回 null；失敗回 {t:一句話, raw?:原始內容}
function v40Why(res){
  if(v40Thenable(res))return {t:'遊戲回報失敗',raw:'（遊戲回的是還沒完成的非同步結果，約定是馬上回）'};
  if(!res||typeof res!=='object')return v40Fail(res);
  let ok,reason;try{ok=res.ok;reason=res.reason}catch(e){return v40Fail('（讀結果時出錯）')}
  if(ok===true)return null;
  if(ok===false&&typeof reason==='string'&&reason.trim())return {t:v40Clip(reason.trim(),200)};
  return v40Fail(ok===false?reason:res)}
function v40Ex(e){let m='';try{m=e&&e.message!==undefined?e.message:e}catch(x){}return {t:'遊戲執行時出錯',raw:v40Raw(m)}}
function v40Call(fn,dflt){try{return fn()}catch(e){V40.msg=v40Ex(e);return dflt}}
function v40Txt(x,n){return typeof x==='string'?v40Clip(x,n||300):''}
// 一項數值的欄位型別對不對；不對回白話原因
function v40ItemBad(x){
  if(!x||typeof x!=='object')return '不是一筆資料';
  try{
    if(typeof x.key!=='string'||!x.key||x.key.length>300)return '沒有鍵';
    if(typeof x.value!=='number'||!isFinite(x.value))return '目前值不是數字';
    if(typeof x.default!=='number'||!isFinite(x.default))return '預設值不是數字';
    if(x.type!=='int'&&x.type!=='float')return '型別不是整數或小數';
    if(typeof x.category!=='string')return '沒有分類';
    if(typeof x.live!=='boolean')return '沒寫即不即時';
  }catch(e){return '讀不出來'}
  return ''}
// 入口的形狀：需要的功能都在、list() 回一串、每項欄位型別對。合格回 ''，不合格回白話原因
function v40Shape(d){
  if(!d||typeof d!=='object')return '入口不是遊戲約定的樣子';
  for(const k of V40_FN){let f;try{f=d[k]}catch(e){return '讀不到「'+k+'」這個功能'}if(typeof f!=='function')return '缺少「'+k+'」這個功能'}
  let L;try{L=d.list({includeNotLive:true})}catch(e){return '遊戲在列數值清單時出錯'}
  if(!Array.isArray(L))return '遊戲回的數值清單不是一串項目';
  for(let i=0;i<L.length;i++){const w=v40ItemBad(L[i]);if(w)return '數值清單第 '+(i+1)+' 項'+w}
  let C;try{C=d.commands()}catch(e){return '遊戲在列指令時出錯'}
  if(!Array.isArray(C))return '遊戲回的指令清單不是一串項目';
  return ''}
function v40Bad(why){V40.st='bad';V40.bad=why;V40.d=null}
// 之後每次讀清單也照樣驗：中途壞掉就改成「不能用」
function v40List(opt){
  if(!V40.d)return [];
  let L;try{L=V40.d.list(opt)}catch(e){v40Bad('遊戲在列數值清單時出錯');return []}
  if(!Array.isArray(L)){v40Bad('遊戲回的數值清單不是一串項目');return []}
  for(let i=0;i<L.length;i++){const w=v40ItemBad(L[i]);if(w){v40Bad('數值清單第 '+(i+1)+' 項'+w);return []}}
  return L}
function v40Api(){
  const f=document.querySelector('#v8frame iframe');if(!f)return {st:'none'};
  let d;try{d=f.contentWindow&&f.contentWindow.__idleDebug}catch(e){return {st:'none'}}
  if(!d)return {st:'none'};
  let v;try{v=d.version}catch(e){return {st:'none'}}
  if(v!==V40_VER)return {st:'old'};
  const why=v40Shape(d);return why?{st:'bad',why}:{st:'ok',d}}
// 試玩載入（或換版本、重新整理）後找入口：遊戲常在載入後才掛上，每半秒找一次，最多 15 秒
function v40Watch(){
  clearInterval(V40.poll);V40.d=null;V40.st='wait';V40.bad='';V40.err={};V40.cmdOut={};V40.msg='';V40.busy=false;
  V40.qo={};V40.qbusy={};V40.live=null;V40.liveSig='';v40Draw();   // v47 快速驗證：試玩重新載入就清掉上一局的結果
  let n=0,last=null;V40.poll=setInterval(()=>{const a=v40Api();last=a;
    if(a.st==='ok'){clearInterval(V40.poll);V40.d=a.d;V40.st='ok';v40Draw();return}
    if(++n>=30){clearInterval(V40.poll);if(last.st==='bad')v40Bad(last.why);else V40.st=last.st;v40Draw()}},500)}
function v40ErrEl(o,cls){
  const w=el('span',cls||'');if(!o)return w;
  if(typeof o==='string'){w.textContent=o;return w}
  w.appendChild(document.createTextNode(o.t));
  if(o.raw){const d=el('details','v40raw');d.appendChild(el('summary','','原始內容'));d.appendChild(el('pre','',o.raw));w.appendChild(d)}
  return w}
function v40Row(){const box=$('v8frame');return box&&box.parentElement&&box.parentElement.classList.contains('v37row')?box.parentElement:null}
function v40Ensure(){
  const row=v40Row(),ver=$('v8ver');
  if(!row||!ver){const old=document.querySelector('.v40p');if(old)old.remove();return}
  let b=ver.querySelector('.v40b');
  if(!b){b=el('button','ghost v40b');b.type='button';b.onclick=()=>v40Toggle();
    const fs=[...ver.querySelectorAll('button')].pop();if(fs&&fs.nextSibling)ver.insertBefore(b,fs.nextSibling);else ver.appendChild(b)}
  b.textContent=isMobile()?'除錯':(V40.open?'除錯面板 ◂':'除錯面板 ▸');b.classList.toggle('on',V40.open);b.setAttribute('aria-pressed',V40.open?'true':'false');
  let p=row.querySelector('.v40p');
  if(!p){p=el('aside','v40p');p.setAttribute('aria-label','除錯面板');row.appendChild(p);
    p.addEventListener('scroll',e=>{if(e.target.classList&&e.target.classList.contains('v40l'))V40.scroll=e.target.scrollTop},true)}
  row.classList.toggle('v40on',V40.open);p.hidden=!V40.open;
  const pl=row.closest('.v8play');if(pl)pl.classList.toggle('v40wide',V40.open);   // 電腦：開著時收起右邊的試玩回饋欄，讓遊戲留得夠寬
  p.classList.toggle('v40dr',isMobile());p.classList.toggle('v40op',isMobile()&&V40.drawer);
  v40Place();
  const f=document.querySelector('#v8frame iframe');
  if(f&&!f.dataset.v40){f.dataset.v40='1';f.addEventListener('load',v40Watch);v40Watch()}
  else if(!f){V40.st='off';V40.d=null}
  v40Draw()}
function v40Toggle(on){
  V40.open=on===undefined?!V40.open:on;try{localStorage.setItem('console:v40open',V40.open?'1':'0')}catch(e){}
  if(V40.open&&isMobile())V40.drawer=false;
  if(V40.open)V40.wq.d=null;   // 每次打開都重新查一次能不能寫回
  v40Ensure()}
// 手機抽屜：拉開時上緣停在遊戲畫面下緣（遊戲整塊看得到）；收合時只剩一條
function v40Place(){
  const p=document.querySelector('.v40p');if(!p)return;
  if(!isMobile()){p.style.removeProperty('top');p.style.removeProperty('bottom');return}
  // 底下有手機的分頁列／輸入列時停在它上面，不蓋住
  let bot=0;for(const n of document.querySelectorAll('.bottom,#dock15')){if(n.offsetParent||getComputedStyle(n).position==='fixed'){const r=n.getBoundingClientRect();if(r.height&&r.top<innerHeight)bot=Math.max(bot,Math.round(innerHeight-r.top))}}
  p.style.bottom=bot+'px';
  if(!V40.drawer){p.style.removeProperty('top');return}
  const box=$('v8frame');const r=box&&box.getBoundingClientRect();const vh=(typeof VV==='object'&&VV.h)||innerHeight;
  const top=Math.round(Math.min(Math.max(r?r.bottom:0,8),vh-bot-340));p.style.top=top+'px'}   // 抽屜至少留 340 高
// 拉開時把遊戲畫面捲到最上面：遊戲整塊看得到，抽屜從它下緣開始、空間夠改數值
function v40Drawer(up){
  V40.drawer=up;
  if(up){const box=$('v8frame');if(box)box.scrollIntoView({block:'start'})}
  v40Ensure()}
function v40Changed(){return v40List({changed:true})}
function v40Draw(){
  const p=document.querySelector('.v40p');if(!p||p.hidden)return;
  const L=p.querySelector('.v40l');if(L)V40.scroll=L.scrollTop;
  const act=document.activeElement,fk=act&&p.contains(act)&&act.dataset&&act.dataset.k?act.dataset.k:null;
  p.textContent='';
  if(isMobile()){const g=el('button','v40grab');g.type='button';g.setAttribute('aria-label',V40.drawer?'收合除錯面板':'拉開除錯面板');
    g.onclick=()=>v40Drawer(!V40.drawer);p.appendChild(g)}
  const ch=V40.st==='ok'?v40Changed():[];   // 這裡驗出入口壞掉時 st 會變成 bad
  if(V40.st==='ok'&&V40.adv)v40WbQuery();   // 這個試玩還沒查過能不能寫回：送出查詢（不等它）；快速驗證畫面用不到，打開「進階」才查
  const h=el('div','v40h'),t=el('div','t');t.appendChild(el('b','','除錯面板'));
  if(ch.length)t.appendChild(el('span','n','改了 '+ch.length+' 項'));
  if(isMobile()){const u=el('button','ghost v40up',V40.drawer?'收合':'往上拉');u.type='button';u.onclick=()=>v40Drawer(!V40.drawer);t.appendChild(u)}
  else{const x=el('button','ghost v40x','關');x.type='button';x.title='關掉除錯面板';x.onclick=()=>v40Toggle(false);t.appendChild(x)}
  h.appendChild(t);p.appendChild(h);
  if(isMobile()&&!V40.drawer)return;   // 收合：只有一條
  if(V40.st!=='ok'){
    const e=el('div','v40e');
    if(V40.st==='wait'){e.appendChild(el('b','','找除錯入口中…'));e.appendChild(document.createTextNode('試玩載入後最多等 15 秒'))}
    else if(V40.st==='bad'){e.appendChild(el('b','','這個試玩版的除錯入口不能用'));e.appendChild(document.createTextNode('原因：'+V40.bad+'。換到最新版本再試；試玩照常可以玩。'))}
    else{e.appendChild(el('b','','這個試玩版沒有除錯入口'));
      e.appendChild(document.createTextNode(V40.st==='old'?'這個版本的除錯入口跟中控台約定的版本對不上。換到最新版本再試；試玩照常可以玩。':'可能是舊版本，或不是開發版建置。換到最新版本再試；試玩照常可以玩。'))}
    p.appendChild(e);return}
  // v47（12-07）：預設是「快速戰鬥驗證」四區；原本的數值清單與指令收進「進階」
  if(!V40.adv)h.appendChild(el('div','note',V47_NOTE));
  else{
  if(V40.tab==='tune')h.appendChild(v40WbSum());
  h.appendChild(el('div','note','只影響這次試玩 · 重新整理就還原 · 沒有上下限'));
  const tabs=el('div','v40tabs');
  const bk=el('button','v47back','◂ 快速驗證');bk.type='button';bk.dataset.k='\u0000q7back';bk.onclick=()=>v47Adv(false);tabs.appendChild(bk);
  for(const [k,lb] of [['tune','數值'],['cmd','指令']]){const b=el('button','v40tab'+(V40.tab===k?' on':''),lb);b.type='button';b.onclick=()=>{V40.tab=k;V40.scroll=0;v40Draw()};tabs.appendChild(b)}
  h.appendChild(tabs)}
  const list=el('div','v40l'+(V40.adv?'':' v47l'));p.appendChild(list);
  if(!V40.adv)v47Draw(list);
  else if(V40.tab==='tune'){
    const q=el('input','v40q');q.type='search';q.placeholder='搜尋說明或鍵…';q.value=V40.q;q.dataset.k='\u0000q';
    q.oninput=()=>{V40.q=q.value;V40.scroll=0;v40Draw()};
    const qr=el('div','v40qr');qr.appendChild(q);
    const kb=el('button','v40kb'+(V40.keys?' on':''),V40.keys?'收起鍵名':'顯示鍵名');kb.type='button';kb.dataset.k='\u0000keys';
    kb.setAttribute('aria-pressed',V40.keys?'true':'false');kb.title=V40.keys?'只顯示中文名稱':'在中文名稱下面列出英文鍵名';kb.onclick=()=>v40Keys(!V40.keys);
    qr.appendChild(kb);h.appendChild(qr);
    v40Tune(list)}
  else v40Cmds(list);
  if(V40.st!=='ok'){v40Draw();return}
  if(V40.msg){const m=el('div','v40msg');m.appendChild(v40ErrEl(V40.msg));p.appendChild(m)}
  if(V40.adv&&V40.tab==='tune'){
    const f=el('div','v40f');
    const ra=el('button','ghost','全部還原');ra.type='button';ra.disabled=!ch.length;ra.onclick=()=>{v40Call(()=>V40.d.reset());V40.err={};V40.msg='';v40Draw()};
    f.appendChild(ra);f.appendChild(el('span','sp',isMobile()?'':'寫回時才檢查'));
    const wb=el('button','main',(isMobile()?'寫回':'寫回正式數值')+'（'+ch.length+' 項）');wb.type='button';wb.disabled=!ch.length||V40.busy;wb.onclick=v40WriteBack;
    f.appendChild(wb);p.appendChild(f)}
  const nl=p.querySelector('.v40l');if(nl)nl.scrollTop=V40.scroll;
  if(fk){const x=[...p.querySelectorAll('[data-k]')].find(n=>n.dataset.k===fk);if(x){x.focus();if(x.type==='search'){const n=x.value.length;try{x.setSelectionRange(n,n)}catch(e){}}}}
}
const V40_PAGE=100;   // 一個分類一次先列這麼多項，其餘按「再列」
function v40Fmt(v){return typeof v==='number'?String(v):String(v??'')}
function v40Tune(list){
  const items=v40List({includeNotLive:true});
  if(V40.st!=='ok')return;   // 清單中途壞掉：v40Draw 會改畫「不能用」
  if(!items.length){list.appendChild(el('div','v40e','遊戲沒有回報任何數值項目'));return}
  const q=V40.q.trim().toLowerCase();
  const hit=it=>!q||[it.key,it.名稱,it.說明,it.note].some(s=>v40Txt(s).toLowerCase().includes(q));
  const groups=new Map();for(const it of items){const c=it.category||'其他';if(!groups.has(c))groups.set(c,[]);groups.get(c).push(it)}
  let shown=0;
  for(const [cat,all] of groups){
    const rows=all.filter(hit);if(!rows.length)continue;
    const nch=all.filter(it=>it.value!==it.default).length;
    const open=q?true:(cat in V40.grp?V40.grp[cat]:nch>0);
    const g=el('div','v40g'),gh=el('button','v40gh');gh.type='button';gh.setAttribute('aria-expanded',open?'true':'false');
    gh.appendChild(document.createTextNode(open?'▾ ':'▸ '));gh.appendChild(el('b','',cat));
    gh.appendChild(el('span','c'+(nch?' ch':''),(q?rows.length+' 項符合':all.length+' 項')+(nch?' · 改了 '+nch:'')));
    gh.onclick=()=>{V40.grp[cat]=!open;v40Draw()};g.appendChild(gh);list.appendChild(g);
    if(!open)continue;
    const lim=V40.more[cat]?rows.length:V40_PAGE;
    for(const it of rows.slice(0,lim)){g.appendChild(v40Item(it));shown++}
    if(rows.length>lim){const m=el('button','ghost v40more','再列 '+(rows.length-lim)+' 項');m.type='button';m.onclick=()=>{V40.more[cat]=true;v40Draw()};g.appendChild(m)}
  }
  if(q&&!shown)list.appendChild(el('div','v40e','沒有符合「'+V40.q+'」的項目'))}
function v40Item(it){
  const changed=it.value!==it.default,off=it.live===false;
  const r=el('div','v40r'+(changed?' ch':'')+(off?' off':'')+(V40.err[it.key]?' warn':''));
  const cn=v40Cn(it),nm=cn||v40Txt(it.說明,200)||v40Txt(it.名稱,200)||it.key,note=v40Txt(it.note,200);
  const k=el('div','k');k.appendChild(document.createTextNode(nm));
  const sm=el('small');
  const bits=V40.keys||!cn?[it.key]:[];if(it.type==='int')bits.push('整數');
  const sep=()=>bits.length||sm.childNodes.length?' · ':'';
  if(bits.length){const kt=el('span',V40.keys||!cn?'kn':'');kt.textContent=bits.join(' · ');sm.appendChild(kt)}
  if(changed){sm.appendChild(document.createTextNode(sep()+'原本 '));sm.appendChild(el('s','',v40Fmt(it.default)))}
  if(off)sm.appendChild(document.createTextNode(sep()+'不即時'+(note?'：'+note:'：啟動時就算好，這一版改不動')));
  else if(note)sm.appendChild(document.createTextNode(sep()+note));
  const wb=v40WbWhy(it);if(wb)sm.appendChild(el('span','v40nw',wb.includes('寫回')?wb:'不能寫回：'+wb));
  if(V40.err[it.key])sm.appendChild(v40ErrEl(V40.err[it.key],'why'))
  if(sm.childNodes.length)k.appendChild(sm);r.appendChild(k);
  const inp=el('input');inp.type='text';inp.inputMode='decimal';inp.value=v40Fmt(it.value);inp.disabled=off;inp.dataset.k=it.key;
  inp.setAttribute('aria-label',nm);
  let sent=null;   // Enter 與 change 都會觸發：同一個值只送一次
  const commit=()=>{const raw=inp.value.trim();if(raw===v40Fmt(it.value)||raw===sent||!V40.d)return;sent=raw;
    const n=raw===''?NaN:Number(raw);
    let res,thrown=null;try{res=V40.d.set(it.key,n)}catch(e){thrown=v40Ex(e)}
    const w=thrown||v40Why(res);
    if(!w){delete V40.err[it.key];V40.msg=''}else V40.err[it.key]=w;
    v40Draw()};
  inp.addEventListener('keydown',e=>{if(e.key==='Enter'){e.preventDefault();commit()}else if(e.key==='Escape'){inp.value=v40Fmt(it.value);inp.blur()}});
  inp.addEventListener('change',commit);
  r.appendChild(inp);
  const rs=el('button','v40rs',changed?'↺':'');rs.type='button';rs.disabled=!changed;rs.title=changed?'還原這一項':'';rs.setAttribute('aria-label','還原 '+nm);
  rs.onclick=()=>{v40Call(()=>V40.d.reset(it.key));delete V40.err[it.key];v40Draw()};
  r.appendChild(rs);return r}
function v40Cmds(list){
  let all=v40Call(()=>V40.d.commands(),[]);if(!Array.isArray(all))all=[];
  const cmds=all.filter(c=>c&&typeof c==='object'&&typeof c.id==='string'&&c.id&&c.id.length<=200);
  if(!cmds.length){list.appendChild(el('div','v40e','遊戲沒有開放任何指令'));return}
  if(cmds.length<all.length)list.appendChild(el('div','v40hint','有 '+(all.length-cmds.length)+' 個指令的資料不完整，沒有列出'));
  list.appendChild(el('div','v40hint','會真的改開發版存檔（不碰正式存檔），所以只有「執行」、沒有還原'));
  const groups=new Map();for(const c of cmds){const g=v40Txt(c.group,60)||'其他';if(!groups.has(g))groups.set(g,[]);groups.get(g).push(c)}
  for(const [gname,cs] of groups){
    const ok=V40.grp['cmd:'+gname]!==false;
    const gh=el('button','v40gh');gh.type='button';gh.appendChild(document.createTextNode(ok?'▾ ':'▸ '));gh.appendChild(el('b','',gname));gh.appendChild(el('span','c',cs.length+' 個'));
    gh.onclick=()=>{V40.grp['cmd:'+gname]=!ok;v40Draw()};list.appendChild(gh);
    if(!ok)continue;
    for(const c of cs)list.appendChild(v40Cmd(c))}}
function v40Cmd(c){
  const box=el('div','v40c');box.appendChild(el('b','',v40Txt(c.名稱,100)||c.id));if(v40Txt(c.說明))box.appendChild(el('small','',v40Txt(c.說明)));
  const f=el('div','f');const get=[];
  for(const pa of (Array.isArray(c.params)?c.params:[]).filter(x=>x&&typeof x==='object'&&typeof x.key==='string'&&x.key)){
    const id='v40p_'+c.id+'_'+pa.key,lb=el('label','',v40Txt(pa.label,60)||pa.key);lb.htmlFor=id;f.appendChild(lb);let inp;
    if(pa.type==='select'){inp=el('select');for(const o of (Array.isArray(pa.options)?pa.options:[]).filter(o=>o&&typeof o==='object')){let jv;try{jv=JSON.stringify(o.value)}catch(e){continue}if(jv===undefined)continue;const op=el('option','',v40Txt(o.label,80)||v40Clip(jv,80));op.value=jv;inp.appendChild(op)}
      if(pa.default!==undefined)inp.value=JSON.stringify(pa.default);get.push(()=>[pa.key,JSON.parse(inp.value||'null')])}
    else if(pa.type==='bool'){inp=el('input');inp.type='checkbox';inp.checked=!!pa.default;get.push(()=>[pa.key,inp.checked])}
    else if(pa.type==='number'){inp=el('input');inp.type='number';inp.inputMode='decimal';for(const a of ['min','max','step'])if(typeof pa[a]==='number'&&isFinite(pa[a]))inp[a]=pa[a];
      if(typeof pa.default==='number'&&isFinite(pa.default))inp.value=pa.default;get.push(()=>inp.value===''?null:[pa.key,Number(inp.value)])}
    else{inp=el('input');inp.type='text';if(typeof pa.default==='string')inp.value=v40Clip(pa.default,500);get.push(()=>[pa.key,inp.value])}
    inp.id=id;inp.dataset.k='\u0000c'+c.id+'.'+pa.key;f.appendChild(inp)}
  const go=el('button','main','執行');go.type='button';
  go.onclick=async()=>{
    const args={};for(const g of get){const kv=g();if(kv)args[kv[0]]=kv[1]}
    const tok={};go.disabled=true;V40.cmdOut[c.id]={t:'執行中…',tok};v40OutLine(box,c.id);
    const sec=V40.runSec,d=V40.d,t0=Date.now();let pr;
    try{pr=Promise.resolve(d.run(c.id,args))}catch(e){pr=Promise.reject(e)}
    const fin=(r,w,late)=>{   // late＝逾時之後才回來的結果：照實更新，寫明晚了幾秒
      if(V40.d!==d||!V40.cmdOut[c.id]||V40.cmdOut[c.id].tok!==tok)return;   // 試玩重新載入了，或又按了一次：這個結果不算
      if(!w)w=v40Why(r);
      const t=new Date().toTimeString().slice(0,5),lt=late?'，遊戲 '+Math.round((Date.now()-t0)/1000)+' 秒後才回':'';
      V40.cmdOut[c.id]=w?{ok:false,t:'沒執行'+(late?'（'+lt.slice(1)+'）':'')+'：'+w.t,raw:w.raw,tok}:{ok:true,t:'已執行（'+t+lt+'）'+(v40Txt(r.message,200)?'：'+v40Txt(r.message,200):''),tok};
      v40Draw()};
    let r,w=null;
    try{r=await Promise.race([pr,new Promise(res=>setTimeout(()=>res({__v40timeout:tok}),sec*1000))])}catch(e){w=v40Ex(e)}
    if(!w&&r&&r.__v40timeout===tok){
      if(V40.d!==d||V40.cmdOut[c.id].tok!==tok)return;
      V40.cmdOut[c.id]={ok:null,t:'不確定有沒有執行，遊戲沒有在 '+sec+' 秒內回應（可以再按一次；之後收到結果會更新在這裡）',tok};v40Draw();
      pr.then(x=>fin(x,null,true),e=>fin(null,v40Ex(e),true));return}
    fin(r,w,false)};
  f.appendChild(go);box.appendChild(f);v40OutLine(box,c.id);return box}
function v40OutLine(box,id){let o=box.querySelector('.out');const x=V40.cmdOut[id];if(!x){if(o)o.remove();return}
  if(!o){o=el('div','out');box.appendChild(o)}o.className='out'+(x.ok===false?' no':x.ok?' ok':'');o.textContent='';o.appendChild(v40ErrEl(x.raw?{t:x.t,raw:x.raw}:x.t));
  const b=box.querySelector('button.main');if(b)b.disabled=x.t==='執行中…'}
// ---------- 寫回正式數值 ----------
async function v40Post(path,body){return v40PostRaw(path,JSON.stringify(body))}
async function v40PostRaw(path,body,ms){   // ms：最多等幾毫秒（不給就照舊一直等）
  const ac=ms&&typeof AbortController==='function'?new AbortController():null,tm=ac?setTimeout(()=>ac.abort(),ms):0;
  try{const r=await fetch('/__mods/numbers/api/'+path+'?project='+encodeURIComponent(S.p),{method:'POST',headers:{'Content-Type':'application/json'},body,signal:ac?ac.signal:undefined});
    return {code:r.status,data:await r.json().catch(()=>({error:'伺服器回的不是資料'}))}}catch(e){return {code:0,data:{error:ac&&ac.signal.aborted?'逾時':'連不到中控台'}}}
  finally{clearTimeout(tm)}}
async function v40WriteBack(){
  if(V40.busy||!V40.d)return;
  const ex=v40Call(()=>V40.d.exportOverrides(),null);
  let items=null,build='';try{items=ex&&typeof ex==='object'&&Array.isArray(ex.items)?ex.items:null;build=v40Txt(ex&&ex.build,40)}catch(e){items=null}
  if(!items){V40.msg=v40Fail(ex);V40.msg.t='遊戲回報的改動格式不對，沒有寫回';v40Draw();return}
  if(!items.length){V40.msg='沒有改過的項目';v40Draw();return}
  if(items.length>2000){V40.msg='遊戲回報的改動超過 2000 項，沒有寫回';v40Draw();return}
  V40.busy=true;V40.msg='對照正式數值表中…';v40Draw();
  let body;try{body=JSON.stringify({items,build})}catch(e){body=null}
  if(!body){V40.busy=false;V40.msg='遊戲回報的改動轉不成資料，沒有寫回';v40Draw();return}
  const m=await v40PostRaw('debug/map',body);
  V40.busy=false;
  if(m.code!==200){V40.msg='對不起來：'+(m.data.error||('錯誤 '+m.code));v40Draw();return}
  let pend=[];try{const r=await fetch('/__mods/numbers/api/export?project='+encodeURIComponent(S.p),{cache:'no-store'});const j=await r.json();pend=(Array.isArray(j.cells)?j.cells:[]).filter(c=>c&&c.state==='pending')}catch(e){}
  const mk=new Set((m.data.matched||[]).map(x=>x.table+'|'+x.row+'|'+x.col));pend=pend.filter(c=>!mk.has(c.table+'|'+c.row+'|'+c.col));
  V40.msg='';v40Draw();
  const names={};for(const it of v40List({includeNotLive:true}))names[it.key]=v40Cn(it)||v40Txt(it.說明,200)||v40Txt(it.名稱,200)||it.key;
  v40Confirm(m.data,build,pend,names)}
function v40Confirm(r,build,pend,names){
  names=names||{};const nm=k=>names[k]||k;
  const old=document.querySelector('.v40dlg');if(old)old.remove();
  const bg=el('div','v40dlg'),d=el('div','box');d.setAttribute('role','dialog');d.setAttribute('aria-label','寫回正式數值');bg.appendChild(d);
  const mt=r.matched||[],un=r.unmatched||[];
  d.appendChild(el('h3','',mt.length?'寫回 '+mt.length+' 項到正式數值':'沒有能寫回的項目'));
  d.appendChild(el('p','sub','走現有的套用流程：先存進數值表（那時才檢查），再排進套用；套用好試玩會換成新版，這次的改動也就跟著還原。'+(build?'這版試玩：'+build:'')));
  if(mt.length){const ul=el('ul','ok');for(const x of mt){const li=el('li','',nm(x.key)+'：'+v40Fmt(x.old)+' → '+v40Fmt(x.value));li.appendChild(el('small','','寫到「'+x.title+'」'+(x.row_title||'')+' '+x.label+' 的'+x.col_label));ul.appendChild(li)}d.appendChild(ul)}
  if(un.length){d.appendChild(el('h4','','對不上正式數值表、不會寫的 '+un.length+' 項'));
    const ul=el('ul','no');for(const x of un)ul.appendChild(el('li','',nm(x.key)+'：'+x.why));d.appendChild(ul)}
  if(mt.length&&pend.length){d.appendChild(el('h4','','數值頁裡存了還沒套用、會一起送出的 '+pend.length+' 格'));const ul=el('ul','ok');for(const c of pend)ul.appendChild(el('li','',v40CellName(c)+'：'+v40Fmt(c.old)+' → '+v40Fmt(c.new)));d.appendChild(ul)}
  const b=el('div','bt');
  const no=el('button','ghost',mt.length?'取消':'知道了');no.type='button';no.onclick=()=>bg.remove();b.appendChild(no);
  const shown=mt.map(x=>({table:x.table,row:x.row,col:x.col,new:x.value})).concat(pend.map(c=>({table:c.table,row:c.row,col:c.col,new:c.new})));
  if(mt.length){const yes=el('button','main','寫回 '+mt.length+' 項');yes.type='button';yes.onclick=()=>{bg.remove();v40Apply(r,shown)};b.appendChild(yes)}
  d.appendChild(b);bg.onclick=e=>{if(e.target===bg)bg.remove()};document.body.appendChild(bg);(mt.length?b.lastChild:no).focus()}
const v40CellName=c=>[c.title||c.table,c.label||c.row,c.col_label||c.col].map(x=>v40Txt(String(x??''),80)).join(' ');
const v40Sig=L=>L.map(c=>c.table+'|'+c.row+'|'+c.col+'|'+Number(c.new)).sort().join('\n');
// 存完之後伺服器算的「這次實際會送的格子」跟確認框不一樣（例如有格子在排隊、或在遊戲沒讀的表）：列出實際的清單再問一次
function v40Recheck(cells,warns){
  const old=document.querySelector('.v40dlg');if(old)old.remove();
  const bg=el('div','v40dlg'),d=el('div','box');d.setAttribute('role','dialog');d.setAttribute('aria-label','確認要送出的格子');bg.appendChild(d);
  d.appendChild(el('h3','','實際會送出的是這 '+cells.length+' 格'));
  d.appendChild(el('p','sub','跟剛才確認的清單不一樣（已經存進數值表，還沒送）。看過再送；取消的話可以到數值頁處理。'));
  const ul=el('ul','ok');for(const c of cells)ul.appendChild(el('li','',v40CellName(c)+'：'+v40Fmt(c.old)+' → '+v40Fmt(c.new)));d.appendChild(ul);
  const b=el('div','bt');const no=el('button','ghost','取消');no.type='button';no.onclick=()=>{bg.remove();V40.msg='已存進數值表、沒有送出：可到數值頁再按套用';v40Draw()};b.appendChild(no);
  const yes=el('button','main','送出 '+cells.length+' 格');yes.type='button';yes.onclick=()=>{bg.remove();v40Send(cells,warns)};b.appendChild(yes);
  d.appendChild(b);document.body.appendChild(bg);yes.focus()}
async function v40Send(cells,warns){
  V40.busy=true;V40.msg='排進套用中…';v40Draw();
  const s=await v40Post('send',{expect:cells});V40.busy=false;
  if(s.code===409&&Array.isArray(s.data.cells)){v40Recheck(s.data.cells,warns);return}
  if(s.code!==200){V40.msg='已存進數值表，但排進套用失敗：'+(s.data.error||('錯誤 '+s.code))+'。可到數值頁再按套用。';v40Draw();return}
  V40.msg=(s.data.auto?'已排進套用（'+s.data.cells+' 格）：套用好後試玩自動換成新版':'已交給主企劃套用（'+s.data.cells+' 格）')+(warns.length?'。提醒（照樣存了）：'+v40Clip(warns.join('；'),400):'');
  v40Draw();
  if(s.data.auto&&s.data.task)v40Follow(s.data.task,S.p)}
async function v40Apply(r,shown){
  V40.busy=true;V40.msg='存進數值表中…';v40Draw();
  const done=[],warns=[];
  for(const [table,edits] of Object.entries(r.tables||{})){
    const s=await v40Post('save',{table,edits});
    for(const w of (s.data&&s.data.warnings)||[])if(w&&w.why)warns.push(w.why);
    if(s.code!==200||!s.data.ok){
      const why=[].concat(s.data.stale||[],s.data.blocked||[]).map(x=>x&&x.why).filter(Boolean).join('；')||s.data.error||s.data.summary||('錯誤 '+s.code);
      V40.busy=false;V40.msg='沒寫回：表「'+table+'」存不進去（'+why+'）。'+(done.length?'前面 '+done.length+' 張表已存、還沒套用，可到數值頁看或取消。':'什麼都沒存。');v40Draw();return}
    done.push(table)}
  V40.msg='已存，核對要送的格子…';v40Draw();
  const dr=await v40Post('send',{dry:true});V40.busy=false;
  if(dr.code!==200){V40.msg='已存進數值表，但排進套用失敗：'+(dr.data.error||('錯誤 '+dr.code))+'。可到數值頁再按套用。';v40Draw();return}
  const cells=Array.isArray(dr.data.cells)?dr.data.cells:[];
  if(v40Sig(cells)!==v40Sig(shown||[])){v40Recheck(cells,warns);return}
  v40Send(cells,warns)}
// 盯著這一筆套用：換好版本（或跑完）就照 v37 同一套換成新版；失敗把原因寫在面板。最多盯 20 分鐘
async function v40Follow(task,proj){
  const t0=Date.now();
  while(Date.now()-t0<20*60000){
    await new Promise(r=>setTimeout(r,3000));
    if(S.p!==proj)return;
    let L=null;try{const r=await fetch('/__mods/numbers/api/sent?project='+encodeURIComponent(proj),{cache:'no-store'});const j=await r.json();L=j&&j.last}catch(e){continue}
    if(!L||L.task!==task)continue;
    if(L.state==='failed'||L.state==='conflict'){V40.msg='套用沒成功：'+String(L.say||L.why||L.state).split(String.fromCharCode(10))[0].slice(0,200)+'（數值頁可看完整輸出）';v40Draw();return}
    if(L.state==='done'||(L.state==='running'&&L.version)){V40.msg='已換成新版 '+(L.version||'')+'（改過的值已經是新版的預設）';v37Reload();return}
  }}
// ---------- 掛上試玩分頁 ----------
const v37Ensure40=v37Ensure;
v37Ensure=function(){v37Ensure40();v40Ensure()};
const playSync40=playSync;
playSync=function(){playSync40();const p=document.querySelector('.v40p');if(p&&!playSeen())clearInterval(V40.poll)};
addEventListener('resize',()=>{if(document.querySelector('.v40p'))v40Ensure()});
addEventListener('scroll',v40Place,{passive:true,capture:true});
addEventListener('vvsync',v40Place);
// 手機頁首捲動時會收起（v38），版面移動不一定有捲動事件：抽屜拉開時每 0.3 秒對一次位置
setInterval(()=>{if(V40.open&&V40.drawer&&isMobile())v40Place()},300);
addEventListener('keydown',e=>{if(e.key==='Escape'){const d=document.querySelector('.v40dlg');if(d)d.remove()}});
