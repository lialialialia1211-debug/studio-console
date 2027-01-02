# -*- coding: utf-8 -*-
"""AI 改檔前自動留的舊副本（.bak）每天自動清（12-14 本人卡 i20261214_172451_041 選「直接處理、不用問我」；總監定範圍與條件）。

範圍：只限 <projects_dir>\\<專案>\\work 底下、檔名帶 .bak、超過 7 天沒動、沒被 git 追蹤的檔。別種檔、別的資料夾一律不碰。
條件：拿「已備份的證據」核對，對不上的不清，列在結果裡。證據有兩種：
  --source github（12-17 總監：每日快照停用、備份改 GitHub 後用這個）：GitHub 備份的本機工作副本裡有同一個檔（對應路徑、同大小）、
    那個檔已提交，而且整個工作副本跟遠端一致（HEAD 等於 origin/分支、沒有沒提交的改動）。推送沒成功就整批不清。
    對應路徑照 github_backup.py 的 SOURCES 換算；它沒收的檔（副檔名不是文字類、被排除規則擋掉）就是對不上。
  snapshot（舊的，預設）：剛拍好的那份每日快照裡有同一個檔（同路徑、同大小）才清。
怎麼清：設定 bak_clean.mode。預設 "delete" 直接刪（本人 17:24:56 選「直接永久刪除，不用問我」；紅線第 3 條「AI 自己產生的暫存檔可以直接刪」，
  三份全域約定 12-14 17:30 本人卡 i20261214_172853_487 同意同步後一致）；設成 "recycle" 改進資源回收筒。
結果：寫一份 bak_clean.json 到總監的 控制台\\data\\（頁面讀它顯示「今天清了幾個」）。

GitHub 備份推送成功後由排程呼叫（舊的每日快照跑完後由 backup_snapshot.py 呼叫 run()）：
  python bak_clean.py --source github            試跑，只列出會清哪些、對不上哪些
  python bak_clean.py --source github --apply    照設定的方式清
  python bak_clean.py [--apply]                  舊的：拿最新一份每日快照核對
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


def github_tool():
    """GitHub 備份程式（REPO 與 SOURCES 從它讀，不另外抄一份）。設定 bak_clean.github_backup 可以改位置。"""
    import importlib.util
    f = _cfg.path("bak_clean.github_backup", None) or os.path.join(_studio(), "director", "tools", "github_backup", "github_backup.py")
    if not os.path.isfile(f):
        return None
    spec = importlib.util.spec_from_file_location("_gh_backup_for_bak_clean", f)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _git(repo, *args):
    r = subprocess.run(["git", "-c", "core.fsmonitor=", "-c", "core.hooksPath=NUL", "-C", repo] + list(args), capture_output=True, timeout=120,
                       creationflags=0x08000000)
    return r.returncode, r.stdout.decode("utf-8", "replace")


def _repo_rel(p, sources):
    """本機路徑 → 工作副本裡的相對路徑（照 SOURCES 裡最長、包得住它的來源換算）；沒有來源包得住回 None。"""
    full = os.path.abspath(p)
    k = os.path.normcase(full)
    best = None
    for dest, src in sources:
        s = os.path.normcase(os.path.abspath(src)).rstrip("\\/")
        if k.startswith(s + os.sep) and (best is None or len(s) > len(best[1])):
            best = (dest, s)
    if not best:
        return None
    return os.path.normpath(os.path.join(best[0], full[len(best[1]) + 1:]))


def repo_state(repo):
    """(一致嗎, 說明)：HEAD 等於 origin/目前分支、沒有沒提交的改動才算一致；一致時說明是 HEAD 前 8 碼。只看本機記的遠端位置，不上網。"""
    if not os.path.isdir(os.path.join(repo, ".git")):
        return False, "找不到 GitHub 備份的工作副本"
    rc, head = _git(repo, "rev-parse", "HEAD")
    rc2, br = _git(repo, "rev-parse", "--abbrev-ref", "HEAD")
    if rc or rc2 or br.strip() == "HEAD":
        return False, "工作副本讀不到目前的提交"
    rc, remote = _git(repo, "rev-parse", "--verify", "-q", "refs/remotes/origin/" + br.strip())
    if rc:
        return False, "工作副本沒有遠端的紀錄（沒推送過）"
    if head.strip() != remote.strip():
        return False, "推送沒成功（工作副本跟遠端不同）"
    rc, st = _git(repo, "status", "--porcelain", "-z", "--untracked-files=all")
    if rc:
        return False, "讀不到工作副本狀態"
    if st.strip("\0"):
        return False, "工作副本有還沒提交的改動"
    return True, head.strip()[:8]


def check_github(files, repo, sources):
    """跟 GitHub 備份的工作副本比。回 (一致嗎, 說明, 可以清, [(路徑, 大小, 原因)])。工作副本跟遠端不一致就整批不清。"""
    same, why = repo_state(repo)
    if not same:
        return False, why, [], [(p, s, why) for p, s in files]
    rels, no = {}, []
    for p, s in files:
        r = _repo_rel(p, sources)
        if r is None:
            no.append((p, s, "GitHub 備份沒收這個資料夾"))
        else:
            rels[p] = r
    tracked = set()
    names = sorted({r.replace("\\", "/") for r in rels.values()})
    for i in range(0, len(names), 200):
        rc, out = _git(repo, "ls-files", "-z", "--full-name", "--", *names[i:i + 200])
        if not rc:
            tracked |= {x for x in out.split("\0") if x}
    ok = []
    for p, s in files:
        if p not in rels:
            continue
        r = rels[p]
        dst = os.path.join(repo, r)
        if not os.path.isfile(dst):
            no.append((p, s, "GitHub 備份裡沒有"))
        elif os.path.getsize(dst) != s:
            no.append((p, s, "大小跟 GitHub 備份不同"))
        elif r.replace("\\", "/") not in tracked:
            no.append((p, s, "GitHub 備份裡有但沒提交"))
        else:
            ok.append((p, s))
    return True, why, ok, no


def _recycle(p):
    subprocess.run(["powershell", "-NoProfile", "-Command",
                    "Add-Type -AssemblyName Microsoft.VisualBasic; [Microsoft.VisualBasic.FileIO.FileSystem]::DeleteFile($env:T,'OnlyErrorDialogs','SendToRecycleBin')"],
                   env=dict(os.environ, T=p), capture_output=True, creationflags=0x08000000)


def run(snap_dir, apply=True, mode=None, source="snapshot", repo=None, sources=None):
    """清一輪，回傳結果（也寫進 bak_clean.json）。
    source="snapshot"：snap_dir 是剛拍好的那份快照資料夾。
    source="github"：拿 GitHub 備份的工作副本核對；repo、sources 沒給就讀 github_backup.py 的 REPO、SOURCES。"""
    mode = mode or str(_cfg.get("bak_clean.mode", "delete") or "delete")
    if mode not in ("recycle", "delete"):
        mode = "recycle"   # 設定值看不懂時走比較保守的
    files = find()
    if source == "github":
        if repo is None or sources is None:
            t = github_tool()
            if t is None:
                raise RuntimeError("找不到 github_backup.py，不清")
            repo = t.REPO if repo is None else repo
            sources = list(t.SOURCES) if sources is None else sources
        same, why, ok, no = check_github(files, repo, sources)
        snap_dir = "github " + why if same else "github（" + why + "）"
    else:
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
    rec = {"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "snapshot": os.path.basename(snap_dir.rstrip("\\/")), "source": source, "mode": mode, "apply": apply,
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
    a = sys.argv[1:]
    src = a[a.index("--source") + 1] if "--source" in a and a.index("--source") + 1 < len(a) else "snapshot"
    if src not in ("snapshot", "github"):
        print("--source 只能是 snapshot 或 github")
        sys.exit(2)
    s = None
    if src == "snapshot":
        s = latest_snapshot()
        if not s:
            print("找不到快照，不清")
            sys.exit(1)
    rec, ok = run(s, apply="--apply" in a, source=src)
    for p, _ in ok[:3]:
        print("  會清：%s" % p)
    print("證據 %s；找到 %d 個；可以清 %d 個；不清 %d 個；%s" % (rec["snapshot"], rec["found"], len(ok), rec["kept_n"],
          ("已清 %d 個、%.1f MB（%s）" % (rec["cleaned"], rec["cleaned_mb"], rec["mode"])) if rec["apply"] else "試跑沒動"))
    for k in rec["kept"][:20]:
        print("  不清：%s（%s）" % (k["path"], k["reason"]))
