"""圖轉影片開跑通知（12-08 本人選「做這三項」第三項）：home_status --loop 每一輪讀家裡 5090 的 ComfyUI 佇列時順便看一眼，
佇列裡出現新的圖轉影片工作流，就在總監對話寫一行系統訊息：新進幾段、佇列裡共幾段、這台當下可用記憶體幾 GB、誰送的（佇列的 client_id 與專案）。
只讀佇列，不停任何程序、不改佇列。同一個 prompt_id 只通知一次（記在 控制台\\video_notice.json，最多記 500 個）。
起因：12-08 晚一格一次排 8 段圖轉影片，可用記憶體掉到 3 GB、把監看擠掉，事前沒人知道。
"""
import json
import os
import re
import time

VIDEO_NODE = re.compile(r"ImageToVideo|I2V|Img2Vid", re.I)   # 圖轉影片的節點（例：MiniMaxH3ImageToVideo、WanImageToVideo）
ANY_VIDEO = re.compile(r"video", re.I)
KEEP = 500


def is_i2v(prompt):
    """這份 ComfyUI 工作流（API 格式）是不是圖轉影片：有圖轉影片節點；或有影片節點又有 LoadImage。"""
    if not isinstance(prompt, dict):
        return False
    types = [str(n.get("class_type") or "") for n in prompt.values() if isinstance(n, dict)]
    if any(VIDEO_NODE.search(t) for t in types):
        return True
    return any(ANY_VIDEO.search(t) for t in types) and any(t.startswith("LoadImage") for t in types)


def video_items(q):
    """佇列（/queue 的回應）裡的圖轉影片：[(prompt_id, prompt, client_id)]，正在跑的在前。"""
    out = []
    for key in ("queue_running", "queue_pending"):
        for it in (q or {}).get(key) or []:
            if not isinstance(it, list) or len(it) < 3:
                continue
            pid, prompt = str(it[1]), it[2]
            extra = it[3] if len(it) > 3 and isinstance(it[3], dict) else {}
            if is_i2v(prompt):
                out.append((pid, prompt, str(extra.get("client_id") or "")[:40]))
    return out


def avail_gb():
    """這台當下可用的實體記憶體（GB）；讀不到回 None。"""
    try:
        import ctypes
        from ctypes import wintypes

        class M(ctypes.Structure):
            _fields_ = [("dwLength", wintypes.DWORD), ("dwMemoryLoad", wintypes.DWORD), ("ullTotalPhys", ctypes.c_uint64),
                        ("ullAvailPhys", ctypes.c_uint64), ("a", ctypes.c_uint64), ("b", ctypes.c_uint64), ("c", ctypes.c_uint64),
                        ("d", ctypes.c_uint64), ("e", ctypes.c_uint64)]
        m = M()
        m.dwLength = ctypes.sizeof(M)
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
            return None
        return round(m.ullAvailPhys / 1073741824.0, 1), round(m.ullTotalPhys / 1073741824.0, 1)
    except Exception:  # noqa: BLE001
        return None


def _load_seen(path):
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        return [str(x) for x in d.get("seen", [])] if isinstance(d, dict) else []
    except (OSError, ValueError):
        return []


def display_name(p, projects=None):
    """佇列查到的名字（資料夾名或對照表給的舊名）→ 中控台專案顯示名；對不到就原樣。"""
    if not p:
        return p
    if projects is None:
        import console_lib as L
        try:
            projects = L.site_projects()
        except Exception:
            projects = []
    for x in projects or []:
        name = x.get("name") if isinstance(x.get("name"), str) and x["name"].strip() else x.get("path")
        keys = {x.get("path"), x.get("name")} | set(x.get("old_names") or [])
        if p in keys:
            return name
    return p


def check(q, project_of, state_path, director_data, mem=None, now=None):
    """看一次佇列；有新的圖轉影片就寫一行。回寫出去的那一行（沒寫回 None）。
    project_of(prompt) → 專案名；mem＝(可用 GB, 總共 GB)，沒給就自己讀；director_data＝總監的 控制台\\data。"""
    items = video_items(q)
    if not items:
        return None
    seen = _load_seen(state_path)
    new = [x for x in items if x[0] not in seen]
    if not new:
        return None
    import console_lib as L
    mem = mem if mem is not None else avail_gb()
    who = []
    for _pid, prompt, cid in new:
        p = display_name(project_of(prompt)) if project_of else ""
        tag = "、".join(x for x in (p if p and p != "未標記" else "", cid) if x) or "查不到"
        if tag not in who:
            who.append(tag)
    text = "〔系統〕家裡 5090 有新的圖轉影片排進去：新進 %d 段，佇列裡圖轉影片共 %d 段；這台現在可用記憶體 %s；送的：%s。圖轉影片很吃記憶體，同時開的東西可能被擠掉。這一行是系統自動寫的，不是本人說的話。" % (
        len(new), len(items), ("%.1f GB（共 %.0f GB）" % mem) if mem else "讀不到", "；".join(who))
    rec = {"id": L.new_id("s"), "at": now or L.now_ts(), "from": "system", "who": "系統", "kind": "video_notice", "text": text,
           "data": {"op": "video_notice", "new": [x[0] for x in new], "total": len(items), "avail_gb": mem[0] if mem else None}}
    if not os.path.isdir(director_data):
        return None
    with L.DataLock(director_data):
        L.append_line(director_data, "chat.jsonl", rec)
    seen = (seen + [x[0] for x in new])[-KEEP:]
    tmp = "%s.%d.tmp" % (state_path, os.getpid())
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"updated": time.strftime("%Y-%m-%d %H:%M:%S"), "seen": seen}, f, ensure_ascii=False)
    os.replace(tmp, state_path)
    return rec
