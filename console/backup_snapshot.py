# -*- coding: utf-8 -*-
"""每日快照（工作單 01，12-04）。

用法：
  python backup_snapshot.py               做一份快照
  python backup_snapshot.py --estimate    只掃描，印出檔案數與大小，不寫任何東西
  python backup_snapshot.py --prune-dry-run   列出照保留規則「會清掉哪些快照」，不刪
  python backup_snapshot.py --prune         現在照保留規則清舊快照（直接刪，不進資源回收筒；平常每次跑完快照、距上次滿 7 天會自己清）

快照放在 backup_config.json 的 dest 底下，資料夾名 YYYYMMDD_HHMM。
快照裡的路徑＝原路徑去掉冒號，例：E:\\工作室\\a.md → <快照>\\E\\工作室\\a.md。
沒變的檔（大小與修改時間都跟上一份快照記的一樣）用硬連結指向上一份，不重複佔空間。
每份快照附 manifest.tsv（相對路徑、大小、修改時間 ns），讀不到的檔記在 errors.txt。
跑完寫 backup_state.json（在本程式旁邊）。
"""
import concurrent.futures as cf
import datetime as dt
import glob
import json
import os
import re
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
CONFIG = os.path.join(HERE, "backup_config.json")
REPARSE = 0x400
SNAP_RE = re.compile(r"^\d{8}_\d{4}(_\d+)?$")
MANIFEST = "manifest.tsv"
INFO = "info.json"


def snapshot_info(dest, name):
    """某一份快照的 info.json；第一版程式做的快照沒有這個檔，回 None。"""
    try:
        with open(os.path.join(dest, name, INFO), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def L(p):
    """加上長路徑前綴，避開 260 字元限制。"""
    p = os.path.abspath(p)
    return p if p.startswith("\\\\?\\") else "\\\\?\\" + p


def to_rel(abs_path):
    p = os.path.abspath(abs_path)
    return p[0].upper() + p[2:].replace("\\", "/")


def norm(p):
    return os.path.normcase(os.path.abspath(p))


def load_config():
    with open(CONFIG, encoding="utf-8") as f:
        return json.load(f)


def list_snapshots(dest):
    """完成的快照（有 manifest.tsv），舊到新。"""
    if not os.path.isdir(dest):
        return []
    out = [n for n in os.listdir(dest)
           if SNAP_RE.match(n) and os.path.isfile(os.path.join(dest, n, MANIFEST))]
    return sorted(out)


def read_manifest(snap_dir):
    m = {}
    with open(os.path.join(snap_dir, MANIFEST), encoding="utf-8") as f:
        for line in f:
            if line.startswith("#"):
                continue
            parts = line.rstrip("\n").split("\t")
            if len(parts) == 3:
                m[parts[0]] = (int(parts[1]), int(parts[2]))
    return m


SKIP_SUFFIXES = (".lock",)   # 程式自己用的鎖檔（console_config.json.lock、projects.json.lock、data\\.lock、reader.lock）不備份；寫在程式裡，不動 backup_config.json


def scan(cfg):
    """回傳 files: {rel: (abs, size, mtime_ns)}、errors、skipped（連結點等）。"""
    ex_names = set(n.lower() for n in cfg["exclude_dir_names"])
    ex_paths = [norm(p) for p in cfg["exclude_paths"]]
    files, errors, skipped = {}, [], []

    def excluded(p):
        n = norm(p)
        return any(n == e or n.startswith(e + os.sep) for e in ex_paths)

    def add_file(path, st):
        if path.lower().endswith(SKIP_SUFFIXES):   # 鎖檔（12-06 總監）：空的、被別的程式鎖著，讀了只會記一筆錯
            return
        files[to_rel(path)] = (path, st.st_size, st.st_mtime_ns)

    def under_link(p):
        """萬用字元可能穿過連結點（例：另一個帳號的 .claude-帳號A\\projects 指向 .claude\\projects），這種不跟。"""
        parent = os.path.dirname(p)
        while parent and os.path.dirname(parent) != parent:
            try:
                if os.lstat(parent).st_file_attributes & REPARSE:
                    return True
            except OSError:
                return False
            parent = os.path.dirname(parent)
        return False

    for pattern in cfg["sources"]:
        for top in sorted(glob.glob(pattern)):
            top = os.path.abspath(top)
            if excluded(top):
                continue
            if under_link(top):
                skipped.append(top)
                continue
            try:
                st = os.lstat(L(top))
            except OSError as e:
                errors.append(f"{top}\t{e}")
                continue
            if st.st_file_attributes & REPARSE:
                skipped.append(top)
                continue
            if not os.path.isdir(L(top)):
                add_file(top, st)
                continue
            stack = [top]
            while stack:
                d = stack.pop()
                try:
                    it = list(os.scandir(L(d)))
                except OSError as e:
                    errors.append(f"{d}\t{e}")
                    continue
                for ent in it:
                    path = os.path.join(d, ent.name)
                    try:
                        st = ent.stat(follow_symlinks=False)
                    except OSError as e:
                        errors.append(f"{path}\t{e}")
                        continue
                    if st.st_file_attributes & REPARSE and (ent.is_dir(follow_symlinks=False) or ent.is_symlink()
                                                             or os.path.isdir(L(path))):
                        skipped.append(path)
                        continue
                    if ent.is_dir(follow_symlinks=False):
                        if ent.name.lower() in ex_names or excluded(path):
                            continue
                        stack.append(path)
                    elif ent.is_symlink():
                        skipped.append(path)
                    else:
                        add_file(path, st)
    return files, errors, skipped


def fmt_bytes(n):
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return f"{n:.1f} {unit}" if unit != "B" else f"{n} B"
        n /= 1024


def now_str():
    return dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def cmd_estimate(cfg):
    t0 = time.time()
    files, errors, skipped = scan(cfg)
    dest = cfg["dest"]
    snaps = list_snapshots(dest)
    prev = read_manifest(os.path.join(dest, snaps[-1])) if snaps else {}
    total = sum(v[1] for v in files.values())
    new = sum(v[1] for r, v in files.items() if prev.get(r) != (v[1], v[2]))
    by_top = {}
    for r, v in files.items():
        parts = r.split("/")
        n = (5 if parts[2:3] == ["projects"] else 3) if parts[1] == "Studio" else 5
        key = "/".join(parts[:n])
        c = by_top.setdefault(key, [0, 0])
        c[0] += 1
        c[1] += v[1]
    for k in sorted(by_top, key=lambda k: -by_top[k][1]):
        print(f"{by_top[k][0]:>8} 個  {fmt_bytes(by_top[k][1]):>10}  {k}")
    print(f"合計 {len(files)} 個檔，{fmt_bytes(total)}；比上一份快照要新寫 {fmt_bytes(new)}"
          f"（上一份：{snaps[-1] if snaps else '無'}）")
    print(f"讀不到 {len(errors)} 個，跳過連結點 {len(skipped)} 個；掃描花 {time.time() - t0:.0f} 秒")


def pick_prunes(snaps, today, daily_days, weekly_weeks):
    """回傳要清掉的快照名。保留：最近 daily_days 天每天最新一份；再往前每週最新一份，留 weekly_weeks 週；最新一份永遠留。"""
    keep, by_day = set(), {}
    for n in snaps:
        by_day.setdefault(dt.datetime.strptime(n[:8], "%Y%m%d").date(), []).append(n)
    weekly = {}
    for day, names in by_day.items():
        age = (today - day).days
        if age < daily_days:
            keep.add(max(names))
        elif age < daily_days + weekly_weeks * 7:
            wk = day.isocalendar()[:2]
            weekly[wk] = max(weekly.get(wk, ""), max(names))
    keep.update(weekly.values())
    if snaps:
        keep.add(snaps[-1])
    return [n for n in snaps if n not in keep]


# ---------------- 清舊快照（工作單 04；本人 12-04 13:40 在文件回覆 i20261204_130452_665 本人同意「直接刪除 7天一次」） ----------------
# 這是唯一不經資源回收筒的刪除：硬連結的快照丟進回收筒不會空出任何空間。只刪 dest 底下、名字是快照格式、
# 裡面有本程式 manifest.tsv、本身不是連結點的資料夾；最新一份永遠不刪；不符合就拒絕並記錯。

PRUNE_EVERY_DAYS = 7


def side_file(key, default):
    return os.path.join(HERE, load_config().get(key, default))


def load_json_file(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def save_json_file(path, obj):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def refuse_reason(dest, name, newest):
    """可以刪就回 None，不行就回原因。"""
    if not SNAP_RE.match(str(name)):
        return "名字不是快照格式"
    if name == newest:
        return "最新一份快照永遠不刪"
    root = os.path.realpath(dest)
    path = os.path.join(root, name)
    try:
        st = os.lstat(path)
    except OSError:
        return "找不到這個資料夾"
    if st.st_file_attributes & REPARSE:
        return "是連結點（junction 或捷徑連結），不刪"
    if os.path.dirname(os.path.realpath(path)) != root:
        return "路徑解析後不在快照資料夾裡"
    if not os.path.isfile(os.path.join(path, MANIFEST)):
        return "裡面沒有本程式的清單檔"
    return None


def delete_snapshot(dest, name, newest):
    why = refuse_reason(dest, name, newest)
    if why:
        return why

    def onerr(func, p, exc):   # 唯讀檔先拿掉唯讀再刪
        os.chmod(p, 0o666)
        func(p)
    shutil.rmtree(L(os.path.join(os.path.realpath(dest), name)), onerror=onerr)
    return None


def usage_bytes(dest, snaps=None):
    """所有快照實際佔用：第一份的全部，加上之後每份跟前一份不一樣的檔（只有這些是新複製的，其餘是硬連結）。只讀清單檔，不掃磁碟。"""
    snaps = list_snapshots(dest) if snaps is None else snaps
    total, prev = 0, {}
    for n in snaps:
        cur = read_manifest(os.path.join(dest, n))
        total += sum(v[0] for r, v in cur.items() if prev.get(r) != v)
        prev = cur
    return total


def update_state(**kw):
    path = state_path()
    st = load_json_file(path, {})
    st.update(kw)
    save_json_file(path, st)


def cmd_prune(cfg, reason):
    dest = cfg["dest"]
    snaps = list_snapshots(dest)
    r = cfg["retention"]
    plan = pick_prunes(snaps, dt.date.today(), r["daily_days"], r["weekly_weeks"])
    rec = {"at": now_str(), "reason": reason, "before": len(snaps), "planned": plan, "deleted": [], "refused": []}
    update_state(prune=rec)   # 刪之前先把名單寫進 backup_state.json
    newest = snaps[-1] if snaps else None
    for n in plan:
        why = delete_snapshot(dest, n, newest)
        if why:
            rec["refused"].append(f"{n}：{why}")
        else:
            rec["deleted"].append(n)
        update_state(prune=rec)
    left = list_snapshots(dest)
    rec["after"] = len(left)
    rec["finished"] = now_str()
    update_state(prune=rec, usage_bytes=usage_bytes(dest, left))
    save_json_file(side_file("prune_file", "backup_prune.json"), {"last": rec["finished"]})
    print(f"清舊快照：清前 {rec['before']} 份，刪掉 {len(rec['deleted'])} 份，拒絕 {len(rec['refused'])} 份，清後 {rec['after']} 份")
    for x in rec["refused"]:
        print("  拒絕：" + x)
    return 0


def prune_due():
    last = load_json_file(side_file("prune_file", "backup_prune.json"), {}).get("last")
    if not last:
        return True
    return dt.datetime.now() - dt.datetime.strptime(last, "%Y-%m-%d %H:%M:%S") >= dt.timedelta(days=PRUNE_EVERY_DAYS)


def record_history(name, new_bytes):
    """每次成功的快照記一筆（日期、新增位元組），給中控台算最近 7 天每天新增多少；只留 60 天。"""
    path = side_file("history_file", "backup_history.json")
    h = load_json_file(path, [])
    h.append({"snapshot": name, "date": name[:8], "new_bytes": new_bytes})
    cut = (dt.date.today() - dt.timedelta(days=60)).strftime("%Y%m%d")
    save_json_file(path, [x for x in h if x["date"] >= cut])


def cmd_prune_dry_run(cfg):
    dest = cfg["dest"]
    snaps = list_snapshots(dest)
    r = cfg["retention"]
    gone = pick_prunes(snaps, dt.date.today(), r["daily_days"], r["weekly_weeks"])
    print(f"現有 {len(snaps)} 份快照；照規則（每天留 {r['daily_days']} 天、每週留 {r['weekly_weeks']} 週）會清掉 {len(gone)} 份：")
    for n in gone:
        print("  " + os.path.join(dest, n))
    partial = [n for n in os.listdir(dest) if n.endswith(".進行中")] if os.path.isdir(dest) else []
    for n in partial:
        print("  （沒跑完的）" + os.path.join(dest, n))
    print("試跑，沒有刪任何東西。")


def state_path():
    return os.path.join(HERE, load_config().get("state_file", "backup_state.json"))


def write_state(state):
    """寫 backup_state.json；last_ok（上一次成功的快照與時間）從舊檔帶過來，這次成功就換成這次。"""
    path = state_path()
    try:
        with open(path, encoding="utf-8") as f:
            old = json.load(f)
    except (OSError, ValueError):
        old = {}
    for k in ("prune", "usage_bytes"):   # 清除紀錄與總佔用由清除那段寫，這裡帶過來不蓋掉
        if k in old and k not in state:
            state[k] = old[k]
    if state.get("ok"):
        state["last_ok"] = {"snapshot": state["snapshot"], "finished": state["finished"], "new_bytes": state["new_bytes"]}
    else:
        state["last_ok"] = old.get("last_ok") or ({"snapshot": old["snapshot"], "finished": old["finished"], "new_bytes": old.get("new_bytes", 0)}
                                                  if old.get("ok") else None)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def cmd_snapshot(cfg):
    dest = cfg["dest"]
    os.makedirs(dest, exist_ok=True)
    lock = os.path.join(dest, ".running")
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        os.write(fd, f"{os.getpid()} {now_str()}".encode())
        os.close(fd)
    except FileExistsError:
        if time.time() - os.path.getmtime(lock) < 12 * 3600:
            print(f"已經有一份快照在跑（{lock}），這次不跑。")
            return 2
        os.replace(lock, lock + ".stale")
        return cmd_snapshot(cfg)

    t0 = time.time()
    state = {"started": now_str(), "finished": None, "snapshot": None, "ok": False,
             "files": 0, "linked": 0, "copied": 0, "new_bytes": 0, "total_bytes": 0,
             "skipped_links": 0, "error_count": 0, "errors": []}
    errors = []
    try:
        name = dt.datetime.now().strftime("%Y%m%d_%H%M")
        i = 2
        while os.path.exists(os.path.join(dest, name)):
            name = dt.datetime.now().strftime("%Y%m%d_%H%M") + f"_{i}"
            i += 1
        work = os.path.join(dest, name + ".進行中")
        os.makedirs(work)
        state["snapshot"] = name

        snaps = list_snapshots(dest)
        prev_dir = os.path.join(dest, snaps[-1]) if snaps else None
        prev = read_manifest(prev_dir) if prev_dir else {}
        print(f"[{now_str()}] 掃描來源…（上一份：{snaps[-1] if snaps else '無'}）", flush=True)
        files, scan_err, skipped = scan(cfg)
        errors.extend(scan_err)
        state["skipped_links"] = len(skipped)
        print(f"[{now_str()}] 掃到 {len(files)} 個檔，{fmt_bytes(sum(v[1] for v in files.values()))}；開始寫入", flush=True)

        dirs = sorted({os.path.dirname(os.path.join(work, r)) for r in files})
        for d in dirs:
            os.makedirs(L(d), exist_ok=True)

        def one(rel):
            src, size, mtime = files[rel]
            dst = L(os.path.join(work, rel))
            if prev.get(rel) == (size, mtime):
                try:
                    os.link(L(os.path.join(prev_dir, rel)), dst)
                    return rel, "link", 0, None
                except OSError:
                    pass  # 上一份缺檔或連結數到上限，改成複製
            try:
                shutil.copy2(L(src), dst)
                return rel, "copy", size, None
            except OSError as e:
                return rel, "error", 0, f"{src}\t{e}"

        ok_rels = []
        rels = sorted(files)
        done = 0
        with cf.ThreadPoolExecutor(max_workers=cfg.get("workers", 8)) as ex:
            for start in range(0, len(rels), 2000):
                for rel, kind, nbytes, err in ex.map(one, rels[start:start + 2000]):
                    if kind == "error":
                        errors.append(err)
                        continue
                    ok_rels.append(rel)
                    state["linked" if kind == "link" else "copied"] += 1
                    state["new_bytes"] += nbytes
                done += len(rels[start:start + 2000])
                if done % 20000 < 2000:
                    print(f"[{now_str()}] {done}/{len(rels)}，新寫 {fmt_bytes(state['new_bytes'])}", flush=True)

        with open(os.path.join(work, MANIFEST), "w", encoding="utf-8", newline="\n") as f:
            f.write("# path\tsize\tmtime_ns\n")
            for rel in sorted(ok_rels):
                f.write(f"{rel}\t{files[rel][1]}\t{files[rel][2]}\n")
        if errors:
            with open(os.path.join(work, "errors.txt"), "w", encoding="utf-8") as f:
                f.write("\n".join(errors) + "\n")
        state["files"] = len(ok_rels)
        state["total_bytes"] = sum(files[r][1] for r in ok_rels)
        # 這一份實際多佔的空間（只算新複製的；連結的不佔），中控台加總各份算備份總共佔多少
        with open(os.path.join(work, INFO), "w", encoding="utf-8") as f:
            json.dump({"files": state["files"], "new_bytes": state["new_bytes"], "total_bytes": state["total_bytes"],
                       "seconds": round(time.time() - t0, 1), "errors": len(errors)}, f, ensure_ascii=False)
        os.rename(work, os.path.join(dest, name))

        state["ok"] = True
    except Exception as e:  # 整份失敗（不是單檔讀不到）
        errors.append(f"整份失敗\t{type(e).__name__}: {e}")
        raise
    finally:
        state["finished"] = now_str()
        state["seconds"] = round(time.time() - t0, 1)
        state["error_count"] = len(errors)
        state["errors"] = errors[:200]
        write_state(state)
        try:
            os.remove(lock)
        except OSError:
            pass
    print(f"[{now_str()}] 完成 {state['snapshot']}：{state['files']} 個檔（連結 {state['linked']}、複製 {state['copied']}），"
          f"新寫 {fmt_bytes(state['new_bytes'])}，花 {state['seconds']:.0f} 秒；讀不到 {len(errors)} 個；跳過連結點 {state['skipped_links']} 個")
    record_history(state["snapshot"], state["new_bytes"])
    if prune_due():
        cmd_prune(cfg, "距上次清除滿 %d 天" % PRUNE_EVERY_DAYS)
    else:
        update_state(usage_bytes=usage_bytes(dest))
    # 工作單 05：每月 1 號跑完快照後清落選區滿 30 天的批次（不另外加排程）
    try:
        import rejected_purge
        if rejected_purge.monthly_due():
            rejected_purge.run(apply=True, reason="每月自動")
    except Exception as e:  # noqa: BLE001 -- 落選區清除失敗不影響快照結果，記下來
        update_state(rejected_error=f"{now_str()} {type(e).__name__}: {e}")
    # 12-14 本人卡 i20261214_172451_041：各專案 work 底下 AI 改檔前留的 .bak（超過 7 天）用剛拍好的這份快照核對，對得上的清掉（bak_clean.py）
    try:
        import bak_clean
        rec, _ = bak_clean.run(os.path.join(dest, state["snapshot"]), apply=True)
        update_state(bak_clean={k: rec[k] for k in ("at", "mode", "cleaned", "cleaned_mb", "kept_n")})
    except Exception as e:  # noqa: BLE001 -- 清 .bak 失敗不影響快照結果，記下來
        update_state(bak_clean_error=f"{now_str()} {type(e).__name__}: {e}")
    return 0


def main():
    if sys.stdout is None:   # 排程用 pythonw 跑，沒有主控台：輸出寫進記錄檔
        sys.stdout = sys.stderr = open(os.path.join(HERE, "backup_snapshot.log"), "a", encoding="utf-8")
    else:
        sys.stdout.reconfigure(encoding="utf-8")
    cfg = load_config()
    if "--estimate" in sys.argv:
        return cmd_estimate(cfg)
    if "--prune-dry-run" in sys.argv:
        return cmd_prune_dry_run(cfg)
    if sys.argv[1:] == ["--prune"]:   # 不等 7 天，現在照保留規則清（每次跑快照會自己判斷，這是手動用）
        if os.path.exists(os.path.join(cfg["dest"], ".running")):
            print("快照正在跑，這次不清。")
            return 2
        return cmd_prune(cfg, "手動")
    if len(sys.argv) > 1:
        print(__doc__)
        return 1
    return cmd_snapshot(cfg)


if __name__ == "__main__":
    sys.exit(main() or 0)
