"""從外部（手機、別台電腦經 Cloudflare 登入）看格子畫面的規則（C8 實作第一段「看」，12-06 本人通過示意與安全設計）。

設計頁：開發機內部文件「終端進中控台 安全設計」。這裡只放判斷，不開網路埠；
bridge_api.py 每個 /__bridge/ 請求都用這裡的 who() 與 can() 決定給什麼。

三種來的人（who）：
  local    這台電腦直接開 127.0.0.1（來源、Host 都是本機，沒有任何轉送標頭）。行為跟以前一樣：看得到全部、不遮字。
  owner    從 Cloudflare 登入，而且 cf_access 是 enforce、這一次請求的憑證驗過是本人。每個請求都重驗，不靠「頁面開著就算」。
  observe  從 Cloudflare 登入但還不能確定是本人（cf_access 是 observe／off、或驗不過）。只看得到各格忙或閒。
開關（console_config.json 的 remote；預設全關，只能本人在這台電腦打開，順序是先看、再送字、再按鍵與核准）：
  remote.pane_view     外部看畫面
  remote.pane_send     外部送字；要先開 pane_view
  remote.pane_keys     外部按常用鍵、信任、核准；要先開 pane_send
  remote.view_only_projects  專案名清單：這些專案外部只看忙閒，不給畫面（預設空的）
畫面離開這台電腦前先遮字（mask）：金鑰樣子的字、使用者資料夾路徑、信箱、金鑰資料夾；畫面含金鑰資料夾裡檔案的內容就整格不顯示。
本機直連不遮。遮字是「盡力而為」（總監 12-06 定）：真正的保護是 enforce 驗過的本人加上本機開關。
開關每次變動記在 remote_switch_log.jsonl（來自本機頁面或直接改檔）。
只用標準函式庫。
"""
import hashlib
import hmac
import json
import os
import re
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import console_config as _cfg  # noqa: E402

SWITCHES = ("pane_view", "pane_send", "pane_keys")
NEEDS = {"pane_send": "pane_view", "pane_keys": "pane_send"}   # 開這個之前要先開哪個
VIEW_WINDOW = 10      # 秒：外部同時在看的格子，用最近 10 秒內讀過的算
MAX_VIEWS = 2         # 外部同時最多看幾格（設計頁第七節）
LOG_EVERY = 600       # 同一格「開始看」多久記一次


# ---------------- 開關 ----------------
def switches():
    """{"pane_view": bool, "pane_send": bool, "pane_keys": bool, "view_only_projects": [..]}；
    前一道沒開，後一道當成關（設定檔被手改成只開 pane_keys 也不算數）。讀不懂當全關。
    每次讀都跟上次記下的比（track）：設定檔被直接改過就記一筆「直接改檔」。"""
    r = _read_switches()
    track(r, "直接改檔")
    return r


def _read_switches():
    r = {}
    prev = True
    for k in SWITCHES:
        v = _cfg.get("remote.%s" % k, False) is True
        r[k] = bool(v and prev)
        prev = r[k]
    vo = _cfg.get("remote.view_only_projects", [])
    r["view_only_projects"] = [str(x) for x in vo if isinstance(x, str) and x.strip()] if isinstance(vo, list) else []
    return r


def clean_switches(body):
    """本機設定頁送來的開關 → 可以寫進設定檔的 remote 一段；不合理的回 (None, 原因)。關掉前一道會連後面一起關。"""
    if not isinstance(body, dict):
        return None, "要用物件送"
    out, prev = {}, True
    for k in SWITCHES:
        v = body.get(k, False)
        if not isinstance(v, bool):
            return None, "%s 要是 true 或 false" % k
        if v and not prev:
            return None, "要先開「%s」才能開「%s」" % (LABEL[NEEDS[k]], LABEL[k])
        out[k] = v
        prev = v
    vo = body.get("view_only_projects", [])
    if not isinstance(vo, list) or not all(isinstance(x, str) for x in vo) or len(vo) > 200:
        return None, "view_only_projects 要是專案名清單"
    out["view_only_projects"] = sorted({x.strip() for x in vo if x.strip() and len(x) <= 200})
    return out, None


LABEL = {"pane_view": "外部看畫面", "pane_send": "外部送字", "pane_keys": "外部按鍵與核准"}

# ---- 開關留痕（總監 12-06：本機程式補上 Origin 就能打開，判定可接受，但要留痕） ----
# remote_switch_log.jsonl：每次變動一筆（時間、變成什麼、來自「本機頁面」還是「直接改檔」）。
# remote_switch.state.json：上次記下的開關與「外部看畫面」何時打開；兩個檔都不進版本。
SW_STATE = os.environ.get("CONSOLE_REMOTE_STATE") or os.path.join(HERE, "remote_switch.state.json")
SW_LOG = os.environ.get("CONSOLE_REMOTE_LOG") or os.path.join(HERE, "remote_switch_log.jsonl")
_swlock = threading.RLock()
_sw_err = {"at": None, "why": None}   # 開關紀錄最近一次寫不進去（本機頁要提示）
_sw_mem = {"path": None, "st": None}  # 狀態檔寫不進去時，記憶體裡的那一份（之後照它比，不會把同一次變動再記成「直接改檔」）
UNKNOWN_SRC = "紀錄寫入失敗，來源不明"


def _now():
    import datetime
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def _sw_state():
    if _sw_mem["st"] is not None and _sw_mem["path"] == SW_STATE:
        return json.loads(json.dumps(_sw_mem["st"]))
    try:
        with open(SW_STATE, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def track(cur, source):
    """cur（_read_switches 的結果）跟上次記下的不一樣 → 記一筆、更新狀態。回狀態（含 view_since、view_by）。"""
    key = {k: cur[k] for k in SWITCHES}
    key["view_only_projects"] = list(cur["view_only_projects"])
    with _swlock:
        st = _sw_state()
        if st.get("switches") == key:
            return st
        first = "switches" not in st
        was = bool((st.get("switches") or {}).get("pane_view"))
        if key["pane_view"] and not was:
            st["view_since"], st["view_by"] = (None, "第一次記錄時已經開著（何時打開不明）") if first else (_now(), source)
        elif not key["pane_view"]:
            st["view_since"], st["view_by"] = None, None
        st["switches"] = key
        rec = {"at": _now(), "to": key, "source": "第一次記錄" if first else source}
        try:
            with open(SW_LOG, "a", encoding="utf-8", newline="\n") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            tmp = SW_STATE + ".%d.tmp" % os.getpid()
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(st, f, ensure_ascii=False)
            os.replace(tmp, SW_STATE)
            _sw_err.update(at=None, why=None)
            _sw_mem.update(path=None, st=None)
        except OSError as e:
            # 重測 12-06：寫不進去時本機頁曾把來源誤標成「直接改檔」。改成照實寫來源不明，記憶體留這一份免得下次又記一筆
            _sw_err.update(at=_now(), why=type(e).__name__)
            if st.get("view_by") and st.get("view_since"):
                st["view_by"] = UNKNOWN_SRC
            _sw_mem.update(path=SW_STATE, st=json.loads(json.dumps(st)))
        return st


def sw_log_error():
    """開關紀錄最近一次寫不進去：{"at","why"}；正常回 None。"""
    return dict(_sw_err) if _sw_err["at"] else None


WATCH_EVERY = 5       # 秒：伺服器自己多久看一次設定檔的開關（直接改檔不靠有人讀才記）
_watch = {"on": False}


def start_watch():
    """中控台伺服器啟動時呼叫一次（mods_api）：背景每 WATCH_EVERY 秒比一次開關，直接改檔的變動照發現的時間記一筆。
    只在 bridge 模式記；herdr 模式什麼都不寫。開了又關、中間不到 5 秒的變動記不到（照實寫）。"""
    with _swlock:
        if _watch["on"]:
            return
        _watch["on"] = True
    try:
        startup_guard()
    except Exception:  # noqa: BLE001 -- 檢查出錯時寧可停
        _forced_off.update(on=True, why="啟動檢查出錯，外部看畫面先停", at=_now())

    def loop():
        while True:
            time.sleep(WATCH_EVERY)
            try:
                if _cfg.bridge_on():
                    track(_read_switches(), "直接改檔")
            except Exception:  # noqa: BLE001 -- 背景檢查不能讓伺服器掛掉
                pass
    threading.Thread(target=loop, name="remote-switch-watch", daemon=True).start()


def view_since():
    """{"since": 時間或 None, "by": 來源}：「外部看畫面」何時打開的（頁面顯示用）。"""
    st = track(_read_switches(), "直接改檔")
    return {"since": st.get("view_since"), "by": st.get("view_by")}


def _save_state(st):
    try:
        tmp = SW_STATE + ".%d.tmp" % os.getpid()
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(st, f, ensure_ascii=False)
        os.replace(tmp, SW_STATE)
        if _sw_mem["path"] == SW_STATE:
            _sw_mem.update(path=None, st=None)
    except OSError as e:
        _sw_err.update(at=_now(), why=type(e).__name__)
        _sw_mem.update(path=SW_STATE, st=json.loads(json.dumps(st)))


def auto_off_info():
    """上一次「自動停看」：{"at","why"}；本人在本機重新打開「外部看畫面」後清掉。"""
    return _sw_state().get("auto_off")


def apply(out, source="本機頁面"):
    """改開關：先備份設定檔、寫進去、記一筆（預設「本機頁面」）。整段拿著鎖，別的請求不會把這次誤記成「直接改檔」。回 (成功, 原因)。"""
    import shutil
    with _swlock:
        was_on = bool(track(_read_switches(), "直接改檔").get("switches", {}).get("pane_view")) and not _forced_off["on"]   # 先把之前別人直接改檔的變動記掉
        cfg = _cfg.CONFIG
        if os.path.exists(cfg):
            try:
                shutil.copy2(cfg, "%s.bak_%s" % (cfg, time.strftime("%Y%m%d_%H%M%S")))
            except OSError as e:
                return False, "備份設定檔失敗，沒有改：%s" % e
        try:
            _cfg.write({"remote": out})
        except Exception as e:  # noqa: BLE001
            if any(c.__name__ == "ConfigBusy" for c in type(e).__mro__):
                return False, "設定檔正被別的程式使用，請稍後再試（這次沒有改）"
            return False, "設定檔寫不進去，這次沒有改（%s）" % (str(e)[:80] or type(e).__name__)
        st = track(_read_switches(), source)
        if out.get("pane_view") and source == "本機頁面":
            _forced_off.update(on=False, why=None, at=None)
            if not was_on:
                reset_hits()      # 本人在本機重新打開：命中計數歸零
        if out.get("pane_view") and st.get("auto_off"):
            st.pop("auto_off", None)
            _save_state(st)
    return True, None


_forced_off = {"on": False, "why": None, "at": None}   # 自動停看但設定檔寫不進去時：記憶體裡照樣停，外部一律不給看（寧可關）


def forced_off():
    return dict(_forced_off) if _forced_off["on"] else None


def auto_off(why):
    """自動停看：先在記憶體停（外部馬上看不到），再把三道開關全關寫進設定（限看清單不動）、記一筆「自動停看：原因」。
    設定寫不進去時記憶體裡照樣停，本機頁顯示「自動停看沒寫進設定」；要本人在這台電腦重新打開才恢復（伺服器重開也會恢復，照實寫）。"""
    with _swlock:
        _forced_off.update(on=True, why=why, at=_now())
        cur = _read_switches()
        out = {k: False for k in SWITCHES}
        out["view_only_projects"] = list(cur["view_only_projects"])
        okw, err = apply(out, "自動停看：" + why)
        st = _sw_state()
        st["auto_off"] = {"at": _now(), "why": why if okw else "%s（設定檔沒寫進去：%s；已停，伺服器重開也照樣停）" % (why, err)}
        if not okw:
            st["auto_off"]["unsaved"] = True
        _save_state(st)
    return okw, err


def _writable(path):
    """設定檔現在能不能寫（只開、不寫）。不存在算能寫（會新建）。"""
    if not os.path.exists(path):
        return True
    try:
        with open(path, "a", encoding="utf-8"):
            pass
        return True
    except OSError:
        return False


def startup_guard():
    """伺服器啟動時呼叫（start_watch）：寫不進去就當作關（重測 12-06）。
    一、上次自動停看沒寫進設定（狀態檔標 unsaved）而設定檔裡「外部看畫面」還開著 → 這次啟動也停，再試著寫一次；
    二、「外部看畫面」開著但設定檔現在寫不進去 → 先停（之後真要自動停看也寫不進去）。
    兩種都要本人在這台電腦重新打開（寫得進設定）才恢復；本機頁照實顯示原因。"""
    try:
        cur = _read_switches()
    except Exception:  # noqa: BLE001
        cur = None
    if not cur or not cur["pane_view"]:
        return None
    ao = _sw_state().get("auto_off") or {}
    if ao.get("unsaved"):
        why = "上次自動停看沒寫進設定，伺服器重開後照樣停"
    elif not _writable(_cfg.CONFIG):
        why = "設定檔寫不進去，外部看畫面先停（寫不進去就當作關）"
    else:
        return None
    _forced_off.update(on=True, why=why, at=_now())
    if ao.get("unsaved"):
        auto_off(why)      # 再試著寫進設定一次；寫不進去照樣停
    return why


# ---------------- 誰在問 ----------------
def enforce_on():
    """cf_access 現在是不是 enforce（照它自己的「上次有效模式」規則）。沒有這個模組就當不是。"""
    try:
        import cf_access
        return cf_access.effective()[0] == "enforce"
    except Exception:  # noqa: BLE001
        return False


def cf_mode():
    """cf_access 現在生效的模式（observe／enforce／off）；沒有這個模組回 off。"""
    try:
        import cf_access
        return cf_access.effective()[0]
    except Exception:  # noqa: BLE001
        return "off"


def who(h, me, strict_local):
    """回 "local"、"owner"、"observe"。me 是伺服器 _console_auth 的結果 (email, who, auth)。
    owner（本人 12-06 19:42 回卡改的決定：憑證驗過就算本人，不看全站模式）：從 Cloudflare 登入（auth cf）、
    這次請求的憑證本身驗過（cf_access.verify 回 ok，不只看登入欄位）；observe 與 enforce 都算。全站 off 時不驗，就沒有本人。"""
    if me and me[2] == "local" and strict_local:
        return "local"
    if not me or me[2] != "cf" or cf_mode() not in ("observe", "enforce"):
        return "observe"
    try:
        import cf_access
        res, _why = cf_access.verify(h.headers, getattr(h, "owner_emails", ()) or ())
    except Exception:  # noqa: BLE001
        return "observe"
    return "owner" if res == "ok" else "observe"


def can(w, pane, sw=None):
    """某人對某一格能做什麼：{"view","send","keys","why"}。pane 是橋樑清單的一格（dict，含 project、kind）。
    畫面顯示與伺服器端點（bridge_api._act、_card）都照這裡判斷。"""
    sw = sw or switches()
    if w == "local":
        return {"view": True, "send": True, "keys": False, "why": ""}   # 本機中控台照舊：看、送一句話；按鍵與核准在橋樑頁
    if w != "owner":
        return {"view": False, "send": False, "keys": False,
                "why": "還不能確定是本人（這次請求的 Cloudflare 憑證沒驗過），外部只看得到忙或閒"}
    if _forced_off["on"]:
        return {"view": False, "send": False, "keys": False, "why": "外部看畫面已自動停看（%s），要本人在這台電腦重新打開" % (_forced_off["why"] or "多次看到含金鑰的畫面")}
    if str(pane.get("project") or "") in sw["view_only_projects"]:
        return {"view": False, "send": False, "keys": False, "why": "這個專案設成外部只看忙或閒"}
    if not sw["pane_view"]:
        return {"view": False, "send": False, "keys": False, "why": "「外部看畫面」還沒開（要本人在這台電腦打開）"}
    shell = pane.get("kind") == "shell"
    return {"view": True, "send": bool(sw["pane_send"] and not shell), "keys": bool(sw["pane_keys"] and not shell),
            "why": "PowerShell 格外部只能看，送字與按鍵只限這台電腦" if shell else ""}


# ---------------- 遮字 ----------------
# 原則（總監 12-06 定）：遮字是「盡力而為」，擋不住所有寫法；真正的保護是 enforce 驗過的本人加上本機開關。
# 做法：一、金鑰資料夾裡檔案的實際內容片段出現在畫面上，整格不顯示（_SecretPieces）；
#       二、規則遮：金鑰資料夾路徑、常見權杖格式、「鍵名=值」（含後綴與網址參數、全形冒號）、24 字以上的長串、使用者資料夾、信箱；
#       三、本人在這台電腦加自己的樣式：console\mask_rules.json（範本 mask_rules.example.json；不進版本）。
# 終端折行：一行寫滿、下一行接著寫的，先接回一行再遮，遮完照原本寬度折回去（金鑰被折成兩段時後段才不會露出）。
# 全部規則用 re.ASCII：Python 的 \w 也算中文字，不加的話整行中文會被當成長串、或跟著信箱一起被吃掉。
_A = re.ASCII
MASK = "〔遮掉〕"
HIDDEN = "這一格畫面含金鑰（金鑰資料夾裡檔案的內容），外部不顯示。"
_ZW = re.compile("[\u00ad\u180e\u200b-\u200f\u2060-\u2064\ufeff]")    # 零寬字元與軟連字號：先拿掉，免得夾在金鑰中間躲過比對
# 全形英數字（ｐａｓｓｗｏｒｄ、０１２）換成半形再遮；中文標點不動，畫面上的中文照原樣
_FW = {c: c - 0xFEE0 for c in list(range(0xFF10, 0xFF1A)) + list(range(0xFF21, 0xFF3B)) + list(range(0xFF41, 0xFF5B)) + [0xFF3F, 0xFF0D, 0xFF0E]}
_V = r"[A-Za-z0-9_\-+/=.~%]"                        # 權杖值會用到的字
_TOKEN_RES = [
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(?:-----END [A-Z ]*PRIVATE KEY-----|$)", re.S),
    re.compile(r"\beyJ[\w-]{6,}\.[\w-]{6,}\.[\w-]{6,}", _A),                                    # JWT
    re.compile(r"\b[\w-]{20,}\.[\w-]{5,}\.[\w-]{20,}", _A),                                     # 三段權杖（Discord bot 等）
    re.compile(r"\b(?:sk|pk|rk)-(?:ant-|proj-|live-|test-)?[\w-]{12,}", _A),
    re.compile(r"\b(?:sk|rk|pk|whsec)_(?:live|test)_[A-Za-z0-9]{6,}", _A),                       # Stripe 類（sk_live_）
    re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}|\bgithub_pat_\w{20,}", _A),
    re.compile(r"\bxox[abprs]-[\w-]{10,}", _A),
    re.compile(r"\bA(?:KIA|SIA)[0-9A-Z]{16}\b", _A),
    re.compile(r"\bAIza[\w-]{30,}", _A),
    re.compile(r"(?i)\b(?:bearer|basic|token)\s+[\w\-.=+/]{8,}", _A),
]
# 命令列帶密碼：--password x、--password=x、--token x、mysql -px、curl -u 使用者:密碼、.netrc 的 password x
_CLI_RES = [
    re.compile(r"(?i)((?<![\w-])--?(?:password|passwd|pass|pwd|token|secret|api-?key|auth-token|access-token)(?:=|\s+))([^\s\"']+|\"[^\"]*\"|'[^']*')", _A),
    re.compile(r"(?i)(\b(?:mysql|mysqldump|mysqladmin|mariadb|mariadb-dump)\b[^\n]*?\s-p)([^\s-][^\s]*)", _A),
    re.compile(r"(?i)((?<![\w-])(?:-u|--user|--proxy-user)\s+[^\s:]+:)(\S+)", _A),
    re.compile(r"(?i)(\b(?:password|passwd|passphrase)\s+)([!-~]{2,})", _A),
]
_URLPASS_RE = re.compile(r"(\b[a-z][a-z0-9+.-]*://[^\s/:@]+:)([^\s@/]+)(@)", re.I | _A)      # 網址帳密 user:pass@
# 鍵名：結尾是這些字的都算（client_secret、x_auth_token、AWS_SECRET_ACCESS_KEY…）；冒號含全形；值可以有引號包著
_KEYS = r"(?:secret|token|password|passwd|passphrase|pwd|pass|api[_-]?key|apikey|access[_-]?key|private[_-]?key|key|auth|authorization|" \
        r"cookie|credential|credentials|sig|signature|session|sessionid|jwt|bearer)"
# 鍵名在前、後面還接字的（secret_value、DB_PASSWORD_PROD）：只認幾個強的鍵名，免得 passed、author 也被當成鍵名
_STRONG = r"(?:secret|token|password|passwd|passphrase|credential|credentials|api[_-]?key|apikey|private[_-]?key|access[_-]?key)"
# 鍵名前後的字數設上限（40），長的一串 a-a-a… 不會讓比對變成平方時間（安全掃描 12-06）
_KNAME = r"(?<![A-Za-z0-9])(?:[A-Za-z0-9_.-]{0,40}" + _KEYS + r"|[A-Za-z0-9_.-]{0,40}" + _STRONG + r"[_.-][A-Za-z0-9_.-]{0,40})"
_KSEP = r"[\"']?\s*(?:[:=]|：|＝)\s*"
_KVQ_RE = re.compile(r"(?i)(" + _KNAME + _KSEP + r")([\"'])(.*?)(\2|$)", _A)          # 值有引號：引號裡整段遮（含空白、逗號）
_KV_RE = re.compile(r"(?i)(" + _KNAME + _KSEP + r")((?:(?![\"'<>&])[!-~]){2,})", _A)     # 值沒引號：到空白為止（逗號、分號也算值）
_KVEND_RE = re.compile(r"(?i)" + _KNAME + _KSEP + r"[\"']?\s*$", _A)                     # 行尾停在「鍵名：」，值在下一行
_QS_RE = re.compile(r"(?i)([?&#;](?:[A-Za-z0-9_.-]*" + _KEYS + r"|code|x-amz-[a-z-]+|client_id)=)([^&\s#\"'<>]+)", _A)   # 網址參數
_LONG_RE = re.compile(r"(?<!" + _V + r")(?:(?=" + _V + r"*\d)(?=" + _V + r"*[A-Za-z])" + _V + r"{24,}|[0-9a-fA-F]{20,})(?!" + _V + r")", _A)
_SEP = r"[\\/]+"
_NAME = r"(?:[^\\/\"'<>|:*?\r\n]+(?=[\\/])|[^\\/\s\"'<>|:*?]+)"     # 使用者名字：後面有斜線時可以含空白，否則到空白為止
_USER_RES = [
    re.compile(r"(?i)\b[A-Z]:" + _SEP + r"Users" + _SEP + _NAME),                    # 碟代號＋Users＋名字：反斜線、斜線、JSON 跳脫、file:/// 都認得
    re.compile(r"(?i)\b[A-Z]:" + _SEP + r"Documents and Settings" + _SEP + _NAME),   # 舊版 Windows 的使用者資料夾
    re.compile(r"(?i)\\\\[^\\\s]+\\[A-Z]\$" + _SEP + r"Users" + _SEP + _NAME),       # UNC：\\localhost\c$\Users\名字
    re.compile(r"(?i)(?<![\w.])/mnt/[a-z]/Users/" + _NAME),                           # WSL
    re.compile(r"(?i)(?<![\w.])/[a-z]/Users/" + _NAME),                               # Git Bash：/c/Users/名字
    re.compile(r"(?<![\w.])/(?:Users|home)/" + _NAME),                                # macOS／Linux
]
_MAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", _A)
# 中文網域信箱（bob@例子.測試）：網域裡有非英文字時另外認；英文網域照上面那條，緊貼在後面的中文不會被吃掉
_MAIL_IDN_RE = re.compile(r"[A-Za-z0-9._%+-]+@(?:(?:[A-Za-z0-9-]+|[^\x00-\x7f\s@.。，、]+)\.)*[^\x00-\x7f\s@.。，、]+(?:\.(?:[A-Za-z0-9-]{2,}|[^\x00-\x7f\s@.。，、]+))*")
# 私鑰區塊：BEGIN 到 END 之間每一行都整行遮（最後一行不到 24 字也遮）；PGP 私鑰同樣
_BLOCK_BEGIN = re.compile(r"-----BEGIN (?:[A-Z0-9 ]*PRIVATE KEY|PGP PRIVATE KEY BLOCK)-----")
_BLOCK_END = re.compile(r"-----END (?:[A-Z0-9 ]*PRIVATE KEY|PGP PRIVATE KEY BLOCK)-----")


def _secret_dirs():
    out = []
    try:
        d = _cfg.path("secrets_dir", "")
        if d:
            out.append(os.path.normpath(os.path.expanduser(str(d))))
    except Exception:  # noqa: BLE001
        pass
    return [d for d in out if len(d) > 3]


def _home_paths():
    """這台的使用者資料夾實際寫法（名字有空白也整段認得）；換成 ~。"""
    h = os.path.normpath(os.path.expanduser("~"))
    if len(h) <= 3 or h == "~":
        return []
    out = {h, h.replace("\\", "/"), h.replace("\\", "\\\\")}
    m = re.match(r"(?i)^([A-Z]):(.*)$", h)
    if m:
        rest = m.group(2).replace("\\", "/")
        out |= {"/%s%s" % (m.group(1).lower(), rest), "/mnt/%s%s" % (m.group(1).lower(), rest)}
    return sorted(out, key=len, reverse=True)


# ---- 本人自己加的遮字（console\mask_rules.json） ----
# 總監 12-06：不收正則（惡意正則能卡死整個伺服器），只收兩種：
#   {"fixed": "字串"}  畫面上出現這段字（不分大小寫）就換成〔遮掉〕
#   {"key": "鍵名"}    「鍵名=值」「鍵名: 值」後面的值遮掉（鍵名只能是英數字與 _ . -）
# 數字、缺欄位、空字串、兩種都填、太短太長、舊版的 "re" 都標錯並跳過；遮的時間跟字數成正比，不會卡住。
RULES_FILE = os.environ.get("CONSOLE_MASK_RULES") or os.path.join(HERE, "mask_rules.json")
_rules = {"mtime": None, "res": [], "bad": []}
MAX_RULES = 200


def _rule(i, it):
    """一條規則 → (已編好的樣式, 種類) 或 (None, 錯在哪)。樣式都是用 re.escape 組的固定字，沒有回溯爆炸的寫法。"""
    n = i + 1
    if not isinstance(it, dict):
        return None, "第 %d 條不是 {\"fixed\": …} 或 {\"key\": …}（寫成了 %s）" % (n, type(it).__name__)
    if "re" in it or "pattern" in it:
        return None, "第 %d 條是正則：不再收，請改成 fixed（固定字串）或 key（鍵名）" % n
    has = [k for k in ("fixed", "key") if k in it]
    if len(has) != 1:
        return None, "第 %d 條要剛好填 fixed 或 key 其中一個" % n
    k, v = has[0], it[has[0]]
    if not isinstance(v, str):
        return None, "第 %d 條的 %s 要是字串（寫成了 %s）" % (n, k, type(v).__name__)
    v = v.strip()
    if k == "fixed":
        if len(v) < 3 or len(v) > 200:
            return None, "第 %d 條的 fixed 要 3 到 200 個字" % n
        return re.compile(re.escape(v), re.I), "fixed"
    if not re.fullmatch(r"[A-Za-z0-9_.-]{2,60}", v):
        return None, "第 %d 條的 key 只能是英數字與 _ . -，2 到 60 個字" % n
    return re.compile(r"(?i)((?<![A-Za-z0-9_])" + re.escape(v) + r"[\"']?\s*(?:[:=]|：|＝)\s*[\"']?)([^\s\"'<>]+)"), "key"


def own_rules():
    """[(已編好的樣式, 種類)]；檔案不在＝沒有。寫錯的那一條跳過，原因記在 _rules["bad"]（外部權限頁顯示）。"""
    try:
        mt = os.path.getmtime(RULES_FILE)
    except OSError:
        _rules.update(mtime=None, res=[], bad=[])
        return []
    if mt != _rules["mtime"]:
        res, bad = [], []
        try:
            with open(RULES_FILE, encoding="utf-8-sig") as f:
                d = json.load(f)
            if not isinstance(d, dict) or not isinstance(d.get("rules", []), list):
                raise ValueError("最外層要是 {\"rules\": [...]}")
            items = d.get("rules", [])
            if "patterns" in d:
                bad.append("舊版的 patterns（正則）不再收，請改寫成 rules")
        except (OSError, ValueError) as e:
            items, bad = [], ["整個檔讀不懂：%s" % (e if isinstance(e, ValueError) and "rules" in str(e) else type(e).__name__)]
        if len(items) > MAX_RULES:
            bad.append("超過 %d 條，後面的沒有用" % MAX_RULES)
        for i, it in enumerate(items[:MAX_RULES]):
            r, why = _rule(i, it)
            if r is None:
                bad.append(why)
            else:
                res.append((r, why))
        _rules.update(mtime=mt, res=res, bad=bad)
    return _rules["res"]


# ---- 金鑰資料夾的實際內容：只留片段雜湊，不留值 ----
PIECE = 12          # 片段長度
MIN_VALUE = 8       # 比這短的值不比（太容易撞到一般的字）


def _decode(b):
    """金鑰檔的位元組 → 文字；看起來是二進位回 None。"""
    if b[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return b.decode("utf-16", "ignore")
    if b"\0" in b:
        n = len(b) // 2
        if n and b[1::2].count(0) >= n * 0.9:      # 沒 BOM 的 UTF-16 LE（英數字的第二個位元組是 0）
            return b.decode("utf-16-le", "ignore")
        if n and b[0::2].count(0) >= n * 0.9:
            return b.decode("utf-16-be", "ignore")
        return None
    return b.decode("utf-8-sig", "ignore")


_KEYLINE = re.compile(r"^\s*(?:export\s+|set\s+|\$env:)?[\"']?([A-Za-z_][A-Za-z0-9_.-]*)[\"']?\s*(?:=|:(?!//)|：|＝)\s*(.*)$", re.I)
# 重測 12-06：金鑰檔裡的公開字串（oauth2.googleapis.com 這種）也算命中，外部就能故意讓它出現、把本人的看畫面弄停。
# 比對前排除明顯公開的：這些鍵名的值（服務帳號 JSON、OAuth 設定裡公開的欄位）、網址的協定／主機／路徑、單純的主機名、信箱。
PUBLIC_KEYS = {"type", "token_uri", "auth_uri", "auth_provider_x509_cert_url", "client_x509_cert_url", "universe_domain",
               "client_email", "project_id", "redirect_uri", "redirect_uris", "javascript_origins", "scope", "scopes",
               "endpoint", "url", "base_url", "api_base", "host", "hostname", "region", "audience", "issuer"}
CERT_URL_KEYS = {"client_x509_cert_url", "auth_provider_x509_cert_url"}
_HOST_RE = re.compile(r"^(?:[A-Za-z0-9-]{1,63}\.)+[A-Za-z]{2,24}\.?$", _A)
_EMAILV_RE = re.compile(r"^[A-Za-z0-9._%+-]+@(?:[A-Za-z0-9-]+\.)+[A-Za-z]{2,24}$", _A)


def _public(tok):
    """明顯公開：全小寫、每段 30 字以內的主機名或信箱。大小寫混用、有很長一段的（可能是權杖剛好帶點）照樣比。"""
    if tok != tok.lower() or any(len(x) > 30 for x in re.split(r"[.@]", tok)):
        return False
    return bool(_HOST_RE.match(tok) or _EMAILV_RE.match(tok))


def _secretish(seg):
    """網址路徑的一段像不像秘密：8 字以上，而且含數字、大小寫混用或 16 字以上（webhook 網址的權杖段）；一般英文字（credentials、services）不算。"""
    from urllib.parse import unquote
    return len(seg) >= MIN_VALUE and not _public(seg) and not _public(unquote(seg)) and (
        any(c.isdigit() for c in seg) or (any(c.isupper() for c in seg) and any(c.islower() for c in seg)) or len(seg) >= 16)


def _url_secret_parts(tok, path=True):
    """網址只留可能是秘密的部分：密碼（user:pass@）、參數值、#後面、路徑裡像秘密的段（_secretish）；協定、主機、一般路徑字不比。不是網址回 None。"""
    m = re.match(r"^[A-Za-z][A-Za-z0-9+.-]*://([^/?#]*)([^?#]*)(?:\?([^#]*))?(?:#(.*))?$", tok)
    if not m:
        return None
    auth, p, q, frag = m.groups()
    out = [seg for seg in (p or "").split("/") if _secretish(seg)] if path else []
    if "@" in auth:
        ui = auth.rsplit("@", 1)[0]
        if ":" in ui:
            out.append(ui.split(":", 1)[1])
        elif _secretish(ui):          # https://權杖@主機 這種只有使用者欄的
            out.append(ui)
    for kv in (q or "").split("&"):
        if "=" in kv:
            out.append(kv.split("=", 1)[1])
    if frag:
        out.append(frag)
    return out


def _values(txt):
    """金鑰檔裡要記的值（8 字以上）；鍵名、註解行、明顯公開的片段（見 PUBLIC_KEYS、_public、網址）不算。"""
    out = []

    def add(tok):
        if len(tok) < MIN_VALUE or _public(tok):
            return
        parts = _url_secret_parts(tok)
        if parts is not None:
            for p in parts:
                add(p)
            return
        out.append(tok)
        # 複合字串（user:pass@host、a=b;c=d）裡的每一段 8 字以上也各記一次，畫面只露出其中一段也認得（安全掃描 12-06）
        out.extend(x for x in re.split(r"[:=,;{}\[\]()<>&@/?#]+", tok) if len(x) >= MIN_VALUE and x != tok and not _public(x))

    for line in txt.splitlines():
        st = line.strip()
        if not st or st.startswith(("#", "//", ";")):
            continue
        m = _KEYLINE.match(line)
        rest = m.group(2) if m else line
        public_key = bool(m and m.group(1).lower() in PUBLIC_KEYS)
        for tok in re.split(r"[\s\"'`]+", rest):
            tok = tok.strip(",;{}[]()<>")
            if public_key:      # 公開欄位：值本身不比，但值若是網址，裡面的密碼、參數值、像秘密的路徑段照樣比
                # 路徑只有兩個憑證網址不比（路徑裡是服務帳號信箱）；其他公開欄位（url、endpoint……）的路徑段照樣比
                for p in _url_secret_parts(tok, path=m.group(1).lower() not in CERT_URL_KEYS) or ():
                    add(p)
            else:
                add(tok)
    return out


class _SecretPieces:
    """把金鑰資料夾裡每個檔的「值樣子的字」切成 12 字片段，記帶鹽的雜湊（鹽每次啟動重產、只在記憶體）。
    值本身讀完就丟，不寫任何地方。8～11 字的短值整段記。畫面上任何一段對得上 → 整格不顯示。
    值樣子（總監 12-06：8 字以上一律比）：每行先看是不是「鍵名=值」「鍵名: 值」（左邊是英數字鍵名，可帶 export、$env:、引號），
    是的話鍵名不算、只取右邊；值用空白與引號切開，8 字以上都記（不管有沒有數字）。# 或 // 開頭的註解行不記。
    編碼：UTF-8（含 BOM）、UTF-16（有 BOM，或沒 BOM 但每隔一個位元組是 0，PowerShell 5.1 的 > 預設就是這種）都讀得到。
    檔案改了（修改時間或檔案數變）才重算；檔太大（256 KB 以上）、其他含 NUL 的（二進位）跳過；最多 200 個檔。
    不比的（照實寫）：7 字以下的值、值裡夾中文、值被拆成兩行各不到 8 字。"""

    def __init__(self):
        self.salt = os.urandom(16)
        self.sig = None
        self.full = set()       # (長度, 雜湊) 短值整段
        self.pieces = set()     # 12 字片段雜湊
        self.lock = threading.Lock()

    def _h(self, s):
        return hashlib.sha256(self.salt + s.encode("utf-8")).digest()[:12]

    def _scan(self):
        files = []
        for d in _secret_dirs():
            for root, _dirs, names in os.walk(d):
                for n in names:
                    p = os.path.join(root, n)
                    try:
                        st = os.stat(p)
                    except OSError:
                        continue
                    files.append((p, st.st_mtime, st.st_size))
                    if len(files) >= 200:
                        break
        return files

    def refresh(self):
        files = self._scan()
        sig = tuple(sorted((p, m, s) for p, m, s in files))
        if sig == self.sig:
            return
        full, pieces = set(), set()
        for p, _m, size in files:
            if size > 256 * 1024:
                continue
            try:
                with open(p, "rb") as f:
                    b = f.read()
            except OSError:
                continue
            txt = _decode(b)
            del b
            if txt is None:
                continue
            for tok in _values(txt):
                if len(tok) < PIECE:
                    full.add((len(tok), self._h(tok)))
                else:
                    for i in range(len(tok) - PIECE + 1):
                        pieces.add(self._h(tok[i:i + PIECE]))
            del txt
        with self.lock:
            self.full, self.pieces, self.sig = full, pieces, sig

    def found(self, text):
        try:
            self.refresh()
        except Exception:  # noqa: BLE001 -- 讀不了金鑰資料夾：照規則遮，不整格擋
            return False
        with self.lock:
            full, pieces = self.full, self.pieces
        if not full and not pieces:
            return False
        lens = {n for n, _ in full}
        for run in re.findall(r"[!-~]{%d,}" % MIN_VALUE, text):
            if pieces and len(run) >= PIECE and any(self._h(run[i:i + PIECE]) in pieces for i in range(len(run) - PIECE + 1)):
                return True
            for n in lens:
                if n <= len(run) and any((n, self._h(run[i:i + n])) in full for i in range(len(run) - n + 1)):
                    return True
        return False


SECRETS = _SecretPieces()


TERM_COLS = 110     # 橋樑的終端寬度（bridge.py 的 COLS）；寫滿一行＝顯示寬度到這麼寬（全形字算 2）
_TOK_END = re.compile(r"[A-Za-z0-9_\-+/=.~%\\:$]$")
_TOK_START = re.compile(r"[A-Za-z0-9_\-+/=.~%\\:$]")


def _dwidth(s):
    import unicodedata
    return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in s)


def _rejoin(lines):
    """終端折行接回：上一行寫滿（顯示寬度到 TERM_COLS）、而且斷在一個字串中間（上一行結尾、這一行開頭都是金鑰或路徑會用到的字），
    就當成同一行。一般句子剛好寫滿不接，免得版面亂掉。回 [(接回的字, 折回去的寬度（字數）, 原本幾行)]。"""
    out = []
    for x in lines:
        prev = out[-1][-1] if out else ""
        if out and x and _dwidth(prev) >= TERM_COLS and _TOK_START.match(x) and _TOK_END.search(prev):
            out[-1].append(x)
        else:
            out.append([x])
    return [("".join(parts), len(parts[0]) if len(parts) > 1 else 0, len(parts)) for parts in out]


MAX_LINE = 4000     # 一行（含折行接回）最多比這麼長；更長的整行換成〔遮掉〕（終端 30 列×110 欄，正常畫面到不了）


def _mask_line(s):
    if len(s) > MAX_LINE:
        return MASK
    for d in _secret_dirs():   # 金鑰資料夾：路徑本身與後面接的檔名都不給
        for v in {d, d.replace("\\", "/"), d.replace("\\", "\\\\")}:
            s = re.sub(re.escape(v) + r"[\\/]*[^\s\"'<>|]*", "〔金鑰資料夾〕", s, flags=re.I)
    s = re.sub(r"(?i)[\\/]secrets[\\/]+[^\s\"'<>|]+", r"\\secrets\\" + MASK, s)
    for h in _home_paths():   # 這台的使用者資料夾整段先換（名字有空白、在行尾也認得）
        s = re.sub(re.escape(h), "~", s, flags=re.I)
    s = _mask_core(s)
    for r in _USER_RES:
        s = r.sub("~", s)
    s = _MAIL_RE.sub("〔信箱〕", s)
    s = _MAIL_IDN_RE.sub("〔信箱〕", s)
    return s


def _mask_core(s):
    """權杖、鍵名=值、命令列密碼、長串、自訂規則（不含路徑與信箱：跨行判斷只用這幾種，信箱黏到下一行的字不算）。"""
    for r, kind in own_rules():
        s = r.sub((lambda m: m.group(1) + MASK) if kind == "key" else MASK, s)
    for r in _TOKEN_RES:
        s = r.sub(MASK, s)
    for r in _CLI_RES:
        s = r.sub(lambda m: m.group(1) + MASK, s)
    s = _URLPASS_RE.sub(lambda m: m.group(1) + MASK + m.group(3), s)
    s = _QS_RE.sub(lambda m: m.group(1) + MASK, s)
    s = _KVQ_RE.sub(lambda m: m.group(1) + m.group(2) + MASK + m.group(4), s)
    s = _KV_RE.sub(lambda m: m.group(1) + (MASK if not m.group(2).startswith(MASK[0]) else m.group(2)), s)
    s = _LONG_RE.sub(MASK, s)
    return s


_TAIL = re.compile(r"[A-Za-z0-9_\-+/=.~%\\:$@]+$")
_HEAD = re.compile(r"^(\s*)([A-Za-z0-9_\-+/=.~%\\:$@]+)")


def _cross(raw, out):
    """跨行的字串（Claude 介面自己折行、程式在 80 欄折行、斷在「password: 」的空白後）：
    上一行最後一段字接上下一行第一段字，接起來會被遮的話，兩邊都遮。不看寬度，所以寧可多遮。"""
    for i in range(len(raw) - 1):
        prev, nxt = raw[i].rstrip(), raw[i + 1]
        h = _HEAD.match(nxt)
        if not prev or not h:
            continue
        t2 = h.group(2)
        if _KVEND_RE.search(prev):           # 上一行停在「鍵名：」：下一行第一段就是值
            out[i + 1] = h.group(1) + MASK + out[i + 1][len(h.group(0)):] if out[i + 1].startswith(nxt[:len(h.group(0))]) else out[i + 1]
            continue
        t = _TAIL.search(prev)
        if not t:
            continue
        joined = _mask_core(prev + t2)
        if joined.endswith(t.group(0) + t2):
            continue
        if out[i + 1].startswith(nxt[:len(h.group(0))]):
            out[i + 1] = h.group(1) + MASK + out[i + 1][len(h.group(0)):]
        if out[i].rstrip().endswith(t.group(0)):
            o = out[i].rstrip()
            out[i] = o[:len(o) - len(t.group(0))] + MASK


def mask(text):
    """畫面送出這台電腦前的處理。回遮過的字；畫面含金鑰資料夾裡的實際內容時回 HIDDEN（整格不顯示）。
    寧可多遮：長的雜湊、提交編號、名字結尾是 key 的設定值也會被遮。"""
    s = _ZW.sub("", str(text or "").replace("\r\n", "\n")).translate(_FW)
    logical = _rejoin(s.split("\n"))
    if SECRETS.found(s) or SECRETS.found("\n".join(j for j, _w, _n in logical)) \
            or SECRETS.found(re.sub(r"[ \t]*\n[ \t]*", "", s)):   # 折行接回後、所有行黏起來後也各比一次
        return HIDDEN
    out, raw, block = [], [], False
    for joined, width, n in logical:
        if block or _BLOCK_BEGIN.search(joined):   # 私鑰區塊：從 BEGIN 到 END 整行遮
            m = MASK
            block = not _BLOCK_END.search(joined)
        else:
            m = _mask_line(joined)
        if width:   # 照原本寬度折回去，行數不變（遮短了就補空行），下面的行才不會往上跑
            parts = [m[i:i + width] for i in range(0, max(len(m), 1), width)]
            seg = (parts + [""] * n)[:max(n, len(parts))]
            out.extend(seg)
            raw.extend([joined[i:i + width] for i in range(0, len(joined), width)][:len(seg)] + [""] * max(0, len(seg) - len(range(0, len(joined), width))))
        else:
            out.append(m)
            raw.append(joined)
    if len(raw) == len(out):
        _cross(raw, out)
    return "\n".join(out)


# 版本號：用伺服器自己的密鑰（每次啟動重產、只在記憶體）對原始畫面算 HMAC。
# 為什麼不用一般雜湊：版本號外部拿得到，一般雜湊可以把被遮的地方逐字代入猜（重測用 6 字字典猜中 password=hunter22）。
# 為什麼不改算「遮過的畫面」：被遮的字變了（例如權杖換新）版本不會變，第二段綁版本的按鍵就看不出畫面變了。HMAC 兩者都顧到。
_VKEY = os.urandom(32)


def version(screen):
    """畫面版本：原始畫面的 HMAC 前 16 碼。第二段的按鍵、信任、核准都要帶它，伺服器重讀畫面比對，變了就拒絕。伺服器重開後版本全換。"""
    import hmac
    return hmac.new(_VKEY, str(screen or "").encode("utf-8"), hashlib.sha256).hexdigest()[:16]


# ---------------- 含金鑰的格：對外隔離（總監 12-06，防「整格不顯示」被當成探測器逐字猜） ----------------
# 外部看某格時畫面含金鑰檔內容 → 那一格對外不顯示一段時間：24 小時內（不分哪一格）第 1 次命中 10 分鐘、第 2 次 20 分鐘……最多 4 小時。
# 隔離期間不再算遮字，外部拿不到「這次猜對沒有」的回應。
# 計數（重測 12-06：兩格輪流 37 分鐘猜出 5 字）：外部只有本人一個身分，所有格、所有外部工作階段合算；
# 24 小時內命中 3 次 → 自動停看（三道開關全關），要本人在這台電腦重新打開才恢復，重新打開時計數歸零。
# 同一個畫面（金鑰一直留在畫面上、外部重複讀）只算一次，不會因為本人自己一直看那格就被停。
# 命中時間寫進狀態檔，伺服器重開不歸零；各格隱藏到幾點只在記憶體。
HIDE_STEP = 600
HIDE_MAX = 4 * 3600
STORM_HITS, STORM_WINDOW = 3, 24 * 3600
_hide = {}          # pane -> {"until": t}
_storm = []         # 24 小時內的命中時間（所有格合算）
_seen = {}          # 畫面雜湊 -> 時間：同一個畫面只算一次
_hits_loaded = {"on": False}
_hlock = threading.Lock()


def _load_hits():
    if _hits_loaded["on"]:
        return
    _hits_loaded["on"] = True
    try:
        _storm[:] = [float(t) for t in (_sw_state().get("hits") or []) if isinstance(t, (int, float))]
    except Exception:  # noqa: BLE001
        pass


def _save_hits(hits):
    with _swlock:
        st = _sw_state()
        st["hits"] = hits
        _save_state(st)


def hidden_until(pane, now=None):
    now = time.time() if now is None else now
    with _hlock:
        x = _hide.get(pane)
        return x["until"] if x and x["until"] > now else None


def hit(pane, now=None, screen=None):
    """外部看的畫面含金鑰：記一次。screen 給原畫面時，同一個畫面 24 小時內只算一次。回 (隱藏到幾時（秒）, 要不要自動停看)。"""
    now = time.time() if now is None else now
    key = hmac.new(_VKEY, screen.encode("utf-8"), hashlib.sha256).hexdigest() if screen is not None else None
    with _hlock:
        _load_hits()
        for k in [k for k, t in _seen.items() if now - t >= STORM_WINDOW]:
            del _seen[k]
        _storm[:] = [t for t in _storm if now - t < STORM_WINDOW]
        if key is None or key not in _seen:
            _storm.append(now)
            if key is not None:
                _seen[key] = now
        x = _hide.setdefault(pane, {"until": 0})
        x["until"] = max(x["until"], now + min(HIDE_MAX, HIDE_STEP * max(1, len(_storm))))
        storm = len(_storm) >= STORM_HITS
        if storm:
            _storm.clear()
            _seen.clear()
        hits = list(_storm)
    _save_hits(hits)
    return x["until"], storm


def reset_hits():
    """本人在本機重新打開「外部看畫面」：命中計數歸零。"""
    with _hlock:
        _hits_loaded["on"] = True
        _storm.clear()
        _seen.clear()
    _save_hits([])


def hidden_all(now=None):
    """{pane: 隱藏到幾時（ISO）}：本機頁顯示「這一格因含金鑰對外隱藏到幾點」。"""
    import datetime
    now = time.time() if now is None else now
    with _hlock:
        return {k: datetime.datetime.fromtimestamp(v["until"]).astimezone().isoformat(timespec="seconds")
                for k, v in _hide.items() if v["until"] > now}


def hidden_text(until):
    return "這一格畫面含金鑰（金鑰資料夾裡檔案的內容），對外隱藏到 %s。" % time.strftime("%H:%M", time.localtime(until))


def reset_hidden():   # 測試用
    with _hlock:
        _hide.clear()
        _storm.clear()
        _seen.clear()
        _hits_loaded["on"] = True


# ---------------- 外部同時看幾格 ----------------
_views = {}         # pane -> 最近一次外部讀的時間
_logged = {}        # pane -> 最近一次記「開始看」的時間
_vlock = threading.Lock()


def view_slot(pane, now=None):
    """外部讀某一格之前問：(可以, 要不要記一筆「開始看」)。最近 VIEW_WINDOW 秒內已經在看 MAX_VIEWS 格，新的一格就不給。"""
    now = time.time() if now is None else now
    with _vlock:
        for k in [k for k, t in _views.items() if now - t > VIEW_WINDOW]:
            _views.pop(k, None)
        if pane not in _views and len(_views) >= MAX_VIEWS:
            return False, False
        _views[pane] = now
        first = now - _logged.get(pane, 0) > LOG_EVERY
        if first:
            _logged[pane] = now
        return True, first


# ---------------- 第二段：按鍵、次數上限、認出在問什麼 ----------------
KEYS = ("Enter", "Esc", "Up", "Down", "Tab", "1", "2", "Ctrl+C")
STOP_KEYS = ("Esc", "Ctrl+C")   # 只停、不核准：單獨按時不綁畫面版本（總監 12-06），每次都記一筆   # 跟 bridge.CONSOLE_KEYMAP 同一組
LIMITS = {"送字": 30, "按鍵": 60, "信任": 60}   # 外部每小時上限（設計頁第七節）；按鍵與信任合算
_acts = {"送字": [], "按鍵": []}
_alock = threading.Lock()


_SAY_DROP = re.compile("[\u00ad\u061c\u180e\u200b-\u200f\u202a-\u202e\u2060-\u2064\u2066-\u2069\ufeff]")


def clean_say(text):
    """送進格子的字：零寬字、左右反向字元（U+202E 這類，會讓畫面上看到的跟實際送的不一樣）換成空白（重測 12-06）。
    控制字元、換行由後面的 split 與橋樑的 CTRL 再濾一次。"""
    return _SAY_DROP.sub(" ", str(text))


CTRL_C_GAP = 3       # 秒：同一格兩次 Ctrl+C 至少隔這麼久（連按兩次會讓 Claude 退出）；橋樑那邊同一個數
_ctrl_c = {}
_cclock = threading.Lock()


def ctrl_c_ok(pane, now=None):
    """這一格現在能不能按 Ctrl+C：距上次不到 CTRL_C_GAP 秒回 (False, 原因)。能按就記下時間。"""
    now = time.time() if now is None else now
    with _cclock:
        if now - _ctrl_c.get(pane, 0) < CTRL_C_GAP:
            return False, "這一格剛按過 Ctrl+C，隔 %d 秒再按（連按兩次會讓 Claude 整個退出）" % CTRL_C_GAP
        _ctrl_c[pane] = now
    return True, None


def rate(act, now=None):
    """外部動作的每小時上限。回 (可以, 原因)。可以的話就記一次。"""
    now = time.time() if now is None else now
    k = "送字" if act == "送字" else "按鍵"
    with _alock:
        _acts[k] = [t for t in _acts[k] if now - t < 3600]
        if len(_acts[k]) >= LIMITS[act]:
            return False, "外部這一小時%s已經 %d 次，先停" % (k, LIMITS[act])
        _acts[k].append(now)
    return True, None


_TRUST_MARKS = ("do you trust the files", "trust the files in this folder", "is this a project you created or one you trust",
                "yes, i trust this folder", "yes, proceed")
_MENU_MARKS = ("update now", "skip until next version", "press enter to continue", "do you want to proceed", "❯ 1.", "› 1.")


def detect_ask(screen):
    """畫面最下面 15 行在問什麼：{"kind": "trust"／"menu", "yes_selected": bool, "lines": [那幾行]}；沒有回 None。
    trust＝Claude 的「信任這個資料夾」那一題；yes_selected＝游標停在 1.（Yes）那一行。
    已知限制：依畫面上的字認，Claude 改了提示文字就認不出（認不出時不給信任鈕，照樣可以按 1／Enter）。"""
    lines = [x for x in str(screen or "").split("\n") if x.strip()][-15:]
    low = "\n".join(lines).lower()
    if any(m in low for m in _TRUST_MARKS) and ("trust" in low):
        sel = any(re.match(r"^\s*[│|]?\s*[❯›>]\s*1\.", x) for x in lines)
        return {"kind": "trust", "yes_selected": sel, "lines": lines[-8:]}
    if any(m in low for m in _MENU_MARKS):
        return {"kind": "menu", "yes_selected": False, "lines": lines[-8:]}
    return None


def reset_views():   # 測試用
    with _vlock:
        _views.clear()
        _logged.clear()


# ---------------- 清單 ----------------
def rows(w, panes, sw=None):
    """給畫面的格子清單。外部（owner／observe）不給工作資料夾、對話編號；observe 只給名字、專案、忙或閒。"""
    sw = sw or switches()
    out = []
    for p in panes:
        st = p.get("state")
        if st == "結束":
            continue
        c = can(w, p, sw)
        r = {"id": str(p.get("id", "")), "name": str(p.get("name") or p.get("id") or ""), "project": str(p.get("project") or ""),
             "state": {"忙": "busy", "閒": "idle", "已斷": "gone"}.get(st, "idle"), "can": c}
        if w in ("local", "owner"):
            r.update(kind=str(p.get("kind") or ""), level=str(p.get("level") or ""), model=str(p.get("model") or ""))
        if w == "local":
            r.update(cwd=str(p.get("cwd") or ""), role=str(p.get("role") or ""), herdr_pane=str(p.get("herdr_pane") or ""),   # 總監工具用原本的格號找格（12-28）
                     input=bool(p.get("input")), session=str(p.get("session") or ""))
        out.append(r)
    return out


if __name__ == "__main__":
    print(json.dumps(switches(), ensure_ascii=False))
