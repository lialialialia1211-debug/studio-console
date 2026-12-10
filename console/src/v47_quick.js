// ======================= v47（12-07，本人 01:55 通過示意卡 i20261207_015520_298、_700 選「照這個做」；總監派）：快速戰鬥驗證 =======================
// 快速戰鬥驗證面板（12-07）；指令以除錯面板介面約定「快速戰鬥驗證」一節為準。
// 除錯面板預設畫面改成四區（角色、裝備、屬性直接設定、怪物與場景）＋戰鬥即時列；原本的數值清單與指令收進「進階」（功能不刪）。
// 只呼叫既有入口 __idleDebug：run(id,args)、liveStats()、options(kind)（後兩個遊戲端可能還沒有，先檢查是不是函式）。
// 不寫伺服器、不寫檔：按鈕全部作用在 iframe 裡正在玩的那一局。遊戲回來的一切照 v40 的規矩當不可信輸入。
V40.adv=false;V40.qo={};V40.qv={};V40.qbusy={};V40.live=null;V40.liveSig='';
const V47_NOTE='只在這一局有效，全部還原回到你開始試之前';
const V47_STATS=[['atk','攻擊',''],['def','防禦',''],['hp','生命',''],['critRate','暴擊率','%'],['critDmg','暴擊傷害','%'],['atkSpeed','攻擊速度',' 次/秒']];
const V47_RAR=[['normal','普通'],['magic','魔法'],['rare','稀有'],['legendary','傳奇'],['set','套裝'],['epic','史詩']];
const V47_IDS=['account.newCharacter','account.switchCharacter','core.setLevel','skills.giveAllPoints','skills.maxPage','skills.autoSlot','gear.giveBatch','gear.giveUnique','gear.giveSet','gear.enhanceWorn',
  'hero.statOverride','hero.godMode','hero.oneHit','debug.restore','battle.spawn','battle.killAll','battle.fullHeal','core.jumpStage','endgame.enter','endgame.mapTier','endgame.rift','endgame.pinnacle','economy.giveAll'];
function v47Num(x){return typeof x==='number'&&isFinite(x)}
function v47Fmt(x,u){if(!v47Num(x))return '—';const s=Number.isInteger(x)||Math.abs(x)>=100?Math.round(x).toLocaleString('en-US'):String(Math.round(x*100)/100);return s+(u||'')}
// commands() 列出的指令（只拿 id 與參數；沒列出的按鈕灰掉）
function v47Cmds(){let all=v40Call(()=>V40.d.commands(),[]);const m=new Map();
  if(Array.isArray(all))for(const c of all){let id;try{id=c&&typeof c==='object'?c.id:null}catch(e){id=null}if(typeof id==='string'&&id&&id.length<=200)m.set(id,c)}return m}
// options(kind) → [{id,名稱}]；遊戲還沒有 options 回 null（下拉灰掉並寫原因）
function v47Opts(kind){const d=V40.d;let f;try{f=d&&d.options}catch(e){f=null}if(typeof f!=='function')return null;
  let L;try{L=d.options(kind)}catch(e){return []}if(!Array.isArray(L))return [];
  const out=[];for(const o of L.slice(0,1000)){let id,nm;try{id=o.id;nm=o.名稱}catch(e){continue}
    if(typeof id!=='string'&&!v47Num(id))continue;id=String(id).slice(0,200);out.push({id,名稱:v40Txt(nm,80)||id})}return out}
// commands() 參數裡的下拉選項（例：開新角色的職業）
function v47ParamOpts(C,id,key){let ps=null;try{const c=C.get(id);ps=c&&c.params}catch(e){ps=null}if(!Array.isArray(ps))return [];
  let p=null;for(const x of ps){try{if(x&&typeof x==='object'&&x.key===key){p=x;break}}catch(e){}}
  let os=null;try{os=p&&p.options}catch(e){os=null}if(!Array.isArray(os))return [];
  const out=[];for(const o of os.slice(0,50)){let v,l;try{v=o.value;l=o.label}catch(e){continue}if(typeof v!=='string'&&!v47Num(v))continue;out.push({id:String(v).slice(0,200),名稱:v40Txt(l,60)||String(v)})}return out}
// ---------- 戰鬥即時（liveStats，每秒一次） ----------
function v47LiveRead(){const d=V40.d;let f;try{f=d&&d.liveStats}catch(e){f=null}if(typeof f!=='function')return null;
  let s;try{s=d.liveStats()}catch(e){return {err:'遊戲在算即時數字時出錯'}}
  if(v40Thenable(s)||!s||typeof s!=='object')return {err:'遊戲回的即時數字格式不對'};
  const g=k=>{try{return v47Num(s[k])?s[k]:null}catch(e){return null}};
  const o={dps:g('dps'),mobs:g('mobs'),kills10s:g('kills10s'),dmgTakenPerSec:g('dmgTakenPerSec'),where:'',ov:{},god:false,one:false,hero:{}};
  try{o.where=v40Txt(s.where,80)}catch(e){}
  try{const ov=s.overrides;if(ov&&typeof ov==='object'){o.god=ov.godMode===true;o.one=ov.oneHit===true;const st=ov.stats;if(st&&typeof st==='object')for(const [k] of V47_STATS)if(v47Num(st[k]))o.ov[k]=st[k]}}catch(e){}
  try{const h=s.hero;if(h&&typeof h==='object')for(const [k] of V47_STATS)if(v47Num(h[k]))o.hero[k]=h[k]}catch(e){}   // 六項目前值（含覆蓋；遊戲還沒啟動是 null）
  return o}
function v47LiveSig(o){return o?JSON.stringify([o.ov,o.god,o.one,!!o.err]):''}   // 這些變了才整個重畫；數字只改字
function v47LiveText(box,o){box.textContent='';
  if(!o){box.appendChild(document.createTextNode('戰鬥即時：這個試玩版還沒有即時數字（遊戲端加上 liveStats 後就會出現）'));return}
  if(o.err){box.appendChild(document.createTextNode('戰鬥即時：'+o.err));return}
  box.appendChild(el('span','t','戰鬥即時'));
  for(const [l,v] of [['每秒傷害',o.dps],['場上怪',o.mobs],['最近 10 秒擊殺',o.kills10s],['受到傷害／秒',o.dmgTakenPerSec]]){
    const s=el('span','');s.appendChild(document.createTextNode(l+' '));s.appendChild(el('b','',v47Fmt(v)));box.appendChild(s)}
  if(o.where)box.appendChild(el('small','',o.where))}
function v47CurText(k){const o=V40.live,u=(V47_STATS.find(x=>x[0]===k)||[])[2]||'';if(!o||o.err)return '—';
  if(k in o.ov)return '現在 '+v47Fmt(k in o.hero?o.hero[k]:o.ov[k],u)+'（已設）';
  return k in o.hero?'現在 '+v47Fmt(o.hero[k],u):'—'}
setInterval(()=>{if(!V40.open||V40.adv||V40.st!=='ok'||!V40.d)return;const p=document.querySelector('.v40p');if(!p||p.hidden)return;
  const o=v47LiveRead(),sig=v47LiveSig(o);V40.live=o;
  if(sig!==V40.liveSig){V40.liveSig=sig;if(p.querySelector('.v47l'))v40Draw();return}
  const b=p.querySelector('.v47live');if(b)v47LiveText(b,o);
  for(const n of p.querySelectorAll('.v47cur')){n.textContent=v47CurText(n.dataset.s);n.classList.toggle('ov',!!(o&&o.ov&&n.dataset.s in o.ov))}},1000);
// ---------- 執行（同 v40 指令：10 秒沒回寫「不確定」，晚到的結果照實更新） ----------
async function v47Run(slot,id,args,label){
  if(V40.qbusy[slot]||!V40.d)return;const d=V40.d,tok={},t0=Date.now(),sec=V40.runSec;
  V40.qbusy[slot]=tok;V40.qo[slot]={t:label+'：執行中…',tok};v40Draw();
  let pr;try{pr=Promise.resolve(d.run(id,args))}catch(e){pr=Promise.reject(e)}
  const fin=(r,w,late)=>{if(V40.d!==d||!V40.qo[slot]||V40.qo[slot].tok!==tok)return;   // 試玩重新載入了，或這一區又按了別的：這個結果不算
    if(!w)w=v40Why(r);const lt=late?'（遊戲 '+Math.round((Date.now()-t0)/1000)+' 秒後才回）':'';let msg='';if(!w){try{msg=v40Txt(r.message,200)}catch(e){}}
    V40.qo[slot]=w?{ok:false,t:label+'：沒執行'+lt+'，'+w.t,raw:w.raw,tok}:{ok:true,t:label+'：'+(msg||'已執行')+lt,tok};
    if(V40.qbusy[slot]===tok)delete V40.qbusy[slot];V40.live=v47LiveRead();V40.liveSig=v47LiveSig(V40.live);v40Draw()};
  let r,w=null;
  try{r=await Promise.race([pr,new Promise(res=>setTimeout(()=>res({__v47to:tok}),sec*1000))])}catch(e){w=v40Ex(e)}
  if(!w&&r&&r.__v47to===tok){if(V40.d!==d||!V40.qo[slot]||V40.qo[slot].tok!==tok)return;delete V40.qbusy[slot];
    V40.qo[slot]={ok:null,t:label+'：不確定有沒有執行，遊戲沒有在 '+sec+' 秒內回應（之後收到結果會更新在這裡）',tok};v40Draw();
    pr.then(x=>fin(x,null,true),e=>fin(null,v40Ex(e),true));return}
  fin(r,w,false)}
function v47Need(slot,t){V40.qo[slot]={ok:false,t};v40Draw();return null}
// ---------- 小元件 ----------
function v47Row(label,...kids){const r=el('div','v47row');if(label!=null)r.appendChild(el('span','l',label));for(const k of kids)if(k)r.appendChild(k);return r}
function v47Btn(C,txt,cls,id,slot,args,label){const b=el('button','v47c'+(cls?' '+cls:''),txt);b.type='button';b.dataset.cmd=id;
  const has=C.has(id);b.disabled=!has||!!V40.qbusy[slot];if(!has)b.title='這個試玩版還沒有這個指令（'+id+'）';
  b.onclick=()=>{const a=typeof args==='function'?args():args;if(a!==null)v47Run(slot,id,a||{},label||txt)};return b}
function v47Val(k,def){return k in V40.qv?V40.qv[k]:String(def)}
function v47In(k,def,min,max,ph){const i=el('input','v47n');i.type='number';i.inputMode='numeric';if(min!=null)i.min=min;if(max!=null)i.max=max;if(ph)i.placeholder=ph;
  i.value=v47Val(k,def);i.dataset.k='\u0000q7'+k;i.setAttribute('aria-label',ph||k);i.oninput=()=>{V40.qv[k]=i.value};
  i.addEventListener('keydown',e=>{if(e.key==='Enter'){e.preventDefault();const g=i.parentElement&&i.parentElement.querySelector('button:not(:disabled)');if(g)g.click()}});return i}
function v47Int(slot,k,def,min,max,lab){const raw=String(v47Val(k,def)).trim(),n=Number(raw);
  if(raw===''||!Number.isInteger(n)||n<min||n>max)return v47Need(slot,lab+'要填 '+min+'～'+max+' 的整數');return n}
function v47Sel(k,opts,lab){const s=el('select','v47s');s.dataset.k='\u0000q7'+k;s.setAttribute('aria-label',lab);
  const one=(v,t)=>{const o=el('option','',t);o.value=v;s.appendChild(o)};
  if(!opts){one('','（這個試玩版還沒有清單）');s.disabled=true;return s}
  if(!opts.length){one('','（沒有可選的）');s.disabled=true;return s}
  for(const x of opts)one(x.id,x.名稱);
  if(opts.some(x=>x.id===V40.qv[k]))s.value=V40.qv[k];else V40.qv[k]=s.value;
  s.onchange=()=>{V40.qv[k]=s.value};return s}
function v47Pick(slot,k,t){const v=V40.qv[k];return typeof v==='string'&&v?v:v47Need(slot,t)}
function v47Chips(k,opts,def){const f=document.createDocumentFragment(),cur=k in V40.qv?V40.qv[k]:def;
  for(const [v,l] of opts){const b=el('button','v47c'+(cur===v?' on':''),l);b.type='button';b.setAttribute('aria-pressed',cur===v?'true':'false');b.dataset.k='\u0000q7'+k+'='+v;
    b.onclick=()=>{V40.qv[k]=v;v40Draw()};f.appendChild(b)}return f}
function v47Box(list,title,slot){const b=el('section','v47box');b.dataset.slot=slot;b.appendChild(el('h3','',title));list.appendChild(b);return b}
function v47Out(box,slot){const x=V40.qo[slot];if(!x)return;const o=el('div','v47out'+(x.ok===false?' no':x.ok?' ok':''));o.setAttribute('role','status');
  o.appendChild(v40ErrEl(x.raw?{t:x.t,raw:x.raw}:x.t));box.appendChild(o)}
// ---------- 四區 ----------
function v47Draw(list){
  const C=v47Cmds(),o=V40.live=v47LiveRead();V40.liveSig=v47LiveSig(o);
  if(!V47_IDS.some(id=>C.has(id)))list.appendChild(el('div','v47tip','這個試玩版還沒有快速驗證的指令，按鈕先灰掉；遊戲端合進來、換到新版本後就能按。原本的數值與指令在最下面「進階」。'));
  // ① 角色
  let b=v47Box(list,'① 角色','char');
  const cls=v47ParamOpts(C,'account.newCharacter','classId'),cl=cls.length?cls:[{id:'class_a',名稱:'職業 A'},{id:'class_b',名稱:'職業 B'}];
  b.appendChild(v47Row('職業',v47Chips('cls',cl.map(x=>[x.id,x.名稱]),cl[0].id),
    v47Btn(C,'開新角色','','account.newCharacter','char',()=>({classId:v47Val('cls',cl[0].id)}),'開新角色')));
  b.appendChild(v47Row('換角色',v47Sel('char',v47Opts('character'),'選角色'),v47Btn(C,'換過去','','account.switchCharacter','char',()=>{const v=v47Pick('char','char','先選一個角色');return v&&{id:v}},'換角色')));
  b.appendChild(v47Row('等級',v47In('lv',40,1,99,'等級'),v47Btn(C,'設定','go','core.setLevel','char',()=>{const n=v47Int('char','lv',40,1,99,'等級');return n==null?null:{level:n}},'設定等級'),v47Btn(C,'技能點全給','','skills.giveAllPoints','char',{},'技能點全給')));
  b.appendChild(v47Row('技能',v47Sel('page',v47Opts('skillPage'),'技能頁'),
    v47Btn(C,'這頁全部點滿','','skills.maxPage','char',()=>{const v=v47Pick('char','page','先選技能頁');return v&&{page:v}},'這頁全部點滿'),
    v47Btn(C,'出戰欄自動排滿','','skills.autoSlot','char',{},'出戰欄自動排滿')));
  v47Out(b,'char');
  // ② 裝備
  b=v47Box(list,'② 裝備','gear');
  b.appendChild(v47Row('稀有度',v47Chips('rar',V47_RAR,'legendary')));
  const eq=()=>v47Val('eq','0')==='1';
  b.appendChild(v47Row('件數',v47In('gn',6,1,50,'件數'),v47Chips('eq',[['1','全身穿上'],['0','放背包']],'0'),
    v47Btn(C,'給','go','gear.giveBatch','gear',()=>{const n=v47Int('gear','gn',6,1,50,'件數');return n==null?null:{rarity:v47Val('rar','legendary'),n,equip:eq()}},'給一批裝備')));
  b.appendChild(v47Row('指定',v47Sel('uq',v47Opts('unique'),'選一件傳奇、套裝或史詩'),v47Btn(C,'給這件','','gear.giveUnique','gear',()=>{const v=v47Pick('gear','uq','先選一件');return v&&{pick:v}},'給指定裝備')));
  b.appendChild(v47Row('',v47Sel('set',v47Opts('set'),'選一套套裝'),v47Btn(C,'給整套','','gear.giveSet','gear',()=>{const v=v47Pick('gear','set','先選一套套裝');return v&&{setId:v,equip:eq()}},'給整套套裝')));
  b.appendChild(v47Row('強化',el('span','v47t','身上全部 +'),v47In('enh',15,0,25,'強化等級'),
    v47Btn(C,'給','go','gear.enhanceWorn','gear',()=>{const n=v47Int('gear','enh',15,0,25,'強化等級');return n==null?null:{to:n}},'身上全部強化')));
  v47Out(b,'gear');
  // ③ 屬性直接設定
  b=v47Box(list,'③ 屬性直接設定','stat');
  for(const [k,lab,u] of V47_STATS){const r=el('div','v47st');r.appendChild(el('span','',lab));   // 單位寫在「現在 50%」與輸入框的提示裡
    const cur=el('span','v47cur'+(o&&o.ov&&k in o.ov?' ov':''),v47CurText(k));cur.dataset.s=k;r.appendChild(cur);
    const i=v47In('st_'+k,'',0,null,u.trim()==='%'?'—%':'—');i.inputMode='decimal';i.step='any';i.setAttribute('aria-label',lab);r.appendChild(i);
    r.appendChild(v47Btn(C,'套','','hero.statOverride','stat',()=>{const raw=String(v47Val('st_'+k,'')).trim();if(raw==='')return {stat:k,value:null};
      const n=Number(raw);return v47Num(n)&&n>=0?{stat:k,value:n}:v47Need('stat',lab+'要填 0 以上的數字（留空再按「套」＝拿掉這一項）')},'設定'+lab));
    b.appendChild(r)}
  const god=!!(o&&o.god),one=!!(o&&o.one);
  const tg=(txt,id,on)=>{const x=v47Btn(C,txt+(on?'：開':''),on?'on':'',id,'stat',{on:!on},(on?'關掉':'打開')+txt);x.setAttribute('aria-pressed',on?'true':'false');return x};
  b.appendChild(v47Row(null,tg('無敵','hero.godMode',god),tg('一擊必殺','hero.oneHit',one),
    // 全部還原（12-07 主企劃定）：遊戲在第一次執行快速指令前自己拍快照，debug.restore 回到那份存檔，並清掉屬性覆蓋、無敵、一擊必殺、開發加點
    v47Btn(C,'全部還原','','debug.restore','stat',()=>{for(const [k] of V47_STATS)delete V40.qv['st_'+k];return {}},'全部還原（回到開始試之前）')));
  b.appendChild(el('div','v47hint','留空再按「套」＝拿掉那一項；「全部還原」把這一局整個回到你開始試之前'));
  v47Out(b,'stat');
  // ④ 怪物與場景
  b=v47Box(list,'④ 怪物與場景','scene');
  const sp=(txt,kind)=>v47Btn(C,txt,'','battle.spawn','scene',()=>{const n=v47Int('scene','sn',30,1,50,'隻數');return n==null?null:{n,kind}},txt);
  b.appendChild(v47Row('生怪',v47In('sn',30,1,50,'隻數'),sp('隻小怪','mob'),sp('叫菁英','elite'),sp('叫首領','boss')));
  b.appendChild(v47Row('清場',v47Btn(C,'全部殺掉','','battle.killAll','scene',{},'全部殺掉'),v47Btn(C,'回滿血','','battle.fullHeal','scene',{},'回滿血')));
  const go=(k,kind,lab,id,txt,mk)=>v47Row(lab,v47Sel(k,v47Opts(kind),lab),v47Btn(C,txt,'',id,'scene',()=>{const v=v47Pick('scene',k,'先選'+lab);return v&&mk(v)},lab+'：'+txt));
  b.appendChild(go('stage','stage','主線關','core.jumpStage','去',v=>({stage:v})));
  b.appendChild(go('tier','mapTier','地圖階','endgame.mapTier','去',v=>({tier:Number(v)})));
  b.appendChild(v47Row('終局區',v47Sel('rg',v47Opts('region'),'終局區'),el('span','v47t','第'),v47In('rgs',1,1,6,'關'),el('span','v47t','關'),
    v47Btn(C,'去','','endgame.enter','scene',()=>{const v=v47Pick('scene','rg','先選終局區');if(!v)return null;const n=v47Int('scene','rgs',1,1,6,'終局關');return n==null?null:{region:v,stage:n}},'終局區：去')));
  b.appendChild(go('rift','rift','裂口深度','endgame.rift','挑戰',v=>({depth:Number(v)})));
  b.appendChild(go('pin','pinnacle','頂級首領','endgame.pinnacle','召喚',v=>({boss:v})));
  b.appendChild(v47Row('通貨',el('span','v47t','每種給'),v47In('cur',500,1,999999,'每種給幾個'),
    v47Btn(C,'給','go','economy.giveAll','scene',()=>{const n=v47Int('scene','cur',500,1,999999,'通貨數量');return n==null?null:{each:n}},'每種通貨給')));
  v47Out(b,'scene');
  // 戰鬥即時（捲動時黏在面板底部）＋進階
  const lv=el('div','v47live');lv.setAttribute('aria-live','off');v47LiveText(lv,o);list.appendChild(lv);
  const a=el('button','v47adv','▸ 進階：全部數值與指令（原本的清單，要查特定機制時才打開）');a.type='button';a.dataset.k='\u0000q7adv';
  a.onclick=()=>v47Adv(true);list.appendChild(a)}
function v47Adv(on){V40.adv=on;V40.scroll=0;if(on)V40.tab='tune';v40Draw()}
