"""換一格 AI 視窗的模型（開工清單 C12，工作單 17；本人 12-04 16:02 通過第二版示意）。

    python pane_model.py <格> <模型> [--by 誰按的]
    例：python pane_model.py w1:p1 claude-sonnet-5-5 --by 總監

五步，全自動，失敗就停下並寫明卡在哪，不自動重試：
  1 記下新模型：先把 roles.json 備份到工作室資料夾的 backup\\，再把這一格的 model 改成新的
  2 等這格做完手上的事：Herdr 與 roster.js 都讀到這格「閒著」連續兩次（隔 3 秒）才往下；工作中就一直等（最多 3 小時），不強切
  3 結束這格的 AI：對這格送兩次 Ctrl+C（herdr pane send-keys，只送按鍵、不送任何文字；本人 16:02 同意的例外，只限換模型、只在那格閒著時），
    等 claude 程式結束（最多 20 秒）
  4 用新模型接回原本的對話：node restore.js --only <格>（同資料夾、同帳號、同一段對話）
  5 確認：herdr pane process-info 看到這格的 claude 帶著 --model <新模型>
每一步寫進總監控制台的 data/pane_model.json（頁面的「AI 視窗」分頁讀它），做完在總監對話留一行紀錄。
只收 roles.json 裡有的格與四個 Claude 模型；設定檔 pane_model.no_swap 列的格不能換（換到一半會把下指令的自己關掉）。
"""
import argparse
import json
import re
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import console_lib as L
from console_config import owner_name as _owner  # 12-04 C4：本人的稱呼讀設定
import console_config as _cfg

RESTORE = os.path.join(os.path.expanduser("~"), "Tools", "herdr", "restore")
ROLES = os.path.join(RESTORE, "roles.json")
REGISTRY = os.path.join(RESTORE, "registry.json")
HERDR = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Herdr", "bin", "herdr.exe")
# 12-05 寫死字樣掃描第 11、12 條：備份位置、不能換的格、帳號資料夾都讀設定檔，程式裡不留這台的值
BACKUP = _cfg.path("backup_dir", os.path.join(os.path.expanduser("~"), "console_backup"))
if _cfg.pane_backend() == "jobs" and not isinstance(_cfg.get("paths.backup_dir"), str):   # 12-10 OSS-1：工作頁模式沒寫就放家目錄，不退回工作室磁碟
    BACKUP = os.path.join(os.path.expanduser("~"), "console_backup")
def models():
    """可選模型 {編號: 顯示名}：照中控台設定檔 ai.models（console_config.models；12-14 總監裁決：三處白名單合成這一份）。"""
    return {m: _cfg.model_label(m) for m in _cfg.models()}


def label(m):
    return _cfg.model_label(m)
def no_swap():
    """{格: 叫法}：不能換模型的格（設定檔 pane_model.no_swap；沒設就沒有）。"""
    v = _cfg.get("pane_model.no_swap", {})
    return {str(k): str(x) for k, x in v.items()} if isinstance(v, dict) else {}


def config_dirs():
    """各帳號的 Claude 設定資料夾：設定檔 pane_model.config_dirs，沒有就用 ai.accounts[].config_dir，再沒有就 ~/.claude。"""
    v = _cfg.get("pane_model.config_dirs")
    if not isinstance(v, list) or not v:
        v = [a.get("config_dir") for a in (_cfg.get("ai.accounts") or []) if isinstance(a, dict) and a.get("config_dir")]
    return [os.path.expanduser(str(d)) for d in (v or ["~/.claude"])]
STEPS = ["記下新模型（先備份設定）", "等這格做完手上的事", "結束這格的 AI", "用新模型接回原本的對話", "確認這格在用新模型"]
WAIT_IDLE_MAX = 3 * 3600
NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)


class Stop(Exception):
    pass


def herdr(*args, timeout=30):
    r = subprocess.run([HERDR] + list(args), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout, creationflags=NOWIN)
    try:
        return json.loads(r.stdout)
    except ValueError:
        return {"raw": r.stdout + r.stderr, "code": r.returncode}


def claude_argv(pane):
    """這格前景的 claude 程式的參數（沒有在跑就回 None）。"""
    fp = ((herdr("pane", "process-info", "--pane", pane).get("result") or {}).get("process_info") or {}).get("foreground_processes") or []
    for p in fp:
        if p.get("name") == "claude.exe":
            return p.get("argv") or []
    return None


def screen_tail(pane, n=4):
    """這格畫面最後幾行（失敗時寫進說明）。"""
    r = subprocess.run([HERDR, "pane", "read", pane], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30, creationflags=NOWIN)
    lines = [ln.strip() for ln in r.stdout.splitlines() if ln.strip() and not set(ln.strip()) <= set("─━-")]
    return " / ".join(lines[-n:])[:300] or "（讀不到）"


def roster_status(pane):
    r = subprocess.run(["node", os.path.join(RESTORE, "roster.js"), "--json"], capture_output=True, timeout=60, creationflags=NOWIN)
    for x in json.loads(r.stdout.decode("utf-8", "replace") or "[]"):
        if x.get("pane") == pane:
            return x.get("status") or ""
    return ""


def pane_row(pane):
    """herdr pane list 裡這一格（agent、agent_status：working／idle／done／unknown）。"""
    for p in (herdr("pane", "list").get("result") or {}).get("panes") or []:
        if p.get("pane_id") == pane:
            return p
    return {}


def is_idle(pane):
    """兩個來源都說閒著才算：Herdr 的 agent_status 是 idle／done（沒偵測到 AI 時看不到就不算反對），
    而且 Claude 自己的對話狀態（roster.js）是 idle。roster 的「shell」不算閒著（12-04 實測：格子在工作時也可能顯示 shell）。"""
    row = pane_row(pane)
    hs = row.get("agent_status") if row.get("agent") else ""
    if hs and hs not in ("idle", "done"):
        return False
    return roster_status(pane) == "idle"


def load_json(p, d):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return d


def write_atomic(p, obj, indent):
    tmp = "%s.%d.tmp" % (p, os.getpid())
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        json.dump(obj, f, ensure_ascii=False, indent=indent)
    os.replace(tmp, p)


class Job:
    """進度檔：總監控制台 data/pane_model.json。"""

    def __init__(self, pane, label, old, new, by):
        self.path = JOB
        self.t0 = time.time()
        self.d = {"pane": pane, "label": label, "from": old, "to": new, "by": by, "state": "running", "started": L.now_ts(),
                  "steps": [{"n": i + 1, "label": s, "state": "wait", "secs": None} for i, s in enumerate(STEPS)], "error": "", "note": ""}
        self.save()

    def save(self):
        self.d["updated"] = L.now_ts()
        write_atomic(self.path, self.d, 1)

    def step(self, n, state, note=""):
        s = self.d["steps"][n - 1]
        if state == "now":
            s["_t"] = time.time()
        if state in ("ok", "fail"):
            s["secs"] = round(time.time() - s.pop("_t", time.time()), 1)
        s["state"] = state
        self.d["note"] = note
        self.save()

    def finish(self, ok, error=""):
        self.d.update(state="ok" if ok else "failed", error=error, finished=L.now_ts(), total_secs=round(time.time() - self.t0, 1))
        for s in self.d["steps"]:
            s.pop("_t", None)
        self.save()


def log_line(text):
    subprocess.run([sys.executable, os.path.join(HERE, "console_say.py"), "總監", text, "--name", "中控台"], capture_output=True, timeout=60, creationflags=NOWIN)


JOB = os.path.join(L.data_dir("總監"), "pane_model.json")


def label_of(pane, roles=None):
    """格的叫法，跟首頁一樣（home_status.pane_label，例：總監 中控台程式格）。"""
    import home_status as H
    roles = roles if roles is not None else load_json(ROLES, {})
    r = roles.get(pane) or {}
    cfg = load_json(H.CONFIG, {}) or {}
    names = {p["key"]: p.get("name") or p["key"] for p in cfg.get("projects", [])}
    proj = r.get("project") or ""
    lab = H.pane_label(pane, proj + "／" + (r.get("identity") or ""), proj, cfg.get("labels") or {})
    short = names.get(proj, proj)
    return (short + " " + lab).strip() if short and short not in lab else lab


def running_job(me=()):
    """正在換的那一筆（沒有就 None）。伺服器先佔的位子（stub）60 秒內子程式沒接手就當作沒在換。"""
    cur = load_json(JOB, {})
    if cur.get("state") != "running" or not cur.get("pid") or cur["pid"] in me:
        return None
    if cur.get("stub_at") and time.time() - cur["stub_at"] > 60:
        return None
    return cur if _alive(cur["pid"]) else None


def check(pane, new, me=()):
    """送出前的檢查：回傳 (錯誤說明 或 None, roles)。任何一項不過就不動任何東西。"""
    bad = _cfg.model_problem(new)
    if bad:
        return bad, None
    import console_config  # 12-06 C8 驗收 G5：這條路只給 Herdr；工作頁模式沒有格子、橋樑模式走 /__bridge/model，都不叫 Herdr
    if console_config.pane_backend() != "herdr":
        if console_config.pane_backend() == "jobs":
            return "這台用工作頁（pane_backend=jobs），沒有常駐的 AI 格子，這裡不能換模型；要換模型請在工作頁開工作時選", None
        return "這台的 AI 格子不是用 Herdr 開的（pane_backend=%s），這裡不能換模型" % console_config.pane_backend(), None
    if str(pane).startswith("bridge:") or pane in console_config.moved_panes():
        return "這一格已經搬到橋樑，換模型請到橋樑頁", None
    ns = no_swap()
    if pane in ns:
        return "這格不能自己換自己（%s %s：換到一半會把下指令的那格關掉）" % (ns[pane], pane), None
    roles = load_json(ROLES, None)
    if not isinstance(roles, dict) or pane not in roles:
        return "roles.json 裡沒有 %s" % pane, None
    if (roles[pane].get("model") or "") == new:
        return "%s 已經是 %s" % (pane, label(new)), None
    if not (load_json(REGISTRY, {}).get(pane) or {}).get("sessionId"):
        return "registry.json 沒有 %s 的對話編號，接不回去，不換" % pane, None
    if claude_argv(pane) is None:
        return "%s 現在沒有在跑 AI，不換（沒開的格不用換）" % pane, None
    cur = running_job(me)
    if cur:
        return "%s 正在換，等它換完再換下一格" % cur.get("pane"), None
    return None, roles


def start(pane, new, by):
    """伺服器用：檢查過才在背景跑這支程式，馬上回來 (錯誤, 進度的第一筆)；之後的進度看 pane_model.json。"""
    err, roles = check(pane, new)
    if err:
        return err, None
    # 先佔住（pid 寫伺服器自己的；子程式認得出是父行程佔的），避免同一秒又按一次；子程式開起來會用完整的進度蓋掉
    stub = {"pane": pane, "label": label_of(pane, roles), "from": roles[pane].get("model") or "", "to": new, "by": by, "state": "running",
            "pid": os.getpid(), "stub_at": time.time(), "started": L.now_ts(), "steps": []}
    write_atomic(JOB, stub, 1)
    flags = NOWIN | getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    subprocess.Popen([sys.executable, os.path.abspath(__file__), pane, new, "--by", by], cwd=HERE, creationflags=flags,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True)
    return None, stub


# ---------------- 頁面的格子清單（GET /__console/總監/panes） ----------------
_COST = {}  # 對話編號 -> {"day","off":{檔案:讀到哪},"pts","seen"}：只讀新增的部分
USAGE_DIR = os.path.join(os.path.expanduser("~"), "Tools", "claude_usage")


def _file_id(path):
    """這個路徑實際是哪個檔。各帳號的 projects 可能是同一個資料夾（捷徑），同一個檔會從好幾個路徑找到。"""
    st = os.stat(path)
    return (st.st_dev, st.st_ino) if st.st_ino else os.path.normcase(os.path.realpath(path))


def _today_points(sid):
    """這段對話今天花的點數（算法同首頁「今天各專案」：claude_usage/usage_by_project.points）。
    12-26：同一個檔只讀一次、同一則回覆只算一次。以前每個帳號資料夾各算一遍再加總，多算成 3 倍以上。"""
    if not sid or _cfg.pane_backend() == "jobs":   # 12-10 OSS-1：工作頁模式（開源最小版沒有 claude_usage）不算、也不 import
        return None
    if USAGE_DIR not in sys.path:
        sys.path.insert(0, USAGE_DIR)
    from usage_by_project import points
    import glob
    day = time.strftime("%Y-%m-%d")
    start = time.mktime(time.strptime(day, "%Y-%m-%d"))
    files = {}
    for d in config_dirs():
        for path in glob.glob(os.path.join(glob.escape(d), "projects", "*", "%s.jsonl" % sid)):
            files.setdefault(_file_id(path), path)
    if not files:
        return None
    c = _COST.get(sid)
    if not c or c["day"] != day:
        c = _COST[sid] = {"day": day, "off": {}, "pts": 0.0, "seen": set()}
    for fid, path in files.items():
        off = c["off"].get(fid, 0)
        if os.path.getsize(path) < off:
            off = 0   # 檔變短＝重寫過，從頭讀；算過的回覆記在 seen，不會再算一次
        with open(path, "rb") as f:
            f.seek(off)
            for raw in f:
                if not raw.endswith(b"\n"):
                    break  # 還在寫的最後一行下次再讀
                off += len(raw)
                c["off"][fid] = off
                if b'"usage"' not in raw:
                    continue
                try:
                    x = json.loads(raw.decode("utf-8", "replace"))
                except ValueError:
                    continue
                m = x.get("message") or {}
                u, ts = m.get("usage"), x.get("timestamp") or ""
                if x.get("type") != "assistant" or not isinstance(u, dict) or not ts:
                    continue
                if time.mktime(time.strptime(ts[:19], "%Y-%m-%dT%H:%M:%S")) - time.timezone < start:
                    continue
                k = (m.get("id") or "") + (x.get("requestId") or "")
                if k in c["seen"]:
                    continue
                c["seen"].add(k)
                c["pts"] += points(m.get("model"), u)
    return round(c["pts"], 1)


def _effort(r):
    """橋樑的 Claude 格：對話紀錄最後一筆回覆實際用的思考程度（12-09 總監交辦）；其他格或讀不到回 None。"""
    if r.get("kind") != "claude" or not r.get("session"):
        return None
    import pane_quota
    return pane_quota.effort_of(r["session"], r.get("config_dir") or None)


def overview():
    """現在開著 AI 的每一格（roles.json 有登記的）：格、叫法、專案、負責什麼、帳號、模型、今天點數、現在狀態、能不能換；
    加上正在換／上一次換的進度。只讀。"""
    import home_status as H
    if H.BACKEND == "bridge":  # C8：格子由橋樑管；換模型由橋樑做（頁面改打 /__bridge/model，只限本機直連）
        import pane_backend
        cfg = load_json(H.CONFIG, {}) or {}
        names = {p["key"]: p.get("name") or p["key"] for p in cfg.get("projects", [])}
        why = {"shell": "PowerShell 格沒有模型", "codex": "Codex 格的模型在橋樑頁開格時指定（這裡的清單只有 Claude）"}
        rows = [{"pane": r["pane"], "label": r["label"], "project": names.get(r["project"], r["project"]), "identity": r["identity"],
                 "account": "", "model": r["model"], "state": r["state"], "points": None,
                 "effort": _effort(r), "blocked": why.get(r.get("kind"), "")} for r in pane_backend.bridge_rows()]
        rows.sort(key=lambda x: (x["project"], x["pane"]))
        try:
            job = pane_backend.bridge_switch_job()
        except Exception:  # noqa: BLE001
            job = None
        return {"panes": rows, "models": models(), "model_custom": _cfg.model_custom_ok(), "job": job, "at": L.now_ts(), "points_at": None, "points_busy": False, "backend": "bridge"}
    if H.BACKEND == "jobs":  # 12-06 C8 驗收 G5：工作頁模式沒有常駐格子，回空清單，不叫 Herdr
        return {"panes": [], "models": models(), "model_custom": _cfg.model_custom_ok(), "job": None, "at": L.now_ts(), "points_at": None, "points_busy": False, "backend": "jobs",
                "note": "這台用工作頁（pane_backend=jobs），沒有常駐的 AI 格子；要派事請到工作頁開一件工作"}
    roles = load_json(ROLES, {}) or {}
    reg = load_json(REGISTRY, {}) or {}
    cfg = load_json(H.CONFIG, {}) or {}
    names = {p["key"]: p.get("name") or p["key"] for p in cfg.get("projects", [])}
    # 盤點第 6 件（總監 12-05）：Herdr 或 roster.js 讀失敗就回錯，頁面寫「讀不到」與資料時間；不再默默把格子變少或全部當成待命
    hl = herdr("pane", "list")
    if not isinstance(hl.get("result"), dict):
        raise ValueError("Herdr 讀不到格子清單：%s" % str(hl.get("raw") or hl)[:160].strip())
    live = {p.get("pane_id"): p for p in hl["result"].get("panes") or []}
    r = subprocess.run(["node", os.path.join(RESTORE, "roster.js"), "--json"], capture_output=True, timeout=60, creationflags=NOWIN)
    if r.returncode != 0:
        raise ValueError("roster.js 讀不到各格狀態（結束碼 %d）：%s" % (r.returncode, r.stderr.decode("utf-8", "replace")[:160].strip()))
    roster = {x["pane"]: x for x in json.loads(r.stdout.decode("utf-8", "replace") or "[]")}
    rows = []
    moved = _cfg.moved_panes()
    for pane, ro in roles.items():
        if pane in moved:   # 搬到橋樑的格由下面 moved_rows 列，不算兩次
            continue
        st = (roster.get(pane) or {}).get("status") or "not running"
        lp = live.get(pane) or {}
        if st == "not running" and lp.get("agent") != "claude":
            continue
        hs = lp.get("agent_status") if lp.get("agent") else ""
        state = "busy" if hs == "working" or st == "busy" else "waiting" if st == "waiting" else "idle" if st == "idle" else "shell"
        proj = ro.get("project") or ""
        rows.append({"pane": pane, "label": label_of(pane, roles), "project": names.get(proj, proj), "identity": ro.get("identity") or "",
                     "account": ro.get("account") or "", "model": ro.get("model") or "", "state": state,
                     "points": _POINTS.get((reg.get(pane) or {}).get("sessionId")),
                     "blocked": "這格不能自己換自己" if pane in no_swap() else ""})
    more, bad = H.moved_rows()   # 12-22 一格一格搬：已經搬到橋樑的格一起列；換模型在橋樑頁
    rows += [{"pane": r["pane"], "label": r["label"], "project": names.get(r["project"], r["project"]), "identity": r["identity"],
              "account": r["account"], "model": r["model"], "state": r["state"], "points": None, "effort": _effort(r),
              "blocked": "這一格已經搬到橋樑，換模型請到橋樑頁"} for r in more]
    lead_sort(rows, roles)
    _refresh_points([(reg.get(x["pane"]) or {}).get("sessionId") for x in rows])
    job = load_json(JOB, None)
    if job and job.get("state") == "running" and not running_job():
        job.update(state="failed", error=job.get("error") or "換模型的程式中途結束了（沒有寫完進度）")
    return {"panes": rows, "models": models(), "model_custom": _cfg.model_custom_ok(), "job": job, "at": L.now_ts(), "points_at": _PT["at"], "points_busy": _PT["busy"],
            **({"bridge_error": bad} if bad else {})}


RE_PANE = re.compile(r"w[0-9A-Za-z]+:p[0-9A-Za-z]+")


def _boss_of(boss, proj, members, roles):
    """名冊（roles.json）的「上級」欄 → 同一組裡的哪一格；不在這一組回 None。
    先比格號；格號舊了（換過格）再比職稱：「甲案主企劃 w1:p1」去掉專案名剩「主企劃」，比這一組誰的「負責什麼」以它開頭。"""
    boss = str(boss or "")
    for pid in RE_PANE.findall(boss):
        if pid in members:
            return pid
    title = RE_PANE.sub("", boss).strip()
    for pj in (proj if isinstance(proj, (list, tuple)) else [proj]):   # 專案代號或顯示名都可能寫在職稱前面
        if pj and title.startswith(pj):
            title = title[len(pj):].strip()
            break
    own = _owner()   # 12-17 總監：本人的稱呼讀設定，不寫死名字（公開版）；空的不算，免得每個職稱都被當成本人
    if not title or (own and title.startswith(own)):
        return None
    hit = [p for p in members if str((roles.get(p) or {}).get("identity") or "").startswith(title)]
    return hit[0] if len(hit) == 1 else None


def lead_sort(rows, roles):
    """AI 視窗的排序（本人 12-08 15:01）：總監那組最前，其餘照專案名；每組第一格是領頭格，其下是它指揮的格，再下是其他格。
    領頭格照名冊的上級關係找，不寫死格號：組裡被別格當上級最多的那一格；沒有人指到組裡的格時，「負責什麼」開頭是「主企劃」的那一格。
    同一層裡本人的帳號在前、其他帳號照名字，最後照格號。每列加 lead（是不是領頭格）。"""
    own = _owner()
    groups = {}
    for x in rows:
        groups.setdefault(x["project"], []).append(x)
    rank = {}
    for proj, xs in groups.items():
        key = (roles.get(xs[0]["pane"]) or {}).get("project") or ""
        members = {x["pane"] for x in xs}
        up = {x["pane"]: _boss_of((roles.get(x["pane"]) or {}).get("boss"), [key, proj], members, roles) for x in xs}
        cnt = {}
        for p, b in up.items():
            if b and b != p:
                cnt[b] = cnt.get(b, 0) + 1
        lead = max(sorted(cnt), key=lambda p: cnt[p]) if cnt else None
        if not lead:
            heads = sorted(x["pane"] for x in xs if str(x.get("identity") or "").startswith("主企劃"))
            lead = heads[0] if heads else None
        for x in xs:
            x["lead"] = x["pane"] == lead
            rank[x["pane"]] = 0 if x["lead"] else 1 if lead and up.get(x["pane"]) == lead else 2
    rows.sort(key=lambda x: (x["project"] != "總監", x["project"], rank[x["pane"]],
                             x.get("account") != own, x.get("account") or "", x["pane"]))
    return rows


_POINTS, _PT = {}, {"at": "", "busy": False, "t": 0.0}


def _refresh_points(sids):
    """今天點數在背景算（第一次要讀完整份對話紀錄，約半分鐘；之後只讀新增的，一分鐘最多算一次），頁面先顯示「計算中」。"""
    import threading
    if _PT["busy"] or time.time() - _PT["t"] < 60:
        return

    def run():
        try:
            for sid in sids:
                if sid:
                    try:
                        _POINTS[sid] = _today_points(sid)
                    except (OSError, ValueError):
                        pass
            _PT["at"] = L.now_ts()
        finally:
            _PT["t"], _PT["busy"] = time.time(), False
    _PT["busy"] = True
    threading.Thread(target=run, daemon=True).start()


def main():
    L.utf8_stdout()
    ap = argparse.ArgumentParser(description="換一格 AI 視窗的模型（五步全自動）")
    ap.add_argument("pane")
    ap.add_argument("model")   # 能不能用由 check()（console_config.model_problem）判斷，原因寫白話
    ap.add_argument("--by", default="總監")
    a = ap.parse_args()
    pane, new = a.pane, a.model
    me = (os.getpid(), os.getppid())
    err, roles = check(pane, new, me=me)  # 伺服器先佔的位子是父行程，不算別人在換
    if err:
        cur = load_json(JOB, {})
        if cur.get("stub_at") and cur.get("pid") in me:  # 頁面按的：把不換的原因寫回進度，頁面才不會一直轉
            cur.update(state="failed", error=err, finished=L.now_ts(), total_secs=0)
            write_atomic(JOB, cur, 1)
        sys.exit(err)
    old = roles[pane].get("model") or ""
    label = label_of(pane, roles)
    job = Job(pane, label, old, new, a.by)
    job.d["pid"] = os.getpid()
    job.save()
    n = 0
    try:
        n = 1
        job.step(1, "now")
        os.makedirs(BACKUP, exist_ok=True)
        os.makedirs(os.path.join(BACKUP, "設定改動前備份"), exist_ok=True)   # 12-14 總監：備份資料夾最上層只留四個資料夾
        bak = os.path.join(BACKUP, "設定改動前備份", "herdr_roles.json.bak_%s_%s" % (datetime.now().strftime("%Y%m%d_%H%M%S"), pane.replace(":", "")))
        shutil.copy2(ROLES, bak)
        roles = load_json(ROLES, None)  # 備份後重讀一次再改，只改這一格的 model
        roles[pane]["model"] = new
        write_atomic(ROLES, roles, 2)
        job.d["backup"] = bak
        job.step(1, "ok")

        n = 2
        job.step(2, "now", "工作中就等，閒下來才換")
        t0, seen = time.time(), 0
        while seen < 2:
            if time.time() - t0 > WAIT_IDLE_MAX:
                raise Stop("等了 3 小時這格還在工作，沒有換；roles.json 已經記成新模型，下次這格重開會用新模型。")
            seen = seen + 1 if is_idle(pane) else 0
            if seen < 2:
                time.sleep(3)
        job.step(2, "ok")

        n = 3
        job.step(3, "now")
        if not is_idle(pane):  # 送按鍵前最後再確認一次
            raise Stop("要送 Ctrl+C 前這格又開始工作了，停下沒換；請稍後再按一次。")
        herdr("pane", "send-keys", pane, "ctrl+c")
        time.sleep(0.4)
        herdr("pane", "send-keys", pane, "ctrl+c")
        t = time.time()
        while claude_argv(pane) is not None or pane_row(pane).get("agent"):
            if time.time() - t > 20:
                raise Stop("送了兩次 Ctrl+C，20 秒內 AI 沒有結束（可能停在某個問答畫面）。沒有再送任何東西，請到 Herdr 看一下這一格。")
            time.sleep(0.25)
        time.sleep(0.5)
        job.step(3, "ok")

        n = 4
        job.step(4, "now")
        r = subprocess.run(["node", os.path.join(RESTORE, "restore.js"), "--only", pane], capture_output=True, timeout=120, creationflags=NOWIN)
        out = r.stdout.decode("utf-8", "replace")
        if "resume " + pane not in out:
            raise Stop("接回指令沒有執行：%s" % " / ".join(out.strip().splitlines()[-2:])[:300] or "（沒有輸出）")
        t = time.time()
        while True:
            argv = claude_argv(pane)
            if argv is not None:
                break
            if time.time() - t > 60:
                raise Stop("接回指令送出了，但 60 秒內這格沒有開起 AI。手動接回：node %s --only %s" % (os.path.join(RESTORE, "restore.js"), pane))
            time.sleep(0.25)
        job.step(4, "ok")

        n = 5
        job.step(5, "now")
        if "--model" not in argv or argv[argv.index("--model") + 1] != new:
            raise Stop("這格的 AI 開起來了，但不是用 %s（實際參數：%s）" % (_cfg.model_label(new), " ".join(argv[1:])[:200]))
        t = time.time()
        while time.time() - t < 5:  # 接不回對話時 claude 會開起來又馬上結束：要撐過 5 秒、而且沒停在問答畫面才算換好
            if claude_argv(pane) is None:
                raise Stop("用 %s 開起來又馬上結束了，多半是接不回原本的對話。這格現在停在指令列，沒有 AI。畫面最後幾行：%s"
                           % (_cfg.model_label(new), screen_tail(pane)))
            time.sleep(0.5)
        scr = subprocess.run([HERDR, "pane", "read", pane], capture_output=True, text=True, encoding="utf-8", errors="replace",
                             timeout=30, creationflags=NOWIN).stdout
        if "trust this folder" in scr:  # 12-04 實測：這個帳號沒在這個資料夾開過，claude 會停在信任畫面（程式還在跑，只看程式會誤判成換好）
            raise Stop("這格停在「是否信任這個資料夾」的畫面：這個帳號沒在這格的資料夾開過，要" + _owner() + "本人到 Herdr 這一格選「Yes, I trust this folder」。"
                       "系統沒有替他按。")
        if "Enter to confirm" in scr or "Esc to cancel" in scr:
            raise Stop("這格停在一個要選的畫面，沒有替它選。畫面最後幾行：%s" % screen_tail(pane))
        job.step(5, "ok")
        job.finish(True)
        log_line("〔換模型〕%s %s：%s → %s，%s 秒（%s 按的；roles.json 備份 %s）"
                 % (pane, label, _cfg.model_label(old), _cfg.model_label(new), job.d["total_secs"], a.by, os.path.basename(bak)))
        print("ok %s %s -> %s %.1fs" % (pane, old, new, job.d["total_secs"]))
    except Stop as e:
        job.step(n, "fail", str(e))
        job.finish(False, str(e))
        log_line("〔換模型沒成功〕%s %s：%s → %s，停在第 %d 步「%s」：%s" % (pane, label, _cfg.model_label(old), _cfg.model_label(new), n, STEPS[n - 1], e))
        sys.exit("停在第 %d 步：%s" % (n, e))
    except Exception as e:  # 程式自己的錯也照樣寫進進度，頁面不會一直轉
        job.step(n or 1, "fail", repr(e))
        job.finish(False, "程式錯誤：%r" % e)
        log_line("〔換模型沒成功〕%s：程式錯誤，停在第 %d 步：%r" % (pane, n or 1, e))
        raise


def _alive(pid):
    try:
        # 只比位元組：tasklist 沒找到時印的是本機語系（cp950）的中文，用文字模式解碼會失敗、stdout 變 None（12-04 實測）
        r = subprocess.run(["tasklist", "/FI", "PID eq %d" % int(pid), "/NH", "/FO", "CSV"], capture_output=True, creationflags=NOWIN)
        return ('"%d"' % int(pid)).encode() in (r.stdout or b"")
    except (OSError, ValueError):
        return False


if __name__ == "__main__":
    main()
