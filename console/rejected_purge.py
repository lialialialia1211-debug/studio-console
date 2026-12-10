# -*- coding: utf-8 -*-
"""落選區的清除（工作單 05，12-04）。規則：<工作室>\\rules\\落選素材規則.md

本人 12-04 13:58 本人通過（中控台項目 i20261204_135604_441）：每月 1 號把搬進落選區滿 30 天的整批直接刪除
（不進資源回收筒），或本人下令立即清除。這個例外只適用於落選區（<工作室>\\rejected）底下。

用法：
  python rejected_purge.py                      列出每一批（專案、批次、檔數、大小、搬進來的日期、還剩幾天）
  python rejected_purge.py --apply              刪掉滿 30 天的批次（每月自動跑的就是這個）
  python rejected_purge.py --apply --all        本人下令立即清除：全部批次（只由總監在本人明講之後執行）
  python rejected_purge.py --apply --project 代號   本人下令立即清除：某個專案的全部批次
  不加 --apply 時 --all／--project 只列出會刪哪些。

滿 30 天以「批次資料夾的建立時間」算；資料夾名裡的日期是審圖日，不拿來算。
只刪 <工作室>\\rejected\\<專案>\\<批次> 這一層的資料夾；路徑解析後不在落選區內、是連結點、裡面有連結點、
層級不對就拒絕並記錯。說明.md 等檔案不刪。刪前把名單與檔數寫進 rejected_state.json，刪完記結果。
"""
import datetime as dt
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
import console_config as _cfg  # noqa: E402  12-04 C3：沒有設定檔時照舊
from console_config import owner_name as _owner  # 12-04 C4：本人的稱呼讀設定
ROOT = _cfg.path("rejected_dir", os.path.join(os.path.expanduser("~"), "中控台工作室", "rejected"))
STATE = os.path.join(HERE, "rejected_state.json")
DAYS = 30
REPARSE = 0x400


def L(p):
    p = os.path.abspath(p)
    return p if p.startswith("\\\\?\\") else "\\\\?\\" + p


def is_link(p):
    try:
        return bool(os.lstat(p).st_file_attributes & REPARSE)
    except OSError:
        return False


def now_str():
    return dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def load_state():
    try:
        with open(STATE, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_state(st):
    tmp = STATE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False, indent=2)
    os.replace(tmp, STATE)


def count(path):
    """檔數、位元組、裡面有沒有連結點（有就不刪）。"""
    n, size, links = 0, 0, 0
    stack = [path]
    while stack:
        d = stack.pop()
        try:
            ents = list(os.scandir(L(d)))
        except OSError:
            continue
        for e in ents:
            p = os.path.join(d, e.name)
            try:
                st = e.stat(follow_symlinks=False)
            except OSError:
                continue
            if st.st_file_attributes & REPARSE:
                links += 1
            elif e.is_dir(follow_symlinks=False):
                stack.append(p)
            else:
                n += 1
                size += st.st_size
    return n, size, links


def batches(root=ROOT, today=None):
    """每一批：專案、批次、路徑、檔數、位元組、建立時間、幾天、還剩幾天。連結點的專案或批次不列，記在 skipped。"""
    today = today or dt.datetime.now()
    out, skipped = [], []
    if not os.path.isdir(root):
        return out, skipped
    for pj in sorted(os.listdir(root)):
        pp = os.path.join(root, pj)
        if not os.path.isdir(pp):
            continue   # 說明.md 之類的檔案
        if is_link(pp):
            skipped.append(pp + "：是連結點")
            continue
        for b in sorted(os.listdir(pp)):
            bp = os.path.join(pp, b)
            if not os.path.isdir(bp):
                continue
            if is_link(bp):
                skipped.append(bp + "：是連結點")
                continue
            created = dt.datetime.fromtimestamp(os.stat(bp).st_ctime)   # Windows 的 st_ctime 是建立時間
            n, size, links = count(bp)
            age = (today - created).days
            out.append({"project": pj, "batch": b, "path": bp, "files": n, "bytes": size, "links_inside": links,
                        "created": created.strftime("%Y-%m-%d %H:%M"), "age_days": age, "days_left": max(0, DAYS - age)})
    return out, skipped


def refuse_reason(path, root=ROOT):
    """可以刪回 None，不行回原因。只准 <落選區>\\<專案>\\<批次> 這一層。"""
    r = os.path.realpath(root)
    try:
        os.lstat(path)
    except OSError:
        return "找不到"
    if is_link(path):
        return "是連結點，不刪"
    real = os.path.realpath(path)
    rel = os.path.relpath(real, r) if os.path.splitdrive(real)[0].lower() == os.path.splitdrive(r)[0].lower() else ".."
    if rel == "." or rel.startswith(".."):
        return "路徑解析後不在落選區內（或就是落選區本身）"
    parts = rel.split(os.sep)
    if len(parts) != 2:
        return "層級不對（只能刪 落選區\\專案\\批次 這一層）"
    if is_link(os.path.join(r, parts[0])):
        return "專案資料夾是連結點"
    if not os.path.isdir(real):
        return "不是資料夾"
    if count(real)[2]:
        return "裡面有連結點，不刪"
    return None


def delete_batch(path, root=ROOT):
    why = refuse_reason(path, root)
    if why:
        return why

    def onerr(func, p, exc):   # 唯讀檔先拿掉唯讀再刪
        os.chmod(p, 0o666)
        func(p)
    shutil.rmtree(L(os.path.realpath(path)), onerror=onerr)
    return None


def run(apply=False, mode="due", project=None, reason="手動", root=ROOT):
    items, skipped = batches(root)
    if mode == "all":
        plan = items
    elif mode == "project":
        plan = [b for b in items if b["project"] == project]
    else:
        plan = [b for b in items if b["age_days"] >= DAYS]
    label = {"all": f"全部（{_owner()} 下令立即清除）", "project": f"專案 {project} 全部（{_owner()} 下令立即清除）", "due": f"滿 {DAYS} 天的"}[mode]
    print(f"落選區共 {len(items)} 批；{label}：{len(plan)} 批，{sum(b['files'] for b in plan)} 個檔，{sum(b['bytes'] for b in plan) / 1048576:.1f} MB")
    for b in items:
        mark = "＊會刪" if b in plan else "　"
        print(f"  {mark} {b['project']}\\{b['batch']}　{b['files']} 個　{b['bytes'] / 1048576:.1f} MB　搬進來 {b['created']}　滿 {b['age_days']} 天、還剩 {b['days_left']} 天")
    for s in skipped:
        print("  跳過：" + s)
    if not apply:
        print("試跑，沒有刪任何東西。")
        return 0
    st = load_state()
    rec = {"at": now_str(), "reason": reason, "mode": label,
           "planned": [{"path": b["path"], "files": b["files"], "bytes": b["bytes"]} for b in plan],
           "deleted": [], "refused": [], "skipped": skipped}
    st["last"] = rec
    save_state(st)   # 刪前先把名單寫下來
    for b in plan:
        why = delete_batch(b["path"], root)
        (rec["refused"].append(f"{b['path']}：{why}") if why else rec["deleted"].append(b["path"]))
        save_state(st)
    rec["finished"] = now_str()
    if reason == "每月自動":
        st["last_auto_month"] = dt.date.today().strftime("%Y-%m")
    save_state(st)
    print(f"刪掉 {len(rec['deleted'])} 批，拒絕 {len(rec['refused'])} 批")
    for x in rec["refused"]:
        print("  拒絕：" + x)
    return 0


def monthly_due(today=None):
    """每月 1 號、這個月還沒自動清過才跑（1 號 04:30 沒開機的話，排程會在開機後補跑，那一次也算）。"""
    today = today or dt.date.today()
    return today.day == 1 and load_state().get("last_auto_month") != today.strftime("%Y-%m")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    a = sys.argv[1:]
    known = {"--apply", "--all", "--project"}
    for i, x in enumerate(a):
        if x not in known and not (i > 0 and a[i - 1] == "--project"):
            print(f"不認得參數 {x}")
            print(__doc__)
            return 1
    if "--all" in a and "--project" in a:
        print("--all 和 --project 只能擇一")
        return 1
    if "--project" in a:
        i = a.index("--project")
        if i + 1 >= len(a):
            print("--project 後面要接專案代號")
            return 1
        return run("--apply" in a, "project", a[i + 1], _owner() + " 下令立即清除")
    if "--all" in a:
        return run("--apply" in a, "all", None, _owner() + " 下令立即清除")
    return run("--apply" in a)


if __name__ == "__main__":
    sys.exit(main() or 0)
