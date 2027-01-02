"""格子後端（C8，12-05）：中控台的 AI 格子由誰開、由誰管。

設定 console_config.json 的 pane_backend.kind：
  herdr   這台電腦現在的做法（Herdr＋roster.js）；沒有設定檔時就是它，行為完全照舊。
  jobs    無頭工作（console\\jobs），一件工作算一格。
  bridge  橋樑（不用 Herdr）：中控台自己開偽終端，Claude、Codex 都能當一格、互相傳話。公開包預設。

bridge 另外三個欄位：
  pane_backend.bridge_url                橋樑網址，預設 http://127.0.0.1:8890
  pane_backend.bridge_key_file           橋樑寫出的 view.key（看板鑰匙：只能讀格子清單；在橋樑的鑰匙資料夾，start.py 照這個檔所在的資料夾給橋樑，正式環境放金鑰資料夾 secrets 底下；公開包預設在橋樑 state）
  pane_backend.bridge_console_key_file   橋樑寫出的 state\\console.key（中控台鑰匙：讀清單、讀畫面、送一行字；
                                         不能按鍵、開關格、核准卡）。沒填就用 view.key 同一個資料夾的 console.key。

用在：首頁各格狀態（看板鑰匙）；AI 視窗看畫面與送一句話、固定工作送進格子、監看提醒（中控台鑰匙）。
也可以直接跑：python pane_backend.py watchdog [--once] [--dry-run]（bridge 模式的監看，console_watchdog.js 會轉過來）。
只用標準函式庫。
"""
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

# 12-08 第一次關 Herdr 實測：看門程式是 python pane_backend.py watchdog（這支是 __main__）。卡片同步的 bridge_cards 又
# import pane_backend，會載入第二份：第二份的 load_keys 讀標準輸入時，第一份已經讀完並關掉，拿不到中控台鑰匙，
# 退回讀 console.key 檔（start.py 起的橋樑不寫這個檔）→「橋樑卡同步失敗：找不到 console.key」，信任卡、提醒卡進不了待我處理。
# 所以以主程式身分跑時，把自己登記成 pane_backend：之後誰 import 都拿到同一份（同一把記憶體裡的鑰匙）。
if __name__ == "__main__":
    sys.modules.setdefault("pane_backend", sys.modules[__name__])

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import console_config as _cfg  # noqa: E402

# ---- 本人簽章（12-06 C8 第二段，總監裁決 A）：「本人」的動作另外用一把只有中控台伺服器與橋樑知道的鑰匙簽 HMAC。
# 伺服器只在這次請求的 Cloudflare 憑證驗過、算出是本人（pane_remote.who == "owner"）時才簽。簽的內容：動作、格號、內容雜湊、時間、
# 一次性編號；橋樑驗時間窗並擋重放。
# 鑰匙怎麼交（第二段重測 12-06：Windows venv 那一層啟動程式的環境變數一直留著鑰匙，讀別的行程環境就拿得到）：
# start.py 每次啟動重產中控台鑰匙與簽章鑰匙，設 BRIDGE_KEYS_STDIN=1、從標準輸入（管線）寫一行 JSON 交給橋樑、中控台伺服器、
# 首頁迴圈（首頁迴圈只給中控台鑰匙）。這裡讀完那一行就把標準輸入換成空裝置，鑰匙只在記憶體；環境變數與命令列都沒有。
# 舊的環境變數 BRIDGE_CONSOLE_KEY、BRIDGE_OWNER_SIGN 仍收（測試與手動開發用），收了就從環境刪掉。
_SIGN = {"key": b""}
_CK = {"key": ""}


def _wipe(x):
    """把暫存的 bytes／ASCII 字串內容就地覆寫成 0（CPython 才做；8 字以下不動，免得碰到共用的小物件）。
    鑰匙交接用完的暫存（讀進來的那一行、JSON 文字）盡快覆寫，記憶體裡少留幾份。存起來要用的那一份不能覆寫。"""
    try:
        import ctypes
        if sys.implementation.name != "cpython" or len(x) < 8:
            return
        if isinstance(x, bytes) or (isinstance(x, str) and x.isascii()):
            n = len(x)
            ctypes.memset(id(x) + sys.getsizeof(x) - n - 1, 0, n)
    except Exception:  # noqa: BLE001
        pass


def _read_line0(limit=8192):
    """直接從 fd 0 讀到換行（不經 sys.stdin 的緩衝，免得緩衝區多留一份）。"""
    buf = bytearray()
    while len(buf) < limit and not buf.endswith(b"\n"):
        try:
            b = os.read(0, limit - len(buf))
        except OSError:
            break
        if not b:
            break
        buf += b
        _wipe(b)
    out = bytes(buf)
    for i in range(len(buf)):
        buf[i] = 0
    return out


def _detach_stdin():
    """標準輸入換成空裝置：管線讀完就不留，之後開的子行程也不會繼承到。"""
    try:
        fd = os.open(os.devnull, os.O_RDONLY)
        os.dup2(fd, 0)
        os.close(fd)
        sys.stdin = open(os.devnull, encoding="utf-8")
    except OSError:
        pass


def load_keys():
    """把兩把鑰匙搬進記憶體：BRIDGE_KEYS_STDIN=1 時從標準輸入讀一行 JSON（console_key、owner_sign），否則看舊的環境變數。
    讀了就從環境刪掉。伺服器啟動時由 mods_api 呼叫；import 時也會做一次（首頁迴圈）。回 (有中控台鑰匙, 有簽章鑰匙)。"""
    via = os.environ.pop("BRIDGE_KEYS_STDIN", "") == "1"
    ck = os.environ.pop("BRIDGE_CONSOLE_KEY", "").strip()
    sk = os.environ.pop("BRIDGE_OWNER_SIGN", "")
    if via:
        line = txt = b""
        try:
            line = _read_line0()
            txt = line.decode("utf-8")
            d = json.loads(txt or "{}")
            ck = str(d.get("console_key") or ck).strip()
            sk = str(d.get("owner_sign") or sk)
            d.clear()
        except (OSError, ValueError, AttributeError):
            pass
        finally:
            _detach_stdin()      # 讀完馬上關管線（fd 0 換成空裝置，原本的管線代號跟著關掉）
            _wipe(line)
            _wipe(txt)
    if ck:
        _CK["key"] = ck
    if sk:
        _SIGN["key"] = sk.encode("utf-8")
        if via:
            _wipe(sk)   # 只覆寫從管線讀來的暫存；從環境變數拿的那個字串可能別處還在用
    return bool(_CK["key"]), bool(_SIGN["key"])


def load_sign_key():   # 舊名字（mods_api 舊版呼叫）
    return load_keys()[1]


load_keys()


def sign_content(*parts):
    """要簽的內容 → 字串（橋樑那邊用同一個寫法算）。"""
    return json.dumps(list(parts), ensure_ascii=False, separators=(",", ":"))


def _sign(action, pane, content):
    """回 {"ts","nonce","mac"}；這台沒有簽章鑰匙回 None。"""
    import hashlib
    import hmac
    import secrets as _secrets
    if not _SIGN["key"]:
        return None
    ts, nonce = int(time.time()), _secrets.token_hex(12)
    msg = sign_content(action, str(pane), hashlib.sha256(content.encode("utf-8")).hexdigest(), ts, nonce)
    return {"ts": ts, "nonce": nonce, "mac": hmac.new(_SIGN["key"], msg.encode("utf-8"), hashlib.sha256).hexdigest()}


NO_SIGN = "這台中控台沒有本人簽章鑰匙（要用 start.py 啟動中控台與橋樑），外部本人的動作送不出去"

STATE_EN = {"忙": "busy", "閒": "idle"}


def kind():
    return _cfg.pane_backend()


def why(e):
    """讀不到橋樑的原因，給頁面與紀錄用：不帶例外原文（原文會有本機路徑、網址）。檔案與連線類只給類型和系統說明，其他只給類型。"""
    if isinstance(e, BridgeReplyError):   # 這一類的字是這支自己寫的，沒有路徑
        return str(e)[:80]
    r = getattr(e, "reason", None)        # 連線失敗：URLError 裡面包著真正的原因
    e = r if isinstance(r, OSError) else e
    s = (e.strerror or "") if isinstance(e, OSError) and isinstance(e.strerror, str) else ""
    return "%s：%s" % (type(e).__name__, s[:80]) if s else type(e).__name__


def on():
    """這台有沒有橋樑的格（整台 bridge，或 herdr 模式搬了幾格過去）。"""
    return _cfg.bridge_on()


def moved_to(pane):
    """Herdr 格號搬到橋樑後的角色名；沒搬回 ""。也收 bridge: 開頭的格號（首頁與頁面用的寫法），原樣回。"""
    pane = str(pane or "")
    if pane.startswith("bridge:"):
        return pane if on() else ""
    return _cfg.moved_panes().get(pane, "")


def moved_rows():
    """herdr 模式下搬到橋樑的格：回 (列, 讀不到的原因)。沒搬任何格回 ([], "")；橋樑連不上不丟例外，Herdr 的格照樣顯示。"""
    if kind() != "herdr" or not _cfg.moved_panes():
        return [], ""
    try:
        return bridge_rows(), ""
    except Exception as e:  # noqa: BLE001
        return [], "橋樑的格讀不到：%s" % why(e)


def _url():
    return str(_cfg.get("pane_backend.bridge_url", "http://127.0.0.1:8890")).rstrip("/")


def _read_key(path):
    with open(os.path.expanduser(str(path)), encoding="utf-8") as f:
        return f.read().strip()


def _console_key():
    if _CK["key"]:      # start.py 起橋樑與網站時從標準輸入給同一把，只在記憶體（見 load_keys）
        return _CK["key"]
    ek = os.environ.get("BRIDGE_CONSOLE_KEY", "").strip()
    if ek:
        return ek
    kf = _cfg.get("pane_backend.bridge_console_key_file", "")
    if not kf:
        vk = _cfg.get("pane_backend.bridge_key_file", "")
        if not vk:
            raise ValueError("沒有設定 pane_backend.bridge_console_key_file")
        kf = os.path.join(os.path.dirname(os.path.expanduser(str(vk))), "console.key")
    return _read_key(kf)


def _call(path, headers, body=None, timeout=5):
    """回 (狀態碼, 內容)。連不上丟例外；橋樑回 4xx 時照樣回，讓呼叫端講原因。"""
    data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
    h = dict(headers)
    if data is not None:
        h["Content-Type"] = "application/json"
    req = urllib.request.Request(_url() + path, data=data, headers=h, method="POST" if data is not None else "GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode("utf-8"))
        except ValueError:
            return e.code, {"error": "橋樑回 %d" % e.code}


class BridgeReplyError(ValueError):
    """橋樑有回，但回的是錯誤（例如 500）。跟「設定缺欄位」分開，呼叫端才能照實講（12-07 後續）。"""


def bridge_panes(timeout=5):
    """橋樑的格子清單（原樣），用看板鑰匙。連不上、沒有看板鑰匙都丟例外，由呼叫端標成這一塊讀不到。"""
    kf = _cfg.get("pane_backend.bridge_key_file", "")
    if not kf:
        raise ValueError("沒有設定 pane_backend.bridge_key_file")
    try:
        code, data = _call("/api/panes", {"X-View-Key": _read_key(kf)}, timeout=timeout)
    except json.JSONDecodeError as e:   # 12-07 後續第二輪：橋樑有回、但內容不是 JSON：照實說，不當成設定不完整
        raise BridgeReplyError("橋樑回的內容不是 JSON（第 %d 個字）" % e.pos) from None
    if code != 200 or not isinstance(data, list):
        raise BridgeReplyError("橋樑回的不是清單（%s）" % code)
    return data


def bridge_read(pane, timeout=5):
    """某一格的畫面文字：{"id","state","at_input","screen"}；不行回 {"error"}。pane 可帶 "bridge:" 前綴。"""
    pane = str(pane).split(":", 1)[-1]
    code, data = _call("/api/read?pane=" + urllib.request.quote(pane), {"X-Console-Key": _console_key()}, timeout=timeout)
    return data if code == 200 else {"error": data.get("error") or "讀不到（%s）" % code, "code": code}


def bridge_say(pane, text, src="中控台", timeout=10, owner=False):
    """對某一格送一行字（橋樑會濾控制字元、只在停在輸入框時送）。回 (成功, 原因或 None)。
    12-06 C8 第二段：橋樑不採信 from；「本人」只看 owner（呼叫端要先驗過外部本人的 Cloudflare 憑證，見 bridge_api），
    而且橋樑那邊的中控台鑰匙要是啟動時給的。其餘一律被標成「本機程式」。src 只留在呼叫端自己的紀錄裡。"""
    pane = str(pane).split(":", 1)[-1]
    body = {"pane": pane, "text": text}
    if owner:
        sig = _sign("say", pane, text)
        if not sig:
            return False, NO_SIGN
        body["sig"] = sig
    code, data = _call("/api/say", {"X-Console-Key": _console_key()}, body, timeout=timeout)
    if code == 202:  # 對「只看」以上的格，中控台送的字會變成本人核准卡（總監 12-05）：還沒送進去
        return False, "已變成待本人核准的卡 %s：到橋樑頁按「核准送出」才會送" % (data or {}).get("card", "")
    return (True, None) if code == 200 else (False, data.get("error") or "橋樑回 %d" % code)


# ---- 預先登記的系統訊息範本（總監 12-05）：固定工作、看門提醒的字在設定時由本人確認，橋樑只直送完全相符的字。
# 精靈第三步／設定頁：先用 system_templates() 列給本人看，本人按確認後用 bridge_templates_set() 登記（整份換掉，橋樑留紀錄）。
DUTY_FMT = "[固定工作] %s %s（%s）。照你的工作說明執行這一項，做完或不用做都要用 console_duty.py mark %s %s 記錄。"  # 跟 duty_fire.py 在 Herdr 模式送的字一致
# 橋樑模式多一句（12-06 C8 總監：送進格子的字要標明是排程不是本人）；範本與 duty_fire 都用 duty_text，兩邊一定一樣
DUTY_BY_SCHEDULE = "這一行是排程程式按時自動送的，不是本人打的。"


def duty_text(did, slot, name):
    """橋樑模式送的固定工作字（也是登記給橋樑的範本原文）。"""
    return DUTY_FMT % (did, slot, name, did, slot) + DUTY_BY_SCHEDULE


def duty_target(cfg, duty):
    """橋樑模式這一項送給誰（格號、名字或角色）：這一項的 bridge_to ＞ 整份的 bridge_to ＞ pane（舊寫法，跟 Herdr 共用）。
    Herdr 模式不看 bridge_to，照舊用 pane。12-06 C8：固定工作可以各自送進指定角色的格子。"""
    return str((duty or {}).get("bridge_to") or (cfg or {}).get("bridge_to") or (cfg or {}).get("pane") or "")


POST_PLATFORMS = {"short": ("YouTube Shorts", "TikTok"), "threads": ("Threads",)}   # 跟 post_gate 的 DUTY、PLATFORM 同一套
# 範本裡只放數字和時間，不放編號、標題這種能寫成一句話的字：不然本機程式可以用它夾一句指令，照範本直接送進格子（12-28 審查抓到）
POST_FMT = ("[固定工作] %s 自動發文（%s）：發清單裡代碼 %s 的這一則，只發 %s。底下的指令都在 %s 這個資料夾跑。"
            "先跑 python post_gate.py which 代碼 拿編號，再跑 python post_gate.py check 編號，拿帳號、主題、配樂、文字檔和圖檔的位置，文字一字不改%s。"
            "按發佈前一定要跑 python post_gate.py begin 編號，它說「可以按」才按；說不能就停手。"
            "發完跑 python post_verify.py done 編號 --post-id 平台編號 --url 網址%s。"
            "發不出去就跑 python post_gate.py fail 編號 --why 原因（已經按過發佈的加 --maybe-posted）。"
            "已經在做這一則就不用重來，也不用再 mark。")
NUDGE_FMT = ("[交辦提醒] 你手上有工作太久沒更新，或已經過了期限。先跑 python %s mine --pane %s 看是哪幾件；"
             "還在做就用同一支程式 update 報進度（期限要改用 --due），做完用 done，卡住用 --state blocked。這一行是系統自動送的，不是本人打的。")
ASK_FMT = ("[交辦提醒] %s 在中控台按了「問一下進度」。先跑 python %s mine --pane %s 看是哪一件（最後標「在問進度」的），"
           "用同一支程式 update 報進度；做完用 done。這一行是系統自動送的，不是 %s 打的。")
NOTICE = "[自動發文通報] 自動發文有新的狀況，內容寫在總監頁的對話裡，請去看。這一行是程式自動送的，不是本人打的。"


def post_text(did, slot, code, platform):
    """橋樑模式送的自動發文字（12-28）。跟 Herdr 模式同樣的步驟；code 是 post_gate.code_of(編號) 的六位數字。"""
    return POST_FMT % (slot, did, code, platform, HERE, "；YouTube 標題用文字檔的第一行" if platform == "YouTube Shorts" else "",
                       " --shot 重開網頁的截圖" if platform == "TikTok" else "") + DUTY_BY_SCHEDULE


def nudge_text(pane):
    """橋樑模式的交辦提醒（單件提醒和每日清單共用一句）：不帶標題，是哪幾件由那一格自己查。pane 是原本的 Herdr 格號（工作單上寫的）。"""
    return NUDGE_FMT % (os.path.join(HERE, "console_task.py"), pane)


def ask_text(pane):
    """橋樑模式的「問一下進度」（12-28）：驗過是本人按的才用這一句，跟登記的範本一樣就直接送。不帶標題，是哪一件由那一格自己查。"""
    owner = _cfg.owner_name() if hasattr(_cfg, "owner_name") else "本人"
    return ASK_FMT % (owner, os.path.join(HERE, "console_task.py"), pane, owner)


# ---- 請中控台網站代送（12-28 總監派）：Windows 排程另外叫起來的程式拿不到中控台鑰匙（只在網站與橋樑的記憶體，不寫檔），
# 改成告訴網站「哪一項、哪個時段」或「哪一則」，由網站核對名單、自己組字、用它的鑰匙送。這裡不碰鑰匙，也不能帶要送的字。
RELAY_WAIT = 150   # 秒：網站剛好在重開（連不上）最多等這麼久再試；連上了就不重試，免得送兩次


def site_relay(body, wait=None):
    """body：{"id","slot"}、{"post"}、{"project","task"}（交辦提醒）或 {"notice"}（發文通報）。回 (成功, 說明, 橋樑格號)。"""
    port = _cfg.get("web.port", 8001)
    end = time.monotonic() + (RELAY_WAIT if wait is None else wait)
    op = urllib.request.build_opener(urllib.request.ProxyHandler({}))   # 只連這台，不走代理
    while True:
        req = urllib.request.Request("http://127.0.0.1:%d/__bridge/duty" % int(port), data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
                                     headers={"Content-Type": "application/json", "X-Console-Duty": "1"}, method="POST")
        try:
            with op.open(req, timeout=40) as r:
                d = json.loads(r.read().decode("utf-8"))
            return True, "", str(d.get("pane") or "")
        except urllib.error.HTTPError as e:
            try:
                d = json.loads(e.read().decode("utf-8"))
            except ValueError:
                d = {}
            return False, str(d.get("error") or "網站回 %d" % e.code)[:200], str(d.get("pane") or "")
        except urllib.error.URLError as e:
            if not isinstance(e.reason, ConnectionRefusedError) or time.monotonic() >= end:
                return False, "連不上中控台網站（%s）" % why(e), ""
        except (OSError, ValueError) as e:
            return False, "網站沒有好好回（%s），不確定有沒有送到" % type(e).__name__, ""
        time.sleep(min(10, max(0.2, end - time.monotonic())))


def watch_text(project, mins, owner):
    """看門提醒的字（watchdog_tick 送的就是這個）；mins=None 表示一直沒訊號。"""
    return ("[中控台看門程式] 你的中控台監看已經 %s 分鐘沒有訊號（專案頁：%s），應該是背景程式停了。請立刻重掛 "
            "python %s %s --resume，並看一下這段時間 %s 有沒有留言沒處理。這是程式自動通知，不用回覆。"
            % ("很多" if mins is None else mins, project, os.path.join(HERE, "console_watch.py"), project, owner))


def _tid(*parts):
    """範本 id：英數部分＋原文雜湊前 8 碼（角色名是中文時才不會撞在一起）。"""
    import hashlib
    raw = "-".join(str(x) for x in parts)
    return (re.sub(r"[^A-Za-z0-9_-]", "", raw)[:30] + "-" + hashlib.sha1(raw.encode("utf-8")).hexdigest()[:8]).lstrip("-")


def system_templates():
    """這台目前該登記的範本：duties.json 每個固定工作的每個時段一筆（送給 duty_target：bridge_to 或 pane），
    看門提醒每個 watch_roles 角色兩筆（分鐘數用 {num}、一直沒訊號用「很多」）。"""
    out = []
    try:
        panes = bridge_panes() if on() else []
    except Exception:  # noqa: BLE001  橋樑沒開：照設定檔寫的名字登記，提醒那幾筆等開了再列
        panes = []
    moved = _cfg.moved_panes()

    def to_of(who):   # 設定寫的是原本的格號時換成橋樑的角色名（橋樑比對範本只認格號、名字、角色）
        p = find_pane(moved.get(who, who), panes)
        return str(p.get("role") or p.get("name")) if p else who
    df = os.path.join(HERE, "duties.json")
    if os.path.isfile(df):
        cfg = json.load(open(df, encoding="utf-8-sig"))
        posts = os.path.isfile(os.path.join(HERE, "post_sweep.py"))
        for d in cfg.get("duties", []):
            to = to_of(cfg.get("pane", "") if moved else duty_target(cfg, d))
            for slot in d.get("slots", []) if not (posts and d["id"] in POST_PLATFORMS) else []:   # 自動發文不用時段那一句
                out.append({"id": _tid("duty", d["id"], slot.replace(":", "")), "kind": "固定工作", "to": to,
                            "text": duty_text(d["id"], slot, d.get("name", d["id"]))})
            for plat in POST_PLATFORMS.get(d["id"], ()) if posts else []:   # 每個平台一筆
                out.append({"id": _tid("post", d["id"], plat), "kind": "固定工作", "to": to, "text": post_text(d["id"], "{time}", "{num}", plat)})
    if panes:   # 12-28：交辦提醒、問一下進度（上級鏈到得了總監的每一格各一筆）與自動發文的通報（總監那格一筆）
        import console_task
        rs = console_task.roles()
        old = {v: k for k, v in moved.items()}
        for p in panes:
            hp = str(p.get("herdr_pane") or old.get(p.get("role")) or "")
            to = str(p.get("role") or p.get("name") or "")
            if not hp or not to or p.get("kind") == "shell" or not console_task.pane_ok(hp, rs):
                continue
            out.append({"id": _tid("nudge", hp), "kind": "固定工作", "to": to, "text": nudge_text(hp)})
            out.append({"id": _tid("ask", hp), "kind": "固定工作", "to": to, "text": ask_text(hp)})
            if hp in console_task.director_panes(rs):
                out.append({"id": _tid("notice", hp), "kind": "固定工作", "to": to, "text": NOTICE})
    owner = _cfg.owner_name() if hasattr(_cfg, "owner_name") else "本人"
    for role, project in (_cfg.get("pane_backend.watch_roles", {}) or {}).items():
        t = watch_text(project, 0, owner).replace(" 0 分鐘", " {num} 分鐘", 1)
        out.append({"id": _tid("watch", role), "kind": "看門", "to": role, "text": t})
        out.append({"id": _tid("watch", role, "many"), "kind": "看門", "to": role, "text": watch_text(project, None, owner)})
    return out


def bridge_templates_get(timeout=5):
    code, data = _call("/api/templates", {"X-Console-Key": _console_key()}, timeout=timeout)
    return (data, None) if code == 200 else (None, (data or {}).get("error") or "橋樑回 %d" % code)


def bridge_templates_set(templates, by="設定", timeout=10):
    """送一份範本給橋樑（整份換掉）。中控台鑰匙送的會先變成本人核准卡：回 ({"card": cN}, 說明)；格式不對回 (None, 原因)。"""
    code, data = _call("/api/templates", {"X-Console-Key": _console_key()}, {"templates": templates, "by": by}, timeout=timeout)
    if code == 202:  # 中控台送的範本要本人在橋樑頁核准才生效（142e7ac 之後）：回 ({"card": cN}, 說明)
        return {"card": (data or {}).get("card", "")}, "範本已變成待本人核准的卡 %s：請本人到橋樑頁看過全文、按「核准送出」才生效" % (data or {}).get("card", "")
    return (data.get("templates"), None) if code == 200 else (None, (data or {}).get("error") or "橋樑回 %d" % code)


def bridge_keys(pane, keys, screen_sha, timeout=10):
    """外部本人按常用鍵（12-06 C8 第二段）：keys 是 bridge.CONSOLE_KEYMAP 裡的名字；screen_sha 是本人看到的那一版原始畫面的 sha256，
    橋樑在那一格的鎖裡比對，對不上就不按（回 409、changed=True）。回 (狀態碼, 內容)。"""
    pane = str(pane).split(":", 1)[-1]
    sig = _sign("keys", pane, sign_content(list(keys), screen_sha))
    if not sig:
        return 403, {"error": NO_SIGN}
    return _call("/api/console_keys", {"X-Console-Key": _console_key()}, {"pane": pane, "keys": list(keys), "screen_sha": screen_sha, "sig": sig},
                 timeout=timeout)


def bridge_switch(pane, model, by="中控台", timeout=10, effort=""):
    """換模型：橋樑在背景等閒、收掉、用新模型接回原對話。回 (進度, 原因或 None)。
    effort（12-28）：連強度一起換；角色表要先改好，橋樑只核對、重開時照角色表帶。"""
    pane = str(pane).split(":", 1)[-1]
    body = dict({"pane": pane, "model": model, "by": by}, **({"effort": effort} if effort else {}))
    code, data = _call("/api/model", {"X-Console-Key": _console_key()}, body, timeout=timeout)
    return (data, None) if code == 200 else (None, data.get("error") or "橋樑回 %d" % code)


def bridge_compact(pane, note="", timeout=10):
    """壓縮一格的對話：橋樑在輸入框打「/compact 固定那一句」。只在那格閒著、停在輸入框時送；note 要是本人確認過的範本，不然橋樑不收。回 (成功, 原因或 None)。"""
    pane = str(pane).split(":", 1)[-1]
    code, data = _call("/api/compact", {"X-Console-Key": _console_key()}, {"pane": pane, "note": note}, timeout=timeout)
    return (True, None) if code == 200 else (False, data.get("error") or "橋樑回 %d" % code)


def bridge_switch_job(timeout=5):
    """最近一次換模型的進度（跟 pane_model 的 Herdr 版同一個樣子，pane 加 bridge: 前綴）；沒有回 None。"""
    code, data = _call("/api/switch", {"X-Console-Key": _console_key()}, timeout=timeout)
    if code != 200 or not isinstance(data, dict) or not data:
        return None
    data["pane"] = "bridge:" + str(data.get("pane", ""))
    return data


def bridge_cards(timeout=5):
    """12-06 C8：橋樑的提醒、越權、接回三種卡（含已處理的；中控台鑰匙）。"""
    code, data = _call("/api/cards", {"X-Console-Key": _console_key()}, timeout=timeout)
    if code != 200 or not isinstance(data, list):
        raise RuntimeError((data or {}).get("error") if isinstance(data, dict) else "橋樑回 %d" % code)
    return data


def bridge_card_decide(uid, ok, by="登入", kind="", text_sha="", timeout=10):
    """本人在中控台按卡：回 (狀態碼, 內容)。只有確認過本人登入的請求才可以叫這個（bridge_api._card）。
    kind／text_sha＝本人在畫面上看到的「種類、從誰、傳給誰、格號、內文（前 2400 字）」這個 JSON 清單的 sha256；橋樑對不上就不按。"""
    sig = _sign("card", uid, sign_content(bool(ok), kind, text_sha))
    if not sig:
        return 403, {"error": NO_SIGN}
    return _call("/api/card_console", {"X-Console-Key": _console_key()},
                 {"uid": uid, "ok": bool(ok), "kind": kind, "text_sha": text_sha, "sig": sig}, timeout=timeout)


def find_pane(who, panes=None):
    """格號、名字、角色或原本的 Herdr 格號 → 橋樑清單裡的那一格（活著的優先）；沒有回 None。"""
    who = str(who).split(":", 1)[-1] if str(who).startswith("bridge:") else str(who)
    cands = [p for p in (panes if panes is not None else bridge_panes()) if who and who in (p.get("id"), p.get("name"), p.get("role"), p.get("herdr_pane"))]
    live = [p for p in cands if p.get("state") not in ("已斷", "結束")]
    return (live or cands or [None])[0]


def bridge_rows():
    """跟 home_status.jobs_rows() 同一個樣子：{"pane","label","state","project","account","model","idle_min"}，
    另外帶 identity（角色）、kind、session、cwd、reported_at（最後回報：傳話或狀態檔更新，秒）。已斷、已結束的格不列。"""
    rows = []
    for p in bridge_panes():
        st = p.get("state")
        if st in ("已斷", "結束"):
            continue
        state = "shell" if p.get("kind") == "shell" else STATE_EN.get(st, "idle")
        rows.append({"pane": "bridge:" + str(p.get("id", "")), "label": str(p.get("name") or p.get("id") or ""),
                     "state": state, "project": str(p.get("project") or ""), "account": str(p.get("account") or ""),   # 帳號名稱（不是資料夾）
                     "model": str(p.get("model") or ("Codex" if p.get("kind") == "codex" else "")),
                     "idle_min": p.get("idle_min") if isinstance(p.get("idle_min"), int) else None,
                     "identity": str(p.get("role") or p.get("name") or ""), "kind": p.get("kind", ""),
                     "session": str(p.get("session") or ""), "cwd": str(p.get("cwd") or ""),
                     "config_dir": str(p.get("config_dir") or ""),   # 12-06 C8：首頁額度、花費照它找對話紀錄
                     "reported_at": p.get("reported_at") if isinstance(p.get("reported_at"), int) else None})
    return rows


# ---------------- 監看（bridge 模式；取代 console_watchdog.js 的 Herdr 做法） ----------------
# Herdr 版：每格背景跑 console_watch.py，寫 data\alive.json；超過 3 分鐘沒更新、那格又還在，就叫它重掛。
# 橋樑版一樣看 alive.json，但「哪幾格要掛監看」看橋樑角色表的 console_watch（info 的 role 對到中控台設定
# pane_backend.watch_roles：{角色: 專案}），通知改成用中控台鑰匙送一行字進那一格（不用再開一個 Claude 傳話）。
# 格子本身掉線（已斷／結束）由橋樑常駐自己接回，這裡只記一筆。

STALE_MIN, REPEAT_MIN = 3, 15


def _alive_at(project):
    import console_lib
    try:
        with open(os.path.join(console_lib.data_dir(project), "alive.json"), encoding="utf-8") as f:
            at = json.load(f).get("at")
        return time.mktime(time.strptime(str(at)[:19], "%Y-%m-%dT%H:%M:%S"))
    except (OSError, ValueError, SystemExit):
        return 0


def watchdog_tick(state, dry=False, log=print, now=None):
    now = now or time.time()
    watch = _cfg.get("pane_backend.watch_roles", {}) or {}
    if not isinstance(watch, dict) or not watch:
        return state
    try:
        panes = bridge_panes()
    except Exception as e:  # noqa: BLE001
        log("讀不到橋樑：%s" % e)
        return state
    for role, project in watch.items():
        p = find_pane(role, panes)
        key = "%s|%s" % (role, project)
        at = _alive_at(project)
        mins = int((now - at) // 60) if at else 999
        if at and mins < STALE_MIN:
            if state.pop(key, None):
                log("恢復 %s（%s）" % (role, project))
            continue
        if not p or p.get("state") in ("已斷", "結束"):
            if not (state.get(key) or {}).get("down"):
                log("%s（%s）監看沒訊號，但這一格已斷／不在；橋樑常駐會接回，這裡不通知" % (role, project))
            state[key] = {"down": True}
            continue
        if now - (state.get(key) or {}).get("at", 0) < REPEAT_MIN * 60:
            continue
        owner = _cfg.owner_name() if hasattr(_cfg, "owner_name") else "本人"
        text = watch_text(project, mins if at else None, owner)  # 跟登記的範本同一個函式
        if dry:
            log("（試跑）會通知 %s：%s" % (p.get("id"), project))
            ok, why = True, None
        else:
            ok, why = bridge_say(p["id"], text, src="看門程式")
            log("通知 %s（%s）：%s" % (p.get("id"), project, "已送" if ok else "沒送：%s" % why))
        state[key] = {"at": now if ok else now - (REPEAT_MIN - 1) * 60}  # 沒送成（對方忙在選單）：一分鐘後再試
    return state


def cards_tick(log=print):
    """12-06 C8：橋樑的提醒、越權、接回卡同步進「待我處理」（bridge_cards.py）。看門程式每分鐘一次；出錯只記一筆，不讓看門程式停。"""
    try:
        import bridge_cards
        bridge_cards.sync(log=log)
    except Exception as e:  # noqa: BLE001
        log("橋樑卡同步失敗：%s" % e)


def watchdog_main(argv):
    once, dry = "--once" in argv, "--dry-run" in argv
    logf = os.path.join(HERE, "console_watchdog.log")

    def log(m):
        line = "%s [bridge] %s" % (time.strftime("%Y-%m-%d %H:%M:%S"), m)
        print(line, flush=True)
        try:
            with open(logf, "a", encoding="utf-8") as f:
                f.write(line + "\n")
        except OSError:
            pass
    log("看門程式啟動（bridge）%s%s" % ("，只跑一次" if once else "", "，試跑" if dry else ""))
    state = {}
    while True:
        state = watchdog_tick(state, dry, log)
        if not dry:
            cards_tick(log)
        if once:
            return 0
        time.sleep(60)


if __name__ == "__main__":
    if sys.argv[1:2] == ["watchdog"]:
        sys.exit(watchdog_main(sys.argv[2:]))
    print(__doc__)
