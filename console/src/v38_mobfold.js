// v38（12-05，本人 13:47 回報手機版面遮擋、總監派）：手機寬度的收放。說明見 v38_mobfold.css。
// 另修（第一格回報）：輸入列有焦點時直接點內容裡的按鈕，按下那一刻失焦、版面移動，點擊落空。
//   改成：手指還按著時失焦，先不重算版面（不拿掉 body.kb），等這次點擊送出後再重算。
// ---- 1. 主企劃正在：一行；超過一天只寫「狀態 N 天前，點開看」 ----
{const st0=setStatus;
  setStatus=function(st){
    st0(st);
    const box=$('status');if(!box)return;
    let at=box.querySelector('.v38at'),sum=box.querySelector('.v38sum');
    if(!at){at=el('span','v38at');box.appendChild(at)}
    if(!sum){sum=el('span','v38sum');box.appendChild(sum)}
    const a=st&&st.at?stAgo(st.at):null;
    at.textContent=st&&st.at?hm(st.at)+(a?' · '+a.txt:''):'';
    const old=!!a&&a.m>=1440;
    box.classList.toggle('v38old',old);
    sum.textContent=old?'主企劃狀態 '+a.txt+'，點開看':'';
  };
  const box=$('status');
  if(box){box.classList.add('v38fold','v38c');box.title='點一下展開或收起';
    box.addEventListener('click',()=>{if(isMobile())box.classList.toggle('v38open')});
    if(ST_LAST)setStatus(ST_LAST)}
}
// ---- 3. 往下捲收起、往上捲出現 ----
const V38={touch:0,last:new WeakMap()};
function v38Mark(){const w=$('v8who');if(w)w.classList.add('v38fold','v38c');['v9ms','v10pn'].forEach(id=>{const e=$(id);if(e)e.classList.add('v38fold','v38s')})}
v38Mark();setTimeout(v38Mark,1500);
function v38User(){V38.touch=Date.now()}
function v38Scroll(t,cls,top){   // 只理使用者自己捲的（程式把對話捲到最底不算）；位置每次都記，下一次才有比較的基準
  const was=V38.last.get(t);V38.last.set(t,top);
  if(!isMobile()||Date.now()-V38.touch>900)return;
  const d=top-(was==null?0:was);
  if(top<=2)document.body.classList.remove(cls);
  else if(d>6)document.body.classList.add(cls);
  else if(d<-6)document.body.classList.remove(cls);
}
['touchstart','touchmove','wheel','pointerdown'].forEach(ev=>document.addEventListener(ev,v38User,{capture:true,passive:true}));
document.addEventListener('scroll',e=>{
  const t=e.target;if(!t||!t.closest)return;
  if(t.id==='msgs')v38Scroll(t,'v38hc',t.scrollTop);
  else if(t.closest('.stage'))v38Scroll(t,'v38hs',t.scrollTop);
},true);
// 舞台裡的內嵌頁（數值、產圖、程式…）：同網域的才接得到它自己的捲動
document.addEventListener('load',e=>{
  const f=e.target;if(!f||f.tagName!=='IFRAME'||!f.closest||!f.closest('.stage'))return;
  try{const w=f.contentWindow,d=w.document;
    ['touchstart','touchmove','wheel','pointerdown'].forEach(ev=>d.addEventListener(ev,v38User,{capture:true,passive:true}));
    d.addEventListener('scroll',ev=>{const t=ev.target===d?d.scrollingElement:ev.target;if(t)v38Scroll(t,'v38hs',t.scrollTop)},true);
  }catch(err){}   // 別的網域：不管
},true);
// 換專案、換分頁、換模式時都先全部顯示
{const sp=switchProject;switchProject=function(p){document.body.classList.remove('v38hc','v38hs');sp(p);setTimeout(v38Mark,800)}}
{const sm=setMode;setMode=function(m){document.body.classList.remove('v38hc','v38hs');sm(m)}}
{const stb=setTab;setTab=function(t,k){document.body.classList.remove('v38hs');stb(t,k)}}
// ---- 4. 試玩更新說明：點一下展開 ----
document.addEventListener('click',e=>{const v=e.target.closest&&e.target.closest('.v8play .ver .vt');if(v&&isMobile())v.classList.toggle('v38open')});
// ---- 另修：失焦當下手指還按著，版面晚一點再重算，這次點擊不落空 ----
{const PT={down:false,pend:false,up:0};
  const flush=()=>{if(!PT.pend)return;PT.pend=false;vvSync()};
  document.addEventListener('pointerdown',()=>{PT.down=true},true);
  // 12-05 第一格正式站實測：觸控點一下時，pointerup 在 mousedown／失焦「之前」就送出，只看 down 擋不到；
  // 手指剛放開 400ms 內也當成還按著（那段時間瀏覽器才補送 mousedown、焦點移到按鈕、mouseup、click）
  document.addEventListener('pointerup',()=>{PT.down=false;PT.up=Date.now();setTimeout(flush,400)},true);   // 等 click 先送出
  document.addEventListener('pointercancel',()=>{PT.down=false;setTimeout(flush,0)},true);
  document.addEventListener('click',()=>{setTimeout(flush,0)},true);
  const vs0=vvSync;
  vvSync=function(){
    const v=window.visualViewport;
    // 只延後「焦點離開、可視區還沒變」這一種（鍵盤真的收起來時可視高會變，照常重算）
    if((PT.down||Date.now()-PT.up<400)&&VV.kb&&!vvEditable(document.activeElement)&&v&&Math.abs(v.height-VV.h)<1){PT.pend=true;return}
    vs0();
  };
}
// 共用輸入列（dock15）：按下時若它正有焦點，先留住它的高度，點擊送出後再收（見 css「另修」）
{const H={t:0};
  const release=()=>{clearTimeout(H.t);const d=$('dock15');if(!d||!d.classList.contains('v38hold'))return;d.classList.remove('v38hold');d.style.removeProperty('--v38h');dispatchEvent(new Event('vvsync'))};
  document.addEventListener('pointerdown',e=>{
    const d=$('dock15'),ta=$('dk15ta');if(!isMobile()||!d||!ta||document.activeElement!==ta||d.contains(e.target))return;
    d.style.setProperty('--v38h',ta.offsetHeight+'px');d.classList.add('v38hold');clearTimeout(H.t);H.t=setTimeout(release,1500);
  },true);
  document.addEventListener('click',()=>{clearTimeout(H.t);H.t=setTimeout(release,350)},true);
  document.addEventListener('pointercancel',()=>{clearTimeout(H.t);H.t=setTimeout(release,50)},true);
}
