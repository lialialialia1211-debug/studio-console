"""系統提醒：進行中的工作太久沒更新時，在該專案對話寫一行給負責的那一格（工作單 16，本人 12-04 16:00）。

    python console_nudge.py <專案> [--dry-run]      檢查一次（home_status.py 每分鐘對每個專案跑一次）

規則：
  - 只看 state 是 doing（進行中）或 replied（本人已回覆，等這格接手）的工作；負責人是本人的不看。
  - 12-08 總監改（配合做事風格第 10 條「中間不逐輪回報」）：有期限（due）的只看期限，過了期限才寫一行提醒，同一個期限只提醒一次
    （nudged_for 記 "due:<期限>"）；沒期限的才看最後一次更新（沒有就從開單），滿 2 小時寫一行提醒，同一次更新只提醒一次。
    頁面標紅（頁面自己算，這裡不管）：有期限的過了期限、沒期限的滿 3 小時沒更新。
  - 12-08 交辦徽章（本人 11:54 通過示意）：等本人（waiting_zhi）的記開始等的時間 waiting_since（離開等你就清掉），
    滿 7 天記一次 resurfaced_at，頁面把它從「有空再說」移到「今天要你做」24 小時（每次等你只浮上來一次）。
  - 12-07 交辦清單：工作有 pane（格號）的，提醒直接送進那一格（send_pane：跟固定工作同一條路），不寫進專案對話、不經主企劃／總監；
    連續送不到 PANE_FAIL_MAX 次才改寫專案對話（寫明送不到）。排定（scheduled）的開始前不提醒；這裡每分鐘順便把到時間的排定改成進行中、
    把結案的歸檔（console_task.sweep）。
  - 12-08（總監派）：任務在等的卡（waiting_item）已回答→改「已回覆，等這格接手」並把回答寫進進度（每張卡一次，不結案）；
    未交辦（todo）沒有負責人、開單滿兩小時的，在總監專案對話寫一行提醒（每件一次）。
  - 01-02 你交辦的事（console_asks.py）：本人新講的話列成「還沒人接」；滿 10 分鐘沒人接，在該案對話催主企劃一次。
  - 12-08 每日清單：每天 09:00 後第一輪，沒結案又超過 24 小時沒更新的按格整理成一則送進那一格；沒格號、格不外顯、送不到的寫進總監對話。
    今天送過記在 data\\task_digest.json；第一次（沒有這個檔）只記今天不送，從隔天開始。不結案。
提醒那一行：from=system、kind=nudge、who=系統。不是本人說的話，也不是主企劃的回覆：
  console_watch.py 印成「[系統提醒] …（這不是本人說的話）」；頁面畫成灰色一行、不響通知、不算新訊息。
"""
import argparse
import json
import os
import sys
import time
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import console_lib as L
from console_config import owner_name as _owner  # 12-04 C4：本人的稱呼讀設定

NUDGE_MIN = 120   # 沒期限的：滿 2 小時沒更新提醒一次（12-08 總監：原本 25 分鐘跟「中間不逐輪回報」打架）
RED_MIN = 180     # 沒期限的：滿 3 小時頁面標紅（頁面 v7_monitor 的 MON_STALE 要一致）
RESURFACE_DAYS = 7
STATES = ("doing", "replied")


def _t(s):
    try:
        return datetime.fromisoformat(str(s)).timestamp()
    except (TypeError, ValueError):
        return 0.0


def is_owner(owner):
    """負責人是不是本人本人（比對 owner.name，不分大小寫）。"""
    return str(owner or "").strip().lower() == _owner().strip().lower()


def nudge_key(t):
    """這次提醒對到什麼：有期限的是 "due:<期限>"（同一個期限只提醒一次），沒期限的是最後更新時間（同一次更新只提醒一次）。"""
    return "due:" + str(t["due"]) if t.get("due") and _t(t.get("due")) else (t.get("updated_at") or t.get("opened_at"))


def due(tasks, now=None):
    """要提醒的工作（不改任何東西）：[(工作, 分鐘)]。有期限的：分鐘＝過了期限多久；沒期限的：分鐘＝多久沒更新。"""
    now = now or time.time()
    out = []
    for t in tasks:
        if not isinstance(t, dict) or t.get("state") not in STATES or is_owner(t.get("owner")):
            continue
        if t.get("nudged_for") == nudge_key(t):
            continue
        d = _t(t.get("due")) if t.get("due") else 0.0
        if d:
            if now > d:
                out.append((t, int((now - d) // 60)))
            continue
        b = _t(t.get("updated_at") or t.get("opened_at"))
        if not b:
            continue
        mins = int((now - b) // 60)
        if mins >= NUDGE_MIN:
            out.append((t, mins))
    return out


def _why(t, mins):
    """提醒句子的中段：過了期限，或多久沒更新。"""
    if t.get("due") and _t(t.get("due")):
        return "已經過了期限（%s，過了 %s）" % (str(t["due"])[5:16].replace("T", " "), _dur(mins))
    return "已經 %s沒有更新" % _dur(mins)


def _dur(mins):
    return "%d 分鐘" % mins if mins < 120 else "%d 小時 %d 分" % (mins // 60, mins % 60) if mins % 60 else "%d 小時" % (mins // 60)


def _red(t):
    return "頁面已經標紅" if t.get("due") and _t(t.get("due")) else "滿 %s沒更新，%s 的頁面會亮紅" % (_dur(RED_MIN), _owner())


def waiting_marks(tasks, now=None, now_iso=None):
    """等本人的開始時間與滿 7 天浮上來一次（改 tasks，回變動的 [(工作, 動作)]）。"""
    import console_task as T
    now = now or time.time()
    now_iso = now_iso or L.now_ts()
    out = []
    for t in tasks:
        if not isinstance(t, dict):
            continue
        had = t.get("waiting_since")
        # 別的程式（網頁按鈕、送卡 --task）改成等你時會更新 updated_at：用它當開始等的時間，不用「這一輪的現在」
        T.mark_waiting(t, t.get("updated_at") or t.get("opened_at") or now_iso)
        if t.get("waiting_since") != had:
            out.append((t, "開始等你" if t.get("waiting_since") else "不再等你"))
        s = _t(t.get("waiting_since"))
        if t.get("state") == "waiting_zhi" and s and not t.get("resurfaced_at") and now - s >= RESURFACE_DAYS * 86400:
            t["resurfaced_at"] = now_iso
            out.append((t, "等你滿 %d 天，浮上來一次" % RESURFACE_DAYS))
    return out


def text_of(project, t, mins, direct=False):
    """direct：這一行就寫在負責那一格自己的那一窗，不用再寫「請轉給它」。"""
    owner = (t.get("owner") or "主企劃").strip()
    who = "" if direct or owner in ("主企劃", L.lead_name(project)) else "（負責：%s；請轉給它）" % owner
    head = "%s 已回覆這件，等這格接手；" % _owner() if t.get("state") == "replied" else ""
    return ("〔系統提醒〕工作 %s「%s」%s%s。%s還在做就用 python console_task.py %s update %s --note \"進度\" 報一下（期限要改用 --due）；"
            "做完用 done；卡住用 --state blocked。%s。這一行是系統自動寫的，不是 %s 說的話。"
            % (t.get("id"), t.get("title") or "", _why(t, mins), who, head, project, t.get("id"), _red(t), _owner()))


PANE_FAIL_MAX = 3   # 送進格子連續失敗幾次後，改在專案對話寫一行（寫明送不到）


def pane_text(project, t, mins):
    """送進負責那一格的字（12-07 交辦清單：提醒直接給做的那一格，不經主企劃／總監）。"""
    title = " ".join(str(t.get("title") or "").split())[:80]
    return ("[交辦提醒] 工作 %s「%s」%s。還在做就跑 python %s %s update %s --note \"進度\"（期限要改用 --due）；"
            "做完用 done（加 --result 提交:編號 之類的結果）；卡住用 --state blocked。%s。"
            "這一行是系統自動送的，不是 %s 打的。"
            % (t.get("id"), title, _why(t, mins), os.path.join(HERE, "console_task.py"), project, t.get("id"), _red(t), _owner()))


def send_pane(pane, text):
    """送一行字進那一格：回 (成功, 原因)。走跟固定工作同一條路：Herdr 模式用 herdr pane send-text＋Enter（duty_fire.py），
    橋樑模式用 pane_backend.bridge_say（橋樑會把不是登記範本的字變成待本人核准的卡）。jobs 模式沒有格子可送。"""
    import console_config as C
    import console_task as T
    if T.pane_private("", pane):   # 最後一道：本人直接對接的那種專案（projects.json 的 quote_private）的格，一律不送字（總監 12-07）
        return False, "這一格屬於不外顯的專案，不送字進去"
    kind = str(C.get("pane_backend.kind") or "herdr") if hasattr(C, "get") else "herdr"
    text = " ".join(str(text).split())
    moved = ""
    if kind == "herdr" and hasattr(C, "moved_panes"):   # 12-22 一格一格搬：這一格已經搬到橋樑就送橋樑
        import pane_backend as PB
        moved = PB.moved_to(pane)
    if kind == "bridge" or moved:
        import pane_backend as PB
        pane = moved or pane
        try:
            p = PB.find_pane(pane)
        except Exception as e:  # noqa: BLE001
            if not moved:
                raise
            return False, "讀不到橋樑（%s）" % PB.why(e)
        if not p:
            return False, "橋樑裡沒有這一格：%s" % pane
        return PB.bridge_say(p["id"], text, src="交辦提醒")
    if kind != "herdr":
        return False, "這台的格子後端（%s）不能送字進格子" % kind
    import subprocess
    try:
        # 12-07 第八輪（總監：程式不可代按信任與權限提示）：跟 duty_fire.py 同一道檢查。那一格不是跑著的 AI、或停在信任、權限、
        # 選單之類的畫面（Herdr 的狀態不是 idle／working／done）就不送：字裡的數字和 Enter 會替人選選項
        g = subprocess.run(["herdr", "pane", "get", pane], capture_output=True, encoding="utf-8", errors="replace", timeout=30)
        try:
            info = json.loads(g.stdout)["result"]["pane"]
        except Exception:  # noqa: BLE001
            info = {}
        if info.get("agent") not in ("claude", "codex") or info.get("agent_status") not in ("idle", "working", "done"):
            return False, "那一格沒有就緒（%s／%s），可能停在確認、權限或信任的畫面；不送，等本人處理" % (info.get("agent"), info.get("agent_status"))
        r1 = subprocess.run(["herdr", "pane", "send-text", pane, text], capture_output=True, encoding="utf-8", errors="replace", timeout=30)
        if r1.returncode != 0:
            return False, (r1.stderr or r1.stdout or "herdr 回 %d" % r1.returncode).strip()[:200]
        r2 = subprocess.run(["herdr", "pane", "send-keys", pane, "Enter"], capture_output=True, encoding="utf-8", errors="replace", timeout=30)
        return (True, None) if r2.returncode == 0 else (False, (r2.stderr or "herdr 回 %d" % r2.returncode).strip()[:200])
    except (OSError, subprocess.SubprocessError) as e:
        return False, str(e)[:200]


def deliver(sender, project, t, pane, text):
    """提醒送進那一格。收件格在橋樑：請中控台網站代送，只說哪一件工作，字由網站決定（12-28；這支是另外叫起來的程式，拿不到鑰匙）；其餘照舊。"""
    import pane_backend as PB
    if sender or not (PB.kind() == "bridge" or PB.moved_to(pane)):
        return (sender or send_pane)(pane, text)
    return PB.site_relay({"project": _norm(project), "task": str(t.get("id") or "")}, wait=0)[:2]   # 不等：每分鐘會再跑


def to_director(project, data, text, op, ids):
    """在總監專案對話寫一行系統提醒；總監專案找不到就寫在自己的對話。"""
    line = {"id": L.new_id("s"), "at": L.now_ts(), "from": "system", "who": "系統", "kind": "nudge", "text": text,
            "data": {"tasks": ids, "project": _norm(project), "op": op}}
    try:
        L.append_line(L.data_dir(DIRECTOR), "chat.jsonl", line)
    except (SystemExit, OSError):
        L.append_line(data, "chat.jsonl", line)


def _norm(p):
    return str(p or "").replace("\\", "/").strip("/")


def _line(text, data):
    return {"id": L.new_id("s"), "at": L.now_ts(), "from": "system", "who": "系統", "kind": "nudge", "text": text, "data": data}


def _win(d, data):
    return "上窗" if d == data else next((str(p.get("name")) for p, x in L.split_windows(data) if x == d), "下窗")


DIRECTOR = "總監"


def digest(project, data, tasks, dry, sender, now, sent):
    """12-08 總監派：每天 09:00 後第一輪，把沒結案又超過 24 小時沒更新的，按格整理成一則送進負責那一格；
    沒有格號、格不外顯、或送不到的，整理成一則寫進總監專案對話。不結案、不改工作。今天送過就不再送（data\\task_digest.json）。"""
    import console_task as T
    day, ts = T.digest_due(data, tasks, now, dry)
    if not day:
        return
    by, rest, hide = {}, [], set()   # hide：送總監時只給編號的（格不外顯：上級鏈到不了總監，跟 redirect_director 一樣不帶標題）
    for t in ts:
        pane = t.get("pane") if isinstance(t.get("pane"), str) and T.PANE_RE.match(t.get("pane") or "") else ""
        if pane and not T.pane_private(project, pane):
            by.setdefault(pane, []).append(t)
        else:
            rest.append(t)
            if pane:
                hide.add(t.get("id"))
    if L.split_windows(data, on_only=True):   # 12-22 有上下兩窗的專案：寫在自己的兩窗，各給各的，不送格子、不寫到總監頁
        wins = {}
        for t in ts:
            wins.setdefault(L.window_for(data, task=t), []).append(t)
        for d, lst in wins.items():
            sent.append("（每日清單→%s）%s" % (_win(d, data), "、".join(t.get("id") for t in lst)))
            if not dry:
                L.append_window(data, task=lst[0], rec=_line(T.digest_text(lst, now), {"tasks": [t.get("id") for t in lst], "op": "task_digest"}))
        if not dry:
            T.digest_mark(data, day, len(ts))
        return
    for pane, lst in by.items():
        text = T.digest_text(lst, now)
        sent.append("（每日清單→%s）%s" % (pane, "、".join(t.get("id") for t in lst)))
        if dry:
            continue
        ok, why = deliver(sender, project, lst[0], pane, text)
        if not ok:
            sent.append("（%s 送不到：%s，改送總監）" % (pane, why))
            rest += lst
    if rest:
        sent.append("（每日清單→總監）" + "、".join(t.get("id") for t in rest))
        if not dry:
            if _norm(project) in T.private_projects():
                hide = {t.get("id") for t in rest}
            for grp, priv in (([t for t in rest if t.get("id") not in hide], False), ([t for t in rest if t.get("id") in hide], True)):
                if grp:
                    to_director(project, data, T.digest_text(grp, now, priv, project), "task_digest", [t.get("id") for t in grp])
    if not dry:
        T.digest_mark(data, day, len(ts))


def run(project, dry=False, sender=None, now=None):
    """sender：測試用，換掉 send_pane（不能碰真的格子）。now：測試用，每日清單的「現在」。"""
    import console_task as T
    data = L.data_dir(project)
    path = os.path.join(data, "tasks.json")
    sent = []
    try:   # 01-02 你交辦的事：本人新講的話列成「還沒人接」、滿 10 分鐘沒人接催主企劃一次。這一段壞了不擋下面原本的提醒
        import console_asks
        sent += console_asks.run(project, dry, now)
        sent += console_asks.tell_panes(project, lambda t, pane, text: deliver(sender, project, t, pane, text), dry)
    except Exception as e:  # noqa: BLE001
        sys.stderr.write("你交辦的事沒掃成：%s\n" % type(e).__name__)
    if not os.path.isfile(path):
        return sent
    with L.DataLock(data, timeout=10):
        try:
            with open(path, encoding="utf-8") as f:
                tasks = json.load(f)
        except (OSError, ValueError):
            return []
        if not isinstance(tasks, list):
            return []
        changed = False
        if not dry:   # 排定的到時間就開始；結案的歸檔、超過 24 小時的從 tasks.json 收走（歸檔寫成功才收）
            # 52842c0 重測退回：前一件收進上個月（或更早）的歸檔也要查得到，所以讀全部月份
            changed = bool(T.promote(tasks, L.now_ts(), T.after_done_ids(data, tasks))) | T.sweep(data, tasks)
        # 12-08 交辦清單跟著事實走：等的卡本人回了→改「已回覆，等這格接手」、回答寫進進度（不結案）；乾跑在複本上算
        work = tasks if not dry else json.loads(json.dumps(tasks))
        for t, iid, ans in T.sync_replied(data, work):
            sent.append("（已回覆）%s 卡 %s：%s" % (t.get("id"), iid, ans))
            changed = True
        lone = T.unowned_due(work)
        if lone:
            sent.append("（未交辦沒負責人，提醒總監）" + "、".join(t.get("id") for t in lone))
            if not dry:
                private = T._norm(project) in T.private_projects()
                line = {"id": L.new_id("s"), "at": L.now_ts(), "from": "system", "who": "系統", "kind": "nudge",
                        "text": T.unowned_line(project, lone, private),
                        "data": {"tasks": [t.get("id") for t in lone], "project": T._norm(project), "op": "task_unowned"}}
                try:
                    if L.split_windows(data, on_only=True):   # 12-22：有上下兩窗的專案寫在自己的上窗
                        line["text"] = T.unowned_line(project, lone, False)
                        L.append_line(data, "chat.jsonl", line)
                    else:
                        L.append_line(L.data_dir(T.DIRECTOR), "chat.jsonl", line)
                except (SystemExit, OSError):
                    L.append_line(data, "chat.jsonl", line)   # 總監專案找不到：寫在自己的對話
                for t in lone:
                    t["unowned_nudged"] = L.now_ts()
                changed = True
        digest(project, data, work, dry, sender, now, sent)
        for t, what in waiting_marks(work, now):
            if what.startswith("等你滿"):
                sent.append("（%s）%s" % (what, t.get("id")))
            changed = True
        two = bool(L.split_windows(data, on_only=True))
        for t, mins in due(tasks):
            if two:   # 12-22 有上下兩窗的專案：寫進負責那一格的那一窗（它的監看印得出來），不送格子、不寫到總監頁
                d = L.window_for(data, task=t)
                text = text_of(project, t, mins, direct=d != data)
                sent.append("（→%s）%s" % (_win(d, data), text))
                if dry:
                    continue
                L.append_window(data, task=t, rec=_line(text, {"task": t.get("id"), "owner": t.get("owner") or "主企劃", "mins": mins}))
                t.update(nudged_for=nudge_key(t), nudged_at=L.now_ts(), nudged_to=_win(d, data))
                changed = True
                continue
            pane = t.get("pane") if isinstance(t.get("pane"), str) and T.PANE_RE.match(t.get("pane") or "") else ""
            if pane and T.pane_private(project, pane):
                # 總監 12-07：本人直接對接的那種專案的格一律不送，退回送總監（不帶標題與原話）
                sent.append("（不送 %s，改送總監）%s" % (pane, t.get("id")))
                if dry:
                    continue
                if not T.redirect_director(project, t, _why(t, mins)):
                    L.append_line(data, "chat.jsonl", {"id": L.new_id("s"), "at": L.now_ts(), "from": "system", "who": "系統", "kind": "nudge",
                                                       "text": text_of(project, t, mins), "data": {"task": t.get("id"), "owner": t.get("owner") or "主企劃", "mins": mins}})
                t["nudged_for"] = nudge_key(t)
                t["nudged_at"] = L.now_ts()
                t["nudged_to"] = T.DIRECTOR
                changed = True
                continue
            if pane:
                text = pane_text(project, t, mins)
                sent.append(text)
                if dry:
                    continue
                ok, why = deliver(sender, project, t, pane, text)
                if not ok:
                    t["nudge_fail"] = int(t.get("nudge_fail") or 0) + 1
                    t["nudge_fail_why"] = str(why or "")[:200]
                    changed = True
                    if t["nudge_fail"] < PANE_FAIL_MAX:
                        continue   # 下一分鐘再試；同一次更新還沒算提醒過
                    text = text_of(project, t, mins) + "（直接送進 %s 送不到：%s）" % (pane, t["nudge_fail_why"])
                else:
                    t.pop("nudge_fail", None)
                    t.pop("nudge_fail_why", None)
                    t["nudged_to"] = pane
                    t["nudged_for"] = nudge_key(t)
                    t["nudged_at"] = L.now_ts()
                    changed = True
                    continue
            else:
                text = text_of(project, t, mins)
                sent.append(text)
                if dry:
                    continue
            L.append_line(data, "chat.jsonl", {"id": L.new_id("s"), "at": L.now_ts(), "from": "system", "who": "系統", "kind": "nudge",
                                               "text": text, "data": {"task": t.get("id"), "owner": t.get("owner") or "主企劃", "mins": mins}})
            t.pop("nudge_fail", None)
            t["nudged_for"] = nudge_key(t)
            t["nudged_at"] = L.now_ts()
            changed = True
        if changed and not dry:
            L.write_json(path, tasks)
    return sent


def main():
    L.utf8_stdout()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project")
    ap.add_argument("--dry-run", action="store_true", help="只印出會寫的提醒，不寫")
    a = ap.parse_args()
    for s in run(a.project, a.dry_run):
        print(s)
    if _norm(a.project) == DIRECTOR and not a.dry_run:
        for s in sticky_late():
            print("（便利貼還沒寫回，再提醒總監）" + s)


def sticky_late():
    """12-22：便利貼交給總監代看、滿 15 分鐘沒寫回的再提醒一次（mods/sticky/store.py 的 remind_handed）。沒開便利貼模組就不做；出錯不影響別的提醒。"""
    try:
        with open(os.path.join(HERE, "mods", "enabled.json"), encoding="utf-8") as f:
            if "sticky" not in json.load(f):
                return []
        sys.path.insert(0, os.path.join(HERE, "mods", "sticky"))
        import store
        return store.remind_handed(os.path.join(L.data_dir(DIRECTOR), "mods", "sticky"))
    except (Exception, SystemExit) as e:  # noqa: BLE001
        sys.stderr.write("便利貼提醒沒做成：%s\n" % type(e).__name__)
        return []


if __name__ == "__main__":
    main()
