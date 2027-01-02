"""中控台模組的通用掛載（12-04 總監派；掛法見 console\\mods\\README.md）。

files_web_server.py 的 do_GET／do_POST 呼叫 handle(h)：不是 /__mods/ 開頭回 False；是的話自己回完、回 True。
  GET  /__mods/list[?project=P]          已啟用的模組（enabled.json），有 project 時只列會出現在那個專案的
  GET  /__mods/<名>/<檔>                 模組資料夾裡的 .html .js .css .svg（不送 .py、.json、隱藏檔）
  GET/POST /__mods/<名>/api/<子路徑>?project=P   交給 mods\\<名>\\api.py 的 handle(req)
把關（模組自己不做）：美術網址一律 403；_console_auth（本人 Cloudflare 登入或本機直連，其他 403）；
POST 要同源、Content-Type 是 JSON、不超過 1MB；project 要在 projects.json 裡。
只有 enabled.json 列的模組才會被送出或執行；空清單＝什麼都不掛，畫面與行為不變。
api.py 依修改時間自動重新載入，模組改程式不用重啟伺服器。
"""
import importlib.util
import json
import os
import re
import sys
import threading
import time
import traceback
from urllib.parse import parse_qs, urlsplit, unquote

HERE = os.path.dirname(os.path.abspath(__file__))
MODS = os.path.join(HERE, "mods")
NAME = re.compile(r"^[a-z0-9_]{1,40}$")
STATIC = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
          ".css": "text/css; charset=utf-8", ".svg": "image/svg+xml"}
MAX_BODY = 1024 * 1024
_cache = {}  # 名 → (api.py 修改時間, 模組物件)
_lock = threading.Lock()


def _start_remote_watch():
    """12-06 C8：伺服器啟動時開「外部權限開關」的背景檢查（pane_remote.start_watch；只在 bridge 模式記），並收好本人簽章鑰匙。失敗不影響其他功能。"""
    try:
        here = os.path.dirname(os.path.abspath(__file__))
        if here not in sys.path:
            sys.path.insert(0, here)
        import pane_remote
        pane_remote.start_watch()
    except Exception:  # noqa: BLE001
        pass
    try:   # 兩把鑰匙：伺服器一啟動就從標準輸入（或舊的環境變數）搬進記憶體，之後開的子行程（jobs 等）拿不到（C8 第二段重測 12-06）
        import pane_backend
        pane_backend.load_keys()
    except Exception:  # noqa: BLE001
        import os as _os
        for k in ("BRIDGE_OWNER_SIGN", "BRIDGE_CONSOLE_KEY", "BRIDGE_KEYS_STDIN"):
            _os.environ.pop(k, None)   # 載不了 pane_backend 也不要讓鑰匙留在環境裡


_start_remote_watch()


def _send(h, obj, code=200, ctype="application/json; charset=utf-8"):
    b = obj if isinstance(obj, bytes) else (obj.encode("utf-8") if isinstance(obj, str) else json.dumps(obj, ensure_ascii=False).encode("utf-8"))
    h.send_response(code)
    h.send_header("Content-Type", ctype)
    h.send_header("Content-Length", str(len(b)))
    h.send_header("Cache-Control", "no-store")
    h.send_header("X-Content-Type-Options", "nosniff")
    h.end_headers()
    if h.command != "HEAD":
        h.wfile.write(b)


def enabled():
    """enabled.json：["shiplist", ...]。壞掉或不是清單都當空的。
    12-09：檔案不在時改讀 enabled.example.json（公開包附的精簡範本；公開包不再附這台的 enabled.json）。兩個都不在＝空的。"""
    p = os.path.join(MODS, "enabled.json")
    if not os.path.isfile(p):
        p = os.path.join(MODS, "enabled.example.json")
    try:
        with open(p, encoding="utf-8-sig") as f:
            v = json.load(f)
    except (OSError, ValueError):
        return []
    return [n for n in v if isinstance(n, str) and NAME.match(n) and os.path.isdir(os.path.join(MODS, n))] if isinstance(v, list) else []


def _meta(name):
    try:
        with open(os.path.join(MODS, name, "mod.json"), encoding="utf-8") as f:
            m = json.load(f)
    except (OSError, ValueError):
        m = {}
    m = m if isinstance(m, dict) else {}
    pj = m.get("projects")
    try:  # 這台的設定檔可以再限定（mods.<名>.projects）：專案名不寫進模組資料夾（會進公開包），寫在本機設定
        import console_config
        lp = console_config.get("mods.%s.projects" % name)
        if isinstance(lp, list) and lp:
            pj = lp
    except Exception:
        pass
    return {"name": name, "title": str(m.get("title") or name)[:40], "tab": str(m.get("tab") or m.get("title") or name)[:12],
            "order": m.get("order") if isinstance(m.get("order"), (int, float)) else 50,
            "projects": [str(x) for x in pj] if isinstance(pj, list) and pj else ["*"],
            # 12-07 協作偵測：mod.json 寫 "api_only": true 的模組只有伺服器端（頁面按鈕呼叫），不出分頁、不在 list 裡
            "api_only": m.get("api_only") is True}


def _projects():
    import console_lib
    v = console_lib.read_projects()   # 換檔瞬間重試（12-06）
    return [p["path"] for p in v if isinstance(p, dict) and isinstance(p.get("path"), str)]


def _data_dir(project, name):
    """<專案>\\控制台\\data\\mods\\<名>\\；專案不對回 None。"""
    import console_lib
    if project not in _projects():
        return None
    try:
        d = console_lib.data_dir(project)  # 專案資料夾不在網站根目錄內、或還沒有控制台時會 sys.exit
    except SystemExit:
        return None
    out = os.path.join(d, "mods", name)
    os.makedirs(out, exist_ok=True)
    return out


def _load(name):
    p = os.path.join(MODS, name, "api.py")
    if not os.path.isfile(p):
        return None
    mt = os.path.getmtime(p)
    with _lock:
        c = _cache.get(name)
        if c and c[0] == mt:
            return c[1]
        spec = importlib.util.spec_from_file_location("console_mod_" + name, p)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _cache[name] = (mt, mod)
        return mod


def send_to_lead(project, name, mtitle, owner, ddir, title, text, files=None, who=None, detail=None, sig=None):
    """模組共用（數值表 HANDOFF 第四節、總監 12-04）：送一則交辦給這個專案的主企劃＝開一筆工作＋對話裡留一則。
    只能在本人按下按鈕的那次 POST 裡呼叫（mods_api 只在 POST 時給、回應送出後就失效）。
    留言開頭標明來源「〔<模組名>〕<本人> 送出」，data.mod 記模組，不偽裝成本人手打的話。
    title ≤40 字；text ≤2000 字；files：data_dir 裡的相對路徑清單。回 {"task", "line"}；不行時丟 ValueError（白話原因）。
    detail（可省，≤4000 字；12-05 總監）：只給主企劃看的完整指令。有給時對話裡只留 text 一行白話，
    detail、檔案與結案指令放進那筆工作（console_task list 印得出）和這一行的 data.detail（console_watch 印得出、頁面收合）。
    who="local"（本機直連）時這一行另記 auth="local"，頁面標「本機」不標本人。
    12-07 總監：這一行會被送進主企劃那一格，等於替本人說話。標本人名字時一定要帶觸發它的那個請求的驗證結果
    （sig＝"ok"，記成 auth＝cf、cf_sig＝ok）；沒有驗過（sig 不是 ok）就不准標本人，丟 ValueError。"""
    import console_feedback as CF
    import console_lib as CL
    if not isinstance(title, str) or not title.strip():
        raise ValueError("標題是空的")
    if not isinstance(text, str) or not text.strip():
        raise ValueError("交辦內容是空的")
    title, text = " ".join(title.split())[:40], text.strip()[:2000]
    if detail is not None and (not isinstance(detail, str) or not detail.strip()):
        raise ValueError("給主企劃的指令是空的")
    if CL.collab_of(project) == "team":
        raise ValueError("多人協作的專案還沒開這個功能")
    local = (who or owner) in ("local", "本機")
    if not local and sig != "ok":
        raise ValueError("這次的 Cloudflare 登入憑證沒驗過，不能用本人的名字交給主企劃")
    root = os.path.realpath(ddir)
    paths = []
    for f in files or []:
        if not isinstance(f, str) or not f or len(f) > 300 or os.path.isabs(f) or ":" in f:
            raise ValueError("檔案要寫模組資料夾裡的相對路徑")
        full = os.path.realpath(os.path.join(root, f))
        if os.path.commonpath([full, root]) != root or not os.path.isfile(full):
            raise ValueError("找不到這個檔：%s" % f)
        paths.append(full)
    if len(paths) > 10:
        raise ValueError("檔案最多 10 個")
    data = CL.data_dir(project)
    win = CL.window_for(data, topic=name)   # 12-22 對話欄上下兩窗：這個模組歸下窗管的，工作算那一格的、那一行寫進那一窗
    ent = next((p for p, d in CL.split_windows(data, on_only=True) if d == win), {}) if win != data else {}
    lead = ent.get("lead") or CL.lead_name(project)
    if ent:   # 模組自己寫的字都說「主企劃」：真的收到的是下窗那一格，就寫它的稱呼
        text = text.replace("等主企劃", "等" + lead)
        detail = detail.replace("等主企劃", "等" + lead) if detail else detail
    ts = CL.now_ts()
    rid = CL.new_id("m")
    with CL.DataLock(data):
        tasks = CF._tasks(data)
        t = {"id": CL.new_id("t"), "title": "%s：%s" % (mtitle, title) if not title.startswith(mtitle) else title, "msg": rid, "owner": lead,
             "state": "doing", "eta": "", "note": "", "opened_at": ts, "updated_at": ts, "closed_at": None, "mod": name}
        done = ("已開工作 %s（專案頁最上面的任務）。做完時標明：\n"
                "python console_task.py %s done %s --kind 改程式|改規格|兩者都改|不用改 --note 做了什麼" % (t["id"], project, t["id"]))
        if ent.get("panes"):
            t["pane"] = ent["panes"][0]
        extra = {}
        if detail is not None:  # 對話只留一行白話；完整指令給主企劃（工作與 data.detail）
            msg = text
            extra["detail"] = t["detail"] = (detail.strip()[:4000] + "\n" + "".join("檔案：%s\n" % p for p in paths) + done)
        else:
            msg = "〔%s〕%s 送出：%s\n%s\n" % (mtitle, owner, title, text) + "".join("檔案：%s\n" % p for p in paths) + done
        tasks.append(t)
        CL.write_json(os.path.join(data, "tasks.json"), tasks)
        # auto：系統代寫（本人按了模組的鍵，字是程式組的）；任務監控不把它算成「本人說了話沒人回」，進度看這件工作（總監 12-05）
        line = {"id": rid, "at": ts, "from": "boss", "who": who or owner, "by": "", "kind": "chat", "text": msg, "auto": True,
                "data": dict({"mod": name, "task": t["id"], "op": "send_to_lead", "files": paths}, **extra)}
        if local:
            line["auth"] = "local"
        else:
            line["auth"], line["cf_sig"] = "cf", "ok"   # 上面已確認 sig＝ok（觸發它的那個請求驗過）
        CL.append_window(data, line, topic=name)
    return {"task": t["id"], "line": rid}


def task_status(project, name, tid):
    """這個模組送出的那筆工作：還沒結案 "open"、結案 "done"、找不到（或不是這個模組送的）None。"""
    import console_feedback as CF
    import console_lib as CL
    if not isinstance(tid, str):
        return None
    data = CL.data_dir(project)
    for t in CF._tasks(data):
        if isinstance(t, dict) and t.get("id") == tid and t.get("mod") == name:
            return "done" if t.get("state") == "done" else "open"
    # 12-07 交辦清單：結案超過 24 小時的已從 tasks.json 收進歸檔；歸檔裡有就照樣回 "done"
    try:
        import console_task as CT
        for t in CT.archive_read(data):
            if t.get("id") == tid and t.get("mod") == name:
                return "done" if t.get("state") == "done" else "open"
    except (OSError, ImportError):
        pass
    return None


def _allowed(h):
    """可繼續時回 _console_auth 的結果 (email, who, auth)；False＝已經回過 403（或 _console_auth 自己回過）。
    12-05 總監：只用這個結果決定「標成誰」，誰可以進來照舊由 _console_auth 決定（這裡一行判斷都沒改）。"""
    if getattr(h, "_on_art_host", None) and h._on_art_host():
        _send(h, {"error": "這個網址不能用中控台模組"}, 403)
        return False
    auth = h._console_auth()
    if not auth:  # 不通過時它自己回了 403
        return False
    if h.command == "POST" and not h._same_origin():
        _send(h, {"error": "只接受中控台頁面送來的請求"}, 403)
        return False
    return auth if isinstance(auth, tuple) else ("", "local", "local")


def sig_check(h, auth):
    """auth＝cf 時這次請求的 Cloudflare 登入憑證驗不驗得過：回 (True/False, 原因)；不是 cf 回 (None, "")。
    沒有請求可驗（h 是 None）當成驗不過。"""
    if not (isinstance(auth, tuple) and len(auth) == 3 and auth[2] == "cf"):
        return None, ""
    if h is None:
        return False, "沒有請求可驗"
    try:
        import cf_access
        # 伺服器的 _console_auth 已確認登入欄位是本人信箱才給 cf；沒有 owner_emails 的呼叫端（模組測試）就用那個信箱
        return cf_access.request_ok(h, getattr(h, "owner_emails", None) or frozenset([str(auth[0] or "").strip().lower()]))
    except Exception as e:  # noqa: BLE001
        return False, "驗的時候出錯：%s" % type(e).__name__


def caller_label(auth, h=None):
    """標成誰（12-05 總監）：只有 Cloudflare 登入成本人（auth == "cf"）才用本人的名字；本機直連（各格的程式、測試、
    直接打 API）一律「本機」。回 (顯示用的名字, 對話那一行的 who 欄)：本機的 who 是 "local"（頁面顯示成「本機」）。
    12-07 總監：auth＝cf 只看登入欄位，本機程式自己帶信箱標頭就能冒充；所以還要這次的登入憑證驗過（不論 observe／enforce），
    驗不過一律當「本機」。核准合併、開新專案、試金鑰這些閘門都看這裡回的名字，驗不過就不放行。"""
    import console_config
    if sig_check(h, auth)[0]:
        name = (console_config.get("owner.name") or "本人") if hasattr(console_config, "get") else "本人"
        return name, name
    return "本機", "local"


def _body(h):
    if (h.headers.get("Content-Type") or "").split(";")[0].strip().lower() != "application/json":
        return "要用 JSON 送"
    try:
        n = int(h.headers.get("Content-Length") or 0)
    except ValueError:
        return "長度不對"
    if n > MAX_BODY:
        h.close_connection = True  # 沒讀內容就回，這條連線不能再用
        return "內容超過 1MB"
    try:
        return json.loads(h.rfile.read(n).decode("utf-8") or "null")
    except (ValueError, UnicodeDecodeError):
        return "JSON 格式不對"


def handle(h):
    u = urlsplit(h.path)
    path = unquote(u.path)
    if path.startswith("/__bridge/"):  # 12-05 C8：AI 視窗看畫面與送一句話（bridge_api.py；只限本機、只在 bridge 模式）
        import bridge_api
        return bridge_api.handle(h)
    if not path.startswith("/__mods/"):
        return False
    if h.command not in ("GET", "HEAD", "POST"):
        _send(h, {"error": "不支援這個方法"}, 405)
        return True
    auth = _allowed(h)
    if not auth:
        return True
    q = {k: v[-1] for k, v in parse_qs(u.query).items()}
    parts = path[len("/__mods/"):].split("/")
    if parts == ["_viewport"]:
        if h.command != "POST":
            _send(h, {"error": "不支援這個方法"}, 405)
            return True
        return _viewport(h, auth)
    on = enabled()
    if parts == ["list"]:
        if h.command == "POST":
            _send(h, {"error": "不支援這個方法"}, 405)
            return True
        out = [m for m in (_meta(n) for n in on) if q.get("all") == "1" or not m["api_only"]]   # ?all=1 連只有 API 的也列（頁面用來判斷有沒有裝）
        if q.get("project"):
            out = [m for m in out if "*" in m["projects"] or q["project"] in m["projects"]]
        _send(h, sorted(out, key=lambda m: (m["order"], m["name"])))
        return True
    name = parts[0]
    if not NAME.match(name) or name not in on:
        _send(h, {"error": "沒有這個模組"}, 404)
        return True
    rest = parts[1:]
    if rest[:1] == ["api"]:
        pjs = _meta(name)["projects"]
        if "*" not in pjs and q.get("project", "") not in pjs:
            _send(h, {"error": "這個專案沒有開這個模組"}, 404)
            return True
        return _api(h, name, "/".join(rest[1:]), q, auth)
    if h.command == "POST":
        _send(h, {"error": "不支援這個方法"}, 405)
        return True
    if rest and rest[-1].lower().endswith(".html"):  # 頁面也照專案限定（總監 12-04）：沒帶 project 或沒開給那個專案就 403
        pjs = _meta(name)["projects"]
        pj = q.get("project", "")
        if not pj or pj not in _projects() or ("*" not in pjs and pj not in pjs):
            _send(h, {"error": "這個專案沒有開這個模組"}, 403)
            return True
    return _static(h, name, rest)


# ---- 手機畫面診斷（12-05 總監）：設定裡開了「畫面診斷」的手機，打字時送可視區數字來，一筆一行記下 ----
# 只收固定幾個數字欄與一個時機標記，不收任何文字內容；瀏覽器資訊只留系統／Safari 版本號。檔案到 2MB 就不再寫。
_VP_INT = ("vh", "vt", "ih", "ch", "iw", "sy", "base", "kb", "focus", "top", "at", "ab", "bot", "dk", "sh")
_VP_WHY = ("focus", "resize", "settled", "blur", "after")
_VP_LOCK = threading.Lock()


def _viewport_log_path():
    try:
        import site_paths
        root = site_paths.STUDIO_ROOT
    except Exception:  # noqa: BLE001
        root = os.environ.get("STUDIO_ROOT") or ""
    return os.path.join(root, "console", "logs", "viewport.log") if root else ""


def _viewport(h, auth):
    b = _body(h)
    if not isinstance(b, dict):
        _send(h, {"error": b if isinstance(b, str) else "格式不對"}, 400)
        return True
    vals = []
    for k in _VP_INT:
        v = b.get(k)
        if isinstance(v, bool) or not isinstance(v, (int, float)) or v != v or abs(v) > 100000:
            v = None
        vals.append("%s=%s" % (k, "-" if v is None else int(v)))
    d = b.get("dpr")
    vals.append("dpr=%s" % (round(float(d), 2) if isinstance(d, (int, float)) and not isinstance(d, bool) and 0 < d < 10 else "-"))
    why = b.get("why") if b.get("why") in _VP_WHY else "-"
    ua = h.headers.get("User-Agent") or ""
    m = re.search(r"(?:iPhone|CPU) OS (\d+(?:_\d+){0,2})", ua)
    m2 = re.search(r"Version/(\d+(?:\.\d+){0,2})", ua)
    sysv = ("iOS" + m.group(1).replace("_", ".")) if m else ("Android" if "Android" in ua else "other")
    line = "%s %s %s Safari%s %s %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), caller_label(auth, h)[0], sysv, m2.group(1) if m2 else "-", why, " ".join(vals))
    p = _viewport_log_path()
    if p:
        with _VP_LOCK:
            try:
                os.makedirs(os.path.dirname(p), exist_ok=True)
                if not os.path.exists(p) or os.path.getsize(p) < 2 * 1024 * 1024:
                    with open(p, "a", encoding="utf-8") as f:
                        f.write(line)
            except OSError:
                pass
    _send(h, {"ok": True})
    return True


def _static(h, name, rest):
    root = os.path.realpath(os.path.join(MODS, name))
    if not rest or any(p in ("", ".", "..") or p.startswith(".") or "\\" in p or ":" in p for p in rest):
        _send(h, {"error": "沒有這個檔"}, 404)
        return True
    p = os.path.realpath(os.path.join(root, *rest))
    ext = os.path.splitext(p)[1].lower()
    if os.path.commonpath([p, root]) != root or ext not in STATIC or not os.path.isfile(p):
        _send(h, {"error": "沒有這個檔"}, 404)
        return True
    with open(p, "rb") as f:
        _send(h, f.read(), 200, STATIC[ext])
    return True


def _foreign(project, cp, owner):
    """(True, 原因)＝這個請求不能拿到這個專案的原話（quote_gate.py）。owner＝本人、簽章驗過（只有這時才認網址的 cp；12-07 總監重測退回三）。
    載不到 quote_gate 時：不是那個專案自己的頁面（cp＋本人驗過）就一律當不能（寧可少顯示）。"""
    try:
        if HERE not in sys.path:
            sys.path.insert(0, HERE)
        import quote_gate
        return (not quote_gate.api_ok(project, cp, owner)), quote_gate.refuse_text(project)
    except BaseException as e:  # noqa: BLE001  含 SystemExit（12-07 原話不外顯第二輪重測退回）
        if isinstance(e, KeyboardInterrupt):
            raise
        same = bool(owner) and bool(cp) and str(cp).replace("\\", "/").strip("/") == str(project).replace("\\", "/").strip("/")
        return (not same), "判斷不了「%s」的原話能不能在這一頁顯示，先不給。" % project


def _api(h, name, sub, q, auth=None):
    project = q.get("project", "")
    d = _data_dir(project, name) if project else None
    if not d:
        _send(h, {"error": "專案不對或還沒有控制台"}, 400)
        return True
    body = None
    if h.command == "POST":
        body = _body(h)
        if isinstance(body, str):
            _send(h, {"error": body}, 400)
            return True
    try:
        mod = _load(name)
        if not mod or not hasattr(mod, "handle"):
            _send(h, {"error": "這個模組沒有伺服器端"}, 404)
            return True
        owner, who = caller_label(auth, h)  # 本機呼叫不冒用本人的名字（12-05 總監）；憑證驗不過也算本機（12-07 總監）
        sig_ok, sig_why = sig_check(h, auth)
        if h.command == "POST" and sig_ok is False:
            # 12-07 總監：模組寫的東西（便利貼、待辦、留言、數值、產圖、交辦…）沒有簽章欄位；帶本人信箱但憑證驗不過的，
            # 記成本人是冒用、記成本機也不對（它不是本機直連），所以不論 observe／enforce 都不寫，回 403 說原因
            import cf_access
            _send(h, {"error": cf_access.refuse_text(sig_why, "這個動作")}, 403)
            return True
        # 12-07 總監：本人直接對接的專案，原話只給它自己的頁面（頁面帶 cp＝目前專案；quote_gate.py）。
        # 別的頁面與直接呼叫：交辦（tasks）模組自己給摘要，其他模組的讀取一律不給
        foreign, why = _foreign(project, q.get("cp", ""), sig_ok is True)
        if foreign and name != "tasks" and h.command in ("GET", "HEAD"):
            _send(h, {"error": why, "private": True}, 403)
            return True
        mtitle = _meta(name)["title"]
        live = [h.command == "POST"]  # send_to_lead 只在這次 POST 裡有效；回應送出後失效（模組不能自己在背景發）

        def _send_lead(title, text, files=None, detail=None):
            if not live[0]:
                raise ValueError("只能在本人按下按鈕送出的那次請求裡交給主企劃")
            return send_to_lead(project, name, mtitle, owner, d, title, text, files, who=who, detail=detail, sig="ok" if sig_ok else None)
        try:
            r = mod.handle({"method": "GET" if h.command == "HEAD" else h.command, "path": sub, "query": q, "body": body,
                            "project": project, "data_dir": d, "owner": owner,
                            "foreign_private": foreign,   # 12-07：True＝這個頁面不能拿到這個專案的原話（模組只給摘要）
                            "sig": "ok" if sig_ok else None,   # 12-07：owner 是本人名字時一定是 ok；模組要另記對話行時帶上
                            # 12-06 C13：本人登入時多帶 Cloudflare 附的登入簽章，要寫外部的模組用中控台的 cf_access 驗（只看 email 欄位擋不住本機程式冒充）
                            "cf": ({"email": auth[0], "assertion": (h.headers.get("Cf-Access-Jwt-Assertion") or "")[:8192]}
                                   if auth and len(auth) > 2 and auth[2] == "cf" else None),
                            "send_to_lead": _send_lead, "task_status": lambda tid: task_status(project, name, tid)})
        finally:
            live[0] = False
        code, obj = r if isinstance(r, tuple) and len(r) == 2 else (500, {"error": "模組回傳格式不對"})
        if sig_ok is False and int(code) == 403 and isinstance(obj, dict) and isinstance(obj.get("error"), str):
            # 從登入網址來、但憑證驗不過被閘門擋下：補上原因，免得本人只看到「本機網址不能按」
            import cf_access
            obj = dict(obj, error=obj["error"] + "（" + cf_access.refuse_text(sig_why) + "）")
        elif sig_ok is False and isinstance(obj, dict) and isinstance(obj.get("press_why"), str) and obj["press_why"]:
            import cf_access   # 開頁時的「為什麼不能按」也寫真正的原因
            obj = dict(obj, press_why=cf_access.refuse_text(sig_why))
        if isinstance(obj, str):
            _send(h, obj, int(code), "text/plain; charset=utf-8")
        else:
            _send(h, obj, int(code))
    except Exception:
        sys.stderr.write("模組 %s 出錯：\n%s" % (name, traceback.format_exc()))
        _send(h, {"error": "模組出錯了，紀錄在伺服器錯誤紀錄"}, 500)
    return True
