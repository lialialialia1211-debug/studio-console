# 工作底層（C8 第一步）：不經 Herdr，直接起 claude 無頭工作階段、記工作清單與事件紀錄。
# 只用 Python 標準函式庫；不含網頁伺服器（那在 jobs_api.py）。
# 所有位置只從 jobs_settings() 拿；C3 的設定檔定案後只改這個函式。
import json, os, re, shutil, subprocess, sys, threading, time, uuid

TESTED_VERSION = (2, 1, 336)  # 實測過的 Claude Code 版本
MODELS = ("haiku", "sonnet", "opus")  # 沒掛中控台獨立跑時的清單；掛著時一律照中控台設定檔 ai.models（console_config.models，12-14）
UUID_RE = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")
# 工作名稱會當 --name 傳給 claude；別台用 npm 裝時 claude 是 .cmd，參數會經過 cmd.exe，這些字元可能被當成指令（12-04 資安檢查）
_NAME_BAD = re.compile(r'[\x00-\x1f\x7f&|<>^%!"`$;()\\]')


def clean_name(name):
    """工作名稱：去掉控制字元與 cmd.exe 會特別處理的符號，最多 60 字；空的叫「工作」。"""
    return _NAME_BAD.sub("", (name or "").strip())[:60].strip() or "工作"


def _under(path, root):
    """path 是否就是 root 或在 root 底下（不分大小寫，不同磁碟算不是）。"""
    try:
        return os.path.commonpath([os.path.normcase(path), os.path.normcase(root)]) == os.path.normcase(root)
    except ValueError:
        return False
# 每件工作第一句起就附加的提示（claude 會把它記在對話裡，之後接續沿用同一份）：用的人不看程式用語
PLAIN_PROMPT = (
    "Always reply in the language of the user's latest message (an English message gets an English reply). "   # 12-10 雙語：只寫中文時英文提問也會回中文
    "你在一個給一般使用者用的工作頁面裡回覆，對方不懂程式。"
    "用白話回答，用對方的語言。"
    "不要提到命令列參數、設定名稱、工具的內部名稱、程式錯誤的英文原文或錯誤代碼"
    "（例如 --restricted、--tools、Bash、PowerShell、Read、Write、Edit、Glob、Grep、tool_use、permission）。"
    "提到檔案時用檔名，必要時才給完整路徑。"
    "某個動作做不到時，只用一句白話說原因，例如「這件工作沒有執行指令的權限」或「那個位置在這件工作的資料夾外面，不能寫」，"
    "不要建議用其他方式繞過限制，也不要叫對方去改設定。"
)
LEVELS = {  # 權限：開工作時選，之後不變
    "read": {"label": "只看不改", "tools": "Read Glob Grep"},
    "edit": {"label": "可以改這個資料夾的檔", "tools": "Read Glob Grep Edit Write"},
}


def _default_data_dir():
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA") or os.path.expanduser(r"~\AppData\Local")
        return os.path.join(base, "console_jobs")
    return os.path.expanduser("~/.console_jobs")  # Mac 與其他系統：未驗


def _find_claude():
    """依序：JOBS_CLAUDE_CMD（JSON 陣列，測試換假 claude 用）→ JOBS_CLAUDE → PATH 上的 claude → 官方安裝程式預設位置。找不到回 None。"""
    raw = os.environ.get("JOBS_CLAUDE_CMD")
    if raw:
        return json.loads(raw)
    exe = os.environ.get("JOBS_CLAUDE")
    if exe and os.path.isfile(exe):
        return [exe]
    exe = shutil.which("claude")
    if exe:
        return [exe]
    guess = os.path.expanduser(r"~\.local\bin\claude.exe" if os.name == "nt" else "~/.local/bin/claude")
    return [guess] if os.path.isfile(guess) else None


def _console_dir():
    """中控台程式所在的資料夾：環境變數 JOBS_CONSOLE_DIR，或 jobs 資料夾放在 console\jobs\ 時的上一層。沒有回 None。"""
    here = os.path.dirname(os.path.abspath(__file__))
    for d in (os.environ.get("JOBS_CONSOLE_DIR"), os.path.dirname(here)):
        if d and os.path.isfile(os.path.join(d, "console_lib.py")):
            return d
    return None


def _import_console(name):
    d = _console_dir()
    if not d or not os.path.isfile(os.path.join(d, name + ".py")):
        return None
    if name in sys.modules:  # 掛在中控台伺服器裡時，伺服器已經載入過，直接用同一份
        return sys.modules[name]
    old = sys.dont_write_bytecode
    sys.dont_write_bytecode = True  # 讀中控台的程式時不在它的資料夾留下快取檔；載完恢復原值，不改到伺服器其他部分
    try:
        if d not in sys.path:
            sys.path.insert(0, d)
        return __import__(name)
    finally:
        sys.dont_write_bytecode = old


def _accounts():
    """可選的 AI 帳號 [(名稱, 設定資料夾或 None)] 與預設帳號名。
    來源依序：JOBS_ACCOUNTS（JSON 陣列，測試用）→ 中控台設定檔 ai.accounts（讀寫走 console_config.py）→ 只有一個「預設」帳號。
    設定資料夾只從這裡來，不接受網頁送來的路徑。"""
    raw, default = os.environ.get("JOBS_ACCOUNTS"), None
    if raw:
        lst = json.loads(raw)
    else:
        cc = _import_console("console_config")
        lst = (cc.get("ai.accounts") if cc else None) or []
        default = cc.get("ai.default_account") if cc else None
    out = []
    for a in lst if isinstance(lst, list) else []:
        if isinstance(a, dict) and a.get("name") and a["name"] not in [x[0] for x in out]:
            d = a.get("config_dir")
            out.append((str(a["name"]), os.path.expanduser(d) if d else None))
    if not out:
        out = [("預設", os.environ.get("JOBS_CONFIG_DIR") or None)]
    if default not in [x[0] for x in out]:
        default = out[0][0]
    return out, default


FOLDERS_KEY = ("jobs", "folders")  # 中控台設定檔裡專案資料夾清單的位置（程式格二 12-04 確認；path 存完整路徑、不用 ~）
_folders_lock = threading.Lock()


def _folders_store():
    """回 (console_config 模組或 None, 本機檔路徑)：有中控台設定檔就存在設定檔，沒有就存在這一包的資料夾 folders.json。"""
    cc = _import_console("console_config")
    if cc and cc.present() and hasattr(cc, "write"):
        return cc, None
    return None, os.path.join(os.environ.get("JOBS_DATA_DIR") or _default_data_dir(), "folders.json")


def folders():
    """專案資料夾清單 [{"name", "path"}]；空清單代表還沒設定（這時沿用 JOBS_ROOTS 或家目錄）。"""
    cc, f = _folders_store()
    if cc:
        v = cc.get(".".join(FOLDERS_KEY)) or []
    else:
        try:
            with open(f, encoding="utf-8") as fh:
                v = json.load(fh)
        except (OSError, ValueError):
            v = []
    return _clean_folders(v)


def _clean_folders(v):
    return [x for x in v if isinstance(x, dict) and x.get("path")] if isinstance(v, list) else []


def _edit_folders(change):
    """改專案資料夾清單：change(目前清單) 回 (新清單, 錯誤)，新清單是 None 就不存。回 (新清單, 錯誤)。
    存在中控台設定檔時走 console_config.update：讀、改、寫一起在跨行程鎖內，開新案、遠端設定等別的寫入者同時寫也不會蓋掉這筆（12-06）。"""
    cc, _f = _folders_store()
    if cc and hasattr(cc, "update"):
        out = {}

        def fn(cur):
            sec = cur.get(FOLDERS_KEY[0])
            new, err = change(_clean_folders(sec.get(FOLDERS_KEY[1]) if isinstance(sec, dict) else None))
            out["r"] = (new, err)
            if new is None:
                return None
            if not isinstance(sec, dict):
                cur[FOLDERS_KEY[0]] = sec = {}
            sec[FOLDERS_KEY[1]] = new
            return cur

        with _folders_lock:
            cc.update(fn)
        return out["r"]
    with _folders_lock:
        new, err = change(folders())
        if new is not None:
            _save_folders(new)
    return new, err


def _save_folders(lst):
    cc, f = _folders_store()
    if cc:
        cc.write({FOLDERS_KEY[0]: {FOLDERS_KEY[1]: lst}})
        return
    os.makedirs(os.path.dirname(f), exist_ok=True)
    with open(f + ".tmp", "w", encoding="utf-8") as fh:
        json.dump(lst, fh, ensure_ascii=False, indent=1)
    os.replace(f + ".tmp", f)


def _too_broad(real):
    """磁碟根目錄、家目錄本身、系統資料夾不能當專案資料夾（AI 會在整個範圍裡讀寫）。"""
    n = os.path.normcase(real.rstrip("\\/"))
    if os.path.splitdrive(real)[1].strip("\\/") == "":
        return True
    if n == os.path.normcase(os.path.expanduser("~")):
        return True
    for env in ("SystemRoot", "ProgramFiles", "ProgramFiles(x86)", "ProgramData"):
        v = os.environ.get(env)
        if v and (n == os.path.normcase(v) or n.startswith(os.path.normcase(v) + os.sep)):
            return True
    return False


BUSY_MSG = "設定檔正被別的程式使用，請稍後再試"


def is_busy(e):
    """console_config.ConfigBusy（等不到設定檔寫入鎖或換檔一直被佔用）。jobs 這包可以不掛中控台獨立跑，所以用類別名判斷。"""
    return any(c.__name__ == "ConfigBusy" for c in type(e).__mro__)


def add_folder(path, name=None):
    """加入專案資料夾。回 (清單, 錯誤)。"""
    path = (path or "").strip().strip('"')
    if not path or not os.path.isabs(path):
        return None, "請貼上資料夾的完整路徑（例如 D:\\專案\\示範專案）"
    real = os.path.realpath(path)
    if not os.path.isdir(real):
        return None, "這個資料夾不存在"
    if _too_broad(real):
        return None, "範圍太大：不能用整個磁碟、家目錄本身或系統資料夾，請選某個專案自己的資料夾"
    name = (name or "").strip()[:40] or os.path.basename(real.rstrip("\\/")) or real

    def change(lst):
        if any(os.path.normcase(os.path.realpath(x["path"])) == os.path.normcase(real) for x in lst):
            return None, "這個資料夾已經在清單裡了"
        return lst + [{"name": name, "path": real}], None

    return _edit_folders(change)


def remove_folder(path):
    """從清單移除（只改清單，不動資料夾裡的任何檔案）。回 (清單, 錯誤)。"""

    def change(lst):
        keep = [x for x in lst if os.path.normcase(os.path.realpath(x["path"])) != os.path.normcase(os.path.realpath(path or ""))]
        if len(keep) == len(lst):
            return None, "清單裡沒有這個資料夾"
        return keep, None

    return _edit_folders(change)


def current_roots(s):
    """開工作時允許的資料夾：有專案資料夾清單就只用清單，沒有就用 JOBS_ROOTS（測試與進階用）；都沒有就是空的，
    不再退回整個家目錄（12-04 資安檢查：家目錄裡有程式、設定與金鑰）。每次現查，設定頁改了立刻生效。"""
    f = folders()
    return [os.path.realpath(x["path"]) for x in f] if f else s["roots"]


def jobs_settings():
    """這一包用到的所有位置與設定。環境變數：JOBS_DATA_DIR、JOBS_ROOTS（用 os.pathsep 分隔）、JOBS_CONFIG_DIR、JOBS_ACCOUNTS、JOBS_CLAUDE、JOBS_CLAUDE_CMD。"""
    accounts, default = _accounts()
    roots = [r for r in (os.environ.get("JOBS_ROOTS") or "").split(os.pathsep) if r.strip()]  # 沒設就是空的（見 current_roots）
    return {
        "data_dir": os.environ.get("JOBS_DATA_DIR") or _default_data_dir(),
        "roots": [os.path.realpath(r) for r in roots],  # 只准在這些資料夾底下開工作
        "accounts": accounts,  # [(帳號名, claude 設定資料夾或 None=這台預設)]；開工作時選，之後不變
        "default_account": default,
        "claude": _find_claude(),
    }


# ---------- 資料：工作清單 jobs.json、每件工作一個 <id>.jsonl ----------

class FileStore:
    """獨立跑時的存法。掛進中控台時換成走 console_lib 鎖與寫入的版本，介面相同。"""

    def __init__(self, data_dir):
        self.dir = data_dir
        os.makedirs(data_dir, exist_ok=True)
        self.jobs_path = os.path.join(data_dir, "jobs.json")
        self.lock = threading.Lock()

    def read_jobs(self):
        try:
            with open(self.jobs_path, encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return []

    def write_jobs(self, jobs):
        tmp = self.jobs_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(jobs, f, ensure_ascii=False, indent=1)
        for i in range(10):  # Windows 上別的行程正在讀時 os.replace 可能暫時失敗
            try:
                os.replace(tmp, self.jobs_path)
                return
            except PermissionError:
                time.sleep(0.1 * (i + 1))
        os.replace(tmp, self.jobs_path)

    def append_log(self, job_id, rec):
        with open(os.path.join(self.dir, job_id + ".jsonl"), "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    def read_log(self, job_id):
        try:
            with open(os.path.join(self.dir, job_id + ".jsonl"), encoding="utf-8") as f:
                return [json.loads(x) for x in f if x.strip()]
        except OSError:
            return []


class _ConsoleLock:
    """掛在中控台時的鎖：先拿這個行程內的鎖，再拿中控台共用的 data\\.lock（伺服器與各工具都拿同一把）。"""

    def __init__(self, lib, data):
        self.lib, self.data, self.inner, self.held = lib, data, threading.Lock(), None

    def __enter__(self):
        self.inner.acquire()
        try:
            self.held = self.lib.DataLock(self.data)
            self.held.__enter__()
        except BaseException:
            self.inner.release()
            raise
        return self

    def __exit__(self, *exc):
        try:
            self.held.__exit__(*exc)
        finally:
            self.inner.release()


def load_console_lib():
    """找中控台的 console_lib：環境變數 JOBS_CONSOLE_DIR，或 jobs 資料夾放在 console\\jobs\\ 時的上一層。找不到回 None。"""
    return _import_console("console_lib")


class ConsoleStore:
    """掛在中控台時的存法：存在該專案的 控制台\\data\\jobs.json 與 控制台\\data\\jobs\\<id>.jsonl，
    寫入一律在 data\\.lock 底下、用 console_lib 的 write_json（原子取代）與 append_line。"""

    def __init__(self, lib, project):
        try:
            self.dir = lib.data_dir(project)  # 專案不存在或沒有控制台時，console_lib 會 sys.exit
        except SystemExit as ex:
            raise ValueError(str(ex))
        self.lib = lib
        os.makedirs(os.path.join(self.dir, "jobs"), exist_ok=True)
        self.jobs_path = os.path.join(self.dir, "jobs.json")
        self.lock = _ConsoleLock(lib, self.dir)

    def read_jobs(self):
        try:
            with open(self.jobs_path, encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return []

    def write_jobs(self, jobs):
        self.lib.write_json(self.jobs_path, jobs)

    def append_log(self, job_id, rec):
        self.lib.append_line(self.dir, os.path.join("jobs", job_id + ".jsonl"), rec)

    def read_log(self, job_id):
        try:
            with open(os.path.join(self.dir, "jobs", job_id + ".jsonl"), encoding="utf-8") as f:
                return [json.loads(x) for x in f if x.strip()]
        except OSError:
            return []


# ---------- 起行程 ----------

def clean_env(config_dir):
    """給子行程的環境：不帶 Herdr 的格子身分（否則啟動掛鉤會改寫 Herdr 登記表），帳號用指定的或預設的。"""
    env = {k: v for k, v in os.environ.items() if not k.startswith("HERDR_")}
    env["HERDR_RESTORE_SKIP"] = "1"
    env.pop("CLAUDE_CONFIG_DIR", None)
    if config_dir:
        env["CLAUDE_CONFIG_DIR"] = config_dir
    for k in list(env):  # 這一包自己的設定不往下傳
        if k.startswith("JOBS_"):
            env.pop(k)
    return env


def model_label(m):
    """claude-haiku-5-5（可能帶日期或 [1m]）→ Haiku 5.5；簡稱 haiku → Haiku；認不得就原樣。"""
    mm = re.match(r"claude-([a-z]+)-(\d{1,2})(?:-(\d{1,2}))?(?!\d)", m or "")   # 跟 console_config.model_label 同一條規則
    if mm:
        return "%s %s" % (mm.group(1).capitalize(), ".".join(x for x in mm.groups()[1:] if x))
    return m.capitalize() if m in MODELS else (m or "不明")


# 12-14 總監裁決（讓操作者任選 AI 模型）：模型清單與檢查只有一份，在中控台 console_config.py。
def _models_cfg():
    try:
        cc = _import_console("console_config")
    except Exception:  # noqa: BLE001  中控台設定讀不到：退回這包自己的清單
        cc = None
    return cc if cc is not None and hasattr(cc, "model_problem") else None


def model_problem(m):
    """這個模型能不能用：可以回 None，不行回白話原因。"""
    cc = _models_cfg()
    if cc:
        return cc.model_problem(m)
    return None if m in MODELS else "模型只能選 %s" % "、".join(MODELS)


def model_list():
    cc = _models_cfg()
    return cc.models() if cc else list(MODELS)


def model_default():
    cc = _models_cfg()
    return cc.model_default() if cc else MODELS[0]


def model_custom_ok():
    cc = _models_cfg()
    return bool(cc and cc.model_custom_ok())


def _base(p):
    return os.path.basename(str(p or "").replace("\\", "/").rstrip("/")) or str(p or "")


# 每種工具：動詞代號（頁面把連續同一種合併成一行）、白話說法、被擋時的說法
_TOOLS = {
    "Read": ("read", "讀了檔案：%s", "讀「%s」"),
    "Write": ("write", "寫了檔案：%s", "寫「%s」"),
    "Edit": ("edit", "改了檔案：%s", "改「%s」"),
    "Glob": ("find", "找了檔案（%s）", "找檔案"),
    "Grep": ("grep", "搜尋了「%s」", "搜尋"),
}
_CMD_TOOLS = ("Bash", "PowerShell")


def describe(name, inp):
    """回 (動詞代號, 做了什麼的白話, 想做什麼的白話)。"""
    inp = inp if isinstance(inp, dict) else {}
    if name in _TOOLS:
        verb, done, want = _TOOLS[name]
        arg = _base(inp.get("file_path")) if verb in ("read", "write", "edit") else (inp.get("pattern") or "")
        if verb == "find" and arg.strip("*/\.") == "":  # 「*」「**/*」這種就是列出全部
            return verb, "列出了資料夾裡的檔案", want
        return verb, done % arg, (want % arg if "%s" in want else want)
    if name in _CMD_TOOLS:
        return "cmd", "執行了指令", "執行指令"
    if name in ("WebFetch", "WebSearch"):
        return "web", "上網查了資料", "上網查資料"
    return "other", "用了工具 %s" % name, "使用工具 %s" % name


def _raw(name, inp):
    return "%s %s" % (name, json.dumps(inp, ensure_ascii=False)[:600])


def _tool_error(text, tool):
    """工具出錯的原文 → (種類, 白話)。tool 是 (名稱, 輸入) 或 None。"""
    name, inp = tool or ("", {})
    want = describe(name, inp)[2] if name else "做一個動作"
    low = text.lower()
    if "outside" in low or "confines the file tools" in low:
        return "denied", "想%s，但它在這件工作的資料夾外面，被擋下來了" % want
    if "no such tool" in low or "is disabled" in low:
        return "denied", "想%s，但這件工作沒有這個權限，沒有執行" % want
    if "permission" in low or "haven't granted" in low or "not allowed" in low or "denied" in low:
        return "denied", "想%s，這需要有人按允許，已自動略過" % want
    if "does not exist" in low or "not found" in low or "no such file" in low:
        return "warn", "想%s，但檔案不存在" % want
    return "warn", "想%s，沒有成功" % want


NOT_LOGGED_IN = "這個帳號還沒登入，或登入已經過期。請到設定頁重新連接這個帳號，再送一次。"


BAD_MODEL = "這個模型用不了：「%s」可能不存在，或這個帳號不能用它。模型開工作時就定了，請換一個模型開新工作。"


def _bad_model(text):
    """claude 認不得模型時把英文錯誤當成回覆送出來（12-14 實測 2.1.346：There's an issue with the selected model (…)…）。"""
    return str(text or "").strip().lower().startswith("there's an issue with the selected model")


def _not_logged_in(text):
    return str(text or "").strip().lower().startswith(("not logged in", "invalid api key", "oauth token has expired"))


def simplify(e, ctx):
    """把 claude 的一個事件縮成頁面要顯示的幾行（白話；原文放 raw，頁面收在可以點開的小字裡）。
    ctx 是這一輪的暫存：tools 記工具編號 → (名稱, 輸入)，好讓出錯時說得出是想做什麼；denied 記這一輪是否已經顯示過被擋。"""
    t, st = e.get("type"), e.get("subtype")
    if t == "system" and st == "init":
        # 12-06 C8 驗收 G3：這一輪實際拿到的工具也記下來（驗收不用另外去抓子行程的指令列）
        tools = [str(x) for x in e.get("tools") or [] if isinstance(x, str)]
        return [{"kind": "start", "text": "工作階段開始，模型 %s" % model_label(e.get("model")), "session": e.get("session_id"), "raw": e.get("model"), "tools": tools}]
    if t == "assistant":
        out = []
        for c in (e.get("message") or {}).get("content") or []:
            if c.get("type") == "text" and c.get("text"):
                if _not_logged_in(c["text"]):  # claude 沒登入時把英文錯誤當成回覆送出來
                    ctx["login"] = True
                    out.append({"kind": "error", "text": NOT_LOGGED_IN, "raw": c["text"][:300]})
                elif _bad_model(c["text"]):
                    ctx["login"] = True   # 同一個旗子：這一輪算沒完成
                    mm = re.search(r"selected model \(([^)]{0,80})\)", c["text"])
                    out.append({"kind": "error", "text": BAD_MODEL % (mm.group(1) if mm else "這個模型"), "raw": c["text"][:300]})
                else:
                    out.append({"kind": "say", "text": c["text"]})
            elif c.get("type") == "tool_use":
                name, inp = c.get("name"), c.get("input")
                ctx["tools"][c.get("id")] = (name, inp)
                verb, done, _ = describe(name, inp)
                out.append({"kind": "act", "id": c.get("id"), "verb": verb, "text": done, "arg": _base((inp or {}).get("file_path")) if isinstance(inp, dict) and inp.get("file_path") else "", "raw": _raw(name, inp)})
        return out
    if t == "user":  # 工具結果只顯示出錯的（例如被擋下來）
        out = []
        content = (e.get("message") or {}).get("content")
        for c in content if isinstance(content, list) else []:
            if c.get("type") == "tool_result" and c.get("is_error"):
                body = c.get("content")
                if isinstance(body, list):
                    body = " ".join(x.get("text", "") for x in body if isinstance(x, dict))
                body = str(body or "")
                kind, text = _tool_error(body, ctx["tools"].get(c.get("tool_use_id")))
                ctx["denied"] = ctx["denied"] or kind == "denied"
                out.append({"kind": kind, "of": c.get("tool_use_id"), "text": text, "raw": body[:600]})  # of：頁面據此把那一行「做了」收回
        return out
    if t == "result":
        out = []
        if not ctx["denied"]:  # 前面已經逐一講過被擋的就不重複
            for d in e.get("permission_denials") or []:
                want = describe(d.get("tool_name"), d.get("tool_input"))[2]
                out.append({"kind": "denied", "text": "想%s，這件工作沒有這個權限，已略過" % want, "raw": json.dumps(d, ensure_ascii=False)[:600]})
        sec = (e.get("duration_ms") or 0) / 1000
        ok = st == "success" and not e.get("is_error")
        cost = e.get("total_cost_usd")
        if ctx.get("login"):
            ok = False
        rec = {"kind": "done" if ok else "error", "text": "這一輪結束（%s，%.1f 秒，%s 步）" % ("完成" if ok else "沒有完成", sec, e.get("num_turns")), "session": e.get("session_id")}
        if not ok:
            rec["raw"] = str(e.get("subtype")) + " " + str(e.get("result") or "")[:500]
        if isinstance(cost, (int, float)) and cost > 0:
            rec["cost"] = cost
        out.append(rec)
        return out
    return []


def claude_version(cmd):
    """回 (版本字串, 是否不低於測過的版本)；跑不起來回 (None, False)。"""
    if not cmd:
        return None, False
    try:
        r = subprocess.run(cmd + ["--version"], capture_output=True, timeout=30, env=clean_env(None), creationflags=_NO_WINDOW)
        text = r.stdout.decode("utf-8", "replace").strip()
    except (OSError, subprocess.SubprocessError):
        return None, False
    m = re.search(r"(\d+)\.(\d+)\.(\d+)", text)
    if not m:
        return text or None, False
    return text, tuple(int(x) for x in m.groups()) >= TESTED_VERSION


_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)  # Windows 上不跳黑視窗；其他系統為 0


class Jobs:
    def __init__(self, settings=None, store=None):
        self.s = settings or jobs_settings()
        self.store = store or FileStore(self.s["data_dir"])
        self.running = {}  # 工作id -> Popen（這個伺服器行程起的）
        self.lock = threading.Lock()
        with self.store.lock:  # 伺服器重開：上次沒跑完的不可能還在跑，標回閒置
            jobs = self.store.read_jobs()
            if any(j.get("state") == "busy" for j in jobs):
                for j in jobs:
                    if j.get("state") == "busy":
                        j["state"], j["pid"] = "idle", None
                self.store.write_jobs(jobs)

    # --- 清單 ---
    # 讀也要拿鎖：Windows 上有人正開著 jobs.json 讀，另一邊的 os.replace 會失敗而重試，狀態會晚好幾秒才寫進去（測試抓到過）
    def list(self):
        with self.store.lock:
            return self.store.read_jobs()

    def get(self, job_id):
        return next((j for j in self.list() if j["id"] == job_id), None)

    def _update(self, job_id, **kw):
        with self.store.lock:
            jobs = self.store.read_jobs()
            for j in jobs:
                if j["id"] == job_id:
                    j.update(kw)
                    j["updated_at"] = time.time()
            self.store.write_jobs(jobs)

    def _add_cost(self, job_id, cost):
        """累計這件工作花了多少（claude 每輪回報的美元估算）。"""
        with self.store.lock:
            jobs = self.store.read_jobs()
            for j in jobs:
                if j["id"] == job_id:
                    j["cost"] = round((j.get("cost") or 0) + cost, 6)
            self.store.write_jobs(jobs)

    def _log(self, job_id, rec):
        rec["at"] = time.time()
        with self.store.lock:
            self.store.append_log(job_id, rec)

    def log(self, job_id, after=0):
        with self.store.lock:
            lines = self.store.read_log(job_id)
        return {"total": len(lines), "lines": lines[after:]}

    # --- 檢查 ---
    def allowed_dir(self, path):
        """資料夾要存在、是絕對路徑、落在允許的根目錄底下。回 (真實路徑, 錯誤訊息)。"""
        if not path or not os.path.isabs(path):
            return None, "請填完整的資料夾路徑"
        real = os.path.realpath(path)
        if not os.path.isdir(real):
            return None, "資料夾不存在"
        # 工作資料夾不能包含（或位在）工作清單與中控台資料所在的地方：否則「可以改」的工作能改 jobs.json，
        # 把別件工作升權限或換掉要接續的對話（12-04 第一格的資安檢查提出）
        for prot in self._protected_dirs():
            if _under(prot, real) or _under(real, prot):
                return None, "這個資料夾包含中控台的程式、設定、金鑰、帳號登入資料或工作清單，不能當工作資料夾"
        cfg = os.environ.get("CONSOLE_CONFIG")  # 設定檔另外指定位置時：工作資料夾不能包含它
        if cfg and _under(os.path.realpath(cfg), real):
            return None, "這個資料夾包含中控台的設定檔，不能當工作資料夾"
        roots = current_roots(self.s)
        if not roots:
            return None, "還沒有專案資料夾：先到「第一次設定」加入要讓 AI 工作的資料夾"
        for root in roots:
            if _under(real, root):
                return real, None
        return None, "這個資料夾不在專案資料夾清單裡（可以用：%s）" % "、".join(roots)

    def _protected_dirs(self):
        """工作資料夾不能包含、也不能位在這些地方：「可以改」的工作會拿到改檔的工具，不能讓它碰到
        程式、設定、金鑰、帳號登入資料與工作清單（12-04 第一格資安檢查兩次提出）。"""
        home = os.path.expanduser("~")
        out = [self.store.dir, os.path.dirname(os.path.abspath(__file__)),  # 工作清單、jobs 程式本身
               os.path.join(home, ".claude"), os.path.join(home, ".codex"), os.environ.get("CLAUDE_CONFIG_DIR"),
               os.environ.get("SETUP_SECRETS_DIR")]
        if os.environ.get("APPDATA"):
            out.append(os.path.join(os.environ["APPDATA"], "GitHub CLI"))  # gh 的登入資料
        out += [d for _, d in self.s.get("accounts", []) if d]  # 各帳號的 claude 設定資料夾
        cdir = _console_dir()
        if cdir:  # 掛在中控台時：中控台程式與它的上一層（secrets、網站伺服器都在那）
            out += [cdir, os.path.dirname(cdir)]
        cc = sys.modules.get("console_config")
        if cc and hasattr(cc, "path"):
            try:
                out += [cc.path("secrets_dir", None), cc.path("tools_root", None)]
            except Exception:
                pass
        lib = sys.modules.get("console_lib")
        if lib and hasattr(lib, "remote_root"):  # 掛在中控台時：整個網站資料夾（各專案的 控制台\data 都在裡面）
            try:
                out.append(lib.remote_root())
            except Exception:
                pass
        return [os.path.realpath(os.path.expanduser(p)) for p in out if p]

    def job_problem(self, job):
        """send() 前重查從 jobs.json 讀回的值：檔案可能被改過。回問題說明或 None。"""
        if model_problem(job.get("model")):
            return "模型"
        if job.get("level", "read") not in LEVELS:
            return "權限"
        if job.get("account") and job["account"] not in [a[0] for a in self.s["accounts"]]:
            return "帳號"
        if job.get("session") and not UUID_RE.match(str(job["session"])):
            return "對話編號"
        if job.get("name") != clean_name(job.get("name")):
            return "名稱"
        return None

    # --- 動作 ---
    def config_dir(self, job):
        """這件工作用的帳號設定資料夾（舊工作沒記帳號就用預設帳號）。"""
        acc = dict(self.s["accounts"])
        return acc.get(job.get("account") or self.s["default_account"], acc.get(self.s["default_account"]))

    def open(self, name, cwd, model, level, account=None):
        real, err = self.allowed_dir(cwd)
        if err:
            return None, err
        model = model.strip() if isinstance(model, str) else model
        bad = model_problem(model)
        if bad:
            return None, bad
        if level not in LEVELS:
            return None, "權限只能選 %s" % "、".join(LEVELS)
        names = [a[0] for a in self.s["accounts"]]
        account = account or self.s["default_account"]
        if account not in names:
            return None, "帳號只能選 %s" % "、".join(names)
        now = time.time()
        job = {"id": uuid.uuid4().hex[:10], "name": clean_name(name), "cwd": real, "model": model, "level": level, "account": account,
               "session": None, "state": "idle", "pid": None, "opened_at": now, "updated_at": now}
        with self.store.lock:
            jobs = self.store.read_jobs()
            jobs.append(job)
            self.store.write_jobs(jobs)
        return job, None

    def send(self, job_id, text):
        """對一件工作送一句話。回 (http 狀態碼, 錯誤訊息)。"""
        text = (text or "").strip()
        job = self.get(job_id)
        if not job or not text:
            return 400, "缺工作或文字"
        if self.allowed_dir(job["cwd"])[1]:  # 開工作之後資料夾被移出清單，就不能再派事
            return 403, "這件工作的資料夾已經不在專案資料夾清單裡，不能再派事"
        bad = self.job_problem(job)
        if bad:
            return 403, "這件工作的紀錄被改過（%s不是允許的值），不能再派事；請重開一件工作" % bad
        if not self.s["claude"]:
            return 503, "找不到 Claude Code，請先安裝並登入"
        with self.lock:  # 同一段對話同時被兩個行程接回會把紀錄弄壞：一次只跑一輪
            if job_id in self.running:
                return 409, "這件工作還在跑，等它這一輪結束"
            self.running[job_id] = None
        self._update(job_id, state="busy")  # 送出當下就標成執行中，不等行程起來
        threading.Thread(target=self._run_turn, args=(job, text), daemon=True).start()
        return 200, None

    def stop(self, job_id):
        with self.lock:
            p = self.running.get(job_id)
        if p:
            p.terminate()
            self._log(job_id, {"kind": "error", "text": "已按停止，這一輪中斷"})
        return bool(p)

    def _args(self, job):
        tools = LEVELS[job.get("level", "read")]["tools"]
        # 權限要從這裡管死，不能只靠 --allowedTools：它只是「預先允許」，使用者自己的設定若放寬（例如預設自動模式、允許 Bash），
        # 清單外的工具照樣會跑（12-04 在開發用的電腦實測到）。所以：
        #   --restricted：不讀使用者與專案的設定檔（連帶不跑那些設定裡的掛鉤），檔案工具只能動工作資料夾，拒絕略過權限模式
        #   --tools：這一輪只有這幾個工具可用
        #   --permission-mode manual 加 --permission-prompts none：需要人按允許的一律自動拒絕
        #   --strict-mcp-config：不載入任何 MCP 伺服器（否則帳號上的外部連線工具可能出現在工作裡）
        a = self.s["claude"] + ["-p", "--output-format", "stream-json", "--verbose", "--model", job["model"],
                                "--restricted", "--tools", tools.replace(" ", ","), "--allowedTools", tools,
                                "--permission-mode", "manual", "--permission-prompts", "none", "--strict-mcp-config", "--append-system-prompt", PLAIN_PROMPT, "--name", job["name"]]
        if job.get("session"):
            a += ["--resume", job["session"]]
        return a

    def _run_turn(self, job, text):
        jid = job["id"]
        self._log(jid, {"kind": "you", "text": text})
        try:
            p = subprocess.Popen(self._args(job), cwd=job["cwd"], env=clean_env(self.config_dir(job)), stdin=subprocess.PIPE,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=_NO_WINDOW)
        except OSError as ex:
            self._log(jid, {"kind": "error", "text": "Claude Code 啟動不了", "raw": str(ex)})
            self._update(jid, state="error", pid=None)
            with self.lock:
                self.running.pop(jid, None)
            return
        with self.lock:
            self.running[jid] = p
        self._update(jid, state="busy", pid=p.pid)
        err_buf = []
        t_err = threading.Thread(target=lambda: err_buf.append(p.stderr.read()), daemon=True)
        t_err.start()  # 錯誤輸出另開執行緒讀，免得塞滿卡住
        try:
            p.stdin.write(text.encode("utf-8"))  # 文字走標準輸入，不放命令列（中文與引號不會壞）
            p.stdin.close()
        except OSError:
            pass
        ended, ctx = False, {"tools": {}, "denied": False}
        for raw in p.stdout:
            try:
                e = json.loads(raw.decode("utf-8", "replace"))
            except ValueError:
                continue
            for rec in simplify(e, ctx):
                if rec.get("session"):
                    self._update(jid, session=rec["session"])
                if rec.get("cost"):
                    self._add_cost(jid, rec["cost"])
                if rec["kind"] in ("done", "error"):
                    ended = True
                self._log(jid, rec)
        code = p.wait()
        t_err.join(5)
        err = (err_buf[0] if err_buf else b"").decode("utf-8", "replace").strip()
        if code != 0 and not ended:
            self._log(jid, {"kind": "error", "text": "這一輪沒有正常結束", "raw": ("結束碼 %s %s" % (code, err[:500])).strip()})
        # 先寫狀態再從執行表拿掉：反過來的話，中間那一瞬間清單會被當成「上次異常結束」而顯示閒置（測試抓到過）
        self._update(jid, state="idle" if code == 0 else "error", pid=None)
        with self.lock:
            self.running.pop(jid, None)
