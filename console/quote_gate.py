# 原話不外顯的伺服器端閘門（12-07 總監，t20261207_123015_449）。
#
# 「本人直接對接的專案」（console_task.private_projects：角色表的上級鏈到不了總監、或 projects.json 標了 quote_private；
# 角色表讀不到時一律全部算）的原話，只給「那個專案自己的頁面」。別的頁面（例如總監頁）與沒說明來源的直接呼叫：
#   - <專案>/控制台/data/tasks.json   只給摘要：每件的狀態、負責格、時間；標題換成固定字，沒有備註與結果
#   - <專案>/控制台/data/chat.jsonl   只給每則的 from、at、是不是系統代寫；沒有內文、沒有附件
#   - alive.json 與圖片影片聲音照給（沒有原話）
#   - data 底下其他的文字檔（回饋、釘選、送達紀錄、模組資料……）一律不給（403）
#   - /__console/<專案>/state、events（整段對話）與 /__mods/ 的讀取（GET）一律不給（403）；peek 只有數字，照給
#   - 資料夾列表只有檔名，照給
# 「是哪個專案的頁面」由頁面在網址帶 cp=<目前專案>（console\src\base.html 的 cpUrl；fetch 與 EventSource 都經過它）。
# cp 是頁面自己帶的、不是身分（12-07 總監重測退回三）：只有伺服器判成「本人、而且 Cloudflare 簽章驗過」
# （外層 _who_is 是 owner、模組是 sig_ok）時才認 cp；本機程式、沒驗過的一律當成別的頁面。
# 判斷一律用伺服器真正要送的那個檔的真實路徑（realpath：大小寫、資料夾名尾巴的點、8.3 短檔名都還原；退回一），
# 不比對網址字串；路徑裡磁碟代號以外有冒號（NTFS 的 ::$DATA 這種）直接 403。
#
# 判斷不了（角色表、專案清單讀不到或程式出錯）：一律當成不外顯，寧可少顯示。專案清單讀不到時（退回二），
# 路徑落在任何「<資料夾>/控制台/data/」底下都算不外顯的專案。
# 閘門自己壞掉（第二輪重測退回，總監 12-07）：任何失敗（含 SystemExit，KeyboardInterrupt 以外的 BaseException）
# 只有兩種結果——「控制台/data」底下的不給、其他（頁面、圖、一般檔）照常送；網站不能因此停擺。
# 失敗寫一行進伺服器紀錄（標準錯誤），同一原因一分鐘最多一行。這裡不呼叫會 sys.exit 的 console_lib.project_dir／data_dir。
# 判斷與送出是同一個動作（第三輪重測退回，總監 12-07：檔案在判斷那一刻不存在、伺服器之後自己開檔就送出原檔）：
# 外層的靜態檔一律由 open_static 開檔，整個請求只開這一次；判斷用「網址對到的路徑」與「這個開著的檔案的真實路徑」
# （Windows 從檔案把手查，不是另外查路徑），兩個只要有一個落在不外顯專案的 data 底下就算；摘要也從同一個把手讀。
# 開不了（不存在、是資料夾）就回 404，伺服器不再自己開檔。
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
import console_lib as L  # noqa: E402
import console_task as T  # noqa: E402

SUMMARY_TITLE = "（原話只在該專案的頁面）"
PASS_FILES = {"alive.json", "listen.json"}   # data 底下照給的文字檔（只有時間、格號、有沒有人在聽）
MEDIA_EXT = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".avif", ".mp4", ".mov", ".webm", ".m4v",
             ".mp3", ".wav", ".ogg", ".m4a", ".flac", ".opus"}
TASK_KEYS = ("id", "state", "owner", "pane", "msg", "eta", "opened_at", "updated_at", "closed_at", "nudged_at", "nudged_for",
             "archived_at", "done_by", "done_by_claimed", "start_at", "after",
             "due", "due_guess", "waiting_since", "resurfaced_at")   # 12-08 交辦徽章：只有時間與真假，不帶內容
SUB_KEYS = {"said": ("at", "by", "chat_id"), "verified": ("at", "by"), "reported": ("at", "by", "claimed", "same")}
CHAT_TAIL = 131072   # 位元組：chat.jsonl 只摘最後這一段（任務監控本來就只讀尾巴）
_CACHE = {"at": 0.0, "v": None}
TTL = 5.0
_NOTED = {}


def note(reason):
    """閘門判斷失敗：寫一行進伺服器紀錄（標準錯誤）；同一原因一分鐘最多一行。"""
    now = time.monotonic()
    if now - _NOTED.get(reason, -1e9) < 60:
        return
    _NOTED[reason] = now
    try:
        sys.stderr.write("原話閘門判斷不了（%s）：控制台/data 底下的先不給，其他照常\n" % reason)
        sys.stderr.flush()
    except Exception:  # noqa: BLE001
        pass


def _mark(fs_path):
    """路徑（原樣與真實路徑都看）落在任何「控制台/data」底下、而且不是圖片影片聲音或 alive.json：判斷不了時一律不給的那一類。"""
    m = os.sep + os.path.normcase(L.CONSOLE_DIR) + os.sep + os.path.normcase("data")
    cands = [os.path.normcase(str(fs_path))]
    try:
        cands.append(os.path.normcase(os.path.realpath(fs_path)))
    except BaseException as e:  # noqa: BLE001
        if isinstance(e, KeyboardInterrupt):
            raise
    if not any((m + os.sep) in c or c.endswith(m) for c in cands):
        return False
    base = os.path.basename(cands[-1])   # 圖片影片聲音與 alive.json 沒有原話：判斷不了時也照給（總監：圖片照常送）
    return not (base in PASS_FILES or os.path.splitext(base)[1] in MEDIA_EXT)


def _norm(p):
    return T._norm(p)


def private_set():
    """{專案 path}；判斷不了回 None（＝每個專案都當不外顯）。5 秒內重用。"""
    now = time.monotonic()
    if _CACHE["v"] is not None and now - _CACHE["at"] < TTL:
        return _CACHE["v"]
    try:
        v = {_norm(p) for p in T.private_projects()}
    except BaseException as e:  # noqa: BLE001  含 SystemExit
        if isinstance(e, KeyboardInterrupt):
            raise
        note("不外顯名單：%s" % type(e).__name__)
        _CACHE.update(at=0.0, v=None)
        return None
    _CACHE.update(at=now, v=v)
    return v


def is_private(project):
    s = private_set()
    return s is None or _norm(project) in s


def same_page(project, cp, owner):
    """這個請求算不算「那個專案自己的頁面」：網址的 cp 等於專案，而且是本人簽章驗過（owner＝True）。"""
    return bool(owner) and bool(cp) and _norm(cp) == _norm(project)


_DIRS = {"at": 0.0, "key": None, "v": None}


def _data_dirs():
    """[(專案 path, data 資料夾的路徑（normcase）)]；projects.json 讀不到、壞掉、空的、不是清單回 None。5 秒內重用。
    每個專案放兩筆：網站根目錄底下的原位置，與它的真實路徑（搬到工作室資料夾的專案靠這筆）。
    第五輪（總監 12-07）：真實路徑是取的那一刻算的；那一刻甲的 data 被換成指到私的 junction，甲這筆就會指到私的資料夾。
    所以一個檔同時對到好幾個專案時，_classify 一律算不外顯的那個（原位置那筆保證私的檔一定對得到私）。"""
    try:
        root = L.remote_root()
        path = os.path.join(root, L.CONSOLE_DIR, "projects.json")
        st = os.stat(path)
        key = (st.st_mtime_ns, st.st_size)
    except OSError:
        return None
    now = time.monotonic()
    if _DIRS["key"] == key and now - _DIRS["at"] < TTL:
        return _DIRS["v"]
    try:
        with open(path, encoding="utf-8-sig") as f:
            a = json.load(f)
    except (OSError, ValueError):
        return None
    if not isinstance(a, list):
        return None
    out = []
    for p in a:   # 不用 console_lib.project_dir（對不回根目錄的 junction 會 sys.exit）：直接取真實路徑
        if isinstance(p, dict) and isinstance(p.get("path"), str) and p["path"].strip():
            try:
                parts = [x for x in p["path"].replace("\\", "/").split("/") if x]
                lex = os.path.normcase(os.path.join(os.path.realpath(root), *parts, L.CONSOLE_DIR, "data"))
                out.append((p["path"], lex))
                real = os.path.normcase(os.path.realpath(os.path.join(root, *parts, L.CONSOLE_DIR, "data")))
                if real != lex:
                    out.append((p["path"], real))
            except (OSError, ValueError, TypeError):
                continue
    if not out:
        return None
    _DIRS.update(at=now, key=key, v=out)
    return out


def _project_of(fs_path):
    """伺服器要送的檔（真實路徑）→ (專案 path, data 底下的相對路徑, 認得)；
    不在任何「控制台/data」底下回 (None, None, None)。
    認得＝False：路徑在某個「<資料夾>/控制台/data/」底下，但專案清單讀不到、或清單裡沒有它（一律當不外顯，專案名用那個資料夾名）。"""
    return _classify(os.path.realpath(fs_path))


def _classify(real):
    """已經是真實路徑的 → (專案 path, data 底下的相對路徑, 認得)；規則同 _project_of。"""
    real = os.path.normcase(real)
    dirs = _data_dirs()
    best, rank = (None, None), None
    for p, d in dirs or ():   # 對到好幾個專案：不外顯的優先，其次資料夾最長的（第五輪）
        if real.startswith(d + os.sep):
            k = (is_private(p), len(d))
            if rank is None or k > rank:
                best, rank = (p, real[len(d) + 1:]), k
    if best[0] is not None:
        return best[0], best[1], True
    parts = real.split(os.sep)
    c, dd = os.path.normcase(L.CONSOLE_DIR), os.path.normcase("data")
    for i in range(len(parts) - 2, 0, -1):
        if parts[i] == c and parts[i + 1] == dd:
            try:
                rr = os.path.normcase(os.path.realpath(L.remote_root()))
                pd = os.sep.join(parts[:i])
                guess = os.path.relpath(pd, rr).replace(os.sep, "/") if pd.startswith(rr + os.sep) else parts[i - 1]
            except Exception:  # noqa: BLE001
                guess = parts[i - 1]
            return guess, os.sep.join(parts[i + 2:]), False
    return None, None, None


def _plain(v):
    return isinstance(v, (str, int, float, bool, type(None)))


def task_summary(t):
    """一件工作的摘要：狀態、負責格、時間、對話編號（連到原話用）；標題換成固定字，不帶備註、原話、回饋、結果內文。"""
    x = {k: t[k] for k in TASK_KEYS if k in t and _plain(t[k])}
    for k, keep in SUB_KEYS.items():
        v = t.get(k)
        if isinstance(v, dict):
            x[k] = {kk: v[kk] for kk in keep if kk in v and _plain(v[kk])}
            if k == "said" and v.get("quote"):   # 有原話：只留「有」（頁面據此寫「原話在某某頁」），內文換固定字
                x[k]["quote"] = SUMMARY_TITLE
    r = t.get("results")
    if isinstance(r, list):   # 只留「有幾項結果」（綠勾要看有沒有結果），內文不給
        x["results"] = [{"kind": str(i.get("kind") or ""), "value": "（在該專案頁）"} for i in r if isinstance(i, dict) and i.get("value")]
    x.update(title=SUMMARY_TITLE, private=True)
    return x


def _tasks_summary(f):
    """f：已經開著的檔案（二進位）。"""
    a = json.loads(f.read().decode("utf-8"))
    out = [task_summary(t) for t in (a if isinstance(a, list) else []) if isinstance(t, dict)]
    return json.dumps(out, ensure_ascii=False).encode("utf-8")


def _chat_summary(f):
    """f：已經開著的檔案（二進位）；只讀最後 CHAT_TAIL 位元組。"""
    size = os.fstat(f.fileno()).st_size
    if size > CHAT_TAIL:
        f.seek(size - CHAT_TAIL)
        f.readline()   # 尾巴的第一行可能是斷的
    raw = f.read()
    lines = []
    for ln in raw.decode("utf-8", "replace").split("\n"):
        if not ln.strip():
            continue
        try:
            m = json.loads(ln)
        except ValueError:
            continue
        if not isinstance(m, dict):
            continue
        x = {"from": m.get("from"), "at": m.get("at"), "private": True}
        if m.get("auto") is True:
            x["auto"] = True
        d = m.get("data")
        if isinstance(d, dict) and d.get("task") and d.get("op"):
            x["data"] = {"op": str(d["op"]), "task": str(d["task"])}
        lines.append(json.dumps(x, ensure_ascii=False))
    return ("\n".join(lines) + ("\n" if lines else "")).encode("utf-8")


def refuse_text(project):
    return ("「%s」是本人直接對接的專案，原話只在它自己的頁面顯示；這裡只給件數、狀態與連結。" % project)


def _refuse(project):
    return 403, "application/json; charset=utf-8", json.dumps({"error": refuse_text(project), "private": True}, ensure_ascii=False).encode("utf-8")


_STREAM = 403, "application/json; charset=utf-8", json.dumps({"error": "這種檔名寫法不提供。"}, ensure_ascii=False).encode("utf-8")


def _final_path(f):
    """開著的檔案的真實路徑（從檔案把手查；不是再查一次路徑，所以檔案之後被搬走換掉也不影響）。查不到回 None。"""
    if os.name != "nt":
        return os.path.realpath("/proc/self/fd/%d" % f.fileno())
    import ctypes
    import msvcrt
    k = ctypes.windll.kernel32
    k.GetFinalPathNameByHandleW.restype = ctypes.c_uint32
    k.GetFinalPathNameByHandleW.argtypes = (ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_uint32, ctypes.c_uint32)
    h = msvcrt.get_osfhandle(f.fileno())
    buf = ctypes.create_unicode_buffer(32768)
    n = k.GetFinalPathNameByHandleW(h, buf, len(buf), 0)
    if not n or n >= len(buf):
        return None
    p = buf.value
    if p.startswith("\\\\?\\UNC\\"):
        return "\\\\" + p[8:]
    return p[4:] if p.startswith("\\\\?\\") else p


def _blocked(v, cp, owner):
    """(專案, 相對路徑, 認得) 這一個判斷：要不要擋（不外顯而且不是它自己的頁面）。"""
    project, _, known = v
    return project is not None and not same_page(project, cp, owner) and not (known and not is_private(project))


def _media(name):
    name = name.lower()
    return name in PASS_FILES or os.path.splitext(name)[1] in MEDIA_EXT


def open_static(fs_path, cp, owner=False):
    """外層送任何靜態檔都由這裡開檔（fs_path＝translate_path 之後的路徑）；整個請求只開這一次，判斷與送出用同一個開著的檔案。
    回 ("file", f)＝照送這個已經開著的檔（呼叫的人負責關）；("resp", 狀態碼, Content-Type, 內容 bytes)＝送這個；
    ("missing", None)＝開不了（不存在、是資料夾、沒權限），回 404。owner＝本人、簽章驗過。
    判斷途中任何失敗：「控制台/data」底下的（圖片影片聲音與 alive.json 以外）403，其他照常送（不讓網站停擺）。"""
    f = None
    try:
        if ":" in os.path.splitdrive(fs_path)[1]:   # NTFS 資料流（::$DATA）這類還原不了的寫法：不送
            return ("resp",) + _STREAM
        try:
            f = open(fs_path, "rb")
        except OSError:
            return "missing", None
        out = _decide(f, fs_path, cp, owner)
        if out[0] != "file":
            f.close()
        return out
    except BaseException as e:  # noqa: BLE001  含 SystemExit
        if isinstance(e, KeyboardInterrupt):
            if f:
                f.close()
            raise
        note("靜態檔：%s" % type(e).__name__)
        return _fallback(f, fs_path)


def _decide(f, fs_path, cp, owner):
    final = _final_path(f)
    if not final:
        raise OSError("查不到開著的檔案的真實路徑")
    # 網址對到的路徑：資料夾部分取真實路徑、最後一段照原樣（最後一段如果是連結，用它自己的名字判斷，不跟過去）
    asked = os.path.join(os.path.realpath(os.path.dirname(os.path.abspath(fs_path))), os.path.basename(fs_path))
    va, vf = _classify(asked), _classify(final)
    if not (_blocked(va, cp, owner) or _blocked(vf, cp, owner)):
        return "file", f
    project = vf[0] if _blocked(vf, cp, owner) else va[0]
    if _media(os.path.basename(final)) and _media(os.path.basename(asked)):
        return "file", f
    name = (vf[1] or "").replace("\\", "/").lower() if vf[0] is not None else ""
    try:
        if name == "tasks.json":
            return "resp", 200, "application/json; charset=utf-8", _tasks_summary(f)
        if name == "chat.jsonl":
            return "resp", 200, "application/x-ndjson; charset=utf-8", _chat_summary(f)
    except (OSError, ValueError):
        pass   # 讀不到或壞掉：不給原檔，照下面回 403
    return ("resp",) + _refuse(project)


def _fallback(f, fs_path):
    """閘門判斷途中失敗：不再用專案清單，只看路徑長相。「控制台/data」底下的文字檔不給，其他照送。"""
    try:
        if f is None:
            if _mark(fs_path):
                return ("resp",) + _refuse("這個專案")
            try:
                f = open(fs_path, "rb")
            except OSError:
                return "missing", None
        final = None
        try:
            final = _final_path(f)
        except Exception:  # noqa: BLE001
            pass
        if _mark(fs_path) or (final is not None and _mark(final)):
            f.close()
            return ("resp",) + _refuse("這個專案")
        return "file", f
    except BaseException as e:  # noqa: BLE001
        if f:
            f.close()
        if isinstance(e, KeyboardInterrupt):
            raise
        return ("resp",) + _refuse("這個專案")


def handle_ok(f, cp, owner=False):
    """/__console/<專案>/state、events、長輪詢每讀一個檔都問這裡（第五輪，總監 12-07：資料夾在判斷之後被換成 junction）：
    f＝已經開著的檔；用它的真實路徑（從檔案把手查）判斷，落在不外顯專案的 data 底下、又不是它自己的頁面就回 False。
    查不到真實路徑也回 False。呼叫的人收到 False 就不送這次的內容（state 回 403、串流停）。"""
    final = _final_path(f)
    if not final:
        return False
    return not _blocked(_classify(final), cp, owner)


def api_ok(project, cp, owner=False):
    """/__mods/ 讀取：這個請求可不可以拿到這個專案的原話。判斷途中失敗＝不可以。"""
    try:
        return not project or same_page(project, cp, owner) or not is_private(project)
    except BaseException as e:  # noqa: BLE001
        if isinstance(e, KeyboardInterrupt):
            raise
        note("模組讀取：%s" % type(e).__name__)
        return False


def dir_ok(data_dir, cp, owner=False, asked=None):
    """/__console/<專案>/state|events：伺服器只知道 data 資料夾，先用真實路徑對回專案再判斷；清單讀不到或對不到一律不外顯。
    asked＝網址上的專案名（第三輪：網址問的是不外顯專案、又不是它自己的頁面，不管資料夾現在指到哪裡都不給）。"""
    try:
        ps = private_set()
        if asked and not same_page(asked, cp, owner) and (ps is None or _norm(asked).lower() in {x.lower() for x in ps}):
            return False, refuse_text(asked)
        project, _, known = _project_of(os.path.join(data_dir, "chat.jsonl"))
        if project is None:
            return True, ""
        ok = same_page(project, cp, owner) or (known and not is_private(project))
        return ok, refuse_text(project)
    except BaseException as e:  # noqa: BLE001  判斷途中失敗：整段對話不給
        if isinstance(e, KeyboardInterrupt):
            raise
        note("整段對話：%s" % type(e).__name__)
        return False, "判斷不了這個專案的原話能不能在這一頁顯示，先不給。"
