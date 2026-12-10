"""里程碑：專案頁分頁列下方的進度條、總監首頁專案卡上的進度條都讀這份。

    console_milestone.py <專案> set --file <json檔>                          整份覆寫（先驗格式，錯了不寫）
    console_milestone.py <專案> add "名稱" [--target YYYY-MM-DD] [--state todo|doing|done]   -> 印出新 id
    console_milestone.py <專案> item <里程碑id> "項目" [--done]               在里程碑下加一個項目
    console_milestone.py <專案> check <里程碑id> <項目序號> [--undo]          把第 N 個項目打勾（序號從 1 起；--undo 取消）
    console_milestone.py <專案> state <里程碑id> done|doing|todo
    console_milestone.py <專案> list

資料：<專案>\\控制台\\data\\milestones.json
  {"updated":"YYYY-MM-DD HH:MM","milestones":[{"id":"m1","name":"白話名稱","target":"YYYY-MM-DD 或空字串",
   "state":"done|doing|todo","items":[{"t":"白話項目","done":true}]}]}
進度＝items 裡 done 的比例；沒有 items 的里程碑，state 是 done 算 100%、其他算 0%。
頁面顯示「目前的里程碑」＝第一個 doing；沒有 doing 就第一個 todo；全部 done 就最後一個。沒有這個檔，頁面整條不顯示。
"""
import argparse
import json
import os
import re
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import console_lib as L  # noqa: E402

STATES = ("todo", "doing", "done")
STATE_ZH = {"todo": "還沒開始", "doing": "進行中", "done": "完成"}
FILE = "milestones.json"


def validate(d):
    """Return a list of problems (empty = ok)."""
    errs = []
    if not isinstance(d, dict):
        return ["最外層要是物件 {\"updated\":…, \"milestones\":[…]}"]
    if not isinstance(d.get("updated", ""), str):
        errs.append("updated 要是字串")
    ms = d.get("milestones")
    if not isinstance(ms, list):
        return errs + ["milestones 要是陣列"]
    seen = set()
    for i, m in enumerate(ms, 1):
        w = "第 %d 個里程碑" % i
        if not isinstance(m, dict):
            errs.append(w + "不是物件")
            continue
        mid = m.get("id")
        if not isinstance(mid, str) or not mid.strip():
            errs.append(w + "沒有 id")
        elif mid in seen:
            errs.append(w + " id 重複：" + mid)
        else:
            seen.add(mid)
        if not isinstance(m.get("name"), str) or not m["name"].strip():
            errs.append(w + "沒有 name")
        t = m.get("target", "")
        if not isinstance(t, str) or (t and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", t)):
            errs.append(w + " target 要是 YYYY-MM-DD 或空字串")
        if m.get("state") not in STATES:
            errs.append(w + " state 要是 done、doing、todo 其中之一")
        items = m.get("items", [])
        if not isinstance(items, list):
            errs.append(w + " items 要是陣列")
            continue
        for j, it in enumerate(items, 1):
            if not isinstance(it, dict) or not isinstance(it.get("t"), str) or not it["t"].strip() \
                    or not isinstance(it.get("done", False), bool):
                errs.append(w + "的第 %d 個項目格式不對（要 {\"t\":\"文字\",\"done\":true/false}）" % j)
    return errs


def progress(m):
    items = [x for x in (m.get("items") or []) if isinstance(x, dict)]
    if not items:
        return (1, 1) if m.get("state") == "done" else (0, 1), False
    return (sum(1 for x in items if x.get("done") is True), len(items)), True


def summary(d):
    """The milestone the pages show, or None. Shared with home_status.py."""
    if validate(d):
        return None
    ms = d["milestones"]
    if not ms:
        return None
    cur = next((m for m in ms if m["state"] == "doing"), None) or next((m for m in ms if m["state"] == "todo"), None) or ms[-1]
    (n, total), has_items = progress(cur)
    return {"id": cur["id"], "name": cur["name"], "state": cur["state"], "target": cur.get("target", ""),
            "done": n if has_items else None, "total": total if has_items else None, "pct": round(100 * n / total),
            "ms_done": sum(1 for m in ms if m["state"] == "done"), "ms_total": len(ms),
            "updated": d.get("updated", "")}


def load_file(path):
    if not os.path.isfile(path):
        return {"updated": "", "milestones": []}
    with open(path, encoding="utf-8-sig") as f:
        return json.load(f)


def find(d, mid):
    hit = next((m for m in d["milestones"] if m.get("id") == mid), None)
    if hit is None:
        sys.exit("找不到里程碑 %s（用 list 看目前的 id）" % mid)
    return hit


def stamp():
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def main():
    L.utf8_stdout()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("set")
    s.add_argument("--file", required=True)
    a_ = sub.add_parser("add")
    a_.add_argument("name")
    a_.add_argument("--target", default="")
    a_.add_argument("--state", choices=STATES, default="todo")
    i = sub.add_parser("item")
    i.add_argument("mid")
    i.add_argument("text")
    i.add_argument("--done", action="store_true")
    c = sub.add_parser("check")
    c.add_argument("mid")
    c.add_argument("n", type=int)
    c.add_argument("--undo", action="store_true")
    st = sub.add_parser("state")
    st.add_argument("mid")
    st.add_argument("value", choices=STATES)
    sub.add_parser("list")
    a = ap.parse_args()
    data = L.data_dir(a.project)
    path = os.path.join(data, FILE)

    if a.cmd == "list":
        if not os.path.isfile(path):
            print("沒有 milestones.json（頁面不顯示里程碑）")
            return
        d = load_file(path)
        errs = validate(d)
        if errs:
            sys.exit("milestones.json 格式不對：\n" + "\n".join(errs))
        print("更新於 %s" % (d.get("updated") or "-"))
        for m in d["milestones"]:
            (n, total), has = progress(m)
            print("%s\t%s\t%s\t%s\t目標 %s" % (m["id"], STATE_ZH[m["state"]], m["name"],
                                              ("%d/%d %d%%" % (n, total, round(100 * n / total))) if has else "%d%%" % (100 * n),
                                              m.get("target") or "-"))
            for j, it in enumerate(m.get("items") or [], 1):
                print("\t%d. [%s] %s" % (j, "x" if it.get("done") else " ", it.get("t")))
        sm = summary(d)
        if sm:
            print("頁面顯示：%s %d%%" % (sm["name"], sm["pct"]))
        return

    if a.cmd == "set":
        try:
            with open(a.file, encoding="utf-8-sig") as f:
                new = json.load(f)
        except (OSError, ValueError) as e:
            sys.exit("讀不到或不是 JSON：%s" % e)
        errs = validate(new)
        if errs:
            sys.exit("格式不對，沒有寫入：\n" + "\n".join(errs))
        if not new.get("updated"):
            new["updated"] = stamp()
        with L.DataLock(data):
            L.write_json(path, new)
        print("已覆寫 %s（%d 個里程碑）" % (path, len(new["milestones"])))
        return

    if a.cmd == "add" and a.target and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", a.target):
        sys.exit("--target 要是 YYYY-MM-DD")
    with L.DataLock(data):
        try:
            d = load_file(path)
        except ValueError as e:
            sys.exit("milestones.json 不是合法 JSON，先用 set 整份修好：%s" % e)
        errs = validate(d)
        if errs:
            sys.exit("milestones.json 格式不對，先用 set 整份修好：\n" + "\n".join(errs))
        if a.cmd == "add":
            ids = {m["id"] for m in d["milestones"]}
            k = len(d["milestones"]) + 1
            while "m%d" % k in ids:
                k += 1
            m = {"id": "m%d" % k, "name": " ".join(a.name.split()), "target": a.target, "state": a.state, "items": []}
            d["milestones"].append(m)
            out = m["id"]
        elif a.cmd == "item":
            m = find(d, a.mid)
            m.setdefault("items", []).append({"t": " ".join(a.text.split()), "done": bool(a.done)})
            out = "%s 第 %d 項：%s" % (m["id"], len(m["items"]), a.text)
        elif a.cmd == "check":
            m = find(d, a.mid)
            items = m.get("items") or []
            if not 1 <= a.n <= len(items):
                sys.exit("%s 只有 %d 個項目（序號從 1 起）" % (m["id"], len(items)))
            items[a.n - 1]["done"] = not a.undo
            out = "%s 第 %d 項：%s" % (m["id"], a.n, "取消打勾" if a.undo else "打勾")
        else:
            m = find(d, a.mid)
            m["state"] = a.value
            out = "%s：%s" % (m["id"], STATE_ZH[a.value])
        errs = validate(d)
        if errs:
            sys.exit("改完格式不對，沒有寫入：\n" + "\n".join(errs))
        d["updated"] = stamp()
        L.write_json(path, d)
    print(out)


if __name__ == "__main__":
    main()
