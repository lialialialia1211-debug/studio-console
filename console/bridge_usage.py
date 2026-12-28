"""橋樑模式的「各專案今天用了多少」（首頁花費；12-06 C8）。Herdr 模式照舊用 claude_usage\\usage_by_project.py，這支只在橋樑模式用。

做法跟 Herdr 版同一套：讀 Claude 對話紀錄裡每則回覆附的用量，照「這則回覆在哪個資料夾做的」對到專案加總。差在兩處：
  - 去哪找對話紀錄：橋樑說的每一格帳號資料夾（config_dir，格子的 CLAUDE_CONFIG_DIR）底下的 projects，不是固定的 ~\\.claude。
  - 資料夾怎麼對到專案：橋樑格子清單的 cwd 與 project（不讀 Herdr 的 registry.json、roles.json）。
    今天出現過的對應都記在狀態檔，格子中途關掉或重開，前面用掉的照樣算回它的專案。
「用量點數」是估計值：輸入 ×1、寫入快取 ×1.25、讀快取 ×0.1、輸出 ×5，再照模型加權（Fable 10、Opus 5、Sonnet 3、Haiku 1）。
看占比用，不是帳單。對不到任何格子資料夾的算「其他」（首頁再照設定的專案過濾）。
Codex 格不算點數（計價方式不同，混在一起會失真）：有 Codex 格時回 note 說明。
增量讀取：記住每個檔讀到哪裡，只讀新增的部分；換日從頭算。
"""
import glob
import json
import os
import time

MODEL_W = (("fable", 10), ("mythos", 10), ("opus", 5), ("sonnet", 3), ("haiku", 1))


def points(model, u):
    w = next((v for k, v in MODEL_W if k in (model or "").lower()), 5)
    return w * (u.get("input_tokens", 0) + 1.25 * u.get("cache_creation_input_tokens", 0)
                + 0.1 * u.get("cache_read_input_tokens", 0) + 5 * u.get("output_tokens", 0)) / 1e6


def _key(p):
    return os.path.normcase(os.path.normpath(p or ""))


def project_of(cwd, m):
    """最長的、包住這個資料夾的格子資料夾的專案；都不包就是「其他」。"""
    c = _key(cwd)
    best = ""
    for k in m:
        if (c == k or c.startswith(k.rstrip("\\/") + os.sep)) and len(k) > len(best):
            best = k
    return m[best] if best else "其他"


def _load(p, default):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def today(rows, state_path, now=None):
    """rows：pane_backend.bridge_rows() 的樣子（kind、cwd、project、config_dir）。回 {"day","items","total_points"[,"note"]}。"""
    now = now or time.time()
    day = time.strftime("%Y-%m-%d", time.localtime(now))
    st = _load(state_path, {})
    if st.get("day") != day:
        st = {"day": day, "files": {}, "by": {}, "seen": [], "cwds": {}, "dirs": []}
    for r in rows:
        if r.get("kind") == "claude" and r.get("cwd") and r.get("project"):
            st["cwds"][_key(r["cwd"])] = str(r["project"])
        if r.get("kind") == "claude":   # 舊版橋樑不給 config_dir：當作預設的使用者資料夾\.claude
            cd = r.get("config_dir") or os.path.join(os.path.expanduser("~"), ".claude")
            if cd not in st["dirs"]:
                st["dirs"].append(cd)
    start = time.mktime(time.strptime(day, "%Y-%m-%d"))
    seen = set(st["seen"])
    for cd in st["dirs"]:
        for path in glob.glob(os.path.join(glob.escape(cd), "projects", "*", "*.jsonl")):
            try:
                if os.path.getmtime(path) < start:
                    continue
                size = os.path.getsize(path)
            except OSError:
                continue
            off = st["files"].get(path, 0)
            if off > size:
                off = 0
            if off == size:
                continue
            with open(path, "rb") as f:   # 一行一行讀：對話檔有 3 GB 的，整個讀進來再切行要用到三倍記憶體（12-28）
                f.seek(off)
                for line in f:
                    if not line.endswith(b"\n"):
                        break   # 還在寫的最後一行，下一輪再讀
                    off += len(line)
                    if b'"usage"' not in line:
                        continue
                    try:
                        d = json.loads(line.decode("utf-8", "replace"))
                    except ValueError:
                        continue
                    msg = d.get("message") or {}
                    u = msg.get("usage")
                    ts = d.get("timestamp") or ""
                    if not isinstance(u, dict) or d.get("type") != "assistant" or not ts:
                        continue
                    try:   # 這則回覆在本地時間的哪一天
                        t = time.mktime(time.strptime(ts[:19], "%Y-%m-%dT%H:%M:%S")) - time.timezone
                    except ValueError:
                        continue
                    if t < start:
                        continue
                    k = (msg.get("id") or "") + (d.get("requestId") or "")
                    if k in seen:   # 同一則回覆每個內容段都會寫一次
                        continue
                    seen.add(k)
                    p = project_of(d.get("cwd"), st["cwds"])
                    st["by"][p] = st["by"].get(p, 0.0) + points(msg.get("model"), u)
            st["files"][path] = off
    st["seen"] = list(seen)[-200000:]
    tmp = state_path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False)
    os.replace(tmp, state_path)
    total = sum(st["by"].values()) or 1.0
    items = sorted(({"project": k, "points": round(v, 1), "pct": round(100 * v / total)} for k, v in st["by"].items()),
                   key=lambda x: -x["points"])
    out = {"day": day, "items": items, "total_points": round(total, 1)}
    if any(r.get("kind") == "codex" for r in rows):
        out["note"] = "Codex 格不算點數（計價方式不同）"
    return out
