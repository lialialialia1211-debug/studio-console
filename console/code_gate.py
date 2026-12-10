"""code_gate.py [--loop 秒數]：主線檢查（開工清單 P6，不靠 AI）。

設定：中控台 home_config.json 的 projects[] 那一筆寫了 main_check 的才跑；在哪個資料夾跑（repo）、主線名（main，預設 main／master）
也只從同一筆拿，專案資料夾 設定.json 的 repo／main 不用：
  {"key": "...", "console": "...", "repo": "程式庫資料夾",
   "main_check": {"label": "主線檢查", "cmd": "npm run -s typecheck && npx vitest run --reporter=dot", "timeout": 600}}
  - 只認 home_config.json（在中控台資料夾、本人管理）。專案資料夾裡的 設定.json 會同步、各格也寫得到，那裡寫的 main_check 不跑。
    頁面與 API 都不能傳指令進來。
  - cmd 可以是：
      字串：交給 Windows 的 cmd.exe（cmd /d /s /c "<字串>"）整串執行，所以 && 照 cmd 的規則（前一段成功才跑下一段）。
            npm、npx 是 .cmd 檔，本來就要經過 cmd 才跑得起來。只接受設定檔來的字串。
      清單：不經過 shell，第一個是程式、其餘是參數。
  - timeout：秒，預設 600（10 分鐘），上限 3600。到了就連子行程整棵砍掉（taskkill /T /F），標「檢查逾時」。
  - 跑的時候只帶最少的環境變數（ENV_KEEP），不把這個行程的其他環境變數傳下去；用較低的行程優先權，不搶前景的事。
什麼時候跑：
  - 自動檢查開關（12-05 本人）：每個專案一顆，在模組頁切，存在 <專案>\\控制台\\data\\mods\\code\\主線檢查開關.json（不寫回 home_config.json）。
    沒有這個檔＝關（預設關）；讀不懂也當成關。只認伺服器切的：開關檔要跟中控台資料夾 code_gate_switch.jsonl（伺服器與這裡寫的紀錄）
    最後一筆切換對得上，別的程式直接寫的開關檔當成關，頁面寫「開關檔被頁面以外的程式改過，已當成關」；要求檔也一樣，不是伺服器排的不跑。關著時新提交不跑；跑到一半被關掉，那一輪照樣跑完，下一筆不跑。
  - 「現在檢查一次」：模組頁寫 主線檢查要求.json，這裡下一輪接手（標 taken）並對主線最新提交跑一次，開關關著也跑、提交沒變也跑；
    別的檢查在跑時照樣排隊（state=waiting），跑完才輪到。按的時候同一個提交正在檢查：伺服器不排；萬一排進來，跑完的結果已涵蓋就不再跑。
  - 開著時：主線最新提交跟上一次結果的提交不同才跑；檢查還在跑時又來新提交，不逐筆排隊：跑完後只對當下最新那一筆再跑一次，中間的跳過。
  - 在哪裡跑：中控台自己的位置（程式模組的私人鏡像旁 <鏡像>-gate）放一份「該提交的乾淨副本」，checkout 到那個提交後在裡面跑
    （見 checkout()）。主工作區、各格的工作目錄、程式庫的 .git 都不碰，所以檢查產生的快取或報告檔不會讓主工作區變髒，
    也不跟各格搶工作區。相依資料夾（main_check.deps，預設 ["node_modules"]）從主工作區複製一份進副本（不用連結，
    檢查寫進去的快取或安裝只留在副本）；主工作區的相依變了才重新複製。主工作區的相依跟該提交對不上時檢查可能失敗，要在主工作區重裝。
  - 全機同一時間只跑一個檢查（所有專案共用一把鎖）；別的專案輪到時寫「等待檢查（另一個檢查在跑）」（state=waiting）。
  - 檢查在自己的執行緒跑，home_status 每 60 秒寫 home.json 的主迴圈不會被拖住。
結果寫兩個地方：
  1. <專案>\\控制台\\data\\mods\\code\\主線檢查結果.json：模組頁讀這個檔。
     state：running（檢查中，有 started）、done（ok 是通過與否）、error（跑不起來）、timeout（檢查逾時）、waiting（另一個檢查在跑）。
     不是 done 的時候，上一次的結果放在 prev，頁面不拿它當現在的結果。
  2. <網站根目錄>\\控制台\\code_gate.json：首頁的專案卡讀這個檔亮紅標（各專案只放狀態、提交、時間，不放輸出）。
     檢查中／等待中時，上一次沒過的紅標留著（ok=false、pending=true），直到新結果出來。
輸出只留最後 12 行、每行 160 字；不送卡、不進待我處理。

怎麼跑：home_status.py --loop 會在同一個行程開一條執行緒，每 5 秒看一次（POLL）；也可以單獨 python code_gate.py --loop 5。
"""
import argparse
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import stat
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from console_lib import CONSOLE_DIR, remote_root  # noqa: E402

POLL = 5
RESULT = "主線檢查結果.json"
SUMMARY = "code_gate.json"
NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
LOWPRI = getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0)
ENV_KEEP = ("PATH", "PATHEXT", "SYSTEMROOT", "SYSTEMDRIVE", "WINDIR", "COMSPEC", "TEMP", "TMP", "USERPROFILE", "USERNAME", "COMPUTERNAME",
            "HOMEDRIVE", "HOMEPATH", "LOCALAPPDATA", "APPDATA", "PROGRAMDATA", "PROGRAMFILES", "PROGRAMFILES(X86)", "PROGRAMW6432",
            "COMMONPROGRAMFILES", "NUMBER_OF_PROCESSORS", "PROCESSOR_ARCHITECTURE", "OS", "HOME", "LANG")
ANSI = re.compile(r"\[[0-9;?]*[ -/]*[@-~]")
_running = {}   # 專案 → (正在跑的提交, 開始時間)（全機最多一個）
_lock = threading.Lock()


def _api():
    spec = importlib.util.spec_from_file_location("code_mod_api", os.path.join(HERE, "mods", "code", "api.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


API = _api()


def _load(p, default=None):
    try:
        with open(p, encoding="utf-8-sig") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def _write(p, obj):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = "%s.%d.%d.tmp" % (p, os.getpid(), threading.get_ident())
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
    for i in range(40):
        try:
            os.replace(tmp, p)
            return
        except PermissionError:
            if i == 39:
                raise
            time.sleep(0.05)


def _now():
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")


def main_check_conf(s):
    """home_config.json 那一筆的 main_check；沒寫回 (None, None)，格式不對回 (None, 原因)。"""
    c = s.get("main_check")
    if c is None:
        return None, None
    cmd = c.get("cmd") if isinstance(c, dict) else None
    if isinstance(cmd, str):
        cmd = cmd.strip()
        if not cmd or "\n" in cmd or "\r" in cmd:
            return None, "main_check.cmd 是空的或有換行"
    elif not (isinstance(cmd, list) and cmd and all(isinstance(x, str) and x for x in cmd)):
        return None, "main_check.cmd 要是一行文字或一串文字"
    t = c.get("timeout", 600)
    deps = c.get("deps", c.get("link", ["node_modules"]))
    deps = [x for x in (deps if isinstance(deps, list) else []) if isinstance(x, str) and x and not os.path.isabs(x)
            and ".." not in x.replace("\\", "/").split("/") and ":" not in x and x not in (".", ".git")]
    return {"label": str(c.get("label") or "主線檢查")[:30], "cmd": cmd, "deps": deps,
            "timeout": t if isinstance(t, (int, float)) and 0 < t <= 3600 else 600}, None


def projects():
    """跟模組掛載用同一份專案清單（網站根目錄 控制台\\projects.json 的 path）。"""
    from console_lib import read_projects   # 換檔瞬間重試（12-06）
    v = read_projects()
    return [p["path"] for p in v if isinstance(p, dict) and isinstance(p.get("path"), str)] if isinstance(v, list) else []


def ddir_of(project):
    return os.path.join(remote_root(), *project.split("/"), CONSOLE_DIR, "data", "mods", "code")


def _is_link(p):
    """是目錄連結（junction／symlink）嗎：只看屬性，不跟進去。"""
    try:
        st = os.lstat(p)
    except OSError:
        return False
    return os.path.islink(p) or bool(getattr(st, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400))


def _recycle(p):
    """送資源回收筒（不永久刪）。只用在副本裡自己複製的舊相依。"""
    r = subprocess.run(["powershell", "-NoProfile", "-Command",
                        "Add-Type -AssemblyName Microsoft.VisualBasic; [Microsoft.VisualBasic.FileIO.FileSystem]::DeleteDirectory($env:R,'OnlyErrorDialogs','SendToRecycleBin')"],
                       env=dict(os.environ, R=p), capture_output=True, creationflags=NOWIN)
    return r.returncode == 0 and not os.path.exists(p)


def deps_sig(repo, src):
    """主工作區相依的指紋：鎖檔與 npm 寫的 .package-lock.json 的大小與修改時間，加頂層清單。變了才重新複製。"""
    sig = []
    for f in (os.path.join(repo, "package-lock.json"), os.path.join(src, ".package-lock.json")):
        try:
            st = os.stat(f)
            sig.append([os.path.basename(f), st.st_size, st.st_mtime_ns])
        except OSError:
            sig.append([os.path.basename(f), None, None])
    try:
        sig.append(sorted(os.listdir(src)))
    except OSError:
        sig.append(None)
    return sig


DEPS_META = ".console_gate_deps.json"
UNVERIFIED = "相依資料夾裡有連結（像 pnpm 的 .pnpm），這種相依沒驗過，結果僅供參考"


def deps_have_links(src):
    """相依資料夾裡有沒有連結（pnpm 的 .pnpm、頂層或 @scope 底下的連結）。只看兩層，不跟進去。
    目前只驗過 npm 的 node_modules（全是實體檔）；有連結的複製時會解開成實體，行為沒驗過。"""
    if os.path.isdir(os.path.join(src, ".pnpm")):
        return True
    try:
        top = os.listdir(src)
    except OSError:
        return False
    for x in top:
        p = os.path.join(src, x)
        if _is_link(p):
            return True
        if x.startswith("@") and os.path.isdir(p):
            try:
                if any(_is_link(os.path.join(p, y)) for y in os.listdir(p)):
                    return True
            except OSError:
                pass
    return False


def checkout(repo, sha, deps):
    """在中控台自己的位置準備這個提交的乾淨副本，回 (資料夾, None, 附註) 或 (None, 原因, None)。
    附註：相依裡有連結（pnpm 這類）時是 UNVERIFIED，其他是 None。
    - 副本＝程式模組的私人鏡像（clone --mirror，不共用物件）裡的一個 worktree，每次 checkout --detach --force 到該提交，
      所以受管檔永遠是那個提交的內容；主工作區與程式庫的 .git 都不碰（程式庫只當鏡像的來源讀）。
    - 不清檔：上次檢查留下的、沒被管的檔（快取、建置結果）留在副本裡。
    - deps（設定 main_check.deps，預設 ["node_modules"]）：從主工作區**複製**一份進副本（只讀主工作區），不用連結，
      所以檢查寫進相依資料夾的東西（快取、安裝）只留在副本，不會寫回主工作區。主工作區的鎖檔或頂層清單變了才重新複製；
      舊的那份送資源回收筒。以前版本留下的目錄連結只拿掉連結本身（不跟進去）。"""
    m = API.ensure_mirror(repo, API.MIRROR_ROOT, [sha])
    if not m:
        return None, "建不了程式庫的私人鏡像", None
    wd = m + "-gate"
    if os.path.isfile(os.path.join(wd, ".git")):
        r = API._mrun(["checkout", "--detach", "--force", "--quiet", sha], cwd=wd, timeout=300)
    else:
        r = API._mrun(["worktree", "add", "--detach", "--force", wd, sha], cwd=m, timeout=600)
    if not r or r.returncode != 0:
        return None, "準備乾淨副本時 checkout 失敗", None
    meta_p = os.path.join(wd, DEPS_META)
    meta = _load(meta_p, {}) or {}
    note = None
    for rel in deps:
        src, dst = os.path.normpath(os.path.join(repo, rel)), os.path.normpath(os.path.join(wd, rel))
        if not os.path.isdir(src):
            continue
        if deps_have_links(src):
            note = UNVERIFIED
        if _is_link(dst):
            os.rmdir(dst)   # 舊版留下的連結：只拿掉連結本身
            meta.pop(rel, None)
        sig = deps_sig(repo, src)
        if os.path.isdir(dst) and meta.get(rel) == sig:
            continue
        if os.path.lexists(dst):
            old = "%s.old-%d" % (dst, int(time.time()))
            try:
                os.replace(dst, old)
            except OSError:
                return None, "副本裡舊的 %s 換不掉（可能正被占用）" % rel, None
            _recycle(old)
        try:
            shutil.copytree(src, dst, symlinks=False, ignore_dangling_symlinks=True)   # 連結一律解開成實體，副本裡不留指回去的連結
        except (OSError, shutil.Error) as e:
            return None, "複製主工作區的 %s 到副本失敗：%s" % (rel, getattr(e, "strerror", None) or str(e)[:80]), None
        meta[rel] = sig
        _write(meta_p, meta)
    return wd, None, note


def _kill_tree(pid):
    subprocess.run(["taskkill", "/T", "/F", "/PID", str(pid)], capture_output=True, creationflags=NOWIN)


def run_cmd(conf, cwd):
    """跑檢查指令；回 (結束碼或 None, 輸出最後幾行, 逾時與否, 跑不起來的原因)。"""
    env = {k: v for k, v in os.environ.items() if k.upper() in ENV_KEEP}
    env["PYTHONIOENCODING"] = "utf-8"
    env["NO_COLOR"] = "1"   # 不要顏色控制碼（vitest 等）；漏網的下面再濾
    cmd = conf["cmd"]
    if isinstance(cmd, str):  # 字串：照 cmd.exe 的規則整串執行（&& 前一段成功才跑下一段）
        # 整串原樣交給 CreateProcess（不經過 Python 的參數跳脫）；/s 讓 cmd 去掉最外層引號、其餘照原樣
        args = '"%s" /d /s /c "%s"' % (os.environ.get("COMSPEC") or "cmd.exe", cmd)
    else:
        args = cmd
    try:
        p = subprocess.Popen(args, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                             env=env, creationflags=NOWIN | LOWPRI, shell=False)
    except OSError as e:
        return None, [], False, "指令跑不起來：%s" % e.strerror
    try:
        out, _ = p.communicate(timeout=conf["timeout"])
        timed = False
    except subprocess.TimeoutExpired:
        _kill_tree(p.pid)   # 連 npm、node 這些子行程一起砍
        try:
            out, _ = p.communicate(timeout=30)
        except subprocess.TimeoutExpired:
            p.kill()
            out = b""
        timed = True
    raw = out or b""
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:  # cmd.exe 自己的訊息是系統字碼（例 cp950）
        text = raw.decode("mbcs" if os.name == "nt" else "latin-1", "replace")
    text = ANSI.sub("", text)
    lines = [x.rstrip()[:160] for x in text.splitlines() if x.strip()][-12:]
    return (None if timed else p.returncode), lines, timed, None


def _prev(last):
    """上一次真的跑完的結果（給頁面寫「上一次」，不當現在）。"""
    if last.get("state") in ("done", "error", "timeout"):
        return dict({k: last.get(k) for k in ("state", "ok", "commit", "at", "exit", "why")}, lines=(last.get("lines") or [])[-12:])
    return last.get("prev")


def run_check(project, repo, sha, conf, ddir, last, manual=False):
    t0 = time.time()
    res = {"label": conf["label"], "commit": sha, "cmd": conf["cmd"], "started": _now(), "started_ts": t0, "prev": _prev(last)}
    if manual:
        res["manual"] = True   # 本人按「現在檢查一次」跑的
    _write(os.path.join(ddir, RESULT), dict(res, state="running", ok=None))
    write_summary()
    try:
        wd, why, note = checkout(repo, sha, conf["deps"])
        if note:
            res["note"] = note
        code = lines = timed = None
        if wd:
            code, lines, timed, why = run_cmd(conf, wd)
        if why:
            res.update(state="error", ok=False, why=why)
        elif timed:
            res.update(state="timeout", ok=False, why="檢查逾時（超過 %d 秒），已停掉" % conf["timeout"], lines=lines)
        else:
            res.update(state="done", ok=code == 0, exit=code, lines=lines)
        res.pop("prev", None)
    except Exception as e:  # 不讓一次失敗卡住鎖
        res.update(state="error", ok=False, why="檢查程式出錯：%s" % e)
    finally:
        res["at"], res["took"], res["ended_ts"] = _now(), round(time.time() - t0, 1), time.time()
        _write(os.path.join(ddir, RESULT), res)
        with _lock:
            _running.pop(project, None)
        write_summary()


def configured():
    """home_config.json 裡有寫對 main_check 的專案（projects.json 的 path）。"""
    return sorted(p for p in projects() if main_check_conf({"main_check": API.home_entry(p).get("main_check")})[0])


def ensure_summary():
    """12-05 總監：首頁每 15 秒讀 code_gate.json，沒設定時檔不存在會一直 404。啟動與每輪確認檔在、
    configured（有設主線檢查的專案）跟現況一樣；不一樣或不存在才重寫。沒有任何專案設定時 configured=[]、items={}，
    前端看到 configured 是空的就什麼都不顯示（不當成通過也不當成沒過）。"""
    cur = _load(os.path.join(remote_root(), CONSOLE_DIR, SUMMARY))
    if not isinstance(cur, dict) or cur.get("configured") != configured():
        write_summary()


def write_summary():
    items = {}
    for p in projects():
        r = _load(os.path.join(ddir_of(p), RESULT))
        if isinstance(r, dict) and r.get("state"):
            it = {k: r.get(k) for k in ("label", "state", "ok", "commit", "at", "why", "note")}
            it["commit"] = (it["commit"] or "")[:8]
            pv = r.get("prev") if isinstance(r.get("prev"), dict) else None
            if r.get("state") not in ("done", "error", "timeout"):
                # 檢查中／等待中：上一次沒過的紅標留著，直到新結果出來
                it["pending"] = True
                if pv and pv.get("ok") is False:
                    it.update(ok=False, prev_state=pv.get("state"), prev_commit=(pv.get("commit") or "")[:8], at=pv.get("at"))
            items[p] = it
    _write(os.path.join(remote_root(), CONSOLE_DIR, SUMMARY), {"at": _now(), "configured": configured(), "items": items})


def _mark(ddir, last, sha, conf, state, why):
    """這一輪不跑：寫 waiting（狀態或原因變了才寫，免得每 5 秒寫一次）。"""
    if last.get("state") == state and last.get("commit") == sha and last.get("why") == why:
        return False
    _write(os.path.join(ddir, RESULT), {"label": conf["label"], "commit": sha, "cmd": conf["cmd"], "state": state, "ok": None,
                                        "why": why, "at": _now(), "prev": _prev(last)})
    return True


def tick():
    """看一輪：主線最新提交跟上次結果不同的專案，全機一次只開一個檢查。回這輪開跑的專案。"""
    started, changed = [], False
    ensure_summary()   # 沒設定時也要有一份 code_gate.json（首頁不 404）
    # 等過的先輪（上一輪寫了 waiting 的排前面），免得排在清單前面的專案一直插隊
    order = projects()
    order.sort(key=lambda p: 0 if (_load(os.path.join(ddir_of(p), RESULT), {}) or {}).get("state") == "waiting" else 1)
    for p in order:
        ddir = ddir_of(p)
        # 指令、在哪個資料夾跑、主線叫什麼，三樣都只從 home_config.json 同一筆拿；專案資料夾 設定.json 的 repo／main 不用
        # （不然改 設定.json 的 repo 就能讓信任的指令在別的資料夾跑，例如那裡的 package.json 腳本）
        he = API.home_entry(p)
        conf, why = main_check_conf({"main_check": he.get("main_check")})
        repo = he.get("repo")
        if not conf or not isinstance(repo, str) or not os.path.isabs(repo) or not os.path.isdir(repo):
            continue
        repo = os.path.realpath(repo)
        try:
            main = API.main_branch(repo, str(he.get("main") or ""))
        except API.Bad:
            continue
        head = (API.git(repo, "rev-parse", "--verify", "--quiet", "refs/heads/" + main) or "").strip()
        if not head:
            continue
        last = _load(os.path.join(ddir, RESULT), {}) or {}
        rq = API.gate_request(ddir, p)       # 本人按了「現在檢查一次」（只認伺服器排的）：開關關著、提交沒變也跑
        ts, s0, s1 = (rq or {}).get("ts"), last.get("started_ts"), last.get("ended_ts")
        if rq is not None and last.get("commit") == head and last.get("state") in ("done", "error", "timeout") and last.get("cmd") == conf["cmd"] \
                and all(isinstance(x, (int, float)) for x in (ts, s0, s1)) and s0 <= ts <= s1:
            # 按的時候這個提交正在檢查（排進來的時間落在那一輪開跑到跑完之間）：跑完的結果已經涵蓋，同一個提交不再跑第二次。
            # 跑完之後才按的照跑（本人就是要再檢查一次）
            API.gate_log_add(p, kind="taken", id=rq["id"], commit=head, skipped="按的時候同一個提交正在檢查，那一輪的結果已涵蓋")
            _write(os.path.join(ddir, API.GATE_REQUEST), dict(rq, taken=_now(), commit=head, skipped=True))
            rq = None
        if rq is None:
            if not API.gate_switch(ddir, p)["on"]:
                # 自動檢查關著（沒有開關檔、關掉、或讀不懂）：新提交不跑。關掉前寫的「等待檢查」收回成上一次的結果
                if last.get("state") == "waiting":
                    pv = last.get("prev") if isinstance(last.get("prev"), dict) else {}
                    _write(os.path.join(ddir, RESULT), dict(pv, label=conf["label"], cmd=last.get("cmd")) if pv.get("state") else {"label": conf["label"], "cmd": last.get("cmd")})
                    changed = True
                continue
            if last.get("commit") == head and last.get("state") in ("done", "error", "timeout", "running") and last.get("cmd") == conf["cmd"]:
                continue
        with _lock:
            if p in _running:
                continue
            other = next(iter(_running.items()), None)
        if other:
            oc = API.home_entry(other[0]).get("main_check")
            lim = oc.get("timeout", 600) if isinstance(oc, dict) and isinstance(oc.get("timeout"), (int, float)) else 600
            changed |= _mark(ddir, last, head, conf, "waiting", "等待檢查：%s 的檢查在跑（全機一次一個），它最長 %d 秒，跑完就輪到" % (other[0], lim))
            continue
        with _lock:
            if _running:
                continue
            _running[p] = (head, time.time())
        if rq is not None:   # 接手了：紀錄檔記一筆 taken，同一個要求不再跑第二次（要求檔也標上，給人看）
            API.gate_log_add(p, kind="taken", id=rq["id"], commit=head)
            _write(os.path.join(ddir, API.GATE_REQUEST), dict(rq, taken=_now(), commit=head))
        threading.Thread(target=run_check, args=(p, repo, head, conf, ddir, last, rq is not None), daemon=True, name="code_gate:" + p).start()
        started.append(p)
    if changed:
        write_summary()
    return started


def loop(every=POLL):
    while True:
        try:
            tick()
        except Exception as e:  # 一輪出錯不讓整條執行緒停掉（home_status 還要照常寫首頁）
            print("code_gate 這輪出錯：%s" % e, flush=True)
        time.sleep(every)


def start_thread(every=POLL):
    try:
        ensure_summary()   # 啟動時就寫，不等第一輪
    except Exception as e:  # noqa: BLE001
        print("code_gate 啟動時寫 code_gate.json 失敗：%s" % e, flush=True)
    t = threading.Thread(target=loop, args=(every,), daemon=True, name="code_gate")
    t.start()
    return t


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="主線檢查：主線提交變了就跑設定好的檢查指令")
    ap.add_argument("--loop", type=int, default=0, help="每 N 秒看一次（0＝只看一輪，等跑完才結束）")
    a = ap.parse_args()
    if a.loop > 0:
        loop(max(1, a.loop))
    else:
        tick()
        while _running:
            time.sleep(0.2)
