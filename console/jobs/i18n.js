/* 中英雙語（12-10 OSS，程式格二）。中文模式什麼都不做（畫面與原本逐像素一樣）；英文模式把畫面上的中文照 i18n_en.json 換成英文。
   字典鍵＝原本的中文（去頭尾空白；連續數字換成 {#}），值＝英文（{#} 依序填回原本的數字）。
   語言：localStorage console_lang（zh／en）；沒選過跟瀏覽器語言，非中文一律英文。換語言呼叫 I18N.set('en'|'zh')，頁面會重新載入。
   用法：每一頁 <head> 最前面放 <script src="/__jobs/i18n.js"></script>（同步載入，避免先閃中文）。 */
(function () {
  'use strict';
  var KEY = 'console_lang';
  function pick() {
    try { var v = localStorage.getItem(KEY); if (v === 'zh' || v === 'en') return v; } catch (e) {}
    var l = ((navigator.languages && navigator.languages[0]) || navigator.language || '').toLowerCase();
    return l.indexOf('zh') === 0 ? 'zh' : 'en';
  }
  var lang = pick();
  var I = window.I18N = {
    lang: lang,
    set: function (l) {
      l = l === 'en' ? 'en' : 'zh';
      try { localStorage.setItem(KEY, l); } catch (e) {}
      // 也寫進設定檔，黑底視窗（install／start）跟著走；寫不進去不擋換語言
      try { var x = new XMLHttpRequest(); x.open('POST', '/__jobs/lang', false); x.setRequestHeader('Content-Type', 'application/json'); x.send(JSON.stringify({lang: l})); } catch (e) {}
      location.reload();
    },
    t: function (s) { return s; },
    miss: {}   // 英文模式下碰到、字典沒有的中文（掃描腳本讀這裡）
  };
  if (lang !== 'en') return;

  var CJK = /[㐀-鿿豈-﫿　-〿！-～]/;
  var D = {}, P = [];
  try {
    var x = new XMLHttpRequest();
    x.open('GET', '/__jobs/i18n_en.json', false); x.send(null);
    if (x.status === 200) {
      var j = JSON.parse(x.responseText);
      D = j.exact || {};
      for (var k in (j.patterns || {})) {   // "已加到首頁：{0}（…）" → 正規式；{0}{1}… 可以是任何字
        var re = k.replace(/[.*+?^$()|[\]\\]/g, '\\$&').replace(/\{(\d+)\}/g, '(.+?)');
        P.push([new RegExp('^' + re + '$'), j.patterns[k]]);
      }
    }
  } catch (e) {}

  var FR = null, fk = [];
  for (var q in D) if (CJK.test(q) && q.indexOf('{#}') < 0 && D[q]) fk.push(q);
  fk.sort(function (a, b) { return b.length - a.length; });
  if (fk.length) FR = new RegExp(fk.map(function (k) { return k.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'); }).join('|'), 'g');
  function tr(s) {
    if (!s || !CJK.test(s)) return s;
    var m = s.match(/^(\s*)([\s\S]*?)(\s*)$/), core = m[2];
    if (D[core] != null) return m[1] + D[core] + m[3];
    var nums = [], norm = core.replace(/\d+(?:[.,]\d+)*/g, function (n) { nums.push(n); return '{#}'; });
    if (nums.length && D[norm] != null) { var i = 0; return m[1] + D[norm].replace(/\{#\}/g, function () { return nums[i++]; }) + m[3]; }
    for (var p = 0; p < P.length; p++) {
      var g = core.match(P[p][0]);
      if (g) return m[1] + P[p][1].replace(/\{(\d+)\}/g, function (_, n) { return part(g[+n + 1]); }) + m[3];
    }
    if (FR) {   // 程式把幾段字接起來的句子（例如「還有」＋數字＋「張沒表態」）：逐段換，全部換得掉才用，否則整句保留中文
      var z = core.replace(FR, function (k) { return ' ' + D[k] + ' '; }).replace(/\s{2,}/g, ' ').replace(/\s+([,.:;)!?])/g, '$1').replace(/\(\s+/g, '(').trim();
      if (!CJK.test(z)) return m[1] + z + m[3];
    }
    I.miss[norm] = (I.miss[norm] || 0) + 1;
    return s;
  }
  function part(x) {   // 樣板裡填回的值：整段翻不到、又是「甲、乙」這種清單，就逐項翻、用英文逗號接
    var y = tr(x);
    return y === x && x.indexOf('、') >= 0 ? x.split('、').map(tr).join(', ') : y;
  }
  I.t = tr;

  var ATTRS = ['placeholder', 'title', 'aria-label', 'alt'];
  function skip(n) {   // 使用者自己打的內容不翻
    if (!n) return false;   // 已經拿掉的節點（沒有上層）
    for (var e = n.nodeType === 1 ? n : n.parentNode; e && e.nodeType === 1; e = e.parentNode) {
      var t = e.tagName;
      if (t === 'TEXTAREA' || t === 'SCRIPT' || t === 'STYLE' || e.isContentEditable || e.hasAttribute('data-i18n-skip')) return true;
    }
    return false;
  }
  function doText(n) { if (!skip(n)) { var v = n.nodeValue, w = tr(v); if (w !== v) n.nodeValue = w; } }
  function doEl(e) {   // 輸入框自己的 placeholder／title 要翻（使用者打的值不動），所以從外層開始看要不要略過
    if (e.isContentEditable || skip(e.parentNode)) return;
    for (var a = 0; a < ATTRS.length; a++) { var v = e.getAttribute(ATTRS[a]); if (v && CJK.test(v)) { var w = tr(v); if (w !== v) e.setAttribute(ATTRS[a], w); } }
    if (e.tagName === 'INPUT' && /^(button|submit|reset)$/i.test(e.type) && CJK.test(e.value)) e.value = tr(e.value);
    else if (e.tagName === 'INPUT' && /^(text|search|)$/i.test(e.getAttribute('type') || '') && CJK.test(e.getAttribute('value') || '') && e.value === e.getAttribute('value')) {
      var dv = tr(e.getAttribute('value')); e.setAttribute('value', dv); e.value = dv;   // 頁面預先填的值（例如工作名稱「試跑」）；使用者改過的不動
    }
  }
  function walk(root) {
    if (root.nodeType === 3) return doText(root);
    if (root.nodeType !== 1) return;
    doEl(root);
    var it = document.createTreeWalker(root, 5 /* ELEMENT|TEXT */, null), n;
    while ((n = it.nextNode())) n.nodeType === 3 ? doText(n) : doEl(n);
  }
  var busy = false;
  var mo = new MutationObserver(function (ms) {
    if (busy) return; busy = true;
    try {
      for (var i = 0; i < ms.length; i++) {
        var r = ms[i];
        try {   // 一筆出錯不要擋掉同一批後面的
        if (r.type === 'childList') for (var k = 0; k < r.addedNodes.length; k++) walk(r.addedNodes[k]);
        else if (r.type === 'characterData') doText(r.target);
        else if (r.type === 'attributes') doEl(r.target);
        } catch (e) {}
      }
    } finally { mo.takeRecords(); busy = false; }
  });
  mo.observe(document.documentElement, { childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: ATTRS.concat(['value']) });
  document.documentElement.setAttribute('lang', 'en');
  function doTitle() { var v = document.title; if (CJK.test(v)) { var w = tr(v); if (w !== v) document.title = w; } }   // 沒翻到不要寫回同一個字，否則自己觸發自己
  document.addEventListener('DOMContentLoaded', function () { walk(document.body); doTitle(); });
  new MutationObserver(doTitle)
    .observe(document.querySelector('title') || document.head || document.documentElement, { childList: true, subtree: true, characterData: true });
  ['alert', 'confirm', 'prompt'].forEach(function (f) {
    var o = window[f]; if (!o) return;
    window[f] = function (msg, d) { return o.call(window, typeof msg === 'string' ? tr(msg) : msg, d); };
  });
})();
