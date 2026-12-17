# -*- coding: utf-8 -*-
"""AI 改檔前自動留的舊副本（.bak）每天自動清（12-14 本人卡 i20261214_172451_041 選「直接處理、不用問我」；總監定範圍與條件）。

範圍：只限 <projects_dir>\\<專案>\\work 底下、檔名帶 .bak、超過 7 天沒動、沒被 git 追蹤的檔。別種檔、別的資料夾一律不碰。
條件：剛拍好的那份每日快照裡有同一個檔（同路徑、同大小）才清；對不上的不清，列在結果裡。
怎麼清：設定 bak_clean.mode。預設 "delete" 直接刪（本人 17:24:56 選「直接永久刪除，不用問我」；紅線第 3 條「AI 自己產生的暫存檔可以直接刪」，
  三份全域約定 12-14 17:30 本人卡 i20261214_172853_487 同意同步後一致）；設成 "recycle" 改進資源回收筒。
結果：寫一份 bak_clean.json 到總監的 控制台\\data\\（頁面讀它顯示「今天清了幾個」）。

由 backup_snapshot.py 每天快照跑完後呼叫 run()；也可以手動：
  python bak_clean.py            試跑，只列出會清哪些
  python bak_clean.py --apply    照設定的方式清
"""
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import console_config as _cfg  # noqa: E402

MIN_DAYS = 7
SKIP_DIRS = {"node_modules", ".git", "secrets"}


def _studio():
    return _cfg.path("studio_root", None) or os.path.join(os.path.expanduser("~"), "Studio")   # 設定檔沒寫才用家目錄底下（不寫死本機路徑）


def projects_dir():
    return _cfg.path("projects_dir", os.path.join(_studio(), "projects"))


def result_file():
    """總監 控制台\\data\\bak_clean.json（跟頁面讀的 tasks.json 同一個資料夾）。"""
    try:
        import console_lib
        d = console_lib.data_dir("總監", create=False)
        if d:
            return os.path.join(d, "bak_clean.json")
    except Exception:  # noqa: BLE001
        pass
    return os.path.join(_studio(), "webroot", "總監", "控制台", "data", "bak_clean.json")


def _tracked(d, names):
    out = set()
    for i in range(0, len(names), 200):
        try:
            r = subprocess.run(["git", "-c", "core.fsmonitor=", "-c", "core.hooksPath=NUL", "-C", d, "ls-files", "-z", "--"] + names[i:i + 200], capture_output=True, timeout=60,
                               creationflags=0x08000000)
            if r.returncode == 0:
                out |= {os.path.basename(x) for x in r.stdout.decode("utf-8", "replace").split("\0") if x}
        except Exception:  # noqa: BLE001
            pass
    return out


def find(now=None):
    """[(完整路徑, 大小)]：各專案 work 底下、檔名帶 .bak、超過 7 天沒動、沒被 git 追蹤的檔。"""
    cut = (now or time.time()) - MIN_DAYS * 86400
    root = projects_dir()
    found = {}
    for code in sorted(os.listdir(root)) if os.path.isdir(root) else []:
        stack = [os.path.join(root, code, "work")]
        while stack:
            d = stack.pop()
            try:
                ents = list(os.scandir(d))
            except OSError:
                continue
            for e in ents:
                try:
                    st = e.stat(follow_symlinks=False)
                except OSError:
                    continue
                if getattr(st, "st_file_attributes", 0) & 0x400:   # 連結點不進去
                    continue
                if e.is_dir(follow_symlinks=False):
                    if e.name.lower() not in SKIP_DIRS:
                        stack.append(e.path)
                elif ".bak" in e.name.lower() and st.st_mtime < cut:
                    found.setdefault(d, []).append((e.name, st.st_size))
    out = []
    for d, lst in found.items():
        tr = _tracked(d, [n for n, _ in lst])
        out += [(os.path.join(d, n), s) for n, s in lst if n not in tr]
    return out


def _key(p):
    drv, rest = os.path.splitdrive(os.path.abspath(p))
    return drv.rstrip(":").upper() + rest.replace("\\", "/")


def check(files, snap_dir):
    """跟快照的 manifest.tsv 比：同路徑同大小、快照裡真的有那個檔才算。回 (可以清, [(路徑, 大小, 原因)])。"""
    want = {_key(p): (p, s) for p, s in files}
    seen = {}
    with open(os.path.join(snap_dir, "manifest.tsv"), encoding="utf-8") as f:
        for ln in f:
            a = ln.rstrip("\n").split("\t")
            if len(a) > 1 and a[0] in want:
                seen[a[0]] = a[1]
    ok, no = [], []
    for k, (p, s) in want.items():
        if k not in seen:
            no.append((p, s, "快照裡沒有"))
        elif seen[k] != str(s):
            no.append((p, s, "大小跟快照不同"))
        elif not os.path.isfile(os.path.join(snap_dir, k)):
            no.append((p, s, "快照裡的檔不見了"))
        else:
            ok.append((p, s))
    return ok, no


def _recycle(p):
    subprocess.run(["powershell", "-NoProfile", "-Command",
                    "Add-Type -AssemblyName Microsoft.VisualBasic; [Microsoft.VisualBasic.FileIO.FileSystem]::DeleteFile($env:T,'OnlyErrorDialogs','SendToRecycleBin')"],
                   env=dict(os.environ, T=p), capture_output=True, creationflags=0x08000000)


def run(snap_dir, apply=True, mode=None):
    """清一輪，回傳結果（也寫進 bak_clean.json）。snap_dir 是剛拍好的那份快照資料夾。"""
    mode = mode or str(_cfg.get("bak_clean.mode", "delete") or "delete")
    if mode not in ("recycle", "delete"):
        mode = "recycle"   # 設定值看不懂時走比較保守的
    files = find()
    ok, no = check(files, snap_dir)
    done, fail = [], []
    if apply:
        for p, s in ok:
            try:
                if mode == "delete":
                    os.remove(p)
                else:
                    _recycle(p)
            except OSError:
                pass
            (fail if os.path.exists(p) else done).append((p, s))
    rec = {"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "snapshot": os.path.basename(snap_dir.rstrip("\\/")), "mode": mode, "apply": apply,
           "cleaned": len(done), "cleaned_mb": round(sum(s for _, s in done) / 1048576, 1),
           "kept": [{"path": p, "reason": r} for p, _, r in no][:200] + [{"path": p, "reason": "清不掉"} for p, _ in fail][:50],
           "kept_n": len(no) + len(fail), "found": len(files)}
    if apply:
        try:
            f = result_file()
            os.makedirs(os.path.dirname(f), exist_ok=True)
            tmp = f + ".tmp"
            with open(tmp, "w", encoding="utf-8") as g:
                json.dump(rec, g, ensure_ascii=False, indent=1)
            os.replace(tmp, f)
        except OSError:
            pass
    return rec, ok


def latest_snapshot():
    import backup_snapshot as B
    dest = B.load_config()["dest"]
    snaps = B.list_snapshots(dest)
    return os.path.join(dest, snaps[-1]) if snaps else None


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    s = latest_snapshot()
    if not s:
        print("找不到快照，不清")
        sys.exit(1)
    rec, ok = run(s, apply="--apply" in sys.argv)
    print("快照 %s；找到 %d 個；可以清 %d 個；不清 %d 個；%s" % (rec["snapshot"], rec["found"], len(ok), rec["kept_n"],
          ("已清 %d 個、%.1f MB（%s）" % (rec["cleaned"], rec["cleaned_mb"], rec["mode"])) if rec["apply"] else "試跑沒動"))
    for k in rec["kept"][:20]:
        print("  不清：%s（%s）" % (k["path"], k["reason"]))
