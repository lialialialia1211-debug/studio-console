// Console watch watchdog (本人 12-02: remount watches automatically when the system kills them).
//
// Every 60 s, for each pane in herdr roles.json that has "consoleProject", read
//   <remote>\<consoleProject>\控制台\data\alive.json   (console_watch.py rewrites it every 30 s)
// If it is older than STALE_MIN minutes AND that pane's Claude session is alive, tell the pane to remount
// its watch. The telling is done the same way as herdr\monitor\monitor.js: a throwaway headless Haiku
// session that calls SendMessage once. Watching itself costs no tokens; one small Haiku call per alert.
// A pane is re-alerted at most every REPEAT_MIN minutes while it stays stale, at most REMIND_MAX times in a row
// (12-05 總監：有一格被提醒 48 次、每次花它一輪)；之後不再提醒，改在那個專案的 alive.json 加 watchdog 欄，
// 頁面據此標「監看沒掛，已提醒三次」。監看恢復時 console_watch 會整份重寫 alive.json（欄位跟著消失），這裡的計數也歸零。
//
// Usage: node console_watchdog.js [--once] [--dry-run]
const fs = require('fs');
const os = require('os');
const path = require('path');
const { spawn, execFileSync } = require('child_process');

const HOME = os.homedir();
// 12-07 路徑搬遷：網站根目錄＝設定檔（CONSOLE_CONFIG 或 console_config.json）的 paths.site_root，~ 換成家目錄；
// 寫了 {參照} 的交給 console_config.py 展開。沒有設定檔、讀不懂或沒寫這欄＝原本的位置（跟 console_config.py 一樣，行為不變）。
const OLD_REMOTE = path.join(HOME, 'Downloads', '遠端下載');
// 12-07 總監（程式格二重測：寫錯時把每格都當 999 分鐘沒訊號亂發提醒）：寫了 site_root 就交給 console_config.py 用
// 跟其他程式同一條規則檢查（存在的資料夾、本機絕對路徑、不是磁碟根、跟金鑰資料夾不重疊）；不能用或問不到就停下、不發任何提醒。
const SITE = siteRoot();
const REMOTE = SITE.root;
function siteRoot() {
  const c = readConfig(process.env.CONSOLE_CONFIG || path.join(__dirname, 'console_config.json'));
  const v = c && c.paths && c.paths.site_root;
  // 沒寫（鍵不存在或 null）＝原本的位置（行為不變）；12-07 總監：空字串 "" 算寫了，交給下面的檢查停下
  if (v === undefined || v === null) return { root: OLD_REMOTE, problem: null };
  try {
    const out = execFileSync((c.paths && c.paths.python_exe) || 'python', ['-X', 'utf8', 'console_config.py', '--site-root-json'],
      { cwd: __dirname, encoding: 'utf8', windowsHide: true, timeout: 15000 });
    const r = JSON.parse(out.trim().split(/\r?\n/).pop());
    if (r && typeof r.root === 'string' && r.root && !r.problem) return { root: r.root, problem: null };
    return { root: null, problem: (r && r.problem) || '檢查沒有回答' };
  } catch (e) {
    return { root: null, problem: '問不到 console_config.py 的檢查結果（' + String(e && e.message || e).slice(0, 200) + '）' };
  }
}
const RESTORE = path.join(HOME, 'Tools', 'herdr', 'restore');
const LOG = path.join(__dirname, 'console_watchdog.log');
const STATE = path.join(__dirname, 'console_watchdog.state.json');
// 12-05 總監：「因記憶體被停、等本人說才重掛」每格一筆寫在這裡（含時間），重啟看門程式也記得；那格監看恢復訊號時才清掉。
// 手動補記：node console_watchdog.js --memstop <格子>（例 w1:p1），時間取那格監看最後一次訊號。
const MEMSTOP = path.join(__dirname, 'console_watchdog.memstop.json');
// 12-06：讀設定檔遇到換檔那一瞬間（拒絕存取、讀到半份）重試最多約 1 秒；檔案真的不在就回 null（＝沒有設定檔）
function readConfig(file, tries = 10, waitMs = 100) {
  for (let i = 0; i < tries; i++) {
    try { return JSON.parse(fs.readFileSync(file, 'utf8').replace(/^\uFEFF/, '')); } catch (e) {
      if (e && e.code === 'ENOENT' && i >= 2) return null;   // 換檔是原子的：連三次都不在就是真的沒有
      if (i < tries - 1) Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, waitMs);
    }
  }
  return null;
}
// 12-04 C4：本人的稱呼讀 console_config.json 的 owner.name，沒有就叫「本人」
const OWNER = (() => { const c = readConfig(path.join(__dirname, 'console_config.json')); return (c && c.owner && c.owner.name) || '本人'; })();
// 12-05 C8：格子後端是橋樑（pane_backend.kind = bridge）時不用 Herdr／roster：整個交給 pane_backend.py watchdog
// （一樣看 alive.json，通知改用中控台鑰匙送一行字進那一格）。herdr 模式（這台）下面照舊。
// 12-06：被 require（測試）時不做這段、也不開始看，只匯出 consoleRecallCovers。
if (require.main === module) {
  const cc = readConfig(process.env.CONSOLE_CONFIG || path.join(__dirname, 'console_config.json')) || {};   // 沒有設定檔＝herdr
  if (cc && cc.pane_backend && cc.pane_backend.kind === 'bridge') {
    const py = (cc.paths && cc.paths.python_exe) || 'python';
    const r = require('child_process').spawnSync(py, [path.join(__dirname, 'pane_backend.py'), 'watchdog', ...process.argv.slice(2)], { stdio: 'inherit', windowsHide: true });
    process.exit(r.status == null ? 1 : r.status);
  }
}
const RECALL_PROJECT = '總監';
const RECALL_SEEN_MAX = 3 * 60000;
// 12-06：讓位只認事實（總監裁決；recall.json 是 console_deliver.py 寫的）——3 分鐘內中控台親眼看到監看活著（alive_seen_at），
// 或 3 分鐘內中控台的叫回真的送達（sent_ok_at）。其他一律回 false，由看門程式自己叫：沒有檔、8001 沒起來、
// 查不到那格、那格關著、那格一直忙沒送、送達失敗或不確定，都不會有新的事實。
function consoleRecallCovers(rc, now) {
  if (!rc || typeof rc !== 'object') return false;
  const fresh = (v) => { const t = Date.parse(v); return Number.isFinite(t) && now - t < RECALL_SEEN_MAX && now - t > -60000; };
  return fresh(rc.alive_seen_at) || fresh(rc.sent_ok_at);
}
const STALE_MIN = 3;
const REPEAT_MIN = 15;
const REMIND_MAX = 3;
const LOW_MEM_GB = 14; // below this much free memory the harness is probably reaping background shells: tell, don't ask to remount
const once = process.argv.includes('--once');
const dry = process.argv.includes('--dry-run');

const readJson = (f, d) => { try { return JSON.parse(fs.readFileSync(f, 'utf8')); } catch { return d; } };
const log = (m) => {
  const line = `${new Date().toLocaleString('sv-SE')} ${m}`;
  console.log(line);
  try { fs.appendFileSync(LOG, line + '\n', 'utf8'); } catch { /* ignore */ }
};
if (require.main === module && SITE.problem) {
  log('網站根目錄 paths.site_root 不能用，看門程式停下、不發任何提醒：' + SITE.problem);
  process.exit(2);
}

// Free memory swings by 15+ GB when the image generator loads a model, so one good reading means nothing:
// treat memory as "low" unless every reading in the last MEM_WINDOW ticks was above the line.
const MEM_WINDOW = 6;
const memSeen = [];
function memLow() {
  const lowest = Math.min(...memSeen, os.freemem() / 1073741824);
  return lowest < LOW_MEM_GB;
}

function roster() {
  try {
    return JSON.parse(execFileSync(process.execPath, [path.join(RESTORE, 'roster.js'), '--json'], { encoding: 'utf8', windowsHide: true, timeout: 15000 }));
  } catch (e) { log(`roster failed: ${e.message.split('\n')[0]}`); return []; }
}

// 12-05 總監：紀錄原本只留輸出前 120 字，被無頭 claude 開頭的設定警告吃掉、看不到 sent；改記最後那行（結果）與送達與否、送給誰。
function resultOf(out) {
  const lines = String(out || '').split(/\r?\n/).map((x) => x.trim()).filter(Boolean);
  const last = lines.length ? lines[lines.length - 1] : '';
  return { delivered: /^sent\b/i.test(last), last: last.slice(0, 200) };
}
function logResult(name, pane, project, nth, code, out) {
  const r = resultOf(out);
  log(`notify ${pane} (${project}) ${nth} to=${name} code=${code} delivered=${r.delivered ? 'yes' : 'no'} result=${JSON.stringify(r.last)}`);
}
// 提醒到第 REMIND_MAX 次（或之前每一次）把計數寫進那個專案的 alive.json，頁面讀得到；alive.json 從沒寫過就不動它。
function markAlive(project, info) {
  const f = path.join(REMOTE, project, '控制台', 'data', 'alive.json');
  const cur = readJson(f, null);
  if (!cur || !cur.at) return;
  cur.watchdog = info;
  try { fs.writeFileSync(f, JSON.stringify(cur), 'utf8'); } catch (e) { log(`alive mark failed ${project}: ${e.message}`); }
}

function notify(name, pane, project, min, low, n) {
  const freeGb = os.freemem() / 1073741824;
  const lowText = `[中控台看門程式] ${pane} 的中控台監看已經 ${min} 分鐘沒有訊號（專案頁：${project}）。電腦可用記憶體現在 ${freeGb.toFixed(1)} GB、最近幾分鐘曾經不到 ${LOW_MEM_GB} GB，多半是系統因記憶體不足停掉的：等 ${OWNER} 說才重掛（系統規定這種情況要 ${OWNER} 本人說才重開）。請看一下這段時間 ${OWNER} 有沒有留言沒處理，並把「監看停了、原因是記憶體」回報給總監（總監格則直接告訴 ${OWNER}）。這則只通知一次，之後不會再催。這是程式自動通知。`;
  const normalText = `[中控台看門程式] ${pane} 的中控台監看已經 ${min} 分鐘沒有訊號（專案頁：${project}），可能是背景程式停了；${memLow() ? '電腦記憶體偏低，多半是系統停掉的（總監的監看照本人 12-06 的話不用等本人說）' : '這段時間電腦記憶體正常，不像是記憶體不足'}。建議重掛 python ${path.join(__dirname, 'console_watch.py')} ${project}（總監格是 Director\\watch_once.py），也建議看一下這段時間 ${OWNER} 有沒有留言沒處理。若這格是你自己決定先不掛，不用理這則。這是第 ${n} 次提醒，沒恢復的話每 ${REPEAT_MIN} 分鐘再提一次、最多 ${REMIND_MAX} 次，之後不再提醒，改在首頁標「監看沒掛，已提醒三次」。這是程式自動通知，不用回覆。`;
  const text = low ? lowText : normalText;
  const nth = low ? 'mem-once' : `${n}/${REMIND_MAX}`;
  if (dry) { log(`dry notify ${name} (${pane}, ${project}, ${min} min, ${nth})`); return; }
  const prompt = `Use the SendMessage tool exactly once: to="${name}", message=${JSON.stringify(text)}. Then output only: sent`;
  const env = { ...process.env, HERDR_RESTORE_SKIP: '1' };
  delete env.HERDR_PANE_ID;
  delete env.CLAUDE_CONFIG_DIR;
  const child = spawn(path.join(HOME, '.local', 'bin', 'claude.exe'), ['-p', prompt, '--model', 'haiku', '--allowedTools', 'SendMessage'], {
    cwd: os.tmpdir(), env, windowsHide: true, stdio: ['ignore', 'pipe', 'pipe'],
  });
  let out = '';
  child.stdout.on('data', (d) => { out += d; });
  child.stderr.on('data', (d) => { out += d; });
  child.on('close', (code) => logResult(name, pane, project, nth, code, out));
}

// 12-07 總監（本人 00:22 要馬上得知 PR／工單意見）：協作偵測 console_collab.py 常駐，這裡顧著——
// 心跳 collab_alive.json 超過 3 分鐘沒更新（或沒有）就再起一份（它自己有單一份鎖，多起一份會自己結束）。
// home_config.json 沒有任何專案設 external 就不起。環境變數 CONSOLE_COLLAB=0 關掉。
const COLLAB_ALIVE = path.join(__dirname, 'collab_alive.json');
const COLLAB_STALE_MS = 3 * 60000;
function collabWanted() {
  if (process.env.CONSOLE_COLLAB === '0') return false;
  const h = readConfig(path.join(__dirname, 'home_config.json'), 3, 100);
  return !!(h && Array.isArray(h.projects) && h.projects.some((p) => p && p.external && typeof p.external === 'object'));
}
function collabStale(alive, now) {
  const t = alive && typeof alive.ts === 'number' ? alive.ts * 1000 : 0;
  return { stale: !t || now - t >= COLLAB_STALE_MS, age: t ? Math.round((now - t) / 1000) : null };
}
function ensureCollab() {
  if (!collabWanted()) return;
  const { stale, age } = collabStale(readJson(COLLAB_ALIVE, null), Date.now());
  if (!stale) return;
  if (dry) { log(`dry collab start (heartbeat ${age == null ? 'none' : age + 's old'})`); return; }
  const cfg = readConfig(process.env.CONSOLE_CONFIG || path.join(__dirname, 'console_config.json')) || {};
  const py = (cfg.paths && cfg.paths.python_exe) || 'python';
  try {
    const ch = spawn(py, ['-X', 'utf8', path.join(__dirname, 'console_collab.py'), '--loop'],
      { cwd: __dirname, detached: true, windowsHide: true, stdio: 'ignore' });
    ch.on('error', (e) => log(`collab start failed: ${e.message}`));
    ch.unref();
    log(`collab start pid=${ch.pid} (heartbeat ${age == null ? 'none' : age + 's old'})`);
  } catch (e) { log(`collab start failed: ${e.message}`); }
}

function tick() {
  try { ensureCollab(); } catch (e) { log(`collab check failed: ${e.message}`); }
  memSeen.push(os.freemem() / 1073741824);
  if (memSeen.length > MEM_WINDOW) memSeen.shift();
  // just started (e.g. after a reboot): not enough readings to judge memory yet, so say nothing this round
  if (memSeen.length < MEM_WINDOW) return;
  const roles = readJson(path.join(RESTORE, 'roles.json'), {});
  const state = readJson(STATE, {});
  const memstop = readJson(MEMSTOP, {});
  let memDirty = false;
  const rows = roster();
  const now = Date.now();
  for (const [pane, r] of Object.entries(roles)) {
    if (!r || !r.consoleProject) continue;
    const alive = readJson(path.join(REMOTE, r.consoleProject, '控制台', 'data', 'alive.json'), null);
    const at = alive && alive.at ? Date.parse(alive.at) : 0;
    const min = Math.floor((now - at) / 60000);
    if (at && min < STALE_MIN) {
      if (state[pane]) { log(`ok again ${pane} (${r.consoleProject})`); delete state[pane]; }
      if (memstop[pane]) { log(`memstop cleared ${pane} (${r.consoleProject})`); delete memstop[pane]; memDirty = true; }
      continue;
    }
    // 12-06 總監的監看不掉：中控台（console_deliver.py 的 recall_step）在顧總監、而且叫得回來時，這裡讓位，免得同一件事送兩次。
    // 中控台叫不回來（身分過期、那格關著）或沒在顧（8001 沒起來、投遞關著）時，這裡自己接手叫，不會兩邊都不叫。
    if (r.consoleProject === RECALL_PROJECT && consoleRecallCovers(readJson(path.join(REMOTE, r.consoleProject, '控制台', 'data', 'recall.json'), null), now)) {
      if (memstop[pane]) { log(`memstop cleared ${pane} (${r.consoleProject}): console recall is on`); delete memstop[pane]; memDirty = true; }
      continue;
    }
    const row = rows.find((x) => x.pane === pane);
    if (!row || !row.name || row.status === 'not running') {
      if (!state[pane] || !state[pane].down) log(`stale ${pane} (${r.consoleProject}) but its session is not running; nothing to notify`);
      state[pane] = { ...(state[pane] || {}), down: true };
      continue;
    }
    const st = state[pane] || {};
    const last = st.notifiedAt || 0, count = st.count || 0;
    // 12-05 總監：記憶體不足被停的那次只通知一次（「等本人說才重掛」），之後不催、記憶體回來也不改口叫重掛；
    // 記在 MEMSTOP（重啟也讀得回來），等那一格的監看自己恢復（上面清掉）才重新算。
    if (memstop[pane]) continue;
    if (count >= REMIND_MAX) continue;   // 已提醒滿三次：不再提醒，等監看恢復（上面歸零）
    if (now - last < REPEAT_MIN * 60000) continue;
    // 12-06 本人：「其他都可以掉監看，但總監不行」——總監不走「記憶體停、等本人說」那條，照一般提醒請它重掛
    const lowNow = r.consoleProject === RECALL_PROJECT ? false : memLow();
    const n = lowNow ? count : count + 1;
    notify(row.name, pane, r.consoleProject, at ? min : 999, lowNow, n);
    state[pane] = { notifiedAt: now, count: n };
    if (!lowNow) {
      markAlive(r.consoleProject, { pane, reminded: n, max: REMIND_MAX, last_at: new Date(now).toISOString(), gave_up: n >= REMIND_MAX });
      if (n >= REMIND_MAX) log(`gave up ${pane} (${r.consoleProject}) after ${n} reminders; home page shows 監看沒掛，已提醒三次`);
    }
    if (lowNow) {
      memstop[pane] = { project: r.consoleProject, since: at ? new Date(at).toISOString() : null, noted_at: new Date(now).toISOString(),
        free_gb: Math.round(Math.min(...memSeen) * 10) / 10, by: '看門程式' };
      memDirty = true;
    }
  }
  if (!dry) {
    try { fs.writeFileSync(STATE, JSON.stringify(state, null, 2), 'utf8'); } catch { /* ignore */ }
    if (memDirty) { try { fs.writeFileSync(MEMSTOP, JSON.stringify(memstop, null, 2), 'utf8'); } catch (e) { log(`memstop write failed: ${e.message}`); } }
  }
}

// 手動補記：這格的監看是因記憶體被停的、等本人說才重掛（看門程式自己沒看到記憶體不足時用）
if (require.main !== module) {
  module.exports = { consoleRecallCovers, readConfig, collabStale, COLLAB_STALE_MS };
} else if (process.argv.includes('--memstop')) {
  const pane = process.argv[process.argv.indexOf('--memstop') + 1];
  const roles = readJson(path.join(RESTORE, 'roles.json'), {});
  if (!pane || !roles[pane] || !roles[pane].consoleProject) { console.error(`找不到格子 ${pane}（要是 roles.json 裡有 consoleProject 的格子）`); process.exit(2); }
  const project = roles[pane].consoleProject;
  const alive = readJson(path.join(REMOTE, project, '控制台', 'data', 'alive.json'), null);
  const memstop = readJson(MEMSTOP, {});
  memstop[pane] = { project, since: alive && alive.at ? new Date(Date.parse(alive.at)).toISOString() : null, noted_at: new Date().toISOString(), free_gb: null, by: '手動補記' };
  fs.writeFileSync(MEMSTOP, JSON.stringify(memstop, null, 2), 'utf8');
  log(`memstop marked by hand ${pane} (${project}) since ${memstop[pane].since}`);
  process.exit(0);
} else {
  log(`watchdog start${once ? ' (once)' : ''}${dry ? ' (dry run)' : ''}`);
  tick();
  if (!once) setInterval(tick, 60000);
}
