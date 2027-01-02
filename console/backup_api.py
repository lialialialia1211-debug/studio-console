"""備份分頁的兩個唯讀端點（12-04 本人 14:59 通過示意；總監：先只做唯讀，「拿回來」等試玩換網域後再做）。

由 files_web_server.py 在 /__console/總監/backup 與 /__console/總監/backup_diff 呼叫，只有本人本人或本機能打（沿用中控台的身分檢查）。
這裡不改任何檔，只讀快照的 manifest、info.json、backup_state.json，並對現在的檔案做 stat。

  overview()                      快照清單、專案清單、總用量、保留規則
  diff(snap, project)             這份快照跟現在比：每個專案的「現在沒有／內容不一樣」數量，與指定專案的分組（資料夾）
  diff(snap, project, kind, folder, offset, limit)   某一組的檔案，一次一頁

比對全部專案的檔案約 10 秒（12-04：24 萬個檔），所以在背景執行緒算，結果放記憶體；
算好之前回 {"pending": true}，頁面隔一下再問。10 分鐘內同一份快照不重算。
"""
import datetime as dt
import json
import os
import threading
import time

import backup_snapshot as B
from backup_restore import to_abs

import console_config as _cfg  # noqa: E402  12-04 C3：沒有設定檔時照舊

PROJECTS_DIR = _cfg.path("projects_dir", os.path.join(os.path.expanduser("~"), "中控台工作室", "projects"))
PREFIX = _cfg.snap_prefix(PROJECTS_DIR)   # 12-09：沒有設定檔時也照算（開發機算出來跟以前寫死的一樣）
FRESH = 600          # 秒：同一份快照的比對結果在這段時間內直接用
DEPTH = 3            # 分組到專案底下第幾層資料夾
# 打包或工具自己產生的資料夾：預設收在最下面（總監 12-04 指示：_work、desktop、試玩/版本 這類）
PACKED = {"_work", "desktop", "dist", "build", "builds", "release", "releases", "版本", ".git", "node_modules", "__pycache__", ".vite"}
MAX_LIMIT = 500

# 12-05 乾淨環境缺口 2：還沒有 backup_config.json（新裝、還沒決定備份放哪）時不是錯誤，回「還沒設定備份」與一句怎麼設。
# 安裝時不自動寫預設設定：備份位置要使用者自己決定。
NOT_SET = "還沒設定備份"
HOW_TO = ("要設定：把 console 資料夾裡的 backup_config.example.json 複製成 backup_config.json，"
          "把 dest 改成快照要放的位置（建議另一顆磁碟）、sources 改成要備份的資料夾，再跑 backup_register_task.ps1 排每天自動備份。")

_lock = threading.Lock()
_cache = {}          # snap -> {"at": epoch, "data": {...}}
_busy = set()


def _configured():
    return os.path.isfile(B.CONFIG)


def _projects():
    out = []
    if not os.path.isdir(PROJECTS_DIR):   # 新裝的電腦還沒有專案資料夾：沒有專案，不是錯誤
        return out
    try:  # 12-05 總監裁決：顯示名只讀網站 projects.json（用 project.json 的 url_folder 對 path），對不到才用 project.json 的 name
        from console_lib import display_names
        dn = display_names()
    except Exception:
        dn = {}
    for code in sorted(os.listdir(PROJECTS_DIR)):
        pj = os.path.join(PROJECTS_DIR, code, "project.json")
        if not os.path.isfile(pj):
            continue
        try:
            d = json.load(open(pj, encoding="utf-8-sig")) or {}
            name = dn.get(d.get("url_folder")) or d.get("name") or code
        except (OSError, ValueError, AttributeError):
            name = code
        out.append({"code": code, "name": name})
    return out


_meta = {}          # snap -> 這份的檔數、大小、含哪些專案（快照做好就不會變，算一次留著）


def _snap_meta(dest, snap):
    """12-05 開工清單 P2（總監）：每份快照的檔數、內容大小、實際多佔的空間（info.json），與含哪些專案（manifest 裡專案資料夾底下第一層）。"""
    if snap in _meta:
        return _meta[snap]
    d = os.path.join(dest, snap)
    out = {"files": None, "size_gb": None, "new_gb": None, "errors": None, "projects": []}
    try:
        info = json.load(open(os.path.join(d, B.INFO), encoding="utf-8"))
        out.update(files=info.get("files"), size_gb=round((info.get("total_bytes") or 0) / 2 ** 30, 1),
                   new_gb=round((info.get("new_bytes") or 0) / 2 ** 30, 2), errors=info.get("errors"))
    except (OSError, ValueError):
        pass
    try:
        codes = set()
        for rel in B.read_manifest(d):
            r = rel.replace("\\", "/")
            if r.startswith(PREFIX):
                codes.add(r[len(PREFIX):].split("/", 1)[0])
        out["projects"] = sorted(c for c in codes if c)
    except (OSError, ValueError):
        out["projects"] = None   # 讀不到 manifest：頁面寫讀不到，不當成沒有專案
    _meta[snap] = out
    return out


def _label(name):
    try:
        return dt.datetime.strptime(name[:13], "%Y%m%d_%H%M")
    except ValueError:
        return None


def github_backup(backup_dir=None, studio=None, snap_dest=None):
    """12-17 總監：每日快照停用、改放 GitHub 私人倉庫。<backup_dir>\\github_repo 是工作副本，而且快照資料夾已經不在，就回 GitHub 那份的狀態；不是就回 None（照舊讀快照）。
    pushed_at 讀 origin 那一側的最後一筆（推成功才會前進；只在本機 commit、沒推上去的不算）。不連網、不碰金鑰。"""
    import console_config as C
    import subprocess
    studio = studio or C.path("studio_root", C.dev_root())
    repo = os.path.join(backup_dir or C.path("backup_dir", os.path.join(studio, "backup")), "github_repo")
    if not os.path.isdir(os.path.join(repo, ".git")):
        return None
    if snap_dest is None and _configured():
        snap_dest = B.load_config().get("dest")
    if snap_dest and os.path.isdir(snap_dest):
        return None
    out = {"mode": "github", "pushed_at": None, "packed_at": None, "auto": False, "auto_ok": None, "pack_ok": None}
    tools = os.path.join(studio, "director", "tools", "github_backup")
    try:   # 排程跑過（run_state.json 有 daily）才算自動；沒有就是手動
        with open(os.path.join(tools, "run_state.json"), encoding="utf-8-sig") as f:
            runs = json.load(f)
        day, week = runs.get("daily"), runs.get("weekly")
        if isinstance(day, dict):
            out.update(auto=True, auto_ok=bool(day.get("ok")))
    except (OSError, ValueError, AttributeError):
        week = None
    try:
        r = subprocess.run(["git", "-C", repo, "log", "-1", "--format=%cI", "--remotes=origin"], capture_output=True, text=True, timeout=20,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        out["pushed_at"] = (r.stdout.strip() or None) if r.returncode == 0 else None
    except (OSError, subprocess.SubprocessError):
        pass
    try:
        with open(os.path.join(tools, "pack_state.json"), encoding="utf-8-sig") as f:
            st = json.load(f)
        last = {}   # 各案最後一次傳完的時間
        for k, v in st.items():
            if isinstance(v, dict) and isinstance(v.get("finished"), str):
                n = k.rsplit("-", 1)[0]
                last[n] = max(last.get(n, ""), v["finished"])
        try:   # 12-24：每週改成只傳新的，紀錄在 pack_index.json
            with open(os.path.join(tools, "pack_index.json"), encoding="utf-8-sig") as f:
                for n, v in json.load(f).items():
                    if isinstance(v, dict) and isinstance(v.get("finished"), str):
                        last[n] = max(last.get(n, ""), v["finished"])
        except (OSError, ValueError, AttributeError):
            pass
        done = list(last.values())
        if isinstance(week, dict):   # 上次每週那趟沒成功、之後也沒有全部補傳完，就要說
            out["pack_ok"] = bool(week.get("ok")) or bool(done and min(done) >= str(week.get("start") or "9"))
        if done:
            out["packed_at"] = dt.datetime.strptime(max(done), "%Y-%m-%d %H:%M:%S").astimezone().isoformat(timespec="minutes")
    except (OSError, ValueError, AttributeError):
        pass
    return out


def overview():
    gh = github_backup()
    if gh:
        return dict(gh, configured=True, snapshots=[], projects=[], count=0, used_gb=0, last_ok="", retention={}, packed=[])
    if not _configured():
        return {"configured": False, "note": NOT_SET, "how": HOW_TO, "snapshots": [], "projects": _projects(), "count": 0,
                "used_gb": 0, "last_ok": "", "retention": {}, "packed": sorted(PACKED)}
    cfg = B.load_config()
    dest = cfg["dest"]
    snaps = B.list_snapshots(dest)
    try:
        st = json.load(open(B.state_path(), encoding="utf-8"))
    except (OSError, ValueError):
        st = {}
    keep = int((cfg.get("retention") or {}).get("daily_days") or 14)
    out = []
    for s in snaps:
        t = _label(s)
        e = {"name": s, "at": t.strftime("%Y-%m-%d %H:%M") if t else s,
             "keep_until": (t + dt.timedelta(days=keep)).strftime("%m-%d") if t else ""}
        e.update(_snap_meta(dest, s))
        out.append(e)
    return {"snapshots": out, "projects": _projects(), "count": len(snaps),
            "used_gb": round((st.get("usage_bytes") or 0) / 2 ** 30, 1), "last_ok": (st.get("last_ok") or {}).get("finished") or "",
            "retention": cfg.get("retention") or {}, "packed": sorted(PACKED)}


def _packed(folder):
    return any(p in PACKED for p in folder.split("/"))


def _compute(snap):
    dest = B.load_config()["dest"]
    m = B.read_manifest(os.path.join(dest, snap))
    groups = {}      # (code, kind, folder) -> {"n","bytes","files":[...]}
    for rel, (size, mtime) in m.items():
        if not rel.startswith(PREFIX):
            continue
        try:
            cur = os.stat(B.L(to_abs(rel)))
            if (cur.st_size, cur.st_mtime_ns) == (size, mtime):
                continue
            kind, now_t = "changed", cur.st_mtime
        except OSError:
            kind, now_t = "missing", None
        sub = rel[len(PREFIX):]
        code, _, inner = sub.partition("/")
        folder = "/".join(inner.split("/")[:-1][:DEPTH]) or "（專案最上層）"
        g = groups.setdefault((code, kind, folder), {"n": 0, "bytes": 0, "files": []})
        g["n"] += 1
        g["bytes"] += size
        g["files"].append({"rel": inner, "size": size, "snap_t": dt.datetime.fromtimestamp(mtime / 1e9).strftime("%m-%d %H:%M"),
                           "now_t": dt.datetime.fromtimestamp(now_t).strftime("%m-%d %H:%M") if now_t else None})
    for g in groups.values():
        g["files"].sort(key=lambda f: f["rel"].lower())
    return groups


def _run(snap):
    try:
        data = _compute(snap)
        with _lock:
            _cache[snap] = {"at": time.time(), "data": data}
    finally:
        with _lock:
            _busy.discard(snap)


def _get(snap):
    """(比對結果或 None, 算的時間)；過期或沒有就在背景開始算。"""
    with _lock:
        c = _cache.get(snap)
        stale = not c or time.time() - c["at"] > FRESH
        if stale and snap not in _busy:
            _busy.add(snap)
            threading.Thread(target=_run, args=(snap,), daemon=True).start()
        return (c["data"], c["at"]) if c else (None, None)


def diff(snap, project="", kind="", folder="", offset=0, limit=100):
    if not _configured():
        return {"error": NOT_SET}
    if snap not in B.list_snapshots(B.load_config()["dest"]):
        return {"error": "no such snapshot"}
    data, at = _get(snap)
    if data is None:
        return {"pending": True, "snap": snap}
    head = {"snap": snap, "at": dt.datetime.fromtimestamp(at).strftime("%Y-%m-%d %H:%M:%S"), "refreshing": snap in _busy,
            "projects_dir": PROJECTS_DIR}  # 12-05 寫死字樣掃描第 4 條：頁面用這個組原位置，不寫死這台的路徑
    if folder:
        g = data.get((project, kind, folder))
        if not g:
            return dict(head, files=[], total=0, offset=0)
        offset, limit = max(0, int(offset)), max(1, min(MAX_LIMIT, int(limit)))
        return dict(head, files=g["files"][offset:offset + limit], total=g["n"], offset=offset)
    counts = {}
    for (code, k, _f), g in data.items():
        c = counts.setdefault(code, {"missing": 0, "changed": 0})
        c[k] += g["n"]
    out = [{"kind": k, "folder": f, "n": g["n"], "bytes": g["bytes"], "packed": _packed(f)}
           for (code, k, f), g in data.items() if code == project]
    out.sort(key=lambda g: (g["packed"], g["kind"] != "missing", -g["n"], g["folder"]))
    return dict(head, counts=counts, groups=out)


def write_github():
    """把 GitHub 備份的狀態寫成 總監 控制台\\data\\github_backup.json，給還沒重開的伺服器用（頁面讀靜態檔）。每次推送後跑一次：python backup_api.py --write"""
    from console_lib import CONSOLE_DIR, remote_root
    gh = github_backup()
    if not gh or not gh["pushed_at"]:
        raise SystemExit("讀不到 GitHub 備份的推送時間，沒有寫檔")
    path = os.path.join(remote_root(), "總監", CONSOLE_DIR, "data", "github_backup.json")
    tmp = "%s.%d.tmp" % (path, os.getpid())
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        json.dump(dict(gh, written_at=dt.datetime.now().astimezone().isoformat(timespec="seconds")), f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)
    print("寫好 %s：最後推送 %s、大檔打包 %s" % (path, gh["pushed_at"], gh["packed_at"]))


if __name__ == "__main__":
    import sys
    if sys.argv[1:] != ["--write"]:
        raise SystemExit("用法：python backup_api.py --write")
    write_github()
