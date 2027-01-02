"""總監的固定工作（12-03 本人：固定任務要單獨拉出來，不能只靠對話記得）。
清單在 duties.json，做了沒有記在 duties_log.jsonl（只增不改）。這兩個檔在對話之外，重開、重整都還在。
  python console_duty.py status                 今天每個時段的狀態
  python console_duty.py due                    到點還沒做的（總監的監看程式每 30 秒問一次；同一時段 20 分鐘內只提醒一次）
  python console_duty.py mark <id> <時段|now> done|skip --note "做了什麼／為什麼跳過，附證據"
狀態：done 已做、skip 這次不用做（要寫原因）、wait 還沒到、due 到點了、late 逾時。
"""
import argparse
import datetime
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
LIST = os.path.join(HERE, "duties.json")
LOG = os.path.join(HERE, "duties_log.jsonl")
NUDGE = os.path.join(HERE, "duties_nudge.json")


def _load(path, default):
    try:
        with open(path, encoding="utf-8-sig") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def _log(day):
    out = {}
    try:
        with open(LOG, encoding="utf-8") as f:
            for ln in f:
                try:
                    r = json.loads(ln)
                except ValueError:
                    continue
                if r.get("day") == day:
                    out[(r.get("id"), r.get("slot"))] = r
    except OSError:
        pass
    return out


def today(now=None):
    now = now or datetime.datetime.now()
    day = now.strftime("%Y-%m-%d")
    done = _log(day)
    rows = []
    for d in _load(LIST, {}).get("duties", []):
        if "dow" in d and now.weekday() not in d["dow"]:
            continue
        grace = int(d.get("grace_min", 45))
        for slot in d.get("slots", []):
            h, m = (int(x) for x in slot.split(":"))
            at = now.replace(hour=h, minute=m, second=0, microsecond=0)
            r = done.get((d["id"], slot))
            if r:
                st, note, when = r.get("status", "done"), r.get("note", ""), str(r.get("at", ""))[11:16]
            else:
                note, when = "", ""
                st = "wait" if now < at else ("due" if now < at + datetime.timedelta(minutes=grace) else "late")
            rows.append({"id": d["id"], "name": d["name"], "slot": slot, "status": st, "note": note, "at": when, "how": d.get("how", ""),
                         "grace": grace})  # 12-05 盤點第 10 件：頁面用這個照現在時間重算還沒到／到點了／逾時
    rows.sort(key=lambda r: r["slot"])
    return {"day": day, "items": rows, "late": sum(1 for r in rows if r["status"] == "late"), "open": sum(1 for r in rows if r["status"] in ("due", "late"))}


def mark(did, slot, status, note, now=None):
    now = now or datetime.datetime.now()
    duties = {d["id"]: d for d in _load(LIST, {}).get("duties", [])}
    if did not in duties:
        sys.exit("清單裡沒有這一項：%s（有：%s）" % (did, "、".join(duties)))
    slots = duties[did].get("slots", [])
    if slot == "now":   # 最近一個已經到點的時段
        past = [s for s in slots if s <= now.strftime("%H:%M")]
        slot = past[-1] if past else slots[0]
    if slot not in slots:
        sys.exit("這一項沒有 %s 這個時段（有：%s）" % (slot, "、".join(slots)))
    if not note.strip():
        sys.exit("要寫 --note：做了什麼、證據在哪，或為什麼這次不用做")
    with open(LOG, "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps({"day": now.strftime("%Y-%m-%d"), "id": did, "slot": slot, "status": status, "note": note.strip(),
                            "at": now.strftime("%Y-%m-%dT%H:%M:%S+08:00")}, ensure_ascii=False) + "\n")
    print("記下了：%s %s %s" % (did, slot, status))


def due():
    t = today()
    nud = _load(NUDGE, {})
    out, now = [], time.time()
    for r in t["items"]:
        if r["status"] not in ("due", "late"):
            continue
        k = "%s|%s|%s" % (t["day"], r["id"], r["slot"])
        if now - nud.get(k, 0) < 1200:
            continue
        nud[k] = now
        out.append(r)
    if out:
        nud = {k: v for k, v in nud.items() if k.startswith(t["day"])}
        with open(NUDGE, "w", encoding="utf-8") as f:
            json.dump(nud, f)
    return out


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["status", "due", "mark"])
    ap.add_argument("id", nargs="?")
    ap.add_argument("slot", nargs="?")
    ap.add_argument("state", nargs="?", choices=["done", "skip"])
    ap.add_argument("--note", default="")
    a = ap.parse_args()
    if a.cmd == "mark":
        if not (a.id and a.slot and a.state):
            sys.exit("用法：mark <id> <時段|now> done|skip --note 說明")
        mark(a.id, a.slot, a.state, a.note)
    elif a.cmd == "due":
        for r in due():
            print("[固定工作] %s %s（%s）%s。做法：%s　做完或不用做都要記：python console_duty.py mark %s %s done|skip --note ..."
                  % (r["slot"], r["name"], "逾時" if r["status"] == "late" else "到點", "還沒做", r["how"], r["id"], r["slot"]), flush=True)
    else:
        label = {"done": "已做", "skip": "不用做", "wait": "還沒到", "due": "到點了", "late": "逾時"}
        for r in today()["items"]:
            print("%s  %-4s %s%s" % (r["slot"], label[r["status"]], r["name"], ("　" + r["note"]) if r["note"] else ""))


if __name__ == "__main__":
    main()
