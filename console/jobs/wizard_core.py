# 首次啟動精靈的底層（C8，12-05；本人 12-05 01:45 通過示意）。頁面在 wizard.html，網址掛在 setup_api 的 /__setup/wizard*。
# 四步：1 檢查服務 2 專案資料夾 3 指派權限（寫橋樑角色表） 4 開格（橋樑開常駐格、試傳一句）。
# 規矩：
#   - 只檢查與引導。登入、同意條款、信任資料夾、放金鑰一律使用者本人做；這裡不代填、不改 Claude／Codex 的全域設定、不下載。
#   - 登入狀態只留「已登入／未登入」：狀態指令的輸出只看結束碼或 loggedIn 這一個布林，信箱、權杖片段一律不帶出來。
#   - 金鑰資料夾只判斷檔案在不在（os.path / listdir 的數量），絕不打開金鑰檔。
#   - 寫入（略過、角色表、開格、試傳）只在格子後端是 bridge 時才做；其他後端（例如 herdr）整頁只能唯讀檢查。
import html, json, os, re, sys, threading, time, urllib.error, urllib.request

import jobs_core, setup_core

VER = re.compile(r"\d+\.\d+(?:\.\d+)?")
LEVELS = ("read", "dev", "full")
LEVEL_NAME = {"read": "只看", "dev": "開發（限工作資料夾）", "full": "全開"}
WHO = ("claude", "codex")
ROLE_NAME = re.compile(r"^[^\x00-\x1f/\\:*?\"<>|]{1,20}$")
_lock = threading.Lock()

# 每一項：id、必要與否、名稱、副標、怎麼接（本人照做的步驟，<me> 標本人要做的）
ITEMS = [
    {"id": "py", "must": True, "name": "Python 與相依套件", "sub": "中控台本身靠它跑"},
    {"id": "claude", "must": True, "name": "Claude Code", "sub": "開格、派事都靠它"},
    {"id": "folder", "must": True, "name": "專案資料夾位置", "sub": "AI 只能在這些資料夾裡工作"},
    {"id": "codex", "must": False, "name": "Codex", "sub": "OpenAI 的程式助手"},
    {"id": "remote", "must": False, "name": "遠端連線", "sub": "用手機或別台電腦連回來"},
    {"id": "comfy", "must": False, "name": "顯示卡產圖（ComfyUI）", "sub": "產圖管線用"},
    {"id": "gh", "must": False, "name": "GitHub", "sub": "程式版本與修改請求"},
    {"id": "linear", "must": False, "name": "Linear", "sub": "工單"},
    {"id": "social", "must": False, "name": "社群發文", "sub": "X、Threads、Discord 等"},
    {"id": "keys", "must": False, "name": "金鑰資料夾位置", "sub": "所有金鑰只放這裡"},
]
HOW = {
    "py": ["到 python.org 裝 3.10 以上的 64 位元版，安裝時勾 Add python.exe to PATH。",
           "缺套件時，<me>由你本人</me>在終端進到橋樑資料夾，打 <code>.venv\\Scripts\\python -m pip install -r requirements.txt</code>（精靈不替你下載）。",
           "做完回這裡按「重新檢查」。"],
    "claude": ["還沒裝：照 Claude Code 官方說明安裝（精靈不替你下載）。",
               "開一個終端（開始功能表打 PowerShell），<me>由你本人</me>輸入 <code>claude</code>，照畫面登入並同意條款。",
               "登入完關掉那個終端，回這裡按「重新檢查」。"],
    "folder": ["在下一步「專案資料夾」貼上資料夾完整路徑即可。"],
    "codex": ["還沒裝：照 Codex 官方說明安裝。",
              "開一個終端，<me>由你本人</me>輸入 <code>codex</code>，選「用 ChatGPT 登入」並在瀏覽器完成。",
              "回這裡按「重新檢查」。沒有也沒關係：程式格可以改用 Claude。"],
    "remote": ["要用手機連回來才需要。",
               "在設定檔填 web.public_url（對外網址）與 owner.email（允許登入的信箱）；網域服務的登入由你本人做。",
               "在那之前，中控台只接受這台電腦自己開的瀏覽器。"],
    "comfy": ["先自己安裝並啟動 ComfyUI（預設網址 http://127.0.0.1:8188）。",
              "網址不同的話在設定檔 gpus.list 改。回這裡按「重新檢查」。"],
    "gh": ["還沒裝：照 GitHub CLI 官方說明安裝。",
           "<me>由你本人</me>在終端打 <code>gh auth login</code> 登入。回這裡按「重新檢查」。"],
    "linear": ["到 Linear 網站「Settings → API」<me>由你本人</me>建一把個人金鑰。",
               "把它存成金鑰資料夾裡的 <code>{linear_file}</code>（不要貼到任何對話或網頁上）。",
               "回這裡按「重新檢查」：只檢查檔案在不在，不讀出值。"],
    "social": ["每個平台的登入由你本人在官方頁面做；接好後在設定檔 integrations.social 列出平台名。",
               "發出去之前一律先進「待我處理」等你看。"],
    "keys": ["金鑰一律存成這個資料夾裡的文字檔，由你本人放。",
             "中控台與 AI 都不會把值顯示在畫面、訊息或檔案裡。"],
}


def _cc():
    return setup_core._cc()


def _cfg(key, default=None):
    cc = _cc()
    return cc.get(key, default) if cc else default


def writable():
    """寫入只在 bridge 模式；回 (可不可以, 原因)。"""
    cc = _cc()
    kind = cc.pane_backend() if cc and hasattr(cc, "pane_backend") else "jobs"
    if kind != "bridge":
        if kind == "jobs":   # 12-10 OSS（程式格二）：工作頁模式可以加專案資料夾與略過選用服務（folders_writable），角色表與開格是橋樑才有
            return False, "這台用工作頁模式：這裡可以檢查服務、加專案資料夾；角色表與開格是完整版（橋樑）才有，不用做。"
        return False, "這台的格子後端是 %s，精靈在這台只做唯讀檢查（略過、角色表、開格都不做）。" % kind
    return True, ""


def folders_writable():
    """專案資料夾的加、移除與略過選用服務：bridge 與工作頁模式（jobs）都可以；其他後端（herdr）唯讀。12-10 OSS（程式格二）：
    工作頁模式之前整頁唯讀，新裝好的使用者加不了資料夾，AI 視窗又叫他回精靈加，走不下去。"""
    cc = _cc()
    kind = cc.pane_backend() if cc and hasattr(cc, "pane_backend") else "jobs"
    return (True, "") if kind in ("bridge", "jobs") else writable()


def _ver(out):
    m = VER.search(out or "")
    return m.group(0) if m else ""


# ---------- 1. 檢查服務：每項一支，回 {st: on／wait／no／skip, detail} ----------

def _bridge_dir():
    d = _cfg("pane_backend.bridge_dir", "")
    return os.path.expanduser(str(d)) if d else None


def c_py():
    v = sys.version_info
    if v < (3, 10):
        return "no", "Python %d.%d 太舊，要 3.10 以上" % (v[0], v[1])
    base = "Python %d.%d.%d（%s 位元）" % (v[0], v[1], v[2], 64 if sys.maxsize > 2 ** 32 else 32)
    cc = _cc()
    if cc and hasattr(cc, "pane_backend") and cc.pane_backend() == "jobs":   # 12-10 OSS：工作頁模式不用橋樑，有這支 Python 就夠（之前標紅「沒裝」）
        return "on", base
    # 橋樑用的 Python：整包是 pane_backend.bridge_python（<包>\.venv\Scripts\python.exe）；沒寫就找 bridge_dir 底下的 .venv
    py = _cfg("pane_backend.bridge_python", "")
    if py:
        py = os.path.expanduser(str(py))
    else:
        bd = _bridge_dir()
        if not bd:
            return "no", base + "；設定檔沒有 pane_backend.bridge_python 或 bridge_dir，找不到橋樑用的 Python"
        py = os.path.join(bd, ".venv", "Scripts", "python.exe") if os.name == "nt" else os.path.join(bd, ".venv", "bin", "python")
    raw = os.environ.get("SETUP_CMDS")  # 測試用：換成假的檢查指令
    cmd = json.loads(raw).get("bridge_py") if raw else ([py] if os.path.isfile(py) else None)
    if not cmd:
        return "no", base + "；找不到橋樑用的 Python（虛擬環境 .venv 還沒建）"
    code, _ = setup_core._run(list(cmd) + ["-c", "import winpty, pyte, wcwidth"], setup_core._env())
    if code != 0:
        return "no", base + "；橋樑缺套件（pywinpty、pyte、wcwidth）"
    return "on", base + "；橋樑的 pywinpty、pyte、wcwidth 已裝"


def c_claude():
    cmd = setup_core._exe("claude")
    if not cmd:
        return "no", "這台還沒裝 Claude Code"
    accounts, default = jobs_core._accounts()
    cdir = dict(accounts).get(default)
    env = setup_core._env(cdir)
    _, out = setup_core._run(cmd + ["--version"], env)
    ver = _ver(out)
    code, out = setup_core._run(cmd + ["auth", "status"], env)
    try:
        logged = bool(json.loads(out).get("loggedIn"))  # 只取這一個布林，其餘（信箱、組織）丟掉
    except (ValueError, AttributeError):
        logged = False
    out = None
    head = "已安裝" + (" " + ver if ver else "")
    return ("on", head + "，已登入") if logged else ("wait", head + "，還沒登入")


def c_folder():
    fs = jobs_core.folders()
    ok = [f for f in fs if os.path.isdir(f.get("path") or "")]
    if not fs:
        return "no", "還沒設定"
    if not ok:
        return "no", "清單裡的 %d 個資料夾都找不到" % len(fs)
    return "on", "已設定 %d 個" % len(ok) + ("（另有 %d 個找不到）" % (len(fs) - len(ok)) if len(ok) < len(fs) else "")


def _login_only(exe, args, name):
    cmd = setup_core._exe(exe)
    if not cmd:
        return "no", "這台還沒裝 %s" % name
    env = setup_core._env()
    _, out = setup_core._run(cmd + ["--version"], env)
    ver = _ver(out)
    code, _ = setup_core._run(cmd + args, env)  # 只看結束碼，輸出（可能有帳號名）不留
    head = "已安裝" + (" " + ver if ver else "")
    return ("on", head + "，已登入") if code == 0 else ("wait", head + "，還沒登入")


def c_codex():
    return _login_only("codex", ["login", "status"], "Codex")


def c_gh():
    return _login_only("gh", ["auth", "status", "-h", "github.com"], "GitHub CLI（gh）")


def c_remote():
    url, mail = _cfg("web.public_url", ""), _cfg("owner.email", "")
    if url and mail:
        return "on", "已設定對外網址與允許登入的信箱"
    if url or mail:
        return "wait", "只設了%s，還缺%s" % (("對外網址", "允許登入的信箱") if url else ("允許登入的信箱", "對外網址"))
    return "no", "只在這台電腦用"


def _comfy_urls():
    lst = _cfg("gpus.list", []) or []
    urls = [str(x.get("url")) for x in lst if isinstance(x, dict) and str(x.get("url") or "").startswith("http")]
    return urls or [os.environ.get("WIZARD_COMFY_URL") or "http://127.0.0.1:8188"]


def c_comfy():
    url = _comfy_urls()[0].rstrip("/")
    if not re.match(r"^http://(127\.0\.0\.1|localhost)(:\d+)?$", url):
        return "no", "只檢查本機的 ComfyUI；設定的網址不是本機"
    try:
        with urllib.request.urlopen(url + "/system_stats", timeout=3) as r:
            d = json.loads(r.read().decode("utf-8"))
    except (OSError, ValueError, urllib.error.URLError):
        return "no", "沒偵測到 %s" % url
    gb = ""
    try:
        gb = "，顯示卡 %d GB" % round(d["devices"][0]["vram_total"] / 2 ** 30)
    except (KeyError, IndexError, TypeError, ValueError):
        pass
    return "on", "已偵測到 %s%s" % (url, gb)


def _secrets_dir():
    cc = _cc()
    if cc and cc.present():
        return cc.path("secrets_dir", None)
    return os.environ.get("SETUP_SECRETS_DIR")


def linear_file():
    return os.path.basename(str(_cfg("integrations.linear.key_file", "") or "linear.key"))


def c_linear():
    d = _secrets_dir()
    if not d:
        return "no", "還不知道金鑰資料夾在哪"
    if os.path.isfile(os.path.join(d, linear_file())):  # 只看在不在，不開檔
        return "on", "金鑰資料夾裡有 Linear 的金鑰檔"
    return "wait", "金鑰資料夾裡沒有 Linear 的金鑰檔（%s）" % linear_file()


def c_social():
    lst = [str(x) for x in (_cfg("integrations.social", []) or []) if x]
    return ("on", "已接上 %d 個平台" % len(lst)) if lst else ("no", "沒有接任何平台")


def c_keys():
    d = _secrets_dir()
    if not d:
        return "no", "設定檔沒有 paths.secrets_dir"
    if not os.path.isdir(d):
        return "no", "找不到 %s" % d
    n = sum(1 for x in os.listdir(d) if os.path.isfile(os.path.join(d, x)))  # 只數數量，不列檔名、不開檔
    return "on", "找到 %s，裡面有 %d 個檔（只顯示有沒有，不顯示內容）" % (d, n)


CHECK = {"py": c_py, "claude": c_claude, "folder": c_folder, "codex": c_codex, "remote": c_remote, "comfy": c_comfy,
         "gh": c_gh, "linear": c_linear, "social": c_social, "keys": c_keys}


def skipped():
    return [x for x in (_cfg("wizard.skipped", []) or []) if x in CHECK]


def check_one(cid):
    it = next(i for i in ITEMS if i["id"] == cid)
    try:
        st, detail = CHECK[cid]()
    except Exception as e:  # 單項壞掉不拖垮整頁
        st, detail = "no", "檢查失敗：%s" % type(e).__name__
    skip = (not it["must"]) and cid in skipped()
    how = [h.replace("{linear_file}", html.escape(linear_file())) for h in HOW[cid]]  # 怎麼接是 HTML（有 <code>），檔名來自設定檔要跳脫
    return dict(it, st=st, detail=detail, skipped=skip, shown="skip" if skip and st != "on" else st, how=how,
                checked=time.strftime("%H:%M:%S"))


def check_all(ids=None):
    ids = [i["id"] for i in ITEMS if not ids or i["id"] in ids]
    out = {}
    ts = [threading.Thread(target=lambda c=c: out.__setitem__(c, check_one(c))) for c in ids]
    for t in ts:
        t.start()
    for t in ts:
        t.join(60)
    return [out[c] for c in ids if c in out]


def set_skip(cid, skip):
    ok, why = writable()
    if not ok:
        return why
    it = next((i for i in ITEMS if i["id"] == cid), None)
    if not it or it["must"]:
        return "這一項不能略過"
    with _lock:
        cur = skipped()
        new = sorted(set(cur) | {cid}) if skip else [x for x in cur if x != cid]
        _cc().write({"wizard": {"skipped": new}})
    return None


# ---------- 3. 指派權限：讀寫橋樑角色表 ----------

DEFAULT_ROLES = [
    {"name": "企劃", "identity": "派工、驗收、回報", "who": "claude", "level": "dev", "boss": "本人", "autostart": True},
    # 12-06 C4 G9：預設一律用 Claude；這台有 Codex 也只列出來讓使用者自己選，不自動指派
    {"name": "程式", "identity": "寫程式、跑測試", "who": "claude", "level": "dev", "boss": "企劃", "autostart": True},
    {"name": "美術", "identity": "產圖、整理素材", "who": "claude", "level": "dev", "boss": "企劃", "autostart": False},
    {"name": "社群", "identity": "寫貼文草稿（發出前給你看）", "who": "claude", "level": "read", "boss": "企劃", "autostart": False},
]


def roles_file():
    f = _cfg("pane_backend.bridge_roles_file", "")
    if f:
        return os.path.expanduser(str(f))
    bh = _cfg("pane_backend.bridge_home", "")  # 整包：<包>\資料\橋樑（同 BRIDGE_HOME），角色表在它底下
    if bh:
        return os.path.join(os.path.expanduser(str(bh)), "roles.json")
    bd = _bridge_dir()
    return os.path.join(bd, "roles.json") if bd else None


def _profile_dir():
    """Windows 使用者資料夾（Codex 這類程式不看 USERPROFILE，用的是這一個）。"""
    if os.name == "nt":
        try:
            import ctypes
            guid = (ctypes.c_byte * 16)(*__import__("uuid").UUID("5E6C858F-0E22-4760-9AFE-EA3317B67173").bytes_le)
            out = ctypes.c_wchar_p()
            if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(guid), 0, None, ctypes.byref(out)) == 0:
                path = out.value
                ctypes.windll.ole32.CoTaskMemFree(out)
                return path
        except Exception:
            pass
    return os.path.expanduser("~")


def _bridge_settings():
    """橋樑設定（角色表旁邊的 bridge_settings.json）。讀不到回 {}。"""
    rf = roles_file()
    try:
        with open(os.path.join(os.path.dirname(rf), "bridge_settings.json"), encoding="utf-8-sig") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError, TypeError, AttributeError):
        return {}


def _bridge_env():
    """開格時橋樑會加的環境變數（bridge_settings.json 的 extra_env）。讀不到回 {}。"""
    ex = _bridge_settings().get("extra_env") or {}
    return {str(k): str(v) for k, v in ex.items()} if isinstance(ex, dict) else {}


def _account_rule():
    """橋樑那份開格帳號規則（console\\bridge\\account_rule.py）：精靈第 3 步跟橋樑開格用同一段程式（12-07 總監）。"""
    import importlib.util
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "bridge", "account_rule.py")
    spec = importlib.util.spec_from_file_location("account_rule_for_wizard", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def account_info(raw, rule=None, st=None):
    """一個角色表帳號欄（原樣，不先整理）在 Claude 格、Codex 格各會怎樣：{"claude": {"label", "opens", "codex_shared"}, "codex": {…}}。
    判斷全由橋樑的 account_rule.resolve 做（12-07 第五輪：頁面不整理字串、不查表，只照這裡的結果顯示）。不回資料夾位置。"""
    rule = rule or _account_rule()
    st = _bridge_settings() if st is None else st
    out = {}
    for k in ("claude", "codex"):
        x = rule.resolve(k, raw, st)
        out[k] = {"label": x["label"], "opens": bool(x["opens"]), "codex_shared": k == "codex" and x["label"] == rule.NO_LIST}
    return out


def blank_effect(who, rule=None):
    """沒寫帳號的 who 格開格時會怎樣，接在「等於沒寫帳號」後面的半句（第七輪：總監要一句順的白話，不再把畫面標籤原樣接上）。
    只照 account_info 的結果改寫，不自己判斷。PowerShell 格不用帳號，回 ""。"""
    if who not in ("claude", "codex"):
        return ""
    rule = rule or _account_rule()
    x = account_info("", rule)[who]
    if x["opens"]:
        lab = x["label"]
        return "，開格時用%s" % (lab if lab in (rule.NO_LIST, rule.SET_DIR) else "預設帳號「%s」" % lab)
    if x["label"] == rule.NO_DEFAULT:
        # 第八輪（功能格C 第七輪重測）：預設帳號只指給另一種格（default_account 寫成字串時只管 Claude 格）時，要說沒指定給這種格
        other = "codex" if who == "claude" else "claude"
        if rule.default_name(other, _bridge_settings()):
            return "；沒指定 %s 格的預設帳號，這一格不會開" % ("Claude" if who == "claude" else "Codex")
        return "；帳號名單也沒指定預設帳號，這一格不會開"
    return "；%s，這一格不會開" % x["label"].replace("：不會開", "")


def account_plan(rows=None):
    """開格前要讓使用者看清楚每一格會用哪個帳號（12-06 C4 G9；12-07 跟橋樑開格同一段規則，總監定）。
    不看網站自己的 CLAUDE_CONFIG_DIR、CODEX_HOME（橋樑開格也不沿用），只回帳號名稱與規則算出來的字，不回資料夾位置。
    回 {"blank": 沒寫帳號的格（頁面新加的列）的 account_info}。角色表讀來的列各自帶 _acct（load_roles 算好）。"""
    return {"blank": account_info("")}


def role_account(row, plan=None):
    """某一列角色開格會用的帳號（顯示的字, 會不會開）：跟頁面同一個取法（列上有 _acct 用它，沒有就用 blank）（測試用）。
    測試直接給 account 的列沒有 _acct 時，照伺服器的算法現算。"""
    row = row or {}
    who = row.get("who") or "claude"
    if isinstance(row.get("_acct"), dict):
        x = row["_acct"][who]
    elif row.get("account") not in (None, ""):
        x = account_info(row.get("account"))[who]
    else:
        x = (plan or account_plan())["blank"][who]
    return x["label"], x["opens"]


def allow_full():
    """全開預設關：要本人先在設定把 security.allow_full 打開。"""
    return _cfg("security.allow_full", False) is True


def _read_roles_file():
    p = roles_file()
    if not p or not os.path.isfile(p):
        return None
    with open(p, encoding="utf-8-sig") as f:
        d = json.load(f)
    return d if isinstance(d, dict) else None


def load_roles():
    """頁面用的角色清單。角色表還沒有就給預設四個（企劃、程式、美術、社群）。"""
    try:
        d = _read_roles_file()
    except (OSError, ValueError):
        d = None
    folders = jobs_core.folders()
    if not d or not isinstance(d.get("roles"), dict) or not d["roles"]:
        f0 = folders[0]["path"] if folders else ""
        return [dict(r, cwd=f0) for r in DEFAULT_ROLES], False
    out = []
    try:
        rule, st = _account_rule(), _bridge_settings()
    except Exception:  # noqa: BLE001
        rule = st = None
    for key, r in d["roles"].items():
        if not isinstance(r, dict) or r.get("kind") == "shell":
            continue
        out.append({"name": r.get("name", key), "identity": r.get("identity", ""), "who": r.get("kind", "claude"),
                    "level": "full" if r.get("full") else r.get("level", "read"), "boss": r.get("boss", "本人"),
                    "cwd": r.get("cwd", ""), "autostart": bool(r.get("autostart")), "account": str(r.get("account") or ""),
                    "_keep": True,   # 從角色表讀來的列：存檔時沿用原本的其他欄位（帳號、排程等）；頁面上新加的列沒有這個記號
                    "_acct": account_info(r.get("account"), rule, st) if rule else None})   # 12-07 第五輪：伺服器逐列算好，頁面只照著顯示
    return out, True


def save_roles(rows, codex_ok, notes=None):
    """驗過再寫角色表。回錯誤或 None。原本角色表的其他欄位（排程、notes、model、remind_minutes）照留；寫之前先留一份備份。"""
    ok, why = writable()
    if not ok:
        return why
    p = roles_file()
    if not p:
        return "設定檔沒有 pane_backend.bridge_roles_file 或 bridge_dir，不知道角色表放哪"
    if not isinstance(rows, list) or not rows:
        return "至少要有一個角色"
    folders = {os.path.normcase(os.path.realpath(f["path"])): f for f in jobs_core.folders()}
    names = [str(r.get("name") or "").strip() for r in rows if isinstance(r, dict)]
    if len(names) != len(rows) or len(set(names)) != len(names):
        return "角色名不能空白或重複"
    for r, n in zip(rows, names):
        if not ROLE_NAME.match(n) or n == "本人":
            return "角色名「%s」不行（1 到 20 個字，不含 / \\ : * ? \" < > |，也不能叫本人）" % n
        if r.get("who") not in WHO:
            return "「%s」由誰來做只能選 Claude 或 Codex" % n
        if r.get("who") == "codex" and not codex_ok:
            return "Codex 還沒接上，「%s」先改由 Claude 做" % n
        if r.get("level") not in LEVELS:
            return "「%s」的權限不對" % n
        if r.get("level") == "full" and not allow_full():
            return "「%s」選了全開，但設定裡「允許全開」沒打開（要本人先在設定打開）" % n
        if r.get("boss") not in ["本人"] + [x for x in names if x != n]:
            return "「%s」的上級要選本人或別的角色" % n
        if os.path.normcase(os.path.realpath(str(r.get("cwd") or ""))) not in folders:
            return "「%s」的工作資料夾要從專案資料夾清單裡選" % n
    try:
        old = _read_roles_file() or {}
    except (OSError, ValueError):
        return "現在的角色表讀不懂，先不覆蓋（請本人看一下 %s）" % p
    keep = old.get("roles") if isinstance(old.get("roles"), dict) else {}
    rule = _account_rule()
    for n in names:   # 12-07 第五輪：沿用的帳號名稱在這裡整理一次（只用 account_rule 的定義），整理不了就擋下
        a = (keep.get(n) or {}).get("account") if isinstance(keep.get(n), dict) else None
        r = next(x for x, m in zip(rows, names) if m == n)
        if r.get("_keep") is not True or a in (None, ""):
            continue
        if not isinstance(a, str) or rule.name_problem(a):
            return "角色表裡「%s」的帳號名稱不對（%s），請本人在角色表改好再套用" % (n, rule.name_problem(a) if isinstance(a, str) else "不是文字")
    new = {}
    for r, n in zip(rows, names):
        f = folders[os.path.normcase(os.path.realpath(r["cwd"]))]
        # 12-07（功能格C 重測）：頁面上移除再用同名加回＝新角色，不沿用舊的帳號、排程等欄位（畫面顯示的就是實際存的）
        base = dict(keep.get(n) or {}) if r.get("_keep") is True else {}
        if isinstance(base.get("account"), str) and base["account"] != rule.clean_name(base["account"]):
            base["account"] = rule.clean_name(base["account"])
            if notes is not None and base["account"]:
                notes.append("「%s」的帳號名稱前後有看不見的字元（空白、BOM 之類），存的時候去掉了，現在是「%s」" % (n, base["account"]))
            elif notes is not None:   # 12-07 第六輪（功能格C 小事 1）：整個名稱都是看不見的字元，清掉後等於沒寫帳號；照沒寫帳號的規則告知會怎樣開
                notes.append("「%s」的帳號名稱只有看不見的字元（空白、BOM 之類），存的時候清掉了，現在等於沒寫帳號%s" % (n, blank_effect(r["who"], rule)))
        base.update({"name": n, "kind": r["who"], "cwd": f["path"], "level": "dev" if r["level"] == "full" else r["level"],
                     "project": f["name"], "identity": str(r.get("identity") or n)[:200], "boss": r["boss"],
                     "state": os.path.join(f["path"], "狀態", n + ".md"), "autostart": bool(r.get("autostart"))})
        if r["level"] == "full":
            base["full"] = True
        else:
            base.pop("full", None)
        new[n] = base
    for k, v in keep.items():  # 終端（shell）格不在精靈裡改，照留
        if isinstance(v, dict) and v.get("kind") == "shell" and k not in new:
            new[k] = v
    d = dict(old, roles=new)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    if os.path.isfile(p):
        with open(p, "rb") as f, open(p + time.strftime(".%m%d-%H%M%S.bak"), "wb") as g:
            g.write(f.read())
    tmp = p + ".%d.tmp" % os.getpid()
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(tmp, p)
    return None


# ---------- 4. 開格與試傳 ----------

def _console_key():
    """中控台鑰匙（讀清單、讀畫面、送一行字、開常駐格；不能按鍵、不能開任意格）。
    照橋樑的約定（dev-bridge e2b0ae8）：一律交給 pane_backend._console_key()——先讀環境變數 BRIDGE_CONSOLE_KEY（start.py 給，不落檔），
    沒有才讀設定的鑰匙檔。這一版的 pane_backend 還沒有這支時，照同一個順序自己做（含 bridge_home 底下的 state\console.key）。"""
    ek = os.environ.get("BRIDGE_CONSOLE_KEY", "").strip()
    if ek:
        return ek
    pb = jobs_core._import_console("pane_backend")
    if pb and hasattr(pb, "_console_key"):
        return pb._console_key()
    kf = _cfg("pane_backend.bridge_console_key_file", "")
    vk = _cfg("pane_backend.bridge_key_file", "")
    bh = _cfg("pane_backend.bridge_home", "")
    if not kf and vk:   # 12-07 後續：鑰匙資料夾（看板鑰匙所在的資料夾，正式環境在 secrets 底下）優先
        kf = os.path.join(os.path.dirname(os.path.expanduser(str(vk))), "console.key")
    if not kf and bh:
        kf = os.path.join(os.path.expanduser(str(bh)), "state", "console.key")
    if not kf:
        raise ValueError("設定檔沒有 pane_backend.bridge_key_file")
    with open(os.path.expanduser(str(kf)), encoding="utf-8") as f:
        return f.read().strip()


def _bridge(path, body=None, timeout=10):
    """回 (狀態碼, 內容)。連不上丟例外。"""
    url = str(_cfg("pane_backend.bridge_url", "http://127.0.0.1:8890")).rstrip("/")
    if not re.match(r"^http://(127\.0\.0\.1|localhost)(:\d+)?$", url):
        raise ValueError("橋樑網址只能是本機")
    data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url + path, data=data, method="POST" if data is not None else "GET",
                                 headers={"X-Console-Key": _console_key(), "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode("utf-8"))
        except ValueError:
            return e.code, {"error": "橋樑回 %d" % e.code}


SECRETISH = re.compile(r"\b(?:sk-[A-Za-z0-9_\-]{8,}|gh[pousr]_[A-Za-z0-9]{8,}|lin_api_[A-Za-z0-9]{8,}|[A-Za-z0-9_\-]{40,})\b")


def scrub(text):
    """畫面文字給頁面前遮掉信箱與像權杖的長字串。"""
    return SECRETISH.sub("＊＊＊", setup_core.EMAIL.sub("<信箱>", text or ""))


def start_resident():
    ok, why = writable()
    if not ok:
        return None, why
    try:
        code, d = _bridge("/api/start_resident", {}, timeout=60)
    except Exception as e:
        return None, "連不上橋樑（%s）：先確認橋樑有在跑" % type(e).__name__
    if code != 200:
        return None, "橋樑回 %s：%s" % (code, (d or {}).get("error", ""))
    return d.get("started") or [], None


def panes():
    """角色表裡的角色各自開到哪：id、狀態、最後幾行畫面（遮過）、是不是停在信任資料夾的問題。"""
    try:
        code, lst = _bridge("/api/panes")
    except Exception as e:
        return None, "連不上橋樑（%s）" % type(e).__name__
    if code != 200 or not isinstance(lst, list):
        return None, "橋樑回 %s" % code
    try:
        rnames = set(((_read_roles_file() or {}).get("roles") or {}).keys())
    except (OSError, ValueError):
        rnames = set()
    out = []
    for p in lst:
        if p.get("role") not in rnames:
            continue
        scr = ""
        try:
            c, r = _bridge("/api/read?pane=" + urllib.request.quote(p["id"]))
            scr = r.get("screen", "") if c == 200 else ""
        except Exception:
            pass
        lines = [x.rstrip() for x in scr.splitlines() if x.strip() and x.strip(" ─━│┃╭╮╰╯-")][-20:]  # 去掉框線，留最後 20 行
        out.append({"id": p["id"], "name": p.get("name"), "role": p.get("role"), "kind": p.get("kind"), "level": p.get("level"),
                    "state": p.get("state"), "trust": p.get("trust") is True,   # 第七輪：信任卡照橋樑的判斷（開格後、第一句話前），精靈不自己找字
                    # 第十輪：選單與「好了」都照橋樑送字用的同一個判斷（info 的 menu／input＝Pane.at_menu／at_prompt），精靈不自己找字。
                    # 停在輸入框才算好了：剛開的格畫面還是空的、橋樑也標「閒」，不能拿來試傳；舊橋樑沒有 input 欄位就一律不算好了
                    "menu": p.get("menu") is True,
                    "ready": p.get("state") == "閒" and p.get("input") is True,
                    "screen": scrub("\n".join(lines))})
    return out, None


TALK_MARK = "精靈測試"


def talk_text(pane_id, to):
    """試傳送的那一句。登記範本時用 talk_text("{task}", "{name}")：格號比對 {task}、角色名比對 {name}，兩邊同一個來源才會完全相符。"""
    return ("（%s，中控台精靈送的）請用傳話工具傳給格 %s：「%s：請只回一句『收到』」。等它回覆後，讀它的畫面確認，"
            "最後只回我一句「通了：%s說收到」。" % (TALK_MARK, pane_id, TALK_MARK, to))


def templates_for(roles):
    """第三步按「套用」時要登記到橋樑的系統訊息範本（總監 12-05：第一次設定不叫本人按核准卡）。
    = pane_backend.system_templates()（固定工作、看門；這一版 pane_backend 沒有就是空的）＋每個常駐角色一筆精靈試傳。
    橋樑只直送跟範本完全相符、送往那一格的字，其他照舊變卡。"""
    pb = jobs_core._import_console("pane_backend")
    out = []
    if pb and hasattr(pb, "system_templates"):
        try:
            out = list(pb.system_templates())
        except Exception:
            out = []
    names = [str(r.get("name") or "") for r in (roles or []) if isinstance(r, dict) and r.get("autostart")]
    for i, n in enumerate(x for x in names if x):
        out.append({"id": "wizard-try-%d" % (i + 1), "kind": "精靈試傳", "to": n, "text": talk_text("{task}", "{name}")})
    return out


def register_templates(roles):
    """把範本送去橋樑登記。回 ({"n": 筆數, "card": 範本卡號或空}, 錯誤)。
    橋樑 7e1729c 起：中控台送的範本回 202、變成一張「範本卡」，本人在橋樑頁看過全文按核准才生效（只留最新一張）；
    固定的字至少 15 個、變數最多 4 個，太寬的回 400。"""
    ok, why = writable()
    if not ok:
        return None, why
    lst = templates_for(roles)
    try:
        code, d = _bridge("/api/templates", {"templates": lst, "by": "精靈"})
    except Exception as e:
        return None, "連不上橋樑（%s）" % type(e).__name__
    if code == 202:
        return {"n": len(lst), "card": str((d or {}).get("card") or "")}, None
    if code != 200:
        return None, (d or {}).get("error") or "橋樑回 %s" % code
    return {"n": len((d or {}).get("templates") or lst), "card": ""}, None


def templates_ok():
    """橋樑上已經生效的範本裡，有沒有精靈試傳（本人核准範本卡之後才會有）。查不到回 None。"""
    try:
        code, d = _bridge("/api/templates")
    except Exception:
        return None
    if code != 200 or not isinstance(d, list):
        return None
    return any(t.get("kind") == "精靈試傳" for t in d if isinstance(t, dict))


def talk(frm, to):
    """請 frm 格用傳話工具傳一句給 to 格、等回覆、讀回。回 (送出了沒, 錯誤)。結果由頁面輪詢 frm 的畫面看「通了」。"""
    ok, why = writable()
    if not ok:
        return None, why
    lst, err = panes()
    if err:
        return None, err
    a = next((p for p in lst if p["role"] == frm), None)
    b = next((p for p in lst if p["role"] == to), None)
    if not a or not b:
        return None, "兩格都要先開起來"
    text = talk_text(b["id"], to)
    try:
        code, d = _bridge("/api/say", {"pane": a["id"], "text": text, "from": "精靈"})
    except Exception as e:
        return None, "連不上橋樑（%s）" % type(e).__name__
    if code not in (200, 202):
        why = {403: "橋樑不讓中控台送這一格", 429: "待核准的卡太多或這小時送太多句，請先到橋樑頁處理"}.get(code, "橋樑回 %s" % code)
        return None, (d or {}).get("error") or why
    r = {"from": a["id"], "to": b["id"], "from_role": frm, "to_role": to, "expect": "通了：%s說收到" % to, "at": time.time()}
    if code == 200 and (d or {}).get("template"):
        r["template"] = str(d["template"])  # 跟第三步登記的範本完全相符：橋樑直送，不變卡
    if code == 202:  # 備援：範本沒登記到。中控台算最低層級：送給「只看」以上的格要先變成本人核准的卡（橋樑 b0f77b1），本人在橋樑頁按「核准送出」才會送
        r["card"] = str((d or {}).get("card") or "")
    _LAST_TALK.clear()
    _LAST_TALK.update(r)
    return r, None


_LAST_TALK = {}


def talk_state(lst):
    """最近一次試傳：等回覆中、通了、或超過四分鐘沒看到。頁面重新整理後也看得到結果。"""
    if not _LAST_TALK:
        return None
    a = next((p for p in lst if p["id"] == _LAST_TALK["from"]), None)
    scr = a["screen"] if a else ""
    if _LAST_TALK.get("card") and not _LAST_TALK.get("sent_at") and (TALK_MARK in scr or _LAST_TALK["expect"] in scr):
        _LAST_TALK["sent_at"] = time.time()  # 本人核准後這句話才出現在格子畫面上；四分鐘從這時候起算
    if _LAST_TALK["expect"] in scr:
        _LAST_TALK["done"] = True
    if _LAST_TALK.get("done"):
        st = "ok"
    elif _LAST_TALK.get("card") and not _LAST_TALK.get("sent_at"):
        st = "card"  # 等本人到橋樑頁按「核准送出」，不算逾時
    else:
        st = "late" if time.time() - _LAST_TALK.get("sent_at", _LAST_TALK["at"]) > 240 else "wait"
    return {"state": st, "from_role": _LAST_TALK["from_role"], "to_role": _LAST_TALK["to_role"], "expect": _LAST_TALK["expect"],
            "card": _LAST_TALK.get("card", "")}
