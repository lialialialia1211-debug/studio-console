"""你交辦的事（2027-01-02 本人 01:10 通過範圍，總監派）：本人講過的話自動列成一筆「還沒人接」，不靠任何格子登記。

每分鐘由 console_nudge.py 對每個專案跑一次；頁面送出後也會呼叫 mods/tasks 的 POST sync 馬上掃一次。重複跑不會重複列。
資料就在各案的 tasks.json（console_task.py 那一份），這裡只多記掃到哪裡：<data>\\asks.json {"since","live","off":{窗:位元組}}（live＝上線那一刻）。

列入：chat.jsonl 裡本人登入、簽章驗過的那幾行（console_task.is_owner_line）——
  chat：有字或有貼圖；decide、doc：有留言的才列，只按選項的不列。
  那張卡本來就連著一件工作，而且他留言時還沒結案（之後結了也算）：不另開一筆（那件工作會變「已回覆，等這格接手」，同一件事不列兩次）。
  〔更正〕同一張卡改留言：還沒人接的那一筆直接換成新的字。
第一次跑（沒有 asks.json）：01-02 00:00 以後、上線以前講的也列進來，標 before（上線前講的）：不催、不標紅，有人接或標不用做之後才變成一般的。
更早的不補；01-03 以後才第一次跑的專案從那一刻開始。（總監 01-02 定）
沒人接滿 CLAIM_MIN 分鐘：在該案對話寫一行系統提醒催主企劃，每一筆只催一次；頁面自己標紅。

注意：伺服器行程裡的 console_task／console_lib 是開站當時的版本（不會重新載入），這個檔由 mods/tasks/api.py 照修改時間重新載入。
所以這裡只能用 console_task 早就有的函式，新的判斷都寫在這個檔。
"""
import json
import hashlib
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import console_lib as L
import console_task as T

CLAIM_MIN = 10      # 分鐘：沒人接就催一次、頁面標紅（頁面 v48 的門檻要一致）
POKE_GAP = 600      # 秒：「現在就催主企劃」最短間隔
TEXT_MAX = 4000
MARK = "asks.json"
NEW = "unclaimed"
BACK_FROM, BACK_DAY = "2027-01-02T00:00:00+08:00", "2027-01-02"   # 上線那天補到幾點


def _one(s):
    return " ".join(str(s or "").split())


def _read(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
    except FileNotFoundError:
        return default
    return d if isinstance(d, type(default)) else default


def load_tasks(data):
    """tasks.json；沒有這個檔是空的。讀不懂就丟例外（不能當成空的寫回去，會把整份蓋掉）。"""
    p = os.path.join(data, "tasks.json")
    if not os.path.isfile(p):
        return []
    with open(p, encoding="utf-8") as f:
        d = json.load(f)
    if not isinstance(d, list):
        raise ValueError("tasks.json 不是清單")
    return d


def windows(data):
    """這個專案的對話有哪幾份：[(鍵, data 資料夾)]。上下兩窗的專案，下窗那一份也算（工作清單只有專案自己那一份）。"""
    return [("", data)] + [(str(p.get("path")), d) for p, d in L.split_windows(data)]


def new_lines(path, off):
    """從 off 起的完整行。回 (行的清單, 新的 off)。最後一行還沒寫完（沒有換行）就留到下次。檔案變短（被改寫）從頭讀。"""
    try:
        size = os.path.getsize(path)
    except OSError:
        return [], off
    if size < off:
        off = 0
    if size == off:
        return [], off
    with open(path, "rb") as f:
        f.seek(off)
        buf = f.read(size - off)
    end = buf.rfind(b"\n") + 1
    out = []
    for ln in buf[:end].split(b"\n"):
        if b'"boss"' not in ln:
            continue
        try:
            r = json.loads(ln.decode("utf-8", "replace"))
        except ValueError:
            continue
        if isinstance(r, dict):
            out.append(r)
    return out, off + end


def words(r):
    """這一行裡本人自己打的字；不用列的回 None（只按選項、不是本人、系統代寫）。"""
    if not T.is_owner_line(r) or not r.get("id"):
        return None
    d = r.get("data") if isinstance(r.get("data"), dict) else {}
    if r.get("kind") == "chat":
        n = len(r["images"]) if isinstance(r.get("images"), list) else 0
        text = str(r.get("text") or "").strip()
        return text or ("（貼了 %d 張圖，沒有寫字）" % n if n else None)
    if r.get("kind") in ("decide", "doc"):
        bits = [str(d.get("note") or "").strip()]
        bits += [str(n or "").strip() for n in d.get("notes") or []] if isinstance(d.get("notes"), list) else []
        bits += [str(a.get("text") or "").strip() for a in d.get("answers") or [] if isinstance(a, dict)] if isinstance(d.get("answers"), list) else []
        return "\n".join(b for b in bits if b) or None
    return None


def said(r, text, item):
    s = {"at": str(r.get("at") or ""), "chat_id": r["id"], "quote": _one(text)[:200], "by": T._owner()[:40], "text": text[:TEXT_MAX],
         "src": {"kind": r.get("kind")}}
    if r.get("item"):
        s["src"]["item"] = r["item"]
        s["src"]["title"] = _one((item or {}).get("title"))[:120]
    if isinstance(r.get("images"), list) and r["images"]:
        s["images"] = len(r["images"])
    return s


def new_id(tasks):
    """不跟現有的撞號（console_lib.new_id 到毫秒，同一輪列好幾筆會一樣）。"""
    used = {t.get("id") for t in tasks if isinstance(t, dict)}
    while True:
        i = L.new_id("t")
        if i not in used:
            return i
        time.sleep(0.002)


def row(r, text, item, win):
    at = str(r.get("at") or L.now_ts())
    t = {"id": "", "title": _one(text)[:80], "msg": r["id"], "owner": "", "state": NEW, "eta": "", "note": "",
         "opened_at": at, "updated_at": at, "closed_at": None, "ask": True, "said": said(r, text, item)}
    if win:
        t["win"] = win
    return t


def _after(a, b):
    """a 不早於 b（都是 ISO 時間）；看不懂的當成不早於（寧可多列、不能漏）。"""
    x, y = T._ts(a), T._ts(b)
    return not (x and y) or x >= y


def _hidden(data, win):
    """下窗的原話不外顯、但上層專案的清單別頁看得到：這種只列有一句話，不抄原話。"""
    if not win:
        return False
    r = T.roles()
    if not any(isinstance(v, dict) for v in (r or {}).values()):   # 角色表這一刻讀不到：判斷不了上層是不是也不外顯，一律不抄
        return True
    priv = T.private_projects(r)
    home = next((T._norm(p["path"]) for p in L.site_projects() if "split" not in p and _same_dir(p["path"], data)), "")
    return T._norm(win) in priv and home not in priv


def _same_dir(project, data):
    try:
        return os.path.normcase(os.path.realpath(L.data_dir(project))) == os.path.normcase(os.path.realpath(data))
    except SystemExit:
        return False


def scan(data, tasks, mark):
    """掃新的本人訊息，改 tasks 與 mark（呼叫端拿著鎖、之後寫回）。回新增或換過字的那幾筆。"""
    off = mark.setdefault("off", {})
    fresh = []
    for win, d in windows(data):
        p = os.path.join(d, "chat.jsonl")
        if win not in off:   # 後來才開的窗：從 since 之後的算起
            off[win] = 0
        lines, off[win] = new_lines(p, off[win])
        fresh += [(win, r) for r in lines if _after(r.get("at"), mark.get("since"))]
    got = [(w, r, x) for w, r, x in ((w, r, words(r)) for w, r in fresh) if x]
    if not got:
        return []
    have = {t.get("msg") for t in tasks if isinstance(t, dict) and t.get("msg")} | set(mark.get("passed") or [])
    have |= {m for t in tasks if isinstance(t, dict) for m in t.get("old_msgs") or []}
    arch = {}
    if any(r["id"] not in have for _, r, _ in got):   # 已經收進歸檔的也不重列（只在有新訊息時才讀）
        for a in T.archive_read(data):
            arch[a["id"]] = a
            have |= {a.get("msg")} | set(a.get("old_msgs") or [])
    out = []
    for win, r, text in got:
        if r["id"] in have:
            continue
        have.add(r["id"])
        item = T.read_item(data, r["item"]) if r.get("item") else None
        linked = (item or {}).get("task")
        job = next((t for t in tasks if isinstance(t, dict) and t.get("id") == linked), None) or arch.get(linked) if linked else None
        if job and (job.get("state") != "done" or (job.get("closed_at") and _after(job["closed_at"], r.get("at")))):   # 留言之後才結案的，就是處理過了
            mark["passed"] = ((mark.get("passed") or []) + [r["id"]])[-500:]   # 記下來：那件工作之後結案了，重掃也不再列
            continue
        t = row(r, text, item, win)
        if _hidden(data, win):
            t["title"] = t["said"]["quote"] = "（下窗講的一句話，原話請到下窗看）"
            t["said"].pop("text", None)
            t["said"]["src"].pop("title", None)
        if not _after(r.get("at"), mark.get("live")):
            t["before"] = True
        old = next((x for x in tasks if r.get("item") and (r.get("data") or {}).get("correction") and isinstance(x, dict) and x.get("state") == NEW
                    and ((x.get("said") or {}).get("src") or {}).get("item") == r["item"]), None)
        if old is not None:   # 改答案：還沒人接的那一筆換成新的字
            old["old_msgs"] = ((old.get("old_msgs") or []) + [old.get("msg")])[-20:]
            old.update({k: t[k] for k in ("title", "msg", "said", "opened_at", "updated_at")})
            if not t.get("before"):
                old.pop("before", None)
            out.append(old)
            continue
        t["id"] = new_id(tasks)
        tasks.append(t)
        out.append(t)
    return out


def ingest(project, dry=False):
    """掃一次這個專案。回新列入的那幾筆。第一次只記「從現在開始」。下窗的專案由上層專案掃，這裡不做。"""
    if L.split_entry(project):
        return []
    data = L.data_dir(project)
    mp = os.path.join(data, MARK)
    with L.DataLock(data):
        mark = _read(mp, {})
        if not mark.get("since"):
            now = L.now_ts()
            if now[:10] == BACK_DAY:
                mark = {"since": BACK_FROM, "live": now, "off": {}}
            else:
                mark = {"since": now, "live": now, "off": {w: _whole(os.path.join(d, "chat.jsonl")) for w, d in windows(data)}}
                if not dry:
                    L.write_json(mp, mark)
                return []
        was = json.dumps(mark, sort_keys=True) if os.path.isfile(mp) else ""
        tasks = load_tasks(data)
        out = scan(data, tasks, mark)
        if not dry:
            for t in tasks if out else []:   # 剛列入的那句，格子已經拿去標停著了
                if isinstance(t, dict) and t.get("state") == "hold":
                    _hold_row(data, out, t, L.now_ts())
            if out:   # 先寫工作、再寫掃到哪裡：中途斷掉下次重掃，靠訊息編號不會重複
                L.write_json(os.path.join(data, "tasks.json"), tasks)
            if json.dumps(mark, sort_keys=True) != was:
                L.write_json(mp, mark)
    return out


def _whole(path):
    """檔案裡最後一個完整行的結尾位置。"""
    try:
        with open(path, "rb") as f:
            f.seek(0, os.SEEK_END)
            n = f.tell()
            while n > 0:
                k = min(65536, n)
                f.seek(n - k)
                i = f.read(k).rfind(b"\n")
                if i >= 0:
                    return n - k + i + 1
                n -= k
    except OSError:
        pass
    return 0


# ---------------- 沒人接：催主企劃 ----------------

def claim_due(tasks, now=None):
    """沒人接滿 CLAIM_MIN 分鐘、還沒催過的。"""
    now = now or time.time()
    out = []
    for t in tasks:
        if isinstance(t, dict) and t.get("state") == NEW and not t.get("claim_nudged_at") and not t.get("before"):
            d = T._ts(t.get("opened_at"))
            if d and now - d.timestamp() >= CLAIM_MIN * 60:
                out.append(t)
    return out


def claim_text(project, ts, why):
    me = T._owner()
    rows = "；".join("%s「%s」" % (t.get("id"), _one((t.get("said") or {}).get("quote") or t.get("title"))[:80]) for t in ts)
    return ("〔系統提醒〕%s 講的 %d 件事還沒有人接，%s：%s。要做就 python console_task.py %s update 編號 --owner 誰 --pane 格號 --note \"怎麼做\"；"
            "不用做就 python console_task.py %s skip 編號 --why \"原因\"。這一行是系統自動寫的，不是 %s 說的話。"
            % (me, len(ts), why, rows, project, project, me))


def _say(data, win, text, ids, op):
    """寫進那則話所在的那一窗（呼叫端拿著 data 的鎖）。"""
    rec = {"id": L.new_id("s"), "at": L.now_ts(), "from": "system", "who": "系統", "kind": "nudge", "text": text, "data": {"tasks": ids, "op": op}}
    d = dict(windows(data)).get(win or "", data)
    if d == data:
        L.append_line(data, "chat.jsonl", rec)
    else:
        with L.DataLock(d):
            L.append_line(d, "chat.jsonl", rec)


def claim_nudge(project, dry=False, now=None):
    """沒人接滿 10 分鐘的，在對話催主企劃一次（同一輪的幾件寫成一行）。回寫出去的字。"""
    if L.split_entry(project):
        return []
    data = L.data_dir(project)
    if not os.path.isfile(os.path.join(data, "tasks.json")):
        return []
    sent = []
    with L.DataLock(data):
        tasks = load_tasks(data)
        by = {}
        for t in claim_due(tasks, now):
            by.setdefault(t.get("win") or "", []).append(t)
        for win, ts in by.items():
            text = claim_text(project, ts, "已經超過 %d 分鐘，頁面標紅了" % CLAIM_MIN)
            sent.append(text)
            if dry:
                continue
            for t in ts:
                t["claim_nudged_at"] = L.now_ts()
            # 先記「催過」再寫對話：寫到一半斷掉寧可少催，不可以每分鐘一直催
            L.write_json(os.path.join(data, "tasks.json"), tasks)
            _say(data, win, text, [t["id"] for t in ts], "ask_claim")
    return sent


def poke(project, tid, who):
    """頁面按「現在就催主企劃」（api.py 先確認是簽章驗過的本人；上線前講的，本人按了也催）。回 (狀態碼, 內容)。"""
    data = L.data_dir(project)
    with L.DataLock(data):
        tasks = load_tasks(data)
        t = next((x for x in tasks if isinstance(x, dict) and x.get("id") == tid), None)
        if t is None or t.get("state") != NEW:
            return 409, {"error": "這件已經有人接了，請重新整理"}
        last = T._ts(t.get("claim_nudged_at"))
        if last and time.time() - last.timestamp() < POKE_GAP:
            return 429, {"error": "%s 剛催過，10 分鐘內不再催" % last.astimezone().strftime("%H:%M")}
        t["claim_nudged_at"] = L.now_ts()
        L.write_json(os.path.join(data, "tasks.json"), tasks)
        _say(data, t.get("win"), claim_text(project, [t], "%s在中控台按了「現在就催主企劃」" % ("" if who == "本機" else who + " ")), [tid], "ask_poke")
        return 200, {"ok": True, "claim_nudged_at": t["claim_nudged_at"]}


# ---------------- 接手（console_task.py 的 open、update、done 用） ----------------

def claim(project, t, now):
    """沒人接的那一筆有人接了：沒寫誰做就記主企劃。"""
    if t.get("state") == NEW:
        t["state"] = "doing"
    if not str(t.get("owner") or "").strip():
        t["owner"] = L.lead_name(project)
    t.pop("before", None)
    t["claimed_at"] = now
    ensure(t, now)


LAST = "你打勾"


def ensure(t, now):
    """規矩丁（總監 01-02）：本人講的話列進來的那幾列，最後一步一定是本人打勾，他打勾才結案。
    有人接手就要有步驟：沒設的給預設兩步「做」「本人:你打勾」，設了但最後不是本人打勾的補上。有改到回 True。"""
    if not t.get("ask") or t.get("skip") or t.get("state") in (NEW, "todo", "done"):
        return False
    steps = t.get("steps")
    if not steps:
        t["steps"] = [{"name": "做", "boss": False, "state": "doing", "at": t.get("claimed_at") or now}, {"name": LAST, "boss": True, "state": "todo"}]
        t["steps_auto"] = True   # 還沒人動過的預設步驟：可以整組換掉、可以拆件、可以標不用做
        return True
    if not steps[-1].get("boss"):
        steps.append({"name": LAST, "boss": True, "state": "todo"})
        return True
    return False


def hand_in(project, data, t, note, results, now):
    """ask 列下 done：不是結案，是交回，停在等本人打勾。結果先寫進去，停下來以後就不能改了。回要印的話。"""
    if t.get("state") == NEW:
        claim(project, t, now)
    ensure(t, now)
    guard(t, "結案")
    k = next((n for n, s in enumerate(t["steps"]) if not passed(s)), None)
    if k is None or k + 2 != len(t["steps"]):
        guard_done(t)
    if not results and not t.get("results") and not _one(note):
        raise T.TaskError("交回前要寫做了什麼：--result 種類:值，或 --note \"一句話\"（%s 看這個決定要不要打勾，交回後就不能改）" % T._owner())
    T.add_results(t, results or [])
    step(data, t, note, now)
    return "已交回，等 %s 打勾。他打勾才結案，退回就重做；這段時間標題、步驟、結果不能改" % T._owner()


def guard_skip(t):
    """「這句不用做」：交回之後、他退回過、或自己設過步驟的，不能再由格子標不用做。"""
    guard(t, "標不用做")
    if t.get("steps") and not t.get("steps_auto"):
        guard_done(t)


def take_open(tasks, t, now):
    """open --msg：那則話有沒人接的那一筆，就把新開的內容放進去，不多列一筆。回要用的那一筆（沒有就回 None）。"""
    old = next((x for x in tasks if t.get("msg") and isinstance(x, dict) and x.get("state") == NEW and x.get("msg") == t["msg"]), None)
    if old is None:
        return None
    keep = {k: old[k] for k in ("id", "said", "opened_at", "ask", "win", "part", "claim_nudged_at", "old_msgs") if k in old}
    old.clear()
    old.update(t)
    old.update(keep, claimed_at=now)
    return old


def skip(t, why, pane, now):
    """「這句不用做」：結案並記原因（本人可以在頁面按「這句要做」）。"""
    why = _one(why)[:300]
    if not why:
        raise T.TaskError("要寫為什麼不用做（--why）")
    if t.get("state") == "done":
        raise T.TaskError("這筆已經結案")
    if not t.get("ask"):
        raise T.TaskError("只有 %s 講的話自動列入的那幾筆可以標這句不用做；別的請用 done" % T._owner())
    t.pop("before", None)
    by = pane if T.PANE_RE.match(pane or "") else "本機"
    t.update(state="done", closed_at=now, updated_at=now, done_by=by, done_by_claimed=True, skip={"at": now, "by": by, "why": why})
    T.add_note(t, "這句不用做：" + why, now)


# ---------------- 每分鐘那一輪（console_nudge.py 呼叫） ----------------

def run(project, dry=False, now=None):
    """回要印的那幾行。哪一步出錯都只印到 stderr，不擋後面原本的提醒。"""
    out = []
    try:
        new = ingest(project, dry)
        if new:
            out.append("（新列入，還沒人接）" + "、".join(t["id"] for t in new))
        out += claim_nudge(project, dry, now)
        got = sync_cards(project, dry)
        if got:
            out.append("（卡上回了，套到步驟）" + "、".join(got))
    except Exception as e:  # noqa: BLE001
        sys.stderr.write("你交辦的事沒掃成（%s）：%s %s\n" % (project, type(e).__name__, re.sub(r"\s+", " ", str(e))[:200]))
    return out


# ---------------- 第二段（01-02）：拆件、停著、步驟與本人打勾、退回、跟卡片同步、複查、總覽 ----------------
# 打勾與退回只有兩個入口：mods/tasks/api.py（本人登入、簽章驗過才呼叫得到）、和本人在卡片上的回覆（answered_sig＝ok）。
# 指令列沒有打勾的指令；停在等打勾時，step、done、update --state 都擋下。

STEP_MAX = 12
BOSS_MARK = re.compile(r"^(?:本人|你)\s*[:：]\s*")
NO_WORDS = re.compile(r"^(?!不要再?(?:改|修|動|重做))(退回|不行|不要|要改|重做|先不)")   # 選項這樣開頭＝退回；「不要再改」這種兩邊都不算
TELL_TRIES = 3


def passed(s):
    """這一步過了沒。要本人打勾的那一步，只認打勾的紀錄（tick，只有 tick() 會寫），不看狀態字。"""
    return s.get("state") == "ok" and (not s.get("boss") or bool(s.get("tick")))


def waiting_step(t):
    """停在第幾步等本人打勾（0 起算）：前面都過了、輪到的那一步要本人打勾。直接從步驟算，不看別的標記，停著、排定、改過步驟都一樣。"""
    steps = [s for s in t.get("steps") or [] if isinstance(s, dict)]
    i = next((k for k, s in enumerate(steps) if not passed(s)), None)
    return i if i is not None and steps[i].get("boss") else None


def unticked(t):
    """還沒打勾的「要本人打勾」步驟名稱（同名的有幾步就列幾個）。"""
    left = [s.get("name") for s in t.get("steps") or [] if isinstance(s, dict) and s.get("boss") and not passed(s)]
    if t.get("ask") and not left and not ((t.get("steps") or [{}])[-1].get("boss")):   # 還沒寫進步驟的也一樣：最後要本人打勾
        left = [LAST]
    return left


def guard(t, what):
    """格子要往下走之前：還在等本人打勾就擋下。"""
    i = waiting_step(t)
    if i is not None:
        raise T.TaskError("這件停在第 %d 步「%s」等 %s 打勾，不能%s。打勾只有本人在中控台按才算；要給本人看的東西用 console_show.py --task %s 送卡"
                          % (i + 1, t["steps"][i]["name"], T._owner(), what, t.get("id")))


def guard_done(t):
    guard(t, "結案")
    left = unticked(t)
    if left:
        raise T.TaskError("還有要 %s 打勾的步驟沒過（%s），不能結案。一步一步用 step 往下做" % (T._owner(), "、".join(left)))


# 三條規矩（總監 01-02 第四輪後定）：
#   甲 打勾只代表可以往下一步，不算「本人確認過」；綠勾只走原本的確認
#   乙 打勾卡只能在停到那一步之後送，卡上自動列出他要同意的東西（工作、步驟、結果）
#   丙 等他打勾時，他看到的東西不能變；一張打勾卡只能用一次，打勾或退回之後不再綁到任何一步
def seal(t):
    """他要同意的東西的指紋：標題、全部步驟、結果。停到打勾那一步時記下來，之後對不上就重新等、舊卡不算。"""
    return hashlib.sha256(json.dumps([t.get("title"), [[s.get("name"), bool(s.get("boss"))] for s in t.get("steps") or []], t.get("results") or []],
                                     ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()[:20]


def cards_on():
    """卡片打勾的開關：總監 data 的 asks_cards.json {"on": false} 就關，只剩在清單上打勾、退回，其他照常。沒有這個檔＝開；讀不懂＝關。"""
    try:
        p = os.path.join(L.data_dir(T.DIRECTOR), "asks_cards.json")
        if not os.path.exists(p):
            return True
        with open(p, encoding="utf-8") as f:
            return json.load(f).get("on") is True
    except (Exception, SystemExit):  # noqa: BLE001
        return False


DOC_FILES, DOC_BYTES = 300, 100 * 1024 * 1024   # 打勾用的文件連同它用到的檔，最多幾個、多大；超過就不能當打勾卡
DOC_TEXT = (".html", ".htm", ".css", ".js", ".mjs", ".json", ".svg")
DOC_EXT = re.compile(r"""\.(?:png|jpe?g|webp|gif|svg|avif|bmp|ico|mp4|webm|mov|mp3|ogg|wav|m4a|css|m?js|json|html?|woff2?|ttf|glb|gltf|wasm|txt|md|csv|pdf)(?=[?#"'`)\s,>&\\]|$)""", re.I)
DOC_FRAME = re.compile(r"""<(?:iframe|frame|embed|object)\b[^>]*?\s(?:src|data)\s*=\s*("[^"]*"|'[^']*'|[^\s>]+)""", re.I)


def _doc_place(r, sure):
    """一個引用指到網站根底下哪裡：先把 .. 化簡再判斷。回化簡後的寫法（/ 開頭＝從網站根算）；別的網域、不是檔的回 None。
    相對路徑或我們自己網域的，化簡後對不到一個可以比對的位置（怪字、埠號、雙斜線、超出網站根）就丟 TaskError，不略過。
    sure=False 是從副檔名往回猜的開頭，不一定真的是引用：怪字、雙斜線不報錯（那種名字在硬碟上不可能有檔）。"""
    import html
    import posixpath
    from urllib.parse import unquote
    import console_checks as CK
    r = unquote(re.split(r"[?#]", html.unescape(r).strip())[0]).replace("\\", "/")

    def bad(why):
        raise T.TaskError("這份文件裡有一個引用對不到可以比對的位置（%s），不能當打勾卡：%s。改成一般的相對路徑，或改用問題卡（--ask）" % (why, r[:80]))
    m = re.match(r"(?i)(?:https?:)?/{2,}([^/]*)(.*)", r, re.S)
    if m:
        host = m.group(1).lower()
        name = re.sub(r":\d*$", "", host.rsplit("@", 1)[-1]).rstrip(".")
        if not name or not (name.endswith(CK._OWN_HOSTS[0]) or name.startswith(CK._OWN_HOSTS[1])):
            return None
        if host != name:
            bad("網址帶埠號或帳號")
        if "//" in m.group(2):
            bad("網址裡有雙斜線")
        r = m.group(2) or "/"
    elif re.match(r"(?i)https?:", r):
        return bad("網址寫得不完整") if sure else None
    elif re.match(r"(?i)[a-z][a-z0-9+.-]*:", r):
        return None
    if not r:
        return None
    top = r.startswith("/")
    p = posixpath.normpath(r.lstrip("/") or ".")
    if top and p.split("/")[0] == "..":
        bad("超出網站根")
    if re.search(r'[<>:"|*?\x00-\x1f]', p):
        return bad("檔名有不能用的字") if sure else None
    if sure and "//" in r:
        bad("路徑裡有雙斜線")
    return ("/" if top else "") + p


def _doc_refs(text):
    """一份網頁、樣式或程式裡提到的本機檔：{化簡過的寫法: 是不是整頁嵌進來的}。
    從副檔名往回找開頭，每一種可能的開頭都算（檔名可以有空白、括號）；猜錯的對不到檔，不影響。"""
    import html
    out = {}

    def put(r, sure=False, frame=False):
        p = _doc_place(r, sure)
        if p:
            out[p] = out.get(p, False) or frame
    plain = re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m.group(1), 16)), html.unescape(text)).replace("\\/", "/")
    for t in {text, plain}:
        for m in DOC_EXT.finditer(t):
            w = t[max(0, m.start() - 300):m.end()]
            w = w[w.rfind("\n") + 1:]
            end = re.match(r"""(?:[?#][^"'`)\s>]*)?\\?(["'`)\s>])""", t[m.end():m.end() + 300])   # 收尾的字：引號配引號、括號配 url(、沒有引號的配 屬性=
            end = end.group(1) if end else ""
            k = w.rfind(end) if end and end in "\"'`" else w.rfind("(") if end == ")" else w.rfind("=")
            tight = k if k >= 0 and (end and end in "\"'`" or end == ")" and w[:k].lower().endswith("url") or end and end not in ")\"'`" and re.search(r"[\w-]\s*$", w[:k]) and not re.search(r"[\s\"'`]", w[k + 1:])) else -1
            for c in "\"'`(=,> \t;":
                k = w.rfind(c)
                if k >= 0 or c == "\"":
                    put(w[k + 1:], k >= 0 and k == tight)
                    put(re.sub(r"\\(.)", r"\1", w[k + 1:]))
        for m in DOC_FRAME.finditer(t):
            put(m.group(1).strip("\"'"), True, True)
    return out


def _doc_files(url):
    """文件卡給他看的全部本機檔 {相對網站根的路徑: 內容或 None}：主檔、主檔那個資料夾底下全部的檔，加上它們引用到資料夾外的檔。
    引用到但不在的也記（之後補上去就是變了）。對不到本機、放在共用的資料夾、太多太大，都丟 TaskError。
    專案資料夾在正式站是連到別處的捷徑：路徑一律換回網站根底下的寫法再比（L.safe_real）。"""
    import console_checks as CK
    try:
        main = CK.check_doc_exists("", url)
    except (Exception, SystemExit):  # noqa: BLE001
        main = None
    if not main:
        raise T.TaskError("打勾卡的文件和圖片要是這個網站裡的檔，而且檔要在（外面的網址換了內容看不出來）")
    root = os.path.realpath(L.remote_root())
    real = lambda p: L.safe_real(os.path.normpath(p), root)  # noqa: E731
    inroot = lambda p: os.path.normcase(p).startswith(os.path.normcase(root) + os.sep)  # noqa: E731
    rel = lambda p: os.path.relpath(p, root).replace(os.sep, "/")  # noqa: E731
    main = real(main)
    if not inroot(main):
        raise T.TaskError("這份文件實際放在網站以外的地方，比對不了有沒有被換過，不能當打勾卡。改用問題卡（--ask）")
    folder = os.path.dirname(main)
    homes = {T._norm(p["path"]) for p in L.site_projects()}
    if rel(folder) in {".", "文件"} | homes | {h + "/文件" for h in homes}:
        raise T.TaskError("打勾用的文件要放在自己的資料夾（例 文件/這份的名字/index.html），不能直接放在大家共用的那一層：別的檔一動，他按的就會不算。或改用問題卡")
    todo = [(main, True, folder)]
    for d, ds, fs in os.walk(folder):
        ds.sort()
        for x in ds + fs:
            if os.path.normcase(real(os.path.join(d, x))) != os.path.normcase(os.path.join(d, x)):
                raise T.TaskError("這份文件的資料夾裡有連到別處的捷徑，比對不了，不能當打勾卡：%s" % x)
        todo += [(os.path.join(d, f), True, folder) for f in sorted(fs)]
        if len(todo) > DOC_FILES * 2:
            break
    out, size, seen = {}, 0, set()
    while todo:
        p, follow, base = todo.pop()   # follow：裡面再用到的檔也要算；base：裡面的程式寫的路徑從哪個資料夾算起
        was, p = os.path.normpath(p), real(p)
        if inroot(was) and not inroot(p):
            if not os.path.isfile(was):
                out.setdefault(rel(was), None)
                continue
            raise T.TaskError("這份文件用到的檔經過沒登記的捷徑，比對不了有沒有被換過，不能當打勾卡：%s。改用問題卡（--ask）" % rel(was))
        k = rel(p) if inroot(p) else None
        if k is None or (k, base) in seen or (k in out and not follow):
            continue
        if not os.path.isfile(p):
            out[k] = None
        else:
            if k not in out:
                size += os.path.getsize(p)
            if sum(1 for v in out.values() if v) >= DOC_FILES + (k in out) or size > DOC_BYTES or len(out) > 20000:
                raise T.TaskError("這份文件連同用到的檔超過 %d 個或 %d MB，不能當打勾卡。改用問題卡（--ask），或請 %s 在清單上打勾" % (DOC_FILES, DOC_BYTES // 1024 // 1024, T._owner()))
            with open(p, "rb") as f:
                b = f.read()
            out[k] = hashlib.sha256(b).hexdigest()
            ext = os.path.splitext(p)[1].lower()
            if ext not in DOC_TEXT or not (follow or ext in (".css", ".js", ".mjs")):   # 連到別份文件的，只看那一頁本身
                continue
            seen.add((k, base))
            here = os.path.dirname(p)
            if ext in (".html", ".htm"):
                base = here
            for r, frame in sorted(_doc_refs(b.decode("utf-8", "replace")).items()):
                up = len(re.match(r"(?:\.\.(?:/|$))*", r).group(0).rstrip("/").split("/")) if r.startswith("..") else 0
                if up > min(len(rel(d).split("/")) for d in (here, base)):
                    raise T.TaskError("這份文件裡有一個引用對不到可以比對的位置（超出網站根），不能當打勾卡：%s。改成一般的相對路徑，或改用問題卡（--ask）" % r[:80])
                for x in [os.path.join(root, r.lstrip("/"))] if r.startswith("/") else [os.path.join(d, r) for d in sorted({here, base})]:
                    todo.append((os.path.join(x, "index.html") if frame and os.path.isdir(x) else x, frame, base))
    if not out.get(rel(main)):
        raise T.TaskError("這份文件的主檔沒有比對到，不能當打勾卡。改用問題卡（--ask）")
    return out


def files_sig(it):
    """卡上給他看的文件（連同用到的檔）和圖片的指紋。對不上本機檔、或文件不合規矩，丟 TaskError。"""
    import console_checks as CK
    h = hashlib.sha256()
    if it.get("url"):
        h.update(json.dumps(_doc_files(it["url"]), sort_keys=True).encode("utf-8"))
    for u in [x.get("src") for x in it.get("images") or [] if isinstance(x, dict)] + list(it.get("option_images") or []):
        if not u:
            continue
        try:
            with open(CK.check_doc_exists("", u), "rb") as f:
                h.update(hashlib.sha256(f.read()).digest())
        except (Exception, SystemExit):  # noqa: BLE001
            raise T.TaskError("打勾卡的圖片要是這個網站裡的檔，而且檔要在")
    return h.hexdigest()[:20]


def _gate(t, i, now):
    """停在第 i 步等本人打勾：記下他要同意的內容。內容跟先前記的不一樣，先前那張卡就不算這一步的。停著、排定的只記停在哪，狀態不動。"""
    s, sig = t["steps"][i], seal(t)
    if s.get("seal") != sig:
        s.pop("item", None)
    s.update(state="wait", at=now, seal=sig)
    t["step_wait"] = i
    if t.get("state") not in ("hold", "scheduled"):
        t["state"] = "waiting_zhi"
        T.mark_waiting(t, now)


def _fresh(data, t, now, later):
    """輪到本人打勾，但還沒停好、或內容變了（照理改不了，這是最後一道）：重新停一次。有動到回 True，這時先前的打勾卡與舊頁面都不算。"""
    i = waiting_step(t)
    if i is None or t.get("state") == "done":
        return False
    s = t["steps"][i]
    if t.get("step_wait") == i and s.get("state") == "wait" and s.get("seal") == seal(t) and t.get("state") in ("waiting_zhi", "replied", "hold", "scheduled"):
        return False
    had = s.get("item")
    _gate(t, i, now)
    if had and not s.get("item"):
        T.add_note(t, "等打勾時內容變了，先前的打勾卡 %s 不算" % had, now)
        _tell(later, data, t, "%s 等 %s 打勾的內容變了，先前那張打勾卡 %s 不算了，請再送一張。" % (_head(t, i), T._owner(), had), "step_note", now)
    return True


def _move(data, t, i, now):
    """走到第 i 步（前面的都好了）：要打勾的就停下來等本人，其他就開始做；沒有下一步回 False。"""
    steps = t["steps"]
    t.pop("step_wait", None)
    if i < len(steps) and steps[i].get("boss"):
        _gate(t, i, now)
        return True
    t.pop("waiting_item", None)
    if i >= len(steps):
        return False
    steps[i].update(state="doing", at=now)
    t["state"] = "doing"
    T.mark_waiting(t, now)
    return True


def _keep_order(old, new):
    """改步驟不能繞過打勾：還沒打勾的一步都不能少（同名的照數量算），原本排在它後面的事也不能搬到它前面。"""
    seen = {}
    for p, s in enumerate(old):
        if not s.get("boss"):
            continue
        n = seen[s["name"]] = seen.get(s["name"], 0) + 1
        spots = [q for q, x in enumerate(new) if x["boss"] and x["name"] == s["name"]]
        if len(spots) < n:
            raise T.TaskError("「%s」還沒有本人打勾，不能把這一步拿掉" % s["name"])
        before = {x["name"] for x in old[:p] if not x.get("boss")}
        known = {x["name"] for x in old}
        ahead = [x["name"] for x in new[:spots[n - 1]] if not x["boss"] and x["name"] not in known]
        gone = {x["name"] for x in old[p + 1:] if not x.get("boss")} - {x["name"] for x in new[spots[n - 1]:] if not x["boss"]} - before
        if ahead and gone:   # 後面少了一步、前面多了一步：看起來是改名搬到前面
            raise T.TaskError("「%s」打勾之後的「%s」不見了，前面又多了「%s」：打勾後面的事不能搬到前面先做。要補步驟，後面的請照原樣留著"
                              % (s["name"], "、".join(sorted(gone)), ahead[0]))
        late = {x["name"] for x in old[p + 1:] if not x.get("boss")} - before
        moved = [x["name"] for x in new[:spots[n - 1]] if not x["boss"] and x["name"] in late]
        if moved:
            raise T.TaskError("「%s」排在「%s」打勾之後，不能搬到前面先做" % (moved[0], s["name"]))


def set_steps(project, data, t, names, now):
    """設步驟。已經做完、打過勾的不能改；還沒打勾的「要本人打勾」步驟不能拿掉、也不能往後挪。"""
    if t.get("state") == "done":
        raise T.TaskError("這筆已經結案")
    guard(t, "改步驟")
    new = []
    for n in names:
        n = _one(n)
        boss = bool(BOSS_MARK.match(n))
        n = BOSS_MARK.sub("", n)[:40]
        if not n:
            raise T.TaskError("步驟名稱是空的")
        new.append({"name": n, "boss": boss, "state": "todo"})
    if not new or len(new) > STEP_MAX:
        raise T.TaskError("步驟要 1 到 %d 步" % STEP_MAX)
    if t.get("ask") and not new[-1]["boss"]:
        new.append({"name": LAST, "boss": True, "state": "todo"})
    old = [] if t.pop("steps_auto", None) else [s for s in t.get("steps") or [] if isinstance(s, dict)]
    k = next((n for n, s in enumerate(old) if not passed(s)), len(old))   # 前 k 步過了
    for n, s in enumerate(old[:k]):
        if n >= len(new) or (new[n]["name"], new[n]["boss"]) != (s.get("name"), bool(s.get("boss"))):
            raise T.TaskError("前 %d 步已經做完，要照原樣寫在最前面：%s" % (k, "、".join(("本人:" if x.get("boss") else "") + str(x.get("name")) for x in old[:k])))
        new[n] = s
    _keep_order(old[k:], new[k:])
    if not k and new[0]["boss"]:
        raise T.TaskError("第一步不能就是本人打勾：先寫要做什麼，做完才給本人打勾")
    was = old[k] if k < len(old) else None
    t["steps"] = new
    t.pop("step_wait", None)
    if t.get("state") == NEW:
        claim(project, t, now)
    t["updated_at"] = now
    if k >= len(new):
        return
    if new[k]["boss"]:
        _gate(t, k, now)
    elif was and not was.get("boss") and was.get("name") == new[k]["name"]:
        new[k] = dict(was)
    elif t.get("state") in ("doing", "replied", "blocked"):
        _move(data, t, k, now)
    else:   # 正在等本人回別的卡、停著、排定：只記做到哪，狀態不動
        new[k].update(state="doing", at=now)


def step(data, t, note, now, results=None):
    """格子：現在這一步做完了，往下一步。下一步要本人打勾就停下來；輪到的那一步要本人打勾，一律不能由格子標成做完。回一句現在的狀況。"""
    if t.get("state") in ("done", "hold"):
        raise T.TaskError("這筆%s" % ("已經結案" if t.get("state") == "done" else "停著，先用 update --state doing 恢復"))
    guard(t, "往下一步")
    ensure(t, now)
    steps = t.get("steps") or []
    if not steps:
        raise T.TaskError("這件還沒設步驟：先用 steps %s --step \"名稱\" …" % t.get("id"))
    i = next((k for k, s in enumerate(steps) if not passed(s)), None)
    if i is None:
        raise T.TaskError("步驟都做完了，用 done 結案")
    if steps[i].get("boss"):   # guard 已經擋過；再擋一道
        raise T.TaskError("第 %d 步「%s」只有 %s 能打勾" % (i + 1, steps[i]["name"], T._owner()))
    T.add_results(t, results or [])   # 停到打勾之前先寫進去，停下來就不能改了
    steps[i].update(state="ok", at=now)
    for x in ("redo", "note"):
        steps[i].pop(x, None)
    if _one(note):
        steps[i]["note"] = _one(note)[:500]   # 沒填結果時，打勾卡上寫這句
    T.add_note(t, note or "第 %d 步「%s」做完" % (i + 1, steps[i]["name"]), now)
    t["updated_at"] = now
    if t.get("state") == "scheduled":
        t["state"] = "doing"
    if not _move(data, t, i + 1, now):
        t["state"] = "doing"
        return "步驟都做完了，用 done 結案（加 --result 寫結果在哪）"
    nx = steps[i + 1]
    if nx.get("boss"):
        return "停在第 %d 步「%s」，等 %s 打勾。這段時間標題、步驟、結果都不能改。現在可以送打勾卡：console_show.py --task %s 加 --tick-option 或 --tick-pass" \
            % (i + 2, nx["name"], T._owner(), t.get("id"))
    return "現在做第 %d 步「%s」" % (i + 2, nx["name"])


def flush(later):
    """tasks.json 存好之後呼叫（還拿著鎖），把這一次的通知寫進對話。later 是這一次自己的清單，不跟別案共用。"""
    for data, t, rec in later:
        L.append_window(data, task=t, rec=rec)
    later.clear()


def _tell(later, data, t, text, op, now):
    """本人打勾、退回、改答案：寫進對話（主企劃的監看收得到），有格號的另外由每分鐘那一輪送進那一格。先放進 later，等 tasks.json 存好才寫。"""
    text += "這一行是系統自動寫的，不是 %s 打的。" % T._owner()
    later.append((data, dict(t), {"id": L.new_id("s"), "at": now, "from": "system", "who": "系統", "kind": "nudge", "text": "〔你交辦的事〕" + text,
                                  "data": {"task": t.get("id"), "op": op, "owner": t.get("owner") or "主企劃"}}))
    if t.get("pane") and T.PANE_RE.match(str(t["pane"])):
        t["tell"] = {"at": now, "text": "[你交辦的事] " + text, "tries": 0}


def _head(t, i):
    return "工作 %s「%s」第 %d 步「%s」" % (t.get("id"), _one(t.get("title"))[:60], i + 1, t["steps"][i]["name"])


def _need(t, i):
    w = waiting_step(t)
    if t.get("state") == "done" or w is None or w != i:
        raise T.TaskError("這一步已經按過，或現在不是在等你打勾，請重新整理")


def tick(project, data, t, i, who, now, later, via="list", item="", extra=""):
    """本人打勾，往下一步。呼叫端先確認真的是本人（簽章驗過）。最後一步打完就結案。回現在的狀態。"""
    _need(t, i)
    s = t["steps"][i]
    t.pop("hold", None)
    card = item or s.get("item") or ""
    if via == "list" and card:
        T.close_item(data, card, "本人在清單打勾", now)
    s.update(state="ok", at=now, tick=dict({"at": now, "via": via, "title": t.get("title"), "seal": s.get("seal")}, **({"item": card} if card else {})))
    T.add_note(t, "%s 打勾：第 %d 步「%s」%s" % (who, i + 1, s["name"], "；" + extra if extra else ""), now)
    head = _head(t, i)
    t["updated_at"] = now
    t.pop("waiting_item", None)
    t["state"] = "doing"
    cmd = "python %s %s" % (os.path.join(HERE, "console_task.py"), project)
    say = "%s 打勾了：%s%s。" % (who, head, "（%s）" % extra if extra else "")
    if _move(data, t, i + 1, now):
        nx = t["steps"][i + 1]
        say += "接著也要本人打勾：第 %d 步「%s」。" % (i + 2, nx["name"]) if nx.get("boss") else \
            "接著做第 %d 步「%s」，做完用 %s step %s --note \"進度\"。" % (i + 2, nx["name"], cmd, t.get("id"))
    else:
        t.update(state="done", closed_at=now, done_by=who)
        T.mark_waiting(t, now)
        say += "這件全部做完，已經結案。" + ("" if t.get("results") else "結果還沒填，用 update %s --result 補上。" % t.get("id"))   # 不寫 verified：打勾不是確認結果
    _tell(later, data, t, say, "step_tick", now)
    if t["state"] == "done":
        T.archive_append(data, t)
    return t["state"]


def _rewind(t, i):
    """從等打勾的第 i 步退到前一個要做的步驟，綁的卡、打過的勾都清掉。回是第幾步。"""
    steps = t["steps"]
    t.pop("steps_auto", None)
    j = next((k for k in range(i - 1, -1, -1) if not steps[k].get("boss")), 0)
    for k in range(j, i + 1):
        steps[k].update(state="todo")
        for x in ("item", "tick", "seal"):
            steps[k].pop(x, None)
    steps[j]["redo"] = True
    return j


def back(data, t, why, now):
    """格子把等打勾的這一步收回去重做。只有他已經在卡上回過話（不是打勾也不是退回）才行，只能往回；那張打勾卡作廢，重做完再送新的。"""
    i, why = waiting_step(t), _one(why)[:300]
    if i is None:
        raise T.TaskError("這件現在不是在等 %s 打勾，不用收回" % T._owner())
    if not why:
        raise T.TaskError("要寫為什麼收回（--why）")
    s = t["steps"][i]
    bound = T.read_item(data, s["item"]) if s.get("item") else None
    it = bound or (T.read_item(data, t["replied_item"]) if t.get("replied_item") else None)
    if (t.get("state") != "replied" or not it or it.get("status") != "answered" or it.get("answered_sig") != "ok" or it.get("task") != t.get("id")
            or not T._ts(it.get("answered_at")) or not _after(it["answered_at"], s.get("at"))):
        raise T.TaskError("%s 還沒在這一步的卡上回話，不能收回。等他回，他也可以直接退回" % T._owner())
    if bound:
        bound.update(status="closed", closed_at=now, closed_by="做的格子收回重做", closed_note="內容已更新，請看新卡", closed_after_answer=True, updated=now)
        L.write_json(os.path.join(L.item_data(data, bound["id"]) or data, "items", bound["id"] + ".json"), bound)
    j = _rewind(t, i)
    t["state"] = "doing"
    _move(data, t, j, now)
    t["updated_at"] = now
    T.add_note(t, "照 %s 的回覆收回重做：%s" % (T._owner(), why), now)
    return "已收回，現在重做第 %d 步「%s」。做完再交回，送新的打勾卡" % (j + 1, t["steps"][j]["name"])


def reject(project, data, t, i, why, who, now, later, via="list", item=""):
    """本人退回：回到前一個要做的步驟重做，他寫的那句進進度、通知做的那一格。"""
    _need(t, i)
    why = _one(why)[:500]
    steps = t["steps"]
    t.pop("hold", None)
    card = item or steps[i].get("item") or ""
    if via == "list" and card:
        T.close_item(data, card, "本人在清單退回" + ("：" + why if why else ""), now)
    head = _head(t, i)
    j = _rewind(t, i)
    steps[j]["backs"] = ((steps[j].get("backs") or []) + [dict({"at": now, "why": why}, **({"item": card} if card else {}))])[-20:]
    t["state"] = "doing"
    _move(data, t, j, now)
    t["updated_at"] = now
    T.add_note(t, "%s 退回：%s" % (who, "「%s」" % why if why else "沒寫原因"), now)
    _tell(later, data, t, "%s 退回了：%s。%s回到第 %d 步「%s」重做，做完用 python %s %s step %s --note \"改了什麼\"。"
          % (who, head, "原因：「%s」。" % why if why else "沒寫原因。", j + 1, steps[j]["name"], os.path.join(HERE, "console_task.py"), project, t.get("id")), "step_reject", now)
    return t["state"]


def verdict(it):
    """本人在卡上的回覆算什麼：("tick"／"reject"／"note", 那句話)。還沒回、或不是簽章驗過的本人回的，回 None。
    猜錯等於替本人打勾，所以猜不準就是 note，兩邊都不算（總監 01-02 定）：
      tick   選了送卡時指定的那一個選項（--tick-option，或文件卡的 --tick-pass；一字不差，卡上有標明）
      reject 文件卡按要改；或選了 NO_WORDS 開頭的選項
      note   其他全部：沒指定打勾選項、只留言、只按看完了、審圖、選圖、一張卡好幾題"""
    if not it or it.get("status") != "answered" or it.get("answered_sig") != "ok":
        return None
    text = T.answer_text(it)
    if it.get("type") not in ("ask", "doc"):
        return "note", text
    pick, note = _one(it.get("choice_text")), _one(it.get("choice_note") or it.get("comment"))
    if pick:
        if it.get("tick_option") and pick == _one(it["tick_option"]):
            return "tick", text
        return ("reject", note or pick) if NO_WORDS.match(pick) else ("note", text)
    if it["type"] == "doc" and it.get("verdict") == "revise":
        return "reject", note
    return "note", text


def _card_ok(t, i, it):
    """這張卡能不能替第 i 步打勾。可以回空字串，不行回原因。"""
    f, s = it.get("tick_for") or {}, t["steps"][i]
    if not cards_on():
        return "卡片打勾目前關著，要請他在清單上按"
    if it.get("task") != t.get("id") or f.get("step") != i or f.get("name") != s.get("name") or not f.get("seal") or f["seal"] != s.get("seal") or s["seal"] != seal(t):
        return "這張卡不是給現在這一步、這份內容的"
    try:
        same = f.get("files") == files_sig(it)
    except T.TaskError:
        same = False
    if not same:
        return "卡上的文件、或它用到的圖和程式，在送出後被換過"
    return ""


def _settle(project, data, t, now, later):
    """一件工作：打勾卡上的新回覆套到步驟；用過的卡他又改答案，只提醒做的格子。有改到回 True。"""
    fixed = ensure(t, now)
    if not t.get("steps"):
        return False
    changed = t.get("state") not in ("hold", "scheduled") and _fresh(data, t, now, later)   # 排定的時間到了變成做中之類：輪到本人打勾就照停
    i = waiting_step(t) if t.get("state") not in ("done", "hold", "scheduled") else None
    seen = t.get("card_seen") if isinstance(t.get("card_seen"), dict) else {}
    iid = t["steps"][i].get("item") if i is not None else None
    it = T.read_item(data, iid) if iid else None
    v = verdict(it)
    if v and seen.get(iid) != it.get("answered_at"):
        t["card_seen"] = dict(list(seen.items())[-30:], **{iid: it.get("answered_at")})
        t["synced_item"] = iid   # console_nudge 原本那套「已回覆」不要再記一次
        why = _card_ok(t, i, it) if v[0] != "note" else ""
        if v[0] == "tick" and not why:
            tick(project, data, t, i, T._owner(), now, later, "card", iid, v[1])
        elif v[0] == "reject" and not why:
            reject(project, data, t, i, v[1], T._owner(), now, later, "card", iid)
        else:   # 那一步照舊等打勾；等做的格子接手，再送一張講清楚的卡
            why = "（%s）" % why if why else ""
            t.update(state="replied", updated_at=now, replied_item=iid)
            T.mark_waiting(t, now)
            T.add_note(t, "%s 在卡上回了，不算打勾也不算退回%s：%s" % (T._owner(), why, v[1]), now)
            _tell(later, data, t, "%s 在卡上回了話，不算打勾也不算退回%s：%s：%s。還不能往下一步：要改內容先用 console_task.py 的 back 這個編號 --why \"原因\" 收回重做；改好或問清楚，再用 console_show.py --task %s "
                  "送一張打勾卡（--tick-option 或 --tick-pass）。" % (T._owner(), why, _head(t, i), v[1][:300], t.get("id")), "step_note", now)
        return True
    for c, at in list(seen.items()):
        if c == iid:
            continue
        it = T.read_item(data, c)
        v = verdict(it)
        if v and it.get("answered_at") != at:   # 用過的卡他改了答案：步驟不動，提醒做的格子
            t["card_seen"][c] = it.get("answered_at")
            T.add_note(t, "%s 改了先前那張卡的答案：%s" % (T._owner(), v[1]), now)
            _tell(later, data, t, "%s 改了先前那張卡的答案：工作 %s「%s」，卡 %s，現在是：%s。那張卡已經用過，步驟沒有跟著動；請先停下來照新的答案處理，不確定就送卡問。"
                  % (T._owner(), t.get("id"), _one(t.get("title"))[:60], c, v[1][:300]), "step_changed", now)
            changed = True
    return changed or fixed


def settle(project, data, tasks, now, later):
    """卡片跟清單同步：停在打勾那一步送的卡，本人在卡上回了，就等於在清單打勾或退回。回改到的那幾筆。"""
    return [t for t in tasks if isinstance(t, dict) and _settle(project, data, t, now, later)]


TICK_TAG = "（選這個＝打勾，往下一步）"
NOT_TICK = re.compile(r"^[不未沒無否別]")


def tick_option(data, t, item, pick):
    """console_show.py --tick-option／--tick-pass：這張是打勾卡，pick 是選了就算打勾的選項。改好 item，回提醒的話；不合規矩就不送。
    只有停在等打勾時能送；卡上寫明選哪個＝打勾，並列出他要同意的工作、步驟、結果。他還沒回的卡不撤，所以一次只准一張。"""
    options, pick = list(item.get("options") or []), _one(pick)
    i = waiting_step(t)
    if not pick:
        return "" if i is None else "提醒：這件停在第 %d 步「%s」等打勾，但這張不是打勾卡，%s 怎麼回都不會往下一步。要給本人打勾，用 --tick-option \"選項\"（文件卡也可以用 --tick-pass）" \
            % (i + 1, t["steps"][i]["name"], T._owner())
    if not cards_on():
        raise T.TaskError("卡片打勾目前關著：請 %s 在清單上打勾；有東西要給他看就送一般的卡（不帶 --tick-option、--tick-pass）" % T._owner())
    hit = [k for k, o in enumerate(options) if _one(o) == pick]
    if len(hit) != 1:
        raise T.TaskError("--tick-option 要跟 --options 其中一個一字不差：%s" % pick)
    if NO_WORDS.match(pick) or NOT_TICK.match(pick):
        raise T.TaskError("「%s」開頭像退回或否定，不能當打勾的選項" % pick)
    if i is None:
        raise T.TaskError("這件還沒停在要本人打勾的那一步，不能送打勾卡。先把手上這一步做完，用 console_task.py 專案 step %s 走到那一步再送" % t.get("id"))
    s = t["steps"][i]
    if t.get("state") not in ("waiting_zhi", "replied") or t.get("step_wait") != i or s.get("seal") != seal(t):
        raise T.TaskError("這件停著、排定、或還沒停好，不能送打勾卡。先用 update %s --state doing 恢復" % t.get("id"))
    was = T.read_item(data, s["item"]) if s.get("item") else None
    if was and was.get("status") == "open":
        raise T.TaskError("這一步已經有一張打勾卡 %s 在等 %s 回，一次只能一張。等他回，或有別的事就送一般的卡（不帶 --tick-option）" % (was.get("id"), T._owner()))
    files = files_sig(item)
    options[hit[0]] = pick + TICK_TAG
    res = "；".join("%s %s" % (r.get("kind") or "", r.get("value") or "") for r in t.get("results") or [] if isinstance(r, dict))
    if not res:   # 沒填結果：用剛做完那一步寫的說明
        done = next((x for x in reversed(t["steps"][:i]) if not x.get("boss")), {})
        res = _one(done.get("note"))
        res = (res if len(res) <= 200 else res[:199] + "…").rstrip("。")
    show = "你要同意的是：工作「%s」，第 %d 步「%s」。結果：%s。" % (_one(t.get("title")), i + 1, s["name"], res or "還沒填")
    item.update(options=options, tick_option=pick + TICK_TAG, context=show + (" " + item["context"] if item.get("context") else ""),
                tick_for={"step": i, "name": s["name"], "seal": s["seal"], "files": files})
    return ""


def on_card(project, t, iid, now, tick=False):
    """console_show.py --task：打勾卡綁到現在停的那一步（tick_option 已經擋過）；還沒人接的順便算接手。"""
    i = waiting_step(t)
    if tick and i is not None:
        t["steps"][i]["item"] = iid
    if t.get("state") == NEW or (t.get("ask") and not t.get("owner")):
        claim(project, t, now)
    t.pop("hold", None)


def after_update(data, t):
    """console_task.py update 之後：接手過了，但他還有打勾卡沒回的，照舊是等他。"""
    i = waiting_step(t)
    it = T.read_item(data, t["steps"][i]["item"]) if i is not None and t["steps"][i].get("item") else None
    if t.get("state") == "replied" and it and it.get("status") == "open":
        t["state"] = "waiting_zhi"


def _hold_row(data, rows, t, now):
    """他說「先等等」的那一句自己也會列成還沒人接：整句就是拿去停著的那句時，那一列標這句不用做。已經有人接、他按過這句要做、句子裡還有別的事的，都不動。"""
    h = t.get("hold") or {}
    for r in rows if h.get("whole") and h.get("msg") else []:
        if isinstance(r, dict) and r is not t and r.get("ask") and r.get("state") == NEW and r.get("msg") == h["msg"] and not r.get("skipped") and not (r.get("said") or {}).get("frag"):
            skip(r, "已照這句把「%s」停著" % _one(t.get("title"))[:80], t.get("pane"), now)
            T.archive_append(data, r)


def hold(data, tasks, t, quote, now):
    """停著：本人說先等等的，附他那句話（要照抄他在對話裡講過的）。不催、不標紅。等他打勾的不能停，免得他看不到。"""
    quote = _one(quote)[:300]
    if not quote:
        raise T.TaskError("要附上 %s 說先等等的那句話（--quote）" % T._owner())
    if t.get("state") in ("done", "todo"):
        raise T.TaskError("這筆已經結案，或還沒交辦")
    guard(t, "停著")
    hits = [(str(r.get("at") or ""), w, str(r.get("id")), _sq(quote) == _sq(words(r))) for w, d in windows(data) if w in ("", t.get("win") or "") and len(_sq(quote)) > 1
            for r in new_lines(os.path.join(d, "chat.jsonl"), 0)[0] if _sq(quote) in _sq(words(r))]
    if not hits:
        raise T.TaskError("%s 在對話裡沒有講過這句：%s（--quote 要照抄他說先等等的那句）" % (T._owner(), quote))
    said_at, win, mid, whole = max(hits)   # 講過不只一次就記最近那一次
    if _hidden(data, win):
        quote = "（他在那一窗說的，這裡不抄）"
    t.update(state="hold", hold={"at": now, "quote": quote, "said_at": said_at, "msg": mid, "whole": whole}, updated_at=now)
    t.pop("before", None)
    T.add_note(t, "停著：「%s」" % quote, now)
    T.mark_waiting(t, now)
    _hold_row(data, tasks, t, now)


def resume(t, state):
    """停著的恢復：原本在等本人打勾的，回到等打勾。回要設的狀態。"""
    t.pop("hold", None)
    return "waiting_zhi" if waiting_step(t) is not None else state


def _sq(s):
    return re.sub(r"[\s，,。.、！!？?「」『』…]+", "", str(s or ""))


def _full(data, t):
    """那則話的全文。"""
    s = t.get("said") or {}
    if s.get("text"):
        return s["text"]
    for _, d in windows(data):
        r = T.find_chat(d, t.get("msg"))
        if r:
            return words(r) or str(r.get("text") or "")
    return s.get("quote") or ""


def _frag(data, t, frag):
    frag = _one(frag)[:300]
    if frag and (not _sq(frag) or _sq(frag) not in _sq(_full(data, t))):
        raise T.TaskError("原話裡沒有這一段：%s（要照抄他那則話裡的字）" % frag)
    return frag


def _number(tasks, mid):
    """同一則話的幾件照順序編 part（已有的不動），回下一個號碼。"""
    same = [x for x in tasks if isinstance(x, dict) and x.get("msg") == mid and not x.get("skip")]
    used = {x["part"] for x in same if isinstance(x.get("part"), int)}
    k = 1
    for x in sorted((x for x in same if not isinstance(x.get("part"), int)), key=lambda x: (str(x.get("opened_at")), str(x.get("id")))):
        while k in used:
            k += 1
        x["part"] = k
        used.add(k)
    return max(used, default=0) + 1


def split(project, data, tasks, t, parts, now):
    """一則話拆成幾件。每件寫「標題 | 誰做 | 格號 | 原話片段」，後三格可以不寫。第一件用原本那一筆。回這幾件的編號。"""
    if t.get("state") == "done" or not t.get("msg"):
        raise T.TaskError("只有連著一則話、還沒結案的才能拆")
    guard(t, "拆")
    if t.get("steps") and not t.get("steps_auto"):
        raise T.TaskError("這件已經設了步驟，不能再拆；另一件用 open \"標題\" --msg %s 開" % t["msg"])
    if not 2 <= len(parts) <= 12:
        raise T.TaskError("要拆成 2 到 12 件")
    rows = []
    for p in parts:
        f = [_one(x) for x in p.split("|")] + ["", "", "", ""]
        if not f[0]:
            raise T.TaskError("有一件沒寫標題")
        if f[2] and not T.PANE_RE.match(f[2]):
            raise T.TaskError("格號格式不對：%s（例 w1:p1）" % f[2])
        rows.append((f[0][:120], f[1][:40], f[2], _frag(data, t, f[3])))
    base = dict(t.get("said") or {})
    for k in ("steps", "steps_auto"):
        t.pop(k, None)   # 每一件各自給預設兩步
    out = []
    for k, (title, owner, pane, frag) in enumerate(rows):
        x = t if k == 0 else {"id": new_id(tasks), "msg": t["msg"], "eta": "", "note": "", "opened_at": t.get("opened_at"), "closed_at": None, "ask": True,
                              "state": "doing", **({"win": t["win"]} if t.get("win") else {})}
        said_ = dict(base)
        if frag:
            said_["frag"] = frag
        else:
            said_.pop("frag", None)
        x.update(title=title, said=said_, updated_at=now, state="doing" if x.get("state") == NEW else x.get("state"))
        if owner:
            x["owner"] = owner
        if pane:
            x["pane"] = pane
        claim(project, x, now)
        if k:
            tasks.append(x)
            x.pop("part", None)
        out.append(x["id"])
    _number(tasks, t["msg"])
    return out


def redo(data, tasks, tid, who, now):
    """本人按「這句要做」：不用做的那一筆回到還沒人接，10 分鐘從現在算。"""
    t = next((x for x in tasks if isinstance(x, dict) and x.get("id") == tid), None)
    if t is None:
        t = next((x for x in T.archive_read(data) if x.get("id") == tid), None)
        if t is not None and t.get("skip"):
            tasks.append(t)
    if t is None or not t.get("skip") or t.get("state") != "done":
        raise T.TaskError("這句已經不在「不用做」裡，請重新整理")
    t["skipped"] = ((t.get("skipped") or []) + [t.pop("skip")])[-10:]
    for k in ("archived_at", "done_by", "done_by_claimed", "claim_nudged_at", "pane", "claimed_at", "steps", "steps_auto", "step_wait", "waiting_item"):
        t.pop(k, None)
    t.update(state=NEW, owner="", closed_at=None, opened_at=now, updated_at=now)
    T.add_note(t, "%s 說這句要做" % who, now)
    return t


# 複查：便利貼判讀格把已經接手的話再看一遍。原話不外顯的專案預設不列；本人 01-02 01:21 選了先做哪一案，開放哪幾案寫在總監專案的 asks_review.json {"also":[…]}

def may_review(project):
    p = T._norm(project)
    if p not in T.private_projects():
        return True
    try:
        also = _read(os.path.join(L.data_dir(T.DIRECTOR), "asks_review.json"), {}).get("also") or []
    except (Exception, SystemExit):  # noqa: BLE001  讀不到就當沒開放
        return False
    return p in [T._norm(x) for x in also]


def _told(t):
    """這件工作回了什麼，給複查的人判斷那段話是不是已經答過：不用做的原因、最近三句進度（他打勾之後最新那句是打勾，完成說明在前一句）、結果。各截 120 字。"""
    skip = (t.get("skip") or {}).get("why")
    notes = [x.get("text") for x in t.get("notes") or [] if isinstance(x, dict)] or [t.get("note")]
    res = ["%s %s%s" % (r.get("kind") or "", r.get("value") or "", "（%s）" % r["label"] if r.get("label") else "") for r in t.get("results") or [] if isinstance(r, dict)]
    out = []
    for name, xs in (("不用做的原因", [skip]), ("進度", [x for x in notes if not skip or x != "這句不用做：" + skip][:3]), ("結果", ["、".join(res)])):
        for x in xs:
            x = _one(x)
            if x:
                out.append("%s：%s" % (name, x if len(x) <= 120 else x[:119] + "…"))
    return out


def review_list(project):
    """還沒複查過、已經有人接的那幾則：[{"project","msg","at","text","rows":[(編號, 標題, 狀態, 回了什麼的清單)]}]。"""
    if L.split_entry(project):
        return []
    if not may_review(project):
        raise T.TaskError("這個專案的原話不給複查")
    data = L.data_dir(project)
    mark = _read(os.path.join(data, MARK), {})
    if not mark.get("since"):
        return []
    done = set(mark.get("reviewed") or {})
    rows = {a["id"]: a for a in T.archive_read(data)}
    rows.update({t["id"]: t for t in load_tasks(data) if isinstance(t, dict) and t.get("id")})
    by = {}
    for t in rows.values():
        if t.get("msg") and t.get("ask"):
            by.setdefault(t["msg"], []).append(t)
    out = []
    for mid, ts in by.items():
        if mid in done or all(t.get("state") == NEW for t in ts) or any(t.get("win") and not may_review(t["win"]) for t in ts):   # 下窗講的，看下窗自己開不開放
            continue
        ts.sort(key=lambda t: (t.get("part") or 99, str(t.get("id"))))
        out.append({"project": project, "msg": mid, "at": (ts[0].get("said") or {}).get("at") or "", "text": _full(data, ts[0]),
                    "rows": [(t.get("id"), t.get("title"), "不用做" if t.get("skip") else LABEL.get(t.get("state")) or T.STATE_ZH.get(t.get("state"), t.get("state")), _told(t)) for t in ts]})
    for mid in mark.get("passed") or []:   # 留言在「本來就連著一件工作」的卡上：那件工作只記了回覆，裡面可能還有別的事
        if mid in done or mid in by:
            continue
        r = next((r for w, d in windows(data) if not w or may_review(w) for r in [T.find_chat(d, mid)] if r), None)
        if r:
            it = T.read_item(data, r.get("item")) or {}
            t = rows.get(it.get("task")) or {}
            out.append({"project": project, "msg": mid, "at": r.get("at") or "", "text": words(r) or "", "rows": [(t.get("id") or "-", t.get("title") or it.get("title"), "留言在這件工作的卡上", _told(t) if not t.get("win") or may_review(t["win"]) else [])]})
    out.sort(key=lambda x: x["at"])
    return out


LABEL = {NEW: "還沒人接", "hold": "停著"}


def review(project, mid, adds, now):
    """寫回複查結果：adds 是漏掉的原話片段（空＝沒漏）。每一段新增一筆還沒人接。回新增的編號。"""
    if not any(x["msg"] == mid for x in review_list(project)):
        raise T.TaskError("待複查清單裡沒有這一則：%s" % mid)
    data = L.data_dir(project)
    with L.DataLock(data):
        tasks = load_tasks(data)
        mark = _read(os.path.join(data, MARK), {})
        rows = {a["id"]: a for a in T.archive_read(data) if a.get("msg") == mid}
        rows.update({t["id"]: t for t in tasks if isinstance(t, dict) and t.get("msg") == mid})
        src = next(iter(rows.values()), None)
        if src is None:
            win, r = next(((w, r) for w, r in ((w, T.find_chat(d, mid)) for w, d in windows(data)) if r), ("", None))
            if r is None:
                raise T.TaskError("對話裡找不到這一則：%s" % mid)
            src = row(r, words(r) or "", T.read_item(data, r.get("item")), win)
        out = []
        for a in adds:
            frag = _frag(data, src, a)
            if not frag:
                raise T.TaskError("--add 要寫漏掉的那一段原話")
            if any(_sq((t.get("said") or {}).get("frag")) == _sq(frag) for t in rows.values()):
                raise T.TaskError("這一段已經列過了：%s" % frag)
            part = _number(tasks, mid)
            t = {"id": new_id(tasks), "title": frag[:80], "msg": mid, "owner": "", "state": NEW, "eta": "", "note": "", "opened_at": now, "updated_at": now,
                 "closed_at": None, "ask": True, "by_review": True, "part": part, "said": dict(src.get("said") or {}, frag=frag), **({"win": src["win"]} if src.get("win") else {})}
            tasks.append(t)
            rows[t["id"]] = t
            out.append(t["id"])
        rv = mark.setdefault("reviewed", {})
        rv[mid] = {"at": now, "added": len(out)}
        if len(rv) > 2000:
            for k in sorted(rv, key=lambda k: rv[k]["at"])[:-2000]:
                rv.pop(k)
        if out:
            L.write_json(os.path.join(data, "tasks.json"), tasks)
        L.write_json(os.path.join(data, MARK), mark)
    return out


def counts(now=None):
    """總監頁：每個專案「沒人接、其中超過 10 分鐘的、等你打勾」各幾件。只有數字。"""
    now = now or time.time()
    out = {}
    for p in L.site_projects():
        if p.get("archived") or L.split_entry(p["path"]):
            continue
        try:
            ts = [t for t in load_tasks(L.data_dir(p["path"])) if isinstance(t, dict)]
        except (Exception, SystemExit):  # noqa: BLE001  一案讀不到就不列
            continue
        new = [t for t in ts if t.get("state") == NEW and not t.get("before")]
        late = [t for t in new if T._ts(t.get("opened_at")) and now - T._ts(t["opened_at"]).timestamp() > CLAIM_MIN * 60]
        out[T._norm(p["path"])] = {"none": len(new), "late": len(late), "wait": sum(1 for t in ts if t.get("state") == "waiting_zhi")}
    return out


def press(op, project, body, who, sig_ok=False):
    """頁面的打勾、退回、這句要做。sig_ok：mods/tasks/api.py 驗過簽章的本人；這裡再擋一道，不是就一律 403。回 (狀態碼, 內容)。"""
    if sig_ok is not True or not T.is_owner(who):
        return 403, {"error": "只收你登入後按的（這次的登入憑證沒驗過）"}
    data = L.data_dir(project)
    tid, i = body.get("id"), body.get("step")
    why = body.get("why") or ""
    if op != "redo" and (isinstance(i, bool) or not isinstance(i, int)):
        return 400, {"error": "沒說是哪一步，請重新整理"}
    if not isinstance(why, str) or len(why) > 500:
        return 400, {"error": "退回的原因最多 500 字"}
    with L.DataLock(data):
        tasks = load_tasks(data)
        now = L.now_ts()
        later = []
        try:
            if op == "redo":
                state = redo(data, tasks, tid, who, now)["state"]
            else:
                t = next((x for x in tasks if isinstance(x, dict) and x.get("id") == tid), None)
                if t is None:
                    return 409, {"error": "找不到這件工作（可能已經結案），請重新整理"}
                if _fresh(data, t, now, later):   # 還沒停好、或內容變了：重新停一次，這次按的不算
                    L.write_json(os.path.join(data, "tasks.json"), tasks)
                    flush(later)
                    return 409, {"error": "這一步在你打開之後有變動，請重新整理再按"}
                _need(t, i)
                if not body.get("at") or body["at"] != t["steps"][i].get("at"):   # 退回重做過之後，舊頁面上的按鈕不算
                    raise T.TaskError("這一步在你打開之後有變動，請重新整理再按")
                state = tick(project, data, t, i, who, now, later) if op == "tick" else reject(project, data, t, i, why, who, now, later)
        except T.TaskError as e:
            return 409, {"error": str(e)}
        L.write_json(os.path.join(data, "tasks.json"), tasks)
        flush(later)
    return 200, {"ok": True, "state": state}


def sync_cards(project, dry=False):
    """每分鐘與頁面 sync：把卡上的回覆套到步驟。"""
    if L.split_entry(project):
        return []
    data = L.data_dir(project)
    with L.DataLock(data):
        tasks = load_tasks(data)
        if dry:
            return []
        later = []
        got = settle(project, data, tasks, L.now_ts(), later)
        if got:
            L.write_json(os.path.join(data, "tasks.json"), tasks)
            flush(later)
    return [t["id"] for t in got]


def tell_panes(project, deliver, dry=False):
    """打勾、退回的通知送進做的那一格（deliver(工作, 格號, 字) → (成功, 原因)）。本人直接對接的格不送字（對話那一行已經有）。最多試 TELL_TRIES 次。"""
    if L.split_entry(project) or dry:
        return []
    data = L.data_dir(project)
    todo = [dict(t) for t in load_tasks(data) if isinstance(t, dict) and isinstance(t.get("tell"), dict)]
    out = []
    for t in todo:   # 送字在鎖外做（可能要幾秒）
        pane = str(t.get("pane") or "")
        private = not T.PANE_RE.match(pane) or T.pane_private(project, pane)
        ok = True if private else bool(deliver(t, pane, t["tell"]["text"])[0])
        out.append("（%s）%s" % ("只寫對話" if private else "通知 %s%s" % (pane, "" if ok else " 沒送到"), t["id"]))
        with L.DataLock(data):
            tasks = load_tasks(data)
            x = next((x for x in tasks if isinstance(x, dict) and x.get("id") == t["id"]), None)
            if x and (x.get("tell") or {}).get("at") == t["tell"]["at"]:
                x["tell"]["tries"] = int(x["tell"].get("tries") or 0) + 1
                if ok or x["tell"]["tries"] >= TELL_TRIES:
                    x.pop("tell")
                L.write_json(os.path.join(data, "tasks.json"), tasks)
    return out
