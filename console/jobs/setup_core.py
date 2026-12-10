# 第一次設定頁的底層：查各服務連上沒、替使用者跑官方登入指令、存 Linear 個人金鑰。只用標準函式庫。
# 登入一律由使用者本人在自己的瀏覽器完成；這裡只負責把指令跑起來、把網址與一次性代碼交給頁面、等它結束。
# 各指令在 12-04 這台查到的互動方式（Claude Code 2.1.336、Codex 0.162.1、gh 2.91.0）：
#   claude auth login：自己開瀏覽器，畫面印「If the browser didn't open, visit: <網址>」與「Paste code here if prompted >」，
#     瀏覽器登完會自動回傳；回傳不了時頁面給一串代碼，從標準輸入貼進去。成功印「Login successful.」、結束碼 0。
#     （從程式本體的文字讀到，沒有實跑：實跑會在這台真的開登入頁）
#   gh auth login --web：沒有終端機時印「First copy your one-time code: XXXX-XXXX」與網址 https://github.com/login/device，
#     不開瀏覽器、不等 Enter，自己輪詢到使用者在網頁輸入代碼為止。（實跑開頭 12 秒，用暫存設定資料夾，沒完成登入）
#   codex login：開瀏覽器並在本機 1455 埠等回傳，印出「If your browser did not open…」與網址。（沒有實跑，照說明）
#     codex login --device-auth 跟 gh 一樣印網址與代碼、不開瀏覽器、15 分鐘過期。（實跑開頭 12 秒，沒完成登入）
import json, os, re, shutil, subprocess, sys, threading, time

import jobs_core

LOGIN_TIMEOUT = 15 * 60  # 一次性代碼 15 分鐘過期，等太久就收掉
ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
URL = re.compile(r"https?://[^\s\x1b\"'<>]+")
CODE = re.compile(r"\b[A-Z0-9]{4}-[A-Z0-9]{4,5}\b")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
LINEAR_KEY = re.compile(r"^[A-Za-z0-9_\-]{20,200}$")  # 官方說明沒寫格式（12-04 查 linear.app/docs/api-and-webhooks），只擋明顯不是金鑰的
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _exe(name):
    """SETUP_CMDS（JSON 物件，測試換假指令用）→ PATH。回指令陣列或 None。"""
    raw = os.environ.get("SETUP_CMDS")
    if raw:
        v = json.loads(raw).get(name)
        return list(v) if v else None
    if name == "claude":
        return jobs_core._find_claude()
    p = shutil.which(name)
    return [p] if p else None


def _cc():
    return jobs_core._import_console("console_config")


def _env(config_dir=None):
    env = jobs_core.clean_env(config_dir)
    env.pop("SETUP_CMDS", None)
    env.pop("SETUP_SECRETS_DIR", None)
    for k in ("GH_TOKEN", "GITHUB_TOKEN"):  # 有這兩個時 gh 會用它們而不看登入狀態
        env.pop(k, None)
    return env


def _run(cmd, env, timeout=25):
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=timeout, env=env, stdin=subprocess.DEVNULL, creationflags=_NO_WINDOW)
        return r.returncode, r.stdout.decode("utf-8", "replace")
    except (OSError, subprocess.SubprocessError):
        return None, ""


# ---------- 連上沒 ----------

def linear_key_path():
    """Linear 金鑰檔位置：中控台設定檔的 paths.secrets_dir 加 integrations.linear.key_file（只存檔名）；
    沒有中控台時用 SETUP_SECRETS_DIR；都沒有回 None。"""
    cc = _cc()
    name = (cc.get("integrations.linear.key_file") if cc else None) or "linear.key"
    if cc and cc.present():
        return os.path.join(cc.path("secrets_dir", None) or os.path.join(os.path.dirname(jobs_core._console_dir()), "secrets"), name)
    d = os.environ.get("SETUP_SECRETS_DIR")
    return os.path.join(d, name) if d else None


def _claude_status(name, config_dir):
    cmd = _exe("claude")
    if not cmd:
        return {"account": name, "installed": False, "connected": False}
    code, out = _run(cmd + ["auth", "status"], _env(config_dir))
    try:
        d = json.loads(out)
    except ValueError:
        d = {}
    # 只回登入與否、方案；信箱、組織不回（頁面不顯示帳號資料）
    return {"account": name, "installed": True, "connected": bool(d.get("loggedIn")), "plan": d.get("subscriptionType") or ""}


def _simple_status(exe, args):
    cmd = _exe(exe)
    if not cmd:
        return {"installed": False, "connected": False}
    code, _ = _run(cmd + args, _env())
    return {"installed": True, "connected": code == 0}


def status():
    """各服務的狀態。claude 每個帳號一筆。幾個查詢同時跑（claude 一次約 1 到 2 秒）。"""
    accounts, _ = jobs_core._accounts()
    out = {"claude": [None] * len(accounts)}
    jobs = [threading.Thread(target=lambda i=i, a=a: out["claude"].__setitem__(i, _claude_status(*a))) for i, a in enumerate(accounts)]
    jobs.append(threading.Thread(target=lambda: out.__setitem__("codex", _simple_status("codex", ["login", "status"]))))
    jobs.append(threading.Thread(target=lambda: out.__setitem__("github", _simple_status("gh", ["auth", "status", "-h", "github.com"]))))
    for t in jobs:
        t.start()
    for t in jobs:
        t.join(40)
    p = linear_key_path()
    out["linear"] = {"installed": bool(p), "connected": bool(p and os.path.isfile(p) and os.path.getsize(p) > 0)}
    return out


# ---------- 登入 ----------

def _login_cmd(service):
    base = {"claude": "claude", "codex": "codex", "github": "gh"}[service]
    cmd = _exe(base)
    if not cmd:
        return None
    return cmd + {"claude": ["auth", "login"], "codex": ["login"],
                  "github": ["auth", "login", "--web", "-h", "github.com", "-p", "https", "--skip-ssh-key"]}[service]


def _kill_tree(p):
    """Windows 上 codex 這類經過 .cmd 起的指令，只殺父行程孫行程會留下來（12-04 測到），要整棵收掉。"""
    if p.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True, creationflags=_NO_WINDOW)
    else:
        p.kill()
    try:
        p.wait(5)
    except subprocess.TimeoutExpired:
        p.kill()


class Login:
    """一次登入。state：running、ok、failed、cancelled、timeout。頁面只拿得到 state、url、code、note。"""

    def __init__(self, service, account, cmd, env):
        self.service, self.account = service, account
        self.state, self.url, self.code, self.note = "running", None, None, ""
        self.started = time.time()
        self.tail = []  # 最後幾行輸出（遮掉信箱），只在出錯時拿來說明
        self.lock = threading.Lock()
        self.p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env, creationflags=_NO_WINDOW)
        threading.Thread(target=self._read, daemon=True).start()
        threading.Thread(target=self._watch, daemon=True).start()

    def _read(self):
        for raw in iter(self.p.stdout.readline, b""):
            line = ANSI.sub("", raw.decode("utf-8", "replace")).strip()
            if not line:
                continue
            with self.lock:
                for u in URL.findall(line):
                    u = u.rstrip(".,)")
                    if not self.url and "localhost" not in u and "127.0.0.1" not in u:
                        self.url = u
                m = CODE.search(line)
                if m and not self.code:
                    self.code = m.group(0)
                self.tail = (self.tail + [EMAIL.sub("<信箱>", line)])[-6:]
        code = self.p.wait()
        with self.lock:
            if self.state == "running":
                self.state = "ok" if code == 0 else "failed"
                if code != 0:
                    self.note = "登入沒有完成" + ("：" + self.tail[-1][:200] if self.tail else "")

    def _watch(self):
        while self.p.poll() is None:
            if time.time() - self.started > LOGIN_TIMEOUT:
                with self.lock:
                    self.state, self.note = "timeout", "等太久（超過 15 分鐘），已收掉；要的話再按一次連接"
                _kill_tree(self.p)
                return
            time.sleep(1)

    def paste(self, text):
        """把瀏覽器頁面給的代碼貼給 claude（只有 claude 會要）。"""
        text = (text or "").strip()
        if self.service != "claude" or self.state != "running":
            return "現在不需要貼代碼"
        if not text or len(text) > 2000 or "\n" in text or "\r" in text:
            return "代碼格式不對"
        try:
            self.p.stdin.write(text.encode("utf-8") + b"\n")
            self.p.stdin.flush()
        except OSError:
            return "登入程序已經結束"
        return None

    def cancel(self):
        with self.lock:
            if self.state != "running":
                return
            self.state, self.note = "cancelled", "已取消"
        _kill_tree(self.p)

    def view(self):
        with self.lock:
            return {"service": self.service, "account": self.account, "state": self.state, "url": self.url, "code": self.code,
                    "note": self.note, "seconds": int(time.time() - self.started), "can_paste": self.service == "claude" and self.state == "running"}


class Setup:
    def __init__(self):
        self.logins = {}  # (服務, 帳號) -> Login
        self.lock = threading.Lock()

    def start(self, service, account=None):
        """回 (畫面資料, 錯誤)。同一個服務正在登入就回那一個，不重開。"""
        if service not in ("claude", "codex", "github"):
            return None, "沒有這個服務"
        accounts, default = jobs_core._accounts()
        config_dir = None
        if service == "claude":
            account = account or default
            if account not in dict(accounts):
                return None, "沒有這個帳號"
            config_dir = dict(accounts)[account]
        else:
            account = None
        cmd = _login_cmd(service)
        if not cmd:
            return None, {"claude": "這台還沒裝 Claude Code", "codex": "這台還沒裝 Codex", "github": "這台還沒裝 GitHub CLI（gh）"}[service]
        key = (service, account)
        with self.lock:
            cur = self.logins.get(key)
            if cur and cur.state == "running":
                return cur.view(), None
            try:
                self.logins[key] = Login(service, account, cmd, _env(config_dir))
            except OSError as ex:
                return None, "登入程式啟動不了：%s" % ex
            return self.logins[key].view(), None

    def get(self, service, account=None):
        with self.lock:
            lg = self.logins.get((service, account if service == "claude" else None))
        if lg and service == "github" and lg.view()["state"] == "ok":
            try:
                _enable("github")
            except OSError as e:   # 設定檔被別的程式佔著：這次先不寫，下次問狀態時再試（不讓整個請求斷掉）
                if not any(c.__name__ == "ConfigBusy" for c in type(e).__mro__):
                    raise
        return lg

    def stop_all(self):
        with self.lock:
            lst = list(self.logins.values())
        for lg in lst:
            lg.cancel()


def _enable(section):
    """連上之後把中控台設定檔的 integrations.<section>.enabled 打開（沒有中控台就不做）。"""
    cc = _cc()
    if cc and cc.present() and hasattr(cc, "write") and not cc.enabled(section, False):
        cc.write({"integrations": {section: {"enabled": True}}})


KEY_SAVED_BUSY = "金鑰已存，設定沒寫進去：設定檔正被別的程式使用。請稍後再貼一次同一把金鑰按「存」，會把設定補寫好（不會覆蓋金鑰）"


def save_linear_key(key):
    """存 Linear 個人金鑰。回錯誤訊息或 None。金鑰值不回傳、不寫紀錄；已有金鑰檔時不覆蓋。
    存好金鑰後打開設定檔的 integrations.linear.enabled；那一步遇到設定檔被佔用（ConfigBusy）會往外丟，
    呼叫的人要照實說「金鑰已存，設定沒寫進去」（KEY_SAVED_BUSY）。已有同一把金鑰而開關還沒開：只補開開關。"""
    key = (key or "").strip()
    if not LINEAR_KEY.match(key):
        return "看起來不像 Linear 的個人金鑰（應該是一長串英文字母與數字，中間沒有空白）"
    p = linear_key_path()
    if not p:
        return "還沒裝好整套中控台，不知道金鑰要放哪裡"
    if os.path.isfile(p) and os.path.getsize(p) > 0:
        try:
            with open(p, "rb") as f:
                same = f.read().decode("utf-8", "replace").strip() == key
        except OSError:
            same = False
        cc = _cc()
        if same and cc and cc.present() and not cc.enabled("linear", False):
            _enable("linear")   # 上次金鑰存好、設定沒寫進去：這次只補寫設定
            return None
        return "這台已經有 Linear 金鑰了，沒有覆蓋"
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = "%s.%d.tmp" % (p, os.getpid())
    # 暫存檔一開始就只給本人讀寫（0o600；mac 與 Linux 有效，Windows 實際靠 secrets 資料夾本身的存取權限，不在這裡改系統設定）。
    # O_EXCL：同名的檔已存在就不碰它（不會寫進別人留下的檔）
    try:
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
    except FileExistsError:
        return "另一個金鑰正在寫入，請稍後再試"
    with os.fdopen(fd, "wb") as f:
        f.write(key.encode("utf-8"))
    os.replace(tmp, p)
    _enable("linear")
    return None
