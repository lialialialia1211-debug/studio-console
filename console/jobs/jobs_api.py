# 工作底層的網頁介面。唯一入口 handle(h)：路徑以 /__jobs/ 開頭就處理並回 True，否則回 False（與 seat_api.handle 同一種掛法）。
# 獨立跑：jobs_standalone.py 把每個請求交給這裡。掛進中控台：files_web_server.py 的 do_GET／do_POST 各加一行呼叫（交第一格程式格）。
# 掛進中控台時，每個請求都要帶 ?project=<專案>（頁面會自動帶），資料存在那個專案的 控制台\data\；獨立跑時不看 project。
import json, os, threading
from urllib.parse import urlparse, parse_qs

import jobs_core

PREFIX = "/__jobs/"
HERE = os.path.dirname(os.path.abspath(__file__))
_jobs = {}  # 專案（獨立跑為 ""）-> Jobs
_jobs_lock = threading.Lock()
_settings = None
_info = None


def settings():
    global _settings
    if _settings is None:
        _settings = jobs_core.jobs_settings()
    return _settings


def jobs_for(project, console):
    """這個專案的工作清單。掛在中控台時專案必填、要有控制台；不對就丟 ValueError（回 400）。"""
    key = (project or "").replace("\\", "/").strip("/") if console else ""
    if console and not key:
        raise ValueError("缺專案名稱")
    with _jobs_lock:
        if key not in _jobs:
            store = None
            if console:
                lib = jobs_core.load_console_lib()
                if not lib:
                    raise ValueError("找不到中控台的 console_lib（設 JOBS_CONSOLE_DIR，或把 jobs 資料夾放在 console 底下）")
                store = jobs_core.ConsoleStore(lib, key)
            _jobs[key] = jobs_core.Jobs(settings(), store)
        return _jobs[key]


def info():
    """啟動後第一次問時檢查一次 claude 版本。"""
    global _info
    if _info is None:
        s = settings()
        ver, ok = jobs_core.claude_version(s["claude"])
        _info = {"claude_found": bool(s["claude"]), "claude_version": ver, "version_tested": ok,
                 "tested_version": ".".join(map(str, jobs_core.TESTED_VERSION)), "roots": s["roots"],
                 "accounts": [a[0] for a in s["accounts"]], "default_account": s["default_account"], "levels": {k: v["label"] for k, v in jobs_core.LEVELS.items()}}
    # 允許的資料夾每次現查（設定頁改了立刻生效）
    # backend：中控台設定檔的 pane_backend.kind（jobs 或 herdr）；前端 v25_work 只在 jobs 時接手「AI 視窗」分頁
    # 模型清單每次現查（12-14：改設定檔 ai.models 不用重開）；labels 給頁面顯示，custom＝可不可以自己填型號
    ms = jobs_core.model_list()
    return dict(_info, roots=jobs_core.current_roots(settings()), folders=jobs_core.folders(), backend=backend(),
                models=ms, model_labels={m: jobs_core.model_label(m) for m in ms}, model_default=jobs_core.model_default(),
                model_custom=jobs_core.model_custom_ok())


OFF_MSG = "這台目前用 Herdr 開 AI 視窗，工作頁與設定頁的動作都關著（中控台設定 pane_backend.kind 改成 jobs 才會打開）"


def off_msg():
    """動作關著時的說明，照實際的格子後端寫（12-06 C8 驗收 G6：橋樑模式不提 Herdr）。"""
    b = backend()
    who = {"herdr": "這台目前用 Herdr 開 AI 視窗", "bridge": "這台的 AI 視窗由橋樑管理"}.get(b, "這台的 AI 視窗不是由工作頁管理")
    return who + "，工作頁與設定頁的動作都關著（中控台設定 pane_backend.kind 改成 jobs 才會打開）"


def backend():
    """中控台設定檔的 pane_backend.kind（jobs 或 herdr）；找不到中控台（只有 jobs 這一包）時算 jobs。每次現查。"""
    cc = jobs_core._import_console("console_config")
    return cc.pane_backend() if cc and hasattr(cc, "pane_backend") else "jobs"


def actions_off():
    """總監 12-04 定的雙重保險：kind 不是 jobs 時，jobs 的寫入與設定頁的動作一律 403（伺服器那邊第一格也擋一次）。"""
    return backend() != "jobs"


def _send(h, obj, code=200, ctype="application/json; charset=utf-8"):
    b = obj if isinstance(obj, bytes) else json.dumps(obj, ensure_ascii=False).encode("utf-8")
    h.send_response(code)
    h.send_header("Content-Type", ctype)
    h.send_header("Content-Length", str(len(b)))
    h.send_header("Cache-Control", "no-store")
    h.end_headers()
    if h.command != "HEAD":
        h.wfile.write(b)


def _local_ok(h):
    """獨立跑時的把關：只接受本機網址打進來的請求；瀏覽器帶來源時，來源要是同一個網址（擋別的網頁偷送）。"""
    if not _strict_local(h):  # 本機位址、本機名稱、沒有轉送標頭（獨立跑也一樣嚴）
        return False
    origin = h.headers.get("Origin")
    if origin and urlparse(origin).netloc.lower() != (h.headers.get("Host") or "").lower():
        return False
    return True


# 經過通道或反向代理時會帶的標頭：帶了任何一個就不算本機直連（總監 12-04：使用者自己接了 Cloudflare 或代理而沒設信箱時，
# 外面來的請求在伺服器看來也是 127.0.0.1，只能靠這些標頭與 Host 分辨）
FWD_HEADERS = ("cf-connecting-ip", "cf-ray", "cdn-loop", "x-forwarded-for", "x-forwarded-host", "x-forwarded-proto",
               "forwarded", "x-real-ip", "true-client-ip", "via")
FWD_PREFIXES = ("cf-access-", "x-forwarded-")
LOOPBACK = ("127.0.0.1", "::1")
LOCAL_HOSTS = ("127.0.0.1", "localhost", "::1")


def _forwarded(h):
    names = [str(k).lower() for k in (h.headers.keys() if hasattr(h.headers, "keys") else [])]
    return any(n in FWD_HEADERS or n.startswith(FWD_PREFIXES) for n in names)


def _host_name(h):
    host = (h.headers.get("Host") or "").strip().lower()
    if host.startswith("["):  # [::1]:8001
        return host[1:host.find("]")] if "]" in host else host
    return host.rsplit(":", 1)[0] if host.count(":") == 1 else host


def _strict_local(h):
    """真的是這台電腦自己直連：來源是本機位址、Host 是本機名稱、沒有任何轉送標頭。三個都要。"""
    addr = (getattr(h, "client_address", None) or ("",))[0]
    return addr in LOOPBACK and _host_name(h) in LOCAL_HOSTS and not _forwarded(h)


def access_mode(h):
    """設定頁顯示用：'owner_email'（已設本人信箱，只認登入的本人）或 'local_only'（只限這台電腦）。"""
    emails = getattr(h, "owner_emails", None)
    return "owner_email" if emails else "local_only"


def _local_console_ok(h):
    """掛在中控台時，本機直連（沒經過對外網址）算不算本人：
    - 伺服器沒有設定本人的登入信箱（owner_emails 是空的；新電腦第一次裝、只在本機用就是這樣）：
      只有「真的是這台電腦直連」（_strict_local）才算本人，其餘一律 403。
    - 有設定（開發用的電腦，啟動時帶 --zhi-email）：照總監 12-04 的規矩只認 Cloudflare 登入的本人，
      本機要另設 CONSOLE_JOBS_LOCAL=1，而且也要是真的直連，才放行。
    12-04 用公開壓縮檔從零裝時抓到：沒有這條，新電腦的設定頁與工作頁全是 403。"""
    if not _strict_local(h):
        return False
    if os.environ.get("CONSOLE_JOBS_LOCAL") == "1":
        return True
    emails = getattr(h, "owner_emails", None)
    return emails is not None and len(emails) == 0


def _allowed(h):
    """回 "ok"（可繼續）、"no"（要回 403）或 "sent"（伺服器已經回過錯誤，什麼都不要再送）。
    掛進中控台時沿用伺服器既有檢查（未實測）：_console_auth() 不通過時自己已經回了 403，所以這裡不能再回一次。"""
    if getattr(h, "_on_art_host", None) and h._on_art_host():  # 美術同事用的審圖網址一律擋（總監 12-04）
        return "no"
    if hasattr(h, "_console_auth"):  # 掛在中控台伺服器裡（files_web_server.Handler）
        me = h._console_auth()  # (email, who, auth) 或 None
        if not me:
            return "sent"
        if h.command == "POST" and not h._same_origin():
            return "no"
        auth = me[2]
        if auth == "cf":
            # 12-07 總監：只看登入欄位擋不住本機程式帶信箱標頭冒充；這次的登入憑證要驗過（不論 observe／enforce），驗不過拒絕並說原因
            try:
                import cf_access
                sig, why = cf_access.request_ok(h)
                msg = cf_access.refuse_text(why, "這個動作")
            except Exception as e:  # noqa: BLE001
                sig, msg = False, "這個動作要本人登入才能按：驗登入憑證時出錯（%s）" % type(e).__name__
            if not sig:
                _send(h, {"error": msg}, 403)
                return "sent"
            return "ok"
        ok = auth == "local" and _local_console_ok(h)
        return "ok" if ok else "no"
    return "ok" if _local_ok(h) else "no"


def _body(h):
    if (h.headers.get("Content-Type") or "").split(";")[0].strip().lower() != "application/json":
        return None
    n = int(h.headers.get("Content-Length") or 0)
    if n > 65536:
        return None
    try:
        d = json.loads(h.rfile.read(n).decode("utf-8") or "{}")
    except ValueError:
        return None
    return d if isinstance(d, dict) else None


def _job_id(v):
    return v if isinstance(v, str) and v.isalnum() and len(v) <= 32 else None


def handle(h):
    u = urlparse(h.path)
    if not u.path.startswith(PREFIX):
        return False
    ok = _allowed(h)
    if ok != "ok":
        if ok == "no":
            _send(h, {"error": "不允許"}, 403)
        return True
    action, q = u.path[len(PREFIX):], parse_qs(u.query)
    if action in ("i18n.js", "i18n_en.json") and h.command in ("GET", "HEAD"):  # 12-10 OSS 雙語：每頁 <head> 載入的翻譯程式與英文字典
        with open(os.path.join(HERE, action), "rb") as f:
            _send(h, f.read(), ctype=("application/javascript" if action.endswith(".js") else "application/json") + "; charset=utf-8")
        return True
    if action == "lang" and h.command == "POST":  # 12-10 OSS 雙語：設定裡選的語言也寫進設定檔 ui.lang，黑底視窗（install／start）跟著走
        d = _body(h) or {}
        if d.get("lang") not in ("zh", "en"):
            _send(h, {"error": "lang 只收 zh 或 en"}, 400)
            return True
        try:
            jobs_core._import_console("console_config").write({"ui": {"lang": d["lang"]}})
        except Exception as ex:  # noqa: BLE001 設定檔被鎖或寫不進去：網頁照樣換語言，只是黑底視窗不跟
            _send(h, {"ok": False, "error": str(ex)})
            return True
        _send(h, {"ok": True})
        return True
    if action in ("page", "info") and h.command in ("GET", "HEAD"):
        if action == "page":
            with open(os.path.join(HERE, "work.html"), "rb") as f:
                _send(h, f.read(), ctype="text/html; charset=utf-8")
        else:
            _send(h, info())
        return True
    if actions_off():  # 關著時：動作回 403；讀清單與紀錄回空的，也不建任何資料夾（jobs_for 會在專案的 控制台\data 底下建資料夾）
        if h.command == "POST":
            _send(h, {"error": off_msg()}, 403)
        elif action == "list":
            _send(h, [])
        elif action == "log":
            _send(h, {"total": 0, "lines": []})
        else:
            _send(h, {"error": "沒有這個網址"}, 404)
        return True
    try:
        J = jobs_for(q.get("project", [""])[0], hasattr(h, "_console_auth"))
    except ValueError as ex:
        _send(h, {"error": str(ex)}, 400)
        return True

    if h.command in ("GET", "HEAD"):
        if action == "list":
            lst = J.list()
            with J.lock:
                running = set(J.running)
            for j in lst:  # 清單說忙但這個伺服器沒有在跑它：上次異常結束，顯示成閒置
                if j.get("state") == "busy" and j["id"] not in running:
                    j["state"] = "idle"
            _send(h, lst)
        elif action == "log":
            jid = _job_id(q.get("job", [""])[0])
            try:
                after = max(0, int(q.get("after", ["0"])[0]))
            except ValueError:
                after = 0
            if not jid:
                _send(h, {"error": "工作編號不對"}, 400)
            else:
                _send(h, J.log(jid, after))
        else:
            _send(h, {"error": "沒有這個網址"}, 404)
        return True

    if h.command != "POST":
        _send(h, {"error": "不支援"}, 405)
        return True
    d = _body(h)
    if d is None:
        _send(h, {"error": "要用 JSON 送"}, 400)
        return True
    if action == "open":
        job, err = J.open(d.get("name"), d.get("cwd"), d.get("model") or jobs_core.model_default(), d.get("level") or "read", d.get("account") or None)
        _send(h, job if job else {"error": err}, 200 if job else 400)
    elif action == "send":
        code, err = J.send(_job_id(d.get("job")), d.get("text"))
        _send(h, {"ok": True} if code == 200 else {"error": err}, code)
    elif action == "stop":
        _send(h, {"ok": J.stop(_job_id(d.get("job")))})
    else:
        _send(h, {"error": "沒有這個網址"}, 404)
    return True
