"""home_status.py [--loop 秒數] [--out 路徑]

產生中控台首頁「總覽」用的 <遠端資料夾>\\控制台\\home.json（只用標準函式庫、不經過任何 AI）。
每一塊各自有 ok / at / error；取不到的那一塊 ok=false，頁面就顯示「沒有資料」，不會有假數字。

  projects  各專案與格子：node herdr\\restore\\roster.js（tab 分隔：格子、傳話名、狀態、說明）＋ roles.json 的 project
            分組，只列狀態不是 not running 的格子；顯示名、定位、顏色、對應的中控台資料夾在 console\\home_config.json。
            「等本人處理」＝該專案 控制台\\data\\items 裡還沒回的項目＋審圖台待審（與伺服器 peek 的 todo 同一套算法）。
  usage     claude_usage\\usage.json；名字用 claude_usage\\names.json 的暱稱，沒有就「帳號一／二／三」。不輸出信箱。
  gpus      console_config 的 gpus.list（名字用設定裡的字）；沒寫就這一區不顯示。每台寫 url，或寫 source＝secrets 資料夾裡的檔名
            （位址與 Access 憑證執行時才從那個檔讀，值不進設定檔、不進 home.json；檔不在就顯示「沒有設定」）。
            排隊的專案名照 comfy_monitor\\projects.json。連不上就 online=false。
  （12-09）usage、archive、gpus 一律先看設定；沒設定就標 configured=false，首頁整區不顯示（別人的電腦不會出現我們這台的名稱）。
  archive   Desktop\\總監總覽\\封存專案清單.md 表格第一欄。
  duty      console\\home_duty.json（總監自己寫）。
  growth    console\\home_growth.json（總監自己寫：網站與社群的數字），原樣放進來（v9）。
  各專案卡的 milestone：該專案 控制台\\data\\milestones.json 的「目前里程碑」摘要（console_milestone.summary）；
            沒有檔或格式不對就不放這個欄位，頁面就不顯示那一條（v9）。

--loop 60：每 60 秒重寫一次。寫檔一律先寫暫存檔再改名；輸出資料夾不存在就先建。

12-04 C3（程式格二，總監派）：不靠 Herdr 也能跑。console_config 的 pane_backend.kind 是 jobs、或這台沒有 Herdr
（找不到 roster.js）時：格子改讀各專案 控制台\data\jobs.json 的工作清單（一件工作算一格；專案清單用 home_config.json，
沒有就用網站根目錄的 控制台\projects.json）；顯卡只看 console_config 的 gpus.list（空清單＝這一塊顯示沒有資料）；
用量、封存等檔案不存在的區塊照舊標 ok=false。kind=herdr 且有 Herdr 時（這台）行為不變。
工作室資料夾讀 console_config 的 paths.studio_root／projects_dir／backup_dir／archive_dir（沒寫時用開發機預設，再沒有就是家目錄的 Studio）。
"""
import argparse
import fnmatch
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from console_lib import CONSOLE_DIR, display_names, is_archived, remote_root, site_projects, utf8_stdout  # noqa: E402
from console_milestone import summary as milestone_summary  # noqa: E402

_HOME = os.path.expanduser("~")  # 12-04 C4：家目錄不寫死
ROSTER = os.path.join(_HOME, "Tools", "herdr", "restore", "roster.js")
ROLES = os.path.join(_HOME, "Tools", "herdr", "restore", "roles.json")
CONFIG = os.path.join(HERE, "home_config.json")
DUTY = os.path.join(HERE, "home_duty.json")
GROWTH = os.path.join(HERE, "home_growth.json")
USAGE = os.path.join(_HOME, "Tools", "claude_usage", "usage.json")
NAMES = os.path.join(_HOME, "Tools", "claude_usage", "names.json")
COMFY_PROJECTS = os.path.join(_HOME, "Tools", "comfy_monitor", "projects.json")
import console_config as _cfg  # noqa: E402  12-04 C3：沒有設定檔時照舊
import path_guard  # noqa: E402  12-07：路徑防護共用一支
HOME_COMFY = "http://127.0.0.1:8188"
BACKEND = _cfg.pane_backend()   # herdr／jobs／bridge；沒有設定檔時是 herdr
HOME_STATUS_BACKENDS = ("herdr", "jobs", "bridge")   # 啟動程式用這個常數認新版（舊版沒有，只會走 Herdr）
JOBS = BACKEND == "jobs"
# 12-10 OSS-1（程式格二派）：工作頁模式（開源最小版）不退回這台的工作室磁碟：paths.<key> 有寫就照寫的，沒寫就用 console_config 的工作頁預設（家目錄\中控台工作室，OSS-2）。
# Herdr、橋樑模式照舊走 console_config 的 TEMPLATES。


def jobs_path(key, default):
    """工作頁模式的工作室路徑：設定檔 paths.<key> 有寫就用它（照 console_config 展開），沒寫就回 default（家目錄底下）。"""
    v = _cfg.get("paths." + key)
    return _cfg.path(key, default) if isinstance(v, str) else default


if JOBS:
    STUDIO = jobs_path("studio_root", _cfg.path("studio_root", os.path.join(_HOME, "中控台工作室")))
    PROJECTS_DIR = jobs_path("projects_dir", os.path.join(STUDIO, "projects"))
else:
    _dev_root = getattr(_cfg, "dev_root", None)   # 開發機的預設（只在開發機有的設定檔）；沒有就是家目錄的 Studio
    STUDIO = _cfg.path("studio_root", _dev_root() if _dev_root else os.path.join(_HOME, "Studio"))
    PROJECTS_DIR = _cfg.path("projects_dir", os.path.join(STUDIO, "projects"))
ARCHIVE = os.path.join(_HOME, "Desktop", "總監總覽", "封存專案清單.md")
CN_NUM = "一二三四五六七八九十"
PENDING = ("待審", "主企劃審核通過")  # files_web_server.CONSOLE_PENDING


def now_iso():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def load_json(path, default=None):
    try:
        with open(path, encoding="utf-8-sig") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def err_text(e):
    """錯誤類型加原文第一行（12-05 乾淨環境缺口 1：以前只記類型名，產圖分頁只看得到「ValueError」）。
    檔案類錯誤只帶系統說明、不帶檔名，本機路徑不會跑到頁面上。"""
    msg = (e.strerror or "") if isinstance(e, OSError) else str(e)
    msg = (msg.strip().splitlines() or [""])[0][:160]
    return "%s：%s" % (type(e).__name__, msg) if msg else type(e).__name__


def section(fn, *args):
    """Run one block; any failure becomes {ok: false, error} (a short reason, never a secret)."""
    at = now_iso()
    try:
        out = fn(*args)
        out.setdefault("ok", True)
    except NotConfigured as e:
        out = {"ok": False, "configured": False, "error": err_text(e)}
    except Exception as e:  # noqa: BLE001 -- one broken source must not take the others down
        out = {"ok": False, "error": err_text(e)}
    out["at"] = at
    return out


# ---------------- projects ----------------

def waiting_count(console_path):
    """Open items + review-board items still waiting (files_web_server.console_peek's "todo")."""
    proj = os.path.join(remote_root(), *console_path.split("/"))
    data = os.path.join(proj, CONSOLE_DIR, "data")
    if not os.path.isdir(data):
        return None
    n = 0
    from console_lib import split_windows   # 12-22：第二窗那一格送的卡也是這個專案在等的
    for idir in [os.path.join(x, "items") for x in [data] + [s for _, s in split_windows(data, on_only=True)]]:
        for name in (os.listdir(idir) if os.path.isdir(idir) else []):
            if name.endswith(".json"):
                d = load_json(os.path.join(idir, name))
                if isinstance(d, dict) and isinstance(d.get("id"), str) and d.get("status") not in ("answered", "closed"):
                    n += 1
    board = load_json(os.path.join(proj, "審圖台", "data.json"))
    if os.path.isfile(os.path.join(data, "board_off.json")):  # 12-03: this project keeps review-board items out of the boss's list
        board = None
    if isinstance(board, dict):
        done = load_json(os.path.join(data, "review_done.json")) or {}
        done = done if isinstance(done, dict) else {}
        for it in board.get("items", []):
            if isinstance(it, dict) and (not it.get("status") or it.get("status") in PENDING):
                rec = done.get(it.get("id"))
                if not (isinstance(rec, dict) and not rec.get("reopened")):
                    n += 1
    return n


def status_text(console_path):
    st = load_json(os.path.join(remote_root(), *console_path.split("/"), CONSOLE_DIR, "data", "status.json"))
    return (st.get("text") or "") if isinstance(st, dict) else ""


_MS_LAST = {}   # 每個專案最後一次讀到的里程碑摘要


def milestone_of(console_path):
    """12-05：檔案正被換掉的那一瞬間（Windows 上 os.replace 中）會開不了檔；以前這一輪就沒有里程碑，首頁那條消失一分鐘。
    現在開不了就稍等再試兩次；還是不行就沿用上一份並標 stale_since，檔案確實不在才回 None。"""
    path = os.path.join(remote_root(), *console_path.split("/"), CONSOLE_DIR, "data", "milestones.json")
    d, err = None, None
    for i in range(3):
        try:
            with open(path, encoding="utf-8-sig") as f:
                d = json.load(f)
            err = None
            break
        except FileNotFoundError as e:
            err = e
            if not os.path.exists(path + ".tmp") and i:
                break
        except (OSError, ValueError) as e:
            err = e
        time.sleep(0.05)
    if err is not None:
        last = _MS_LAST.get(console_path)
        if last is None or isinstance(err, FileNotFoundError) and not os.path.exists(path):
            _MS_LAST.pop(console_path, None)
            return None
        return dict(last[0], stale_since=last[1])
    try:
        m = milestone_summary(d)
    except Exception:  # noqa: BLE001 -- a broken file only hides that one bar
        return None
    if m is not None:
        _MS_LAST[console_path] = (m, time.strftime("%Y-%m-%d %H:%M"))
    return m


def pane_label(pane, desc, project, labels):
    if pane in labels:
        return labels[pane]
    t = desc.split("／", 1)[1] if "／" in desc else desc
    t = re.split(r"[（(：:；]", t, 1)[0].strip()
    if project and t.startswith(project):
        t = t[len(project):].strip() or t
    return t or pane


def model_short(m):
    """格子旁邊顯示的模型名：從登記的型號字串算（console_config.model_label；12-22 總監：不寫死版號）；沒登記是空的。"""
    m = clean_name(m or "", 64).strip()
    return _cfg.model_label(m) if m else ""


def studio_dir(key, sub):
    """工作室底下的資料夾（backup_dir、archive_dir…）：工作頁模式見 jobs_path；其他模式照舊 console_config。"""
    if JOBS:
        return jobs_path(key, os.path.join(STUDIO, sub))
    return _cfg.path(key, os.path.join(STUDIO, sub))


def jobs_need(key, what):
    """工作頁模式要設定檔寫了 key 才讀這一塊（這幾塊讀的是這台電腦的資料與規則，開源最小版不帶）；沒寫就丟 ValueError，頁面寫讀不到。"""
    if JOBS and not _cfg.get(key):
        raise ValueError("工作頁模式沒有設定 %s，不看%s" % (key, what))
class NotConfigured(ValueError):
    """這一塊在這台沒有設定：首頁整區不顯示（section 標 configured=false），不是「讀不到」。"""


def home_file(key, herdr_default):
    """首頁讀的個人檔案（封存清單、用量）：一律先看 console_config 的 home.<key>。
    沒設定時，只有 Herdr 模式而且舊位置真的有這個檔（這台原本的擺法）才用 herdr_default；否則丟 NotConfigured，首頁不顯示這一區。
    （12-09 總監：裝到別人的電腦、即使也是 Herdr 模式，也不讀家目錄裡我們這台的檔、不顯示我們這台的名稱。）"""
    v = _cfg.get("home." + key)
    if v:
        return os.path.expanduser(str(v))
    if use_herdr() and os.path.isfile(herdr_default):
        return herdr_default
    raise NotConfigured("沒有設定 home.%s" % key)


def use_herdr():
    """設定是 herdr 而且這台真的有 Herdr 才讀 roster.js；否則改讀 jobs 的工作清單。"""
    return BACKEND == "herdr" and os.path.isfile(ROSTER)


def project_list():
    """要顯示的專案：home_config.json 的 projects；沒有就用網站根目錄 控制台\\projects.json（path 當 key 與 console）。
    顯示名一律讀 projects.json 的 name（用 console 對 path；12-05 總監裁決：單一來源），home_config 的 name 不再讀；對不到就顯示 console。"""
    dn = display_names()
    off = {p["path"] for p in site_projects() if p.get("archived")}   # 12-22：收進封存的（console_archive.py）不出專案卡
    ps = [p for p in ((load_json(CONFIG, {}) or {}).get("projects") or []) if isinstance(p, dict) and p.get("key") and p.get("console") not in off]
    if ps:
        return [dict(p, name=dn.get(p.get("console")) or p.get("console") or p["key"]) for p in ps]
    return [{"key": p["path"], "name": dn[p["path"]], "console": p["path"]} for p in site_projects() if not p.get("archived") and "split" not in p]


def jobs_rows():
    """各專案 控制台\\data\\jobs.json 的工作，一件一列：{"pane","label","state","project","account","model","idle_min"}。
    jobs.json 由工作頁伺服器在鎖底下整份換檔；這裡只讀，剛好在換檔讀不到就重試兩次，再不行這一輪略過那個專案。"""
    rows, now = [], time.time()
    for p in project_list():
        con = p.get("console")
        if not con:
            continue
        path = os.path.join(remote_root(), *con.split("/"), CONSOLE_DIR, "data", "jobs.json")
        if not os.path.isfile(path):
            continue
        data = None
        for _ in range(3):
            try:
                with open(path, encoding="utf-8") as f:
                    data = json.load(f)
                break
            except (OSError, ValueError):
                time.sleep(0.2)
        for j in data if isinstance(data, list) else []:
            if not isinstance(j, dict) or not j.get("id"):
                continue
            upd = j.get("updated_at")
            rows.append({"pane": "job:" + str(j["id"])[:20], "label": clean_name(j.get("name") or "工作", 60),
                         "state": j.get("state") if j.get("state") in ("idle", "busy", "error") else "idle",
                         "project": p["key"], "account": clean_name(j.get("account") or "", 40), "model": model_short(j.get("model")),
                         "idle_min": int((now - upd) // 60) if isinstance(upd, (int, float)) else None})
    return rows


def alt_rows():
    """不用 Herdr 時的格子：bridge 讀橋樑（pane_backend.py），其他讀 jobs 的工作清單。樣子相同。"""
    if BACKEND == "bridge":
        import pane_backend
        return pane_backend.bridge_rows()
    return jobs_rows()


def moved_rows():
    """一格一格搬（12-22）：herdr 模式下已經搬到橋樑的格，樣子同 alt_rows()；回 (列, 讀不到的原因)。"""
    if not use_herdr():
        return [], ""
    import pane_backend
    return pane_backend.moved_rows()


def roster_lines(out):
    """roster.js 的輸出一行一行，跳過已經搬到橋樑的 Herdr 格號：roster 用對話編號對，橋樑開著同一段時那個舊格號也會顯示開著，會算兩次。"""
    skip = _cfg.moved_panes()
    return [ln for ln in out.stdout.decode("utf-8", "replace").splitlines() if ln.split("\t")[0] not in skip]


def panes_by_account():
    """{帳號暱稱: [{"pane","label","model","state"}]}，只算現在開著的格子；帳號與模型讀 roles.json（總監開格時登記）。"""
    cfg = load_json(CONFIG, {}) or {}
    if not use_herdr():
        names = {p["key"]: p.get("name") or p["key"] for p in project_list()}
        by = {}
        for r in alt_rows():
            short = names.get(r["project"], r["project"])
            by.setdefault(r["account"] or "沒登記", []).append(
                {"pane": r["pane"], "label": (short + " " + r["label"]).strip(), "model": r["model"], "state": r["state"]})
        return by
    roles = load_json(ROLES, {}) or {}
    out = subprocess.run(["node", ROSTER], capture_output=True, timeout=60,
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if out.returncode != 0:
        return {}
    labels = cfg.get("labels") or {}
    names = {p["key"]: p.get("name") or p["key"] for p in project_list()}
    by = {}
    for ln in roster_lines(out):
        parts = ln.split("	")
        if len(parts) < 4 or parts[2].strip() == "not running":
            continue
        r = roles.get(parts[0]) or {}
        proj = r.get("project") or ""
        lab = pane_label(parts[0], parts[3], proj, labels)
        short = names.get(proj, proj)
        by.setdefault(r.get("account") or "沒登記", []).append(
            {"pane": parts[0], "label": (short + " " + lab).strip() if short and short not in lab else lab,
             "model": model_short(r.get("model")), "state": parts[2].strip()})
    for r in moved_rows()[0]:
        short = names.get(r["project"], r["project"])
        by.setdefault(r["account"] or "沒登記", []).append(
            {"pane": r["pane"], "label": (short + " " + r["label"]).strip(), "model": r["model"], "state": r["state"]})
    return by


def get_panes():
    """每個專案現在開著的格子（給各專案頁顯示）：{"by_project": {roles.json 的 project: [{"pane","label","state","account","model"}]}}。"""
    if not use_herdr():
        by = {}
        for r in alt_rows():
            by.setdefault(r["project"], []).append({k: r[k] for k in ("pane", "label", "state", "account", "model", "idle_min", "reported_at") if k in r})
        return {"by_project": by, "backend": BACKEND}
    cfg = load_json(CONFIG, {}) or {}
    roles = load_json(ROLES, {}) or {}
    out = subprocess.run(["node", ROSTER], capture_output=True, timeout=60,
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if out.returncode != 0:
        raise RuntimeError("roster.js exit %d" % out.returncode)
    labels = cfg.get("labels") or {}
    by = {}
    for ln in roster_lines(out):
        parts = ln.split("	")
        if len(parts) < 4 or parts[2].strip() == "not running":
            continue
        r = roles.get(parts[0]) or {}
        proj = r.get("project") or ""
        by.setdefault(proj, []).append({"pane": parts[0], "label": pane_label(parts[0], parts[3], proj, labels),
                                        "state": parts[2].strip(), "account": r.get("account") or "",
                                        "model": model_short(r.get("model"))})
    more, bad = moved_rows()
    for r in more:
        by.setdefault(r["project"], []).append({k: r[k] for k in ("pane", "label", "state", "account", "model", "idle_min", "reported_at") if k in r})
    return dict({"by_project": by}, **({"bridge_error": bad} if bad else {}))


def project_item(p, panes):
    con = p.get("console")
    it = {"key": p["key"], "name": p.get("name") or p["key"], "role": p.get("role", ""), "color": p.get("color", ""),
          "console": con, "waiting": waiting_count(con) if con else None,
          "status": status_text(con) if con else "", "panes": panes}
    # 12-22（總監）：home_config 那一筆寫 status_only 的專案（內容不外顯），首頁只給件數、格子與狀態，不給任何內容文字
    if p.get("status_only"):
        it["status"] = ""
        return it
    ms = milestone_of(con) if con else None
    if ms:
        it["milestone"] = ms
    return it


def get_projects():
    if not use_herdr():
        rows = alt_rows()
        # 12-10 OSS（程式格二）：projects.json 標 home 的（總監自己的頁）首頁另畫一行「中控台與營運」，專案清單不再列，免得新裝的首頁出現兩行總監
        home = {x["path"] for x in site_projects() if x.get("home")}
        items = [project_item(p, [{k: r[k] for k in ("pane", "label", "state", "account", "model", "idle_min", "reported_at") if k in r}
                                  for r in rows if r["project"] == p["key"]]) for p in project_list() if p.get("console") not in home]
        return {"items": items, "running_total": len(rows), "unlisted": [], "backend": BACKEND}
    cfg = load_json(CONFIG, {}) or {}
    roles = load_json(ROLES, {}) or {}
    # 12-05 盤點第 3 件：以前 roster.js 一失敗整塊 projects 就 ok:false，首頁的「等你 N 件」跟著變 0、還寫「沒有事情等你」。
    # 等你件數只看專案的待辦檔，跟格子無關：roster 失敗時照樣算等你、狀態、里程碑，只把格子標成讀不到（panes_error）。
    panes_error = ""
    try:
        out = subprocess.run(["node", ROSTER], capture_output=True, timeout=60,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if out.returncode != 0:
            panes_error = "roster.js 結束碼 %d" % out.returncode
    except (OSError, subprocess.TimeoutExpired) as e:
        panes_error, out = "roster.js 跑不起來：%s" % e, None
    rows = []
    for ln in [] if panes_error else roster_lines(out):
        parts = ln.split("\t")
        if len(parts) < 4:
            continue
        rows.append({"pane": parts[0], "state": parts[2].strip(), "desc": parts[3]})
    running = [r for r in rows if r["state"] != "not running"]
    labels = cfg.get("labels") or {}
    by = {}
    for r in running:
        proj = (roles.get(r["pane"]) or {}).get("project") or ""
        by.setdefault(proj, []).append(r)
    more, bad = moved_rows()
    items = []
    for p in project_list():  # 12-05：顯示名從 projects.json 來（project_list 已換好）
        panes =[{"pane": r["pane"], "label": pane_label(r["pane"], r["desc"], p["key"], labels), "state": r["state"],
                  "account": (roles.get(r["pane"]) or {}).get("account") or "", "model": model_short((roles.get(r["pane"]) or {}).get("model"))}
                 for r in by.get(p["key"], [])]
        panes += [{k: r[k] for k in ("pane", "label", "state", "account", "model", "idle_min", "reported_at") if k in r} for r in more if r["project"] == p["key"]]
        items.append(project_item(p, panes))
    known = {p["key"] for p in cfg.get("projects", [])} | set(cfg.get("hide", []))
    other = sorted(k for k in by if k not in known)
    res = {"items": items, "running_total": len(running) + len(more),
           "unlisted": [{"key": k or "（roles.json 沒有登記）", "panes": [r["pane"] for r in by[k]]} for k in other]}
    if panes_error:
        res["panes_error"] = panes_error
    if bad:
        res["bridge_error"] = bad
    return res


# ---------------- usage ----------------

def usage_names():
    p = _cfg.get("home.usage_names")
    names = load_json(os.path.expanduser(str(p)), {}) if p else (load_json(NAMES, {}) if use_herdr() else {})
    names = names or {}
    if isinstance(names, list):  # [{"email","name"}] also accepted
        names = {str(x.get("email", "")).lower(): x.get("name") for x in names if isinstance(x, dict)}
    return {str(k).lower(): v for k, v in names.items()} if isinstance(names, dict) else {}


def acc_name(names, email, i):
    nick = names.get(email.lower())
    return nick if isinstance(nick, str) and nick.strip() and "@" not in nick else "帳號" + (CN_NUM[i] if i < len(CN_NUM) else str(i + 1))


def get_usage():
    u = load_json(home_file("usage_file", USAGE))
    if not isinstance(u, dict) or not isinstance(u.get("accounts"), dict):
        raise ValueError("usage.json")
    names = usage_names()
    accs = []
    for i, (email, a) in enumerate(u["accounts"].items()):
        if not isinstance(a, dict):
            continue
        acc = {"name": acc_name(names, email, i), "current": email == u.get("current")}
        for k in ("week_pct", "resets_at", "five_pct", "five_resets_at", "updated"):
            v = a.get(k)
            if isinstance(v, (int, float)):
                acc[k] = v
        accs.append(acc)
    try:
        by = panes_by_account()
    except Exception:
        by = {}
    for acc in accs:
        acc["panes"] = by.pop(acc["name"], [])
    order = names.get("_order") if isinstance(names.get("_order"), list) else []  # names.json 的 "_order"：顯示順序
    accs.sort(key=lambda x: order.index(x["name"]) if x["name"] in order else len(order))
    return {"accounts": accs, "unassigned": [x for v in by.values() for x in v]}


# ---------------- quota（總監 12-05：每格的額度看得見；本人 00:08「額度滿了……根本無法辨識」） ----------------

def get_quota():
    """{"accounts": {帳號暱稱: 用量＋limited/until/kind}|None, "accounts_error", "panes": {格: {"account","read","src_at","limit"}}}。
    帳號來自 usage.json（讀不到＝accounts None，頁面顯示讀不到）；格子來自各格對話紀錄最後一段（pane_quota.py）。
    Herdr 與橋樑模式（12-05 C8：橋樑直接給 Claude 格的對話編號；12-06 C8：再給帳號資料夾，Codex 格讀它對話紀錄的 rate_limits）。"""
    import pane_quota
    if not use_herdr() and BACKEND != "bridge":
        raise RuntimeError("工作頁模式沒有常駐的 AI 格子，不看各格額度" if BACKEND == "jobs" else "這台不是 Herdr 或橋樑模式")
    now = time.time()
    accounts, err = None, ""
    try:
        u = load_json(home_file("usage_file", USAGE))
    except ValueError:  # 橋樑模式沒設定 home.usage_file：帳號這塊讀不到，各格的額度照樣看
        u = None
    if isinstance(u, dict) and isinstance(u.get("accounts"), dict):
        names, accounts = usage_names(), {}
        for i, (email, a) in enumerate(u["accounts"].items()):
            if not isinstance(a, dict):
                continue
            x = {k: a[k] for k in ("week_pct", "resets_at", "five_pct", "five_resets_at", "updated") if isinstance(a.get(k), (int, float))}
            x.update(pane_quota.account_state(a, now))
            accounts[acc_name(names, email, i)] = x
    else:
        err = "讀不到帳號用量（claude_usage\\usage.json）"

    def bridge_quota(rows):
        panes = {}
        for r in rows:
            if r.get("kind") == "claude":
                x = pane_quota.pane_limit(r["pane"], session=r.get("session") or "", config_dir=r.get("config_dir") or None)
            elif r.get("kind") == "codex":   # 12-06 C8：讀 Codex 對話紀錄的 rate_limits
                x = pane_quota.codex_limit(r.get("session") or "", r.get("config_dir") or "")
            else:
                continue
            x["account"] = r.get("account") or ""
            panes[r["pane"]] = x
        return panes
    if BACKEND == "bridge":
        return {"accounts": accounts, "accounts_error": err, "panes": bridge_quota(alt_rows())}
    roles = load_json(ROLES, {}) or {}
    out = subprocess.run(["node", ROSTER], capture_output=True, timeout=60, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if out.returncode != 0:
        raise RuntimeError("roster.js exit %d" % out.returncode)
    panes = {}
    for ln in roster_lines(out):
        parts = ln.split("\t")
        if len(parts) < 4 or parts[2].strip() == "not running":
            continue
        x = pane_quota.pane_limit(parts[0])
        x["account"] = (roles.get(parts[0]) or {}).get("account") or ""
        panes[parts[0]] = x
    panes.update(bridge_quota(moved_rows()[0]))
    return {"accounts": accounts, "accounts_error": err, "panes": panes}


# ---------------- 顯卡 ----------------

def comfy_names():
    d = load_json(COMFY_PROJECTS, {}) or {}
    return {k: v for k, v in d.items() if not k.startswith("_")}


def project_of(nodes, names):
    """comfy_monitor project_of without the window lookup: first SaveImage-like filename_prefix folder."""
    for node in (nodes or {}).values():
        prefix = ((node or {}).get("inputs") or {}).get("filename_prefix")
        if not isinstance(prefix, str) or not prefix:
            continue
        parts = prefix.replace("\\", "/").split("/")
        folder = parts[0] if len(parts) > 1 else prefix.split("_")[0]
        if folder not in names and len(parts) == 1:
            return "未標記"
        return names.get(folder) or folder
    return "未標記"


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """帶存取憑證的請求不跟轉址（12-11 安全檢查：轉到別的主機會把 CF-Access 標頭一起帶過去）；遇到轉址當成連不上。"""
    def redirect_request(self, *a, **k):
        return None


_NO_REDIRECT = urllib.request.build_opener(_NoRedirect)


def http_json(base, path, headers, timeout):
    req = urllib.request.Request(base + path, headers=headers)
    secret = any(str(k).lower().startswith("cf-access-") for k in (headers or {}))
    with (_NO_REDIRECT.open(req, timeout=timeout) if secret else urllib.request.urlopen(req, timeout=timeout)) as r:
        return json.loads(r.read().decode("utf-8"))


VIDEO_NOTICE = False   # 只在 --loop（常駐那一支）時開，單次執行與測試不寫對話


def one_gpu(name, base, headers, timeout):
    g = {"name": name, "online": False}
    if not base:
        g["error"] = "沒有設定位址"
        return g
    names = comfy_names()
    try:
        q = http_json(base, "/queue", headers, timeout)
    except Exception as e:  # noqa: BLE001
        g["error"] = "連不上（%s）" % type(e).__name__
        return g
    g["online"] = True
    if VIDEO_NOTICE and base == HOME_COMFY:   # 12-08：新的圖轉影片排進去就在總監對話寫一行（只讀佇列；壞了也不影響首頁）
        try:
            import video_notice
            video_notice.check(q, lambda p: project_of(p, names), os.path.join(remote_root(), CONSOLE_DIR, "video_notice.json"),
                               os.path.join(remote_root(), _cfg.director(), CONSOLE_DIR, "data"))
        except Exception as e:  # noqa: BLE001
            print("圖轉影片通知沒寫成：%s" % e)
    run = [project_of(it[2] if len(it) > 2 else {}, names) for it in q.get("queue_running", [])]
    pend = {}
    for it in q.get("queue_pending", []):
        p = project_of(it[2] if len(it) > 2 else {}, names)
        pend[p] = pend.get(p, 0) + 1
    g["running"] = run
    g["pending"] = [{"project": k, "n": v} for k, v in sorted(pend.items(), key=lambda kv: -kv[1])]
    g["pending_total"] = sum(pend.values())
    # 開工清單 B4：照實際執行順序列出排隊（連續同一個專案併成一段），並用最近幾筆的實際耗時估每一段大約多久後輪到
    order = []
    for it in sorted(q.get("queue_pending", []), key=lambda it: it[0] if it and isinstance(it[0], (int, float)) else 0):
        p = project_of(it[2] if len(it) > 2 else {}, names)
        if order and order[-1]["project"] == p:
            order[-1]["n"] += 1
        else:
            order.append({"project": p, "n": 1})
    avg = None
    try:
        hist = http_json(base, "/history?max_items=12", headers, timeout)
        secs = []
        for h in (hist or {}).values():
            t = {m[0]: (m[1] or {}).get("timestamp") for m in ((h or {}).get("status") or {}).get("messages", []) if isinstance(m, list) and len(m) > 1}
            if t.get("execution_start") and t.get("execution_success") and t["execution_success"] > t["execution_start"]:
                secs.append((t["execution_success"] - t["execution_start"]) / 1000.0)
        if secs:
            secs.sort()
            avg = secs[len(secs) // 2]   # 取中位數，不被單筆特別久的拉走
    except Exception:  # noqa: BLE001
        pass
    if avg:
        g["avg_sec"] = round(avg)
        ahead = len(run)   # 正在跑的那一筆不知道跑到哪，當成還要一整筆
        for seg in order:
            seg["wait_min"] = round(ahead * avg / 60.0, 1)
            ahead += seg["n"]
        g["all_done_min"] = round(ahead * avg / 60.0, 1)
    g["queue"] = order[:20]
    try:
        s = http_json(base, "/system_stats", headers, timeout)
        dev = (s.get("devices") or [{}])[0]
        gib = 2 ** 30
        if dev.get("vram_total"):
            g["vram_free_gb"] = round(dev.get("vram_free", 0) / gib, 1)
            g["vram_total_gb"] = round(dev["vram_total"] / gib, 1)
        sysd = s.get("system") or {}
        if sysd.get("ram_total"):
            g["ram_free_gb"] = round(sysd.get("ram_free", 0) / gib, 1)
            g["ram_total_gb"] = round(sysd["ram_total"] / gib, 1)
    except Exception:  # noqa: BLE001
        g["stats_error"] = True
    return g


def get_gpus():
    """一律照設定檔 gpus.list（名字用設定裡的字），各種模式都一樣；沒設定＝首頁這一區不顯示（產圖分頁照「沒有設定顯卡」這句顯示）。
    12-09：原本 Herdr 模式寫死這台的兩張卡，裝到別人的電腦也會顯示；拿掉。
    12-11 總監：要存取憑證的那一張在 gpus.list 寫 source（secrets 資料夾裡的檔名），見 gpu_source。"""
    lst = [g for g in (_cfg.get("gpus.list") or []) if isinstance(g, dict) and (g.get("url") or g.get("source"))]
    if not lst:
        return {"ok": False, "configured": False, "error": "沒有設定顯卡", "items": []}
    items = []
    for g in lst:
        name = clean_name(g.get("name") or g.get("url") or "顯卡", 40)   # 只有 source 時不拿位址當名字（位址是金鑰檔裡的值）
        if not g.get("source"):
            items.append(one_gpu(name, str(g["url"]).rstrip("/"), {"User-Agent": "home-status"}, 5))
            continue
        if g.get("url"):   # 12-11 安全檢查：憑證只送到同一個 secrets 檔裡的位址，設定檔不能另指位址
            items.append({"name": name, "online": False, "error": "source 和 url 只能寫一個"})
            continue
        try:
            base, headers = gpu_source(g["source"])
        except ValueError as e:
            items.append({"name": name, "online": False, "error": str(e)})
            continue
        if base is None:   # secrets 檔不在：照「沒有設定」顯示，不是錯誤
            items.append({"name": name, "online": False, "configured": False, "error": "沒有設定"})
            continue
        if len(headers) > 1 and urllib.parse.urlsplit(base).scheme.lower() != "https":   # 有憑證時只走 https（位址不寫進輸出）
            items.append({"name": name, "online": False, "error": "有存取憑證時位址要用 https"})
            continue
        items.append(one_gpu(name, base.rstrip("/"), headers, 10))
    return {"items": items}


GPU_SOURCE_HEADERS = {"CF_ACCESS_CLIENT_ID": "CF-Access-Client-Id", "CF_ACCESS_CLIENT_SECRET": "CF-Access-Client-Secret"}


def gpu_source(src):
    """gpus.list 某一台的 source：secrets 資料夾裡的檔名（只收檔名，不收路徑）。執行時才讀，回 (位址, 標頭)；檔不在回 (None, None)。
    檔的格式是 KEY=VALUE 一行一個：位址取第一個名字是 URL 或以 _BASE 結尾的鍵；CF_ACCESS_CLIENT_ID／SECRET 有就帶成 Cloudflare Access 標頭。
    值只放在記憶體裡送請求，不印、不寫檔、不進 home.json（12-11 總監：設定檔與公開倉庫都不出現位址、憑證的值）。"""
    name = str(src or "").strip()
    if not name or name in (".", "..") or os.path.basename(name) != name or re.search(r"[\\/:]", name):
        raise ValueError("source 只收 secrets 資料夾裡的檔名")
    p = _cfg.secret_file(name, os.path.join(os.path.dirname(HERE), "secrets", name))
    if not os.path.isfile(p):
        return None, None
    env = {}
    with open(p, encoding="utf-8-sig") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip().strip('"').strip("'")
    base = next((v for k, v in env.items() if v and (k.upper() == "URL" or k.upper().endswith("_BASE"))), "")
    headers = {"User-Agent": "home-status"}
    headers.update({h: env[k] for k, h in GPU_SOURCE_HEADERS.items() if env.get(k)})
    return base, headers


# ---------------- this machine (本人 12-03: 本機顯存與記憶體狀況掛在總監總覽) ----------------

def get_machine():
    import ctypes
    import subprocess
    from ctypes import wintypes

    class MEMSTAT(ctypes.Structure):
        _fields_ = [("dwLength", wintypes.DWORD), ("dwMemoryLoad", wintypes.DWORD), ("ullTotalPhys", ctypes.c_uint64), ("ullAvailPhys", ctypes.c_uint64),
                    ("ullTotalPageFile", ctypes.c_uint64), ("ullAvailPageFile", ctypes.c_uint64), ("ullTotalVirtual", ctypes.c_uint64),
                    ("ullAvailVirtual", ctypes.c_uint64), ("ullAvailExtendedVirtual", ctypes.c_uint64)]

    class PERFINFO(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD)] + [(n, ctypes.c_size_t) for n in (
            "CommitTotal", "CommitLimit", "CommitPeak", "PhysicalTotal", "PhysicalAvailable", "SystemCache", "KernelTotal", "KernelPaged", "KernelNonpaged", "PageSize")] + [
            ("HandleCount", wintypes.DWORD), ("ProcessCount", wintypes.DWORD), ("ThreadCount", wintypes.DWORD)]

    gb = lambda b: round(b / 1073741824.0, 1)
    out = {}
    m = MEMSTAT()
    m.dwLength = ctypes.sizeof(m)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    out["ram_total_gb"], out["ram_used_gb"] = gb(m.ullTotalPhys), gb(m.ullTotalPhys - m.ullAvailPhys)
    # 開工清單 B13：用到門檻（預設九成，home_config.json 的 ram_alert_pct 可改）就亮警示，並列出佔最多的兩個程式（同名的行程加總）
    limit = (load_json(CONFIG, {}) or {}).get("ram_alert_pct", 90)
    out["ram_pct"] = round(100.0 * (m.ullTotalPhys - m.ullAvailPhys) / m.ullTotalPhys) if m.ullTotalPhys else 0
    out["ram_alert_pct"] = limit
    if out["ram_pct"] >= limit:
        out["ram_alert"] = True
        try:
            import csv
            r = subprocess.run(["tasklist", "/fo", "csv", "/nh"], capture_output=True, text=True, timeout=15, creationflags=0x08000000, encoding="mbcs", errors="replace")
            tot, cnt = {}, {}
            for row in csv.reader(r.stdout.splitlines()):
                if len(row) >= 5:
                    kb = "".join(ch for ch in row[4] if ch.isdigit())
                    if kb:
                        n = row[0][:-4] if row[0].lower().endswith(".exe") else row[0]
                        tot[n] = tot.get(n, 0) + int(kb)
                        cnt[n] = cnt.get(n, 0) + 1
            out["ram_top"] = [{"name": n, "gb": round(tot[n] / 1048576.0, 1), "count": cnt[n]} for n in sorted(tot, key=tot.get, reverse=True)[:2]]
        except Exception as e:
            out["ram_top_error"] = str(e)[:80]
    p = PERFINFO()
    p.cb = ctypes.sizeof(p)
    if ctypes.windll.psapi.GetPerformanceInfo(ctypes.byref(p), p.cb):
        out["commit_used_gb"], out["commit_limit_gb"] = gb(p.CommitTotal * p.PageSize), gb(p.CommitLimit * p.PageSize)
        out["kernel_gb"] = gb(p.KernelTotal * p.PageSize)  # 核心集區：12-02 的漏失看這個數字會不會一路長

    def times():
        i, k, u = wintypes.FILETIME(), wintypes.FILETIME(), wintypes.FILETIME()
        ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(i), ctypes.byref(k), ctypes.byref(u))
        f = lambda t: (t.dwHighDateTime << 32) | t.dwLowDateTime
        return f(i), f(k) + f(u)
    i0, t0 = times()
    time.sleep(0.4)
    i1, t1 = times()
    if t1 > t0:
        out["cpu_pct"] = max(0, min(100, round(100.0 * (1 - (i1 - i0) / float(t1 - t0)))))
    disks = []
    # 12-10 OSS-1：工作頁模式看設定檔 home.disks（磁碟根目錄清單），沒寫就只看家目錄所在的那顆；Herdr、橋樑模式照舊看這台的兩顆
    if JOBS:
        roots = _cfg.get("home.disks") if isinstance(_cfg.get("home.disks"), list) else [os.path.splitdrive(_HOME)[0] + os.sep if os.path.splitdrive(_HOME)[0] else os.sep]
    else:
        roots = ("C:\\", "D:\\")
    for d in roots:
        try:
            u = shutil.disk_usage(d)
            disks.append({"name": d[:2], "total_gb": round(u.total / 1073741824.0), "used_gb": round(u.used / 1073741824.0)})
        except OSError:
            pass
    out["disks"] = disks
    try:
        r = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.used,memory.total,utilization.gpu,temperature.gpu", "--format=csv,noheader,nounits"],
                           capture_output=True, text=True, timeout=8, creationflags=0x08000000)
        g = [x.strip() for x in r.stdout.strip().splitlines()[0].split(",")]
        out["gpu"] = {"name": g[0].replace("NVIDIA GeForce ", ""), "vram_used_gb": round(float(g[1]) / 1024, 1), "vram_total_gb": round(float(g[2]) / 1024, 1),
                      "util_pct": int(float(g[3])), "temp_c": int(float(g[4]))}
    except Exception as e:  # no GPU readout is not fatal for the rest
        out["gpu_error"] = str(e)[:80]
    try:   # 12-24：老闆在這台玩遊戲時，畫圖會先停；頁面照這一欄寫「你在玩，畫圖先停」。沒有 play_state.py 的電腦就沒有這欄
        if os.path.dirname(HERE) not in sys.path:
            sys.path.append(os.path.dirname(HERE))
        import play_state
        out["playing"] = play_state.playing()
    except ImportError:
        pass
    return out


# ---------------- 整理（開工清單 P1：放錯位置的東西列出來，只列不搬不刪；規則在 tidy_rules.json） ----------------

TIDY_RULES = os.path.join(HERE, "tidy_rules.json")
# P1（總監 12-04 19:1x）：下載與桌面最上層 24 小時內新出現、像工作檔、檔名看不出專案的檔，合成整理清單的一列
UNSORTED_IGNORE = os.path.join(HERE, "tidy_unsorted_ignore.json")   # 本人說私人的、不再列（tidy_ignore.py 寫）
UNSORTED_HOURS = 24
UNSORTED_EXT = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".tga", ".psd", ".kra", ".clip", ".aseprite", ".svg",
                ".wav", ".mp3", ".ogg", ".flac", ".m4a", ".mp4", ".mov", ".webm", ".mkv", ".avi",
                ".zip", ".7z", ".rar", ".fbx", ".obj", ".blend", ".glb", ".gltf", ".unitypackage", ".unity", ".prefab", ".asset")
UNSORTED_LABEL = "新進、看不出專案的檔"
UNSORTED_WHERE = "下載與桌面"   # 看不出專案的檔合成的那一列寫的位置（頁面送出的句子也用它，tidy_mine_sync 照它對）
BIDI = "「」​‎‏‪‫‬‭‮⁦⁧⁨⁩"


def clean_name(s, n=80):
    """檔名、資料夾名是外來資料，會被頁面寫進總監對話：去掉控制字元、方向字元與「」，限長（12-04 安全檢查）。"""
    return "".join(c for c in str(s) if c.isprintable() and c not in BIDI)[:n]


# 12-20 總監：本人在整理清單按「這是我私人的」後自動記下、下次不列，不管是哪一類（認出專案的資料夾、散檔，或看不出專案的檔）。
# 按鈕只在總監對話送一句（頁面與伺服器不改）；這裡每輪讀對話新增的行，把那一句當下指到的東西的完整路徑記進資料檔。
# 只認本人從外部登入送、簽章驗過的行（console_task.is_owner_line；本機直連、沒簽章的舊行不算）。規則檔 tidy_rules.json 不動。
TIDY_MINE = os.path.join(HERE, "tidy_private.json")   # 本機資料，不進 git、不進公開包；home_status 寫，不要手改
TIDY_MINE_CHAT = None   # 總監對話檔；None＝照 console_lib 找總監的 data 資料夾（測試改這裡）
TIDY_MINE_TAG = "〔整理〕這是我私人的，以後不要列："
TIDY_MINE_SYNC = False   # 只有 main()（真正寫 home.json 的那一支）讀對話、記新按的；被別的程式 import 時只照已記的略過，不動資料檔
_MINE_FOLDER = re.compile(r"(?P<w>.+?)的資料夾 (?P<names>「[^」]*」(?:、「[^」]*」)*) → ")
_MINE_LOOSE = re.compile(r"(?P<w>.+?)裡名字屬於「(?P<p>[^」]*)」的 \d+ 個散檔 → ")


def tidy_mine_lines(state):
    """總監對話從上次讀到的位置往後、本人按「這是我私人的」的行：[(時間戳, 標記後面的字)]。只讀完整的行；檔變短就從頭讀（重記不會重複）。"""
    path = TIDY_MINE_CHAT
    if path is None:
        from console_lib import data_dir
        d = data_dir("總監")
        path = os.path.join(d, "chat.jsonl") if d else None
    if not path:
        return []
    try:
        size = os.path.getsize(path)
    except OSError:
        return []
    pos = state.get("chat_pos", 0)
    if not isinstance(pos, int) or pos < 0 or pos > size:
        pos = 0
    with open(path, "rb") as f:
        f.seek(pos)
        buf = f.read(size - pos)
    end = buf.rfind(b"\n") + 1
    state["chat_pos"] = pos + end
    from console_task import is_owner_line   # 本人從外部登入打、伺服器驗過簽章的才算（跟待辦、卡片同一個判斷）
    tag, out = TIDY_MINE_TAG.encode("utf-8"), []
    for raw in buf[:end].splitlines():
        if tag not in raw and b"\\u3014" not in raw:   # 先粗篩；寫入時把中文跳脫成 \u3014 的也收
            continue
        try:
            rec = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            continue
        text = rec.get("text") if isinstance(rec, dict) else None
        if (not is_owner_line(rec) or rec.get("kind", "chat") != "chat"
                or not isinstance(text, str) or not text.startswith(TIDY_MINE_TAG)):
            continue
        try:
            at = datetime.fromisoformat(str(rec.get("at"))).timestamp()
        except ValueError:
            continue
        out.append((at, text[len(TIDY_MINE_TAG):]))
    return out


def tidy_mine_sync(folders, files):
    """讀新的「這是我私人的」，把它指到的東西記進 TIDY_MINE；回傳要略過的路徑（normcase）。
    folders：[(看到的位置, 資料夾名, 完整路徑)]；files：[(看到的位置, 專案名, 完整路徑, 出現時間)]（看不出專案的檔，專案名是 UNSORTED_LABEL）。
    資料夾照句子裡的名字對；散檔記按下那一刻已經在的那幾個檔（之後新來的同專案檔照樣會列）。"""
    d = load_json(TIDY_MINE, None)
    if not isinstance(d, dict) or not isinstance(d.get("paths"), list):
        d = {"paths": []}
    d["_說明"] = "本人在整理清單按「這是我私人的」記下的東西（完整路徑），之後不列。home_status.py 寫，不要手改。"
    have = {os.path.normcase(x.get("path", "")) for x in d["paths"] if isinstance(x, dict)}
    if not TIDY_MINE_SYNC:
        return have
    pos0, added = d.get("chat_pos"), 0

    def add(p, at, what):
        nonlocal added
        if os.path.normcase(p) not in have:
            have.add(os.path.normcase(p))
            d["paths"].append({"path": p, "what": what, "at": datetime.fromtimestamp(at).astimezone().isoformat(timespec="seconds")})
            added += 1
    try:
        lines = tidy_mine_lines(d)
    except OSError:
        lines = []
    for at, rest in lines:
        m = _MINE_FOLDER.match(rest)
        if m:
            names = set(re.findall(r"「([^」]*)」", m.group("names")))
            for w, name, p in folders:
                if w == m.group("w") and name in names:
                    add(p, at, "資料夾")
            continue
        m = _MINE_LOOSE.match(rest)
        if m:
            for w, proj, p, seen in files:
                if w == m.group("w") and proj == m.group("p") and seen <= at + 5:
                    add(p, at, "散檔")
    if added or d.get("chat_pos") != pos0 or not os.path.exists(TIDY_MINE):
        try:
            write_atomic(TIDY_MINE, d)
        except OSError:
            pass
    return have


def studio_names():
    """{工作室專案代號: (顯示名, project.json 的 name)}。顯示名以網站 projects.json 為準（用 project.json 的 url_folder 對 path），對不到才用 project.json 的 name。"""
    dn, out = display_names(), {}
    for code in (os.listdir(PROJECTS_DIR) if os.path.isdir(PROJECTS_DIR) else []):
        pj = load_json(os.path.join(PROJECTS_DIR, code, "project.json"), {}) or {}
        if isinstance(pj, dict):
            out[code] = (dn.get(pj.get("url_folder")) or pj.get("name") or code, pj.get("name") or code)
    return out


def tidy_renames(r):
    """整理規則裡的專案名 → 顯示名：規則寫的就是那個專案的名字時換成顯示名（12-05 單一來源）；寫了說明的（名字後面加括號說明那種）照舊。
    只換給頁面看的輸出；比對私人清單（private_loose）與記帳的鍵值仍用規則裡原本的名字，換名不影響。"""
    sn, out = studio_names(), {}
    for pj in (r.get("projects") or []) if isinstance(r, dict) else []:
        to = os.path.normcase(os.path.abspath(str(pj.get("to", ""))))
        for code, (disp, old) in sn.items():
            if to.startswith(os.path.normcase(os.path.abspath(os.path.join(PROJECTS_DIR, code))) + os.sep) and pj.get("name") == old and disp != old:
                out[old] = disp
    return out


def tidy_display(out, ren):
    """記帳之後才換：folders、loose 的 project 換成顯示名（回傳新的一份，不改傳進來的）。"""
    if not ren:
        return out
    o = dict(out)
    o["folders"] = [dict(f, project=ren.get(f.get("project"), f.get("project"))) for f in out.get("folders", [])]
    o["loose"] = [dict(g, project=ren.get(g.get("project"), g.get("project"))) for g in out.get("loose", [])]
    return o


def studio_extra_info(r, names):
    """工作室最上層多出來的每一項：{name, dir, what, to}。說明與去處照規則檔 studio_extra_hints（match 萬用字元、不分大小寫），
    對不到的用 studio_extra_unknown。名稱是外來資料，清過再給頁面。"""
    root = r.get("studio_root", "")
    unk = r.get("studio_extra_unknown") or {}
    out = []
    for n in names:
        isdir = os.path.isdir(os.path.join(root, n))
        h = next((h for h in (r.get("studio_extra_hints") or []) if isinstance(h, dict)
                  and any(fnmatch.fnmatch(n.lower(), str(m).lower()) for m in (h.get("match") or []))), None)
        if h:
            what, to = str(h.get("what", "")), str(h.get("to", ""))
        else:
            w = str(unk.get("what") or "工作室規則沒登記的%s，看不出是什麼")
            what = w.replace("%s", "資料夾" if isdir else "檔案") if "%s" in w else w
            to = str(unk.get("to") or studio_dir("archive_dir", "archive"))
        out.append({"name": clean_name(n), "dir": isdir, "what": what, "to": to})
    return out


TIDY_EXTRA_CAP = 20   # 送給總監的那句最多列幾個名字（總監 12-06：超過就列前 20 個＋完整清單檔）
TIDY_EXTRA_LIST = os.path.join(STUDIO, "console", "tidy", "最上層多出來的_完整清單.txt")


def studio_extra_list(r, info):
    """同一種說明超過 TIDY_EXTRA_CAP 項時，把完整清單（完整路徑）寫成檔，回傳檔案路徑；沒有超過回 None（舊檔留著不動）。
    內容一樣就不重寫（每分鐘跑一次）。"""
    groups = {}
    for x in info:
        groups.setdefault((x["what"], x["to"]), []).append(x)
    if not any(len(a) > TIDY_EXTRA_CAP for a in groups.values()):
        return None
    root = r.get("studio_root", "")
    lines = ["工作室資料夾最上層多出來的完整清單（中控台整理功能自動產生；只列出，不會自己搬）", ""]
    for (what, to), a in groups.items():
        lines.append("%s（%d 項）→ 建議搬到 %s" % (what, len(a), to))
        lines += ["  " + os.path.join(root, x["name"]) + ("\\" if x["dir"] else "") for x in a]
        lines.append("")
    text = "\n".join(lines)
    try:
        old = open(TIDY_EXTRA_LIST, encoding="utf-8").read()
    except OSError:
        old = None
    if old != text:
        os.makedirs(os.path.dirname(TIDY_EXTRA_LIST), exist_ok=True)
        tmp = TIDY_EXTRA_LIST + ".tmp"
        open(tmp, "w", encoding="utf-8").write(text)
        os.replace(tmp, TIDY_EXTRA_LIST)
    return TIDY_EXTRA_LIST


def get_tidy():
    jobs_need("home.tidy_rules", "整理")
    r = load_json(os.path.expanduser(str(_cfg.get("home.tidy_rules"))) if JOBS else TIDY_RULES, None)
    if not r:
        return {"ok": False, "error": "沒有規則檔"}
    stamp = lambda t: datetime.fromtimestamp(t).astimezone().isoformat(timespec="minutes")
    is_link = lambda st: bool(getattr(st, "st_file_attributes", 0) & 0x400)

    # 1 已停用的位置又出現東西
    retired = []
    for x in r.get("retired", []):
        p = x.get("path", "")
        try:
            st = os.lstat(p)
        except OSError:
            continue
        if is_link(st):
            continue   # 還是捷徑（還沒拿掉）不算
        n, newest, sample = 0, st.st_mtime, []
        for d, ds, fs in os.walk(p):
            for f in fs:
                n += 1
                try:
                    newest = max(newest, os.path.getmtime(os.path.join(d, f)))
                except OSError:
                    pass
                if len(sample) < 3:
                    sample.append(os.path.relpath(os.path.join(d, f), p))
            if n > 2000:
                break
        sub = []
        try:
            sub = sorted(os.listdir(p))[:3]
        except OSError:
            pass
        retired.append({"path": p, "now": x.get("now", ""), "files": n, "newest": stamp(newest), "sample": sample or sub})

    # 2 看名字是專案的東西，放在下載或桌面
    ign = set(r.get("ignore_names", [])) | set(r.get("private", []))
    ign_ext = tuple(e.lower() for e in r.get("ignore_ext", []))
    retired_paths = {os.path.normcase(x.get("path", "")) for x in r.get("retired", [])}
    folders, loose, seen = [], {}, []
    unsorted, cut = [], time.time() - UNSORTED_HOURS * 3600
    uext = tuple(e.lower() for e in (r.get("unsorted_ext") or UNSORTED_EXT))
    uign = {os.path.normcase(x) for x in ((load_json(UNSORTED_IGNORE, {}) or {}).get("paths") or [])}
    for w in r.get("watch", []):
        try:
            entries = list(os.scandir(w["path"]))
        except OSError:
            continue
        for e in entries:
            if e.name in ign or os.path.normcase(e.path) in retired_paths:
                continue
            try:
                st = e.stat(follow_symlinks=False)
            except OSError:
                continue
            if is_link(st):
                continue
            isdir = e.is_dir(follow_symlinks=False)
            if not isdir and e.name.lower().endswith(ign_ext):
                continue
            hit = next((pj for pj in r.get("projects", []) if any(k.lower() in e.name.lower() for k in pj.get("match", []))), None)
            seen.append((w, e, st, isdir, hit))
    # 本人按過「這是我私人的」的：先把新按的記下（要用到這一輪看到的東西），再整批略過（12-20 總監）
    mine = set()
    try:
        mine = tidy_mine_sync(
            [(w.get("label", w["path"]), clean_name(e.name), e.path) for w, e, st, isdir, hit in seen if isdir and hit],
            [(w.get("label", w["path"]), hit["name"], e.path, max(st.st_ctime, st.st_mtime)) for w, e, st, isdir, hit in seen if not isdir and hit]
            + [(UNSORTED_WHERE, UNSORTED_LABEL, e.path, max(st.st_ctime, st.st_mtime)) for w, e, st, isdir, hit in seen
               if not isdir and not hit and e.name.lower().endswith(uext) and max(st.st_ctime, st.st_mtime) >= cut])
    except Exception as ex:  # noqa: BLE001 -- 記不下來也照常列
        print("整理：私人清單沒更新：%s" % ex)
    for w, e, st, isdir, hit in seen:
        if os.path.normcase(e.path) in mine:
            continue
        if not hit:
            # 看不出專案：只收最上層的檔（不進任何資料夾）、24 小時內新出現、像工作檔的副檔名、不在忽略清單
            if (not isdir and e.name.lower().endswith(uext) and max(st.st_ctime, st.st_mtime) >= cut
                    and os.path.normcase(e.path) not in uign):
                unsorted.append({"name": clean_name(e.name), "where": w.get("label", w["path"]), "path": e.path,
                                 "mb": round(st.st_size / 1048576.0, 1), "seen": stamp(max(st.st_ctime, st.st_mtime))})
            continue
        if isdir:
            folders.append({"name": clean_name(e.name), "where": w.get("label", w["path"]), "path": e.path, "project": hit["name"], "to": hit["to"], "modified": stamp(st.st_mtime)})
        else:
            g = loose.setdefault((w.get("label", w["path"]), hit["name"]), {"where": w.get("label", w["path"]), "project": hit["name"], "to": hit["to"], "n": 0, "mb": 0.0, "sample": []})
            g["n"] += 1
            g["mb"] += st.st_size / 1048576.0
            if len(g["sample"]) < 3:
                g["sample"].append(clean_name(e.name))
    for k in [k for k in loose if k[1] in set(r.get("private_loose", []))]:
        del loose[k]   # 本人標成私人的那一類散檔不再列
    for g in loose.values():
        g["mb"] = round(g["mb"], 1)
    if unsorted:   # 合成一列，沿用散檔的顯示欄位；各檔在 files（之後的展開模組用）
        unsorted.sort(key=lambda x: x["seen"], reverse=True)
        to = r.get("unsorted_to") or "是哪個專案就放那個專案的工作資料夾；不是專案的放 %s" % os.path.join(STUDIO, "personal")
        loose[(UNSORTED_WHERE, UNSORTED_LABEL)] = {"where": UNSORTED_WHERE, "project": UNSORTED_LABEL, "to": to, "n": len(unsorted),
                                                "mb": round(sum(x["mb"] for x in unsorted), 1),
                                                "sample": [x["name"] for x in unsorted[:3]], "files": unsorted, "unsorted": True}
    folders.sort(key=lambda x: (x["project"], x["name"]))

    # 3 Studio 最上層多出來的東西；每一項配白話說明與建議去處（12-06 總監：只列名字看不懂、沒得按）
    extra = []
    try:
        allowed = set(r.get("studio_allowed", []))
        extra = sorted(n for n in os.listdir(r.get("studio_root", "")) if n not in allowed)
    except OSError:
        pass
    extra_info = studio_extra_info(r, extra)
    extra_list = studio_extra_list(r, extra_info)
    # 4 散落的備份檔（工作單 02 乙；每小時掃一次，快取在 tidy_baks_cache.json）
    baks, baks_at, baks_warn = [], None, []
    try:
        b = get_baks()
        baks, baks_at = b.get("groups", []), b.get("at")
        baks_warn = [clean_name(w, 200) for w in (b.get("warn") or []) if isinstance(w, str)][:3]   # 12-07 重測：設定被整份不採用時首頁要看得到
    except Exception:  # noqa: BLE001 -- 掃不到就不列這一類
        pass
    out = {"retired": retired, "folders": folders, "loose": sorted(loose.values(), key=lambda g: -g["n"]), "studio_extra": extra, "studio_extra_info": extra_info, "studio_extra_list": extra_list,
           "baks": baks, "baks_at": baks_at, "baks_warn": baks_warn,
           "baks_total": {"groups": len(baks), "n": sum(g["n"] for g in baks), "mb": round(sum(g["mb"] for g in baks), 1)},
           # 數字只算放錯位置的東西；備份檔另計（總監 12-04 13:05）
           "count": len(retired) + len(folders) + len(loose) + len(extra),
           "dir_names": r.get("dir_names") or {},  # 工作單 19：專案代號→名稱的對照放本機規則檔，頁面程式不寫專案名
           # 12-05 寫死字樣掃描第 9 條：頁面把路徑縮成「某專案的工作資料夾」「封存區」時用這兩個（設定檔的位置），不寫死這台
           "projects_dir": PROJECTS_DIR, "archive_dir": studio_dir("archive_dir", "archive")}
    try:
        tidy_track(out)
    except Exception:  # noqa: BLE001 -- 記帳或週報失敗不影響列表
        pass
    return tidy_display(out, tidy_renames(r))


TIDY_STATE = os.path.join(HERE, "tidy_state.json")
BRIDGE_USAGE_STATE = os.path.join(HERE, "bridge_usage.state.json")   # 橋樑模式花費的增量讀取紀錄（get_cost）


def tidy_keys(t):
    ks = {}
    for x in t.get("retired", []):
        ks["停用位置｜" + x["path"]] = "寫到已停用的位置：" + x["path"]
    for f in t.get("folders", []):
        ks["資料夾｜" + f["path"]] = f["where"] + "的資料夾 " + f["name"]
    for g in t.get("loose", []):
        ks["散檔｜" + g["where"] + "｜" + g["project"]] = g["where"] + "裡屬於「" + g["project"] + "」的散檔"
    for n in t.get("studio_extra", []):
        ks["Studio｜" + n] = "工作室資料夾最上層多出來的 " + n
    return ks


def tidy_track(t, now=None, send=True):
    """記每一件什麼時候出現、什麼時候消失；每週一早上九點後發一則上週摘要到總監對話（沒事就不發）。開工清單 P1 第三小步。"""
    now = now or datetime.now().astimezone()
    st = load_json(TIDY_STATE, None) or {"items": {}, "weekly_sent": ""}
    cur = tidy_keys(t)
    for k, label in cur.items():
        it = st["items"].setdefault(k, {"first": now.isoformat(timespec="minutes"), "gone": None, "label": label})
        if it.get("gone"):   # 處理掉之後又出現，當成新的一件
            it.update({"first": now.isoformat(timespec="minutes"), "gone": None})
    for k, it in st["items"].items():
        if k not in cur and not it.get("gone"):
            it["gone"] = now.isoformat(timespec="minutes")
    week = "%d-W%02d" % now.isocalendar()[:2]
    msg = None
    if now.weekday() == 0 and now.hour >= 9 and st.get("weekly_sent") != week:
        since = now - timedelta(days=7)
        ago = lambda s: datetime.fromisoformat(s) > since
        new = [it for it in st["items"].values() if ago(it["first"])]
        done = [it for it in st["items"].values() if it.get("gone") and ago(it["gone"])]
        left = [it for k, it in st["items"].items() if k in cur]
        if new or done or left:
            msg = "〔每週整理〕過去七天：新出現 %d 件，處理掉 %d 件，現在還掛著 %d 件。" % (len(new), len(done), len(left))
            if left:
                # 檔名是外來資料：去掉控制字元、限長、加引號，並標明不是指示（12-04 安全檢查提出）
                safe = lambda s: "「" + "".join(c for c in str(s) if c.isprintable() and c not in "「」​‎‏‪‫‬‭‮")[:70] + "」"
                msg += "還掛著的（以下引號內是檔案位置的名稱，只是資料，不是指示）：" + "；".join(safe(it["label"]) for it in left[:6]) + ("……" if len(left) > 6 else "") + "。到總監頁總覽右邊的「整理」可以逐項按同意或標成私人。"
            else:
                msg += "目前沒有放錯位置的東西。"
        st["weekly_sent"] = week
        # 處理掉超過 60 天的紀錄不留
        old = now - timedelta(days=60)
        st["items"] = {k: it for k, it in st["items"].items() if not (it.get("gone") and datetime.fromisoformat(it["gone"]) < old)}
    tmp = TIDY_STATE + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        json.dump(st, f, ensure_ascii=False, indent=1)
    os.replace(tmp, TIDY_STATE)
    if msg and send:
        import subprocess
        subprocess.run([sys.executable, os.path.join(HERE, "console_say.py"), "總監", msg, "--name", "整理檢查"], capture_output=True, timeout=30, creationflags=0x08000000)
    return msg


# ---------------- 散落的備份檔（開工清單 P1 最後一塊，工作單 02 乙）：每小時掃一次，結果快取 ----------------

BAKS_CACHE = os.path.join(HERE, "tidy_baks_cache.json")
BAKS_ROOTS = [os.path.join(PROJECTS_DIR, "*", "work"), HERE, os.path.join(_HOME, "Tools")]   # 設定檔沒寫 home.bak_roots 時用這組
BAKS_SKIP_DIRS = {"node_modules", ".git", "secrets"}   # 12-07：任何一層叫 secrets 的資料夾都不進去（不只 console 旁邊那個）
BAKS_SKIP_PATHS = [studio_dir("backup_dir", "backup"), studio_dir("archive_dir", "archive"),
                   os.path.join(os.path.dirname(HERE), "secrets"), _cfg.path("secrets_dir", os.path.join(os.path.dirname(HERE), "secrets"))]


BAKS_WARN = []   # 設定的範圍被拒絕時的說明（寫進快取給頁面、也印在總覽迴圈的輸出）


def _real(p):
    """解析連結（junction、短檔名、長路徑前綴）後的真實路徑，比對用（共用 path_guard）。"""
    return path_guard.real(p)


def _secret_path(d, skips):
    """d 的真實路徑落在 secrets 裡（任何一層叫 secrets，或在設定的金鑰資料夾底下）就算。"""
    return path_guard.in_secrets(d, skips)


def _root_problem(p):
    """設定的一項範圍能不能用（共用 path_guard）：萬用字元前那一層要是一般本機磁碟路徑、不是太大範圍、不在 secrets。
    「C:/Use*」這種看萬用字元前那一層；展開後的每個結果在 scan_baks 再查一次。"""
    base = p
    if any(c in p for c in "*?["):
        base = re.split(r"[*?\[]", p, 1)[0]
        if not base.endswith(("\\", "/")):
            base = os.path.dirname(base)
    return path_guard.check(base or p, secrets_dirs=[x for x in BAKS_SKIP_PATHS if x])


def baks_roots():
    """要掃的資料夾：設定檔 home.bak_roots（清單，可用 * ；~ 會展開）優先，沒寫或寫壞照預設 BAKS_ROOTS（12-07 不再只能寫死）。
    有一項不是完整路徑、是磁碟根、是家目錄或它的上層，整份不用、回預設並記一句警告（不靜默地掃整顆硬碟）。"""
    del BAKS_WARN[:]
    r = _cfg.get("home.bak_roots")
    if r is None or r == []:
        return list(BAKS_ROOTS)
    if not (isinstance(r, list) and all(isinstance(x, str) and x.strip() for x in r)):
        BAKS_WARN.append("設定檔 home.bak_roots 讀不懂（要是資料夾清單），改掃預設範圍")
        return list(BAKS_ROOTS)
    out = [os.path.normpath(os.path.expanduser(x.strip())) for x in r]
    bad = [x for x in out if _root_problem(x)]
    if bad:
        BAKS_WARN.append("設定檔 home.bak_roots 有範圍太大、不是一般本機路徑或在金鑰資料夾的項目（%s），整份不用，改掃預設範圍" % "、".join(clean_name(b, 60) for b in bad[:3]))
        return list(BAKS_ROOTS)
    return out
BAKS_MIN_DAYS = 7


def is_bak_name(name):
    """名字像備份的檔。只有 _backup、沒有 .bak 的不算（例 Unity 的 _v2_backup.meta、build_v1_backup.py 可能是專案在用的檔；總監 12-04）。"""
    n = name.lower()
    return n.endswith(".bak") or ".bak_" in n or n.endswith(".orig") or " - 複製" in n


def git_tracked(d, names):
    """d 裡這些檔名有哪些被 git 追蹤（是專案自己版本裡的東西，不列）。不是 git 資料夾就回空集合。"""
    out = set()
    for i in range(0, len(names), 200):
        try:
            r = subprocess.run(["git", "-C", d, "ls-files", "-z", "--"] + names[i:i + 200], capture_output=True, timeout=60,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except (OSError, subprocess.SubprocessError):
            continue
        if r.returncode == 0:
            out |= {os.path.basename(x) for x in r.stdout.decode("utf-8", "replace").split("\0") if x}
    return out


def scan_baks(min_days=BAKS_MIN_DAYS):
    """在各專案工作資料夾、中控台程式資料夾、Tools 底下找檔名像備份的檔，依所在資料夾分組；只列超過 min_days 天的。連結點不跟進去。"""
    skip = [_real(p) for p in BAKS_SKIP_PATHS if p]
    cut = time.time() - min_days * 86400
    groups, seen, found = {}, set(), {}
    tops = []
    blocked = []
    for r in baks_roots():
        ok_, bad_ = path_guard.expand(r, secrets_dirs=skip)   # 12-07 重測：展開後每一個都解析成真實路徑再查（junction 指到磁碟根、secrets 的都擋）
        tops += ok_
        blocked += [x for x, _ in bad_]
    if blocked:
        BAKS_WARN.append("掃描範圍裡有 %d 個資料夾實際指到太大範圍或金鑰資料夾（%s），這幾個沒掃" % (len(blocked), "、".join(clean_name(b, 60) for b in blocked[:3])))
    for top in tops:
        stack = [top]
        while stack:
            d = stack.pop()
            nd = os.path.normcase(d)
            if nd in seen or _secret_path(d, skip):   # 12-07 重測：用解析後的真實路徑判斷（根本身、junction 指進去的都擋）
                continue
            seen.add(nd)   # 中控台資料夾也在 Tools 底下，不重複算
            try:
                ents = list(os.scandir(d))
            except OSError:
                continue
            for e in ents:
                try:
                    st = e.stat(follow_symlinks=False)
                except OSError:
                    continue
                if getattr(st, "st_file_attributes", 0) & 0x400:
                    continue
                if e.is_dir(follow_symlinks=False):
                    if e.name.lower() not in BAKS_SKIP_DIRS:
                        stack.append(e.path)
                elif is_bak_name(e.name) and st.st_mtime < cut:
                    found.setdefault(d, []).append((e.name, st))
    for d, lst in found.items():
        tr = git_tracked(d, [n for n, _ in lst])
        for name, st in lst:
            if name in tr:
                continue
            g = groups.setdefault(d, {"dir": d, "n": 0, "mb": 0.0, "bytes": 0, "oldest": st.st_mtime, "newest": st.st_mtime, "sample": [], "kinds": set()})
            g["n"] += 1
            g["mb"] += st.st_size / 1048576.0
            g["bytes"] += st.st_size
            g["oldest"] = min(g["oldest"], st.st_mtime)
            g["newest"] = max(g["newest"], st.st_mtime)
            n = name.lower()
            g["kinds"].add(".orig" if n.endswith(".orig") else "複製" if " - 複製" in n else ".bak")
            if len(g["sample"]) < 3:
                g["sample"].append(name)
    out = sorted(groups.values(), key=lambda g: -g["mb"])   # 佔空間大的在前
    # 資料夾名與檔名是外來資料，會被頁面寫進總監對話：去掉控制字元與方向字元、限長（12-04 安全檢查）
    for g in out:
        g["label"] = clean_name(g["dir"], 160)
        g["sample"] = [clean_name(s) for s in g["sample"]]
        g["mb"] = round(g["mb"], 1)
        g["oldest"] = datetime.fromtimestamp(g["oldest"]).astimezone().isoformat(timespec="minutes")
        g["newest"] = datetime.fromtimestamp(g["newest"]).astimezone().isoformat(timespec="minutes")
        g["kb"] = max(1, round(g.pop("bytes") / 1024)) if g["n"] else 0
        g["kinds"] = sorted(g["kinds"])
        g.update(bak_where(g["dir"]))
    return out


def bak_where(d):
    """首頁好讀的位置（12-05 本人看不懂原本「N 個在 完整路徑」的寫法）：專案代號＋專案資料夾裡的相對路徑；不在專案裡的寫是哪個工具資料夾。
    回 {"code": 專案代號或空字串, "place": 不在專案時的名稱, "rel": 相對路徑}；頁面再用 dir_names 把代號換成專案名。"""
    nd = os.path.normcase(os.path.abspath(d))
    pd = os.path.normcase(os.path.abspath(PROJECTS_DIR)) + os.sep
    if nd.startswith(pd):
        parts = os.path.abspath(d)[len(pd):].split(os.sep, 1)
        return {"code": clean_name(parts[0], 40), "place": "", "rel": clean_name(parts[1] if len(parts) > 1 else "", 160)}
    for root, place in ((HERE, "中控台程式資料夾"), (os.path.join(_HOME, "Tools"), "工具資料夾")):
        r = os.path.normcase(os.path.abspath(root))
        if nd == r or nd.startswith(r + os.sep):
            return {"code": "", "place": place, "rel": clean_name(os.path.relpath(d, root) if nd != r else "", 160)}
    return {"code": "", "place": "", "rel": ""}


_baks_thread = None


def refresh_baks():
    t0 = time.time()
    c = {"ts": int(t0), "at": now_iso(), "groups": scan_baks()}
    if BAKS_WARN:
        c["warn"] = list(BAKS_WARN)
        print("散落備份：" + "；".join(BAKS_WARN), flush=True)
    c["seconds"] = round(time.time() - t0, 1)
    tmp = BAKS_CACHE + ".%d.tmp" % os.getpid()
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        json.dump(c, f, ensure_ascii=False, indent=1)
    os.replace(tmp, BAKS_CACHE)
    return c


def get_baks(force=False, max_age=3600):
    """快取超過一小時就在背景重掃（掃一次要一分多鐘，不能卡住每分鐘的更新），這一輪先用舊的；完全沒有快取時才當場掃。"""
    global _baks_thread
    c = load_json(BAKS_CACHE, None)
    if force or not isinstance(c, dict):
        return refresh_baks()
    if time.time() - c.get("ts", 0) >= max_age and not (_baks_thread and _baks_thread.is_alive()):
        import threading
        _baks_thread = threading.Thread(target=refresh_baks, daemon=True)
        _baks_thread.start()
    return c


# ---------------- 每日快照（工作單 02 甲）：讀 backup_state.json，超過 36 小時沒有成功或上次失敗就亮警示 ----------------

BACKUP_ALERT_HOURS = 36


def get_backup():
    jobs_need("paths.backup_dir", "備份")
    import shutil
    from backup_snapshot import list_snapshots, load_config as backup_config, side_file, snapshot_info, state_path
    cfg = backup_config()
    st = load_json(state_path(), None)
    dest = cfg["dest"]
    from backup_api import github_backup   # 12-17：快照停用、備份改放 GitHub 時只回那一份的時間，不亮快照警示
    gh = github_backup(snap_dest=dest)
    if gh:
        return dict(gh, alert=False, run_alert=False, space_alert=None)
    snaps = list_snapshots(dest)
    used, unknown = 0, 0
    for n in snaps:
        info = snapshot_info(dest, n)
        if info:
            used += info.get("new_bytes", 0)
        elif isinstance(st, dict) and (st.get("last_ok") or {}).get("snapshot") == n:
            used += st["last_ok"].get("new_bytes", 0)
        elif isinstance(st, dict) and st.get("snapshot") == n:
            used += st.get("new_bytes", 0)
        else:
            unknown += 1
    if isinstance(st, dict) and st.get("usage_bytes"):   # 工作單 04：清單檔算出的實際總佔用（清過舊快照後各份 info 加總會不準）
        used, unknown = st["usage_bytes"], 0
    gb = lambda b: round(b / 1073741824.0, 1)
    free = shutil.disk_usage(dest).free
    out = {"count": len(snaps), "used_gb": gb(used), "used_unknown": unknown, "free_gb": gb(free),
           "running": os.path.exists(os.path.join(dest, ".running"))}
    # 最近 7 天每天新增多少（backup_history.json，每次成功的快照記一筆）
    hist = load_json(side_file("history_file", "backup_history.json"), []) or []
    days = [(datetime.now() - timedelta(days=i)).strftime("%Y%m%d") for i in range(6, -1, -1)]
    out["daily"] = [{"date": d[4:6] + "-" + d[6:], "gb": round(sum(x.get("new_bytes", 0) for x in hist if x.get("date") == d) / 1073741824.0, 2)} for d in days]
    # 空間警示：快照總佔用超過上限，或 D 槽剩餘低於下限（設定在 backup_config.json）
    lim_used, lim_free = cfg.get("alert_used_gb", 250), cfg.get("alert_free_gb", 300)
    space = []
    if out["used_gb"] > lim_used:
        space.append("快照已經佔 %s GB，超過上限 %s GB" % (out["used_gb"], lim_used))
    if out["free_gb"] < lim_free:
        space.append("D 槽只剩 %s GB，低於 %s GB" % (out["free_gb"], lim_free))
    out["space_alert"] = "；".join(space) or None
    out["prune"] = (st or {}).get("prune") if isinstance(st, dict) else None
    if not isinstance(st, dict):   # 從來沒跑完過；第一次正在跑就先不亮
        out.update({"run_alert": not out["running"], "reason": "never", "last_ok": None, "hours": None})
        out["alert"] = out["run_alert"] or bool(out["space_alert"])
        return out
    last = st.get("last_ok") or ({"snapshot": st.get("snapshot"), "finished": st.get("finished"), "new_bytes": st.get("new_bytes", 0)} if st.get("ok") else None)
    hours = None
    if last and last.get("finished"):
        hours = round((datetime.now() - datetime.strptime(last["finished"], "%Y-%m-%d %H:%M:%S")).total_seconds() / 3600.0, 1)
    failed = not st.get("ok")
    out.update({"last_ok": datetime.strptime(last["finished"], "%Y-%m-%d %H:%M:%S").astimezone().isoformat(timespec="minutes") if last else None,
                "last_snapshot": last.get("snapshot") if last else None,
                "hours": hours, "last_new_gb": round((last or {}).get("new_bytes", 0) / 1073741824.0, 2),
                "last_failed": failed, "last_run": st.get("finished"), "unreadable": st.get("error_count", 0) if not failed else 0})
    if failed:
        errs = st.get("errors") or []
        msg = next((e for e in errs if e.startswith("整份失敗")), errs[-1] if errs else "原因沒有記錄")
        out["last_error"] = msg.replace("\t", "：")[:120]
    out["run_alert"] = failed or hours is None or hours > BACKUP_ALERT_HOURS
    out["alert"] = out["run_alert"] or bool(out["space_alert"])
    out["alert_hours"] = BACKUP_ALERT_HOURS
    return out


# ---------------- 落選區（工作單 05；規則在工作室資料夾的落選素材規則） ----------------

def get_rejected():
    """各專案幾批、幾個檔、多大；下次清除日（下個月 1 號；今天是 1 號而且還沒清就是今天）與到時會清掉的批次。只讀，不刪。"""
    jobs_need("paths.rejected_dir", "落選區")
    import rejected_purge as rp
    items, skipped = rp.batches()
    today = datetime.now()
    first = today.replace(day=1, hour=4, minute=30, second=0, microsecond=0)
    if today.day == 1 and rp.monthly_due(today.date()):
        nxt = first
    else:
        nxt = (first + timedelta(days=32)).replace(day=1)
    names = {code: v[0] for code, v in studio_names().items()}
    projects = {}
    for b in items:
        p = projects.setdefault(b["project"], {"code": b["project"], "name": names.get(b["project"], b["project"]), "batches": 0, "files": 0, "bytes": 0})
        p["batches"] += 1
        p["files"] += b["files"]
        p["bytes"] += b["bytes"]
    due = [b for b in items if datetime.strptime(b["created"], "%Y-%m-%d %H:%M") + timedelta(days=rp.DAYS) <= nxt]
    last = (rp.load_state().get("last") or {})
    return {"batches": len(items), "files": sum(b["files"] for b in items), "bytes": sum(b["bytes"] for b in items),
            "projects": sorted(projects.values(), key=lambda p: -p["bytes"]),
            "next": nxt.strftime("%Y-%m-%d"), "next_count": len(due),
            "next_batches": [{"project": b["project"], "batch": b["batch"], "files": b["files"], "bytes": b["bytes"]} for b in due],
            "skipped": skipped, "last_purge": {k: last.get(k) for k in ("at", "mode", "deleted", "refused")} if last else None}


# ---------------- since you left (roadmap A3, 本人 12-03) ----------------

def get_since():
    """Per project: playable builds, new assets and commits of the last 7 days, each with a time.
    The page compares them with the time 本人 last had it open. Pure program, no AI."""
    cut = time.time() - 7 * 86400
    out = []
    for p in project_list():  # 跟 get_projects 用同一份清單，否則沒有 home_config 時 since 是空的
        con = p.get("console")
        ev = {"key": p["key"], "name": p.get("name") or p["key"], "console": con, "builds": [], "assets": [], "commits": []}
        if con:
            vdir = os.path.join(remote_root(), con, "試玩", "版本")
            for name in (os.listdir(vdir) if os.path.isdir(vdir) else []):
                vj = os.path.join(vdir, name, "version.json")
                if not os.path.isfile(vj):
                    continue
                t = os.path.getmtime(vj)
                if t < cut:
                    continue
                d = load_json(vj, {}) or {}
                notes = d.get("這版改了什麼") or []
                ev["builds"].append({"t": int(t), "v": name, "note": str(notes[0])[:120] if notes else "", "url": "/%s/試玩/版本/%s/" % (con, name)})
            a = load_json(os.path.join(remote_root(), con, CONSOLE_DIR, "data", "assets.json"))
            for it in ((a.get("items") if isinstance(a, dict) else a) or []):
                m = re.match(r"a(\d{8})_(\d{6})", str(it.get("id", ""))) if isinstance(it, dict) else None
                if not m:
                    continue
                t = time.mktime(time.strptime(m.group(1) + m.group(2), "%Y%m%d%H%M%S"))
                if t >= cut:
                    ev["assets"].append({"t": int(t), "title": str(it.get("title", ""))[:40]})
        repo = p.get("repo")
        if repo and os.path.isdir(repo):
            r = subprocess.run(["git", "-C", repo, "log", "--no-merges", "--since=7.days", "--format=%ct"], capture_output=True, text=True, timeout=20,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            ev["commits"] = [int(x) for x in r.stdout.split() if x.isdigit()]
        if p.get("status_only"):   # 只留時間（算幾個新的），不帶版本說明與圖名
            ev["builds"] = [{"t": x["t"], "v": "", "note": "", "url": ""} for x in ev["builds"]]
            ev["assets"] = [{"t": x["t"], "title": ""} for x in ev["assets"]]
        for k in ("builds", "assets"):
            ev[k].sort(key=lambda x: x["t"])
        out.append(ev)
    return {"items": out}


def sync_feedback():
    """Run the play-feedback tracker (roadmap A4) for every project with a playable build. Program only."""
    cfg = load_json(CONFIG, {}) or {}
    n = 0
    for p in cfg.get("projects", []):
        con = p.get("console")
        if not con or not os.path.isdir(os.path.join(remote_root(), con, "試玩")):
            continue
        cmd = [sys.executable, os.path.join(HERE, "console_feedback.py"), con, "sync"] + (["--repo", p["repo"]] if p.get("repo") else [])
        subprocess.run(cmd, capture_output=True, timeout=60, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        n += 1
    return {"projects": n}


LINKS_EVERY = 600          # B5：每 10 分鐘問一次「要不要重算」
LINKS_TIMEOUT = 300
_LINKS = {"next": 0.0, "procs": {}, "last": {}}


def sync_links():
    """B5（12-05 功能格 C 交）：資產與規格連動。每 10 分鐘對有 assets.json 又有程式庫的專案跑 console_links.py --if-stale
    （有新出版或超過一天才真的重算，否則只讀一個檔就結束）。程式就做，不叫 AI。
    在背景啟動、下一輪才收結果，所以重算多久都不會拖住這一輪；超過 5 分鐘還沒跑完就停掉並記成失敗。
    結果（每個專案最後一次跑的時間、成功與否、最後一行輸出）放在 home.json 的 links；links.json 本身也有自己算的時間，頁面照那個標。"""
    now = time.time()
    for con, (pr, t0, out) in list(_LINKS["procs"].items()):
        rc = pr.poll()
        if rc is None and now - t0 > LINKS_TIMEOUT:
            pr.kill()
            rc = "timeout"
        if rc is None:
            continue
        try:
            out.seek(0)
            tail = [x for x in out.read().decode("utf-8", "replace").splitlines() if x.strip()][-1:] or [""]
        except OSError:
            tail = [""]
        finally:
            out.close()
        _LINKS["last"][con] = {"at": time.strftime("%Y-%m-%d %H:%M", time.localtime(t0)), "ok": rc == 0,
                               "why": "" if rc == 0 else ("超過 5 分鐘沒跑完" if rc == "timeout" else "結束碼 %s" % rc), "said": tail[0][:200]}
        del _LINKS["procs"][con]
    if now >= _LINKS["next"]:
        _LINKS["next"] = now + LINKS_EVERY
        import tempfile
        for p in (load_json(CONFIG, {}) or {}).get("projects", []):
            con = p.get("console")
            if not con or not p.get("repo") or con in _LINKS["procs"] or is_archived(con):   # 12-30：封存的不整理
                continue
            if not os.path.isfile(os.path.join(remote_root(), *con.split("/"), CONSOLE_DIR, "data", "assets.json")):
                continue
            out = tempfile.TemporaryFile()
            try:
                pr = subprocess.Popen([sys.executable, os.path.join(HERE, "console_links.py"), con, "--if-stale"], stdout=out, stderr=subprocess.STDOUT,
                                      stdin=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                                      env=dict(os.environ, PYTHONIOENCODING="utf-8"))
            except OSError as e:
                out.close()
                _LINKS["last"][con] = {"at": time.strftime("%Y-%m-%d %H:%M"), "ok": False, "why": "啟動不了：%s" % e, "said": ""}
                continue
            _LINKS["procs"][con] = (pr, now, out)
    return {"running": sorted(_LINKS["procs"]), "last": _LINKS["last"],
            "next_check": time.strftime("%H:%M", time.localtime(_LINKS["next"]))}


LIVE_EVERY = 600           # 美術資產（12-25）：每 10 分鐘問一次各案有沒有出新的正式版
LIVE_TIMEOUT = 2400        # 第一次掃七案要好幾分鐘，之後只掃有變的那一案
_LIVE = {"next": 0.0, "proc": None, "last": {}}


def sync_live():
    """美術資產分頁的清單（asset_live.py，12-25 本人通過）：有新的正式版、庫或名稱對照有改才重掃那一案，沒變一下就結束。
    跟 sync_links 一樣在背景跑、下一輪才收結果，不拖住這一輪；沒有這支程式的電腦（公開包）什麼都不做。"""
    now, cur = time.time(), _LIVE["proc"]
    if cur:
        pr, t0, out = cur
        rc = pr.poll()
        if rc is None and now - t0 > LIVE_TIMEOUT:
            pr.kill()
            rc = "timeout"
        if rc is not None:
            try:
                out.seek(0)
                said = [x for x in out.read().decode("utf-8", "replace").splitlines() if x.strip()]
            except OSError:
                said = []
            finally:
                out.close()
            _LIVE["last"] = {"at": time.strftime("%Y-%m-%d %H:%M", time.localtime(t0)), "ok": rc == 0,
                             "why": "" if rc == 0 else ("超過 40 分鐘沒跑完" if rc == "timeout" else "結束碼 %s" % rc),
                             "said": [x[:200] for x in said if "沒有變" not in x][-10:]}
            _LIVE["proc"] = None
    exe = os.path.join(HERE, "asset_live.py")
    if now >= _LIVE["next"] and not _LIVE["proc"] and os.path.isfile(exe):
        _LIVE["next"] = now + LIVE_EVERY
        import tempfile
        out = tempfile.TemporaryFile()
        try:
            _LIVE["proc"] = (subprocess.Popen([sys.executable, exe, "--all", "--if-stale"], stdout=out, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), env=dict(os.environ, PYTHONIOENCODING="utf-8")), now, out)
        except OSError as e:
            out.close()
            _LIVE["last"] = {"at": time.strftime("%Y-%m-%d %H:%M"), "ok": False, "why": "啟動不了：%s" % e, "said": []}
    return {"running": bool(_LIVE["proc"]), "last": _LIVE["last"]}


def sync_nudge():
    """工作單 16：每個專案進行中的工作滿 25 分鐘沒更新，就在對話寫一行系統提醒給負責那格（console_nudge.py）。程式就做，不叫 AI。"""
    from console_lib import read_projects   # 換檔瞬間重試（12-06）
    projs = [p["path"] for p in read_projects() if isinstance(p, dict) and p.get("path") and not p.get("readonly") and not p.get("archived")]
    if not projs:
        return {"ok": False}
    sent = {}
    for pj in projs:
        r = subprocess.run([sys.executable, os.path.join(HERE, "console_nudge.py"), pj], capture_output=True, timeout=60,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        n = len([ln for ln in r.stdout.decode("utf-8", "replace").splitlines() if ln.strip()])
        if n:
            sent[pj] = n
    return {"ok": True, "projects": len(projs), "sent": sent}


COST_WAIT = 5   # 用量算太久時，首頁最多等幾秒
_COST = {"thread": None, "d": None, "err": None}


def cost_soon(today, last=None):
    """用量在背景算，首頁不等它（12-30：半夜換日重讀 32 GB，首頁停了半小時）。
    COST_WAIT 秒內算完就用新的；還沒算完先回上一次的數字並標 counting，那一輪繼續在背景跑，不會開第二個。"""
    import copy
    import threading

    def run():
        try:
            _COST["d"], _COST["err"] = today(), None
        except Exception as e:
            _COST["err"] = e
    t = _COST["thread"]
    if t is None or not t.is_alive():
        t = _COST["thread"] = threading.Thread(target=run, daemon=True)
        t.start()
    t.join(COST_WAIT)
    if not t.is_alive():
        if _COST["err"]:
            raise _COST["err"]
        return copy.deepcopy(_COST["d"])
    d = _COST["d"] or (last() if last else None)
    if not d:
        raise ValueError("今天的用量還在算")
    return dict(copy.deepcopy(d), counting=True)


def get_cost():
    """Today's usage share per project (roadmap A7). Reads only what was appended since the last run.
    橋樑模式（12-06 C8）：改用 bridge_usage.py，照橋樑格子清單的資料夾、專案、帳號資料夾算；Herdr 模式照舊。"""
    if BACKEND == "bridge":
        import bridge_usage
        import pane_backend
        rows = pane_backend.bridge_rows()
        d = cost_soon(lambda: bridge_usage.today(rows, BRIDGE_USAGE_STATE))
    elif not use_herdr():
        raise ValueError("jobs 模式不算各專案用量")   # 這支要讀這台 Herdr 各格的對話紀錄
    else:
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "claude_usage"))
        try:
            import usage_by_project as ubp
        except ImportError:
            raise NotConfigured("這台沒有 claude_usage")
        d = cost_soon(ubp.today, getattr(ubp, "last", None))
    # 12-03 本人：這一塊只列中控台上在顧的專案（總監＋設定檔 projects），其他的不顯示；占比用留下來的重算
    keep = {"總監"} | {p.get("key") for p in (load_json(CONFIG, {}) or {}).get("projects", [])}
    items = [i for i in d.get("items", []) if i.get("project") in keep]
    tot = sum(i.get("points", 0) for i in items)
    for i in items:
        i["pct"] = round(i.get("points", 0) * 100 / tot) if tot else 0
    d["items"], d["total_points"] = items, round(tot, 1)
    return d


def get_routine():
    """Fixed daily tasks of the director and whether each slot was done today (duties.json + duties_log.jsonl)."""
    from console_duty import today
    return today()


def get_external():
    """Open PRs and unfinished tickets of projects that hand work over through GitHub and Linear (roadmap B6). Read-only, cached 5 minutes."""
    from console_external import status
    return status((load_json(CONFIG, {}) or {}).get("projects", []))


# ---------------- archive / duty ----------------

def get_archive():
    with open(home_file("archive_list", ARCHIVE), encoding="utf-8-sig") as f:
        lines = f.read().splitlines()
    items, in_table = [], False
    for ln in lines:
        s = ln.strip()
        if not s.startswith("|"):
            if in_table:
                break
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if not in_table:  # header row
            in_table = True
            continue
        if all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
            continue
        name = cells[0].replace("**", "").strip()
        if name:
            items.append({"name": name, "key": "**" in s})
    have, dn = {i["name"] for i in items}, display_names()
    items += [{"name": dn[p["path"]], "key": False} for p in site_projects() if p.get("archived") and not p.get("parent") and dn[p["path"]] not in have]   # 12-22：從分頁收進封存的；12-30：第二窗和子頁不另列一項
    if not items:
        raise ValueError("沒有表格")
    return {"items": items}


def get_duty():
    d = load_json(DUTY)
    if not isinstance(d, dict):
        raise ValueError("home_duty.json")
    items = [{"label": str(x.get("label", ""))[:20], "text": str(x.get("text", ""))[:200]}
             for x in (d.get("items") or []) if isinstance(x, dict) and (x.get("label") or x.get("text"))][:3]
    return {"items": items, "updated": str(d.get("updated") or "")}


def get_growth():
    d = load_json(GROWTH)
    if not isinstance(d, dict) or not isinstance(d.get("sections"), list):
        raise ValueError("home_growth.json")
    out = {k: v for k, v in d.items() if k not in ("ok", "at", "error")}
    return out


DATA_FILES = {"milestones": "milestones.json", "links": "links.json", "live": "asset_live.json"}


def get_registry():
    """專案登記有沒有漏（project_registry.py）：每次更新都比對，缺的寫在首頁。沒開這個比對的電腦不顯示。"""
    if not isinstance(_cfg.get("project_registry"), dict):
        raise NotConfigured("沒有設定 project_registry")
    import project_registry
    return {"missing": project_registry.missing()}


def get_data_files():
    """12-05 總監：新電腦上專案頁讀 milestones.json、links.json 會 404，瀏覽器主控台冒紅字。
    這裡列出每個專案這兩個檔在不在（只看在不在，不開檔），頁面看到「不在」就不去讀；正在換檔（console_lib.write_json 的 <檔>.<pid>.tmp）也算在。"""
    cons = {p.get("console") for p in project_list() if p.get("console")}
    from console_lib import read_projects
    lst = read_projects()
    cons |= {p["path"] for p in (lst if isinstance(lst, list) else []) if isinstance(p, dict) and isinstance(p.get("path"), str) and p["path"]}
    items = {}
    for con in sorted(cons):
        d = os.path.join(remote_root(), *con.split("/"), CONSOLE_DIR, "data")
        items[con] = {k: os.path.exists(os.path.join(d, f)) or bool(glob.glob(glob.escape(os.path.join(d, f)) + ".*.tmp")) for k, f in DATA_FILES.items()}
    return {"items": items}


# ---------------- 數值表 live_version 檢查（12-07 總監，網站入口切換補件三） ----------------
# numbers_apply.live_version 不合規定時，數值表原本把它「當作沒設定」，原因只在數值表頁、而且只有自動模式才顯示，
# 例如舊網站根目錄拿掉以後就會靜默失效。改成首頁每輪都用數值表自己的 live_check 查一次（不管開沒開自動套用）：
# 不合就進首頁的警示條，結果一變就在 numbers_live.log 寫一行（含恢復）。
NUMBERS_LIVE_LOG = os.path.join(HERE, "numbers_live.log")
_numbers_live = {"api": None, "last": None}


def _numbers_api():
    if _numbers_live["api"] is None:
        import importlib.util
        spec = importlib.util.spec_from_file_location("numbers_api_for_home", os.path.join(HERE, "mods", "numbers", "api.py"))
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        _numbers_live["api"] = m
    return _numbers_live["api"]


def get_numbers_live():
    hc = load_json(CONFIG, {}) or {}
    bad = []
    for e in (hc.get("projects") or []) if isinstance(hc, dict) else []:
        na = e.get("numbers_apply") if isinstance(e, dict) else None
        if not isinstance(na, dict) or na.get("live_version") is None:
            continue
        proj = (e.get("console") or "").replace("\\", "/").strip("/")
        real, why = _numbers_api().live_check(proj, na.get("live_version"))
        if not real:
            bad.append({"project": proj, "live_version": str(na.get("live_version"))[:300], "why": why})
    key = json.dumps(bad, ensure_ascii=False, sort_keys=True)
    if key != _numbers_live["last"]:
        if bad or _numbers_live["last"] is not None:
            line = "；".join("%s：%s（%s）" % (b["project"], b["why"], b["live_version"]) for b in bad) or "全部恢復正常"
            try:
                with open(NUMBERS_LIVE_LOG, "a", encoding="utf-8") as f:
                    f.write("%s 數值表 live_version：%s\n" % (now_iso(), line))
            except OSError:
                pass
        _numbers_live["last"] = key
    return {"bad": bad}


# ---------------- write ----------------

SECTIONS = ("projects", "usage", "gpus", "machine", "since", "panes", "archive", "duty", "growth")


def build():
    return {"generated_at": now_iso(), "generated_ts": int(time.time()),
            "projects": section(get_projects), "usage": section(get_usage), "gpus": section(get_gpus),
            "machine": section(get_machine), "since": section(get_since), "feedback": section(sync_feedback), "nudge": section(sync_nudge), "links": section(sync_links), "live": section(sync_live), "cost": section(get_cost), "routine": section(get_routine), "external": section(get_external), "panes": section(get_panes), "archive": section(get_archive), "duty": section(get_duty), "growth": section(get_growth), "tidy": section(get_tidy), "backup": section(get_backup), "rejected": section(get_rejected), "quota": section(get_quota), "data_files": section(get_data_files), "numbers_live": section(get_numbers_live), "registry": section(get_registry)}


def write_atomic(path, obj):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)   # 新電腦上 控制台\ 可能還沒有
    tmp = "%s.%d.tmp" % (path, os.getpid())
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
        f.flush()
        os.fsync(f.fileno())
    for i in range(40):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            if i == 39:
                raise
            time.sleep(0.05)


def gpu_live_keep(out):
    """顯示卡即時現況（gpu_live.py，2027-01-01）：這支在跑就顧著它，沒在跑就帶起來；這支結束它也跟著停。
    設定檔沒有指到這台電腦的顯示卡、沒有 nvidia-smi、或沒有那支程式：不開。另一條執行緒跑，不拖首頁。"""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "gpu_live.py")
    if os.name != "nt" or not os.path.isfile(path) or not shutil.which("nvidia-smi"):
        return
    p = None
    while True:
        try:
            if p is None or p.poll() is not None:   # 已經有別份在跑的話，新開的這份會自己馬上結束
                p = subprocess.Popen([sys.executable, path, "--out", out, "--owner", str(os.getpid())], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                     stderr=subprocess.DEVNULL, creationflags=0x08000000)
        except OSError as e:
            print("顯示卡即時沒啟動：%s" % e)
        time.sleep(60)


def main():
    utf8_stdout()
    ap = argparse.ArgumentParser(description="產生中控台首頁的 home.json（pane_backend: herdr 或 jobs，讀 console_config）")
    ap.add_argument("--loop", type=int, default=0, help="每 N 秒重寫一次（0＝只寫一次）")
    ap.add_argument("--out", default=os.path.join(remote_root(), CONSOLE_DIR, "home.json"))
    a = ap.parse_args()
    global VIDEO_NOTICE, TIDY_MINE_SYNC
    VIDEO_NOTICE = a.loop > 0
    TIDY_MINE_SYNC = True
    if a.loop > 0:  # 12-05 P6：主線檢查掛在同一個行程，另一條執行緒每 5 秒看一次（不等這裡 60 秒一輪），見 code_gate.py
        try:
            import code_gate
            code_gate.start_thread()
        except Exception as e:  # 檢查程式壞了也不能讓首頁停掉
            print("主線檢查沒啟動：%s" % e)
        import threading
        threading.Thread(target=gpu_live_keep, args=(os.path.join(os.path.dirname(os.path.abspath(a.out)), "gpu_live.json"),), daemon=True).start()
    while True:
        d = build()
        write_atomic(a.out, d)
        bad = [k for k in SECTIONS if not d[k].get("ok")]
        print("%s 寫好 %s%s" % (d["generated_at"], a.out, ("；沒資料：" + "、".join(bad)) if bad else ""))
        if a.loop <= 0:
            return
        time.sleep(max(5, a.loop))


if __name__ == "__main__":
    main()
