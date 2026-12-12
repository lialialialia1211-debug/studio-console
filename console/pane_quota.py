"""各格的額度狀態（總監 12-05 派；本人 00:08：「額度滿了應該要顯示……我根本無法辨識」）。只讀，不改任何東西。

兩個來源，取最省的現成資料：
  帳號：claude_usage\\usage.json（各帳號的狀態列每次重畫時寫：5 小時與 7 天的用量百分比、幾點重置、updated 資料時間）。
        用量到 100% 而且重置時間還沒到＝這個帳號額度用完，同帳號的格子一起標。
  格子：該格 Claude 對話紀錄最後一段。撞上限時系統會寫一則「You've hit your … limit · resets 9:30pm (Asia/Taipei)」；
        它之後沒有正常回覆、也沒有「額度限制已解除」的註記、重置時間也還沒到＝這一格額度用完（含只限某個模型的上限，
        帳號的百分比看不到這種）。重置時間過了就算已恢復（畫面不再停在舊的那句）。
讀不到（找不到格子的對話、檔案打不開）就回 read=False，頁面顯示「讀不到」，不拿舊數字當現況。

格子→對話：herdr pane process-info 的程序號 → ~\\.claude*\\sessions\\<程序號>.json 的 sessionId → ~\\.claude*\\projects\\*\\<sessionId>.jsonl。
程序號每格快取 5 分鐘（home_status --loop 是同一個行程，模組變數留著）。
"""
import glob
import json
import os
import re
import subprocess
import time
from datetime import datetime, timedelta

HOME = os.path.expanduser("~")
HERDR = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Herdr", "bin", "herdr.exe")
TAIL = 512 * 1024
PID_TTL = 300
LIMIT_RE = re.compile(r"hit your (.{0,40}?)limit\b(?:.*?resets\s+(.+?))?(?:\s*\(([^)]*)\))?\s*$", re.I | re.S)
MONTHS = {m: i + 1 for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"))}
KIND = {"5-hour": "5 小時", "weekly": "本週", "opus": "Opus", "session": "這一輪"}
_pids = {}     # pane -> (時間, [程序號])
_paths = {}    # sessionId -> 對話檔


def _load(p, d=None):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return d


def parse_reset(text, at):
    """「9:30pm」「3am」「Dec 8, 8am」「Dec 8 at 8:00am」→ 本機時間 datetime（在 at 之後的第一次）；讀不懂回 None。"""
    if not text:
        return None
    t = text.strip().lower().replace(" at ", " ").replace(",", " ")
    m = re.search(r"(\d{1,2})(?::(\d{2}))?\s*(am|pm)", t)
    if not m:
        return None
    h, mi = int(m.group(1)) % 12 + (12 if m.group(3) == "pm" else 0), int(m.group(2) or 0)
    d = re.search(r"\b(" + "|".join(MONTHS) + r")[a-z]*\.?\s+(\d{1,2})\b", t)
    if d:
        try:
            r = at.replace(month=MONTHS[d.group(1)], day=int(d.group(2)), hour=h, minute=mi, second=0, microsecond=0)
        except ValueError:
            return None
        return r if r >= at - timedelta(hours=1) else r.replace(year=r.year + 1)
    r = at.replace(hour=h, minute=mi, second=0, microsecond=0)
    return r if r > at else r + timedelta(days=1)


def scan_tail(lines):
    """對話檔最後幾行（舊到新）→ 最後一次撞上限 {"at","until","kind","text","active_raw"}，沒有就 None。
    active_raw：它之後沒有正常回覆、也沒有解除註記（還要再看重置時間到了沒）。"""
    last = None
    for ln in lines:
        if not ln.startswith("{") or ln.startswith('{"type":"api-request'):
            continue
        try:
            o = json.loads(ln)
        except ValueError:
            continue
        ts = o.get("timestamp")
        if o.get("type") == "assistant":
            msg = o.get("message") or {}
            txt = " ".join(c.get("text", "") for c in msg.get("content") or [] if isinstance(c, dict) and c.get("type") == "text")
            m = LIMIT_RE.search(txt) if o.get("isApiErrorMessage") else None
            if m:
                at = _local(ts)
                kind = m.group(1).strip().lower()
                last = {"at": at, "until": parse_reset(m.group(2), at) if at else None, "kind": KIND.get(kind, kind or ""),
                        "text": txt.strip()[:120], "active_raw": True}
            elif last and msg.get("model") != "<synthetic>":
                last["active_raw"] = False   # 之後有正常回覆：已經恢復
        elif o.get("type") == "user" and o.get("usageLimitNote") == "release" and last and _local(ts) and last["at"] and _local(ts) > last["at"]:
            last["active_raw"] = False
    return last


def _local(ts):
    try:
        return datetime.fromisoformat(str(ts).replace("Z", "+00:00")).astimezone().replace(tzinfo=None)
    except (ValueError, TypeError):
        return None


def _why(e):
    """讀不到時給頁面看的原因（12-06 C8 重測：不能帶本機路徑）。檔案類錯誤只帶系統說明、不帶檔名（同 home_status.err_text）；
    其他錯誤的字裡若有路徑樣子的片段也換掉。"""
    msg = (e.strerror or "") if isinstance(e, OSError) else str(e)
    msg = (msg.strip().splitlines() or [""])[0]
    msg = re.sub(r"(?:[A-Za-z]:[\\/]|\\\\|/(?:Users|home)/)\S*", "（路徑）", msg)[:80]
    return "%s：%s" % (type(e).__name__, msg) if msg else type(e).__name__


def _pane_pids(pane):
    c = _pids.get(pane)
    if c and time.time() - c[0] < PID_TTL:
        return c[1]
    r = subprocess.run([HERDR, "pane", "process-info", "--pane", pane], capture_output=True, timeout=8,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if r.returncode != 0:
        raise RuntimeError("herdr process-info %s" % pane)
    info = (json.loads(r.stdout.decode("utf-8", "replace")).get("result") or {}).get("process_info") or {}
    pids = [p.get("pid") for p in info.get("foreground_processes") or [] if p.get("pid")]
    _pids[pane] = (time.time(), pids)
    return pids


def _session_file(pane):
    for pid in _pane_pids(pane):
        for d in glob.glob(os.path.join(HOME, ".claude*", "sessions", "%s.json" % pid)):
            sid = (_load(d, {}) or {}).get("sessionId")
            if not sid:
                continue
            p = _paths.get(sid)
            if p and os.path.isfile(p):
                return p
            for f in glob.glob(os.path.join(HOME, ".claude*", "projects", "*", sid + ".jsonl")):
                _paths[sid] = f
                return f
    return None


def _tail_lines(path):
    with open(path, "rb") as f:
        f.seek(0, 2)
        size = f.tell()
        f.seek(max(0, size - TAIL))
        lines = f.read().decode("utf-8", "replace").split("\n")
    return lines[1:] if size > TAIL else lines


def _file_of_session(sid, config_dir=None):
    """橋樑的格直接給對話編號（12-05 C8）：先找橋樑說的那一格帳號資料夾（12-06 C8：格子的 CLAUDE_CONFIG_DIR 可能不在使用者資料夾），
    再找 ~\\.claude*\\projects\\*\\<編號>.jsonl。"""
    if not re.fullmatch(r"[0-9a-fA-F-]{8,64}", sid or ""):
        return None
    p = _paths.get(sid)
    if p and os.path.isfile(p):
        return p
    roots = ([os.path.join(glob.escape(config_dir), "projects")] if config_dir else []) + [os.path.join(HOME, ".claude*", "projects")]
    for r in roots:
        for f in glob.glob(os.path.join(r, "*", sid + ".jsonl")):
            _paths[sid] = f
            return f
    return None


def pane_limit(pane, now=None, session=None, config_dir=None):
    """{"read": bool, "src_at": 對話最後一筆時間, "limit": {...}|None}。session：橋樑給的 Claude 對話編號（有就不問 Herdr）；
    config_dir：橋樑說的這一格帳號資料夾（先找這裡）。"""
    now = now or datetime.now()
    try:
        f = _file_of_session(session, config_dir) if session is not None else _session_file(pane)
        if not f:
            return {"read": False, "why": "找不到這一格的對話紀錄"}
        lim = scan_tail(_tail_lines(f))
        mt = datetime.fromtimestamp(os.path.getmtime(f))
    except Exception as e:   # 讀不到就說讀不到
        return {"read": False, "why": _why(e)}
    out = {"read": True, "src_at": mt.strftime("%Y-%m-%d %H:%M")}
    if lim and lim["at"] and now - lim["at"] < timedelta(hours=24):
        active = lim["active_raw"] and (lim["until"] is None or lim["until"] > now)
        out["limit"] = {"at": lim["at"].strftime("%Y-%m-%d %H:%M"), "until": lim["until"].strftime("%Y-%m-%d %H:%M") if lim["until"] else None,
                        "kind": lim["kind"], "active": bool(active)}
    return out


def effort_of(session, config_dir=None):
    """這段 Claude 對話實際用的思考程度：對話紀錄檔尾最後一筆 type=assistant 的最上層 effort（例 "high"）。
    只讀檔尾（TAIL）；找不到檔、檔尾沒有 assistant 或沒有這欄都回 None（頁面顯示「—」）。"""
    try:
        f = _file_of_session(session, config_dir)
        if not f:
            return None
        for ln in reversed(_tail_lines(f)):
            if '"assistant"' not in ln:
                continue
            try:
                x = json.loads(ln)
            except ValueError:
                continue
            if x.get("type") == "assistant":
                e = x.get("effort")
                return e if isinstance(e, str) and e and len(e) <= 20 else None
    except OSError:
        return None
    return None


def _codex_file(session, config_dir):
    """Codex 的對話紀錄：<CODEX_HOME>\\sessions\\年\\月\\日\\rollout-<時間>-<對話編號>.jsonl（橋樑從這裡找到編號，同一個檔）。"""
    if not re.fullmatch(r"[0-9a-fA-F-]{8,64}", session or "") or not config_dir:
        return None
    hits = glob.glob(os.path.join(glob.escape(config_dir), "sessions", "*", "*", "*", "rollout-*-%s.jsonl" % session))
    return max(hits, key=os.path.getmtime) if hits else None


def _window_kind(minutes):
    if not isinstance(minutes, (int, float)) or minutes <= 0:
        return "Codex"
    if minutes <= 300:
        return "Codex 5 小時"
    if minutes <= 7 * 24 * 60:
        return "Codex 本週"
    return "Codex %d 天" % round(minutes / 1440)


def codex_limit(session, config_dir, now=None):
    """Codex 格的額度（12-06 C8；橋樑模式首頁用）。讀對話紀錄最後一筆 token_count 的 rate_limits：
    primary／secondary 各有 used_percent、window_minutes、resets_at（秒）。用到 100% 而且重置時間還沒到＝這一格額度用完。
    回的樣子跟 pane_limit 一樣，另外帶 used：[{"kind","pct","resets"}]（頁面可顯示百分比）。讀不到就 read=False。"""
    now = now or datetime.now()
    try:
        f = _codex_file(session, config_dir)
        if not f:
            return {"read": False, "why": "找不到這一格的 Codex 對話紀錄"}
        rl = None
        for ln in reversed(_tail_lines(f)):
            if '"rate_limits"' not in ln:
                continue
            try:
                d = json.loads(ln)
            except ValueError:
                continue
            x = (d.get("payload") or {}).get("rate_limits")
            if isinstance(x, dict):
                rl = x
                break
        mt = datetime.fromtimestamp(os.path.getmtime(f))
    except Exception as e:   # 讀不到就說讀不到
        return {"read": False, "why": _why(e)}
    out = {"read": True, "src_at": mt.strftime("%Y-%m-%d %H:%M")}
    if rl is None:
        out["why"] = "這一格還沒有用量紀錄"
        return out
    used = []
    for k in ("primary", "secondary"):
        w = rl.get(k)
        if not isinstance(w, dict) or not isinstance(w.get("used_percent"), (int, float)):
            continue
        reset = w.get("resets_at") if isinstance(w.get("resets_at"), (int, float)) else None
        u = {"kind": _window_kind(w.get("window_minutes")), "pct": round(float(w["used_percent"]), 1),
             "resets": datetime.fromtimestamp(reset).strftime("%Y-%m-%d %H:%M") if reset else None}
        used.append(u)
        if w["used_percent"] >= 100 and (reset is None or datetime.fromtimestamp(reset) > now) and "limit" not in out:
            out["limit"] = {"at": mt.strftime("%Y-%m-%d %H:%M"), "until": u["resets"], "kind": u["kind"], "active": True}
    out["used"] = used
    return out


def account_state(a, now_ts=None):
    """usage.json 的一個帳號 → {"limited": bool, "until": 秒, "kind": "5 小時"/"本週"}。只看重置時間還沒到的那一輪。"""
    now_ts = now_ts or time.time()
    for pct, reset, kind in (("five_pct", "five_resets_at", "5 小時"), ("week_pct", "resets_at", "本週")):
        p, r = a.get(pct), a.get(reset)
        if isinstance(p, (int, float)) and p >= 100 and isinstance(r, (int, float)) and r > now_ts:
            return {"limited": True, "until": r, "kind": kind}
    return {"limited": False}
