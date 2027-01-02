"""這台電腦的中控台設定（C3 第一刀，12-04 程式格二）。

設定檔：console\\console_config.json（範本 console_config.example.json；環境變數 CONSOLE_CONFIG 可指到別處）。
規則：設定檔不存在或讀不懂時，每個查詢都回呼叫端給的預設值，原樣不動，所以沒有設定檔的電腦行為跟以前完全一樣。
設定檔存在時：paths 底下沒填的欄位用 TEMPLATES 推出來（例如只填 studio_root，projects_dir 就跟著變）。
路徑裡的 ~ 換成家目錄，{studio_root} 這類換成同一段的其他欄位。只用標準函式庫。
"""
import json
import os
import re
import secrets
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
CONFIG = os.environ.get("CONSOLE_CONFIG") or os.path.join(HERE, "console_config.json")

DEV_DEFAULTS = os.path.join(HERE, "dev_defaults.json")


def dev_get(key, default=None):
    """console\\dev_defaults.json 的一個欄位（這個檔只在開發用電腦，不進公開包）。沒有這個檔、讀不懂或沒這欄就回 default。
    12-09 不外流（總監裁決）：開發機專屬的位置與檔名不寫在程式裡。"""
    try:
        with open(DEV_DEFAULTS, encoding="utf-8-sig") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return default
    return d.get(key, default) if isinstance(d, dict) else default


def dev_root_or_none():
    """開發用電腦的工作室根資料夾（dev_defaults.json 的 studio_root）；別台沒有就回 None。"""
    v = dev_get("studio_root")
    return v if isinstance(v, str) and v.strip() else None


def dev_root():
    """沒有設定時的工作室根資料夾：開發機照 dev_defaults.json（行為跟以前一樣），別台是家目錄底下的 Studio。"""
    return dev_root_or_none() or os.path.join(os.path.expanduser("~"), "Studio")


# 設定檔存在、但某個路徑欄位沒填時用的值；等同這台電腦現在的位置。
TEMPLATES = {
    # 12-10 OSS-2：工作頁模式（pane_backend.kind=jobs）沒填時放使用者家目錄底下；herdr、橋樑照 dev_root（12-09）
    "studio_root": lambda: os.environ.get("STUDIO_ROOT") or (r"~\中控台工作室" if pane_backend() == "jobs" else dev_root()),
    "site_root": lambda: r"~\Downloads\遠端下載",
    "tools_root": lambda: os.path.dirname(HERE),
    "secrets_dir": lambda: r"{tools_root}\secrets",
    "projects_dir": lambda: r"{studio_root}\projects",
    "backup_dir": lambda: r"{studio_root}\backup",
    "archive_dir": lambda: r"{studio_root}\archive",
    "rejected_dir": lambda: r"{studio_root}\rejected",
}

_cache = {"mtime": None, "data": None}

# 12-06 同時寫入修正（總監派，功能格C 實測 100 輪 39 輪壞檔）：寫入整段拿跨行程鎖、暫存檔名不重複、換檔與讀取遇到瞬間佔用短暫重試。
READ_RETRY = 1.0      # 讀設定遇到換檔那一瞬間（Windows 回拒絕存取、或剛好讀到不完整）最多重試幾秒
REPLACE_RETRY = 3.0   # 換檔遇到別人正開著設定檔最多重試幾秒；仍失敗就回錯，原檔不動
LOCK_TIMEOUT = 10.0   # 等別的寫入者最多幾秒
STALE_TMP = 600       # 寫到一半被殺留下的暫存檔：超過這麼多秒，下次拿到鎖寫入時收掉
BUSY_MSG = "設定檔正被別的程式使用，請稍後再試"   # 給頁面與指令的白話（ConfigBusy 時用）


class ConfigBusy(OSError):
    """等不到設定檔的寫入鎖，或換檔一直被佔用；這次沒有寫，原檔沒動。"""


def _read_json_retry(path, retry, keep_missing=False, kind=dict):
    """讀 path 的 JSON（最外層要是 kind：預設物件，專案清單用 list）。拒絕存取或內容不完整時在 retry 秒內重試。
    檔案不在：keep_missing=True 時也重試（之前讀得到，可能剛好在換檔），否則立刻丟 FileNotFoundError。"""
    end = time.monotonic() + retry
    while True:
        try:
            with open(path, encoding="utf-8-sig") as f:
                d = json.load(f)
            if not isinstance(d, kind):
                raise ValueError("最外層不是%s" % ("物件" if kind is dict else "清單"))
            return d
        except FileNotFoundError:
            if not keep_missing or time.monotonic() > end:
                raise
        except (PermissionError, ValueError):
            if time.monotonic() > end:
                raise
        time.sleep(0.01)


def load():
    """設定檔內容（dict）；沒有檔案或讀不懂就回 None。讀不懂時在 stderr 說一次。
    換檔那一瞬間讀不到時短暫重試，不會回半份或空的設定。"""
    end = time.monotonic() + READ_RETRY
    while True:
        try:
            mt = os.path.getmtime(CONFIG)
            break
        except OSError:
            if _cache["data"] is None or time.monotonic() > end:
                _cache["mtime"], _cache["data"] = None, None
                return None
            time.sleep(0.01)
    if mt != _cache["mtime"]:
        try:
            d = _read_json_retry(CONFIG, max(0.0, end - time.monotonic()), keep_missing=_cache["data"] is not None)
        except (OSError, ValueError) as e:
            print("console_config.json 讀不懂，先照舊用預設值：%s" % e, file=sys.stderr)
            d = None
        _cache["mtime"], _cache["data"] = mt, d
    return _cache["data"]


def present():
    return load() is not None


def get(dotted, default=None):
    """依 "web.port" 這種點號路徑取值；沒有設定檔、沒這欄、或值是空字串/null 都回 default。"""
    cur = load()
    if cur is None:
        return default
    for part in dotted.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return default
        cur = cur[part]
    return default if cur is None or cur == "" else cur


def _expand(key, seen=()):
    if key in seen:
        raise ValueError("paths 互相參照成圈：%s" % " → ".join(seen + (key,)))
    raw = get("paths." + key)
    if not isinstance(raw, str):
        raw = TEMPLATES[key]() if key in TEMPLATES else None
    if raw is None:
        return None
    raw = re.sub(r"\{(\w+)\}", lambda m: _expand(m.group(1), seen + (key,)) or m.group(0), raw)
    return os.path.normpath(os.path.expanduser(raw))


def path(key, default):
    """paths.<key> 的絕對路徑。沒有設定檔時原樣回 default（連斜線方向都不動）。"""
    if not present():
        return default
    return _expand(key) or default


# 12-07 網站根目錄檢查（總監派；程式格二重測發現寫錯時各支靜默用錯）：寫了 paths.site_root 就一定要過這條規則，
# 不過就停下說原因，不自己建資料夾、不退回舊位置。site_paths、console_lib、studio_init、投遞、看門程式、8001 都用這一條。
# 之後架構格的 path_guard 合進正式後，「是不是一般本機路徑」那段可以換成它（現在先自己寫，規則一樣嚴）。
class SiteRootError(RuntimeError):
    """paths.site_root 寫了但不能用（原因在訊息裡）。"""


def _overlap(a, b):
    """a、b 是同一個資料夾，或一個在另一個底下。"""
    a, b = os.path.normcase(os.path.normpath(a)), os.path.normcase(os.path.normpath(b))
    try:
        c = os.path.commonpath([a, b])
    except ValueError:   # 不同磁碟
        return False
    return c in (a, b)


def _secret_dirs(extra=()):
    out = [os.path.join(os.path.dirname(HERE), "secrets")]   # 範本的位置（tools_root\secrets）一律算
    if present():
        s = _expand("secrets_dir")
        if s:
            out.append(s)
    out += [x for x in extra if isinstance(x, str) and x]
    return out


def site_root_problem(p, secrets_dirs=()):
    """網站根目錄 p（已展開 ~ 與 {參照}）能不能用：可以回 None，不行回一句原因。
    規則：完整的本機絕對路徑（含磁碟機代號）、已存在的資料夾、不是磁碟根、跟金鑰資料夾不重疊（不是它、不是它的上層或下層）。"""
    if not isinstance(p, str) or not p.strip():
        return "是空的或不是文字"
    if any(ord(ch) < 32 for ch in p):
        return "含控制字元"
    if not re.match(r"^[A-Za-z]:[\\/]", p) or ":" in p[2:]:
        return "不是完整的本機絕對路徑（要像 E:\\工作室\\webroot；不收相對路徑、只寫磁碟機、網路路徑、\\\\?\\ 開頭）：%s" % p[:160]
    ap = os.path.normpath(p)
    if not os.path.isdir(ap):
        return "資料夾不存在或不是資料夾（不會自動建立）：%s" % ap[:160]
    real = os.path.realpath(ap)
    if not re.match(r"^[A-Za-z]:\\", real):
        return "實際位置不在本機磁碟：%s" % real[:160]
    for q in (ap, real):
        if not os.path.splitdrive(q)[1].strip("\\/"):
            return "是磁碟根（整顆磁碟都會被網站看到）：%s" % q[:160]
    for s in _secret_dirs(secrets_dirs):
        for sv in {os.path.normpath(s), os.path.realpath(s)}:
            for q in (ap, real):
                if _overlap(q, sv):
                    return "跟金鑰資料夾重疊（%s 是 %s 本身、上層或下層），網站會把金鑰列出來" % (q[:160], sv[:160])
    return None


_site_ok = {}   # 同一個值檢查過就記 30 秒，remote_root() 很常被叫
SITE_OK_TTL = 30.0


def site_root(default):
    """網站根目錄。paths.site_root 沒寫（或沒有設定檔、設定檔讀不懂）＝照舊回 path("site_root", default)，不檢查，行為跟以前一樣；
    寫了就要過 site_root_problem，不過丟 SiteRootError。
    12-07 總監：寫了空字串 "" 也算寫了，停下（get() 把空字串當沒寫，這裡另外看原始值）；null 跟投遞程式一樣算沒寫。"""
    raw = get("paths.site_root")
    d = load()
    pd = d.get("paths") if isinstance(d, dict) else None
    if isinstance(pd, dict) and isinstance(pd.get("site_root"), str) and not pd["site_root"].strip():
        raise SiteRootError("console_config.json 的 paths.site_root 不能用：site_root 寫了空值"
                            "（要用原本的位置就整欄拿掉，要換位置就寫完整路徑）")
    if raw is None:
        return path("site_root", default)
    if not isinstance(raw, str):
        raise SiteRootError("console_config.json 的 paths.site_root 不能用：不是文字")
    p = _expand("site_root")
    hit = _site_ok.get(p)
    if hit is None or time.monotonic() - hit[0] > SITE_OK_TTL:
        hit = (time.monotonic(), site_root_problem(p))
        _site_ok[p] = hit
    if hit[1]:
        raise SiteRootError("console_config.json 的 paths.site_root 不能用：%s" % hit[1])
    return p


def site_file(default, *parts):
    """網站根目錄底下的檔案。沒有設定檔時原樣回 default；有設定檔時：環境變數 CONSOLE_ROOT > paths.site_root。"""
    if not present():
        return default
    return os.path.join(os.environ.get("CONSOLE_ROOT") or site_root(default), *parts)


def director():
    """網站上總監資料夾的名字（roles.director，預設「總監」）。"""
    return get("roles.director", "總監")


def snap_prefix(projects_dir):
    """快照裡專案資料夾的相對前綴：E:\\工作室\\projects → "E/工作室/projects/"。"""
    drive, rest = os.path.splitdrive(os.path.normpath(projects_dir))
    return (drive.rstrip(":") + rest.replace("\\", "/")).strip("/") + "/"


def secret_file(name, default):
    """金鑰檔的完整路徑（只給位置，不讀內容）。沒有設定檔時原樣回 default。"""
    if not present():
        return default
    return os.path.join(path("secrets_dir", os.path.dirname(default)), name)


def enabled(section, default=True):
    """integrations.<section>.enabled；沒有設定檔或沒寫時回 default。"""
    v = get("integrations.%s.enabled" % section)
    return default if v is None else bool(v)


_locks_guard = threading.Lock()
_locks = {}   # 設定檔路徑 → {"rlock": 同一行程裡各執行緒排隊用, "depth": 重入層數, "f": 鎖檔}


class _ConfigLock:
    """寫設定檔用的鎖：同一行程的執行緒先排隊（RLock，可重入），再拿跨行程鎖＝<設定檔>.lock 的第一個位元組
    （做法同 console_lib.DataLock、console_template 的專案鎖）。拿著鎖的行程被殺掉時，系統會自己放開。"""

    def __init__(self, path, timeout=None):
        self.key = os.path.normcase(os.path.abspath(path))
        self.timeout = LOCK_TIMEOUT if timeout is None else timeout
        with _locks_guard:
            self.st = _locks.setdefault(self.key, {"rlock": threading.RLock(), "depth": 0, "f": None})

    def __enter__(self):
        st, end = self.st, time.monotonic() + self.timeout
        if not st["rlock"].acquire(timeout=self.timeout):
            raise ConfigBusy("設定檔正被別的寫入佔著，等了 %d 秒還沒好，這次沒有寫" % self.timeout)
        try:
            if st["depth"] == 0:
                f = open(self.key + ".lock", "a+b")
                while True:
                    try:
                        self._lock(f, True)
                        break
                    except OSError:
                        if time.monotonic() > end:
                            f.close()
                            raise ConfigBusy("設定檔正被別的程式寫入，等了 %d 秒還沒好，這次沒有寫" % self.timeout)
                        time.sleep(0.02)
                st["f"] = f
            st["depth"] += 1
        except BaseException:
            st["rlock"].release()
            raise
        return self

    def __exit__(self, *exc):
        st = self.st
        try:
            st["depth"] -= 1
            if st["depth"] == 0:
                f, st["f"] = st["f"], None
                try:
                    self._lock(f, False)
                except OSError:
                    pass
                f.close()
        finally:
            st["rlock"].release()

    @staticmethod
    def _lock(f, on):
        if os.name == "nt":
            import msvcrt
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK if on else msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(f.fileno(), (fcntl.LOCK_EX | fcntl.LOCK_NB) if on else fcntl.LOCK_UN)


def _dump_atomic(path, obj):
    """先寫暫存檔（檔名帶行程號與亂數，不會跟別人撞）再換名。換名遇到別人開著時短暫重試；
    仍失敗就丟 ConfigBusy，暫存檔收掉，原檔一字不動。"""
    tmp = "%s.%d.%s.tmp" % (path, os.getpid(), secrets.token_hex(4))
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False, indent=1)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        end = time.monotonic() + REPLACE_RETRY
        while True:
            try:
                os.replace(tmp, path)
                return
            except PermissionError:
                if time.monotonic() > end:
                    raise ConfigBusy("設定檔一直被別的程式開著（%.1f 秒），換不過去，這次沒有寫，原檔沒動" % REPLACE_RETRY)
                time.sleep(0.02)
    except BaseException:
        try:
            if os.path.exists(tmp):
                os.remove(tmp)   # 只收這次自己寫的暫存檔（同 console_lib.write_json）
        except OSError:
            pass
        raise


def _sweep_tmp(path):
    """收掉寫到一半被殺留下的暫存檔：只認這支程式自己的命名（<設定檔名>.<行程號>.<8 個十六進位>.tmp，
    以及舊版的 <設定檔名>.<行程號>.tmp），而且最後修改超過 STALE_TMP 秒。在寫入鎖裡呼叫，不會收到別人正在寫的。"""
    d, base = os.path.split(os.path.abspath(path))
    pat = re.compile(r"^%s\.\d+(?:\.[0-9a-f]{8})?\.tmp$" % re.escape(base), re.I)
    try:
        names = os.listdir(d)
    except OSError:
        return []
    out, now = [], time.time()
    for n in names:
        p = os.path.join(d, n)
        try:
            if pat.match(n) and os.path.isfile(p) and not os.path.islink(p) and now - os.path.getmtime(p) > STALE_TMP:
                os.remove(p)
                out.append(n)
        except OSError:
            pass
    return out


def update_json(path, fn, empty=dict):
    """任何一個 JSON 檔的「拿著鎖讀、改、寫回」（設定檔、網站的 控制台\\projects.json 都走這裡）：
    同一把跨行程鎖（<檔>.lock）、暫存檔名帶行程號與亂數、換檔遇佔用重試、收自己留下的舊暫存。
    fn(目前內容) 回要存的內容（型別要跟 empty() 一樣）；回 None＝不用寫。沒有檔案時從 empty() 開始。
    檔案讀不懂丟 ValueError、等不到鎖或換不了檔丟 ConfigBusy，兩種都不覆蓋原檔。回傳存好（或沒改時目前）的內容。"""
    kind = type(empty())
    with _ConfigLock(path):
        _sweep_tmp(path)
        try:
            cur = _read_json_retry(path, READ_RETRY, kind=kind)
        except FileNotFoundError:
            cur = empty()
        new = fn(cur)
        if new is None:
            return cur
        if not isinstance(new, kind):
            raise ValueError("要存的內容最外層型別不對")
        _dump_atomic(path, new)
    return new


def update(fn, path=None):
    """讀出、改、寫回整段拿著鎖做：fn(目前內容的 dict) 回要存的 dict；回 None 代表不用寫。
    呼叫端在 fn 裡看的是鎖內最新的內容，不會讀到舊值再蓋掉別人剛寫的。沒有檔案時從 {"version": 1} 開始。
    檔案讀不懂（不是 JSON）時丟 ValueError，不覆蓋。等不到鎖或換不了檔丟 ConfigBusy（是 OSError），原檔沒動。
    回傳存好（或沒改時目前）的完整內容。"""
    path = path or CONFIG
    new = update_json(path, fn, empty=lambda: {"version": 1})
    if os.path.normcase(os.path.abspath(path)) == os.path.normcase(os.path.abspath(CONFIG)):
        _cache["mtime"] = None
    return new


def write(updates, path=None):
    """把 updates（dict，可巢狀）合併進設定檔再存回去；沒有檔案就新建。
    只改 updates 裡有的鍵，其他欄位原樣保留；值給 None 代表刪掉那一欄。整段在 update() 的鎖內，先寫暫存檔再換名，寫到一半不會壞檔。
    回傳存好的完整內容。安裝程式用：write({"owner": {"name": "…"}, "paths": {"studio_root": "…"}})。
    要「看了目前的值再決定怎麼改」（例如清單加一筆）時用 update(fn)，不要先 get() 再 write()。"""

    def merge(dst, src):
        for k, v in src.items():
            if v is None:
                dst.pop(k, None)
            elif isinstance(v, dict) and isinstance(dst.get(k), dict):
                merge(dst[k], v)
            else:
                dst[k] = v

    def fn(cur):
        merge(cur, updates)
        return cur

    return update(fn, path)


def owner_name():
    """本人的稱呼：owner.name；沒設定時是「本人」（公開包預設，總監 12-04 定）。"""
    return get("owner.name", "本人")


def pane_backend():
    """多 AI 視窗的底層：herdr、jobs 或 bridge（見 pane_backend.py）。沒有設定檔或沒寫時是 herdr（這台電腦現在的做法）。"""
    v = get("pane_backend.kind", "herdr")
    return v if v in ("herdr", "jobs", "bridge") else "herdr"


def moved_panes():
    """一格一格搬（12-22 總監）：Herdr 照開，這裡列的格改由橋樑開。pane_backend.moved＝{Herdr 格號: 橋樑角色名}。
    只在 herdr 模式有意義；沒寫、寫壞或其他模式都是空的，行為跟以前一樣。搬回來＝把那一筆拿掉。"""
    v = get("pane_backend.moved", {})
    if pane_backend() != "herdr" or not isinstance(v, dict):
        return {}
    return {str(k): str(x).strip() for k, x in v.items() if isinstance(x, str) and x.strip()}


def bridge_on():
    """這台有沒有在用橋樑：整台都用（bridge），或 herdr 模式下有搬過去的格。"""
    return pane_backend() == "bridge" or bool(moved_panes())


def provider():
    """AI 供應者：目前只有 claude（codex 只佔位，不實作）。"""
    return get("ai.provider", "claude")


# 12-14 總監裁決（讓操作者任選 AI 模型）：模型清單只有這一份，工作頁、AI 視窗、橋樑換模型都從這裡讀。
# 清單＝設定檔 ai.models；沒寫或寫壞就用下面四個。舊工作紀錄與舊版工作頁用的簡稱 haiku／sonnet／opus 照收。
# 清單外的名字：ai.allow_custom_model 不是 false 就收（使用者自己填型號），但名字只能是英文、數字和 . _ - [ ]，
# 第一個字不能是符號（它會當成命令列的一個參數傳給 AI 程式；別台用 npm 裝時參數會經過 cmd.exe，所以不收其他符號）。
MODELS_DEFAULT = ("claude-fable-5-2", "claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5")
MODEL_ALIASES = ("haiku", "sonnet", "opus")
MODEL_NAME_RE = re.compile(r"claude-([a-z]+)-(\d{1,2})(?:-(\d{1,2}))?(?!\d)")   # 版號最多兩位數，後面的八位數日期不算版號
MODEL_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._\[\]-]{0,63}$")


def models():
    """可選的模型清單（照設定檔的順序）。"""
    v = get("ai.models")
    if isinstance(v, list):
        out = [m.strip() for m in v if isinstance(m, str) and MODEL_RE.match(m.strip())]
        if out:
            return list(dict.fromkeys(out))
    return list(MODELS_DEFAULT)


def model_custom_ok():
    """可不可以用清單外、使用者自己填的型號（ai.allow_custom_model，預設可以）。"""
    return get("ai.allow_custom_model", True) is not False


def model_problem(m):
    """這個模型名稱能不能用：可以回 None，不行回一句白話原因。"""
    if not isinstance(m, str) or not m.strip():
        return "沒有選模型"
    m = m.strip()
    if not MODEL_RE.match(m):
        return "模型名稱只能用英文、數字和 . _ - [ ]，第一個字要是英文或數字，最多 64 個字（例如 claude-opus-5-5）"
    if m in models() or m in MODEL_ALIASES or model_custom_ok():
        return None
    return "這台設定成只能選清單裡的模型：%s" % "、".join(models())


def model_ok(m):
    return model_problem(m) is None


def model_label(m):
    """claude-haiku-5-5（可能帶日期或 [1m]）→ Haiku 5.5；只有大版號的 claude-opus-6 → Opus 6；簡稱 haiku → Haiku；認不得就原樣。
    12-22 總監：名稱一律從型號字串算，換新型號不用改程式（首頁、AI 視窗、換模型都用這一支；頁面 v22_aiwin.js 的 awName 是同一條規則）。"""
    s = str(m or "")
    mm = MODEL_NAME_RE.match(s)
    if mm:
        return "%s %s" % (mm.group(1).capitalize(), ".".join(x for x in mm.groups()[1:] if x))
    return s.capitalize() if s in MODEL_ALIASES else (s or "不明")


def model_default():
    """沒指定時用的模型：ai.default_model；沒寫就用清單裡最省的（有 haiku 的那個），再沒有就清單第一個。"""
    v = get("ai.default_model")
    lst = models()
    if isinstance(v, str) and model_ok(v):
        return v.strip()
    return next((m for m in lst if "haiku" in m), lst[0])


if __name__ == "__main__" and sys.argv[1:] == ["--site-root-json"]:
    # 給看門程式（node）用：同一條規則檢查 paths.site_root，印一行 JSON {"root": 路徑或 null, "problem": 原因或 null}。
    try:
        out = {"root": site_root(None), "problem": None}
    except (SiteRootError, ValueError) as e:
        out = {"root": None, "problem": str(e)}
    print(json.dumps(out, ensure_ascii=False))
    sys.exit(0)
if __name__ == "__main__":
    # 自我檢查：印出每個路徑現在會解成什麼（不印任何金鑰內容）。
    print("設定檔：%s（%s）" % (CONFIG, "有" if present() else "沒有，全部照舊"))
    for k in TEMPLATES:
        print("  %-13s %s" % (k, path(k, "(照舊：各工具自己的預設)")))
