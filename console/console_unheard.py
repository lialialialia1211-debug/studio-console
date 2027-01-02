"""本人的話一分鐘沒人收，就直接叫醒那一格（12-22 本人問為什麼有一格沒有回覆訊息，總監派）。

出事的樣子：常駐監看（watch_keep.py）活著、把話寫進了 watch_stream.log，心跳照樣更新；但負責叫醒 Claude 的一次性監聽
（watch_next.py）沒有掛回去，話就躺在檔裡五個多小時。中控台只看心跳，所以顯示在線，也不走「本機傳話」那條備援。

所以這裡看結果，不看監看在不在。console_deliver.py 每 5 秒對每個視窗呼叫一次 step()：
  1. 本人的話進來滿 60 秒：那一格的 Claude 從那一刻起一直閒著、也沒有新的回覆 → 用現成的本機傳話（via_message，守門程式
     只放行一字不差的原文）直接送進那一格。話進來時正在忙、或中途開始做事過 → 等它忙完再閒滿 60 秒才看，這時查它的對話紀錄裡
     有沒有這一則，有就當它收到了、不重送。不能只看「做事過」：12-22 21:18 測試站實際遇到，那一格是被不相干的背景通知叫醒的，
     話還是沒人讀。（對話紀錄準不準：12-22 拿七個視窗最近三天 136 則本人的話對過，全部找得到。）
  2. 送進去 3 分鐘還是沒動靜（或送不出去、看不到那一格的狀態）→ 傳話給總監，寫哪一格、哪一則；不附原話（有的專案原話只給自己的頁面看）。
  3. 有沒有人在聽寫進 data\\listen.json {"on": true/false}，頁面的在線燈照它：watch_keep 活著但 watch_next 沒掛、
     那一格又閒著＝沒在聽。那一格正在做事時不算沒在聽（做完才會掛回去）。
  4. 12-24 總監：一格 10 分鐘沒人在聽（監看停了，或開著但沒人接），本人還沒說話也先告訴總監，一次沒人聽只說一次。
閒還是忙看 Claude 自己寫的 <帳號資料夾>\\sessions\\<pid>.json（status、statusUpdatedAt），不靠 Herdr。
哪個視窗是哪一格：用 console_deliver 核對過的身分（監看行程的命令列＋往上的 Claude），兩窗的專案各有各的身分，不會送錯窗。
處理到哪記在 data\\wake.json：off＝這個位置以前的都有結論了；log＝最近幾次叫醒的紀錄。第一次上線從當下算起，不翻舊話。
"""
import glob
import json
import os
import re
import secrets
import time
from datetime import datetime

WAKE_SEC = 60        # 秒：閒著又沒回，多久就叫
QUIET_SEC = 180      # 秒：叫了多久沒動靜就告訴總監
BLIND_SEC = 240      # 秒：看不到那一格的狀態多久就告訴總監
GONE_SEC = 600       # 秒：沒人在聽多久就先告訴總監（不用等本人說話）
GONE_MAX = 86400     # 秒：停了超過一天才第一次看到的不說（早就收掉的格）
MAX_AGE = 43200      # 秒：超過 12 小時的不叫（那一格一直忙的上限）
DEAF_SEC = 20        # 秒：閒著又沒掛監聽多久才顯示沒在聽（收完一則、正要掛回去的那一下不閃紅）
SCAN_EVERY = 10      # 秒：沒找到監聽時多久重找一次
CHUNK, SCAN_MAX = 4 * 1024 * 1024, 512 * 1024 * 1024   # 對話紀錄每次往前看多少、最多看多少
KEEP, NEXT = "watch_keep.py", "watch_next.py"
AUTO_WHO = ("排程", "開機恢復", "系統", "整理檢查", "每日回報", "信箱追蹤", "週報")  # 程式自己寫進對話的，不算那一格的回覆
KINDS = {"chat": "訊息", "decide": "決定", "review": "審圖", "doc": "文件", "asset": "資產"}
VIA = "本機傳話（一分鐘沒人收，直接叫醒）"
_mem = {}            # data 資料夾 → 這個行程記得的狀態（閒忙的變化、監聽的 pid）；同一個視窗同時只有一條執行緒在跑（check() 的鎖）


def _iso(t):
    return datetime.fromtimestamp(t).astimezone().isoformat(timespec="seconds")


# ---------- 那一格現在閒著還是在忙 ----------

def relocate(D, root, project, a):
    """重開過、或監看掛的方式讓中控台核對不到（例如 nohup）：用先前核對過的「這個視窗＝哪一段對話」找它現在的 Claude。
    要 24 小時內核對過、監看最後記的也是同一段對話、同一個帳號底下剛好一支活著的 Claude 開著這段對話；差一樣就回 None。"""
    rec = D.ids_get(root, project)
    if not rec or time.time() - D._ts(rec.get("verified_at")) > D.ID_MAX_AGE or a.get("session") != rec.get("session"):
        return None
    import psutil
    got = []
    for f in glob.glob(os.path.join(rec.get("config_dir") or D._default_cfg(), "sessions", "*.json")):
        s = D._read_json(f, {})
        if not isinstance(s, dict) or s.get("sessionId") != rec["session"] or not isinstance(s.get("pid"), int):
            continue
        try:
            q = psutil.Process(s["pid"])
            if q.name().lower().startswith("claude") and abs(q.create_time() - s.get("startedAt", 0) / 1000.0) < 120:
                got.append(dict(rec, claude_pid=q.pid, claude_created=q.create_time(), watch_pid=a.get("watch_pid")))
        except psutil.Error:
            pass
    return got[0] if len(got) == 1 else None


def session_state(D, ident):
    """回 (True 忙／False 閒／None 看不到, 上次變化的時間)。"""
    if not ident or D.proc_alive(ident.get("claude_pid"), ident.get("claude_created")) is False:
        return None, 0.0
    s = D._read_json(os.path.join(ident.get("config_dir") or D._default_cfg(), "sessions", "%s.json" % ident.get("claude_pid")), {})
    if not isinstance(s, dict) or s.get("sessionId") != ident.get("session") or not isinstance(s.get("status"), str):
        return None, 0.0
    at = s.get("statusUpdatedAt")
    return s["status"] == "busy", (at / 1000.0 if isinstance(at, (int, float)) and not isinstance(at, bool) else 0.0)


def sample(m, sid, busy, at, now):
    """idle_from＝這一段閒著從什麼時候開始。"""
    if m.get("sid") != sid:
        m.update(sid=sid, idle_from=None)
    if busy:
        m["idle_from"] = None
    elif busy is False and m["idle_from"] is None:
        m["idle_from"] = at or now   # 剛忙完（或第一次看到）；之後背景程式開開關關也會改時間，不重算


def in_transcript(ident, r, D):
    """那一格的對話紀錄裡有沒有這一則：找它的送出時間（監看印的、原始檔寫的兩種寫法）。
    紀錄檔可以到幾 GB：從檔尾一塊一塊往前看，看到比這則話還早的紀錄就停。"""
    at = str(r.get("at") or "")
    if len(at) < 19:
        return False
    keys, t = [at[:19].replace("T", " ").encode(), at.encode()], D._ts(at)
    for p in glob.glob(os.path.join(ident.get("config_dir") or D._default_cfg(), "projects", "*", "%s.jsonl" % ident.get("session"))):
        try:
            with open(p, "rb") as f:
                end, tail = os.path.getsize(p), b""
                stop = max(0, end - SCAN_MAX)
                while end > stop:
                    n = min(CHUNK, end - stop)
                    f.seek(end - n)
                    b = f.read(n)
                    if any(k in b + tail for k in keys):
                        return True
                    old = re.search(rb'"timestamp":"([0-9T:.\-]{19,23})Z"', b)
                    if old and D._ts(old.group(1).decode() + "+00:00") < t - 5:
                        break
                    end, tail = end - n, b[:64]
        except OSError:
            continue
    return False


# ---------- 有沒有人在聽 ----------

def _has(cmd, name):
    return any(os.path.basename(str(x).replace("\\", "/")).lower() == name for x in cmd or [])


def listener(m, ident, now):
    """True 有人在聽／False 沒有／None 看不準。監看不是 watch_keep 帶的（直接接在 Monitor 或背景工作上），印出來就會叫醒，算有人在聽。"""
    try:
        import psutil
        wpid = ident.get("watch_pid")
        if m.get("kw") != wpid:
            keep, p = False, psutil.Process(wpid)
            for _ in range(12):
                p = p.parent()
                if p is None or p.pid == ident.get("claude_pid"):
                    break
                keep = keep or _has(p.cmdline(), KEEP)
            m.update(kw=wpid, keep=keep, npid=None, scan=0)
        if not m["keep"]:
            return True
        if m.get("npid"):
            try:
                if _has(psutil.Process(m["npid"]).cmdline(), NEXT):
                    return True
            except psutil.NoSuchProcess:
                pass
            m["npid"], m["scan"] = None, 0
        if now - m.get("scan", 0) < SCAN_EVERY:
            return False
        m["scan"] = now
        for q in psutil.Process(ident.get("claude_pid")).children(recursive=True):
            try:
                if "py" in q.name().lower() and _has(q.cmdline(), NEXT):
                    m["npid"] = q.pid
                    return True
            except psutil.Error:
                pass
        return False
    except Exception:
        return None


def write_listen(D, data, on):
    p = os.path.join(data, "listen.json")
    cur = D._read_json(p, None)
    if isinstance(cur, dict) and cur.get("on") is on:
        return
    try:
        with D.DataLock(data, timeout=2.0):
            D.write_json(p, {"on": on, "at": D.now_ts()})
    except OSError:
        pass


def listen_step(D, project, data, a, ident, busy, m, now):
    """更新在線燈用的 listen.json。監看斷了、看不準、那一格在忙，都不說沒在聽（監看斷了頁面本來就顯示離線）。"""
    heard = listener(m, ident, now) if ident and D.watch_alive(a) else None
    if heard is False and busy is False:
        m.setdefault("deaf", now)
    else:
        m.pop("deaf", None)
    on = not (m.get("deaf") and now - m["deaf"] >= DEAF_SEC)
    was = m.get("on")
    m["on"] = on
    write_listen(D, data, on)
    if was is not None and was != on or was is None and not on:
        D.log("%s %s" % (project, "有人在聽了" if on else "監看開著但沒人在聽（%s 沒掛）" % NEXT))


# ---------- 送進去 ----------

def src(D, r):
    """這一則是誰打的（跟待辦、卡片同一個判斷 console_task.is_owner_line）：系統代寫的、沒有登入身分的都不能說成本人打的字。"""
    from console_task import is_owner_line
    who, d = D._cfg.owner_name(), r.get("data") if isinstance(r.get("data"), dict) else {}
    if r.get("auth") == "cf" and r.get("cf_sig", "ok") == "ok":
        if isinstance(d.get("fb"), dict):
            own = " ".join(str(d["fb"].get("note") or "").split())
            return "%s 本人按的按鈕，通知是系統代寫的，自己打的字%s" % (who, "只有「%s」" % own if own else "：沒有")
        if r.get("auto") or d or r.get("item") or r.get("kind", "chat") != "chat":   # 只有純對話才算他打的字；選卡片、審圖、標資產的字是系統照他按的組的
            return "%s 本人登入按的（選項、審圖、按鈕），文字是系統照他按的寫的，裡面可能夾他自己打的字" % who
        return "%s 本人登入打的" % who if is_owner_line(r) else "用 %s 的登入送的（舊紀錄，沒有另外驗過）" % who
    return "從這台電腦直連，沒有登入身分，不能當成 %s 說的" % who if r.get("auth") == "local" else "來源沒驗過，不能當成 %s 說的" % who


def blocks(D, msgs):
    """每則：來源標示寫在框外，原文放在這一次才產生的隨機記號中間，原文裡寫什麼都假造不了來源標示。"""
    k = secrets.token_hex(4)
    return "（下面每則的原文都框在記號 %s 中間；來源只看框外那一行。）\n" % k + "\n".join(
        "〔來源：%s〕\n<%s>\n%s\n</%s>" % (src(D, r), k, D.body_of(r), k) for _, r in msgs)


def compose(D, project, msgs, heard):
    head = "〔中控台直接叫醒｜中控台對話欄的原文〕專案：%s。這%s進來超過一分鐘，這一格沒有收到也沒有回覆，所以中控台直接送進來。照平常一樣處理並用 console_say.py 回覆。" % (
        project, "幾則" if len(msgs) > 1 else "一則")
    tail = "\n（你的 %s 沒掛著，處理完請在背景重新掛上；它掛上時會把同一則再印一次，是同一則，不用重做。）" % NEXT if heard is False else ""
    return head + "\n" + blocks(D, msgs) + tail


def _which(msgs):
    return "；".join("%s 的%s（位置 %d%s）" % (str(r.get("at", ""))[11:19], KINDS.get(r.get("kind"), "訊息"), pos,
                                       "，item=%s" % r["item"] if r.get("item") else "") for pos, r in msgs)


def pane_of(a):
    """alive.json 是那一格自己寫的：格號不像格號就不放進傳話，免得夾帶別的字。"""
    p = a.get("pane")
    return p if isinstance(p, str) and re.fullmatch(r"[A-Za-z0-9]{1,8}:[A-Za-z0-9]{1,8}", p) else ""


def tell_boss(D, root, project, a, which, why):
    """傳話給總監那一格；which 空的＝還沒有本人的話，只是沒人在聽。回 (送到沒, 原因)。"""
    if D._norm(project) == D.RECALL_PROJECT:
        return True, "就是總監這一格，沒有別人可以說"
    data = D.data_of(root, D.RECALL_PROJECT)
    if not data:
        return False, "這個網站沒有總監頁"
    ident, w = D.identity(root, D.RECALL_PROJECT, D.who(data))
    if not ident:
        return False, w
    how, name = D.decide(dict(ident, _project=D.RECALL_PROJECT))
    if how != "message":
        return False, "總監那一格的 Claude 關著" if how == "resume" else name
    text = "〔中控台系統通知，不是 %s 說的話〕「%s」視窗（%s）%s。原因：%s。請去看那一格。" % (
        D._cfg.owner_name(), project, pane_of(a) or "格號不明", "有本人的話沒人收：" + which if which else "超過 %d 分鐘沒人在聽" % (GONE_SEC // 60), why)
    res, w = D.via_message(D.RECALL_PROJECT + "#沒人收#" + D._norm(project), name, text, "u%s_%s" % (datetime.now().strftime("%H%M%S"), secrets.token_hex(2)))
    return res == "sent", w


def wake(D, project, data, msgs, ident, a, m, led, now):
    """把這幾則送進那一格。結果記進 deliver.json（頁面每則下面的字）與 wake.json 的 log。"""
    did = "w%s_%s" % (datetime.now().strftime("%H%M%S"), secrets.token_hex(2))
    poses = [p for p, _ in msgs]
    text = compose(D, project, msgs, listener(m, ident, now))
    rec = {"id": did, "pos": poses, "which": _which(msgs), "msg_at": msgs[0][1].get("at"), "pane": pane_of(a), "start": now}
    if "\x00" in text or len(text) > D.MAX_CHARS:
        res, why = "failed", "原文太長或有看不見的控制字元，送不出去"
    elif D.free_gb() < D.MIN_FREE_GB:
        res, why = "failed", "電腦可用記憶體不到 %.1f GB，先不開傳話程式" % D.MIN_FREE_GB
    else:
        how, arg = D.decide(dict(ident, _project=project))
        if how != "message":
            res, why = "failed", "那一格的 Claude 關著" if how == "resume" else arg
        else:
            D._inflight.add(did)
            try:
                D._mark(data, poses, {"state": "sending", "id": did, "at": D.now_ts(), "via": "message", "wake": True,
                                      "spid": os.getpid(), "screated": D._created_self()})
                try:
                    res, why = D.via_message(project, arg, text, did)
                except Exception as e:  # noqa: BLE001
                    res, why = "unsure", "投遞途中出錯（%s）" % type(e).__name__
            finally:
                D._inflight.discard(did)
    end = time.time()
    D._mark(data, poses, dict({"state": res if res in ("sent", "failed") else "unsure", "id": did, "at": D.now_ts(), "via": VIA, "wake": True},
                              **({} if res == "sent" else {"why": why})))
    rec.update(result=res, sent_at=_iso(end), waited=round(end - D._ts(rec["msg_at"])), state="watching" if res == "sent" else "tell", why=why)
    D.log("%s %s 一分鐘沒人收，直接叫醒 %s：%s（%s；話進來 %d 秒後）%s" % (
        project, did, pane_of(a), {"sent": "已送進去", "failed": "送不進去"}.get(res, "不確定有沒有送到"), rec["which"], rec["waited"], "：" + why if why else ""))
    led["log"] = (led.get("log") or [])[-19:] + [rec]


def follow(D, root, project, a, busy, at, led, now):
    """叫過的那幾次：有動靜就結案；3 分鐘沒動靜（或一開始就送不到）就告訴總監，說不到就每分鐘再試，最多 5 次。回有沒有改到。"""
    dirty = False
    for rec in led.get("log") or []:
        if rec.get("state") == "watching":
            if busy or at > rec["start"]:
                rec.update(state="moved", moved_after=max(0, round((at if at > rec["start"] else now) - rec["start"])))
                D.log("%s %s 那一格有動靜了" % (project, rec["id"]))
                dirty = True
            elif now - D._ts(rec["sent_at"]) >= QUIET_SEC:
                rec.update(state="tell", why="叫醒的話送進去 %d 分鐘了，還是沒動靜" % (QUIET_SEC // 60))
                dirty = True
        if rec.get("state") == "tell" and now - rec.get("told_at", 0) >= 60:
            rec["told_at"], rec["tries"] = now, rec.get("tries", 0) + 1
            good, why = tell_boss(D, root, project, a, rec["which"], rec.get("why") or "原因不明")
            rec["state"] = "told" if good else "tell" if rec["tries"] < 5 else "untold"
            D.log("%s %s 告訴總監：%s%s" % (project, rec["id"], "已送到" if good else "沒送到", "（%s）" % why if why else ""))
            dirty = True
    return dirty


def gone_step(D, root, project, a, m, led, now):
    """這一格多久沒人在聽了：監看停了從最後一次心跳算，開著但沒人接從發現那一刻算。滿 10 分鐘告訴總監一次，回來聽了才重算。回有沒有改到。"""
    if D._norm(project) == D.RECALL_PROJECT:   # 總監自己那格有 recall_step 在叫
        return False
    at = D._ts(a.get("at"))
    since = m.get("deaf") if D.watch_alive(a) else at if at > 0 else None
    q = led.get("gone") if isinstance(led.get("gone"), dict) else None
    if since is None:
        return led.pop("gone", None) is not None
    if now - since < GONE_SEC or not q and now - since > GONE_MAX or q and (q.get("told") or q.get("tries", 0) >= 5 or now - q.get("at", 0) < 60):
        return False
    if any(r.get("state") in ("tell", "told") and r.get("told_at", 0) >= since for r in led.get("log") or []):
        return False   # 這段時間已經為了沒人收的話告訴過總監，不說第二次
    from console_lib import is_archived
    if is_archived(project, root):   # 12-30：收進封存的本來就沒人在聽
        return False
    q = q or {"since": _iso(since), "tries": 0}
    good, why = tell_boss(D, root, project, a, "", "監看停了" if since == at else "監看開著，但沒有人接它的話（%s 沒掛）" % NEXT)
    q.update(told=good, tries=q["tries"] + 1, at=now)
    led["gone"] = q
    D.log("%s 沒人在聽滿 %d 分鐘，告訴總監：%s%s" % (project, GONE_SEC // 60, "已送到" if good else "沒送到", "（%s）" % why if why else ""))
    return True


# ---------- 每一輪 ----------

def read_from(path, off):
    """off 之後完整的每一行：[(行尾位置, 紀錄)]。"""
    out, pos = [], off
    with open(path, "rb") as f:
        f.seek(off)
        for raw in f:
            if not raw.endswith(b"\n"):
                break
            pos += len(raw)
            try:
                r = json.loads(raw.decode("utf-8"))
            except (ValueError, UnicodeDecodeError):
                r = None
            out.append((pos, r if isinstance(r, dict) else {}))
    return out


def step(D, root, project, data, a, ident, why):
    now = time.time()
    m = _mem.setdefault(os.path.normcase(data), {})
    if not ident or D.proc_alive(ident.get("claude_pid"), ident.get("claude_created")) is False:
        ident = relocate(D, root, project, a) or ident
    busy, at = session_state(D, ident)
    sample(m, (ident or {}).get("session"), busy, at, now)
    listen_step(D, project, data, a, ident, busy, m, now)
    wp, cp = os.path.join(data, "wake.json"), os.path.join(data, "chat.jsonl")
    led = D._read_json(wp, {})
    led = led if isinstance(led, dict) else {}
    try:
        size = os.path.getsize(cp)
    except OSError:
        size = 0
    dirty = follow(D, root, project, a, busy, at, led, now)
    dirty = gone_step(D, root, project, a, m, led, now) or dirty
    off = led.get("off")
    if not isinstance(off, int) or off > size:   # 第一次上線，或對話檔被清過：從現在算起
        led["off"] = size
        D.write_json(wp, led)
        return
    if off < size:
        lines = read_from(cp, off)
        read = D._read_json(os.path.join(data, "read.json"), {}).get("offset") or 0
        items = D._read_json(os.path.join(data, "deliver.json"), {}).get("items") or {}
        watching = D.watch_alive(a)
        last_reply = max([p for p, r in lines if r.get("from") == "lead" and r.get("kind") == "chat" and r.get("who") not in AUTO_WHO] or [0])
        open_, due, blind = [], False, False
        told = {x for b in led.get("log") or [] if b.get("blind") for x in b.get("pos") or []}   # 看不到狀態、已經告訴過總監的：不再說，那一格回來後照樣看
        for pos, r in lines:
            if r.get("from") != "boss" or (r.get("auth") == "cf" and r.get("cf_sig", "ok") != "ok"):
                continue
            t = D._ts(r.get("at"))
            st = (items.get(str(pos)) or {})
            if now - t > MAX_AGE or pos < last_reply or st.get("wake") or st.get("state") in D.DONE_STATES:
                continue   # 太舊、已經回了、別的路已經送了：有結論
            if not watching and pos > read:
                # 監看斷了又沒人讀：原本那條備援會送，這裡先等；它也送不到（例如電腦重開、那一格還沒報到）就告訴總監
                blind = blind or st.get("state") == "failed" and now - t >= BLIND_SEC and pos not in told
                open_.append((pos, r))
                continue
            if busy is None:
                blind = blind or now - t >= BLIND_SEC and pos not in told
            elif not busy:
                known = m["idle_from"] <= t and at <= t   # 話進來以後一直閒著（at：醒來不到 5 秒、取樣沒看到的那種也算變過）
                if now - max(t, m["idle_from"]) >= WAKE_SEC:
                    if not known and in_transcript(ident, r, D):
                        continue
                    due = True
            open_.append((pos, r))
        if due:
            wake(D, project, data, open_, ident, a, m, led, now)
            open_, dirty = [], True
        elif blind:
            led["log"] = (led.get("log") or [])[-19:] + [{"id": "b%s" % datetime.now().strftime("%H%M%S"), "pos": [p for p, _ in open_], "which": _which(open_),
                                                          "pane": pane_of(a), "blind": True, "state": "tell", "why": "中控台看不到那一格的狀態（%s）" % (why or "Claude 關著或剛重開")}]
            D.log("%s 看不到那一格的狀態，有本人的話沒人收：%s" % (project, _which(open_)))
            dirty = True   # 不算有結論：那一格重開回來後，沒收到的照樣叫醒
        # 停在第一則還沒結論的前面（它前一行的行尾）；都有結論就到最後一行
        new = max([p for p, _ in lines if not open_ or p < open_[0][0]] or [off])
        if new != off:
            led["off"], dirty = new, True
    if dirty:
        D.write_json(wp, led)
