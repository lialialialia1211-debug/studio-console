# -*- coding: utf-8 -*-
"""從快照拿回檔案（工作單 01，12-04）。

用法：
  python backup_restore.py --list
      列出所有快照
  python backup_restore.py <快照> <路徑…>
      把檔案複製回原位置。<快照> 是資料夾名（20261204_1400）、日期開頭（20261204，取那天最新）或 latest。
      <路徑> 可寫原路徑（D:\\work\\projects\\demo\\work\\a.md）或快照裡的相對路徑（D/work/projects/demo/work/a.md）；
      是資料夾就拿回底下全部的檔。原位置已有同名而且不一樣的檔，現在那份先改名成 <名>.還原前_<時間> 再放；一樣的就略過。
  python backup_restore.py <快照> --diff <專案或路徑>
      列出「那份快照有、現在沒有或不一樣」的檔。<專案> 可寫代號（例：demo）或中文名（例：示範專案）。
"""
import datetime as dt
import json
import os
import shutil
import sys
import time

from backup_snapshot import L, MANIFEST, list_snapshots, load_config, read_manifest

import console_config as _cfg  # noqa: E402  12-04 C3：沒有設定檔時照舊
PROJECTS = _cfg.path("projects_dir", os.path.join(os.path.expanduser("~"), "中控台工作室", "projects"))


def resolve_snapshot(dest, name):
    snaps = list_snapshots(dest)
    if not snaps:
        sys.exit("還沒有任何快照。")
    if name in ("latest", "最新"):
        return snaps[-1]
    if name in snaps:
        return name
    hits = [s for s in snaps if s.startswith(name)]
    if not hits:
        sys.exit(f"找不到快照 {name}。現有：{', '.join(snaps)}")
    return hits[-1]


def to_rel(p):
    p = p.strip().strip('"')
    if len(p) > 1 and p[1] == ":":
        p = os.path.abspath(p)
        return p[0].upper() + p[2:].replace("\\", "/").rstrip("/")
    return p.replace("\\", "/").strip("/")


def to_abs(rel):
    return rel[0] + ":\\" + rel[2:].replace("/", "\\")


def select(manifest, rel):
    key = rel.lower()
    return sorted(r for r in manifest if r.lower() == key or r.lower().startswith(key + "/"))


def project_prefix(arg):
    if ":" in arg or "/" in arg or "\\" in arg:
        return to_rel(arg)
    for code in os.listdir(PROJECTS):
        pj = os.path.join(PROJECTS, code, "project.json")
        names = {code}
        try:
            with open(pj, encoding="utf-8") as f:
                info = json.load(f)
            names |= {info.get("name", ""), info.get("url_folder", "")}
        except (OSError, ValueError):
            pass
        if arg in names:
            return to_rel(os.path.join(PROJECTS, code))
    sys.exit(f"找不到專案 {arg}（可寫代號或中文名，或直接給路徑）")


def same(path, entry):
    try:
        st = os.stat(L(path))
    except OSError:
        return None
    return (st.st_size, st.st_mtime_ns) == entry


def cmd_diff(snap_dir, manifest, arg):
    prefix = project_prefix(arg)
    rels = select(manifest, prefix)
    missing, changed = [], []
    for r in rels:
        s = same(to_abs(r), manifest[r])
        if s is None:
            missing.append(r)
        elif not s:
            changed.append(r)
    print(f"快照 {os.path.basename(snap_dir)} 在 {prefix} 底下有 {len(rels)} 個檔：現在沒有 {len(missing)} 個、不一樣 {len(changed)} 個")
    for r in missing:
        print(f"  現在沒有\t{to_abs(r)}")
    for r in changed:
        print(f"  不一樣\t{to_abs(r)}")


def cmd_restore(snap_dir, manifest, paths):
    t0 = time.time()
    stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    restored, kept, skipped = 0, [], 0
    targets = []
    for p in paths:
        rels = select(manifest, to_rel(p))
        if not rels:
            sys.exit(f"快照裡沒有 {p}（快照裡的路徑寫法例：D/Studio/projects/idle/work/a.md）")
        targets.extend(rels)
    for r in dict.fromkeys(targets):
        dst = to_abs(r)
        src = os.path.join(snap_dir, r)
        s = same(dst, manifest[r])
        if s:
            skipped += 1
            continue
        if s is False:
            old = f"{dst}.還原前_{stamp}"
            os.rename(L(dst), L(old))
            kept.append(old)
        os.makedirs(L(os.path.dirname(dst)), exist_ok=True)
        shutil.copy2(L(src), L(dst))  # 用複製不用連結，免得之後改檔連快照一起改到
        restored += 1
        print(f"  拿回\t{dst}")
    for k in kept:
        print(f"  原本那份改名留著\t{k}")
    print(f"從 {os.path.basename(snap_dir)} 拿回 {restored} 個檔，已一樣略過 {skipped} 個，改名留著 {len(kept)} 個；花 {time.time() - t0:.1f} 秒")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    args = sys.argv[1:]
    dest = load_config()["dest"]
    if not args or args[0] in ("-h", "--help"):
        print(__doc__)
        return
    if args[0] == "--list":
        for s in list_snapshots(dest):
            print(s)
        return
    snap = resolve_snapshot(dest, args[0])
    snap_dir = os.path.join(dest, snap)
    manifest = read_manifest(snap_dir)
    rest = args[1:]
    if rest[:1] == ["--diff"] and len(rest) == 2:
        cmd_diff(snap_dir, manifest, rest[1])
    elif rest and "--diff" not in rest:
        cmd_restore(snap_dir, manifest, rest)
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
