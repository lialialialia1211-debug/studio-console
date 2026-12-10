"""試玩回饋追蹤（開工清單 A4）：本人在試玩頁留的每一則回饋變成一張有編號、有狀態的卡。

追蹤檔：<遠端>/<專案>/試玩/回饋追蹤.json（中控台試玩頁直接讀它）。
狀態：已收到 → 處理中（誰接了）→ 已修好（哪個提交）→ 已進版（哪一版可以玩）；或 不處理（附原因）。

用法：
  python console_feedback.py <專案> sync                 從對話紀錄收新的回饋；有 --repo 時順便掃提交訊息
  python console_feedback.py <專案> list
  python console_feedback.py <專案> take FB-003 --owner 介面乙
  python console_feedback.py <專案> done FB-003 --commit abc1234
  python console_feedback.py <專案> skip FB-003 --note 原因
主企劃的做法：修回饋的提交訊息裡寫上編號（例如「FB-003 修掉裝備頁報錯」），其餘由 sync 自動標。
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time

from console_lib import DataLock, data_dir, project_dir, utf8_stdout
from console_config import owner_name as _owner  # 12-04 C4：本人的稱呼讀設定

PREFIX = "〔試玩回饋"
NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def now():
    return time.strftime("%Y-%m-%dT%H:%M:%S+08:00")


def track_path(project):
    d = os.path.join(project_dir(project), "試玩")
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, "回饋追蹤.json")


def load(project):
    return load_path(track_path(project))


def load_path(p):
    try:
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
        if isinstance(d, dict) and isinstance(d.get("items"), list):
            return d
    except (OSError, ValueError):
        pass
    return {"next": 1, "items": []}


def save(project, d):
    save_path(track_path(project), d)


def save_path(p, d):
    import threading
    tmp = "%s.%d_%d.tmp" % (p, os.getpid(), threading.get_ident())
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    for i in range(40):
        try:
            os.replace(tmp, p)
            return
        except PermissionError:
            if i == 39:
                raise
            time.sleep(0.05)


def step(it, status, **kw):
    it["status"] = status
    it.update(kw)
    it.setdefault("history", []).append({"at": now(), "status": status})


def ingest(project, d):
    """New 〔試玩回饋〕 lines 本人 sent from the play page. Returns how many were added."""
    chat = os.path.join(data_dir(project), "chat.jsonl")
    if not os.path.isfile(chat):
        return 0
    known = {it["chat_id"] for it in d["items"]}
    added = 0
    with open(chat, encoding="utf-8") as f:
        for line in f:
            try:
                m = json.loads(line)
            except ValueError:
                continue
            text = m.get("text")
            if m.get("from") != "boss" or not isinstance(text, str) or not text.startswith(PREFIX) or m.get("id") in known:
                continue
            g = re.match(r"〔試玩回饋・(.+?)〕版本 ([0-9a-fA-F]+)：(.*)", text, re.S)
            if not g:
                continue
            kind, commit, body = g.group(1), g.group(2), g.group(3).strip()
            it = {"id": "FB-%03d" % d["next"], "chat_id": m.get("id"), "at": m.get("at"), "kind": kind, "version": commit,
                  "text": body, "images": m.get("images") or [], "owner": "", "commit": "", "build": "", "note": ""}
            d["next"] += 1
            step(it, "不用處理" if kind == "這版沒問題" else "已收到")
            d["items"].append(it)
            added += 1
    return added


def git(repo, *args):
    r = subprocess.run(["git", "-C", repo] + list(args), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30, creationflags=NOWIN)
    return r.returncode, r.stdout.strip()


def scan_repo(project, d, repo):
    """Commits whose message names FB-nnn mark that card fixed; a build that contains the commit marks it playable."""
    changed = 0
    open_items = [it for it in d["items"] if it["status"] in ("已收到", "處理中", "已處理", "已修好")]
    if not open_items:
        return 0
    vdir = os.path.join(project_dir(project), "試玩", "版本")
    builds = sorted((os.path.getmtime(os.path.join(vdir, n, "version.json")), n) for n in (os.listdir(vdir) if os.path.isdir(vdir) else [])
                    if os.path.isfile(os.path.join(vdir, n, "version.json")))
    for it in open_items:
        if not it["commit"]:
            code, out = git(repo, "log", "--all", "--format=%h", "-n", "1", "--grep", it["id"] + r"\b", "-E")
            if code == 0 and out:
                step(it, "已修好", commit=out.splitlines()[0])
                changed += 1
        if it["commit"] and it["status"] != "已進版":
            for _, name in builds:  # oldest build that already contains the fix
                if git(repo, "merge-base", "--is-ancestor", it["commit"], name)[0] == 0:
                    step(it, "已進版", build=name)
                    changed += 1
                    break
    return changed


# ---------- 交給主企劃（開工清單 P7 第一步，工作單 14；本人 12-04 15:41：單人專案省掉確認框與選人） ----------
# 試玩頁回饋卡按「交給主企劃」→ 伺服器（files_web_server.py 的 /__console/<專案>/fb）在資料鎖裡呼叫 hand()：
# 在該專案的工作清單（tasks.json）開一筆工作、回饋卡記下工作編號並改成「處理中」，伺服器再用本人的名義在對話留一則交辦（主企劃的 console_watch 會收到）。
# 一分鐘內可以 undo()。之後 sync 每分鐘看那筆工作：結案就把回饋卡標成「已處理」，主企劃用 --kind 標的「改程式／改規格」照著顯示。
UNDO_SECONDS = 60
PREFIX_HAND = "〔回饋交辦"


def track_of(data):
    """<專案>/試玩/回饋追蹤.json，從 <專案>/控制台/data 推回去（伺服器只知道資料夾）。"""
    return os.path.join(os.path.dirname(os.path.dirname(data)), "試玩", "回饋追蹤.json")


def _tasks(data):
    try:
        with open(os.path.join(data, "tasks.json"), encoding="utf-8") as f:
            t = json.load(f)
        return t if isinstance(t, list) else []
    except (OSError, ValueError):
        return []


def _item(d, fid):
    for it in d["items"]:
        if isinstance(fid, str) and it.get("id", "").upper() == fid.upper():
            return it
    raise ValueError("找不到回饋 %s" % fid)


def _title(text, limit=40):
    """工作標題：回饋的第一句（到第一個句號、問號、驚嘆號或換行），太長就截斷。"""
    s = " ".join(str(text or "").split())
    m = re.search(r"[。！？!?\n]", str(text or ""))
    if m:
        s = " ".join(str(text)[:m.start()].split()) or s
    return s if len(s) <= limit else s[:limit] + "…"


def _age(ts):
    from datetime import datetime
    try:
        return (datetime.now().astimezone() - datetime.fromisoformat(ts)).total_seconds()
    except (TypeError, ValueError):
        return 1e9


def hand(data, project, fid, note, ts, lead, line_id, who=None):
    """把一則回饋交給主企劃。呼叫的人要先拿到資料鎖。回傳 (回饋, 工作, 給主企劃的那則話)。
    who：伺服器已算好的登入身分（本人登入＝本人的名字；本機直連＝"local"）。12-05 總監：只有本人登入才在內文寫本人，
    本機或沒傳（舊的呼叫方式）一律寫「本機」，不冒用本人的名字。"""
    p = track_of(data)
    if not os.path.isfile(p):
        raise ValueError("這個專案沒有回饋追蹤")
    d = load_path(p)
    it = _item(d, fid)
    if it.get("kind") == "這版沒問題" or it.get("status") != "已收到" or it.get("task"):
        raise ValueError("%s 現在是「%s」，不能再交辦" % (it["id"], it.get("status")))
    from console_lib import new_id, write_json
    tasks = _tasks(data)
    t = {"id": new_id("t"), "title": "試玩回饋 %s：%s" % (it["id"], _title(it.get("text"))), "msg": line_id, "owner": lead, "state": "doing",
         "eta": "", "note": note, "opened_at": ts, "updated_at": ts, "closed_at": None,
         "fb": it["id"], "fb_version": it.get("version", ""), "fb_images": it.get("images") or [],
         # 12-05 P7 驗收：工作紀錄本身帶完整原文（不只靠另外送的那則訊息），任務監控點開看得到
         "fb_text": it.get("text", ""), "fb_kind": it.get("kind", ""), "fb_at": it.get("at", "")}
    tasks.append(t)
    write_json(os.path.join(data, "tasks.json"), tasks)
    step(it, "處理中", owner=lead, task=t["id"], handed_at=ts, hand_note=note, task_state="doing")
    save_path(p, d)
    ver = it.get("version", "")
    by = who if who and who != "local" else "本機"
    text = ("%s・%s〕%s 在試玩頁把這則回饋交給你。\n原文：%s\n" % (PREFIX_HAND, it["id"], by, it.get("text", ""))
            + ("%s 補一句：%s\n" % (by, note) if note else "")
            + "試玩版本：%s（可以玩：/%s/試玩/版本/%s/）\n" % (ver, project, ver)
            + "已開工作 %s（專案頁最上面的任務）。要改程式還是改規格由你判斷，做完時標明：\n"
              "python console_task.py %s done %s --kind 改程式|改規格|兩者都改|不用改 --note 做了什麼\n"
              "結案後回饋卡會自動變成「已處理」；提交訊息照舊寫 %s，修好的版本出來時卡上會出現「玩修好的這一版」。"
              % (t["id"], project, t["id"], it["id"]))
    return it, t, text


def undo(data, fid, ts, lead):
    """一分鐘內收回剛才的交辦：工作結案（標收回）、回饋卡回到「已收到」。呼叫的人要先拿到資料鎖。"""
    p = track_of(data)
    d = load_path(p)
    it = _item(d, fid)
    if not it.get("task") or it.get("status") != "處理中":
        raise ValueError("%s 沒有交辦中的工作" % it["id"])
    if _age(it.get("handed_at")) > UNDO_SECONDS + 5:  # 頁面上一分鐘後就不顯示「收回」；多給 5 秒網路延遲
        raise ValueError("已經超過一分鐘，不能收回；請直接跟%s說" % lead)
    from console_lib import write_json
    tasks = _tasks(data)
    tid = it["task"]
    for t in tasks:
        if t.get("id") == tid:
            t.update(state="done", closed_at=ts, updated_at=ts, note="%s 一分鐘內收回，不用做" % _owner(), withdrawn=True)
    write_json(os.path.join(data, "tasks.json"), tasks)
    for k in ("task", "handed_at", "hand_note", "task_state", "task_kind", "task_note"):
        it.pop(k, None)
    it["owner"] = ""
    step(it, "已收到")
    save_path(p, d)
    return it, tid, "%s・%s〕剛才交給你的這則回饋收回了，工作 %s 已結案，不用做。" % (PREFIX_HAND, it["id"], tid)


def sync_tasks(data, d):
    """交辦出去的回饋：照那筆工作更新回饋卡。工作結案 → 已處理（帶上主企劃標的 改程式／改規格 與說明）。"""
    tasks = {t.get("id"): t for t in _tasks(data) if isinstance(t, dict)}
    changed = 0
    for it in d["items"]:
        t = tasks.get(it.get("task"))
        if not t:
            continue
        before = (it.get("task_state"), it.get("task_kind"), it.get("task_note"), it.get("status"))
        it["task_state"], it["task_kind"], it["task_note"] = t.get("state", ""), t.get("kind", ""), t.get("note", "")
        if t.get("state") == "done" and it.get("status") == "處理中":
            step(it, "已處理")
        if before != (it.get("task_state"), it.get("task_kind"), it.get("task_note"), it.get("status")):
            changed += 1
    return changed


def find(d, fid):
    for it in d["items"]:
        if it["id"].upper() == fid.upper():
            return it
    sys.exit("找不到 %s" % fid)


def main():
    utf8_stdout()
    ap = argparse.ArgumentParser(description="試玩回饋追蹤")
    ap.add_argument("project")
    ap.add_argument("cmd", choices=("sync", "list", "take", "done", "skip"))
    ap.add_argument("fid", nargs="?")
    ap.add_argument("--repo", default="")
    ap.add_argument("--owner", default="")
    ap.add_argument("--commit", default="")
    ap.add_argument("--note", default="")
    a = ap.parse_args()
    if a.cmd == "list":
        for it in load(a.project)["items"]:
            print("%s\t%s\t%s\t%s\t%s" % (it["id"], it["status"], it.get("owner") or "-", it.get("build") or it.get("commit") or "-", it["text"][:60].replace("\n", " ")))
        return
    if a.cmd != "sync" and not a.fid:
        sys.exit("要給回饋編號，例如 FB-003")
    data = data_dir(a.project)
    with DataLock(data, timeout=30):  # 12-04：伺服器的「交給主企劃」也寫這個檔，讀改寫要在同一把鎖裡，才不會互相蓋掉
        d = load(a.project)
        if a.cmd == "sync":
            n = ingest(a.project, d)
            c = scan_repo(a.project, d, a.repo) if a.repo and os.path.isdir(a.repo) else 0
            c += sync_tasks(data, d)
            if n or c or not os.path.isfile(track_path(a.project)):
                save(a.project, d)
            print("新收 %d 則，狀態更新 %d 則，共 %d 則" % (n, c, len(d["items"])))
            return
        it = find(d, a.fid)
        if a.cmd == "take":
            if not a.owner:
                sys.exit("take 要加 --owner 誰接的")
            step(it, "處理中", owner=a.owner)
        elif a.cmd == "done":
            if not a.commit:
                sys.exit("done 要加 --commit 提交編號")
            step(it, "已修好", commit=a.commit)
        elif a.cmd == "skip":
            if not a.note:
                sys.exit("skip 要加 --note 原因（%s 會看到）" % _owner())
            step(it, "不處理", note=a.note)
        save(a.project, d)
    print("%s → %s" % (it["id"], it["status"]))


if __name__ == "__main__":
    main()
