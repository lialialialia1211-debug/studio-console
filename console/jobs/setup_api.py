# 第一次設定頁的網頁介面。唯一入口 handle(h)：路徑以 /__setup/ 開頭就處理並回 True（掛法同 jobs_api.handle）。
# 把關沿用 jobs_api：獨立跑只收本機；掛進中控台走中控台的登入檢查。
import os, threading, time
from urllib.parse import urlparse, parse_qs

import jobs_api, jobs_core, setup_core, wizard_core

PREFIX = "/__setup/"
HERE = os.path.dirname(os.path.abspath(__file__))
_setup = setup_core.Setup()
_cache = {"at": 0, "data": None}
_cache_lock = threading.Lock()


def _status(fresh):
    """狀態查一次要一兩秒：5 秒內重複問就給上一次的結果；登入剛完成時頁面會要求重查。"""
    with _cache_lock:
        if fresh or not _cache["data"] or time.time() - _cache["at"] > 5:
            _cache["data"], _cache["at"] = setup_core.status(), time.time()
        return _cache["data"]


def handle(h):
    """設定檔正被別的程式寫入（ConfigBusy）時回 503 加一句白話，不讓連線斷掉沒回應（12-06 功能格C 實測）。"""
    try:
        return _handle(h)
    except OSError as e:
        if not jobs_core.is_busy(e):
            raise
        jobs_api._send(h, {"error": jobs_core.BUSY_MSG, "busy": True}, 503)
        return True


def _handle(h):
    u = urlparse(h.path)
    if not u.path.startswith(PREFIX):
        return False
    ok = jobs_api._allowed(h)
    if ok != "ok":
        if ok == "no":
            jobs_api._send(h, {"error": "不允許"}, 403)
        return True
    action, q = u.path[len(PREFIX):], parse_qs(u.query)
    one = lambda k: (q.get(k) or [""])[0] or None
    if action == "wizard" or action.startswith("wizard/"):  # 首次啟動精靈（12-05）；原本的第一次設定頁照舊
        _wizard(h, action[len("wizard/"):] if "/" in action else "page", one)
        return True
    if h.command in ("GET", "HEAD"):
        if action == "page":
            with open(os.path.join(HERE, "setup.html"), "rb") as f:
                jobs_api._send(h, f.read(), ctype="text/html; charset=utf-8")
        elif action == "status":
            jobs_api._send(h, dict(_status(one("fresh") == "1"), console=hasattr(h, "_console_auth"), access=jobs_api.access_mode(h), off=jobs_api.off_msg() if jobs_api.actions_off() else "",
                                       codex_used=jobs_api.backend() in ("bridge", "herdr")))  # 12-14 總監：工作頁模式還沒接 Codex，設定頁標「即將支援」、不給連接鈕  # console：掛在中控台裡
        elif action == "folders":
            jobs_api._send(h, {"folders": jobs_core.folders()})
        elif action == "login":
            lg = _setup.get(one("service") or "", one("account"))
            jobs_api._send(h, lg.view() if lg else {"state": "none"})
        else:
            jobs_api._send(h, {"error": "沒有這個網址"}, 404)
        return True
    if h.command != "POST":
        jobs_api._send(h, {"error": "不支援"}, 405)
        return True
    if jobs_api.actions_off():  # 雙重保險：kind 不是 jobs 時，連接、貼代碼、存金鑰、改專案資料夾都不做
        jobs_api._send(h, {"error": jobs_api.off_msg()}, 403)
        return True
    d = jobs_api._body(h)
    if d is None:
        jobs_api._send(h, {"error": "要用 JSON 送"}, 400)
        return True
    service, account = d.get("service"), d.get("account")
    if action == "start":
        v, err = _setup.start(service, account)
        jobs_api._send(h, v if v else {"error": err}, 200 if v else 400)
    elif action in ("paste", "cancel"):
        lg = _setup.get(service or "", account)
        if not lg:
            jobs_api._send(h, {"error": "沒有正在進行的登入"}, 400)
        elif action == "paste":
            err = lg.paste(d.get("code"))
            jobs_api._send(h, {"error": err} if err else {"ok": True}, 400 if err else 200)
        else:
            lg.cancel()
            jobs_api._send(h, {"ok": True})
    elif action in ("folder_add", "folder_remove"):
        lst, err = jobs_core.add_folder(d.get("path"), d.get("name")) if action == "folder_add" else jobs_core.remove_folder(d.get("path"))
        jobs_api._send(h, {"error": err} if err else {"folders": lst}, 400 if err else 200)
    elif action == "linear":
        try:
            err = setup_core.save_linear_key(d.get("key"))  # 金鑰值不回傳、不記紀錄
        except OSError as e:   # 金鑰檔已換上、打開設定開關那一步被佔用：照實說金鑰已存
            if not jobs_core.is_busy(e):
                raise
            jobs_api._send(h, {"error": setup_core.KEY_SAVED_BUSY, "saved": True, "busy": True}, 503)
            return True
        jobs_api._send(h, {"error": err} if err else {"ok": True}, 400 if err else 200)
    else:
        jobs_api._send(h, {"error": "沒有這個網址"}, 404)
    return True


# ---------- 首次啟動精靈 /__setup/wizard ----------
_wcache = {"at": 0, "data": None}


def _wstate(fresh):
    with _cache_lock:
        if fresh or not _wcache["data"] or time.time() - _wcache["at"] > 5:
            _wcache["data"], _wcache["at"] = wizard_core.check_all(), time.time()
        return _wcache["data"]


def _wizard(h, action, one):
    send = jobs_api._send
    if h.command in ("GET", "HEAD"):
        if action == "page":
            with open(os.path.join(HERE, "wizard.html"), "rb") as f:
                send(h, f.read(), ctype="text/html; charset=utf-8")
        elif action == "state":
            ok, why = wizard_core.writable()
            items = _wstate(one("fresh") == "1")
            roles, saved = wizard_core.load_roles()
            send(h, {"writable": ok, "why": why, "folders_ok": wizard_core.folders_writable()[0], "items": items, "folders": jobs_core.folders(), "roles": roles, "roles_saved": saved,
                     "allow_full": wizard_core.allow_full(), "bridge_url": str(wizard_core._cfg("pane_backend.bridge_url", "http://127.0.0.1:8890")), "codex_ok": any(i["id"] == "codex" and i["st"] == "on" for i in items),
                     "codex_used": jobs_api.backend() in ("bridge", "herdr"), "accounts": wizard_core.account_plan(),
                     "sys_templates": [t for t in wizard_core.templates_for([]) if t.get("kind") != "精靈試傳"],
                     "talk_template": wizard_core.talk_text("{task}", "{name}")})
        elif action == "check":
            cid = one("id") or ""
            if cid not in wizard_core.CHECK:
                send(h, {"error": "沒有這一項"}, 404)
            else:
                send(h, wizard_core.check_one(cid))
                with _cache_lock:
                    _wcache["data"] = None
        elif action == "panes":
            lst, err = wizard_core.panes()
            send(h, {"error": err} if err else {"panes": lst, "talk": wizard_core.talk_state(lst), "tpl_ok": wizard_core.templates_ok()}, 502 if err else 200)
        else:
            send(h, {"error": "沒有這個網址"}, 404)
        return
    if h.command != "POST":
        send(h, {"error": "不支援"}, 405)
        return
    # 寫入只在 bridge 模式；herdr 這類後端整頁唯讀。12-10 OSS：專案資料夾與略過在工作頁模式也可以（wizard_core.folders_writable）
    ok, why = wizard_core.folders_writable() if action in ("folder_add", "folder_remove", "skip") else wizard_core.writable()
    if not ok:
        send(h, {"error": why}, 403)
        return
    d = jobs_api._body(h)
    if d is None:
        send(h, {"error": "要用 JSON 送"}, 400)
        return
    with _cache_lock:
        _wcache["data"] = None
    if action == "skip":
        err = wizard_core.set_skip(d.get("id"), bool(d.get("skip")))
        send(h, {"error": err} if err else {"ok": True}, 400 if err else 200)
    elif action in ("folder_add", "folder_remove"):
        lst, err = jobs_core.add_folder(d.get("path"), d.get("name")) if action == "folder_add" else jobs_core.remove_folder(d.get("path"))
        out = {"error": err} if err else {"folders": lst}
        if not err and action == "folder_add":  # 12-06 C4 G2：精靈加的專案資料夾同時登記到首頁（只在 bridge 模式走得到這裡）
            sp = jobs_core._import_console("site_project")
            out["site"] = sp.register(d.get("name") or sp.name_for(d.get("path"))) if sp else {"ok": False, "msg": "找不到中控台程式，沒登記到首頁"}
        send(h, out, 400 if err else 200)
    elif action == "apply":
        # 12-06 C4 G9：開格前使用者要看過每一格用哪個帳號並勾確認；沒確認一律不寫角色表、不開格
        if d.get("confirm_accounts") is not True:
            send(h, {"error": "開格前請先看過每一格會用哪個帳號，勾「我確認」再套用"}, 400)
            return
        codex_ok = wizard_core.check_one("codex")["st"] == "on"
        notes = []   # 12-07 第五輪：存的時候整理過的帳號名稱，告知本人
        err = wizard_core.save_roles(d.get("roles"), codex_ok, notes)
        if err:
            send(h, {"error": err}, 400)
            return
        tinfo, terr = wizard_core.register_templates(d.get("roles"))  # 範本變成一張範本卡，本人到橋樑頁核准一次才生效；登記失敗不擋開格
        started, err = wizard_core.start_resident()
        send(h, {"error": "角色表已存好，但開格沒成功：" + err, "saved": True, "notes": notes} if err else
             {"ok": True, "started": started, "templates": (tinfo or {}).get("n"), "tpl_card": (tinfo or {}).get("card", ""), "tpl_error": terr, "notes": notes}, 502 if err else 200)
    elif action == "templates":  # 12-06 C4 G3：範本卡只在橋樑記憶體裡，中途重開過就沒了；照存好的角色表再送一張（舊的待核准卡會被取代）
        rows, saved = wizard_core.load_roles()
        if not saved:
            send(h, {"error": "角色表還沒存，先在第 3 步按「套用」"}, 400)
            return
        tinfo, terr = wizard_core.register_templates(rows)
        send(h, {"error": terr} if terr else {"ok": True, "templates": tinfo.get("n"), "tpl_card": tinfo.get("card", "")}, 502 if terr else 200)
    elif action == "talk":
        r, err = wizard_core.talk(str(d.get("from") or ""), str(d.get("to") or ""))
        send(h, {"error": err} if err else r, 400 if err else 200)
    else:
        send(h, {"error": "沒有這個網址"}, 404)
