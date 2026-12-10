
// ======================= v8（12-01）：外觀用的小東西（專案色點、現在跟誰講話、手機「舞台／對話」兩顆鈕） =======================
// 只讀現有資料：專案清單、對話裡主企劃的名字、任務監控讀到的 alive.json。沒有的資料就不顯示。
const V8={lead:'',colors:['#5fbf8a','#e6c65a','#e68aa8','#5cc4c0','#b7c764','#7fb4d8','#c9a3e6']};
function v8Color(p){const i=PROJECTS.indexOf(p);return (p&&p.color)||V8.colors[(i<0?0:i)%V8.colors.length]}
function v8Dots(){document.querySelectorAll('.proj[data-p]').forEach(b=>{const p=PROJECTS.find(x=>x.path===b.dataset.p);if(p)b.style.setProperty('--c',v8Color(p))})}
{const w=el('div','v8who');w.id='v8who';
 const av=el('span','av');av.id='v8av';av.setAttribute('aria-hidden','true');w.appendChild(av);
 const t=el('div','t');const nm=el('b');nm.id='v8nm';t.appendChild(nm);const st=el('span');st.id='v8st';st.hidden=true;t.appendChild(st);w.appendChild(t);
 const c=document.querySelector('.chat');c.insertBefore(w,c.firstChild);}
function v8Paint(){
  const w=$('v8who');if(!w||!PROJ)return;
  const lead=V8.lead||'主企劃',c=v8Color(PROJ);
  w.style.setProperty('--c',c);$('v8av').textContent=lead.slice(0,1);
  $('v8nm').textContent=(PROJ.name||S.p)+' '+lead;
  const st=$('v8st'),s=(typeof monSum==='function'&&MON.d[S.p])?monSum(PROJ):null;
  if(!s){st.hidden=true;return}
  st.hidden=false;st.className=s.online?'on':'off';st.textContent='';st.appendChild(el('i'));
  st.appendChild(document.createTextNode(s.online?'主企劃視窗在線':(s.aliveAgo==null?'主企劃視窗離線':'主企劃視窗離線・已 '+fmtDur(s.aliveAgo)+'沒有回應'+(s.gaveUp?'・'+GAVEUP_TXT:''))));
}
const addChat8=addChat;
addChat=function(lines){addChat8(lines);let ch=false;for(const m of lines)if(m.from==='lead'&&m.who&&m.who!==V8.lead){V8.lead=m.who;ch=true}if(ch)v8Paint()};
const switch8=switchProject;
switchProject=function(path){if(path===S.p)return;V8.lead='';switch8(path);v8Dots();v8Paint()};
const monPaint8=monPaint;
monPaint=function(){monPaint8();v8Paint()};
// 手機底部：原本五顆收起來，換成「舞台／對話」；數字徽章沿用原本的元素
{const bot=$('bottom');
 const mk=(k,t)=>{const b=el('button','v8b',t);b.type='button';b.dataset.v8=k;bot.appendChild(b);return b};
 const st=mk('stage','舞台'),ch=mk('chat','對話');
 st.appendChild($('mTodoN'));ch.appendChild($('mChatN'));
 st.onclick=()=>setMode(viewNow());ch.onclick=()=>setMode('chat');
 const paint=()=>{const m=$('app').dataset.m;ch.classList.toggle('v8on',m==='chat');st.classList.toggle('v8on',m!=='chat')};
 new MutationObserver(paint).observe($('app'),{attributes:true,attributeFilter:['data-m']});paint();}
