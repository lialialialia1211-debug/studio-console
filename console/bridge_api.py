"""AI 視窗「看畫面、送一句話」（C8，12-05 總監派）：只在 pane_backend.kind = bridge、而且只限這台電腦直接連線。

files_web_server.py 不用改：mods_api.handle(h) 每個請求都會先問到，它把 /__bridge/ 開頭的轉給這裡。
  GET  /__bridge/read?pane=p3        那一格的畫面文字（橋樑的 /api/read，中控台鑰匙）
  POST /__bridge/say  {"pane","text"}  送一行字進那一格（橋樑濾控制字元、只在停在輸入框時送；最多 2000 字）；見 _act
  POST /__bridge/keys {"pane","keys","ver"}  12-06 C8 第二段：外部本人按固定幾個鍵，綁畫面版本；見 _act
  POST /__bridge/trust {"pane","ver"}  12-06 C8 第二段：外部本人回答「信任這個資料夾」（送一個 Enter）；見 _act
  POST /__bridge/card {"project","item","ok"}  12-06：在「待我處理」按橋樑卡（提醒／越權／接回）。只收外部驗過的本人，本機直連不收；見 _card。
  POST /__bridge/duty {"id","slot"} 、{"post"}、{"project","task"}、{"notice"}  12-28：排程和背景程式請網站代送固定工作、發文、交辦提醒、發文通報；只收這台電腦的程式，字和收件格都由網站決定；見 _duty
  GET  /__bridge/page                 12-06 C8 第一段：格子畫面頁（bridge_view.html）
  GET  /__bridge/panes                12-06 C8 第一段：格子清單＋每格能做什麼（pane_remote.rows）
  POST /__bridge/model {"pane","model"[,"effort"]}  換模型（只限本機直連）；GET 看最近一次的進度
  POST /__bridge/compact {"pane","note"}  12-28：壓縮那一格的對話；note 留空，自己寫的重點橋樑不收（只限本機直連；總監工具 compact.py 用）
  GET/POST /__bridge/remote          外部權限開關（只限本機直連；改之前先備份設定檔）
把關：
  - 美術網址 403；_console_auth 不過 403。
  - 誰在問由 pane_remote.who 算（每個請求重算）：local＝本機直連；owner＝Cloudflare 登入、這次憑證驗過（observe、enforce 都算；off 沒有本人；本人 12-06 19:42）；
    其他都是 observe。外部（owner）看畫面要「外部看畫面」開關打開、專案不在「只看忙閒」清單，畫面先遮字；observe 只看清單的忙閒。
    設計頁：開發機內部文件「終端進中控台 安全設計」（本人 12-06 15:36 通過）。
  - 外部送字要 owner＋「外部送字」開關；外部按鍵、信任、按核准卡要 owner＋「外部按鍵、信任、核准」開關；PowerShell 格外部只能看。
    換模型、改開關照舊只限本機直連。
  - POST 要同源、Content-Type 是 JSON。
  - 不是 bridge 模式最先回 404（不管誰來、不做任何檢查以外的事）：herdr 模式這台沒有任何「從網頁往格子送字」的路。
  - 每次送字（含被擋的外部連線）記在 bridge_say_log.jsonl：時間、auth、連線來源、哪一格、內容、結果。
送進 AI 格的字由橋樑標來源：外部驗過的本人標〔本人・外部〕；本機直連沒有登入身分（可能是這台電腦上任何程式）標〔本機程式〕。
呼叫端自己填的 from 與寫在字前面的〔…〕都不採信（總監 12-06）。
"""
import json
import os
import re
import sys
import threading
import time
from urllib.parse import parse_qs, unquote, urlsplit

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

PANE_RE = re.compile(r"(?:bridge:)?(p\d{1,6})\Z")   # 用 \Z 不用 $：「p2\n」不算（重測 12-06）
MAX_BODY = 16 * 1024


def _send(h, code, obj):
    b = json.dumps(obj, ensure_ascii=False).encode("utf-8")
    h.send_response(code)
    h.send_header("Content-Type", "application/json; charset=utf-8")
    h.send_header("Content-Length", str(len(b)))
    h.send_header("Cache-Control", "no-store")
    h.send_header("X-Content-Type-Options", "nosniff")
    h.end_headers()
    if h.command != "HEAD":
        h.wfile.write(b)
    return True


LOG = os.path.join(HERE, "bridge_say_log.jsonl")  # 送字紀錄（*.jsonl 不進版本）：何時、誰（本機直連沒有登入身分，記連線來源）、哪一格、內容、結果


def _log(h, me, pane, text, result):
    import datetime
    rec = {"at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"), "auth": me[2] if me else "",
           "who": me[1] if me else "", "client": h.client_address[0], "ua": (h.headers.get("User-Agent") or "")[:120],
           "pane": pane, "text": str(text)[:2000], "result": result}
    try:
        with open(LOG, "a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    except OSError:
        pass


# 跟 jobs\jobs_api._strict_local 同一套（安全檢查 12-05 要求對齊）：來源是本機位址、Host 是本機名稱、沒有任何轉送標頭，三個都要。
# Host 要是本機名稱，所以 DNS rebinding（別的網域解析到 127.0.0.1）進不來。
FWD_HEADERS = ("cf-connecting-ip", "cf-ray", "cdn-loop", "x-forwarded-for", "x-forwarded-host", "x-forwarded-proto",
               "forwarded", "x-real-ip", "true-client-ip", "via")
FWD_PREFIXES = ("cf-access-", "x-forwarded-")
LOOPBACK = ("127.0.0.1", "::1")
LOCAL_HOSTS = ("127.0.0.1", "localhost", "::1")


def _strict_local(h):
    names = [str(k).lower() for k in (h.headers.keys() if hasattr(h.headers, "keys") else [])]
    if any(n in FWD_HEADERS or n.startswith(FWD_PREFIXES) for n in names):
        return False
    host = (h.headers.get("Host") or "").strip().lower()
    host = (host[1:host.find("]")] if "]" in host else host) if host.startswith("[") else (host.rsplit(":", 1)[0] if host.count(":") == 1 else host)
    return (getattr(h, "client_address", None) or ("",))[0] in LOOPBACK and host in LOCAL_HOSTS


ITEM_RE = re.compile(r"^i\d{8}_\d{6}_\d{3}$")


def _card(h, me):
    """POST /__bridge/card {"project","item","ok"}：本人在「待我處理」按橋樑卡（bridge_cards.py 開的 type=bridge 項目）。
    先過伺服器現有的 _console_auth（auth = cf），再要 pane_remote.who 算出 owner（這次的憑證驗過，observe、enforce 都算），
    而且本人在這台電腦開了「外部按鍵、信任、核准」。本機直連（這台電腦上任何程式都算）一律 403。
    過了就用中控台鑰匙請橋樑處理，效果跟在橋樑頁按一樣；橋樑記的按的人固定是「本人（中控台・外部驗過）」，不採用呼叫端填的。
    12-06 之前只看登入欄位，本機程式自己填就能冒充；第二段補上，測試 bridge_cards_test.py 有這一項。observe 模式下手機上不能按卡。"""
    if h.command != "POST":
        return _send(h, 405, {"error": "要用 POST"})
    if me[2] != "cf":
        _log(h, me, "", "按橋樑卡", "擋下：沒有本人登入")
        return _send(h, 403, {"error": "按橋樑卡要本人登入：請從登入過的網址開中控台再按；這台電腦直接開的中控台沒有登入身分，不能代按"})
    import pane_remote
    # 12-06 C8 第二段：只看登入欄位擋不住本機程式冒充（安全檢查與程式格二都指出）。改成跟外部看畫面同一個判斷：
    # 這次請求的憑證驗過（observe、enforce 都算），而且本人在這台電腦開了「外部按鍵、信任、核准」。
    w = pane_remote.who(h, me, _strict_local(h))
    if w != "owner":
        _log(h, me, "", "按橋樑卡", "擋下：這次的憑證沒驗過")
        return _send(h, 403, {"error": "還不能確定是本人（這次的 Cloudflare 憑證沒驗過），手機上不能按核准卡；請到橋樑頁按"})
    if not pane_remote.switches()["pane_keys"]:
        _log(h, me, "", "按橋樑卡", "擋下：外部按鍵與核准沒開")
        return _send(h, 403, {"error": "「外部按鍵、信任、核准」還沒開（要本人在這台電腦打開）；請到橋樑頁按"})
    if not h._same_origin():
        _log(h, me, "", "按橋樑卡", "擋下：不是中控台頁面送來的")
        return _send(h, 403, {"error": "只接受中控台頁面送來的請求"})
    if (h.headers.get("Content-Type") or "").split(";")[0].strip().lower() != "application/json":
        return _send(h, 415, {"error": "要用 JSON 送"})
    try:
        n = int(h.headers.get("Content-Length") or 0)
    except ValueError:
        n = -1
    if n < 0 or n > MAX_BODY:
        h.close_connection = True
        return _send(h, 400, {"error": "內容太長"})
    try:
        b = json.loads(h.rfile.read(n).decode("utf-8") or "{}")
    except (ValueError, UnicodeDecodeError):
        return _send(h, 400, {"error": "JSON 格式不對"})
    proj, iid = str((b or {}).get("project", "")).strip(), str((b or {}).get("item", ""))
    if not proj or ".." in proj or ":" in proj or proj.startswith(("/", "\\")) or not ITEM_RE.match(iid):
        return _send(h, 400, {"error": "專案或項目不對"})
    import console_lib
    try:
        data = console_lib.data_dir(proj)
    except SystemExit:
        return _send(h, 404, {"error": "沒有這個專案"})
    ip = os.path.join(data, "items", iid + ".json")
    try:
        with open(ip, encoding="utf-8") as f:
            it = json.load(f)
    except (OSError, ValueError):
        return _send(h, 404, {"error": "沒有這一項"})
    if it.get("type") != "bridge" or not it.get("bridge_uid"):
        return _send(h, 400, {"error": "這一項不是橋樑卡"})
    if it.get("status") != "open":
        return _send(h, 409, {"error": "這一項已經處理過了"})
    ok = bool((b or {}).get("ok")) or it.get("bridge_kind") != "越權"  # 提醒／接回只有「知道了」
    # 項目檔是格子寫得到的地方：種類與內文不能只信檔案。把畫面上看到的種類與內文雜湊一起交給橋樑，橋樑對不上就不按
    # （防：假項目標成「提醒」卻帶一張越權卡的 uid，本人按「知道了」等於核准；安全檢查 12-06 指出）
    import hashlib
    import pane_backend
    # 種類、從誰、傳給誰、格號、內文一起核對；用 JSON 清單接（換行接的話字可以從一欄挪到另一欄，雜湊照樣對得上；安全檢查 12-06 第三輪）
    shown = hashlib.sha256(json.dumps([str(it.get("bridge_kind", "")), str(it.get("bridge_from", "")), str(it.get("bridge_to", "")),
                                       str(it.get("pane", "")), str(it.get("text", ""))], ensure_ascii=False).encode("utf-8")).hexdigest()
    try:
        code, r = pane_backend.bridge_card_decide(it["bridge_uid"], ok, by="外部驗過", kind=str(it.get("bridge_kind", "")), text_sha=shown)
    except Exception as e:  # noqa: BLE001
        _log(h, me, it.get("pane", ""), "按橋樑卡", "沒按成：連不上橋樑")
        return _send(h, 502, {"error": "連不上橋樑：%s" % e})
    if code == 404 or (code == 409 and isinstance(r, dict) and r.get("state")):  # 卡不在了／已經在橋樑頁按掉：這一項收掉
        why = (r or {}).get("error") or "橋樑上沒有這張卡"
        with console_lib.DataLock(data):
            it2 = json.load(open(ip, encoding="utf-8"))
            if it2.get("status") == "open":
                ts = console_lib.now_ts()
                it2.update(status="closed", closed_at=ts, closed_by="橋樑", closed_note=why, updated=ts)
                console_lib.write_json(ip, it2)
        _log(h, me, it.get("pane", ""), "按橋樑卡", "收掉：%s" % why)
        return _send(h, 410, {"error": why})
    if code != 200:
        _log(h, me, it.get("pane", ""), "按橋樑卡", "沒按成：%s" % (r or {}).get("error"))
        return _send(h, code if 400 <= code < 600 else 502, {"error": (r or {}).get("error") or "橋樑回 %d" % code})
    choice = "核准送出" if (ok and it.get("bridge_kind") == "越權") else ("退回" if not ok else "知道了")
    with console_lib.DataLock(data):
        it2 = json.load(open(ip, encoding="utf-8"))
        ts = console_lib.now_ts()
        it2.update(status="answered", answered_at=ts, answered_who="本人（登入）", choice_text=choice, updated=ts,
                   history=(it2.get("history") or []) + [{"at": ts, "choice_text": choice}])
        console_lib.write_json(ip, it2)
    _log(h, me, it.get("pane", ""), "按橋樑卡：%s" % choice, "已按")
    return _send(h, 200, {"ok": True, "choice": choice, "state": (r or {}).get("state")})


REMIND_GAP = 600                # 秒：同一格的交辦提醒是同一句話，這段時間內只送一次（那一句會叫它一次看完手上的）
DUTY_EARLY, DUTY_LATE = 2, 10   # 分鐘：跟 duty_fire.py auto 認時段的範圍一樣
_DUTY_SENT = {}                 # (日期, 代號, 時段) 或 ("post", 編號) → 送出的時間；重開就清掉，發文另有清單自己的紀錄
_DUTY_LOCK = threading.Lock()


def _duty_plan(b, now):
    """名單核對：回 (記號, 收件格, 要送的字)；不在名單、不是時候就丟 ValueError（字給紀錄看）。"""
    import console_config
    import console_duty
    import pane_backend as PB
    cfg = console_duty._load(console_duty.LIST, {})
    duties = [d for d in cfg.get("duties", []) if isinstance(d, dict)]

    def target(who):
        if console_config.pane_backend() == "bridge":
            return who
        to = console_config.moved_panes().get(who)   # 一格一格搬：只有收件格已經搬到橋樑才由這裡送
        if not to:
            raise ValueError("收件的格不在橋樑")
        return to
    if set(b) == {"project", "task"} and all(isinstance(v, str) for v in b.values()):   # 交辦提醒：只說哪一件，送給誰、寫什麼由這裡決定
        import console_lib as L
        import console_nudge as N
        import console_task as T
        pj = T._norm(b["project"])
        if pj not in {T._norm(p["path"]) for p in L.site_projects()}:
            raise ValueError("沒有這個專案")
        data = L.data_dir(pj)
        tasks = [t for t in T.load(os.path.join(data, "tasks.json")) if isinstance(t, dict)]   # 只讀、不鎖：叫的那支正拿著鎖
        t = next((t for t in tasks if t.get("id") == b["task"]), None)
        late = [x for x, _ in N.due(tasks)] + T.digest_due(data, tasks, dry=True)[1]
        if t is None or not any(x is t for x in late):
            raise ValueError("沒有這件工作，或它現在不用提醒")
        pane = t.get("pane") if isinstance(t.get("pane"), str) else ""
        if not T.PANE_RE.match(pane) or T.pane_private(pj, pane) or L.split_windows(data, on_only=True):
            raise ValueError("這件工作的提醒不送進格子")
        return ("remind", pane), target(pane), PB.nudge_text(pane), REMIND_GAP
    if set(b) == {"notice"} and isinstance(b["notice"], str):   # 自動發文的通報：真的剛記下一筆才送，一筆送一次
        import console_task as T
        import post_gate as G
        with open(G.NOTIFIED, encoding="utf-8-sig") as f:
            hits = [(G.when(v), k) for k, v in json.load(f).items() if k.startswith(b["notice"] + "|") and abs((G.now() - G.when(v)).total_seconds()) < 600]
        boss = sorted(T.director_panes())
        if not hits or len(boss) != 1:
            raise ValueError("沒有剛記下的通報，或找不到總監那格")
        return ("notice", max(hits)[1]), target(boss[0]), PB.NOTICE, 86400
    if set(b) == {"post"} and isinstance(b["post"], str):
        import post_gate
        import post_sweep
        did, slot, plat, hold = post_sweep.relay_plan(b["post"])   # 不能發、已經送過就丟 ValueError
        duty = next((d for d in duties if d.get("id") == did), None)
        if duty is None or plat not in PB.POST_PLATFORMS.get(did, ()):
            raise ValueError("這一則的平台不在固定工作裡")
        return ("post", b["post"]), target(PB.duty_target(cfg, duty) if console_config.pane_backend() == "bridge" else cfg.get("pane", "")), PB.post_text(did, slot, post_gate.code_of(b["post"]), plat), hold
    if set(b) != {"id", "slot"} or not all(isinstance(v, str) for v in b.values()):
        raise ValueError("只收固定工作的代號和時段、發文編號、哪一件工作，或發文通報")
    did, slot = b["id"], b["slot"]
    duty = next((d for d in duties if d.get("id") == did), None)
    if duty is None or slot not in duty.get("slots", []) or did in PB.POST_PLATFORMS and os.path.isfile(os.path.join(HERE, "post_sweep.py")):
        raise ValueError("固定工作清單裡沒有這一項")
    if "dow" in duty and now.weekday() not in duty["dow"]:
        raise ValueError("這一項今天不跑")
    late = (now - now.replace(hour=int(slot[:2]), minute=int(slot[3:]), second=0, microsecond=0)).total_seconds() / 60
    if not -DUTY_EARLY <= late <= DUTY_LATE:
        raise ValueError("現在不是這個時段")
    day = now.strftime("%Y-%m-%d")
    if (did, slot) in console_duty._log(day):
        raise ValueError("今天已有紀錄，不送")
    return (day, did, slot), target(PB.duty_target(cfg, duty) if console_config.pane_backend() == "bridge" else cfg.get("pane", "")), PB.duty_text(did, slot, duty.get("name", did)), 86400


def _duty(h, me):
    """POST /__bridge/duty：Windows 排程（duty_fire.py、post_sweep.py）和背景程式（console_nudge.py、post_gate.py）請網站代送。排程拿不到中控台鑰匙，網站有。
    只收這台電腦直接連、不是瀏覽器送的；只收名單裡的代號和時段（或鎖定、通過的發文編號），呼叫的人不能帶要送的字，也不能指定格子。
    同一項同一個時段只送一次。送的字跟本人確認過的範本一樣才會直送，不一樣橋樑照舊變成待核准的卡。"""
    import datetime
    if h.command != "POST":
        return _send(h, 405, {"error": "要用 POST"})
    head = [str(k).lower() for k in h.headers.keys()]
    if me[2] != "local" or not _strict_local(h):
        _log(h, me, "", "排程代送", "擋下：不是這台電腦直接連")
        return _send(h, 403, {"error": "只收這台電腦上的排程"})
    if "x-console-duty" not in head or any(k in ("origin", "referer") or k.startswith("sec-fetch-") for k in head):
        _log(h, me, "", "排程代送", "擋下：瀏覽器送來的")
        return _send(h, 403, {"error": "只收排程程式，不收網頁"})
    b, sent = _body(h)
    if b is None:
        return sent
    import pane_backend
    what = "排程代送 %s" % json.dumps(b, ensure_ascii=False)[:200]
    with _DUTY_LOCK:   # 同一時間只處理一筆，兩個排程同時來也不會送兩次
        try:
            key, to, text, hold = _duty_plan(b, datetime.datetime.now())
            if time.monotonic() - _DUTY_SENT.get(key, -1e9) < hold:
                if key[0] == "remind":
                    _log(h, me, "", what, "剛提醒過這一格，不再送一次")
                    return _send(h, 200, {"ok": True, "pane": "", "already": True})
                raise ValueError("這個時段已經送過")
        except (Exception, SystemExit) as e:  # noqa: BLE001
            why = str(e) if type(e) is ValueError else "核對名單時出錯（%s）" % type(e).__name__
            _log(h, me, "", what, "擋下：%s" % why)
            return _send(h, 409, {"error": why})
        try:
            p = pane_backend.find_pane(to)
        except Exception as e:  # noqa: BLE001
            _log(h, me, "", what, "沒送：讀不到橋樑")
            return _send(h, 502, {"error": "讀不到橋樑（%s）" % pane_backend.why(e)})
        if not p or p.get("state") in ("已斷", "結束") or p.get("kind") == "shell":
            _log(h, me, "", what, "沒送：收件格沒有就緒")
            return _send(h, 409, {"error": "橋樑裡的 %s 沒有就緒（%s），不送" % (to, p and p.get("state"))})
        _DUTY_SENT[key] = time.monotonic()   # 先記再送：送到一半斷線時寧可少送，不送兩次
        try:
            ok, why = pane_backend.bridge_say(p["id"], text, src="固定工作")
        except Exception as e:  # noqa: BLE001
            ok, why = False, "連不上橋樑（%s）" % pane_backend.why(e)
        else:
            if not ok and "核准的卡" not in str(why):   # 橋樑明說沒收：可以再試
                _DUTY_SENT.pop(key, None)
    _log(h, me, p["id"], what, "已送" if ok else "沒送：%s" % why)
    return _send(h, 200, {"ok": True, "pane": p["id"]}) if ok else _send(h, 409, {"error": why, "pane": p["id"]})


def _page(h):
    """bridge_view.html：格子清單與單格畫面。資料另外打 /__bridge/panes、/__bridge/read（各自把關），頁面只是殼。"""
    try:
        with open(os.path.join(HERE, "bridge_view.html"), "rb") as f:
            b = f.read()
    except OSError:
        return _send(h, 404, {"error": "沒有格子畫面頁"})
    h.send_response(200)
    h.send_header("Content-Type", "text/html; charset=utf-8")
    h.send_header("Content-Length", str(len(b)))
    h.send_header("Cache-Control", "no-store")
    h.send_header("X-Content-Type-Options", "nosniff")
    h.send_header("Referrer-Policy", "same-origin")
    h.send_header("Content-Security-Policy", "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; "
                                             "connect-src 'self'; frame-ancestors 'self'; base-uri 'none'; form-action 'none'")
    h.end_headers()
    if h.command != "HEAD":
        h.wfile.write(b)
    return True


def _read_remote(h, me, w, pid):
    """外部讀一格的畫面：要驗過的本人（owner）、這格允許看、同時在看的不超過兩格；畫面先遮字再送出。"""
    import pane_backend
    import pane_remote
    try:
        p = pane_backend.find_pane(pid)
    except Exception as e:  # noqa: BLE001
        return _send(h, 502, {"error": "連不上橋樑：%s" % e})
    if not p or str(p.get("id")) != pid:
        return _send(h, 404, {"error": "沒有這一格"})
    c = pane_remote.can(w, p)
    if not c["view"]:
        _log(h, me, pid, "看畫面", "擋下：%s" % c["why"])
        return _send(h, 403, {"error": c["why"], "state": {"忙": "busy", "閒": "idle"}.get(p.get("state"), "idle")})
    okv, first = pane_remote.view_slot(pid)
    if not okv:
        return _send(h, 429, {"error": "外部同時最多看 %d 格，先關掉一格再開" % pane_remote.MAX_VIEWS})
    try:
        r = pane_backend.bridge_read(pid)
    except Exception as e:  # noqa: BLE001
        return _send(h, 502, {"error": "連不上橋樑：%s" % e})
    if "error" in r:
        return _send(h, int(r.get("code") or 502), {"error": r["error"]})
    if first:
        _log(h, me, pid, "看畫面", "開始看（外部）")
    base = {"id": pid, "state": r.get("state"), "at_input": bool(r.get("at_input")), "masked": True, "can": c}
    hu = pane_remote.hidden_until(pid)
    if hu:   # 含金鑰隔離中：不算遮字、不給版本，外部看不出這次畫面有沒有變
        return _send(h, 200, dict(base, screen=pane_remote.hidden_text(hu), hidden=True))
    raw = r.get("screen", "")
    shown = pane_remote.mask(raw)
    if shown == pane_remote.HIDDEN:
        until, storm = pane_remote.hit(pid, screen=raw)
        _log(h, me, pid, "看畫面", "畫面含金鑰：對外隱藏到 %s" % pane_remote.time.strftime("%H:%M", pane_remote.time.localtime(until)))
        if storm:
            okw, err = pane_remote.auto_off("%d 小時內 %d 次看到含金鑰的畫面（所有格合算）" % (pane_remote.STORM_WINDOW // 3600, pane_remote.STORM_HITS))
            _log(h, me, pid, "外部權限", "自動停看（三道開關全關）" if okw else "自動停看沒寫成：%s" % err)
        return _send(h, 200, dict(base, screen=pane_remote.hidden_text(until), hidden=True))
    ask = pane_remote.detect_ask(shown)   # 在整份遮過的畫面上認（折行接回、跨行都遮過了），附的行也是遮過的
    return _send(h, 200, dict(base, screen=shown, ver=pane_remote.version(raw), ask=ask))


def _remote_switches(h, me):
    """GET：目前的外部權限開關。POST {"pane_view","pane_send","pane_keys","view_only_projects"}：改開關（只限本機直連，先備份設定檔）。
    cf_access 的 enforce 不在這裡改：那是本人手改設定檔的事，這裡只回報現況。"""
    import console_config
    import pane_remote
    if h.command == "GET":
        sw = pane_remote.switches()
        return _send(h, 200, dict(sw, enforce=pane_remote.enforce_on(), cf_mode=pane_remote.cf_mode(), view_since=pane_remote.view_since(),
                                  auto_off=pane_remote.auto_off_info(), switch_log_error=pane_remote.sw_log_error(),
                                  mask_rules={"file": os.path.basename(pane_remote.RULES_FILE), "count": len(pane_remote.own_rules()),
                                              "bad": list(pane_remote._rules["bad"])}))
    if h.command != "POST":
        return _send(h, 405, {"error": "要用 GET 或 POST"})
    if (h.headers.get("Content-Type") or "").split(";")[0].strip().lower() != "application/json":
        return _send(h, 415, {"error": "要用 JSON 送"})
    try:
        n = int(h.headers.get("Content-Length") or 0)
        b = json.loads(h.rfile.read(n).decode("utf-8") or "{}") if 0 <= n <= MAX_BODY else None
    except (ValueError, UnicodeDecodeError):
        b = None
    out, why = pane_remote.clean_switches(b)
    if out is None:
        return _send(h, 400, {"error": why or "內容不對"})
    okw, why = pane_remote.apply(out)   # 先備份、寫進設定、記一筆「本機頁面」（remote_switch_log.jsonl）
    if not okw:
        return _send(h, 500, {"error": why})
    _log(h, me, "", "外部權限開關 → %s" % json.dumps(out, ensure_ascii=False), "已改")
    sw = pane_remote.switches()
    return _send(h, 200, dict(sw, enforce=pane_remote.enforce_on(), cf_mode=pane_remote.cf_mode(), view_since=pane_remote.view_since(), ok=True))


def _body(h):
    """POST 的 JSON 內容；不對回 (None, 已送出的回應)。"""
    if (h.headers.get("Content-Type") or "").split(";")[0].strip().lower() != "application/json":
        return None, _send(h, 415, {"error": "要用 JSON 送"})
    try:
        n = int(h.headers.get("Content-Length") or 0)
    except ValueError:
        n = -1
    if n < 0 or n > MAX_BODY:
        h.close_connection = True
        return None, _send(h, 400, {"error": "內容太長"})
    try:
        b = json.loads(h.rfile.read(n).decode("utf-8") or "{}")
    except (ValueError, UnicodeDecodeError):
        return None, _send(h, 400, {"error": "JSON 格式不對"})
    return (b if isinstance(b, dict) else {}), None


def _act(h, me, w, path):
    """12-06 C8 第二段：送字（/__bridge/say）、按常用鍵（/__bridge/keys）、信任資料夾（/__bridge/trust）。
    誰能做：
      送字  本機直連（照舊；橋樑標「本機程式」，對只看以上的格變成待核准卡）；外部要 owner（這次憑證驗過）、開了「外部送字」、
            不是 PowerShell 格（橋樑標「本人・外部」，直接送）。
      按鍵、信任  只有 owner、開了「外部按鍵、信任、核准」、不是 PowerShell 格。本機直連不行（照設計：本機沒有登入身分，按鍵與信任在橋樑頁按）。
    按鍵與信任要帶本人看到的畫面版本 ver：伺服器重讀畫面，版本對不上回 409；對上了把原始畫面的 sha256 交給橋樑，橋樑在那一格的鎖裡再比一次才送。
    信任另外要畫面上真的是「信任這個資料夾」那一題、游標停在 1. Yes（pane_remote.detect_ask），送的是一個 Enter。"""
    import hashlib
    import pane_backend
    import pane_remote
    b, sent = _body(h)
    if b is None:
        return sent
    m = PANE_RE.match(str(b.get("pane", "")))
    if not m:
        return _send(h, 400, {"error": "格號不對"})
    pid = m.group(1)
    act = {"/__bridge/say": "送字", "/__bridge/keys": "按鍵", "/__bridge/trust": "信任"}[path]
    if w == "observe":
        _log(h, me, pid, act, "擋下：外部還不能確定是本人")
        return _send(h, 403, {"error": "還不能確定是本人（這次請求的 Cloudflare 憑證沒驗過），外部只看得到忙或閒"})
    if w == "local" and act != "送字":
        _log(h, me, pid, act, "擋下：本機直連沒有登入身分")
        return _send(h, 403, {"error": "本機直連沒有登入身分，按鍵與信任請到橋樑頁按"})
    try:
        p = pane_backend.find_pane(pid)
    except Exception as e:  # noqa: BLE001
        return _send(h, 502, {"error": "連不上橋樑：%s" % e})
    if not p or str(p.get("id")) != pid:
        return _send(h, 404, {"error": "沒有這一格"})
    if w == "owner":
        c = pane_remote.can(w, p)
        if not c["send" if act == "送字" else "keys"]:
            why = c["why"] or "「%s」還沒開（要本人在這台電腦打開）" % ("外部送字" if act == "送字" else "外部按鍵、信任、核准")
            _log(h, me, pid, act, "擋下：%s" % why)
            return _send(h, 403, {"error": why})
        okr, why = pane_remote.rate(act)
        if not okr:
            _log(h, me, pid, act, "擋下：%s" % why)
            return _send(h, 429, {"error": why})
    if act == "送字":
        text = b.get("text")
        if not isinstance(text, str) or not text.strip() or len(text) > 2000:
            return _send(h, 400, {"error": "要有一句話（最多 2000 字）"})
        line = " ".join(pane_remote.clean_say(text).split())
        if not line:
            return _send(h, 400, {"error": "要有一句話（最多 2000 字）"})
        try:
            ok, why = pane_backend.bridge_say(pid, line, src="本機中控台" if w == "local" else "外部本人", owner=(w == "owner"))
        except Exception as e:  # noqa: BLE001
            _log(h, me, pid, "送字", "沒送：連不上橋樑")
            return _send(h, 502, {"error": "連不上橋樑：%s" % e})
        _log(h, me, pid, "送字：%s" % line, "已送" if ok else "沒送：%s" % why)
        return _send(h, 200, {"ok": True, "as": "本人・外部" if w == "owner" else "本機程式"}) if ok else _send(h, 409, {"error": why})
    # 按鍵、信任：先重讀畫面比版本。Esc、Ctrl+C 單獨按時不比（總監 12-06：只停、不核准；Claude 忙時畫面一直在變，綁版本會永遠按不到），
    # 但每次都記一筆（誰、哪一格、本人看到的版本、當時的版本）。其他鍵、跟別的鍵一起按、信任，照舊綁版本。
    ver = str(b.get("ver", ""))
    if act == "按鍵":
        keys = b.get("keys")
        if not isinstance(keys, list) or not 1 <= len(keys) <= 4 or not all(k in pane_remote.KEYS for k in keys):
            return _send(h, 400, {"error": "只能按這幾個鍵：%s" % "、".join(pane_remote.KEYS)})
    if act == "按鍵" and keys.count("Ctrl+C") > 1:
        return _send(h, 400, {"error": "Ctrl+C 一次只能按一個（連按兩次會讓 Claude 整個退出）"})
    if act == "按鍵" and "Ctrl+C" in keys:
        okc, why = pane_remote.ctrl_c_ok(pid)
        if not okc:
            _log(h, me, pid, act, "擋下：%s" % why)
            return _send(h, 429, {"error": why})
    stop = act == "按鍵" and set(keys) <= set(pane_remote.STOP_KEYS)
    try:
        r = pane_backend.bridge_read(pid)
    except Exception as e:  # noqa: BLE001
        return _send(h, 502, {"error": "連不上橋樑：%s" % e})
    if "error" in r:
        return _send(h, int(r.get("code") or 502), {"error": r["error"]})
    raw = r.get("screen", "")
    now_ver = pane_remote.version(raw)
    if not stop and (not ver or now_ver != ver):
        _log(h, me, pid, act, "擋下：畫面版本對不上")
        return _send(h, 409, {"error": "畫面已經變了，沒有按；請看新畫面再按", "changed": True})
    if act == "信任":
        ask = pane_remote.detect_ask(raw)
        if not ask or ask["kind"] != "trust" or not ask.get("yes_selected"):
            _log(h, me, pid, "信任", "擋下：畫面上不是信任資料夾那一題")
            return _send(h, 409, {"error": "畫面上現在不是「信任這個資料夾」那一題（或游標不在 1. Yes），沒有按", "changed": True})
        keys = ["Enter"]
    try:
        code, rr = pane_backend.bridge_keys(pid, keys, hashlib.sha256(raw.encode("utf-8")).hexdigest())
    except Exception as e:  # noqa: BLE001
        _log(h, me, pid, act, "沒按：連不上橋樑")
        return _send(h, 502, {"error": "連不上橋樑：%s" % e})
    what = "%s：%s（%s）" % (act, "、".join(keys), "停止鍵不綁版本；本人看到的版本 %s、當時的版本 %s" % (ver[:6] or "沒帶", now_ver[:6])
                                                  if stop else "畫面版本 %s" % ver[:6])
    _log(h, me, pid, what, "已按" if code == 200 else "沒按：%s" % (rr or {}).get("error"))
    if code != 200:
        return _send(h, code if 400 <= code < 600 else 502, {"error": (rr or {}).get("error") or "橋樑回 %d" % code, "changed": bool((rr or {}).get("changed"))})
    return _send(h, 200, {"ok": True, "keys": keys})


def handle(h):
    u = urlsplit(h.path)
    path = unquote(u.path)
    if not path.startswith("/__bridge/"):
        return False
    import console_config
    if not console_config.bridge_on():  # 最先判斷：沒有用橋樑（herdr 模式沒搬任何格、jobs 模式）對任何人都是 404，不碰任何格子
        return _send(h, 404, {"error": "沒有這個"})
    if getattr(h, "_on_art_host", None) and h._on_art_host():
        return _send(h, 403, {"error": "這個網址不能用"})
    me = h._console_auth()  # 跟中控台其他功能同一套本機判斷；不通過時它自己回了 403
    if not me:
        return True
    if path == "/__bridge/page" and h.command in ("GET", "HEAD"):  # 12-06 C8 第一段：格子畫面頁（頁面本身不含任何格子資料）
        return _page(h)
    if path == "/__bridge/card":  # 12-06 C8：在「待我處理」按橋樑卡；跟看畫面送字相反，只收本人登入（auth = cf），本機直連不收
        return _card(h, me)
    if path == "/__bridge/duty":  # 12-28：排程代送，不是網頁來的，自己把關
        return _duty(h, me)
    if not h._same_origin():  # 讀畫面也要同源（畫面內容不給別的網頁讀）
        _log(h, me, "", "", "擋下：不是中控台頁面送來的")
        return _send(h, 403, {"error": "只接受中控台頁面送來的請求"})
    import pane_backend
    import pane_remote
    q = {k: v[-1] for k, v in parse_qs(u.query).items()}
    w = pane_remote.who(h, me, _strict_local(h))   # local／owner（這次憑證驗過）／observe；每個請求重算
    if path == "/__bridge/panes" and h.command in ("GET", "HEAD"):  # 12-06 C8 第一段：格子清單＋每格能做什麼
        try:
            ps = pane_backend.bridge_panes()
        except Exception as e:  # noqa: BLE001
            return _send(h, 502, {"error": "連不上橋樑：%s" % e})
        sw = pane_remote.switches()
        return _send(h, 200, {"who": w, "enforce": pane_remote.enforce_on(), "cf_mode": pane_remote.cf_mode(), "switches": {k: sw[k] for k in pane_remote.SWITCHES},
                              "view_since": pane_remote.view_since() if w in ("local", "owner") else None,
                              "panes": pane_remote.rows(w, ps, sw),
                              **({"hidden": pane_remote.hidden_all(), "auto_off": pane_remote.auto_off_info() or pane_remote.forced_off(),
                                  "switch_log_error": pane_remote.sw_log_error()} if w == "local" else {})})
    if path == "/__bridge/read" and h.command in ("GET", "HEAD"):
        m = PANE_RE.match(q.get("pane", ""))
        if not m:
            return _send(h, 400, {"error": "格號不對"})
        if w != "local":
            return _read_remote(h, me, w, m.group(1))
        try:
            r = pane_backend.bridge_read(m.group(1))
        except Exception as e:  # noqa: BLE001
            return _send(h, 502, {"error": "連不上橋樑：%s" % e})
        if "error" not in r:
            r["ver"] = pane_remote.version(r.get("screen", ""))
        return _send(h, 200 if "error" not in r else int(r.get("code") or 502), r)
    if path in ("/__bridge/say", "/__bridge/keys", "/__bridge/trust") and h.command == "POST":   # 12-06 C8 第二段
        return _act(h, me, w, path)
    if w != "local":   # 以下（換模型、外部權限開關）照舊只限這台電腦直接開中控台
        _log(h, me, "", "", "擋下：不是本機直連")
        return _send(h, 403, {"error": "這個動作只限這台電腦直接開中控台"})
    if path == "/__bridge/remote":   # 外部權限開關：只有本機直連看得到、改得到
        return _remote_switches(h, me)
    if path == "/__bridge/model" and h.command in ("GET", "HEAD"):   # 12-28：總監工具換完要等結果
        try:
            return _send(h, 200, {"job": pane_backend.bridge_switch_job()})
        except Exception as e:  # noqa: BLE001
            return _send(h, 502, {"error": "連不上橋樑：%s" % pane_backend.why(e)})
    if path == "/__bridge/compact" and h.command == "POST":
        b, sent = _body(h)
        if b is None:
            return sent
        m, note = PANE_RE.match(str(b.get("pane", ""))), b.get("note", "")
        if not m or not isinstance(note, str) or len(note) > 1500:
            return _send(h, 400, {"error": "格號不對，或重點太長（最多 1500 字）"})
        try:
            ok, why = pane_backend.bridge_compact(m.group(1), note)
        except Exception as e:  # noqa: BLE001
            _log(h, me, m.group(1), "壓縮對話", "沒送：連不上橋樑")
            return _send(h, 502, {"error": "連不上橋樑：%s" % pane_backend.why(e)})
        _log(h, me, m.group(1), "壓縮對話：%s" % note, "已送" if ok else "沒送：%s" % why)
        return _send(h, 200, {"ok": True}) if ok else _send(h, 409, {"error": why})
    if path == "/__bridge/model" and h.command == "POST":  # 換模型（橋樑在背景等閒才換、接回原對話；模型照中控台設定檔 ai.models＋自己填的規則，console_config.model_problem）
        if (h.headers.get("Content-Type") or "").split(";")[0].strip().lower() != "application/json":
            return _send(h, 415, {"error": "要用 JSON 送"})
        try:
            n = int(h.headers.get("Content-Length") or 0)
            b = json.loads(h.rfile.read(n).decode("utf-8") or "{}") if 0 <= n <= MAX_BODY else None
        except (ValueError, UnicodeDecodeError):
            b = None
        import console_config
        m = PANE_RE.match(str((b or {}).get("pane", "")))
        model = (b or {}).get("model")
        model = model.strip() if isinstance(model, str) else model
        if not m:
            return _send(h, 400, {"error": "格號不對"})
        bad = console_config.model_problem(model)
        if bad:
            return _send(h, 400, {"error": bad})
        eff = b.get("effort") or ""
        if eff not in ("", "low", "medium", "high", "xhigh", "max"):
            return _send(h, 400, {"error": "強度只能是 low、medium、high、xhigh、max"})
        try:
            job, why = pane_backend.bridge_switch(m.group(1), model, by="本機中控台", effort=eff)
        except Exception as e:  # noqa: BLE001
            return _send(h, 502, {"error": "連不上橋樑：%s" % e})
        _log(h, me, m.group(1), "換模型 → %s%s" % (model, "、強度 %s" % eff if eff else ""), "開始換" if job else "沒換：%s" % why)
        if not job:
            return _send(h, 400, {"error": why})
        job["pane"] = "bridge:" + str(job.get("pane", ""))
        return _send(h, 200, {"ok": True, "job": job})
    return _send(h, 404, {"error": "沒有這個"})
