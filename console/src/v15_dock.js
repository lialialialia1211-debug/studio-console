// ======================= v15：手機共用輸入列（本人12-03 21:45） =======================
// 手機上所有要打字的地方都改到畫面最下面同一條輸入列：位置固定、鍵盤一出來就貼在鍵盤上面、可以用說的。
// 原本散在各處的留言格變成「顯示用」（唯讀），點它只是把輸入列指到那一格，畫面不會被瀏覽器捲走。
// 對話的輸入框本來就固定在下面，這裡只幫它加一顆「說」。電腦版完全不受影響。
(function(){
  const SR15=window.SpeechRecognition||window.webkitSpeechRecognition;
  let sr15=null;
  function mic15(getField,cls){
    const b=el('button',cls,'說');b.type='button';b.title='按一下開始說，再按一下結束';b.setAttribute('aria-label','用說的輸入');
    if(!SR15){b.hidden=true;return b}
    b.onclick=()=>{
      if(sr15){sr15.stop();return}
      const field=getField();if(!field)return;
      const r=new SR15();r.lang='zh-TW';r.interimResults=true;r.continuous=true;
      const base=field.value?field.value.replace(/\s+$/,'')+' ':'';let fin='';
      r.onresult=e=>{let tmp='';for(let i=e.resultIndex;i<e.results.length;i++){const t=e.results[i][0].transcript;if(e.results[i].isFinal)fin+=t;else tmp+=t}
        field.value=base+fin+tmp;field.dispatchEvent(new Event('input',{bubbles:true}))};
      r.onerror=e=>{toast(e.error==='not-allowed'?'瀏覽器沒有允許使用麥克風':'這次沒聽到，請再按一次')};
      r.onend=()=>{sr15=null;b.classList.remove('on');b.textContent='說'};
      try{r.start();sr15=r;b.classList.add('on');b.textContent='停'}catch(e){toast('麥克風開不起來')}
    };
    return b;
  }
  if(SR15)window.v15Mic=mic15;   // 12-22：對話欄第二窗（v56）用同一顆「說」
  // 對話輸入框旁邊加「說」（手機與電腦都有）
  const cin=$('input'),csend=$('send');
  if(cin&&csend&&SR15)csend.parentNode.insertBefore(mic15(()=>cin,'mic15'),csend);

  // ---- 共用輸入列 ----
  const dock=el('div','dock15');dock.id='dock15';dock.hidden=true;
  const lab=el('div','dk-lab'),row=el('div','dk-row'),ta=el('textarea');
  ta.rows=1;ta.id='dk15ta';ta.setAttribute('aria-label','輸入');ta.setAttribute('enterkeyhint','done');
  const done=el('button','dk-done','完成');done.type='button';
  row.appendChild(ta);row.appendChild(mic15(()=>ta,'mic15'));row.appendChild(done);
  dock.appendChild(lab);dock.appendChild(row);document.body.appendChild(dock);

  let target=null,tkey='',sticky=false;const drafts=new Map();
  const SEL='textarea,input:not([type]),input[type=text],input[type=search]';
  const ours=f=>f&&f.matches&&f.matches(SEL)&&f.id!=='input'&&f.id!=='dk15ta'&&!f.closest('#dock15')&&!f.closest('.composer')&&!f.closest('.ci-bar')&&!f.disabled;   // 圈一下重畫那格在大圖裡，輸入列會被大圖蓋住，所以自己打字
  const nameOf=f=>f.getAttribute('aria-label')||f.placeholder||'留言';
  const keyOf=f=>(S&&S.p||'')+'|'+(S&&S.sel||'')+'|'+nameOf(f)+'|'+[...document.querySelectorAll(SEL)].filter(x=>nameOf(x)===nameOf(f)&&ours(x)).indexOf(f);
  const grow=()=>{ta.style.height='auto';ta.style.height=Math.min(ta.scrollHeight,132)+'px';place()};
  function place(){
    const vv=window.visualViewport,nav=document.querySelector('.bottom');
    const kbGap=typeof VV==='object'?VV.gap:(vv?Math.max(0,innerHeight-vv.height-vv.offsetTop):0);  // iOS：鍵盤蓋住的高度（12-05 改讀 base 算好的同一份）；Android 版面會自己縮，這裡是 0
    const navH=(nav&&getComputedStyle(nav).display!=='none')?nav.offsetHeight:0;
    if(typeof VV==='object'&&vv){dock.style.bottom='auto';dock.style.top=Math.max(0,VV.top+VV.h-navH-dock.offsetHeight)+'px'}  // 12-05 13:18：照可視區的位移＋高度從上面擺，不靠版面高
    else{dock.style.top='';dock.style.bottom=(kbGap+navH)+'px'}
    document.documentElement.style.setProperty('--dk15',dock.hidden?'0px':dock.offsetHeight+'px');
    document.body.classList.toggle('dk15on',!dock.hidden);
  }
  function bind(f,focus){
    if(target&&target!==f)target.classList.remove('dk-cur');
    target=f;tkey=keyOf(f);f.classList.add('dk-cur');
    lab.textContent=nameOf(f);ta.placeholder=f.placeholder||nameOf(f);
    if(drafts.has(tkey)&&!f.value){f.value=drafts.get(tkey);f.dispatchEvent(new Event('input',{bubbles:true}))}
    ta.value=f.value;dock.hidden=false;grow();
    if(focus)ta.focus({preventScroll:true});
  }
  function unbind(){document.querySelectorAll('.dk-hide').forEach(x=>x.classList.remove('dk-hide'));if(target)target.classList.remove('dk-cur');target=null;tkey='';sticky=false;dock.hidden=true;place()}
  ta.addEventListener('input',()=>{grow();if(!target)return;target.value=ta.value;drafts.set(tkey,ta.value);target.dispatchEvent(new Event('input',{bubbles:true}))});
  ta.addEventListener('keydown',e=>{
    if(e.key!=='Enter'||e.isComposing||e.keyCode===229||!target||target.tagName!=='INPUT')return;
    e.preventDefault();target.dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',code:'Enter',keyCode:13,bubbles:true}));
    target.dispatchEvent(new Event('change',{bubbles:true}));ta.value=target.value;grow();
  });
  ta.addEventListener('focus',()=>setTimeout(grow,0));
  ta.addEventListener('blur',()=>{setTimeout(grow,0);if(target)target.dispatchEvent(new Event('change',{bubbles:true}));setTimeout(()=>{if(document.activeElement!==ta&&!sticky)unbind()},150)});
  done.onclick=()=>{ta.blur()};
  // 別處（例如舊的「說」按鈕、程式）改了那一格，輸入列跟著更新
  document.addEventListener('input',e=>{if(e.target===target&&document.activeElement!==ta&&ta.value!==target.value){ta.value=target.value;grow()}},true);
  // 點到任何一個留言格：不讓它自己拿到游標（那會讓畫面跳），改成把輸入列指過去
  document.addEventListener('pointerdown',e=>{
    if(!isMobile())return;const f=e.target.closest&&e.target.closest(SEL);
    if(!ours(f))return;e.preventDefault();bind(f,true);
  },true);
  document.addEventListener('focusin',e=>{if(isMobile()&&ours(e.target)){e.target.blur();bind(e.target,true)}});

  // 待處理的項目打開時，輸入列一直在：預設指到這一項最主要的那一格
  function primary(){
    const d=$('tDetail');if(!d||!d.offsetParent)return null;
    const pick=q=>{const a=[...d.querySelectorAll(q)].filter(f=>ours(f)&&!f.closest('.mqc'));return a[a.length-1]||null};  // v24：多題卡每題各一格，不預設指到任何一題（點哪題才指哪題）
    return pick('textarea.field')||pick('.foot input')||pick('textarea.msg2')||pick('textarea.in')||pick(SEL);
  }
  let scanT=0;
  function scan(){
    scanT=0;const mob=isMobile();
    document.querySelectorAll(SEL).forEach(f=>{
      if(!ours(f))return;
      if(mob&&!f.dataset.dk15){f.dataset.dk15=f.readOnly?'ro':'1';f.readOnly=true;f.setAttribute('inputmode','none')}
      else if(!mob&&f.dataset.dk15){if(f.dataset.dk15==='1')f.readOnly=false;f.removeAttribute('inputmode');delete f.dataset.dk15}
    });
    if(!mob){if(!dock.hidden)unbind();return}
    if(target&&!target.isConnected){            // 畫面重畫了：找回同一格，把還沒送出的字放回去
      const k=tkey,again=[...document.querySelectorAll(SEL)].find(f=>ours(f)&&keyOf(f)===k);
      const had=document.activeElement===ta;target=null;
      if(again){bind(again,had)}else if(!had)unbind();
    }
    // 便利貼框開著時不預設指到待處理那張卡的留言格：不然收起鍵盤後，輸入列會悄悄換成在寫那張卡（12-22）
    const st=$('stP'),p=st&&!st.hidden?null:primary();
    document.querySelectorAll('.dk-hide').forEach(x=>{if(x!==p)x.classList.remove('dk-hide')});
    if(p){p.classList.add('dk-hide');   // 這一格已經搬到下面的輸入列，上面那個重複的收起來，把位置讓給內容
      sticky=true;if(!target||(document.activeElement!==ta&&target!==p&&!target.closest('#tDetail')))bind(p,false);else if(dock.hidden)bind(target,false)}
    else{sticky=false;if(target&&document.activeElement!==ta)unbind()}
    place();
  }
  const kick=()=>{if(!scanT)scanT=setTimeout(scan,60)};
  new MutationObserver(kick).observe(document.body,{childList:true,subtree:true,attributes:true,attributeFilter:['data-m','class','hidden']});
  addEventListener('resize',kick);
  addEventListener('vvsync',place);  // 12-05：可視區變了由 base 的 vvSync 通知（同一份數字，先算好再擺輸入列）
  kick();
})();
