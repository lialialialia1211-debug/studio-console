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
//        node console_watchdog.js --site-hold <分鐘>   要動網站前先叫它別自己重開
//        node console_watchdog.js --boot-check [--only <格子>] [--problems-only] [--dry-run]
//          開機恢復檢查（12-22 總監）：Herdr 的啟動檔叫各格接回之後跑一次；沒開回的自動再試一次，結果寫一行進總監的對話。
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

// 12-22 總監：電腦剛重開時，監看停掉的原因已經知道（跟著重開停的），不用等滿六次記憶體讀數才提醒。
// 條件：監看最後一次訊號在這次開機之前、開機不到 30 分鐘。回這次開機的時間（毫秒），不是這種情況回 0。
const REBOOT_WINDOW_MS = 30 * 60000;
function rebootStale(aliveAt, now, uptimeSec) {
  const boot = now - uptimeSec * 1000;
  return aliveAt && aliveAt < boot && now - boot < REBOOT_WINDOW_MS ? boot : 0;
}

function notify(name, pane, project, min, low, n, bootAt = 0) {
  const freeGb = os.freemem() / 1073741824;
  const lowText = `[中控台看門程式] ${pane} 的中控台監看已經 ${min} 分鐘沒有訊號（專案頁：${project}）。電腦可用記憶體現在 ${freeGb.toFixed(1)} GB、最近幾分鐘曾經不到 ${LOW_MEM_GB} GB，多半是系統因記憶體不足停掉的：等 ${OWNER} 說才重掛（系統規定這種情況要 ${OWNER} 本人說才重開）。請看一下這段時間 ${OWNER} 有沒有留言沒處理，並把「監看停了、原因是記憶體」回報給總監（總監格則直接告訴 ${OWNER}）。這則只通知一次，之後不會再催。這是程式自動通知。`;
  const normalText = `[中控台看門程式] ${pane} 的中控台監看已經 ${min} 分鐘沒有訊號（專案頁：${project}），可能是背景程式停了；${memLow() ? '電腦記憶體偏低，多半是系統停掉的（總監的監看照本人 12-06 的話不用等本人說）' : '這段時間電腦記憶體正常，不像是記憶體不足'}。建議重掛 python ${path.join(__dirname, 'console_watch.py')} ${project}（總監格是 Director\\watch_once.py），也建議看一下這段時間 ${OWNER} 有沒有留言沒處理。若這格是你自己決定先不掛，不用理這則。這是第 ${n} 次提醒，沒恢復的話每 ${REPEAT_MIN} 分鐘再提一次、最多 ${REMIND_MAX} 次，之後不再提醒，改在首頁標「監看沒掛，已提醒三次」。這是程式自動通知，不用回覆。`;
  const hhmm = (t) => new Date(t).toLocaleTimeString('sv-SE').slice(0, 5);
  const bootText = `[中控台看門程式] 電腦在 ${hhmm(bootAt)} 重開過，${pane} 的中控台監看跟著停了（專案頁：${project}）。請現在重掛 python ${path.join(__dirname, 'console_watch.py')} ${project}（總監格是 Director\\watch_once.py），並看一下這段時間 ${OWNER} 有沒有留言沒處理。若這格是你自己決定先不掛，不用理這則。這是第 ${n} 次提醒，最多 ${REMIND_MAX} 次。這是程式自動通知，不用回覆。`;
  const text = low ? lowText : bootAt ? bootText : normalText;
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

// 12-30：收進封存的專案（自己那一筆或父專案有 archived）本來就沒人在聽，不提醒
function archivedPages(list) {
  const rows = (Array.isArray(list) ? list : []).filter((p) => p && typeof p.path === 'string');
  const up = new Set(rows.filter((p) => p.archived).map((p) => p.path));
  return new Set(rows.filter((p) => p.archived || up.has(p.parent)).map((p) => p.path));
}

function tick() {
  try { ensureCollab(); } catch (e) { log(`collab check failed: ${e.message}`); }
  memSeen.push(os.freemem() / 1073741824);
  if (memSeen.length > MEM_WINDOW) memSeen.shift();
  // just started (e.g. after a reboot): not enough readings to judge memory yet, so say nothing this round
  // 12-22：例外是「電腦剛重開」造成的（rebootStale），那種馬上提醒
  const warming = memSeen.length < MEM_WINDOW;
  const roles = readJson(path.join(RESTORE, 'roles.json'), {});
  const state = readJson(STATE, {});
  const memstop = readJson(MEMSTOP, {});
  let memDirty = false;
  const rows = roster();
  const now = Date.now();
  // 12-22 一格一格搬：搬到橋樑的格由 pane_backend.py watchdog 看，這裡不催（同一段對話，roster 會說 Herdr 舊格號也開著）
  const pb = (readConfig(process.env.CONSOLE_CONFIG || path.join(__dirname, 'console_config.json')) || {}).pane_backend || {};
  const moved = pb.moved && typeof pb.moved === 'object' ? pb.moved : {};
  const off = archivedPages(readConfig(path.join(REMOTE, '控制台', 'projects.json')));
  for (const [pane, r] of Object.entries(roles)) {
    if (!r || !r.consoleProject || moved[pane]) continue;
    if (off.has(r.consoleProject)) { delete state[pane]; continue; }
    const alive = readJson(path.join(REMOTE, r.consoleProject, '控制台', 'data', 'alive.json'), null);
    const at = alive && alive.at ? Date.parse(alive.at) : 0;
    const min = Math.floor((now - at) / 60000);
    if (at && min < STALE_MIN) {
      if (state[pane]) { log(`ok again ${pane} (${r.consoleProject})`); delete state[pane]; }
      if (memstop[pane]) { log(`memstop cleared ${pane} (${r.consoleProject})`); delete memstop[pane]; memDirty = true; }
      continue;
    }
    const bootAt = rebootStale(at, now, os.uptime());
    // 讀數還不夠時只處理重開造成的；這時可用記憶體已經偏低就照舊等讀滿（總監的監看不等）
    if (warming && (!bootAt || (r.consoleProject !== RECALL_PROJECT && memLow()))) continue;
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
    // 重開前累積的提醒次數不算數：不然重開前已提醒滿三次的格，重開後就再也不會被提醒
    const st = bootAt && ((state[pane] || {}).notifiedAt || 0) < bootAt ? {} : state[pane] || {};
    const last = st.notifiedAt || 0, count = st.count || 0;
    // 12-05 總監：記憶體不足被停的那次只通知一次（「等本人說才重掛」），之後不催、記憶體回來也不改口叫重掛；
    // 記在 MEMSTOP（重啟也讀得回來），等那一格的監看自己恢復（上面清掉）才重新算。
    if (memstop[pane]) continue;
    if (count >= REMIND_MAX) continue;   // 已提醒滿三次：不再提醒，等監看恢復（上面歸零）
    if (now - last < REPEAT_MIN * 60000) continue;
    // 12-06 本人：「其他都可以掉監看，但總監不行」——總監不走「記憶體停、等本人說」那條，照一般提醒請它重掛
    const lowNow = r.consoleProject === RECALL_PROJECT ? false : memLow();
    const n = lowNow ? count : count + 1;
    notify(row.name, pane, r.consoleProject, at ? min : 999, lowNow, n, bootAt);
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

// ---------------- 網站掛了自己重開（12-24，本人 00:07 通過） ----------------
// 每分鐘問一次 127.0.0.1:8001，有回任何東西就算活著。連兩次沒回：
//   ・網站程式不在 → 用平常那支啟動檔開起來（藏著開，輸出寫 console_site.log）。
//   ・網站程式還在、只是不回 → 滿五次（約五分鐘）才停掉那一支再開；正在開機中的也等。
// 一小時最多開三次，再不行就不試了，只記下來。重開過會寫一行進總監的對話。
// 有人要動網站時先暫停：node console_watchdog.js --site-hold 10（分鐘，最多 120；0＝取消，也是把關掉的打開；已經關更久的不會被蓋短）。環境變數 CONSOLE_SITE_GUARD=0 關掉。
// 開起來時記下自己是哪一版（這個檔的 sha256 前 12 碼），site_guard_trial.py 靠它確認換好了才停網站
const VERSION = require('crypto').createHash('sha256').update(fs.readFileSync(__filename)).digest('hex').slice(0, 12);
const SITE_PORT = /^\d{2,5}$/.test(process.env.CONSOLE_SITE_PORT || '') ? process.env.CONSOLE_SITE_PORT : '8001';   // 換埠只給臨時埠的演練用
const SITE_URL = `http://127.0.0.1:${SITE_PORT}/`;
const SITE_START = path.join(__dirname, '..', 'start_files_web_v3.ps1');   // 沒有這支啟動檔的電腦不顧
const SITE_HOLD = path.join(__dirname, 'console_watchdog.site_hold.json');
const SITE_OUT = path.join(__dirname, 'console_site.log');
const SITE_DEAD = 2, SITE_HUNG = 5, SITE_MAX = 3, SITE_WINDOW = 3600000;

// 外面給的：probe() 活著嗎、procs() 回 {server:[pid], starter:[pid]}（問不到回 null）、kill(pids)、start()、say(字)、note(字)、hold() 暫停到幾點、now()
async function siteStep(s, d) {
  const now = d.now();
  if (d.hold() > now) { s.fails = 0; return 'hold'; }
  if (await d.probe()) {
    if (s.restarted) { d.note('site ok again'); d.say(`網站在 ${s.restarted} 停掉，已經自己重開好了。`); }
    s.fails = 0; s.restarted = null; s.gaveUp = false;
    return 'ok';
  }
  s.fails = (s.fails || 0) + 1;
  s.starts = (s.starts || []).filter((t) => now - t < SITE_WINDOW);
  if (s.fails < SITE_DEAD) return 'wait';
  const p = d.procs();
  if (!p) { d.note('site down but process list unavailable; not starting blindly'); return 'unknown'; }
  if ((p.server.length || p.starter.length) && s.fails < SITE_HUNG) return p.server.length ? 'hung' : 'starting';
  if (s.starts.length >= SITE_MAX) {
    if (!s.gaveUp) { d.note(`site down; already started ${SITE_MAX} times within an hour, giving up`); d.say(`網站一小時內重開 ${SITE_MAX} 次都沒好，不再自己試，要有人去看。`); }
    s.gaveUp = true;
    return 'gaveup';
  }
  if (await d.probe()) { s.fails = 0; return 'ok'; }   // 動手前再問一次：剛好有人開好了就不多開
  const old = [...p.starter, ...p.server];
  if (old.length) { d.note(`site not answering for ${s.fails} checks; stopping pid ${old.join(',')}`); d.kill(old); }
  d.note(`site start (${s.starts.length + 1}/${SITE_MAX} this hour)`);
  d.start();
  s.starts.push(now);
  s.fails = 0;
  s.restarted = s.restarted || new Date(now).toLocaleTimeString('sv-SE').slice(0, 5);
  return 'started';
}

function siteProbe(url = SITE_URL, ms = 10000) {
  return new Promise((done) => {
    const q = require('http').get(url, { timeout: ms, agent: false }, (r) => { r.destroy(); done(true); });
    q.on('timeout', () => q.destroy(new Error('timeout')));
    q.on('error', () => done(false));
  });
}

// 只認平常那支啟動檔、和開在 8001 的網站程式；測試站開在別的埠，不會碰到
function siteProcs(rows, port = SITE_PORT, start = SITE_START) {
  const has = (r, re) => re.test(String(r.CommandLine || ''));
  return {
    server: rows.filter((r) => /^pythonw?\.exe$/i.test(r.Name) && has(r, /files_web_server\.py/i) && has(r, new RegExp(`--port[ =]+${port}\\b`))).map((r) => r.ProcessId),
    starter: rows.filter((r) => /^(powershell|pwsh)\.exe$/i.test(r.Name) && /-File\s/i.test(String(r.CommandLine || '')) && String(r.CommandLine).toLowerCase().includes(path.resolve(start).toLowerCase())).map((r) => r.ProcessId),
  };
}

// 藏著視窗開。12-24 04:10 正式試過：直接用 detached 開 PowerShell，它沒有主控台會馬上安靜結束（代碼 0、什麼都不印），網站沒起來；
// 所以多轉一手 Start-Process，這樣看門程式自己結束時網站也不會跟著停。輸出每次重寫，錯誤另外一份 .err。
function siteStart(script, out, note) {
  const q = (v) => String(v).replace(/['\u2018-\u201b]/g, '$&$&');
  const cmd = `$ErrorActionPreference='Stop'; Start-Process powershell.exe -WindowStyle Hidden -WorkingDirectory '${q(path.dirname(script))}' -ArgumentList '-NoProfile -ExecutionPolicy Bypass -File "${q(script)}"' -RedirectStandardOutput '${q(out)}' -RedirectStandardError '${q(out)}.err'`;
  const ch = spawn('powershell.exe', ['-NoProfile', '-Command', cmd], { windowsHide: true, stdio: 'ignore' });   // 不接管道：網站會一直拿著，這邊就等不到結束
  ch.on('error', (e) => note(`site start failed: ${e.message}`));
  ch.on('exit', (code) => note(code ? `site start failed: code ${code}` : 'site start launched'));
}

const siteState = {};
let siteBusy = false;
async function siteTick() {
  if (siteBusy || process.env.CONSOLE_SITE_GUARD === '0' || !fs.existsSync(SITE_START)) return;
  siteBusy = true;
  try {
    const r = await siteStep(siteState, {
      now: () => Date.now(), note: log, probe: () => siteProbe(),
      hold: () => { const h = readJson(SITE_HOLD, null); return h && Number.isFinite(Date.parse(h.until)) ? Date.parse(h.until) : 0; },
      procs: () => {
        try {
          const out = execFileSync('powershell.exe', ['-NoProfile', '-Command',
            "[Console]::OutputEncoding=[Text.Encoding]::UTF8; ConvertTo-Json -Compress @(Get-CimInstance Win32_Process -Filter \"Name='python.exe' or Name='pythonw.exe' or Name='powershell.exe' or Name='pwsh.exe'\" | Select-Object ProcessId,Name,CommandLine)"],
          { encoding: 'utf8', windowsHide: true, timeout: 40000, maxBuffer: 16777216 });
          return siteProcs(JSON.parse(out));
        } catch (e) { return null; }
      },
      kill: (pids) => { for (const pid of pids) { if (dry) { log(`dry site stop ${pid}`); continue; } try { process.kill(pid); } catch { /* 已經不在 */ } } },
      start: () => {
        if (dry) { log('dry site start'); return; }
        siteStart(SITE_START, SITE_OUT, log);
      },
      say: (x) => { if (!dry) bootSay(`${new Date().toLocaleTimeString('sv-SE').slice(0, 5)} ${x}`, '網站看門'); },
    });
    if (r !== 'ok') log(`site check: ${r}`);
  } catch (e) { log(`site check failed: ${e.message}`); } finally { siteBusy = false; }
}

// ---------------- 開機恢復檢查（12-22 總監） ----------------
// 12-20 兩次重開，有一格都沒開回，只有紀錄檔知道。原因：開工掛鉤記的是「當下的資料夾」，那一格後來切進子資料夾，
// 而 claude --resume 只在對話開始的那個資料夾找得到對話。所以再試一次時改用對話檔所在的那一層資料夾，不是同一行指令重跑。
const HERDR = path.join(process.env.LOCALAPPDATA || '', 'Programs', 'Herdr', 'bin', 'herdr.exe');
const READY = ['idle', 'working', 'done'];
const slug = (p) => String(p).replace(/[^A-Za-z0-9]/g, '-');

// 對話檔放在 <帳號資料夾>\\projects\\<資料夾名轉的代號>\\<對話編號>.jsonl：從記錄的資料夾一路往上，找有這段對話的那一層（最近寫過的優先）。
function startDir(cwd, sessionId, projectsDir) {
  let best = null, dir = cwd;
  for (;;) {
    try {
      const t = fs.statSync(path.join(projectsDir, slug(dir), `${sessionId}.jsonl`)).mtimeMs;
      if (!best || t > best.t) best = { dir, t };
    } catch { /* 這一層沒有 */ }
    const up = path.dirname(dir);
    if (up === dir) return best ? best.dir : cwd;
    dir = up;
  }
}

const EFFORTS = ['low', 'medium', 'high', 'xhigh', 'max'];   // roles.json 的 effort（12-22：重開後強度掉回預設）；沒寫或寫錯就不帶，照樣接回，跟 restore.js 一樣
// 接回指令。PowerShell 把彎的單引號（U+2018～201B）也當單引號，要一起跳脫；編號、模型名、資料夾不合格式就不組指令，回 null。
function resumeCommand(cwd, sessionId, role) {
  const q = (v) => String(v).replace(/['\u2018-\u201b]/g, '$&$&');
  if (!/^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i.test(sessionId) || (role.model && !/^[A-Za-z0-9][\w.\[\]-]*$/.test(role.model))
    || [cwd, role.configDir || ''].some((d) => /[\x00-\x1f\x7f-\x9f\u2028\u2029]/.test(d))) return null;
  const env = role.configDir ? `$env:CLAUDE_CONFIG_DIR='${q(role.configDir)}'; ` : 'Remove-Item Env:CLAUDE_CONFIG_DIR -ErrorAction SilentlyContinue; ';
  return `Set-Location -LiteralPath '${q(cwd)}'; [Environment]::CurrentDirectory = (Get-Location).ProviderPath; ${env}claude --resume ${sessionId}${role.model ? ` --model '${role.model}'` : ''}${EFFORTS.includes(role.effort) ? ` --effort ${role.effort}` : ''}`;
}

// 可以再打一次指令嗎：前景只有 PowerShell、而且畫面停在提示字元。Claude 正在起來時絕不打字（會變成打給它的話）。
function atPrompt(info, screen) {
  const fg = (info && info.foreground_processes) || [];
  const last = String(screen || '').split(/\r?\n/).map((x) => x.trimEnd()).filter(Boolean).pop() || '';
  return fg.length === 1 && /^(powershell|pwsh)\.exe$/i.test(fg[0].name || '') && last.endsWith('>');
}

// Herdr 把停在選單的格也報成閒置（12-22 實測：接回時跳「這段對話屬於另一個帳號」，狀態是 idle），所以要看畫面：
// 有上下兩條線夾著、❯ 開頭的輸入框才算開回。沒有輸入框時，認得的畫面回名稱，其他回 'other'。只看、不按。
function screenState(screen) {
  const L = String(screen || '').split(/\r?\n/).map((x) => x.trim());
  const rule = (x) => /^─{10,}/.test(x);
  for (let i = L.length - 1; i > 0; i--) {
    if (!L[i].startsWith('❯') || !rule(L[i - 1])) continue;
    if (L.slice(i + 1, i + 30).some(rule)) return 'ready';
  }
  const tail = L.slice(-25).join('\n');
  return /belongs to another account/i.test(tail) || (/^(❯ )?Change login$/m.test(tail) && /^(❯ )?Copy to .+ and continue$/m.test(tail)) ? 'account' : 'other';
}

// herdr、sleep、now 由外面給，測試才能不碰真的 Herdr。回 { total, back, retried, down:[{pane, why}], error }
async function bootCheck({ herdr, reg, roles, only, now, sleep, note, projectsDirOf, retryAfter = 15000, giveUp = 120000, every = 5000 }) {
  const t0 = now();
  const retried = new Set(), badReg = new Set(), prompt = {}, seen = {};
  let want = null, panes = {}, error = null;
  const list = () => Object.fromEntries(JSON.parse(herdr('pane', 'list')).result.panes.map((p) => [p.pane_id, p]));
  const up = (p) => !!(p && p.agent && READY.includes(p.agent_status) && seen[p.pane_id] === 'ready');
  const look = (k) => { try { return screenState(herdr('pane', 'read', k, '--source', 'visible', '--lines', '80')); } catch { return 'unread'; } };
  for (;;) {
    try {
      panes = list();
      error = null;
      // 跟 restore.js 接回的條件一樣：登記過 Claude 對話、沒有暫停、格子還在
      if (!want) want = Object.keys(reg).filter((k) => (!only || k === only) && reg[k].kind === 'claude' && reg[k].sessionId && (!reg[k].paused || k === only) && panes[k]);
    } catch (e) { error = String((e && e.message) || e).split('\n')[0]; }
    for (const k of want || []) if (panes[k] && panes[k].agent && seen[k] !== 'ready') seen[k] = look(k);
    const age = now() - t0;
    const missing = (want || []).filter((k) => !up(panes[k]));
    if (want && !error && !missing.length) break;
    if (age >= giveUp) break;
    for (const k of error ? [] : missing) {
      if (!panes[k] || retried.has(k) || panes[k].agent || age < retryAfter) continue;   // !panes[k]：檢查途中格子關掉或搬走了
      try {
        const info = JSON.parse(herdr('pane', 'process-info', '--pane', k)).result.process_info;
        prompt[k] = atPrompt(info, herdr('pane', 'read', k, '--source', 'visible', '--lines', '60')) ? (prompt[k] || 0) + 1 : 0;
        if (prompt[k] < 2) continue;   // 連兩次都停在提示字元才打
        const g = reg[k], r = roles[k] || {};
        const cwd = startDir(g.cwd || HOME, g.sessionId, projectsDirOf(r));
        const cmd = resumeCommand(cwd, g.sessionId, r);
        if (!cmd) { if (!badReg.has(k)) note(`boot-check ${k} registry not usable, no retry`); badReg.add(k); continue; }
        herdr('pane', 'run', k, cmd);
        retried.add(k);
        note(`boot-check retry ${k} in ${cwd}`);
      } catch (e) { note(`boot-check retry ${k} failed: ${String(e.message || e).split('\n')[0]}`); }
    }
    await sleep(every);
  }
  const down = (want || []).filter((k) => !up(panes[k])).map((k) => ({ pane: k, why: !panes[k] ? '檢查途中這一格關掉或搬走了' : panes[k].agent
    ? seen[k] === 'account' ? `停在「這段對話屬於另一個帳號」的畫面，要人選；這次用的是${(roles[k] || {}).account ? `「${roles[k].account}」` : '預設帳號（roles.json 沒有登記這一格）'}`
      : '開了，但停在要人按的畫面或還沒就緒' : retried.has(k) ? '自動再試一次也沒開回' : badReg.has(k) ? '沒開回，登記的對話編號、模型或資料夾不合格式，沒有再試' : '沒開回，畫面不在可以打指令的狀態，沒有再試' }));
  return { total: (want || []).length, back: (want || []).length - down.length, retried: [...retried].filter((k) => up(panes[k])), down, error };
}

function bootLine(res, roles, at, uptimeSec, only) {
  const who = (k) => { const r = roles[k] || {}; return `${r.project || ''} ${String(r.identity || '').split(/[（(；:：]/)[0].trim()}`.trim() + `（${k}）`; };
  const head = `${new Date(at).toLocaleTimeString('sv-SE').slice(0, 5)} ${only ? '開機恢復測試' : '開機恢復'}：`;
  if (res.error) return `${head}Herdr 沒有回應，不知道開回幾格。要有人去看。`;
  const since = !only && uptimeSec < 1800 ? `（開機後 ${Math.max(1, Math.round(uptimeSec / 60))} 分鐘）` : '';
  const again = res.retried.length ? `其中自動再試一次才開回的：${res.retried.map(who).join('、')}。` : '';
  if (!res.down.length) return `${head}${res.total} 格全部開回${since}。${again}`;
  return `${head}${res.total} 格開回 ${res.back} 格${since}。沒開回 ${res.down.length} 格：${res.down.map((d) => `${who(d.pane)}，${d.why}`).join('；')}。${again}`;
}

async function runBootCheck() {
  try { return await bootCheckAndSay(); } catch (e) {   // 出了沒料到的錯也要留一行，不能安靜地什麼都沒有
    log(`boot-check crashed: ${(e && e.stack) || e}`);
    process.exitCode = 1;
    if (!dry) bootSay(`${new Date().toLocaleTimeString('sv-SE').slice(0, 5)} 開機恢復：檢查中途出錯，不知道開回幾格。要有人去看（${String((e && e.message) || e).split('\n')[0].slice(0, 80)}）。`);
  }
}

function bootSay(line, name = '開機恢復') {
  const cfg = readConfig(process.env.CONSOLE_CONFIG || path.join(__dirname, 'console_config.json')) || {};
  try {
    execFileSync((cfg.paths && cfg.paths.python_exe) || 'python', ['-X', 'utf8', path.join(__dirname, 'console_say.py'), RECALL_PROJECT, line, '--name', name],
      { cwd: __dirname, encoding: 'utf8', windowsHide: true, timeout: 60000 });
  } catch (e) { log(`boot-check say failed: ${String(e.message || e).split('\n')[0]}`); process.exitCode = 1; }
}

async function bootCheckAndSay() {
  const i = process.argv.indexOf('--only'), only = i > 0 ? process.argv[i + 1] : null;
  const roles = readJson(path.join(RESTORE, 'roles.json'), {});
  const res = await bootCheck({
    herdr: (...a) => { if (dry && a[1] === 'run') { log(`dry ${a.join(' ')}`); return ''; } return execFileSync(HERDR, a, { encoding: 'utf8', windowsHide: true, timeout: 15000 }); },
    reg: readJson(path.join(RESTORE, 'registry.json'), {}), roles, only, now: () => Date.now(), note: log,
    sleep: (ms) => new Promise((r) => setTimeout(r, ms)),
    projectsDirOf: (r) => path.join(r.configDir || path.join(HOME, '.claude'), 'projects'),
  });
  const line = bootLine(res, roles, Date.now(), os.uptime(), only);
  log(`boot-check ${line}`);
  if (dry || (process.argv.includes('--problems-only') && !res.down.length && !res.error)) return;
  bootSay(line);
}

// 手動補記：這格的監看是因記憶體被停的、等本人說才重掛（看門程式自己沒看到記憶體不足時用）
if (require.main !== module) {
  module.exports = { archivedPages, consoleRecallCovers, readConfig, collabStale, COLLAB_STALE_MS, rebootStale, startDir, atPrompt, bootCheck, bootLine, resumeCommand, screenState, slug, siteStep, siteProbe, siteProcs, siteStart };
} else if (process.argv.includes('--boot-check')) {
  runBootCheck();
} else if (process.argv.includes('--site-hold')) {
  const min = Number(process.argv[process.argv.indexOf('--site-hold') + 1]);
  if (!Number.isFinite(min) || min < 0 || min > 120) { console.error('用法：node console_watchdog.js --site-hold <分鐘，0～120>'); process.exit(2); }
  const cur = readJson(SITE_HOLD, null), until = Date.now() + min * 60000;
  if (min && cur && Date.parse(cur.until) > until) { log(`site guard already off until ${cur.until}, left as is`); process.exit(0); }   // 關掉的不會被短暫停蓋掉
  fs.writeFileSync(SITE_HOLD, JSON.stringify({ until: new Date(until).toISOString() }), 'utf8');
  log(min ? `site guard on hold for ${min} min` : 'site guard hold cleared');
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
  log(`watchdog start v=${VERSION} pid=${process.pid}${once ? ' (once)' : ''}${dry ? ' (dry run)' : ''}`);
  tick();
  siteTick();
  if (!once) { setInterval(tick, 60000); setInterval(siteTick, 60000); }
}
